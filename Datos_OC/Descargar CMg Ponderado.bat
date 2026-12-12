@echo off
chcp 65001 >nul
rem Serie horaria de costos marginales del SENI y CMET mensual (2026 hasta ayer por defecto).
rem Para otro rango: "Descargar CMg Ponderado.bat" --desde 2025-10-01 --hasta 2026-10-31

if not exist "%~dp0descargar_cmg_ponderado.py" goto sin_programa

python -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>&1
if errorlevel 1 goto sin_python

python -c "import requests, openpyxl" >nul 2>&1
if errorlevel 1 (
    echo Primera vez: instalando requests y openpyxl, espere...
    python -m pip install --quiet --disable-pip-version-check requests openpyxl
    if errorlevel 1 goto sin_librerias
    echo.
)

python "%~dp0descargar_cmg_ponderado.py" %*
set CODIGO=%errorlevel%
goto fin

:sin_programa
echo No se encuentra descargar_cmg_ponderado.py en esta carpeta:
echo     "%~dp0"
set CODIGO=4
goto fin

:sin_python
echo Falta Python 3.8 o superior.
echo 1. Descargue Python de https://www.python.org/downloads/
echo 2. Al instalarlo marque la casilla "Add Python to PATH"
echo 3. Vuelva a abrir este archivo
set CODIGO=2
goto fin

:sin_librerias
echo.
echo No se pudo instalar requests y openpyxl. Ejecute en una terminal:
echo     python -m pip install requests openpyxl
set CODIGO=3

:fin
echo.
pause
exit /b %CODIGO%
