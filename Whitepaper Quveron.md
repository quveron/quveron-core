# Quveron: A Community-Built Blockchain

Whitepaper · Version 0.1 (design draft) · December 2026 · Proposed ticker: QVO

**Status:** this document describes a proposed design. No network or coin exists yet, and nothing has been audited.

## Abstract

Quveron is a proposed open blockchain with a maximum supply of 21,000,000 coins, low transaction fees, mining suited to ordinary computers, and a plugin ecosystem built by its community. There is no premine and no coin sale.

## 1. Motivation

Many projects allocate large shares to founders and early backers before ordinary users can take part, and mining often requires costly specialised hardware. Quveron aims to distribute coins through open work: securing the network or building plugins that the community selects.

## 2. Design Principles

- **Fair issuance.** No premine, presale or privileged minting key.
- **Open participation.** Anyone may run a node and mine.
- **Transparency.** Source code is open to inspection.
- **Market pricing.** No guarantee of value or return.
- **Scope.** The coin is not designed to replace legal tender.

## 3. Architecture

| Layer | Function |
| --- | --- |
| Consensus | Proof of work, automatic difficulty adjustment, 60-second target block time |
| Execution | Smart contracts for applications and plugins |
| Exchange | Protocol-level DEX (later phase) |
| Ecosystem | SDK, API, sandbox and plugin catalogue |

Proof of stake is a research topic. If adopted, its rewards will come from transaction fees only.

## 4. Network and Addresses

Nodes run on geographically distributed computers, with entry nodes that help new peers find the network. Solo miners run full nodes, and the official wallet is designed to mine and run a node together. Wallet addresses begin with `qvo`, are derived from a hash of the public key, and include a checksum.

## 5. Coin Economics

| Allocation | Coins | Share |
| --- | --- | --- |
| Mining | 16,800,000 | 80% |
| Plugin rewards | 4,200,000 | 20% |
| Maximum supply | 21,000,000 | 100% |

Annual mining issuance in five-year period k is:

```latex
E_k = 420000 \times q^{\,k-1}, \quad q \approx 0.94927, \quad k = 1, \dots, 10
```

Issuance falls by about 5.07% every five years and ends after year 50.

| Years | Coins per year | Coins per block | Cumulative |
| --- | --- | --- | --- |
| 1–5 | 420,000 | 0.7985 | 2,100,000 |
| 6–10 | 398,691 | 0.7580 | 4,093,457 |
| 11–15 | 378,464 | 0.7196 | 5,985,777 |
| 16–20 | 359,263 | 0.6831 | 7,782,091 |
| 21–25 | 341,036 | 0.6484 | 9,487,270 |
| 26–30 | 323,733 | 0.6155 | 11,105,937 |
| 31–35 | 307,309 | 0.5843 | 12,642,482 |
| 36–40 | 291,718 | 0.5546 | 14,101,071 |
| 41–45 | 276,918 | 0.5265 | 15,485,659 |
| 46–50 | 262,868 | 0.4998 | 16,800,000 |

## 6. Transaction Fees

The proposed minimum fee for a simple transfer is about 0.0001 QVO. Smart contracts pay according to computational load. Fees rise under congestion and go to those who secure the network.

## 7. Plugin Rewards

Each year 84,000 coins are available to 100 winners, 840 coins each, for 50 years (5,000 winning slots). Plugins must pass a security review and have real users. Self-voting and vote buying are prohibited. Unused rewards remain locked, so circulating supply may stay below 21 million.

## 8. Governance

One person, one vote. KYC is required only for voting. A person may hold many wallets but register only one, holding at least 2 coins.

- The KYC provider must prevent duplicate registration.
- Changing the registered wallet requires renewed KYC and a waiting period.
- Personal data is never stored on the blockchain.

Proposed: the supply cap and issuance schedule cannot be changed by vote.

## 9. Exchange and Liquidity

Anyone may add or withdraw liquidity. The first version uses an automated market maker. The first provider sets the initial ratio, and trading moves the price afterwards. Assets from other networks require a bridge, which carries high risk and will be built last.

## 10. Security

Post-quantum ML-DSA signatures (NIST FIPS 204) are planned and must be tested before mainnet. They improve resistance to quantum attacks but are not an absolute guarantee. Initial review will use AI assistance, analysis tools, fuzzing, a public testnet and community review. An audit by human experts is recommended before the coin carries real value.

## 11. Roadmap

| Phase | Deliverable |
| --- | --- |
| 1 | Two to three node prototype: mining and transfers |
| 2 | Issuance rules and wallet |
| 3 | Public testnet and developer resources |
| 4 | Testing of post-quantum signatures, voting, plugins and DEX |
| 5 | Audit, legal review and mainnet |
| 6 | Plugin ecosystem growth |

## 12. Funding

Audit, KYC and legal costs are intended to be met by community-managed donations, once the required permits are obtained. Donations carry no coins or voting rights.

## 13. Risks

- A small network is vulnerable to 51% attacks.
- Flaws in core code, smart contracts or bridges can cause loss of assets.
- The coin may have no liquidity or value.
- After year 50, miners depend on transaction fees alone.
- Regulatory changes may restrict use or operation.

## Disclaimer

This document is technical information. It is not an offer to sell, nor financial or legal advice. The design may change.
