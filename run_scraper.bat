@echo off
cd /d "%~dp0"

echo Activando entorno virtual...
call ".venv\Scripts\activate.bat"

echo Ejecutando scrapers\scraper_gis.py...
python "scrapers\scraper_gis.py"

echo.
echo Proceso finalizado. Presiona una tecla para salir.
pause >nul