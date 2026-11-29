@echo off
REM Lancement de Compression Projects sous Windows.
REM Utilise Python 3.14 installe dans ..\tools\Python314 (wheels compatibles)
REM et ajoute ffmpeg + 7-Zip au PATH pour cette session.

setlocal
set "RACINE=%~dp0"
set "PY=%RACINE%..\tools\Python314\python.exe"

if not exist "%PY%" (
    echo ERREUR : Python 3.14 introuvable : %PY%
    echo Voir le README pour l'installation des dependances.
    pause
    exit /b 1
)

set "PATH=%RACINE%..\tools\ffmpeg\bin;%RACINE%..\tools\7zip;%PATH%"
cd /d "%RACINE%"
"%PY%" mini_desktop.py
if errorlevel 1 pause
endlocal
