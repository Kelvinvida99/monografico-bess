@echo off
chcp 65001 >nul
rem Descarga del servicio ServiceExtended del OC. Pide usuario y clave al ejecutar; no los guarda.
rem Para un punto de medida:  "Descargar OC Extended.bat" --punto CODIGO
python -c "import requests" >nul 2>&1
if errorlevel 1 python -m pip install --quiet --disable-pip-version-check requests
python "%~dp0descargar_oc_extended.py" %*
echo.
pause
