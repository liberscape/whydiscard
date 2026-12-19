"""为何切调用 RiichiLM（DRAFT12138，代码 Apache-2.0，权重 CC-BY-NC-4.0）的工作进程。

在 RiichiLM 组件自己的 Python 3.14 环境里运行（~/.nazekiru/components/riichilm），和主程序用 JSON 行通信。

RiichiLM 自带的复盘（mahjong.review.replay）要四家手牌都已知的完整牌谱，并且要知道每一步之后实际做了什么；
为何切的局面只有一家视角，要素表里还有改过条件、停在决策那一刻的局面，所以不能直接用它。
这里改为直接按 RiichiLM 的规则拼出模型输入：
- 可见历史：照 mahjong/data/mahjong/cleaning/replay.py 的 RoundBuilder 给事件编号（应答窗口的开关事件不进历史但占编号，
  立直成立和翻宝牌在应答窗口关闭后才出现），再按 projection.project_event 投影到这一家；
- 自己的手牌和副露：字段和 offline_mjai 的快照相同；
- 前 3 局：同样拼出可见历史，complete=True；
- 合法动作：由主程序按 libriichi 给出 46 维的合法性，这里按手牌展开成 RiichiLM 的动作（摸切/手切、带不带赤的吃碰都分开）。
然后用 RiichiLM 的 evaluate_legal_distribution 精确算出每个合法动作的概率，再合并成 46 维：
打某张 = 这张的摸切 + 手切；立直 = 各种立直打法之和；吃（低/中/高）= 各种带不带赤的吃法之和……
“立直后打哪张”在 RiichiLM 里不是单独的决定：用摸牌那一刻各种“立直打某张”的概率，归一化后作为答案。
拼法是否和 RiichiLM 自己的复盘逐个 token 相同，用 tests/riichilm_check.py 在完整牌谱上核对。

协议（每行一个 JSON）：
  启动：worker.py --src <RiichiLM 的 src 目录> --weights <权重> [--device auto|cuda|cpu] [--precision bf16-mixed]
        → {"ready": true, "device": ..., "precision": ..., "gpu": 显卡名或 null}
  请求：{"items": [{"seat": s, "prev": [前几局的事件（每局从 start_kyoku 起），最多 3 局，旧的在前],
                    "events": [这一局从 start_kyoku 起到决策那一刻], "mask": [46 个 0/1],
                    "riichi": [46 个 0/1] 或 null（能立直时，立直后能打哪些牌），
                    "before": [46 个 0/1] 或 null（events 以自己的 reach 结尾时，立直前那一刻的合法动作）}]}
  回答：{"rows": [[46 个 log 概率，不能做是 null] 或 null（这里轮不到这一家选）], "errors": [...]}
"""
import argparse
import itertools
import json
import math
import os
import sys
import traceback


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--weights', required=True)
    ap.add_argument('--device', default='auto')          # auto：有能用的 NVIDIA 显卡就用显卡
    ap.add_argument('--precision', default=None)
    A = ap.parse_args()
    sys.path.insert(0, A.src)
    if sys.platform == 'win32':          # RiichiLM 只在 Linux 上测过：补上推理用不到、但导入时需要的 Unix 模块
        sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'compat'))
    global torch
    import torch
    want = A.device if A.device != 'auto' else ('cuda' if torch.cuda.is_available() else 'cpu')
    device = 'cuda:0' if want == 'cuda' else 'cpu'
    from mahjong.inference.policy import PolicyInference
    policy = PolicyInference.from_weights(A.weights, device=device, precision=A.precision)
    builder = Builder(policy)
    print(json.dumps({'ready': True, 'device': device, 'precision': A.precision,
                      'gpu': torch.cuda.get_device_name(0) if device != 'cpu' else None}), flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            rows, errors = [], []
            for it in req.get('items', []):
                try:
                    rows.append(builder.evaluate(it))
                except Exception as e:                 # 一手出错不影响其他手
                    rows.append(None)
                    errors.append(f'{type(e).__name__}: {e}')
            out = {'rows': rows, 'errors': errors[:5]}
        except Exception as e:
            out = {'error': f'{type(e).__name__}: {e}', 'trace': traceback.format_exc()[-1500:]}
        print(json.dumps(out), flush=True)


ACT = ['1m', '2m', '3m', '4m', '5m', '6m', '7m', '8m', '9m', '1p', '2p', '3p', '4p', '5p', '6p', '7p', '8p', '9p',
       '1s', '2s', '3s', '4s', '5s', '6s', '7s', '8s', '9s', 'E', 'S', 'W', 'N', 'P', 'F', 'C', '5mr', '5pr', '5sr']
INDEX = {t: i for i, t in enumerate(ACT)}


def base(t):
    return t[:2] if t.endswith('r') else t


class Round:
    """按 RiichiLM 的 RoundBuilder 规则给一局编事件（只用一家能看到的信息）"""

    def __init__(self, start, viewer):
        from mahjong.tokenizer import Atom, Event
        self.Atom, self.Event = Atom, Event
        self.viewer = viewer
        self.start = start
        self.events = []
        self.window = None          # 开着的应答窗口：dict(kind='discard'|'kan')
        self.deferred = []          # 窗口开着时到来的 reach_accepted / dora
        self.kan = None             # 等待应答的杠：dict(actor, meld_id, kind)
        self.next_meld = 0
        self.declared = set()
        self.accepted = set()
        self.rinshan = False
        self.last_discard_id = None
        self.hand = list(start['tehais'][viewer])
        self.melds = []             # 自己的副露，字段同 offline_mjai 的快照
        self.drawn = None           # 自己刚摸的牌（吃碰后、打牌后为 None）
        self.after_call = False
        self.last = None            # 最后一个 mjai 事件
        self.emit('EV_ROUND_START', (None,))
        self.emit('EV_DORA_REVEAL', (self.tile(start['dora_marker']),))

    def tile(self, t):
        return self.Atom('TILE_HIDDEN' if t == '?' else 'TILE_' + t)

    def seat(self, s):
        return self.Atom('ABS_P' + str(s))

    def emit(self, kind, payload):
        eid = len(self.events)
        self.events.append(self.Event(kind, eid, tuple(payload)))
        return eid

    def close(self, e):
        """下一个事件到来：关掉开着的应答窗口（不进历史但占编号），再补上推迟的事件"""
        if self.window is not None:
            self.emit('EV_RESPONSE_CLOSE', (None, None, None))
            self.window = None
            if self.kan is not None and e['type'] != 'hora':
                k = self.kan
                eid = self.emit('EV_KAN_COMMIT', (self.seat(k['actor']), k['meld_id']))
                if k['actor'] == self.viewer:
                    self._commit_own_kan(k, eid)
                self.rinshan = True
            self.kan = None
        deferred, self.deferred = self.deferred, []
        for d in deferred:
            self.apply(d, defer=False)

    def apply(self, e, defer=True):
        t, actor = e['type'], e.get('actor')
        if t in ('hora', 'ryukyoku', 'end_kyoku', 'end_game', 'start_game', 'none'):
            return                                  # 结果事件之后不再有历史事件
        if defer and t in ('reach_accepted', 'dora') and self.window is not None and self.kan is None:
            self.deferred.append(e)
            return
        self.close(e)
        me = actor == self.viewer
        if t == 'tsumo':
            kind = 'DRAW_RINSHAN' if self.rinshan else 'DRAW_LIVE'
            self.rinshan = False
            self.emit('EV_DRAW', (self.seat(actor), self.tile(e['pai']), self.Atom(kind)))
            if me:
                self.hand.append(e['pai'])
                self.drawn, self.after_call = e['pai'], False
        elif t == 'dahai':
            riichi_tile = actor in self.declared and actor not in self.accepted
            eid = self.emit('EV_DISCARD', (self.seat(actor), self.tile(e['pai']),
                                           self.Atom('TSUMOGIRI' if e.get('tsumogiri') else 'TEDASHI'), riichi_tile))
            self.last_discard_id = eid
            self.emit('EV_RESPONSE_OPEN', (None,))
            self.window = 'discard'
            if me:
                self.hand.remove(e['pai'])
                self.drawn, self.after_call = None, False
        elif t in ('chi', 'pon', 'daiminkan'):
            meld_id = self.next_meld
            self.next_meld += 1
            eid = self.emit('EV_' + t.upper(), (self.seat(actor), self.seat(e['target']), self.tile(e['pai']),
                                                [self.tile(x) for x in e['consumed']], meld_id, self.last_discard_id))
            if me:
                for x in e['consumed']:
                    self.hand.remove(x)
                tiles = [e['pai']] + list(e['consumed'])
                bt = sorted(base(x) for x in tiles)[0] if t == 'chi' else base(e['pai'])
                self.melds.append(dict(name='MELD_' + t.upper(), actor=actor, meld_id=meld_id, base_tile=bt,
                                       **{'from': e['target']}, called_tile=e['pai'], trigger_id=self.last_discard_id,
                                       created_event=eid, updated_event=None, tiles=tiles))
                self.drawn, self.after_call = None, t != 'daiminkan'
            if t == 'daiminkan':
                self.emit('EV_KAN_COMMIT', (self.seat(actor), meld_id))
                self.rinshan = True
        elif t in ('ankan', 'kakan'):
            attempt = len(self.events)
            window_id = 4 * attempt + 3
            if t == 'ankan':
                meld_id = self.next_meld
                self.next_meld += 1
                self.emit('EV_ANKAN_ATTEMPT', (self.seat(actor), self.tile(base(e['consumed'][0])),
                                               [self.tile(x) for x in e['consumed']], meld_id, window_id))
            else:
                pon = [m for m in self.melds if m['name'] == 'MELD_PON' and m['base_tile'] == base(e['pai'])] if me else []
                meld_id = pon[0]['meld_id'] if pon else self._other_pon(actor, e['pai'])
                self.emit('EV_KAKAN_ATTEMPT', (self.seat(actor), self.tile(e['pai']), meld_id, window_id))
            self.emit('EV_RESPONSE_OPEN', (None,))
            self.window = 'kan'
            self.kan = dict(actor=actor, meld_id=meld_id, kind=t, event=e)
            if me:
                for x in (e['consumed'] if t == 'ankan' else [e['pai']]):
                    self.hand.remove(x)
                self.drawn = None
        elif t == 'reach':
            self.declared.add(actor)
            self.emit('EV_RIICHI_DECLARE', (self.seat(actor),))
        elif t == 'reach_accepted':
            self.accepted.add(actor)
            self.emit('EV_RIICHI_ACCEPT', (self.seat(actor),))
        elif t == 'dora':
            self.emit('EV_DORA_REVEAL', (self.tile(e['dora_marker']),))
        else:
            raise ValueError(f'unknown event {t}')
        self.last = e

    def _other_pon(self, actor, pai):
        """别家加杠：找它碰那一次的副露编号"""
        for ev in reversed(self.events):
            if ev.kind == 'EV_PON' and ev.payload[0] == self.seat(actor) and base(ev.payload[2].name[5:]) == base(pai):
                return ev.payload[4]
        raise ValueError('kakan without pon')

    def _commit_own_kan(self, k, eid):
        e = k['event']
        if k['kind'] == 'ankan':
            self.melds.append(dict(name='MELD_ANKAN', actor=self.viewer, meld_id=k['meld_id'], base_tile=base(e['consumed'][0]),
                                   **{'from': None}, called_tile=None, trigger_id=None, created_event=eid, updated_event=None,
                                   tiles=list(e['consumed'])))
        else:
            for m in self.melds:
                if m['meld_id'] == k['meld_id']:
                    m.update(name='MELD_KAKAN', updated_event=eid, tiles=m['tiles'] + [e['pai']])

    def history(self, ankan_public):
        from mahjong.envs.policy_bridge import HISTORY_KINDS
        from mahjong.envs.projection import project_event
        return [project_event(e, self.viewer, ankan_public=ankan_public) for e in self.events if e.kind in HISTORY_KINDS]


class Builder:
    def __init__(self, policy):
        from mahjong.arena.bridge import profile_for
        from mahjong.envs.rule_profile import offline_options_from_profile
        from mahjong.inference.policy import digest
        from mahjong.inference.prefix_cache import PrefixCache
        self.policy = policy
        self.profile = profile_for('hanchan')
        self.options = offline_options_from_profile(self.profile, dict(revision='mjai/recorded-deltas-1', settlement_deltas='per_event'))
        self.digest = digest(self.profile)
        self.cache = PrefixCache()
        self.n = 0

    def context(self, prev, events, viewer):
        from mahjong.envs.projection import project_current_hand, project_header
        from mahjong.tokenizer.policy_context import PREVIOUS_ROUNDS, PolicyContextInput, RoundContext
        mode, pub = self.options.mode, self.options.ankan_public
        rounds = []
        for ev in prev[-PREVIOUS_ROUNDS:]:
            r = Round(ev[0], viewer)
            for e in ev[1:]:
                r.apply(e)
            rounds.append(RoundContext(project_header(ev[0], viewer, mode), r.history(pub), True))
        r = Round(events[0], viewer)
        for e in events[1:]:
            r.apply(e)
        hand = project_current_hand(r.hand, [dict(m) for m in r.melds], viewer)
        seq = PolicyContextInput(header=project_header(events[0], viewer, mode), visible_history=r.history(pub),
                                 hand_state=hand, previous_rounds=tuple(rounds))
        return seq, r

    def actions(self, r, mask, riichi, viewer):
        """46 维的合法性 → RiichiLM 的动作；返回 [(动作, 46 维的哪一格, 立直打法时打的是哪张（ACT 的编号），否则 None)]"""
        from mahjong.envs.projection import seat as rel
        from mahjong.tokenizer import Action, Atom
        tile = lambda t: Atom('TILE_' + t)
        key = self.policy.codec.tile_key
        out = []
        last = r.last
        mine = last['actor'] == viewer
        if mine and last['type'] in ('tsumo', 'chi', 'pon'):
            hand, drawn = r.hand, (r.drawn if not r.after_call else None)
            locked = viewer in r.accepted

            def discards(kind, allowed, slot):
                for k in range(37):
                    if not allowed[k] or ACT[k] not in hand:
                        continue
                    t = ACT[k]
                    rk = k if kind == 'A_RIICHI_DISCARD' else None
                    if t == drawn:
                        out.append((Action(kind, (tile(t), Atom('TSUMOGIRI'))), slot(k), rk))
                    if not locked and hand.count(t) - (t == drawn) >= 1:
                        out.append((Action(kind, (tile(t), Atom('TEDASHI'))), slot(k), rk))
            discards('A_DISCARD', mask, lambda k: k)
            if last['type'] != 'tsumo':
                return out
            if mask[37] and riichi:
                discards('A_RIICHI_DISCARD', riichi, lambda k: 37)
            if mask[42]:
                for b in sorted({base(t) for t in hand}):
                    same = [t for t in hand if base(t) == b]
                    if len(same) == 4:
                        out.append((Action('A_ANKAN', tuple(sorted((tile(t) for t in same), key=key))), 42, None))
                for m in r.melds:
                    if m['name'] == 'MELD_PON':
                        for t in sorted({t for t in hand if base(t) == m['base_tile']}):
                            out.append((Action('A_KAKAN', (m['meld_id'], tile(t))), 42, None))
            if mask[43]:
                out.append((Action('A_TSUMO_WIN'), 43, None))
            if mask[44]:
                out.append((Action('A_ABORT_KYUUSHU'), 44, None))
            return out
        if not mine and last['type'] in ('dahai', 'kakan', 'ankan'):          # 暗杠后只有国士能抢杠
            src, x = last['actor'], last.get('pai') or base(last['consumed'][0])
            s = rel(src, viewer)
            hand = r.hand
            if last['type'] == 'dahai':
                def variants(need):
                    pools = [sorted({t for t in hand if base(t) == b}) for b in need]
                    seen = set()
                    for combo in itertools.product(*pools):
                        if any(combo.count(t) > hand.count(t) for t in combo):
                            continue
                        c = tuple(sorted((tile(t) for t in combo), key=key))
                        if c not in seen:
                            seen.add(c)
                            yield c
                bx = base(x)
                if len(bx) == 2 and bx[1] in 'mps':
                    n, suit = int(bx[0]), bx[1]
                    for slot, d in ((38, (1, 2)), (39, (-1, 1)), (40, (-2, -1))):
                        if mask[slot] and all(1 <= n + k <= 9 for k in d):
                            for c in variants([f'{n + k}{suit}' for k in d]):
                                out.append((Action('A_CHI', (s, tile(x), *c)), slot, None))
                if mask[41]:
                    for c in set(itertools.combinations(sorted((t for t in hand if base(t) == bx), key=lambda t: key(tile(t))), 2)):
                        out.append((Action('A_PON', (s, tile(x), *sorted((tile(t) for t in c), key=key))), 41, None))
                if mask[42]:
                    same = [t for t in hand if base(t) == bx]
                    if len(same) == 3:
                        out.append((Action('A_DAIMINKAN', (s, tile(x), *sorted((tile(t) for t in same), key=key))), 42, None))
            if mask[43]:
                out.append((Action('A_RON', (s, tile(x))), 43, None))
            if mask[45]:
                out.append((Action('A_PASS'), 45, None))
            return out
        return []

    def evaluate(self, it):
        from mahjong.inference.distribution import evaluate_legal_distribution
        from mahjong.inference.policy import DecisionKey, DecisionView, LegalMove, WindowKey
        viewer, events = it['seat'], list(it['events'])
        mask, riichi = [bool(v) for v in it['mask']], it.get('riichi')
        reach_point = events[-1]['type'] == 'reach' and events[-1].get('actor') == viewer
        if reach_point:                                  # 立直后打哪张：回到摸牌那一刻，看各种“立直打某张”
            events = events[:-1]
            riichi = mask
        riichi = [bool(v) for v in riichi] if riichi else None
        seq, r = self.context(it.get('prev') or [], events, viewer)
        if reach_point:                                  # 模型要在摸牌那一刻的完整合法集合上算概率
            acts = self.actions(r, [bool(v) for v in it['before']], riichi, viewer)
        else:
            acts = self.actions(r, mask, riichi, viewer)
        if not acts:
            return None
        self.n += 1
        moves = tuple(LegalMove(a, str(i)) for i, (a, _, _) in enumerate(acts))
        view = DecisionView(DecisionKey(WindowKey('nazekiru', 'review', 0, self.n, self.n), viewer), seq, moves, self.digest, True)
        req = self.policy.prepare(view)
        dist = evaluate_legal_distribution(self.policy, req, prefix_cache=self.cache)
        prob = dict(zip(req.legal_suffixes, [float(p) for p in dist.probs.tolist()]))
        enc = self.policy.codec._encode_action_suffix_tuple
        p46 = [0.0] * 46
        for a, slot, rk in acts:
            if reach_point:
                if rk is not None:
                    p46[rk] += prob.get(enc(a), 0.0)
            else:
                p46[slot] += prob.get(enc(a), 0.0)
        total = sum(p46)
        if total <= 0:
            return None
        return [math.log(p / total) if p > 0 else None for p in p46]


if __name__ == '__main__':
    main()
