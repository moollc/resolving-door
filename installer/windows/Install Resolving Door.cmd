@echo off
rem Finds a Python that can be used and starts install.py with it.
setlocal
cd /d "%~dp0"
set "OK=import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 11) and sys.maxsize > 2**32 else 1)"
for %%V in (3.13 3.12 3.11 3.14) do (
  py -%%V -c "%OK%" >nul 2>nul
  if not errorlevel 1 (
    set "PY=py -%%V"
    goto run
  )
)
python -c "%OK%" >nul 2>nul
if not errorlevel 1 (
  set "PY=python"
  goto run
)
echo Resolving Door: Python 3.11 or newer (64-bit) was not found.
echo Install it with:  winget install Python.Python.3.13
echo Then open this file again.
set "CODE=12"
goto end
:run
%PY% install.py %*
set "CODE=%ERRORLEVEL%"
:end
if not defined RESOLVING_DOOR_NO_PAUSE pause
exit /b %CODE%
