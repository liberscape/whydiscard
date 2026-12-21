"""用 PyTorch 在显卡上算 Miai（Mikiri 格式的模型），给为何切用。

Mikiri 引擎（MIT）的原生库只用 CPU。它的网页版把“读牌谱、编码成输入”和“网络计算”分开：编码在 WASM 里，网络在 WebGPU 上。
这里照同样的分法：编码用原生库的投影接口（mikiri_projector_step：喂一个 mjai 事件，出一帧输入和合法动作表），
网络按 Mikiri 公开的规范（spec/format_v1.md §4，参考实现 bindings/web/src/reference_backend.ts）用 PyTorch 实现，
一局的所有帧一次算完，几个局面并成一批。权重是 BF16，展开成 FP32 计算，时间方向的 K/V 按规范舍入到 BF16，和原生库的算法相同。
和原生库逐数值对照的结果见 tests/miai_gpu_check.py。

在 PyTorch 组件的 Python 里运行（~/.nazekiru/components/riichilm/venv），和主程序用 JSON 行通信：
  启动：worker.py --dll <libmikiri_c.dll> --model <.safetensors> --bot <顺位设定> [--players 3] [--device auto|cuda|cpu]
        → {"ready": true, "device": ..., "gpu": ...}
  请求：{"items": [{"seat": s, "ev": [这一局从 start_game、start_kyoku 起的事件], "stops": [要取结果的事件下标，升序]}]}
  回答：{"rows": [[每个 stop 一项：{"L": [46], "R": [46]}（没有的动作是 null）或 null（这里不用选）]]}
        L 是 46 个动作（三人麻将 47 个，最后一个是拔北）的 logit（同一动作的几种打法取 logsumexp），R 是“立直并切某张”按切哪张合并后的 logit
"""
import argparse
import ctypes
import json
import math
import sys

ACT = ['1m', '2m', '3m', '4m', '5m', '6m', '7m', '8m', '9m', '1p', '2p', '3p', '4p', '5p', '6p', '7p', '8p', '9p',
       '1s', '2s', '3s', '4s', '5s', '6s', '7s', '8s', '9s', 'E', 'S', 'W', 'N', 'P', 'F', 'C', '5mr', '5pr', '5sr']
OTHER = {'pon': 41, 'daiminkan': 42, 'ankan': 42, 'kakan': 42, 'hora': 43, 'ryukyoku': 44, 'none': 45, 'kita': 46}
ALPHA = 0.003                       # 输入嵌入的半分旋转角度系数（规范 §4.1；参考实现里是 Math.fround(0.003)）


def lse(a, b):
    if a is None:
        return b
    m = max(a, b)
    return m + math.log(math.exp(a - m) + math.exp(b - m))


def merge(cands, n=46):
    """[(mjai 事件, logit)] → (n 个动作的 logit, 立直后切牌的 logit)，和 prototype/py/miai.py 的 merge 相同"""
    L, R = [None] * n, [None] * n
    for m, x in cands:
        t = m.get('type')
        if t == 'dahai':
            k = ACT.index(m['pai'])
        elif t == 'reach_dahai':
            j = ACT.index(m['pai'])
            R[j] = lse(R[j], x)
            k = 37
        elif t == 'chi':
            p = sorted(int(c[0]) for c in m['consumed'])
            n = int(m['pai'][0])
            k = 38 if n < p[0] else 40 if n > p[1] else 39
        else:
            k = OTHER.get(t)
            if k is None:
                continue
        L[k] = lse(L[k], x)
    return L, R


class Projector:
    """原生库的投影接口：一家视角的 mjai 事件 → 每帧的输入格子和合法动作"""

    def __init__(self, dll, players=4):
        self.players = players
        L = self.lib = ctypes.CDLL(dll)
        vp, cp, i32 = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32
        for name, args, res in (('mikiri_last_error', [], cp), ('mikiri_load_bots', [], i32),
                                ('mikiri_projector_create_v2', [i32, i32, i32, cp, ctypes.POINTER(i32)], vp),
                                ('mikiri_projector_destroy', [vp], None),
                                ('mikiri_projector_step', [vp, cp, i32, ctypes.POINTER(ctypes.c_int16), ctypes.POINTER(ctypes.c_uint8)], cp)):
            f = getattr(L, name)
            f.argtypes, f.restype = args, res
        L.mikiri_load_bots()

    def error(self):
        e = self.lib.mikiri_last_error()
        return e.decode('utf-8', 'replace') if e else '?'

    def frames(self, seat, bot, events, east=False):
        """返回 (cells [帧, keys, slots], masks [帧, actions], 每帧的 [(动作编号, mjai)], 每个事件对应的帧号或 None)"""
        import numpy as np
        shape = (ctypes.c_int32 * 3)()
        p = self.lib.mikiri_projector_create_v2(self.players, seat, int(east), bot.encode(), shape)
        if not p:
            raise RuntimeError(self.error())
        try:
            keys, slots, acts = shape[0], shape[1], shape[2]
            cells, masks, actions, at = [], [], [], []
            for e in events:
                c = np.empty((keys, slots), dtype=np.int16)
                m = np.empty(acts, dtype=np.uint8)
                out = self.lib.mikiri_projector_step(p, json.dumps(e, separators=(',', ':')).encode(), 0,
                                                     c.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),
                                                     m.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)))
                if out is None:
                    raise RuntimeError(self.error())
                d = json.loads(out)
                if e.get('type') in ('start_game', 'start_kyoku') and cells:
                    raise RuntimeError('one round per item')     # 换局会清空时间方向的缓存，一次只算一局
                if d is None:
                    at.append(None)
                    continue
                at.append(len(cells))
                cells.append(c)
                masks.append(m)
                actions.append(d['actions'])
            return np.array(cells).reshape(-1, keys, slots), np.array(masks).reshape(-1, acts), actions, at
        finally:
            self.lib.mikiri_projector_destroy(p)


class Net:
    """Mikiri v1 的 actor 网络（规范 §4）。输入 [B, T, keys, slots] 的格子，输出 [B, T, actions] 的 logit"""

    def __init__(self, path, device):
        import torch
        from safetensors import safe_open
        self.t, self.device = torch, device
        with safe_open(path, framework='pt') as f:
            meta = json.loads(f.metadata()['mikiri'])
            self.w = {k: f.get_tensor(k).to(device=device, dtype=torch.float32) for k in f.keys() if k.startswith('actor.')}
        self.a = a = meta['actor']
        cell = self.w['actor.embed.cell']                                              # 末尾补一行 0，给空格（id = -1）用
        self.cell = torch.cat([cell, torch.zeros(1, cell.shape[1], device=device)])
        if meta.get('encoding') not in ('riichi-4p-2612', 'riichi-3p-2612'):
            raise RuntimeError('unsupported encoding ' + str(meta.get('encoding')))
        half = a['width'] // 2
        import numpy as np
        log_alpha = np.float32(math.log(float(np.float32(ALPHA))))                   # 原生库：float log_alpha = std::log(0.003f)
        inv = (1.0 / a['rope_base'] ** (torch.arange(half, dtype=torch.float64) / half)).to(torch.float32)
        self.entry = (inv * float(log_alpha)).to(device)
        hd = a['temporal_head_dim'] // 2
        self.rope_inv = (1.0 / a['rope_base'] ** (torch.arange(hd, dtype=torch.float64) / hd)).to(torch.float32).to(device)

    def rms(self, x, w=None):
        x = x * self.t.rsqrt((x * x).mean(-1, keepdim=True) + self.a['rms_eps'])
        return x if w is None else x * w

    def forward(self, cells):
        t, a, w = self.t, self.a, self.w
        B, T, K, S = cells.shape
        D = a['width']
        F = t.nn.functional
        ids = cells.long().reshape(-1, S)
        ids = t.where(ids >= 0, ids, a['cell_vocab'])                                  # id = -1 表示空格
        x = F.embedding_bag(ids, self.cell, mode='sum').view(B, T, K, D) + w['actor.embed.key']   # 各格的嵌入相加
        x = rot(x, t.cos(self.entry), t.sin(self.entry))
        pos = t.arange(T, device=self.device, dtype=t.float32)
        ang = pos[:, None] * self.rope_inv[None]                                       # [T, d/2]
        cos, sin = t.cos(ang)[None, :, None, None], t.sin(ang)[None, :, None, None]   # 对 [B, T, K, H, d/2] 广播
        idx = t.arange(T, device=self.device)
        win = (idx[None, :] <= idx[:, None]) & (idx[None, :] > idx[:, None] - a['window'])   # 因果 + 滑动窗口
        Hs, ds = a['spatial_heads'], a['spatial_head_dim']
        Hq, Hk, d = a['temporal_heads'], a['temporal_kv_heads'], a['temporal_head_dim']

        def spatial(p):
            q, k, v = (self.rms(x) @ w[p + '.qkv.weight'].T).view(B, T, K, 3, Hs, ds).unbind(3)
            q, k = self.rms(q, w[p + '.q_norm']), self.rms(k, w[p + '.k_norm'])
            o = F.scaled_dot_product_attention(q.transpose(2, 3), k.transpose(2, 3), v.transpose(2, 3))    # 同一帧内各 key 之间
            o = o.transpose(2, 3).reshape(B, T, K, Hs * ds)
            return o @ w[p + '.output.weight'].T

        def ffn(p):
            h = t.relu(self.rms(x) @ w[p + '.up.weight'].T)
            return (h * h) @ w[p + '.down.weight'].T

        for i in range(a['layers']):
            p = f'actor.blocks.{i}.'
            x = x + spatial(p + 'pre_spatial')
            x = x + ffn(p + 'pre_ffn')
            qkv = self.rms(x) @ w[p + 'temporal.qkv.weight'].T
            q = qkv[..., :Hq * d].view(B, T, K, Hq, d)
            k = qkv[..., Hq * d:(Hq + Hk) * d].view(B, T, K, Hk, d)
            v = qkv[..., (Hq + Hk) * d:].view(B, T, K, Hk, d)
            q = rot(self.rms(q, w[p + 'temporal.q_norm']), cos, sin)
            k = rot(self.rms(k, w[p + 'temporal.k_norm']), cos, sin)
            k, v = k.to(t.bfloat16).float(), v.to(t.bfloat16).float()                  # 时间方向的缓存是 BF16（就近舍入到偶数）
            g = Hq // Hk
            q = q.permute(0, 2, 3, 1, 4)                                                  # [B, K, Hq, T, d]
            k = k.permute(0, 2, 3, 1, 4).repeat_interleave(g, 2)
            v = v.permute(0, 2, 3, 1, 4).repeat_interleave(g, 2)
            o = F.scaled_dot_product_attention(q, k, v, attn_mask=win)                  # 同一 key 在各帧之间
            o = o.permute(0, 3, 1, 2, 4).reshape(B, T, K, Hq * d)
            x = x + o @ w[p + 'temporal.output.weight'].T
            x = x + ffn(p + 'mid_ffn')
            x = x + spatial(p + 'post_spatial')
            x = x + ffn(p + 'post_ffn')

        y = self.rms(x, w['actor.output_norm'])
        tl = y[:, :, :a['tile_keys']] @ w['actor.readout.tile.weight'].T + w['actor.readout.tile.bias']   # [B, T, 34, 20]
        gl = y[:, :, K - 1] @ w['actor.readout.global.weight'].T + w['actor.readout.global.bias']           # [B, T, 4]
        return t.cat([tl.reshape(B, T, -1), gl], -1)


def rot(x, cos, sin):
    """半分旋转：前一半和后一半成对旋转（规范 §4.1、§4.2）"""
    import torch
    h = x.shape[-1] // 2
    x0, x1 = x[..., :h], x[..., h:]
    return torch.cat([x0 * cos - x1 * sin, x1 * cos + x0 * sin], -1)


class Engine:
    def __init__(self, dll, model, bot, device, east=False, players=4):
        import torch
        torch.backends.cuda.matmul.allow_tf32 = False          # 和原生库一样用 FP32 累加，不用 TF32
        torch.backends.cudnn.allow_tf32 = False
        self.torch = torch
        self.proj = Projector(dll, players)
        self.actions = 47 if players == 3 else 46
        self.net = Net(model, device)
        self.bot, self.east = bot, east
        import os
        self.threads = int(os.environ.get('MIAI_THREADS') or max(1, min(8, (os.cpu_count() or 2) - 1)))
        self.seconds = {}
        # 线程池常驻、线程不退出：原生库（MinGW 编译）的线程局部变量在线程退出时清理会弄坏堆（实测 0xC0000374），
        # 所以线程一直留到进程结束，进程用 os._exit 退出
        from concurrent.futures import ThreadPoolExecutor
        self.pool = ThreadPoolExecutor(self.threads)
        self.budget = 150_000                                      # 一批最多多少个“帧×key”，控制显存（8 GB 显卡够用）

    def evaluate(self, items):
        import time
        import numpy as np
        t = self.torch
        t0 = time.time()

        def one(it):
            try:
                return self.proj.frames(it['seat'], self.bot, it['ev'], self.east)
            except Exception as e:
                return e
        prep = list(self.pool.map(one, items))                   # 编码在原生库里，各局面互不相干，多线程并行
        self.seconds = {'project': time.time() - t0}
        rows = [None] * len(items)
        order = sorted((k for k, p in enumerate(prep) if not isinstance(p, Exception) and len(p[0])), key=lambda k: len(prep[k][0]))
        K = self.net.a['keys']
        while order:                                               # 长度相近的局面并成一批
            T = len(prep[order[-1]][0])
            n = max(1, self.budget // (T * K))
            batch, order = order[-n:], order[:-n]
            T = max(len(prep[k][0]) for k in batch)
            cells = np.full((len(batch), T) + prep[batch[0]][0].shape[1:], -1, dtype=np.int16)
            for b, k in enumerate(batch):
                cells[b, :len(prep[k][0])] = prep[k][0]
            with t.inference_mode():
                logits = self.net.forward(t.from_numpy(cells).to(self.net.device)).cpu().numpy()
            for b, k in enumerate(batch):
                rows[k] = (logits[b], prep[k])
        self.seconds['forward'] = time.time() - t0 - self.seconds['project']
        out, errors = [], [f'{type(p).__name__}: {p}' for p in prep if isinstance(p, Exception)]
        for it, r in zip(items, rows):
            if r is None:
                out.append([None] * len(it['stops']))
                continue
            logits, (_, masks, actions, at) = r
            res = []
            for i in it['stops']:
                f = at[i] if i < len(at) else None
                if f is None or not actions[f]:
                    res.append(None)
                    continue
                L, R = merge([(m, float(logits[f][a])) for a, m in actions[f]], self.actions)
                res.append({'L': L, 'R': R})
            out.append(res)
        return out, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dll', required=True)
    ap.add_argument('--model', required=True)
    ap.add_argument('--bot', default='B')
    ap.add_argument('--east', action='store_true')         # 东风战
    ap.add_argument('--players', type=int, default=4)
    ap.add_argument('--device', default='auto')
    A = ap.parse_args()
    import torch
    want = A.device if A.device != 'auto' else ('cuda' if torch.cuda.is_available() else 'cpu')
    device = 'cuda:0' if want == 'cuda' else 'cpu'
    eng = Engine(A.dll, A.model, A.bot, device, A.east, A.players)
    print(json.dumps({'ready': True, 'device': device, 'gpu': torch.cuda.get_device_name(0) if device != 'cpu' else None}), flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            rows, errors = eng.evaluate(json.loads(line).get('items', []))
            out = {'rows': rows, 'errors': errors[:5], 'seconds': {k: round(v, 2) for k, v in eng.seconds.items()}}
        except Exception as e:
            import traceback
            out = {'error': f'{type(e).__name__}: {e}', 'trace': traceback.format_exc()[-1500:]}
        print(json.dumps(out), flush=True)
    sys.stdout.flush()
    import os
    os._exit(0)                                                   # 不清理线程（见 Engine.__init__）


if __name__ == '__main__':
    main()
