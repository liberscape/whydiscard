"""三人麻将的回归测试：核对已确认过的结果。python tests/golden_sanma.py

用公开的示例牌谱（app/demo/sanma.json，AI 自我对局）和 Hakugin V8。没有放权重就跳过。"""

import os, sys, tempfile

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, H)
from run import analyze, given
import hakugin

if not hakugin.available():
    sys.exit('跳过：没有 Hakugin 的权重（config 里的 weights_3p）')
bad = 0


def ck(n, got, want, tol=0.03):
    global bad
    ok = abs(got - want) <= tol if isinstance(want, float) else got == want
    bad += not ok
    print('通过' if ok else '失败', n, got if not isinstance(got, float) else round(got, 3), '应为', want)


DEMO = os.path.join(os.path.dirname(H), 'app', 'demo', 'sanma.json')
with tempfile.TemporaryDirectory() as t:  # 2026-12-21 定的基准
    f, P, D, F = analyze(DEMO, 1, t)
    T = {(q['round'], q['event']): q for q in F}
    ck('决策数', len(D), 107)  # 含东 3 局宣告九种九牌的那一手
    ck('与AI一致', sum(d['actual'] == d['best'] for d in D), 78)
    ck(
        '明显失误',
        sorted((d['round'], d['event']) for d in D if d['p_actual'] < 0.1 and d['p_best'] > 0.5 and d['actual'] != d['best']),
        [(1, 2), (1, 22), (1, 28), (3, 97), (4, 18), (5, 18), (6, 26), (7, 48), (8, 18), (8, 41), (9, 48)],
    )
    want = {(0, 46): 3.594, (3, 82): 1.457, (3, 97): 4.297, (3, 103): 1.88, (6, 40): -0.617, (7, 80): 0.125, (8, 35): -0.172, (8, 41): -2.864, (9, 48): -4.358, (9, 60): -0.041}
    ck('攻防难局', sorted(T), sorted(want))
    for k, v in want.items():
        ck(f'{k} 合计', T[k]['total'], v)
    for k, v in {'下家立直': -5.379, '点数状况': -0.428, '接近终局': -0.152, '自己是亲家': 0.495, '自己拔的北': 0.399, '立直家拔的北': -0.156}.items():  # 2026-12-22 点数拉平后各种名次轮着用
        ck('(6, 40) ' + k, T[6, 40]['shapley'][k], v)
    g = given(T[6, 40]['combos'], T[6, 40]['F'])
    for k, v in {'base': -0.833, 'without': 4.929}.items():
        ck('(6, 40) 立直前提 ' + k, g[k], v)
    ck('(3, 97) 比的是哪两巡', T[3, 97]['turn'], [15, 8])  # 2026-12-22 拆出巡目
    ck('(3, 97) 巡目', T[3, 97]['shapley']['巡目'], -0.866)
print('\n全部通过' if not bad else f'\n{bad} 项失败')
sys.exit(bool(bad))
