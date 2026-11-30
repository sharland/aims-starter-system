@echo off
rem Builds the site into the site folder. Extra options are passed on, for example: build.cmd --handover
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
"%PY%" engine\build.py %*
if errorlevel 1 (
  echo.
  echo The build did not finish. If Python or its packages are missing, run setup.cmd first.
)
if "%~1"=="" pause
