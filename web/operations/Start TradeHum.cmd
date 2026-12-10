@echo off
setlocal
title TradeHum Windows worker setup
set "WorkerPython="
for /f "tokens=2,*" %%A in ('%SystemRoot%\System32\reg.exe query "HKLM\SOFTWARE\Python\PythonCore\3.13\InstallPath" /v ExecutablePath /reg:64 2^>nul') do if "%%A"=="REG_SZ" set "WorkerPython=%%B"
if not defined WorkerPython (
    echo Install Python 3.13 x64 for all users, then run setup again.
    pause
    exit /b 1
)
"%WorkerPython%" -I "%~dp0worker_download.py"
set "SetupExit=%errorlevel%"
pause
exit /b %SetupExit%
