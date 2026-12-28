"""Quveron node (learning code, trusted networks only).

  python node.py run --port 8001 --data node1 --mine
  python node.py run --port 8002 --data node2 --peer http://127.0.0.1:8001
  python node.py status http://127.0.0.1:8001
  python node.py balance http://127.0.0.1:8001 [address]
  python node.py send http://127.0.0.1:8001 <address> <amount>
"""
import argparse
import getpass
import json
import threading
import time
import urllib.request
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import chain as c
import wallet as w
from cli import load, my_wallet, save, to_units

PAGE = 10                  # blocks per download request
MAX_BODY = 2_000_000       # bytes accepted from a peer
MAX_PENDING = 500


def fetch(url, data=None):
    body = None if data is None else json.dumps(data).encode()
    request = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read(PAGE * MAX_BODY))


class Node:
    def __init__(self, folder, peers=()):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.peers = [p.rstrip("/") for p in peers]
        self.lock = threading.RLock()
        self.chain = load(self.folder / "chain.json", [c.GENESIS])
        c.replay(self.chain)
        self.pending = []

    def store(self):
        temp = self.folder / "chain.tmp"
        temp.write_text(json.dumps(self.chain))
        temp.replace(self.folder / "chain.json")

    def state_with_pending(self):
        balances, nonces = c.replay(self.chain)
        for tx in self.pending:
            c.apply_tx(tx, balances, nonces)
        return balances, nonces

    def drop_invalid_pending(self):
        balances, nonces = c.replay(self.chain)
        kept = []
        for tx in self.pending:
            trial_b, trial_n = dict(balances), dict(nonces)
            try:
                c.apply_tx(tx, trial_b, trial_n)
            except ValueError:
                continue
            balances, nonces = trial_b, trial_n
            kept.append(tx)
        self.pending = kept

    def add_tx(self, tx):
        with self.lock:
            if tx in self.pending or len(self.pending) >= MAX_PENDING:
                return False
            balances, nonces = self.state_with_pending()
            c.apply_tx(tx, balances, nonces)
            self.pending.append(tx)
        self.broadcast("/tx", tx)
        return True

    def adopt(self, new_chain):
        """Switch to new_chain only if it is valid and has more work."""
        with self.lock:
            if c.chain_work(new_chain) <= c.chain_work(self.chain):
                return False
            c.replay(new_chain)
            # Transactions from abandoned blocks go back to the queue
            orphaned = [t for b in self.chain[1:] for t in b["transactions"]]
            self.chain = new_chain
            self.pending = orphaned + [t for t in self.pending if t not in orphaned]
            self.drop_invalid_pending()
            self.store()
            return True

    def add_block(self, block):
        with self.lock:
            if not isinstance(block, dict) or block.get("previous_hash") != self.chain[-1]["hash"]:
                return False
            if not self.adopt(self.chain + [block]):
                return False
        print(f"Block {block['index']} accepted, {len(block['transactions'])} tx")
        self.broadcast("/block", block)
        return True

    def broadcast(self, path, data):
        def send(peer):
            try:
                fetch(peer + path, data)
            except Exception:
                pass  # the peer catches up on its next sync
        for peer in self.peers:
            threading.Thread(target=send, args=(peer,), daemon=True).start()

    def sync(self, peer):
        info = fetch(peer + "/info")
        if info["genesis"] != c.GENESIS["hash"]:
            return
        if info["work"] > c.chain_work(self.chain):
            mine = list(self.chain)
            # Find where the two chains split, then download from there
            start = max(1, len(mine) - PAGE)
            while True:
                page = fetch(f"{peer}/blocks?start={start}")
                if start == 1 or (page and page[0]["previous_hash"] == mine[start - 1]["hash"]):
                    break
                start = max(1, start - PAGE)
            theirs = mine[:start]
            while page and len(theirs) < info["height"] + 1:
                theirs += page
                page = fetch(f"{peer}/blocks?start={len(theirs)}")
            if self.adopt(theirs):
                print(f"Synced to block {len(self.chain) - 1}")
        for tx in fetch(peer + "/pending"):
            try:
                self.add_tx(tx)
            except ValueError:
                pass

    def sync_forever(self):
        while True:
            for peer in self.peers:
                try:
                    self.sync(peer)
                except Exception as error:
                    print(f"Sync with {peer} failed: {error}")
            time.sleep(3)

    def mine_forever(self, address):
        while True:
            with self.lock:
                base, pending = list(self.chain), list(self.pending)
            tip = base[-1]["hash"]
            block = c.mine_block(base, pending, address,
                                 stop=lambda: self.chain[-1]["hash"] != tip)
            if block:
                self.add_block(block)


def make_server(node, host, port):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, data, code=200):
            body = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            try:
                with node.lock:
                    if url.path == "/info":
                        self.reply({"genesis": c.GENESIS["hash"], "height": len(node.chain) - 1,
                                    "work": c.chain_work(node.chain)})
                    elif url.path == "/blocks":
                        start = max(1, int(parse_qs(url.query)["start"][0]))
                        self.reply(node.chain[start:start + PAGE])
                    elif url.path == "/pending":
                        self.reply(node.pending)
                    elif url.path == "/state":
                        address = parse_qs(url.query)["address"][0]
                        balances, _ = c.replay(node.chain)
                        _, nonces = node.state_with_pending()
                        self.reply({"balance": balances.get(address, 0),
                                    "nonce": nonces.get(address, 0)})
                    else:
                        self.reply({"error": "not found"}, 404)
            except (KeyError, ValueError):
                self.reply({"error": "bad request"}, 400)

        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= MAX_BODY:
                    return self.reply({"error": "bad size"}, 413)
                data = json.loads(self.rfile.read(size))
                if self.path == "/tx":
                    self.reply({"accepted": node.add_tx(data)})
                elif self.path == "/block":
                    self.reply({"accepted": node.add_block(data)})
                else:
                    self.reply({"error": "not found"}, 404)
            except (KeyError, TypeError, ValueError) as error:
                self.reply({"error": str(error)}, 400)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer((host, port), Handler)


def status(url):
    info = fetch(url + "/info")
    height = info["height"]
    mined = sum(reward * min(max(height - k * c.BLOCKS_PER_PERIOD, 0), c.BLOCKS_PER_PERIOD)
                for k, reward in enumerate(c.REWARDS))
    cap = 16_800_000 * c.COIN
    print(f"Blocks mined      : {height:,}")
    print(f"Coins mined       : {Decimal(mined) / c.COIN:,.8f} QVO")
    print(f"Left to mine      : {Decimal(cap - mined) / c.COIN:,.8f} QVO")
    print(f"Next block reward : {Decimal(c.block_reward(height + 1)) / c.COIN:.8f} QVO")
    if height:
        last = fetch(f"{url}/blocks?start={height}")[0]
        print(f"Difficulty        : {2**256 // int(last['target'], 16):,}")
        print(f"Last block        : {max(0, c.now_ms() - last['timestamp']) // 1000} s ago")
    print(f"Waiting tx        : {len(fetch(url + '/pending'))}")


def main():
    parser = argparse.ArgumentParser(description="Quveron node")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 for your local network")
    run.add_argument("--port", type=int, default=8001)
    run.add_argument("--data", default="node1")
    run.add_argument("--peer", action="append", default=[])
    run.add_argument("--mine", action="store_true")
    run.add_argument("--miner", help="reward address (default: from wallet.json)")
    commands.add_parser("status").add_argument("node")
    balance = commands.add_parser("balance")
    balance.add_argument("node")
    balance.add_argument("address", nargs="?")
    send = commands.add_parser("send")
    send.add_argument("node")
    send.add_argument("to")
    send.add_argument("amount")
    args = parser.parse_args()

    if args.command == "run":
        node = Node(args.data, args.peer)
        server = make_server(node, args.host, args.port)
        threading.Thread(target=node.sync_forever, daemon=True).start()
        if args.mine:
            address = args.miner or my_wallet()["address"]
            if not w.is_valid_address(address):
                raise ValueError("bad miner address")
            threading.Thread(target=node.mine_forever, args=(address,), daemon=True).start()
        print(f"Node on {args.host}:{args.port}, height {len(node.chain) - 1}. Ctrl+C to stop.")
        server.serve_forever()
    elif args.command == "status":
        status(args.node)
    elif args.command == "balance":
        address = args.address or my_wallet()["address"]
        state = fetch(f"{args.node}/state?address={address}")
        print(f"{address}\n{Decimal(state['balance']) / c.COIN:.8f} QVO (test coin)")
    else:
        wallet = my_wallet()
        amount = to_units(args.amount)
        if not w.is_valid_address(args.to):
            raise ValueError("bad recipient address")
        try:
            key = w.unlock_secret_key(wallet, getpass.getpass("Wallet password: "))
        except Exception:
            raise ValueError("wrong password")
        state = fetch(f"{args.node}/state?address={wallet['address']}")
        tx = {"public_key": wallet["public_key"], "to": args.to, "amount": amount,
              "fee": c.FEE, "nonce": state["nonce"]}
        tx["signature"] = w.ML_DSA_65.sign(key, c.signing_message(tx)).hex()
        try:
            fetch(args.node + "/tx", tx)
        except urllib.error.HTTPError as error:
            raise ValueError(json.loads(error.read())["error"])
        print("Sent. It is confirmed when a miner puts it in a block.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(f"Error: {error}")
    except KeyboardInterrupt:
        print("\nNode stopped.")
