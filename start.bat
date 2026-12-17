@echo off
chcp 65001 >nul

title Dota2Helper

cd /d "%~dp0"

echo ====================================
echo          DOTA2HELPER v1.0
echo ====================================
echo.

python --version >nul 2>&1

if errorlevel 1 (
    echo Python не установлен.
    echo Установите Python с python.org
    pause
    exit /b
)

echo Проверка зависимостей...

python -m pip install -r requirements.txt

if errorlevel 1 (
    echo Ошибка установки зависимостей.
    pause
    exit /b
)

echo.
echo Запуск Dota2Helper...
echo.

python main.py

if errorlevel 1 (
    echo.
    echo Произошла ошибка.
    pause
)
