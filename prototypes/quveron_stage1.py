"""Quveron prototype, stage 1: blocks and proof of work (learning code only)."""
import hashlib
import json
import time

DIFFICULTY = 5  # required leading zeros in the hash; higher = harder


def block_hash(block):
    """Fingerprint of a block: every field except the hash itself."""
    content = {k: v for k, v in block.items() if k != "hash"}
    text = json.dumps(content, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def mine_block(index, data, previous_hash):
    """Increase the nonce until the hash meets the difficulty target."""
    block = {
        "index": index,
        "timestamp": int(time.time()),
        "data": data,
        "previous_hash": previous_hash,
        "nonce": 0,
    }
    start = time.time()
    while True:
        digest = block_hash(block)
        if digest.startswith("0" * DIFFICULTY):
            block["hash"] = digest
            print(f"Block {index} mined | nonce {block['nonce']:,} | "
                  f"{time.time() - start:.1f} s\n  {digest}")
            return block
        block["nonce"] += 1


def is_chain_valid(chain):
    """Check content, proof of work and links between blocks."""
    for i, block in enumerate(chain):
        if block["hash"] != block_hash(block):
            return False
        if not block["hash"].startswith("0" * DIFFICULTY):
            return False
        if i > 0 and block["previous_hash"] != chain[i - 1]["hash"]:
            return False
    return True


if __name__ == "__main__":
    chain = [mine_block(0, "Quveron genesis block", "0" * 64)]
    for n in range(1, 4):
        chain.append(mine_block(n, f"Block {n} data", chain[-1]["hash"]))

    print("\nChain valid?", is_chain_valid(chain))

    # Tamper test: change old data
    chain[1]["data"] = "Data changed by an attacker"
    print("Valid after tampering?", is_chain_valid(chain))
