"""牌谱记录：分析过的牌谱存在这台电脑的 ~/.nazekiru/history/，主页上可以回看或删除。

每份一个文件夹，名字是分析的编号：
- meta.json：主页列表要显示的几项（时间、昵称、座位、终局点数、用了哪些 AI……）
- data.json.gz：牌谱原文、各 AI 对每一手的评估、已经算好的要素表和评分矩阵、LLM 的回答、过程记录；一个 AI 约 30～50 KB，三个约 90～140 KB
牌桌画面、剥离要素的各种局面都能从牌谱很快重新算出来（不到一秒），所以不存。
"""
import gzip
import json
import re
import shutil
import threading

from . import i18n, models

VERSION = 1
_lock = threading.Lock()


def root():
    return models.home() / 'history'


def _dir(id_):
    return root() / id_ if re.fullmatch(r'[0-9a-f]{12}', str(id_)) else None


def _plain(x):
    """numpy 的数换成普通的数"""
    return x.item()


def _write(path, data):
    tmp = path.with_name(path.name + '.tmp')           # 写完再换名，写到一半断电也不会弄坏原来的
    tmp.write_bytes(data)
    tmp.replace(path)


def save(id_, meta, data):
    with _lock:
        d = _dir(id_)
        d.mkdir(parents=True, exist_ok=True)
        _write(d / 'data.json.gz', gzip.compress(json.dumps(i18n.pack({'version': VERSION, **data}), ensure_ascii=False, default=_plain).encode('utf-8'), 6))
        _write(d / 'meta.json', json.dumps({**meta, 'id': id_}, ensure_ascii=False, default=_plain).encode('utf-8'))


def load(id_):
    """读不到、读不懂都返回 None"""
    d = _dir(id_)
    try:
        x = i18n.unpack(json.loads(gzip.decompress((d / 'data.json.gz').read_bytes())))
        return x if d and x.get('version') == VERSION else None
    except (OSError, EOFError, ValueError, AttributeError, TypeError):
        return None


def rows():
    """全部记录，新的在前"""
    out = []
    for f in root().glob('*/meta.json'):
        try:
            x = json.loads(f.read_text(encoding='utf-8'))
            if x['id'] == f.parent.name and isinstance(x['time'], (int, float)):
                out.append(x)
        except (OSError, ValueError, KeyError, TypeError):
            pass                                       # 坏掉的一份不影响其余的
    return sorted(out, key=lambda x: -x['time'])


def listing():
    size = sum(f.stat().st_size for f in root().glob('*/*') if f.is_file())
    return {'items': rows(), 'mb': round(size / 2**20, 1), 'dir': str(root())}


def remove(id_):
    with _lock:
        d = _dir(id_)
        if d and d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
