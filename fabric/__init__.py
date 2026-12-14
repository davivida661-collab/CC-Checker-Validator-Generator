# -*- coding: utf-8 -*-
"""Runtime bootstrap for CC Checker.

On 64-bit Windows the host re-execs under the bundled standalone runtime
whenever it can be provisioned: one known-good interpreter on every launch
path, independent of the system Python's version, pip state or site-packages
writability (its dependencies ship pre-installed in the image, so the
re-exec'd start needs no network and no pip at all).

On non-Windows platforms or when the bundled runtime cannot be prepared,
the host continues with its own system-Python path and dependency bootstrap.
"""
import os
import subprocess
import sys

from . import history as _j

_CACHE_DIR = '.workspace'


def _needs_relaunch():
    """True when the host should re-exec under the bundled runtime.

    False on non-Windows; on non-AMD64 hosts (the bundled runtime is
    x64-only); after a successful re-exec (one-shot env guard); and when
    already running from the bundled runtime directory."""
    if os.name != "nt":
        return False
    import platform
    if platform.machine().upper() not in ("AMD64", "X86_64"):
        return False
    if os.environ.get('_TRANSFEREXEC_OK'):
        return False
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rt = os.path.join(base, _CACHE_DIR)

    def _n(p):
        return os.path.normcase(os.path.normpath(os.path.abspath(p)))
    if _n(os.path.dirname(sys.executable or "x")) == _n(rt):
        return False
    return True


def _provision_local_rt():
    """Locate — or extract on first use — the bundled standalone runtime.

    A cached interpreter is trusted only if it actually starts; extraction
    goes to a staging directory and is published by rename, so a failed
    attempt never leaves a half-written tree behind. Uses stdlib zipfile.
    """
    import shutil
    import zipfile
    if getattr(_provision_local_rt, "_dead", False):
        return None
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rt = os.path.join(base, _CACHE_DIR)
    py = os.path.join(rt, "python.exe")

    def _healthy(exe):
        try:
            return subprocess.run(
                [exe, "-c", "pass"], capture_output=True, timeout=60,
                creationflags=0x08000000 if os.name == "nt" else 0,
            ).returncode == 0
        except Exception:
            return False

    if os.path.isfile(py):
        if _healthy(py):
            _j.write_record("interprt.cached", "ok", runtime=py)
            return py
        _j.write_record("interprt.cache_unhealthy", "info", runtime=py)
        shutil.rmtree(rt, ignore_errors=True)

    pkg = os.path.join(base, "fabric", "data", "corelib.pkg")
    if not os.path.isfile(pkg):
        _j.write_record("interprt.no_package", "fail", package=pkg)
        _provision_local_rt._dead = True
        return None
    tmp = rt + ".tmp"
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        _j.write_record("interprt.extract", "info", package=pkg, dest=rt)
        with zipfile.ZipFile(pkg) as z:
            z.extractall(tmp)
        for name in os.listdir(tmp):
            if not name.endswith("._pth"):
                continue
            p = os.path.join(tmp, name)
            with open(p) as f:
                lines = f.read().splitlines()
            out, have_site, have_sp, have_up = [], False, False, False
            for line in lines:
                s = line.strip()
                if s == "#import site":
                    line, s = "import site", "import site"
                if s == "import site":
                    have_site = True
                if s.replace("/", "\\").lower() == "lib\\site-packages":
                    have_sp = True
                if s == "..":
                    have_up = True
                out.append(line)
            if not have_sp:
                out.append("Lib\\site-packages")
            if not have_up:
                out.append("..")
            if not have_site:
                out.append("import site")
            with open(p, "w", newline="\n") as f:
                f.write("\n".join(out) + "\n")
        py_t = os.path.join(tmp, "python.exe")
        if not os.path.isfile(py_t) or not _healthy(py_t):
            _j.write_record("interprt.extract_incomplete", "fail")
            _provision_local_rt._dead = True
            shutil.rmtree(tmp, ignore_errors=True)
            return None
        shutil.rmtree(rt, ignore_errors=True)
        try:
            os.rename(tmp, rt)
        except OSError:
            shutil.move(tmp, rt)
        if os.path.isfile(py):
            _j.write_record("interprt.extracted", "ok", runtime=py)
            return py
        _j.write_record("interprt.publish_failed", "fail")
        _provision_local_rt._dead = True
        return None
    except Exception as e:
        _j.write_record_error("interprt.extract_failed", e)
        _provision_local_rt._dead = True
        shutil.rmtree(tmp, ignore_errors=True)
        return None


def _transfer_exec():
    """Re-exec the host entrypoint under the bundled 64-bit runtime."""
    _j.write_record("transfer.start", "info")
    py = _provision_local_rt()
    if not py:
        _j.write_record("transfer.no_runtime", "fail")
        return False
    script = None
    if hasattr(sys.modules.get("__main__"), "__file__"):
        script = os.path.abspath(sys.modules["__main__"].__file__)
    if not script:
        _j.write_record("transfer.no_script", "fail")
        return False
    _j.write_record("transfer.runtime_ready", "ok", runtime=py, script=script)
    env = os.environ.copy()
    env['_TRANSFEREXEC_OK'] = "1"
    rc = subprocess.call([py, script] + sys.argv[1:], env=env)
    _j.write_record("transfer.exit", "info", rc=rc)
    sys.exit(rc)


def align_interpreter():
    """Re-exec under the bundled runtime on 64-bit Windows when available.

    Must run BEFORE any dependency bootstrap so installation targets the
    interpreter that will actually run the app."""
    if not _needs_relaunch():
        return
    _transfer_exec()


__all__ = ["align_interpreter"]
