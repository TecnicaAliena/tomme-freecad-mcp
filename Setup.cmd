@echo off
setlocal
set "TOMME_ROOT=%~dp0"
set "TOMME_PYTHON=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if exist "%TOMME_PYTHON%" goto run_python
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 was not found. Install Python 3.12 or add the Python launcher to PATH.
  exit /b 1
)
py -3.12 "%TOMME_ROOT%install.py" %*
set "TOMME_EXIT=%ERRORLEVEL%"
endlocal & exit /b %TOMME_EXIT%
:run_python
"%TOMME_PYTHON%" "%TOMME_ROOT%install.py" %*
set "TOMME_EXIT=%ERRORLEVEL%"
endlocal & exit /b %TOMME_EXIT%
