@echo off
rem Serves the built site, with the Site maintenance buttons working on this computer.
rem   serve.cmd            this computer only, port 8080
rem   serve.cmd 9000       another port
rem   serve.cmd 8080 lan   other computers on your network can read the site too
rem Run it only on a computer you alone use, and never behind a proxy (see README.md).
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
set "PORT=%~1"
if "%PORT%"=="" set "PORT=8080"
set "LAN="
if /i "%~2"=="lan" set "LAN=lan"
"%PY%" engine\serve.py %PORT% %LAN%
