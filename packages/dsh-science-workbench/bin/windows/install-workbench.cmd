@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-workbench.ps1" %*
set "science_install_exit=%ERRORLEVEL%"
if not "%science_install_exit%"=="0" echo Installation did not finish. Reopen this guide to continue.
if "%~1"=="" pause
exit /b %science_install_exit%
