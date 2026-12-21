"""Akochan（critter-mj 的日麻 AI，搜索型，只用 CPU）的适配。

Akochan 按自己的利用规约发布：私人研究可以自由使用；非营利者可在不改 AI 部分的前提下注明出处再分发。
我们原样编译它的 ai.dll，另写一个宿主程序 akochan_host.exe（prototype/akochan_host）调用导出的 ai_review，
编译方法见 packaging/build_akochan.sh。

ai_review 给出每个候选的终局顺位分期望（pt_exp_total，单位是 setup_mjai.json 里的顺位分，默认 90/30/-30/-90）。
它不是概率，为了和其他 AI 放在一起比较，换成倾向：logit = pt / TEMPERATURE（倾向 = softmax）。
TEMPERATURE 是固定的换算比例，不随局面调整，界面上要写明这一点。

Akochan 只在“自己摸牌后”和“别人打牌后”出主意：
- 立直宣言后选哪张：用摸牌时那次评估里“立直 + 打某张”的各项；
- 吃碰后选哪张：用对方打牌时那次评估里“同一种吃碰 + 打某张”的各项。
它在一局开头有时只给一个候选、不给数值，这种局面算作“没有给出选择”。
它内部用 assert 检查，遇到不认的局面会直接退出：这时重启宿主程序，那一手同样算作没有给出选择。
"""
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mortal_net import ACT
from weights import EngineError

EXE = 'akochan_host.exe'
THREADS = 8                  # 必须等于编译时的 NPROCS（Akochan 按它开每线程的数组，线程多了会越界崩溃）
TEMPERATURE = 0.08           # 顺位分期望每差 0.08 分，倾向（logit）差 1。定法：示例牌谱 112 手里，Akochan 首选和次选的期望差中位数约 0.16 分，
                             # Mortal 首选和次选的 logit 差中位数约 2.2；取 0.08 使两者的“把握”大致相当
TILE_INDEX = {t: i for i, t in enumerate(ACT[:37])}
_NOVIEW = None


def find(*folders):
    """含 akochan_host.exe、ai.dll、params/、setup_mjai.json 的文件夹"""
    for f in folders:
        if not f or not os.path.isdir(f):
            continue
        for root, dirs, names in os.walk(f):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'params']
            if EXE in names and 'ai.dll' in names and 'setup_mjai.json' in names and os.path.isdir(os.path.join(root, 'params')):
                return root
    return None


def source_commit(folder):
    try:
        with open(os.path.join(folder, 'SOURCE_COMMIT'), encoding='utf-8') as h:
            return h.read().strip()
    except OSError:
        return None


def _num(t):
    return int(t[0])


class _Host:
    """一个 akochan_host.exe 进程；死掉了就重启"""
    def __init__(self, folder):
        self.folder, self.p = folder, None
        self._lock = threading.Lock()

    def _start(self):
        env = dict(os.environ, OMP_NUM_THREADS=str(THREADS))
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        try:
            self.p = subprocess.Popen([os.path.join(self.folder, EXE), 'setup_mjai.json'], cwd=self.folder, env=env, creationflags=flags,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8')
        except OSError as e:                # 被杀毒软件拦下、文件坏了
            raise EngineError('Akochan 启动失败：{e}', e=str(e)) from None

    def ask(self, pid, events):
        """返回 ai_review 的结果（候选列表）；Akochan 出错或退出时返回 None"""
        with self._lock:
            if self.p is None or self.p.poll() is not None:
                self._start()
            try:
                self.p.stdin.write(json.dumps({'pid': pid, 'events': events}) + '\n')
                self.p.stdin.flush()
                line = self.p.stdout.readline()
            except OSError:
                line = ''
            if line:
                out = json.loads(line)
                return out.get('ok')
            try:
                self.p.wait(5)              # 崩溃：重启后换下一手，这一手不再重试
            except subprocess.TimeoutExpired:
                self.p.kill()
                try:
                    self.p.wait(5)
                except subprocess.TimeoutExpired:
                    pass
            self.p = None
            return None

    def close(self):
        with self._lock:
            if self.p and self.p.poll() is None:
                try:
                    self.p.stdin.close()
                except OSError:
                    pass
                try:
                    self.p.wait(5)
                except subprocess.TimeoutExpired:
                    self.p.kill()
            self.p = None


def _chi_kind(pai, consumed):
    a, b = sorted(_num(c) for c in consumed)
    n = _num(pai)
    return 38 if n < a else 39 if n < b else 40


def _decision(events, me):
    """这一刻要问 Akochan 的事件序列和怎么读结果。返回 (要送的事件, 读法, 参数)；不归 Akochan 管时返回 None"""
    last = events[-1]
    t, actor = last.get('type'), last.get('actor')
    if t == 'tsumo' and actor == me:
        return events, 'self', None
    if t == 'reach' and actor == me:                     # 立直后选哪张：回到摸牌那一刻
        return events[:-1], 'reach', None
    if t in ('chi', 'pon') and actor == me:              # 吃碰后选哪张：回到对方打牌那一刻
        return events[:-1], 'call', last
    if t in ('dahai', 'kakan') and actor != me:
        return events, 'claim', None
    return None


def _logits(choices, mode, call):
    """ai_review 的候选 → 46 个 logit；不能做或 Akochan 没评估的是 -inf；没给出可比的数值时返回 None"""
    q = np.full(46, -np.inf)
    scored = 0
    for c in choices or []:
        pt = (c.get('review') or {}).get('pt_exp_total')
        mv = c.get('moves') or []
        if pt is None or not mv:
            continue
        head, tail = mv[0], mv[-1]
        k = None
        if mode == 'self':
            if head['type'] == 'reach':
                k = 37
            elif head['type'] == 'dahai':
                k = TILE_INDEX.get(head['pai'])
            elif head['type'] in ('ankan', 'kakan'):
                k = 42
            elif head['type'] == 'hora':
                k = 43
            elif head['type'] == 'ryukyoku':
                k = 44
        elif mode == 'reach':
            if head['type'] == 'reach' and tail['type'] == 'dahai':
                k = TILE_INDEX.get(tail['pai'])
        elif mode == 'call':
            if head['type'] == call['type'] and sorted(head.get('consumed', [])) == sorted(call.get('consumed', [])) and tail['type'] == 'dahai':
                k = TILE_INDEX.get(tail['pai'])
        else:
            k = {'none': 45, 'hora': 43, 'pon': 41, 'daiminkan': 42}.get(head['type'])
            if head['type'] == 'chi':
                k = _chi_kind(head['pai'], head['consumed'])
        if k is None:
            continue
        q[k] = max(q[k], pt / TEMPERATURE)
        scored += 1
    return q if np.isfinite(q).sum() >= 2 else None


class Akochan:
    kind = 'akochan'
    suit_symmetric = True        # 换花色结果几乎不变（示例牌谱 40 种局面 × 6 种排列，标准差 0.004～0.04），要素表只算一次

    def __init__(self, folder, workers=None):
        if not find(folder):
            raise EngineError('找不到 Akochan：文件夹里要有 akochan_host.exe、ai.dll、params 和 setup_mjai.json')
        self.folder = folder
        n = workers or max(1, min(4, (os.cpu_count() or 8) // THREADS))
        self.hosts = [_Host(folder) for _ in range(n)]
        self._free = list(self.hosts)
        self._cv = threading.Condition()
        self._closed = False
        self.pool = ThreadPoolExecutor(n)

    def _one(self, me, events):
        d = _decision(events, me)
        if not d:
            return None
        send, mode, call = d
        send = [dict(send[0], kyoku_first=0, aka_flag=True)] + list(send[1:])     # 半庄、有赤宝牌
        with self._cv:
            while not self._free and not self._closed:
                self._cv.wait()
            if self._closed:
                raise EngineError('Akochan 已关闭')
            h = self._free.pop()
        try:
            res = h.ask(me, send)
        finally:
            with self._cv:
                self._free.append(h)
                self._cv.notify_all()
        return _logits(res, mode, call)

    def _many(self, jobs):
        rows = list(self.pool.map(lambda j: self._one(*j), jobs))
        return np.array([r if r is not None else np.full(46, np.nan) for r in rows]).reshape(-1, 46)

    def logits_at(self, P, points):
        """不能做或 Akochan 没评估的动作是 -inf；Akochan 在这里没给出选择时整行 nan"""
        return self._many([(P['rounds'][r]['id'], P['rounds'][r]['ev'][:i + 1]) for r, i in points])

    def logits_final(self, js):
        if not js:
            return np.zeros((0, 46))
        q = self._many([(j['id'], j['ev']) for j in js])
        return np.where(np.isnan(q), -np.inf, q)

    def close(self):
        with self._cv:
            self._closed = True
            self._cv.notify_all()
        for h in self.hosts:
            h.close()
        self.pool.shutdown(wait=False)
