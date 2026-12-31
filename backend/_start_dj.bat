@echo off
chcp 65001 >nul
cd /d %~dp0
echo === 启动 Django（8000）===
call .venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000 --noreload
pause
