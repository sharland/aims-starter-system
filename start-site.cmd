@echo off
setlocal
title AIMS site
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
echo Starting the AIMS site in your browser. Closing this window stops it.
"%PY%" engine\serve.py 8090 --open
if errorlevel 1 pause
