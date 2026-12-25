@echo off
rem Double-click this file on Windows to set up your studio.
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py
where %PY% >nul 2>nul || (
  echo Python is not installed. Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause & exit /b 1
)
if exist studio.json (echo Your studio is already set up. Checking it:) else (%PY% studio\pipeline.py setup)
echo.
%PY% studio\pipeline.py doctor
echo.
pause
