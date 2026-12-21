"""前几局的情况：给会看整场历史的 AI（Janri 的各家风格统计、RiichiLM 的前 3 局）用。

prep 的每一局只有那一局的 mjai 事件（以 start_game、start_kyoku 开头，没有和了/流局事件），
Mortal、Miai、Akochan 只看当前这一局，这样就够了。会看历史的 AI 需要“这一局之前”的事件：
这里把前面各局的事件接起来，并按 prep 里记下的局结果补上 hora / ryukyoku / end_kyoku。
补的结果事件只含座位和点数（谁和、谁放铳），不含手牌和役，因为 AI 也看不到这些。
"""


def result_events(res):
    """一局结果（prep 的 round['result']）→ mjai 结果事件 + end_kyoku"""
    out = []
    res = res or {}
    if res.get('type') == '和' and res.get('win'):
        delta = res.get('delta') or [0, 0, 0, 0]
        winners = {w['seat'] for w in res['win']}
        losers = [s for s in range(4) if s not in winners]
        target = min(losers, key=lambda s: delta[s]) if losers else None
        for k, w in enumerate(res['win']):
            e = {'type': 'hora', 'actor': w['seat'], 'target': w['seat'] if w.get('tsumo') else target}
            if k == len(res['win']) - 1:
                e['deltas'] = list(delta)
                if res.get('fin'):
                    e['scores'] = list(res['fin'])
            out.append(e)
    else:
        e = {'type': 'ryukyoku'}
        if res.get('delta'):
            e['deltas'] = list(res['delta'])
        out.append(e)
    out.append({'type': 'end_kyoku'})
    return out


def prefix(P, r):
    """第 r 局之前各局的事件（不含开头的 start_game）"""
    ev = []
    for k in range(r):
        rd = P['rounds'][k]
        ev += rd['ev'][1:] + result_events(rd.get('result'))
    return ev


def whole(j):
    """一个局面（{id, ev, prefix?}）→ 从 start_game 起的整场事件"""
    return [j['ev'][0]] + list(j.get('prefix') or []) + list(j['ev'][1:])


WINDS = 'ESWN'


def rotate(events, k):
    """事件里的座位整体平移 k（原来第 s 家的人坐到第 (s+k)%4 家），和 prototype/lib/edits.js 的 shiftSeats 一样。
    局名（场风、第几局、亲家位置）不动"""
    if not k:
        return list(events)
    out = []
    for e in events:
        e = dict(e)
        for f in ('actor', 'target'):
            if isinstance(e.get(f), int):
                e[f] = (e[f] + k) % 4
        for f in ('tehais', 'scores', 'deltas'):
            if isinstance(e.get(f), list) and len(e[f]) == 4:
                e[f] = [e[f][(s - k) % 4] for s in range(4)]
        out.append(e)
    return out


def _label(e):
    return (WINDS.index(e.get('bakaze', 'E')) if e.get('bakaze', 'E') in WINDS else 0, e.get('kyoku', 1), e.get('honba', 0))


def for_case(P, r, j):
    """改过条件的局面 j 要配的“前几局”。和原局面的差别有两种要跟着改：
    - 换了座位（剥离“自己是亲家”“接近终局”时整体挪座位）：前几局的座位也一起挪，各人还是各人的历史；
    - 换了局数（剥离“接近终局”时挪到更早的局）：只留在新局数之前的那些局，免得历史比当前还靠后"""
    if P.get('players') == 3:
        return []  # 三人麻将的 AI 都不看前几局
    pre = rotate(prefix(P, r), (j['id'] - P['rounds'][r]['id']) % 4)
    start = next((e for e in j['ev'] if e.get('type') == 'start_kyoku'), None)
    if start is None:
        return pre
    now, out, cur = _label(start), [], []
    for e in pre:
        if e.get('type') == 'start_kyoku':
            cur = [e]
            keep = _label(e) < now
        else:
            cur.append(e)
        if e.get('type') == 'end_kyoku' and keep:
            out += cur
    return out
