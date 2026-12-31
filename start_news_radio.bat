@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在啟動 AI × 台灣 重點聽新聞電台...
start "" http://127.0.0.1:8787
python server.py
pause
