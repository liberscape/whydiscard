"""日麻 AI 的管理：找权重、认出是哪个 AI、记住使用者选了哪些、估计同时用几个 AI 的代价。

权重放在 ~/.nazekiru/models/（可以有子文件夹）。prototype/config 里写的默认权重（Mortal 298k）也算一个。
选了哪些记在 ~/.nazekiru/ais.json，排第一个的是主 AI：它决定哪些手算失误、哪些手要拆解，LLM 讲解也只用它。
四人麻将和三人麻将的 AI 不通用，分开选，分析时按牌谱的人数取用。
认出来的结果按 文件路径 + 大小 + 修改时间 缓存在 models/.index-2.json，下次打开不用重新读大文件。
"""
import hashlib
import json
import os
import sys
import shutil
import threading
import uuid
from pathlib import Path

from . import __version__, local
from .i18n import T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = os.path.join(ROOT, 'prototype')
sys.path.insert(0, os.path.join(PROTO, 'py'))

HAKUGIN_URL = 'https://github.com/Nagarashima/sanma-mahjong-ai-hakugin/releases'
# 已知的公开权重：按 SHA-256 认。名字里的说明要三语，所以用 T()
KNOWN = {
    'bfb3a6c072aa0bfd4171a9cdc77cb6c02ae42cde920843f9e5784394f23447d8': {
        'name': 'Mortal 298k', 'by': 'VoidShine', 'license': 'AGPL-3.0', 'url': 'https://huggingface.co/VoidShine/mortal-298k'},
    'ec679c428766af25fe2c0520938fffc7047f6c8016e3930f3b6c61fdabe48559': {
        'name': 'Mortal v3 b40c192', 'by': 'hhim8826', 'license': 'AGPL-3.0', 'url': 'https://huggingface.co/hhim8826/mortal3-b40c192'},
    'e5f6955b6f19007fd65315e53291b36994493046bc118b991b959e9dc596d660': {
        'name': 'Mortal S42', 'by': 'haor', 'license': 'Apache-2.0', 'url': 'https://huggingface.co/haor/Mortal-S42'},
    'bb1ade1c5c0ba916804e006b0d277036c1c118f873a9ac6f00275a751c69a610': {
        'name': 'Mortal style', 'note': '风格微调：多立直', 'by': 'jjeyxb', 'license': 'AGPL-3.0', 'url': 'https://huggingface.co/jjeyxb/mia-mortal-style'},
    '5253d5afec1cdf3ecb92a17bb69ad35e33db5126febd80dde90183361146e791': {
        'name': 'Mortal style', 'note': '风格微调：少立直', 'by': 'jjeyxb', 'license': 'AGPL-3.0', 'url': 'https://huggingface.co/jjeyxb/mia-mortal-style'},
    '00c647edef44bccef45b5df36ee5f2181fc6070bd26253968461dcb3892bae04': {
        'name': 'Miai 2612', 'by': 'nanomena', 'license': 'Miai Model License 1.0', 'url': 'https://github.com/nanomena/mikiri/releases/tag/v2612'},
    'e3dc3a42cfdb15eca6837c9053090e36d111e9603b9b308d05cf6581f870c46d': {
        'name': 'Miai 2612 H', 'by': 'nanomena', 'license': 'Miai Model License 1.0', 'url': 'https://github.com/nanomena/mikiri/releases/tag/v2612'},
    'a5e36dd77e476705a3f0f54f508a3d48d8472cf13945b261e148e90afb12ac24': {
        'name': 'Miai 2612 3P', 'by': 'nanomena', 'license': 'Miai Model License 1.0', 'url': 'https://github.com/nanomena/mikiri/releases/tag/v2612'},
    'c27e0a7fee26574a356437be8bee38cbdebe297a496de0f371c766d1c4e3d29b': {
        'name': 'Hakugin V8', 'by': 'Nagarashima', 'license': 'CC-BY-NC-SA-4.0', 'url': HAKUGIN_URL},
    '738e0d6e3c0ce9671629554ad39abd147d2ffbac676e80b194c83f2acc0fea20': {
        'name': 'Mortal 582500', 'by': 'Yuchen1457', 'license': 'AGPL-3.0', 'url': 'https://huggingface.co/Yuchen1457/mortal-582500'},
    'c1755c33d8c04b789ff04309092fc8a207bb20d48a79c949af3e5123f10da790': {
        'name': 'Janri v1', 'note': 'PPO 强化学习', 'by': 'GrandDuke1106', 'license': 'MIT', 'url': 'https://github.com/GrandDuke1106/Janri/releases'},
    'fc98c65d91c1881a29a6f09950b25189db028753c03062c39ff5219b24c7e465': {
        'name': 'Janri v1', 'note': '离线学习', 'by': 'GrandDuke1106', 'license': 'MIT', 'url': 'https://github.com/GrandDuke1106/Janri/releases'},
    '521b374e0804fe0a251c760ece3e41bc164ca5e702dd2259c8b065e2a4a1ae1e': {
        'name': 'RiichiLM-Base 1M', 'by': 'Draft12138', 'license': 'CC-BY-NC-4.0', 'url': 'https://huggingface.co/Draft12138/RiichiLM-Base'},
    '1ed015d480b90790cd843c871f8162bbaae3019a408c4a082432b7e5e24a9b86': {
        'name': 'RiichiLM-Base 500K', 'by': 'Draft12138', 'license': 'CC-BY-NC-4.0', 'url': 'https://huggingface.co/Draft12138/RiichiLM-Base'},
}
RIICHILM_KNOWN = {k for k, v in KNOWN.items() if v['name'].startswith('RiichiLM')}
# Akochan 不是一份权重而是一个程序文件夹，按它源码的提交号认（各人编译出的 ai.dll 不会逐字节相同）
AKOCHAN = {'commit': '53188a0b926fbab38177f88c3cd87d554cf412af', 'name': 'Akochan', 'by': 'critter',
           'license': 'akochan 利用規約（非営利）', 'url': 'https://github.com/critter-mj/akochan'}
# 各种类的通称。发给 LLM 用这个，不用文件或版本的名字：名字里的数字（298k、1M）会被它当成数值写进讲解，又被程序拦下
FAMILY = {'mortal': 'Mortal', 'miai': 'Miai', 'janri': 'Janri', 'riichilm': 'RiichiLM', 'akochan': 'Akochan', 'hakugin': 'Hakugin'}
# 不随本软件分发，界面上列出下载页，由使用者自己去下
SOURCES = [
    {'name': 'Mortal 298k', 'url': 'https://huggingface.co/VoidShine/mortal-298k', 'license': 'AGPL-3.0'},
    {'name': 'Mortal v3 b40c192', 'url': 'https://huggingface.co/hhim8826/mortal3-b40c192', 'license': 'AGPL-3.0'},
    {'name': 'Mortal S42', 'url': 'https://huggingface.co/haor/Mortal-S42', 'license': 'Apache-2.0'},
    {'name': 'Mortal style', 'url': 'https://huggingface.co/jjeyxb/mia-mortal-style', 'license': 'AGPL-3.0'},
    {'name': 'Mortal 582500', 'url': 'https://huggingface.co/Yuchen1457/mortal-582500', 'license': 'AGPL-3.0'},
    {'name': 'Janri', 'url': 'https://github.com/GrandDuke1106/Janri/releases', 'license': 'MIT',
     'note': '下载 .safetensors 权重即可，运行所需的程序已随本软件附带'},
    {'name': 'Miai', 'url': 'https://github.com/nanomena/mikiri/releases', 'license': 'Miai Model License 1.0',
     'note': '需要同一页的 Mikiri 引擎（Windows 是 win-x64.zip）和 riichi-4p 模型，放在同一个文件夹'},
    {'name': 'Hakugin（白銀）', 'players': 3, 'url': HAKUGIN_URL, 'license': 'CC-BY-NC-SA-4.0',
     'note': '下载 hakugin-v8-boost1b-best.pth 即可，运行所需的程序已随本软件附带。同一页的其他 V8 权重也能用'},
    {'name': 'Miai', 'players': 3, 'url': 'https://github.com/nanomena/mikiri/releases', 'license': 'Miai Model License 1.0',
     'note': '需要同一页的 Mikiri 引擎（Windows 是 win-x64.zip）和 riichi-3p 模型，放在同一个文件夹'},
    {'name': 'RiichiLM', 'url': 'https://huggingface.co/Draft12138/RiichiLM-Base', 'license': 'CC-BY-NC-4.0',
     'note': '下载 .pt 权重和同名的 .json。第一次选用时，本软件会提示安装它的运行环境（CPU 版约 0.8 GB，NVIDIA 显卡版约 3～4 GB）'},
    {'name': 'Akochan', 'url': 'https://github.com/critter-mj/akochan', 'license': 'akochan 利用規約（非営利）',
     'note': '是程序而不是权重。原页面只有源码，要先用本项目的 packaging/build_akochan.sh 编译出 Windows 版的文件夹（含 akochan_host.exe），再放进模型文件夹。只能用 CPU，比 Mortal 慢得多'},
]
# 实测（示例牌谱 9 局 116 手、12 手攻防难局，32 线程的电脑）：以只用 Mortal 为 1，
# decide = 评估每一手的时间，factor = 算要素表的时间，memory = 最多多占的内存（MB，Miai 算要素表时多线程会短暂多占）
COST = {'mortal': {'decide': 1, 'factor': 1, 'memory': 300}, 'miai': {'decide': 6, 'factor': 50, 'memory': 650},
        'miai-gpu': {'decide': 4, 'factor': 6, 'memory': 1200},        # 借 PyTorch 显卡版组件：示例牌谱评估 5 秒（含启动），要素表 47 秒
        'janri': {'decide': 1, 'factor': 1, 'memory': 200},           # Janri 实测和 Mortal 差不多快（示例牌谱：评估 1.3 秒，要素表 5.5 秒）
        'riichilm': {'decide': 5, 'factor': 11, 'memory': 1500},       # 显卡版（8 GB 的笔记本显卡）：评估 5.7 秒（另加载入约 8 秒），要素表 98 秒
        'riichilm-cpu': {'decide': 16, 'factor': 45, 'memory': 1500},  # CPU 版：评估 20 秒；要素表按显卡版的 4 倍估计
        'akochan': {'decide': 30, 'factor': 12, 'memory': 2000},      # 只能用 CPU：示例牌谱评估 42 秒，要素表约 90 秒（换花色结果不变，只算一次）
        # 三人麻将以只用 Hakugin 为 1（示例牌谱 10 局：评估 0.25 秒，要素表 3.3 秒）。Miai 每秒算 7.4 个局面，显卡版 46 个，但显卡版每次启动要等几秒
        'hakugin': {'decide': 1, 'factor': 1, 'memory': 400}, 'miai-3p': {'decide': 7, 'factor': 47, 'memory': 650},
        'miai-3p-gpu': {'decide': 13, 'factor': 7, 'memory': 1200}}
# 这些 AI 给出的数和 Mortal 不同，界面上要说明本软件怎么把它变成“倾向”
ABOUT = {
    'riichilm': 'RiichiLM 给的是每个动作的概率，直接当作倾向；它还会看本局之前最多 3 局的经过。',
    'akochan': 'Akochan 给的是每个选项的终局顺位分期望，本软件按 0.08 分 = 倾向差 1 换算；换花色结果不变，要素表只算一次。',
    'miai': 'Miai 给的是每个动作的概率，直接当作倾向。',
    'hakugin': 'Hakugin 的评分刻度比 Mortal 小，本软件按它自己的复盘工具，用 0.2 分 = 倾向差 1 换算。',
}
MAX = 3                                    # 最多同时比较几个：界面只有 3 种分得清的颜色（色盲也分得清），再多颜色就会重复
_lock = threading.RLock()
_saving = threading.Lock()
_engines = {}


def folder():
    f = local.home() / 'models'
    f.mkdir(parents=True, exist_ok=True)
    return f


def _default_path(players=4):
    """config 里写的默认权重。三人麻将的可以没有"""
    for name in ('config.json', 'config.example.json'):
        f = os.path.join(PROTO, name)
        if os.path.exists(f):
            with open(f, encoding='utf-8') as h:
                p = json.load(h).get('weights_3p' if players == 3 else 'weights')
            return p and (p if os.path.isabs(p) else os.path.normpath(os.path.join(PROTO, p)))
    return None


def _lib_dir():
    """随软件附带的编译好的库（libriichi、三麻版 libriichi、Janri 封装）所在的文件夹"""
    for name in ('config.json', 'config.example.json'):
        f = os.path.join(PROTO, name)
        if os.path.exists(f):
            with open(f, encoding='utf-8') as h:
                p = json.load(h).get('libriichi_dir') or '../vendor'
            return p if os.path.isabs(p) else os.path.normpath(os.path.join(PROTO, p))
    return os.path.join(ROOT, 'vendor')


def _sha256(path):
    with open(path, 'rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()


def _folder_size(path):
    return sum(os.path.getsize(os.path.join(d, n)) for d, _, ns in os.walk(path) for n in ns)


def _akochan_folders():
    """Akochan 的程序文件夹：按需安装的组件位置，或使用者放进模型文件夹的"""
    import akochan
    out = []
    for f in (local.home() / 'components' / 'akochan', folder()):
        x = akochan.find(str(f))
        if x and os.path.normcase(x) not in {os.path.normcase(y) for y in out}:
            out.append(x)
    return out


def _identify(path):
    """读一份文件，认出是哪种 AI。返回能缓存的信息"""
    import weights
    info = {'sha256': _sha256(path)}
    if path.lower().endswith('.pt'):
        import riichilm
        cfg = riichilm.looks_like(path)
        if cfg or info['sha256'] in RIICHILM_KNOWN:
            cfg = cfg or {}
            return {**info, 'kind': 'riichilm', 'blocks': cfg.get('num_hidden_layers', '?'), 'channels': cfg.get('hidden_size', '?')}
    if path.lower().endswith('.safetensors'):
        import janri
        j = janri.header(path)
        if j:
            c = j['config']
            return {**info, 'kind': 'janri', 'version': j['generation'] or '?', 'blocks': c.get('num_layers', '?'), 'channels': c.get('d_model', '?'),
                    **({'problem': ['目前只支持 Janri v1 的权重（这份是 {g}）', {'g': j['generation'] or '?'}]} if j['generation'] != 'v1' else {})}
        h = weights.mikiri_header(path)
        if not h:
            return {**info, 'kind': None, 'problem': ['不是 Mikiri（Miai）格式的模型', {}]}
        players = (h.get('riichi') or {}).get('players')
        return {**info, 'kind': 'miai', 'players': players, 'detail': h.get('release') or h.get('encoding') or 'Mikiri',
                **({'problem': ['不支持这个人数的麻将模型', {}]} if players not in (3, 4) else {})}
    import loadpth
    try:
        m, d, ver, _ = weights.split_state(loadpth.load(path))
        if h := weights.hakugin_info(m):
            return {**info, 'kind': 'hakugin', 'players': 3, **h}
        a = weights.arch(m, d, ver)
    except weights.WeightError as e:
        return {**info, 'kind': None, 'problem': [e.template, e.kw]}
    except Exception as e:
        return {**info, 'kind': None, 'problem': ['读不了这个文件（{e}）', {'e': type(e).__name__}]}
    return {**info, 'kind': 'mortal', 'version': a['version'], 'channels': a['channels'], 'blocks': a['blocks']}


def _index_file():
    return folder() / '.index-2.json'                       # 0.2.0 以前的叫 .index.json，那时还不认识三人麻将的权重


def _load_index():
    for f, known in ((_index_file(), lambda x: True), (folder() / '.index.json', lambda x: x.get('kind') and not x.get('problem'))):
        try:
            with open(f, encoding='utf-8') as h:
                x = json.load(h)
                return {k: v for k, v in x.items() if known(v)} if isinstance(x, dict) else {}
        except (OSError, ValueError):
            pass
    return {}


def scan(force=False):
    """列出找得到的全部 AI（含不能用的，附原因）。按找到的顺序；默认权重排最前"""
    with _lock:
        import miai
        index, seen, out = ({} if force else _load_index()), set(), []
        files = []
        files += [d for d in map(_default_path, (4, 3)) if d and os.path.exists(d)]
        for root, dirs, names in os.walk(folder()):
            dirs[:] = sorted(x for x in dirs if not x.startswith('.'))
            files += [os.path.join(root, n) for n in sorted(names) if n.lower().endswith(WEIGHT_TYPES)]
        import janri
        dll = {'miai': miai.find_library(str(folder())), 'janri': janri.find_library(_lib_dir(), str(folder()))}
        fresh = {}
        for f in files:
            st = os.stat(f)
            key = os.path.normcase(os.path.abspath(f))
            hit, side = index.get(key), _side_mtime(f)
            if not (hit and hit.get('size') == st.st_size and hit.get('mtime') == st.st_mtime_ns and hit.get('side') == side
                    and (not hit.get('problem') or hit.get('app') == __version__)):          # 以前认不出来的，换了版本再认一次
                hit = {'size': st.st_size, 'mtime': st.st_mtime_ns, 'side': side, 'app': __version__, **_identify(f)}
            fresh[key] = hit
            if hit['sha256'] in seen:
                continue                                    # 同一份文件放了两处，只列一次
            seen.add(hit['sha256'])
            out.append(_entry(f, hit, dll))
        for f in _akochan_folders():
            key = os.path.normcase(os.path.abspath(f)) + '|akochan'
            dll_path = os.path.join(f, 'ai.dll')
            st = os.stat(dll_path)
            hit = index.get(key)
            if not (hit and hit.get('size') == st.st_size and hit.get('mtime') == st.st_mtime_ns):
                import akochan
                hit = {'size': st.st_size, 'mtime': st.st_mtime_ns, 'sha256': _sha256(dll_path), 'kind': 'akochan',
                       'commit': akochan.source_commit(f), 'folder_mb': round(_folder_size(f) / 2**20)}
            fresh[key] = hit
            if hit['sha256'] not in seen:
                seen.add(hit['sha256'])
                out.append(_entry(f, hit, dll))
        try:
            local.write_json(_index_file(), fresh)
        except OSError:
            pass                                            # 只是缓存
        return out


WEIGHT_TYPES = ('.pth', '.pt', '.safetensors')


def _side_mtime(path):
    """RiichiLM 的 .pt 靠旁边同名的 .json 才认得出来：.json 后来才放进去、或者换过，都要重新认。没有就是 None"""
    try:
        return os.stat(os.path.splitext(path)[0] + '.json').st_mtime_ns if path.lower().endswith('.pt') else None
    except OSError:
        return None


def _is_riichilm_config(path):
    try:
        with open(path, encoding='utf-8') as h:
            cfg = json.load(h)
    except (OSError, ValueError):
        return False
    cfg = cfg.get('model', cfg) if isinstance(cfg, dict) else {}
    return cfg.get('name') == 'qwen3' and str(cfg.get('input_schema', '')).startswith('majang-policy')


def add(name, size, read):
    """界面上选的或拖进来的权重：边收边写进模型文件夹，认得出来才留下。read(n) 读下一段。

    返回 scan() 里的那一条（先放 RiichiLM 配套的 .json、还没放 .pt 时返回 {'name', 'sidecar': True}）。文件不能用时抛 ValueError(原因)，不留下任何东西"""
    name = os.path.basename(str(name).replace('\\', '/')).strip().lstrip('.')
    low = name.lower()
    is_json = low.endswith('.json')
    if (not low.endswith(WEIGHT_TYPES) and not is_json) or any(c in '<>:"|?*' or ord(c) < 32 for c in name):
        raise ValueError(T('请选权重文件（.pth、.pt 或 .safetensors）。'))
    tmp = folder() / f'.import-{uuid.uuid4().hex[:8]}'                # 点开头的文件夹不会被扫描到
    tmp.mkdir()
    try:
        with open(tmp / name, 'wb') as h:
            left = size
            while left > 0:
                b = read(min(left, 1 << 20))
                if not b:
                    raise ValueError(T('文件没有读完整，请再试一次。'))
                h.write(b)
                left -= len(b)
        if is_json:
            if not _is_riichilm_config(tmp / name):
                raise ValueError(T('请选权重文件（.pth、.pt 或 .safetensors）。'))
            with _lock:
                os.replace(tmp / name, folder() / name)
                pt = os.path.splitext(folder() / name)[0] + '.pt'
                return next((e for e in scan() if os.path.normcase(e['file']) == os.path.normcase(pt)), {'name': name, 'sidecar': True})
        if low.endswith('.pt'):
            side = folder() / (Path(name).stem + '.json')
            if side.exists():
                shutil.copyfile(side, tmp / side.name)
        info = _identify(str(tmp / name))
        if info.get('problem'):
            if low.endswith('.pt') and not side.exists():
                raise ValueError(T('认不出这个 .pt 文件。如果是 RiichiLM 的权重，请和配套的同名 .json 一起放入；不是的话，可能没有下载完整，请重新下载。'))
            why = T(info['problem'][0], **info['problem'][1])
            raise ValueError(T('这个文件不能用：{why}。可能没有下载完整，请重新下载。', why=why))
        with _lock:
            if not any(e['sha256'] == info['sha256'] for e in scan()):
                dest, n = folder() / name, 2
                while dest.exists():
                    dest, n = folder() / f'{Path(name).stem} ({n}){Path(name).suffix}', n + 1
                os.replace(tmp / name, dest)
            return next(e for e in scan() if e['sha256'] == info['sha256'])
    except OSError as e:
        raise ValueError(T('写不进模型文件夹（{e}）。请检查磁盘空间。', e=e.strerror or type(e).__name__)) from None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _entry(path, hit, dll):
    known = KNOWN.get(hit['sha256'], {})
    kind = hit.get('kind')
    problem = hit.get('problem')                          # [中文模板, 参数]
    if kind == 'miai' and not problem and not dll['miai']:
        problem = ['找不到 Mikiri 引擎：把 Mikiri 的 win-x64.zip（或解压后的文件夹）放进模型文件夹', {}]
    if kind == 'janri' and not problem and not dll['janri']:
        problem = ['找不到 Janri 的运行库 nazekiru_janri.dll，这一版软件可能不完整', {}]
    need, cost = None, COST.get(kind)
    if kind == 'riichilm':
        from . import components
        rl = components.riichilm()
        if not rl and not problem:
            need, problem = 'riichilm', ['要先安装 RiichiLM 的运行环境', {}]
        if rl and rl['variant'] == 'cpu':
            cost = COST['riichilm-cpu']
    boost = None
    if kind == 'miai' and not problem:
        if _torch_gpu():
            cost = COST['miai-gpu']
        else:
            from . import components
            g = components.gpu()
            boost = 'riichilm' if g and g.get('variant') else None       # 有显卡但没装显卡版组件：提示可以装来加速
    if kind == 'akochan':
        known = {k: v for k, v in AKOCHAN.items() if k != 'commit'} if hit.get('commit') == AKOCHAN['commit'] else {'name': 'Akochan', 'license': AKOCHAN['license'], 'url': AKOCHAN['url']}
        if os.name != 'nt' and not problem:
            problem = ['Akochan 目前只有 Windows 版', {}]
    players = 3 if hit.get('players') == 3 else 4
    if kind == 'miai' and players == 3:
        cost = COST['miai-3p-gpu' if cost is COST['miai-gpu'] else 'miai-3p']
    if players == 3 and kind in ('hakugin', 'miai') and not problem and not _sanma_library():
        problem = ['找不到三人麻将的引擎 sanma/libriichi.pyd，这一版软件可能不完整', {}]
    if kind == 'mortal':
        detail = T('Mortal v{v} · {c} 通道 × {b} 块', v=hit['version'], c=hit['channels'], b=hit['blocks'])
    elif kind == 'hakugin':
        detail = T('Hakugin v{v} · {c} 通道 × {b} 块', v=hit['version'], c=hit['channels'], b=hit['blocks'])
    elif kind == 'janri':
        detail = T('Janri {v} · {b} 层 × {c} 维', v=hit['version'], c=hit['channels'], b=hit['blocks'])
    elif kind == 'riichilm':
        from . import components
        rl = components.riichilm()
        detail = T('RiichiLM · Qwen3 {b} 层 × {c} 维', b=hit['blocks'], c=hit['channels']) + (
            ' · ' + (T('用 CPU') if rl['variant'] == 'cpu' else T('用显卡')) if rl else '')
    elif kind == 'akochan':
        detail = T('Akochan · 搜索式 AI，只用 CPU') + ('' if hit.get('commit') == AKOCHAN['commit'] else ' · ' + T('源码版本 {c}', c=(hit.get('commit') or '?')[:8]))
    else:
        detail = (hit.get('detail') or '') + (' · ' + T('用显卡') if kind == 'miai' and not problem and _torch_gpu() else '')
    return {
        'id': hit['sha256'][:12], 'sha256': hit['sha256'], 'kind': kind, 'players': players, 'file': path, 'dll': dll.get(kind), 'need': need, 'boost': boost, 'cost': cost,
        'about': T(ABOUT[kind]) if kind in ABOUT else None,
        'name': known.get('name') or os.path.splitext(os.path.basename(path))[0], 'note': T(known['note']) if known.get('note') else None,
        'by': known.get('by'), 'license': known.get('license'), 'url': known.get('url'), 'known': bool(known),
        'detail': detail, 'size_mb': hit.get('folder_mb') or round(hit['size'] / 2**20), 'problem': T(problem[0], **problem[1]) if problem else None,
        'default': os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(_default_path(players) or '')),
    }


def _sanma_library():
    """三人麻将要用的引擎。白銀靠它推理，Miai 三人模型也要靠它找出要做选择的局面"""
    d = os.path.join(_lib_dir(), 'sanma')
    return any(os.path.exists(os.path.join(d, 'libriichi' + x)) for x in ('.pyd', '.so'))


# ---------- 使用者的选择 ----------
def _settings_file():
    return local.home() / 'ais.json'


def settings():
    try:
        with open(_settings_file(), encoding='utf-8') as h:
            s = json.load(h)
    except (OSError, ValueError):
        s = {}
    out = {}
    for players, (sel, bot) in KEYS.items():                  # 四人的键名和以前一样，三人的另外两个
        x = s.get(sel)
        out[sel] = [v for v in x if isinstance(v, str)] if isinstance(x, list) else None
        out[bot] = s.get(bot) if s.get(bot) in BOTS[players] else 'B'
    return out


KEYS = {4: ('selected', 'bot'), 3: ('selected_3p', 'bot_3p')}
BOTS = {4: ('A', 'B', 'C', 'H'), 3: ('A', 'B', 'C')}


def bot(players=4):
    """Miai 的顺位设定"""
    return settings()[KEYS[players][1]]


def save(selected=None, bot=None, players=4):
    if players not in KEYS:
        raise ValueError
    sel, which = KEYS[players]
    if selected is not None and (not isinstance(selected, list) or not all(isinstance(x, str) for x in selected) or len(set(selected)) != len(selected) or len(selected) > MAX):
        raise ValueError
    if bot is not None and bot not in BOTS[players]:
        raise ValueError
    with _saving:                              # 接连点几下时，读和写之间不能插进另一次
        s = settings()
        if selected is not None:
            s[sel] = selected
        if bot is not None:
            s[which] = bot
        local.write_json(_settings_file(), s)
    return s


def chosen(entries=None, players=4):
    """分析几人麻将要用的 AI（能用的才算），第一个是主 AI。没选过就用默认的：四人 Mortal，三人 Hakugin"""
    entries = scan() if entries is None else entries
    usable = {e['id']: e for e in entries if e['kind'] and not e['problem'] and e['players'] == players}
    sel = settings()[KEYS[players][0]]
    out = [usable[i] for i in (sel or []) if i in usable][:MAX]
    if not out:
        out = [e for e in usable.values() if e['default']][:1] or sorted(usable.values(), key=lambda e: COST[e['kind']]['factor'])[:1]
    return out


def bots(entries=None, players=4):
    """Miai 可选的顺位设定和各自的顺位分"""
    import miai
    dll = next((e['dll'] for e in (entries or scan()) if e['kind'] == 'miai' and e['dll'] and e['players'] == players), None)
    if not dll:
        return []
    lib = miai.Library.get(dll)
    return [{'id': b, 'places': lib.scoring(b, players)} for b in lib.bots(players) if b in BOTS[players]]


def estimate(entries):
    """同时用这些 AI 的大致代价：时间是只用一个 Mortal（三人麻将是 Hakugin）的几倍，内存最多多占多少 MB"""
    return {k: sum((e.get('cost') or COST[e['kind']])[k] for e in entries) for k in ('decide', 'factor', 'memory')}


def engine(entry):
    """载入（并缓存）一个 AI 的推理对象"""
    if 'engine' in entry:                  # 测试用：直接给好的推理对象
        return entry['engine']
    with _lock:
        which = entry.get('bot') or bot(entry.get('players', 4))       # 回看以前的分析时用当时的顺位设定
        gpu = _torch_gpu() if entry['kind'] == 'miai' else None
        key = (entry['sha256'], entry['file'], (which, bool(entry.get('east'))) if entry['kind'] == 'miai' else None, bool(gpu))
        if key not in _engines:
            if entry['kind'] == 'mortal':
                import mortal_net
                _engines[key] = mortal_net.Mortal(entry['file'])
            elif entry['kind'] == 'hakugin':
                import hakugin
                _engines[key] = hakugin.Hakugin(entry['file'])
            elif entry['kind'] == 'janri':
                import janri
                _engines[key] = janri.Janri(entry['file'], entry['dll'])
            elif entry['kind'] == 'riichilm':
                import riichilm
                from . import components
                rl = components.riichilm() or {}
                _engines[key] = riichilm.RiichiLM(entry['file'], rl.get('python'), rl.get('src'), rl.get('device', 'cpu'))
            elif entry['kind'] == 'akochan':
                import akochan
                _engines[key] = akochan.Akochan(entry['file'])
            else:
                import miai
                _engines[key] = miai.Miai(entry['file'], entry['dll'], which, gpu, entry.get('east'))
        return _engines[key]


def _torch_gpu():
    """装好的 PyTorch 显卡版组件（Miai 也借它用显卡）；没有或只装了 CPU 版返回 None"""
    from . import components
    rl = components.riichilm()
    return rl if rl and rl['variant'] != 'cpu' and components.gpu() and components.gpu().get('variant') else None


def _drop(keys):
    for k in keys:
        e = _engines.pop(k)
        if hasattr(e, 'close'):
            try:
                e.close()
            except Exception:
                pass


def forget(kind):
    """关掉并丢掉某种 AI 已载入的推理对象（换了或删了它的运行环境之后）"""
    with _lock:
        _drop([k for k, v in _engines.items() if getattr(v, 'kind', None) == kind])


def trim(used):
    """只留 used 里的推理对象和设置里选着的 AI，其余关掉"""
    entries = scan()
    files = {(e['sha256'], e['file']) for players in KEYS for e in chosen(entries, players)}
    with _lock:
        _drop([k for k, v in _engines.items() if k[:2] not in files and not any(v is x for x in used)])


def label(entry):
    """界面和过程记录里的名字。Miai 带上顺位设定，否则同一份权重换了设定会认不出来"""
    name = entry['name'] + (f' · {entry["note"]}' if entry.get('note') else '')
    return T('{name}（顺位设定 {bot}）', name=name, bot=bot(entry['players'])) if entry['kind'] == 'miai' else name
