@echo off
chcp 65001 >nul
cd /d "%~dp0"
TRL_Engineer.exe --voice-preview
pause