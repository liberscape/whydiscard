"""三人麻将的测试：回放、要素表、改条件、导入引导、牌谱记录、LLM 流程。python -m unittest app.tests.test_sanma
要有 Hakugin 的权重（prototype/config 里的 weights_3p）；没有就跳过。"""
import http.client
import json
import math
import os
import re
import tempfile
import threading
import time
import unittest

from app import explain, i18n, models, service
from app.i18n import from_engine
from app.server import analyses, make_server
from app.service import Analysis, UserError
from app.tests.fake_llm import script
from app.tests.test_app import _home, read
from app.tests.test_explain import Base, plan, say, strip

HAN = re.compile('[一-鿿]')
FOUR = {'zh': ('对面', '四家'), 'en': ('Toimen', 'toimen'), 'ja': ('対面', '4 人')}       # 三人麻将里不该出现的说法
SEAT = 1
AT = (0, 46)                                                                  # 上家（亲家）立直、拔过北；自己可以立直


def setUpModule():
    if not models.chosen(players=3):
        raise unittest.SkipTest('没有三人麻将的 AI')


class 三人示例牌谱(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Analysis(read(service.DEMO_3P), SEAT)

    @classmethod
    def tearDownClass(cls):
        cls.a.close()

    def test_每一手都能打开且数据自洽(self):
        o, kita = self.a.overview(), 0
        self.assertEqual((o['players'], o['total'], o['same'], [x['name'] for x in o['ais']]), (3, 107, 78, ['Hakugin V8']))      # 含宣告九种九牌的那一手
        for h in o['hands']:
            d = self.a.detail(h['round'], h['event'])
            t, me = d['table'], d['table']['seats'][0]
            self.assertAlmostEqual(sum(c['p'] for c in d['candidates']), 1, 6)
            self.assertEqual(d['candidates'][0]['act'], h['best'])
            acts, own = [c['act'] for c in d['candidates']], t['hand'] + [t['drawn']]
            self.assertIn(h['actual'], acts)
            self.assertEqual([s['rel'] for s in t['seats']], ['自家', '下家', '上家'])
            self.assertEqual(sum(s['score'] for s in t['seats']) + 1000 * t['kyotaku'], 105000)
            self.assertIn(len(t['hand']) + (t['drawn'] is not None) + 3 * len(me['melds']), (13, 14))
            self.assertFalse([x for x in own if x and re.match('[2-8]m|5mr', x)])                    # 没有 2～8 万
            self.assertFalse([x for x in acts if x.startswith('chi')])
            if 'kita' in acts:
                kita += 1
                self.assertIn('N', own)
            for x in acts:
                if x in service.engine().ACT[:37]:
                    self.assertIn(x, own, (h['name'], h['event']))
        self.assertGreater(kita, 10)

    def test_逐步回放和每一手对得上(self):
        o = self.a.overview()
        for i, r in enumerate(o['rounds']):
            rp, kita = self.a.replay(i), [0, 0, 0]
            self.assertEqual(len(rp['steps']) + 1, r['steps'])
            for st in rp['steps']:
                self.assertEqual(sum(x['score'] for x in st['seats']) + 1000 * st['kyotaku'], 105000)
                if st['what']['type'] == 'kita':
                    kita[st['what']['who']] += 1
                self.assertEqual([x['kita'] for x in st['seats']], kita)
            if i + 1 < len(o['rounds']):
                self.assertEqual(rp['end']['scores'], self.a.replay(i + 1)['start'], r['name'])
        for h in o['hands']:
            st = self.a.replay(h['round'])['steps'][h['step']]
            me, t = st['seats'][0], self.a.detail(h['round'], h['event'])['table']
            self.assertEqual(sorted(me['hand'] + [me['drawn']] * bool(me['drawn'])), sorted(t['hand'] + [t['drawn']] * bool(t['drawn'])), (h['name'], h['event']))
            self.assertEqual((h['score'], me['kita']), (me['score'], t['seats'][0]['kita']))

    def test_要素表(self):
        names = set()
        self.assertGreater(len(self.a.factors), 5)
        for key in self.a.factors:
            f = self.a.detail(*key)['factors']
            names |= {x['name'] for x in f['items']}
            self.assertAlmostEqual(f['base'] + sum(x['value'] for x in f['items']), f['total'], 5)
            self.assertEqual(len(f['combos']), 2 ** len(f['items']))
            self.assertTrue(all(math.isfinite(c['value']) for c in f['combos']))
            g = f['given']                                                                           # 立直当作前提
            self.assertTrue(g['riichi'])
            self.assertAlmostEqual(g['base'] + sum(x['value'] for x in g['items']), f['total'], 5)
        self.assertTrue({'自己拔的北', '立直家拔的北', '下家立直', '上家立直'} <= names)
        self.assertNotIn('对面立直', names)
        self.assertIn('巡目', names)

    def test_自选对比可以选拔北(self):
        n = 0
        for (r, e), d in self.a.decisions.items():
            if 'kita' in d['q'] and not self.a._after_reach(r, e) and n < 3:
                n += 1
                other = next(x for x in d['q'] if x != 'kita')
                f, back = self.a.compare(r, e, 'kita', other, wait=60), self.a.compare(r, e, other, 'kita', wait=60)
                self.assertAlmostEqual(f['base'] + sum(x['value'] for x in f['items']), f['total'], 5)
                self.assertAlmostEqual(f['total'], -back['total'], 3)
        self.assertEqual(n, 3)

    def try_(self, *edits, at=AT):
        c = self.a.detail(*at)['candidates']
        return self.a.whatif(*at, [c[0]['act']], [c[1]['act']], [{'name': 'x', 'edits': list(edits)}])['cases'][0]

    def test_改条件重跑(self):
        t = self.a.detail(*AT)['table']
        north = next(s for s in t['seats'][1:] if s['kita'])
        one = self.try_({'op': 'kita', 'who': north['rel'], 'count': 0})
        self.assertGreater(abs(one['change']), 0)
        self.assertAlmostEqual(one['total'], self.try_({'op': 'kita', 'who': north['rel'], 'count': north['kita']})['total'] + one['change'], 3)      # 改成原来的次数等于没改
        for e in ({'op': 'flat_scores'}, {'op': 'round_start'}, {'op': 'unriichi', 'who': '上家'}, {'op': 'dora', 'indicator': '1m'}, {'op': 'strip', 'names': ['立直家拔的北']}, {'op': 'earlier', 'turns': 1},
                  {'op': 'scores', 'values': [t['startScores'][0] + 5000, t['startScores'][1] - 5000, t['startScores'][2]]}):
            self.assertIn('total', self.try_(e), e)

    def test_立直时切哪张也能改条件重跑(self):
        keys = [k for k in self.a.decisions if self.a._after_reach(*k)][:2]
        self.assertTrue(keys)
        for key in (*keys, AT):
            a, b = [c['act'] for c in self.a.detail(*key)['candidates']][:2]
            f = self.a.compare(*key, a, b, wait=60)
            r = self.a.whatif(*key, [a], [b], [{'name': x['name'], 'edits': [{'op': 'strip', 'names': [x['name']]}]} for x in f['items']] or [{'name': 'x', 'edits': [{'op': 'flat_scores'}]}])
            self.assertAlmostEqual(r['base'], f['total'], 3)
            for c, x in zip(r['cases'], f['items']):
                self.assertAlmostEqual(c['total'], f['total'] - x['single'], 3, (key, x['name']))

    def test_不合法的改动说清楚原因(self):
        for e, word in (({'op': 'kita', 'who': '自家', 'count': 4}, '只能改少'), ({'op': 'kita', 'who': '上家', 'count': 5}, 'count'), ({'op': 'kita', 'who': '对面', 'count': 0}, 'who'),
                        ({'op': 'dora', 'indicator': '5m'}, '没有 5万'), ({'op': 'dora', 'indicator': 'x'}, '有效的牌'), ({'op': 'unriichi', 'who': '下家'}, '没有立直'), ({'op': 'closed', 'who': '自家'}, '没有副露'),
                        ({'op': 'earlier', 'turns': 50}, '巡'),
                        ({'op': 'scores', 'values': [25000] * 4}, '三个整数'), ({'op': 'scores', 'values': [30000] * 3}, '合计应为'), ({'op': 'hand', 'from': '9m', 'to': '1p'}, None)):
            bad = self.try_(e)
            if word is None:
                continue
            self.assertIn('error', bad, e)
            self.assertIn(word, bad['error'])
            self.assertIsInstance(bad['error'], i18n.Msg, e)
            self.assertIsNone(HAN.search(bad['error'].to('en')), bad['error'].to('en'))
        self.assertIsNone(HAN.search(from_engine('改出来的牌谱不合法：三人麻将没有 2万').to('en')))

    def test_座位和格式不对时拒绝(self):
        with self.assertRaises(UserError):
            Analysis(read(service.DEMO_3P), 3)
        x = json.loads(read(service.DEMO_3P))
        x['format'] = 'majsoul-compact-1'                                       # 三人的内容写成四人的格式
        for bad in (json.dumps(x), json.dumps({**json.loads(read(service.DEMO)), 'format': 'majsoul-compact-3p-1'})):
            with self.assertRaises(UserError):
                Analysis(bad, 0)


class 三人东风战(unittest.TestCase):
    def test_东风战和半庄分得清(self):
        x = json.loads(read(service.DEMO_3P))
        self.assertFalse(service.parse_record(json.dumps(x)).get('east'))
        for mode, east in ((11, True), (12, False)):
            a = Analysis(json.dumps({**x, 'mode': mode}), 0)
            self.addCleanup(a.close)
            self.assertIs(a.overview()['east'], east, mode)

    def test_没有写对局类型时看最后一局(self):
        j = json.loads(read(service.DEMO_3P))
        j.pop('mode', None)

        def east(last, scores):
            b = object.__new__(Analysis)
            b.players, b.R, b.record = 3, [{'round': last, 'end': {'scores': scores}}], lambda: json.dumps(j)
            return b.east
        ok, low = [45000, 40000, 20000], [36000, 35000, 34000]
        self.assertEqual([east('东3局', ok), east('东3局', low), east('南1局', ok), east('南3局', ok), east('东2局', ok)], [True, False, True, False, False])      # 没人到 40000 不会在东 3 局结束，拿不准就不说
        self.assertFalse(east('东3局', [-100, 60100, 45000]))                # 被飞的，看不出来


class 三人麻将的AI分开选(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = make_server(0)
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for a in analyses.values():
            a.close()
        analyses.clear()
        cls.s.shutdown()
        cls.s.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        h = _home(self.tmp.name)
        h.__enter__()
        self.addCleanup(h.__exit__)

    def ask(self, method, path, body=None):
        c = http.client.HTTPConnection('127.0.0.1', self.s.server_address[1], timeout=120)
        self.addCleanup(c.close)
        raw = isinstance(body, bytes)
        c.request(method, path, body if raw or body is None else json.dumps(body), {'Content-Type': 'application/octet-stream' if raw else 'application/json'})
        r = c.getresponse()
        return r.status, json.loads(r.read())

    def only(self, *players):
        """让默认权重只剩这几种人数的"""
        old = models._default_path
        models._default_path = lambda n=4: old(n) if n in players else os.path.join(self.tmp.name, 'none.pth')
        self.addCleanup(setattr, models, '_default_path', old)

    def test_各选各的(self):
        code, x = self.ask('GET', '/api/ais')
        four, three = x['groups']
        self.assertEqual((code, four['players'], three['players'], len(four['selected']), len(three['selected'])), (200, 4, 3, 1, 1))
        kinds = {e['id']: (e['kind'], e['players']) for e in x['entries']}
        self.assertEqual((kinds[four['selected'][0]], kinds[three['selected'][0]]), (('mortal', 4), ('hakugin', 3)))
        code, y = self.ask('POST', '/api/ais', {'players': 3, 'selected': [four['selected'][0]], 'bot': 'C'})        # 四人的 AI 不能选进三人那一组
        self.assertEqual((code, y['groups'][1]['selected'], y['groups'][1]['bot'], y['groups'][0]), (200, three['selected'], 'C', four))
        self.assertEqual(self.ask('POST', '/api/ais', {'players': 5, 'selected': []})[0], 400)
        code, o = self.ask('POST', '/api/analyses', {'demo': '3p', 'seat': 0})
        self.assertEqual((code, o['players'], [a['name'] for a in o['ais']]), (200, 3, ['Hakugin V8']))
        self.assertEqual(self.ask('POST', '/api/analyses', {'demo': '3p', 'seat': 3})[0], 400)

    def test_没有三人的AI时先引导(self):
        self.only(4)
        self.assertIsNone(self.ask('GET', '/api/status')[1]['setup'])                       # 四人的能用，主页照常
        self.assertIsNone(self.ask('POST', '/api/inspect', {'demo': '4p'})[1]['setup'])
        x = self.ask('POST', '/api/inspect', {'demo': '3p'})[1]
        self.assertEqual((x['players'], len(x['names']), x['setup']['players'], x['setup']['file']), (3, 3, 3, 'hakugin-v8-boost1b-best.pth'))
        self.assertIn('github.com', self.ask('POST', '/api/analyses', {'demo': '3p', 'seat': 0})[1]['error'])
        with open(os.path.join(service.ROOT, x['setup']['file']), 'rb') as h:
            whole = h.read()
        self.assertLessEqual(abs(len(whole) / 2 ** 20 - x['setup']['size_mb']), 1.5)
        code, e = self.ask('POST', '/api/ais/import?name=hakugin.pth', whole)
        self.assertEqual((code, e['name'], e['players'], e['problem']), (200, 'Hakugin V8', 3, None))
        self.assertIsNone(self.ask('POST', '/api/inspect', {'demo': '3p'})[1]['setup'])

    def test_只有三人的AI时四人牌谱先引导(self):
        self.only(3)
        self.assertIsNone(self.ask('GET', '/api/status')[1]['setup'])
        self.assertEqual(self.ask('POST', '/api/inspect', {'demo': '4p'})[1]['setup']['players'], 4)
        self.assertIsNone(self.ask('POST', '/api/inspect', {'demo': '3p'})[1]['setup'])
        self.assertIn('huggingface.co', self.ask('POST', '/api/analyses', {'demo': '4p', 'seat': 0})[1]['error'])

    def test_一个都没有时两种引导都给(self):
        self.only()
        x = self.ask('GET', '/api/status')[1]
        self.assertEqual((x['problem'], x['setup']['players'], x['setup_3p']['players']), (None, 4, 3))


class 三人牌谱记录(unittest.TestCase):
    def test_存下来再打开结果一样(self):
        from app import history
        home = tempfile.TemporaryDirectory(prefix='nazekiru-history-')
        self.addCleanup(home.cleanup)
        h = _home(home.name)
        h.__enter__()
        self.addCleanup(h.__exit__)
        for seat in range(3):
            a = Analysis(read(service.DEMO_3P), seat, remember=True)
            one, at = a.overview(), next(iter(a.factors))
            detail = a.detail(*at)
            a.close()
            row = history.rows()[0]
            end = one['rounds'][-1]['end']
            scores = a.replay(len(one['rounds']) - 1)['end']['scores']
            self.assertEqual((row['players'], row['score'], row['place']), (3, end, 1 + sum(x > end for x in scores)))
            x = history.load(a.id)
            load, models.engine = models.engine, lambda e: self.fail('回看时不该载入 AI')
            try:
                b = Analysis(x['record'], x['seat'], saved=x)
            finally:
                models.engine = load
            self.addCleanup(b.close)
            self.assertEqual(json.dumps(b.overview(), default=float), json.dumps(one, default=float))
            self.assertEqual(json.dumps(b.detail(*at), default=float), json.dumps(detail, default=float))
            self.assertEqual(b.overview()['players'], 3)


class 三人讲解(Base):
    @classmethod
    def setUpClass(cls):
        cls.a = Analysis(read(service.DEMO_3P), SEAT)

    @classmethod
    def tearDownClass(cls):
        cls.a.close()

    def setUp(self):
        super().setUp()
        self.a.answers.clear()
        self.a.trace.clear()

    def ask(self, text, mode='ask', at=AT):
        job = explain.job(explain.ask(self.a, *at, text, mode)['id'])
        for _ in range(1200):
            if job.state != 'running':
                return job
            time.sleep(.05)
        self.fail('没有结束')

    def test_三种语言都能走完而且只说三家(self):
        self.addCleanup(i18n.set_lang, i18n.lang())
        for lang in i18n.LANGS:
            i18n.set_lang(lang)
            s = self.fake()
            s.replies = script
            job = self.ask({'zh': '点数落后，应该进攻', 'en': 'I was behind, so I pushed', 'ja': '点数で負けているので攻めた'}[lang])
            self.assertEqual((job.state, job.error, job.answer['by']), ('done', None, 'LLM'), lang)
            sent = '\n'.join(m['content'] for r in s.requests for m in r['body']['messages'] if m['role'] != 'assistant')
            for word in FOUR[lang]:
                self.assertNotIn(word, sent, lang)
            self.assertIn('"op":"kita"', sent)

    def test_LLM_可以改拔北的次数(self):
        s = self.fake(plan(({'op': 'kita', 'who': '上家', 'count': '0'}, 'B'), (strip('立直家拔的北'), 'B')), *[say('看不出来。', '看不出来')] * 3)
        job = self.ask('立直家拔了北，打点高，应该防守')
        self.assertEqual(job.state, 'done', job.error)
        kita, one = job.answer['tests']
        self.assertEqual((kita['error'], one['error'], str(kita['name'])), (None, None, '上家拔北改成 0 次'))
        facts = json.loads(s.requests[1]['body']['messages'][1]['content'].split('事实：\n')[1])
        self.assertEqual(len(facts['三家']), 3)
        self.assertTrue(any(x['拔北次数'] for x in facts['三家']))

    def test_不合法的改动会退回去重写(self):
        self.fake(plan(({'op': 'dora', 'indicator': '5m'}, 'B')), plan(({'op': 'flat_scores'}, 'B')), *[say('看不出来。', '看不出来')] * 3)
        job = self.ask('宝牌是万子，不该追')
        self.assertEqual(job.state, 'done', job.error)
        self.assertIn('没有 5万', str(job.answer['tests'][0]['error']))
        self.assertEqual((str(job.answer['tests'][1]['name']), job.answer['tests'][1]['error']), ('三家点数拉平', None))


if __name__ == '__main__':
    unittest.main()
