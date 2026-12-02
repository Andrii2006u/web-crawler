@echo off
rem Build WebCrawler.exe on Windows (needs Python 3.12 from python.org)
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3.12") else (set "PY=python")
echo [1/3] Creating virtual environment...
%PY% -m venv .venv
if errorlevel 1 goto fail
echo [2/3] Installing libraries...
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
echo [3/3] Building WebCrawler.exe...
.venv\Scripts\pyinstaller --noconfirm --windowed --onefile --name WebCrawler main.py
if not exist dist\WebCrawler.exe goto fail
echo.
echo DONE: dist\WebCrawler.exe
pause
exit /b 0
:fail
echo.
echo ERROR: build failed, see messages above.
pause
exit /b 1
