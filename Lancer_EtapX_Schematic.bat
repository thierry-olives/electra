@echo off
rem EtapX Schematic : demarre le serveur local et ouvre l'application dans le navigateur.
rem Double-cliquer sur ce fichier. Fermer cette fenetre (ou Ctrl+C) arrete le serveur.
setlocal
cd /d "%~dp0"
set PYTHONPATH=%~dp0
set PORT=8765

where python >nul 2>nul
if errorlevel 1 (
  echo Python est introuvable. Installez Python 3 ^(python.org^) puis relancez ce fichier.
  pause
  exit /b 1
)

echo Demarrage d'EtapX Schematic sur http://localhost:%PORT%/ ...
start "" /b cmd /c "timeout /t 3 /nobreak >nul && start "" http://localhost:%PORT%/"
python -m electra_backend.cli serve --db electra.sqlite --port %PORT%

echo.
echo Le serveur s'est arrete.
pause
