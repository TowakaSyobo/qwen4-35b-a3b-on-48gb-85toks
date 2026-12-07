@echo off
title llama.cpp - Qwen4-35B-A3B Q6_K Balanced (1M ctx)
cd /d "%~dp0"

REM ===================================================================
REM  Qwen4-35B-A3B-Heretic Q6_K - Balanced build
REM  RTX 6000 Ada 48GB / dual Xeon 8352S 64C / 64GB RAM / NVMe SSD
REM  Four techniques:
REM   1. hybrid native + b13033  (streaming Gated DeltaNet state)
REM   2. --cpu-moe + 12GB GPU hot expert cache -> save VRAM
REM   3. mmap + lazy PLE, PLE pinned to CPU -> save RAM
REM   4. 1M ctx + q8_0 KV (only 10 QSA layers use real KV)
REM  Disabled: MTP, cache-reuse, ctx-checkpoints
REM  Encoding: ASCII only + CRLF (safe under any code page)
REM ===================================================================

set "EXE=%~dp0llama-server.exe"
set "KEY=%~dp0api.key"
set "DIR=D:\ModelsData\text_encoders\Qwen4"
set "MODEL=%DIR%\Qwen4-35B-A3B-Heretic-Q6_K.gguf"
set "MMPROJ=%DIR%\mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf"

set "PORT=8080"
set "CTX=1048576"
set "MAXPRED=65536"
set "MOE_CACHE=12000"

if not exist "%EXE%"   ( echo [ERROR] exe not found: %EXE% & goto :fail )
if not exist "%MODEL%" ( echo [ERROR] model not found: %MODEL% & goto :fail )
if not exist "%MMPROJ%" ( echo [ERROR] mmproj not found: %MMPROJ% & goto :fail )
if not exist "%KEY%"   echo [WARN] no api.key - running without auth

netstat -ano | findstr /C:":%PORT% " | findstr /C:"LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [ERROR] port %PORT% already in use.
    echo         stop the existing service first.
    pause
    exit /b 1
)

echo.
echo   Qwen4-35B-A3B-Heretic Q6_K - Balanced
echo   Context: %CTX%  ^|  KV: q8_0  ^|  Port: %PORT%
echo   PLE: SSD lazy  ^|  Experts: CPU + %MOE_CACHE%MiB GPU cache  ^|  MTP: OFF
echo   Vision: ON (mmproj offloaded to GPU)
echo   Model: %MODEL%
echo.
echo   Starting... first load may take 30-60s (PLE read on demand)
echo.

set "ARGS=--host 0.0.0.0 --port %PORT%"
set "ARGS=%ARGS% -m %MODEL%"
set "ARGS=%ARGS% -mm %MMPROJ% --mmproj-offload"
set "ARGS=%ARGS% -c %CTX% -n %MAXPRED% -np 1"
set "ARGS=%ARGS% --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on"
REM --load-mode none conflicts with --lazy-mode on (crash at load_model); use mmap
set "ARGS=%ARGS% --load-mode mmap --lazy-mode on -ot per_layer_token_embd\.weight=CPU"
set "ARGS=%ARGS% --cpu-moe --moe-cache-mib %MOE_CACHE% --moe-cache-cpu-share 0.0 -ngl 99 --fit off"
set "ARGS=%ARGS% -t 16 -tb 32 --threads-http 4 -b 4096 -ub 1024"
set "ARGS=%ARGS% --jinja --reasoning on --reasoning-format auto --reasoning-effort high --reasoning-budget -1"
set "ARGS=%ARGS% --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0"
set "ARGS=%ARGS% --image-min-tokens 1024 --metrics"
if exist "%KEY%" set "ARGS=%ARGS% --api-key-file %KEY%"

"%EXE%" %ARGS%
goto :end

:fail
echo.
echo Startup failed. Check the error above.
echo.
pause

:end
