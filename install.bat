@echo off
echo === Spotify Agent Skill Windows Batch Installer ===

set SCRIPT_DIR=%~dp0
set TARGET1=%USERPROFILE%\.gemini\config\skills\spotify-control
set TARGET2=%USERPROFILE%\.codex\skills\spotify-control
set TARGET3=%USERPROFILE%\.claude\skills\spotify-control
set TARGET4=%USERPROFILE%\.agents\skills\spotify-control

echo Installing to Antigravity, Codex, Claude Code, and Agents...

if not exist "%TARGET1%" mkdir "%TARGET1%"
if not exist "%TARGET2%" mkdir "%TARGET2%"
if not exist "%TARGET3%" mkdir "%TARGET3%"
if not exist "%TARGET4%" mkdir "%TARGET4%"

xcopy /E /I /Y "%SCRIPT_DIR%*" "%TARGET1%\" >nul
xcopy /E /I /Y "%SCRIPT_DIR%*" "%TARGET2%\" >nul
xcopy /E /I /Y "%SCRIPT_DIR%*" "%TARGET3%\" >nul
xcopy /E /I /Y "%SCRIPT_DIR%*" "%TARGET4%\" >nul

echo.
echo ✅ Installation complete across all AI platforms on Windows!
