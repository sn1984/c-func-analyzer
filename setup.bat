@echo off
rem cfa setup (Python 3.10+ required)
cd /d %~dp0
python --version || (echo Python not found. Please install Python 3.10 or later. & exit /b 1)
echo [1] Installing from PyPI...
python -m pip install -r requirements.txt && goto ok
echo [2] Installing offline from bundled wheels folder...
python -m pip install --no-index --find-links wheels tree-sitter tree-sitter-c && goto ok
echo Install failed.
exit /b 1
:ok
echo.
echo Setup done. Try: cfa.bat analyze samples\diag_sample -o out\sample
