# -*- coding: utf-8 -*-
"""CC Checker GUI entry point.

Launches the modern graphical interface.  For the CLI version run
``python main.py``.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _ensure_console():
    """Attach a console on Windows when launched without one."""
    if os.name != "nt":
        return
    try:
        import ctypes
        if ctypes.windll.kernel32.GetConsoleWindow():
            return
        if not ctypes.windll.kernel32.AllocConsole():
            return
        ctypes.windll.kernel32.SetConsoleCP(65001)
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        _in = open("CONIN$", "r", encoding="utf-8", errors="replace")
        _out = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        sys.__stdin__ = sys.stdin = _in
        sys.__stdout__ = sys.stdout = _out
        sys.__stderr__ = sys.stderr = _out
    except Exception:
        pass


def _utf8_stdio():
    for name in ("stdin", "stdout", "stderr",
                 "__stdin__", "__stdout__", "__stderr__"):
        stream = getattr(sys, name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_ensure_console()
_utf8_stdio()

from fabric import align_interpreter
align_interpreter()

_PROBES = ['rich', 'cryptography', 'requests', 'yaml', 'tabulate', 'customtkinter']


def _missing_probes():
    import importlib.util
    missing = []
    for name in _PROBES:
        try:
            if importlib.util.find_spec(name) is None:
                missing.append(name)
        except Exception:
            missing.append(name)
    return missing


def _install_deps():
    import subprocess
    base = os.path.dirname(os.path.abspath(__file__))
    req = os.path.join(base, "requirements.txt")
    wheels = os.path.join(base, "fabric", "data", "wheels")
    attempts = []
    if os.path.isdir(wheels):
        attempts.append(["--no-index", "--find-links", wheels])
    attempts.append([])
    for extra in attempts:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q",
             "--disable-pip-version-check", "--no-input"] + extra + ["-r", req],
            capture_output=True)
        if r.returncode == 0:
            return True
    return False


if _missing_probes():
    print("  Installing dependencies, please wait...", flush=True)
    if not _install_deps():
        print("  Failed to install dependencies. Run: pip install -r requirements.txt")
        sys.exit(1)

from gui.app import run

if __name__ == "__main__":
    try:
        run()
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.exit(1)
