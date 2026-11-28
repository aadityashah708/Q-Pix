@echo off
:: Q-Pix One-Click Installer
:: Runs once to set up the environment. After this, use start-web.bat or agent.bat.

setlocal enabledelayedexpansion

echo ========================================
echo   Q-Pix Local Agent - One-Click Setup
echo ========================================
echo.

:: Check Python
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from https://python.org and re-run this installer.
    pause
    exit /b 1
)

echo [1/5] Creating virtual environment...
python -m venv venv >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)

echo [2/5] Installing Python dependencies...
call venv\Scripts\activate.bat
pip install -r requirements.txt >nul 2>&1
if errorlevel 1 (
    echo [WARN] Some pip packages may have failed. Check output above.
)

echo [3/5] Installing Playwright Chromium browser...
playwright install chromium >nul 2>&1
if errorlevel 1 (
    echo [WARN] Playwright browser install may have failed. You can run 'playwright install chromium' manually.
)

echo [4/5] Creating desktop shortcuts...
set "DESKTOP=%USERPROFILE%\Desktop"
if not exist "%DESKTOP%\Q-Pix Web.lnk" (
    powershell -Command "$WSh = New-Object -comObject WScript.Shell; $S = $WSh.CreateShortcut('%DESKTOP%\Q-Pix Web.lnk'); $S.TargetPath = '%CD%\start-web.bat'; $S.WorkingDirectory = '%CD%'; $S.Save()"
)
if not exist "%DESKTOP%\Q-Pix Terminal.lnk" (
    powershell -Command "$WSh = New-Object -comObject WScript.Shell; $S = $WSh.CreateShortcut('%DESKTOP%\Q-Pix Terminal.lnk'); $S.TargetPath = '%CD%\agent.bat'; $S.WorkingDirectory = '%CD%'; $S.Save()"
)

echo [5/5] Done.
echo.
echo ========================================
echo   Setup complete!
echo ========================================
echo.
echo Next steps:
echo  1. Run: setup-ollama.ps1   (installs Ollama + pulls the AI model)
echo  2. Double-click: Q-Pix Web.lnk    (opens the chat UI in your browser)
echo     OR
echo     Double-click: Q-Pix Terminal.lnk (opens the terminal agent)
echo.
echo If you want auth, edit .env and set QPIX_REQUIRE_AUTH=1
echo.
pause
