@echo off
setlocal
cd /d "%~dp0.."
set "PYTHONUTF8=1"
set "D2VPY=python"
if exist ".venv\Scripts\python.exe" set "D2VPY=.venv\Scripts\python.exe"
"%D2VPY%" studio\server.py --port 18793 --home build\studio-093
if errorlevel 1 pause
