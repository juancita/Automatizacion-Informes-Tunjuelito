@echo off
chcp 65001 >nul
title Informe mensual - Clave de Gemini
cd /d "%~dp0"
"%~dp0python\python.exe" "%~dp0app\clave.py" --cambiar
if errorlevel 1 pause
