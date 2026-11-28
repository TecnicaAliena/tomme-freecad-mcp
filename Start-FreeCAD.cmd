@echo off
setlocal
set "TOMME_ROOT=%~dp0"
set "TOMME_PYTHON=%TOMME_ROOT%.venv\Scripts\python.exe"
if not exist "%TOMME_PYTHON%" (
  echo Missing .venv. Run Setup.cmd first.
  exit /b 1
)
"%TOMME_PYTHON%" "%TOMME_ROOT%launch_freecad.py" %*
set "TOMME_EXIT=%ERRORLEVEL%"
endlocal & exit /b %TOMME_EXIT%
