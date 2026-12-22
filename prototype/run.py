"""一条命令：牌谱 → 明显失误 + 攻防难局的要素表。
用法: python run.py <牌谱.json> --seat 0 [--out report]        需要 Node 18+，见 README"""

import sys, os, json, math, argparse, subprocess, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'py'))
import numpy as np
from mortal_net import ACT, TILE, PlayerState, balance, default, gaps, scores


class NodeError(RuntimeError):
    """engine.js 没有跑成，内容是它的报错。missing：这台电脑上找不到 Node"""

    def __init__(self, text, missing=False):
        super().__init__(text)
        self.missing = missing


def node(*a):
    try:
        r = subprocess.run(
            [os.environ.get('NAZEKIRU_NODE', 'node'), os.path.join(HERE, 'engine.js'), *map(str, a)],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )  # 没有命令行窗口的程序里，不加这个会闪黑框
    except FileNotFoundError:
        raise NodeError('找不到 Node', missing=True) from None
    if r.returncode:
        raise NodeError(r.stderr.strip() or f'engine.js 退出码 {r.returncode}')


def dump(f, x):
    with open(f, 'w', encoding='utf-8') as h:
        json.dump(x, h, ensure_ascii=False)


def loadj(f):
    with open(f, encoding='utf-8') as h:
        return json.load(h)


RED = {34: 4, 35: 13, 36: 22}


def actual(ev, i, me):
    for e in ev[i + 1 :]:
        if e['type'] in ('reach_accepted', 'dora'):
            continue
        if e.get('actor') == me:
            t = e['type']
            if t == 'reach':
                return 37
            if t == 'dahai':
                return ACT.index(e['pai'])
            if t == 'pon':
                return 41
            if t == 'chi':
                p = sorted(int(c[0]) for c in e['consumed'])
                x = int(e['pai'][0])
                return 38 if x < p[0] else 40 if x > p[1] else 39
            if t in ('ankan', 'kakan', 'daiminkan'):
                return 42
            if t == 'kita':
                return 46
        return 45
    return None


def beaten(ev, i, me, can):
    """只能吃，牌却被别家碰走或杠走了：碰和杠优先，牌谱里看不出这一家喊没喊吃，不能当作“没有鸣牌”。can：引擎说这时能做什么"""
    if not can.can_chi or can.can_pon or can.can_daiminkan or can.can_ron_agari:
        return False
    e = next((e for e in ev[i + 1 :] if e['type'] not in ('reach_accepted', 'dora')), {})
    return e.get('type') in ('pon', 'daiminkan') and e['actor'] != me


def ended(rd, i, q):
    """一局停在第 i 个事件、后面没有自己的动作时，这一家实际做了什么：从这一局的结果判断；看不出来就返回 None。
    q 是主 AI 的看法，只用来看哪些动作合法"""
    res = rd.get('result')
    if not res:
        return 43 if int(np.argmax(q)) == 43 else None  # 牌谱没有写结果，只能当作和了
    if any(w['seat'] == rd['id'] for w in res.get('win') or []):
        return 43
    if rd['ev'][i].get('actor') == rd['id']:
        return 44 if res['type'] == '途中流局' and res.get('why') in (None, 1) and np.isfinite(q[44]) else None  # 自己摸牌后流局，九种九牌
    if res['type'] == '途中流局' and res.get('why') == 5:
        return 43 if np.isfinite(q[43]) else None  # 三家和了途中流局：能荣和的其余三家全都点了荣和，不是见逃
    return 45 if np.isfinite(q[43]) else None  # 能荣和却没有和。只能吃碰的不算：可能是喊了但别家荣和优先


def candidates(P):
    """需要做选择的局面（由 libriichi 判定，和用哪个 AI 无关）：[{round, event, actual}]"""
    if P.get('players') == 3:
        import sanma

        return [{'round': r, 'event': i, 'actual': actual(P['rounds'][r]['ev'], i, P['rounds'][r]['id'])} for r, i in sanma.candidates(P)]
    D = []
    for ri, r in enumerate(P['rounds']):
        s = PlayerState(r['id'])
        for i, e in enumerate(r['ev']):
            if i == 0:
                continue
            can = s.update(json.dumps(e))
            if can.can_act and s.encode_obs(4, False)[1].sum() > 1 and not beaten(r['ev'], i, r['id'], can):
                D.append({'round': ri, 'event': i, 'actual': actual(r['ev'], i, r['id'])})
    return D


def fallback(P):
    """没有指定 AI 时，用 config 里写的权重"""
    if P.get('players') == 3:
        import hakugin

        return hakugin.default()
    return default()


def view(q, a):
    """一个 AI 在一手里的看法。q：各个动作的 logit（Mortal 是 Q 值），-inf 是不能做；整行 nan 表示这个 AI 在这里没给出选择"""
    if not np.isfinite(q).any():
        return None
    b = int(np.argmax(q))
    p = np.exp(q - q[b])
    p /= p.sum()
    return {
        'best': b,
        'gap': float(q[b] - q[a]) if np.isfinite(q[a]) else None,
        'p_actual': float(p[a]),
        'p_best': float(p[b]),
        'q': {ACT[k]: float(v) for k, v in enumerate(q) if np.isfinite(v)},
    }


def decisions(P, ais=None, progress=None):
    """ais：要用的 AI，第一个是主 AI（决定哪些手算失误、哪些手要拆解）。多个 AI 时每一手另有 by：各 AI 的看法，顺序同 ais"""
    ais = ais or [fallback(P)]
    D, out = candidates(P), []
    if progress:
        progress(0)
    for d, q in zip(D, ais[0].logits_at(P, [(d['round'], d['event']) for d in D])):
        if not np.isfinite(q).any():
            continue  # 主 AI 认为这里不用选
        if d['actual'] is None:
            d['actual'] = ended(P['rounds'][d['round']], d['event'], q)
            if d['actual'] is None:
                continue
        d.update(view(q, d['actual']))
        out.append(d)
    if len(ais) > 1:
        pts = [(d['round'], d['event']) for d in out]
        for d in out:
            d['by'] = [{k: d[k] for k in ('best', 'gap', 'p_actual', 'p_best', 'q')}]
        for n, ai in enumerate(ais[1:], 1):
            if progress:
                progress(n)
            for d, q in zip(out, ai.logits_at(P, pts)):
                d['by'].append(view(q, d['actual']))
    return out


def shapley(v, k):
    s = [0.0] * k
    for i in range(k):
        for b in range(1 << k):
            if not b >> i & 1:
                m = bin(b).count('1')
                s[i] += math.factorial(m) * math.factorial(k - 1 - m) / math.factorial(k) * (v[b] - v[b | 1 << i])
    return s


def pick(P, D, threat=True):
    """选出要拆解的手：他家立直、自己没立直、进攻牌和安全牌有取舍。threat：没有人立直时，有一家副露三组以上的也算（info 的 open 是哪几家）"""
    out = []
    for d in D:
        info = P['rounds'][d['round']]['info'].get(str(d['event'])) or {}
        if not info or not (info['riichi'] or (threat and info.get('open'))) or max(d['actual'], d['best']) > 37:
            continue  # 杠、和、流局没有可比的进张和危险度
        T = info['tiles']
        nm = lambda a: ACT[RED.get(a, a)]
        dang = lambda a: 99 if a == 37 else T[nm(a)]['danger']
        if d['actual'] != d['best'] and nm(d['actual']) != nm(d['best']):
            x, y = d['actual'], d['best']
            a, b = ([ACT[x]], [ACT[y]]) if dang(x) >= dang(y) else ([ACT[y]], [ACT[x]])
            why = '与AI不同'
        else:
            lo = min(t['xiangting'] for t in T.values())
            push = [t for t, v in T.items() if v['xiangting'] == lo and v['danger'] >= 3]
            safe = [t for t, v in T.items() if v['danger'] <= 2 and t not in push]
            if not push or not safe or any(T[t]['xiangting'] == lo for t in safe):
                continue
            red = lambda S: [t for t in S if t in d['q']] + [t + 'r' for t in S if t + 'r' in d['q']]
            a, b, why = red(push) + (['reach'] if 'reach' in d['q'] else []), red(safe), '攻防取舍'
        out.append({'round': d['round'], 'event': d['event'], 'a': a, 'b': b, 'why': why})
    return out


def strip(prep_file, pos, tmp):
    """每一手能剥离的要素 q['F']，和剥离它们的全部组合 q['all']（第 0 个是原局面，最后一个全部去掉）。和 AI 无关。
    剥离出来的局面不合法时 all 是 None。F 里有“巡目”时，q['turn'] 是 [现在第几巡, 当作第几巡]。
    去掉了“手里的宝牌”的局面另有 marks（几套可用的宝牌指示牌），去掉了“点数状况”的另有 scores（自己在同分的几家里排第一、第二……的几套点数），打分时轮着用（mortal_net.variant）。
    pos 的每一手可以带 flow: False，不拆“某家副露”和“巡目”；它们总是排在 F 的最后，所以不拆的结果就是拆开的前一段。
    threat、since6、since7: False 是用以前的拆法，east: True 是主 AI 知道这是东风战，见 lib/edits.js 的 factors"""
    f1, f2 = os.path.join(tmp, 'pos.json'), os.path.join(tmp, 'var.json')
    dump(f1, pos)
    node('strip', prep_file, f1, f2)
    return loadj(f2)


def variants(prep_file, pos, tmp):
    return [q for q in strip(prep_file, pos, tmp) if q['all'] and q['F']]


def table(v, sd, F):
    """一个 AI 在各种组合下的倾向差 v → 要素表。去掉某一项之后做不了原来的动作时，只是不拆那一项（写进 skipped），其余照算；
    原局面就做不了，或者一项也不剩，返回 None。拆出来的是哪几项以 shapley 的键为准，先后同 F"""
    v = np.asarray(v, float)
    ok, keep = np.isfinite(v), list(range(len(F)))
    subsets = lambda: [sum(1 << keep[t] for t in range(len(keep)) if s >> t & 1) for s in range(1 << len(keep))]
    while keep and (bad := [c for c in subsets() if not ok[c]]):
        alone = [t for t in keep if not ok[1 << t]]  # 单独去掉它就做不了的先排除；都不是，就排除牵涉最多的
        keep = [t for t in keep if t not in (alone or [max(keep, key=lambda t: sum(c >> t & 1 for c in bad))])]
    if not ok[0] or (F and not keep):
        return None
    left, w = [F[t] for t in keep], v[subsets()]
    return {
        'total': float(w[0]),
        'noise': float(sd),
        'base': float(w[-1]),
        'combos': [float(x) for x in w],
        'shapley': dict(zip(left, map(float, shapley(w, len(left))))),
        'single': {f: float(w[0] - w[1 << t]) for t, f in enumerate(left)},
        **({'skipped': [f for f in F if f not in left]} if len(left) < len(F) else {}),
    }


def given(combos, F):
    """把别家的立直当作前提：只用立直还在的那些组合，重新算其余要素的影响。
    有人立直才谈得上攻防，去掉它等于换了一道题，和别的要素放在一起比，它几乎总排第一，还会冲淡别的要素。
    combos 是 table() 留下的，所以不用重跑。各项加上 base 仍等于合计；without 是其余不变、去掉全部立直后的合计。没人立直时返回 None"""
    R = [i for i, f in enumerate(F) if f.endswith('立直')]
    rest = [i for i in range(len(F)) if i not in R]
    if not R:
        return None
    v = [combos[sum(1 << i for t, i in enumerate(rest) if b >> t & 1)] for b in range(1 << len(rest))]
    return {'base': v[-1], 'shapley': dict(zip((F[i] for i in rest), shapley(v, len(rest)))), 'without': combos[sum(1 << i for i in R)]}


def factor_table(q, Q):
    """一手、一个 AI 的要素表。Q 是 scores(q['all'], ai)"""
    m, sd = gaps(Q, [(q['a'], q['b'])] * len(q['all']))
    return table(m, sd[0], q['F'])


def matrix(Q, acts):
    """把一手的评分压成能存的样子，以后任意两个选择的要素表都从它来（pair_table）。acts：这一手能做的选择。
    mean：每种组合、每个选择的平均评分；first：原局面在各花色排列下的评分，用来算波动"""
    I = [ACT.index(a) for a in acts]
    cell = lambda M: [[round(float(x), 5) if np.isfinite(x) else None for x in row] for row in M]
    return {'acts': list(acts), 'mean': cell(Q[:, :, I].mean(0)), 'first': cell(Q[:, 0, I])}


def pair_table(m, a, b, F):
    """自选的两个选择 a、b（动作名）→ 要素表，和用 a、b 去跑 factor_table 一样"""
    i, j = m['acts'].index(a), m['acts'].index(b)
    col = lambda M: np.array([(np.nan if r[i] is None or r[j] is None else r[i] - r[j]) for r in M])
    return table(col(m['mean']), col(m['first']).std(), F)


def decompose(prep_file, pos, tmp, ais=None):
    """多个 AI 时每一手另有 by：各 AI 的要素表（比较的两边都由主 AI 的选择决定），某个 AI 做不了时是 None"""
    ais = ais or [default()]
    V = variants(prep_file, pos, tmp)
    js = [j for q in V for j in q['all']]
    pr = [(q['a'], q['b']) for q in V for _ in q['all']]
    if not js:
        return []
    res = [balance(js, pr, ai) for ai in ais]  # 所有手一起算，Mortal 批量更快
    i, out = 0, []
    for q in V:
        n = len(q['all'])
        T = [table(m[i : i + n], sd[i], q['F']) for m, sd in res]
        i += n
        del q['all']
        if T[0] is None:
            continue  # 主 AI 做不了，就不给要素表
        q.update(T[0], F=list(T[0]['shapley']), **({'skipped': [*q.get('skipped', []), *T[0]['skipped']]} if 'skipped' in T[0] else {}))
        if len(ais) > 1:
            q['by'] = T
        out.append(q)
    return out


def safer(prep_file, pos, tmp):
    """pos：[{round, event, tile, keep}]。每一手给出“tile 如果是对方（立直家；没有人立直时是副露三组以上的那家）的现物”的几种局面 all，和原来还不是现物的是哪几家 who。
    做不到（已经是现物、牌河没有能换的牌、改完不合法）时 all 是空的"""
    f1, f2 = os.path.join(tmp, 'safe-in.json'), os.path.join(tmp, 'safe-out.json')
    dump(f1, pos)
    node('safe', prep_file, f1, f2)
    return loadj(f2)


def whatif(prep_file, req, tmp, ai=None, context=None):
    """req: {round,event,a,b,cases:[{name,edits:[...]}]} → 每个改动后的倾向（给 LLM 调用的接口）。ai 默认是默认的 Mortal。
    “立直时切哪张”写宣言之前那个 event，另加 reach: True。
    context：局面 → 这一局之前各局的事件（gamectx.for_case），给会看历史的 AI 用"""
    f1, f2 = os.path.join(tmp, 'req.json'), os.path.join(tmp, 'wi.json')
    dump(f1, req)
    node('whatif', prep_file, f1, f2)
    R = loadj(f2)
    good = [c for c in R['cases'] if 'j' in c]
    if context is not None:
        for j in [R['base']] + [c['j'] for c in good]:
            j['prefix'] = context(j)
    # 只有 strip 剥离“手里的宝牌”时才把缺失的赤5回退为普通5；手动换手牌换走赤5时不能静默顶替
    red_fb = [False] + [any(e.get('op') == 'strip' and '手里的宝牌' in (e.get('names') or []) for e in c.get('edits') or []) for c in good]
    m, sd = balance([R['base']] + [c['j'] for c in good], [(req['a'], req['b'])] * (1 + len(good)), ai, red_fallback=red_fb)
    it = iter(zip(m[1:], sd[1:]))
    return {
        'base': float(m[0]),
        'cases': [
            (
                {'name': c['name'], 'error': c['error']}
                if 'error' in c
                else (
                    lambda z: (
                        {'name': c['name'], 'error': '改完以后，这一手已经做不了要比较的动作'}
                        if not np.isfinite(z[0])
                        # 点数拉平过的，几套点数之间的差别不是换花色的波动，用原局面的
                        else {'name': c['name'], 'total': float(z[0]), 'change': float(z[0] - m[0]), 'noise': float(sd[0] if 'scores' in c['j'] else z[1])}
                    )
                )(next(it))
            )
            for c in R['cases']
        ],
    }


def analyze(record, seat, tmp):
    f = os.path.join(tmp, 'prep.json')
    node('prep', record, seat, f)
    P = loadj(f)
    ais = [fallback(P)]
    D = decisions(P, ais)
    F = decompose(f, pick(P, D), tmp, ais)
    return f, P, D, F


def report(P, D, F):
    L = []
    same = sum(d['actual'] == d['best'] for d in D)
    L.append(f"决策 {len(D)}，与 AI 一致 {same/len(D):.1%}\n\n## 明显失误（AI 把握>50%、你那张<10%）")
    for d in sorted(D, key=lambda d: -(d['gap'] or 0)):
        if d['p_actual'] < 0.1 and d['p_best'] > 0.5 and d['actual'] != d['best']:
            T = (P['rounds'][d['round']]['info'].get(str(d['event'])) or {}).get('tiles', {})
            g = lambda a: (lambda t: f"（{t['xiangting']}向听 进张{t['accept']} 危险{t['danger']}）" if t else '')(
                T.get(ACT[RED.get(a, a)])
            )
            L.append(
                f"- {P['rounds'][d['round']]['name']} 事件{d['event']}：你 {ACT[d['actual']]}{g(d['actual'])} → AI {ACT[d['best']]}{g(d['best'])}，评分差 {d['gap']:.2f}"
            )
    L.append('\n## 攻防要素表（正=支持 a，负=支持 b）')
    for q in sorted(F, key=lambda q: (q['why'] != '与AI不同', abs(q['total']))):
        L.append(
            f"- {P['rounds'][q['round']]['name']} 事件{q['event']} [{q['why']}] a={'/'.join(q['a'])} b={'/'.join(q['b'])}：合计 {q['total']:+.2f} = 局面本身 {q['base']:+.2f} "
            + ' '.join(f'{k} {v:+.2f}' for k, v in q['shapley'].items())
            + f"（噪声 ±{q['noise']:.2f}）"
        )
    return '\n'.join(L)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('record')
    ap.add_argument('--seat', type=int, required=True)
    ap.add_argument('--out', default='report')
    A = ap.parse_args()
    t = time.time()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        with tempfile.TemporaryDirectory() as tmp:
            f, P, D, F = analyze(A.record, A.seat, tmp)
    except NodeError as e:
        sys.exit(str(e))
    R = report(P, D, F)
    with open(A.out + '.md', 'w', encoding='utf-8') as h:
        h.write(R)
    dump(A.out + '.json', {'decisions': D, 'factors': F})
    print(R)
    print(f'\n用时 {time.time()-t:.0f} 秒 → {A.out}.md / {A.out}.json')
