# Quveron Protocol Specification

Version 0.1 (draft for review). Nothing here has been audited. Values marked **[proposed]** are not final.
The words MUST and MUST NOT describe consensus or safety requirements.

## 1. Goals and limits

Goals: fair issuance, post-quantum signatures, mining on ordinary computers, fail-closed rewards.

No system can be proven free of flaws. This design aims to make attacks expensive, visible and limited in damage.

## 2. Invariants

Every node MUST reject any block that breaks one of these:

1. Total issuance never exceeds 21,000,000 QVO.
2. Mining issuance never exceeds 16,800,000 QVO.
3. Plugin issuance never exceeds 4,200,000 QVO, or 84,000 QVO per round.
4. Coins are created only by the block reward and by plugin payouts.
5. No balance is ever negative.
6. A signed message is valid on one network, for one purpose, once.
7. No administrator key can mint, freeze or move coins.

## 3. Units and encoding

- 1 QVO = 100,000,000 units. All amounts are unsigned integers (u64). Floating point MUST NOT be used.
- Arithmetic MUST be checked; overflow makes the block invalid.
- Encoding is canonical binary: fixed field order, little-endian integers, length-prefixed lists. A value has exactly one valid encoding.
- Unknown fields, trailing bytes and unknown versions are rejected.
- Every hash and signature includes a domain tag and the chain ID (the genesis hash), for example `quveron/tx/v1 || chain_id || body`.

## 4. Cryptography

| Use | Algorithm | Size |
|---|---|---|
| Signatures | ML-DSA-65 (FIPS 204) | public key 1,952 B, signature 3,309 B |
| Hashing | SHA3-256 | 32 B |
| Transport key exchange | X25519 + ML-KEM-768 (FIPS 203), hybrid | |
| Transport encryption | ChaCha20-Poly1305 or AES-256-GCM | |
| Proof of work | RandomX **[proposed]** | |
| Wallet file | Argon2id + authenticated encryption | |

- Node identities MUST be authenticated; key exchange alone does not stop impersonation.
- Every key, address and signature carries an algorithm version so it can be replaced.
- Cryptographic code MUST come from maintained libraries, pass the official test vectors and be reviewed. No home-made primitives.

### 4.1 Addresses

`bech32m("qvo", version || SHA3-256(public_key))`, version 1 = ML-DSA-65. Length is 63 characters.

### 4.2 Recovery

24 English BIP-39 words (256 bits), optional passphrase.
`seed = BIP39_seed(words, passphrase)`, `xi = SHA3-256("quveron-mldsa65-v1" || seed)`, key pair = ML-DSA-65 key generation from `xi`.

## 5. Transactions

Fields: version, type, sender address, optional sender public key, nonce, fee, expiry height, payload, signature.

- `nonce` MUST equal the sender's next nonce.
- A transaction is invalid after its expiry height.
- Minimum fee for a transfer: 0.0001 QVO **[proposed]**, scaled by size.
- Types: transfer, plugin registration, voter registration, attestation, vote commit, vote reveal, challenge.

### 5.1 Public key registration (decided)

Each public key is stored in the chain state once. There is no separate registration step.

- If the state holds no key for the sender, the transaction MUST include the public key, and `address(public_key)` MUST equal the sender address.
- If the state already holds the key, the transaction MUST NOT include it, so that every transaction has only one valid form.
- A key is registered when the transaction is applied in a block. Later transactions in the same block may rely on it.
- The signature covers the sender address and all other fields except the signature itself.
- A chain reorganisation MUST also roll back keys registered in the removed blocks. Wallets and nodes then include the key again if needed.
- The state root commits to registered keys.

**Capacity.** A first transfer is about 5.4 KB and later transfers about 3.4 KB. At 100 transfers per 60-second block the chain can still grow by roughly 180 GB per year. Pruning old signatures on non-archive nodes and the block limit remain open.

## 6. Blocks and consensus

Header: version, height, previous hash, timestamp (ms), transaction Merkle root, state root, miner address, target, nonce.

- Target block time: 60 seconds.
- Timestamp MUST be greater than the median of the last 11 blocks and no more than 3 minutes ahead of the node's clock.
- Difficulty adjusts every block from a sliding window, with each step limited. The window and formula MUST be fixed with test vectors before testnet.
- The valid chain with the most total work wins.
- The genesis block is fixed and creates no coins.
- Block size and verification cost have hard limits.

Proof of stake is out of scope for version 1.

## 7. Issuance

### 7.1 Mining

One period is 2,629,800 blocks (5 years). Height 1 starts period 0. Reward per block, in units:

| Period | Reward | Period | Reward |
|---|---|---|---|
| 0 | 79,853,981 | 5 | 61,550,960 |
| 1 | 75,802,621 | 6 | 58,428,197 |
| 2 | 71,956,806 | 7 | 55,463,866 |
| 3 | 68,306,106 | 8 | 52,649,929 |
| 4 | 64,840,623 | 9 | 49,978,756 |

After period 9 the reward is 0. Miners then receive fees only. Rounding leaves slightly less than 16,800,000 QVO.

Issuance is scheduled by block height, not by calendar. There is no yearly quota. "Year" means 525,960 blocks. If blocks arrive faster than 60 seconds, later rewards are reached sooner; difficulty adjustment keeps this drift small. Total supply limits are unaffected.

### 7.2 Plugin rewards

50 rounds of 525,960 blocks each. At the end of a round, at most 100 winners receive exactly 840 QVO each. Unused slots are never minted and do not carry over.

| Months | Phase | Rule |
|---|---|---|
| 1 to 6 | Registration | Plugin ID, source hash, build hash, reward address, deposit **[proposed]** |
| 7 | Security review | Verifiers publish pass or fail with reasons |
| 8 | Vote commit | Hidden ballots |
| 9 | Vote reveal | Ballots opened |
| 10 to 12 | Challenge (90 days) | Evidence of fraud or malware can disqualify |
| End of month 12 | Payout | Minted by consensus rule |

**Voting**

- One verified person, one ballot. One registered wallet per person, holding at least 2 QVO.
- Eligibility is fixed by a snapshot at the start of the commit phase.
- A ballot lists up to 10 different plugins **[proposed]**.
- Commit: `SHA3-256("quveron/vote/v1" || chain_id || round || voter || choices || salt)`, salt of 32 random bytes.
- A ballot not revealed, or not matching its commit, is not counted.
- A plugin needs at least 20 votes **[proposed]** to win.
- Ranking: most votes; ties broken by `SHA3-256(round_end_block_hash || plugin_id)`. Miners have a small influence on this value; a stronger source of randomness is an open item.

Commit and reveal hides choices during voting. It does **not** prevent vote buying, because a voter can prove their choice by sharing the salt.

**Disqualification** needs 5 of 7 verifier signatures and published evidence. A disqualified slot is not refilled.

## 8. Identity verification

- KYC is required only for voting.
- Personal data MUST NOT be stored on chain. The chain stores only wallet, status and expiry.
- Registration needs attestations from 5 of 7 independent verifiers **[proposed]**, including a liveness check.
- Verifiers MUST detect the same person registering twice. How to do this without sharing raw identity data is **not yet solved**.
- Changing wallet: revoke, verify again, wait one full round before voting.
- Verifiers have limited terms. Every attestation and revocation is public.
- Registrations per period are capped, so a compromised group cannot add voters without limit.

If there are not enough active verifiers, or a round's requirements are not met, the round mints nothing (fail closed).

## 9. Networking

- Encrypted, authenticated peer connections.
- Limits on message size, request rate, connections per address range and pending transactions.
- Peer scoring and banning for invalid data.
- Several independent bootstrap nodes; nodes keep diverse outbound peers to resist eclipse attacks.
- Verify headers and proof of work before downloading block bodies.
- Management interfaces listen on localhost only.

## 10. Plugins

- Run as WebAssembly in a sandbox with CPU, memory and storage limits.
- No access to private keys. Signing always needs explicit user approval in the wallet, showing recipient and amount.
- Versions are identified by hash. An update is a new version and needs a new review.
- Plugins cannot change consensus rules.

## 11. Threat model

| Threat | Mitigation | Remaining risk |
|---|---|---|
| Quantum computer forges signatures | ML-DSA-65 | Algorithm or implementation weakness found later |
| Recorded traffic decrypted later | Hybrid key exchange | Weak implementation |
| AI deepfake identities | Liveness, 5 of 7, rate caps | Good fakes, colluding verifiers |
| AI-written malicious plugin | Sandbox, hashes, review, challenge | Review misses it |
| AI-assisted bug finding | Fuzzing, audits, bug bounty | Unknown bugs |
| 51% attack | Total-work rule, RandomX, confirmations | Small networks stay exposed; rented hardware |
| Vote buying | Commit and reveal, one person one ballot | Not prevented |
| Verifier collusion | Terms, public records, caps | A majority can still cheat |
| Network flooding and eclipse | Limits, scoring, diverse peers | Large attackers |
| Stolen recovery words | Passphrase, offline storage | User error |
| Malicious dependency | Pinned versions, reproducible builds, review | Compromised upstream |

AI may assist review. It MUST NOT vote, attest identity or be the only approval for a change.

## 12. Upgrades

There is no hidden upgrade key. A consensus change needs a public proposal, tests, a testnet period and node operators choosing to run the new version. Changes to the invariants in section 2 are out of scope for upgrades.

## 13. Testing and release gates

1. Test vectors shared between the Python reference and the Rust implementation, for rules both implement.
2. Unit, property and fuzz tests for all parsers and consensus code.
3. Multi-node tests: forks, reorganisations, clock errors, malicious peers.
4. Public testnet for at least 6 months.
5. Independent human security audit, with findings fixed.
6. Legal review.
7. Plugin rewards are activated last.

## 14. Open decisions

- Who appoints the first 7 verifiers, and how are they replaced?
- How is duplicate identity detected without exposing personal data?
- Should one developer be limited to one winning slot per round?
- Deposit size for plugin registration, and when is it returned?
- Block capacity limit and signature pruning (section 5.1).
- Maximum reorganisation depth: it limits attacks but can split the network.
- Randomness for tie breaks.
- Who pays for verification and audits?

## 15. Implementation path: Python to Rust

This specification is the source of truth. If code and specification disagree, it is a bug that must be discussed in an Issue.

| Implementation | Role |
|---|---|
| Python (`quveron-core`) | Prototype and reference for experiments. Test coins only. |
| Rust (`quveron-rs`, planned) | Candidate for testnet and, after audits, mainnet. |

The Python prototype differs from this specification: JSON encoding, scrypt instead of the proposed RandomX, no state root or Merkle root, no expiry height, no encrypted transport, no voting or plugin rewards, and it sends the public key in every transaction. Python test chains will not carry over.

Migration stages, each finished only when its tests pass:

1. Freeze encoding, block and transaction formats; publish test vectors.
2. Wallet: same recovery words give the same `qvo` address as in Python.
3. Consensus: validation and issuance match the test vectors.
4. Networking and storage.
5. Mining algorithm chosen after benchmarks of RandomX and VerusHash on real devices.
6. Public testnet.

Proof of stake is a research topic. It is developed on a separate branch and does not enter consensus without its own specification, attack tests and review.

## Reporting security issues

Use private vulnerability reporting in the repository's Security tab.
