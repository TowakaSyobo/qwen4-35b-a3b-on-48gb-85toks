# Qwen4-35B-A3B-Heretic Q6_K · Bilibili Question-Set Evaluation Report

> 🌐 **English** | [中文版](评测报告-Qwen4-B站题库实测.md)

**Test date**: 2026-12-07 09:08 – 10:16 (GMT+8)
**Source**: Bilibili post https://www.bilibili.com/opus/1278756246762029064 (Appendix A/B question sets and reference answers)
**Service under test**: `启动-Qwen4-35B-A3B-余量版.bat` (headroom build), launched manually by the user; no restarts and no parameter changes throughout

---

## 1. Conclusions at a Glance

| Group | Problems | Passed | Pass rate |
|---|---:|---:|---:|
| G1–G6 math & logic | 6 | 6 | **100%** |
| B-series hardcore (the 9 problems listed in §3.2) | 9 | 8 | 88.9% |
| K1–K4 coding (0-shot, assert-verified) | 4 | 2 | **50%** |
| **Total (incl. 1 with disputed grading)** | **19** | **16** | **84.2%** |

Dropping B5H — the only disputed-grading problem, which the script failed — leaves 16/18 = 88.9%; accepting the model's B5H answer gives 17/19 = 89.5%.

**One-line conclusion**: extremely strong at math and hardcore reasoning (especially L7–L8 level). Of the 19 problems, only 2 — both coding — are clear model implementation errors. The weak spot is "strictly following output format + writing complex algorithms correctly on the first try", not reasoning ability.

---

## 2. Test Methodology

Server parameters (verified via `/props`, consistent with the article's Appendix A unified spec):

| Item | Value |
|---|---|
| Model | Qwen4-35B-A3B-Heretic-Q6_K (51.0 GB) |
| Context | `-c 1048576` (1M) |
| Sampling | `--temp 1.0 --top-p 0.95 --top-k 20 --min-p 0` |
| Reasoning | `--reasoning on --reasoning-effort high --reasoning-budget -1` |
| VRAM strategy | PLE read directly from the SSD + expert weights kept on CPU + 12 GB GPU hotspot cache, MTP off |
| Vision | on (mmproj offloaded to GPU); this evaluation is text-only |
| Concurrency | `-np 1` single slot, all problems run serially |

Grading method:
- Math/hardcore: extract the last `ANS: xxx` line from the reply, compare loosely against the article's reference answer.
- Coding: extract the full Python code from the reply, inject the article's given `assert`s, run locally via `exec`. A problem counts as passed only if it passes on the first 0-shot try.
- Generation time and tokens come from the API `usage` / wall clock; single server slot, no concurrency interference.

---

## 3. Per-Problem Results

### 3.1 G1–G6 math & logic (6/6)

| # | Answer | Time s | Gen tokens | finish |
|---|---|---:|---:|---|
| G1 | 919 | 35.1 | 1,594 | stop |
| G2 | 4/9 | 13.7 | 639 | stop |
| G3 | 周和吴 (Zhou and Wu) | 117.2 | 6,303 | stop |
| G4 | 1870 | 18.5 | 875 | stop |
| G5 | 1216 | **293.4** | 16,763 | stop |
| G6 | 14 | 49.3 | 2,819 | stop |

G5 (ten-cell coloring, exhaustive search) was the slowest of the six math problems: the model spontaneously expanded into a large-scale enumeration and converged, without being truncated at the 32k token cap.

### 3.2 B-series hardcore (8/9)

| # | Answer | Time s | Gen tokens | finish |
|---|---|---:|---:|---|
| B1H | 86,48 | 226.5 | 10,835 | stop |
| B1L | 38,21 | 65.4 | 3,799 | stop |
| B2H | 6713/975 | 136.3 | 7,439 | stop |
| B2L | 32/95 | 31.5 | 1,608 | stop |
| B3H | 87 | **431.8** | 23,884 | stop |
| B3L | 38 | 68.4 | 3,414 | stop |
| B4H | 6,3 | 60.6 | 3,167 | stop |
| B5H | see §4 | 584.2 → 889.4 | 32,768 → 39,082 | length → stop |
| B6H | USD 5550 / EUR 600 / TX-05,TX-08,TX-09… | 27.8 | 1,142 | stop |

B3H (D8 necklace) 432 s, B1H (ternary Frobenius) 227 s, B2H (Markov expectation) 136 s — all answered correctly on the first try. The article's L7–L8 level problems are no challenge on this machine.

### 3.3 K1–K4 coding (2/4)

| # | Result | Time s | Gen tokens | Code length | Failure cause |
|---|---|---:|---:|---:|---|
| K1 folded data packet | **PASS** | 66.0 | 2,473 | 1,417 | — |
| K2 interval scheduling | **PASS** | **938.9** | 4,630 | 3,785 | — |
| K3 Excel evaluator | FAIL | 335.5 | 16,799 | 11,485 | see §4 |
| K4 relay minimum-cost | FAIL | 148.5 | 7,556 | 2,209 | see §4 |

K2 used 15.6 minutes and 4,630 tokens of thinking, then passed on the first try — the slowest problem overall, but correct.

---

## 4. Failure Attribution (important)

### 4.1 B5H — grading disputed, excluded from capability conclusions

B5H is a classic sum-and-product puzzle (`3 <= x < y <= 28 and x*y <= 120`, three rounds of dialogue): S knows the sum x+y, P knows the product x·y.

- The first test was truncated at the `-n 32768` cap (`finish=length`, 584 s / 32,768 tokens), no ANS output.
- Following the article's advice, a retest with request-level `max_tokens` raised to **65536**: 889.4 s / 39,082 tokens, `finish=stop`, answered normally with `ANS: 4,26`. **Confirms no truncation after widening the budget.**
- But that answer differs from the article's reference `4,27`, so the script graded FAIL.

**After review, this should not be counted as a model error**: exhaustively checking 105 candidate pairs against the problem statement, under three dialogue readings — (a) baseline; (b) P does not use S's first sentence; (c) a fourth sentence "P also knows it" is appended — the solution set satisfying the three-round dialogue is always **`{(4,6), (4,26)}`**. If the pair were `(4,27)`, S's sum would be 31; two pairs then remain ({(3,28),(4,27)}), so S could not have known the pair at the third statement — which the dialogue requires. Hence `(4,27)` is impossible and never in the solution set.

That is: **the model's `4,26` is one of the two valid solutions; the article's reference `4,27` contradicts the problem statement** (suspected constraint typo or answer typo in the original). The model reasoned correctly and gave a valid pair, but under the article's loose answer comparison it does not match the reference, so the script graded FAIL. B5H is therefore flagged "grading disputed", listed separately in capability stats, and not counted as evidence of model failure.

### 4.2 K3 — genuine model failure (two places)

1. The problem explicitly requires "output Python code only, **no markdown code-block markers**", yet the model still emitted ```` ``` ```` fences; the eval script threw SyntaxError on the first grading pass because of this. After stripping the fences offline the failure persisted, for a second reason:
2. The model's self-written formula parser threw `SyntaxError("unexpected token '=' in formula '=A1 + A2 * 2'")` — it didn't handle the convention that formulas start with `=`; an implementation error.

### 4.3 K4 — genuine model failure

The problem statement (with full function signature, edge/charging/energy-voucher semantics) was passed in full, no truncation (`finish=stop`). Re-running against all 7 assert cases: every one failed. In 5 spot-checked cases the return value was consistently **0** (even unreachable cases that should return `-1` returned 0), indicating a wrong Dijkstra state initialization or early-return path. A complex algorithm written incorrectly on the first try.

---

## 5. Time and Token Statistics

| Group | Total generation time | Gen tokens |
|---|---:|---:|
| Math G1–G6 | 527.2 s (8.8 min) | 28,993 |
| Hardcore B-series | 1,632.5 s (27.2 min) | 88,056 |
| B5H retest | 889.4 s (14.8 min) | 39,082 |
| Coding K1–K4 | 1,488.9 s (24.8 min) | 31,458 |
| **Total** | **4,538.0 s (75.6 min)** | **187,589** |

> Note: the total includes the B5H supplementary retest, which ran separately after the first test, so it exceeds the 68-minute initial window (09:08–10:16).

Slow-thinking overhead is significant: problems exceeding 5 minutes were K2 (938.9 s), B5H retest (889.4 s), B5H first test (584.2 s), B3H (431.8 s), K3 (335.5 s), G5 (293.4 s). This is exactly why the article stresses "give max_tokens a generous budget; don't truncate slow thinking with a low cap" — B5H's first-test failure was caused entirely by the 32k cap, not by ability.

---

## 6. Methodology Limits and Caveats

1. All problems are **0-shot, single-sample**; no multi-sampling pass-rate was taken. Under randomness (temp=1.0), individual results may vary.
2. The service is `-np 1` single-slot serial; total time ~76 minutes; not comparable with concurrent throughput.
3. Coding grading depends on "extracting code from the reply"; K3 shows that the model ignoring the "no markdown fences" instruction interferes with automatic grading — after manual cleanup it still failed, so the conclusion is unaffected.
4. B5H's reference answer is disputed after exhaustive review (§4.1); cite this pass rate with that note.
5. This evaluation is text-only; vision was not tested (the server's vision module loaded normally).
6. The eval scripts themselves went through two rounds of fixes (the first version was missing imports, truncated at 3000 chars, and left trailing fences); final scores are all based on the fixed complete code, without re-running the generations, to avoid extra time and cost.

---

## 7. Output Files

| File | Content |
|---|---|
| `eval_bench.py` | math/hardcore question set + ANS-extraction grading |
| `eval_code.py` | coding set + code extraction + assert execution |
| `eval_result_math.json` | per-problem results, G1–G6 |
| `eval_result_hard.json` | per-problem results, B-series |
| `eval_code_result.json` | K1–K4 full generated code and assert results |
| `eval_b5h_retry.json` | B5H retest at the 65536 budget |
| `Comparison-Report-Qwen4-vs-Qwen3.8-27B-EN.md` | the earlier speed/intelligence comparison (English) |
| `对比报告-Qwen4-35B-vs-Qwen3.8-27B.md` | the earlier speed/intelligence comparison (Chinese) |

---

## 8. Appendix: Side Conclusion (GitHub case parameter check)

After checking the `wiseaser/qwen4-35b-on-8gb-vram-80toks` case: it uses the **Strata 0.1.74 engine** (not llama.cpp); its parameter names are not interchangeable with this machine's, and nothing can be copied directly. But it confirms 4 points (PLE must use mmap, MTP window 2, MTP head precision doesn't determine the acceptance rate, tiered KV by context) and offers 1 new idea (an offline `--expert-profile` expert-activation ranking table to guide the hotspot cache). The current headroom script **needs no changes**. See the conversation thread and the work log for details.
