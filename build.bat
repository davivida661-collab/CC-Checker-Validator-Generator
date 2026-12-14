@echo off
chcp 65001 >nul <nul
cd /d "%~dp0"
echo.
echo   ============================================
echo    CC Checker — Build Executable (Windows)
echo   ============================================
echo.

rem Install build tools if missing
python -m pip install --upgrade pyinstaller >nul 2>&1

echo   [1/3] Installing dependencies...
python -m pip install -q -r requirements.txt
if errorlevel 1 (
    echo   Failed to install dependencies.
    pause
    exit /b 1
)

echo   [2/3] Building executable with PyInstaller...
python -m PyInstaller --clean --noconfirm CCChecker.spec
if errorlevel 1 (
    echo   Build failed.
    pause
    exit /b 1
)

echo   [3/3] Done!
echo.
echo   Executable: dist\CCChecker.exe
echo.
pause
