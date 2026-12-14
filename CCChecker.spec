# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for CC Checker GUI.

Build with:  pyinstaller CCChecker.spec
Produces a single-file executable in dist/.
"""
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# customtkinter ships theme JSON assets that must be bundled.
datas = collect_data_files("customtkinter")

# Include the fabric package data (wheels, corelib.pkg) for the runtime path.
import os
_base = os.path.abspath(".")
if os.path.isdir(os.path.join(_base, "fabric", "data")):
    datas.append((os.path.join(_base, "fabric", "data"), "fabric/data"))

hiddenimports = [
    "customtkinter",
    "PIL",
    "PIL.Image",
    "PIL.ImageTk",
] + collect_submodules("customtkinter")

a = Analysis(
    ["gui_app.py"],
    pathex=[_base],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="CCChecker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # GUI app — no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
