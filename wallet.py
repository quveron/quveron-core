"""Quveron wallet: ML-DSA keys, qvo addresses, 24-word recovery (learning code)."""
import getpass
import hashlib
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dilithium_py.ml_dsa import ML_DSA_65
from mnemonic import Mnemonic

HRP, VERSION = "qvo", 1
CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BECH32M = 0x2BC830A3
ADDRESS_LENGTH = 63
WALLET_FILE = Path("wallet.json")
words = Mnemonic("english")


def _polymod(values):
    gen = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for value in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ value
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def _expand(hrp):
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]


def address_from_public_key(public_key):
    payload = bytes([VERSION]) + hashlib.sha3_256(public_key).digest()
    bits = "".join(f"{b:08b}" for b in payload)
    bits += "0" * (-len(bits) % 5)
    data = [int(bits[i:i + 5], 2) for i in range(0, len(bits), 5)]
    mod = _polymod(_expand(HRP) + data + [0] * 6) ^ BECH32M
    data += [(mod >> 5 * (5 - i)) & 31 for i in range(6)]
    return HRP + "1" + "".join(CHARSET[d] for d in data)


def is_valid_address(address):
    """Check prefix, length, characters, checksum and version."""
    if (not isinstance(address, str) or len(address) != ADDRESS_LENGTH
            or not address.startswith(HRP + "1")
            or any(c not in CHARSET for c in address[4:])):
        return False
    data = [CHARSET.index(c) for c in address[4:]]
    bits = "".join(f"{d:05b}" for d in data[:-6])
    return (_polymod(_expand(HRP) + data) == BECH32M
            and int(bits[:8], 2) == VERSION and set(bits[264:]) <= {"0"})


def keys_from_phrase(phrase, passphrase=""):
    seed = Mnemonic.to_seed(phrase, passphrase)
    return ML_DSA_65.key_derive(hashlib.sha3_256(b"quveron-mldsa65-v1" + seed).digest())


def _password_key(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


def save_wallet(public_key, secret_key, password, path=WALLET_FILE):
    if path.exists():
        raise FileExistsError(f"{path} already exists, refusing to overwrite")
    salt, nonce = os.urandom(16), os.urandom(12)
    wallet = {
        "address": address_from_public_key(public_key),
        "public_key": public_key.hex(),
        "salt": salt.hex(),
        "nonce": nonce.hex(),
        "encrypted_secret_key": AESGCM(_password_key(password, salt)).encrypt(
            nonce, secret_key, None).hex(),
    }
    path.write_text(json.dumps(wallet, indent=2))
    return wallet


def unlock_secret_key(wallet, password):
    key = _password_key(password, bytes.fromhex(wallet["salt"]))
    return AESGCM(key).decrypt(bytes.fromhex(wallet["nonce"]),
                               bytes.fromhex(wallet["encrypted_secret_key"]), None)


def ask_new_password():
    password = getpass.getpass("New wallet password (hidden): ")
    if len(password) < 8 or password != getpass.getpass("Repeat password: "):
        raise ValueError("passwords must match and have at least 8 characters")
    return password


def interactive():
    choice = input("1) Create wallet  2) Restore wallet\nChoose: ").strip()
    if choice not in ("1", "2"):
        raise ValueError("unknown choice")
    if WALLET_FILE.exists():
        raise ValueError("wallet.json already exists, rename it first")
    if choice == "1":
        phrase = words.generate(strength=256)
    else:
        phrase = " ".join(input("Enter your 24 words: ").lower().split())
        if len(phrase.split()) != 24 or not words.check(phrase):
            raise ValueError("invalid recovery phrase")
    passphrase = ""
    if input("Use an extra passphrase? [y/N]: ").strip().lower() == "y":
        passphrase = getpass.getpass("Passphrase (hidden): ")
        if not passphrase or passphrase != getpass.getpass("Repeat passphrase: "):
            raise ValueError("passphrases are empty or do not match")
    public_key, secret_key = keys_from_phrase(phrase, passphrase)
    if choice == "2":
        print("Restored address:", address_from_public_key(public_key))
        if input("Is this your address? [y/N]: ").strip().lower() != "y":
            raise ValueError("nothing saved")
    wallet = save_wallet(public_key, secret_key, ask_new_password())
    if choice == "1":
        print("\nWRITE THESE 24 WORDS ON PAPER. They are shown only once.\n")
        for i, word in enumerate(phrase.split(), 1):
            print(f"{i:2}. {word}")
    print("\nAddress:", wallet["address"])
