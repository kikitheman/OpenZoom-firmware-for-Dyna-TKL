# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks that a release's checksum file was signed with the project's release key (docs/signing.md).

The key is not on GitHub, so someone who can change a release there cannot make the app accept their own firmware.
RSA PKCS#1 v1.5 with SHA-256, as `openssl dgst -sha256 -sign` writes it; only verification, standard library only.
"""
import hashlib

from . import release_key

EXPONENT = 65537
_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")      # the DigestInfo header of a SHA-256 hash


def required() -> bool:
    return bool(release_key.MODULUS)


def verify(data: bytes, signature: bytes, modulus_hex: str) -> bool:
    n = int(modulus_hex, 16)
    size = (n.bit_length() + 7) // 8
    s = int.from_bytes(signature, "big")
    if size < 256 or len(signature) != size or s >= n:
        return False
    tail = _SHA256 + hashlib.sha256(data).digest()
    # the whole block is built and compared, so there is nothing to parse and nothing to get wrong about padding
    return pow(s, EXPONENT, n).to_bytes(size, "big") == b"\x00\x01" + b"\xff" * (size - len(tail) - 3) + b"\x00" + tail
