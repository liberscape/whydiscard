"""只监听本机的小型网页服务（标准库，无额外依赖）。"""
import json
import os
import re
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

from . import REPO, __version__, components, explain, history, i18n, llm, local, models, service, tenhou, update
from .i18n import T
from .service import Analysis, UserError

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
USERSCRIPT = os.path.join(service.ROOT, 'userscript', 'majsoul_record_saver.user.js')
MAX_BODY = 20 * 1024 * 1024
MAX_WEIGHTS = 8 * 1024 ** 3
KINDS = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.json': 'application/json'}     # 不查电脑上登记的文件类型，那里可能被别的软件改过
TEXTS = {'/LICENSE.txt': 'LICENSE', '/THIRD_PARTY_NOTICES.txt': 'THIRD_PARTY_NOTICES.md'}      # 许可证和第三方声明，“关于”里点开看
KEEP = 5                                   # 内存里最多保留最近看过的几份分析
analyses = {}
_opening = threading.Lock()                # 同时只打开一份记录。打开时要等推理的锁（service._lock），所以拿着推理的锁时不能再来要它，也不能拿它护着 analyses
_shelf = threading.Lock()                  # 只护着 analyses 的增删，拿着它时不做别的事


def _open_now():
    with _shelf:
        return list(analyses.values())


def _find(id_):
    with _shelf:                            # 正在换位置（_focus）时会有一瞬间不在里面，不拿锁会以为没有，又打开一份
        return analyses.get(id_)


def _analysis(id_):
    """内存里没有的，从牌谱记录里打开"""
    a = _find(id_)
    if a is None:
        with _opening:
            a = _find(id_)
            if a is None:
                x = history.load(id_)
                if x is None:
                    raise UserError(T('这次分析已经关闭，请重新导入牌谱。'))
                for b in _open_now():
                    b.pause()
                a = Analysis(x['record'], x['seat'], saved=x)
                _keep(a)
    return _focus(a)


def _new(text, seat, q):
    """q：请求。remember 存进牌谱记录；flow、threat 是设置里“拆开副露和巡目”“副露三组以上也算攻防难局”，不写就是开着"""
    for b in _open_now():                   # 新的分析一开始就要全部 CPU
        b.pause()
    return Analysis(text, seat, remember=bool(q.get('remember')) and text not in (_demo(), _demo('3p')),          # 示例不进牌谱记录
                    flow=q.get('flow') is not False, threat=q.get('threat') is not False)


def _focus(a):
    """后台要素表只给正在看的那份分析算，其余的暂停，回来看时接着算"""
    with _shelf:
        if a.id in analyses:                # 放到最后面：存满时先收走最久没看的，不是最早打开的
            analyses[a.id] = analyses.pop(a.id)
    for b in _open_now():
        if b is not a:
            b.pause()
    a.resume()
    return a


def _keep(a):
    evicted = []
    with _shelf:
        analyses[a.id] = a
        while len(analyses) > KEEP:
            evicted.append(analyses.pop(next(iter(analyses))))
    for old in evicted:
        old.close()


def _add(a):
    _keep(a)
    _focus(a)
    _spare()
    return a.overview()


def _spare():
    """设置里没选、正在看的这份也不用的 AI，从内存里放掉（大的有一两 GB）。正在推理就算了，下次再说"""
    if service._lock.acquire(blocking=False):
        try:
            models.trim([e for a in _open_now() for e in a.unload()])
        finally:
            service._lock.release()


def _forget(ids):
    """从牌谱记录里删掉；还开着的那份一起关掉，免得它又存回去"""
    for i in ids:
        with _shelf:
            a = analyses.pop(i, None)
        if a:
            with a._saving:                  # 正在存的先存完，再一起删
                a.remember = False
            a.close()
        history.remove(i)
    return history.listing()


def _int(v):
    if not isinstance(v, int) or isinstance(v, bool):
        raise UserError(T('请求里缺少必要的数字。'))
    return v


def _ais(force=False):
    """设置里“日麻 AI”一节要的全部内容"""
    entries = models.scan(force)

    def group(players):                    # 四人和三人麻将的 AI 不通用，分开选
        chosen = models.chosen(entries, players)
        return {'players': players, 'selected': [e['id'] for e in chosen], 'bot': models.bot(players), 'bots': models.bots(entries, players), 'estimate': models.estimate(chosen)}
    return {'folder': str(models.folder()), 'entries': entries, 'groups': [group(4), group(3)], 'sources': models.SOURCES, 'cost': models.COST, 'max': models.MAX,
            'components': components.status(), 'components_dir': str(components.root())}


def _save_ais(q):
    try:
        models.save(q.get('selected'), q.get('bot'), q.get('players', 4))
    except ValueError:
        raise UserError(T('请求格式不对')) from None
    _spare()
    return _ais()


def _open_folder():
    f = str(models.folder())
    if os.name == 'nt':
        os.startfile(f)                    # 只打开本机的模型文件夹
    else:
        import subprocess
        subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', f])
    return {'ok': True}


WINDOW = {'show': None, 'closing': False}  # 独立窗口的状态，由 window.py 填：show 是把窗口切到最前的函数
ASKED = threading.Event()                  # 有人来取过首页：窗口里的浏览器内核能用（window.py 靠它发现空白窗口）


def _show():
    """又双击了一次图标：新启动的那个程序来问，有窗口就切到最前，让它直接退出；正在关闭就让它等一下"""
    return {'ok': bool(WINDOW['show'] and WINDOW['show']()), 'closing': WINDOW['closing']}


def _about():
    return {'version': __version__, 'repo': REPO, 'folder': service.ROOT, 'data': str(local.home())}


def _save_ui(q):
    try:
        return local.save_ui(q)
    except ValueError:
        raise UserError(T('请求格式不对')) from None


def _component(fn, *args):
    """组件的安装、取消、删除：参数不对或正在安装时给使用者看得懂的话"""
    try:
        return fn(*args)
    except ValueError:
        raise UserError(T('请求格式不对')) from None
    except RuntimeError as e:
        raise UserError(i18n.why(e)) from None


def _redo(id_, q):
    """用现在的设置重新分析同一份牌谱"""
    old = _analysis(id_)
    return _add(_new(old.record(), old.seat, q))


def _demo(which=None):
    with open(service.DEMO_3P if which == '3p' else service.DEMO, encoding='utf-8') as h:
        return h.read()


def _text(q):
    if q.get('demo'):
        return _demo(q['demo'])
    return service.readable(str(q.get('link') or q.get('text', '')), bool(q.get('link')))


def _inspect(q):
    text = _text(q)
    x = service.inspect(text)
    if q.get('link'):
        x['seat'] = tenhou.viewpoint(str(q['link']))
    if not q.get('demo') and text != q.get('text'):
        x['record'] = text                 # 已经转换好的天凤牌谱，选完座位直接用它，不用再取一次
    return x


def _trace(id_):
    """最外层的键保持内部写法，界面要靠它判断怎么显示；里面的键和文字都翻译好"""
    return [{k: i18n.render(v, i18n.lang(), keys=True) for k, v in x.items()} for x in service.frozen(_analysis(id_).trace)]


GET = [
    (r'/api/status', service.status),
    (r'/api/about', _about),
    (r'/api/ui', local.ui),
    (r'/api/analyses/(\w+)', lambda i: _analysis(i).overview()),
    (r'/api/analyses/(\w+)/hands/(\d+)/(\d+)', lambda i, r, e: _analysis(i).detail(int(r), int(e))),
    (r'/api/analyses/(\w+)/hands/(\d+)/(\d+)/compare/(\w+)/(\w+)', lambda i, r, e, a, b: _analysis(i).compare(int(r), int(e), a, b)),
    (r'/api/analyses/(\w+)/hands/(\d+)/(\d+)/safe', lambda i, r, e: _analysis(i).safe(int(r), int(e))),
    (r'/api/analyses/(\w+)/hands/(\d+)/(\d+)/safe/(\w+)/(\w+)', lambda i, r, e, a, b: _analysis(i).safe(int(r), int(e), a, b)),
    (r'/api/analyses/(\w+)/trace', lambda i: {'trace': _trace(i)}),
    (r'/api/analyses/(\w+)/rounds/(\d+)', lambda i, r: _analysis(i).replay(int(r))),
    (r'/api/analyses/(\w+)/factors', lambda i: _analysis(i).factor_status()),
    (r'/api/progress', lambda: {'text': service.PROGRESS['text']}),
    (r'/api/ais', lambda: _ais()),
    (r'/api/llm', lambda: llm.public()),
    (r'/api/jobs/(\w+)', lambda j: explain.job(j).view()),
    (r'/api/components', lambda: components.status()),
    (r'/api/history', lambda: history.listing()),
]
POST = [
    (r'/api/show', lambda q: _show()),
    (r'/api/ui', _save_ui),
    (r'/api/inspect', _inspect),
    (r'/api/analyses', lambda q: _add(_new(_text(q), q.get('seat'), q))),
    (r'/api/analyses/(\w+)/whatif', lambda q, i: _analysis(i).whatif(
        _int(q.get('round')), _int(q.get('event')), q.get('a'), q.get('b'), q.get('cases'))),
    (r'/api/analyses/(\w+)/ask', lambda q, i: explain.ask(_analysis(i), _int(q.get('round')), _int(q.get('event')), q.get('text'), q.get('mode', 'ask'), q.get('a'), q.get('b'), q.get('given') is not False, bool(q.get('noise_clear')))),
    (r'/api/analyses/(\w+)/hands/(\d+)/(\d+)/retry', lambda q, i, r, e: _analysis(i).retry(int(r), int(e))),
    (r'/api/analyses/(\w+)/redo', lambda q, i: _redo(i, q)),
    (r'/api/jobs/(\w+)/cancel', lambda q, j: explain.job(j).cancel()),
    (r'/api/ais', lambda q: _save_ais(q)),
    (r'/api/ais/scan', lambda q: _ais(True)),
    (r'/api/ais/folder', lambda q: _open_folder()),
    (r'/api/components/install', lambda q: _component(components.install, q.get('name'), q.get('variant'))),
    (r'/api/components/cancel', lambda q: _component(components.cancel)),
    (r'/api/components/remove', lambda q: _component(components.remove, q.get('name'))),
    (r'/api/llm', lambda q: llm.save(q)),
    (r'/api/llm/test', lambda q: llm.test()),
    (r'/api/update', lambda q: update.check()),
    (r'/api/history/clear', lambda q: _forget([x['id'] for x in history.rows()])),
    (r'/api/history/([0-9a-f]{12})/delete', lambda q, i: _forget([i])),
]


class Handler(BaseHTTPRequestHandler):
    server_version = 'WhyDiscard'
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def _local(self):
        """记下这次要哪种语言，并挡住别的网站借浏览器访问本机服务（改域名指向 127.0.0.1，或跨站提交）"""
        i18n.set_lang(parse_qs(urlsplit(self.path).query).get('lang', [''])[0])
        port = self.server.server_address[1]
        ok = {f'127.0.0.1:{port}', f'localhost:{port}'}
        origin = self.headers.get('Origin')
        fetch_site = self.headers.get('Sec-Fetch-Site')
        return (self.headers.get('Host') in ok
                and (origin is None or urlsplit(origin).netloc in ok)
                and (fetch_site is None or fetch_site in ('same-origin', 'none')))

    def _content_length(self):
        raw = self.headers.get('Content-Length')
        if raw is None:
            return 0
        try:
            n = int(raw)
        except ValueError:
            return None
        return n if n >= 0 else None

    def _send(self, code, body, kind='application/json; charset=utf-8', extra=()):
        if not isinstance(body, bytes):
            body = json.dumps(i18n.render(body, i18n.lang()), ensure_ascii=False, allow_nan=False).encode()
        self.send_response(code)
        for k, v in (('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store'),
                     ('X-Content-Type-Options', 'nosniff'),
                     ('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"), *extra):
            self.send_header(k, v)
        if self.close_connection:
            self.send_header('Connection', 'close')                   # 不说的话，浏览器会把下一个请求发到正在关闭的连接上
        self.end_headers()
        self.wfile.write(body)

    def _route(self, table, *first):
        path = urlsplit(self.path).path
        for pattern, fn in table:
            m = re.fullmatch(pattern, path)
            if m:
                try:
                    return self._send(200, fn(*first, *m.groups()))
                except UserError as e:
                    return self._send(400, {'error': e.args[0]})
                except Exception as e:
                    traceback.print_exc()
                    return self._send(500, {'error': T('程序内部出错：{e}', e=f'{type(e).__name__}: {e}')})
        return None if path.startswith('/api/') is False else self._send(404, {'error': T('没有这个接口')})

    def do_GET(self):
        if urlsplit(self.path).path == '/majsoul_record_saver.user.js':     # 脚本管理器会从扩展页面来取，不查来源；内容本来就是公开的
            with open(USERSCRIPT, 'rb') as h:
                return self._send(200, h.read(), 'text/javascript; charset=utf-8')
        if not self._local():
            return self._send(403, {'error': T('只允许从本机访问')})
        path = urlsplit(self.path).path
        m = re.fullmatch(r'/api/analyses/(\w+)/trace/export', path)
        if m:
            try:
                _analysis(m.group(1))
            except UserError:
                return self._send(404, {'error': T('这次分析已经关闭')})
            body = json.dumps(i18n.render(_trace(m.group(1)), i18n.lang(), keys=True), ensure_ascii=False, indent=2).encode()
            return self._send(200, body, extra=[('Content-Disposition', "attachment; filename*=UTF-8''" + quote(i18n.lookup('为何切-过程记录', i18n.lang()) + '.json'))])
        if path.startswith('/api/'):
            return self._route(GET)
        if path in TEXTS and os.path.exists(os.path.join(service.ROOT, TEXTS[path])):
            with open(os.path.join(service.ROOT, TEXTS[path]), 'rb') as h:
                return self._send(200, h.read(), 'text/plain; charset=utf-8')
        if path == '/':
            ASKED.set()
        f = os.path.normpath(os.path.join(WEB, path.lstrip('/') or 'index.html'))
        if not f.startswith(WEB + os.sep) or not os.path.isfile(f):
            return self._send(404, {'error': T('没有这个页面')})
        kind = KINDS.get(os.path.splitext(f)[1], 'application/octet-stream')
        with open(f, 'rb') as h:
            self._send(200, h.read(), kind + ('; charset=utf-8' if kind.startswith('text/') else ''))

    def _skip(self, left):
        """拒绝以后把剩下的内容读完丢掉：不读完就断开，浏览器只知道连接断了，看不到原因"""
        while left > 0 and (b := self.rfile.read(min(left, 1 << 20))):
            left -= len(b)

    def _add_weights(self):
        """放入权重：请求体就是文件本身（几百 MB），边收边写，不放进内存"""
        self.close_connection = True
        if not self._local() or self.headers.get_content_type() != 'application/octet-stream':
            return self._send(403, {'error': T('只允许从本机界面访问')})
        n = self._content_length()
        if n is None:
            return self._send(400, {'error': T('请求格式不对')})
        name = parse_qs(urlsplit(self.path).query).get('name', [''])[0]
        if n > MAX_WEIGHTS:
            return self._send(413, {'error': T('文件太大，不像是权重。')})
        left = n

        def read(k):
            nonlocal left
            b = self.rfile.read(min(k, left))
            left -= len(b)
            return b
        try:
            return self._send(200, models.add(name, n, read))
        except ValueError as e:
            self._skip(left)                                           # 比如磁盘写满了，文件才收到一半
            return self._send(400, {'error': e.args[0]})

    def do_POST(self):
        if urlsplit(self.path).path == '/api/ais/import':
            return self._add_weights()
        if not self._local() or self.headers.get_content_type() != 'application/json':
            self.close_connection = True
            return self._send(403, {'error': T('只允许从本机界面访问')})
        n = self._content_length()
        if n is None:
            self.close_connection = True
            return self._send(400, {'error': T('请求格式不对')})
        if n > MAX_BODY:
            self.close_connection = True
            self._skip(n if n <= MAX_WEIGHTS else 0)
            return self._send(413, {'error': T('文件太大，不像是一份牌谱。')})
        try:
            q = json.loads(self.rfile.read(n))
            assert isinstance(q, dict)
        except (ValueError, AssertionError):
            return self._send(400, {'error': T('请求格式不对')})
        self._route(POST, q)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'      # 在 Windows 上打开它，两个程序会悄悄共用同一端口


def make_server(port):
    return Server(('127.0.0.1', port), Handler)
