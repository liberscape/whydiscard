"""核对 prototype/riichilm/worker.py 拼出的模型输入和 RiichiLM 自己的复盘逐 token 相同。

在 RiichiLM 组件的 Python 里运行（要 torch、riichienv）：
  <组件>/venv/Scripts/python.exe prototype/tests/riichilm_check.py <RiichiLM 的 src> <四家手牌都已知的 mjai 牌谱> [tonpuu|hanchan]
做法：用 RiichiLM 的 replay_mjai_game 得到每个决策的模型输入（prefix_ids）和合法动作；
另把牌谱隐藏成一家视角，用 worker 的 Builder 在同一时刻拼输入、按 46 维合法性展开动作，两边比较。
不加载模型权重，不需要显卡。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'riichilm'))
sys.path.insert(0, sys.argv[1])
if sys.platform == 'win32':
    sys.path.append(os.path.join(HERE, '..', 'riichilm', 'compat'))
import worker  # noqa: E402
from mahjong.review.replay import parse_mjai_jsonl, replay_mjai_game  # noqa: E402
from mahjong.tokenizer import MahjongTokenizer  # noqa: E402

mode = sys.argv[3] if len(sys.argv) > 3 else 'hanchan'
events = parse_mjai_jsonl(sys.argv[2])
codec = MahjongTokenizer()


class FakePolicy:
    codec = codec


def hide(ev, viewer):
    """完整牌谱 → 某一家看得到的事件"""
    out = []
    for e in ev:
        e = dict(e)
        if e['type'] == 'start_kyoku':
            e['tehais'] = [h if s == viewer else ['?'] * 13 for s, h in enumerate(e['tehais'])]
        elif e['type'] == 'tsumo' and e['actor'] != viewer:
            e['pai'] = '?'
        out.append(e)
    return out


def slot_of(a):
    k, args = a.kind, a.args
    t = lambda x: x.name[5:]
    if k == 'A_DISCARD':
        return worker.INDEX[t(args[0])], None
    if k == 'A_RIICHI_DISCARD':
        return 37, worker.INDEX[t(args[0])]
    if k == 'A_CHI':
        n = int(worker.base(t(args[1]))[0])
        lo = sorted(int(worker.base(t(x))[0]) for x in args[2:])
        return (38 if n < lo[0] else 39 if n < lo[1] else 40), None
    return {'A_PON': 41, 'A_DAIMINKAN': 42, 'A_ANKAN': 42, 'A_KAKAN': 42, 'A_RON': 43, 'A_TSUMO_WIN': 43,
            'A_ABORT_KYUUSHU': 44, 'A_PASS': 45}[k], None


def main():
    b = worker.Builder.__new__(worker.Builder)
    from mahjong.arena.bridge import profile_for
    from mahjong.envs.rule_profile import offline_options_from_profile
    b.policy = FakePolicy()
    b.options = offline_options_from_profile(profile_for(mode), dict(revision='mjai/recorded-deltas-1', settlement_deltas='per_event'))
    total = ok = act_ok = 0
    bad = []
    for viewer in range(4):
        game = replay_mjai_game(events, mode=mode, seats=(viewer,))
        want = {d.view.prefix_ids: d for d in game.decisions}
        seen = set()
        view = hide(events, viewer)
        starts = [i for i, e in enumerate(view) if e['type'] == 'start_kyoku']
        for ri, s in enumerate(starts):
            end = starts[ri + 1] if ri + 1 < len(starts) else len(view)
            prev = [view[starts[k]:(starts[k + 1])] for k in range(max(0, ri - 3), ri)]
            for i in range(s + 1, end):
                e = view[i]
                t, actor = e['type'], e.get('actor')
                if not ((actor == viewer and t in ('tsumo', 'chi', 'pon')) or (actor != viewer and t in ('dahai', 'kakan', 'ankan'))):
                    continue
                try:
                    seq, r = b.context(prev, view[s:i + 1], viewer)
                except Exception as err:
                    bad.append((viewer, i, 'build', repr(err)))
                    continue
                ids = tuple(codec.encode_policy_prefix(seq)) if False else None
                from mahjong.tokenizer.policy_context import PolicyContextCodec
                ids = tuple(PolicyContextCodec().encode_policy_prefix(seq))
                d = want.get(ids)
                if d is None:
                    continue
                seen.add(ids)
                mask = [False] * 46
                riichi = [False] * 46
                for m in d.view.legal_moves:
                    k, rk = slot_of(m.action)
                    mask[k] = True
                    if rk is not None:
                        riichi[rk] = True
                acts = b.actions(r, mask, riichi if any(riichi) else None, viewer)
                mine = {codec._encode_action_suffix_tuple(a) for a, _, _ in acts}
                theirs = {codec._encode_action_suffix_tuple(m.action) for m in d.view.legal_moves}
                act_ok += mine == theirs
                if mine != theirs:
                    bad.append((viewer, i, 'actions', sorted(codec.decode_action_suffix(x).kind for x in mine ^ theirs)))
        total += len(want)
        ok += len(seen)
        miss = [d for p, d in want.items() if p not in seen]
        for d in miss[:3]:
            bad.append((viewer, d.round_label, d.step_in_round, 'no matching prefix', d.actual_mjai_type))
    print(f'决策 {total}，模型输入完全相同 {ok}，其中合法动作也相同 {act_ok}')
    for x in bad[:15]:
        print('  ', x)
    sys.exit(0 if ok == total and act_ok == ok else 1)


if __name__ == '__main__':
    main()
