@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title DL-KG RG-CDSS - Install Requirements

echo ============================================================
echo   DL-KG / RG-CDSS V13 - Environment Setup
echo ============================================================
echo.

if not exist "requirements.txt" (
  echo ERROR: requirements.txt was not found.
  echo Extract the complete ZIP and run this file from the software folder.
  pause
  exit /b 1
)

rem Keep the virtual environment OUTSIDE the potentially deeply nested project path.
rem This prevents Streamlit's deeply nested package files from exceeding Windows path limits.
if not defined LOCALAPPDATA set "LOCALAPPDATA=%USERPROFILE%\AppData\Local"
set "VENV_DIR=%LOCALAPPDATA%\RGCDSS_ENV"
set "PIP_CACHE_DIR=%LOCALAPPDATA%\RGCDSS_PIP_CACHE"
if not exist "%LOCALAPPDATA%" mkdir "%LOCALAPPDATA%" >nul 2>nul
if not exist "%PIP_CACHE_DIR%" mkdir "%PIP_CACHE_DIR%" >nul 2>nul

rem Use short temporary paths as well.
set "TEMP=%LOCALAPPDATA%\Temp"
set "TMP=%LOCALAPPDATA%\Temp"
if not exist "%TEMP%" mkdir "%TEMP%" >nul 2>nul
set "PIP_DISABLE_PIP_VERSION_CHECK=1"

set "PY_LAUNCHER="
where py >nul 2>nul
if not errorlevel 1 (
  set "PY_LAUNCHER=py -3"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo ERROR: Python was not found.
    echo Install Python 3.10 or newer and enable "Add Python to PATH".
    pause
    exit /b 1
  )
  set "PY_LAUNCHER=python"
)

echo Checking Python version...
%PY_LAUNCHER% -c "import sys; print(sys.version); raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
  echo ERROR: Python 3.10 or newer is required.
  pause
  exit /b 1
)

if not exist "%VENV_DIR%\Scripts\python.exe" (
  echo.
  echo Creating the virtual environment in:
  echo   %VENV_DIR%
  %PY_LAUNCHER% -m venv "%VENV_DIR%"
  if errorlevel 1 (
    echo ERROR: Could not create the virtual environment.
    pause
    exit /b 1
  )
) else (
  echo Reusing the existing environment:
  echo   %VENV_DIR%
)

echo.
echo Upgrading pip...
"%VENV_DIR%\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
  echo ERROR: pip upgrade failed. Check your internet connection.
  pause
  exit /b 1
)

echo.
echo Installing project requirements...
"%VENV_DIR%\Scripts\python.exe" -m pip install --no-cache-dir -r requirements.txt
if errorlevel 1 (
  echo.
  echo ERROR: Dependency installation failed.
  echo.
  echo This installer uses a short environment path to reduce Windows MAX_PATH issues.
  echo If the error still mentions a long path, enable Windows long paths:
  echo   1. Open Windows Settings or Local Group Policy / Registry as administrator.
  echo   2. Enable Win32 long paths (LongPathsEnabled = 1).
  echo   3. Restart Windows and run this installer again.
  echo.
  echo You can also extract the project to a short folder such as C:\RGCDSS\V13.
  pause
  exit /b 1
)

echo.
echo Installation completed successfully.
echo Environment:
echo   %VENV_DIR%
echo.
echo You can now double-click run_app.bat.
pause
exit /b 0
