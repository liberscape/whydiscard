"""数据文件夹（默认 ~/.nazekiru）里的几个小文件，和写文件的办法。

- ui.json：界面设置、拖出来的大小、界面语言。存在这里而不是窗口的浏览器数据里：那边按“网址 + 端口”分开存，换个端口就像全丢了
- seal / unseal：LLM 的 key 用 Windows 自带的办法（DPAPI）加密后再存
- running.json：正开着的窗口在哪个端口。8317 用不了、换了端口时，再双击一次图标还能找到它
"""
import base64
import ctypes
import json
import os
import sys
import threading
from pathlib import Path

PARTS = {'settings': dict, 'layout': dict, 'lang': str}
_lock = threading.Lock()


def home():
    return Path(os.environ.get('NAZEKIRU_HOME') or Path.home() / '.nazekiru')


_writing = threading.Lock()


def write(path, data):
    """写完再换名，写到一半断电也不会弄坏原来的。同一个文件可能有两处同时在存，临时文件同名，所以排队"""
    with _writing:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + '.tmp')
        tmp.write_bytes(data)
        tmp.replace(path)


def write_json(path, x):
    write(path, json.dumps(x, ensure_ascii=False, indent=1).encode('utf-8'))


def read_json(path):
    """读不到、读不懂、不是对象，都当作空的"""
    try:
        x = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return x if isinstance(x, dict) else {}


# ---------- 加密 ----------
# 只有这台电脑上的同一个 Windows 账号能解开：文件被拷走、发给别人、别的账号来读都没用。
# 挡不住在你自己账号下运行的恶意程序，它也能请系统解密
class _Blob(ctypes.Structure):
    _fields_ = [('size', ctypes.c_uint32), ('data', ctypes.c_void_p)]


def _dpapi(name, data):
    crypt, kernel = ctypes.WinDLL('crypt32', use_last_error=True), ctypes.WinDLL('kernel32')
    buf, out = ctypes.create_string_buffer(data, len(data)), _Blob()
    silent = 1                                                # 不弹系统对话框
    if not getattr(crypt, name)(ctypes.byref(_Blob(len(data), ctypes.addressof(buf))), None, None, None, None, silent, ctypes.byref(out)):
        raise OSError(ctypes.get_last_error(), name)
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        kernel.LocalFree(ctypes.c_void_p(out.data))


def seal(text):
    """加密成一段文字。系统没有这个功能（不是 Windows）或加密失败时返回 None"""
    try:
        return base64.b64encode(_dpapi('CryptProtectData', text.encode('utf-8'))).decode('ascii') if os.name == 'nt' else None
    except OSError:
        return None


def unseal(text):
    """解不开（换了电脑或账号、文件坏了）返回 None"""
    try:
        return _dpapi('CryptUnprotectData', base64.b64decode(text)).decode('utf-8') if os.name == 'nt' else None
    except (OSError, ValueError, TypeError):
        return None


# ---------- 界面设置 ----------
def ui():
    """没存过的是 None，界面据此把以前存在浏览器数据里的搬过来"""
    x = read_json(home() / 'ui.json')
    return {k: x[k] if isinstance(x.get(k), t) else None for k, t in PARTS.items()}


def save_ui(q):
    if not all(isinstance(v, PARTS.get(k, ())) for k, v in q.items()):
        raise ValueError
    with _lock:
        write_json(home() / 'ui.json', {**{k: v for k, v in ui().items() if v is not None}, **q})
    return {'ok': True}


# ---------- 正开着的窗口 ----------
def _running_file():
    return home() / 'running.json'


def announce(port):
    write_json(_running_file(), {'port': port, 'pid': os.getpid()})


def retire():
    """退出时删掉自己写的那份"""
    if read_json(_running_file()).get('pid') == os.getpid():
        _running_file().unlink(missing_ok=True)


def running():
    """开着窗口的那个程序的端口；没有，或它已经不在了（被强行结束、断电），返回 None"""
    x = read_json(_running_file())
    pid, port = x.get('pid'), x.get('port')
    return port if isinstance(pid, int) and isinstance(port, int) and pid != os.getpid() and alive(pid) else None


def alive(pid):
    if sys.platform != 'win32':
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except OSError:
            pass
        return True
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)           # Windows 上 os.kill(pid, 0) 会真的结束那个程序，不能用
    k.OpenProcess.restype, k.OpenProcess.argtypes = wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.GetExitCodeProcess.argtypes, k.CloseHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)], [wintypes.HANDLE]
    h = k.OpenProcess(0x1000, False, pid)                        # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5                      # 没有权限打开，说明它还在
    code = wintypes.DWORD()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259                        # STILL_ACTIVE
