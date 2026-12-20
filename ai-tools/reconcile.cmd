@echo off
cd /d "%~dp0"
set "runtime=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%runtime%" (
  "%runtime%" -X utf8 reconcile.py %*
) else (
  python -X utf8 reconcile.py %*
)
pause
