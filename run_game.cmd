@echo off
setlocal
pushd "%~dp0" || exit /b 1

if not exist ".venv\Scripts\python.exe" (
    py -3.13 -m venv ".venv"
    if errorlevel 1 goto :setup_error
)

".venv\Scripts\python.exe" -c "import pico2d.pico2d" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r "game\requirements.txt"
    if errorlevel 1 goto :setup_error
)

".venv\Scripts\python.exe" "game\main.py" %*
if errorlevel 1 goto :game_error
popd
exit /b 0

:setup_error
echo Setup failed. Install Python 3.13 with the Windows launcher and check your connection.
goto :failed

:game_error
echo Dead Route exited with an error. See the message above.

:failed
pause
popd
exit /b 1
