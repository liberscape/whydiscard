"""Hakugin（白銀，三人麻将）的 V8 网络，用 JAX 在 CPU 上算。权重用 loadpth 以纯数据方式读取，不执行 pickle 里的代码。

照官方 mortal/model_v8.py（AGPL-3.0）的公式手写的等价实现，和官方 PyTorch 逐数值核对过（tests/sanma_check.py，最大误差 2e-06）。
V8 是 27 种牌的残差块 + 注意力块，对筒索完全对称：筒、索各用同一套参数，再和字牌（含 1万、9万）交换信息。
Q 值的刻度比 Mortal 小得多，倾向 = softmax(Q / 0.2)：0.2 是白銀自己的复盘工具用的温度，换算后首选和次选的差与四麻 Mortal 相近。
"""

import os
from functools import partial

import jax
import jax.numpy as jnp
import numpy as np

import loadpth
import sanma
from mortal_net import CFG, _p, mish
from weights import WeightError, hakugin_info, split_state

TEMPERATURE = 0.2
HONOR = np.array([0, 8, 27, 28, 29, 30, 31, 32, 33])  # 1万、9万和字牌
PIN, SOU = np.arange(9, 18), np.arange(18, 27)
INVARIANT = np.array([0, 8, 27, 28, 29, 30, 31, 32, 33, 37, 38, 39, 40, 41, 42, 43])  # 和筒索无关的动作
# 输入里专门说筒、专门说索的通道，看索子时要互换
PIN_CH = np.array([5, 31, 530, 537, 544, *range(668, 677), *range(702, 711)])
SOU_CH = np.array([6, 32, 531, 538, 545, *range(677, 686), *range(711, 720)])
SWAP = np.arange(780)
SWAP[PIN_CH], SWAP[SOU_CH] = SOU_CH, PIN_CH
BATCHES = (8, 16, 32, 64)


def weights(path):
    """→ (参数, 连续同类块的种类, 结构说明)"""
    try:
        m, d, _, _ = split_state(loadpth.load(path))
    except WeightError:
        raise
    except Exception as e:
        raise WeightError('读不了这个文件（{e}）', e=type(e).__name__) from e
    clean = lambda s: {k.removeprefix('_orig_mod.'): np.asarray(v, np.float32) for k, v in s.items()}
    m, d = clean(m), clean(d)
    info = hakugin_info(m)
    if not info:
        raise WeightError('不是 Hakugin V8 的权重')
    try:
        return *_params(m, d, info['blocks']), info
    except KeyError as e:
        raise WeightError('缺少参数 {name}', name=str(e.args[0])) from e


def _params(m, d, n):
    conv = lambda k: m[k].transpose(2, 1, 0).reshape(-1, m[k].shape[0])  # (出,入,核) → (核×入,出)

    def bn(k):
        g = 1 / np.sqrt(m[k + '.running_var'] + 1e-3)
        return m[k + '.weight'] * g, m[k + '.bias'] - m[k + '.running_mean'] * m[k + '.weight'] * g

    kinds, blocks = [], []
    for i in range(n):
        q = f'blocks.{i}.'
        if q + 'suit_unit.2.weight' in m:
            kinds.append('res')
            unit = lambda u: {'n1': bn(q + u + '_unit.0'), 'c1': conv(q + u + '_unit.2.weight'), 'n2': bn(q + u + '_unit.3'), 'c2': conv(q + u + '_unit.5.weight')}
            ca = {a: m[f'{q}ca.mlp.{b}'] for a, b in (('w0', '0.weight'), ('b0', '0.bias'), ('w1', '2.weight'), ('b1', '2.bias'))}
            blocks.append({'suit': unit('suit'), 'honor': unit('honor'), **ca})
        else:
            kinds.append('attention')
            names = ('norm1.weight', 'norm1.bias', 'qkv.weight', 'proj.weight', 'gamma1', 'norm2.weight', 'norm2.bias', 'mlp.0.weight', 'mlp.0.bias', 'mlp.2.weight', 'mlp.2.bias', 'gamma2')
            blocks.append({k: m[q + k] for k in names})
    runs, i = [], 0  # 连续的同类块叠在一起用 scan 跑，编译快得多
    while i < n:
        j = i
        while j < n and kinds[j] == kinds[i]:
            j += 1
        runs.append((kinds[i], jax.tree.map(lambda *x: np.stack(x), *blocks[i:j])))
        i = j
    head = lambda u: (bn(f'{u}_head_proj.0'), conv(f'{u}_head_proj.2.weight'), m[f'{u}_head_proj.2.bias'])
    W = {
        'runs': [r[1] for r in runs],
        'suit_stem': conv('suit_stem.weight'),
        'honor_stem': conv('honor_stem.weight'),
        'suit_pos': m['suit_pos'].transpose(0, 2, 1),
        'honor_pos': m['honor_pos'].transpose(0, 2, 1),
        'global': (m['global_fc.weight'], m['global_fc.bias']),
        'suit': head('suit'),
        'honor': head('honor'),
        'dqn': {k: v for k, v in d.items() if k != 'inv_act_idxs'},
    }
    return jax.tree.map(jnp.asarray, W), tuple(r[0] for r in runs)


silu = jax.nn.silu
norm = lambda h, p: h * p[0] + p[1]


def conv3(w, x):
    z = jnp.zeros_like(x[:, :1])
    return jnp.concatenate([jnp.concatenate([z, x[:, :-1]], 1), x, jnp.concatenate([x[:, 1:], z], 1)], -1) @ w


def layer_norm(x, w, b):
    m = x.mean(-1, keepdims=True)
    return (x - m) / jnp.sqrt(((x - m) ** 2).mean(-1, keepdims=True) + 1e-5) * w + b


@partial(jax.jit, static_argnums=1)
def forward(W, kinds, obs, mask):
    """obs (B,780,34)，mask (B,44) → Q (B,44)。中间一律是 (批, 牌, 通道)，筒和索叠在批的方向上一起算"""
    n = obs.shape[0]
    X = obs.transpose(0, 2, 1)
    p, s, z = X[:, PIN], X[:, SOU][:, :, SWAP], X[:, HONOR]
    a, b = z[:, :, PIN_CH], z[:, :, SOU_CH]
    z = z.at[:, :, PIN_CH].set(0.5 * (a + b)).at[:, :, SOU_CH].set(jnp.abs(a - b))  # 字牌只看筒索的平均和差的大小，不分哪边是筒
    ps = conv3(W['suit_stem'], jnp.concatenate([p, s])) + W['suit_pos']
    z = z @ W['honor_stem'] + W['honor_pos']

    def res(c, b):
        ps, z = c
        unit = lambda x, q, f: f(q['c2'], mish(norm(f(q['c1'], mish(norm(x, q['n1']))), q['n2'])))
        o, oz = unit(ps, b['suit'], conv3), unit(z, b['honor'], lambda w, x: x @ w)
        every = jnp.concatenate([oz, o[:n], o[n:]], 1)
        g = lambda v: mish(v @ b['w0'].T + b['b0']) @ b['w1'].T + b['b1']
        w = jax.nn.sigmoid(g(every.mean(1)) + g(every.max(1)))[:, None]
        return (ps + o * jnp.concatenate([w, w]), z + oz * w), None

    def attention(c, b):
        ps, z = c
        t = jnp.concatenate([z, ps[:n], ps[n:]], 1)
        C = t.shape[-1]
        q, k, v = (layer_norm(t, b['norm1.weight'], b['norm1.bias']) @ b['qkv.weight'].T).reshape(n, 27, 3, 8, C // 8).transpose(2, 0, 3, 1, 4)
        o = jax.nn.softmax(q @ k.transpose(0, 1, 3, 2) / np.sqrt(C // 8), -1) @ v
        t = t + b['gamma1'] * (o.transpose(0, 2, 1, 3).reshape(n, 27, C) @ b['proj.weight'].T)
        h = silu(layer_norm(t, b['norm2.weight'], b['norm2.bias']) @ b['mlp.0.weight'].T + b['mlp.0.bias'])
        t = t + b['gamma2'] * (h @ b['mlp.2.weight'].T + b['mlp.2.bias'])
        return (jnp.concatenate([t[:, 9:18], t[:, 18:]]), t[:, :9]), None

    c = (ps, z)
    for k, b in zip(kinds, W['runs']):
        c, _ = jax.lax.scan(res if k == 'res' else attention, c, b)
    ps, z = c
    head = lambda x, q: mish(mish(norm(x, q[0])) @ q[1] + q[2])
    h, hz = head(ps, W['suit']), head(z, W['honor'])
    hp, hs = h[:n], h[n:]
    flat = lambda x: x.transpose(0, 2, 1).reshape(n, -1)
    G = jnp.concatenate([flat(hz), flat(0.5 * (hp + hs)), flat(jnp.abs(hp - hs)), jnp.concatenate([hz, hp, hs], 1).max(1)], 1)
    G = mish(G @ W['global'][0].T + W['global'][1])
    D = W['dqn']
    fc = lambda k, x: x @ D[k + '.weight'].reshape(D[k + '.weight'].shape[:2]).T + D[k + '.bias']
    g = silu(fc('g_ctx.0', G))
    g = jnp.concatenate([g, g])
    tiles = fc('suit_adv_head.2', silu(fc('suit_adv_head.0', jnp.concatenate([h, jnp.broadcast_to(g[:, None], (2 * n, 9, g.shape[-1]))], -1))))[..., 0]
    reds = fc('aka5_adv_head.2', silu(fc('aka5_adv_head.0', jnp.concatenate([h[:, 4], g], -1))))[:, 0]
    adv = jnp.zeros((n, 44)).at[:, INVARIANT].set(fc('inv_adv_head', G))
    adv = adv.at[:, PIN].set(tiles[:n]).at[:, SOU].set(tiles[n:]).at[:, 35].set(reds[:n]).at[:, 36].set(reds[n:])
    mean = jnp.where(mask, adv, 0).sum(-1, keepdims=True) / jnp.maximum(mask.sum(-1, keepdims=True), 1)
    return jnp.where(mask, fc('v_head', G) + adv - mean, -jnp.inf)


class Hakugin:
    kind, players = 'hakugin', 3
    swaps = sanma.SWAPS_SAME_SUITS

    def __init__(self, path):
        self.path = path
        self.W, self.kinds, self.info = weights(path)

    def q(self, items):
        """items: [(obs(780,34), mask(44)), ...] → 原始的 Q (n,44)"""
        out, most = [], BATCHES[-1]
        for i in range(0, len(items), most):
            part = items[i : i + most]
            size = next(b for b in BATCHES if b >= len(part))  # 补齐到几种固定的大小，免得每个大小都重新编译
            x, m = np.zeros((size, 780, 34), np.float32), np.ones((size, 44), bool)
            for t, (a, b) in enumerate(part):
                x[t], m[t] = a, b
            out.append(np.asarray(forward(self.W, self.kinds, x, m))[: len(part)])
        return np.concatenate(out) if out else np.zeros((0, 44))

    def logits(self, items):
        """→ (n,47)，动作编号见 sanma.py"""
        out = np.full((len(items), sanma.N), -np.inf)
        out[:, sanma.FROM44] = self.q(items) / TEMPERATURE
        return out

    def logits_final(self, js):
        items = []
        for j in js:
            for _, s, _ in sanma.walk(j['id'], j['ev']):
                pass
            items.append(s.encode_obs(sanma.VERSION, False))
        return self.logits(items)

    def logits_at(self, P, points):
        """P：prep 的结果；points：[(局, 事件号)]，按顺序"""
        want, items = {}, []
        for r, i in points:
            want.setdefault(r, set()).add(i)
        for r, rd in enumerate(P['rounds']):
            if r in want:
                items += [s.encode_obs(sanma.VERSION, False) for i, s, _ in sanma.walk(rd['id'], rd['ev']) if i in want[r]]
        return self.logits(items)


_default = None


def default():
    """config 里写的三麻权重（命令行和测试用）"""
    global _default
    if _default is None:
        _default = Hakugin(_p(CFG['weights_3p']))
    return _default


def available():
    return bool(CFG.get('weights_3p')) and os.path.exists(_p(CFG['weights_3p']))
