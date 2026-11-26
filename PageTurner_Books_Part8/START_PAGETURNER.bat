@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo PageTurner Books - Updated Project (Steps 141 to 180)
echo ==========================================
where py >nul 2>nul
if %errorlevel%==0 (
  set PYTHON_CMD=py
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python was not found. Install Python 3.11 or newer and enable Add Python to PATH.
    pause
    exit /b 1
  )
  set PYTHON_CMD=python
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating project virtual environment...
  %PYTHON_CMD% -m venv .venv
  if errorlevel 1 goto failed
)
if exist "pageturner.db" (
  if not exist "pageturner-before-steps-141-180.db" (
    copy /y "pageturner.db" "pageturner-before-steps-141-180.db" >nul
    echo Existing database backed up to pageturner-before-steps-141-180.db
  )
)
echo Installing required packages...
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Applying database migrations...
.venv\Scripts\python.exe migrate.py
if errorlevel 1 goto failed
echo Starting PageTurner Books...
echo Open http://127.0.0.1:5000 in your browser.
.venv\Scripts\python.exe app.py
if errorlevel 1 goto failed
goto end
:failed
echo.
echo Startup failed. Read the error above. Do not delete your database or backup.
pause
exit /b 1
:end
pause
endlocal
