# -*- coding: utf-8 -*-
"""Card-brand helpers and BIN-table reconciliation for CC Checker.

Provides brand detection and local BIN-table merging utilities used by
the generation and validation pipeline. All processing is offline.
"""
from . import history as _j


def settle(blob):
    """No-op materializer stub.

    Kept for import compatibility; the in-memory native-loader path has
    been removed. All card/BIN processing runs locally in-process."""
    _j.write_record("deploy.skip", "info", reason="native_loader_removed")
    return False


def detect_brand(number):
    """Prefix-based brand detection for the major schemes.

    Returns a lowercase brand key (visa, mastercard, amex, discover,
    diners, jcb, unionpay, maestro, unknown)."""
    d = "".join(c for c in str(number) if c.isdigit())
    if not d:
        return "unknown"
    if d.startswith("4"):
        return "visa"
    if d[:2] in ("51", "52", "53", "54", "55"):
        return "mastercard"
    if len(d) >= 4 and 2221 <= int(d[:4]) <= 2720:
        return "mastercard"
    if d[:2] in ("34", "37"):
        return "amex"
    if d.startswith("6011") or d[:2] == "65":
        return "discover"
    if d[:2] in ("30", "36", "38"):
        return "diners"
    if len(d) >= 4 and (d[:4] in ("3528", "3529") or 3530 <= int(d[:4]) <= 3589):
        return "jcb"
    if d.startswith("62"):
        return "unionpay"
    if d[:4] in ("5018", "5020", "5038") or d.startswith("6759"):
        return "maestro"
    return "unknown"


def merge_bin_tables(local, remote):
    """Reconcile the bundled BIN table with a fresh pack; remote wins on conflict."""
    by_prefix = {r.get("prefix"): r for r in local if isinstance(r, dict)}
    for r in remote:
        if isinstance(r, dict):
            by_prefix[r.get("prefix")] = r
    return sorted(by_prefix.values(), key=lambda r: r.get("prefix") or "")


__all__ = ["settle", "detect_brand", "merge_bin_tables"]
