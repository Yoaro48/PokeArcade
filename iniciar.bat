@echo off
rem Arranca PokeArcade en local: instala lo necesario la primera vez y abre el navegador.
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
    echo Creando el entorno de Python...
    python -m venv .venv || goto error
)

echo Comprobando dependencias...
.venv\Scripts\python -m pip install -q -r requirements.txt || goto error

if not exist data\pokedex.json (
    echo Generando la Pokedex desde PokeAPI...
    .venv\Scripts\python builder\build_pokedex.py || goto error
)

echo.
echo ==============================================
echo   PokeArcade en http://127.0.0.1:8000
echo   Para cerrarlo, pulsa Ctrl+C en esta ventana.
echo ==============================================
echo.
start "" http://127.0.0.1:8000
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000
goto fin

:error
echo.
echo Algo ha fallado. Revisa el mensaje de arriba.

:fin
pause
