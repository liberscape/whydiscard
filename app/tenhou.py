"""天凤牌谱 → 软件内部的紧凑格式（和雀魂脚本存下的一样，记号说明在 prototype/lib/majsoul.js 顶部），之后的步骤不用分两套。

认得三种来源：
- mjlog：天凤自己的 XML，Windows 版存下的 .mjlog 是它的 gzip 压缩（界面先解压）；用链接导入时取的也是它
- tenhou.net/6 的 JSON：编辑器里导出的，别的工具转出来的也常是这种
- 牌谱链接：点一次只取那一份，不批量。牌谱的著作权归天凤，不许再分发，所以仓库、安装包、测试里都不放真实的天凤牌谱

转出来的 JSON 比雀魂的多两项：site 是 'tenhou'（没有双倍役满），不许食断时有 kuitan: false。只影响算役和番，见 prototype/lib/score.js 的 ruleOf。
"""
import gzip
import http.client
import json
import re
import urllib.error
import urllib.request
import zlib
from urllib.parse import unquote

from . import net
from .i18n import T

LOG_ID = re.compile(r'(?<![0-9])\d{10}gm-[0-9a-f]{4}-\d{4,5}-x?[0-9a-f]{8,16}(?![0-9a-f])')
TIMEOUT, MAX_LOG = 20, 5 * 1024 ** 2
DRAWN = 60                                 # JSON 里的“摸切”
ABORT = {'yao9': 1, 'kaze4': 2, 'kan4': 3, 'reach4': 4, 'ron3': 5}                                # mjlog 的流局原因 → 雀魂的编号
ABORT_JSON = {'九種九牌': 1, '四風連打': 2, '四槓散了': 3, '四家立直': 4, '三家和了': 5}


class TenhouError(Exception):
    """能给使用者看的报错，参数是 i18n.T(…)"""


def looks_like(text):
    """是不是天凤牌谱的内容。只看开头和结构，不保证读得完"""
    return '<mjloggm' in text[:2000] or _json(text) is not None


def _json(text):
    if '#json=' in text[:200]:             # 编辑器的分享链接，牌谱写在链接里
        text = unquote(text.split('#json=', 1)[1])
    if not text.lstrip().startswith('{'):
        return None
    try:
        j = json.loads(text)
    except ValueError:
        return None
    return j if isinstance(j.get('log'), list) and 'format' not in j else None


def convert(text):
    """天凤牌谱的内容 → 紧凑格式的 JSON 文本"""
    j = _from_xml(text) if '<mjloggm' in text[:2000] else _from_json(_json(text))
    if not j['rounds']:
        raise TenhouError(T('牌谱里没有对局内容。'))
    return json.dumps(j, ensure_ascii=False)


def viewpoint(link):
    """链接里写的是从哪一家看（tw），一般就是使用者自己；没写就是 None"""
    m = re.search(r'[?&]tw=([0-3])\b', link)
    return int(m[1]) if m else None


def fetch(link):
    """按链接取一份牌谱的内容。发给天凤的只有牌谱编号；使用者直接贴了内容的，原样返回"""
    if looks_like(link):
        return link
    m = LOG_ID.search(link)
    if not m:
        raise TenhouError(T('这不是天凤牌谱的链接。链接里应当有 log=，后面是牌谱编号。'))
    req = urllib.request.Request('https://tenhou.net/0/log/?' + m[0], headers={'User-Agent': 'WhyDiscard'})
    try:
        with net.opener().open(req, timeout=TIMEOUT) as r:
            b = r.read(MAX_LOG + 1)
            if len(b) <= MAX_LOG and getattr(r, 'length', None):          # 说好的长度没收完：read(n) 不会自己报错
                raise http.client.IncompleteRead(b)
        if b[:2] == b'\x1f\x8b':
            b = gzip.decompress(b)
    except urllib.error.HTTPError as e:
        e.close()
        raise TenhouError(T('天凤没有给出这份牌谱（HTTP {code}）。请核对链接，或者过一会儿再试。', code=e.code)) from None
    except (EOFError, zlib.error, gzip.BadGzipFile):
        raise TenhouError(T('天凤没有给出这份牌谱。请核对链接，或者过一会儿再试。')) from None
    except (OSError, http.client.HTTPException):                      # 连不上、超时、证书不对、传到一半断了
        raise TenhouError(T('连不上天凤，没法取牌谱。请检查网络或代理，或者改用牌谱文件。')) from None
    text = b.decode('utf-8', 'replace')
    if len(b) > MAX_LOG or '<mjloggm' not in text[:2000]:
        raise TenhouError(T('天凤没有给出这份牌谱。请核对链接，或者过一会儿再试。'))
    return text


# ---------- 写出一局的记号 ----------
class _Round:
    def __init__(self, k, dealer, honba, kyotaku, scores, mark, hands):
        self.head = [k, dealer, honba, kyotaku, ','.join(map(str, scores)), mark]
        self.hands, self.dealer, self.marks = [list(h) for h in hands], dealer, [mark]
        self.out, self.fresh, self.started = [], False, False
        self.last = None                                           # 最近打出（或加杠、拔北）的：(座位, 牌)
        self.ura = ''

    def _put(self, token):
        """新翻的指示牌写在紧接着的记号后面：摸牌的写在 T 上表示摸之前就翻了，打牌的写在 D 上表示打完才看得到"""
        self.out.append(token)
        if self.fresh:
            self._flip()

    def _flip(self):
        self.out[-1] = re.sub(r'd(\d[mpsz])+$', '', self.out[-1]) + 'd' + ''.join(self.marks)
        self.fresh = False

    def dora(self, tile):
        self.marks.append(tile)
        self.fresh = True

    def draw(self, s, tile):
        if not self.started:                                       # 亲家的第一张算在配牌里
            self.hands[s].append(tile)
            self.started = True
        else:
            self._put(f'T{s}{tile}')

    def drop(self, s, tile, drawn, riichi):
        self._put(f'D{s}{tile}{"_" * drawn}{"*" * riichi}')
        self.last = s, tile

    def call(self, s, own, tile):
        """吃、碰、大明杠。own 是手里拿出来的几张"""
        kind = 2 if len(own) == 3 else 1 if len({_plain(x) for x in (*own, tile)}) == 1 else 0
        if self.fresh:                                             # 这种记号后面不能写指示牌，写在刚打出的那张后面
            self._flip()
        self.out.append(f'C{s}:{kind}:{"".join(own)}{tile}:{str(s) * len(own)}{self.last[0]}')

    def ankan(self, s, tiles):
        self._put(f'G{s}:3:{"".join(tiles)}')

    def kakan(self, s, tile):
        self._put(f'G{s}:2:{tile}')
        self.last = s, tile

    def kita(self, s, drawn):
        self._put(f'B{s}{"_" * drawn}')
        self.last = s, '4z'

    def win(self, wins, delta, final):
        """wins：[(座位, 是不是自摸, 牌)]"""
        self._end(f'H{_csv(delta)}>{_csv(final)}=' + '&'.join(f's{s}{"z" if own else "r"}{t}' for s, own, t in wins))

    def abort(self, why, s=0):
        self._end(f'L{why}@{s}')

    def washout(self, delta):
        self._end('W' + _csv(delta))

    def _end(self, token):
        if self.fresh and self.out:
            self._flip()
        self.out.append(token)

    def text(self):
        return ' '.join(['N' + '|'.join([*map(str, self.head), *(''.join(h) for h in self.hands)]), *self.out])


_csv = lambda xs: ','.join(map(str, xs))
_plain = lambda t: '5' + t[1] if t[0] == '0' else t


def _guard(n, read):
    """内容残缺时读到一半会冒出各种程序错误，换成说得清楚的话"""
    try:
        return read()
    except TenhouError:
        raise
    except Exception as e:
        raise TenhouError(T('第 {n} 局读不出来，内容可能不完整（{raw}）。请重新保存这份牌谱再试', n=n + 1, raw=type(e).__name__)) from None


def _wind(k, dealer, players):
    """局数编号 → 场风。三人的编号有两种写法：跳过每场的第 4 局，或连着数"""
    return k // (4 if k % 4 == dealer else players)


def _record(players, names, rounds, mode=None, uuid='', kuitan=True):
    names = [str(x) for x in names][:players]
    return {'format': 'majsoul-compact-3p-1' if players == 3 else 'majsoul-compact-1', 'site': 'tenhou', 'uuid': uuid, 'names': names + [''] * (players - len(names)), 'result': [],
            **({'mode': mode + 10 * (players == 3)} if mode else {}), **({} if kuitan else {'kuitan': False}), 'ura': [r.ura for r in rounds], 'rounds': [r.text() for r in rounds]}


# ---------- mjlog（XML） ----------
def _from_xml(text):
    tags = [(m[1], dict(re.findall(r'(\w+)="([^"]*)"', m[2]))) for m in re.finditer(r'<(\w+)([^<>]*)>', text)]
    names, kind, games = {}, None, []
    for tag, a in tags:
        if tag == 'GO' and kind is None:
            kind = int(a.get('type') or 0)
        elif tag == 'UN':
            for i in range(4):                                     # 断线重连的人会再出现一次，只写他自己
                if a.get(f'n{i}') and not names.get(i):
                    names[i] = unquote(a[f'n{i}'])
        elif tag == 'INIT':
            games.append([(tag, a)])
        elif games:
            games[-1].append((tag, a))
    kind = 9 if kind is None else kind                             # 没写的按四人南
    players = 3 if kind & 16 else 4
    rounds = [_guard(n, lambda: _xml_round(g, players, not kind & 2)) for n, g in enumerate(games)]
    return _record(players, [names.get(i, '') for i in range(players)], rounds, 2 if kind & 8 else 1, kuitan=not kind & 4)


def _xml_round(tags, players, red):
    def tile(i):
        i = int(i)
        k = i // 4
        return ('0' if red and i in (16, 52, 88) else str(k % 9 + 1)) + 'mpsz'[k // 9]
    ids = lambda s: [int(x) for x in s.split(',') if x]
    a = tags[0][1]
    k, honba, kyotaku, *_, mark = ids(a['seed'])
    dealer = int(a['oya'])
    r = _Round(_wind(k, dealer, players), dealer, honba, kyotaku, [100 * x for x in ids(a['ten'])[:players]], tile(mark), [[tile(x) for x in ids(a[f'hai{s}'])] for s in range(players)])
    drawn, riichi, wins, total = None, False, [], [0] * players                     # drawn：刚摸的那张的编号，鸣牌之后没有
    for tag, a in tags[1:]:
        m = re.fullmatch(r'([TUVWDEFG])(\d+)', tag)
        if m and m[1] in 'TUVW':
            drawn = int(m[2])
            r.draw('TUVW'.index(m[1]), tile(drawn))
        elif m:
            r.drop('DEFG'.index(m[1]), tile(m[2]), int(m[2]) == drawn, riichi)
            drawn, riichi = None, False
        elif tag == 'REACH':
            riichi = riichi or a['step'] == '1'
        elif tag == 'DORA':
            r.dora(tile(a['hai']))
        elif tag == 'N':
            _xml_call(r, int(a['who']), int(a['m']), tile, drawn)
            drawn = None
        elif tag == 'AGARI':
            sc, s = ids(a['sc']), int(a['who'])
            total = [x + 100 * sc[2 * i + 1] for i, x in enumerate(total)]
            wins.append((s, s == int(a['fromWho']), tile(a['machi'])))
            final = [100 * (sc[2 * i] + sc[2 * i + 1]) for i in range(players)]     # 两家荣和时，后一家的开头已经加上了前一家的
            r.ura = max(r.ura, ''.join(tile(x) for x in ids(a.get('doraHaiUra', ''))), key=len)
        elif tag == 'RYUUKYOKU':
            why = ABORT.get(a.get('type'))
            if why:
                r.abort(why, next((s for s in range(players) if a.get(f'hai{s}')), 0))
            else:
                sc = ids(a['sc'])
                r.washout([100 * sc[2 * i + 1] for i in range(players)])
    if wins:
        r.win(wins, total, final)
    return r


def _xml_call(r, s, m, tile, drawn):
    """副露的编码 m：低位说明是哪一种，高位是哪几张"""
    if m & 4:                                                      # 吃
        t = m >> 10 & 63
        k, at = divmod(t, 3)
        base = 4 * (k // 7 * 9 + k % 7)
        x = [base + 4 * i + (m >> 3 + 2 * i & 3) for i in range(3)]
        r.call(s, [tile(y) for i, y in enumerate(x) if i != at], tile(x[at]))
    elif m & 24:                                                   # 碰、加杠
        k, at = divmod(m >> 9 & 127, 3)
        left = 4 * k + (m >> 5 & 3)
        if m & 8:
            x = [y for y in range(4 * k, 4 * k + 4) if y != left]
            r.call(s, [tile(y) for i, y in enumerate(x) if i != at], tile(x[at]))
        else:
            r.kakan(s, tile(left))
    elif m & 32:
        r.kita(s, m >> 8 == drawn)
    else:
        t = m >> 8 & 255
        x = range(t // 4 * 4, t // 4 * 4 + 4)
        if m & 3:
            r.call(s, [tile(y) for y in x if y != t], tile(t))
        else:
            r.ankan(s, [tile(y) for y in x])


# ---------- tenhou.net/6 的 JSON ----------
def _from_json(j):
    log, rule, names = j['log'], j.get('rule'), j.get('name')
    shown = str(rule.get('disp', '')) if isinstance(rule, dict) else ''
    names = names if isinstance(names, list) else []
    native = re.match('三?[般上特鳳][東南]', shown)                  # 天凤自己的写法，如“般南喰赤”；别的工具转出来的不这么写，看不出能不能食断
    players = 3 if log and all(isinstance(g, list) and len(g) > 13 and not g[13] for g in log) else 4       # 第 4 家没有配牌
    skip = players == 4 or not any(_guard(n, lambda: g[0][0]) % 4 == 3 for n, g in enumerate(log))           # 三人的局数编号有没有跳过每场的第 4 局
    rounds = [_guard(n, lambda: _json_round(g, players, 4 if skip else 3)) for n, g in enumerate(log)]
    return _record(players, names, rounds, 2 if '南' in shown else 1 if '東' in shown else None, str(j.get('ref') or ''),
                   kuitan=not native or '喰' in shown)


def _code(c):
    """两位数的牌：十位是花色，5x 是赤5"""
    c = int(c)
    if not (11 <= c <= 47 and c % 10 or 51 <= c <= 53):
        raise LookupError(c)
    return ('0' + 'mps'[c - 51]) if c > 50 else str(c % 10) + 'mpsz'[c // 10 - 1]


def _call(x):
    """鸣牌的写法，如 '25p2525'：字母的位置说明从谁那里鸣的，它后面那张是鸣的牌。返回 (种类, 位置, 那张牌, 其余的牌)"""
    m = re.fullmatch(r'(\d*)([a-z])(\d+)', x)
    at, tiles = len(m[1]) // 2, [_code(y) for y in re.findall(r'\d\d', m[1] + m[3])]
    return m[2], at, tiles[at], tiles[:at] + tiles[at + 1:]


def _json_round(g, players, per):
    (k, honba, kyotaku), marks, seats = g[0], [_code(x) for x in g[2]], range(players)
    takes, drops = [g[5 + 3 * s] for s in seats], [g[6 + 3 * s] for s in seats]
    r = _Round(k // per, k % per, honba, kyotaku, g[1][:players], marks[0], [[_code(x) for x in g[4 + 3 * s]] for s in seats])
    ev = _order(takes, drops, k % per, players)
    if ev is None:
        raise LookupError('order')
    marks, owed, paid = marks[1:], 0, [0] * players                                  # owed：开了杠还没翻的指示牌

    def flip():
        nonlocal owed
        while owed and marks:
            r.dora(marks.pop(0))
            owed -= 1
        owed = 0
    drawn = None
    for n, (what, s, *x) in enumerate(ev):
        if what == 'take':
            r.draw(s, x[0])
            drawn = x[0]
        elif what == 'drop':
            flip()                                                 # 明杠、加杠的指示牌在打牌时翻
            r.drop(s, *x)
            if x[2]:
                paid[s] += 1000
            drawn = None
        elif what == 'call':
            r.call(s, *x)
            owed += len(x[0]) == 3
        elif what == 'kita':
            r.kita(s, drawn == '4z')
        else:
            flip()                                                 # 接着又开杠的，前一次的先翻
            if what == 'ankan':
                r.ankan(s, x[0])
                owed = 1
                flip()                                             # 暗杠马上翻
            else:
                r.kakan(s, x[0])
                owed = 1
    end = g[16] if len(g) > 16 and isinstance(g[16], list) and g[16] else ['']
    if end[0] == '和了':
        delta, wins = [0] * players, []
        for d, w in zip(end[1::2], end[2::2]):
            delta = [a + b for a, b in zip(delta, d)]
            own = w[0] == w[1]
            wins.append((w[0], own, drawn if own else r.last[1]))
        if not wins[0][1] and ev[-1][0] == 'drop' and ev[-1][4]:
            paid[ev[-1][1]] -= 1000                                # 立直宣言牌被荣和，立直棒不用交
        r.ura = ''.join(_code(x) for x in g[3])
        r.win(wins, delta, [g[1][s] - paid[s] + delta[s] for s in seats])
    elif end[0] in ABORT_JSON:
        r.abort(ABORT_JSON[end[0]], ev[-1][1] if ev else 0)
    elif end[0]:
        r.washout((end[1] if len(end) > 1 else [0] * players)[:players])
    return r


def _order(takes, drops, dealer, players):
    """JSON 只按每一家分别记摸了什么、打了什么，这里排出全场的先后。
    同一张牌打过两次时，可能分不清鸣的是哪一次：先试一种，后面对不上再退回来试另一种"""
    tries = 0

    def walk(s, ti, di, out, take, drawn):
        nonlocal tries
        tries += 1
        if tries > 5000:
            return None
        over = lambda: all(ti[i] == len(takes[i]) and di[i] == len(drops[i]) for i in range(players))
        while True:
            if take:
                if ti[s] == len(takes[s]):
                    return out if over() else None
                x = takes[s][ti[s]]
                if isinstance(x, str) and not x.isdigit():
                    return None
                ti[s] += 1
                drawn = _code(x)
                out.append(('take', s, drawn))
            if di[s] == len(drops[s]):
                return out if over() else None
            y = str(drops[s][di[s]])
            di[s] += 1
            take = True
            if 'f' in y:
                out.append(('kita', s))
                continue
            if 'a' in y or 'k' in y:
                kind, _, t, rest = _call(y)
                out.append(('ankan', s, [t, *rest]) if kind == 'a' else ('kakan', s, t))
                continue
            riichi, y = y[0] == 'r', y.removeprefix('r')
            own = int(y) == DRAWN
            if own and drawn is None:
                return None
            t = drawn if own else _code(y)
            out.append(('drop', s, t, own, riichi))
            for _, c, kind, rest in sorted(_callers(takes, ti, s, t, players)):
                nt, nd = [*ti], [*di]
                nt[c] += 1
                if kind == 'm' and nd[c] < len(drops[c]) and drops[c][nd[c]] == 0:
                    nd[c] += 1                                     # 大明杠在“打了什么”里占一个 0
                if found := walk(c, nt, nd, [*out, ('call', c, rest, t)], kind == 'm', None):
                    return found
            s, drawn = (s + 1) % players, None
    return walk(dealer, [0] * players, [0] * players, [], True, None)


def _callers(takes, ti, s, tile, players):
    """接下来的动作是鸣 s 刚打出的这张牌的人。碰和杠排在吃前面"""
    for c in range(players):
        if c == s or ti[c] == len(takes[c]) or not isinstance(takes[c][ti[c]], str) or takes[c][ti[c]].isdigit():
            continue
        kind, at, t, rest = _call(takes[c][ti[c]])
        back = 1 if kind == 'c' or at == 0 else 2 if at == 1 else 3                  # 往前数第几家打的
        if t == tile and (players == 3 or (c - back) % 4 == s):                      # 三人的位置有不同写法，靠前后对不对得上判断
            yield kind == 'c', c, kind, rest
