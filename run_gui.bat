@echo off
cd /d "%~dp0"
python database/src/n2a_gui.py %*
pause
