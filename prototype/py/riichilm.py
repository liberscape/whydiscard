"""RiichiLM（DRAFT12138 的语言模型式日麻 AI；代码 Apache-2.0，权重 CC-BY-NC-4.0）的适配。

RiichiLM 要 Python 3.14、PyTorch 2.14 和它自己改过的规则引擎 riichienv，和本软件的 Python 环境不同，
所以装成单独的“组件”（~/.nazekiru/components/riichilm，见 app/components.py），在那里起一个工作进程
（prototype/riichilm/worker.py），用 JSON 行通信。有 NVIDIA 显卡且装的是显卡版时在显卡上跑。

这里负责：按 libriichi 算出每个局面 46 维的合法动作（和 Mortal 用的一样），连同这一家看得到的事件、
前 3 局的事件交给工作进程；工作进程返回每个动作的 log 概率（倾向 = softmax，就是 RiichiLM 给的概率本身）。
"""
import json
import os
import subprocess
import sys
import threading
from collections import deque

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gamectx
from weights import EngineError

WORKER = os.path.join(os.path.dirname(HERE), 'riichilm', 'worker.py')
PREVIOUS_ROUNDS = 3
BATCH = 64                    # 每次请求最多几手，便于显示进度、出错时少丢


def looks_like(path):
    """RiichiLM 的权重：.pt，旁边有同名 .json，里面写着 qwen3 和 majang-policy 输入格式"""
    if not path.lower().endswith('.pt'):
        return None
    side = os.path.splitext(path)[0] + '.json'
    try:
        with open(side, encoding='utf-8') as h:
            cfg = json.load(h)
    except (OSError, ValueError):
        return None
    cfg = cfg.get('model', cfg) if isinstance(cfg, dict) else {}
    if cfg.get('name') != 'qwen3' or not str(cfg.get('input_schema', '')).startswith('majang-policy'):
        return None
    return cfg


def _rounds(events):
    """整场事件（从 start_game 起）→ 每局的事件（从 start_kyoku 起）"""
    out = []
    for e in events:
        if e.get('type') == 'start_kyoku':
            out.append([])
        if out:
            out[-1].append(e)
    return out


def _masks(events, me):
    """按 libriichi 重放一局（events 从 start_kyoku 起），取最后那一刻的合法动作；能立直时另给立直后能打哪些牌；
    以自己的 reach 结尾时另给立直前那一刻的合法动作。返回 (mask, riichi, before)，轮不到这一家选时 mask 是 None"""
    from mortal_net import PlayerState
    out = (None, None, None)
    s = PlayerState(me)
    last = None
    for i, e in enumerate(events):
        r = s.update(json.dumps(e))
        cur = s.encode_obs(4, False)[1].astype(bool).tolist() if r.can_act else None
        if i == len(events) - 1:
            riichi = before = None
            if cur and cur[37]:                       # 能立直：另开一份状态，加一个 reach 看立直后能打哪些
                t = PlayerState(me)
                for x in events:
                    t.update(json.dumps(x))
                t.update(json.dumps({'type': 'reach', 'actor': me}))
                riichi = t.encode_obs(4, False)[1].astype(bool).tolist()
            if e.get('type') == 'reach' and e.get('actor') == me:
                before = last
            out = (cur, riichi, before)
        last = cur
    return out


class RiichiLM:
    kind = 'riichilm'
    uses_history = True           # 要前 3 局的事件（gamectx.prefix）

    def __init__(self, path, python, src, device='auto'):
        for p, what in ((python, 'Python'), (src, 'src'), (WORKER, 'worker.py')):
            if not p or not os.path.exists(p):
                raise EngineError('RiichiLM 组件不完整（缺少 {what}），请在设置里重新安装', what=what)
        self.path, self.python, self.src, self.device = path, python, src, device
        self.precision = None     # 'bf16-mixed' 在显卡上快约 3 倍，但 Windows（SDPA）上实测结果不对（首选只有 9% 和 FP32 相同），所以不用
        self.p = None
        self._said = deque(maxlen=20)   # 工作进程最近打印的几行，出错时用来说明原因
        self.info = {}
        self._lock = threading.Lock()
        self._closed = False

    def _start(self):
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        cmd = [self.python, '-I', '-X', 'utf8', WORKER, '--src', self.src, '--weights', self.path, '--device', self.device]
        if self.precision:
            cmd += ['--precision', self.precision]
        try:
            self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                      encoding='utf-8', errors='replace', creationflags=flags)
        except OSError as e:
            raise EngineError('RiichiLM 启动失败：{e}', e=str(e)) from None
        self._said.clear()
        # 要一直读着：没人读的话，警告多到塞满管道时两边会互相等下去
        self._reader = threading.Thread(target=self._said.extend, args=(self.p.stderr,), daemon=True)
        self._reader.start()
        line = self.p.stdout.readline()
        if not line:
            raise EngineError('RiichiLM 启动失败：{e}', e=self._last_words())
        self.info = json.loads(line)

    def _last_words(self):
        """工作进程没了：它最后说的一行"""
        self._reader.join(5)
        self.p = None
        return next((x.strip() for x in reversed(self._said) if x.strip()), '?')

    def _ask(self, items):
        with self._lock:
            if self.p is None or self.p.poll() is not None:
                self._start()
            try:
                self.p.stdin.write(json.dumps({'items': items}) + '\n')
                self.p.stdin.flush()
                line = self.p.stdout.readline()
            except OSError:                       # 已经退出，写不进去
                line = ''
            if not line:
                raise EngineError('RiichiLM 中途退出：{e}', e=self._last_words())
        out = json.loads(line)
        if 'error' in out:
            raise EngineError('RiichiLM 出错：{e}', e=out['error'])
        if out.get('errors'):
            raise EngineError('RiichiLM 出错：{e}', e='; '.join(map(str, out['errors'])))
        return out['rows']

    def _run(self, jobs):
        """jobs：[(座位, 整场事件, 决策时点在整场事件里的下标)]"""
        items, res = [], np.full((len(jobs), 46), np.nan)
        for me, events, i in jobs:
            rounds = _rounds(events[:i + 1])
            cur = rounds[-1]
            m = _masks(cur, me)
            if m[0] is None:
                items.append(None)
                continue
            items.append({'seat': me, 'prev': rounds[:-1][-PREVIOUS_ROUNDS:], 'events': cur, 'mask': m[0], 'riichi': m[1], 'before': m[2]})
        idx = [k for k, it in enumerate(items) if it is not None]
        for s in range(0, len(idx), BATCH):
            part = idx[s:s + BATCH]
            for k, row in zip(part, self._ask([items[k] for k in part])):
                if row is not None:
                    res[k] = [-np.inf if v is None else v for v in row]
        return res

    def logits_at(self, P, points):
        """不能做是 -inf；RiichiLM 没给出选择时整行 nan"""
        jobs = []
        for r, i in points:
            ev, pre = P['rounds'][r]['ev'], gamectx.prefix(P, r)
            whole = [ev[0]] + pre + ev[1:]
            jobs.append((P['rounds'][r]['id'], whole, len(pre) + i))
        return self._run(jobs)

    def logits_final(self, js):
        if not js:
            return np.zeros((0, 46))
        jobs = []
        for j in js:
            whole = gamectx.whole(j)
            jobs.append((j['id'], whole, len(whole) - 1))
        q = self._run(jobs)
        return np.where(np.isnan(q), -np.inf, q)

    def close(self):
        with self._lock:
            self._closed = True
            if self.p and self.p.poll() is None:
                try:
                    self.p.stdin.close()
                except OSError:
                    pass
                try:
                    self.p.wait(10)
                except subprocess.TimeoutExpired:
                    self.p.kill()
            self.p = None
