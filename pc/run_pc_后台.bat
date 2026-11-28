@echo off
chcp 65001 >nul
title AI 酒馆 · 电脑端后台服务
cd /d "%~dp0.."

echo ╔══════════════════════════════════════════╗
echo ║     AI 酒馆 · 电脑端后台常驻模式          ║
echo ╚══════════════════════════════════════════╝
echo.

rem 检查是否已经在运行（直接探测服务端口，最可靠）
curl -s http://127.0.0.1:8091/api/serverinfo >nul 2>&1
if not errorlevel 1 (
  echo ⚠️  服务已在运行
  echo.
  echo    电脑：http://127.0.0.1:8091
  echo    手机：打开 App 扫码连接，或浏览器访问 http://电脑IP:8091
  echo.
  echo 如需停止，请运行 stop_pc.bat
  pause
  exit /b 0
)

rem 检查 Python
where pythonw >nul 2>&1
if errorlevel 1 (
  echo ❌ 未检测到 pythonw（Python 无窗口模式）
  echo    请先安装 Python 3，安装时勾选 "Add to PATH"
  pause
  exit /b 1
)

rem 检查 Ollama
curl -s http://127.0.0.1:11434/api/tags >nul 2>&1
if errorlevel 1 (
  echo ⚠️  Ollama 未运行，尝试启动...
  where ollama >nul 2>&1
  if errorlevel 1 (
    echo ❌ 未检测到 Ollama，请先安装并启动 Ollama
    pause
    exit /b 1
  )
  start /min ollama serve
  timeout /t 3 /nobreak >nul
)

rem 设置密码（可选）
set /p "PWD=设置访问密码（直接回车则不设密码）: "

rem 后台启动（用 pythonw，不显示窗口）
echo.
echo 🚀 正在后台启动服务...
if "%PWD%"=="" (
  start "" pythonw mobile_server.py --engine ollama --data "%~dp0..\data" --host 0.0.0.0 --port 8091
) else (
  start "" pythonw mobile_server.py --engine ollama --data "%~dp0..\data" --host 0.0.0.0 --port 8091 --password "%PWD%"
)

rem 等待启动
timeout /t 3 /nobreak >nul

rem 验证是否启动成功
curl -s http://127.0.0.1:8091/api/serverinfo >nul 2>&1
if errorlevel 1 (
  echo ⚠️  服务可能启动失败，请检查端口是否被占用
  echo    可以运行 run_pc.bat（前台模式）查看错误信息
) else (
  echo ✅ 服务已在后台启动！
)

echo.
echo ════════════════════════════════════════════
echo 📱 访问方式：
echo    电脑浏览器：http://127.0.0.1:8091
echo    手机：打开 App 扫码连接，或浏览器访问 http://电脑IP:8091
echo.
echo 💡 提示：
echo    - 服务已在后台运行，关闭此窗口不影响
echo    - 手机第一次连接后，以后打开 App 会自动连接
echo    - 如需停止服务，运行 stop_pc.bat
echo    - 如需设置开机自启，运行 开机自启_设置.bat
echo ════════════════════════════════════════════
echo.
pause