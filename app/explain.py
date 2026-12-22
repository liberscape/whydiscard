"""检验理由、回答“如果……”、讲解一手。

流程（每一步都进过程记录）：
1. LLM 只看局面，不看任何重跑数值，提出检验并写下预测；
2. 程序检查改动是否合法并重跑，改动不合法就把原因还给 LLM 改一次；
3. LLM 看到全部数值后写结论；
4. check.py 检查结论，不合格就退回重写；仍不合格，或 LLM 出错，就由程序直接按数值生成文字。
"""
import json
import re
import threading
import time
import traceback
import uuid

from . import check, i18n, llm, models, prompts
from .i18n import LANGS, T, join, lookup, render, why
from .service import CLEAR, UserError, premise, with_threshold

REWRITES = 2                               # 结论最多退回重写几次
TILE_NAMES = {**{f'{n}{s}': T('{n}' + c, n=str(n)) for s, c in zip('mps', '万饼索') for n in range(1, 10)},
              **{f'5{s}r': T('赤{n}' + c, n='5') for s, c in zip('mps', '万饼索')},
              **{k: T(v) for k, v in zip('ESWNPFC', ('东#风', '南#风', '西#风', '北#风', '白#牌', '发#牌', '中#牌'))}}
ACTIONS = {k: T(v) for k, v in {'reach': '立直', 'chi_low': '吃', 'chi_mid': '吃', 'chi_high': '吃', 'pon': '碰', 'kan': '杠', 'hora': '和', 'ryukyoku': '九种九牌', 'pass': '不鸣', 'kita': '拔北'}.items()}
_key = lambda x: re.sub(r'\s', '', str(x)).lower()
# LLM 用三种语言中任一种写的牌名、座位、要素名，都能读回内部写法
_TILES = {_key(v.to(c)): k for k, v in TILE_NAMES.items() for c in LANGS} | {'東': 'E', '發': 'F', '赤五万': '5mr', '赤五饼': '5pr', '赤五索': '5sr'}
_TERMS = {_key(lookup(x, c)): x for c in LANGS for x in ('自家', '下家', '对面', '上家', '下家立直', '对面立直', '上家立直', '下家副露', '对面副露', '上家副露', '巡目', '点数状况', '接近终局', '自己是亲家', '立直家是亲家', '副露家是亲家', '手里的宝牌', '自己拔的北', '立直家拔的北')}


def tile_name(t):
    return TILE_NAMES.get(t) or ACTIONS.get(t, t)


def say(t, d=None):
    """d：哪一手（detail 的结果）。同一张牌有几种吃法时，写出用手里哪两张，不然几种都只叫“吃”"""
    use, asked = {'chi_low': (1, 2), 'chi_mid': (-1, 1), 'chi_high': (-2, -1)}.get(t), d and d['table']['asked']
    if use and asked and sum(c['act'].startswith('chi') for c in d['candidates']) > 1:
        return T('用{tiles}吃', tiles=join((tile_name(f"{int(asked['t'][0]) + n}{asked['t'][1]}") for n in use), ''))
    return T('打 {tile}', tile=tile_name(t)) if t in TILE_NAMES else tile_name(t)


def _tile_in(x):
    return x if x in TILE_NAMES else _TILES.get(_key(x).replace('条', '索'), _TILES.get(_key(x), x))


def _edit_in(e):
    """把 LLM 写的牌名、座位、要素名换成引擎用的写法，只保留认识的字段"""
    if not isinstance(e, dict):
        raise UserError(T('每个改动都要写成对象'))
    out = {k: e[k] for k in ('op', 'who', 'index', 'values', 'names', 'count', 'turns') if k in e}
    if isinstance(out.get('names'), str):
        out['names'] = [out['names']]
    if isinstance(out.get('names'), list):
        out['names'] = [_TERMS.get(_key(x), str(x)) for x in out['names']]
    if 'who' in out:
        out['who'] = _TERMS.get(_key(out['who']), str(out['who']))
    for k in ('index', 'count', 'turns'):
        if str(out.get(k, '')).isdecimal():
            out[k] = int(out[k])
    out.update({k: _tile_in(str(e[k])) for k in ('from', 'to', 'indicator') if k in e})
    return out


def describe(e, players=4):
    op, t = e.get('op'), lambda k: tile_name(str(e.get(k, '')))
    if op == 'strip':
        return T('去掉{names}', names=join(T(str(x)) for x in e.get('names') or []))
    if op == 'scores':
        return T('开局点数改成 {values}', values=' / '.join(map(str, e.get('values') or [])))
    if op == 'hand':
        return T('手里的 {a} 换成 {b}', a=t('from'), b=t('to'))
    if op == 'river':
        n = e.get('index')
        return T('{who}牌河第 {n} 张换成 {tile}', who=T(str(e.get('who'))), n=n + 1 if isinstance(n, int) else n, tile=t('to'))
    if op == 'dora':
        return T('宝牌指示牌换成 {tile}', tile=t('indicator'))
    if op == 'kita':
        return T('{who}拔北改成 {n} 次', who=T(str(e.get('who'))), n=e.get('count'))
    if op == 'closed':
        return T('去掉{who}的副露', who=T(str(e.get('who'))))
    if op == 'earlier':
        return T('当作早 {n} 巡', n=e.get('turns'))
    return {'unriichi': T('去掉{who}立直', who=T(str(e.get('who')))), 'flat_scores': T('三家点数拉平') if players == 3 else T('四家点数拉平'), 'round_start': T('挪到本场风第 1 局')}.get(op, str(op))


def sides(d):
    """要比较的两边。有要素表就和它保持一致，正负号才不会和图对不上"""
    if d['factors']:
        return d['factors']['a'], d['factors']['b']
    if d['actual'] != d['best']:
        return [d['actual']], [d['best']]
    base = lambda t: t.rstrip('r') if t in TILE_NAMES else t
    other = next((c['act'] for c in d['candidates'] if base(c['act']) != base(d['actual'])), None)
    if other is None:
        raise UserError(T('这一手没有别的选择可以比较。'))
    return [d['actual']], [other]


def build_facts(d, indexed, a=None, b=None):
    """交给 LLM 的全部内容（内部写法，发送前再换成对应语言）。不含昵称；indexed 时给牌河编号，供设计改动用"""
    t, f = d['table'], d['factors']
    if a is None or b is None:
        a, b = sides(d)
    rank = lambda s: 1 + sum(x['score'] > s['score'] for x in t['seats'])

    def river(s):
        out = []
        for i, x in enumerate(s['river']):
            note = [T(n) for n, on in (('摸切', x['tsumogiri']), ('立直宣言', x['riichi']), ('被鸣走', x['called'])) if on]
            one = T('{tile}({note})', tile=tile_name(x['t']), note=join(note, '，')) if note else tile_name(x['t'])
            out.append(T('{i}={x}', i=i, x=one) if indexed else one)
        return out

    def side(x):
        who, side_ = [T(n) for n, on in (('玩家打的', d['actual'] in x), ('AI 首选', d['best'] in x)) if on], join(say(k, d) for k in x)
        return T('{side}（{who}）', side=side_, who=join(who, '，也是')) if who else side_
    def deciding(x):
        who, tile = T(x['who']), tile_name(x['t'])
        if x.get('by') == 'kita':
            return T('{who}拔北，要不要和', who=who)
        return T('{who}加杠 {tile}，要不要和', who=who, tile=tile) if x.get('by') else T('{who}刚打出 {tile}，要不要鸣或和', who=who, tile=tile)
    sanma = d['players'] == 3
    shown = [c for i, c in enumerate(d['candidates']) if i < 6 or c['act'] == d['actual']]
    facts = {
        '局面': {'局': T(d['name']), '第几巡': d['turn'], '余牌': t['left'], '本场': t['honba'], '供托': t['kyotaku'], '宝牌': [tile_name(x) for x in t['dora']],
                 '宝牌指示牌': [tile_name(x) for x in t['indicators']]},
        '手牌': [tile_name(x) for x in t['hand']], **({'刚摸到': tile_name(t['drawn'])} if t['drawn'] else {}),
        **({'正在决定': T('刚宣布立直，要选切哪张')} if d['after_reach'] else {'正在决定': deciding(t['asked'])} if t['asked'] and not t['drawn'] else {}),
        '三家' if sanma else '四家': [{'谁': T(s['rel']), '自风': T(s['wind'] + '#风'), '亲家': s['dealer'], '点数': s['score'], '顺位': rank(s), '已立直': s['riichi'],
                 '副露': [join((tile_name(x['t']) for x in m), ' ') for m in s['melds']], **({'拔北次数': s['kita']} if sanma else {}), '牌河': river(s)} for s in t['seats']],
        '比较': {'A': side(a), 'B': side(b)},
        'AI 的倾向': [{'选择': say(c['act'], d), '倾向': f'{c["p"]:.0%}', **({'向听': c['calc']['xiangting'], '进张': c['calc']['accept'],
                     **({'危险度': c['calc']['danger']} if d['riichi'] or d['threat'] else {})} if c['calc'] else {})} for c in shown],
    }
    if d['riichi']:
        facts['危险度说明'] = T('只看现物、筋和字牌枚数：现物是 0，越大越危险，最大是 9')
    elif d['threat']:
        facts['危险度说明'] = T('没有人立直，按副露三组以上的{who}算。只看现物、筋和字牌枚数：现物是 0，越大越危险，最大是 9', who=join(T(x) for x in d['threat']))
    if d.get('east'):
        facts['局面']['对局'] = T('东风战，打完东场就结束；但这些数值来自把它当成半庄的 AI')
    elif d.get('short'):
        facts['局面']['对局'] = T('东风战，打完东场就结束')
    if f and not f['attack_defense']:
        facts['注意'] = T('两边危险度差不多，不要说成进攻对防守，只说打哪张')
    if indexed:
        facts['可以剥离的标准要素'] = [T(x) for x in t['strippable']]
        facts['开局点数'] = dict(zip((s['rel'] for s in t['seats']), t['startScores']))
        facts['开局点数合计'] = sum(t['startScores'])
    elif f:
        thr = float(f.get('clear') or CLEAR)
        riichi = f.get('riichi') or []
        facts['要素表'] = {**({'说明': T('别家立直是前提，一直保留。各项影响加上“含立直的局面”等于合计'),
                             '前提': [{'要素': T(x['name']), '只去掉它后的合计': round(f['total'] - x['single'], 2), '是否明显': abs(x['single']) >= thr} for x in riichi],
                             **({'立直全部去掉后的合计': round(f['without'], 2)} if len(riichi) > 1 else {})} if riichi else {'说明': T('各项影响加上局面本身等于合计')}),
                        **({'明显门槛': thr} if thr > CLEAR else {}),
                        **({'未能单独剥离的要素': [T(x) for x in f['skipped']]} if f.get('skipped') else {}),
                        '含立直的局面' if riichi else '局面本身': round(f['base'], 2), '合计': round(f['total'], 2),
                        '各项': [{'要素': T(x['name']), '影响': round(x['value'], 2), '是否明显': x['clear'], '只去掉它后的合计': round(f['total'] - x['single'], 2),
                                **({'比的是': T('第 {a} 巡和早 {n} 巡的第 {b} 巡', a=f['turn'][0], b=f['turn'][1], n=f['turn'][0] - f['turn'][1])} if x['name'] == '巡目' and f.get('turn') else
                                   {'比的是': T('现在这一局和东 1 局') if d.get('short') else T('现在这一局和南 1 局')} if x['name'] == '接近终局' and d['name'][0] in ('南西北' if d.get('short') else '西北') else {}),
                                **({'注意': T('平均下来不明显，但只去掉它时变化明显：它的作用要看别的要素在不在')} if x.get('solo') else {})} for x in f['items']]}
        x = f.get('safe')
        if x and x != 'pending':
            facts['危险的作用'] = {'牌': tile_name(x['tile']), '如果是谁的现物': [T(w) for w in x['who']], '合计会变成': round(x['total'], 2), '是否明显': abs(x['total'] - f['total']) >= thr}
    return facts


def _json(text):
    """从回复里取出 JSON 对象；允许外面包着代码块或说明文字"""
    start = text.find('{')
    while start >= 0:
        try:
            x, _ = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(x, dict):
                return x
        except ValueError:
            pass
        start = text.find('{', start + 1)
    raise ValueError(T('没有找到 JSON 对象'))


def _side_in(x):
    """读出 A、B 或 不明显；容忍“A（打 7万）”和“A (slightly unclear)”这样的写法"""
    x = str(x or '').strip()
    if re.match(r'[AB](?![A-Za-z])(?!\s*(或|和|/|or|または|か|little|bit))', x):
        return x[0]
    return '不明显' if prompts.word(x) == '不明显' else ''


_VERDICTS = {'': '', **{_key(lookup(v, c)): v for v in ('支持', '部分支持', '不支持', '看不出来') for c in LANGS}}


class Job:
    """一次提问。在后台线程里跑，界面轮询 view()"""

    def __init__(self, analysis, round_, event, text, mode, a=None, b=None, given=True, noise_clear=False):
        self.id, self.analysis, self.at = uuid.uuid4().hex[:12], analysis, (round_, event)
        self.text, self.mode, self.lang = str(text or '').strip(), mode, i18n.lang()     # 用提问时的界面语言回答
        if mode not in ('ask', 'explain'):
            raise UserError(T('不认识的提问方式。'))
        if mode == 'ask' and not self.text:
            raise UserError(T('先写一句你当时的理由，或者一个“如果……”的问题。'))
        if len(self.text) > 500:
            raise UserError(T('请控制在 500 字以内。'))
        self.cfg = llm.load()
        if not llm.public()['ready']:
            raise UserError(T('还没有设置 LLM 接口。'))
        self.d = analysis.detail(round_, event)
        custom = bool(a and b)
        if custom:                                    # 使用者自选了要比较的两边：检验和讲解都跟着它
            self.d['factors'] = analysis.compare(round_, event, a, b)
        if self.d['factors'] and self.d['factors'].get('pending'):
            raise UserError(T('这一手的要素表还在计算，算完再提问。'))
        if self.d['factors'] and (self.d['factors'].get('gone') or self.d['factors'].get('failed')):
            self.d['factors'] = None                  # 没有算成；或回看时，当时没算完、那个 AI 也不在了
        if self.d['factors'] and self.d['factors'].get('safe') == 'pending':
            self.d['factors']['safe'] = analysis.safe(round_, event, *((a, b) if custom else ()))['safe']
        self.d['factors'] = with_threshold(self.d['factors'], noise_clear)
        if given:                                     # 和使用者正在看的要素表用同一种看法，讲解里的数字才对得上
            self.d['factors'] = premise(self.d['factors'])
        self.a, self.b = ([a], [b]) if custom else sides(self.d)
        self.clear = float((self.d['factors'] or {}).get('clear') or CLEAR)
        self.large = round(max(2.0, 4 * self.clear), 1)
        self.ai = models.FAMILY[analysis.ais[0]['kind']]       # 主 AI：重跑用的就是它
        self.state, self.stage, self.answer, self.error = 'running', T('正在想怎么检验'), None, None
        self.calls, self.tokens, self.estimated, self.seconds, self.reruns = 0, 0, False, 0., 0
        self._cancel = threading.Event()
        self._resp_lock = threading.Lock()
        self._resp = None

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        return self.view()

    def cancel(self):
        """先放开界面，再断开正在读的连接"""
        self._cancel.set()
        if self.state == 'running':
            self.state, self.error = 'cancelled', T('已停止。停止前产生的 token 仍可能计费，以服务商为准。')
        with self._resp_lock:
            resp, self._resp = self._resp, None
        llm.abort_response(resp)
        return self.view()

    def view(self):
        return {'id': self.id, 'state': self.state, 'stage': self.stage, 'error': self.error, 'answer': self.answer,
                'round': self.at[0], 'event': self.at[1], 'tokens': self.tokens}

    def _run(self):
        try:
            self._work()
            end = 'done', None
        except llm.Cancelled:
            return                         # cancel() 已经改好状态
        except UserError as e:
            end = 'error', why(e)
        except Exception as e:
            traceback.print_exc()
            end = 'error', T('程序内部出错：{e}', e=f'{type(e).__name__}: {e}')
        if not self._cancel.is_set():
            self.error, self.state = end[1], end[0]

    # ---------- 调用 LLM ----------
    def _chat(self, title, messages):
        if self._cancel.is_set():
            raise llm.Cancelled(T('使用者停止了这次提问'))
        left = self.cfg['tokens'] - self.tokens
        if sum(llm.estimate(m['content']) for m in messages) + 200 > left:
            raise llm.LLMError(T('这次提问已经用了 {n} token，接近你设的上限 {max}，没有继续。可以在高级设置里调高。', n=self.tokens, max=self.cfg['tokens']))
        with self.analysis.step(title, **{'模型': self.cfg['model'], '发给 LLM 的原文': '\n\n'.join(f'【{m["role"]}】\n{m["content"]}' for m in messages)}) as s:
            def progress(text, thinking):
                if not self._cancel.is_set():
                    s['LLM 的思考'], s['LLM 返回的原文'] = thinking or T('（到目前为止没有收到思考内容）'), text

            def on_open(resp):
                with self._resp_lock:
                    self._resp = resp
                if resp is not None and self._cancel.is_set():
                    llm.abort_response(resp)
            r = llm.chat(self.cfg, messages, left, progress, self._cancel.is_set, on_open)
            if self._cancel.is_set():
                raise llm.Cancelled(T('使用者停止了这次提问'))
            self.calls, self.tokens, self.estimated, self.seconds = self.calls + 1, self.tokens + r['tokens'], self.estimated or r['estimated'], self.seconds + r['seconds']
            s['LLM 的思考'] = r['thinking'] or T('该服务商未提供')
            s['LLM 返回的原文'] = r['text'] or T('（空）')
            s['用量'] = T('{n} token（服务商没有返回用量，按字数估算）' if r['estimated'] else '{n} token', n=r['tokens'])
            s['实际模型'] = r['model']
            if r['finish'] == 'budget':
                raise llm.LLMError(T('到达 token 上限 {max}，已中断。可以在高级设置里调高。', max=self.cfg['tokens']))
            if r['finish'] == 'length':
                raise llm.LLMError(T('LLM 的回复超过了服务商的长度限制，被截断了。'))
        return r['text']

    def _system(self, rules):
        return {'role': 'system', 'content': (self.cfg['prompt'] or prompts.DEFAULT[self.lang]) + '\n\n' + rules}

    def _say(self, x):
        return render(x, self.lang)

    def _dump(self, x):
        return json.dumps(render(x, self.lang, keys=True), ensure_ascii=False)

    # ---------- 第一步：提出检验 ----------
    def _read_plan(self, text, limit):
        j = prompts.canon(_json(text))
        kind = '讲解' if self.mode == 'explain' else '如果' if prompts.word(j.get('类型')) == '如果' else '理由'
        tests = []
        raw = j.get('检验')
        if not isinstance(raw, list):
            raise ValueError(T('“检验”要写成数组'))
        for x in raw[:limit]:
            if not isinstance(x, dict) or not isinstance(x.get('改动'), list) or not x['改动']:
                raise ValueError(T('每个检验都要有“改动”数组'))
            guess = x.get('预测') if isinstance(x.get('预测'), dict) else {}
            way = _side_in(guess.get('方向'))
            size = '小' if way == '不明显' else prompts.word(guess.get('大小'))
            if not way or size not in ('小', '中', '大'):
                raise ValueError(T('每个检验都要写“预测”，方向是 A、B 或 不明显，大小是 小、中 或 大'))
            expect = _side_in(x.get('理由成立时'))
            if kind != '如果' and expect not in ('A', 'B'):
                raise ValueError(T('“理由成立时”要写 A 或 B'))
            edits = [_edit_in(e) for e in x['改动']]
            tests.append({'想弄清': str(x.get('想弄清', '')), 'edits': edits, 'name': join((describe(e, self.d['players']) for e in edits), '，'),
                          'expect': None if kind == '如果' else expect, 'guess': {'方向': way, '大小': size}})
        return {'类型': kind, '理解': str(j.get('理解', '')), 'tests': tests, '没法检验的部分': str(j.get('没法检验的部分') or '')}

    def _plan(self):
        limit = self.cfg['tests']
        question = self._say(T('玩家没有写理由，请讲解这一手：你认为是什么让 AI 在这两边之间这样取舍？类型写“讲解”。') if self.mode == 'explain' else T('玩家说：{text}', text=self.text))
        earlier = [{'问': x['question'], '结论': x['text']} for x in self.analysis.answers.get(self.at, [])[-2:] if x['question']]
        before = f'{self._say(T("之前在这一手问过："))}\n{self._dump(earlier)}\n\n' if earlier else ''
        fmt = lambda v: f'{v:g}'
        messages = [self._system(prompts.plan(self.lang, self.d['players'], MAX=str(limit), AI=self.ai, CLEAR=fmt(self.clear), LARGE=fmt(self.large))),
                    {'role': 'user', 'content': f'{self._say(T("局面："))}\n{self._dump(build_facts(self.d, True, self.a, self.b))}\n\n{before}{question}'}]
        for again in range(2):
            text = self._chat(T('LLM 重写检验（上一次格式不对）') if again else T('LLM 提出检验并写下预测（还没看到任何重跑数值）'), messages)
            try:
                plan = self._read_plan(text, limit)
                self._note_plan(plan)
                return plan, messages + [{'role': 'assistant', 'content': text}]
            except (ValueError, UserError) as e:
                self.analysis.trace.append({'步骤': T('程序退回了检验方案'), '原因': why(e)})
                messages = messages + [{'role': 'assistant', 'content': text or '…'}, {'role': 'user', 'content': self._say(T('格式不对：{e}。请重新输出完整的 JSON。', e=why(e)))}]
        raise llm.LLMError(T('LLM 两次都没有按要求的格式提出检验。可以再试一次，或换一个模型。'))

    def _note_plan(self, plan):
        """把假设和预测单独记一条，证明它们是重跑之前定下的"""
        def block(i, t):
            guess = self._toward(t['guess']['方向'])
            if t['guess']['方向'] != '不明显':
                guess = T('{way}，幅度{size}', way=guess, size=T(t['guess']['大小'] + '#幅度'))
            return join([T('{i}. {name}', i=i, name=t['name']), *([T('想弄清：{x}', x=t['想弄清'])] if t['想弄清'] else []),
                         *([T('理由成立时应当{way}', way=self._toward(t['expect']))] if t['expect'] else []), T('预测：{x}', x=guess)], '\n')
        self.analysis.trace.append({'步骤': T('重跑前定下的假设和预测'), '时间': time.strftime('%H:%M:%S'), '耗时秒': 0, **({'说明': plan['理解']} if plan['理解'] else {}),
                                    '假设和预测': join((block(i, t) for i, t in enumerate(plan['tests'], 1)), '\n\n') if plan['tests'] else T('没有提出检验')})

    def _toward(self, way):
        return T('影响不明显') if way == '不明显' else T('移向{side}', side=self._side(1 if way == 'A' else -1))

    # ---------- 第二步：重跑 ----------
    def _rerun(self, tests):
        if not tests:
            return []
        self.stage = T('正在重跑 {n} 种改动', n=len(tests))
        self.reruns += len(tests)
        r = self.analysis.whatif(*self.at, self.a, self.b, [{'name': t['name'], 'edits': t['edits']} for t in tests], by_llm=True)
        out = []
        for t, c in zip(tests, r['cases']):
            row = {'name': t['name'], 'guess': t['guess'], 'expect': t['expect'], 'strip': t['edits'][0].get('names', []) if t['edits'][0].get('op') == 'strip' else []}
            if 'error' in c:
                out.append({**row, 'error': c['error']})
                continue
            change = c['change']
            way = '不明显' if abs(change) < self.clear else 'A' if change > 0 else 'B'
            size = '小' if abs(change) < self.clear else '中' if abs(change) < self.large else '大'
            relation = None if not t['expect'] else '影响不明显' if way == '不明显' else '符合' if way == t['expect'] else '相反'
            hit = way == t['guess']['方向'] and (way == '不明显' or size == t['guess']['大小'])
            out.append({**row, 'base': r['base'], 'total': c['total'], 'change': change, 'clear': way != '不明显', 'relation': relation,
                        'guess_ok': '相符' if hit else '方向对，大小不对' if way == t['guess']['方向'] else '不符'})
        return out

    def _run_tests(self, plan, messages):
        results = self._rerun(plan['tests'])
        failed = [r for r in results if 'error' in r]
        if not failed:
            return results
        self.stage = T('有的改动不合法，正在请 LLM 修改')
        note = join((T('“{name}”不行：{why}', name=r['name'], why=r['error']) for r in failed), '；')
        try:                               # 只说哪里不合法，不透露其他检验的数值，免得影响预测
            text = self._chat(T('LLM 修改不合法的改动'), messages + [{'role': 'user', 'content': self._say(T('下面这些改动没法执行：{note}。请只针对它们重新设计，输出同样格式的 JSON；想不到办法就把“检验”写成空数组。', note=note))}])
            fixed = self._read_plan(text, len(failed))
            self._note_plan(fixed)
            fixed = fixed['tests']
        except (ValueError, UserError) as e:
            self.analysis.trace.append({'步骤': T('没能改好不合法的改动'), '原因': why(e)})
            return results
        return results + self._rerun(fixed)

    # ---------- 第三步：写结论 ----------
    def _write(self, plan, results):
        facts = build_facts(self.d, False, self.a, self.b)
        good = [r for r in results if 'error' not in r]
        facts['检验结果'] = [{'改动': r['name'], **({'剥离': [T(x) for x in r['strip']]} if r['strip'] else {}), '改动前合计': round(r['base'], 2), '改动后合计': round(r['total'], 2),
                          '变化': round(r['change'], 2), '是否明显': r['clear'], **({'对理由': T(r['relation'])} if r['relation'] else {}),
                          '你的预测': {'方向': T(r['guess']['方向']), '大小': T(r['guess']['大小'] + '#幅度')}, '预测对照': T(r['guess_ok'])} for r in good]
        if len(good) < len(results):
            facts['没能执行的检验'] = [r['name'] for r in results if 'error' in r]
        if plan['没法检验的部分']:
            facts['没法检验的部分'] = plan['没法检验的部分']
        kind = plan['类型']
        verdicts = check.allowed_verdicts(facts['检验结果']) if kind == '理由' else ['']
        names = check.clear_names(facts)
        focus = prompts.FOCUS[self.lang]
        table = facts.get('要素表', {})
        more = focus[kind] + (focus['没有原因'] if kind == '讲解' and not names else '') + (focus['立直前提'] if table.get('前提') else '') \
            + (focus['危险'] if '危险的作用' in facts else '') + (focus['经过'] if any(x['name'] == '巡目' or x['name'].endswith('副露') for x in (self.d['factors'] or {}).get('items', [])) else '') + (focus['其余不明显'] if table.get('前提') and not any(x['是否明显'] or '注意' in x for x in table['各项']) else '')
        self.stage = T('正在写结论')
        ask = T('玩家说：{text}', text=self.text) if self.text else T('玩家想听这一手的讲解。')
        fmt = lambda v: f'{v:g}'
        rules = prompts.fill(prompts.WRITE[self.lang], AI=self.ai, CLEAR=fmt(self.clear), LARGE=fmt(self.large),
                             VERDICTS=self._say(join(map(T, verdicts), ' 或 ')), NAMES=self._say(join(names) if names else T('（没有）')))
        messages = [self._system(rules + more + (prompts.SANMA[self.lang] if self.d['players'] == 3 else '')),
                    {'role': 'user', 'content': f'{self._say(ask)}\n\n{self._say(T("事实："))}\n{self._dump(facts)}'}]
        known = {_key(render(x, c)) for x in names for c in LANGS}
        blocked = 0
        for _ in range(1 + REWRITES):
            text = self._chat(T('LLM 重写结论（第 {n} 次）', n=blocked) if blocked else T('LLM 写结论'), messages)
            try:
                j = prompts.canon(_json(text))
                said, verdict, active = str(j.get('讲解') or '').strip(), _VERDICTS.get(_key(j.get('结论') or ''), '?'), j.get('起作用的') or []
                bad = check.check_text(said, facts, self.lang, self.text) if said else [T('没有写“讲解”')]
                if verdict not in verdicts:
                    bad.append(T('按重跑结果，“结论”只能是：{x}', x=join(map(T, verdicts), ' 或 ') if kind == '理由' else T('空字符串')))
                wrong = [str(x) for x in active if _key(x) not in known] if isinstance(active, list) else None
                if wrong is None:
                    bad.append(T('“起作用的”要写成数组'))
                elif wrong:
                    bad.append(T('“起作用的”里这些不明显或不存在：{x}', x=join(wrong)))
                if kind == '讲解' and not names and not check.says_no_reason(said, self.lang):
                    bad.append(T('没有影响明显的要素，必须直说没有找到明确原因'))
            except ValueError as e:
                bad = [T('格式不对：{e}', e=why(e))]
            if not bad:
                return {'text': said, 'verdict': verdict, 'blocked': blocked, 'by': 'LLM'}
            blocked += 1
            self.stage = T('结论没通过检查，正在重写')
            self.analysis.trace.append({'步骤': T('程序拦下了这段结论'), '原因': bad, '被拦下的原文': text})
            messages = messages + [{'role': 'assistant', 'content': text or '…'},
                                   {'role': 'user', 'content': '\n- '.join(map(self._say, [T('没有通过检查：'), *bad])) + '\n' + self._say(T('请改正后重新输出完整的 JSON。'))}]
        return {**self._plain(plan, results), 'blocked': blocked}

    def _plain(self, plan, results):
        """不靠 LLM，直接按数值写"""
        rows = [{'对理由': r['relation']} for r in results if r.get('relation')]
        verdict = check.allowed_verdicts(rows)[0] if plan['类型'] == '理由' else ''
        num = lambda v: f'{v:+.2f}'.replace('-', '−')
        out = [T('{name}：评分差从 {a} 变成 {b}，明显移向{side}。', name=r['name'], a=num(r['base']), b=num(r['total']), side=self._side(r['change'])) if r['clear']
               else T('{name}：评分差从 {a} 变成 {b}，影响不明显。', name=r['name'], a=num(r['base']), b=num(r['total'])) for r in results if 'error' not in r]
        f = self.d['factors']
        top = [x for x in f['items'] if x['clear']] if f else []
        if top:
            out.append(T('这一手影响明显的要素是{names}。', names=join(T('{name}（{v}）', name=T(x['name']), v=num(x['value'])) for x in top[:3])))
        elif f and f.get('riichi'):
            out.append(T('立直以外，没有影响明显的要素。'))
        return {'text': join(out, '') if out else T('没有可用的重跑结果。'), 'verdict': verdict, 'blocked': 0, 'by': '程序'}

    def _side(self, v):
        return join(say(x, self.d) for x in (self.a if v > 0 else self.b))

    def _work(self):
        plan, messages = self._plan()
        results = self._run_tests(plan, messages)
        warning = None
        try:
            said = self._write(plan, results)
        except llm.LLMError as e:          # 重跑已经做完了，不能因为 LLM 出错就丢掉结果
            if not any('error' not in r for r in results):
                raise
            said, warning = self._plain(plan, results), why(e)
        if self._cancel.is_set():
            return
        self.answer = {
            'question': self.text, 'kind': plan['类型'], **said, 'warning': warning, 'untestable': plan['没法检验的部分'],
            'a': join(say(x, self.d) for x in self.a), 'b': join(say(x, self.d) for x in self.b),
            'tests': [{k: r.get(k) for k in ('name', 'error', 'base', 'total', 'change', 'clear', 'relation', 'guess', 'guess_ok')} for r in results],
            'calls': self.calls, 'tokens': self.tokens, 'estimated': self.estimated, 'seconds': round(self.seconds), 'reruns': self.reruns,
        }
        self.analysis.answers.setdefault(self.at, []).append(self.answer)
        self.analysis.save(force=True)


jobs = {}
_start = threading.Lock()


def ask(analysis, round_, event, text, mode, a=None, b=None, given=True, noise_clear=False):
    with _start:                           # 同时只处理一个问题，避免误点重复花 token
        if any(j.state == 'running' for j in jobs.values()):
            raise UserError(T('上一个问题还没答完，请等它结束或先停止。'))
        jobs.clear()
        job = Job(analysis, round_, event, text, mode, a, b, given, noise_clear)
        jobs[job.id] = job
        return job.start()


def job(id_):
    if id_ not in jobs:
        raise UserError(T('这个问题已经不在了。'))
    return jobs[id_]
