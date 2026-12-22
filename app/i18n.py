"""三语支持。代码里直接写中文原文，英、日译文在 web/i18n.json（前后端共用一份）。

T('共 {n} 局', n=3) 得到一个 Msg：本身就是中文字符串，同时记着模板和参数，
到了要显示时才用 render(对象, 语言) 换成对应语言。所以切换语言后，已有的报错和过程记录也会跟着变。

模板写法：{名字} 填参数；{n:hand|hands} 按 n 是否为 1 选词（英文单复数）；
末尾的 #说明 只用来区分同形不同义的词（如 '中#牌' 和 '中#幅度'），不显示。
"""
import json
import os
import re
import threading

LANGS = ('zh', 'en', 'ja')
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web', 'i18n.json'), encoding='utf-8') as _h:
    CATALOG = json.load(_h)

_request = threading.local()               # 每个请求一个线程，记着这次请求要哪种语言


def set_lang(code):
    _request.lang = code if code in LANGS else 'zh'


def lang():
    return getattr(_request, 'lang', 'zh')


def lookup(s, to):
    """一条原文在某种语言里的写法；找不到就原样返回"""
    plain = re.sub(r'#[一-鿿]+$', '', s)
    if to == 'zh':
        return plain
    if s in CATALOG:
        return CATALOG[s][LANGS.index(to) - 1]
    m = re.fullmatch(r'([东南西北])(\d)局(?:(\d+)本场)?', s)
    if m:
        return _fill('{wind}{n}局{h}本场' if m[3] else '{wind}{n}局', {'wind': T(m[1] + '#风'), 'n': m[2], 'h': m[3]}, to)
    m = re.fullmatch(r'(赤?)([1-9])([万饼索])', s)
    if m:
        return _fill(m[1] + '{n}' + m[3], {'n': m[2]}, to)
    return plain


def _fill(template, args, to):
    def one(m):
        if m[1] not in args:
            return m[0]
        v = args[m[1]]
        if m[2] is not None:
            return m[2] if v == 1 else m[3]
        return str(render(v, to))
    return re.sub(r'\{(\w+)(?::([^{}|]*)\|([^{}]*))?\}', one, lookup(template, to))


class Msg(str):
    def __new__(cls, template, args=None):
        o = super().__new__(cls, _fill(template, args or {}, 'zh'))
        o.template, o.args = template, args or {}
        return o

    def to(self, code):
        return str(self) if code == 'zh' else _fill(self.template, self.args, code)


class _Joined(Msg):
    def __new__(cls, items, sep):
        items = list(items)
        o = str.__new__(cls, lookup(sep, 'zh').join(map(str, items)))
        o.items, o.sep = items, sep
        return o

    def to(self, code):
        return lookup(self.sep, code).join(str(render(x, code)) for x in self.items)


def T(template, **args):
    return Msg(template, args)


def join(items, sep='、'):
    return _Joined(items, sep)


def render(x, code, keys=False):
    """把对象里的 Msg 换成指定语言；keys=True 时字典的键也翻译"""
    if isinstance(x, Msg):
        return x.to(code)
    if isinstance(x, dict):
        return {lookup(k, code) if keys and isinstance(k, str) else k: render(v, code, keys) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [render(v, code, keys) for v in x]
    return x


def why(e):
    """异常里的说明。保留 Msg，显示时才能翻译：str(e) 会把它变成普通中文"""
    a = e.args[0] if e.args else None
    return a if isinstance(a, str) and a else str(e) or type(e).__name__


def pack(x):
    """存进文件前：Msg 拆成模板和参数，读回来以后还能换语言"""
    if isinstance(x, _Joined):
        return {'$join': [pack(v) for v in x.items], 'sep': x.sep}
    if isinstance(x, Msg):
        return {'$msg': x.template, 'args': {k: pack(v) for k, v in x.args.items()}}
    if isinstance(x, dict):
        return {str(k): pack(v) for k, v in x.items()}
    return [pack(v) for v in x] if isinstance(x, (list, tuple)) else x


def unpack(x):
    if isinstance(x, dict):
        if '$msg' in x:
            return T(x['$msg'], **unpack(x['args']))
        if '$join' in x:
            return join(unpack(x['$join']), x['sep'])
        return {k: unpack(v) for k, v in x.items()}
    return [unpack(v) for v in x] if isinstance(x, list) else x


# ---------- 算法层（Node）抛出的报错是纯中文，按模板认出来再翻译 ----------
ENGINE = [
    '{key} 不是有效的牌：{raw}（写法如 3m、5pr、E）', 'who 只能是 {names}，收到 {raw}', 'index 要从 0 开始的整数', '{who}没有立直，不用去掉',
    '{who}没有副露，不用去掉', '{who}的副露在这一手里没法干净地去掉', 'turns 要大于 0 的整数', '这一手没法当作更早的巡目', '这一手最多只能当作早 {n} 巡', '改完以后牌山的牌不够了', '改完以后手牌没有听牌，不能立直',
    'values 要有自家、下家、对面、上家四个整数', '点数不能是负数，并且要是 100 的倍数', '{who}已经立直，开局点数不能少于 1000',
    'strip 不能和别的改动混用；要去掉几项就都写进 names', 'strip 要写 names', '这一手不能剥离“{who}”，可以剥离的是：{names}', '这几项在这一手里没法干净地去掉',
    '没有写要改什么', '这张牌被鸣走了，不能换', '牌河没有这一张', '不认识的改动 {raw}', '改出来的牌谱不合法：{why}', '四家点数合计应为 {raw}', '{round} 牌谱不合法: {why}',
    '第 {n} 局读不出来，内容可能不完整（{raw}）。请重新保存这份牌谱再试',
    '第5张{tile}', '第2张赤{tile}', '轮次不对', '摸切标记不对', '立直后手切', '重复立直', '点数不足1000立直', '副露后立直', '立直后副露', '副露对不上弃牌',
    '加杠找不到对应的碰', '不认识的记号 {raw}', '牌谱里有不认识的事件 {raw}，多半是特殊规则的对局，暂不支持', '不支持的牌谱格式: {raw}', '改完以后，这一手已经做不了要比较的动作', '手里没有 {tile}', '手里没有{tile}',
    '起始点数不是 25000 的对局暂不支持（这份牌谱四家合计 {n} 点，应为 100000）', '起始点数不是 35000 的对局暂不支持（这份牌谱三家合计 {n} 点，应为 105000）',
    # 三人麻将
    '不是三人麻将的牌谱', '三人麻将里出现了吃', '三人麻将没有 {tile}', '牌山没牌了', '{key} 不是有效的牌：{raw}（写法如 3p、5pr、E）', 'values 要有自家、下家、上家三个整数', '三家点数合计应为 {raw}',
    'count 要 0 到 4 的整数', '自己拔北的次数只能改少', '摸牌的次数不够，加不了这么多次拔北', '拔北的北风找不到来源，没法减少',
]
_engine = [(t, re.compile(re.sub(r'\\\{(\w+)\\\}', r'(?P<\1>.+?)', re.escape(t)))) for t in ENGINE]


def from_engine(text):
    def arg(name, v):
        if name == 'why':
            return from_engine(v)
        if name == 'names':
            return join(T(x) for x in v.split('、'))
        if name == 'tile' and v in '东南西北白发中':
            return T(v + ('#风' if v in '东南西北' else '#牌'))
        return T(v) if name in ('who', 'round', 'tile') or v in ('自家', '下家', '对面', '上家') else v
    for template, pattern in _engine:
        m = pattern.fullmatch(text)
        if m:
            return T(template, **{k: arg(k, v) for k, v in m.groupdict().items()})
    return text
