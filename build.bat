@echo off
setlocal EnableExtensions
title Universal Game Trainer - EXE Builder
cd /d "%~dp0"

echo ==========================================
echo   Universal Game Trainer - EXE Builder
echo ==========================================
echo.

where py >nul 2>nul
if %errorlevel%==0 (
    set "PYTHON=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [ERROR] Python 3 was not found.
        echo Install Python 3.11 or newer from https://www.python.org/downloads/windows/
        echo During installation enable "Add Python to PATH".
        pause
        exit /b 1
    )
    set "PYTHON=python"
)

echo [1/5] Checking Python...
%PYTHON% --version
if errorlevel 1 goto :error

if not exist ".venv\Scripts\python.exe" (
    echo [2/5] Creating virtual environment...
    %PYTHON% -m venv .venv
    if errorlevel 1 goto :error
) else (
    echo [2/5] Virtual environment already exists.
)

echo [3/5] Installing dependencies...
call ".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
call ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo [4/5] Running checks...
call ".venv\Scripts\python.exe" -m compileall -q .
if errorlevel 1 goto :error
call ".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 (
    echo [WARNING] Tests reported a failure. Build cancelled.
    goto :error
)

echo [5/5] Building standalone EXE...
call ".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name UniversalGameTrainer main.py
if errorlevel 1 goto :error

if not exist "dist\UniversalGameTrainer.exe" (
    echo [ERROR] EXE file was not created.
    goto :error
)

echo.
echo ==========================================
echo BUILD SUCCESSFUL
echo EXE: %CD%\dist\UniversalGameTrainer.exe
echo ==========================================
echo.
start "" "%CD%\dist"
pause
exit /b 0

:error
echo.
echo ==========================================
echo BUILD FAILED. Read the error messages above.
echo ==========================================
pause
exit /b 1
