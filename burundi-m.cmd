@echo off
rem Run burundi.py from any folder. Put this folder on your PATH to type burundi-m anywhere.
where python >nul 2>nul
if %errorlevel%==0 (
  python "%~dp0burundi.py" %*
) else (
  py -3 "%~dp0burundi.py" %*
)
