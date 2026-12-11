@echo off
chcp 65001 >nul
cd /d %~dp0
echo === 启动 Vite ===
call npm.cmd run dev
pause
