@echo off
rem Run Web crawler from source on Windows. Needs Python 3.12 or newer (python.org).
rem First start installs libraries (needs internet, about 1 minute).
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto venv_ready
set "PY="
for %%V in (3.14 3.13 3.12) do if not defined PY (py -%%V -c "pass" >nul 2>nul && set "PY=py -%%V")
if not defined PY (python -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "PY=python")
if not defined PY goto nopython
echo [1/2] Creating virtual environment...
%PY% -m venv .venv
if errorlevel 1 goto fail
:venv_ready
if exist .venv\installed.txt goto run
echo [2/2] Installing libraries...
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo ok> .venv\installed.txt
:run
echo Starting Web crawler...
.venv\Scripts\python main.py
if errorlevel 1 goto fail
exit /b 0
:nopython
echo.
echo Python 3.12 or newer was not found.
echo Install it from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH") and run this file again.
pause
exit /b 1
:fail
echo.
echo ERROR, see messages above.
pause
exit /b 1
