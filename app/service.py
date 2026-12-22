"""分析服务：把 prototype/ 的算法包装成可调用的接口，不含网络部分。

一次分析（Analysis）在内存和一个临时目录里，程序退出即删除。使用者没有关掉“牌谱记录”时，
另存一份到 ~/.nazekiru/history（见 history.py），以后可以从主页回看，不用重新评估。
每一步都记进 trace（过程记录），界面的“查看过程”直接显示它，以后 LLM 的调用也记在同一处。
"""
import contextlib
import functools
import importlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

from . import history, local, models, tenhou
from .i18n import T, from_engine, join

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = os.path.join(ROOT, 'prototype')
DEMO = os.path.join(ROOT, 'app', 'demo', 'demo.json')
DEMO_3P = os.path.join(ROOT, 'app', 'demo', 'sanma.json')
FORMATS = {'majsoul-compact-1': 4, 'majsoul-compact-3p-1': 3}       # 雀魂脚本的两种格式 → 几人麻将。天凤牌谱先转成同样的格式（tenhou.py）
UNKNOWN = T('认不出这份牌谱。支持的有：本项目的雀魂脚本保存的 .json，天凤的 .mjlog，和 tenhou.net/6 导出的 JSON。')
PACKAGED = os.path.exists(os.path.join(ROOT, 'packaged.json'))       # 用安装包装的（packaging/build.py 会放这个文件）
_bundled_node = os.path.join(ROOT, 'node', 'node.exe')
if os.path.exists(_bundled_node):
    os.environ.setdefault('NAZEKIRU_NODE', _bundled_node)            # 安装包自带 Node，使用者不用另外装
WEIGHTS_SHA256 = 'bfb3a6c072aa0bfd4171a9cdc77cb6c02ae42cde920843f9e5784394f23447d8'
WEIGHTS_URL = 'https://huggingface.co/VoidShine/mortal-298k'
WEIGHTS_FILE, WEIGHTS_MB = 'mortal_298k.pth', 125
# 三人麻将用的：权重的下载页、文件名、大小（MB）
WEIGHTS_3P = models.HAKUGIN_URL, 'hakugin-v8-boost1b-best.pth', 95
MISTAKE_BEST, MISTAKE_ACTUAL = .5, .1      # 明显失误：AI 首选 >50% 且玩家那张 <10%
CLEAR = .5                                 # 影响小于它的要素一律算“不明显”
OPTS = 'flow', 'threat', 'since6', 'since7', 'east'      # 一份分析用哪种拆法，见 Analysis
COLD = .01                                 # 倾向低于它的选择算冷门：实测换花色重跑的波动约是常见选择的 1.6 倍，界面要提醒
TILE_ACTIONS = 37                          # 动作 0-36 是切牌


class UserError(Exception):
    """可以给使用者看的错误；参数是 i18n.T(…)，显示时换成界面语言"""


class NoLongerHere(UserError):
    """回看时，当时用的 AI 已经不在了"""


PROGRESS = {'text': None}                  # 正在进行的那次分析做到哪一步，首页等待时显示
PENDING = 'pending'                        # 要素表还没算出来
GONE = 'gone'                              # 回看时，当时没算完、现在又找不到那个 AI
FAILED = 'failed'                          # 算的时候出了错。原因在过程记录里，可以再算一次；存进牌谱记录时当作没算过
UNREADY = (PENDING, GONE, FAILED)
SAVE_EVERY = 5                             # 后台边算边存，最多几秒存一次


def _progress(text):
    PROGRESS['text'] = text


def _engine_error(e):
    """prototype 里权重和引擎的报错带着中文模板，换成能翻译的"""
    if isinstance(e, UserError):
        return e
    return UserError(T(e.template, **e.kw)) if hasattr(e, 'template') else UserError(T('程序内部出错：{e}', e=f'{type(e).__name__}: {e}'))


_lock = threading.RLock()                  # 推理和 Node 子进程都按顺序来，避免抢 CPU
_run = None
_load_error = None                         # 推理部分加载失败的原因（T 文本），主页也要显示


def load():
    """第一次用到时才加载推理部分，让界面先打开。不需要权重"""
    global _run, _load_error
    with _lock:
        if _run is None:
            if problem := _broken():
                raise UserError(problem)
            if PROTO not in sys.path:
                sys.path.insert(0, PROTO)
            try:
                _run = importlib.import_module('run')
            except Exception as e:
                # jaxlib 的官方 Windows 版要 AVX2，开头会自己检查，报错里写着缺哪些指令
                _load_error = T('这台电脑的 CPU 太旧，缺少推理要用的 AVX2 指令，没法分析。需要 2013 年以后的大多数 Intel 或 AMD CPU。') \
                    if 'instructions, which your CPU' in str(e) else T('推理部分加载失败：{e}', e=f'{type(e).__name__}: {e}')
                raise UserError(_load_error) from None
        return _run


def engine(players=None):
    run = load()
    if problem := _no_ai(players):
        raise UserError(problem)
    return run


def _config():
    for name in ('config.json', 'config.example.json'):
        f = os.path.join(PROTO, name)
        if os.path.exists(f):
            with open(f, encoding='utf-8') as h:
                return json.load(h)
    raise UserError(T('缺少 prototype/config.example.json'))


def _path(p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(PROTO, p))


def _broken():
    """软件本身的问题：缺文件、推理部分加载失败"""
    if _load_error:
        return _load_error
    lost = T('软件的文件不完整，请重新安装。') if PACKAGED else None
    cfg = _config()
    if not any(os.path.exists(os.path.join(_path(cfg['libriichi_dir']), 'libriichi' + x)) for x in ('.pyd', '.so')):
        return lost or T('找不到 Mortal 引擎（vendor/libriichi.pyd），请按 README 的“从源码运行”编译。')
    if not os.path.isdir(os.path.join(PROTO, 'node_modules', '@kobalab')):
        return lost or T('缺少 Node 依赖，请在 prototype 目录运行 npm install --ignore-scripts。')
    return None


def _no_ai(players=None):
    """没有能用的 AI 时说明原因；有就返回 None。players：要分析几人麻将，不给就是四人、三人有一种能用就行"""
    entries = models.scan()
    if any(models.chosen(entries, n) for n in ([players] if players else (4, 3))):
        return None
    if players == 3:
        return T('还没有能分析三人麻将的 AI。请先到 {url} 下载，再放进模型文件夹（在设置的“日麻 AI”里打开）。', url=WEIGHTS_3P[0])
    if any(e['kind'] and e['players'] == 3 and not e['problem'] for e in entries):
        return T('还没有能分析四人麻将的 AI。请先到 {url} 下载，再放进模型文件夹（在设置的“日麻 AI”里打开）。', url=WEIGHTS_URL)
    if not entries:
        return T('还没有放入日麻 AI 的权重。请先到 {url} 下载，再回到主页按说明放入。', url=WEIGHTS_URL)
    bad = next((e for e in entries if e['default']), None)
    return T('默认的 Mortal 权重用不了：{why}', why=bad['problem']) if bad and bad['problem'] else T('没有可用的日麻 AI。请在设置里的“日麻 AI”查看原因。')


def status():
    """主页要的：有没有妨碍分析的问题；没有能用的 AI 时（第一次打开），放入权重的引导要显示什么"""
    broken = _broken()
    if broken or not (why := _no_ai()):
        return {'problem': broken, 'setup': None}
    return {'problem': why if models.scan() else None, 'setup': guide(4), 'setup_3p': guide(3)}   # 一个文件都没有时，引导已经说清楚了


def guide(players):
    """放入权重的引导要显示什么"""
    url, file, mb = WEIGHTS_3P if players == 3 else (WEIGHTS_URL, WEIGHTS_FILE, WEIGHTS_MB)
    return {'players': players, 'url': url, 'file': file, 'size_mb': mb, 'folder': str(models.folder())}


def readable(text, link=False):
    """使用者给的内容 → 软件内部的写法。雀魂脚本存的就是这种，原样返回；天凤的先转换。link：给的是天凤牌谱的链接，去取回来"""
    try:
        if link:
            text = tenhou.fetch(text)
        return tenhou.convert(text) if tenhou.looks_like(text) else text
    except tenhou.TenhouError as e:
        raise UserError(e.args[0]) from None


def inspect(text):
    """导入牌谱的第一步：检查格式，取出选座位需要的信息。没有能分析它的 AI 时，界面先引导放入权重"""
    x = parse_record(text)
    return {**x, 'setup': guide(x['players']) if not _broken() and _no_ai(x['players']) else None}


@contextlib.contextmanager
def _node_errors():
    """里面要调用 Node 或日麻 AI 的，失败时把报错换成看得懂的"""
    try:
        yield
    except load().NodeError as e:
        if e.missing:
            raise UserError(T('找不到 Node，请先安装 Node 18 或更新的版本。')) from None
        hit = re.search(r'^(?:\w*Error): (.*)$', str(e), re.M)
        raise UserError(from_engine(hit.group(1)) if hit else T('改牌谱的程序没有跑成：{e}', e=str(e)[-300:])) from None
    except Exception as e:
        if hasattr(e, 'template'):              # 日麻 AI 中途退出之类
            raise _engine_error(e) from None
        raise


def frozen(x):
    """过程记录这类后台还在往里写的东西：逐层先复制，再慢慢用"""
    if isinstance(x, dict):
        return {k: frozen(v) for k, v in dict(x).items()}
    return [frozen(v) for v in list(x)] if isinstance(x, list) else x


def parse_record(text):
    """只检查格式，取出选座位需要的信息"""
    try:
        j = json.loads(text)
    except ValueError:
        raise UserError(T('这不是有效的 JSON 文件。') if text.lstrip()[:1] in ('{', '[') else UNKNOWN) from None
    players = FORMATS.get(j.get('format') if isinstance(j, dict) and isinstance(j.get('format'), str) else None)
    if not players:
        raise UserError(UNKNOWN)
    rounds, names = j.get('rounds'), j.get('names')
    if not isinstance(rounds, list) or not rounds or not all(isinstance(r, str) for r in rounds):
        raise UserError(T('牌谱里没有对局内容。'))
    names = [str(n) for n in names][:players] if isinstance(names, list) else []
    return {'names': names + [''] * (players - len(names)), 'rounds': len(rounds), 'players': players}


class Analysis:
    def __init__(self, text, seat, ais=None, remember=False, saved=None, flow=True, threat=True):
        """ais：要用的 AI（models 的条目），第一个是主 AI；不给就按设置。
        flow：把“某家副露”和“巡目”也拆开。threat：没有人立直时，有一家副露三组以上的也算攻防难局。
        since6、since7：0.6.0、0.7.0 起才有的拆法。east：主 AI 知道这是东风战，东场也拆“接近终局”。
        这几个回看时都用当时的（以前存的没有，算作关着）
        remember：存进牌谱记录。saved：history.load() 读回来的内容，有它就不重新评估"""
        self.players = parse_record(text)['players']
        if isinstance(seat, bool) or seat not in range(self.players):
            raise UserError(T('请选择自己是哪一家。'))
        self.id, self.seat, self.trace, self.answers = uuid.uuid4().hex[:12], seat, [], {}
        self.made, self.remember = time.time(), remember or saved is not None
        self.opts = {k: bool((saved.get('opts') or {}).get(k)) for k in OPTS} if saved is not None else {**dict.fromkeys(OPTS, True), 'flow': bool(flow), 'threat': bool(threat), 'east': False}
        self._saving, self._saved_at = threading.Lock(), 0.
        self._measuring = threading.Lock()
        self._dir = tempfile.TemporaryDirectory(prefix=f'nazekiru-{os.getpid()}-', ignore_cleanup_errors=True)
        self.tmp = self._dir.name
        self._details = {}
        self._mx = threading.Condition()
        self._closed = self._paused = self._running = False
        self._queue, self._busy = [], None
        self.S = {}                                                # “这张牌如果是现物”的结果：(局, 事件, a, b) → {tile, who, total, n}，做不到是 None
        self.M, self.extra = {}, {}                                # 各手、各 AI 的评分表（任意两个选择的要素表从它来）；攻防难局以外的手，使用者要看才有
        try:
            if saved is None:
                self._start(text, seat, ais)
            else:
                self._restore(text, seat, saved)
        finally:
            _progress(None)
        self.save(force=True)
        self.resume()

    def _start(self, text, seat, ais):
        import weights
        with _lock:
            run = engine(self.players if ais is None else None)
            with self.step(T('读取牌谱并检查是否合法')) as s:
                _progress(T('读取牌谱并检查是否合法'))
                self._read(run, text, seat)
                if self.tenhou:
                    s['牌谱来源'] = T('天凤，已换成软件内部的写法')
                s['说明'] = T('{n} 局，三家视角都没有矛盾', n=len(self.P['rounds'])) if self.players == 3 else T('{n} 局，四家视角都没有矛盾', n=len(self.P['rounds']))
            with self.step(T('载入日麻 AI')) as s:
                _progress(T('载入日麻 AI'))
                self.ais = list(ais) if ais is not None else models.chosen(players=self.players)
                if not self.ais:
                    raise UserError(T('没有可用的日麻 AI。请在设置里的“日麻 AI”查看原因。'))
                self.names = [models.label(e) for e in self.ais]
                bot = models.bot(self.players)
                self.ais = [{**e, 'bot': bot, 'east': self.east} if e['kind'] == 'miai' else e for e in self.ais]     # 回看时要用同样的设定
                self.opts['east'] = bool(self.ais[0].get('east'))
                try:
                    self.engines = [models.engine(e) for e in self.ais]
                except (weights.WeightError, weights.EngineError) as e:
                    raise _engine_error(e) from None
                s['说明'] = join(self.names, '、')
                s['主 AI'] = self.names[0]
                s['文件'] = [e['file'] for e in self.ais]
            title = T('{ai} 评估每一个选择', ai=self.names[0]) if len(self.ais) == 1 else T('{n} 个 AI 评估每一个选择', n=len(self.ais))
            with self.step(title) as s:
                try:
                    self.D = run.decisions(self.P, self.engines, progress=lambda n: _progress(T('{ai} 正在评估每一个选择', ai=self.names[n])))
                except (weights.WeightError, weights.EngineError) as e:
                    raise _engine_error(e) from None
                s['说明'] = T('{n} 个需要做选择的局面', n=len(self.D))
                if len(self.ais) > 1:
                    s['与主 AI 首选相同'] = {self.names[n]: sum(1 for d in self.D if d['by'][n] and d['by'][n]['best'] == d['best']) for n in range(1, len(self.ais))}
                    s['没有给出选择的局面'] = {self.names[n]: sum(1 for d in self.D if d['by'][n] is None) for n in range(1, len(self.ais))}
            with self.step(T('找出有攻防取舍的手')) as s:
                _progress(T('找出有攻防取舍的手'))
                self._variants(run)
                combos = sum(len(q['all']) for q in self.V.values())
                s['说明'] = T('{n} 手，连原局面共 {m} 种条件组合', n=len(self.V), m=combos)
        self.decisions = {(d['round'], d['event']): d for d in self.D}
        self.T = {k: [PENDING] * len(self.ais) for k in self.V}
        self.M = {k: [PENDING] * len(self.ais) for k in self.V}
        self.factors = {}                                           # 主 AI 已经算好的要素表
        order = sorted(range(len(self.ais)), key=lambda n: (n > 0, models.COST[self.ais[n]['kind']]['factor']))   # 主 AI 先，其余快的先
        self._queue = [(k, n) for n in order for k in self.V]
        if self.ais[0]['kind'] in ('mortal', 'hakugin') and self.V:  # 这两个很快，主 AI 的要素表直接算完再打开复盘页
            first = [u for u in self._queue if u[1] == 0]
            self._queue = [u for u in self._queue if u[1] != 0]
            with _lock, self.step(T('{ai} 拆解有攻防取舍的手', ai=self.names[0])) as s:
                _progress(T('{ai} 正在拆解有攻防取舍的手', ai=self.names[0]))
                for k, n in first:
                    self._unit(k, n)
                ok = sum(isinstance(self.T[k][0], dict) for k in self.V)
                s['说明'] = T('{n} 手，连原局面共 {m} 种条件组合，各按 3 种等价写法评估，合计 {k} 次', n=ok, m=combos, k=combos * 3) if self.players == 3 \
                    else T('{n} 手，连原局面共 {m} 种条件组合，各按 6 种花色排列评估，合计 {k} 次', n=ok, m=combos, k=combos * 6)
            _progress(T('{ai} 试算：危险的那张如果是现物', ai=self.names[0]))
            self._measure_hard(list(self.V))

    def _read(self, run, text, seat):
        """牌谱 → 自己视角的整局（P）和逐步牌桌（R）"""
        record, replay = os.path.join(self.tmp, 'record.json'), os.path.join(self.tmp, 'replay.json')
        with open(record, 'w', encoding='utf-8') as h:
            h.write(text)
        self.prep = os.path.join(self.tmp, 'prep.json')
        with _node_errors():
            run.node('prep', record, seat, self.prep)
            self.P = run.loadj(self.prep)
            run.node('replay', self.prep, replay)                  # 逐步回放用的牌桌，各家信息全部可见
        self.R = run.loadj(replay)

    def _variants(self, run):
        """有攻防取舍的手，以及剥离要素后的各种局面"""
        import gamectx
        with _node_errors():
            pos = [{**p, **self.opts} for p in run.pick(self.P, self.D, self.opts['threat'])]
            self.V = {(q['round'], q['event']): q for q in run.variants(self.prep, pos, self.tmp)}
        for q in self.V.values():                                  # 会看前几局的 AI（RiichiLM）要用；换了座位、局数的局面，前几局跟着换
            for j in q['all']:
                j['prefix'] = gamectx.for_case(self.P, q['round'], j)

    def _case(self, key):
        """任意一手剥离要素后的各种局面。攻防难局早就算好了，别的手第一次用到时才算（不到半秒）"""
        q = self.V.get(key) or self.extra.get(key)
        if q is None:
            import gamectx
            reach = self._after_reach(*key)                        # “立直时切哪张”：退回宣言之前剥离，再接上宣言
            with _lock, _node_errors():
                q = load().strip(self.prep, [{'round': key[0], 'event': key[1] - reach, **self.opts}], self.tmp)[0]
                if not q['all']:
                    raise UserError(T('剥离要素后的局面不合法，这一手没法拆解。'))
                for j in q['all']:
                    if reach:
                        j['ev'].append({'type': 'reach', 'actor': j['id']})
                    j['prefix'] = gamectx.for_case(self.P, key[0], j)
                self.extra[key] = q
        return q

    # ---------- 牌谱记录 ----------
    def _restore(self, text, seat, saved):
        """从牌谱记录打开：牌桌和局面重新算（很快），AI 的评估和要素表用存着的；当时没算完的接着算"""
        at = lambda k: tuple(map(int, k.split(',')))
        self.id, self.made, self.trace = saved['id'], saved['time'], saved['trace']
        self.answers = {at(k): v for k, v in saved['answers'].items()}
        with _lock:
            run = load()                                           # 看以前的结果用不到 AI，一个都没有也能打开
            self._read(run, text, seat)
            self.D = saved['decisions']
            self._variants(run)
        now = {e['id']: e for e in models.scan()}
        self.ais = [{**now.get(e['id'], e), 'bot': e.get('bot'), **({'east': bool(e.get('east', self.east))} if e.get('kind') == 'miai' else {})} for e in saved['ais']]
        self.names, self.engines = saved['names'], [None] * len(self.ais)
        usable = [e['id'] in now and not now[e['id']]['problem'] for e in self.ais]
        self.decisions = {(d['round'], d['event']): d for d in self.D}
        tables = {at(k): v for k, v in saved['tables'].items()}
        self.T, self.factors = {}, {}
        for k, q in self.V.items():                                # 能拆的要素变了（后来修正过拆法）的，那个 AI 还在就重算，不在就留着当时的结果
            other = lambda t: isinstance(t, dict) and {*t['shapley'], *t.get('skipped', [])} != set(q['F'])
            row = tables.get(k) or [PENDING] * len(self.ais)
            self.T[k] = [(PENDING if usable[n] else GONE) if t in UNREADY else PENDING if usable[n] and other(t) else t for n, t in enumerate(row)]
            if isinstance(self.T[k][0], dict):
                self.factors[k] = {**{x: v for x, v in q.items() if x != 'all'}, **self.T[k][0]}
        self.M = {at(k): [x if isinstance(x, dict) else PENDING for x in v] for k, v in saved.get('scores', {}).items()}     # 以前存的没有这一项，要看时再算
        self.S = {(r, e, tuple(a), tuple(b)): v for r, e, a, b, v in saved.get('safe', [])}                                  # 同上
        self._queue = [(k, n) for n in range(len(self.ais)) for k in self.V if self.T[k][n] == PENDING]

    def save(self, force=False):
        """存进牌谱记录。后台每算完一项都会叫它，隔几秒才真的写一次"""
        if not self.remember:
            return
        with self._saving:
            if not force and time.monotonic() - self._saved_at < SAVE_EVERY:
                return
            o = self.overview()
            keep = ('id', 'sha256', 'kind', 'file', 'dll', 'name', 'note', 'default', 'bot', 'east', 'players')
            with self._mx:
                tables = {f'{r},{e}': [PENDING if x == FAILED else x for x in t] for (r, e), t in self.T.items()}      # 没算成的，下次打开再算
                scores = {f'{r},{e}': [x if isinstance(x, dict) else None for x in m] for (r, e), m in self.M.items() if any(isinstance(x, dict) for x in m)}
            left, answers = sum(x == PENDING for t in tables.values() for x in t), {k: list(v) for k, v in list(self.answers.items())}
            end = self.R[-1]['end']['scores']
            east = lambda i: (self.seat + i) % self.players       # 同分时，开局坐得靠前的名次在前
            try:
                history.save(self.id, {
                    'time': self.made, 'seat': self.seat, 'names': self.record_names(), 'rounds': len(self.R), 'score': end[0],
                    'place': 1 + sum((-end[i], east(i)) < (-end[0], east(0)) for i in range(1, self.players)), 'players': self.players,
                    'total': o['total'], 'same': o['same'], 'ais': [a['short'] for a in o['ais']], 'left': left, 'asked': sum(map(len, answers.values())),
                }, {
                    'id': self.id, 'time': self.made, 'seat': self.seat, 'record': self.record(), 'names': self.names, 'opts': self.opts,
                    'ais': [{k: e.get(k) for k in keep} for e in self.ais], 'decisions': self.D, 'tables': tables, 'scores': scores, 'safe': [[*k, v] for k, v in list(self.S.items())],
                    'answers': {f'{r},{e}': v for (r, e), v in answers.items()}, 'trace': frozen(self.trace),
                })
            except Exception as e:                                # 磁盘满了之类：不影响正在看的分析
                self.trace.append({'步骤': T('没能存进牌谱记录'), '原因': str(e) or type(e).__name__})
                self.remember = False
            self._saved_at = time.monotonic()

    def record_names(self):
        return parse_record(self.record())['names']

    def _engine(self, n):
        """第 n 个 AI 的推理对象。回看时用到了才载入"""
        import weights
        if self.engines[n] is None or getattr(self.engines[n], '_closed', False):
            self.engines[n] = None
            if not os.path.exists(self.ais[n]['file']):
                raise NoLongerHere(T('现在找不到当时用的 AI：{ai}。已有的结果照常能看，但没法再重跑。', ai=self.names[n]))
            try:
                self.engines[n] = models.engine(self.ais[n])
            except (weights.WeightError, weights.EngineError) as e:
                raise _engine_error(e) from None
        return self.engines[n]

    # ---------- 要素表（后台） ----------
    def _unit(self, key, n):
        """算一手、一个 AI：全部选择的评分表，攻防难局另有默认两边的要素表。出什么错都记下来接着算别的，不能让后台停住"""
        hard, m, t = key in self.V, None, None
        try:
            run, q = load(), self._case(key)
            Q = run.scores(q['all'], self._engine(n))
            m, t = run.matrix(Q, self._decision(*key)['q']), run.factor_table(q, Q) if hard else None
        except Exception as e:
            m = t = GONE if isinstance(e, NoLongerHere) else FAILED
            self.trace.append({'步骤': T('{ai} 拆解失败', ai=self.names[n]), '原因': _engine_error(e).args[0]})
        with self._mx:
            self.M.setdefault(key, [PENDING] * len(self.ais))[n] = m
            if hard and self.T[key][n] == PENDING:                # 只是补评分表的（以前的记录），已有的要素表不动
                self.T[key][n] = t
            if hard and n == 0 and isinstance(t, dict):
                self.factors[key] = {**{k: v for k, v in q.items() if k != 'all'}, **t}
            self._mx.notify_all()

    # ---------- 这张牌的危险 ----------
    def _hot(self, key, a, b):
        """危险的那一边、主 AI 最想打的那张牌；两边危险度差不多，或那边最想做的是立直，就没有"""
        gap, q = self._gap(key, a, b), self.decisions[key]['q']
        top = max((a if gap >= 0 else b), key=lambda x: q.get(x, -math.inf))
        return top if abs(gap) >= 3 and top != 'reach' else None

    def measure(self, items):
        """“这张牌如果是对方的现物，合计会变成多少”（对方：立直家；没有人立直时是副露三组以上的那家），用来看拦住它的是不是危险。只用主 AI。items：[(手, a, b)]，一起算更快。
        它不进要素表：和别的要素放在一起比，它也会像立直一样几乎总排第一"""
        import gamectx
        run = load()
        with self._measuring:                                      # 同一手不重复算；推理时不占 _lock，慢的 AI 算着的时候翻页不会卡住
            todo = []
            for key, a, b in items:
                tile = self._hot(key, a, b)
                if tile and (*key, tuple(a), tuple(b)) not in self.S:
                    todo.append((key, a, b, tile, self._after_reach(*key)))
            if not todo:
                return
            main = self._engine(0)
            with self.step(T('{ai} 试算：危险的那张如果是现物', ai=self.names[0])) as s:
                with _lock, _node_errors():
                    found = run.safer(self.prep, [{'round': k[0], 'event': k[1] - reach, 'tile': tile, 'keep': b if tile in a else a} for k, a, b, tile, reach in todo], self.tmp)
                js, pairs = [], []
                for (key, a, b, _, reach), x in zip(todo, found):
                    for j in x['all']:
                        if reach:
                            j['ev'].append({'type': 'reach', 'actor': j['id']})
                        j['prefix'] = gamectx.for_case(self.P, key[0], j)
                        js.append(j)
                        pairs.append((a, b))
                values, done = iter(run.balance(js, pairs, main)[0] if js else []), 0
                for (key, a, b, tile, _), x in zip(todo, found):
                    v = [float(next(values)) for _ in x['all']]
                    good = [y for y in v if math.isfinite(y)]
                    done += bool(good)
                    self.S[(*key, tuple(a), tuple(b))] = {'tile': tile, 'who': x['who'], 'total': sum(good) / len(good), 'n': len(good)} if good else None
                s['说明'] = T('{n} 手，共 {m} 种换法；{k} 手牌河里没有能换的牌，或本来就是现物', n=done, m=len(js), k=len(todo) - done)

    def _measure_hard(self, keys):
        """难局默认的两边。算不成只是少一句说明，不能连累要素表"""
        try:
            self.measure([(k, self.V[k]['a'], self.V[k]['b']) for k in keys])
        except Exception as e:
            self.trace.append({'步骤': T('{ai} 试算：危险的那张如果是现物', ai=self.names[0]), '失败': _engine_error(e).args[0]})

    def safe(self, round_, event, a=None, b=None):
        """界面打开一手时来要：难局导入时已经算好，自选的两边和以前的记录在这里补算"""
        key, d = (round_, event), self._decision(round_, event)
        if a is None:
            if key not in self.V:
                return {'safe': None}
            a, b = self.V[key]['a'], self.V[key]['b']
        elif a not in d['q'] or b not in d['q'] or a == b:
            raise UserError(T('要比较的两边必须是这一手能做的选择。'))
        else:
            a, b = [a], [b]
        try:
            self.measure([(key, a, b)])
        except NoLongerHere:                                       # 回看时那个 AI 已经不在了：只是少一句说明，不用报错
            return {'safe': None}
        except Exception as e:
            raise _engine_error(e) from None
        self.save()
        return {'safe': self.S.get((*key, tuple(a), tuple(b)))}

    def retry(self, round_, event):
        """使用者要把没算成的再算一次"""
        key = (round_, event)
        self._decision(*key)
        with self._mx:
            for row in (self.M.get(key), self.T.get(key)):
                for n, x in enumerate(row or []):
                    if x == FAILED:
                        row[n] = PENDING
                        if (key, n) not in self._queue:
                            self._queue.append((key, n))
        self.first(key)
        self.resume()
        return {'ok': True}

    def pause(self):
        """使用者去看别的分析了：算完手上这一项就停，免得几份分析抢 CPU"""
        with self._mx:
            self._paused = True

    def resume(self):
        with self._mx:
            self._paused = False
            if self._queue and not self._running and not self._closed:
                self._running = True
                threading.Thread(target=self._work, daemon=True).start()

    def _next(self):
        """后台要算的下一项；没有了、暂停了、关闭了返回 None，后台线程就此结束"""
        with self._mx:
            if self._closed or self._paused or not self._queue:
                self._busy, self._running = None, False
                self._mx.notify_all()
                return None
            self._busy = self._queue.pop(0)
            return self._busy

    def _work(self):
        while unit := self._next():
            self.save()
            key, n = unit
            with self.step(T('后台：{ai} 拆解 {round} 事件{n}', ai=self.names[n], round=T(self.P['rounds'][key[0]]['name']), n=key[1])) as s:
                self._unit(key, n)
                s['说明'] = self._said(key, n)
            if n == 0 and key in self.V and not self._closed:
                self._measure_hard([key])
        if not self._closed:                                      # 关闭时由 close() 存
            self.save(force=True)

    def _said(self, key, n):
        if not isinstance(self.M[key][n], dict):
            return T('没有算成，原因见上一条')
        if key in self.V and self.T[key][n] is None:
            return T('做不了：剥离要素后，这一手已经做不了要比较的动作')
        import mortal_net
        m, e = len(self._case(key)['all']), self.engines[n]
        if self.players == 3:
            return T('{m} 种条件组合，各按 {n} 种等价写法评估', m=m, n=4 if e is None else len(mortal_net.swaps_for(e)))
        once = e is not None and len(mortal_net.swaps_for(e)) != 6
        return T('{m} 种条件组合；这个 AI 换花色结果不变，各评估 1 次', m=m) if once else T('{m} 种条件组合，各按 6 种花色排列评估', m=m)

    def first(self, key):
        """使用者正在看的那一手先算"""
        with self._mx:
            mine = [u for u in self._queue if u[0] == key]
            if mine:
                self._queue = mine + [u for u in self._queue if u[0] != key]

    def wait(self, timeout=None):
        """等后台的要素表都算完（测试和导出用）"""
        end = time.monotonic() + (timeout or 1e9)
        self.resume()
        with self._mx:
            while (self._queue or self._busy) and not self._closed:
                if not self._mx.wait(max(0.01, min(1, end - time.monotonic()))) and time.monotonic() > end:
                    return False
        return True

    def factor_status(self):
        """各手要素表的进度，界面轮询"""
        with self._mx:
            hands = {f'{r},{e}': {'state': self._state(self.T[(r, e)][0]), 'total': (self.factors.get((r, e)) or {}).get('total'),
                                  'ais': [self._state(x) for x in self.T[(r, e)]]} for r, e in self.V}
            busy = self._busy
            left = sum(x == PENDING for row in self.T.values() for x in row)      # 使用者自选的手不算在内，那边另外等
        return {'left': left, 'total': len(self.V) * len(self.ais), 'hands': hands,
                'working': None if busy is None else T('{ai} 正在拆解 {round}', ai=self.names[busy[1]], round=T(self.P['rounds'][busy[0][0]]['name']))}

    @staticmethod
    def _state(x):
        return x if x in UNREADY else 'none' if x is None else 'ready'

    def record(self):
        with open(os.path.join(self.tmp, 'record.json'), encoding='utf-8') as h:
            return h.read()

    def close(self):
        with self._mx:
            done, self._closed = self._closed, True
            self._mx.notify_all()
        if not done:
            self.save(force=True)
            with self._mx:
                self._mx.wait_for(lambda: not self._running, 1)       # 手上那一项还在读写临时文件，等它一下；等不到的，下次启动时清理（sweep）
        self._dir.cleanup()

    def unload(self):
        """没在算的话放掉对 AI 的引用，再用到时重新载入。返回还在用的"""
        with self._mx:
            if self._running or not self._paused:
                return [e for e in self.engines if e is not None]
            self.engines = [None] * len(self.ais)
            return []

    def step(self, title, **data):
        return _Step(self.trace, title, data)

    # ---------- 整局概览 ----------
    def overview(self):
        hands, multi = [], len(self.ais) > 1
        for d in self.D:
            r = self.P['rounds'][d['round']]
            key = (d['round'], d['event'])
            f = self.factors.get(key)
            if f is None and key in self.V and self.T[key][0] in UNREADY:
                f = {'total': None, 'why': self.V[key]['why'], self.T[key][0]: True}   # 先标成攻防难局，算好后再填数
            step = self.step_of(d['round'], d['event'])
            end = self.R[d['round']]['end']
            hands.append({
                'round': d['round'], 'event': d['event'], 'name': r['name'],
                'turn': self.turn(d['round'], d['event']), 'step': step, 'after_reach': self._after_reach(d['round'], d['event']),
                'score': self.R[d['round']]['steps'][step]['seats'][0]['score'],
                'dealin': end.get('dealin') == 0 and end.get('dealinStep') == step + 1,     # 这一手打出的牌被荣和
                'actual': self._act(d['actual']), 'best': self._act(d['best']), 'same': d['actual'] == d['best'],
                'p_actual': d['p_actual'], 'p_best': d['p_best'], 'gap': d['gap'],
                'mistake': self.is_mistake(d), 'factors': None if f is None else {'total': f['total'], 'why': f['why'], **{k: True for k in UNREADY if f.get(k)},
                                                                                    'attack_defense': abs(self._gap(key, self.V[key]['a'], self.V[key]['b'])) >= 3},
                **({'bests': [None if x is None else self._act(x['best']) for x in d['by']],
                    'split': len({x['best'] for x in d['by'] if x}) > 1} if multi else {}),
            })
        rounds = [{'name': x['name'], 'steps': len(x['steps']) + 1, 'start': x['start'][0], 'end': x['end']['scores'][0], 'delta': x['end']['delta'][0],
                   'type': x['end']['type'], 'win': [w['who'] for w in x['end'].get('win', [])], 'tsumo': any(w['tsumo'] for w in x['end'].get('win', [])),
                   'dealin': x['end'].get('dealin')} for x in self.R]
        return {'id': self.id, 'seat': self.seat, 'time': self.made, 'players': self.players, 'hands': hands, 'rounds': rounds, 'east': self.east,
                'same': sum(h['same'] for h in hands), 'total': len(hands),
                'thresholds': {'best': MISTAKE_BEST, 'actual': MISTAKE_ACTUAL}, 'opts': self.opts,
                'ais': [{'name': n, 'short': e['name'], 'kind': e['kind'], 'id': e['id'], 'east': bool(e.get('east')), **({'bot': e.get('bot')} if e['kind'] == 'miai' else {})} for n, e in zip(self.names, self.ais)],
                'factors_left': self.factor_status()['left']}

    def replay(self, round_):
        """某一局的逐步牌桌：steps[i] 是第 i 条事件之后的样子，最后另有 end（局结果）"""
        if not 0 <= round_ < len(self.R):
            raise UserError(T('没有这一局。'))
        return self.R[round_]

    def step_of(self, round_, event):
        """Mortal 的决策（按 mjai 事件编号）对应回放的第几步。“立直时切哪张”和“要不要立直”是同一步"""
        at = event - 1 if self._after_reach(round_, event) else event
        return next(i for i, x in enumerate(self.P['rounds'][round_]['map']) if x >= at)

    def turn(self, round_, event):
        r = self.P['rounds'][round_]
        return 1 + sum(e['type'] == 'dahai' and e['actor'] == r['id'] for e in r['ev'][:event + 1])

    @functools.cached_property
    def tenhou(self):
        return json.loads(self.record()).get('site') == 'tenhou'

    @functools.cached_property
    def east(self):
        """是不是东风战。除了 Miai（可以告诉它），日麻 AI 都把对局当成半庄，接近终局的几局判断会有偏差，界面要提醒。

        脚本 0.4.0 起会记下对局类型（四人 1 东风 2 半庄，三人 11 东风 12 半庄）；以前存的从最后一局推断：东 4 局就结束、或南 1～3 局有人到 30000 点就结束，又没有人被飞。
        三人是东 3 局、南 1～2 局有人到 40000 点。拿不准的不说"""
        mode = json.loads(self.record()).get('mode')
        if mode in (1, 2, 11, 12):
            return mode in (1, 11)
        last, scores = self.R[-1]['round'], self.R[-1]['end']['scores']
        if self.players == 3:
            return min(scores) >= 0 and max(scores) >= 40000 and last in ('东3局', '南1局', '南2局')
        return min(scores) >= 0 and (last == '东4局' or last in ('南1局', '南2局', '南3局') and max(scores) >= 30000)

    @staticmethod
    def is_mistake(d):
        return d['p_best'] > MISTAKE_BEST and d['p_actual'] < MISTAKE_ACTUAL and d['actual'] != d['best']

    @staticmethod
    def _act(i):
        return load().ACT[i]

    # ---------- 某一手 ----------
    def _decision(self, round_, event):
        d = self.decisions.get((round_, event))
        if d is None:
            raise UserError(T('这一手不存在，或当时没有选择的余地。'))
        return d

    def _after_reach(self, round_, event):
        """宣布立直之后“切哪张”的选择。牌桌要退回宣言之前一步才能正确显示"""
        r = self.P['rounds'][round_]
        e = r['ev'][event]
        return e['type'] == 'reach' and e['actor'] == r['id']

    def detail(self, round_, event):
        key = (round_, event)
        d = self._decision(round_, event)
        if key not in self._details:
            run = load()
            at = event - 1 if self._after_reach(round_, event) else event
            with _lock, _node_errors():
                f1, f2 = os.path.join(self.tmp, 'q.json'), os.path.join(self.tmp, 't.json')
                run.dump(f1, [{'round': round_, 'event': at, **self.opts}])
                run.node('table', self.prep, f1, f2)
                table = run.loadj(f2)[0]
            self._details[key] = table
        table, (tiles, riichi, opened) = self._details[key], self._info(key)
        red = {'5mr': '5m', '5pr': '5p', '5sr': '5s'}
        views = d.get('by') or [d]
        probs = [None if v is None else _softmax(v['q']) for v in views]
        acts = sorted(set().union(*(v['q'] for v in views if v)), key=lambda k: (-probs[0].get(k, 0), -max((p or {}).get(k, 0) for p in probs)))
        candidates = [{'act': k, 'q': d['q'].get(k), 'p': probs[0].get(k, 0), 'calc': tiles.get(red.get(k, k)),
                       **({'by': [None if p is None else p.get(k, 0) for p in probs], 'raw': [None if v is None else v['q'].get(k) for v in views],
                           'rank': [None if p is None else 1 + sum(x > p.get(k, 0) for x in p.values()) for p in probs]} if len(views) > 1 else {})}
                      for k in acts]
        if key in self.V:
            self.first(key)
        return {
            'round': round_, 'event': event, 'name': self.P['rounds'][round_]['name'], 'turn': self.turn(round_, event), 'table': table, 'players': self.players,
            'actual': self._act(d['actual']), 'best': self._act(d['best']), 'gap': d['gap'],
            'p_actual': d['p_actual'], 'p_best': d['p_best'], 'mistake': self.is_mistake(d),
            'after_reach': self._after_reach(round_, event), 'riichi': riichi, 'threat': opened, 'east': self.east and not self.ais[0].get('east'), 'short': self.opts['east'],
            'candidates': candidates, 'factors': self._factor_table(key),
            'answers': list(self.answers.get(key, [])),
            **({'ais': [{'name': n, 'best': None if v is None else self._act(v['best']), 'p_actual': None if v is None else v['p_actual'],
                         'p_best': None if v is None else v['p_best']} for n, v in zip(self.names, views)]} if len(views) > 1 else {}),
        }

    def _info(self, key):
        """这一手每张牌切掉之后的向听、进张、危险度；有没有别家立直；没有人立直时，危险度是对副露三组以上的哪几家算的"""
        info = self.P['rounds'][key[0]]['info'].get(str(key[1] - self._after_reach(*key))) or {}
        return info.get('tiles', {}), bool(info.get('riichi')), (info.get('open') or []) if self.opts['threat'] else []

    def _factor_table(self, key):
        """攻防难局默认比较的两边"""
        with self._mx:
            f, row = self.factors.get(key), list(self.T.get(key) or [])
        if f is None and (not row or row[0] not in UNREADY):
            return None
        q = self.V[key]
        return self._shape(key, q['a'], q['b'], q['why'], q, row)

    def compare(self, round_, event, a, b, wait=1.2):
        """使用者自选的两个选择 → 要素表，写法同 detail()['factors']。轮到自己选的任何一手都可以。
        没评估过的手排到后台最前面；最多等 wait 秒，还没好就先返回 pending，界面接着来问"""
        key, d = (round_, event), self._decision(round_, event)
        if a not in d['q'] or b not in d['q']:
            raise UserError(T('要比较的两边必须是这一手能做的选择。'))
        if a == b:
            raise UserError(T('要比较的两边不能相同。'))
        case = self._case(key)
        F, run = case['F'], load()
        with self._mx:
            row = self.M.setdefault(key, [PENDING] * len(self.ais))
            for n, m in enumerate(row):
                if isinstance(m, dict) and (len(m['mean']) != 1 << len(F) or not {a, b} <= set(m['acts'])):      # 版本变过，存着的对不上了
                    row[n] = PENDING
            self._queue += [(key, n) for n, m in enumerate(row) if m == PENDING and (key, n) not in self._queue and self._busy != (key, n)]
        self.first(key)
        self.resume()
        with self._mx:
            self._mx.wait_for(lambda: row[0] != PENDING or self._closed, wait)
            row = list(row)
        tables = [run.pair_table(m, a, b, F) if isinstance(m, dict) else m for m in row]
        if tables[0] is None:
            raise UserError(T('做不了：剥离要素后，这一手已经做不了要比较的动作'))
        return self._shape(key, [a], [b], '自选', case, tables)

    def _gap(self, key, a, b):
        """两边危险度差多少，正数是 a 更危险。没有人在进攻（立直，或副露三组以上）、或在选吃碰时，没有“进攻/防守”可言，算 0"""
        tiles, riichi, opened = self._info(key)
        red = {'5mr': '5m', '5pr': '5p', '5sr': '5s'}
        if not (riichi or opened) or any(x != 'reach' and red.get(x, x) not in tiles for x in (*a, *b)):
            return 0
        danger = lambda side: max(99 if x == 'reach' else tiles[red.get(x, x)].get('danger', 0) for x in side)
        return danger(a) - danger(b)

    def _shape(self, key, a, b, why, case, tables):
        """各 AI 的要素表（或 PENDING / GONE / FAILED / None）→ 给界面和 LLM 的写法。正数支持 a，负数支持 b。case：这一手剥离的结果（run.strip）。
        列哪几项以主 AI 的表为准：它有可能比 case['F'] 少几项（run.table 的 skipped）"""
        main = tables[0] if isinstance(tables[0], dict) else {}
        names = list(main.get('shapley') or case['F'])
        skipped = [x for x in dict.fromkeys([*case.get('skipped', []), *main.get('skipped', [])]) if x not in names]
        turn = case.get('turn') if '巡目' in names else None
        d, gap = self.decisions[key], self._gap(key, a, b)
        views = [None if v is None else _softmax(v['q']) for v in d.get('by') or [d]]
        cold = [{'side': s, 'ais': [n for n, p in enumerate(views) if p and max(p.get(x, 0) for x in side) < COLD]} for s, side in (('a', a), ('b', b))]
        out = {'a': a, 'b': b, 'why': why, 'attack_defense': abs(gap) >= 3, 'attack': 'a' if gap >= 0 else 'b',      # 两边危险度差不多时，叫“进攻/防守”“攻防难局”会误导，界面只写牌名
               'cold': [x for x in cold if x['ais']], **({'skipped': skipped} if skipped else {}), **({'turn': turn} if turn else {})}
        f = tables[0]
        if f in UNREADY:
            return {f: True, **out}
        # solo：各种组合平均下来不明显，但其余不变、只去掉它这一项时变化明显。实测难局里约三成有这种，不说出来就和“只去掉它”的数字自相矛盾
        rows = lambda values: sorted(({'name': k, 'value': v, 'single': f['single'][k], 'clear': abs(v) >= CLEAR, **({'solo': True} if abs(v) < CLEAR <= abs(f['single'][k]) else {})}
                                      for k, v in values.items()), key=lambda x: -abs(x['value']))
        # given：另一种看法，把别家立直当作前提，只比较其余要素。两种都给，界面按设置取一种（premise()）
        given = [load().given(t['combos'], list(t['shapley'])) if isinstance(t, dict) else None for t in tables]
        by = None
        if len(self.ais) > 1:
            by = []
            for n, (name, t) in enumerate(zip(self.names, tables)):
                v = d['by'][n]
                best = None if v is None else self._act(v['best'])
                one = {'name': name, 'state': self._state(t), 'best': best,
                       'prefers': None if best is None else 'a' if best in a else 'b' if best in b else 'other'}
                if isinstance(t, dict):
                    one.update(base=t['base'], total=t['total'], noise=t['noise'], items={k: t['shapley'][k] for k in names if k in t['shapley']}, single=t['single'])
                by.append(one)
        return {
            **out, 'base': f['base'], 'total': f['total'], 'noise': f['noise'], 'clear': CLEAR, 'items': rows(f['shapley']),
            'combos': [{'removed': [n for t, n in enumerate(names) if s >> t & 1], 'value': v} for s, v in enumerate(f['combos'])],
            **({'by': by} if by else {}),
            **({'safe': self.S.get((*key, tuple(a), tuple(b)), PENDING)} if self._hot(key, a, b) else {}),       # pending：界面再来要一次（safe()）
            **({'given': {
                'riichi': [{'name': k, 'single': f['single'][k]} for k in names if k not in given[0]['shapley']], 'without': given[0]['without'],
                'base': given[0]['base'], 'items': rows(given[0]['shapley']),
                **({'by': [{**x, **({} if g is None else {'base': g['base'], 'items': g['shapley'], 'without': g['without']})} for x, g in zip(by, given)]} if by else {}),
            }} if given[0] else {}),
        }

    # ---------- 改条件重跑 ----------
    def whatif(self, round_, event, a, b, cases, by_llm=False):
        """cases: [{name, edits}]，edits 的写法见 prototype/lib/edits.js"""
        d, reach = self._decision(round_, event), self._after_reach(round_, event)       # “立直时切哪张”：在宣言之前改，再接上宣言
        for side in (a, b):
            if not isinstance(side, list) or not side or any(x not in d['q'] for x in side):
                raise UserError(T('要比较的两边必须是这一手能做的选择。'))
        if set(a) & set(b):
            raise UserError(T('要比较的两边不能相同。'))
        if not isinstance(cases, list) or not 1 <= len(cases) <= 20 or not all(isinstance(c, dict) for c in cases):
            raise UserError(T('一次可以改 1 到 20 种条件。'))
        run, main = load(), self._engine(0)
        import gamectx
        with _lock, self.step(T('改条件重跑（LLM 设计）') if by_llm else T('改条件重跑（手动）'), 局面=T('{round} 事件{n}', round=T(self.P['rounds'][round_]['name']), n=event),
                               AI=self.names[0], 比较={'正': a, '负': b}, 改动=_shown(cases)) as s:
            with _node_errors():
                result = run.whatif(self.prep, {**self.opts, 'round': round_, 'event': event - reach, 'reach': reach, 'a': a, 'b': b, 'cases': cases}, self.tmp, main,
                                    context=lambda j: gamectx.for_case(self.P, round_, j))
                for c, given in zip(result['cases'], cases):
                    c['name'] = given.get('name')             # 经过 Node 会变成普通文字，换回能翻译的
                    if 'error' in c:
                        c['error'] = from_engine(c['error'])
                s['结果'] = result
        return result


def premise(f):
    """要素表换成“别家立直当作前提”的看法。没人立直时原样。界面里的 factorsOf() 做的是同一件事"""
    return {**f, **f['given']} if f and f.get('given') else f


def with_threshold(f, noise_clear=False):
    """按开关把“明显”门槛提高到 max(CLEAR, 2*noise)（保护冷门选择和 Miai 等高尺度 AI 不把花色波动当成原因）。"""
    if not f or not noise_clear or 'noise' not in f:
        return f
    thr = max(f.get('clear', CLEAR), round(2 * float(f['noise']), 2))
    if thr <= f.get('clear', CLEAR):
        return f
    relabel = lambda items: [{**x, 'clear': abs(x['value']) >= thr, **({'solo': True} if abs(x['value']) < thr <= abs(x['single']) else {'solo': False})} for x in items]
    clean = lambda items: [{k: v for k, v in x.items() if k != 'solo' or v} for x in relabel(items)]
    out = {**f, 'clear': thr, 'items': clean(f['items'])}
    if f.get('given'):
        out['given'] = {**f['given'], 'items': clean(f['given']['items'])}
    return out


def _softmax(q):
    top = max(q.values())
    w = {k: math.exp(v - top) for k, v in q.items()}
    total = sum(w.values())
    return {k: v / total for k, v in w.items()}


def _shown(x):
    """改动里的座位名和要素名是内部写法，记进过程记录时换成能翻译的"""
    if isinstance(x, dict):
        return {k: T(v) if k == 'who' and isinstance(v, str) else [T(str(n)) for n in v] if k == 'names' and isinstance(v, list) else _shown(v) for k, v in x.items()}
    return [_shown(v) for v in x] if isinstance(x, list) else x


class _Step:
    """过程记录里的一步：开始时间、耗时、内容；失败也要留下"""
    def __init__(self, trace, title, data):
        self.row = {'步骤': title, '时间': time.strftime('%H:%M:%S'), **data}
        trace.append(self.row)

    def __enter__(self):
        self.t = time.perf_counter()
        return self.row

    def __exit__(self, kind, error, _):
        self.row['耗时秒'] = round(time.perf_counter() - self.t, 2)
        if error is not None:
            self.row['失败'] = error.args[0] if isinstance(error, UserError) and error.args else str(error)
        return False


def sweep():
    """清掉以前意外退出时留在系统临时文件夹里的分析（里面有牌谱原文）。名字里有编号的看那个程序还在不在；更早的版本没有编号，超过一天的就清"""
    for f in Path(tempfile.gettempdir()).glob('nazekiru-*'):
        try:
            hit = re.match(r'nazekiru-(\d+)-', f.name)
            if f.is_dir() and (not local.alive(int(hit[1])) if hit else time.time() - f.stat().st_mtime > 86400):
                shutil.rmtree(f, ignore_errors=True)
        except OSError:
            pass
