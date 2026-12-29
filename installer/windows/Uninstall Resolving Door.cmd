@echo off
rem Moves Resolving Door to the Recycle Bin. Files it replaced earlier stay where they are.
call "%~dp0Install Resolving Door.cmd" --uninstall
exit /b %ERRORLEVEL%
