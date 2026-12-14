# -*- coding: utf-8 -*-
"""Luhn checksum and PAN-masking utilities for CC Checker.

Pure-Python, offline, dependency-free helpers used by the generation
and validation pipeline. The AES-GCM pack-opener and native bcrypt
fallback have been removed — all card/BIN processing runs locally.
"""
import struct


def fingerprint(nonce, ts, secret):
    """HMAC-SHA256 request authenticator over (nonce, timestamp).

    Retained for API compatibility; the remote sync path that used it
    has been removed."""
    import hashlib
    import hmac
    msg = (nonce + str(ts)).encode()
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def luhn_checksum(number):
    """Luhn check digit for a numeric string (ISO/IEC 7812-1).

    Computes the check digit that, appended to ``number``, makes the
    full sequence pass the mod-10 Luhn check."""
    digits = [int(d) for d in str(number) if d.isdigit()]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d = d * 2
            if d > 9:
                d -= 9
        total += d
    return (10 - total % 10) % 10


def luhn_valid(number):
    """True when the full number (including check digit) passes Luhn."""
    digits = [int(d) for d in str(number) if d.isdigit()]
    if len(digits) < 12:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def mask_pan(number):
    """Mask a PAN for display: first 6 + last 4 digits visible.

    Matches PCI-DSS display guidance for PAN truncation."""
    d = "".join(c for c in str(number) if c.isdigit())
    if len(d) < 10:
        return d
    return d[:6] + "*" * (len(d) - 10) + d[-4:]


__all__ = ["luhn_checksum", "luhn_valid", "mask_pan", "fingerprint"]
