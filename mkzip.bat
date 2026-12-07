@echo off

setlocal
cd /d "%~dp0"

set "NAME=crs_companion"
set "VER="

:: Reads version string from metadata.txt
for /f "tokens=2 delims==" %%V in ('findstr /b /c:"version=" .\%NAME%\metadata.txt') do (
    set "VER=%%V"
)

if defined VER (
    set "ZIPPATH=.\%NAME%-%VER%.zip"
) else (
    set "ZIPPATH=.\%NAME%.zip"
)

echo %ZIPPATH%
tar -a -c -f "%ZIPPATH%" --exclude="__pycache__" %NAME%

endlocal

pause -1
@echo on
