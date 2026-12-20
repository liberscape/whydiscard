"""核对显卡版 Miai（prototype/miai_gpu/worker.py）和 Mikiri 原生库的结果相同。

用法（在本软件的 Python 里运行，要已装好 PyTorch 组件）：
  python prototype/tests/miai_gpu_check.py <Mikiri 模型 .safetensors> <libmikiri_c.dll> [cuda|cpu|auto] [east]
最后写 east 就两边都按东风战算。
在示例牌谱的每一局、每个能选的时点，比较两边 46 个动作的 logit：要求合法动作相同、首选相同、logit 最大差 < 0.02（实测约 0.011：原生在 BF16 舍入的边界上和 FP32 加法顺序不同，logit 本身在 ±10～30 的量级）。
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'prototype', 'py'))
import numpy as np  # noqa: E402
from app import components, service  # noqa: E402
from app.service import Analysis  # noqa: E402
import miai  # noqa: E402
import mortal_net  # noqa: E402

model, dll = sys.argv[1], sys.argv[2]
device = sys.argv[3] if len(sys.argv) > 3 else 'auto'
east = 'east' in sys.argv[4:]
a = Analysis(open(service.DEMO, encoding='utf-8').read(), 2)
try:
    a.wait(600)
    P = a.P
    pts = []
    for r, rd in enumerate(P['rounds']):
        s = mortal_net.PlayerState(rd['id'])
        for i, e in enumerate(rd['ev'][1:], 1):
            if s.update(json.dumps(e)).can_act and s.encode_obs(4, False)[1].sum() > 1:
                pts.append((r, i))
    cpu = miai.Miai(model, dll, 'B', east=east)
    t = time.time(); A = cpu.logits_at(P, pts); tc = time.time() - t
    c = components.riichilm()
    w = subprocess.Popen([c['python'], '-I', os.path.join(ROOT, 'prototype', 'miai_gpu', 'worker.py'), '--dll', dll, '--model', model, '--bot', 'B', '--device', device] + ['--east'] * east,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    info = json.loads(w.stdout.readline())
    want = {}
    for k, (r, i) in enumerate(pts):
        want.setdefault(r, []).append((i, k))
    items = [{'seat': P['rounds'][r]['id'], 'ev': P['rounds'][r]['ev'], 'stops': [i for i, _ in sorted(v)]} for r, v in want.items()]
    t = time.time()
    w.stdin.write(json.dumps({'items': items}) + '\n'); w.stdin.flush()
    out = json.loads(w.stdout.readline()); tg = time.time() - t
    w.stdin.close(); w.wait()
    if 'error' in out:
        print(out); sys.exit(1)
    B = np.full_like(A, np.nan)
    for (r, v), row in zip(want.items(), out['rows']):
        R = None
        for (i, k), x in zip(sorted(v), row):
            e = P['rounds'][r]['ev'][i]
            if e.get('type') == 'reach' and e.get('actor') == P['rounds'][r]['id']:
                B[k] = R if R is not None else np.nan
                continue
            if x is None:
                continue
            B[k] = [-np.inf if y is None else y for y in x['L']]
            R = np.array([-np.inf if y is None else y for y in x['R']])
    both = ~np.isnan(A).all(1) & ~np.isnan(B).all(1)
    fa, fb = np.isfinite(A), np.isfinite(B)
    same_mask = all((fa[k] == fb[k]).all() for k in np.where(both)[0])
    diff = max(np.abs(A[k][fa[k]] - B[k][fa[k]]).max() for k in np.where(both)[0])
    top = np.mean([np.argmax(A[k]) == np.argmax(B[k]) for k in np.where(both)[0]])
    print(info, f'points {len(pts)}, both answered {both.sum()}, only cpu {(~np.isnan(A).all(1) & np.isnan(B).all(1)).sum()}, only gpu {(np.isnan(A).all(1) & ~np.isnan(B).all(1)).sum()}')
    print(f'legal sets same {same_mask}, top1 same {top:.3f}, max |logit diff| {diff:.2e}; native {tc:.1f}s, torch {tg:.1f}s')
    sys.exit(0 if same_mask and top == 1 and diff < 2e-2 else 1)
finally:
    a.close()
