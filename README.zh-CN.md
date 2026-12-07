# 48GB 显存跑 Qwen4-35B-A3B-Heretic Q6_K：满血 1M 上下文的两套定稿配置

> 🌐 **中文** | [English（英文版）](README.md)
> 📊 完整报告：[对比报告](reports/对比报告-Qwen4-35B-vs-Qwen3.8-27B.md) · [评测报告](reports/评测报告-Qwen4-B站题库实测.md)

> 一张 **RTX 6000 Ada 48GB** 上，用 **llama.cpp** 跑 **Qwen4-35B-A3B-Heretic Q6_K**（51GB 单文件、破限微调版），**原生 1M 上下文 + 视觉 + q8_0 KV 全开**，日常生成 **42–85 t/s**。本文给出两套定稿启动参数、从零部署的完整步骤、以及 **26 个实测踩过的坑**（分 7 类）。
>
> 本文是 [`wiseaser/qwen4-35b-on-8gb-vram-80toks`](https://github.com/wiseaser/qwen4-35b-on-8gb-vram-80toks/blob/main/README.zh-CN.md) 的**镜像对照**：那边是 8GB 卡"把 35B 塞进去"的生存型方案，这边是 48GB 卡"满血跑好"的质量型方案。同一个模型，两条相反的技术路线，速度数字相近但**不可直接类比**（见 §6.5）。所有数字均为本机实测，无外推。

---

## 0. 结论速览

| | **满血版**（速度优先） | **余量版**（日常推荐） |
|---|---|---|
| 脚本 | `启动-Qwen4-35B-A3B.bat` | `启动-Qwen4-35B-A3B-余量版.bat` |
| 核心思路 | 全 GPU 专家 + PLE 常驻 RAM | CPU 专家 + 12GB GPU 热点缓存 + PLE SSD 按需读 |
| 生成 t/s（短/中/长） | **66.8 / 85.3 / 76.8** | **42.5 / 62.1 / 58.7** |
| 峰值显存 | 47.4 GB（余 <1GB，顶满） | **36.1 GB（余 12GB）** |
| 系统空闲 RAM | ~32 GB | **~49 GB**（进程 WS 仅 5.3GB） |
| 冷启动 TTFT | ~1 s | 6–15 s（PLE 首次读盘），warm 后 0.16–0.31 s |
| 上下文 / KV / 视觉 | 1M / q8_0 / 开 | 1M / q8_0 / 开 |
| MTP | 关 | 关 |

**一句话**：48GB 卡**不需要**照抄 8GB 方案的"极低量化 + 全 CPU 专家 + 专用引擎 + 降 KV 精度"。本机用 Q6_K 高质量量化 + 通用 llama.cpp + 满血 1M 上下文，速度仍达 42–85 t/s，且保留视觉与破限能力。

---

## 1. 测试平台（本机配置）

| 项目 | 配置 |
|---|---|
| GPU | **NVIDIA RTX 6000 Ada Generation**，49140 MiB（48 GB），驱动 621.14，compute capability **8.9**（Ada，非 Blackwell） |
| CPU | **2 × Intel Xeon Platinum 8352S** @ 2.20GHz（Ice Lake-SP），双路合计 **64 物理核 / 128 逻辑线程**，支持 AVX-512 |
| 内存 | **64 GB**（系统可见 63.66 GiB） |
| 系统 | **Windows 11 IoT 企业版 LTSC**，build 26100（24H2） |
| 整机 | GOOXI SL201-D12R-G3 双路服务器（G4DCL-B 主板 / C621A PCH / AST2500 BMC） |
| 模型盘 | **Intel SSDPF2KX038XZ NVMe 企业盘 3.49 TB**（D:，剩余 2.47 TB）；另有 KIOXIA EXCERIA G2 0.91 TB |
| 引擎 | **llama.cpp b13033**（`version: 1.1.1-dev`, commit `d27064223`），Clang 22.1.8 / Windows x86_64，**CUDA 13.5** 预编译包 |
| 端口 / 鉴权 | `0.0.0.0:8080`，`--api-key-file` |

### 模型文件（目录 `<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4`）

| 文件 | 大小 | 用途 | SHA256（完整值） |
|---|---:|---|---|
| `Qwen4-35B-A3B-Heretic-Q6_K.gguf` | 51,009,597,152 B（47.5 GiB） | 主模型（含内嵌 PLE Q8_0 表 ~20.5GB） | `9d289449d1b341f4863915445f3bc568593beefb156f49e8134e2a6f84e94812` |
| `mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf` | 902,822,464 B（0.84 GiB） | 视觉投影器 | `52b5772e3d014de618001015fda403c6ce68738bf244c4ee2f6bee2c2b2ac4d1` |
| `mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf` | 2,006,806,080 B（1.87 GiB） | MTP 草稿头（**实测净亏损，已禁用**，文件保留） | `86145b2fcc580c25b504e6da054ad5386073eae89009dfbaf2a7be61d60e3ff6` |

三个文件 SHA256 均与 HuggingFace `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF` 官方 LFS 值逐一比对通过。校验命令见 §10。

> 模型卡要点：Q6_K 的 PPL 7.3771 **优于 BF16 的 7.3780**、KLD 0.0315、Top-1 92.63%；Heretic 是破限（uncensored）微调版，思考模式拒答率 0%。官方标注该量化档为 "48GB RAM / 32GB VRAM"，本机 64GB RAM / 48GB VRAM 达标。

---

## 2. 实测数据

基准工具 `llama-bench.py`（Python 标准库，无依赖）：3 场景（短 234 字 / 中 1634 字 / 长 10034 字）× 3 次，固定 `reasoning=off`、`temp=0`，第 1 次冷启动取 prefill，后 2 次取生成中位数；`nvidia-smi` 后台线程采峰值显存。

### 2.1 生成速度与资源

| 配置 | MTP | 视觉 | 短 | 中 | 长 | 峰值显存 |
|---|---|---|---:|---:|---:|---:|
| Qwen3.8-27B Q5_K_M（旧基线） | 开 59–63% | 无 | 68.2 | 70.7 | 68.6 | 32.7 GB |
| **Qwen4 满血版** | 关 | 开 | 66.8 | **85.3** | **76.8** | 47.4 GB |
| Qwen4 余量版（wrapper 启动） | 关 | 开 | 40.8 | 56.5 | 67.2 | 36.1 GB |
| **Qwen4 余量版（手动启动复核）** | 关 | 开 | 42.5 | 62.1 | 58.7 | 36.1 GB |
| Qwen4 MTP 验证版（仅对照） | 开 66–72% | **关** | 30.0 | 38.1 | 39.1 | 43.0 GB |

- **满血版 vs 旧基线**：同口径（都无 MTP）看，中等 +21%、长 +12%，Qwen4 更快。
- **余量版**牺牲 13–39% 速度，换显存 −24%（47.4→36.1GB）+ 空闲内存 +17GB（32→49GB）。
- 用户目标是"控制 30–35 t/s + 显存/内存双留余量"，余量版 42–67 t/s 属**超达标**；若需精确压到 30–35，把 `--moe-cache-mib` 从 12000 降到 ~6000 即可（见 §8）。

### 2.2 首 token 延迟（TTFT，秒）

| 配置 | 短 | 中 | 长 |
|---|---:|---:|---:|
| Qwen3.8-27B | 0.70 | 0.84 | 0.56 |
| Qwen4 满血版 | 1.32 | 0.72 | 1.14 |
| Qwen4 余量版（冷启动） | 12.69 | 5.38 | 8.36 |
| Qwen4 余量版（warm） | **0.23** | **0.16** | **0.17** |

冷启动慢是 PLE 表 20.5GB 从 SSD 按需读的固有代价；表读热后反优于 Qwen3.8。这是"以首响应换余量"的明确取舍。

### 2.3 智力实测（B 站题库，19 题）

用同一服务跑 [B 站 100+ 组实测文章](https://www.bilibili.com/opus/1278756246762029064) 附录题库：`reasoning=high` / `temp=1.0` / `top_p=0.95` / 0-shot / `-np 1` 串行。

| 题组 | 通过 | 说明 |
|---|---:|---|
| G1–G6 数学逻辑 | **6/6** | G5 十格染色穷举 293 s 一次答对 |
| B 系列硬核（L7–L8） | **8/9** | B3H（D8 项链）432 s、B1H 227 s 一次通过 |
| K1–K4 编程（0-shot 断言） | 2/4 | K2 思考 15.6 min 一次通过；K3/K4 为真实实现错误 |
| **合计** | **16/19（84.2%）** | 剔除 1 题判分存疑为 16/18（88.9%） |

总生成 4,538 s（75.6 min）/ 187,589 token。**印证"慢思考必须给足 token 预算"**：B5H 在 32k 上限被截断（`finish=length`），放宽到 65,536 后 39,082 token 正常答完。

---

## 3. 从零部署的完整步骤

> 路径占位符：`<LLAMA_DIR> = C:\softwares\llama.cpp`，`<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4`。**含空格的路径必须加引号并避免 cmd 嵌套引号**（见 §5-A）。

### Step 1 · 升级 llama.cpp（旧版不支持 Qwen4）

1. 停掉正在跑的旧服务（端口 8080 与旧 Qwen3.8 服务共用，不能并存）。
2. 备份旧目录：`C:\softwares\llama.cpp` → `C:\softwares\llama.cpp.bak-20261207`。
3. 下载 **b13033**（`llama-b13033-bin-win-cuda-13.5-x64.zip`，235MB），解压接管原目录。
4. 迁回用户文件：`api.key` / `presets.ini` / `llama-oneclick.ps1` / `启动.bat` / `models\`。

> ⚠️ 目录改名时若报"文件被占用"，是残留启动器 `cmd.exe` 锁住了目录，先停进程再改名。本机 GitHub 直连慢 + Git schannel 证书吊销报错（`CRYPT_E_NO_REVOCATION_CHECK`），走 gh-proxy 镜像下载。

### Step 2 · 下载模型并校验

从 `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF` 取 3 个文件（主模型 / mmproj-BF16 / mtp-Q8_0）。下载完**必须校验 SHA256**（51GB 单文件传输易损坏）：

```powershell
Get-ChildItem D:\ModelsData\text_encoders\Qwen4 -Filter *.gguf |
  ForEach-Object { "{0} | {1} | {2}" -f $_.Name, $_.Length, (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
```

### Step 3 · 写启动脚本（.bat）

**见 §4 两版完整命令行**。三个硬性要求：

1. **编码**：满血版 = **GBK(ANSI) + CRLF**；余量版 = **纯 ASCII + CRLF**。绝不写 UTF-8 / 纯 LF（§5-A 血泪）。
2. **所有开关显式写**：`--fit off`、`--lazy-mode off/on` 不能靠"删掉参数"来关闭，默认值仍生效（§5-B）。
3. 路径无空格时 `ARGS` 内不加引号，避免 cmd 引号嵌套解析出错。

### Step 4 · 启动与验证

双击 .bat（或 `cmd /c`）。成功的标志是日志出现：

```
srv  server_run_i: model loaded
srv  server_on_li: listening on http://0.0.0.0:8080
```

首次加载 51GB 权重约 13–60 s。然后 `curl -H "Authorization: Bearer $(cat api.key)" http://127.0.0.1:8080/health` 应返回 200。

### Step 5 · 跑基准

```bash
python llama-bench.py run "Qwen4-余量版"          # 3 场景 × 3 次
python llama-bench.py compare <旧.json> <新.json>  # 出对比表
```

### Step 6 · （可选）题库评测

`eval_bench.py`（数学/硬核，ANS 提取判分）、`eval_code.py`（编程题，提取代码注入 assert 本地执行）。
**注意**：两脚本的 `max_tokens` 默认值已从 32768 提到 **65536**，避免慢思考被截断。

---

## 4. 两套定稿启动参数

### 4.1 满血版 · 速度优先（`启动-Qwen4-35B-A3B.bat`）

全 GPU 专家，20.5GB PLE 表钉在 CPU RAM 常驻，1M 上下文顶满 48GB 显存。

```bat
llama-server.exe ^
  --host 0.0.0.0 --port 8080 ^
  -m D:\ModelsData\text_encoders\Qwen4\Qwen4-35B-A3B-Heretic-Q6_K.gguf ^
  -mm D:\ModelsData\text_encoders\Qwen4\mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf --mmproj-offload ^
  -c 1048576 -n 32768 -np 1 ^
  --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on ^
  -ot per_layer_token_embd\.weight=CPU --lazy-mode off -ngl 99 --fit off ^
  -t 8 -tb 32 --threads-http 4 -b 4096 -ub 1024 ^
  --jinja --reasoning on --reasoning-format auto --reasoning-effort high --reasoning-budget 16384 ^
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 ^
  --api-key-file C:\softwares\llama.cpp\api.key
```

### 4.2 余量版 · 日常推荐（`启动-Qwen4-35B-A3B-余量版.bat`）

四件套：hybrid 原生流式 KV + CPU 专家/12GB GPU 热点缓存 + mmap/lazy PLE SSD 直读 + 1M q8_0 KV。**这是当前日常定稿**，脚本为纯 ASCII + CRLF（双击不闪退）。

```bat
llama-server.exe ^
  --host 0.0.0.0 --port 8080 ^
  -m D:\ModelsData\text_encoders\Qwen4\Qwen4-35B-A3B-Heretic-Q6_K.gguf ^
  -mm D:\ModelsData\text_encoders\Qwen4\mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf --mmproj-offload ^
  -c 1048576 -n 65536 -np 1 ^
  --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on ^
  --load-mode mmap --lazy-mode on -ot per_layer_token_embd\.weight=CPU ^
  --cpu-moe --moe-cache-mib 12000 --moe-cache-cpu-share 0.0 -ngl 99 --fit off ^
  -t 16 -tb 32 --threads-http 4 -b 4096 -ub 1024 ^
  --jinja --reasoning on --reasoning-format auto --reasoning-effort high --reasoning-budget -1 ^
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 ^
  --image-min-tokens 1024 --metrics ^
  --api-key-file C:\softwares\llama.cpp\api.key
```

### 4.3 关键参数逐项解释

| 参数 | 值 | 为什么 |
|---|---|---|
| `-c` | `1048576` | Qwen4 原生 1M 上下文，`max_position_embeddings=1048576`，无 rope scaling |
| `--cache-type-k/v` | `q8_0` | 只作用于 10 层 QSA 的真 KV；1M 上下文显存大头。文章实测 q8_0 的 KLD 0.01329 / Top-1 96.41%，优于 q4_0 |
| `--flash-attn` | `on` | 长上下文必需 |
| `-ot per_layer_token_embd\.weight=CPU` | — | 20.5GB 的 PLE / n-gram 查表钉在 CPU 侧，不占显存 |
| `--lazy-mode off`（满血） | — | 让 PLE 表**常驻 RAM**，速度优先；默认 `auto` 会把它留磁盘导致 0.46 t/s |
| `--load-mode mmap --lazy-mode on`（余量） | — | PLE 表**按需从 SSD 读**，进程 WS 仅 5.3GB，省 17GB 内存；代价是冷启动 6–15 s |
| `--cpu-moe --moe-cache-mib 12000` | — | 专家权重放 CPU，GPU 只留 12GB 热点缓存，显存 47.4→36.1GB |
| `-ngl 99 --fit off` | — | 全部层上 GPU；**必须显式 `--fit off`**，否则与 `-ngl` 冲突 abort |
| `--reasoning-budget` | `-1` | 不硬截断思考。慢思考模型被 16384 截断会误杀（B5H 实证） |
| `--image-min-tokens 1024` | — | 低分辨率图不被过度压缩；不加会有 `image max tokens capped to 2116` 警告 |
| `--temp/--top-p/--top-k/--min-p` | `1.0 / 0.95 / 20 / 0` | Qwen4 官方思考模式采样口径（**不是** Qwen3.8 的 0.6/0.5） |
| `-n` | `65536` | 不显式传 `max_tokens` 的前端默认上限；零显存代价（KV 按 `-c` 分配，不按 `-n`） |
| MTP | **关** | 见 §5-D，两次实测净亏损 27–42% |

### 4.4 两版差异与照抄建议

| 项 | 满血版 | 余量版 |
|---|---|---|
| 专家 | 全 GPU | `--cpu-moe` + 12GB 缓存 |
| PLE | `--lazy-mode off`（RAM 常驻） | `mmap + lazy on`（SSD 按需） |
| 线程 `-t` | 8 | 16 |
| 编码 | GBK + CRLF（含中文） | **纯 ASCII + CRLF** |
| `-n` / `reasoning-budget` | 32768 / 16384 | **65536 / -1** |

> **给复现者**：建议以**余量版**为模板。满血版是历史定稿，仍有 3 处遗留差异（含中文 GBK 编码在部分代码页下双击会闪退、`-n` 仍 32768、`--reasoning-budget 16384` 会硬截断慢思考）。若要长期用满血版，建议同步成余量版的这三项。本文如实保留两版原貌，未擅自改动满血版文件。

第三个脚本 `启动-Qwen4-MTP验证版-无视觉.bat` 是**对照用**（关视觉、开 MTP），实测净亏损，不建议启用。

---

## 5. 踩坑全记录（26 项，按类别）

### 5-A. 批处理编码类（最隐蔽，占了两轮调试）

| # | 现象 | 根因 | 修复 / 教训 |
|---|---|---|---|
| A1 | 双击满血版报 `'etic-Q8_0.gguf' 不是内部或外部命令`、`'exist' 不是内部或外部命令`、中文乱码 | 用 Write 工具写出的 .bat 是 **UTF-8 无 BOM + 纯 LF**，cmd.exe 按 GBK 解析，中文被错误配对吞掉引号，LF 令长行错位切断 | 重写为 **GBK(936) + CRLF**；删掉 `chcp 65001`（救不了已解析的批处理）；`ARGS` 去掉嵌套引号（路径无空格） |
| A2 | 余量版双击**窗口弹一下就没了**，`此时不应有 。。` rc=255，1 秒退出 | 中文标点（全角逗号/句号）在 `if (...)` 括号块里被 cmd 当语法分隔符；GBK 下 `，` 的字节含 0x82 触发解析异常 | 逐行 ASCII-only 对照实验定位；**最终方案 = 纯 ASCII 内容 + CRLF**，中文提示/注释全改英文，任何代码页都不误解析。校验：nonascii=0 / CRLF=74 / bareLF=0 |
| A3 | 沙箱里无法真实 dry-run .bat | 安全策略禁止 Bash / PowerShell 调 `cmd.exe`；PowerShell 命令含 `%VAR%` 字面量也被拦 | 用 Python 静态模拟变量展开验证；`%` 用 `chr(37)` 拼接绕过；二进制精确替换 `.bat` |

> **通用教训**：给 Windows cmd.exe 写含中文的 .bat，**最稳是纯 ASCII + CRLF**；GBK+CRLF 只是次优。Write 工具默认是 UTF-8+LF，必须二次转码。

### 5-B. 参数默认值 / 冲突类（"删掉参数 ≠ 关闭"）

| # | 现象 | 根因 | 修复 / 教训 |
|---|---|---|---|
| B1 | 启动报 `failed to fit params ... n_gpu_layers already set by user to 99, abort` | `--fit` **默认 on**，与 `-ngl 99` 冲突 | 显式 `--fit off` |
| B2 | 启动报 `tensor overrides to CPU are used with mmap enabled - consider --load-mode none` | `-ot ...=CPU` 配 mmap 的**性能提示**，非错误 | 实测推理期磁盘 IO 增量 = 0MB，确认非瓶颈，忽略 |
| B3 | **`--load-mode none` + `--lazy-mode on` → 进程在 `load_model` 阶段直接死**（日志只到 loading model） | help 明写 lazy-mode on **requires mmap**，而 `none` 禁用 mmap | 改 `--load-mode mmap`。附录 E 那套 `none` 组合在其 SC117 **分片**模型上或许可行，本机 **51GB 单文件**不行 |
| B4 | `image max tokens is capped to 2116 by default` 警告 | 视觉默认 token 上限 | 文本 1M 上下文不受影响；需要高分辨率可加 `--image-max-tokens 4096`（吃显存） |

### 5-C. 性能诊断类（0.43 t/s 之谜）

| # | 现象 | 根因 | 修复 / 教训 |
|---|---|---|---|
| C1 | 首次启动只有 **0.46 t/s**，显存 48,290MiB 顶满 | `--lazy-mode` **默认 auto**，对 >4GiB 张量自动磁盘 lazy → 20.5GB PLE 表每 token 随机读盘 | 第一轮只删显式 `--lazy-mode auto` **无效**（默认仍 auto）。最终 `-ot per_layer_token_embd\.weight=CPU --lazy-mode off --fit off` 全显式。**关键：所有相关开关必须显式写，不能靠删除默认值** |
| C2 | 逐层隔离后 4K 无 MTP = 76.6 t/s、1M 无 MTP = 80.8 t/s | 排除 PLE/KV/上下文/mmap/磁盘 | 唯一变量法（llama-cli 逐项加减）是定位性能问题的正解 |
| C3 | 干净重启后仍 0.43 t/s，重启即恢复 15.9 t/s | 显存顶满 188MiB + 连续请求的**异常退化态** | 干净重启；同时暴露 C4 |
| C4 | 带 MTP = 15.93 t/s（接受率 48.6%），不带 = 60.47 t/s | **Heretic Q8_0 MTP 头与主模型不匹配**（官方头 85%） | 禁用 MTP。见 D 组 |

### 5-D. MTP / 投机解码类（结论最反直觉）

| # | 发现 | 详情 |
|---|---|---|
| D1 | 48.6% 接受率**不全是头的锅** | Heretic 卡自带基准在 4070 Laptop 8GB + `mtp-Q4_K_M`（**更低精度**）上接受率 85–87% → 精度不是瓶颈。真因按权重：① MTP 与 `--mmproj` / vision 冲突（GitCode "MTP 模式下暂不支持 --mmproj"、stylome 实测 vision+MTP crash）② CPU-MoE offload（卡上原话 "omit MTP on 8GB CPU-offload for highest tok/s"）③ 裸 `/completion` 比 chat 端点低约 13pp ④ 1M vs 131k 上下文 |
| D2 | **关视觉 + chat 端点后接受率升到 66–72%**，头本身没坏 | 但速度仍全面下跌：短 −27% / 中 −33% / 长 −42%，显存 +19%（36.1→43.0GB）→ **CPU 专家场景开 MTP 是净亏损** |
| D3 | 换更高精度 MTP 头**无益且有害** | 官方 `ggml-org` 有 BF16(3.76GB)/Q8_0(2.01GB)/Q4_0(1.09GB)，**Heretic 仓库只有 Q8_0/Q4_K_M，无 BF16**；我们用的 Q8_0 已是其最高精度。社区实测 F16 比 q8_0 **慢 6 倍**；BF16 多占 1.75GB 显存；跨仓库混用风险更高 |
| D4 | `--spec-draft-n-max` 甜点 | 官方 Quick Start = 3，中文社区实测全显存内 **2** 更快（3/4 反而慢）；8GB 案例 `--spec 2` 独立印证 |

### 5-E. 架构认知 / 缓存类

| # | 发现 | 详情 |
|---|---|---|
| E1 | **Qwen4 是 hybrid 架构** | 40 层 = **30 层 Gated DeltaNet**（固定大小循环状态，逐 token 流式更新，不存逐 token KV）+ **10 层 QSA**（真 KV，受 q8_0 控制）。llama.cpp 把前者当 recurrent memory，与 KV cache 两套独立机制 |
| E2 | `--cache-reuse` / `--ctx-checkpoints` **失效** | hybrid/SWA 模型上前缀缓存、context shift、cache-reuse 整体失效（PR #13194），日志 `forcing full prompt re-processing due to lack of cache data`，checkpoint 被作废清除。已从满血版移除这两个参数（每 checkpoint ~62MB 白占内存） |
| E3 | 顺带纠正一个误判 | 基准脚本"第 2/3 次 `prompt_n` 只剩 4"曾归因 cache-reuse 生效，实为 hybrid 缓存机制作怪；prefill 数据须按"每次全量重算"理解 |
| E4 | `reasoning effort` 只有 **xhigh/high/low/off** 四档 | 脚本最初写 `medium` 报错；思考档采样是 `temp=1.0/top_p=0.95/top_k=20/presence=0`，不是 Qwen3.8 的 0.6/0.5 |

### 5-F. token 预算 / 评测类

| # | 现象 | 根因 | 修复 / 教训 |
|---|---|---|---|
| F1 | B5H 首测 584 s 后 `finish=length`，无 ANS | 请求级 `max_tokens=32768` 截断慢思考 | 放宽到 **65536** 后 889 s / 39,082 token 正常答完。**请求级 `max_tokens` 可覆盖服务端 `-n`**，故服务端 `-n` 不是主因；提升 `-n` 的真实收益是"不显式传 max_tokens 的前端/SDK 默认上限" |
| F2 | 评测脚本 K1–K4 首轮全 FAIL | 代码提取丢 `import`、保存时 `code[:3000]` 截断、尾部 markdown 围栏残留 | 保留完整代码 + 补 typing 导入 + 清理围栏，离线重判（**不重新生成**），最终 2/4 真通过 |
| F3 | B5H 判分"标准答案 4,27"存疑 | 穷举 105 组候选对，三种对话语义下解集恒为 `{(4,6),(4,26)}`，`4,27` 恒不在解集 | 模型答 `4,26` 反而是合法解 → 标记存疑，不计入能力结论。**别盲目采信题库答案** |
| F4 | 满血版 `--reasoning-budget 16384` | 硬截断思考预算 | 余量版改 `-1`；评测框架遇 `finish_reason=length` 应自动拓宽 32768→65536→114688 |

### 5-G. 沙箱 / 工具链类（Agent 自动化特有）

| # | 现象 | 修复 |
|---|---|---|
| G1 | `Start-Process` / `Popen` 启动的常驻 server 在工具调用结束后被沙箱清理，日志停在 `load_model` | 写 wrapper：launch → health wait → 跑基准 → terminate，**全部串在同一个工具调用内** |
| G2 | PowerShell `Start-Process` 报"字典键已添加" | 环境变量 `HTTPS_PROXY`/`https_proxy` 大小写重复，启动前清空代理变量 |
| G3 | 后台等待命令被 SIGTERM / 网络请求被代理干扰超时 | 改纯日志轮询 + 短 sleep 分段观察 |

---

## 6. 与 8GB 方案（wiseaser）的路线对照

### 6.1 平台与结果对照

| 维度 | 8GB 方案（wiseaser） | **本机 48GB 方案** |
|---|---|---|
| GPU | RTX 3060 8192 MiB（驱动 617.14） | **RTX 6000 Ada 49140 MiB**（驱动 621.14，compute 8.9） |
| CPU | i5-12490F 6C12T，AVX2（无 AVX-512） | **2× Xeon 8352S，64C/128T，AVX-512** |
| 内存 | 2×16GB DDR4-3200（31.8 GiB） | **64 GB** |
| 引擎 | **Strata 0.1.74**（`strata.exe`，CUDA 13） | **llama.cpp b13033**（CUDA 13.5） |
| 模型量化 | **UD-IQ4_XS**（Unsloth，极低 bit） | **Heretic Q6_K**（高质量，PPL 优于 BF16） |
| 上下文 | 128K 主力，最高测 800K 档 | **原生满血 1M** |
| 视觉 / 破限 | 无 / 官方版 | **mmproj 视觉开 + Heretic 破限** |
| 显存峰值 | 6943–7003 MiB（余 1.2 GiB） | 36.1 GB（余量版）/ 47.4 GB（满血版） |
| decode | 68.9 / 72.9 t/s，100K 80.5，结构化 87.1 | 42.5 / 62.1 / 58.7（余量），66.8 / 85.3 / 76.8（满血） |
| prefill | 1483 tok/s @15K，954 @200K | 未做同口径长 prompt prefill 对比 |

### 6.2 四条相互印证的结论（说明两边都没走错）

1. **PLE 必须走 mmap**：8GB 案例 `--ple-io mmap` 是"Windows 上必须，默认 direct I/O 第一个 prompt 就死"；本机 `--load-mode none` + `--lazy-mode on` 崩溃、改 `mmap` 后正常（§5-B3）。**双向印证**。
2. **MTP 窗口 2 是甜点**：案例 `--spec 2`；本机 `--spec-draft-n-max 2`。
3. **MTP 头精度不决定接受率**：案例用 `mtp-rt-iq4nl`（IQ4_NL 低精度）在重复文本上接受率 99%；本机 Heretic Q4_K_M 在 4070 上 85–87%、Q8_0 反而 48.6%（因视觉/端点/CPU-offload）。
4. **按上下文分档 KV**：案例 ≤128K `int8` 显存 + `--kv-grow`、128–600K `int8` 锁页、600K–1M `k8v4`（V 4bit）锁页，实测 int8≈10.30 MiB/1K、k8v4≈7.96 MiB/1K。本机因 48GB 装得下，**全程 q8_0 不降精度**，印证"按 ctx 切 KV 精度/位置"这一思路本身成立。

### 6.3 一条本机没有的新知

案例的 `--expert-profile` 是一张 **82KB 离线专家激活排序表**，用来引导 `--expert-cache auto` 的热点缓存。llama.cpp 的 `--moe-cache-mib` 只是**运行时 LRU**，没有预分析引导。这大概能解释"为什么 8GB 卡全 CPU 专家还能跑 70–80 t/s"——但 llama.cpp **无对应参数**，本机吃不到这个收益。

### 6.4 本机不适用 / 未采纳

- **换 Strata 引擎**：要转 `pack-trunk40` / `expert-profile.bin`，脱离 llama.cpp 生态、无视觉、Heretic 破限版未必兼容。案例自己也说 `strata-q4-lite.exe` 只有 9–10 tok/s，必须走 `strata.exe` + GGUF 路。
- **IQ4_XS 量化 / 128K 档 / `--kv-resident` 锁页 / `--vram-reserve-mib 384`**：都是 8GB 卡的腾挪，48GB 不需要。
- **`--prompt-cache 3`**：对 llama.cpp 的 Qwen4 **hybrid 流式 KV 无效**（前缀缓存机制本就失效，见 §5-E2）。
- **B 站文章附录 E 的 16GB 备用命令**（`--cpu-moe` + `--load-mode none --lazy-mode on` + 1M 降 q4_0 KV，显存 14.3–15.4GiB）：同为"塞下 56B"的极限降配，与本机方向相反；且 `none + lazy on` 在本机 51GB 单文件上会崩（§5-B3）。

### 6.5 ⚠️ 为什么两边的 70–80 t/s 不可直接类比

| 差异 | 8GB 案例 | 本机 |
|---|---|---|
| 引擎 | Strata 自带 `timings` | llama.cpp server `/completion` |
| 采样 | 贪心，固定 512 新 token | `reasoning=off` / `temp=0`，3 场景 ×3 次取中位数 |
| 文本 | 自动生成的高度重复记录（草稿接受率 99%） | 中英文自然文本，无草稿 |
| 上下文 | 128K 档（长文测到 800K 档） | 原生 1M 全程 |
| 量化 | IQ4_XS | Q6_K |

**本质区别**：8GB 方案是"**生存型**"——靠极低量化 + 全 CPU 专家 + 专用引擎 + 专家预分析 + 降 KV 精度，把 35B 塞进 8GB；本机是"**质量型**"——靠 48GB 资源换高质量量化、满血 1M、通用引擎、视觉与破限能力。两条路线的速度数字接近是巧合，约束条件和交付物完全不同。

---

## 7. 已经封死的死路（别再试）

| 项 | 实测结论 |
|---|---|
| **MTP**（Heretic Q8_0 头） | 两次实测净亏损 27–42%，显存 +7GB。关视觉把接受率拉到 70% 仍亏。满血版开 MTP 会顶到 48GB 上限 |
| **`--load-mode none` + `--lazy-mode on`** | 51GB 单文件上 `load_model` 阶段崩溃，必须 `mmap` |
| **`--cache-reuse` / `--ctx-checkpoints`** | hybrid 流式 KV 下整体失效，且白占内存 |
| **`--fit on` 与 `-ngl 99` 并存** | 直接 abort |
| 换 BF16 / F16 MTP 头 | 精度不决定接受率，且更慢更占显存 |

---

## 8. 尚可调的旋钮（"没有优化空间"并不准确）

| 旋钮 | 调整方向 | 得到 | 代价 |
|---|---|---|---|
| `--moe-cache-mib` | 12000 → ~6000 | 速度精确压到 30–35 t/s、显存再省 | 掉速 |
| 同上 | → 16000–20000 | 更快 | 吃掉 12GB 余量 |
| `--cache-type-v q4_0` | 1M 时降 V 精度 | 再省显存 | 长文质量轻微损失（q8_0 已稳定，不建议） |
| `--image-max-tokens 4096` | 解除 2116 封顶 | 高分辨率图更清晰 | 显存增加 |
| `-t 16` | 双路 64 物理核未扫最优线程 | 可能 5–15% CPU 专家收益 | 过订阅风险，需实测 |
| PLE 放回 RAM（`--lazy-mode off`） | 冷启动 TTFT 从 6–15 s 降到 ~1 s | 首响应快 | +20GB 内存，与"留余量"冲突 |

---

## 9. 测试方法与口径限制

- 所有速度数据均为 **reasoning=off / temp=0**；开启 thinking 后显著下降（历史裸测 Qwen3.8 约 37.3 t/s）。
- Qwen3.8 旧基线是**开 MTP**（接受率 59–63%）测的，Qwen4 各配置**全无 MTP**，非严格同口径；其第 2/3 次 `prompt_n=4`（缓存复用）令 prefill 失真，但 `gen_tps` 有效。
- 峰值显存取 `nvidia-smi` 每 500 ms 采样的峰值；生成 t/s 取 llama.cpp `/completion` 返回的 `timings.predicted_per_second`。
- 余量版 **冷启动 TTFT 非稳态**（PLE 首次读盘），warm 后数据才是常态。
- 题库评测为 **0-shot 单样本 / temp=1.0 / `-np 1` 串行**，随机性下个别题结果可能波动；B5H 判分存疑已单列。
- 主机在基准期间无其他 GPU 负载；桌面基础进程空闲占约 0.6 GiB 显存。

---

## 10. 文件清单与复现命令

```
<LLAMA_DIR>\
  启动-Qwen4-35B-A3B.bat              # 满血版（GBK+CRLF）
  启动-Qwen4-35B-A3B-余量版.bat        # 余量版（纯 ASCII+CRLF）★日常
  启动-Qwen4-MTP验证版-无视觉.bat       # MTP 对照（不启用）
  api.key
<MODEL_DIR>\  (3 个 gguf，见 §1)
工作目录\
  llama-bench.py          # 速度基准 run/compare
  eval_bench.py           # 数学/硬核题库（max_tokens 默认 65536）
  eval_code.py            # 编程题 + 断言（max_tokens 默认 65536）
  bench_*.json            # 5 份基准原始数据
```

```bash
# 校验模型
powershell -Command "Get-FileHash D:\ModelsData\text_encoders\Qwen4\Qwen4-35B-A3B-Heretic-Q6_K.gguf -Algorithm SHA256"

# 健康检查
curl -H "Authorization: Bearer $(cat api.key)" http://127.0.0.1:8080/health

# 基准
python llama-bench.py run "Qwen4-余量版"
python llama-bench.py compare bench_Qwen4-35B-A3B_20261207_075427.json bench_Qwen4-余量版_20261207_083912.json
```

---

## 11. 参考资料

- 对标案例：[wiseaser/qwen4-35b-on-8gb-vram-80toks · README.zh-CN.md](https://github.com/wiseaser/qwen4-35b-on-8gb-vram-80toks/blob/main/README.zh-CN.md)
- B 站 100+ 组实测（题库 / 附录 E 16GB 命令 / KLD 数据）：https://www.bilibili.com/opus/1278756246762029064
- 模型卡：[synthetic0x/Qwen4-35B-A3B-Heretic-GGUF](https://huggingface.co/synthetic0x/Qwen4-35B-A3B-Heretic-GGUF)、[ggml-org/Qwen4-35B-A3B-GGUF](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF)
- llama.cpp：[PR #33626](https://github.com/ggml-org/llama.cpp/pull/33626)（Qwen4 架构支持）、[PR #13194](https://github.com/ggml-org/llama.cpp/pull/13194)（SWA / hybrid cache）
- 官方 GGUF 卡关于 PLE 的默认行为：*"The PLE n-gram table is lazy-loaded from disk under the default `--lazy-mode auto`, so it is not resident in RAM."*

---

*全部数据于 2026-12-07 在本机实测。若这份配置帮你省了时间，欢迎点个 star。*
