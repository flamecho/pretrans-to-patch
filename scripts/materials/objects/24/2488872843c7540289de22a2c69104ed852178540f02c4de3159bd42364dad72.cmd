@echo off
setlocal EnableExtensions
pushd "%~dp0" >nul 2>&1
if errorlevel 1 goto path_error

set "SOURCE_HASH=3eec3be2529cbb069c122b2d1a1d42cedad5fc7ad122d88b849cc11433e85d97"
set "PATCHED_HASH=75e49a53cc6094dda9c8c5bb5dd215bb212dae137c74839ba47d2fa322bf42c0"
set "LIVE_HASH=19167dc6cef4f5175eea41bf28bcd7b9d91541dcba3eb4032dd82234baf443d8"
set "DELTA_HASH=5b49ed1c9abe18d59ed5a53bf0d4ca5c7bad5f32f21c628b089f70d4562512bc"
set "HOOK_HASH=f6ae1d1afc5403a92cddf296e6f2eaf4a0d9a844e6a3e2464ece375b42a0abf8"
set "FONT_HASH=281eaaaa94943e2f3d61d61834456ba36abbe7f2e6a5e0dc6f64b03eaa48ea08"

if not exist "MyGame.exe" goto missing_exe
if not exist "live.dll" goto missing_live
call :HasHash "live.dll" "%LIVE_HASH%"
if errorlevel 1 goto wrong_live

call :HasHash "MyGame.exe" "%PATCHED_HASH%"
if not errorlevel 1 goto install_overlay
call :HasHash "MyGame.exe" "%SOURCE_HASH%"
if errorlevel 1 goto wrong_exe

if not exist "patches\MyGame.exe.xdelta" goto missing_delta
if not exist "tools\xdelta3.exe" goto missing_xdelta
call :HasHash "patches\MyGame.exe.xdelta" "%DELTA_HASH%"
if errorlevel 1 goto corrupt_delta
if exist "MyGame.zhCN.pending.exe" goto pending_exists

if exist "MyGame.exe.original" goto check_backup
copy /b "MyGame.exe" "MyGame.exe.original" >nul
if errorlevel 1 goto backup_failed
goto make_patch

:check_backup
call :HasHash "MyGame.exe.original" "%SOURCE_HASH%"
if errorlevel 1 goto backup_conflict

:make_patch
echo Checking patch input and creating the Chinese executable...
"tools\xdelta3.exe" -d -s "MyGame.exe" "patches\MyGame.exe.xdelta" "MyGame.zhCN.pending.exe"
if errorlevel 1 goto delta_failed
call :HasHash "MyGame.zhCN.pending.exe" "%PATCHED_HASH%"
if errorlevel 1 goto patch_hash_failed
move /y "MyGame.zhCN.pending.exe" "MyGame.exe" >nul
if errorlevel 1 goto replace_failed
call :HasHash "MyGame.exe" "%PATCHED_HASH%"
if errorlevel 1 goto installed_hash_failed

:install_overlay
if not exist "overlay\NataliaTextHook.dll" goto missing_hook
if not exist "overlay\Natalia-LXGW-WenKai.ttf" goto missing_font
call :InstallPayload "overlay\NataliaTextHook.dll" "NataliaTextHook.dll" "%HOOK_HASH%"
if errorlevel 1 goto hook_install_failed
call :InstallPayload "overlay\Natalia-LXGW-WenKai.ttf" "Natalia-LXGW-WenKai.ttf" "%FONT_HASH%"
if errorlevel 1 goto font_install_failed
call :HasHash "MyGame.exe" "%PATCHED_HASH%"
if errorlevel 1 goto installed_hash_failed

echo Chinese patch is ready. Starting MyGame.exe...
start "" "%CD%\MyGame.exe"
if errorlevel 1 goto launch_failed
popd
exit /b 0

:missing_exe
echo ERROR: MyGame.exe was not found. Extract this patch into the game folder.
goto abort
:missing_live
echo ERROR: live.dll was not found. The expected original game files are required.
goto abort
:wrong_live
echo ERROR: live.dll does not match the supported original version. No changes were made.
goto abort
:wrong_exe
echo ERROR: MyGame.exe is not the supported original or patched version. No changes were made.
goto abort
:missing_delta
echo ERROR: patches\MyGame.exe.xdelta is missing. Re-extract the patch into the game folder.
goto abort
:missing_xdelta
echo ERROR: tools\xdelta3.exe is missing. Re-extract the patch into the game folder.
goto abort
:corrupt_delta
echo ERROR: The patch data hash is invalid. Re-extract the patch into the game folder.
goto abort
:pending_exists
echo ERROR: MyGame.zhCN.pending.exe already exists. Rename or remove it before retrying.
goto abort
:backup_failed
echo ERROR: Could not create MyGame.exe.original. No patch was applied.
goto abort
:backup_conflict
echo ERROR: MyGame.exe.original exists but is not the expected original. No patch was applied.
goto abort
:delta_failed
echo ERROR: xdelta3 could not create the patched executable. The original remains unchanged.
goto abort
:patch_hash_failed
echo ERROR: The generated executable hash is wrong. The original remains unchanged.
goto abort
:replace_failed
echo ERROR: Could not replace MyGame.exe. The original backup is preserved.
goto abort
:installed_hash_failed
echo ERROR: The installed executable hash is wrong. Do not launch the game.
goto abort
:missing_hook
echo ERROR: overlay\NataliaTextHook.dll is missing. Re-extract the patch.
goto abort
:missing_font
echo ERROR: overlay\Natalia-LXGW-WenKai.ttf is missing. Re-extract the patch.
goto abort
:hook_install_failed
echo ERROR: Could not install NataliaTextHook.dll. Check the .before_natalia backup.
goto abort
:font_install_failed
echo ERROR: Could not install Natalia-LXGW-WenKai.ttf. Check the .before_natalia backup.
goto abort
:launch_failed
echo ERROR: Windows could not start MyGame.exe.
goto abort
:path_error
echo ERROR: Could not open the folder containing this launcher.
pause
exit /b 1
:abort
echo.
pause
popd
exit /b 1

:HasHash
certutil -hashfile "%~1" SHA256 2>nul | findstr /i /c:"%~2" >nul
exit /b %errorlevel%

:InstallPayload
if not exist "%~1" exit /b 1
call :HasHash "%~2" "%~3"
if not errorlevel 1 exit /b 0
if exist "%~2" (
    if exist "%~2.before_natalia" exit /b 2
    copy /b "%~2" "%~2.before_natalia" >nul
    if errorlevel 1 exit /b 3
)
copy /b /y "%~1" "%~2" >nul
if errorlevel 1 exit /b 4
call :HasHash "%~2" "%~3"
exit /b %errorlevel%
