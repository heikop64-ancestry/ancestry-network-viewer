@echo off
setlocal
set "APP_DIR=%~sdp0"
cd /d "%APP_DIR%"
set "QT_PLUGIN=%APP_DIR%.venv\Lib\site-packages\PySide6\plugins\platforms\qoffscreen.dll"
if not "%QT_PLUGIN:~259,1%"=="" (
  echo Der Programmordner liegt zu tief verschachtelt. Bitte in einen kurzen Ordner wie C:\AhnenNetz entpacken.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Bitte zuerst install_windows.bat ausfuehren.
  pause
  exit /b 1
)
if exist "%ProgramFiles%\Graphviz\bin\dot.exe" set "PATH=%ProgramFiles%\Graphviz\bin;%PATH%"
if exist ".tools\graphviz\bin\dot.exe" set "PATH=%APP_DIR%.tools\graphviz\bin;%PATH%"
"%APP_DIR%.venv\Scripts\python.exe" "%APP_DIR%main.py"
if errorlevel 1 (
  echo Start fehlgeschlagen. Bitte install_windows.bat erneut ausfuehren.
  pause
  exit /b 1
)
