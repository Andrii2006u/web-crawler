@echo off
rem Starts the demo site at http://localhost:8000/index.html (close this window to stop)
cd /d "%~dp0demo-site"
where py >nul 2>nul
if %errorlevel%==0 (py -3.12 -m http.server 8000) else (python -m http.server 8000)
pause
