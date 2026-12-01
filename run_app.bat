@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title DL-KG RG-CDSS - Streamlit Application

if not defined LOCALAPPDATA set "LOCALAPPDATA=%USERPROFILE%\AppData\Local"
set "VENV_DIR=%LOCALAPPDATA%\RGCDSS_ENV"

echo ============================================================
echo   DL-KG / RG-CDSS V13 - Starting Streamlit
echo ============================================================
echo.

if not exist "%VENV_DIR%\Scripts\python.exe" (
  echo The project environment has not been installed yet.
  echo Please run install_requirements.bat first.
  pause
  exit /b 1
)

echo Starting the non-clinical research prototype...
echo Keep this window open while using the application.
echo Local address: http://localhost:8501
echo.

"%VENV_DIR%\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1
if errorlevel 1 (
  echo.
  echo Streamlit stopped with an error. Review the messages above.
  pause
)
exit /b 0
