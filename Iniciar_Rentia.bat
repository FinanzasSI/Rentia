@echo off
setlocal
title Rentia - Ingresos extranjeros y REFIPRES
cd /d "%~dp0refipres_app" || goto :sincarpeta

echo ======================================
echo  Iniciando Rentia...
echo ======================================
echo.

where python >nul 2>&1
if errorlevel 1 goto :sinpython

if not exist ".venv\Scripts\python.exe" (
    echo Primera vez: preparando la app ^(puede tardar 1-2 minutos^)...
    python -m venv .venv
    if errorlevel 1 goto :sinpython
    .venv\Scripts\python.exe -m pip install --quiet --upgrade pip
    .venv\Scripts\python.exe -m pip install --quiet -r requirements.txt
)

if not exist "data\refipres.db" (
    echo Creando la base de datos...
    .venv\Scripts\python.exe db.py
)

echo Abriendo la app en tu navegador...
echo NO cierres esta ventana mientras uses la app.
echo Para salir: cierra esta ventana, o presiona Ctrl+C aqui.
echo.
.venv\Scripts\python.exe -m streamlit run app.py
goto :fin

:sinpython
echo.
echo No se encontro Python en esta computadora.
echo.
echo Para usar esta app necesitas instalar Python 3 ^(gratis, una sola vez^):
echo   1. Ve a https://www.python.org/downloads/
echo   2. Descarga e instala la version mas reciente para Windows.
echo   3. IMPORTANTE: marca la casilla "Add python.exe to PATH" al instalar.
echo   4. Vuelve a hacer doble clic en este archivo.
echo.
pause
goto :fin

:sincarpeta
echo No se encontro la carpeta refipres_app junto a este archivo.
pause

:fin
endlocal
