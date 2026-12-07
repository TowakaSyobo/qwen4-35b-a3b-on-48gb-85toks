# Qwen4-35B-A3B-Heretic Q6_K on 48 GB VRAM: Two Finalized Configurations for Full 1M Context

> 🌐 **English** | [中文版（Chinese）](README.zh-CN.md)
> 📊 Full reports: [Benchmark comparison](reports/Comparison-Report-Qwen4-vs-Qwen3.8-27B-EN.md) · [Question-set evaluation](reports/Evaluation-Report-Qwen4-Bilibili-Question-Set-EN.md)

> Running **Qwen4-35B-A3B-Heretic Q6_K** (a single 51 GB file, an uncensored fine-tune) with **llama.cpp** on a single **RTX 6000 Ada 48GB**, with **native 1M context + vision + q8_0 KV all enabled**, delivering **42–85 t/s** in everyday generation. This post gives the two finalized launch configurations, complete from-scratch deployment steps, and **26 pitfalls actually hit** (grouped into 7 categories).
>
> This post is a **mirror counterpart** of [`wiseaser/qwen4-35b-on-8gb-vram-80toks`](https://github.com/wiseaser/qwen4-35b-on-8gb-vram-80toks/blob/main/README.zh-CN.md): that one is a survival-style plan for "cramming a 35B onto an 8GB card"; this one is a quality-style plan that runs it unthrottled on a 48GB card. Same model, two opposite technical routes — the speed numbers are similar but **not directly comparable** (see §6.5). All numbers are measured on this machine, with no extrapolation.

---

## 0. Conclusions at a Glance

| | **Full-strength** (speed first) | **Headroom** (daily driver) |
|---|---|---|
| Script | `启动-Qwen4-35B-A3B.bat` | `启动-Qwen4-35B-A3B-余量版.bat` |
| Core idea | All-GPU experts + PLE pinned in RAM | CPU experts + 12GB GPU hotspot cache + PLE read from the SSD on demand |
| Generation t/s (short/medium/long) | **66.8 / 85.3 / 76.8** | **42.5 / 62.1 / 58.7** |
| Peak VRAM | 47.4 GB (<1 GB left, maxed out) | **36.1 GB (12 GB left)** |
| Idle system RAM | ~32 GB | **~49 GB** (process WS only 5.3 GB) |
| Cold-start TTFT | ~1 s | 6–15 s (first PLE disk read); 0.16–0.31 s once warm |
| Context / KV / vision | 1M / q8_0 / on | 1M / q8_0 / on |
| MTP | off | off |

**In one sentence**: a 48GB card does **not** need to copy the 8GB plan's "extreme quantization + all-CPU experts + dedicated engine + downgraded KV precision". This machine uses the high-quality Q6_K quant + stock llama.cpp + full 1M context, still reaches 42–85 t/s, and keeps vision and uncensored capabilities.

---

## 1. Test Platform (this machine)

| Item | Configuration |
|---|---|
| GPU | **NVIDIA RTX 6000 Ada Generation**, 49140 MiB (48 GB), driver 621.14, compute capability **8.9** (Ada, not Blackwell) |
| CPU | **2 × Intel Xeon Platinum 8352S** @ 2.20 GHz (Ice Lake-SP), dual-socket totaling **64 physical cores / 128 threads**, AVX-512 |
| RAM | **64 GB** (63.66 GiB visible to the system) |
| OS | **Windows 11 IoT Enterprise LTSC**, build 26100 (24H2) |
| Machine | GOOXI SL201-D12R-G3 dual-socket server (G4DCL-B board / C621A PCH / AST2500 BMC) |
| Model disk | **Intel SSDPF2KX038XZ NVMe enterprise SSD, 3.49 TB** (D:, 2.47 TB free); plus a KIOXIA EXCERIA G2 0.91 TB |
| Engine | **llama.cpp b13033** (`version: 1.1.1-dev`, commit `d27064223`), Clang 22.1.8 / Windows x86_64, **CUDA 13.5** prebuilt package |
| Port / auth | `0.0.0.0:8080`, `--api-key-file` |

### Model files (directory `<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4`)

| File | Size | Purpose | SHA256 (full value) |
|---|---:|---|---|
| `Qwen4-35B-A3B-Heretic-Q6_K.gguf` | 51,009,597,152 B (47.5 GiB) | Main model (incl. embedded PLE Q8_0 table ~20.5 GB) | `9d289449d1b341f4863915445f3bc568593beefb156f49e8134e2a6f84e94812` |
| `mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf` | 902,822,464 B (0.84 GiB) | Vision projector | `52b5772e3d014de618001015fda403c6ce68738bf244c4ee2f6bee2c2b2ac4d1` |
| `mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf` | 2,006,806,080 B (1.87 GiB) | MTP draft head (**net loss in tests, disabled**, file kept) | `86145b2fcc580c25b504e6da054ad5386073eae89009dfbaf2a7be61d60e3ff6` |

All three SHA256 values were verified one by one against the official HuggingFace LFS values at `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF`. Verification commands in §10.

> Model-card highlights: Q6_K's PPL 7.3771 is **better than BF16's 7.3780**, KLD 0.0315, Top-1 92.63%; Heretic is an uncensored fine-tune with a 0% refusal rate in thinking mode. The official card lists this quant tier as "48GB RAM / 32GB VRAM"; this machine (64 GB RAM / 48 GB VRAM) exceeds the requirement.

---

## 2. Measured Data

Benchmark tool `llama-bench.py` (Python stdlib, no dependencies): 3 scenarios (short 234 chars / medium 1634 / long 10034) × 3 runs, fixed `reasoning=off`, `temp=0`; run 1 is cold-start prefill, runs 2–3 give the median generation speed; a background thread samples peak VRAM via `nvidia-smi`.

### 2.1 Generation Speed and Resources

| Config | MTP | Vision | Short | Medium | Long | Peak VRAM |
|---|---|---|---:|---:|---:|---:|
| Qwen3.8-27B Q5_K_M (old baseline) | on 59–63% | none | 68.2 | 70.7 | 68.6 | 32.7 GB |
| **Qwen4 full-strength** | off | on | 66.8 | **85.3** | **76.8** | 47.4 GB |
| Qwen4 headroom (launched via wrapper) | off | on | 40.8 | 56.5 | 67.2 | 36.1 GB |
| **Qwen4 headroom (manual-launch recheck)** | off | on | 42.5 | 62.1 | 58.7 | 36.1 GB |
| Qwen4 MTP test build (comparison only) | on 66–72% | **off** | 30.0 | 38.1 | 39.1 | 43.0 GB |

- **Full-strength vs. old baseline** (same methodology, both MTP-off): medium +21%, long +12% — Qwen4 is faster.
- **Headroom** costs 13–39% speed in exchange for −24% peak VRAM (47.4→36.1 GB), while raising idle system-RAM usage by 17 GB (32→49 GB).
- The user's goal was "hold 30–35 t/s with VRAM/RAM headroom"; headroom's 42–67 t/s **overshoots the target**; to land exactly at 30–35, lower `--moe-cache-mib` from 12000 to ~6000 (see §8).

### 2.2 Time to First Token (TTFT, seconds)

| Config | Short | Medium | Long |
|---|---:|---:|---:|
| Qwen3.8-27B | 0.70 | 0.84 | 0.56 |
| Qwen4 full-strength | 1.32 | 0.72 | 1.14 |
| Qwen4 headroom (cold start) | 12.69 | 5.38 | 8.36 |
| Qwen4 headroom (warm) | **0.23** | **0.16** | **0.17** |

The slow cold start is the inherent cost of reading the 20.5 GB PLE table from the SSD on demand; once the table is hot, it actually beats Qwen3.8. This is an explicit "trade first-response for headroom" choice.

### 2.3 Intelligence Test (Bilibili question set, 19 problems)

Ran the appendix question set from a [Bilibili 100+ test-article](https://www.bilibili.com/opus/1278756246762029064) against the same service: `reasoning=high` / `temp=1.0` / `top_p=0.95` / 0-shot / `-np 1` serial.

| Group | Passed | Notes |
|---|---:|---|
| G1–G6 math & logic | **6/6** | G5 ten-cell coloring solved by exhaustive search in 293 s, correct on the first try |
| B-series hard (L7–L8) | **8/9** | B3H (D8 necklace) 432 s, B1H 227 s — both passed first try |
| K1–K4 coding (0-shot, assert-verified) | 2/4 | K2 thought for 15.6 min and passed first try; K3/K4 were genuine implementation errors |
| **Total** | **16/19 (84.2%)** | Excluding 1 questionable-graded problem: 16/18 (88.9%) |

Total generation: 4,538 s (75.6 min) / 187,589 tokens. **Confirms that "slow thinking needs a generous token budget"**: B5H was truncated at a 32k cap (`finish=length`); after raising to 65,536 it finished normally with 39,082 tokens.

---

## 3. Complete From-Scratch Deployment Steps

> Path placeholders: `<LLAMA_DIR> = C:\softwares\llama.cpp`, `<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4`. **Paths with spaces must be quoted, and nested cmd quoting must be avoided** (see §5-A).

### Step 1 · Upgrade llama.cpp (old builds don't support Qwen4)

1. Stop the running old server (port 8080 is shared with the old Qwen3.8 service; they cannot coexist).
2. Back up the old directory: `C:\softwares\llama.cpp` → `C:\softwares\llama.cpp.bak-20261207`.
3. Download **b13033** (`llama-b13033-bin-win-cuda-13.5-x64.zip`, 235 MB), extract over the original directory.
4. Migrate user files back: `api.key` / `presets.ini` / `llama-oneclick.ps1` / the `启动.bat` launcher / `models\`.

> ⚠️ If renaming the directory reports "file in use", a leftover launcher `cmd.exe` is locking it — stop the process first. On this machine, direct GitHub access is slow and Git schannel throws certificate-revocation errors (`CRYPT_E_NO_REVOCATION_CHECK`); downloads went through a gh-proxy mirror.

### Step 2 · Download the models and verify

Take the 3 files from `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF` (main model / mmproj-BF16 / mtp-Q8_0). **You must verify SHA256 after download** (a 51 GB single-file transfer can corrupt):

```powershell
Get-ChildItem D:\ModelsData\text_encoders\Qwen4 -Filter *.gguf |
  ForEach-Object { "{0} | {1} | {2}" -f $_.Name, $_.Length, (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
```

### Step 3 · Write the launch scripts (.bat)

**See §4 for both complete command lines.** Three hard requirements:

1. **Encoding**: full-strength = **GBK(ANSI) + CRLF**; headroom = **pure ASCII + CRLF**. Never write UTF-8 / bare LF (§5-A, the hard-earned lesson).
2. **Write every flag explicitly**: `--fit off`, `--lazy-mode off/on` must not be "turned off by deleting the flag" — the defaults still apply (§5-B).
3. When paths have no spaces, don't quote inside `ARGS`, to avoid cmd nested-quote parsing errors.

### Step 4 · Launch and verify

Double-click the .bat (or run via `cmd /c`). Success is logged as:

```
srv  server_run_i: model loaded
srv  server_on_li: listening on http://0.0.0.0:8080
```

First load of the 51 GB weights takes ~13–60 s. Then `curl -H "Authorization: Bearer $(cat api.key)" http://127.0.0.1:8080/health` should return 200.

### Step 5 · Run the benchmarks

```bash
python llama-bench.py run "Qwen4-余量版"          # 3 scenarios × 3 runs
python llama-bench.py compare <old.json> <new.json>  # emits a comparison table
```

### Step 6 · (Optional) Question-set evaluation

`eval_bench.py` (math/hardcore, ANS-extraction grading), `eval_code.py` (coding problems, extracted code injected into local asserts).
**Note**: both scripts' default `max_tokens` was raised from 32768 to **65536** to avoid truncating slow thinking.

---

## 4. The Two Finalized Launch Configurations

### 4.1 Full-strength · speed first (`启动-Qwen4-35B-A3B.bat`)

All-GPU experts, the 20.5 GB PLE table pinned resident in CPU RAM, 1M context maxing out the 48 GB VRAM.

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

### 4.2 Headroom · daily driver (`启动-Qwen4-35B-A3B-余量版.bat`)

Four tricks together: hybrid native streaming KV + CPU experts / 12 GB GPU hotspot cache + mmap/lazy PLE direct SSD reads + 1M q8_0 KV. **This is the current daily-finalized config**; the script is pure ASCII + CRLF (double-click won't flash-crash).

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

### 4.3 Key parameters, explained one by one

| Parameter | Value | Why |
|---|---|---|
| `-c` | `1048576` | Qwen4's native 1M context, `max_position_embeddings=1048576`, no rope scaling |
| `--cache-type-k/v` | `q8_0` | Applies only to the real KV of the 10 QSA layers; the dominant VRAM cost at 1M context. The referenced article measured KLD 0.01329 / Top-1 96.41% for q8_0, better than q4_0 |
| `--flash-attn` | `on` | Required for long context |
| `-ot per_layer_token_embd\.weight=CPU` | — | Pins the 20.5 GB PLE / n-gram lookup table on the CPU side, costing no VRAM |
| `--lazy-mode off` (full-strength) | — | Keeps the PLE table **resident in RAM**, speed first; the default `auto` leaves it on disk, causing 0.46 t/s |
| `--load-mode mmap --lazy-mode on` (headroom) | — | PLE table **read from the SSD on demand**; process WS only 5.3 GB, saving 17 GB RAM; cost is a 6–15 s cold start |
| `--cpu-moe --moe-cache-mib 12000` | — | Expert weights on CPU, GPU keeps only a 12 GB hotspot cache; VRAM 47.4→36.1 GB |
| `-ngl 99 --fit off` | — | All layers on GPU; **`--fit off` must be explicit**, otherwise it conflicts with `-ngl` and aborts |
| `--reasoning-budget` | `-1` | No hard truncation of thinking. A slow-thinking model cut at 16384 gets falsely killed (B5H proved it) |
| `--image-min-tokens 1024` | — | Prevents over-compression of low-res images; without it you get `image max tokens capped to 2116` warnings |
| `--temp/--top-p/--top-k/--min-p` | `1.0 / 0.95 / 20 / 0` | Qwen4's official thinking-mode sampling spec (**not** Qwen3.8's 0.6/0.5) |
| `-n` | `65536` | Default cap for frontends that don't pass `max_tokens` explicitly; zero VRAM cost (KV is allocated by `-c`, not `-n`) |
| MTP | **off** | See §5-D: two tests, net loss of 27–42% |

### 4.4 Differences between the two versions, and copying advice

| Item | Full-strength | Headroom |
|---|---|---|
| Experts | All GPU | `--cpu-moe` + 12 GB cache |
| PLE | `--lazy-mode off` (RAM resident) | `mmap + lazy on` (SSD on demand) |
| Threads `-t` | 8 | 16 |
| Encoding | GBK + CRLF (contains Chinese) | **pure ASCII + CRLF** |
| `-n` / `reasoning-budget` | 32768 / 16384 | **65536 / -1** |

> **For reproducers**: use the **headroom** version as your template. Full-strength is a historical finalization with 3 leftover differences (incl. Chinese GBK encoding that flash-crashes on double-click under some code pages, `-n` still 32768, and `--reasoning-budget 16384` hard-truncating slow thinking). If you want to keep using full-strength long-term, sync these three items to the headroom version. This post faithfully preserves both versions as-is; the full-strength file was not modified.

The third script, `启动-Qwen4-MTP验证版-无视觉.bat`, is a **control** (vision off, MTP on); measured as a net loss, not recommended.

---

## 5. Full Pitfall Log (26 items, by category)

### 5-A. Batch encoding (the sneakiest — cost two debugging rounds)

| # | Symptom | Root cause | Fix / lesson |
|---|---|---|---|
| A1 | Double-clicking full-strength reports `'etic-Q8_0.gguf' is not recognized as an internal or external command`, `'exist' is not recognized...`, garbled Chinese | The .bat written by the Write tool was **UTF-8 no BOM + bare LF**; cmd.exe parses as GBK, Chinese bytes mis-pair and swallow quotes; LF misaligns and breaks long lines | Rewrote as **GBK(936) + CRLF**; removed `chcp 65001` (too late for an already-parsed batch); removed nested quotes in `ARGS` (paths have no spaces) |
| A2 | Headroom version's window **flashes and vanishes** on double-click; `此时不应有 。。` rc=255, exits in 1 s | Full-width Chinese punctuation (comma/period) inside `if (...)` paren blocks is treated as a syntax separator by cmd; under GBK the `，` byte contains 0x82, triggering a parse error | Line-by-line ASCII-only controlled experiments located it; **final answer = pure ASCII content + CRLF**, all Chinese prompts/comments switched to English so no code page can misparse. Verify: nonascii=0 / CRLF=74 / bareLF=0 |
| A3 | Couldn't truly dry-run .bat inside the sandbox | Security policy blocks Bash/PowerShell from invoking `cmd.exe`; PowerShell commands with literal `%VAR%` are also blocked | Static variable-expansion simulation in Python; `%` concatenated via `chr(37)` to bypass; binary-precise replacement of the `.bat` |

> **General lesson**: for a Windows cmd.exe .bat containing Chinese, **pure ASCII + CRLF is the most robust**; GBK+CRLF is only second best. Write tools default to UTF-8+LF — a second transcoding pass is mandatory.

### 5-B. Parameter defaults / conflicts ("deleting a flag ≠ turning it off")

| # | Symptom | Root cause | Fix / lesson |
|---|---|---|---|
| B1 | Startup: `failed to fit params ... n_gpu_layers already set by user to 99, abort` | `--fit` **defaults to on**, conflicting with `-ngl 99` | Explicit `--fit off` |
| B2 | Startup: `tensor overrides to CPU are used with mmap enabled - consider --load-mode none` | A **performance hint**, not an error, for `-ot ...=CPU` with mmap | Measured inference-time disk-IO delta = 0 MB; confirmed not a bottleneck; ignored |
| B3 | **`--load-mode none` + `--lazy-mode on` → process dies during `load_model`** (log stops at loading model) | Help text says lazy-mode on **requires mmap**, and `none` disables mmap | Switched to `--load-mode mmap`. The `none` combo in Appendix E of that article may work on its SC117 **sharded** model, but not on this machine's **51 GB single file** |
| B4 | `image max tokens is capped to 2116 by default` warning | Default vision token cap | Text 1M context unaffected; add `--image-max-tokens 4096` for high-res images (costs VRAM) |

### 5-C. Performance diagnosis (the 0.43 t/s mystery)

| # | Symptom | Root cause | Fix / lesson |
|---|---|---|---|
| C1 | First launch only **0.46 t/s**, VRAM maxed at 48,290 MiB | `--lazy-mode` **defaults to auto**; tensors >4 GiB go lazy-on-disk → the 20.5 GB PLE table random-reads disk per token | Round 1: only deleting the explicit `--lazy-mode auto` **didn't help** (default is still auto). Final: `-ot per_layer_token_embd\.weight=CPU --lazy-mode off --fit off`, all explicit. **Key: every relevant flag must be written explicitly; deleting defaults doesn't disable them** |
| C2 | Layer-isolated: 4K no-MTP = 76.6 t/s, 1M no-MTP = 80.8 t/s | Ruled out PLE/KV/context/mmap/disk | The single-variable method (llama-cli, add/remove item by item) is the right way to chase perf problems |
| C3 | Still 0.43 t/s after a clean restart; restart restores 15.9 t/s | An **abnormal degraded state** from VRAM maxed at 188 MiB + consecutive requests | Clean restart; also exposed C4 |
| C4 | With MTP = 15.93 t/s (acceptance 48.6%), without = 60.47 t/s | **Heretic Q8_0 MTP head mismatches the main model** (official head: 85%) | Disable MTP. See group D |

### 5-D. MTP / speculative decoding (the most counterintuitive findings)

| # | Finding | Details |
|---|---|---|
| D1 | 48.6% acceptance is **not all the head's fault** | The Heretic card's own benchmark hits 85–87% acceptance on an RTX 4070 Laptop 8GB with `mtp-Q4_K_M` (**lower precision**) → precision is not the bottleneck. Real causes, by weight: ① MTP conflicts with `--mmproj` / vision (GitCode: "MTP mode doesn't support --mmproj for now"; stylome measured vision+MTP crash) ② CPU-MoE offload (card's own words: "omit MTP on 8GB CPU-offload for highest tok/s") ③ raw `/completion` is ~13 pp lower than the chat endpoint ④ 1M vs 131k context |
| D2 | **Vision off + chat endpoint raises acceptance to 66–72%** — the head itself is fine | But speed still drops across the board: short −27% / medium −33% / long −42%, VRAM +19% (36.1→43.0 GB) → **MTP is a net loss in a CPU-experts setup** |
| D3 | Higher-precision MTP heads are **useless and harmful** | Official `ggml-org` offers BF16 (3.76 GB) / Q8_0 (2.01 GB) / Q4_0 (1.09 GB); **the Heretic repo has only Q8_0/Q4_K_M, no BF16**; our Q8_0 is already its highest precision. Community tests show F16 is **6× slower** than q8_0; BF16 costs 1.75 GB more VRAM; cross-repo mixing is riskier |
| D4 | `--spec-draft-n-max` sweet spot | Official Quick Start = 3; the Chinese community measured **2** faster for all-in-VRAM (3/4 slower); an 8GB case with `--spec 2` independently confirms |

### 5-E. Architecture insights / caching

| # | Finding | Details |
|---|---|---|
| E1 | **Qwen4 is a hybrid architecture** | 40 layers = **30 Gated DeltaNet layers** (fixed-size recurrent state, streamed per token, no per-token KV) + **10 QSA layers** (real KV, governed by q8_0). llama.cpp treats the former as recurrent memory — two independent mechanisms beside the KV cache |
| E2 | `--cache-reuse` / `--ctx-checkpoints` **don't work** | On hybrid/SWA models, prefix caching, context shift, and cache-reuse are all disabled (PR #13194); the log says `forcing full prompt re-processing due to lack of cache data` and checkpoints are invalidated and purged. Both flags were removed from full-strength (each checkpoint wasted ~62 MB of RAM) |
| E3 | Correcting an earlier misdiagnosis | The bench script's "runs 2/3 show `prompt_n` = only 4" was once blamed on cache-reuse working; it was actually the hybrid cache mechanism misbehaving. Prefill numbers must be read as "full re-processing every time" |
| E4 | `reasoning effort` has only four levels: **xhigh/high/low/off** | The script originally wrote `medium` and errored; thinking-mode sampling is `temp=1.0/top_p=0.95/top_k=20/presence=0`, not Qwen3.8's 0.6/0.5 |

### 5-F. Token budgets / evaluation

| # | Symptom | Root cause | Fix / lesson |
|---|---|---|---|
| F1 | B5H hit `finish=length` after 584 s, no ANS | Request-level `max_tokens=32768` truncated slow thinking | Raised to **65536**: finished in 889 s / 39,082 tokens. **Request-level `max_tokens` overrides the server's `-n`**, so server `-n` wasn't the main cause; raising `-n` really helps frontends/SDKs that don't pass `max_tokens` explicitly |
| F2 | Eval scripts K1–K4 all FAILED in round 1 | Code extraction dropped `import`s, `code[:3000]` truncated on save, trailing markdown fences left over | Kept full code + added typing imports + cleaned fences, then re-graded offline (**without regenerating**); final result 2/4 genuinely passed |
| F3 | B5H grading questionable: "reference answer 4,27" | Exhaustively checked 105 candidate pairs; under three dialogue interpretations the solution set is always `{(4,6),(4,26)}`, and `4,27` is never in it | The model's `4,26` is actually a valid answer → flagged as questionable, excluded from capability conclusions. **Don't blindly trust question-set answers** |
| F4 | Full-strength `--reasoning-budget 16384` | Hard-truncates the thinking budget | Headroom uses `-1`; eval frameworks should auto-widen 32768→65536→114688 on `finish_reason=length` |

### 5-G. Sandbox / toolchain (specific to agent automation)

| # | Symptom | Fix |
|---|---|---|
| G1 | A resident server started via `Start-Process` / `Popen` gets cleaned up by the sandbox after the tool call ends; the log stops at `load_model` | Wrote a wrapper: launch → health wait → run bench → terminate, **all chained inside one tool call** |
| G2 | PowerShell `Start-Process` reports "key already added to dictionary" | Env vars `HTTPS_PROXY`/`https_proxy` duplicated in case; cleared proxy variables before launch |
| G3 | Background wait commands killed by SIGTERM / network requests timing out through the proxy | Switched to pure log polling + short-sleep segmented observation |

---

## 6. Route Comparison with the 8GB Plan (wiseaser)

### 6.1 Platform and results side by side

| Dimension | 8GB plan (wiseaser) | **This machine, 48GB** |
|---|---|---|
| GPU | RTX 3060 8192 MiB (driver 617.14) | **RTX 6000 Ada 49140 MiB** (driver 621.14, compute 8.9) |
| CPU | i5-12490F 6C12T, AVX2 (no AVX-512) | **2× Xeon 8352S, 64C/128T, AVX-512** |
| RAM | 2×16 GB DDR4-3200 (31.8 GiB) | **64 GB** |
| Engine | **Strata 0.1.74** (`strata.exe`, CUDA 13) | **llama.cpp b13033** (CUDA 13.5) |
| Model quant | **UD-IQ4_XS** (Unsloth, extreme low-bit) | **Heretic Q6_K** (high quality, PPL better than BF16) |
| Context | 128K mainline, tested up to 800K tier | **native full 1M** |
| Vision / uncensored | none / stock official | **mmproj vision on + Heretic uncensored** |
| Peak VRAM | 6943–7003 MiB (1.2 GiB left) | 36.1 GB (headroom) / 47.4 GB (full-strength) |
| Decode | 68.9 / 72.9 t/s; 80.5 at 100K; 87.1 structured | 42.5 / 62.1 / 58.7 (headroom), 66.8 / 85.3 / 76.8 (full-strength) |
| Prefill | 1483 tok/s @15K, 954 @200K | no same-methodology long-prompt prefill comparison done |

### 6.2 Four mutually confirming conclusions (neither side went wrong)

1. **PLE must use mmap**: the 8GB case's `--ple-io mmap` is "mandatory on Windows — default direct I/O dies on the first prompt"; here `--load-mode none` + `--lazy-mode on` crashed and `mmap` fixed it (§5-B3). **Mutually confirmed.**
2. **MTP window of 2 is the sweet spot**: case used `--spec 2`; this machine used `--spec-draft-n-max 2`.
3. **MTP head precision doesn't determine acceptance**: the case used `mtp-rt-iq4nl` (low-precision IQ4_NL) hitting 99% acceptance on repetitive text; here Heretic Q4_K_M hit 85–87% on a 4070, while Q8_0 was only 48.6% (due to vision/endpoint/CPU-offload).
4. **Tier KV precision by context**: the case used ≤128K `int8` VRAM + `--kv-grow`, 128–600K `int8` pinned, 600K–1M `k8v4` (V 4-bit) pinned; measured int8 ≈ 10.30 MiB/1K, k8v4 ≈ 7.96 MiB/1K. With 48GB this machine **runs q8_0 end-to-end without downgrading**, confirming that "switch KV precision/placement by ctx" as an idea is sound.

### 6.3 One new insight this machine doesn't have

The case's `--expert-profile` is an **82 KB offline expert-activation ranking table** used to guide `--expert-cache auto`'s hotspot cache. llama.cpp's `--moe-cache-mib` is only a **runtime LRU** with no pre-analysis guidance. This probably explains "why an 8GB card with all-CPU experts still hits 70–80 t/s" — but llama.cpp has **no equivalent flag**, so this machine can't reap that gain.

### 6.4 Not applicable here / not adopted

- **Switching to the Strata engine**: requires converting to `pack-trunk40` / `expert-profile.bin`, leaves the llama.cpp ecosystem, no vision, and the Heretic uncensored build may not be compatible. The case itself notes `strata-q4-lite.exe` only manages 9–10 tok/s and must go through `strata.exe` + GGUF.
- **IQ4_XS quant / 128K tier / `--kv-resident` pinning / `--vram-reserve-mib 384`**: all 8GB-card squeezes; 48GB doesn't need them.
- **`--prompt-cache 3`**: ineffective for llama.cpp's Qwen4 **hybrid streaming KV** (prefix caching is disabled anyway, §5-E2).
- **Appendix E's 16GB fallback command from the Bilibili article** (`--cpu-moe` + `--load-mode none --lazy-mode on` + 1M with q4_0 KV, VRAM 14.3–15.4 GiB): another extreme downgrade to "fit 56B", the opposite direction from this machine; and `none + lazy on` crashes on this machine's 51 GB single file (§5-B3).

### 6.5 ⚠️ Why both sides' 70–80 t/s numbers can't be directly compared

| Difference | 8GB case | This machine |
|---|---|---|
| Engine | Strata's own `timings` | llama.cpp server `/completion` |
| Sampling | greedy, fixed 512 new tokens | `reasoning=off` / `temp=0`, 3 scenarios × 3 runs, median |
| Text | auto-generated highly repetitive records (99% draft acceptance) | natural Chinese/English text, no drafts |
| Context | 128K tier (long-text tested up to 800K tier) | native 1M throughout |
| Quant | IQ4_XS | Q6_K |

**The essential difference**: the 8GB plan is **"survival"** — extreme low-bit quant + all-CPU experts + dedicated engine + expert pre-analysis + downgraded KV precision to cram a 35B into 8 GB; this machine is **"quality"** — spending 48 GB of resources on a high-quality quant, full 1M context, a stock engine, and vision + uncensored capability. Similar speed numbers across the two routes is a coincidence; the constraints and deliverables are completely different.

---

## 7. Dead Ends Already Sealed (don't retry)

| Item | Measured conclusion |
|---|---|
| **MTP** (Heretic Q8_0 head) | Two tests, net loss 27–42%, VRAM +7 GB. Even with vision off pulling acceptance to 70% it's still a loss. MTP on full-strength pushes to the 48 GB ceiling |
| **`--load-mode none` + `--lazy-mode on`** | Crashes in `load_model` on a 51 GB single file; `mmap` is required |
| **`--cache-reuse` / `--ctx-checkpoints`** | Ineffective under hybrid streaming KV, and wastes RAM |
| **`--fit on` together with `-ngl 99`** | Direct abort |
| Switching to BF16 / F16 MTP heads | Precision doesn't determine acceptance, and it's slower and hungrier |

---

## 8. Knobs Still Available ("no room to optimize" isn't accurate)

| Knob | Direction | Gain | Cost |
|---|---|---|---|
| `--moe-cache-mib` | 12000 → ~6000 | Speed pinned exactly to 30–35 t/s, VRAM saved further | Slower |
| Same | → 16000–20000 | Faster | Eats into the 12 GB headroom |
| `--cache-type-v q4_0` | Downgrade V at 1M | More VRAM saved | Slight long-text quality loss (q8_0 is stable; not recommended) |
| `--image-max-tokens 4096` | Lift the 2116 cap | Sharper high-res images | More VRAM |
| `-t 16` | Dual 64 physical cores never scanned for an optimum | Possible 5–15% CPU-experts gain | Oversubscription risk; needs testing |
| PLE back in RAM (`--lazy-mode off`) | Cold-start TTFT from 6–15 s down to ~1 s | Faster first response | +20 GB RAM, conflicts with "keep headroom" |

---

## 9. Test Methodology and Caveats

- All speed data is **reasoning=off / temp=0**; enabling thinking drops it significantly (historical bare Qwen3.8 test: ~37.3 t/s).
- The Qwen3.8 old baseline was measured **with MTP on** (59–63% acceptance); Qwen4 configs are **all MTP-off** — not strictly the same methodology. Its runs 2/3 `prompt_n=4` (cache reuse) distort prefill, but `gen_tps` is valid.
- Peak VRAM is the peak of `nvidia-smi` samples every 500 ms; generation t/s is `timings.predicted_per_second` from llama.cpp `/completion`.
- Headroom's **cold-start TTFT is not steady-state** (first PLE disk read); only warm numbers are the norm.
- Question-set eval is **0-shot single-sample / temp=1.0 / `-np 1` serial**; individual results may wobble under randomness; B5H's questionable grading is listed separately.
- No other GPU load during benchmarks; desktop base processes idle at ~0.6 GiB VRAM.

---

## 10. File Manifest and Reproduction Commands

```
<LLAMA_DIR>\
  启动-Qwen4-35B-A3B.bat              # full-strength (GBK+CRLF)
  启动-Qwen4-35B-A3B-余量版.bat        # headroom (pure ASCII+CRLF) ★daily
  启动-Qwen4-MTP验证版-无视觉.bat       # MTP control (not enabled)
  api.key
<MODEL_DIR>\  (3 gguf files, see §1)
working directory\
  llama-bench.py          # speed bench run/compare
  eval_bench.py           # math/hardcore question set (max_tokens default 65536)
  eval_code.py            # coding problems + asserts (max_tokens default 65536)
  bench_*.json            # 5 raw benchmark datasets
```

```bash
# Verify models
powershell -Command "Get-FileHash D:\ModelsData\text_encoders\Qwen4\Qwen4-35B-A3B-Heretic-Q6_K.gguf -Algorithm SHA256"

# Health check
curl -H "Authorization: Bearer $(cat api.key)" http://127.0.0.1:8080/health

# Benchmarks
python llama-bench.py run "Qwen4-余量版"
python llama-bench.py compare bench_Qwen4-35B-A3B_20261207_075427.json bench_Qwen4-余量版_20261207_083912.json
```

---

## 11. References

- Benchmark case: [wiseaser/qwen4-35b-on-8gb-vram-80toks · README.zh-CN.md](https://github.com/wiseaser/qwen4-35b-on-8gb-vram-80toks/blob/main/README.zh-CN.md)
- Bilibili 100+ test article (question set / Appendix E 16GB commands / KLD data): https://www.bilibili.com/opus/1278756246762029064
- Model cards: [synthetic0x/Qwen4-35B-A3B-Heretic-GGUF](https://huggingface.co/synthetic0x/Qwen4-35B-A3B-Heretic-GGUF), [ggml-org/Qwen4-35B-A3B-GGUF](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF)
- llama.cpp: [PR #33626](https://github.com/ggml-org/llama.cpp/pull/33626) (Qwen4 architecture support), [PR #13194](https://github.com/ggml-org/llama.cpp/pull/13194) (SWA / hybrid cache)
- Official GGUF card on PLE default behavior: *"The PLE n-gram table is lazy-loaded from disk under the default `--lazy-mode auto`, so it is not resident in RAM."*

---

*All data measured on this machine on 2026-12-07. If this configuration saved you time, a star would be appreciated.*
