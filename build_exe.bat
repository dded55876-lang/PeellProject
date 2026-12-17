@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
py -3 -m pip install --upgrade pip
if errorlevel 1 goto error
py -3 -m pip install -r requirements-build.txt
if errorlevel 1 goto error
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name Dota2Helper --collect-all customtkinter --collect-all darkdetect --hidden-import=requests main.py
if errorlevel 1 goto error
echo.
echo ГОТОВО: %CD%\dist\Dota2Helper.exe
pause
exit /b 0
:error
echo Ошибка сборки. Проверь сообщения выше.
pause
exit /b 1
