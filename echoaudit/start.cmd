@echo off
setlocal
cd /d "%~dp0"
set "runtime=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%runtime%" (
  "%runtime%" -X utf8 server.py
) else (
  where py >nul 2>&1
  if errorlevel 1 (
    python -X utf8 server.py
  ) else (
    py -3 -X utf8 server.py
  )
)
if errorlevel 1 pause
