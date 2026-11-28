@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0opencode.local.json" (
  echo Missing opencode.local.json. Run package setup first.
  exit /b 1
)
set "OPENCODE_CONFIG=%~dp0opencode.local.json"
if exist "%APPDATA%\npm\node_modules\opencode-ai\bin\opencode.exe" (
  "%APPDATA%\npm\node_modules\opencode-ai\bin\opencode.exe"
) else (
  call opencode
)
endlocal
