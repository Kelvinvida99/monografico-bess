@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Optimizacion del BESS TIM208 con GAMSPy
echo.
python -c "import gamspy, pandas, openpyxl" 2>nul || (
  echo Falta instalar paquetes. Ejecute primero:  python -m pip install gamspy pandas openpyxl
  pause
  exit /b 1
)
python optimizar_bess_tim208.py %*
if errorlevel 1 (
  echo.
  echo La ejecucion termino con un error. Revise el mensaje anterior.
) else (
  echo.
  echo Resultados en Resultados_GAMSPy_BESS_TIM208.xlsx
)
pause
