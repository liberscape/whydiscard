"""只读数据、不跑推理地认出一份权重是什么：Mortal 的版本和结构，或者 Mikiri（Miai）模型的说明。
不依赖 jax，扫描模型文件夹时用。"""
import json, struct

IN_CHANNELS = {938: 1, 942: 2, 934: 3, 1012: 4}            # 输入通道数 → Mortal 版本（libriichi consts.rs 的 obs_shape）


class WeightError(ValueError):
    """权重文件读不懂。template 是中文模板（界面按它翻译），kw 是要填进去的值"""
    def __init__(self, template, **kw):
        self.template, self.kw = template, kw
        super().__init__(template.format(**kw))


class EngineError(RuntimeError):
    """推理途中出错（目前只有 Mikiri 会这样）。写法同 WeightError"""
    def __init__(self, template, **kw):
        self.template, self.kw = template, kw
        super().__init__(template.format(**kw))


def split_state(s):
    """各种存法 → (主干参数, 输出头参数, 版本或 None, 说明)。
    官方训练存档：{'mortal', 'current_dqn', 'config'}；也接受只有这两组参数、或者扁平地带前缀的存法"""
    if not isinstance(s, dict):
        raise WeightError('不是 Mortal 的权重文件')
    cfg = s.get('config') if isinstance(s.get('config'), dict) else {}
    ver = (cfg.get('control') or {}).get('version')
    for a, b in (('mortal', 'current_dqn'), ('brain', 'dqn'), ('mortal', 'dqn'), ('model', 'dqn')):
        if isinstance(s.get(a), dict) and isinstance(s.get(b), dict):
            return s[a], s[b], ver, f'{a} + {b}'
    for a, b in (('mortal.', 'current_dqn.'), ('brain.', 'dqn.'), ('mortal.', 'dqn.')):
        A = {k[len(a):]: v for k, v in s.items() if isinstance(k, str) and k.startswith(a)}
        B = {k[len(b):]: v for k, v in s.items() if isinstance(k, str) and k.startswith(b)}
        if A and B:
            return A, B, ver, f'{a}* + {b}*'
    for k in ('state_dict', 'model_state_dict', 'weights'):
        if isinstance(s.get(k), dict):
            return split_state({**s[k], **({'config': s['config']} if 'config' in s else {})})
    raise WeightError('找不到 Mortal 的主干和输出头参数')


def arch(m, d=None, ver=None):
    """从参数形状认出结构：版本、通道数、块数"""
    if 'encoder.net.0.weight' not in m:
        raise WeightError('找不到 Mortal 的主干参数')
    conv0 = m['encoder.net.0.weight']
    by_shape = IN_CHANNELS.get(conv0.shape[1])
    if by_shape is None:
        raise WeightError('输入通道数 {n} 不属于已知的 Mortal 版本', n=int(conv0.shape[1]))
    if ver is not None and ver != by_shape:
        raise WeightError('存档里写的是 v{a}，参数形状却是 v{b}', a=ver, b=by_shape)
    blocks = len({k.split('.')[2] for k in m if k.startswith('encoder.net.') and '.res_unit.' in k})
    if not blocks:
        raise WeightError('找不到残差块')
    return {'version': by_shape, 'channels': int(conv0.shape[0]), 'blocks': blocks}


def hakugin_info(m):
    """Hakugin（白銀，三人麻将）V8 的主干参数 → 结构；不是就返回 None"""
    m = {k.removeprefix('_orig_mod.'): v for k, v in m.items()}
    if not {'suit_stem.weight', 'honor_stem.weight', 'suit_pos'} <= set(m) or m['suit_stem.weight'].shape[1] != 780:
        return None
    return {'version': 8, 'channels': int(m['suit_stem.weight'].shape[0]), 'blocks': 1 + max(int(k.split('.')[1]) for k in m if k.startswith('blocks.'))}


def mikiri_header(path):
    """读 safetensors 文件头里 Mikiri 写的说明；不是 Mikiri 的模型返回 None"""
    try:
        with open(path, 'rb') as f:
            n = struct.unpack('<Q', f.read(8))[0]
            if n > 1 << 24:
                return None
            meta = json.loads(f.read(n)).get('__metadata__') or {}
        info = json.loads(meta.get('mikiri') or 'null')
        return info if isinstance(info, dict) and info.get('schema') == 'mikiri_v1' else None
    except (OSError, ValueError, struct.error):
        return None
