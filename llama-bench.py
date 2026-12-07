#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
llama-server 性能基准测试（OpenAI-compatible /v1/chat/completions）

用法:
  python llama-bench.py run Qwen3.8-27B          # 跑测试，结果存 bench_Qwen3.8-27B_*.json
  python llama-bench.py run Qwen4-35B-A3B        # 换模型后再跑一次
  python llama-bench.py compare <结果1.json> <结果2.json>   # 自动比对

测试条件固定：reasoning_effort=off（关思考），greedy 采样，确保两次可比。
指标：TTFT、prompt 处理速度、生成速度、MTP 接受率、峰值显存。
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.error
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_URL = "http://127.0.0.1:8080"
KEY_FILE = r"C:\softwares\llama.cpp\api.key"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLES = 3          # 每组测试次数（第1次预热丢弃，后2次取中位数）
TTFT_CHAR = 8        # 判定"首个可见 token"的最小内容长度

# 固定文本：保证两次测试 prompt 内容一致
BLOCK = (
    "本地大模型性能测试用于评估推理引擎在不同上下文长度下的处理能力。"
    "本段文本为固定内容以确保多次测试之间具有可比性，包含中文标点、数字 12345 与 English words mixed together。"
)


def make_prompt(n_chars):
    body = (BLOCK * (n_chars // len(BLOCK) + 1))[:n_chars]
    return "请阅读以下内容并直接给出三点总结（不要展开推理）：\n\n" + body + "\n\n三点总结："


CASES = [
    ("短问答",    make_prompt(200),   128),
    ("中等任务",  make_prompt(1600),  256),
    ("长上下文",  make_prompt(10000), 128),
]


def api_key():
    try:
        with open(KEY_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return None


def fetch(path):
    req = urllib.request.Request(BASE_URL + path)
    k = api_key()
    if k:
        req.add_header("Authorization", "Bearer " + k)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def get_model_id():
    data = json.loads(fetch("/v1/models"))
    ids = [m.get("id") for m in data.get("data", []) if m.get("id")]
    if not ids:
        raise RuntimeError("/v1/models 未返回模型 id")
    return ids[0]


class VramSampler:
    """后台线程周期性采样 nvidia-smi 显存占用，取测试期间峰值。"""
    def __init__(self, interval=0.4):
        self.interval = interval
        self.peak = 0
        self._stop = threading.Event()

    def _loop(self):
        while not self._stop.is_set():
            try:
                out = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                    stderr=subprocess.DEVNULL, timeout=3,
                ).decode("utf-8", "replace").strip().splitlines()
                self.peak = max(self.peak, max(int(x) for x in out))
            except Exception:
                pass
            self._stop.wait(self.interval)

    def __enter__(self):
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self._stop.set()
        self.thread.join(timeout=2)


def run_once(model_id, prompt, max_tokens):
    """发一次流式请求，返回 timings + TTFT。"""
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "reasoning_effort": "off",   # 顶层字段；chat_template_kwargs 传法会 500
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + "/v1/chat/completions", data=body,
        headers={"Content-Type": "application/json"},
    )
    k = api_key()
    if k:
        req.add_header("Authorization", "Bearer " + k)

    t0 = time.perf_counter()
    ttft = None
    timings = None
    chars = 0
    with urllib.request.urlopen(req, timeout=1800) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data: "):
                continue
            data = line[6:]
            if data.strip() == "[DONE]":
                break
            try:
                obj = json.loads(data)
            except Exception:
                continue
            if ttft is None:
                delta = (obj.get("choices") or [{}])[0].get("delta") or {}
                content = (delta.get("content") or "") + (delta.get("reasoning_content") or "")
                chars += len(content)
                if chars >= TTFT_CHAR:
                    ttft = time.perf_counter() - t0
            if obj.get("timings"):
                timings = obj["timings"]

    total = time.perf_counter() - t0
    if not timings:
        raise RuntimeError("响应中未找到 timings，请确认 --jinja 与 stream_options 已启用")
    return {
        "ttft_s": round(ttft if ttft is not None else -1, 3),
        "prompt_n": timings.get("prompt_n", 0),
        "prompt_ms": timings.get("prompt_ms", 0),
        "prompt_tps": round(timings.get("prompt_per_second", 0), 2),
        "predicted_n": timings.get("predicted_n", 0),
        "predicted_ms": timings.get("predicted_ms", 0),
        "gen_tps": round(timings.get("predicted_per_second", 0), 2),
        "draft_n": timings.get("draft_n", 0),
        "draft_accepted": timings.get("draft_n_accepted", 0),
        "total_s": round(total, 3),
    }


def system_info():
    info = {"datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
             "--format=csv,noheader"], stderr=subprocess.DEVNULL,
        ).decode("utf-8", "replace").strip()
        info["gpu"] = out
    except Exception:
        info["gpu"] = "n/a"
    try:
        out = subprocess.check_output(
            ["wmic", "computersystem", "get", "TotalPhysicalMemory"],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", "replace")
        m = re.search(r"\d+", out.split("\n")[-2] if "\n" in out else out)
        info["ram_gb"] = round(int(m.group()) / 1e9, 1) if m else "n/a"
    except Exception:
        info["ram_gb"] = "n/a"
    return info


def cmd_run(args):
    try:
        model_id = get_model_id()
        fetch("/health")
    except Exception as e:
        print(f"[错误] 无法连接 {BASE_URL}：{e}")
        print("       请先启动对应的 llama-server 服务。")
        sys.exit(1)

    info = system_info()
    info["model_id"] = model_id
    info["label"] = args.label
    info["samples"] = SAMPLES
    info["reasoning_effort"] = "off"
    info["temperature"] = 0

    print(f"\n模型 id : {model_id}")
    print(f"测试条件: reasoning=off, temp=0, 每组 {SAMPLES} 次（第1次预热）\n")

    results = []
    for name, prompt, max_tokens in CASES:
        print(f"[{name}] prompt≈{len(prompt)}字, max_tokens={max_tokens}")
        runs = []
        with VramSampler() as sampler:
            for i in range(SAMPLES):
                try:
                    r = run_once(model_id, prompt, max_tokens)
                except Exception as e:
                    print(f"  第{i+1}次失败: {e}")
                    sys.exit(1)
                runs.append(r)
                print(f"  第{i+1}次: TTFT {r['ttft_s']:>6.3f}s | "
                      f"prefill {r['prompt_tps']:>8.2f} t/s | "
                      f"gen {r['gen_tps']:>6.2f} t/s | "
                      f"peak {sampler.peak} MiB")
        valid = runs[1:] if len(runs) > 1 else runs
        def med(key):
            vals = [r[key] for r in valid if r[key] >= 0]
            return round(statistics.median(vals), 3) if vals else 0
        # prefill/TTFT 用第 1 次冷启动数据：后续次数命中 --cache-reuse，
        # prompt_n 只剩几个 token，prompt_per_second 会失真。
        cold = runs[0]
        acc = None
        total_draft = sum(r["draft_n"] for r in valid)
        if total_draft > 0:
            acc = round(sum(r["draft_accepted"] for r in valid) / total_draft * 100, 2)
        entry = {
            "case": name,
            "prompt_chars": len(prompt),
            "max_tokens": max_tokens,
            "ttft_s": cold["ttft_s"],          # 冷启动 TTFT
            "prompt_tps": cold["prompt_tps"],  # 冷启动 prefill
            "prompt_n": cold["prompt_n"],
            "gen_tps": med("gen_tps"),         # 生成速度用后 2 次中位数
            "predicted_n": med("predicted_n"),
            "draft_accept_pct": acc,
            "peak_vram_mib": sampler.peak,
            "raw": runs,
        }
        results.append(entry)
        print(f"  → 中位数: TTFT {entry['ttft_s']}s | prefill {entry['prompt_tps']} t/s | "
              f"gen {entry['gen_tps']} t/s | MTP接受率 {acc}%\n")

    info["results"] = results
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = re.sub(r"[^\w.\-]", "_", args.label)
    path = os.path.join(OUT_DIR, f"bench_{safe}_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print(f"结果已保存: {path}")
    print(f"用 python llama-bench.py compare <旧.json> <新.json> 比对")


def cmd_compare(args):
    a = json.load(open(args.old, encoding="utf-8"))
    b = json.load(open(args.new, encoding="utf-8"))
    print("\n" + "=" * 92)
    print(f"对比: {a['label']}  →  {b['label']}")
    print(f"时间: {a['datetime']}  →  {b['datetime']}")
    print("=" * 92)
    hdr = f"{'场景':<10} {'TTFT(s)':>16} {'Prefill(t/s)':>20} {'生成(t/s)':>18} {'MTP接受率':>18} {'峰值显存':>18}"
    print(hdr)
    print("-" * 92)
    def cell(v1, v2, unit="", higher_better=True):
        if v1 in (None, 0) or v2 in (None, 0):
            return f"{str(v1):>8} → {str(v2):<8}"
        delta = (v2 - v1) / v1 * 100
        mark = "+" if delta > 0 else ""
        good = (delta > 0) == higher_better
        return f"{v1:>8} → {v2:<8} {mark}{delta:+.0f}%{'↑' if good else '↓'}"
    for ra, rb in zip(a["results"], b["results"]):
        print(f"{ra['case']:<10} "
              f"{cell(ra['ttft_s'], rb['ttft_s'], higher_better=False):>16} "
              f"{cell(ra['prompt_tps'], rb['prompt_tps']):>20} "
              f"{cell(ra['gen_tps'], rb['gen_tps']):>18} "
              f"{cell(ra['draft_accept_pct'], rb['draft_accept_pct']):>18} "
              f"{cell(ra['peak_vram_mib'], rb['peak_vram_mib'], higher_better=False):>18}")
    print("-" * 92)
    print("注：TTFT/显存越低越好；Prefill/生成/接受率越高越好。")
    print("    两次测试均为 reasoning=off、temp=0，结果可比。\n")


def main():
    p = argparse.ArgumentParser(description="llama-server 性能基准与对比")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="运行测试")
    r.add_argument("label", help="结果标签，如 Qwen3.8-27B")
    r.set_defaults(func=cmd_run)
    c = sub.add_parser("compare", help="比对两份结果")
    c.add_argument("old", help="旧结果 json")
    c.add_argument("new", help="新结果 json")
    c.set_defaults(func=cmd_compare)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
