"""RFC 6238 TOTP MFA utilities for privileged users (no external secret dependencies)."""

import base64
import hashlib
import hmac
import os
import struct
import time
from urllib.parse import quote


def generate_totp_secret(length: int = 20) -> str:
    return base64.b32encode(os.urandom(length)).decode("ascii").rstrip("=")


def _normalize_b32(secret: str) -> bytes:
    cleaned = secret.strip().replace(" ", "").upper()
    pad = (-len(cleaned)) % 8
    return base64.b32decode(cleaned + ("=" * pad), casefold=True)


def compute_totp(secret: str, for_time: int = None, interval: int = 30, digits: int = 6) -> str:
    ts = int(time.time() if for_time is None else for_time)
    counter = ts // interval
    key = _normalize_b32(secret)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (
        10**digits
    )
    return str(code_int).zfill(digits)


def verify_totp(secret: str, code: str, window: int = 1, interval: int = 30) -> bool:
    if not code or not code.isdigit():
        return False
    now = int(time.time())
    for step in range(-window, window + 1):
        expected = compute_totp(secret, for_time=now + (step * interval), interval=interval)
        if hmac.compare_digest(expected, code.strip()):
            return True
    return False


def build_otpauth_uri(username: str, secret: str, issuer: str = "Ragnar Security HRMS") -> str:
    label = quote(f"{issuer}:{username}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&digits=6&period=30"
