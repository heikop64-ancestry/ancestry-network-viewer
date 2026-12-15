@echo off
setlocal
cd /d "%~sdp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~sdp0install_windows.ps1"
if errorlevel 1 (
  echo Einrichtung fehlgeschlagen. Beachte die Meldung oben.
  pause
  exit /b 1
)
echo Fertig. Zum Starten jetzt start_windows.bat doppelklicken.
pause
