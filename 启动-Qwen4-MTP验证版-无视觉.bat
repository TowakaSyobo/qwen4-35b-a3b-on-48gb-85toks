@echo off
title llama.cpp - Qwen4-35B-A3B-Heretic Q6_K (MTP 测试版 / 无视觉)
cd /d "%~dp0"

REM ===================================================================
REM  Qwen4-35B-A3B-Heretic Q6_K - MTP 验证版
REM  目的: 只做一次对照实验——关掉视觉(mmproj), 开启 MTP, 看接受率与速度
REM  基线: 余量版(40.8/56.5/67.2 t/s, 无 MTP, 有视觉)
REM  其余参数完全复用余量版: CPU 专家 + 12GB 热点 + SSD 直读 PLE + q8_0 KV + 1M ctx
REM  唯一变量: 去 -mm; 加 -md + --spec-type draft-mtp --spec-draft-n-max 2
REM  编码: ANSI/GBK + CRLF (cmd.exe 要求)
REM ===================================================================

set "EXE=%~dp0llama-server.exe"
set "KEY=%~dp0api.key"
set "DIR=D:\ModelsData\text_encoders\Qwen4"
set "MODEL=%DIR%\Qwen4-35B-A3B-Heretic-Q6_K.gguf"
set "DRAFT=%DIR%\mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf"

set "PORT=8080"
set "CTX=1048576"
set "MAXPRED=32768"
set "MOE_CACHE=12000"
set "DRAFT_N=2"

if not exist "%EXE%"   ( echo [错误] 找不到 %EXE% & goto :fail )
if not exist "%MODEL%" ( echo [错误] 找不到模型 %MODEL% & goto :fail )
if not exist "%DRAFT%" ( echo [错误] 找不到 MTP 头 %DRAFT% & goto :fail )
if not exist "%KEY%"   ( echo [警告] 找不到 api.key，将无鉴权启动 )

netstat -ano | findstr /C:":%PORT% " | findstr /C:"LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [错误] 端口 %PORT% 已被占用。
    echo        请先停掉现有服务(如 Qwen3.8-27B / 满血版 / 余量版 Qwen4)。
    pause
    exit /b 1
)

echo.
echo   Qwen4-35B-A3B-Heretic Q6_K - MTP 验证版 (视觉已关闭)
echo   上下文: %CTX% tokens (1M 保持)  ^|  KV: q8_0  ^|  端口: %PORT%
echo   PLE: SSD 直读  ^|  专家: CPU + %MOE_CACHE%MiB GPU 热点缓存
echo   MTP: 开启 (Heretic Q8_0 头, n-max=%DRAFT_N%)  ^|  视觉: 关闭 (无 mmproj)
echo   模型: %MODEL%
echo.
echo   正在启动... 冷启动 30-60 秒 (PLE 表按需读取)
echo.

set "ARGS=--host 0.0.0.0 --port %PORT%"
set "ARGS=%ARGS% -m %MODEL%"
set "ARGS=%ARGS% -md %DRAFT% --spec-type draft-mtp --spec-draft-n-max %DRAFT_N%"
set "ARGS=%ARGS% -c %CTX% -n %MAXPRED% -np 1"
set "ARGS=%ARGS% --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on"
REM 实测: --load-mode none 与 --lazy-mode on 冲突会在 load_model 崩溃; 必须用 mmap
set "ARGS=%ARGS% --load-mode mmap --lazy-mode on -ot per_layer_token_embd\.weight=CPU"
set "ARGS=%ARGS% --cpu-moe --moe-cache-mib %MOE_CACHE% --moe-cache-cpu-share 0.0 -ngl 99 --fit off"
set "ARGS=%ARGS% -t 16 -tb 32 --threads-http 4 -b 4096 -ub 1024"
set "ARGS=%ARGS% --jinja --reasoning on --reasoning-format auto --reasoning-effort high --reasoning-budget -1"
set "ARGS=%ARGS% --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0"
set "ARGS=%ARGS% --metrics"
if exist "%KEY%" set "ARGS=%ARGS% --api-key-file %KEY%"

"%EXE%" %ARGS%
goto :end

:fail
echo.
echo 启动失败，请检查上面的错误信息。
echo.
pause

:end
