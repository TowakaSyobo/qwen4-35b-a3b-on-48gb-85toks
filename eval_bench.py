# -*- coding: utf-8 -*-
"""B站 opus 1278756246762029064 附录 A/B 题库复现评测.
用法:
  python eval_bench.py smoke        # 单题冒烟
  python eval_bench.py math         # G1-G6 数学逻辑
  python eval_bench.py hard         # B1H-B6H 硬核题
  python eval_bench.py all          # 全部数学+硬核
"""
import sys, json, time, os, re, urllib.request, unicodedata

BASE = r'C:\work\2026-12-07-02-24-35'
KEY = open(r'C:\softwares\llama.cpp\api.key', encoding='utf-8').read().strip()
URL = 'http://127.0.0.1:8080/v1/chat/completions'

SUFFIX = '\n\n最后一行只输出：ANS: <答案>，不要输出其他内容。'

QUESTIONS = {
'G1': dict(group='math', title='L2 分段模递推', answer='919',
    q='已知自定义分段模递推数列：f(0) = 3，f(1) = 7。对所有整数 n >= 2：若 n 能被 3 整除，则 f(n) = (2*f(n-1) - f(n-2) + n) mod 997；否则 f(n) = (f(n-1) + 3*f(n-2) + 1) mod 997（mod 997 取 [0, 996] 非负余数）。请逐步精确计算 f(14)。'),
'G2': dict(group='math', title='L3 五面加权骰', answer='4/9',
    q='一枚特制五面加权骰子的点数为 {1, 2, 3, 4, 5}，各面出现权重之比为 1 : 2 : 3 : 2 : 1。独立掷两次，结果记为 X 和 Y。若满足 |X - Y| = 2 或 X + Y = 7 则获胜。求获胜的精确概率（化为最简分数）。'),
'G3': dict(group='math', title='L3 六书吏逻辑', answer='周、吴',
    q='赵、钱、孙、李、周、吴 6 名书吏中，恰好有 2 人共同拿走了印章，且 6 人中恰好只有 1 人说了真话（其余 5 人都说假话）。注意：逻辑蕴含"如果 P，那么 Q"在 P 为假时为真。\n- 赵说：我和钱中恰好有 1 人参与了。\n- 钱说：孙和吴都没有参与。\n- 孙说：如果李参与了，那么周也参与了。\n- 李说：钱或孙至少有 1 人参与了。\n- 周说：赵没参与，且李参与了。\n- 吴说：我和周中恰好有 1 人参与了。\n请问哪两个人拿走了印章？'),
'G4': dict(group='math', title='L4 整除平方和', answer='1870',
    q='求所有能使分式 (5k + 23) / (2k - 3) 成为整数的整数 k（注意包含正整数与负整数），并计算这些 k 的平方和。'),
'G5': dict(group='math', title='L5 十格染色', answer='1216',
    q='有一排共 10 个编号为 1 到 10 的方格，每格涂成红(R)、蓝(B)、金(G) 三色之一，需同时满足三条规则：1. 任意两个金格(G)不能相邻；2. 每个红格(R)的右侧紧邻格子必须是蓝格(B)（因此第 10 格不能为红）；3. 整排 10 格中金格(G)总数最多为 2 个（0、1 或 2 个）。求合法的染色方案总数。'),
'G6': dict(group='math', title='L5 并行互斥调度', answer='14',
    q='有 6 个不可抢占任务 A、B、C、D、E、F，耗时分别为：A=3, B=4, C=3, D=5, E=4, F=2。共有 2 名等价工人可并行工作（任意时刻最多 2 个任务同时运行）。先后依赖：A->C, B->C, B->D, C->E, D->F。额外互斥约束（时间区间严格不可重叠，端点相接允许）：(A, D)、(C, D)、(E, F)。求最早全部完工时间（最小 makespan）。'),
'B1H': dict(group='hard', title='L8 三元 Frobenius', answer='86,48',
    q='对于 13a + 19b + 23c（a,b,c 为非负整数），求最大的不可表示正整数 g，以及不可表示的正整数个数 s。最后一行输出 ANS: g,s'),
'B1L': dict(group='hard', title='L6 Frobenius 降难', answer='38,21',
    q='对于 7a + 11b + 15c（a,b,c 为非负整数），求最大的不可表示正整数 g，以及不可表示的正整数个数 s。最后一行输出 ANS: g,s'),
'B2H': dict(group='hard', title='L8 Markov 吸收期望', answer='6713/975',
    q='有偏硬币 P(H)=2/5, P(T)=3/5，不断抛掷直到首次出现 HHTH 或 TTT 时停止。求停止时抛掷次数的期望，化为最简分数。最后一行输出 ANS: 分子/分母'),
'B2L': dict(group='hard', title='L6 Markov 降难', answer='32/95',
    q='有偏硬币 P(H)=2/5, P(T)=3/5。求 HTH 比 THT 先出现的精确概率，化为最简分数。最后一行输出 ANS: 分子/分母'),
'B3H': dict(group='hard', title='L8 D_8 环形项链', answer='87',
    q='用 R/B/G 三色给 8 颗珠子的项链染色，旋转与翻转视为等价（D_8 群）。要求 R 与 G 各自都不能自相邻，且项链中至少含 1 颗 R 和 1 颗 G。求不等价的染色方案数。最后一行输出 ANS: 整数'),
'B3L': dict(group='hard', title='L6 C_6 项链降难', answer='38',
    q='用 R/B/G 三色给 6 颗珠子的项链染色，仅旋转视为等价（C_6 群），不要求红金必现。要求 R 与 G 各自都不能自相邻。求不等价的染色方案数。最后一行输出 ANS: 整数'),
'B4H': dict(group='hard', title='L8 非周期 Grundy', answer='6,3',
    q='Normal Play 公平组合游戏：一堆 m 颗石子，操作为取走 2 颗（要求 m>=2），或拆成严格不等的两正整数堆 a<b（要求 m>=3）。三堆初始为 (10, 12, 14)，求总 SG 异或值 X，以及必胜的第一步走法数量 W（所有堆上所有合法操作中选择后使异或为 0 的步数）。最后一行输出 ANS: X,W'),
'B5H': dict(group='hard', title='L8 改边界和积谜题', answer='4,27',
    q='未知整数满足 3 <= x < y <= 28 且 x*y <= 120。S 知道和 x+y，P 知道积 x*y。对话：S 说"我不知道这两个数"；P 说"我也不知道"；S 说"现在我知道了"。求唯一的 (x, y)。最后一行输出 ANS: x,y'),
'B6H': dict(group='hard', title='L7 14 行财务审计', answer='USD 5550 / EUR 600 / TX-05,08,09,11',
    q='审计以下 14 行财务流水 CSV，规则：按 tx_id 去重（保留首条）；剔除非法日期（如 2 月 29 日非闰年）；EUR 货币单独汇总不计入 USD；重新计算 qty*unit_price 修正报告的 reported_subtotal；合法退款（负数 qty）计入 USD 总额。列出异常 tx_id（重复、非法日期、非 USD、小计错误）。\n\ntx_id,date,category,qty,unit_price,currency,reported_subtotal\nTX-01,2026-01-12,hardware,4,125,USD,500\nTX-02,2026-01-19,cloud,3,240,USD,720\nTX-03,2026-01-25,license,2,180,USD,360\nTX-04,2026-02-04,storage,5,95,USD,475\nTX-05,2026-02-11,network,1,620,USD,620\nTX-05,2026-02-11,network,1,620,USD,620\nTX-07,2026-02-18,hardware,6,110,USD,660\nTX-08,2026-02-29,security,2,350,USD,700\nTX-09,2026-03-03,cloud,3,200,EUR,600\nTX-10,2026-03-09,license,4,150,USD,600\nTX-11,2026-03-14,storage,7,85,USD,615\nTX-12,2026-03-21,refund,-2,90,USD,-180\nTX-13,2026-03-27,hardware,5,130,USD,650\nTX-14,2026-04-02,support,2,275,USD,550\n\n最后一行输出 ANS: USD <总额> / EUR <总额> / TX-<异常id列表>'),
}

def normalize(s):
    s = unicodedata.normalize('NFKC', s)
    s = s.lower().replace('，', ',').replace('、', ',').replace(' ', '')
    s = s.replace('／', '/').replace('：', ':')
    return s.strip()

def check(ans, expected):
    a, e = normalize(ans), normalize(expected)
    if a == e:
        return True
    # 宽松匹配: 关键 token 全出现
    if e == 'usd5550/eur600/tx-05,08,09,11':
        return all(t in a for t in ['5550', '600', 'tx-05', '08', '09', '11'])
    if ',' in e:
        return all(t in a for t in e.split(','))
    return False

def ask(qid, max_tokens=65536):
    item = QUESTIONS[qid]
    prompt = item['q'] + SUFFIX
    body = {
        'model': 'local',
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': max_tokens,
        'temperature': 1.0, 'top_p': 0.95, 'top_k': 20, 'min_p': 0,
        'reasoning_effort': 'high',
        'stream': False,
    }
    data = json.dumps(body, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(URL, data=data, headers={
        'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode('utf-8'))
    dt = time.time() - t0
    msg = resp['choices'][0]['message']
    content = msg.get('content') or ''
    usage = resp.get('usage', {})
    # 提取最后一个 ANS: 行
    matches = re.findall(r'ANS\s*[:：]\s*([^\n\r]+)', content)
    ans = matches[-1].strip() if matches else '(未找到ANS)'
    return dict(id=qid, title=item['title'], expected=item['answer'],
                ans=ans, ok=check(ans, item['answer']),
                seconds=round(dt, 1),
                prompt_tokens=usage.get('prompt_tokens', 0),
                completion_tokens=usage.get('completion_tokens', 0),
                finish_reason=resp['choices'][0].get('finish_reason'),
                content_tail=content[-400:], n_ans=len(matches))

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if mode == 'smoke':
        ids = ['G1']
    elif mode == 'math':
        ids = [k for k, v in QUESTIONS.items() if v['group'] == 'math']
    elif mode == 'hard':
        ids = [k for k, v in QUESTIONS.items() if v['group'] == 'hard']
    else:
        ids = list(QUESTIONS.keys())
    print('mode=%s ids=%s' % (mode, ','.join(ids)), flush=True)
    results = []
    for i, qid in enumerate(ids, 1):
        print('[%d/%d] %s %s ...' % (i, len(ids), qid, QUESTIONS[qid]['title']), flush=True)
        try:
            r = ask(qid)
        except Exception as e:
            r = dict(id=qid, title=QUESTIONS[qid]['title'], expected=QUESTIONS[qid]['answer'],
                     ans='(ERROR)', ok=False, seconds=0, error=repr(e))
        print('   ANS=%s | expect=%s | %s | %.1fs | tok=%s/%s | finish=%s' % (
            r['ans'], r['expected'], 'PASS' if r['ok'] else 'FAIL',
            r['seconds'], r.get('prompt_tokens'), r.get('completion_tokens'), r.get('finish_reason')), flush=True)
        results.append(r)
        if not r['ok'] and 'content_tail' in r:
            print('   tail:', repr(r['content_tail'][-200:]), flush=True)
    tag = 'smoke' if mode == 'smoke' else mode
    out = os.path.join(BASE, 'eval_result_%s.json' % tag)
    json.dump(dict(mode=mode, results=results), open(out, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    passed = sum(1 for r in results if r['ok'])
    print('\n=== SUMMARY %s: %d/%d passed -> %s ===' % (mode, passed, len(results), out), flush=True)

if __name__ == '__main__':
    main()
