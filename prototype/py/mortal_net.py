"""Mortal 推理（JAX/CPU），支持官方 v1～v4 四种结构和任意的块数、通道数。权重用 loadpth 以纯数据方式读取，不执行 pickle 里的代码。
按官方 model.py 手写的等价实现；v4 用真实权重、v1～v4 用随机权重和官方 PyTorch 逐数值核对过（tests/compare_official.py）。"""

import sys, os, json, itertools
from functools import partial
import numpy as np, jax, jax.numpy as jnp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_cfg = os.path.join(ROOT, 'config.json')
with open(_cfg if os.path.exists(_cfg) else os.path.join(ROOT, 'config.example.json'), encoding='utf-8') as _h:
    CFG = json.load(_h)
_p = lambda x: x if os.path.isabs(x) else os.path.normpath(os.path.join(ROOT, x))
sys.path.insert(0, _p(CFG['libriichi_dir']))
sys.path.insert(0, HERE)
import loadpth
from libriichi.state import PlayerState

from weights import IN_CHANNELS, WeightError, EngineError, split_state, arch


def weights(f=None):
    """读权重 → (版本, 参数, 结构说明)。不认识的文件抛 WeightError"""
    try:
        s = loadpth.load(f or _p(CFG['weights']))
    except WeightError:
        raise
    except Exception as e:
        raise WeightError('读不了这个文件（{e}）', e=type(e).__name__) from e
    m, d, ver, how = split_state(s)
    A = arch(m, d, ver)
    v, n = A['version'], A['blocks']
    try:
        return v, _params(m, d, v, n), {**A, 'layout': how}
    except KeyError as e:
        raise WeightError('缺少参数 {name}', name=str(e.args[0])) from e


def _params(m, d, v, n):
    eps = 1e-3 if v >= 3 else 1e-5
    conv = lambda k: jnp.asarray(np.asarray(m[k], np.float32).transpose(2, 1, 0).reshape(-1, m[k].shape[0]))  # (o,i,3)->(3i,o)

    def bn(k):
        v_ = 1 / np.sqrt(m[k + '.running_var'] + eps)
        return jnp.asarray(m[k + '.weight'] * v_), jnp.asarray(m[k + '.bias'] - m[k + '.running_mean'] * m[k + '.weight'] * v_)

    e = lambda k: jnp.asarray(np.asarray(m[f'encoder.net.{k}'], np.float32))
    pre = v >= 2
    first = 1 if pre else 3  # 残差块在 net 里的起始序号
    # 残差块内：pre-activation 是 [norm, actv, conv, norm, actv, conv]，v1 是 [conv, norm, actv, conv, norm]
    ic1, in1, ic2, in2 = (2, 0, 5, 3) if pre else (0, 1, 3, 4)
    b = []
    for i in range(first, first + n):
        r = f'encoder.net.{i}.'
        b.append(
            {
                'n1': bn(r + f'res_unit.{in1}'),
                'c1': conv(r + f'res_unit.{ic1}.weight'),
                'n2': bn(r + f'res_unit.{in2}'),
                'c2': conv(r + f'res_unit.{ic2}.weight'),
                **{
                    k: jnp.asarray(m[r + 'ca.shared_mlp.' + q])
                    for k, q in (('w0', '0.weight'), ('b0', '0.bias'), ('w1', '2.weight'), ('b1', '2.bias'))
                },
            }
        )
    W = {
        'c0': conv('encoder.net.0.weight'),
        'b': jax.tree.map(lambda *x: jnp.stack(x), *b),
        'n': bn(f'encoder.net.{n + 1 if pre else 1}'),
        'c1': conv(f'encoder.net.{n + 3}.weight'),
        'cb': e(f'{n + 3}.bias'),
        'l': e(f'{n + 6}.weight'),
        'lb': e(f'{n + 6}.bias'),
    }
    j = lambda k: jnp.asarray(np.asarray(k, np.float32))
    if v == 1:
        W.update(
            lat=j(m['latent_net.0.weight']),
            latb=j(m['latent_net.0.bias']),
            mu=j(m['mu_head.weight']),
            mub=j(m['mu_head.bias']),
            vw=j(d['v_head.weight']),
            vb=j(d['v_head.bias']),
            aw=j(d['a_head.weight']),
            ab=j(d['a_head.bias']),
        )
    elif v in (2, 3):
        W.update(
            {
                f'{h}{x}': j(d[f'{h}_head.{i}.{p}'])
                for h in 'va'
                for x, i, p in (('w0', 0, 'weight'), ('b0', 0, 'bias'), ('w1', 2, 'weight'), ('b1', 2, 'bias'))
            }
        )
    else:
        W.update(d=j(d['net.weight']), db=j(d['net.bias']))
    return W


mish = lambda x: x * jnp.tanh(jax.nn.softplus(x))
relu = jax.nn.relu


def cv(w, x):
    z = jnp.zeros_like(x[:, :1])
    x = jnp.concatenate([jnp.concatenate([z, x[:, :-1]], 1), x, jnp.concatenate([x[:, 1:], z], 1)], -1)
    n = x.shape
    return (x.reshape(-1, n[-1]) @ w).reshape(n[0], n[1], -1)


@partial(jax.jit, static_argnums=3)
def fwd(W, x, mask, v=4):  # x: (B,34,输入通道)
    act = mish if v >= 2 else relu
    norm = lambda h, p: h * p[0] + p[1]

    def ca(b, r):
        f = lambda u: act(u @ b['w0'].T + b['b0']) @ b['w1'].T + b['b1']
        return r * jax.nn.sigmoid(f(r.mean(1)) + f(r.max(1)))[:, None]

    if v >= 2:  # pre-activation
        h = cv(W['c0'], x)

        def blk(h, b):
            r = cv(b['c1'], act(norm(h, b['n1'])))
            r = cv(b['c2'], act(norm(r, b['n2'])))
            return h + ca(b, r), None

        h, _ = jax.lax.scan(blk, h, W['b'])
        h = act(norm(h, W['n']))
    else:  # v1：post-activation，ReLU
        h = act(norm(cv(W['c0'], x), W['n']))

        def blk(h, b):
            r = norm(cv(b['c2'], act(norm(cv(b['c1'], h), b['n1']))), b['n2'])
            return act(h + ca(b, r)), None

        h, _ = jax.lax.scan(blk, h, W['b'])
    h = act(cv(W['c1'], h) + W['cb'])
    phi = jnp.transpose(h, (0, 2, 1)).reshape(h.shape[0], -1) @ W['l'].T + W['lb']
    if v == 1:
        mu = relu(phi @ W['lat'].T + W['latb']) @ W['mu'].T + W['mub']
        val, a = mu @ W['vw'].T + W['vb'], mu @ W['aw'].T + W['ab']
    elif v in (2, 3):
        phi = mish(phi)
        head = lambda k: mish(phi @ W[k + 'w0'].T + W[k + 'b0']) @ W[k + 'w1'].T + W[k + 'b1']
        val, a = head('v'), head('a')
    else:
        o = mish(phi) @ W['d'].T + W['db']
        val, a = o[:, :1], o[:, 1:]
    am = jnp.where(mask, a, 0).sum(-1, keepdims=True) / mask.sum(-1, keepdims=True)
    return jnp.where(mask, val + a - am, -jnp.inf)


# 动作编号：0-33 牌，34-36 赤5万/饼/索，37 立直，38-40 吃(低/中/高)，41 碰，42 杠，43 和，44 流局，45 过。46 拔北只有三人麻将用（见 sanma.py）
TILE = [f'{n}{s}' for s in 'mps' for n in range(1, 10)] + list('ESWNPFC')
ACT = TILE + ['5mr', '5pr', '5sr', 'reach', 'chi_low', 'chi_mid', 'chi_high', 'pon', 'kan', 'hora', 'ryukyoku', 'pass', 'kita']


BATCHES = (8, 16, 32, 64)


def in_batches(items, shape, acts, run):
    """items: [(编码后的局面, 能做的动作), ...] → (n, acts)。run 是 jax 编译过的网络。
    items 给生成器更快：jax 在后台算着这一批时，接着编码下一批"""
    done = lambda y, k: np.asarray(y)[:k]  # 先取回再切：直接切 jax 的结果，每遇到一个新长度又要编译一次
    out, items = [], iter(items)
    while part := list(itertools.islice(items, BATCHES[-1])):
        size = next(b for b in BATCHES if b >= len(part))  # 补齐到几种固定的大小，免得每个大小都重新编译
        x, m = np.zeros((size, *shape), np.float32), np.ones((size, acts), bool)
        for t, (a, b) in enumerate(part):
            x[t], m[t] = a, b
        if len(out) > 1:
            out[-2] = done(*out[-2]), None  # 最多排两批，免得编码快过计算时越积越多
        out.append((run(jnp.asarray(x), jnp.asarray(m)), len(part)))
    return np.concatenate([done(*o) for o in out]) if out else np.zeros((0, acts))


class Mortal:
    """一份 Mortal 权重。logits 就是 Q 值，倾向 = softmax(Q)"""

    kind = 'mortal'

    def __init__(self, path=None):
        self.path = path or _p(CFG['weights'])
        self.version, self.W, self.info = weights(self.path)
        self.channels = next(k for k, v in IN_CHANNELS.items() if v == self.version)

    def encode_state(self, s):
        return s.encode_obs(self.version, False)

    def encode(self, j):
        s = PlayerState(j['id'])
        for e in j['ev'][1:]:
            s.update(json.dumps(e))
        return self.encode_state(s)

    def q(self, items):
        """items: [(obs(通道,34), mask(46)), ...] -> Q (n,46)。给生成器更快：jax 在后台算着这一批时，接着编码下一批"""
        return in_batches(((a.T, b) for a, b in items), (34, self.channels), 46, lambda x, m: fwd(self.W, x, m, self.version))

    def logits_final(self, js):
        """每个局面（一局牌谱到某一刻为止）在最后那一刻的 logits"""
        return self.q(self.encode(j) for j in js)

    def logits_at(self, P, points):
        """P：prep 的结果；points：[(局, 事件号)]，按顺序。返回 (n,46)"""
        want = {}
        for r, i in points:
            want.setdefault(r, set()).add(i)

        def states():
            for ri, r in enumerate(P['rounds']):
                if ri not in want:
                    continue
                s = PlayerState(r['id'])
                for i, e in enumerate(r['ev']):
                    if i == 0:
                        continue
                    s.update(json.dumps(e))
                    if i in want[ri]:
                        yield self.encode_state(s)

        return self.q(states())


_DEFAULT = None


def default():
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = Mortal()
    return _DEFAULT


def q_batch(items):
    return default().q(items)


def encode(j):
    return default().encode(j)


TOGETHER = 512  # 一次最多交给 AI 多少个局面

# 花色对调：局面含义不变，用来估计噪声，也用来取平均降噪
SWAPS = [
    {},
    {'m': 'p', 'p': 'm'},
    {'m': 's', 's': 'm'},
    {'p': 's', 's': 'p'},
    {'m': 'p', 'p': 's', 's': 'm'},
    {'m': 's', 's': 'p', 'p': 'm'},
]


def swap_tile(p, mp):
    if p in mp:
        return mp[p]  # 三人麻将的等价写法逐张写明换成什么
    return p if p == '?' or p in 'ESWNPFC' or p not in ACT[:37] else p[0] + mp.get(p[1], p[1]) + p[2:]


def swap(j, mp):
    def f(e):
        e = dict(e)
        for k in ('pai', 'dora_marker'):
            if k in e:
                e[k] = swap_tile(e[k], mp)
        if 'consumed' in e:
            e['consumed'] = [swap_tile(p, mp) for p in e['consumed']]
        if 'tehais' in e:
            e['tehais'] = [[swap_tile(p, mp) for p in h] for h in e['tehais']]
        return e

    out = {'id': j['id'], 'ev': [f(e) for e in j['ev']]}
    if j.get('prefix') is not None:
        out['prefix'] = [f(e) for e in j['prefix']]  # 前几局的事件（只给会看历史的 AI）
    return out


def variant(j, i, s=None):
    """第 i 种等价写法用的局面：剥离“手里的宝牌”时用第 i 套指示牌，“点数状况”拉平后用第 s 套点数（见 turns）。
    换成哪种宝牌、同分时名次怎么排，都会带来和这一手无关的差别，所以轮着用，一起取平均（prototype/lib/common.js 的 doraSwaps、evenScores）"""
    if j.get('marks'):
        marks = iter(j['marks'][i % len(j['marks'])])
        j = {**j, 'ev': [{**e, 'dora_marker': next(marks)} if 'dora_marker' in e else e for e in j['ev']]}
    if s is not None:
        j = {**j, 'ev': [{**e, 'scores': j['scores'][s]} if e['type'] == 'start_kyoku' else e for e in j['ev']]}
    return j


def turns(k, n):
    """k 套点数（自己在同分的几家里排第 1～k）分给 n 种等价写法，第 i 种用哪几套。各套次数相同，或者前后对称（多出来的给中间的名次），平均名次都在正中；
    做不到时（三人麻将 3 种写法、2 种名次）每种写法把每一套都算一遍。只算一种写法的 AI（Akochan）自己会推算终局的名次，用不着，照原样"""
    if n == 1 or not k:
        return [[None]] * n
    r = n % k
    if (k - r) % 2 and r:
        return [[*range(k)]] * n
    return [[i % k] for i in range(n - r)] + [[(k - r) // 2 + i] for i in range(r)]


def swaps_for(ai):
    """要评估哪几种等价写法。三人麻将的 AI 自己带着（sanma.py）；四人是花色排列。神经网络换了花色结果会变，取 6 种的平均；
    搜索式的 Akochan 换花色结果几乎不变（实测差异在 0.05 以内），只算原样一次（标准差记为 0）"""
    return getattr(ai, 'swaps', None) or (SWAPS[:1] if getattr(ai, 'suit_symmetric', False) else SWAPS)


def scores(js, ai=None, red_fallback=True):
    """每个局面里各个动作的 logit（Mortal 是 Q 值，其他 AI 是倾向的对数），形状 (等价写法, 局面, 动作)，
    动作已经换回原来的花色；-inf 是做不了。任意两个动作的比较都从它相减得到，不用为了换一对牌再跑一次。
    red_fallback：布尔值或按局面的布尔列表；剥离宝牌把赤5变成普通5时启用，手动换走赤5的 whatif 则关闭"""
    ai = ai or default()
    if not getattr(ai, 'uses_history', False):
        js = [{k: j[k] for k in ('id', 'ev', 'marks', 'scores') if k in j} for j in js]  # 不看历史的 AI 不用交换前几局
    acts = ACT if getattr(ai, 'players', 4) == 3 else ACT[:46]
    ways = swaps_for(ai)
    back = np.array([[ACT.index(swap_tile(t, mp)) for t in acts] for mp in ways])
    rows = [(i, n, s) for i in range(len(ways)) for n, j in enumerate(js) for s in turns(len(j.get('scores') or ()), len(ways))[i]]
    out, times = np.zeros((len(ways), len(js), len(acts))), np.zeros((len(ways), len(js), 1))
    for a in range(0, len(rows), TOGETHER):  # 各种写法一起算：局面少的时候，比一种一种地算快好几倍
        part = rows[a : a + TOGETHER]
        X = np.asarray(ai.logits_final([swap(variant(js[n], i, s), ways[i]) for i, n, s in part]), float)
        for (i, n, _), x in zip(part, X):
            out[i, n] += x[back[i]]
            times[i, n] += 1
    out /= times  # 同一种写法用了几套点数的，取平均
    if red_fallback:
        mask = np.ones((1, len(js)), bool) if red_fallback is True else np.asarray(red_fallback, bool)[None, :]
        for red in (34, 35, 36):  # 剥离宝牌会把赤5变成普通5，这时“切赤5”要跟着换成“切5”
            x = out[:, :, red]
            out[:, :, red] = np.where(np.isfinite(x) | ~mask, x, out[:, :, ACT.index(ACT[red][:2])])
    return out


def gaps(Q, pairs):
    """Q：scores 的结果；pairs：每个局面的 (a动作名列表, b动作名列表)。算 max L(a) - max L(b)，返回各花色排列的 (均值, 标准差)。
    改动后某一边已经没有合法动作时（例如要切的牌被换掉了），该局面是 nan，由调用方处理"""
    top = lambda side: np.stack([Q[:, i, [ACT.index(t) for t in p[side]]].max(1) for i, p in enumerate(pairs)], 1)
    x, y = top(0), top(1)
    with np.errstate(invalid='ignore'):
        V = np.where(np.isfinite(x) & np.isfinite(y), x - y, np.nan)
    return V.mean(0), V.std(0)


def balance(js, pairs, ai=None, red_fallback=True):
    """scores 和 gaps 一步做完"""
    return gaps(scores(js, ai, red_fallback=red_fallback), pairs)
