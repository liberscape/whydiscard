"""回归测试：核对已确认过的结果。python tests/golden.py

用公开的示例牌谱（app/demo，AI 自我对局）。private/sample/golden_private.py 是本机另外加的核对，不公开，没有就跳过。"""

import os, sys, tempfile

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, H)
from run import analyze, factor_table, given, scores, shapley, strip, whatif

OWN = os.path.join(os.path.dirname(H), 'private', 'sample', 'golden_private.py')
bad = 0


def ck(n, got, want, tol=0.03):
    global bad
    ok = abs(got - want) <= tol if isinstance(want, float) else got == want
    bad += not ok
    print('通过' if ok else '失败', n, got if not isinstance(got, float) else round(got, 3), '应为', want)


DEMO = os.path.join(os.path.dirname(H), 'app', 'demo', 'demo.json')
with tempfile.TemporaryDirectory() as t:  # 2026-12-19 定的基准
    f, P, D, F = analyze(DEMO, 2, t)
    ck('示例 决策数', len(D), 116)
    ck('示例 与AI一致', sum(d['actual'] == d['best'] for d in D), 78)
    ck(
        '示例 明显失误',
        sorted((d['round'], d['event']) for d in D if d['p_actual'] < 0.1 and d['p_best'] > 0.5 and d['actual'] != d['best']),
        [(0, 57), (4, 30), (4, 38), (6, 66), (7, 20), (7, 86), (8, 30), (8, 67)],
    )
    T = {(q['round'], q['event']): q for q in F}
    for k, v in {
        (2, 60): -2.025,
        (3, 74): 6.407,
        (3, 82): 6.739,
        (3, 90): -1.548,
        (6, 67): 0.133,
        (7, 20): 2.51,
        (7, 28): 0.122,
        (7, 36): 1.547,
        (7, 86): -3.257,
        (7, 102): 0.446,
        (7, 110): -1.715,
        (7, 118): -0.149,
    }.items():
        ck(f'示例 {k} 合计', T[k]['total'], v)
    # 2026-12-22 起，去掉宝牌时只换让自己有宝牌的那张指示牌。这一手只有赤5、没有别的宝牌，以前会白白换掉一张不相干的，数值跟着偏了
    # 同日又改：点数拉平以后，各种名次轮着用（以前同分时的名次只看座位）。牵涉点数状况的几项因此各差 0.01～0.15
    for k, v in {'下家立直': -4.975, '对面立直': -5.208, '点数状况': 1.097, '接近终局': 0.121, '手里的宝牌': 0.753}.items():
        ck('示例 (6, 67) ' + k, T[6, 67]['shapley'][k], v)
    q = T[7, 20]  # 立直当作前提：点数的影响比放在一起比时大，把守变成攻
    g = given(q['combos'], q['F'])
    for k, got, v in (('含立直的局面', g['base'], -1.679), ('点数状况', g['shapley']['点数状况'], 3.428), ('没有立直', g['without'], 7.482), ('放在一起比的点数状况', q['shapley']['点数状况'], 1.731)):
        ck('示例 (7, 20) 立直前提 ' + k, got, v)
    # 2026-12-22 拆出“某家副露”和“巡目”：合计不变；不拆时的各种局面就是拆开时的前一段，一个字都不差
    for k, turn, want in ((3, 74), [9, 6], {'对面副露': -1.455, '手里的宝牌': 2.107, '巡目': -0.132}), ((7, 86), [11, 6], {'巡目': 2.069, '下家立直': 0.888}):
        ck(f'示例 {k} 比的是哪两巡', T[k]['turn'], turn)
        for n, v in want.items():
            ck(f'示例 {k} {n}', T[k]['shapley'][n], v)
    pos = [{k: q[k] for k in ('round', 'event')} for q in F]
    new, old = strip(f, pos, t), strip(f, [{**p, 'flow': False} for p in pos], t)
    ck('不拆副露和巡目时和以前一样', [q['F'] == p['F'][: len(q['F'])] and q['all'] == p['all'][: len(q['all'])] and not any(x == '巡目' or x.endswith('副露') for x in q['F']) for q, p in zip(old, new)], [True] * len(pos))
    q7 = strip(f, [{'round': 7, 'event': 20, 'since7': False}], t)[0]  # 以前存下来的记录回看时用当时的拆法，数值要和当时一样
    old7 = given(factor_table({**q7, 'a': q['a'], 'b': q['b']}, scores(q7['all']))['combos'], q7['F'])
    ck('示例 (7, 20) 以前的拆法 点数状况', old7['shapley']['点数状况'], 3.298)
if os.path.exists(OWN):
    import runpy

    runpy.run_path(OWN, {'ck': ck, 'analyze': analyze, 'whatif': whatif, 'shapley': shapley})
print('\n全部通过' if not bad else f'\n{bad} 项失败')
sys.exit(bool(bad))
