@echo off
cd /d "F:\jaze-invoice-app"
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { Start-Process 'http://127.0.0.1:8000' } else { Start-Process 'http://127.0.0.1:8000'; & 'F:\jaze-invoice-app\.venv\Scripts\python.exe' 'F:\jaze-invoice-app\app.py' }"
