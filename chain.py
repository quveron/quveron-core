"""Quveron consensus rules (learning code, test coins only)."""
import hashlib
import json
import time

from wallet import ML_DSA_65, address_from_public_key, is_valid_address

COIN = 100_000_000
FEE = COIN // 10_000
MAX_TRANSACTIONS = 100
BLOCKS_PER_PERIOD = 525_960 * 5  # 5 years of 60-second blocks
# Reward per block for each 5-year period, in units (integers only)
REWARDS = [79853981, 75802621, 71956806, 68306106, 64840623,
           61550960, 58428197, 55463866, 52649929, 49978756]
TARGET_SECONDS = 60
WINDOW = 10
MTP_BLOCKS = 11
MAX_FUTURE_MS = 3 * TARGET_SECONDS * 1000
START_TARGET = 2**256 // 2000
EASIEST_TARGET = 2**256 // 256
SCRYPT_N = 1024  # 1 MiB of memory per hash

BLOCK_FIELDS = {"index", "previous_hash", "timestamp", "miner", "target",
                "transactions", "nonce", "hash"}
TX_FIELDS = {"public_key", "to", "amount", "fee", "nonce", "signature"}


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def pow_hash(block):
    """Memory-hard hash of the block (without its 'hash' field)."""
    body = encode({k: v for k, v in block.items() if k != "hash"})
    return hashlib.scrypt(body, salt=b"quveron-pow-v1", n=SCRYPT_N,
                          r=8, p=1, dklen=32).hex()


# Fixed genesis block: every node starts from exactly this block, with no coins
GENESIS = {"index": 0, "previous_hash": "0" * 64, "timestamp": 1_798_416_000_000,
           "miner": None, "target": "0" * 64, "transactions": [], "nonce": 0,
           "message": "Quveron testnet genesis"}
GENESIS["hash"] = hashlib.sha3_256(encode(GENESIS)).hexdigest()


def block_reward(height):
    period = (height - 1) // BLOCKS_PER_PERIOD
    return REWARDS[period] if height > 0 and period < len(REWARDS) else 0


def signing_message(tx):
    fields = {k: tx[k] for k in ("public_key", "to", "amount", "fee", "nonce")}
    return GENESIS["hash"].encode() + encode(fields)  # tied to this chain


def apply_tx(tx, balances, nonces):
    if not isinstance(tx, dict) or set(tx) != TX_FIELDS:
        raise ValueError("bad transaction fields")
    public_key = bytes.fromhex(tx["public_key"])
    if len(public_key) != 1952:
        raise ValueError("bad public key")
    sender = address_from_public_key(public_key)
    if (type(tx["amount"]) is not int or tx["amount"] <= 0
            or type(tx["fee"]) is not int or tx["fee"] != FEE):
        raise ValueError("bad amount or fee")
    if not is_valid_address(tx["to"]):
        raise ValueError("bad recipient address")
    if type(tx["nonce"]) is not int or tx["nonce"] != nonces.get(sender, 0):
        raise ValueError("bad nonce")
    if not ML_DSA_65.verify(public_key, signing_message(tx),
                            bytes.fromhex(tx["signature"])):
        raise ValueError("bad signature")
    cost = tx["amount"] + tx["fee"]
    if balances.get(sender, 0) < cost:
        raise ValueError("insufficient balance")
    balances[sender] -= cost
    balances[tx["to"]] = balances.get(tx["to"], 0) + tx["amount"]
    nonces[sender] = tx["nonce"] + 1


def median(values):
    return sorted(values)[len(values) // 2]


def now_ms():
    return int(time.time() * 1000)


def median_time_past(chain):
    return median([b["timestamp"] for b in chain[-MTP_BLOCKS:]])


def next_target(chain):
    mined = chain[1:]  # the fixed genesis time must not affect difficulty
    if len(mined) <= WINDOW:
        return START_TARGET
    recent = mined[-(WINDOW + 1):]
    times = [b["timestamp"] for b in recent]
    expected = TARGET_SECONDS * 1000 * (WINDOW - 2)
    actual = median(times[-3:]) - median(times[:3])
    actual = min(max(actual, expected // 2), expected * 2)
    average = sum(int(b["target"], 16) for b in recent[1:]) // WINDOW
    return min(average * actual // expected, EASIEST_TARGET)


def check_block(block, chain, balances, nonces):
    """Validate one block on top of chain and apply it to balances."""
    if not isinstance(block, dict) or set(block) != BLOCK_FIELDS:
        raise ValueError("bad block fields")
    txs = block["transactions"]
    if not isinstance(txs, list) or len(txs) > MAX_TRANSACTIONS:
        raise ValueError("too many transactions")
    if not is_valid_address(block["miner"]):
        raise ValueError("bad miner address")
    target = next_target(chain)
    if (block["index"] != len(chain) or block["previous_hash"] != chain[-1]["hash"]
            or block["target"] != f"{target:064x}"
            or type(block["nonce"]) is not int
            or type(block["timestamp"]) is not int
            or not median_time_past(chain) < block["timestamp"] <= now_ms() + MAX_FUTURE_MS):
        raise ValueError("bad block header")
    if block["hash"] != pow_hash(block) or int(block["hash"], 16) >= target:
        raise ValueError("bad proof of work")
    for tx in txs:
        apply_tx(tx, balances, nonces)
    reward = block_reward(block["index"]) + FEE * len(txs)
    balances[block["miner"]] = balances.get(block["miner"], 0) + reward


def chain_work(chain):
    """Total expected hashes; the valid chain with the most work wins."""
    return sum(2**256 // (int(b["target"], 16) + 1) for b in chain[1:])


def replay(chain):
    """Validate the whole chain and return (balances, nonces)."""
    if not chain or chain[0] != GENESIS:
        raise ValueError("wrong genesis block")
    balances, nonces = {}, {}
    try:
        for i in range(1, len(chain)):
            check_block(chain[i], chain[:i], balances, nonces)
    except (KeyError, TypeError) as error:
        raise ValueError(f"malformed data: {error}")
    return balances, nonces


def mine_block(chain, pending, miner, stop=lambda: False):
    """Return a new block, or None if stop() asks to give up.
    Invalid pending transactions are skipped."""
    balances, nonces = replay(chain)
    txs = []
    for tx in pending:
        trial_b, trial_n = dict(balances), dict(nonces)
        try:
            apply_tx(tx, trial_b, trial_n)
        except (ValueError, KeyError, TypeError):
            continue
        balances, nonces = trial_b, trial_n
        txs.append(tx)
        if len(txs) == MAX_TRANSACTIONS:
            break
    if not is_valid_address(miner):
        raise ValueError("bad miner address")
    target = next_target(chain)
    earliest = median_time_past(chain) + 1
    block = {"index": len(chain), "previous_hash": chain[-1]["hash"], "miner": miner,
             "target": f"{target:064x}", "transactions": txs, "nonce": 0,
             "timestamp": max(now_ms(), earliest)}
    while True:
        block["hash"] = pow_hash(block)
        if int(block["hash"], 16) < target:
            return block
        block["nonce"] += 1
        if block["nonce"] % 100 == 0 and stop():
            return None
        if block["nonce"] % 500 == 0:
            block["timestamp"] = max(now_ms(), earliest)
