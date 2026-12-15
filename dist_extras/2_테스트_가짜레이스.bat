@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo iRacing 없이 가짜 레이스로 테스트 (10배속). Stream Deck F13으로 음성 질문도 가능
iRacing_Race_Engineer.exe --sim
pause