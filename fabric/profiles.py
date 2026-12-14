# -*- coding: utf-8 -*-
"""Host-environment detection for CC Checker.

Detects platform, interpreter version and architecture so the pipeline
can short-circuit on unsupported runtimes. The remote service origin
and signing-key fields have been removed — all processing is offline.
"""
import ctypes
import platform
import struct
import sys

_SUPPORTED_OS = {"win32", "linux", "darwin"}

_ARCH_MAP = {
    "AMD64": "x64", "x86_64": "x64",
    "x86": "x86", "i686": "x86",
    "ARM64": "arm64", "aarch64": "arm64",
}


def platform_info():
    return {
        "os": sys.platform,
        "arch": platform.machine(),
        "python": platform.python_version(),
        "bits": struct.calcsize("P") * 8,
        "impl": platform.python_implementation(),
    }


def check_version(minimum=(3, 8)):
    return sys.version_info[:2] >= minimum


def arch_label():
    m = platform.machine().upper()
    return _ARCH_MAP.get(m, m.lower())


def is_supported():
    return sys.platform in _SUPPORTED_OS


def sys_table():
    """No-op native ABI binding table.

    The native memory/thread primitives used by the (removed) materializer
    are no longer required. Returns None on all platforms."""
    return None


def default_brand():
    """Default card brand (visa) for template-based generation."""
    return "visa"


def brand_lengths():
    """Accepted PAN lengths per major brand."""
    return {
        "visa": [16],
        "mastercard": [16],
        "amex": [15],
        "discover": [16],
        "diners": [14],
        "jcb": [16],
        "unionpay": [16, 17, 18, 19],
        "maestro": [12, 13, 14, 15, 16, 17, 18, 19],
    }


__all__ = [
    "platform_info", "check_version", "arch_label", "is_supported",
    "sys_table", "default_brand", "brand_lengths",
]
