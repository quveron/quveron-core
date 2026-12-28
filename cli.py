"""Command line interface: python cli.py <command>"""
import getpass
import json
import os
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import chain as c
import wallet as w

DATA = Path("data")
CHAIN_FILE, MEMPOOL_FILE = DATA / "chain.json", DATA / "mempool.json"
FRIEND_FILE = Path("wallet_friend.json")


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save(path, data):
    DATA.mkdir(exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=1))
    os.replace(temp, path)  # never leaves a half-written file


def to_units(text):
    try:
        value = Decimal(text) * c.COIN
        if value.is_finite() and value > 0 and value == int(value):
            return int(value)
    except InvalidOperation:
        pass
    raise ValueError("amount must be positive, with at most 8 decimals")


def my_wallet():
    if not w.WALLET_FILE.exists():
        raise ValueError("no wallet yet, run: python cli.py wallet")
    return json.loads(w.WALLET_FILE.read_text())


def main(args):
    chain = load(CHAIN_FILE, [c.GENESIS])
    pending = load(MEMPOOL_FILE, [])
    command = args[0] if args else ""
    if command == "wallet":
        w.interactive()
    elif command == "friend":
        public_key, secret_key = w.ML_DSA_65.keygen()
        password = getpass.getpass("Password for the test friend wallet: ")
        print(w.save_wallet(public_key, secret_key, password, FRIEND_FILE)["address"])
    elif command == "mine":
        address = my_wallet()["address"]
        for _ in range(int(args[1]) if len(args) > 1 else 1):
            block = c.mine_block(chain, pending, address)
            chain.append(block)
            pending = [t for t in pending if t not in block["transactions"]]
            save(CHAIN_FILE, chain)
            save(MEMPOOL_FILE, pending)
            print(f"Block {block['index']} mined, {len(block['transactions'])} tx")
    elif command == "balance":
        address = args[1] if len(args) > 1 else my_wallet()["address"]
        balances, _ = c.replay(chain)
        print(f"{address}\n{Decimal(balances.get(address, 0)) / c.COIN:.8f} QVO (test coin)")
    elif command == "send" and len(args) == 3:
        wallet = my_wallet()
        amount = to_units(args[2])
        balances, nonces = c.replay(chain)
        for tx in pending:
            c.apply_tx(tx, balances, nonces)
        try:
            secret_key = w.unlock_secret_key(wallet, getpass.getpass("Wallet password: "))
        except Exception:
            raise ValueError("wrong password")
        tx = {"public_key": wallet["public_key"], "to": args[1], "amount": amount,
              "fee": c.FEE, "nonce": nonces.get(wallet["address"], 0)}
        tx["signature"] = w.ML_DSA_65.sign(secret_key, c.signing_message(tx)).hex()
        c.apply_tx(tx, balances, nonces)
        save(MEMPOOL_FILE, pending + [tx])
        print("Transaction waiting. Run: python cli.py mine")
    else:
        print("Commands: wallet | friend | mine [n] | balance [address] | send <address> <amount>")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, FileExistsError) as error:
        raise SystemExit(f"Error: {error}")
    except KeyboardInterrupt:
        print("\nStopped. Finished blocks are saved.")
