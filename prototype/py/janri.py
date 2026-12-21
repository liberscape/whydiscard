"""Janri（GrandDuke1106 的日麻 AI，代码和权重都是 MIT）的适配。

推理在 Rust 写的薄封装 nazekiru_janri.dll 里（源码 prototype/janri，依赖 vendor/Janri 的几个库），这里用 ctypes 调。
Janri v1 的 46 个动作和 Mortal 编号相同，封装返回各合法动作的 log 概率，直接当 logits 用（倾向 = softmax）。
重放时会记下前几局各家的风格统计（table_history：打了几局、副露/立直/和了/放铳各几局），所以评估每一手时
把这一局之前的事件也接上（gamectx.prefix）。实测 v1 的局面编码不读这些统计（只有 v2 读），结果和不接时完全相同；
所以要素表那边不再交换前几局的事件（uses_history = False），省时间。以后支持 v2 时改成 True。
"""
import ctypes
import json
import os
import struct
import sys
import threading

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from weights import WeightError, EngineError
import gamectx

DLL_NAMES = ('nazekiru_janri.dll', 'libnazekiru_janri.so', 'libnazekiru_janri.dylib')
_libs, _lock = {}, threading.Lock()


def header(path):
    """Janri 的 safetensors 文件头里有 format=janri；不是就返回 None"""
    try:
        with open(path, 'rb') as h:
            n = struct.unpack('<Q', h.read(8))[0]
            if n > 1 << 24:
                return None
            meta = json.loads(h.read(n)).get('__metadata__') or {}
    except (OSError, ValueError, struct.error):
        return None
    if meta.get('format') != 'janri':
        return None
    try:
        cfg = json.loads(meta.get('model_config') or '{}')
    except ValueError:
        cfg = {}
    return {'generation': str(meta.get('generation') or cfg.get('generation') or '').lower(), 'config': cfg, 'obs': meta.get('obs_spec')}


def find_library(*folders):
    for f in folders:
        for n in DLL_NAMES:
            p = os.path.join(f, n)
            if os.path.isfile(p):
                return p
    return None


def _library(path):
    with _lock:
        if path not in _libs:
            lib = ctypes.CDLL(path)
            lib.nj_load.argtypes, lib.nj_load.restype = [ctypes.c_char_p], ctypes.c_void_p
            lib.nj_eval.argtypes, lib.nj_eval.restype = [ctypes.c_void_p, ctypes.c_char_p], ctypes.c_void_p
            lib.nj_last_error.argtypes, lib.nj_last_error.restype = [], ctypes.c_char_p
            lib.nj_free_string.argtypes, lib.nj_free_string.restype = [ctypes.c_void_p], None
            lib.nj_free.argtypes, lib.nj_free.restype = [ctypes.c_void_p], None
            _libs[path] = lib
        return _libs[path]


class Janri:
    """一份 Janri v1 权重。logits 是各合法动作的 log 概率，不合法是 nan"""
    kind = 'janri'
    uses_history = False         # v1 不读前几局的统计，见上面的说明

    def __init__(self, path, dll, ruleset='majsoul'):
        info = header(path)
        if not info:
            raise WeightError('不是 Janri 格式的模型')
        if info['generation'] != 'v1':
            raise WeightError('目前只支持 Janri v1 的权重（这份是 {g}）', g=info['generation'] or '?')
        self.lib = _library(dll)
        self.ruleset = ruleset
        self._lock = threading.RLock()
        self._closed = False
        self.handle = self.lib.nj_load(os.path.abspath(path).encode('utf-8'))
        if not self.handle:
            raise WeightError('Janri 读不了这个模型：{e}', e=self._error())

    def _error(self):
        e = self.lib.nj_last_error()
        return e.decode('utf-8', 'replace') if e else '?'

    def close(self):
        with self._lock:
            self._closed = True
            if self.handle:
                self.lib.nj_free(self.handle)
                self.handle = None

    def _eval(self, games):
        """games：[{seat, events, points}]。返回每个 game 的 (len(points), 46)"""
        req = json.dumps({'ruleset': self.ruleset, 'games': games}).encode('utf-8')
        with self._lock:
            if not self.handle:
                raise EngineError('Janri 模型已关闭')
            out = self.lib.nj_eval(self.handle, req)
            if not out:
                raise EngineError('Janri 读不了这段牌谱：{e}', e=self._error())
            try:
                rows = json.loads(ctypes.string_at(out).decode('utf-8'))['rows']
            finally:
                self.lib.nj_free_string(out)
        # 和 Mortal、Miai 一样：不能做的动作是 -inf；整行 nan 表示 Janri 认为这一刻轮不到你选
        return [np.array([[-np.inf if v is None else v for v in r] if r is not None else [np.nan] * 46 for r in g], dtype=float).reshape(-1, 46)
                for g in rows]

    def logits_at(self, P, points):
        """P：prep 的结果；points：[(局, 事件号)]。返回 (n,46)：不能做是 -inf，Janri 认为这里轮不到你选时那一行是 nan"""
        want = {}
        for k, (r, i) in enumerate(points):
            want.setdefault(r, []).append((i, k))
        rounds = list(want)
        games = []
        for r in rounds:
            ev, pre = P['rounds'][r]['ev'], gamectx.prefix(P, r)
            games.append({'seat': P['rounds'][r]['id'], 'events': [ev[0]] + pre + ev[1:], 'points': [i + len(pre) for i, _ in want[r]]})
        res = np.full((len(points), 46), np.nan)
        for r, rows in zip(rounds, self._eval(games)):
            for (_, k), row in zip(want[r], rows):
                res[k] = row
        return res

    def logits_final(self, js):
        """每个局面（一局牌谱到某一刻为止）最后那一刻的 logits；不合法的是 -inf"""
        if not js:
            return np.zeros((0, 46))
        games = []
        for j in js:
            ev = gamectx.whole(j)
            games.append({'seat': j['id'], 'events': ev, 'points': [len(ev) - 1]})
        rows = self._eval(games)
        return np.array([np.where(np.isnan(g[0]), -np.inf, g[0]) for g in rows])   # 轮不到选时整行 -inf
