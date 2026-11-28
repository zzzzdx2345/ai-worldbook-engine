@echo off
chcp 65001 >nul
title AI 酒馆 · 开机自启设置

echo ╔══════════════════════════════════════════╗
echo ║     AI 酒馆 · 开机自启设置                ║
echo ╚══════════════════════════════════════════╝
echo.
echo 选择操作：
echo   [1] 设置开机自启（推荐：后台模式）
echo   [2] 取消开机自启
echo   [3] 查看当前状态
echo   [0] 退出
echo.
set /p "choice=请选择 [0-3]: "

if "%choice%"=="1" goto :enable
if "%choice%"=="2" goto :disable
if "%choice%"=="3" goto :status
goto :end

:enable
echo.
echo 🚀 正在设置开机自启...
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "TARGET=%~dp0run_pc_后台.bat"

rem 创建快捷方式
powershell -Command "$ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut('%STARTUP%\AI酒馆.lnk'); $sc.TargetPath = '%TARGET%'; $sc.WorkingDirectory = '%~dp0..'; $sc.WindowStyle = 7; $sc.Save()"

if exist "%STARTUP%\AI酒馆.lnk" (
  echo ✅ 开机自启已设置！
  echo    快捷方式位置：%STARTUP%\AI酒馆.lnk
  echo.
  echo 💡 下次开机时，AI 酒馆会自动在后台启动
  echo    手机打开 App 即可自动连接
) else (
  echo ❌ 设置失败，请手动创建快捷方式到启动文件夹
)
goto :end

:disable
echo.
echo 🛑 正在取消开机自启...
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
if exist "%STARTUP%\AI酒馆.lnk" (
  del "%STARTUP%\AI酒馆.lnk"
  echo ✅ 开机自启已取消
) else (
  echo ℹ️  未检测到开机自启项
)
goto :end

:status
echo.
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
if exist "%STARTUP%\AI酒馆.lnk" (
  echo ✅ 开机自启：已启用
  echo    快捷方式：%STARTUP%\AI酒馆.lnk
) else (
  echo ❌ 开机自启：未启用
)
goto :end

:end
echo.
pause
