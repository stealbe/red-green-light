@echo off
rem Double-click to start the RLGL control panel. Flags can be added when run from a terminal:
rem   start.cmd --serial COM7
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 (
    echo.
    echo The panel did not start. Read the message above.
    pause
)
