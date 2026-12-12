@echo off
chcp 65001 >nul
rem Registros horarios de energia de Edeeste (OC), 2024 a 2026. Pide usuario y clave; no los guarda.
rem Otro rango:  "Descargar Registros Horarios.bat" --desde 2025-10 --hasta 2026-10
python -c "import requests, openpyxl" >nul 2>&1
if errorlevel 1 python -m pip install --quiet --disable-pip-version-check requests openpyxl
python "%~dp0descargar_registros_horarios.py" %*
echo.
pause
