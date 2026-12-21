"""核对三人麻将的 AI。动了 py/hakugin.py、py/miai.py、miai_gpu/worker.py 才需要跑。用自带的三人示例牌谱。

  python prototype/tests/sanma_check.py                         白銀：手写的 JAX 实现和官方 PyTorch 逐数值对照
        要装 torch，并把 https://github.com/Nagarashima/sanma-mahjong-ai-hakugin 放在 vendor/hakugin（只用它的 mortal/model_v8.py）
  python prototype/tests/sanma_check.py <Miai 三人模型 .safetensors> <libmikiri_c.dll> [装好 PyTorch 显卡版的 python]
        Miai：合法动作要和 libriichi 一样；给了第三个参数就再和显卡版对照
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(HERE, 'py')]
import numpy as np  # noqa: E402
import mortal_net  # noqa: E402
import run  # noqa: E402
import sanma  # noqa: E402

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
bad = 0


def ck(name, ok, note=''):
    global bad
    bad += not ok
    print('通过' if ok else '失败', name, note)


Ps = []
with tempfile.TemporaryDirectory() as t:
    for seat in range(3):
        f = os.path.join(t, f'{seat}.json')
        run.node('prep', os.path.join(ROOT, 'app', 'demo', 'sanma.json'), seat, f)
        Ps.append(run.loadj(f))
pts = [sanma.candidates(P) for P in Ps]

if len(sys.argv) == 1:
    import torch

    import hakugin
    import loadpth

    sys.path.insert(0, os.path.join(ROOT, 'vendor', 'hakugin', 'mortal'))
    from model_v8 import build_v8_from_ckpt

    path = mortal_net.CFG['weights_3p']
    path = path if os.path.isabs(path) else os.path.join(HERE, path)
    ck_ = torch.load(path, map_location='cpu', weights_only=True)
    brain, sd, dqn, _ = build_v8_from_ckpt(ck_)
    brain.load_state_dict(sd)
    dqn.load_state_dict({k.removeprefix('_orig_mod.'): v for k, v in (ck_.get('current_dqn') or ck_['dqn']).items()})
    brain.eval(), dqn.eval()
    items = []
    for P, at in zip(Ps, pts):
        want = set(at)
        items += [s.encode_obs(sanma.VERSION, False) for r, rd in enumerate(P['rounds']) for i, s, _ in sanma.walk(rd['id'], rd['ev']) if (r, i) in want]
    x, m = np.stack([a for a, _ in items]), np.stack([b for _, b in items])
    torch.set_num_threads(8)
    with torch.inference_mode():
        a = np.concatenate([dqn(brain(torch.from_numpy(x[i : i + 64])), torch.from_numpy(m[i : i + 64])).numpy() for i in range(0, len(x), 64)])
    b = hakugin.default().q(items)
    err = np.abs(np.where(m, a, 0) - np.where(m, b, 0)).max()
    ck(f'白銀 {len(items)} 个局面', err < 1e-3 and (a.argmax(1) == b.argmax(1)).all(), f'最大误差 {err:.1e}')
else:
    import miai

    model, dll = sys.argv[1:3]
    gpu = {'python': sys.argv[3]} if len(sys.argv) > 3 else None
    cpu = miai.Miai(model, dll, 'B')
    ck('人数和等价写法', cpu.players == 3 and len(cpu.swaps) == 4)
    A = [cpu.logits_at(P, at) for P, at in zip(Ps, pts)]
    n = extra = lost = 0
    for P, at, q in zip(Ps, pts, A):
        want = {k: i for i, k in enumerate(at)}
        for r, rd in enumerate(P['rounds']):
            for i, s, _ in sanma.walk(rd['id'], rd['ev']):
                if (r, i) in want:
                    mask = np.zeros(sanma.N, bool)
                    mask[sanma.FROM44[s.encode_obs(sanma.VERSION, False)[1]]] = True
                    ok = np.isfinite(q[want[r, i]])
                    n, extra, lost = n + 1, extra + (ok & ~mask).any(), lost + (mask & ~ok).any()
    ck(f'Miai {n} 个局面的合法动作和 libriichi 一样', not extra and not lost, f'多 {extra}，少 {lost}')
    if gpu:
        g = miai.Miai(model, dll, 'B', gpu)
        B = [g.logits_at(P, at) for P, at in zip(Ps, pts)]
        g.close()
        a, b = np.concatenate(A), np.concatenate(B)
        ok = np.isfinite(a)
        err = np.abs(np.where(ok, a, 0) - np.where(ok, b, 0)).max()
        ck('显卡版和原生相同', (ok == np.isfinite(b)).all() and (a.argmax(1) == b.argmax(1)).all() and err < 0.02, f'最大差 {err:.1e}')
print('全部通过' if not bad else f'{bad} 项失败')
sys.exit(bool(bad))
