@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title BlackJack bot - install
echo ============================================================
echo   BlackJack bot - installation
echo ============================================================
echo.
set "VENV=%LOCALAPPDATA%\BlackJackBot\venv"
set "VPY=%VENV%\Scripts\python.exe"

rem ---------- 1. Python ----------
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul && set "PY=python"
if defined PY goto have_python

echo [1/3] Python not found - installing Python 3.12 ...
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto python_manual
echo.
echo Python is installed. CLOSE this window and run 1_INSTALL.bat again.
pause
exit /b 0

:have_python
echo [1/3] Python found
if exist "%VPY%" goto have_venv
echo       creating a private environment in %VENV%
%PY% -m venv "%VENV%"
if errorlevel 1 goto venv_fail
:have_venv

rem ---------- 2. libraries ----------
echo [2/3] Installing libraries ...
"%VPY%" -m pip install --upgrade pip --disable-pip-version-check -q
"%VPY%" -m pip install -r requirements.txt --disable-pip-version-check
if errorlevel 1 goto pip_fail

rem ---------- 3. Tesseract OCR ----------
"%VPY%" check_install.py --tesseract-only >nul 2>nul
if not errorlevel 1 goto have_tess
echo [3/3] Installing Tesseract OCR - text recognition ...
echo       Windows may ask for administrator permission - click YES.
winget install -e --id UB-Mannheim.TesseractOCR --accept-package-agreements --accept-source-agreements
"%VPY%" check_install.py --tesseract-only >nul 2>nul
if errorlevel 1 goto tess_manual
:have_tess
echo [3/3] Tesseract found

echo.
echo ------------------------------------------------------------
"%VPY%" check_install.py
echo ------------------------------------------------------------
echo.
echo   DONE. Next step: 2_CALIBRATE.bat
echo.
pause
exit /b 0

:python_manual
echo.
echo Could not install Python automatically.
echo 1. Download Python from https://www.python.org/downloads/
echo 2. In the installer tick "Add python.exe to PATH"
echo 3. Run 1_INSTALL.bat again
pause
exit /b 1

:venv_fail
echo.
echo Could not create the Python environment. Reinstall Python from
echo https://www.python.org/downloads/ and run 1_INSTALL.bat again.
pause
exit /b 1

:pip_fail
echo.
echo Could not download libraries. Check the internet connection and run
echo 1_INSTALL.bat again.
pause
exit /b 1

:tess_manual
echo.
echo Could not install Tesseract automatically.
echo 1. Open https://github.com/UB-Mannheim/tesseract/wiki
echo 2. Download the Windows installer - tesseract-ocr-w64-setup
echo 3. Install with default settings
echo 4. Run 1_INSTALL.bat again
pause
exit /b 1
