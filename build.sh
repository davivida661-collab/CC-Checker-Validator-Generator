#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo ""
echo "  ============================================"
echo "   CC Checker — Build Executable (Linux/macOS)"
echo "  ============================================"
echo ""

echo "  [1/3] Installing build tools..."
python3 -m pip install --upgrade pyinstaller -q 2>/dev/null || true

echo "  [2/3] Installing dependencies..."
python3 -m pip install -q -r requirements.txt

echo "  [3/3] Building executable with PyInstaller..."
python3 -m PyInstaller --clean --noconfirm CCChecker.spec

echo ""
echo "  Done! Executable: dist/CCChecker"
echo ""
