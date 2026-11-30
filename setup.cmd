@echo off
rem Sets up a private Python environment for the site in this folder. Run once.
setlocal
cd /d "%~dp0"
set "PY="
for %%C in ("py -3.14" "py -3.13" "py -3.12" "py -3.11" "py -3.10" "py -3" "python" "python3") do (
  if not defined PY (
    %%~C -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=%%~C"
  )
)
if not defined PY (
  echo Python 3.10 or later is needed. Install it from python.org, then run this again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r engine\requirements.txt
if errorlevel 1 (
  echo The setup could not finish. Check the message above.
  pause
  exit /b 1
)
echo Ready. Run build.cmd to build the site.
pause
