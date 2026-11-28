@echo off
chcp 65001 >nul
title AI 酒馆 · 电脑端（远程模式）
cd /d "%~dp0.."

echo ╔══════════════════════════════════════════╗
echo ║     AI 酒馆 · 电脑端（远程模式）          ║
echo ╚══════════════════════════════════════════╝
echo.

rem 检查 Python
where python >nul 2>&1
if errorlevel 1 (
  echo ❌ 未检测到 Python，请先安装 Python 3
  echo    下载地址：https://www.python.org/downloads/
  pause
  exit /b 1
)

rem 检查 Ollama 是否运行
echo 🔍 检测 Ollama 服务...
curl -s http://127.0.0.1:11434/api/tags >nul 2>&1
if errorlevel 1 (
  echo ⚠️  Ollama 未运行，尝试启动...
  where ollama >nul 2>&1
  if errorlevel 1 (
    echo ❌ 未检测到 Ollama，请先安装并启动 Ollama
    echo    下载地址：https://ollama.com/
    echo    安装后运行：ollama serve
    pause
    exit /b 1
  )
  start /min ollama serve
  timeout /t 3 /nobreak >nul
)

rem 列出可用模型
echo ✅ Ollama 已运行
echo.
echo 📦 可用模型：
curl -s http://127.0.0.1:11434/api/tags | python -c "import sys,json; [print('   - '+m['name']) for m in json.load(sys.stdin).get('models',[])]" 2>nul
echo.

rem 设置密码
set /p "PWD=设置访问密码（直接回车则不设密码）: "
echo.

rem 启动服务
echo 🚀 启动 AI 酒馆服务端...
echo    电脑访问：http://127.0.0.1:8091
echo    手机访问：以服务端启动后打印的「手机访问」地址为准（更准）
echo.
echo 💡 提示：
echo    - 电脑浏览器打开上面的地址，点「手机连接」可显示二维码
echo    - 手机扫码即可连接（手机和电脑需在同一个WiFi）
echo    - 按 Ctrl+C 停止服务
echo.
echo ════════════════════════════════════════════
echo.

if "%PWD%"=="" (
  python mobile_server.py --engine ollama --data "%~dp0..\data" --host 0.0.0.0 --port 8091
) else (
  python mobile_server.py --engine ollama --data "%~dp0..\data" --host 0.0.0.0 --port 8091 --password "%PWD%"
)

pause