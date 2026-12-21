"""三人麻将的共用部分：三麻规则的 libriichi、哪些手要做选择、等价写法。牌谱的读取和改动在 prototype/lib/sanma.js。

三麻版 libriichi 来自 Hakugin（白銀）仓库，和四麻版内部同名，所以用另一个包名 sanma.libriichi 载入，两个能在同一个进程里共存。
动作编号沿用四麻的 46 个（吃的三个永远不能做），最后加一个 46 = 拔北，上层代码就不用分两套。
"""

import importlib.machinery
import importlib.util
import json
import os
import sys

import numpy as np

from mortal_net import ACT, CFG, TILE, _p

N = len(ACT)  # 47
KITA = ACT.index('kita')
# 三麻版 libriichi 的 44 个动作 → 上面的编号：0-36 牌，37 立直，38 拔北，39 碰，40 杠，41 和，42 流局，43 过
FROM44 = np.array([*range(38), KITA, *map(ACT.index, ('pon', 'kan', 'hora', 'ryukyoku', 'pass'))])


def library(folder=None):
    folder = folder or os.path.join(_p(CFG['libriichi_dir']), 'sanma')
    return next((f for x in ('.pyd', '.so') if os.path.exists(f := os.path.join(folder, 'libriichi' + x))), None)


_name = 'sanma.libriichi'  # 最后一段决定初始化函数 PyInit_libriichi，前面加包名，子模块就登记成 sanma.libriichi.state
if _name not in sys.modules:
    _f = library()
    if not _f:
        raise ImportError('vendor/sanma/libriichi')
    _spec = importlib.util.spec_from_file_location(_name, _f, loader=importlib.machinery.ExtensionFileLoader(_name, _f))
    sys.modules[_name] = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(sys.modules[_name])
PlayerState = sys.modules[_name].state.PlayerState
VERSION = 5  # 白銀 V8 的输入编码


def update(s, e):
    """喂一个事件。拔北在 mjai 里有两种叫法，牌谱和 Miai 用 kita，libriichi 用 nukidora"""
    return s.update(json.dumps({**e, 'type': 'nukidora'} if e['type'] == 'kita' else e))


def walk(seat, ev):
    """从头喂一局（第 0 个是 start_game），每个事件之后给出 (事件号, 牌桌, 能做什么)"""
    s = PlayerState(seat)
    for i, e in enumerate(ev[1:], 1):
        yield i, s, update(s, e)


def candidates(P):
    """需要做选择的局面：[(局, 事件号)]"""
    return [(r, i) for r, rd in enumerate(P['rounds']) for i, s, c in walk(rd['id'], rd['ev']) if c.can_act and s.encode_obs(VERSION, False)[1].sum() > 1]


def _swap(ps=False, m19=False, dragon=0):
    """含义不变的改写：筒索对调；1万和9万互换（指示牌也是互指，方向不变）；白发中轮换（指示牌方向不变）"""
    out = {}
    for t in TILE + ['5pr', '5sr']:
        x = t
        if t in 'PFC':
            x = 'PFC'[('PFC'.index(t) + dragon) % 3]
        elif m19 and t in ('1m', '9m'):
            x = '9m' if t == '1m' else '1m'
        elif ps and t[1:2] in ('p', 's'):
            x = t[0] + ('s' if t[1] == 'p' else 'p') + t[2:]
        if x != t:
            out[t] = x
    return out


# 三麻没有 2～8 万，不能像四麻那样把三种花色排列 6 种
SWAPS = [{}, _swap(ps=True), _swap(m19=True, dragon=1), _swap(ps=True, m19=True, dragon=2)]
SWAPS_SAME_SUITS = [{}, _swap(dragon=2), _swap(m19=True, dragon=1)]  # 给对调筒索结果本来就不变的 AI（白銀）
