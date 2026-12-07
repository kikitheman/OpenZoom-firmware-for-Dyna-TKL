@echo off
rem OpenZoom firmware flasher for the Meletrix Zoom TKL Dyna (Windows 10/11). Double-click to run.
rem SPDX-License-Identifier: GPL-3.0-or-later
setlocal EnableExtensions
title OpenZoom firmware flasher
cd /d "%~dp0"

set "DFU=%~dp0dfu-util.exe"
set "FW=%~dp0openzoom_tkl_dyna.bin"
set "SUMFILE=%~dp0openzoom_tkl_dyna.bin.sha256"
set "DEV=2e3c:df11"
set "LOG=%TEMP%\openzoom_flash_log.txt"

echo ============================================================
echo   OpenZoom firmware flasher - Meletrix Zoom TKL Dyna
echo ============================================================
echo.
echo   This replaces the firmware on your keyboard with OpenZoom.
echo   Flashing carries a small risk of leaving the keyboard unusable
echo   until you flash it again. You do this at your own risk. OpenZoom
echo   is not made or supported by Meletrix.
echo.
echo   Before flashing, this tool saves a copy of the firmware that is
echo   on the keyboard now into the "backups" folder next to this file.
echo   KEEP THAT FILE: it is your way back to the original firmware.
echo.

if not exist "%DFU%" ( echo ERROR: dfu-util.exe is missing next to this file. & goto :fail )
if not exist "%FW%" ( echo ERROR: openzoom_tkl_dyna.bin is missing next to this file. & goto :fail )

rem ---- check the firmware file against its published checksum
set "EXP="
set "ACT="
if exist "%SUMFILE%" for /f "usebackq tokens=1" %%H in ("%SUMFILE%") do if not defined EXP set "EXP=%%H"
for /f "skip=1 tokens=*" %%H in ('certutil -hashfile "%FW%" SHA256 2^>nul') do if not defined ACT set "ACT=%%H"
if defined ACT set "ACT=%ACT: =%"
if not defined EXP ( echo ERROR: checksum file is missing, cannot verify the firmware. & goto :fail )
if /i not "%EXP%"=="%ACT%" (
  echo ERROR: the firmware file does not match its checksum. It may be damaged. Download it again.
  echo   expected %EXP%
  echo   found    %ACT%
  goto :fail
)
echo   Firmware file checked: SHA-256 %ACT%
echo.

choice /c YN /n /m "  Continue? (Y = yes, N = cancel): "
if errorlevel 2 goto :cancel

echo.
echo ------------------------------------------------------------
echo   STEP 1: put the keyboard into DFU mode
echo ------------------------------------------------------------
echo   1. Plug the keyboard in with the USB cable (the cable, not wireless).
echo   2. Hold LEFT SHIFT + RIGHT SHIFT + B together for a moment.
echo      (Both Shift keys must be held. The keyboard stops typing and the screen
echo       and lights may go off. That is normal.)
echo   If that does not work: hold the DFU button under the keyboard
echo   while plugging in the cable (see README.txt).
echo.
echo   Waiting for the keyboard in DFU mode... (close this window to cancel)
set /a TRIES=0
:waitdfu
"%DFU%" -l 2>nul | find /i "%DEV%" >nul
if not errorlevel 1 goto :found
set /a TRIES+=1
if %TRIES% GEQ 150 (
  echo.
  echo   The keyboard did not appear in DFU mode after 5 minutes. Nothing was changed.
  echo   See README.txt, section "If the keyboard is not found".
  goto :fail
)
timeout /t 2 /nobreak >nul
goto :waitdfu

:found
echo   Keyboard found in DFU mode.
echo.
echo ------------------------------------------------------------
echo   STEP 2: saving a backup of the current firmware
echo ------------------------------------------------------------
if not exist "%~dp0backups" mkdir "%~dp0backups"
set "TS="
for /f %%T in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "TS=%%T"
if not defined TS set "TS=%RANDOM%"
set "BK=%~dp0backups\flash_backup_%TS%.bin"
"%DFU%" -d %DEV% -a 0 -s 0x08000000:262144 -U "%BK%" > "%LOG%" 2>&1
set "BKSIZE=0"
if exist "%BK%" for %%A in ("%BK%") do set "BKSIZE=%%~zA"
if not "%BKSIZE%"=="262144" (
  type "%LOG%"
  echo.
  echo   ERROR: the backup could not be read completely. For your safety nothing was flashed.
  echo   Unplug the keyboard, plug it in again, enter DFU mode again and re-run this tool.
  goto :fail
)
echo   Backup saved: %BK%
echo.
echo ------------------------------------------------------------
echo   STEP 3: flashing OpenZoom (do not unplug the keyboard)
echo ------------------------------------------------------------
"%DFU%" -d %DEV% -a 0 -s 0x08000000:leave -D "%FW%" > "%LOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%LOG%"
findstr /c:"Download done" /c:"File downloaded successfully" "%LOG%" >nul
if errorlevel 1 (
  echo.
  echo   ERROR: flashing did not finish (dfu-util exit code %RC%).
  echo   Keep the keyboard plugged in, enter DFU mode again and re-run this tool.
  echo   Your backup is in the "backups" folder.
  goto :fail
)

echo.
echo ============================================================
echo   DONE. The keyboard restarts with OpenZoom.
echo   If both Shift keys look stuck, press each one once.
echo   Keep your backup file from the "backups" folder safe.
echo ============================================================
echo.
pause
exit /b 0

:cancel
echo.
echo   Cancelled. Nothing was changed.
echo.
pause
exit /b 1

:fail
echo.
pause
exit /b 1
