@echo off
chcp 65001 >nul
title AI 酒馆 · 停止后台服务

echo ╔══════════════════════════════════════════╗
echo ║     AI 酒馆 · 停止后台服务                ║
echo ╚══════════════════════════════════════════╝
echo.

rem 精确停止：按端口 8091 找到监听进程并结束（不会误杀其它 Python 程序）
echo 🔍 查找 8091 端口监听进程...
set "FOUND=0"
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8091" ^| findstr "LISTENING"') do (
  echo   停止进程 PID: %%a
  taskkill /f /pid %%a 2>nul
  set "FOUND=1"
)

if "%FOUND%"=="0" (
  echo   未发现 8091 端口监听进程（可能已停止）
)

timeout /t 2 /nobreak >nul

rem 验证是否停止
curl -s http://127.0.0.1:8091/api/serverinfo >nul 2>&1
if errorlevel 1 (
  echo.
  echo ✅ 后台服务已停止
) else (
  echo.
  echo ⚠️  服务可能仍在运行，请手动在任务管理器结束 pythonw.exe
)
echo.
pause