"""Quveron prototype, stage 3: transactions and balances (learning code only)."""
import getpass
import hashlib
import json
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

from quveron_stage2 import (ML_DSA_65, WALLET_FILE, address_from_public_key,
                            create_wallet, is_valid_address, unlock_secret_key)

COIN = 100_000_000                       # smallest unit: 0.00000001 QVO
BLOCK_REWARD = 420_000 * COIN // 525_960  # year 1, about 0.7985 QVO
FEE = COIN // 10_000                     # 0.0001 QVO
DIFFICULTY = 4
CHAIN_FILE = Path("chain.json")
MEMPOOL_FILE = Path("mempool.json")
FRIEND_FILE = Path("wallet_friend.json")


def load(path):
    return json.loads(path.read_text()) if path.exists() else []


def save(path, data):
    path.write_text(json.dumps(data, indent=1))


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def signing_message(tx):
    fields = {k: tx[k] for k in ("public_key", "to", "amount", "fee", "nonce")}
    return b"quveron-test-tx" + json.dumps(fields, sort_keys=True).encode()


def apply_tx(tx, balances, nonces):
    """Check one transaction and update balances. Raises ValueError if invalid."""
    public_key = bytes.fromhex(tx["public_key"])
    sender = address_from_public_key(public_key)
    if type(tx["amount"]) is not int or tx["amount"] <= 0 or tx["fee"] != FEE:
        raise ValueError("bad amount or fee")
    if not is_valid_address(tx["to"]):
        raise ValueError("bad recipient address")
    if tx["nonce"] != nonces.get(sender, 0):
        raise ValueError("bad nonce (replayed or out of order)")
    if not ML_DSA_65.verify(public_key, signing_message(tx), bytes.fromhex(tx["signature"])):
        raise ValueError("bad signature")
    cost = tx["amount"] + tx["fee"]
    if balances.get(sender, 0) < cost:
        raise ValueError("insufficient balance")
    balances[sender] -= cost
    balances[tx["to"]] = balances.get(tx["to"], 0) + tx["amount"]
    nonces[sender] = tx["nonce"] + 1


def replay(chain):
    """Validate the whole chain and return (balances, nonces)."""
    balances, nonces, previous = {}, {}, "0" * 64
    for index, block in enumerate(chain):
        body = {k: v for k, v in block.items() if k != "hash"}
        if (block["index"] != index or block["previous_hash"] != previous
                or block["hash"] != digest(body)
                or not block["hash"].startswith("0" * DIFFICULTY)):
            raise ValueError(f"block {index} is invalid")
        for tx in block["transactions"]:
            apply_tx(tx, balances, nonces)
        reward = BLOCK_REWARD + FEE * len(block["transactions"])
        balances[block["miner"]] = balances.get(block["miner"], 0) + reward
        previous = block["hash"]
    return balances, nonces


def mine(miner):
    chain, pending = load(CHAIN_FILE), load(MEMPOOL_FILE)
    replay(chain)
    block = {"index": len(chain), "timestamp": int(time.time()), "miner": miner,
             "previous_hash": chain[-1]["hash"] if chain else "0" * 64,
             "transactions": pending[:100], "nonce": 0}
    while not digest(block).startswith("0" * DIFFICULTY):
        block["nonce"] += 1
    block["hash"] = digest(block)
    chain.append(block)
    replay(chain)  # reject before saving if anything is wrong
    save(CHAIN_FILE, chain)
    save(MEMPOOL_FILE, pending[100:])
    print(f"Block {block['index']} mined with {len(block['transactions'])} transaction(s)")


def send(wallet, secret_key, to, amount):
    balances, nonces = replay(load(CHAIN_FILE))
    pending = load(MEMPOOL_FILE)
    for tx in pending:
        apply_tx(tx, balances, nonces)
    tx = {"public_key": wallet["public_key"], "to": to, "amount": amount, "fee": FEE,
          "nonce": nonces.get(wallet["address"], 0)}
    tx["signature"] = ML_DSA_65.sign(secret_key, signing_message(tx)).hex()
    apply_tx(tx, balances, nonces)
    save(MEMPOOL_FILE, pending + [tx])


def to_units(text):
    try:
        value = Decimal(text) * COIN
    except InvalidOperation:
        raise ValueError("amount must be a number, e.g. 0.5")
    if not value.is_finite() or value <= 0 or value != int(value):
        raise ValueError("amount must be positive, with at most 8 decimals")
    return int(value)


def main(args):
    if args == ["friend"]:
        password = getpass.getpass("Password for the test friend wallet: ")
        print("Friend address:", create_wallet(password, FRIEND_FILE)["address"])
        return
    if not WALLET_FILE.exists():
        raise SystemExit("No wallet.json. Run quveron_stage2b.py first.")
    wallet = json.loads(WALLET_FILE.read_text())

    if args == ["mine"]:
        mine(wallet["address"])
    elif args[:1] == ["balance"]:
        address = args[1] if len(args) > 1 else wallet["address"]
        balances, _ = replay(load(CHAIN_FILE))
        print(address)
        print(f"Balance: {Decimal(balances.get(address, 0)) / COIN:.8f} QVO (test coin)")
    elif args[:1] == ["send"] and len(args) == 3:
        amount = to_units(args[2])
        try:
            secret_key = unlock_secret_key(wallet, getpass.getpass("Wallet password: "))
        except Exception:
            raise SystemExit("Wrong password.")
        send(wallet, secret_key, args[1], amount)
        print("Transaction waiting. Run 'mine' to confirm it.")
    else:
        print("Commands: mine | balance [address] | send <address> <amount> | friend")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, FileExistsError) as error:
        raise SystemExit(f"Error: {error}")
