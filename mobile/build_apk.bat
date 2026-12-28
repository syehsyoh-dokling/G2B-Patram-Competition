@echo off
rem Double-click: builds the G2B app for Android and puts it where the first page of G2B offers it.
rem It uses the key in ..\..\android_key. Keep that folder: a phone accepts a newer version only with the same key.
cd /d "%~dp0.."
echo Building the G2B app for Android...
where py >nul 2>nul
if not errorlevel 1 (py -3 mobile\build_apk.py) else (python mobile\build_apk.py)
if errorlevel 1 (echo. & echo The app was NOT built. The app from before is still offered on the first page.) else (echo. & echo Done. Reload the first page of G2B to see the new version.)
echo.
pause
