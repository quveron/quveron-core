"""Quveron prototype, stage 2b: 24-word recovery phrase (learning code only)."""
import getpass
import hashlib
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from mnemonic import Mnemonic

from quveron_stage2 import (ML_DSA_65, WALLET_FILE, _key_from_password,
                            address_from_public_key, unlock_secret_key)

words = Mnemonic("english")


def keys_from_phrase(phrase, passphrase=""):
    """Same words + same passphrase always give the same keys."""
    seed = Mnemonic.to_seed(phrase, passphrase)
    xi = hashlib.sha3_256(b"quveron-mldsa65-v1" + seed).digest()
    return ML_DSA_65.key_derive(xi)


def save_wallet(public_key, secret_key, password):
    salt, nonce = os.urandom(16), os.urandom(12)
    encrypted = AESGCM(_key_from_password(password, salt)).encrypt(nonce, secret_key, None)
    wallet = {
        "address": address_from_public_key(public_key),
        "public_key": public_key.hex(),
        "salt": salt.hex(),
        "nonce": nonce.hex(),
        "encrypted_secret_key": encrypted.hex(),
    }
    WALLET_FILE.write_text(json.dumps(wallet, indent=2))
    return wallet


def new_password():
    password = getpass.getpass("New wallet password (hidden): ")
    if len(password) < 8 or password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords must match and have at least 8 characters.")
    return password


def ask_passphrase():
    """Off by default: a mistyped passphrase silently gives a different wallet."""
    answer = input("Use an extra passphrase? Most users should say no [y/N]: ")
    if answer.strip().lower() != "y":
        print("No passphrase. Only the 24 words are needed to restore.")
        return ""
    first = getpass.getpass("Passphrase (hidden, type it, do not paste): ")
    if not first or first != getpass.getpass("Repeat passphrase: "):
        raise SystemExit("Passphrases are empty or do not match.")
    print("IMPORTANT: restoring needs the 24 words AND this passphrase.")
    return first


def main():
    print("1) Create wallet  2) Restore wallet  3) Show address")
    choice = input("Choose: ").strip()

    if choice == "3":
        if not WALLET_FILE.exists():
            raise SystemExit("No wallet yet.")
        wallet = json.loads(WALLET_FILE.read_text())
        try:
            unlock_secret_key(wallet, getpass.getpass("Wallet password: "))
        except Exception:
            raise SystemExit("Wrong password.")
        print("Address:", wallet["address"])
        return

    if choice not in ("1", "2"):
        raise SystemExit("Unknown choice.")
    if WALLET_FILE.exists():
        raise SystemExit("wallet.json already exists. Rename or move it first.")

    if choice == "1":
        phrase = words.generate(strength=256)  # 24 words
    else:
        phrase = " ".join(input("Enter your 24 words: ").lower().split())
        if len(phrase.split()) != 24 or not words.check(phrase):
            raise SystemExit("Invalid recovery phrase.")

    public_key, secret_key = keys_from_phrase(phrase, ask_passphrase())
    if choice == "2":
        print("Restored address:", address_from_public_key(public_key))
        if input("Is this your address? [y/N]: ").strip().lower() != "y":
            raise SystemExit("Nothing saved. Check the words and passphrase.")
    wallet = save_wallet(public_key, secret_key, new_password())

    if choice == "1":
        print("\nWRITE THESE 24 WORDS ON PAPER, in order. They are shown only once.\n")
        for i, word in enumerate(phrase.split(), 1):
            print(f"{i:2}. {word}")
    print("\nAddress:", wallet["address"])


if __name__ == "__main__":
    main()
