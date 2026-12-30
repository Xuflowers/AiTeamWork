@echo off
chcp 65001 >nul
cd /d %~dp0
echo === 启动 Chroma 向量库服务（127.0.0.1:8002）===
echo 注意：Django 与 mcp_server.py 都要连这个服务，先启动本窗口再启动其它两个。
call .venv\Scripts\chroma.exe run --path data\chroma --host 127.0.0.1 --port 8002
pause
