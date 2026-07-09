@echo off
title College Admission Agent — AdmitBot
cd /d "%~dp0"

echo ================================================
echo  College Admission Agent — AdmitBot
echo  Powered by IBM watsonx.ai + ChromaDB
echo ================================================
echo.
echo Starting server on http://localhost:5000
echo Press Ctrl+C to stop.
echo.

REM Always use the Python 3.11 installation directly (full path)
REM This avoids accidentally using Python 3.14 (MS Store) which lacks required packages
"C:\Users\Admin\AppData\Local\Programs\Python\Python311\python.exe" app.py

pause
