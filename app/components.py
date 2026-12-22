"""按需安装的“组件”：有的日麻 AI 要额外的运行环境，不随安装包附带，使用者选用它时才提示安装。

都放在 ~/.nazekiru/components/（卸载就是删掉对应文件夹，不改系统 PATH，不碰使用者已有的 Python）：
- tools/uv/uv.exe：装 Python 和包用的 uv（从 uv 官方发布页下载，校验 SHA-256）
- python/：uv 装的独立 Python 3.14（RiichiLM 要求 3.14，本软件自己用的 Python 不变）
- riichilm/：PyTorch 运行环境（界面上叫“PyTorch 运行环境”）。先装在 riichilm-new/，装好再换过来。venv 里是 PyTorch（CPU 版或 NVIDIA 显卡版）和 transformers；
  RiichiLM 要它；装的是显卡版时，Miai 也借它在显卡上算（prototype/miai_gpu）；
  src 是固定版本的 RiichiLM 源码（从 GitHub 下载，核对提交号）；component.json 记着装的是哪一版
- akochan/：Akochan 的 Windows 版（packaging/build_akochan.sh 编译；AI 部分不改）

RiichiLM 推理只用到它源码里的分词、投影和推理部分，不需要它自己改过的规则引擎 riichienv（要编译 Rust），所以不装。
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from . import local, models, net, service
from .i18n import T, join, why

UV = {'version': '0.14.0', 'url': 'https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip',
      'sha256': '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f'}
PYTHON = '3.14.7'
RIICHILM = {'repo': 'DRAFT12138/RiichiLM', 'commit': 'db6f7c60d7eac21993f136101a39b64a4513066f'}
PACKAGES = ['transformers==5.19.0', 'numpy==2.5.3']
TORCH = 'torch==2.14.0'
# PyTorch 的三种版本。大小是 2026-12 实测的下载量和装好后的占用（GB，含 Python 和其他包）
VARIANTS = {
    'cpu': {'index': 'https://download.pytorch.org/whl/cpu', 'download': 0.2, 'disk': 0.8},
    'cu130': {'index': 'https://download.pytorch.org/whl/cu130', 'download': 2.1, 'disk': 3.3},   # CUDA 13：驱动 580 以上、RTX 20 系及以后
    'cu126': {'index': 'https://download.pytorch.org/whl/cu126', 'download': 2.7, 'disk': 4.0},   # CUDA 12.6：较旧的驱动或 GTX 10 系等
}
_lock = threading.Lock()
JOB = {}                       # 正在进行（或刚结束）的安装：界面轮询它显示进度


def root():
    return local.home() / 'components'


def _flags():
    return getattr(subprocess, 'CREATE_NO_WINDOW', 0)


# ---------- 显卡 ----------
_gpu = {}


def gpu():
    """有没有能给 PyTorch 用的 NVIDIA 显卡，能用哪个版本。只看一次（nvidia-smi 随显卡驱动安装）"""
    if 'v' in _gpu:
        return _gpu['v']
    out = None
    try:
        p = subprocess.run(['nvidia-smi', '--query-gpu=name,driver_version,compute_cap,memory.total', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True, timeout=15, creationflags=_flags())
        line = p.stdout.strip().splitlines()[0] if p.returncode == 0 and p.stdout.strip() else ''
        name, driver, cc, mem = [x.strip() for x in line.split(',')][:4]
        major = int(driver.split('.')[0])
        cap = float(cc)
        variant = 'cu130' if major >= 580 and cap >= 7.5 else 'cu126' if major >= 528 and cap >= 5.0 else None
        out = {'name': name, 'driver': driver, 'compute': cc, 'memory_mb': int(float(mem)), 'variant': variant,
               'problem': None if variant else T('显卡驱动太旧（{d}），更新驱动后才能用显卡版', d=driver) if cap >= 5.0 else T('这块显卡太旧，PyTorch 已不支持')}
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        out = None
    _gpu['v'] = out
    return out


# ---------- 状态 ----------
def _read(path):
    try:
        with open(path, encoding='utf-8') as h:
            return json.load(h)
    except (OSError, ValueError):
        return None


def _size(path):
    n = 0
    for dirpath, _, names in os.walk(path):
        for x in names:
            try:
                n += os.path.getsize(os.path.join(dirpath, x))
            except OSError:
                pass
    return n


_size_cache = {}


def _cached_size_gb(path, info):
    """安装包体积（GB）：优先读安装时记在 component.json 里的数，老安装缓存一次避免每秒遍历数万文件"""
    if isinstance(info, dict) and isinstance(info.get('size_gb'), (int, float)):
        return info['size_gb']
    try:
        key = (str(path), os.stat(path / 'component.json').st_mtime_ns)
    except OSError:
        return 0
    if key not in _size_cache:
        _size_cache.clear()
        _size_cache[key] = round(_size(path) / 2**30, 1)
    return _size_cache[key]


def riichilm():
    """装好的 RiichiLM 环境：{'python', 'src', 'variant', 'device'}；没装好返回 None"""
    c = root() / 'riichilm'
    info = _read(c / 'component.json')
    py = c / 'venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not info or not py.exists() or not (c / 'src' / 'mahjong').is_dir():
        return None
    return {'python': str(py), 'src': str(c / 'src'), 'variant': info.get('variant'),
            'device': 'cpu' if info.get('variant') == 'cpu' else 'auto', 'commit': info.get('commit'),
            'size_gb': _cached_size_gb(c, info)}


def akochan():
    """装好的 Akochan：所在文件夹，没有返回 None"""
    import akochan as ako
    return ako.find(str(root() / 'akochan'))


def status():
    rl = riichilm()
    with _lock:
        job = dict(JOB) if JOB else None
    if job:
        job.pop('proc', None)
        job['log'] = job.get('log', [])[-200:]
    return {
        'gpu': gpu(),
        'variants': VARIANTS,
        'riichilm': {'installed': bool(rl), 'variant': rl and rl['variant'], 'size_gb': rl['size_gb'] if rl else 0},
        'akochan': {'installed': bool(akochan())},
        'job': job,
    }


# ---------- 安装 ----------
class Cancelled(Exception):
    pass


def _say(text, pct=None):
    with _lock:
        JOB['text'] = text
        JOB['pct'] = pct
        JOB['log'].append(text)
        if JOB.get('cancel'):
            raise Cancelled


def _download(url, dest, sha256=None, label=''):
    import hashlib
    req = urllib.request.Request(url, headers={'User-Agent': 'WhyDiscard'})
    h = hashlib.sha256()
    with net.opener().open(req, timeout=60) as r, open(dest, 'wb') as f:
        total = int(r.headers.get('Content-Length') or 0)
        done, last = 0, 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            h.update(b)
            done += len(b)
            if time.time() - last > 0.5:
                last = time.time()
                _say(T('正在下载 {what}：{a} / {b} MB', what=label, a=done >> 20, b=total >> 20 or '?'), done / total if total else None)
    if sha256 and h.hexdigest() != sha256:
        os.remove(dest)
        raise RuntimeError(T('{what} 的校验值不对，可能下载不完整或被改过，已删除', what=label))
    return dest


def _run(cmd, label, env=None):
    """跑一个命令，把输出逐行记进安装记录（透明）；能取消"""
    e = dict(os.environ, UV_NO_CONFIG='1', UV_PYTHON_INSTALL_DIR=str(root() / 'python'), UV_CACHE_DIR=str(root() / '.uv-cache'),
             UV_PYTHON_PREFERENCE='only-managed', UV_NO_PROGRESS='1', NO_COLOR='1', **(env or {}))
    _say(label)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                         env=e, creationflags=_flags())
    with _lock:
        JOB['proc'] = p
        late = JOB.get('cancel')
    if late:                                     # 刚好在启动它的那一瞬间点了取消：cancel() 那时还拿不到它
        p.kill()
    for line in p.stdout:
        line = line.rstrip()
        if line:
            with _lock:
                JOB['log'].append(line)
                JOB['detail'] = line[-160:]
    p.wait()
    with _lock:
        JOB.pop('proc', None)
        if JOB.get('cancel'):
            raise Cancelled
    if p.returncode != 0:
        raise RuntimeError(T('{what}失败（退出码 {c}），详细输出见安装记录', what=label, c=p.returncode))


ONLY_FOR_RIICHILM = ('python', 'tools')         # 它专用的 Python 和下载工具 uv。没有装好的环境时，留着也没用


def _uv():
    exe = root() / 'tools' / 'uv' / 'uv.exe'
    if exe.exists():
        return str(exe)
    tmp = root() / 'tools' / 'uv-dl'
    tmp.mkdir(parents=True, exist_ok=True)
    z = _download(UV['url'], tmp / 'uv.zip', UV['sha256'], 'uv ' + UV['version'])
    with zipfile.ZipFile(z) as f:
        for n in f.namelist():
            if os.path.basename(n) in ('uv.exe', 'uvx.exe', 'uvw.exe'):
                (root() / 'tools' / 'uv').mkdir(parents=True, exist_ok=True)
                with f.open(n) as src, open(root() / 'tools' / 'uv' / os.path.basename(n), 'wb') as dst:
                    shutil.copyfileobj(src, dst)
    shutil.rmtree(tmp, ignore_errors=True)
    return str(exe)


def _riichilm_src(dest):
    """从 GitHub 下载固定提交的 RiichiLM 源码，只留 src/mahjong 和许可文件"""
    tmp = root() / 'riichilm-dl'
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    url = f'https://codeload.github.com/{RIICHILM["repo"]}/zip/{RIICHILM["commit"]}'
    z = _download(url, tmp / 'src.zip', None, 'RiichiLM')
    with zipfile.ZipFile(z) as f:
        if RIICHILM['commit'].encode() not in (f.comment or b''):         # GitHub 在压缩包注释里写提交号
            raise RuntimeError(T('下载到的 RiichiLM 源码版本不对'))
        top = f.namelist()[0].split('/')[0]
        for n in f.namelist():
            rel = n[len(top) + 1:]
            if not rel or n.endswith('/') or '..' in rel.split('/'):
                continue
            if rel.startswith('src/mahjong/') or rel in ('LICENSE', 'NOTICE'):
                out = dest / rel                     # src/mahjong/... 原样放到 riichilm/src/mahjong/...
                out.parent.mkdir(parents=True, exist_ok=True)
                with f.open(n) as src, open(out, 'wb') as dst:
                    shutil.copyfileobj(src, dst)
    shutil.rmtree(tmp, ignore_errors=True)


VC_RUNTIME = ('msvcp140.dll', 'msvcp140_atomic_wait.dll', 'vcruntime140_threads.dll')


def _vc_dir():
    """安装版运行库所在目录：WhyDiscard.exe 启动时 sys.executable 是 WhyDiscard.exe，运行库在 python/ 下"""
    for d in (Path(service.ROOT) / 'python', Path(sys.prefix), Path(sys.executable).parent):
        if all((d / n).exists() for n in VC_RUNTIME):
            return d
    return Path(service.ROOT) / 'python'


def _vc_runtime(venv):
    """PyTorch 要微软 VC 运行库，自己却不带：电脑上没装过就加载不了，装的是旧版也可能出错。
    把安装包附带的放到它旁边，它会先用这里的。从源码运行时不管，用电脑上的。"""
    if service.PACKAGED:
        src = _vc_dir()
        for n in VC_RUNTIME:
            shutil.copyfile(src / n, venv / 'Lib' / 'site-packages' / 'torch' / 'lib' / n)


def _install_riichilm(variant):
    v = VARIANTS[variant]
    need = v['disk'] * 1.3 * 2**30
    root().mkdir(parents=True, exist_ok=True)     # 数据文件夹可能还没有，没有就量不了剩余空间
    free = shutil.disk_usage(root()).free
    if free < need:
        raise RuntimeError(T('磁盘空间不够：需要约 {a} GB，{p} 所在的盘只剩 {b} GB', a=round(need / 2**30, 1), p=str(local.home()), b=round(free / 2**30, 1)))
    uv = _uv()
    c = root() / 'riichilm-new'                  # 先装到旁边，装好了再换上去：失败或取消时，原来能用的还在
    shutil.rmtree(c, ignore_errors=True)
    c.mkdir(parents=True)
    _run([uv, 'python', 'install', PYTHON, '--no-bin'], T('正在安装 Python {v}（只给 RiichiLM 用）', v=PYTHON))
    _run([uv, 'venv', str(c / 'venv'), '--python', PYTHON, '--relocatable'], T('正在建立独立环境'))
    py = str(c / 'venv' / 'Scripts' / 'python.exe')
    _run([uv, 'pip', 'install', '--python', py, TORCH, '--index-url', v['index']],
         T('正在安装 PyTorch（{what}，约 {n} GB，时间较长）', what=T('显卡版') if variant != 'cpu' else T('CPU 版'), n=v['download']))
    _vc_runtime(c / 'venv')
    _run([uv, 'pip', 'install', '--python', py, *PACKAGES], T('正在安装 transformers'))
    _riichilm_src(c)
    with open(c / 'component.json', 'w', encoding='utf-8') as h:
        json.dump({'variant': variant, 'python': PYTHON, 'torch': TORCH, 'packages': PACKAGES, 'commit': RIICHILM['commit'],
                   'installed': time.strftime('%Y-%m-%d %H:%M'), 'size_gb': round(_size(c) / 2**30, 1)}, h, indent=1)
    _run([py, '-I', '-c', 'import torch, transformers; print("torch", torch.__version__, "cuda", torch.cuda.is_available())'], T('正在检查'))
    _swap(c, root() / 'riichilm')
    _size_cache.clear()
    shutil.rmtree(root() / '.uv-cache', ignore_errors=True)            # 缓存有好几 GB，装完就删


def _stop_using():
    """用着 PyTorch 运行环境的 AI 先停下，不然文件被占着，换不掉也删不掉"""
    models.forget('riichilm')
    models.forget('miai')                       # Miai 借这个环境用显卡


def _rename(a, b):
    for wait in (.2, .5, 1, 2, 0):                # 刚停下的程序，文件可能过一会儿才放开
        try:
            return a.rename(b)
        except PermissionError:
            if not wait:
                raise RuntimeError(T('{p} 里的文件正被占用，没法替换。请重新启动“为何切”再试一次。', p=str(a))) from None
            time.sleep(wait)
            _stop_using()


def _swap(new, to):
    """用装好的新环境替换旧的；换不了时旧的原样留着"""
    old = to.with_name(to.name + '-old')
    shutil.rmtree(old, ignore_errors=True)
    _stop_using()
    if to.exists():
        _rename(to, old)
    try:
        _rename(new, to)
    except Exception:
        if old.exists():
            old.rename(to)
        raise
    shutil.rmtree(old, ignore_errors=True)


def install(name, variant=None):
    """在后台开始安装；同一时间只装一个"""
    if name != 'riichilm':
        raise ValueError(name)
    if variant not in VARIANTS:
        raise ValueError(variant)
    if os.name != 'nt':
        raise RuntimeError(T('自动安装目前只支持 Windows'))
    with _lock:
        if JOB and not JOB.get('done'):
            raise RuntimeError(T('已经有一个组件在安装'))
        JOB.clear()
        JOB.update(name=name, variant=variant, text=T('准备中'), pct=None, log=[], done=False, error=None, started=time.time())

    def work():
        err = None
        try:
            _install_riichilm(variant)
        except Cancelled:
            err = T('已取消')
        except Exception as e:                  # 失败原因原样给使用者看
            err = why(e)
        if err:
            for d in ('riichilm-new', 'riichilm-dl', '.uv-cache', *(() if riichilm() else ONLY_FOR_RIICHILM)):
                shutil.rmtree(root() / d, ignore_errors=True)
        with _lock:
            JOB.update(done=True, error=err, text=err or T('安装完成'), pct=None if err else 1, seconds=round(time.time() - JOB['started']))
            JOB['log'].append(JOB['text'])

    threading.Thread(target=work, daemon=True).start()
    return status()


def cancel():
    with _lock:
        if not JOB or JOB.get('done'):
            return status()
        JOB['cancel'] = True
        p = JOB.get('proc')
    if p and p.poll() is None:
        p.kill()
    return status()


def _delete(*names):
    """刚停下的程序，文件可能过一会儿才放开，多试几次；还删不掉就说清楚"""
    for wait in (.2, .5, 1, 2, 0):
        left = [root() / d for d in names if (root() / d).exists()]
        for d in left:
            shutil.rmtree(d, ignore_errors=True)
        if not (left := [d for d in left if d.exists()]):
            return
        time.sleep(wait)
    raise RuntimeError(T('有文件正被占用，没有删干净：{p}。请重新启动“为何切”再删一次。', p=join(map(str, left))))


def remove(name):
    """删掉一个组件（界面上先让使用者确认）。RiichiLM 连同只给它用的 Python 和下载工具一起删"""
    with _lock:
        if JOB and not JOB.get('done'):
            raise RuntimeError(T('正在安装，先等它结束或取消'))
    if name == 'riichilm':
        _stop_using()
        _delete('riichilm', 'riichilm-old', '.uv-cache', *ONLY_FOR_RIICHILM)
        _size_cache.clear()
    elif name == 'akochan':
        models.forget('akochan')
        _delete('akochan')
    else:
        raise ValueError(name)
    return status()
