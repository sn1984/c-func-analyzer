@echo off
rem usage: cfa.bat analyze <source dir> -o <output dir>
set PYTHONUTF8=1
python "%~dp0cfa_main.py" %*
