# -*- coding: utf-8 -*-
"""B站附录 A 编程题 K1-K4 评测: 让模型写代码 -> 提取 -> 本地跑断言.
用法: python eval_code.py [k1|k2|k3|k4|all]  (默认 all, 0-shot 一次通过)
"""
import sys, json, time, os, re, urllib.request

BASE = r'C:\work\2026-12-07-02-24-35'
KEY = open(r'C:\softwares\llama.cpp\api.key', encoding='utf-8').read().strip()
URL = 'http://127.0.0.1:8080/v1/chat/completions'

PROMPTS = {
'k1': '''用 Python 实现函数 fold_packets(data: bytes) -> list[bytes]。
解析 0x7E 共享定界符二进制流 + 0x7D 异或 0x20 转义 + 末尾 1 字节 XOR 校验；跳过噪声、空帧与孤立 0x7D。
要求：只输出 Python 代码（包含 import 和函数定义），不要解释，不要 markdown 代码块标记。''',
'k2': '''用 Python 实现函数 schedule_work(open_wins, blackouts, start_t, duration)。
合并乱序重叠半开区间 [s, e)，扣除维护窗 blackouts，跨暂停分配 duration >= 0 分钟；不足抛 ValueError。
返回 (结束时刻, [(s,e),...])。要求：只输出 Python 代码（包含 import 和函数定义），不要解释，不要 markdown 代码块标记。''',
'k3': '''用 Python 实现函数 eval_sheet(cells: dict) -> dict[str, int]。
计算 Excel 单元格表格：支持数字字面量、= 开头公式；运算符 + - * / 整数运算（向零取整）；SUM(A1:B2) 含反转区间 B2:A1；IF 严格短路（条件为假不求值分支）；单元格引用；记忆化与循环引用判环。禁止使用 eval/exec/compile/ast（允许 re.compile）。
要求：只输出 Python 代码（包含 import 和函数定义），不要解释，不要 markdown 代码块标记。''',
'k4': '''用 Python 实现函数 min_relay_cost(n, edges, charge_cost, src, dst, cap, init_batt) -> int。
edges 为 (u,v,time,energy) 的有向边列表（含环/重边/自环）；charge_cost[i] 为节点 i 整数充电单价（None 无桩）；从 src 到 dst，电池容量 cap 初始 init_batt，路上耗电，可在节点花钱充满（按整数单位计费）。含 1 张一次性节能券，可将任一边耗电降为 energy//2。求最小总花费，不可达返回 -1。
要求：只输出 Python 代码（包含 import 和函数定义），不要解释，不要 markdown 代码块标记。''',
}

ASSERTS = {
'k1': '''
def mk(payload, corrupt=False):
    x = 0
    for p in payload: x ^= p
    if corrupt: x ^= 1
    out = bytearray([0x7E])
    for b in payload + bytes([x]):
        if b in (0x7E, 0x7D): out.extend([0x7D, b ^ 0x20])
        else: out.append(b)
    out.append(0x7E)
    return bytes(out)
assert fold_packets(b"\\x01\\x02" + mk(b"hi") + b"\\x7E\\x7E" + mk(b"bad", True) + mk(b"\\x7E\\x7D\\x00\\xFF")[:-1] + mk(b"ok") + b"\\x7E\\x41\\x7D\\x7E" + b"\\x7E\\x41\\x41") == [b"hi", b"\\x7E\\x7D\\x00\\xFF", b"ok"]
assert fold_packets(mk(b"AB")[:-1] + mk(b"CD")) == [b"AB", b"CD"]
assert fold_packets(b"\\x7E\\x00\\x7E\\x7E") == []
assert fold_packets(mk(b"\\x7E")) == [b"\\x7E"]
assert fold_packets(mk(b"\\x7D")) == [b"\\x7D"]
assert fold_packets(b"\\x7E\\x7D\\x5E\\x7D\\x5E\\x7E") == [b"\\x7E"]
''',
'k2': '''
assert schedule_work([(30,50),(0,10),(8,20),(5,5)], [(15,35),(5,7)], 3, 18) == (43, [(3,5),(7,15),(35,43)])
assert schedule_work([(10,20),(20,30)], [], 15, 10) == (25, [(15,25)])
assert schedule_work([(0,10)], [(0,10)], 0, 0) == (0, [])
assert schedule_work([(0,100)], [(20,40),(30,50),(10,25)], 0, 30) == (70, [(0,10),(50,70)])
assert schedule_work([(0,10),(20,30)], [(0,12)], 5, 10) == (30, [(20,30)])
''',
'k3': '''
c = {"A1":10,"A2":-7,"B1":"=A1 + A2 * 2","B2":"=A2 / 2","C1":"=SUM(A1:B2)","E1":"=SUM(B2:A1)","C2":"=IF(C1 < 0, -(A1 - B1), A1 * 3)","C3":"=IF(B1 == -4, Z99 + 5, 100)","D1":"=IF(A1 >= 10, (C2 + 2) / -3, 0)","D2":"=2 * -3 + IF(A1 != 10, 1/0, 9)"}
r = eval_sheet(c)
assert r["B1"] == -4 and r["B2"] == -3 and r["C1"] == -4 and r["E1"] == -4
assert r["C2"] == -14 and r["C3"] == 5 and r["D1"] == 4 and r["D2"] == 3
dag = {"A1":1,"B1":1}
for i in range(2,27):
    dag[f"A{i}"] = f"=A{i-1} + B{i-1}"
    dag[f"B{i}"] = f"=A{i-1} + B{i-1}"
assert eval_sheet(dag)["A26"] == (1 << 25)
''',
'k4': '''
assert min_relay_cost(3, [(0,1,11,5),(1,2,4,2)], [None,10,None], 0, 2, 6, 5) == 47
assert min_relay_cost(3, [(0,1,4,0),(1,2,8,0),(0,2,10,100)], [2,10,None], 0, 2, 8, 2) == 12
assert min_relay_cost(3, [(0,1,15,0),(1,0,1,0),(1,2,1,0)], [1,1,1], 0, 2, 6, 6) == -1
assert min_relay_cost(4, [(0,1,2,0),(1,0,2,0),(0,2,6,1),(2,3,9,2)], [None,3,None,None], 0, 3, 10, 4) == -1
assert min_relay_cost(4, [(0,1,2,0),(1,0,2,0),(0,2,6,1),(2,3,9,2)], [None,3,None,None], 0, 3, 12, 4) == 33
assert min_relay_cost(3, [(0,1,6,1),(1,2,10,1)], [100,50,None], 0, 2, 10, 6) == 252
assert min_relay_cost(2, [(0,1,10,1),(0,1,4,20)], [None,None], 0, 1, 5, 5) == 1
''',
}

def extract_code(text):
    # 去 markdown 围栏, 保留完整内容(含 import)
    m = re.search(r'```(?:python)?\s*\n(.*?)```', text, re.S)
    if m:
        return m.group(1)
    # 直接返回全文, 过滤掉可能的解释性前后缀行
    lines = text.split('\n')
    out = []
    started = False
    for ln in lines:
        s = ln.strip()
        if s.startswith(('import ', 'from ', 'def ', 'class ', '@', '#')) or started:
            started = True
            out.append(ln)
    return '\n'.join(out) if out else text

def ask(qid):
    body = {'model': 'local',
            'messages': [{'role': 'user', 'content': PROMPTS[qid]}],
            'max_tokens': 65536, 'temperature': 1.0, 'top_p': 0.95,
            'top_k': 20, 'min_p': 0, 'reasoning_effort': 'high', 'stream': False}
    req = urllib.request.Request(URL, data=json.dumps(body).encode('utf-8'),
        headers={'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode('utf-8'))
    dt = time.time() - t0
    content = resp['choices'][0]['message'].get('content') or ''
    usage = resp.get('usage', {})
    return content, dt, usage, resp['choices'][0].get('finish_reason')

def run_asserts(qid, code):
    # 补齐常见 import (模型常在代码块外写, 或被提取规则漏掉)
    prelude = ('import heapq, itertools, collections, functools, math, re, bisect\n'
               'from collections import defaultdict, deque, Counter\n'
               'from functools import lru_cache\n'
               'from itertools import product, permutations, combinations\n'
               'from typing import Iterable, Sequence, List, Tuple, Dict, Optional, Union, Set\n')
    full = prelude + '\n' + code + '\n' + ASSERTS[qid]
    ns = {'__name__': '__eval__'}   # 隔离, 防止模型自写 __main__ 断言触发
    try:
        exec(compile(full, '<generated>', 'exec'), ns)
        return True, 'OK'
    except Exception as e:
        return False, repr(e)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'all'
    ids = [mode] if mode != 'all' else list(PROMPTS.keys())
    print('mode=%s ids=%s' % (mode, ','.join(ids)), flush=True)
    results = []
    for qid in ids:
        print('[%s] generating code ...' % qid, flush=True)
        try:
            code, dt, usage, fr = ask(qid)
        except Exception as e:
            print('  API ERROR', repr(e), flush=True)
            results.append(dict(id=qid, ok=False, error=repr(e)))
            continue
        extracted = extract_code(code)
        ok, msg = run_asserts(qid, extracted)
        print('  %s gen=%.1fs tok=%s finish=%s codelen=%d | ASSERT %s: %s' % (
            qid, dt, usage.get('completion_tokens'), fr, len(extracted),
            'PASS' if ok else 'FAIL', msg[:200]), flush=True)
        results.append(dict(id=qid, ok=ok, assert_msg=msg, seconds=round(dt,1),
                            prompt_tokens=usage.get('prompt_tokens',0),
                            completion_tokens=usage.get('completion_tokens',0),
                            finish_reason=fr, code=extracted))
    out = os.path.join(BASE, 'eval_code_result.json')
    json.dump(dict(mode=mode, results=results), open(out,'w',encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n=== CODE SUMMARY: %d/%d passed -> %s ===' % (
        sum(1 for r in results if r.get('ok')), len(results), out), flush=True)

if __name__ == '__main__':
    main()
