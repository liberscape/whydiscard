"""启动、端口、界面设置和其他存在本机的小文件。不载入 AI，几秒跑完：python -m unittest app.tests.test_local"""
import base64
import http.client
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from app import __main__ as start
from app import components, i18n, local, net, server, service, update, window
from app.i18n import T
from app.server import make_server
from app.tests.test_app import _home


class 临时目录(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        h = _home(self.tmp.name)
        h.__enter__()
        self.addCleanup(h.__exit__)

    def serve(self, port=0):
        s = make_server(port)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return s.server_address[1]

    def ask(self, port, method, path, body=None):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
        self.addCleanup(c.close)
        c.request(method, path, None if body is None else json.dumps(body), {'Content-Type': 'application/json'})
        r = c.getresponse()
        return r.status, json.loads(r.read())


class 界面设置(临时目录):
    def test_存在数据文件夹里_换端口还在(self):
        a, b = self.serve(), self.serve()
        self.assertEqual(self.ask(a, 'GET', '/api/ui'), (200, {'settings': None, 'layout': None, 'lang': None}))
        self.assertEqual(self.ask(a, 'POST', '/api/ui', {'settings': {'best': 30}})[0], 200)
        self.assertEqual(self.ask(a, 'POST', '/api/ui', {'lang': 'ja'})[0], 200)                  # 只改一部分，别的不动
        self.assertEqual(self.ask(b, 'GET', '/api/ui')[1], {'settings': {'best': 30}, 'layout': None, 'lang': 'ja'})
        self.assertEqual(start.system_lang(), 'ja')                                                # 窗口的初始标题跟着选过的语言

    def test_不认识的内容不写进去_坏文件当作没有(self):
        a = self.serve()
        for q in ({'settings': 'x'}, {'别的': {}}, {'lang': 3}):
            self.assertEqual(self.ask(a, 'POST', '/api/ui', q)[0], 400, q)
        self.assertFalse((local.home() / 'ui.json').exists())
        local.write(local.home() / 'ui.json', b'{"settings": {"best')
        self.assertEqual(local.ui(), {'settings': None, 'layout': None, 'lang': None})

    @unittest.skipUnless(shutil.which('node'), '没有 Node')
    def test_同时存同一个文件也不出错(self):
        f, wrong = local.home() / 'x.json', []

        def work(n):
            for i in range(40):
                try:
                    local.write_json(f, {'n': [n] * 2000})
                except OSError as e:
                    wrong.append(e)

        ts = [threading.Thread(target=work, args=(n,)) for n in range(6)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(wrong, [])
        self.assertEqual(len(set(local.read_json(f)['n'])), 1)

    def test_以前存在浏览器里的设置会搬过来(self):
        store = os.path.join(self.tmp.name, 'store.mjs')
        shutil.copy(os.path.join(service.ROOT, 'app', 'web', 'store.js'), store)

        def run(saved, old):
            """打开一次界面：saved 是本机已经存的，old 是浏览器里以前存的。返回 读到的、写回本机的"""
            js = '''const [saved, old] = JSON.parse(process.argv[1]), sent = [];
              globalThis.localStorage = { getItem: k => old[k] ?? null };
              globalThis.fetch = async (u, o) => { if (o?.method) sent.push(JSON.parse(o.body)); return { ok: true, json: async () => structuredClone(saved) }; };
              const m = await import('./store.mjs');
              m.put('layout', { btn: 2 }); m.put('layout', { btn: 3 });
              await new Promise(r => setTimeout(r, 20));
              console.log(JSON.stringify([m.stored('settings'), m.stored('lang'), Object.assign({}, ...sent)]));'''
            out = subprocess.run(['node', '--input-type=module', '-e', js, json.dumps([saved, old])], cwd=self.tmp.name, capture_output=True, encoding='utf-8', timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)
            return json.loads(out.stdout)

        none = {'settings': None, 'layout': None, 'lang': None}
        self.assertEqual(run(none, {'nazekiru': '{"best":30}', 'nazekiru-lang': 'en'}), [{'best': 30}, 'en', {'settings': {'best': 30}, 'lang': 'en', 'layout': {'btn': 3}}])
        self.assertEqual(run({**none, 'settings': {'best': 40}}, {'nazekiru': '{"best":30}'}), [{'best': 40}, None, {'layout': {'btn': 3}}])      # 本机已经有的为准
        self.assertEqual(run(none, {'nazekiru': '{坏了'}), [None, None, {'layout': {'btn': 3}}])


class 端口(临时目录):
    def refuse(self, error):
        """让 8317 绑不上，别的端口照常"""
        return mock.patch.object(start, 'make_server', lambda port: (_ for _ in ()).throw(error) if port == start.DEFAULT_PORT else make_server(port))

    def test_默认端口被系统保留时立刻换一个(self):
        with self.refuse(PermissionError(13, '10013')), mock.patch.object(start.time, 'sleep', side_effect=AssertionError('不该等')):
            for use_window in (True, False):
                s = start.bind(None, use_window)
                self.assertNotEqual(s.server_address[1], start.DEFAULT_PORT)
                s.server_close()
            with mock.patch.object(start, 'DEFAULT_PORT', 12345):
                for use_window in (False, True):                                       # 使用者自己指定的端口：不管什么模式都不偷偷换
                    with self.assertRaises(PermissionError):
                        start.bind(12345, use_window)

    def test_默认端口被别的程序占着(self):
        with socket.socket() as other:
            other.bind(('127.0.0.1', 0))
            other.listen()
            with mock.patch.object(start, 'DEFAULT_PORT', other.getsockname()[1]), mock.patch.object(window, 'show_running', return_value=None):
                s = start.bind(None, True)                                             # 窗口自己知道地址，换一个就行
                self.assertNotEqual(s.server_address[1], other.getsockname()[1])
                s.server_close()
                with self.assertRaises(OSError):                                       # 浏览器模式多半是已经开着一个
                    start.bind(None, False)

    def test_窗口里一直空白时改用浏览器(self):
        """WebView2 装着却起不来：pywebview 只留下一个空白窗口。发现以后要关掉它，再双击图标就在浏览器里打开"""
        self.addCleanup(server.WINDOW.update, dict(server.WINDOW))
        asked, broken = threading.Event(), threading.Event()

        def close(wait=0):
            w, blank = mock.Mock(), []
            with mock.patch.object(server, 'ASKED', asked), mock.patch.object(window, '_broken', broken), mock.patch.object(window, 'BLANK_AFTER', wait):
                window.close_if_blank(w, blank)
            return bool(blank), w.destroy.called
        server.WINDOW['closing'] = False
        self.assertEqual(close(), (True, True))                                        # 一直没有动静
        broken.set()
        self.assertEqual(close(60), (True, True))                                      # 自己报告起不来，不用等
        broken.clear()
        asked.set()
        self.assertEqual(close(60), (False, False))                                    # 页面来过了
        asked.clear()
        server.WINDOW['closing'] = True
        self.assertEqual(close(), (False, False))                                      # 使用者自己先关了
        with mock.patch.object(window.webbrowser, 'open', return_value=True) as go:
            window.instead('http://127.0.0.1:1/')
            self.assertTrue(server.WINDOW['show']())
        go.assert_called_with('http://127.0.0.1:1/')

    def test_页面来过才算窗口能用(self):
        port = self.serve()
        with mock.patch.object(server, 'ASKED', threading.Event()) as asked:
            for path, want in (('/api/about', False), ('/', True)):
                c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
                c.request('GET', path)
                self.assertEqual(c.getresponse().status, 200)
                c.close()
                self.assertEqual(asked.is_set(), want)

    def test_开在别的端口的窗口也找得到(self):
        port = self.serve()
        old = dict(server.WINDOW)
        self.addCleanup(server.WINDOW.update, old)
        shown = []
        server.WINDOW.update(show=lambda: shown.append(1) or True)
        local.write_json(local.home() / 'running.json', {'port': port, 'pid': os.getppid()})
        self.assertEqual(local.running(), port)
        self.assertEqual((start.bind(None, True), shown), (None, [1]))
        s = start.bind(0, True)                                                        # 明确指定了端口的，照办
        s.server_close()
        self.assertEqual(shown, [1])

    def test_正在运行的记号(self):
        local.announce(4321)
        self.assertEqual(local.read_json(local.home() / 'running.json'), {'port': 4321, 'pid': os.getpid()})
        self.assertIsNone(local.running())                                             # 自己不算
        local.retire()
        self.assertFalse((local.home() / 'running.json').exists())
        p = subprocess.Popen([sys.executable, '-c', 'input()'], stdin=subprocess.PIPE)
        self.assertTrue(local.alive(p.pid))
        local.write_json(local.home() / 'running.json', {'port': 4321, 'pid': p.pid})
        local.retire()                                                                 # 别的程序写的不能删
        self.assertEqual(local.running(), 4321)
        p.communicate(b'\n')
        self.assertFalse(local.alive(p.pid))                                           # 已经结束：记号是上次意外退出留下的
        self.assertIsNone(local.running())


class 检查更新(临时目录):
    """用本机的假 GitHub，不联网"""
    def setUp(self):
        super().setUp()
        test = self
        test.seen = []

        class Fake(BaseHTTPRequestHandler):
            def do_HEAD(self):
                test.seen.append((self.path, self.headers['User-Agent']))
                self.send_response(test.code)
                if test.to:
                    self.send_header('Location', test.to)
                self.send_header('Content-Length', '0')
                self.end_headers()

            def log_message(self, *a):
                pass
        s = ThreadingHTTPServer(('127.0.0.1', 0), Fake)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.repo = f'http://127.0.0.1:{s.server_address[1]}/x/y'
        for p in (mock.patch.object(update, 'REPO', self.repo), mock.patch.object(update, '__version__', '0.9.0'),
                  mock.patch.object(update.urllib.request, 'getproxies', return_value={})):      # 本机设了代理时也不走它
            p.start()
            self.addCleanup(p.stop)
        self.port = self.serve()

    def click(self, code, to):
        self.code, self.to = code, to
        return self.ask(self.port, 'POST', '/api/update', {})

    def test_比较版本号(self):
        for tag, newer in (('v0.10.0', True), ('v1.0', True), ('v0.9.1', True), ('v0.9.0', False), ('v0.8.9', False)):      # 0.10 比 0.9 新，不能按文字比
            code, r = self.click(302, f'{self.repo}/releases/tag/{tag}')
            self.assertEqual((code, r['latest'], r['newer'], r['url']), (200, tag[1:], newer, self.repo + '/releases/latest'), tag)
        self.assertEqual(set(self.seen), {('/x/y/releases/latest', 'WhyDiscard')})                                             # 只问这一个地址，不打开跳转后的页面

    def test_读不到版本号时照实说(self):
        for code, to in ((302, self.repo + '/releases'), (404, None), (200, None), (500, None), (302, self.repo + '/releases/tag/beta')):
            status, r = self.click(code, to)
            self.assertEqual(status, 400)
            self.assertIn('没有读到', r['error'])

    def test_连不上时照实说(self):
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        with mock.patch.object(update, 'REPO', f'http://127.0.0.1:{port}/x/y'):
            status, r = self.click(302, None)
        self.assertEqual(status, 400)
        self.assertIn('连不上 GitHub', r['error'])

    def test_不点就不联网(self):
        self.assertEqual(self.ask(self.port, 'GET', '/api/about')[0], 200)
        self.assertEqual(self.ask(self.port, 'GET', '/api/update')[0], 404)
        self.assertEqual(self.seen, [])


class 联网(unittest.TestCase):
    def test_系统缺根证书时用自带的(self):
        """刚装好的 Windows 就是这样：系统里没有 GitHub 等网站要的根证书"""
        try:
            import certifi  # noqa: F401
        except ImportError:
            self.skipTest('没装 certifi')
        with mock.patch('ssl.SSLContext.load_default_certs'):
            names = {v for c in net.context().get_ca_certs() for x in c['subject'] for k, v in x if k == 'commonName'}
        self.assertTrue({'USERTrust ECC Certification Authority', 'ISRG Root X1', 'GTS Root R4'} <= names)

    def test_不信任私钥已经泄露的证书机构(self):
        try:
            import certifi
        except ImportError:
            self.skipTest('没装 certifi')
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        c.load_verify_locations(certifi.where())
        root = next(d for d, x in zip(c.get_ca_certs(True), c.get_ca_certs()) if 'ISRG Root X1' in str(x['subject']))
        self.assertEqual(base64.b64encode(bytes.fromhex(net._key_digest(root))).decode(), 'C5+lpZ7tcVwmwQIMcRtPbsQtWLABXhQzejna0wHFr8M=')      # Let's Encrypt 公布的值
        self.assertIs(net.context().sslsocket_class, net._Socket)
        with mock.patch.object(ssl.SSLSocket, 'do_handshake'), mock.patch.object(ssl.SSLSocket, 'get_verified_chain', return_value=[root]):
            s = net._Socket.__new__(net._Socket)
            s.do_handshake()
            with mock.patch.object(net, 'DISTRUSTED', {net._key_digest(root)}), self.assertRaises(ssl.SSLCertVerificationError):
                s.do_handshake()

    def test_对外联网都走同一处(self):
        for f in (service.ROOT + '/app/' + n for n in os.listdir(service.ROOT + '/app') if n.endswith('.py')):
            with open(f, encoding='utf-8') as h:
                s = h.read()
            if not f.endswith(('net.py', 'window.py')):      # window.py 只连本机
                self.assertNotRegex(s, r'urlopen\(|build_opener\(', f)


class 组件(临时目录):
    """换 PyTorch 运行环境的版本：失败了，原来能用的还在"""
    def setUp(self):
        super().setUp()
        self.c = components.root() / 'riichilm'
        self.put(self.c, 'cpu')
        for name, value in (('_uv', 'uv'), ('akochan', None)):      # Akochan 和这里无关，而且查它要先装好 jax
            p = mock.patch.object(components, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)
        components.JOB.clear()
        components.JOB.update(log=[], done=True)

    def put(self, at, variant):
        for d in ('venv/Scripts', 'src/mahjong'):
            (at / d).mkdir(parents=True, exist_ok=True)
        (at / 'venv' / 'Scripts' / 'python.exe').write_text(variant)
        (at / 'component.json').write_text(json.dumps({'variant': variant, 'commit': 'x'}))

    def install(self, run):
        with mock.patch.object(components, '_run', run), mock.patch.object(components, '_riichilm_src', lambda d: self.put(d, 'new')):
            components._install_riichilm('cu130')

    def test_数据文件夹还不存在时也能装(self):
        shutil.rmtree(local.home(), ignore_errors=True)
        with mock.patch.object(components, '_uv', side_effect=RuntimeError('到这一步了')), self.assertRaisesRegex(RuntimeError, '到这一步了'):
            components._install_riichilm('cpu')

    def test_报错能跟着界面语言变(self):
        busy = T('已经有一个组件在安装')
        with mock.patch.dict(components.JOB, done=False), self.assertRaises(service.UserError) as e:
            server._component(components.install, 'riichilm', 'cpu')
        self.assertEqual([i18n.render(e.exception.args[0], x) for x in i18n.LANGS], [i18n.render(busy, x) for x in i18n.LANGS])
        with mock.patch.object(components, '_install_riichilm', side_effect=RuntimeError(T('{p} 里的文件正被占用，没法替换。请重新启动“为何切”再试一次。', p='X'))):
            components.install('riichilm', 'cpu')
            for _ in range(100):
                if components.JOB.get('done'):
                    break
                time.sleep(.05)
        self.assertIn('X', components.JOB['error'])
        self.assertNotRegex(i18n.render(components.JOB, 'en')['error'], '[一-鿿]')

    def test_失败时原来的还能用(self):
        def broken(cmd, *a, **k):
            if 'pip' in cmd:
                raise RuntimeError('断网')
        with self.assertRaises(RuntimeError):
            self.install(broken)
        self.assertEqual(components.riichilm()['variant'], 'cpu')

    def test_安装版给PyTorch带上运行库(self):
        # 真实安装包布局：WhyDiscard.exe 在根目录，VC 运行库在 python/ 子目录里
        app_root = os.path.join(self.tmp.name, 'app_root')
        py_dir = os.path.join(app_root, 'python')
        os.makedirs(py_dir)
        exe = os.path.join(app_root, 'WhyDiscard.exe')
        for n in components.VC_RUNTIME:
            with open(os.path.join(py_dir, n), 'w') as h:
                h.write(n)

        def run(cmd, *a, **k):
            if components.TORCH in cmd:
                os.makedirs(components.root() / 'riichilm-new' / 'venv' / 'Lib' / 'site-packages' / 'torch' / 'lib')
        with mock.patch.object(service, 'PACKAGED', True), mock.patch.object(service, 'ROOT', app_root), mock.patch.object(components.sys, 'executable', exe):
            self.install(run)
        self.assertEqual({f.name for f in (self.c / 'venv' / 'Lib' / 'site-packages' / 'torch' / 'lib').iterdir()}, set(components.VC_RUNTIME))
        self.assertIn('size_gb', json.loads((self.c / 'component.json').read_text(encoding='utf-8')))

    def test_安装失败也清理uv缓存(self):
        cache = components.root() / '.uv-cache'
        cache.mkdir(parents=True, exist_ok=True)
        (cache / 'big.bin').write_bytes(b'x')
        with mock.patch.object(components, '_install_riichilm', side_effect=RuntimeError('断网')):
            components.install('riichilm', 'cpu')
            for _ in range(100):
                if components.JOB.get('done'):
                    break
                time.sleep(.05)
        self.assertFalse(cache.exists())

    def test_刚启动下载程序时点取消也马上停(self):
        def say(text, pct=None):                    # 检查完有没有取消，到拿到进程之间，使用者点了取消
            components.JOB['cancel'] = True
        t = time.time()
        with mock.patch.object(components, '_say', say), self.assertRaises(components.Cancelled):
            components._run([sys.executable, '-c', 'import time; time.sleep(30)'], '下载')
        self.assertLess(time.time() - t, 15)

    def test_删除时连下载工具一起删(self):
        def leftovers():
            for d in ('python', 'tools/uv', '.uv-cache'):
                (components.root() / d).mkdir(parents=True, exist_ok=True)
        leftovers()
        components.remove('riichilm')
        self.assertEqual(list(components.root().iterdir()), [])
        for installed in (False, True):             # 没装成：以前没有能用的就全清掉，有的话它的 Python 要留着
            leftovers()
            if installed:
                self.put(self.c, 'cpu')
            with mock.patch.object(components, '_install_riichilm', side_effect=RuntimeError('断网')):
                components.install('riichilm', 'cpu')
                for _ in range(100):
                    if components.JOB.get('done'):
                        break
                    time.sleep(.05)
            self.assertEqual(sorted(x.name for x in components.root().iterdir()), ['python', 'riichilm', 'tools'] if installed else [])

    def test_装好才换上去(self):
        self.install(lambda cmd, *a, **k: None)
        self.assertEqual(components.riichilm()['variant'], 'cu130')
        self.assertEqual([x.name for x in components.root().iterdir()], ['riichilm'])

    @unittest.skipUnless(os.name == 'nt', '只有 Windows 会因为文件被占用而换不了')
    def test_旧的正被占用时说清楚_不弄坏(self):
        with open(self.c / 'venv' / 'busy.dll', 'wb'), mock.patch.object(components.time, 'sleep'):
            with self.assertRaises(RuntimeError) as e:
                self.install(lambda cmd, *a, **k: None)
            self.assertIn('占用', str(e.exception))
            self.assertEqual(components.riichilm()['variant'], 'cpu')
            with self.assertRaises(RuntimeError):
                components.remove('riichilm')
        components.remove('riichilm')
        self.assertFalse(self.c.exists())


class 临时文件(unittest.TestCase):
    def test_清掉上次意外退出留下的(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(tempfile, 'gettempdir', return_value=tmp):
            old = time.time() - 3 * 86400
            names = {'nazekiru-999999999-abc': False, f'nazekiru-{os.getpid()}-abc': True, 'nazekiru-a1b2c3d4': False, 'nazekiru-00000000': True, '别的': True}
            for n in names:
                os.mkdir(os.path.join(tmp, n))
                with open(os.path.join(tmp, n, 'record.json'), 'w') as h:
                    h.write('{}')
            for n in ('nazekiru-a1b2c3d4', '别的'):                                 # 以前的版本留下的没有编号，看时间
                os.utime(os.path.join(tmp, n), (old, old))
            service.sweep()
            self.assertEqual({n: os.path.exists(os.path.join(tmp, n)) for n in names}, names)


if __name__ == '__main__':
    unittest.main()
