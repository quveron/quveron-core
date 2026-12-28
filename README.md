# Quveron (QVO)
Experimental open-source blockchain. **Design stage: no network or coin exists yet.**

## Goals
- Max supply: 21,000,000 QVO (80% mining, 20% plugin rewards) over 50 years
- No premine, no token sale
- CPU-friendly proof of work, 60-second blocks
- Low fees and community plugins
- Post-quantum signatures (ML-DSA), planned

## Status
- [ ] Mini blockchain prototype
- [ ] Two-node test
- [ ] Public testnet

## Disclaimer
This is not an offer to sell anything, nor financial or legal advice.

## Run the prototype (learning code, test coins only)

    python -m pip install -r requirements.txt
    python quveron_stage2b.py              # create or restore a wallet
    python quveron_stage3.py friend        # create a test recipient
    python quveron_stage3.py mine
    python quveron_stage3.py balance
    python quveron_stage3.py send <friend_address> 0.5
    python quveron_stage3.py mine          # confirm the transaction
    python quveron_stage3.py balance <friend_address>

Optional: `python quveron_stage1.py` demonstrates proof of work on its own.
`quveron_stage2.py` is a shared module used by the later stages.
