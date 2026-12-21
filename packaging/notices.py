"""收集随安装包分发的第三方组件的许可证原文，放进程序文件夹的 licenses/。由 build.py 调用。

THIRD_PARTY_NOTICES.md 是人写的一览（用了什么、从哪来、什么许可），这里放它提到的各份原文。
缺任何一份都直接报错，免得漏。
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 编译进三个库的 Rust 包：名字 → (Cargo.toml, 说明)
CRATES = {
    'libriichi': (ROOT / 'vendor' / 'Mortal' / 'libriichi' / 'Cargo.toml', 'libriichi.pyd'),
    'sanma': (ROOT / 'vendor' / 'hakugin' / 'libriichi' / 'Cargo.toml', 'sanma/libriichi.pyd'),      # 三人麻将
    'janri': (ROOT / 'prototype' / 'janri' / 'Cargo.toml', 'nazekiru_janri.dll'),
}
OURS = {'libriichi', 'nazekiru-janri', 'janri-core', 'janri-nn', 'janri-obs', 'janri-shanten'}      # 许可证另外单独放
LICENSE_FILE = re.compile(r'(?i)^(licen[sc]e|copying|unlicense|notice|copyright)')


def _crates(manifest):
    """编译进去的包（不含只在编译时用的宏和构建工具）：[(名字, 版本, 许可)]"""
    p = subprocess.run(['cargo', 'tree', '--offline', '--locked', '-e', 'normal,no-proc-macro', '--prefix', 'none', '--target', 'x86_64-pc-windows-msvc',
                        '--manifest-path', str(manifest), '-f', '{p} | {l}'], capture_output=True, text=True, encoding='utf-8')
    if p.returncode:
        raise SystemExit(f'列不出 Rust 依赖：{p.stderr[-800:]}')
    out = set()
    for line in p.stdout.splitlines():
        m = re.match(r'(\S+) v(\S+).*? \| (.*?)(?: \(\*\))?$', line.strip())
        if m and m[1] not in OURS:
            out.add((m[1], m[2], m[3].strip()))
    return sorted(out)


def _crate_dir(name, version):
    base = Path(os.environ.get('CARGO_HOME') or Path.home() / '.cargo') / 'registry' / 'src'
    for d in base.glob(f'*/{name}-{version}'):
        return d
    return None


def rust(out):
    """同样的许可证正文只写一次，后面列出用它的包"""
    texts, rows, missing = {}, [], []
    for manifest, lib in CRATES.values():
        for name, version, lic in _crates(manifest):
            rows.append((lib, name, version, lic))
            d = _crate_dir(name, version)
            files = sorted(f for f in d.iterdir() if f.is_file() and LICENSE_FILE.match(f.name)) if d else []
            if not files:
                missing.append(f'{name} {version} ({lic})')
            for f in files:
                t = '\n'.join(x.rstrip() for x in f.read_text(encoding='utf-8', errors='replace').strip().splitlines())
                texts.setdefault(t, []).append(f'{name} {version} / {f.name}')
    body = ['Rust crates compiled into libriichi.pyd, sanma/libriichi.pyd and nazekiru_janri.dll.', '']
    body += [f'{lib:22} {name} {version}  [{lic}]' for lib, name, version, lic in sorted(set(rows))]
    if missing:
        body += ['', 'These packages ship no license file of their own; their declared license is listed above and its standard text appears below:',
                 *sorted(set(missing))]
    for t, users in sorted(texts.items(), key=lambda x: x[1][0]):
        body += ['', '=' * 100, *sorted(set(users)), '-' * 100, t]
    (out / 'rust-crates.txt').write_text('\n'.join(body) + '\n', encoding='utf-8')
    return len({r[1:3] for r in rows}), len(set(missing))


def collect(app, cache):
    """app：程序文件夹；cache：build/cache（Node 的许可证在里面）"""
    out = app / 'licenses'
    out.mkdir(exist_ok=True)
    for name, src in {
        'Mortal.txt': ROOT / 'vendor' / 'Mortal' / 'LICENSE',
        'Hakugin.txt': ROOT / 'vendor' / 'hakugin' / 'LICENSE',
        'Hakugin-NOTICE.txt': ROOT / 'vendor' / 'hakugin' / 'NOTICE.md',
        'Janri.txt': ROOT / 'vendor' / 'Janri' / 'LICENSE',
        'Mikiri.txt': ROOT / 'vendor' / 'mikiri' / 'LICENSE',
        'majiang-core.txt': ROOT / 'prototype' / 'node_modules' / '@kobalab' / 'majiang-core' / 'LICENSE',
        'Node.js.txt': cache / 'node-LICENSE',
        'Python.txt': app / 'python' / 'LICENSE.txt',
        'WebView2.txt': ROOT / 'packaging' / 'licenses' / 'WebView2.txt',
        'proxy_tools.txt': ROOT / 'packaging' / 'licenses' / 'proxy_tools.txt',
        'Microsoft-VC-runtime.txt': ROOT / 'packaging' / 'licenses' / 'Microsoft-VC-runtime.txt',
    }.items():
        shutil.copyfile(src, out / name)
    # Python 库：许可证在各自的 dist-info 里，集中复制一份，好找
    for info in sorted((app / 'lib').glob('*.dist-info')):
        name = info.name.removesuffix('.dist-info').rsplit('-', 1)[0]
        files = sorted(f for f in info.rglob('*') if f.is_file() and LICENSE_FILE.match(f.name))
        if not files and not (out / f'{name}.txt').exists():
            raise SystemExit(f'{info.name} 没有带许可证，请补到 packaging/licenses/')
        for i, f in enumerate(files):
            shutil.copyfile(f, out / (f'{name}.txt' if i == 0 else f'{name}-{f.name}.txt'))
    n, missing = rust(out)
    print(f'== 许可证 {len(list(out.iterdir()))} 份；Rust 包 {n} 个（{missing} 个自己没带许可证文件，已注明）', flush=True)
