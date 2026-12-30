@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
  echo Install Python 3.12 from python.org, then run again.
  pause
  exit /b 1
)
py -3.12 -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe prepare_tts.py
if errorlevel 1 goto fail
.venv\Scripts\python.exe app.py --prepare vi zh es fr --voice
if errorlevel 1 goto fail
echo Setup complete. Starting local app...
.venv\Scripts\python.exe app.py
exit /b 0
:fail
echo Check Python 3.12 and Internet. Building voice from source requires Git, Rust and MSVC.
pause
exit /b 1
