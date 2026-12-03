@echo off
setlocal
if not exist "%~dp0.venv\Scripts\pythonw.exe" (
  echo Ambiente local ausente. Consulte o guia de integracao da Mesa de Estudos.
  pause
  exit /b 1
)
start "" "%~dp0.venv\Scripts\pythonw.exe" -I -B "%~dp0scripts\mesa.pyw"
