import argparse
import locale
import socket
import sys
import threading
import time
import traceback
import webbrowser

from . import i18n, llm, local, service, window
from .server import analyses, make_server


DEFAULT_PORT = 8317


def system_lang():
    """命令行里的几句话和窗口的初始标题：用界面上选过的语言，没选过就跟随系统"""
    if (saved := local.ui()['lang']) in i18n.LANGS:
        return saved
    name = (locale.getlocale()[0] or '').lower()
    return 'zh' if name.startswith(('zh', 'chinese')) else 'ja' if name.startswith('ja') else 'en'


def main():
    say = lambda text, **args: i18n.render(i18n.T(text, **args), system_lang())
    ap = argparse.ArgumentParser(prog='python -m app', description=say('为何切'))
    ap.add_argument('--port', type=int, help=say('本机服务用的端口，不写就用 {port}', port=DEFAULT_PORT))
    ap.add_argument('--browser', action='store_true', help=say('用浏览器打开界面，不开独立窗口'))
    ap.add_argument('--no-browser', action='store_true', help=say('只启动本机服务，不打开界面'))
    ap.add_argument('--debug', action='store_true', help=say('窗口里允许右键菜单和开发者工具'))
    args = ap.parse_args()
    if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    use_window = not (args.browser or args.no_browser)
    if use_window and (why := window.problem()):
        tell(say('没法打开独立窗口（{why}），改用浏览器。', why=why), box=True)
        use_window = False
    try:
        server = bind(args.port, use_window)
    except PermissionError:
        tell(say('端口 {port} 被系统保留，或没有权限使用。请用 --port 换一个端口。', port=args.port or DEFAULT_PORT), box=True)
        raise SystemExit(1) from None
    except OSError:
        tell(say('端口 {port} 被占用。可能已经开着一个“为何切”；也可以用 --port 换一个端口。', port=args.port or DEFAULT_PORT), box=True)
        raise SystemExit(1) from None
    if server is None:
        return                             # 已经开着一个，它的窗口已经切到最前
    url = f'http://127.0.0.1:{server.server_address[1]}/'
    tell(say('为何切已启动：{url}', url=url))
    threading.Thread(target=warm_up, daemon=True).start()
    try:
        if use_window:
            tell(say('关闭窗口即可退出。'))
            local.announce(server.server_address[1])
            window.opening()
            threading.Thread(target=server.serve_forever, daemon=True).start()
            if not window.run(url, system_lang(), debug=args.debug):
                window.instead(url)
                in_browser(url, say('窗口里打不开界面（多半是 Microsoft Edge WebView2 运行时有问题），改用浏览器。'))
            server.shutdown()
        elif sys.stdout:
            tell(say('关闭这个窗口或按 Ctrl+C 即可退出。'))
            if not args.no_browser:
                webbrowser.open(url)
            server.serve_forever()
        else:                                                  # 没有窗口也没有命令行：用一个提示框让使用者能退出
            threading.Thread(target=server.serve_forever, daemon=True).start()
            in_browser(url, show=not args.no_browser)
            server.shutdown()
    except KeyboardInterrupt:
        pass
    finally:
        local.retire()
        server.server_close()
        for a in list(analyses.values()):
            a.close()


def in_browser(url, why='', show=True):
    """服务已经在后台运行，界面放在浏览器里；等使用者说用完了才返回。why：为什么没有用窗口"""
    say = lambda text, **args: i18n.render(i18n.T(text, **args), system_lang())
    if show:
        webbrowser.open(url)
    if sys.stdout:
        tell('\n'.join(filter(None, [why, say('关闭这个窗口或按 Ctrl+C 即可退出。')])))
        while True:
            time.sleep(1)
    tell((why + '\n' if why else '') + say('为何切正在运行，界面在浏览器里：{url}', url=url) + '\n' + say('用完后点“确定”退出。'), box=True)


def bind(asked, use_window):
    """绑定端口。返回 None：已经开着一个“为何切”，它的窗口已经切到最前，这一个不用再开。

    没有指定端口时，8317 用不了就换个空闲的：有的电脑上 Windows 会把这一段端口留给 Hyper-V、WSL，绑定直接被拒绝（10013）。
    界面自己知道地址，设置存在数据文件夹里，换端口没有影响。不开窗口时，8317 被占着多半是已经开着一个，所以照常报错"""
    port = DEFAULT_PORT if asked is None else asked
    other = local.running() if use_window and asked is None else None
    if other and other != port and window.show_running(other) == 'shown':
        return None
    try:
        return wait_for_port(port) if use_window else make_server(port)
    except PermissionError:
        if asked is not None:
            raise
    except OSError:
        if asked is not None or not use_window:
            raise
    return make_server(0)


def wait_for_port(port):
    """占着端口的是另一个“为何切”时：有窗口就切过去（返回 None）；正在关闭就等它关完。是别的程序、或端口被系统保留，则照常报错"""
    end = time.time() + 8
    while True:
        try:
            return make_server(port)
        except PermissionError:
            raise
        except OSError:
            state = window.show_running(port)
            if state == 'shown':
                return None
            if state is None and _listening(port) or time.time() > end:
                raise
            time.sleep(.2)


def _listening(port):
    with socket.socket() as s:
        return s.connect_ex(('127.0.0.1', port)) == 0


def tell(text, box=False):
    """打印一行；从安装包启动时没有命令行窗口，要紧的话（box）改用提示框"""
    if sys.stdout:
        print(text, flush=True)
    elif box and sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, i18n.lookup('为何切', system_lang()), 0x40)


def warm_up():
    """先在后台加载推理部分，导入牌谱时就不用等。顺便清掉以前意外退出时留下的临时文件，把以前明文存的 key 加密"""
    service.sweep()
    llm.seal_old()
    try:
        service.load()                     # 缺权重时也先加载，CPU 不支持之类的问题能早点说
        service.engine()
    except service.UserError:
        pass                               # 界面会显示具体问题


def crashed():
    """没有命令行窗口时，意外退出也要让使用者知道，并留下记录"""
    text = traceback.format_exc()
    if sys.stderr:
        print(text, file=sys.stderr)
    log = local.home() / 'error.log'
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(text, encoding='utf-8')
    except OSError:
        pass
    say = lambda t, **args: i18n.render(i18n.T(t, **args), system_lang())
    tell(say('为何切意外退出：{e}', e=text.strip().splitlines()[-1]) + '\n' + say('详细记录在 {file}', file=str(log)), box=True)
    return 1


if __name__ == '__main__':
    try:
        main()
    except Exception:
        sys.exit(crashed())
