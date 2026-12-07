@echo off
title llama.cpp - Qwen4-35B-A3B-Heretic Q6_K (1M ctx)
cd /d "%~dp0"

REM ===================================================================
REM  Qwen4-35B-A3B-Heretic Q6_K 专用启动器
REM  硬件基准: RTX 6000 Ada 48GB + 64GB RAM (本机实测)
REM  模型 : D:\ModelsData\text_encoders\Qwen4\
REM     Qwen4-35B-A3B-Heretic-Q6_K.gguf       47.5 GiB (核心+内嵌 PLE Q8_0 表)
REM     mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf    1.87 GiB (投机解码草稿头)
REM     mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf 0.84 GiB (视觉投影器)
REM  用法 : 双击本文件。Ctrl+C 停止服务。
REM  说明 : 与 llama-oneclick.ps1 完全独立，不加载也不修改它。
REM  编码 : ANSI/GBK + CRLF 换行 (cmd.exe 要求，勿改成 UTF-8 或 LF)
REM ===================================================================

set "EXE=%~dp0llama-server.exe"
set "KEY=%~dp0api.key"
set "DIR=D:\ModelsData\text_encoders\Qwen4"
set "MODEL=%DIR%\Qwen4-35B-A3B-Heretic-Q6_K.gguf"
set "DRAFT=%DIR%\mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf"
set "MMPROJ=%DIR%\mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf"

REM ---------- 可按需调整的参数 ----------
set "PORT=8080"
set "CTX=1048576"
set "MAXPRED=32768"
REM MTP 深度: 官方 Quick Start 用 3; 中文社区实测全显存内 2 更快(3/4 反而慢)
REM 先用 3 跑, 看日志 timings.draft_n_accepted 接受率; 想压测把下面改成 2 对比
set "DRAFT_N=3"

REM ---------- 前置检查 ----------
if not exist "%EXE%"   ( echo [错误] 找不到 %EXE% & goto :fail )
if not exist "%MODEL%" ( echo [错误] 找不到主模型 %MODEL% & goto :fail )
if not exist "%DRAFT%" ( echo [错误] 找不到 MTP 头 %DRAFT% & goto :fail )
if not exist "%MMPROJ%" ( echo [错误] 找不到 mmproj %MMPROJ% & goto :fail )
if not exist "%KEY%"   ( echo [警告] 找不到 api.key，将以无鉴权方式启动 )

REM 端口占用检测：Qwen3.8 老服务也用 8080，两个不能同时跑
netstat -ano | findstr /C:":%PORT% " | findstr /C:"LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [错误] 端口 %PORT% 已被占用（可能是正在运行的 Qwen3.8-27B 服务）。
    echo        请先停掉旧服务，或把本脚本第 27 行的 PORT 改成 8081。
    echo.
    pause
    exit /b 1
)

echo.
echo   Qwen4-35B-A3B-Heretic Q6_K
echo   上下文 : %CTX% tokens  ^| KV: q8_0  ^| 端口: %PORT%
echo   MTP    : 已禁用 (实测拖慢 60--^>16 t/s)
echo   模型   : %MODEL%
echo.
echo   启动中... 首次加载 47GB 权重可能需要 30-60 秒
echo.

REM ---------- 启动参数 ----------
REM 注意: 路径均无空格，ARGS 内不加引号，避免 cmd 引号嵌套解析出错
set "ARGS=--host 0.0.0.0 --port %PORT%"
set "ARGS=%ARGS% -m %MODEL%"
REM MTP 已禁用: Heretic Q8_0 MTP 头接受率仅48.6%(官方85%), 反而 60->16 t/s
set "ARGS=%ARGS% -mm %MMPROJ% --mmproj-offload"
REM hybrid/recurrent: cache-reuse/ctx-checkpoints ineffective on streaming state, removed
set "ARGS=%ARGS% -c %CTX% -n %MAXPRED%"
set "ARGS=%ARGS% --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on"
REM 显存账: 核心~30GB + KV@1M q8~10GB + mmproj 0.9GB + buffer~1.5GB = ~42GB, 48GB装得下
REM PLE表 per_layer_token_embd.weight (~20.5GB) 钉CPU RAM: -ot ...=CPU + --lazy-mode off
REM --fit off 显式关闭(默认on, 与 -ngl 99 冲突会报 abort)
REM 【2026-12-07 实测诊断结论】
REM   60.47 t/s (无MTP) vs 15.93 t/s (带MTP接受率48.6%) vs 0.43 t/s (显存顶满异常态)
REM   Heretic Q8_0 MTP头与主模型不匹配, 必须禁用! 速度来源不是PLE/KV/磁盘
set "ARGS=%ARGS% -ot per_layer_token_embd\.weight=CPU --lazy-mode off -ngl 99 --fit off"
set "ARGS=%ARGS% -t 8 -tb 32 --threads-http 4 -b 4096 -ub 1024 -np 1"
REM Qwen4 官方 reasoning effort 只有 xhigh/high/low/off 四档，没有 medium
REM 官方推荐思考模式采样: temp=1.0 top_p=0.95 top_k=20 min_p=0 presence=0
set "ARGS=%ARGS% --jinja --reasoning on --reasoning-format auto --reasoning-effort high --reasoning-budget 16384"
set "ARGS=%ARGS% --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0"
if exist "%KEY%" set "ARGS=%ARGS% --api-key-file %KEY%"

"%EXE%" %ARGS%
goto :end

:fail
echo.
echo 启动失败：请检查上面的错误信息。
echo.
pause

:end
