"""Miai（nanomena 的日麻 AI）的适配：通过 Mikiri 引擎公开的 C 接口调用，不依赖它的 Python 包。

Mikiri 引擎是 MIT 许可；Miai 的权重是 Miai Model License 1.0（不随本软件分发，由使用者自己下载）。
接口见 Mikiri 仓库的 src/mikiri/core/c_api.h 和 src/mikiri/riichi/session_c_api.h（v2612）。

和 Mortal 的区别：
- Miai 是按事件逐条读的序列模型，每局要从头喂；一手的输出是各动作的 logit（倾向 = softmax(logit)）。
- 它把“立直并切某张”当作一个动作。换算到 Mortal 的 46 个动作时：立直 = 所有“立直并切 X”合起来；
  宣言之后“切哪张”= 只看“立直并切 X”之间的比例。
- 同一张牌的手切和摸切、带不带赤 5 的吃碰，在 Mortal 里是同一个动作，这里把它们的倾向合起来。

显卡：原生库只用 CPU。装了 PyTorch 显卡版组件时，改用 prototype/miai_gpu/worker.py：编码仍由原生库做，
网络按 Mikiri 的公开规范用 PyTorch 在显卡上算（和原生结果的对照见 tests/miai_gpu_check.py）。显卡那边出错就退回原生 CPU。
"""
import ctypes, json, os, subprocess, sys, threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mortal_net import ACT
from weights import WeightError, EngineError, mikiri_header

DLL_NAMES = ('libmikiri_c.dll', 'libmikiri_c.so', 'libmikiri_c.dylib')
TOP_K = 256                                   # 足够列出一手里全部合法动作（一手很少超过 40 个）


def workers():
    return max(1, min(16, (os.cpu_count() or 2) - 1))


header = mikiri_header


class Library:
    """一个 Mikiri 共享库。同一个库只加载一次"""
    _cache, _lock = {}, threading.Lock()

    @classmethod
    def get(cls, dll):
        dll = os.path.abspath(dll)
        with cls._lock:
            if dll not in cls._cache:
                cls._cache[dll] = cls(dll)
            return cls._cache[dll]

    def __init__(self, dll):
        self.path = dll
        L = self.lib = ctypes.CDLL(dll)
        vp, cp, i32 = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32
        for name, args, res in (
                ('mikiri_last_error', [], cp),
                ('mikiri_model_load_file', [cp], vp),
                ('mikiri_model_destroy', [vp], None),
                ('mikiri_session_create_v2', [vp, i32, i32, cp, i32], vp),
                ('mikiri_session_destroy', [vp], None),
                ('mikiri_session_feed_json', [vp, cp, i32], cp),
                ('mikiri_load_bots', [], i32),
                ('mikiri_bot_id', [i32, ctypes.c_size_t], cp),
                ('mikiri_bot_scoring_v2', [i32, cp, ctypes.POINTER(ctypes.c_double), ctypes.POINTER(i32), ctypes.POINTER(ctypes.c_double)], i32)):
            f = getattr(L, name)
            f.argtypes, f.restype = args, res
        L.mikiri_load_bots()

    def error(self):
        e = self.lib.mikiri_last_error()
        return e.decode('utf-8', 'replace') if e else ''

    def scoring(self, bot, players=4):
        """这个顺位设定的终局顺位分（pt）。只看顺位、换算不成点数时返回 None"""
        places, per_pt, unit = (ctypes.c_double * players)(), ctypes.c_int32(), ctypes.c_double()
        if self.lib.mikiri_bot_scoring_v2(players, bot.encode(), places, ctypes.byref(per_pt), ctypes.byref(unit)) != 1 or not per_pt.value:
            return None
        return [round(x / per_pt.value, 1) for x in places]

    def bots(self, players=4):
        out = []
        for i in range(16):
            b = self.lib.mikiri_bot_id(players, i)
            if not b:
                break
            out.append(b.decode())
        return out


def find_library(folder, _extracted=False):
    """在文件夹里找 Mikiri 共享库；只有压缩包时先解压到同一处"""
    import zipfile
    hits = [os.path.join(d, f) for d, _, fs in os.walk(folder) for f in fs if f in DLL_NAMES]
    if hits:
        return sorted(hits)[-1]
    if _extracted:
        return None
    for d, _, fs in os.walk(folder):
        for f in fs:
            if f.lower().startswith('mikiri-') and f.lower().endswith('.zip'):
                z = os.path.join(d, f)
                try:
                    with zipfile.ZipFile(z) as zf:
                        names = zf.namelist()
                        if any(n.startswith(('/', '\\')) or '..' in n.replace('\\', '/').split('/') or ':' in n for n in names):
                            continue                                  # 不解压路径可疑的包
                        if not any(os.path.basename(n.replace('\\', '/')) in DLL_NAMES for n in names):
                            continue
                        zf.extractall(d)
                except (zipfile.BadZipFile, OSError):
                    continue
                return find_library(folder, _extracted=True)
    return None


def _chi(e):
    p = sorted(int(c[0]) for c in e['consumed'])
    x = int(e['pai'][0])
    return 38 if x < p[0] else 40 if x > p[1] else 39


def merge(cands, n=46):
    """Miai 的候选 → (Mortal 编号的各动作的 logit, 立直后切牌的 logit)。没有的动作是 -inf。n：四人 46 个动作，三人多一个拔北"""
    L, R = np.full(n, -np.inf), np.full(n, -np.inf)
    for c in cands:
        m, x = c['mjai'], float(c['logit'])
        t = m.get('type')
        if t == 'dahai':
            k = ACT.index(m['pai'])
        elif t == 'reach_dahai':
            j = ACT.index(m['pai'])
            R[j] = np.logaddexp(R[j], x)
            k = 37
        elif t == 'chi':
            k = _chi(m)
        else:
            k = {'pon': 41, 'daiminkan': 42, 'ankan': 42, 'kakan': 42, 'hora': 43, 'ryukyoku': 44, 'none': 45, 'kita': 46}.get(t)
            if k is None:
                continue                                      # 没有别的动作；万一出现就不计入
        L[k] = np.logaddexp(L[k], x)
    return L, R


class Miai:
    """一份 Miai 权重 + Mikiri 引擎。logits 是倾向的对数（相差一个常数），倾向 = softmax(logits)"""
    kind = 'miai'

    def __init__(self, path, dll, bot='B', gpu=None, east=False):
        """east：这一场是东风战。Miai 的输入里有这一项，别的 AI 没有"""
        info = header(path)
        if not info:
            raise WeightError('不是 Mikiri 格式的模型')
        self.players = (info.get('riichi') or {}).get('players')
        if self.players not in (3, 4):
            raise WeightError('不支持这个人数的麻将模型')
        self.n = 46
        if self.players == 3:
            import sanma
            self.n, self.swaps = sanma.N, sanma.SWAPS
        self.path, self.info = path, {'release': info.get('release'), 'encoding': info.get('encoding')}
        self.lib = Library.get(dll)
        if bot not in self.lib.bots(self.players):
            raise WeightError('Mikiri 没有名为 {bot} 的顺位设定', bot=bot)
        self.bot, self.east = bot, bool(east)
        self._lock = threading.RLock()
        self._closed = False
        self.model = self.lib.lib.mikiri_model_load_file(os.path.abspath(path).encode('utf-8'))
        if not self.model:
            raise WeightError('Mikiri 读不了这个模型：{e}', e=self.lib.error())
        self.gpu = _Gpu(gpu['python'], dll, path, bot, self.east, self.players) if gpu else None
        self.fallback = None                     # 显卡那边出错退回 CPU 时的原因（给过程记录看）

    def close(self):
        with self._lock:
            self._closed = True
            if self.gpu:
                self.gpu.close()
                self.gpu = None
            if self.model:
                self.lib.lib.mikiri_model_destroy(self.model)
                self.model = None

    # ---------- 一局 ----------
    def _session(self, seat):
        if not self.model:
            raise EngineError('Mikiri 模型已关闭')
        s = self.lib.lib.mikiri_session_create_v2(self.model, seat, int(self.east), self.bot.encode(), TOP_K)
        if not s:
            raise EngineError('Mikiri 开不了会话：{e}', e=self.lib.error())
        return s

    def _feed(self, s, events):
        out = self.lib.lib.mikiri_session_feed_json(s, json.dumps(events).encode(), 0)
        if out is None:
            raise EngineError('Mikiri 读不了这段牌谱：{e}', e=self.lib.error())
        return json.loads(out)

    def _walk(self, seat, ev, stops):
        """从头喂一局，在 stops（事件编号，升序）各处取各动作的 logit。宣布立直之后的“切哪张”用宣言前那一手的“立直并切 X”"""
        s = self._session(seat)
        try:
            out, start, R = [], 0, None
            for i in stops:
                o = self._feed(s, ev[start:i + 1])
                start = i + 1
                e = ev[i]
                if e.get('type') == 'reach' and e.get('actor') == seat:
                    out.append(R if R is not None and np.isfinite(R).any() else np.full(self.n, np.nan))
                    R = None
                    continue
                if not o.get('top_k'):
                    out.append(np.full(self.n, np.nan))           # Miai 认为这里不用选
                    continue
                L, R = merge(o['top_k'], self.n)
                out.append(L)
            return out
        finally:
            self.lib.lib.mikiri_session_destroy(s)

    def _gpu_walk(self, jobs):
        """jobs：[(座位, 一局的事件, stops)] → 每个 job 一个 _walk 那样的结果列表；显卡那边出错返回 None"""
        if not self.gpu:
            return None
        try:
            rows = self.gpu.ask([{'seat': seat, 'ev': ev, 'stops': stops} for seat, ev, stops in jobs])
        except Exception as e:                    # 退回原生 CPU，结果相同，只是慢
            self.fallback = f'{type(e).__name__}: {e}'
            self.gpu.close()
            self.gpu = None
            return None
        out = []
        for (seat, ev, stops), row in zip(jobs, rows):
            res, R = [], None
            for i, x in zip(stops, row):
                e = ev[i]
                if e.get('type') == 'reach' and e.get('actor') == seat:
                    res.append(R if R is not None and np.isfinite(R).any() else np.full(self.n, np.nan))
                    R = None
                    continue
                if x is None:
                    res.append(np.full(self.n, np.nan))
                    continue
                L = np.array([-np.inf if v is None else v for v in x['L']])
                R = np.array([-np.inf if v is None else v for v in x['R']])
                res.append(L)
            out.append(res)
        return out

    def logits_at(self, P, points):
        """P：prep 的结果；points：[(局, 事件号)]。返回 (n, 动作数)；Miai 在某处没有给出选择时那一行是 nan"""
        with self._lock:
            want = {}
            for k, (r, i) in enumerate(points):
                want.setdefault(r, []).append((i, k))
            res = np.full((len(points), self.n), np.nan)
            rounds = list(want)
            fast = self._gpu_walk([(P['rounds'][r]['id'], P['rounds'][r]['ev'], [i for i, _ in sorted(want[r])]) for r in rounds])
            if fast is not None:
                for r, rows in zip(rounds, fast):
                    for (_, k), row in zip(sorted(want[r]), rows):
                        res[k] = row
                return res

            def one(r):
                rd = P['rounds'][r]
                ks = sorted(want[r])
                rows = self._walk(rd['id'], rd['ev'], [i for i, _ in ks])
                for (_, k), row in zip(ks, rows):
                    res[k] = row
            with ThreadPoolExecutor(workers()) as ex:
                list(ex.map(one, want))
            return res

    def logits_final(self, js):
        """每个局面（一局牌谱到某一刻为止）最后那一刻的 logits"""
        with self._lock:
            def stops(j):
                last = j['ev'][-1]
                n = len(j['ev'])
                return [n - 2, n - 1] if last.get('type') == 'reach' and last.get('actor') == j['id'] else [n - 1]
            fast = self._gpu_walk([(j['id'], j['ev'], stops(j)) for j in js]) if js else None
            if fast is not None:
                return np.array([np.where(np.isnan(r[-1]), -np.inf, r[-1]) for r in fast])

            def one(j):
                ev = j['ev']
                last = ev[-1]
                if last.get('type') == 'reach' and last.get('actor') == j['id']:
                    return self._walk(j['id'], ev, [len(ev) - 2, len(ev) - 1])[1]
                return self._walk(j['id'], ev, [len(ev) - 1])[0]
            with ThreadPoolExecutor(workers()) as ex:
                rows = list(ex.map(one, js))
            return np.array([np.where(np.isnan(r), -np.inf, r) for r in rows]) if rows else np.zeros((0, self.n))


class _Gpu:
    """显卡版 Miai 的工作进程（在 PyTorch 组件的 Python 里运行 prototype/miai_gpu/worker.py）"""
    WORKER = os.path.join(os.path.dirname(HERE), 'miai_gpu', 'worker.py')

    def __init__(self, python, dll, model, bot, east=False, players=4):
        self.cmd = [python, '-I', '-X', 'utf8', self.WORKER, '--dll', os.path.abspath(dll), '--model', os.path.abspath(model), '--bot', bot, '--players', str(players)] + ['--east'] * bool(east)
        self.p, self.info = None, {}
        self._said = deque(maxlen=20)
        self._reader = None
        self._lock = threading.Lock()

    def _last_words(self):
        if self._reader:
            self._reader.join(5)
        self.p = None
        return next((x.strip() for x in reversed(self._said) if x.strip()), '?')

    def ask(self, items):
        with self._lock:
            if self.p is None or self.p.poll() is not None:
                self._said.clear()
                self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                          encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                self._reader = threading.Thread(target=self._said.extend, args=(self.p.stderr,), daemon=True)
                self._reader.start()
                line = self.p.stdout.readline()
                if not line:
                    raise RuntimeError(f'worker did not start: {self._last_words()}')
                self.info = json.loads(line)
            try:
                self.p.stdin.write(json.dumps({'items': items}) + '\n')
                self.p.stdin.flush()
                line = self.p.stdout.readline()
            except OSError:
                line = ''
            if not line:
                raise RuntimeError(f'worker exited: {self._last_words()}')
        out = json.loads(line)
        if 'error' in out:
            raise RuntimeError(out['error'])
        if out.get('errors'):
            raise RuntimeError('; '.join(map(str, out['errors'])))
        return out['rows']

    def close(self):
        with self._lock:
            if self.p and self.p.poll() is None:
                try:
                    self.p.stdin.close()
                    self.p.wait(10)
                except Exception:
                    self.p.kill()
            self.p = None
