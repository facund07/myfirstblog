@echo off
cd /d "%~dp0"
title BlackJack bot - hints (no key presses)
set "VPY=%LOCALAPPDATA%\BlackJackBot\venv\Scripts\python.exe"
if not exist "%VPY%" goto noinstall
"%VPY%" bot.py --hints
echo.
pause
exit /b 0
:noinstall
echo Run 1_INSTALL.bat first.
pause
exit /b 1
