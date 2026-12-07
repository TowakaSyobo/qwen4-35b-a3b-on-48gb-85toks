# 上传包清单

 > 🌐 **中文** | [English](MANIFEST-EN.md)

本文件夹是报告 [`README.zh-CN.md`](README.zh-CN.md) **§10「文件清单与复现命令」**（英文主页 [`README.md`](README.md)）的落地打包，可直接整体拖进 GitHub 仓库。

- 打包时间：2026-12-07
- 共 **27 个文件**（根目录 14 + `data/` 9 + `reports/` 4），全部为文本，总计不到 1 MB，远小于 GitHub 单文件 100 MB 限制
- 复现步骤见 [`REPRODUCE.md`](REPRODUCE.md)（英文版 [`REPRODUCE-EN.md`](REPRODUCE-EN.md)），完整性校验见 `SHA256SUMS.txt`

> ⚠️ **两项刻意排除**：真实 `api.key` 与 3 个 `.gguf` 模型文件（合计约 54 GB）。**不要**把它们加进上传包。

---

## 1. 根目录 · 文档与配置

| 文件 | 大小 | 编码 | 说明 |
|---|---:|---|---|
| `README.md` | — | UTF-8 / LF | 英文主报告（GitHub 仓库首页）；中文版见 `README.zh-CN.md` |
| `README.zh-CN.md` | — | UTF-8 | 中文主报告 |
| `MANIFEST.md` | — | UTF-8 | 本文件 |
| `MANIFEST-EN.md` | — | UTF-8 | 本文件英文版 |
| `REPRODUCE.md` | — | UTF-8 | §10 复现命令的可执行版，含路径变量与期望 SHA256 |
| `REPRODUCE-EN.md` | — | UTF-8 | 上条的英文版 |
| `SHA256SUMS.txt` | — | UTF-8 | 除自身外全部包文件的 SHA256，用于 `sha256sum -c` |
| `.gitignore` | — | ASCII | 排除 `api.key` / `*.key` / `*.gguf` / Python 缓存（`__pycache__`、`*.pyc`）与系统杂项（`Thumbs.db`、`Desktop.ini`） |
| `api.key.example` | 33 | ASCII | 密钥占位模板，复制为 `api.key` 后填自己的随机值 |

## 2. 根目录 · 启动脚本

原本位于 `<LLAMA_DIR> = C:\softwares\llama.cpp`，与 `llama-server.exe` 同目录。上传包内平铺到根目录。

| 文件 | 大小 | 编码 / 行尾 | 说明 |
|---|---:|---|---|
| `启动-Qwen4-35B-A3B-余量版.bat` | 2,897 | **纯 ASCII + CRLF** | ★ **日常定稿**。参数见 README §4.2，双击不闪退 |
| `启动-Qwen4-35B-A3B.bat` | 3,933 | **GBK(936) + CRLF** | 满血版（速度优先），README §4.1 |
| `启动-Qwen4-MTP验证版-无视觉.bat` | 2,840 | **GBK(936) + CRLF** | MTP 对照组，**实测净亏损，不启用** |

> 🔒 **编码不可改**：这两个 GBK 脚本在 GitHub 网页上会显示乱码，但文件本身是能正常双击运行的。**切勿为了网页显示转成 UTF-8/LF** —— 那正是 README §5-A 记录的闪退根因。若需在线阅读，另存一份 `.txt` 副本即可。

## 3. 根目录 · 工具脚本

原本位于工作目录 `C:\work\2026-12-07-02-24-35`。三个脚本均只用 Python 标准库，无第三方依赖。

| 文件 | 大小 | 说明 |
|---|---:|---|
| `llama-bench.py` | 11,663 | 速度基准 `run` / `compare`；采 `timings.predicted_per_second` 与 `nvidia-smi` 峰值显存 |
| `eval_bench.py` | 10,239 | 题库评测 `smoke` / `math` / `hard`，ANS 提取判分；`max_tokens=65536` |
| `eval_code.py` | 8,302 | 编程题 `all`，提取代码注入 assert 本地执行；`max_tokens=65536` |

## 4. `data/` · 原始结果 JSON

| 文件 | 大小 | 说明 |
|---|---:|---|
| `bench_Qwen3.8-27B_20261207_070537.json` | 4,225 | 旧基线（开 MTP） |
| `bench_Qwen4-35B-A3B_20261207_075427.json` | 4,212 | 满血版 |
| `bench_Qwen4-余量版_20261207_083912.json` | 4,218 | 余量版（wrapper 启动） |
| `bench_Qwen4-余量版-手动启动复核_20261207_090043.json` | 4,235 | 余量版（手动双击复核）★ |
| `bench_Qwen4-MTP验证版_20261207_085308.json` | 4,248 | MTP 对照 |
| `eval_result_math.json` | 4,692 | G1–G6 逐题结果（附加证据） |
| `eval_result_hard.json` | 6,446 | B 系列逐题结果（附加证据） |
| `eval_code_result.json` | 20,844 | K1–K4 生成代码与断言（附加证据） |
| `eval_b5h_retry.json` | 143 | B5H 放宽 65536 后的补测（附加证据） |

> §10 原文只写 `bench_*.json`（5 份）；下面 4 份 `eval_*.json` 是评测报告 `reports/评测报告-Qwen4-B站题库实测.md` 引用的原始结果，一并附上便于复核，不需要可删。

## 5. `reports/` · 附属报告

| 文件 | 大小 | 说明 |
|---|---:|---|
| `对比报告-Qwen4-35B-vs-Qwen3.8-27B.md` | 6,068 | Qwen4 满血/余量 vs Qwen3.8-27B 的速度、资源、智力三维对照 |
| `Comparison-Report-Qwen4-vs-Qwen3.8-27B-EN.md` | 6,585 | 对比报告英文版 |
| `评测报告-Qwen4-B站题库实测.md` | 8,365 | 19 题实测逐题结果、失败归因、6 条口径限制 |
| `Evaluation-Report-Qwen4-Bilibili-Question-Set-EN.md` | 10,291 | 评测报告英文版 |

---

## 6. 排除项（不在包内）

### 6.1 `api.key` — 真实鉴权密钥

本机文件 8 字节，位于 `C:\softwares\llama.cpp\api.key`。上传等同泄露，用 `api.key.example` 代替，并已写入 `.gitignore`。

### 6.2 三个 `.gguf` — 合计约 54 GB

位于 `<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4`，从 HuggingFace `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF` 下载后自行校验（命令见 `REPRODUCE.md` / `REPRODUCE-EN.md` Step 1）。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `Qwen4-35B-A3B-Heretic-Q6_K.gguf` | 51,009,597,152 | `9d289449d1b341f4863915445f3bc568593beefb156f49e8134e2a6f84e94812` |
| `mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf` | 902,822,464 | `52b5772e3d014de618001015fda403c6ce68738bf244c4ee2f6bee2c2b2ac4d1` |
| `mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf` | 2,006,806,080 | `86145b2fcc580c25b504e6da054ad5386073eae89009dfbaf2a7be61d60e3ff6` |

GitHub 单文件上限 100 MB（LFS 单文件 2 GB），47.5 GiB 主模型无论如何不能直接上传；且 MTP 头已禁用，非必需。

---

## 7. 上传 GitHub 前检查

1. **确认 `.gitignore` 生效**：`git status` 里不应出现 `api.key` 或 `*.gguf`。
2. **不要批量转码 `.bat`**：见第 2 节红字；若 Git 报 `LF will be replaced by CRLF`，属正常，但**不要**让编辑器把行尾改成 LF。
3. **中文文件名**：3 个 `.bat`、部分 `data/*.json`、`reports/*.md` 含中文。GitHub 网页与主流 Git 客户端均支持；若你的工具链有问题，改成英文名时记得同步修改 `README.md` / `README.zh-CN.md` §10 与 `REPRODUCE.md` / `REPRODUCE-EN.md` 中的引用。
4. **路径是本机绝对路径**：`README.md` / `README.zh-CN.md` 与脚本内的 `C:\softwares\llama.cpp` / `D:\ModelsData\...` 是实测机路径，复现者需按 `REPRODUCE.md` / `REPRODUCE-EN.md` 开头的路径变量自行替换。
5. **校验完整性**：`sha256sum -c SHA256SUMS.txt`（Windows 替代命令见 `REPRODUCE.md` / `REPRODUCE-EN.md` 末节）。

```bash
git init && git add . && git status   # 先过一眼，确认无 key / 无 gguf
```
