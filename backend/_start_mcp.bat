@echo off
chcp 65001 >nul
cd /d %~dp0
echo === 启动 MCP 诗词工具服务（127.0.0.1:8100/mcp）===
echo 注意：先启动本窗口，再启动 Django，AI 对话才拿得到工具。
call .venv\Scripts\python.exe mcp_server.py
pause
