@echo off
setlocal
pushd "%~dp0"
if not exist .env (
 copy settings.example .env >nul
 start /wait notepad.exe .env
 echo Save your settings in Notepad before continuing.
 pause
)
if not exist .venv\Scripts\python.exe (
 py -3.12 -m venv .venv || py -3 -m venv .venv || python -m venv .venv
)
if not exist .venv\Scripts\python.exe goto fail
.venv\Scripts\python.exe -c "import aiohttp" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
set OPEN_BROWSER=1
.venv\Scripts\python.exe app.py
goto end
:fail
echo Check Python 3.12 installation and internet access.
:end
pause
popd
