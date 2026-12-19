"""M1：把手写推理（py/mortal_net.py）和官方 PyTorch 模型（vendor/Mortal/mortal/model.py）逐数值核对。

用法: python tests/compare_official.py [--limit 2000] [--others 300]
除了默认权重，还会核对 ~/.nazekiru/models 下的每一份 .pth，以及用官方代码随机生成的 v1～v4 权重
（随机权重没有意义，只用来确认每个版本的结构都写对了；BN 的统计量也随机化，否则写错归一化查不出来）。
需要额外安装 CPU 版 torch，见 requirements-dev.txt。平时使用本软件不需要 torch。

局面来源：公开的 AI 自我对局（四家视角，含杠和副露）；若有私有样本，再加上样本的全部决策，
以及难局做要素剥离后的改动局面（产品真正依赖的输入）。
"""
import argparse, glob, json, os, random, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROTO = os.path.dirname(HERE)
ROOT = os.path.dirname(PROTO)
sys.path.insert(0, PROTO)

import numpy as np
import torch
import run
import mortal_net as ours

sys.path.insert(0, os.path.join(ROOT, 'vendor', 'Mortal', 'mortal'))
from model import DQN, Brain  # 官方代码

# 里程碑要求 <1e-2，但那个门槛太松：故意把归一化常数 1e-3 写错成 1e-5，误差也只有 4.6e-3，三组里两组会漏过去。
# 正确实现的误差在 1e-5 量级，所以用 1e-4。
MAX_ERROR = 1e-4


def official_model(path=None):
    state = torch.load(path or ours._p(ours.CFG['weights']), weights_only=True, map_location='cpu')
    A = ours.arch(state['mortal'], state['current_dqn'])         # 精简存档没有 config，结构从形状读
    version = A['version']
    brain = Brain(version=version, conv_channels=A['channels'], num_blocks=A['blocks']).eval()
    dqn = DQN(version=version).eval()
    brain.load_state_dict(state['mortal'])   # 默认严格匹配，缺一个参数都会报错
    dqn.load_state_dict(state['current_dqn'])

    def q(items, bs=64):
        out = []
        with torch.inference_mode():
            for i in range(0, len(items), bs):
                obs = torch.as_tensor(np.stack([o for o, _ in items[i:i + bs]]), dtype=torch.float32)
                mask = torch.as_tensor(np.stack([m for _, m in items[i:i + bs]]), dtype=torch.bool)
                phi = brain(obs)
                out.append(dqn(phi[0] if version == 1 else phi, mask).numpy())    # v1 的 brain 返回 (mu, logsig)，推理用 mu
        return np.concatenate(out)
    return q, version


def random_checkpoint(version, path, seed):
    """用官方代码随机生成一份小权重（通道 32、块 3），BN 统计量也随机"""
    torch.manual_seed(seed)
    brain, dqn = Brain(version=version, conv_channels=32, num_blocks=3).eval(), DQN(version=version).eval()
    with torch.no_grad():
        for mod in brain.modules():
            if isinstance(mod, torch.nn.BatchNorm1d):
                mod.running_mean.uniform_(-.5, .5); mod.running_var.uniform_(.5, 2); mod.weight.uniform_(.5, 1.5); mod.bias.uniform_(-.3, .3)
    torch.save({'mortal': brain.state_dict(), 'current_dqn': dqn.state_dict(), 'config': {'control': {'version': version}, 'resnet': {'conv_channels': 32, 'num_blocks': 3}}}, path)


def decision_inputs(ev, me, version=4):
    """沿着一局牌谱走一遍，收集这一家所有需要做选择的局面"""
    state = ours.PlayerState(me)
    for e in ev[1:]:
        if state.update(json.dumps(e)).can_act:
            obs, mask = state.encode_obs(version, False)
            if mask.sum() > 1:
                yield obs, mask


def collect(limit, tmp):
    groups = {}
    f = os.path.join(tmp, 'selfplay.json')
    subprocess.run(['node', os.path.join(HERE, 'dump_mjai.js'), f], check=True)
    games = run.loadj(f)
    items = [x for j in games for x in decision_inputs(j['ev'], j['id'])]
    total = len(items)
    random.Random(0).shuffle(items)
    groups[f'AI 自我对局（共 {total} 个，抽取）'] = items[:limit]

    sample = os.path.join(ROOT, 'private', 'sample', 'sample1.json')
    if os.path.exists(sample):
        prep, P, D, _ = run.analyze(sample, 0, tmp)
        groups['私有样本：全部决策'] = [x for r in P['rounds'] for x in decision_inputs(r['ev'], r['id'])]
        pos, var = os.path.join(tmp, 'p.json'), os.path.join(tmp, 'v.json')
        run.dump(pos, run.pick(P, D))
        run.node('strip', prep, pos, var)
        groups['私有样本：剥离要素并对调花色后的局面'] = [
            ours.encode(ours.swap(j, mp)) for q in run.loadj(var) if q['all'] for j in q['all'] for mp in ours.SWAPS]
    return groups, games


def by_version(games, version, limit):
    items = [x for j in games for x in decision_inputs(j['ev'], j['id'], version)]
    random.Random(1).shuffle(items)
    return items[:limit]


def check(name, ours_q, official, items, tol=MAX_ERROR):
    a, b = ours_q(items), official(items)
    legal = np.stack([m for _, m in items]).astype(bool)
    same_legal = bool((np.isfinite(a) == legal).all() and (np.isfinite(b) == legal).all())
    err = np.abs(a[legal] - b[legal])
    same_best = int((a.argmax(1) == b.argmax(1)).sum())
    ok = same_legal and err.max() < tol
    print(f'{"通过" if ok else "失败"} {name}')
    print(f'     局面 {len(items)}，Q 值 {legal.sum()} 个；最大误差 {err.max():.2e}，平均误差 {err.mean():.2e}；'
          f'首选相同 {same_best}/{len(items)}；Q 值范围 {b[legal].min():.2f}～{b[legal].max():.2f}')
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=2000, help='自我对局最多抽多少个局面')
    ap.add_argument('--others', type=int, default=300, help='其他权重和随机权重各核对多少个局面')
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    official, _ = official_model()
    failed = False
    with tempfile.TemporaryDirectory() as tmp:
        groups, games = collect(args.limit, tmp)
        for name, items in groups.items():
            failed |= not check(name, ours.q_batch, official, items)
        others = sorted(glob.glob(os.path.join(os.path.expanduser('~'), '.nazekiru', 'models', '**', '*.pth'), recursive=True))
        for i, v in enumerate((1, 2, 3, 4)):
            f = os.path.join(tmp, f'random_v{v}.pth'); random_checkpoint(v, f, i); others.append(f)
        for f in others:
            mine = ours.Mortal(f)
            off, v = official_model(f)
            # 随机权重的 Q 值只有 ±0.1 左右，门槛按比例收紧到 1e-6
            failed |= not check(f'{os.path.basename(f)}（v{v}，{mine.info["channels"]} 通道 {mine.info["blocks"]} 块）', mine.q, off, by_version(games, v, args.others),
                                1e-6 if f.startswith(tmp) else MAX_ERROR)
    print('\n' + (f'有误差超过 {MAX_ERROR} 的情况，需要修正 mortal_net.py' if failed else f'全部通过：最大误差都小于 {MAX_ERROR}'))
    sys.exit(failed)


if __name__ == '__main__':
    main()
