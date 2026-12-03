@echo off
cd /d "%~dp0"
where uv >nul 2>&1
if errorlevel 1 (
  echo Instale o uv conforme o README e abra este arquivo novamente.
  pause
  exit /b 1
)
uv run python scripts/start_local.py
if errorlevel 1 pause
