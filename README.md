# Quveron (QVO)
Experimental open-source blockchain. **Design stage: no network or coin exists yet.**

## Goals
- Max supply: 21,000,000 QVO (80% mining, 20% plugin rewards) over 50 years
- No premine, no token sale
- CPU-friendly proof of work, 60-second blocks
- Low fees and community plugins
- Post-quantum signatures (ML-DSA), planned

## Status
- [x] Mini blockchain prototype
- [ ] Two-node test
- [ ] Public testnet

## Disclaimer
This is not an offer to sell anything, nor financial or legal advice.

## Run the prototype (learning code, test coins only)

    python -m pip install -r requirements.txt
    python cli.py wallet                        # create or restore a wallet
    python cli.py friend                        # create a test recipient
    python cli.py mine 2
    python cli.py balance
    python cli.py send <friend_address> 0.5
    python cli.py mine                          # confirm the transaction
    python cli.py balance <friend_address>
    python tests.py                             # run the automated tests

Older step-by-step examples are in `prototypes/`.

See [running on two computers](docs/TWO-COMPUTER-TEST.md).