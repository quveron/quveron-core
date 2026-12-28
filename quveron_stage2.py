"""Quveron prototype, stage 2: ML-DSA wallet with qvo addresses (learning code only)."""
import getpass
import hashlib
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dilithium_py.ml_dsa import ML_DSA_65  # swap here to change the signature library

HRP = "qvo"
VERSION = 1  # address version 1 = ML-DSA-65, leaves room for future algorithms
WALLET_FILE = Path("wallet.json")
CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BECH32M = 0x2BC830A3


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
    """qvo1... = version + SHA3-256(public key) + bech32m checksum."""
    payload = bytes([VERSION]) + hashlib.sha3_256(public_key).digest()
    bits = "".join(f"{b:08b}" for b in payload)
    bits += "0" * (-len(bits) % 5)
    data = [int(bits[i:i + 5], 2) for i in range(0, len(bits), 5)]
    mod = _polymod(_expand(HRP) + data + [0] * 6) ^ BECH32M
    checksum = [(mod >> 5 * (5 - i)) & 31 for i in range(6)]
    return HRP + "1" + "".join(CHARSET[d] for d in data + checksum)


def is_valid_address(address):
    if not address.startswith(HRP + "1"):
        return False
    body = address[len(HRP) + 1:]
    if len(body) < 6 or any(c not in CHARSET for c in body):
        return False
    return _polymod(_expand(HRP) + [CHARSET.index(c) for c in body]) == BECH32M


def _key_from_password(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


def create_wallet(password, path=WALLET_FILE):
    if path.exists():
        raise FileExistsError(f"{path} already exists, refusing to overwrite")
    public_key, secret_key = ML_DSA_65.keygen()
    salt, nonce = os.urandom(16), os.urandom(12)
    encrypted = AESGCM(_key_from_password(password, salt)).encrypt(nonce, secret_key, None)
    wallet = {
        "address": address_from_public_key(public_key),
        "public_key": public_key.hex(),
        "salt": salt.hex(),
        "nonce": nonce.hex(),
        "encrypted_secret_key": encrypted.hex(),
    }
    path.write_text(json.dumps(wallet, indent=2))
    return wallet


def unlock_secret_key(wallet, password):
    key = _key_from_password(password, bytes.fromhex(wallet["salt"]))
    return AESGCM(key).decrypt(
        bytes.fromhex(wallet["nonce"]), bytes.fromhex(wallet["encrypted_secret_key"]), None)


if __name__ == "__main__":
    if WALLET_FILE.exists():
        wallet = json.loads(WALLET_FILE.read_text())
        password = getpass.getpass("Wallet password: ")
    else:
        password = getpass.getpass("New password (typing is hidden): ")
        if len(password) < 8 or password != getpass.getpass("Repeat password: "):
            raise SystemExit("Passwords must match and have at least 8 characters.")
        wallet = create_wallet(password)

    try:
        secret_key = unlock_secret_key(wallet, password)
    except Exception:
        raise SystemExit("Wrong password.")

    print("Address:", wallet["address"])
    print("Address valid?", is_valid_address(wallet["address"]))

    public_key = bytes.fromhex(wallet["public_key"])
    message = b"Send 5 QVO to a friend"
    signature = ML_DSA_65.sign(secret_key, message)
    print(f"Signature size: {len(signature):,} bytes")
    print("Signature valid?", ML_DSA_65.verify(public_key, message, signature))
    print("Valid if message changed?",
          ML_DSA_65.verify(public_key, b"Send 500 QVO to a friend", signature))
