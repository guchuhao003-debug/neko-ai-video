@echo off
cd /d D:\ai-code\neko-ai-video\backend
D:\ai-code\neko-ai-video\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 >> server.background.log 2>&1