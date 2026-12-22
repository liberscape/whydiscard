"""后端测试。在项目根目录运行：python -m unittest app.tests.test_app -v"""
import http.client
import importlib.util
import json
import math
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

REAL_MODELS = os.path.join(os.path.expanduser('~'), '.nazekiru', 'models')     # 使用者自己下载的 AI（有才测）

from app import explain, i18n, models, server, service, window
from app.server import analyses, make_server
from app.service import Analysis, UserError



class _home:
    """临时换成别的 NAZEKIRU_HOME（读使用者真实的模型和组件）"""
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.old = os.environ['NAZEKIRU_HOME']
        os.environ['NAZEKIRU_HOME'] = self.path

    def __exit__(self, *a):
        os.environ['NAZEKIRU_HOME'] = self.old


def read(f):
    with open(f, encoding='utf-8') as h:
        return h.read()


class 示例牌谱(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Analysis(read(service.DEMO), 2)

    @classmethod
    def tearDownClass(cls):
        cls.a.close()

    def test_每一手都能打开且数据自洽(self):
        for h in self.a.overview()['hands']:
            d = self.a.detail(h['round'], h['event'])
            t = d['table']
            self.assertAlmostEqual(sum(c['p'] for c in d['candidates']), 1, 6)
            self.assertEqual(d['candidates'][0]['act'], h['best'])
            self.assertIn(h['actual'], [c['act'] for c in d['candidates']])
            self.assertEqual(sum(s['score'] for s in t['seats']) + 1000 * t['kyotaku'], 100000)
            melds = len(t['seats'][0]['melds'])
            size = len(t['hand']) + (t['drawn'] is not None) + 3 * melds
            self.assertIn(size, (13, 14), (h['name'], h['event']))
            own = t['hand'] + [t['drawn']]
            for c in d['candidates']:                             # 能切的牌必须在手里
                if c['act'] in service.engine().ACT[:37]:
                    self.assertIn(c['act'], own, (h['name'], h['event']))
            if h['actual'] in ('pon', 'chi_low', 'chi_mid', 'chi_high', 'pass'):
                self.assertTrue(t['asked'] or t['drawn'], (h['name'], h['event']))

    def test_逐步回放和每一手对得上(self):
        o = self.a.overview()
        for i, r in enumerate(o['rounds']):
            rp = self.a.replay(i)
            self.assertEqual(len(rp['steps']) + 1, r['steps'])
            for st in rp['steps']:                                # 点数加供托始终是 10 万
                self.assertEqual(sum(x['score'] for x in st['seats']) + 1000 * st['kyotaku'], 100000)
            if i + 1 < len(o['rounds']):                          # 这一局的结束点数就是下一局的开局点数
                self.assertEqual(rp['end']['scores'], self.a.replay(i + 1)['start'], r['name'])
        for h in o['hands']:
            st = self.a.replay(h['round'])['steps'][h['step']]
            w, me, t = st['what'], st['seats'][0], self.a.detail(h['round'], h['event'])['table']
            self.assertTrue(w.get('who') == 0 and w['type'] in ('zimo', 'gangzimo', 'chi', 'pon')
                            or w.get('who') not in (0, None) and w['type'] in ('dapai', 'kakan', 'ankan'), (h['name'], h['event'], w))
            self.assertEqual(sorted(me['hand'] + [me['drawn']] * bool(me['drawn'])), sorted(t['hand'] + [t['drawn']] * bool(t['drawn'])), (h['name'], h['event']))
            self.assertEqual(h['score'], me['score'])
            if h['dealin']:
                self.assertEqual(o['rounds'][h['round']]['dealin'], 0)
        self.assertEqual(sum(h['dealin'] for h in o['hands']), sum(r['dealin'] == 0 for r in o['rounds']))
        with self.assertRaises(UserError):
            self.a.replay(len(o['rounds']))

    def test_要素表相加等于合计(self):
        self.assertTrue(self.a.factors)
        for r, e in self.a.factors:
            f = self.a.detail(r, e)['factors']
            self.assertAlmostEqual(f['base'] + sum(x['value'] for x in f['items']), f['total'], 5)
            self.assertEqual(len(f['combos']), 2 ** len(f['items']))
            self.assertTrue(all(math.isfinite(c['value']) for c in f['combos']))

    def test_立直当作前提时只比较其余要素(self):
        run, n = service.engine(), 0
        for key in self.a.factors:
            f = self.a.detail(*key)['factors']
            g, riichi = f['given'], [x['name'] for x in f['items'] if x['name'].endswith('立直')]       # 难局必有别家立直
            self.assertEqual({x['name'] for x in g['riichi']}, set(riichi))
            self.assertEqual({x['name'] for x in g['items']}, {x['name'] for x in f['items']} - set(riichi))
            self.assertAlmostEqual(g['base'] + sum(x['value'] for x in g['items']), f['total'], 5)
            find = lambda gone: next(c['value'] for c in f['combos'] if set(c['removed']) == set(gone))
            self.assertEqual((g['without'], g['base']), (find(riichi), find([x['name'] for x in g['items']])))
            keep = [c['value'] for c in f['combos'] if not set(c['removed']) & set(riichi)]                # 去掉过立直的组合一个都没用到
            self.assertEqual(run.shapley(keep, len(g['items'])), [next(x['value'] for x in g['items'] if x['name'] == k) for k in f['combos'][-1]['removed'] if k not in riichi])
            self.assertEqual(service.premise(f)['items'], g['items'])
            n += len(g['items'])
        self.assertGreater(n, 10)
        self.assertEqual(service.premise({'items': []}), {'items': []})                                   # 没人立直时原样
        self.assertIsNone(run.given([1., 0.], ['点数状况']))

    def test_这张牌如果是现物(self):
        a, run, made = self.a, service.engine(), 0
        for key in a.factors:
            f = a.detail(*key)['factors']
            if 'safe' not in f:
                self.assertLess(abs(a._gap(key, f['a'], f['b'])), 3)                                      # 两边一样危险，谈不上这张牌的危险
                continue
            x = f['safe']
            self.assertNotEqual(x, 'pending')                                                             # 难局导入时就算好
            made += x is not None
            if x:
                self.assertIn(x['tile'], f['a'] + f['b'])
                self.assertTrue(math.isfinite(x['total']))
        self.assertGreater(made, 3)
        for key, tile, who, total in (((6, 67), '7m', ['下家', '对面'], 5.57), ((7, 28), '1p', ['下家'], 3.09)):
            x = a.detail(*key)['factors']['safe']
            self.assertEqual((x['tile'], x['who']), (tile, who))
            self.assertAlmostEqual(x['total'], total, delta=.02)
        self.assertIsNone(a.detail(7, 20)['factors']['safe'])                                             # 立直家只打过两张，没有能换的

        # 改出来的局面：只换了立直家牌河里的一张，换成那张牌；立直宣言牌和其余的都没动
        n = len(a.trace)
        found = run.safer(a.prep, [{'round': 6, 'event': 67, 'tile': '7m', 'keep': ['4s']}], a.tmp)[0]
        river = lambda j: [(e['actor'], e['pai']) for e in j['ev'] if e['type'] == 'dahai']
        rivers = [river(j) for j in found['all']]
        self.assertEqual(len({str(r) for r in rivers}), len(rivers))
        same = [i for i in range(len(rivers[0])) if len({r[i] for r in rivers}) == 1]
        for r in rivers:
            changed = [r[i] for i in range(len(r)) if i not in same]
            self.assertEqual({p for _, p in r if p == '7m'}, {'7m'})
            self.assertEqual(len({x for x, p in changed if p == '7m'}), 2)                                # 两家立直，各换一张
            self.assertNotIn('4s', [p for _, p in changed])

        # 已经算过的不重算；自选的两边现算，反过来正负相反；选得不对时拒绝
        self.assertEqual(a.safe(6, 67)['safe'], a.detail(6, 67)['factors']['safe'])
        self.assertEqual(len(a.trace), n)
        x, y = a.safe(6, 67, '4s', '7p')['safe'], a.safe(6, 67, '7p', '4s')['safe']
        self.assertEqual((x['tile'], y['tile'], len(a.trace)), ('7p', '7p', n + 2))
        self.assertAlmostEqual(x['total'], -y['total'], places=5)
        self.assertEqual(a.compare(6, 67, '4s', '7p', wait=60)['safe'], x)
        with self.assertRaises(UserError):
            a.safe(6, 67, '4s', 'nope')

    def test_试算现物出错时不影响要素表(self):
        from unittest import mock
        key = (6, 67)
        kept, n = dict(self.a.S), len(self.a.trace)
        self.addCleanup(self.a.S.update, kept)
        self.a.S.clear()
        with mock.patch.object(service.engine(), 'safer', side_effect=RuntimeError('坏了')):
            self.a._measure_hard([key])
        self.assertTrue(any('失败' in t for t in self.a.trace[n:]))
        self.assertEqual(self.a.detail(*key)['factors']['safe'], 'pending')                               # 打开那一手时还会再试
        self.assertIn('total', self.a.detail(*key)['factors'])

    def test_改条件重跑会留下过程记录(self):
        r, e = next(iter(self.a.factors))
        f = self.a.detail(r, e)['factors']
        n = len(self.a.trace)
        got = self.a.whatif(r, e, f['a'], f['b'], [{'name': '点数拉平', 'edits': [{'op': 'flat_scores'}]},
                                                 {'name': '写错了谁', 'edits': [{'op': 'unriichi', 'who': '左家'}]}])
        self.assertAlmostEqual(got['base'], f['total'], 4)
        self.assertIn('total', got['cases'][0])
        self.assertIn('who 只能是', got['cases'][1]['error'])
        self.assertEqual(len(self.a.trace), n + 1)
        self.assertEqual(self.a.trace[-1]['结果'], got)
        for bad in ((['9m9'], f['b']), (f['a'], f['a']), ([], f['b'])):
            with self.assertRaises(UserError):
                self.a.whatif(r, e, *bad, [{'name': 'x', 'edits': [{'op': 'flat_scores'}]}])

    def test_立直时切哪张也能改条件重跑(self):
        """宣言之前改，再接上宣言。和要素表是同一套算法，所以合计、只去掉一项的合计都要对得上；别的手也一样"""
        j = json.loads(read(service.DEMO))
        south3 = [Analysis(json.dumps({**j, 'rounds': j['rounds'][7:8]}), seat) for seat in (0, 3)]      # 这一局里，这两家立直时都有两张可切
        after = [(x, k) for x in south3 for k in x.decisions if x._after_reach(*k)]
        for x in south3:
            self.addCleanup(x.close)
        self.assertEqual(len(after), 2)
        for x, key in (*after, (self.a, next(iter(self.a.factors))), (self.a, next(k for k in self.a.decisions if k not in self.a.V))):
            a, b = [c['act'] for c in x.detail(*key)['candidates']][:2]
            f = x.compare(*key, a, b, wait=60)
            names = [x['name'] for x in f['items']]
            r = x.whatif(*key, [a], [b], [{'name': n, 'edits': [{'op': 'strip', 'names': [n]}]} for n in names] or [{'name': 'x', 'edits': [{'op': 'flat_scores'}]}])
            self.assertAlmostEqual(r['base'], f['total'], 3)
            for c, i in zip(r['cases'], f['items']):
                self.assertAlmostEqual(c['total'], f['total'] - i['single'], 3, (key, i['name']))
        x, key = after[0]
        for edit, why in (({'op': 'hand', 'from': '6s', 'to': 'P'}, '没有听牌'), ({'op': 'scores', 'values': [900, 40000, 30000, 29100]}, '不能少于 1000')):      # 改完已经不能立直了，不能照样当作立直
            c = x.whatif(*key, ['1m'], ['3m'], [{'name': 'x', 'edits': [edit]}])['cases'][0]
            self.assertIn(why, c.get('error', ''))
            self.assertIsNone(re.search('[一-鿿]', c['error'].to('en')))

    def test_两边一样安全或一样危险的不叫攻防难局(self):
        """列表里的标记要和右侧卡片一致：有要素表，但危险度差不多的，只比牌名"""
        marks = {(h['round'], h['event']): h['factors']['attack_defense'] for h in self.a.overview()['hands'] if h['factors']}
        self.assertEqual(marks, {k: self.a.detail(*k)['factors']['attack_defense'] for k in self.a.factors})
        self.assertEqual({True, False}, set(marks.values()))                         # 示例牌谱里两种都有

    def test_认得出东风战(self):
        """脚本记了对局类型就用它；没记的从最后一局推断，拿不准的不说"""
        self.assertFalse(self.a.overview()['east'])                                  # 示例是半庄
        j, a = json.loads(read(service.DEMO)), self.a

        def east(last, scores, **more):
            b = object.__new__(Analysis)
            b.players = 4
            b.R, b.record = [{'round': last, 'end': {'scores': scores}}], lambda: json.dumps({**j, **more})
            return b.east
        ok, low = [31000, 29000, 20000, 20000], [28000, 27000, 24000, 21000]
        self.assertEqual([east('东4局', ok), east('东4局', low), east('南2局', ok), east('南4局', ok)], [True, True, True, False])
        self.assertEqual([east('东4局', [-100, 50100, 25000, 25000]), east('南2局', low), east('东2局', ok)], [False, False, False])      # 被飞；没到 30000；中途断的
        self.assertEqual([east('东4局', ok, mode=2), east('南2局', [-100, 50100, 25000, 25000], mode=1)], [False, True])
        facts = explain.build_facts({**a.detail(*next(iter(a.factors))), 'east': True}, False)
        self.assertIn('东风战', facts['局面']['对局'])

    def test_坏文件给出中文提示(self):
        for text in ('', 'abc', '[]', '{}', '{"format":"majsoul-compact-1","rounds":[]}'):
            with self.assertRaises(UserError):
                service.parse_record(text)
        j = json.loads(read(service.DEMO))
        j['rounds'] = [j['rounds'][0].replace('T', 'X', 1)]
        with self.assertRaises(UserError) as c:
            Analysis(json.dumps(j), 0)
        self.assertIn('不认识的记号', str(c.exception))

    def test_内容残缺的牌谱不把程序错误丢给使用者(self):
        for demo in (service.DEMO, service.DEMO.replace('demo.json', 'sanma.json')):
            j = json.loads(read(demo))
            for bad in ('', j['rounds'][1][:30], j['rounds'][1].split('|')[0], ' '.join([j['rounds'][1].split(' ')[0][:-2], *j['rounds'][1].split(' ')[1:]])):
                with self.assertRaises(UserError) as c:
                    Analysis(json.dumps({**j, 'rounds': [j['rounds'][0], bad]}), 0)
                said = c.exception.args[0]
                self.assertRegex(said, '第 2 局读不出来|不是三人麻将的牌谱')
                self.assertNotRegex(i18n.render(said, 'en'), '[一-鿿]')


class 本机服务(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = make_server(0)
        cls.port = cls.s.server_address[1]
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown()
        cls.s.server_close()
        while analyses:
            analyses.popitem()[1].close()

    def ask(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=120)
        self.addCleanup(c.close)
        h = {'Content-Type': 'application/json', **{k.replace('_', '-'): v for k, v in headers.items()}}
        c.request(method, path, None if body is None else json.dumps(body), h)
        r = c.getresponse()
        data = r.read()
        return r.status, (json.loads(data) if 'json' in r.headers['Content-Type'] else data.decode())

    def test_完整流程(self):
        self.assertEqual(self.ask('GET', '/api/status'), (200, {'problem': None, 'setup': None}))
        self.assertEqual(self.ask('POST', '/api/inspect', {'demo': True})[1]['rounds'], 9)
        code, o = self.ask('POST', '/api/analyses', {'demo': True, 'seat': 2})
        self.assertEqual(code, 200)
        h = next(h for h in o['hands'] if h['factors'])
        code, d = self.ask('GET', f'/api/analyses/{o["id"]}/hands/{h["round"]}/{h["event"]}')
        self.assertEqual((code, d['name']), (200, h['name']))
        code, t = self.ask('GET', f'/api/analyses/{o["id"]}/trace/export')
        self.assertEqual((code, len(t)), (200, 6))           # 载入 AI、读牌谱、评估、找难局、拆解、试算现物
        code, x = self.ask('GET', f'/api/analyses/{o["id"]}/hands/6/67/safe')
        self.assertEqual((code, x['safe']['tile'], round(x['safe']['total'], 1)), (200, '7m', 5.6))
        self.assertEqual(self.ask('GET', f'/api/analyses/{o["id"]}/hands/6/67/safe/4s/7p')[1]['safe']['tile'], '7p')
        self.assertEqual(self.ask('GET', f'/api/analyses/{o["id"]}/hands/6/67/safe/4s/4s')[0], 400)
        self.assertEqual(self.ask('GET', f'/api/analyses/{o["id"]}/factors')[1]['left'], 0)
        code, ais = self.ask('GET', '/api/ais')
        four = ais['groups'][0]                              # 四人、三人麻将的 AI 分开选
        self.assertEqual((code, [g['players'] for g in ais['groups']], four['selected'], ais['entries'][0]['name']), (200, [4, 3], [ais['entries'][0]['id']], 'Mortal 298k'))
        self.assertEqual(self.ask('POST', '/api/ais', {'selected': 'x'})[0], 400)
        self.assertEqual(ais['max'], 3)
        self.assertEqual(self.ask('POST', '/api/ais', {'selected': ['a', 'b', 'c', 'd']})[0], 400)   # 最多同时比较 3 个
        code, ais = self.ask('POST', '/api/ais', {'selected': ['nope', ais['entries'][0]['id']], 'bot': 'C'})
        self.assertEqual((code, ais['groups'][0]['selected'], ais['groups'][0]['bot']), (200, [ais['entries'][0]['id']], 'C'))   # 找不到的忽略
        code, o2 = self.ask('POST', f'/api/analyses/{o["id"]}/redo', {})
        self.assertEqual((code, o2['total'], o2['seat']), (200, o['total'], 2))
        self.assertEqual(self.ask('POST', '/api/analyses', {'demo': True, 'seat': 9})[0], 400)
        self.assertEqual(self.ask('GET', f'/api/analyses/{o["id"]}/hands/0/0')[0], 400)
        code, r = self.ask('GET', f'/api/analyses/{o["id"]}/rounds/0')
        self.assertEqual((code, len(r['steps']) + 1), (200, o['rounds'][0]['steps']))
        self.assertEqual(self.ask('GET', f'/api/analyses/{o["id"]}/rounds/99')[0], 400)

    def test_文件太大时说得出原因(self):
        """要读完再回答：没读完就断开，浏览器只会说连不上本机程序"""
        code, r = self.ask('POST', '/api/inspect', {'text': 'x' * (server.MAX_BODY + 5_000_000)})
        self.assertEqual(code, 413)
        self.assertIn('不像是一份牌谱', r['error'])

    def test_端口被占用时报错而不是悄悄共用(self):
        with self.assertRaises(OSError):
            make_server(self.port)

    def test_能从本机安装雀魂脚本(self):
        for h in ({}, {'Origin': 'chrome-extension://dhdgffkkebhmkfjojejmpbldmpobfkfo'}):
            code, text = self.ask('GET', '/majsoul_record_saver.user.js', **h)
            self.assertEqual((code, text.startswith('// ==UserScript==')), (200, True))

    def test_界面的每种文件都认得类型(self):
        self.assertLessEqual({os.path.splitext(n)[1] for n in os.listdir(server.WEB)}, set(server.KINDS))

    def test_只接受本机界面的请求(self):
        self.assertEqual(self.ask('GET', '/api/status', Host='evil.example')[0], 403)
        self.assertEqual(self.ask('POST', '/api/inspect', {'demo': True}, Origin='https://evil.example')[0], 403)
        self.assertEqual(self.ask('POST', '/api/inspect', {'demo': True}, Content_Type='text/plain')[0], 403)
        for p in ('/../service.py', '/..%2fservice.py', '/%2e%2e/service.py', '/api/none'):
            self.assertEqual(self.ask('GET', p)[0], 404, p)


class 第一次打开(unittest.TestCase):
    """没有权重时的引导：放入权重、核对、坏文件不留下"""
    @classmethod
    def setUpClass(cls):
        cls.s = make_server(0)
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown()
        cls.s.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        h = _home(self.tmp.name)
        h.__enter__()
        self.addCleanup(h.__exit__)
        old = models._default_path
        models._default_path = lambda players=4: os.path.join(self.tmp.name, 'none.pth')
        self.addCleanup(setattr, models, '_default_path', old)

    def ask(self, method, path, body=None, kind='application/octet-stream', **headers):
        c = http.client.HTTPConnection('127.0.0.1', self.s.server_address[1], timeout=120)
        self.addCleanup(c.close)
        c.request(method, path, body, {'Content-Type': kind, **headers})
        r = c.getresponse()
        data = r.read()
        return r.status, json.loads(data) if 'json' in r.headers['Content-Type'] else data.decode()

    def left(self):
        return sorted(os.listdir(os.path.join(self.tmp.name, 'models')))

    def test_放入权重后就能用(self):
        code, st = self.ask('GET', '/api/status')
        self.assertEqual((code, st['problem'], st['setup']['file']), (200, None, 'mortal_298k.pth'))
        self.assertIn('huggingface.co', self.ask('POST', '/api/analyses', b'{"demo": true, "seat": 2}', 'application/json')[1]['error'])
        with open(os.path.join(service.ROOT, 'mortal_298k.pth'), 'rb') as h:
            whole = h.read()
        self.assertEqual(len(whole) >> 20, st['setup']['size_mb'] - 1)                  # 界面说约 125 MB
        code, e = self.ask('POST', '/api/ais/import?name=' + 'x%20(1).pth', whole)
        self.assertEqual((code, e['name'], e['known'], e['problem'], e['sha256']), (200, 'Mortal 298k', True, None, service.WEIGHTS_SHA256))
        self.assertEqual(self.left(), ['.index-2.json', 'x (1).pth'])
        self.assertEqual(self.ask('GET', '/api/status')[1], {'problem': None, 'setup': None})
        self.assertEqual(self.ask('POST', '/api/ais/import?name=y.pth', whole)[1]['id'], e['id'])      # 同一份放两次，只留一份
        self.assertEqual(self.left(), ['.index-2.json', 'x (1).pth'])

    def test_坏文件说明原因且不留下(self):
        with open(os.path.join(service.ROOT, 'mortal_298k.pth'), 'rb') as h:
            part = h.read(3_000_000)
        for name, body in (('mortal_298k.pth', part), ('a.pth', b'<html>'), ('a.safetensors', b'x' * 100), ('a.pt', b''), ('a.exe', b'MZ'), ('..%2F..%2Fa.pth', b'x'), ('', b'x')):
            for lang in ('zh', 'en', 'ja'):
                code, r = self.ask('POST', f'/api/ais/import?lang={lang}&name={name}', body)
                self.assertEqual((code, bool(r['error'])), (400, True), name)
        self.assertEqual([x for x in self.left() if x != '.index-2.json'], [])
        self.assertTrue(self.ask('GET', '/api/status')[1]['setup'])

    def test_收到一半就写不下去时说得出原因(self):
        def add(name, size, read):
            read(1000)
            raise ValueError('写不进模型文件夹')
        with mock.patch.object(models, 'add', add):
            self.assertEqual(self.ask('POST', '/api/ais/import?name=a.pth', b'x' * 30_000_000), (400, {'error': '写不进模型文件夹'}))

    def test_RiichiLM_的权重先放后放配套文件都认得出(self):
        cfg = json.dumps({'model': {'name': 'qwen3', 'input_schema': 'majang-policy-v1', 'num_hidden_layers': 2, 'hidden_size': 8}}).encode()
        folder = models.folder()
        code, r = self.ask('POST', '/api/ais/import?name=mine.pt', b'not a known one')
        self.assertEqual(code, 400)
        self.assertIn('.json', r['error'])
        (folder / 'mine.pt').write_bytes(b'not a known one')                     # 自己放进文件夹的，先扫描过一次
        self.assertIsNone(models.scan()[0]['kind'])
        code, e = self.ask('POST', '/api/ais/import?name=mine.json', cfg)
        self.assertEqual((code, e['kind'], os.path.basename(e['file'])), (200, 'riichilm', 'mine.pt'))
        self.assertEqual(models.scan()[0]['kind'], 'riichilm')
        os.remove(folder / 'mine.json')
        self.assertIsNone(models.scan()[0]['kind'])
        code, e = self.ask('POST', '/api/ais/import?name=other.json', cfg)       # 先放 .json
        self.assertEqual((code, e), (200, {'name': 'other.json', 'sidecar': True}))
        self.assertEqual(self.ask('POST', '/api/ais/import?name=other.pt', b'another one')[1]['kind'], 'riichilm')
        self.assertEqual(self.ask('POST', '/api/ais/import?name=x.json', b'{"rounds": []}')[0], 400)

    def test_以前认不出的权重_换了版本再认一次(self):
        (models.folder() / 'new.pth').write_bytes(b'something new')
        with mock.patch.object(models, '_identify', wraps=models._identify) as again:
            models.scan()
            models.scan()
            self.assertEqual(again.call_count, 1)
            with mock.patch.object(models, '__version__', '99.0.0'):
                models.scan()
                models.scan()
            self.assertEqual(again.call_count, 2)

    def test_别的网站不能塞文件(self):
        self.assertEqual(self.ask('POST', '/api/ais/import?name=a.pth', b'x', Origin='https://evil.example')[0], 403)
        self.assertEqual(self.ask('POST', '/api/ais/import?name=a.pth', b'x', 'text/plain')[0], 403)

    def test_已经开着窗口时不另开(self):
        from app import server, window
        port = self.s.server_address[1]
        old = dict(server.WINDOW)
        self.addCleanup(server.WINDOW.update, old)
        self.assertIsNone(window.show_running(port))                   # 没有窗口（浏览器模式）
        shown = []
        server.WINDOW.update(show=lambda: shown.append(1) or True)
        self.assertEqual((window.show_running(port), shown), ('shown', [1]))
        server.WINDOW.update(show=None, closing=True)
        self.assertEqual(window.show_running(port), 'closing')
        self.assertEqual(self.ask('POST', '/api/show', b'{}', 'application/json', Origin='https://evil.example')[0], 403)
        with socket.socket() as s:                                     # 占着端口的是别的程序
            s.bind(('127.0.0.1', 0))
            self.assertIsNone(window.show_running(s.getsockname()[1]))

    def test_要关连接时告诉浏览器(self):
        def ask(path, body, kind):
            c = http.client.HTTPConnection('127.0.0.1', self.s.server_address[1], timeout=10)
            c.request('POST', path, body, {'Content-Type': kind})
            r = c.getresponse()
            r.read()
            c.close()
            return r.status, r.getheader('Connection')
        self.assertEqual(ask('/api/ais/import?name=x.pth', b'bad', 'application/octet-stream'), (400, 'close'))
        self.assertEqual(ask('/api/inspect', b'{"demo": true}', 'application/json'), (200, None))

    @unittest.skipUnless(sys.platform == 'win32' and importlib.util.find_spec('webview'), '只有 Windows 的窗口需要')
    def test_窗口不拦截请求(self):
        """pywebview 换版本后，它挂上的拦截和我们去掉的还得是同一个"""
        from webview.platforms import edgechromium
        window.let_requests_through()
        window.let_requests_through()                                  # 重复调用不会套两层
        self.assertFalse(hasattr(edgechromium.EdgeChrome.on_webview_ready.original, 'original'))
        sender = mock.MagicMock()
        edgechromium.EdgeChrome.on_webview_ready(mock.MagicMock(), sender, mock.Mock(IsSuccess=True))
        core = sender.CoreWebView2
        self.assertEqual(core.AddWebResourceRequestedFilter.call_count, 1)
        self.assertEqual(core.RemoveWebResourceRequestedFilter.call_args_list, core.AddWebResourceRequestedFilter.call_args_list)

    def test_CPU_太旧时说清楚(self):
        """没有不支持 AVX2 的电脑，用 jaxlib 的原话模拟"""
        old = service._run, service._load_error
        self.addCleanup(lambda: (setattr(service, '_run', old[0]), setattr(service, '_load_error', old[1])))
        service._run = None
        why = 'This version of jaxlib was built using AVX2 instructions, which your CPU and/or operating system do not support.'
        with mock.patch.object(service.importlib, 'import_module', side_effect=RuntimeError(why)), self.assertRaises(UserError) as e:
            service.load()
        self.assertIn('AVX2', e.exception.args[0])
        for lang, word in (('zh', 'CPU 太旧'), ('en', 'too old'), ('ja', '古く')):
            st = self.ask('GET', f'/api/status?lang={lang}')[1]
            self.assertIn(word, st['problem'])
            self.assertIsNone(st['setup'])                             # 放了权重也没用，不引导下载

    def test_关于和许可证(self):
        from app import __version__
        self.assertEqual(self.ask('GET', '/api/about')[1]['version'], __version__)
        self.assertIn('GNU AFFERO GENERAL PUBLIC LICENSE', self.ask('GET', '/LICENSE.txt')[1])
        self.assertIn('majiang-core', self.ask('GET', '/THIRD_PARTY_NOTICES.txt')[1])


class 前几局跟着换座位(unittest.TestCase):
    """剥离“自己是亲家”“接近终局”会整体挪座位、挪局数，会看历史的 AI 拿到的前几局也要跟着变"""
    def setUp(self):
        import sys
        sys.path.insert(0, os.path.join(service.ROOT, 'prototype', 'py'))
        import gamectx
        self.g = gamectx
        sk = lambda k, b='E', h=0: {'type': 'start_kyoku', 'bakaze': b, 'kyoku': k, 'honba': h, 'oya': k - 1, 'scores': [1, 2, 3, 4], 'tehais': [['1m'], ['2m'], ['3m'], ['4m']]}
        win = {'type': '和', 'delta': [-1000, 1000, 0, 0], 'fin': [0, 3, 3, 4], 'win': [{'seat': 1, 'tsumo': False, 'pai': '5m'}]}
        self.P = {'rounds': [{'id': 2, 'ev': [{'type': 'start_game'}, sk(1), {'type': 'tsumo', 'actor': 0, 'pai': '9m'}], 'result': win},
                             {'id': 2, 'ev': [{'type': 'start_game'}, sk(2)], 'result': {'type': '荒牌流局', 'delta': [0, 0, 0, 0]}},
                             {'id': 2, 'ev': [{'type': 'start_game'}, sk(3), {'type': 'tsumo', 'actor': 2, 'pai': '1p'}], 'result': None}]}
        self.sk = sk

    def test_不换座位时原样(self):
        j = {'id': 2, 'ev': self.P['rounds'][2]['ev']}
        self.assertEqual(self.g.for_case(self.P, 2, j), self.g.prefix(self.P, 2))

    def test_换座位时前几局一起挪(self):
        j = {'id': 3, 'ev': [{'type': 'start_game'}, self.sk(3)]}            # 自己从 2 家挪到 3 家
        pre = self.g.for_case(self.P, 2, j)
        first = pre[0]
        self.assertEqual(first['tehais'], [['4m'], ['1m'], ['2m'], ['3m']])   # 原来第 s 家的手牌到了第 s+1 家
        self.assertEqual(first['scores'], [4, 1, 2, 3])
        self.assertEqual(pre[1], {'type': 'tsumo', 'actor': 1, 'pai': '9m'})
        hora = next(e for e in pre if e['type'] == 'hora')
        self.assertEqual((hora['actor'], hora['target']), (2, 1))
        self.assertEqual(hora['deltas'], [0, -1000, 1000, 0])
        self.assertEqual(first['kyoku'], 1)                                   # 局名不动
        self.assertEqual(first['oya'], 1)                                     # 亲家跟着人挪，与首摸 actor=1 一致

    def test_挪到更早的局时去掉后面的局(self):
        j = {'id': 2, 'ev': [{'type': 'start_game'}, self.sk(2)]}            # 东 3 局挪成东 2 局
        pre = self.g.for_case(self.P, 2, j)
        self.assertEqual([e['kyoku'] for e in pre if e['type'] == 'start_kyoku'], [1])


class 一局最后一手(unittest.TestCase):
    """牌谱停在这里、后面没有自己的动作：实际做了什么要看这一局的结果，不能一律当作和了"""
    ME, OTHER = 2, 0

    def ended(self, result, last, *legal):
        import numpy as np
        q = np.full(47, -np.inf)
        for n, k in enumerate(legal):          # 写在前面的是 AI 的首选
            q[k] = -n
        return service.load().ended({'id': self.ME, 'result': result, 'ev': [{'type': 'start_game'}, last]}, 1, q)

    def test_各种结果(self):
        cut, draw = {'type': 'dahai', 'actor': self.OTHER, 'pai': '5m'}, {'type': 'tsumo', 'actor': self.ME, 'pai': '5m'}
        won = lambda *seats: {'type': '和', 'win': [{'seat': s} for s in seats]}
        for name, got, want in [
                ('自己荣和', self.ended(won(self.ME), cut, 43, 45), 43),
                ('自己也荣和（一炮双响）', self.ended(won(1, self.ME), cut, 45, 43), 43),
                ('自摸', self.ended(won(self.ME), draw, 43, 5), 43),
                ('能荣和却让别家一个人和了', self.ended(won(1), cut, 43, 45), 45),
                ('海底牌能荣和却没有和', self.ended({'type': '荒牌流局', 'delta': []}, cut, 43, 45), 45),
                ('只能碰，别家荣和：看不出喊没喊', self.ended(won(1), cut, 41, 45), None),
                ('宣告九种九牌', self.ended({'type': '途中流局'}, draw, 44, 5), 44),
                ('AI 不想流局，自己宣告了', self.ended({'type': '途中流局'}, draw, 5, 44), 44),
                ('没有结果的牌谱', self.ended(None, cut, 43, 45), 43),
                ('没有结果的牌谱，AI 不想和', self.ended(None, cut, 45, 43), None)]:
            with self.subTest(name):
                self.assertEqual(got, want)


class RiichiLM的工作进程(unittest.TestCase):
    """用假的工作进程：不能互相等死，也不能抛出看不懂的错"""
    HELLO = "import json, sys\nprint(json.dumps({'device': 'cpu'}), flush=True)\n"

    def run_with(self, code):
        service.load()
        import riichilm
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, 'worker.py')
            with open(f, 'w', encoding='utf-8') as h:
                h.write(code)
            with mock.patch.object(riichilm, 'WORKER', f):
                e = riichilm.RiichiLM(f, sys.executable, tmp)
                try:
                    return e._ask([1]), e._ask([2])
                finally:
                    e.close()

    def test_警告很多时不会卡死(self):
        got = []
        code = self.HELLO + "for x in sys.stdin:\n    print('警告' * 200000, file=sys.stderr)\n    print(json.dumps({'rows': json.loads(x)['items']}), flush=True)\n"
        t = threading.Thread(target=lambda: got.append(self.run_with(code)), daemon=True)
        t.start()
        t.join(30)
        self.assertEqual(got, [([1], [2])])

    def test_退出时说出原因(self):
        import weights
        for code, name, why in [("import sys\nsys.exit('显存不够')", '启动失败', '显存不够'), (self.HELLO + "sys.stdin.readline()\nsys.exit('显存不够')", '中途退出', '显存不够'),
                                (self.HELLO + "sys.stdin.readline()\nprint(json.dumps({'rows': []}), flush=True)", '中途退出', '')]:
            with self.subTest(code), self.assertRaisesRegex(weights.EngineError, name + '.*' + why) as e:
                self.run_with(code)
            self.assertNotRegex(service._engine_error(e.exception).args[0].to('en'), '失败|退出')


def 有副露的牌谱(test=None):
    """示例牌谱里没有“没人立直、副露三组以上”的手，用仓库里 AI 自我对局的第 0 场合成一份。给了 test 就分析好再返回"""
    with tempfile.TemporaryDirectory() as t:
        f = os.path.join(t, 'x.json')
        subprocess.run([os.environ.get('NAZEKIRU_NODE', 'node'), os.path.join(service.PROTO, 'tests', 'make_demo.js'), '0', f], check=True, capture_output=True)
        text = read(f)
    if test is None:
        return text
    a = Analysis(text, 2)
    test.addCleanup(a.close)
    return a


class 拆开副露和巡目(unittest.TestCase):
    """“某家副露”“巡目”两种要素；没有人立直、但有一家副露三组以上时也算攻防难局"""
    AT = (4, 78)                                                      # 对面副露三组，没有人立直

    @classmethod
    def setUpClass(cls):
        cls.text = 有副露的牌谱()
        cls.a = Analysis(cls.text, 2)

    @classmethod
    def tearDownClass(cls):
        cls.a.close()

    def test_没有人立直也算攻防难局(self):
        d = self.a.detail(*self.AT)
        f = d['factors']
        self.assertEqual((d['riichi'], d['threat'], f['attack_defense'], 'given' in f), (False, ['对面'], True, False))
        self.assertTrue(all('danger' in c['calc'] for c in d['candidates'] if c['calc']))
        self.assertEqual(f['turn'], [d['turn'], f['turn'][1]])
        self.assertGreaterEqual(f['turn'][0] - f['turn'][1], 3)
        names = [x['name'] for x in f['items']]
        self.assertTrue({'对面副露', '巡目'} <= set(names), names)
        self.assertAlmostEqual(f['base'] + sum(x['value'] for x in f['items']), f['total'], 5)
        hot = [k for k in self.a.V if (self.a._info(k)[2])]
        self.assertGreater(len(hot), 1)
        safe = [self.a.safe(*k)['safe'] for k in hot]                 # 试算“如果是现物”，指的也是副露的那家
        self.assertTrue(any(safe))
        self.assertTrue(all(set(x['who']) <= set(self.a._info(k)[2]) for k, x in zip(hot, safe) if x))

    def test_关掉以后和以前一样(self):
        b = Analysis(self.text, 2, flow=False, threat=False)
        self.addCleanup(b.close)
        self.assertEqual((b.opts, self.a.opts), ({'flow': False, 'threat': False, 'since6': True, 'since7': True, 'east': False}, {'flow': True, 'threat': True, 'since6': True, 'since7': True, 'east': False}))
        self.assertTrue(all(b._info(k)[1] for k in b.V))              # 只剩有人立直的手
        self.assertEqual(set(b.V), {k for k in self.a.V if self.a._info(k)[1]})
        d = b.detail(*self.AT)
        self.assertEqual((d['threat'], d['factors']), ([], None))
        for k in b.V:
            old, new = b.V[k], self.a.V[k]
            self.assertEqual(old['F'], [x for x in new['F'] if x != '巡目' and not x.endswith('副露')])
            self.assertNotIn('turn', b.detail(*k)['factors'])
            for x, y in zip(b.T[k][0]['combos'], self.a.T[k][0]['combos']):      # 不拆的结果就是拆开的前一段
                self.assertAlmostEqual(x, y, delta=1e-3)
        c = b.compare(*self.AT, *list(b.decisions[self.AT]['q'])[:2], wait=60)
        self.assertFalse([x for x in c['items'] if x['name'] == '巡目' or x['name'].endswith('副露')])
        self.assertNotIn('巡目', d['table']['strippable'])

    def test_以前的记录照旧(self):
        """0.4.0 存的记录没有 opts，要素表里也没有新要素：照原样显示，不重算，也不说找不到 AI"""
        from app import history
        home = tempfile.TemporaryDirectory(prefix='nazekiru-history-')
        self.addCleanup(home.cleanup)
        with _home(home.name):
            b = Analysis(self.text, 2, remember=True, flow=False, threat=False)
            one, at = b.overview(), next(iter(b.factors))
            detail = b.detail(*at)
            b.close()
            x = history.load(b.id)
            self.assertEqual(x.pop('opts'), {'flow': False, 'threat': False, 'since6': True, 'since7': True, 'east': False})
            with mock.patch.object(models, 'engine', lambda e: self.fail('回看时不该载入 AI')):
                c = Analysis(x['record'], x['seat'], saved=x)
            self.addCleanup(c.close)
            self.assertEqual(c.opts, {'flow': False, 'threat': False, 'since6': False, 'since7': False, 'east': False})
            self.assertEqual(json.dumps({**c.overview(), 'opts': one['opts']}, default=float), json.dumps(one, default=float))
            self.assertEqual(json.dumps(c.detail(*at), default=float), json.dumps(detail, default=float))
            c.close()
            d = Analysis(self.text, 2, remember=True)                 # 新存的记得当时开着
            d.close()
            self.assertEqual(history.load(d.id)['opts'], {'flow': True, 'threat': True, 'since6': True, 'since7': True, 'east': False})

    def test_后来修正过拆法的手(self):
        """以前的表里多一项，现在认为不能单独拆：那个 AI 还在就重算；不在了就照原样留着，不能变成“找不到 AI”"""
        from app import history
        home = tempfile.TemporaryDirectory(prefix='nazekiru-history-')
        self.addCleanup(home.cleanup)
        with _home(home.name):
            a = Analysis(self.text, 2, remember=True)
            a.close()
            x = history.load(a.id)
            k = next(f'{r},{e}' for r, e in a.V)
            t = x['tables'][k][0]
            old = {**t, 'shapley': {**t['shapley'], '接近终局#旧': .7}, 'single': {**t['single'], '接近终局#旧': .7}, 'combos': [*t['combos'], *(v - .7 for v in t['combos'])], 'base': t['base'] - .7}
            x['tables'][k][0] = old
            at = tuple(map(int, k.split(',')))
            b = Analysis(x['record'], x['seat'], saved=json.loads(json.dumps(x)))
            self.addCleanup(b.close)
            self.assertTrue(b.wait(120))
            self.assertEqual(set(b.T[at][0]['shapley']), set(t['shapley']))
            x['ais'][0].update(id='不存在了', file='Z:/nothing.pth')
            c = Analysis(x['record'], x['seat'], saved=x)
            self.addCleanup(c.close)
            f = c.detail(*at)['factors']
            self.assertEqual(c.factor_status()['left'], 0)
            self.assertIn('接近终局#旧', [i['name'] for i in f['items']])
            self.assertAlmostEqual(f['base'] + sum(i['value'] for i in f['items']), f['total'], 4)
            self.assertEqual(len(f['combos']), 2 * len(t['combos']))

    def test_改条件重跑里的两种新改动(self):
        c = self.a.detail(*self.AT)['candidates']
        go = lambda *edits: self.a.whatif(*self.AT, [c[0]['act']], [c[1]['act']], [{'name': 'x', 'edits': list(edits)}])['cases'][0]
        n = self.a.detail(*self.AT)['factors']['turn']
        for e in ({'op': 'closed', 'who': '对面'}, {'op': 'earlier', 'turns': n[0] - n[1]}, {'op': 'strip', 'names': ['对面副露', '巡目']}):
            self.assertIn('total', go(e), e)
        both = go({'op': 'closed', 'who': '对面'}, {'op': 'earlier', 'turns': n[0] - n[1]})
        self.assertAlmostEqual(both['total'], go({'op': 'strip', 'names': ['对面副露', '巡目']})['total'], delta=1e-3)       # 两种写法是同一件事
        for e, word in (({'op': 'closed', 'who': '自家'}, '没有副露'), ({'op': 'earlier', 'turns': 40}, '最多只能当作早'), ({'op': 'earlier', 'turns': 0}, 'turns')):
            bad = go(e)
            self.assertIn(word, bad['error'], e)
            self.assertIsNone(re.search('[一-鿿]', bad['error'].to('en')), bad['error'].to('en'))

    def test_界面传来的开关(self):
        s = make_server(0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.addCleanup(lambda: [analyses.popitem()[1].close() for _ in list(analyses)])

        def post(path, body):
            c = http.client.HTTPConnection('127.0.0.1', s.server_address[1], timeout=120)
            c.request('POST', path, json.dumps(body), {'Content-Type': 'application/json'})
            x = json.loads(c.getresponse().read())
            c.close()
            return x
        o = post('/api/analyses', {'demo': True, 'seat': 2, 'flow': False, 'threat': False})
        self.assertEqual(o['opts'], {'flow': False, 'threat': False, 'since6': True, 'since7': True, 'east': False})
        self.assertEqual(post(f'/api/analyses/{o["id"]}/redo', {'flow': True, 'threat': False})['opts'], {'flow': True, 'threat': False, 'since6': True, 'since7': True, 'east': False})
        self.assertEqual(post(f'/api/analyses/{o["id"]}/redo', {})['opts'], {'flow': True, 'threat': True, 'since6': True, 'since7': True, 'east': False})      # 不写就是开着


class _Broken:
    """测试用的 AI：平时和主 AI 一样，ok 关掉后一算就出意外错误（显存不足之类）"""
    kind = 'miai'

    def __init__(self, base):
        self.base, self.ok = base, False

    def logits_at(self, P, points):
        return self.base.logits_at(P, points)

    def logits_final(self, js):
        if not self.ok:
            raise RuntimeError('模拟：显存不足')
        return self.base.logits_final(js)


class 出错也不能停(unittest.TestCase):
    """后台、子进程出了意外，要说清楚原因，别的功能照常"""
    @classmethod
    def setUpClass(cls):
        cls.main = models.chosen()[0]
        cls.bad = _Broken(models.engine(cls.main))
        cls.a = Analysis(read(service.DEMO), 2, [{**cls.main, 'id': 'bad', 'kind': 'miai', 'engine': cls.bad}])

    @classmethod
    def tearDownClass(cls):
        cls.a.close()

    def test_算的时候出错_记下原因接着算_可以重来(self):
        a = self.a
        self.assertTrue(a.wait(60))                                    # 以前线程会死掉，永远等不到
        s = a.factor_status()
        self.assertEqual((s['left'], {x['state'] for x in s['hands'].values()}, s['working']), (0, {'failed'}, None))
        self.assertIn('显存不足', next(x['原因'] for x in a.trace if '原因' in x))
        key = next(iter(a.V))
        self.assertTrue(a.detail(*key)['factors']['failed'])
        self.assertTrue(next(h for h in a.overview()['hands'] if (h['round'], h['event']) == key)['factors']['failed'])
        self.bad.ok = True
        a.retry(*key)
        self.assertTrue(a.wait(60))
        self.assertEqual(sum(x['state'] == 'ready' for x in a.factor_status()['hands'].values()), 1)      # 只重算要的那一手
        self.assertIn('items', a.detail(*key)['factors'])

    def test_没算成的存下来后_下次打开再算(self):
        from app import history
        self.bad.ok = False
        self.addCleanup(setattr, self.bad, 'ok', True)
        a = Analysis(read(service.DEMO), 2, self.a.ais, remember=True)
        self.addCleanup(history.remove, a.id)
        self.assertTrue(a.wait(60))
        a.close()
        self.assertEqual(history.rows()[0]['left'], len(a.V))
        x = history.load(a.id)
        self.assertEqual({t for row in x['tables'].values() for t in row}, {'pending'})
        with mock.patch.object(models, 'scan', lambda *k: []), mock.patch.object(models, 'chosen', lambda *k: []):
            b = Analysis(x['record'], x['seat'], saved=x)             # 一个 AI 都没有，以前的记录照样能看
            self.addCleanup(b.close)
            self.assertEqual(b.overview()['total'], a.overview()['total'])
            key = next(iter(b.V))
            self.assertTrue(b.detail(*key)['factors']['gone'])

    def test_子进程失败时说得清楚(self):
        a, run = self.a, service.load()
        key = next(k for k in a.decisions if k not in a.V and not a._after_reach(*k) and k not in a.extra)
        acts = list(a.decisions[key]['q'])[:2]
        with mock.patch.object(run, 'node', side_effect=run.NodeError('Error: 轮次不对')):
            with self.assertRaises(UserError) as c:
                a.compare(*key, *acts)
            self.assertEqual(c.exception.args[0], '轮次不对')
        with mock.patch.object(run, 'node', side_effect=run.NodeError('', missing=True)), self.assertRaises(UserError) as c:
            a.compare(*key, *acts)
        self.assertIn('Node', c.exception.args[0])
        with self.assertRaises(run.NodeError) as c:                     # 真的让它失败一次
            run.node('prep', 'Z:/没有这个文件', 0, 'x')
        self.assertTrue(str(c.exception))

    def test_过程记录一边写一边存(self):
        stop, trace = threading.Event(), [{'步骤': '一'}]

        def write():
            n = 0
            while not stop.is_set():
                n += 1
                trace[0][f'k{n % 4000}'] = {'x': [n]}
                trace[0].pop(f'k{(n - 2000) % 4000}', None)
        t = threading.Thread(target=write)
        t.start()
        try:
            for _ in range(300):
                json.dumps(service.frozen(trace))                      # 以前会报 dictionary changed size during iteration
        finally:
            stop.set()
            t.join()

    def test_有文件被占着也能关闭(self):
        a = Analysis(read(service.DEMO), 2, self.a.ais)
        with open(os.path.join(a.tmp, 'busy'), 'w'):
            a.close()

    def test_不用的AI从内存里放掉(self):
        closed = []
        fake = lambda name: mock.Mock(close=lambda: closed.append(name))
        old = dict(models._engines)
        self.addCleanup(lambda: (models._engines.clear(), models._engines.update(old)))
        spare, used = fake('没用的'), fake('正在看的')
        models._engines.update({('x', 'x', None, False): spare, ('y', 'y', None, False): used})
        models.trim([used])
        self.assertEqual(closed, ['没用的'])
        self.assertEqual({k: v for k, v in models._engines.items() if k[0] != 'y'}, old)       # 设置里选着的留着
        a = self.a
        self.assertEqual(a.unload(), [x for x in a.engines if x])                              # 正在看的这份
        a.pause()
        with a._mx:
            self.assertTrue(a._mx.wait_for(lambda: not a._running, 60))
        self.assertEqual((a.unload(), a.engines), ([], [None]))
        a.resume()
        self.assertIs(a._engine(0), self.bad)                                                  # 再用到时重新载入


class _Other:
    """测试用的第二个 AI：把默认 Mortal 的 Q 值放大并给每张牌加一点偏好，让两个 AI 有时意见不同"""
    def __init__(self, base, kind='mortal'):
        self.base, self.kind = base, kind

    def _f(self, Q):
        import numpy as np
        Q = Q * 1.6
        Q[:, :34] += np.linspace(0, 2, 34)
        return Q

    def logits_at(self, P, points):
        return self._f(self.base.logits_at(P, points))

    def logits_final(self, js):
        return self._f(self.base.logits_final(js))


class 多个AI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        main = models.chosen()[0]
        cls.single = Analysis(read(service.DEMO), 2)
        cls.other = {**main, 'id': 'other', 'name': 'Other', 'default': False, 'engine': _Other(models.engine(main))}
        cls.a = Analysis(read(service.DEMO), 2, [main, cls.other])
        cls.assertTrue(cls, cls.a.wait(300))

    @classmethod
    def tearDownClass(cls):
        cls.single.close()
        cls.a.close()

    def test_主AI的结果和只用一个AI时相同(self):
        one, two = self.single.overview(), self.a.overview()
        strip = lambda h: {k: v for k, v in h.items() if k not in ('bests', 'split')}
        self.assertEqual([strip(h) for h in two['hands']], one['hands'])
        self.assertEqual([x['name'] for x in two['ais']], ['Mortal 298k', 'Other'])

    def test_每一手都带着两个AI的看法(self):
        o = self.a.overview()
        self.assertTrue(any(h['split'] for h in o['hands']))
        self.assertTrue(any(not h['split'] for h in o['hands']))
        for h in o['hands']:
            d = self.a.detail(h['round'], h['event'])
            self.assertEqual([x['best'] for x in d['ais']], h['bests'])
            self.assertEqual(h['split'], len(set(h['bests'])) > 1)
            for n in range(2):
                self.assertAlmostEqual(sum(c['by'][n] for c in d['candidates']), 1, places=6)
                top = max(d['candidates'], key=lambda c: c['by'][n])
                self.assertEqual((top['act'], top['rank'][n]), (h['bests'][n], 1))
            self.assertEqual([c['p'] for c in d['candidates']], [c['by'][0] for c in d['candidates']])

    def test_要素表并排且各自相加等于合计(self):
        self.assertTrue(self.a.factors)
        for r, e in self.a.factors:
            f = self.a.detail(r, e)['factors']
            self.assertEqual(len(f['by']), 2)
            for x in f['by']:
                if x['state'] != 'ready':
                    self.assertEqual(x['state'], 'none')
                    continue
                self.assertAlmostEqual(x['base'] + sum(x['items'].values()), x['total'], places=6)
                self.assertEqual(set(x['items']), {i['name'] for i in f['items']})
                self.assertEqual(x['prefers'], 'a' if x['best'] in f['a'] else 'b' if x['best'] in f['b'] else 'other')
            self.assertAlmostEqual(f['by'][0]['total'], f['total'], places=9)
            for x in f['given']['by']:
                self.assertAlmostEqual(x['base'] + sum(x['items'].values()), x['total'], places=6)
                self.assertEqual(set(x['items']), {i['name'] for i in f['given']['items']})

    def test_东风战要告诉能懂的AI(self):
        """Miai 的输入里有“东风战”这一项，要传给它；别的 AI 只能当成半庄，界面和 LLM 都要知道"""
        j = json.loads(read(service.DEMO))
        text = json.dumps({**j, 'mode': 1, 'rounds': j['rounds'][:2]})
        knows = {**self.other, 'kind': 'miai', 'engine': _Other(models.engine(models.chosen()[0]), 'miai')}
        for ais, east, blind in (([knows], [True], False), ([models.chosen()[0], knows], [False, True], True)):
            a = Analysis(text, 2, ais)
            self.addCleanup(a.close)
            o = a.overview()
            self.assertTrue(o['east'])
            self.assertEqual([x['east'] for x in o['ais']], east)
            for h in (o['hands'][0], o['hands'][-1]):
                d = a.detail(h['round'], h['event'])
                self.assertEqual((d['east'], d['short']), (blind, not blind))                                 # 看的是主 AI
                self.assertEqual('接近终局' in d['table']['strippable'], not blind and h['name'] != '东1局', h['name'])       # 它知道，东 2 局起就能单独拆
            self.assertEqual(o['opts']['east'], not blind)
            facts = explain.build_facts(d, False)
            self.assertIn('东风战', str(facts['局面']['对局']))
            self.assertEqual('当成半庄' in str(facts['局面']['对局']), blind)

    def test_主AI慢时要素表在后台算(self):
        slow = {**self.other, 'kind': 'miai', 'engine': _Other(models.engine(models.chosen()[0]), 'miai')}
        a = Analysis(read(service.DEMO), 2, [slow])
        try:
            o = a.overview()
            hard = [h for h in o['hands'] if h['factors']]
            self.assertTrue(hard)
            a.pause()                                       # 去看别的分析时暂停：手上这一项算完就停
            with a._mx:
                self.assertTrue(a._mx.wait_for(lambda: not a._running, 60))
            left = a.factor_status()['left']
            self.assertGreater(left, 0)
            time.sleep(0.5)
            self.assertEqual(a.factor_status()['left'], left)
            self.assertTrue(a.wait(300))                    # 回来看时接着算
            self.assertEqual(a.factor_status()['left'], 0)
            done = [h for h in a.overview()['hands'] if h['factors']]
            self.assertTrue(all(h['factors']['total'] is not None and 'pending' not in h['factors'] for h in done))
            self.assertLessEqual({(h['round'], h['event']) for h in done}, {(h['round'], h['event']) for h in hard})
        finally:
            a.close()


class 自选对比(unittest.TestCase):
    """使用者自己选两个选择，看各要素的作用。凡是轮到自己选的手都可以"""
    @classmethod
    def setUpClass(cls):
        main = models.chosen()[0]
        cls.a = Analysis(read(service.DEMO), 2)
        cls.two = Analysis(read(service.DEMO), 2, [main, {**main, 'id': 'other', 'name': 'Other', 'default': False, 'engine': _Other(models.engine(main))}])
        cls.assertTrue(cls, cls.two.wait(300))

    @classmethod
    def tearDownClass(cls):
        cls.a.close()
        cls.two.close()

    def same(self, x, y, tol=1e-3):
        self.assertEqual((x['a'], x['b'], len(x['items'])), (y['a'], y['b'], len(y['items'])))
        for k in ('total', 'base', 'noise'):
            self.assertAlmostEqual(x[k], y[k], delta=tol)
        for p in x['items']:
            q = next(q for q in y['items'] if q['name'] == p['name'])
            self.assertAlmostEqual(p['value'], q['value'], delta=tol)
            self.assertAlmostEqual(p['single'], q['single'], delta=tol)
        for p, q in zip(x['combos'], y['combos']):
            self.assertEqual(p['removed'], q['removed'])
            self.assertAlmostEqual(p['value'], q['value'], delta=tol)

    def test_选默认的两边时和默认要素表一样(self):
        n = 0
        for a in (self.a, self.two):
            for key in a.factors:
                f = a.detail(*key)['factors']
                if len(f['a']) == len(f['b']) == 1:
                    n += 1
                    g = a.compare(*key, f['a'][0], f['b'][0])
                    self.same(g, f)
                    self.assertEqual((g['attack_defense'], g['attack'], g['cold']), (f['attack_defense'], f['attack'], f['cold']))
                    for x, y in zip(g.get('by', []), f.get('by', [])):
                        self.assertEqual((x['state'], x['prefers']), (y['state'], y['prefers']))
                        self.assertAlmostEqual(x['total'], y['total'], delta=1e-3)
        self.assertGreater(n, 4)

    def test_换一对牌和直接重跑一样_反过来正负相反(self):
        key = next(iter(self.a.factors))
        acts = [c['act'] for c in self.a.detail(*key)['candidates']][:4]
        run, q = service.engine(), self.a.V[key]
        for i, x in enumerate(acts):
            for y in acts[i + 1:]:
                f = self.a.compare(*key, x, y)
                m, sd = run.balance(q['all'], [([x], [y])] * len(q['all']))
                t = run.table(m, sd[0], q['F'])
                self.assertAlmostEqual(f['total'], t['total'], delta=1e-3)
                self.assertAlmostEqual(f['noise'], t['noise'], delta=1e-3)
                for p in f['items']:
                    self.assertAlmostEqual(p['value'], t['shapley'][p['name']], delta=1e-3)
                self.assertAlmostEqual(f['base'] + sum(p['value'] for p in f['items']), f['total'], places=6)
                self.assertAlmostEqual(self.a.compare(*key, y, x)['total'], -f['total'], places=6)

    def test_每一种选择都能比而且不会变成攻防难局(self):
        before = [h['factors'] for h in self.a.overview()['hands']]
        kinds = {}
        for h in self.a.overview()['hands']:
            d = self.a.decisions[h['round'], h['event']]
            k = 'reach+' if h['after_reach'] else 'call' if 'pass' in d['q'] else 'special' if set(d['q']) & {'reach', 'kan', 'hora'} else 'tile'
            kinds.setdefault(k, []).append(h)
        self.assertLessEqual({'call', 'special', 'tile'}, set(kinds))
        for k, hands in kinds.items():
            for h in hands[:3]:
                at = h['round'], h['event']
                q = self.a.decisions[at]['q']
                for x, y in [(h['actual'], next(c for c in q if c != h['actual'])), tuple(q)[-2:]]:
                    f = self.a.compare(*at, x, y, wait=60)
                    self.assertAlmostEqual(f['combos'][0]['value'], q[x] - q[y], delta=.7, msg=(k, at, x, y))        # 原局面，六种花色的平均和只算一次的差一点点
                    self.assertAlmostEqual(f['base'] + sum(p['value'] for p in f['items']), f['total'], places=6)
        self.assertEqual([h['factors'] for h in self.a.overview()['hands']], before)
        self.assertEqual(self.a.factor_status()['left'], 0)

    def test_几个AI各有一张表(self):
        key = next(k for k in self.two.decisions if k not in self.two.V)
        x, y = list(self.two.decisions[key]['q'])[:2]
        self.two.compare(*key, x, y)
        self.assertTrue(self.two.wait(60))
        f = self.two.compare(*key, x, y)
        self.assertEqual([b['state'] for b in f['by']], ['ready', 'ready'])
        for b in f['by']:
            self.assertAlmostEqual(b['base'] + sum(b['items'].values()), b['total'], places=6)
            self.assertEqual(b['prefers'], 'a' if b['best'] == x else 'b' if b['best'] == y else 'other')

    def test_冷门的选择会标出来(self):
        seen = 0
        for key, d in self.two.decisions.items():
            if key not in self.two.V:
                continue
            c = self.two.detail(*key)['candidates']
            x, y = c[0]['act'], c[-1]['act']
            f = self.two.compare(*key, x, y)
            want = [n for n in range(2) if c[-1]['by'][n] < service.COLD]
            self.assertEqual([r['ais'] for r in f['cold'] if r['side'] == 'b'], [want] if want else [])
            seen += bool(want)
        self.assertGreater(seen, 0)

    def test_选得不对时拒绝(self):
        key = next(iter(self.a.factors))
        x = next(iter(self.a.decisions[key]['q']))
        for a, b in ((x, x), (x, 'chi_low'), ('没有这个', x)):
            with self.assertRaises(UserError):
                self.a.compare(*key, a, b)
        with self.assertRaises(UserError):
            self.a.compare(0, 9999, x, x)

    def test_慢的AI先说在算再给结果(self):
        main = models.chosen()[0]
        a = Analysis(read(service.DEMO), 2, [{**main, 'kind': 'miai', 'engine': _Other(models.engine(main), 'miai')}])
        self.addCleanup(a.close)
        key = next(k for k in a.decisions if k not in a.V)
        x, y = list(a.decisions[key]['q'])[:2]
        f = a.compare(*key, x, y, wait=0)
        self.assertTrue(f['pending'])
        self.assertEqual((f['a'], f['b']), ([x], [y]))
        self.assertIn(key, [k for k, _ in a._queue[:1]] + [a._busy and a._busy[0]])          # 排到最前面
        a.compare(*key, x, y, wait=0)
        self.assertLessEqual([k for k, _ in a._queue].count(key), 1)                          # 重复问不会重复排
        end = time.monotonic() + 60
        while a.compare(*key, x, y).get('pending'):
            self.assertLess(time.monotonic(), end)


@unittest.skipUnless(os.path.isdir(REAL_MODELS), '没有下载其他 AI')
class 真实的其他AI(unittest.TestCase):
    """使用者下载过的 AI：能认出来，并且每一手的合法动作和 libriichi 一致。
    要额外运行环境（组件）的 AI 用使用者装好的组件；没装的跳过"""
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.dirname(REAL_MODELS)
        with _home(cls.home):
            cls.entries = [e for e in models.scan() if not e['default']]

    def test_认得出来(self):
        for e in self.entries:
            if e['need']:
                continue                                  # 还没装运行环境
            self.assertIsNone(e['problem'], e['file'])
            self.assertTrue(e['known'], e['file'])

    def test_Miai_知道东风战(self):
        """把南 4 局改写成东 4 局：当成半庄，还有整个南场，判断会变很多；告诉它是东风战，就和原来差不多"""
        import numpy as np
        e = next((e for e in self.entries if e['kind'] == 'miai' and not e['problem']), None)
        if not e:
            self.skipTest('没有下载 Miai')
        a = Analysis(read(service.DEMO), 2)
        self.addCleanup(a.close)
        r = len(a.P['rounds']) - 1
        points, P = [k for k in a.decisions if k[0] == r], json.loads(json.dumps(a.P))
        next(x for x in P['rounds'][r]['ev'] if x['type'] == 'start_kyoku')['bakaze'] = 'E'
        with _home(self.home):
            half, east = models.engine(e), models.engine({**e, 'east': True})
            self.addCleanup(models.forget, 'miai')
            self.assertIsNot(half, east)
            Q = [x.logits_at(p, points) for x, p in ((half, a.P), (half, P), (east, P))]
        p = [np.exp(q - q.max(1, keepdims=True)) for q in Q]
        p = [x / x.sum(1, keepdims=True) for x in p]
        self.assertLess(abs(p[2] - p[0]).sum(), abs(p[1] - p[0]).sum() / 2)

    def test_去掉副露和巡目后的局面都能算(self):
        import numpy as np
        from mortal_net import gaps
        a = 有副露的牌谱(self)
        q = a.V[4, 78]
        self.assertTrue({'对面副露', '巡目'} <= set(q['F']))
        i = {f: 1 << n for n, f in enumerate(q['F'])}
        some = [q['all'][k] for k in (0, i['对面副露'], i['巡目'], i['对面副露'] | i['巡目'])]
        for e in self.entries:
            if e['need'] or e['problem'] or e.get('players', 4) != 4:
                continue
            with _home(self.home):
                self.addCleanup(models.forget, e['kind'])
                mean, _ = gaps(service.engine().scores(some, models.engine(e)), [(q['a'], q['b'])] * len(some))
                self.assertTrue(np.isfinite(mean).all(), (e['name'], mean))

    def test_合法动作一致(self):
        import json as j
        run = service.engine()
        import numpy as np
        import mortal_net
        a = Analysis(read(service.DEMO), 2)
        try:
            pts, masks = [], []
            for ri, r in enumerate(a.P['rounds']):
                s = mortal_net.PlayerState(r['id'])
                for i, e in enumerate(r['ev'][1:], 1):
                    if s.update(j.dumps(e)).can_act:
                        m = s.encode_obs(4, False)[1].astype(bool)
                        if m.sum() > 1:
                            pts.append((ri, i))
                            masks.append(m)
            masks = np.array(masks)
            for e in self.entries:
                if e['need'] or e['problem']:
                    continue
                with _home(self.home):
                    Q = models.engine(e).logits_at(a.P, pts)
                answered = np.isfinite(Q).any(1)
                # Akochan 偶尔在第一巡给不出比较（只回一个选项），记为“没有给出选择”；其余 AI 每一手都要有
                self.assertGreaterEqual(answered.mean(), 0.95 if e['kind'] == 'akochan' else 1.0, e['name'])
                self.assertTrue((np.isfinite(Q)[answered] == masks[answered]).all(), e['name'])
        finally:
            a.close()
            with _home(self.home):
                for kind in ('riichilm', 'akochan', 'miai'):
                    models.forget(kind)
        self.assertTrue(run)


class 组件(unittest.TestCase):
    """按需安装的组件：状态能读，参数不对时拒绝，不会真的去下载"""
    def test_状态(self):
        from app import components
        s = components.status()
        self.assertEqual(set(s), {'gpu', 'variants', 'riichilm', 'akochan', 'job'})
        self.assertEqual(set(s['variants']), {'cpu', 'cu130', 'cu126'})
        self.assertFalse(s['riichilm']['installed'])                 # 测试用的空目录里没有装

    def test_参数不对时拒绝(self):
        from app import components
        with self.assertRaises(ValueError):
            components.install('nothing', 'cpu')
        with self.assertRaises(ValueError):
            components.install('riichilm', 'cu999')
        with self.assertRaises(ValueError):
            components.remove('nothing')

    def test_没装时要提示安装(self):
        """RiichiLM 的权重在、运行环境没装：列出来，但标明要先安装"""
        import shutil
        src = os.path.join(REAL_MODELS, 'riichilm')
        if not os.path.isdir(src):
            self.skipTest('没有下载 RiichiLM')
        d = models.folder() / 'riichilm-test'
        d.mkdir(exist_ok=True)
        for f in os.listdir(src):
            if f.endswith('.json'):
                shutil.copy(os.path.join(src, f), d / f)
                pt = os.path.join(src, f[:-5] + '.pt')
                if os.path.exists(pt):
                    os.link(pt, d / (f[:-5] + '.pt')) if os.name == 'nt' else os.symlink(pt, d / (f[:-5] + '.pt'))
        try:
            e = [x for x in models.scan(force=True) if x['kind'] == 'riichilm']
            self.assertTrue(e)
            self.assertEqual(e[0]['need'], 'riichilm')
            self.assertTrue(e[0]['problem'])
        finally:
            shutil.rmtree(d, ignore_errors=True)
            models.scan(force=True)


class 图标(unittest.TestCase):
    def test_文件和生成脚本一致(self):
        """改了 packaging/make_icon.py 要重新运行；ico 里要有标题栏和任务栏正好用到的尺寸"""
        import importlib.util
        spec = importlib.util.spec_from_file_location('make_icon', os.path.join(service.ROOT, 'packaging', 'make_icon.py'))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        web = os.path.join(service.ROOT, 'app', 'web')
        self.assertEqual(read(os.path.join(web, 'icon.svg')), m.svg())
        with open(os.path.join(web, 'icon.ico'), 'rb') as f:
            b = f.read()
        found = {}
        for i in range(int.from_bytes(b[4:6], 'little')):
            e = b[6 + 16 * i:22 + 16 * i]
            at, size = int.from_bytes(e[12:16], 'little'), int.from_bytes(e[8:12], 'little')
            found[e[0] or 256] = b[at:at + size]
        self.assertEqual(tuple(found), m.SIZES)
        for n in (16, 24, 32):
            self.assertEqual(found[n], m.png(m.raster(n)), n)


class 牌谱记录(unittest.TestCase):
    """分析过的牌谱存在本机，能回看（不重新评估）、能删除"""
    def setUp(self):
        from app import history
        self.h = history
        home = tempfile.TemporaryDirectory(prefix='nazekiru-history-')
        self.addCleanup(home.cleanup)
        h = _home(home.name)
        h.__enter__()
        self.addCleanup(h.__exit__)

    def test_存下来再打开结果一样(self):
        a = Analysis(read(service.DEMO), 2, remember=True)
        at = next(iter(a.factors))
        a.answers[at] = [{'question': '为什么', 'text': '因为', 'a': service.join([service.T('对面立直')]), 'tests': []}]
        one, detail, trace = a.overview(), a.detail(*at), list(a.trace)
        a.close()
        rows = self.h.rows()
        self.assertEqual((len(rows), rows[0]['id'], rows[0]['total'], rows[0]['left'], rows[0]['asked']), (1, a.id, one['total'], 0, 1))
        self.assertEqual((rows[0]['score'], rows[0]['ais']), (one['rounds'][-1]['end'], ['Mortal 298k']))
        self.assertIn(rows[0]['place'], (1, 2, 3, 4))
        x = self.h.load(a.id)
        load, models.engine = models.engine, lambda e: self.fail('回看时不该载入 AI')
        try:
            b = Analysis(x['record'], x['seat'], saved=x)
        finally:
            models.engine = load
        self.addCleanup(b.close)
        self.assertEqual(json.dumps(b.overview(), default=float), json.dumps(one, default=float))
        self.assertEqual(json.dumps(b.detail(*at), default=float), json.dumps(detail, default=float))
        self.assertEqual(b.answers[at][0]['a'].to('en'), service.T('对面立直').to('en'))      # 存过以后仍能换语言
        self.assertEqual([t['步骤'].to('ja') for t in b.trace], [t['步骤'].to('ja') for t in trace])
        c = detail['candidates']
        r = b.whatif(*at, [c[0]['act']], [c[1]['act']], [{'name': 'x', 'edits': [{'op': 'flat_scores'}]}])     # 用到时才载入 AI
        self.assertIn('total', r['cases'][0])

    def test_自选对比的结果也会存(self):
        a = Analysis(read(service.DEMO), 2, remember=True)
        hard, key = next(iter(a.factors)), next(k for k in a.decisions if k not in a.V)
        pairs = [(k, *list(a.decisions[k]['q'])[:2]) for k in (hard, key)]
        want = [a.compare(*k, x, y, wait=60) for k, x, y in pairs]
        safe = {k: v for k in a.V if (v := a.S.get((*k, tuple(a.V[k]['a']), tuple(a.V[k]['b']))))}
        a.close()
        x = self.h.load(a.id)
        load, models.engine = models.engine, lambda e: self.fail('回看时不该载入 AI')
        try:
            b = Analysis(x['record'], x['seat'], saved=x)
            self.addCleanup(b.close)
            self.assertEqual([json.dumps(b.compare(*k, x_, y)) for k, x_, y in pairs], [json.dumps(w) for w in want])
        finally:
            models.engine = load
        self.assertTrue(x['safe'])
        x.pop('scores')                                               # 以前存的记录没有这两项：要看时重算那一手
        x.pop('safe')
        c = Analysis(x['record'], x['seat'], saved=x)
        self.addCleanup(c.close)
        self.assertEqual(c.factor_status()['left'], 0)
        one = json.dumps(c.overview(), default=float)
        for (k, x_, y), w in zip(pairs, want):
            self.assertAlmostEqual(c.compare(*k, x_, y, wait=60)['total'], w['total'], delta=1e-3)
        self.assertEqual(json.dumps(c.overview(), default=float), one)
        k = next(iter(safe))
        self.assertEqual(c.detail(*k)['factors']['safe'], 'pending')
        self.assertAlmostEqual(c.safe(*k)['safe']['total'], safe[k]['total'], delta=1e-3)
        x['ais'][0].update(id='不存在了', file='Z:/nothing.pth')
        d = Analysis(x['record'], x['seat'], saved=x)
        self.addCleanup(d.close)
        self.assertTrue(d.compare(*key, *pairs[1][1:], wait=60)['gone'])       # AI 不在了：说清楚，不报错
        self.assertIsNone(d.safe(*k)['safe'])

    def test_没算完的要素表回看时接着算(self):
        main = models.chosen()[0]
        slow = {**main, 'kind': 'miai', 'engine': _Other(models.engine(main), 'miai')}
        a = Analysis(read(service.DEMO), 2, [slow], remember=True)
        a.pause()
        with a._mx:
            self.assertTrue(a._mx.wait_for(lambda: not a._running, 60))
        left = a.factor_status()['left']
        self.assertGreater(left, 0)
        a.close()
        x = self.h.load(a.id)
        b = Analysis(x['record'], x['seat'], saved=x)
        self.addCleanup(b.close)
        self.assertTrue(b.wait(300))
        self.assertTrue(b.factors)
        b.close()
        self.assertEqual(self.h.rows()[0]['left'], 0)                 # 算完又存了一次
        x['ais'][0].update(id='不存在了', file='Z:/nothing.pth')         # 当时的 AI 已经删掉
        c = Analysis(x['record'], x['seat'], saved=x)
        self.addCleanup(c.close)
        self.assertEqual(c.factor_status()['left'], 0)
        gone = [k for k, v in c.T.items() if v[0] == 'gone']
        self.assertEqual(len(gone), left)
        self.assertTrue(c.detail(*gone[0])['factors']['gone'])
        with self.assertRaises(UserError):
            c.whatif(*gone[0], ['1m'], ['2m'], [{'name': 'x', 'edits': []}])

    def test_坏掉的记录不影响其余的(self):
        d = self.h.root() / 'aaaaaaaaaaaa'
        d.mkdir(parents=True)
        (d / 'meta.json').write_text('{', encoding='utf-8')
        (d / 'data.json.gz').write_bytes(b'x')
        self.assertEqual(self.h.rows(), [])
        self.assertIsNone(self.h.load('aaaaaaaaaaaa'))
        self.assertIsNone(self.h.load('../../x'))
        self.h.remove('../..')                                       # 编号不对的一律不动
        self.assertTrue(d.exists())

    def test_接口(self):
        s = make_server(0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)

        def ask(method, path, body=None):
            c = http.client.HTTPConnection('127.0.0.1', s.server_address[1], timeout=120)
            c.request(method, path, None if body is None else json.dumps(body), {'Content-Type': 'application/json'})
            r = c.getresponse()
            x = json.loads(r.read())
            c.close()
            return r.status, x
        self.assertEqual(ask('GET', '/api/history')[1]['items'], [])
        ask('POST', '/api/analyses', {'demo': True, 'seat': 2, 'remember': True})
        self.assertEqual(ask('GET', '/api/history')[1]['items'], [])            # 示例不记
        mine = {**json.loads(read(service.DEMO)), 'names': ['甲', '乙', '丙', '丁']}
        _, off = ask('POST', '/api/analyses', {'text': json.dumps(mine), 'seat': 1})
        self.assertEqual(ask('GET', '/api/history')[1]['items'], [])            # 设置里关掉了就不记
        _, o = ask('POST', '/api/analyses', {'text': json.dumps(mine), 'seat': 1, 'remember': True})
        x = ask('GET', '/api/history')[1]
        self.assertEqual([(i['id'], i['names'][i['seat']]) for i in x['items']], [(o['id'], '乙')])
        h = next(h for h in o['hands'] if not h['factors'] and not h['same'])
        path = f'/api/analyses/{o["id"]}/hands/{h["round"]}/{h["event"]}/compare/'
        for _ in range(60):
            code, f = ask('GET', path + f'{h["actual"]}/{h["best"]}')
            if not f.get('pending'):
                break
        self.assertEqual((code, f['a'], f['b']), (200, [h['actual']], [h['best']]))
        self.assertLess(f['total'], 0)                                          # 负数支持 AI 首选
        self.assertEqual(ask('GET', path + f'{h["best"]}/{h["best"]}')[0], 400)
        analyses.pop(o['id']).close()                                           # 相当于程序重启
        self.assertEqual(ask('GET', f'/api/analyses/{o["id"]}')[1], o)
        self.assertEqual(ask('POST', f'/api/history/{o["id"]}/delete', {})[1]['items'], [])
        self.assertEqual(ask('GET', f'/api/analyses/{o["id"]}')[0], 400)
        self.assertFalse((self.h.root() / o['id']).exists())
        ask('POST', '/api/analyses', {'text': json.dumps(mine), 'seat': 1, 'remember': True})
        self.assertEqual(ask('POST', '/api/history/clear', {})[1]['items'], [])
        while analyses:
            analyses.popitem()[1].close()


class 安全与回归(unittest.TestCase):
    def test_loadpth_越界校验(self):
        import numpy as np
        run = service.engine()
        import loadpth
        buf = np.zeros(4, np.float32)
        self.assertEqual(loadpth.rebuild(buf, 0, (2, 2), (2, 1)).shape, (2, 2))
        for args in ((0, (10,), (1,)), (-1, (2,), (1,)), (3, (2,), (1,)), (0, (2,), (-1,))):
            with self.assertRaises(ValueError, msg=args):
                loadpth.rebuild(buf, *args)

    def test_gamectx_旋转同时旋转亲家(self):
        service.load()
        import gamectx
        pre = [{'type': 'start_kyoku', 'oya': 0, 'tehais': [[], [], [], []], 'scores': [25000] * 4}, {'type': 'tsumo', 'actor': 0, 'pai': '1m'}]
        rot = gamectx.rotate(pre, 1)
        self.assertEqual((rot[0]['oya'], rot[1]['actor']), (1, 1))

    def test_三家和了途中流局不记成见逃(self):
        import numpy as np
        run = service.engine()
        q = np.full(46, -np.inf)
        q[43] = 2.0
        q[45] = -1.0
        rd = {'id': 1, 'ev': [{'type': 'start_kyoku'}, {'type': 'dahai', 'actor': 0, 'pai': '1m'}], 'result': {'type': '途中流局', 'why': 5, 'seat': 0}}
        self.assertEqual(run.ended(rd, 1, q), 43)
        rd2 = {**rd, 'result': {'type': '途中流局', 'why': 2, 'seat': 0}}
        self.assertEqual(run.ended(rd2, 1, q), 45)

    def test_能吃的牌被别家碰走(self):
        """碰优先，看不出喊没喊吃，不当作“没有鸣牌”；没有人碰、自己也没吃，才是没有鸣牌"""
        run = service.engine()
        hide = ['?'] * 13
        ev = [{'type': 'start_game', 'names': [*'abcd']},
              {'type': 'start_kyoku', 'bakaze': 'E', 'dora_marker': '1p', 'kyoku': 1, 'honba': 0, 'kyotaku': 0, 'oya': 0, 'scores': [25000] * 4,
               'tehais': [hide, ['4m', '5m', '1p', '4p', '7p', '1s', '4s', '7s', 'E', 'S', 'W', 'N', 'P'], hide, hide]},
              {'type': 'tsumo', 'actor': 0, 'pai': '?'}, {'type': 'dahai', 'actor': 0, 'pai': '3m', 'tsumogiri': False}]
        after = lambda *es: run.candidates({'rounds': [{'id': 1, 'ev': [*ev, *es]}]})
        pon = [{'type': 'pon', 'actor': 2, 'target': 0, 'pai': '3m', 'consumed': ['3m', '3m']}, {'type': 'dahai', 'actor': 2, 'pai': '9m', 'tsumogiri': False}]
        draw = [{'type': 'tsumo', 'actor': 1, 'pai': 'P'}]
        self.assertEqual([d['event'] for d in after(*pon)], [])
        got = after(*draw)
        self.assertEqual((got[0]['event'], got[0]['actual']), (3, run.ACT.index('pass') if 'pass' in run.ACT else 45))
        can = lambda **k: mock.Mock(**{x: False for x in ('can_chi', 'can_pon', 'can_daiminkan', 'can_ron_agari')} | k)
        self.assertEqual([run.beaten([*ev, *pon], 3, 1, c) for c in (can(can_chi=True), can(can_chi=True, can_ron_agari=True), can(can_pon=True))], [True, False, False])

    def test_有一项剥离不了时只少那一项(self):
        run = service.load()
        nan = float('nan')
        F = ['甲', '乙', '丙']
        whole = run.table([8., 7, 6, 5, 4, 3, 2, 1], .1, F)
        self.assertNotIn('skipped', whole)
        t = run.table([8., 7, nan, nan, 4, 3, nan, nan], .1, F)         # 去掉乙就做不了
        self.assertEqual((t['skipped'], list(t['shapley']), t['combos'], t['total'], t['base']), (['乙'], ['甲', '丙'], [8., 7., 4., 3.], 8., 3.))
        self.assertAlmostEqual(sum(t['shapley'].values()) + t['base'], t['total'])
        t = run.table([8., 7, 6, nan, 4, 3, 2, nan], .1, F)              # 甲乙一起去掉才做不了：只少一项
        self.assertEqual((len(t['skipped']), len(t['shapley'])), (1, 2))
        self.assertIsNone(run.table([nan, 1.], .1, ['甲']))
        self.assertIsNone(run.table([1., nan], .1, ['甲']))
        m = {'acts': ['x', 'y'], 'mean': [[1., 0.], [None, 0.], [3., 0.], [None, 0.]], 'first': [[1., 0.]]}
        self.assertEqual(run.pair_table(m, 'x', 'y', ['甲', '乙'])['skipped'], ['甲'])

    def test_去掉宝牌时每种等价写法各用一套指示牌(self):
        import numpy as np
        service.engine()
        import mortal_net
        seen = []

        class _Stub:
            players = 4
            def logits_final(self, js):
                seen.append([[e['dora_marker'] for e in j['ev'] if 'dora_marker' in e] for j in js])
                return np.zeros((len(js), 46))

        ev = [{'type': 'start_kyoku', 'dora_marker': 'E', 'tehais': [['5mr']]}, {'type': 'dora', 'dora_marker': 'S'}]
        mortal_net.scores([{'id': 0, 'ev': ev, 'marks': [['P', 'F'], ['W', 'N'], ['C', 'P']]}, {'id': 0, 'ev': ev}], _Stub())
        self.assertEqual(len(seen), 1)                                                                      # 各种写法一起算，不分几次
        self.assertEqual(seen[0][::2], [['P', 'F'], ['W', 'N'], ['C', 'P']] * 2)
        self.assertEqual(seen[0][1::2], [['E', 'S']] * 6)
        self.assertEqual(ev[0]['dora_marker'], 'E')

    def test_点数拉平后各种名次轮着用(self):
        import numpy as np
        service.engine()
        import mortal_net
        for n in (3, 4, 6):
            for k in (2, 3, 4):
                use = mortal_net.turns(k, n)
                self.assertEqual((len(use), {s for u in use for s in u}), (n, {*range(k)}))
                self.assertAlmostEqual(sum(sum(u) / len(u) for u in use) / n, (k - 1) / 2, msg=(k, n))      # 平均名次在正中，不偏向哪一边
        self.assertEqual((mortal_net.turns(0, 6), mortal_net.turns(3, 1)), ([[None]] * 6, [[None]]))
        seen = []

        class _Stub:
            players = 4
            swaps = [{}] * 3
            def logits_final(self, js):
                seen.append([j['ev'][0]['scores'] for j in js])
                return np.array([[j['ev'][0]['scores'][0]] * 46 for j in js], float)

        ev = [{'type': 'start_kyoku', 'scores': [5]}]
        Q = mortal_net.scores([{'id': 0, 'ev': ev}, {'id': 0, 'ev': ev, 'scores': [[1], [2]]}, {'id': 0, 'ev': ev, 'scores': [[1], [2], [6]]}], _Stub())
        self.assertEqual(seen, [[[5], [1], [2], [1], [5], [1], [2], [2], [5], [1], [2], [6]]])               # 3 种写法配 2 种名次：每种写法两套都算
        self.assertEqual(Q[:, :, 0].tolist(), [[5, 1.5, 1], [5, 1.5, 2], [5, 1.5, 6]])
        self.assertEqual(ev, [{'type': 'start_kyoku', 'scores': [5]}])

    def test_起始点数不标准的友人场(self):
        for path, n, extra in ((service.DEMO, 4, 5000), (service.DEMO_3P, 3, 10000)):
            j = json.loads(read(path))
            for i, r in enumerate(j['rounds']):
                head, rest = r.split(' ', 1)
                p = head.split('|')
                p[4] = ','.join(str(int(x) + extra) for x in p[4].split(','))
                j['rounds'][i] = '|'.join(p) + ' ' + rest
            with self.subTest(n), self.assertRaises(UserError) as c:
                Analysis(json.dumps(j), 0)
            why = c.exception.args[0]
            self.assertRegex(why, f'^起始点数不是 {25000 if n == 4 else 35000} 的对局暂不支持')
            self.assertIn(str(120000 if n == 4 else 135000), why)
            self.assertNotRegex(why.to('en') + why.to('en'), '[一-鿿]')

    def test_red_fallback关闭时不顶替赤5(self):
        import numpy as np
        run = service.engine()
        import mortal_net

        class _Stub:
            players = 4
            suit_symmetric = True
            def logits_final(self, js):
                row = np.full(46, -np.inf)
                row[4] = 1.5  # 普通 5m 合法，赤 5m (34) 仍为 -inf
                return np.array([row for _ in js])

        q_on = mortal_net.scores([{'id': 0, 'ev': []}], _Stub(), red_fallback=True)
        q_off = mortal_net.scores([{'id': 0, 'ev': []}], _Stub(), red_fallback=False)
        self.assertTrue(np.isfinite(q_on[0, 0, 34]))
        self.assertFalse(np.isfinite(q_off[0, 0, 34]))

    def test_历史回看保留Miai东风战标记(self):
        saved_meta = {
            'id': 'abcdef123456', 'time': 1.0, 'seat': 0, 'record': read(service.DEMO),
            'names': ['Miai 2612（顺位设定 B）'],
            'ais': [{'id': '00c647edef44', 'sha256': '00c647edef44', 'kind': 'miai', 'file': 'x', 'name': 'Miai 2612', 'bot': 'B', 'east': True, 'players': 4}],
            'decisions': [], 'tables': {}, 'scores': {}, 'safe': [], 'answers': {}, 'trace': [],
        }
        a = Analysis(saved_meta['record'], 0, saved=saved_meta)
        try:
            self.assertTrue(a.ais[0].get('east'))
        finally:
            a.close()

    def test_内存里先收走最久没看的(self):
        from app import server
        closed = []

        def fake(i):
            return mock.Mock(id=i, close=lambda: closed.append(i))
        with mock.patch.dict(server.analyses, clear=True), mock.patch.object(server, 'KEEP', 3):
            for i in 'abc':
                server._keep(fake(i))
            server._analysis('a')                          # 回头看过第一份，它就不是最久没看的了
            server._keep(fake('d'))
            self.assertEqual((closed, list(server.analyses)), (['b'], ['c', 'a', 'd']))

    def test_打开记录时不和别的请求互相等(self):
        """打开记录要等推理的锁；放掉不用的 AI 时正拿着这把锁。以前两边各拿一把等另一把，整个软件就卡死了"""
        from app import server

        class Slow:                                       # 和真的一样，打开时要用推理的锁
            id = 'rec'
            def __init__(self, *a, **k):
                with service._lock:
                    pass
            pause = resume = close = lambda self: None
            unload = lambda self: []
        seen = Slow.__new__(Slow)
        seen.id = 'seen'
        with mock.patch.dict(server.analyses, {'seen': seen}, clear=True), mock.patch.object(server, 'Analysis', Slow), \
                mock.patch.object(server.history, 'load', lambda i: {'record': '', 'seat': 0}), mock.patch.object(server.models, 'trim', lambda x: None):
            with service._lock:                            # 正在推理
                opening = threading.Thread(target=server._analysis, args=('rec',), daemon=True)
                opening.start()
                time.sleep(.2)
                others = [threading.Thread(target=f, daemon=True) for f in (lambda: server._analysis('seen'), server._open_now)]
                for t in others:                           # 这时去看已经打开的那份，不用等
                    t.start()
                for t in others:
                    t.join(3)
                self.assertFalse(any(t.is_alive() for t in others))
            opening.join(3)
            self.assertFalse(opening.is_alive())
            server.analyses.pop('rec')

            def spare():                                   # 拿着推理的锁放掉 AI，这时另一个请求正在打开记录
                with service._lock:
                    again.start()
                    time.sleep(.2)
                    server._spare()
            again, tidy = threading.Thread(target=server._analysis, args=('rec',), daemon=True), threading.Thread(target=spare, daemon=True)
            tidy.start()
            tidy.join(3)
            again.join(3)
            self.assertFalse(tidy.is_alive() or again.is_alive())

    def test_跨站SecFetchSite和非法ContentLength被拒(self):
        s = make_server(0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        port = s.server_address[1]
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
        self.addCleanup(c.close)
        c.request('GET', '/api/status', headers={'Sec-Fetch-Site': 'cross-site'})
        self.assertEqual(c.getresponse().status, 403)
        c.close()
        for bad_len in ('-1', 'abc'):
            raw = f'POST /api/inspect HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\nContent-Length: {bad_len}\r\nConnection: close\r\n\r\n'.encode()
            with socket.create_connection(('127.0.0.1', port), timeout=10) as sk:
                sk.sendall(raw)
                head = sk.recv(256).decode('latin1')
            self.assertIn(' 400 ', head, bad_len)


if __name__ == '__main__':
    unittest.main()
