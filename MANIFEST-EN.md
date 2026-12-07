# Upload Package Manifest

> 🌐 **English** | [中文版](MANIFEST.md)

This folder is the packaged version of §10 ("File Manifest and Reproduction Commands") in [README.md](README.md) (Chinese: [README.zh-CN.md](README.zh-CN.md)). Copy the whole folder into a GitHub repo as-is.

- Packaged: 2026-12-07
- 27 files total (root 14 + `data/` 9 + `reports/` 4); all text, well under 1 MB in total — far below GitHub's 100 MB per-file limit
- Reproduction steps: see [REPRODUCE-EN.md](REPRODUCE-EN.md) (English) / [REPRODUCE.md](REPRODUCE.md) (中文); integrity checksums: `SHA256SUMS.txt`

> ⚠️ **Two deliberate exclusions**: the real `api.key` and the 3 `.gguf` model files (~54 GB total). **Do not** add them to the upload package.

---

## 1. Root · Documents and config

| File | Size | Encoding | Description |
|---|---:|---|---|
| `README.md` | — | UTF-8 / LF | Main report, **English** (GitHub homepage); Chinese version at `README.zh-CN.md` |
| `README.zh-CN.md` | — | UTF-8 | Main report, Chinese |
| `MANIFEST.md` | — | UTF-8 | This manifest (Chinese) |
| `MANIFEST-EN.md` | — | UTF-8 | This manifest (English) |
| `REPRODUCE.md` | — | UTF-8 | Executable version of §10's commands, with path variables and expected SHA256 (Chinese) |
| `REPRODUCE-EN.md` | — | UTF-8 | Same, English |
| `SHA256SUMS.txt` | — | UTF-8 | SHA256 of every package file except itself, for `sha256sum -c` |
| `.gitignore` | — | ASCII | Excludes `api.key` / `*.key` / `*.gguf` / Python caches (`__pycache__`, `*.pyc`) and OS junk (`Thumbs.db`, `Desktop.ini`) |
| `api.key.example` | 33 | ASCII | Key placeholder template; copy to `api.key` and fill in your own random value |

## 2. Root · Launch scripts

These lived beside `llama-server.exe` in `<LLAMA_DIR> = C:\softwares\llama.cpp`; in this package they sit flat in the root.

| File | Size | Encoding / line endings | Description |
|---|---:|---|---|
| `启动-Qwen4-35B-A3B-余量版.bat` | 2,897 | **pure ASCII + CRLF** | ★ **Daily finalization**. Params in README §4.2; double-click won't flash-crash |
| `启动-Qwen4-35B-A3B.bat` | 3,933 | **GBK(936) + CRLF** | Full-strength (speed first), README §4.1 |
| `启动-Qwen4-MTP验证版-无视觉.bat` | 2,840 | **GBK(936) + CRLF** | MTP control group, **measured net loss, not enabled** |

> 🔒 **Do not change the encodings**: the two GBK scripts look garbled in GitHub's web UI, but the files themselves run fine on double-click. **Do not convert them to UTF-8/LF for web display** — that is exactly the flash-crash root cause recorded in README §5-A. If online reading is needed, keep a separate `.txt` copy.

## 3. Root · Tool scripts

These originally lived in the working directory `C:\work\2026-12-07-02-24-35`. They use only the Python standard library — no third-party dependencies.

| File | Size | Description |
|---|---:|---|
| `llama-bench.py` | 11,663 | Speed benchmark `run` / `compare`; samples `timings.predicted_per_second` and `nvidia-smi` peak VRAM |
| `eval_bench.py` | 10,239 | Question-set evaluation `smoke` / `math` / `hard`, ANS-extraction grading; `max_tokens=65536` |
| `eval_code.py` | 8,302 | Coding problems `all`, extracts code and injects asserts for local execution; `max_tokens=65536` |

## 4. `data/` · Raw result JSONs

| File | Size | Description |
|---|---:|---|
| `bench_Qwen3.8-27B_20261207_070537.json` | 4,225 | Old baseline (MTP on) |
| `bench_Qwen4-35B-A3B_20261207_075427.json` | 4,212 | Full-strength |
| `bench_Qwen4-余量版_20261207_083912.json` | 4,218 | Headroom (wrapper launch) |
| `bench_Qwen4-余量版-手动启动复核_20261207_090043.json` | 4,235 | Headroom (manual double-click recheck) ★ |
| `bench_Qwen4-MTP验证版_20261207_085308.json` | 4,248 | MTP control |
| `eval_result_math.json` | 4,692 | G1–G6 per-problem results (supporting evidence) |
| `eval_result_hard.json` | 6,446 | B-series per-problem results (supporting evidence) |
| `eval_code_result.json` | 20,844 | K1–K4 generated code and asserts (supporting evidence) |
| `eval_b5h_retry.json` | 143 | B5H retest at the 65536 budget (supporting evidence) |

> §10 originally lists only `bench_*.json` (5 files); the four `eval_*.json` files below are the raw results cited by the evaluation report `reports/评测报告-Qwen4-B站题库实测.md`, included for review — delete them if unwanted.

## 5. `reports/` · Attached reports

| File | Size | Description |
|---|---:|---|
| `对比报告-Qwen4-35B-vs-Qwen3.8-27B.md` | 6,068 | Three-dimensional comparison (speed, resources, intelligence) of Qwen4 full-strength/headroom vs Qwen3.8-27B |
| `Comparison-Report-Qwen4-vs-Qwen3.8-27B-EN.md` | 6,585 | English version of the comparison report |
| `评测报告-Qwen4-B站题库实测.md` | 8,365 | 19-problem per-problem results, failure attribution, 6 methodology limits |
| `Evaluation-Report-Qwen4-Bilibili-Question-Set-EN.md` | 10,291 | English version of the evaluation report |

## 6. Exclusions (not in the package)

### 6.1 `api.key` — the real auth key

The real key is only 8 bytes on this machine and lives at `C:\softwares\llama.cpp\api.key`. Uploading it equals leaking it; use `api.key.example` instead — already covered by `.gitignore`.

### 6.2 The three `.gguf` files — ~54 GB total

At `<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4`; download from HuggingFace `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF` and verify yourself (commands in `REPRODUCE-EN.md` / `REPRODUCE.md` Step 1).

| File | Bytes | SHA256 |
|---|---:|---|
| `Qwen4-35B-A3B-Heretic-Q6_K.gguf` | 51,009,597,152 | `9d289449d1b341f4863915445f3bc568593beefb156f49e8134e2a6f84e94812` |
| `mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf` | 902,822,464 | `52b5772e3d014de618001015fda403c6ce68738bf244c4ee2f6bee2c2b2ac4d1` |
| `mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf` | 2,006,806,080 | `86145b2fcc580c25b504e6da054ad5386073eae89009dfbaf2a7be61d60e3ff6` |

GitHub's per-file limit is 100 MB (Git LFS: 2 GB per file), so the 47.5 GiB (51 GB) main model cannot be uploaded directly either way; and the MTP head is disabled, so it isn't required.

---

## 7. Pre-upload checklist

1. **Confirm `.gitignore` works**: `git status` must not show `api.key` or `*.gguf`.
2. **Don't batch-convert the `.bat` files**: see the red note in §2; if Git warns `LF will be replaced by CRLF`, that's normal — but don't let editors rewrite line endings to LF.
3. **Chinese filenames**: the 3 `.bat` files, some `data/*.json`, and `reports/*.md` have Chinese names. GitHub's web UI and mainstream Git clients all support them; if your toolchain has trouble, renaming to ASCII is fine — just update the references in `README.md` / `README.zh-CN.md` §10 and `REPRODUCE.md` / `REPRODUCE-EN.md` accordingly.
4. **Paths are absolute machine paths**: `C:\softwares\llama.cpp` / `D:\ModelsData\...` inside `README.md` / `README.zh-CN.md` and the scripts are the test machine's paths; reproducers must replace them per the path variables at the top of `REPRODUCE-EN.md` / `REPRODUCE.md`.
5. **Verify integrity**: `sha256sum -c SHA256SUMS.txt` (Windows alternative in the last section of `REPRODUCE-EN.md` / `REPRODUCE.md`).

```bash
git init && git add . && git status   # review first: no key / no gguf
```
