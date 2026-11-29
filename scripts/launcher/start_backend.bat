@echo off
setlocal
title CareerSync AI - Backend API (Port 8000)

:: Resolve project root directory
set "LAUNCHER_DIR=%~dp0"
pushd "%LAUNCHER_DIR%..\..\backend"

echo ======================================================================
echo             CareerSync AI - Backend API Server (Port 8000)
echo ======================================================================
echo [INFO] Working Directory: %CD%

:: Activate virtual environment if present
if exist ".venv\Scripts\activate.bat" (
    echo [INFO] Activating virtual environment [.venv]...
    call .venv\Scripts\activate.bat
) else if exist "..\..\..\AI-Job-Matcher\backend\.venv\Scripts\activate.bat" (
    echo [INFO] Using backend virtual environment from workspace...
    call "..\..\..\AI-Job-Matcher\backend\.venv\Scripts\activate.bat"
) else if exist "%USERPROFILE%\Desktop\SGP 5TH Sem\AI-Job-Matcher\backend\.venv\Scripts\activate.bat" (
    echo [INFO] Using desktop backend virtual environment...
    call "%USERPROFILE%\Desktop\SGP 5TH Sem\AI-Job-Matcher\backend\.venv\Scripts\activate.bat"
) else if exist "C:\Users\Hit\Desktop\SGP 5TH Sem\AI-Job-Matcher\backend\.venv\Scripts\activate.bat" (
    echo [INFO] Using default backend virtual environment...
    call "C:\Users\Hit\Desktop\SGP 5TH Sem\AI-Job-Matcher\backend\.venv\Scripts\activate.bat"
) else (
    echo [WARNING] No .venv found in backend, using active Python environment.
)

:: Ensure .env exists with required secrets and SQLite default
if not exist ".env" (
    if exist ".env.example" (
        echo [INFO] Creating .env from .env.example...
        copy .env.example .env >nul
    ) else if exist "..\..\..\AI-Job-Matcher\backend\.env" (
        echo [INFO] Copying .env from primary backend...
        copy "..\..\..\AI-Job-Matcher\backend\.env" .env >nul
    ) else if exist "%USERPROFILE%\Desktop\SGP 5TH Sem\AI-Job-Matcher\backend\.env" (
        echo [INFO] Copying .env from desktop backend...
        copy "%USERPROFILE%\Desktop\SGP 5TH Sem\AI-Job-Matcher\backend\.env" .env >nul
    ) else (
        echo [INFO] Generating default .env for local development...
        (
            echo CAREERSYNC_ENVIRONMENT=development
            echo CAREERSYNC_DATABASE_URL=sqlite:///./careersync.db
            echo CAREERSYNC_JWT_SECRET=super-secret-careersync-jwt-token-key-32-bytes-long-random-string-2025
            echo CAREERSYNC_CORS_ORIGINS=["http://localhost:3000","http://127.0.0.1:3000"]
            echo CAREERSYNC_UPLOAD_DIRECTORY=../career-sync-storage/uploads
            echo CAREERSYNC_SECURE_COOKIES=false
            echo CAREERSYNC_ENABLE_WORKER=false
            echo CAREERSYNC_AI_SERVICE_URL=http://127.0.0.1:8001
            echo CAREERSYNC_AI_SERVICE_API_KEY=careersync-internal-ai-service-key-dev
        ) > .env
    )
)

:: Guarantee required development defaults if not already exported
if not defined CAREERSYNC_JWT_SECRET set "CAREERSYNC_JWT_SECRET=super-secret-careersync-jwt-token-key-32-bytes-long-random-string-2025"
if not defined CAREERSYNC_AI_SERVICE_URL set "CAREERSYNC_AI_SERVICE_URL=http://127.0.0.1:8001"
if not defined CAREERSYNC_AI_SERVICE_API_KEY set "CAREERSYNC_AI_SERVICE_API_KEY=careersync-internal-ai-service-key-dev"
if not defined CAREERSYNC_DATABASE_URL set "CAREERSYNC_DATABASE_URL=sqlite:///./careersync.db"

:: Verify python and uvicorn
python --version >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python executable not found!
    echo Please install Python 3.11+ and set up backend\.venv
    echo.
    pause
    exit /b 1
)

echo [INFO] Starting FastAPI Uvicorn server on http://127.0.0.1:8000 ...
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Backend API exited with error code %errorlevel%!
    echo.
    pause
)
popd
echo [INFO] Backend service stopped. Press any key to close this window.
pause
