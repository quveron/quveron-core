"""Quveron prototype, stage 4: 50-year emission and difficulty adjustment."""
import sys
import time
from pathlib import Path

import quveron_stage3 as s3

BLOCKS_PER_PERIOD = 525_960 * 5   # 5 years of 60-second blocks
# Reward per block for each 5-year period, in units (fixed integers, no floats)
REWARDS = [
    79853981, 75802621, 71956806, 68306106, 64840623,
    61550960, 58428197, 55463866, 52649929, 49978756,
]
TARGET_SECONDS = 60               # as in the whitepaper
WINDOW = 10                       # difficulty looks at the last 10 blocks, every block
MTP_BLOCKS = 11                   # median-time-past length
MAX_FUTURE_MS = 3 * TARGET_SECONDS * 1000
START_TARGET = 2**256 // 16**4
EASIEST_TARGET = 2**256 // 16**3


def block_reward(height):
    period = height // BLOCKS_PER_PERIOD
    return REWARDS[period] if period < len(REWARDS) else 0


def median(values):
    return sorted(values)[len(values) // 2]


def now_ms():
    return int(time.time() * 1000)


def median_time_past(chain):
    return median([b["timestamp"] for b in chain[-MTP_BLOCKS:]]) if chain else 0


def next_target(chain):
    """Sliding window with medians, so one fake timestamp has little effect."""
    if len(chain) <= WINDOW:
        return START_TARGET
    recent = chain[-(WINDOW + 1):]
    times = [b["timestamp"] for b in recent]
    expected = TARGET_SECONDS * 1000 * (WINDOW - 2)
    actual = median(times[-3:]) - median(times[:3])
    actual = min(max(actual, expected // 2), expected * 2)  # limit each step to 2x
    average = sum(int(b["target"], 16) for b in recent[1:]) // WINDOW
    return min(average * actual // expected, EASIEST_TARGET)


def replay(chain):
    """Validate the whole chain and return (balances, nonces)."""
    balances, nonces, previous = {}, {}, "0" * 64
    for index, block in enumerate(chain):
        body = {k: v for k, v in block.items() if k != "hash"}
        target = next_target(chain[:index])
        if (block["index"] != index or block["previous_hash"] != previous
                or int(block["target"], 16) != target
                or block["hash"] != s3.digest(body)
                or int(block["hash"], 16) >= target
                or type(block["timestamp"]) is not int
                or not median_time_past(chain[:index]) < block["timestamp"]
                <= now_ms() + MAX_FUTURE_MS):
            raise ValueError(f"block {index} is invalid")
        for tx in block["transactions"]:
            s3.apply_tx(tx, balances, nonces)
        reward = block_reward(index) + s3.FEE * len(block["transactions"])
        balances[block["miner"]] = balances.get(block["miner"], 0) + reward
        previous = block["hash"]
    return balances, nonces


def mine(miner):
    chain, pending = s3.load(s3.CHAIN_FILE), s3.load(s3.MEMPOOL_FILE)
    replay(chain)
    target = next_target(chain)
    earliest = median_time_past(chain) + 1
    block = {"index": len(chain), "miner": miner, "target": f"{target:064x}",
             "previous_hash": chain[-1]["hash"] if chain else "0" * 64,
             "transactions": pending[:100], "nonce": 0, "timestamp": max(now_ms(), earliest)}
    while int(s3.digest(block), 16) >= target:
        block["nonce"] += 1
        if block["nonce"] % 50_000 == 0:
            block["timestamp"] = max(now_ms(), earliest)
    block["hash"] = s3.digest(block)
    chain.append(block)
    replay(chain)
    s3.save(s3.CHAIN_FILE, chain)
    s3.save(s3.MEMPOOL_FILE, pending[100:])
    print(f"Block {block['index']} mined | difficulty {2**256 // target:,} | "
          f"transactions {len(block['transactions'])}")


def simulate():
    total = 0
    for k, reward in enumerate(REWARDS):
        total += reward * BLOCKS_PER_PERIOD
        print(f"Years {5*k+1:2}-{5*k+5:2} | {reward / s3.COIN:.8f} per block | "
              f"total {total / s3.COIN:,.2f}")
    print("Within 16.8M cap?", total <= 16_800_000 * s3.COIN)


# Reuse stage 3 commands with the new consensus rules and a separate chain
s3.replay, s3.mine = replay, mine
s3.CHAIN_FILE, s3.MEMPOOL_FILE = Path("chain4.json"), Path("mempool4.json")

if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if args == ["simulate"]:
            simulate()
        elif args[:1] == ["mine"] and len(args) == 2:
            wallet = s3.json.loads(s3.WALLET_FILE.read_text())
            for _ in range(int(args[1])):
                mine(wallet["address"])
        else:
            s3.main(args)
    except (ValueError, FileExistsError) as error:
        raise SystemExit(f"Error: {error}")
