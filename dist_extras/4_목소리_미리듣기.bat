@echo off
chcp 65001 >nul
cd /d "%~dp0"
iRacing_Race_Engineer.exe --voice-preview
pause