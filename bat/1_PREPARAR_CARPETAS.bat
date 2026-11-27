@echo off
chcp 65001 >nul
title Informe mensual - Paso 1: preparar carpetas
cd /d "%~dp0"
"%~dp0python\python.exe" "%~dp0app\preparar_carpetas.py" 
if errorlevel 1 pause
