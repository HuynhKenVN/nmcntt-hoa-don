@echo off
rem Mo app doc hoa don bang Python trong .venv (bam dup file nay)
cd /d "%~dp0"
if not exist "..\.venv\Scripts\pythonw.exe" (
  echo Khong tim thay ..\.venv - hay tao lai moi truong Python trong thu muc NMCNTT.
  pause
  exit /b 1
)
start "" "..\.venv\Scripts\pythonw.exe" app.py
