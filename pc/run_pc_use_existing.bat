@echo off
chcp 65001 >nul
rem AI 酒馆 移动版 · 电脑端（远程模式）
rem 说明：数据已改为「多书库」结构(data\books)，苏霓/世界书已内置在「玄渊大陆」书库中。
rem 旧版 E:\AI_Tavern\data 是平铺结构，与新版不兼容，此脚本现在与 run_pc.bat 一致。
cd /d "%~dp0.."

set "DATA_DIR=%~dp0..\data"
set /p "PWD=设置访问密码（直接回车则不设密码）: "

if "%PWD%"=="" (
  python mobile_server.py --engine ollama --data "%DATA_DIR%" --port 8090
) else (
  python mobile_server.py --engine ollama --data "%DATA_DIR%" --port 8090 --password "%PWD%"
)
pause