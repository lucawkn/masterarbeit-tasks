@echo off
rem Startet die Masterarbeit-Tasks-App (eigenes Fenster, ohne Konsole)
if exist "%~dp0.venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0server.py"
) else (
  start "" pythonw "%~dp0server.py"
)
