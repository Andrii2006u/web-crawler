@echo off
rem Build WebCrawler.exe on Windows (needs Python 3.12 or newer from python.org)
cd /d "%~dp0"
set "PY="
for %%V in (3.14 3.13 3.12) do if not defined PY (py -%%V -c "pass" >nul 2>nul && set "PY=py -%%V")
if not defined PY (python -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "PY=python")
if not defined PY goto nopython
echo [1/3] Creating virtual environment...
%PY% -m venv .venv
if errorlevel 1 goto fail
echo [2/3] Installing libraries...
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
echo ok> .venv\installed.txt
echo [3/3] Building WebCrawler.exe...
.venv\Scripts\pyinstaller --noconfirm --windowed --onefile --name WebCrawler main.py
if not exist dist\WebCrawler.exe goto fail
echo.
echo DONE: dist\WebCrawler.exe
pause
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
echo ERROR: build failed, see messages above.
pause
exit /b 1
