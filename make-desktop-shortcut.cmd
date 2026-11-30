@echo off
rem Puts an "AIMS site" shortcut on your desktop. Run it once.
setlocal
set "HERE=%~dp0"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $h=$env:HERE; $l=Join-Path ([Environment]::GetFolderPath('Desktop')) 'AIMS site.lnk'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($l); $s.TargetPath=(Join-Path $h 'start-site.cmd'); $s.WorkingDirectory=$h; $s.IconLocation=(Join-Path $h 'start-site.ico'); $s.Save(); Write-Output ('Shortcut put at ' + $l)"
if errorlevel 1 echo The shortcut could not be made.
pause
