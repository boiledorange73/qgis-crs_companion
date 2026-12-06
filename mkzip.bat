@echo off
cd /d "%~dp0"

tar -a -c -f crs_companion.zip --exclude="__pycache__" crs_companion

pause -1
