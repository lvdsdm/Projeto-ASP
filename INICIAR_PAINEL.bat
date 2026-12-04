@echo off
chcp 65001 >nul
call "%~dp0iniciar.bat" abrir
if errorlevel 1 pause
