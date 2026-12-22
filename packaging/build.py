"""做安装包。在项目根目录运行（Windows，Python 3.13，装了 Visual Studio C++ 生成工具）：

    python packaging/build.py                 # 程序文件夹 + 安装包
    python packaging/build.py --no-installer  # 只做程序文件夹 build/WhyDiscard

要先按 README 的“从源码运行”编译好 vendor/libriichi.pyd、vendor/nazekiru_janri.dll，并在 prototype/ 里 npm install。
产出：build/WhyDiscard/（程序文件夹）、dist/WhyDiscard-<版本>-setup.exe 和它的 .sha256。

下载的东西都是固定版本，核对 SHA-256，存在 build/cache/，第二次不用再下。
- Python 必须是 3.13：libriichi.pyd 是对着 3.13 编译的。
- 不带权重（它由别人训练，要到原页面下载），第一次打开时界面会引导使用者自己下载。
"""
import argparse
import ctypes
import getpass
import hashlib
import io
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD, DIST, CACHE = ROOT / 'build', ROOT / 'dist', ROOT / 'build' / 'cache'
APP = BUILD / 'WhyDiscard'
sys.path[:0] = [str(ROOT), str(HERE)]
from app import __version__ as VERSION  # noqa: E402

FILES = {
    'python-3.13.17-embed-amd64.zip': ('https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip',
                                       '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'),
    'node.exe': ('https://nodejs.org/dist/v26.15.1/win-x64/node.exe', 'b1ace379282a421fdd144e7b4b6870bec23daba268f8919e3405b307d7c5500e'),
    'node-LICENSE': ('https://raw.githubusercontent.com/nodejs/node/v26.15.1/LICENSE', '1566d3e45ef9276ddbf693d9eb7e4fa60d25261c13f9feebb800158294d88cc8'),
    'innosetup-7.1.1-x64.exe': ('https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe',
                                '8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0'),
}
# 微软 VC 运行库：推理库要 msvcp140.dll，干净的 Windows 上不一定有。微软允许随程序一起分发（生成工具里的 Redist 文件夹）
VC_RUNTIME = ('msvcp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll')
FOR_TORCH = ('msvcp140_atomic_wait.dll', 'vcruntime140_threads.dll')      # 本软件不用，给按需安装的 PyTorch（app/components.py 的 _vc_runtime）
NEED_BUNDLED = ('msvcp', 'vcruntime', 'concrt', 'vcomp', 'python3')      # 这些不算 Windows 自带，依赖到了就必须在程序文件夹里


def say(*a):
    print('==', *a, flush=True)


def sha256(path):
    with open(path, 'rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()


def fetch(name):
    url, want = FILES[name]
    f = CACHE / name
    if not f.exists():
        mine = shutil.which('node') if name == 'node.exe' else None       # 本机装的就是这一版时不用再下 100 MB
        if mine and sha256(mine) == want:
            shutil.copyfile(mine, f)
        else:
            say('下载', url)
            part = f.with_suffix('.part')
            with urllib.request.urlopen(url, timeout=120) as r, open(part, 'wb') as w:
                shutil.copyfileobj(r, w)
            os.replace(part, f)
    if sha256(f) != want:
        raise SystemExit(f'{name} 的校验值不对，删掉 {f} 后重试')
    return f


def run(*cmd, **kw):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding='utf-8', errors='replace', **kw)
    if p.returncode:
        raise SystemExit(f'失败：{" ".join(map(str, cmd))}\n{p.stdout[-4000:]}\n{p.stderr[-4000:]}')
    return p.stdout


def copy(src, dst, *skip):
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', *skip))
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)


# ---------- 各部分 ----------
def python():
    """官方精简包 + 固定版本的库"""
    say('Python 和库')
    with zipfile.ZipFile(fetch('python-3.13.17-embed-amd64.zip')) as z:
        z.extractall(APP / 'python')
    for n in ('pythonw.exe', 'winsound.pyd', 'python.cat'):
        (APP / 'python' / n).unlink()
    # 路径都相对这个文件；有它在，Python 不看使用者电脑上的 PYTHONPATH、注册表和别的 Python
    (APP / 'python' / 'python313._pth').write_text('python313.zip\n.\n../lib\n..\n', encoding='utf-8')
    req = HERE / 'requirements-win.txt'
    lib, mark = CACHE / 'lib', CACHE / 'lib.txt'
    key = sha256(req)
    if not (mark.exists() and mark.read_text() == key):
        if sys.version_info[:2] != (3, 13):
            raise SystemExit('请用 Python 3.13 运行：要装对应版本的库')
        shutil.rmtree(lib, ignore_errors=True)
        run(sys.executable, '-m', 'pip', 'install', '--no-deps', '--require-hashes', '--no-compile', '--disable-pip-version-check',
            '--only-binary', ':all:', '--no-binary', 'proxy_tools', '--target', lib, '-r', req)
        mark.write_text(key)
    copy(lib, APP / 'lib', 'bin', 'tests', '*.pyi', '*.lib', '*.h', '*.hpp', '*.jar', 'py.typed')      # webview 的 win-arm64、win-x86 要留着，它启动时会检查在不在
    vc = sorted(Path(r'C:\Program Files (x86)\Microsoft Visual Studio').glob(r'20*/*/VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT')) + \
        sorted(Path(r'C:\Program Files\Microsoft Visual Studio').glob(r'20*/*/VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT'))
    if not vc:
        raise SystemExit('找不到微软 VC 运行库（Visual Studio 生成工具的 Redist 文件夹）')
    vc = max(vc, key=lambda d: file_version(d / 'msvcp140.dll'))
    for n in (*runtime(vc, APP / 'python'), *FOR_TORCH):
        copy(vc / n, APP / 'python' / n)


def file_version(path):
    v, p, n = ctypes.windll.version, ctypes.c_void_p(), ctypes.c_uint()
    b = ctypes.create_string_buffer(v.GetFileVersionInfoSizeW(str(path), None))
    if not (v.GetFileVersionInfoW(str(path), 0, len(b), b) and v.VerQueryValueW(b, '\\', ctypes.byref(p), ctypes.byref(n))):
        raise SystemExit(f'读不出版本号：{path}')
    high, low = struct.unpack_from('<II', ctypes.string_at(p, n.value), 8)
    return high >> 16, high & 0xffff, low >> 16, low & 0xffff


def runtime(redist, python):
    """要从生成工具复制哪几个运行库。msvcp140.dll 不能比它依赖的 vcruntime140.dll 新：Python 自带的 vcruntime 更新时留着它，
    只补 msvcp140；生成工具里的更新时三个一起换。不能一律用生成工具里的，那会把 Python 自带的换成旧的"""
    newer = file_version(redist / 'msvcp140.dll') > file_version(python / 'vcruntime140.dll')
    return VC_RUNTIME if newer else VC_RUNTIME[:1]


def program():
    """本项目自己的文件。只列要带的，测试、Rust 源码等不带"""
    say('程序')
    copy(ROOT / 'app', APP / 'app', 'tests')
    proto = APP / 'prototype'
    for n in ('engine.js', 'run.py', 'config.example.json', 'package.json', 'lib', 'py', 'riichilm', 'miai_gpu'):
        copy(ROOT / 'prototype' / n, proto / n)
    core = ROOT / 'prototype' / 'node_modules' / '@kobalab' / 'majiang-core'
    for n in ('package.json', 'LICENSE', 'lib'):
        copy(core / n, proto / 'node_modules' / '@kobalab' / 'majiang-core' / n)
    for n in ('libriichi.pyd', 'sanma/libriichi.pyd', 'nazekiru_janri.dll'):
        copy(ROOT / 'vendor' / n, APP / 'vendor' / n)
    copy(ROOT / 'userscript' / 'majsoul_record_saver.user.js', APP / 'userscript' / 'majsoul_record_saver.user.js')
    copy(fetch('node.exe'), APP / 'node' / 'node.exe')
    for n in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        copy(ROOT / n, APP / n)
    (APP / 'packaged.json').write_text(json.dumps({'version': VERSION}), encoding='utf-8')
    import notices
    notices.collect(APP, CACHE)


RC = '''#include <winver.h>
1 ICON "{icon}"
1 24 "{manifest}"
1 VERSIONINFO
FILEVERSION {v}
PRODUCTVERSION {v}
FILEOS VOS_NT_WINDOWS32
FILETYPE VFT_APP
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904b0"
    BEGIN
      VALUE "CompanyName", "WhyDiscard"
      VALUE "FileDescription", "WhyDiscard"
      VALUE "FileVersion", "{s}"
      VALUE "InternalName", "WhyDiscard"
      VALUE "LegalCopyright", "AGPL-3.0-or-later"
      VALUE "OriginalFilename", "WhyDiscard.exe"
      VALUE "ProductName", "WhyDiscard"
      VALUE "ProductVersion", "{s}"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x409, 1200
  END
END
'''
# 不写 DPI 设置：和平时用 python 运行时一样，由 pywebview 决定
MANIFEST = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility>
  <application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware></windowsSettings></application>
  <dependency><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/></dependentAssembly></dependency>
</assembly>
'''


def launcher():
    """编译 WhyDiscard.exe"""
    say('启动程序')
    work = BUILD / 'launcher'
    work.mkdir(parents=True, exist_ok=True)
    (work / 'app.manifest').write_text(MANIFEST, encoding='utf-8')
    shutil.copyfile(ROOT / 'app' / 'web' / 'icon.ico', work / 'icon.ico')
    nums = (VERSION.split('-')[0].split('.') + ['0'] * 4)[:4]
    (work / 'app.rc').write_text(RC.format(icon='icon.ico', manifest='app.manifest', v=','.join(nums), s=VERSION), encoding='utf-8')
    where = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio' / 'Installer' / 'vswhere.exe'
    vs = run(where, '-latest', '-products', '*', '-requires', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64', '-property', 'installationPath').strip()
    bat = work / 'make.bat'
    bat.write_text(f'@echo off\r\ncall "{vs}\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul || exit /b 1\r\ncd /d "%~dp0"\r\n'
                   'rc /nologo /c65001 app.rc || exit /b 1\r\n'
                   f'cl /nologo /utf-8 /O1 /MT /W4 /WX "{HERE / "launcher.c"}" app.res /Fe:WhyDiscard.exe /link /SUBSYSTEM:WINDOWS /MANIFEST:NO user32.lib || exit /b 1\r\n', encoding='mbcs')
    run('cmd', '/d', '/c', bat)
    copy(work / 'WhyDiscard.exe', APP / 'WhyDiscard.exe')


def compile_all():
    """预先编译好，第一次打开更快；安装后不往程序文件夹里写东西"""
    say('预编译')
    run(APP / 'python' / 'python.exe', '-X', 'utf8', '-m', 'compileall', '-q', '-j', '0', '--invalidation-mode', 'unchecked-hash', '-s', APP,      # -s：不把本机的文件夹写进去
        APP / 'lib', APP / 'app', APP / 'prototype')


# ---------- 检查 ----------
def imports(path):
    """一个 exe / dll / pyd 直接依赖哪些 DLL"""
    b = path.read_bytes()
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    if b[pe:pe + 4] != b'PE\0\0':
        return []
    n, opt, o = struct.unpack_from('<H', b, pe + 6)[0], struct.unpack_from('<H', b, pe + 20)[0], pe + 24
    dirs = o + (112 if struct.unpack_from('<H', b, o)[0] == 0x20b else 96)
    secs = [struct.unpack_from('<IIII', b, o + opt + 40 * i + 8) for i in range(n)]
    at = lambda r: next((r - va + raw for size, va, rs, raw in secs if va <= r < va + max(size, rs)), None)
    out = []
    for index, step, name in ((1, 20, 12), (13, 32, 4)):                   # 普通导入、延迟导入
        r = struct.unpack_from('<I', b, dirs + 8 * index)[0]
        q = at(r) if r else None
        while q:
            r = struct.unpack_from('<I', b, q + name)[0]
            if not r:
                break
            s = at(r)
            out.append(b[s:b.index(b'\0', s)].decode())
            q += step
    return out


def _leak_patterns():
    """本机路径、用户名、主机名（UTF-8 与 UTF-16-LE，不区分大小写）"""
    user, host = getpass.getuser(), socket.gethostname()
    words = {user, host, host.split('-')[-1], str(Path.home()), Path.home().as_posix(), str(ROOT), ROOT.as_posix()}
    return [(w, w.lower().encode(enc)) for w in sorted(words) if w and len(w) >= 3 for enc in ('utf-8', 'utf-16-le')]


def _scan_bytes(name, data, pats, hits, depth=0):
    low = data.lower()
    for w, b in pats:
        if b in low:
            hits.append((name, w))
    if depth < 2 and data[:4] == b'PK\3\4':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for i in z.infolist():
                    if not i.is_dir():
                        _scan_bytes(f'{name}!{i.filename}', z.read(i), pats, hits, depth + 1)
        except zipfile.BadZipFile:
            pass


def check_leaks(paths, allow_local=False):
    pats, hits = _leak_patterns(), []
    for p in paths:
        p = Path(p)
        if p.is_file():
            _scan_bytes(p.name, p.read_bytes(), pats, hits)
        elif p.is_dir():
            for f in sorted(p.rglob('*')):
                if f.is_file() and f.suffix.lower() in ('.exe', '.dll', '.pyd', '.pyc', '.zip', '.json', '.md', '.txt', '.py', '.js', '.mjs'):
                    _scan_bytes(str(f.relative_to(p)), f.read_bytes(), pats, hits)
    if hits:
        detail = '、'.join(f'{n}({w})' for n, w in hits[:8])
        msg = f'{len(hits)} 处文件包含本机路径/用户名/主机名：{detail}。去掉的办法见 docs/技术说明.md 的“打包”'
        if allow_local:
            say('注意：' + msg)
        else:
            raise SystemExit('中止打包：' + msg)


def check(allow_local=False):
    """每个库的依赖，要么程序文件夹里有，要么是 Windows 自带的"""
    say('核对依赖')
    files = [f for f in APP.rglob('*') if f.suffix.lower() in ('.exe', '.dll', '.pyd')]
    mine = {f.name.lower() for f in files}
    system = Path(os.environ['SystemRoot']) / 'System32'
    bad = []
    for f in files:
        for d in imports(f):
            x = d.lower()
            if x in mine or x.startswith(('api-ms-', 'ext-ms-')):
                continue
            if x.startswith(NEED_BUNDLED) or not (system / x).exists():
                bad.append(f'{f.relative_to(APP)} → {d}')
    if bad:
        raise SystemExit('这些依赖没有带上：\n' + '\n'.join(bad))
    for p in APP.rglob('*'):
        if p.suffix in ('.pth', '.pt', '.safetensors') or p.name == 'llm.json' or 'private' in p.relative_to(APP).parts:
            raise SystemExit(f'不该放进安装包：{p}')
    check_leaks([APP], allow_local=allow_local)
    total = sum(f.stat().st_size for f in APP.rglob('*') if f.is_file())
    say(f'{len(files)} 个库依赖齐全；程序文件夹 {total / 2**20:.0f} MB；本机信息检查 0 处')


def wizard_images(folder):
    """安装界面左边那张图：只放本软件的图标（make_icon 画的，不另外画），背景透明，底色在 installer.iss 里按深浅色分别定"""
    import make_icon
    import numpy as np
    folder.mkdir(parents=True, exist_ok=True)
    for scale in (100, 150, 200):                                          # 屏幕缩放 100%、150%、200% 各一张
        w, h, n = (round(x * scale / 100) for x in (164, 314, 96))
        img = np.zeros((h, w, 4), np.uint8)
        y, x = (h - n) // 2, (w - n) // 2
        img[y:y + n, x:x + n] = make_icon.raster(n)
        (folder / f'wizard-{scale}.png').write_bytes(make_icon.png(img))


def installer(allow_local=False):
    say('安装包')
    wizard_images(BUILD / 'wizard')
    inno = CACHE / 'inno'
    if not (inno / 'ISCC.exe').exists():                                   # 便携方式：不写注册表，不进系统
        run(fetch('innosetup-7.1.1-x64.exe'), '/PORTABLE=1', '/CURRENTUSER', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/NOICONS', f'/DIR={inno}')
    DIST.mkdir(exist_ok=True)
    run(inno / 'ISCC.exe', '/Q', f'/DVersion={VERSION}', f'/DSource={APP}', f'/DWizard={BUILD / "wizard"}', f'/O{DIST}', HERE / 'installer.iss')
    f = DIST / f'WhyDiscard-{VERSION}-setup.exe'
    sha_file = DIST / (f.name + '.sha256')
    sha_file.write_text(f'{sha256(f)}  {f.name}\n', encoding='utf-8')
    text = (HERE / 'RELEASE_NOTES.md').read_text(encoding='utf-8')               # 发布页的说明，中英日三语，填好校验值
    for k, v in {'version': VERSION, 'file': f.name, 'size': f'{f.stat().st_size / 2**20:.0f}', 'sha256': sha256(f)}.items():
        text = text.replace('{' + k + '}', v)
    notes_file = DIST / f'release-notes-{VERSION}.md'
    notes_file.write_text(text, encoding='utf-8')
    check_leaks([f, sha_file, notes_file], allow_local=allow_local)
    say(f'{f}  {f.stat().st_size / 2**20:.1f} MB  SHA-256 {sha256(f)}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-installer', action='store_true', help='只做程序文件夹')
    ap.add_argument('--allow-local-paths', action='store_true', help='仅自用：允许产物里带本机路径（公开包不要加）')
    args = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    if APP.exists():
        shutil.rmtree(APP)
    for step in (python, program, launcher, compile_all):
        step()
    check(allow_local=args.allow_local_paths)
    if not args.no_installer:
        installer(allow_local=args.allow_local_paths)


if __name__ == '__main__':
    main()
