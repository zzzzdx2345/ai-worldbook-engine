@echo off
chcp 65001 >nul
title AI 互动小说引擎 · 稳定版（关闭此窗口=停止服务）
cd /d "E:\AI互动小说引擎_稳定版"

rem 确保 Ollama 已在运行（没运行就拉起）
tasklist /FI "IMAGENAME eq ollama.exe" | find /I "ollama.exe" >nul || (
  start "" "C:\Users\cxl19\AppData\Local\Programs\Ollama\ollama.exe"
  timeout /t 3 /nobreak >nul
)

rem 独立窗口启动引擎服务（常驻，关掉窗口即停止）
start "AI互动小说引擎-服务(勿关)" cmd /k "D:\python.exe mobile_server.py --engine ollama --port 8090"

rem 等服务起来后自动打开浏览器
timeout /t 4 /nobreak >nul
start "" http://127.0.0.1:8090

echo.
echo  引擎已启动，浏览器应已自动打开： http://127.0.0.1:8090
echo  手机连同一 WiFi，用本窗口“AI互动小说引擎-服务”里显示的局域网地址访问。
echo  默认主力模型 qwen36-35b:iq2；想边打游戏边用可在网页右上角切到 qwen35-9b:q4。
echo.
timeout /t 6 /nobreak >nul
exit
