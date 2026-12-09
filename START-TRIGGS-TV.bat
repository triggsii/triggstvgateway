@echo off
cd /d "%~dp0"
where ffmpeg >nul 2>nul || (echo Install FFmpeg first. & pause & exit /b 1)
start "" http://127.0.0.1:8765
py -3 gateway.py
pause
