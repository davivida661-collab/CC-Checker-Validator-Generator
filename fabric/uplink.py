# -*- coding: utf-8 -*-
"""BIN/IIN prefix extraction for CC Checker.

The remote HTTPS client used by the (removed) table-pack sync pipeline
has been eliminated. All lookups run offline against the bundled
BIN table.
"""
from . import history as _j


def bin_of(number):
    """Extract the 6/8-digit BIN/IIN prefix from a card number string."""
    d = "".join(c for c in str(number) if c.isdigit())
    return d[:8] if len(d) >= 8 else d[:6]


__all__ = ["bin_of"]
