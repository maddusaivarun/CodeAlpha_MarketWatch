@echo off
pushd "%~dp0"
if not exist .venv\Scripts\python.exe (
 echo Run Start.cmd first to set up Python.
) else (
 .venv\Scripts\python.exe test_telegram.py
)
pause
popd
