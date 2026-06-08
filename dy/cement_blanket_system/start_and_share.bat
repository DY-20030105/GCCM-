@echo off
chcp 65001 >nul
title 水泥毯数据库系统 — 一键启动+分享

echo ============================================
echo   水泥毯产品-地质-案例综合数据库系统
echo   Cement Blanket Integrated Database
echo ============================================
echo.

:: 检查数据库
if not exist "database\cement_blanket.db" (
    echo [1/3] 数据库未初始化，正在导入...
    python import_excel.py
    echo.
)

:: 检查 cloudflared
where cloudflared >nul 2>&1
if %errorlevel% equ 0 (
    set TUNNEL=cloudflared
    echo [✓] 检测到 cloudflared — 将生成公网链接
) else (
    echo [!] 未检测到 cloudflared，仅局域网分享
    echo     安装方法: winget install Cloudflare.cloudflared
    set TUNNEL=none
)
echo.

:: 获取局域网IP
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    set LAN_IP=%%a
    goto :found_ip
)
:found_ip
set LAN_IP=%LAN_IP: =%
echo [2/3] 局域网地址: http://%LAN_IP%:8501
echo.

:: 启动 Streamlit（后台）
echo [3/3] 启动系统...
start "Streamlit" /B python -m streamlit run app.py --server.port 8501 --server.address 0.0.0.0 --server.headless true --server.enableCORS false --server.enableXsrfProtection false

:: 等待启动
timeout /t 5 /nobreak >nul

echo ============================================
echo   ✅ 系统已启动！
echo.
echo   📍 本机访问: http://localhost:8501
echo   📡 局域网:   http://%LAN_IP%:8501
echo ============================================
echo.

:: 如果 cloudflared 可用，提示启动隧道
if "%TUNNEL%"=="cloudflared" (
    echo 是否启动公网隧道？其他人无需安装任何东西即可访问。
    choice /c YN /m "启动 Cloudflare Tunnel (Y/N)"
    if errorlevel 2 goto :skip_tunnel
    if errorlevel 1 goto :start_tunnel
)

:start_tunnel
echo.
echo 正在启动 Cloudflare Tunnel...
echo 首次运行会弹出浏览器要求登录（免费注册即可）
echo.
cloudflared tunnel --url http://localhost:8501
goto :end

:skip_tunnel
echo.
echo 跳过公网隧道。如需公网访问，请手动运行:
echo   cloudflared tunnel --url http://localhost:8501
goto :end

:end
echo.
echo 按任意键退出...
pause >nul
