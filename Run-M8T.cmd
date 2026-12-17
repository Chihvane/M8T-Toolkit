@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Default to a read-only check for Explorer users. Never forward raw arguments.
set "waitForKey="
set "action="
set "result=2"
if not "%~2"=="" goto usage
if not "%2"=="" goto usage
if "%~1"=="" (
    set "waitForKey=yes"
    set "action=check"
)
if /i "%~1"=="check" set "action=check"
if /i "%~1"=="firmware" set "action=firmware"
if /i "%~1"=="status" set "action=status"
if /i "%~1"=="apply" set "action=apply"
if /i "%~1"=="restore" set "action=restore"
set "tool=m8t"
if /i "%~1"=="cache-check" (
    set "tool=cache"
    set "action=check"
)
if /i "%~1"=="cache-exits" (
    set "tool=cache"
    set "action=exits"
)
if /i "%~1"=="cache-early" (
    echo cache-early is retired. Early freezing can interrupt playback services.
    echo No device was contacted. Use Run-M8T.cmd cache-check to inspect the current setting.
    echo Only if the toolkit marker and override match, use Run-M8T.cmd cache-restore and check again.
    goto done
)
if /i "%~1"=="cache-restore" (
    set "tool=cache"
    set "action=restore"
)
if /i "%~1"=="art-check" (
    set "tool=art"
    set "action=check"
)
if not defined action goto usage

set "script=%~dp0adb\%tool%.sh"
if not exist "%script%" (
    echo Missing adb\%tool%.sh. Extract the entire toolkit before running.
    goto done
)
set "adb=%~dp0platform-tools\adb.exe"
if not exist "%adb%" for %%I in (adb.exe) do set "adb=%%~$PATH:I"
if not defined adb (
    echo Missing adb.exe. Extract official Android SDK Platform-Tools next to this file
    echo as platform-tools\adb.exe or add Platform-Tools to PATH.
    echo https://developer.android.com/tools/releases/platform-tools
    goto done
)

rem Use the local ADB server and exactly one USB transport. Let ADB check auth.
set "ANDROID_SERIAL="
set "ADB_SERVER_SOCKET="
set "ANDROID_ADB_SERVER_ADDRESS="
set "ANDROID_ADB_SERVER_PORT="
set "ERRORLEVEL="
set "savedCP="
for /f "tokens=2 delims=:." %%C in ('%SystemRoot%\System32\chcp.com') do set "savedCP=%%C"
if defined savedCP "%SystemRoot%\System32\chcp.com" 65001 >nul
echo M8T Toolkit - %tool% %action% via USB
if "%action%"=="apply" echo Turning off three system animations. Keep the original values for restore.
if "%tool%"=="cache" if "%action%"=="exits" echo Read-only summary of historical exit counts for eight music players.
if "%tool%"=="cache" if "%action%"=="restore" echo Checking the toolkit marker and override before restoring the cached app delay.
if "%tool%"=="m8t" if "%action%"=="restore" echo Restoring three system animations from the on-device backup.
"%adb%" -d shell -T sh -s -- %action% < "%script%"
set "result=%errorlevel%"
if defined savedCP "%SystemRoot%\System32\chcp.com" %savedCP% >nul
if not "%result%"=="0" (
    echo Command failed. Check the messages above and connect only one authorized M8T.
    if "%tool%"=="cache" echo Check Run-M8T.cmd cache-check and adb\CACHE.md for recovery.
    if "%tool%"=="m8t" echo Inspect Run-M8T.cmd status before retrying animation changes.
)
goto done

:usage
echo Usage: Run-M8T.cmd [check ^| firmware ^| status ^| apply ^| restore]
echo        Run-M8T.cmd [cache-check ^| cache-exits ^| cache-restore ^| art-check]
echo        cache-exits is optional. The default check does not read exit history.
:done
if defined waitForKey pause
exit /b %result%
