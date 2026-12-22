"""独立窗口。

本机服务照旧在后台线程里运行，窗口只负责显示它的页面（pywebview；Windows 上用系统自带的
Microsoft Edge WebView2）。所以页面、接口、雀魂脚本的安装地址都和浏览器模式相同。关掉窗口，程序就退出。
"""
import os
import sys
import threading
import time
import webbrowser

from . import i18n, local, server

ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web', 'icon.ico')
WEBVIEW2_URL = 'https://developer.microsoft.com/microsoft-edge/webview2/'


def problem():
    """开不了窗口的原因；能开返回 None，调用方据此改用浏览器"""
    try:
        import webview  # noqa: F401
    except ImportError:
        return i18n.T('没有安装 pywebview')
    if sys.platform == 'win32':
        try:
            from webview.platforms import winforms
        except Exception as e:             # .NET 或 pythonnet 加载失败
            return i18n.T('窗口组件加载失败：{e}', e=f'{type(e).__name__}: {e}')
        if winforms.renderer != 'edgechromium':        # 没有 WebView2 时 pywebview 会退回 IE 内核，页面跑不起来
            return i18n.T('缺少 Microsoft Edge WebView2 运行时，可到 {url} 下载安装', url=WEBVIEW2_URL)
    return None


class Bridge:
    """页面能调用的只有这一个：切换语言后，窗口标题跟着换"""

    def __init__(self):
        self._window = None

    def set_title(self, title):
        if self._window is not None and isinstance(title, str):
            self._window.title = title[:60]


def dark_theme():
    """窗口背景先按系统深浅色填好，页面出来之前不闪白"""
    if sys.platform != 'win32':
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
            return winreg.QueryValueEx(k, 'AppsUseLightTheme')[0] == 0
    except OSError:
        return False


def own_taskbar_button():
    """在任务栏上算一个独立的程序，不和别的 Python 窗口归在一起。要在窗口出现之前调用"""
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('WhyDiscard')


def sharp_icon(window):
    """标题栏和任务栏各给一张尺寸正好的图标。

    pywebview 只给任务栏 32 像素的，系统再压到 24 像素（100% 缩放时），点棒和红点会糊。图标文件里小尺寸是单独调过的。"""
    if sys.platform != 'win32' or not os.path.exists(ICON):
        return
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL('user32')
    user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    hwnd = window.native.Handle.ToInt64()
    dpi = user32.GetDpiForWindow(hwnd) or 96
    for which, size in ((0, 16), (1, 24)):                         # ICON_SMALL 给标题栏，ICON_BIG 给任务栏
        size = round(size * dpi / 96)
        icon = user32.LoadImageW(None, ICON, 1, size, size, 0x10)  # IMAGE_ICON，从文件读
        if icon:
            user32.SendMessageW(hwnd, 0x80, which, icon)           # WM_SETICON


def bring_to_front(window):
    if sys.platform != 'win32' or window.native is None:
        return False
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL('user32')
    for f in (user32.IsIconic, user32.SetForegroundWindow):
        f.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    hwnd = window.native.Handle.ToInt64()
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)                                 # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    return True


def show_running(port):
    """端口被占用时，看是不是已经开着一个“为何切”。

    返回 'shown'：是，它的窗口已经切到最前；'closing'：是，正在关闭，等一下端口就空出来；None：别的程序，或没有窗口"""
    import json
    import urllib.request
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)          # 刚被双击的是我们，把切到最前的权利让给它
    req = urllib.request.Request(f'http://127.0.0.1:{port}/api/show', b'{}', {'Content-Type': 'application/json'})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3) as r:
            x = json.load(r) if r.headers.get('Server', '').startswith('WhyDiscard') else {}
            return 'shown' if x.get('ok') else 'closing' if x.get('closing') else None
    except (OSError, ValueError, AttributeError):
        return None


def let_requests_through():
    """页面的请求直接发给本机服务，不经过窗口程序。

    pywebview 给每个请求都挂了拦截，供开发者改请求头，这里用不到。挂着它时，放入权重这种一百多 MB 的上传
    可能一直不从 WebView2 里交出来，后面的请求也全部堵住，界面永远停在“正在复制并核对”。
    在刚装好的 Windows 沙盒里遇到过，见 docs/技术说明.md 的“独立窗口”"""
    from webview.platforms import edgechromium
    ready = edgechromium.EdgeChrome.on_webview_ready
    if hasattr(ready, 'original'):
        return

    def on_webview_ready(self, sender, args):
        ready(self, sender, args)
        if not args.IsSuccess:
            _broken.set()                  # pywebview 只写一行日志，留下一个空白窗口
        else:
            try:
                sender.CoreWebView2.RemoveWebResourceRequestedFilter('*', edgechromium.CoreWebView2WebResourceContext.All)
            except Exception:              # 以后的 pywebview 不再挂拦截时，没有东西可去掉
                pass
    on_webview_ready.original = ready
    edgechromium.EdgeChrome.on_webview_ready = on_webview_ready


_broken = threading.Event()                # WebView2 自己报告起不来
BLANK_AFTER = 30                           # 它什么也不说时，窗口出来以后等页面多少秒。慢的电脑第一次打开要十几秒


def close_if_blank(window, blank):
    """WebView2 装着却起不来时，窗口里一直是空白的，使用者不知道怎么办。发现以后关掉窗口，让调用方改用浏览器"""
    end = time.monotonic() + BLANK_AFTER
    while time.monotonic() < end and not _broken.is_set():
        if server.ASKED.wait(.25):
            return
    if not server.WINDOW['closing']:       # 使用者自己先关了，就照常退出
        blank.append(True)
        window.destroy()


def opening():
    """开始接受请求之前调用：窗口马上就出来，这时又双击一次的话，让那一个直接退出"""
    server.WINDOW['show'] = lambda: True


def run(url, lang, debug=False):
    """打开窗口，直到用户关掉它才返回。返回 False：窗口里开不出页面，已经关掉了，调用方要改用浏览器"""
    import webview
    own_taskbar_button()
    if sys.platform == 'win32':
        let_requests_through()
    webview.settings['ALLOW_DOWNLOADS'] = True                     # “导出为文件”会弹出另存为
    webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = True      # 新窗口打开的链接交给默认浏览器（Tampermonkey、脚本安装）
    say = lambda s: i18n.render(i18n.T(s), lang)
    bridge = Bridge()
    bridge._window = webview.create_window(
        say('为何切'), url, js_api=bridge, width=1180, height=820, min_size=(760, 560),
        background_color='#141715' if dark_theme() else '#f6f7f5', text_select=True, zoomable=True,
        localization={'windows.fileFilter.allFiles': say('所有文件')})
    blank = []
    bridge._window.events.shown += lambda: sharp_icon(bridge._window)
    bridge._window.events.shown += lambda: threading.Thread(target=close_if_blank, args=(bridge._window, blank), daemon=True).start()
    server.WINDOW['show'] = lambda: bring_to_front(bridge._window)
    bridge._window.events.closing += lambda: server.WINDOW.update(show=None, closing=True)
    try:
        webview.start(
            private_mode=False,                                    # 以前的版本把界面设置存在这里，第一次打开时要读出来搬走（web/store.js）
            storage_path=str(local.home() / 'webview'),
            icon=ICON if os.path.exists(ICON) else None, debug=debug)
    except Exception:
        if server.ASKED.is_set():                                  # 页面已经出来过，是别的问题
            raise
        return False
    return not blank


def instead(url):
    """窗口开不出来、改用浏览器之后：又双击一次图标，就在浏览器里再打开一次"""
    server.WINDOW.update(show=lambda: webbrowser.open(url), closing=False)
