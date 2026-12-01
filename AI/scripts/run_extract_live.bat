@echo off
REM Hourly live connector status extraction (run via Windows Task Scheduler).
setlocal
cd /d "%~dp0.."
set "LOCAL_LOG=%~dp0..\.extraction_state\scheduler.log"
if not exist "%~dp0..\.extraction_state" mkdir "%~dp0..\.extraction_state"

echo [%DATE% %TIME%] START live extract>> "%LOCAL_LOG%"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m extraction live >> "%LOCAL_LOG%" 2>&1
) else (
    python -m extraction live >> "%LOCAL_LOG%" 2>&1
)
set ERR=%ERRORLEVEL%

REM Traffic runs second and separately; its failures never change the EV exit code.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m extraction traffic >> "%LOCAL_LOG%" 2>&1
) else (
    python -m extraction traffic >> "%LOCAL_LOG%" 2>&1
)
>> "%LOCAL_LOG%" echo [%DATE% %TIME%] TRAFFIC exit=%ERRORLEVEL%
REM Redirect comes first: "exit=0>>" would make cmd read the 0 as a file handle.
>> "%LOCAL_LOG%" echo [%DATE% %TIME%] END exit=%ERR%
exit /b %ERR%
