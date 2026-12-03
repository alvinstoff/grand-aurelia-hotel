@echo off
title Grand Aurelia Hotel Management System
cd /d "%~dp0"

echo ============================================================
echo   Grand Aurelia Hotel Management System - Starting Server
echo ============================================================
echo.

if exist "venv\Scripts\python.exe" (
    set "PY_CMD=venv\Scripts\python.exe"
) else (
    set "PY_CMD=python"
)

echo Checking database migrations...
"%PY_CMD%" manage.py migrate --noinput

echo.
echo Launching Grand Aurelia at http://127.0.0.1:8000/
echo Keep this window open while using the site. Press Ctrl+C to stop.
echo.

start "" "http://127.0.0.1:8000/"
"%PY_CMD%" manage.py runserver 127.0.0.1:8000

pause
