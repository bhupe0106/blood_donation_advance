"""Minimal RFC 6238 TOTP implementation (stdlib only) for privileged accounts."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time


def generate_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _code(secret: str, counter: int, digits: int = 6) -> str:
    padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10**digits)).zfill(digits)


def current_code(secret: str) -> str:
    return _code(secret, int(time.time()) // 30)


def verify_code(secret: str, code: str, window: int = 1) -> bool:
    if not secret or not code or not code.isdigit():
        return False
    counter = int(time.time()) // 30
    code = code.strip()
    for offset in range(-window, window + 1):
        if hmac.compare_digest(_code(secret, counter + offset), code):
            return True
    return False


def provisioning_uri(secret: str, email: str, issuer: str = "LifeLink AI") -> str:
    label = f"{issuer}:{email}"
    return (
        f"otpauth://totp/{label}?secret={secret}&issuer={issuer.replace(' ', '%20')}"
        "&algorithm=SHA1&digits=6&period=30"
    )
