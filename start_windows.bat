@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Bitte zuerst install_windows.bat ausfuehren.
  pause
  exit /b 1
)
if exist "%ProgramFiles%\Graphviz\bin\dot.exe" set "PATH=%ProgramFiles%\Graphviz\bin;%PATH%"
if exist ".tools\graphviz\bin\dot.exe" set "PATH=%~dp0.tools\graphviz\bin;%PATH%"
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
  echo Start fehlgeschlagen. Bitte install_windows.bat erneut ausfuehren.
  pause
  exit /b 1
)
