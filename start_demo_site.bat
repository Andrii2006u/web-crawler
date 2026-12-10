@echo off
rem Starts the demo site at http://localhost:8000/index.html (close this window to stop)
cd /d "%~dp0demo-site"
set "PY="
for %%V in (3.14 3.13 3.12) do if not defined PY (py -%%V -c "pass" >nul 2>nul && set "PY=py -%%V")
if not defined PY (python -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "PY=python")
if not defined PY goto nopython
echo Demo site: http://localhost:8000/index.html
echo Close this window to stop the site.
start "" /b powershell -NoProfile -Command "Start-Sleep 2; Start-Process 'http://localhost:8000/index.html'"
%PY% -m http.server 8000 --bind 127.0.0.1
pause
exit /b 0
:nopython
echo.
echo Python 3.12 or newer was not found.
echo Install it from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH") and run this file again.
pause
exit /b 1
