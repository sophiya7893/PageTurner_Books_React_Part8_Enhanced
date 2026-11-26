@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo        PageTurner Books - React Store
echo ==========================================
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 or newer and enable Add Python to PATH.
  pause
  exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo Node.js and npm were not found. Install Node.js LTS, then reopen this window.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  python -m venv .venv
  if errorlevel 1 goto failed
)
echo Installing Python requirements...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
if not exist "react_store\node_modules" (
  echo Installing React dependencies. This requires an internet connection on first run...
  pushd react_store
  call npm install
  if errorlevel 1 (popd & goto failed)
  popd
)
echo Building the React application...
pushd react_store
call npm run build
if errorlevel 1 (popd & goto failed)
popd
echo Starting Flask. Open http://127.0.0.1:5000/react-store
.venv\Scripts\python.exe app.py
 goto end
:failed
echo.
echo Setup did not finish. Read SETUP_REACT_WINDOWS.md for troubleshooting.
pause
:end
endlocal
