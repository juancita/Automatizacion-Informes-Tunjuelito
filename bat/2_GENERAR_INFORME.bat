@echo off
chcp 65001 >nul
title Informe mensual - Paso 2: generar informe
cd /d "%~dp0"
"%~dp0python\python.exe" "%~dp0app\generar_informe.py" %*
if errorlevel 1 pause
