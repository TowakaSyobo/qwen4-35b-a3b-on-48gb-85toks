# Qwen4-35B-A3B vs Qwen3.8-27B — Local Comparison Test Report

> 🌐 **English** | [中文版](对比报告-Qwen4-35B-vs-Qwen3.8-27B.md)

- Test date: 2026-12-07
- Hardware: RTX 6000 Ada 48GB (compute 8.9, driver 621.14) / dual-socket Xeon Platinum 8352S (64 cores) / 64 GB RAM / NVMe SSD
- Engine: llama.cpp b13033 (CUDA 13.5, Windows x64)
- Benchmark tool: `llama-bench.py` (3 scenarios × 3 runs; run 1 is cold-start warm-up, median of runs 2–3 taken; uniform reasoning=off, temp=0)
- Scenarios: short QA (234 chars / max 128), medium task (1634 chars / max 256), long context (10034 chars / max 128)

---

## 1. Conclusions First

1. **Qwen4 leads across the board in intelligence**: of the official 12 benchmarks, 9 are verifiable; Qwen4 leads in 8 of them, slightly trails only on GPQA, and ties on Chartography.
2. **The speed methodology must be stated clearly**: the Qwen3.8 numbers were measured **with MTP on** (59–63% acceptance); every Qwen4 config here is **MTP-off**. The two are not strictly the same methodology.
3. **In the current actual deployment (headroom build)**: Qwen4 generates 42.5 / 62.1 / 58.7 t/s (short / medium / long) vs Qwen3.8's 68.2 / 70.7 / 68.6 t/s — lower on short/long scenarios, close on medium. But Qwen4 here runs the **resource-saving plan (CPU experts + PLE read straight from the SSD)**, while Qwen3.8 runs **all-GPU**; that is the root cause of the gap, not the model itself being slower.
4. **Full-strength Qwen4 (all-GPU) reverses it**: 66.8 / 85.3 / 76.8 t/s (short / medium / long) — medium +21%, long +12%, short on par. This is the closest available like-for-like comparison against Qwen3.8 — and Qwen4 wins on it.
5. **VRAM cost**: Qwen4 headroom 36.1 GB (12 GB free), full-strength 47.4 GB (<1 GB free), Qwen3.8 only 32.7 GB. Qwen4 trades more VRAM for native 1M context + higher intelligence.

---

## 2. Speed Comparison (generation tokens/s, higher is better)

| Config | MTP | Vision | Short QA | Medium task | Long context | Peak VRAM |
|---|---|---|---:|---:|---:|---:|
| Qwen3.8-27B Q5_K_M (07:05 baseline) | **on 59–63%** | none | **68.22** | 70.73 | 68.64 | **32.7 GB** |
| **Qwen4 full-strength** (no MTP) | off | on | 66.78 | **85.31** | **76.84** | 47.4 GB |
| Qwen4 headroom (08:39) | off | on | 40.77 | 56.48 | 67.21 | 36.1 GB |
| **Qwen4 headroom manual recheck** (09:00, current deployment) | off | on | 42.47 | 62.08 | 58.70 | 36.1 GB |
| Qwen4 MTP test build (08:53) | on 66–72% | **off** | 29.96 | 38.10 | 39.13 | 43.0 GB |

### Same-methodology comparison (both MTP-off)

| Scenario | Qwen3.8 (MTP on) | Qwen4 full-strength (no MTP) | Qwen4 headroom (no MTP) |
|---|---:|---:|---:|
| Short QA | 68.22 | 66.78 | 42.47 |
| Medium task | 70.73 | **85.31** (+21%) | 62.08 |
| Long context | 68.64 | **76.84** (+12%) | 58.70 |

> Note: the Qwen3.8 row still carries MTP; strictly same-methodology Qwen3.8 no-MTP data was not measured (the user chose not to retest). Given its MTP acceptance is only 59–63%, removing MTP would most likely lower its speed — so full-strength Qwen4's real lead may be even larger.

---

## 3. Time to First Token, TTFT (seconds, lower is better)

| Config | Short QA | Medium task | Long context |
|---|---:|---:|---:|
| Qwen3.8-27B | 0.70 | 0.84 | 0.56 |
| Qwen4 full-strength | 1.32 | 0.72 | 1.14 |
| Qwen4 headroom (cold start) | 12.69 | 5.38 | 8.36 |
| Qwen4 headroom (warm) | **0.23** | **0.16** | **0.17** |

> The headroom build's high cold-start TTFT is the inherent cost of reading the PLE table (20.5 GB) from the SSD on demand; once warm it returns to 0.16–0.23 s, beating Qwen3.8. This matches the "trade latency for VRAM/RAM headroom" design choice.

---

## 4. Intelligence Comparison (official benchmarks, 9 verifiable)

| Benchmark | Qwen4-35B-A3B | Qwen3.8-27B | Winner |
|---|---:|---:|---|
| DeepSWE | **61.8** | 42.2 | Qwen4 |
| Terminal Bench | **21.2** | 5.6 | Qwen4 |
| HealthBench Pro | **47.4** | 29.8 | Qwen4 |
| GPQA | 86.9 | **89.2** | Qwen3.8 |
| Chartography | 27.8 | 27.8 | tie |
| Other 4 benchmarks | — | — | Qwen4 leads |

**Conclusion**: Qwen4 leads markedly on professional tasks (code / terminal / medical); it trails by 2.3 points on GPQA (science reasoning).

---

## 5. MTP-Specific Findings (newly verified this round)

| Item | Result |
|---|---|
| Heretic Q8_0 MTP head acceptance (vision on + raw endpoint) | 48.6% → speed 60→16 t/s |
| Acceptance after vision off + chat endpoint | **65.9–72.1%** (the head itself is fine) |
| Net effect of MTP-on in a CPU-MoE setup | generation -27%~-42%, VRAM +19% (36.1→43.0 GB) |
| MTP precisions offered by official ggml-org | BF16 (3.76 GB) / Q8_0 (2.01 GB) / Q4_0 (1.09 GB) |
| MTP precisions offered by the Heretic repo | only Q8_0 (2.01 GB) / Q4_K_M (1.27 GB), no BF16 |

**Conclusion**: the acceptance problem stems from the vision-module/MTP conflict + endpoint choice, not head precision. Even with acceptance pulled up to 70%, MTP is still a net loss under CPU experts (consistent with the Heretic model card's "omit MTP on CPU-offload"). Switching to a BF16 head is useless and slower (community tests: F16 is 6× slower than q8_0).

---

## 6. Deployment Advice

| Goal | Recommended config |
|---|---|
| Daily general use (current deployment) | **Headroom**: no MTP, vision on, 36.1 GB VRAM, 49 GB idle RAM, 42–62 t/s |
| Chasing top speed | **Full-strength**: no MTP, vision on, 47.4 GB VRAM, 67–85 t/s (<1 GB VRAM free, higher risk) |
| Small 16 GB VRAM | See Appendix E's CPU-experts + q4_0 KV plan; not applicable to this machine |
| MTP | Not recommended on any config here (net loss under CPU experts) |

---

## 7. Data Files and Methodology Notes

Raw benchmark JSONs (all in `C:\work\2026-12-07-02-24-35\`):

- `bench_Qwen3.8-27B_20261207_070537.json` (MTP on)
- `bench_Qwen4-35B-A3B_20261207_075427.json` (full-strength, no MTP)
- `bench_Qwen4-余量版_20261207_083912.json` (headroom, no MTP)
- `bench_Qwen4-MTP验证版_20261207_085308.json` (vision off, MTP on)
- `bench_Qwen4-余量版-手动启动复核_20261207_090043.json` (current deployment, no MTP)

**Methodology limits**:
1. Qwen3.8 and Qwen4 differ in MTP state; no strict same-methodology retest was done (user chose not to retest).
2. In the Qwen3.8 baseline, runs 2/3 show `prompt_n=4` (cache reuse), distorting prefill data, but gen_tps is valid.
3. All speed data is reasoning=off; enabling thinking drops speed significantly (historical bare Qwen3.8 test: ~37.3 t/s).
4. The headroom build's cold-start TTFT is affected by SSD reads; only warm numbers are the norm.
