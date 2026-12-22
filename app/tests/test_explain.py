"""LLM 流程的测试，全部使用模拟服务。python -m unittest app.tests.test_explain"""
import http.client
import json
import os
import shutil
import socket
import tempfile
import threading
import time
import unittest
from unittest import mock

from app import check, explain, i18n, llm, prompts, service
from app.server import analyses, make_server
from app.service import Analysis, UserError
from app.tests.fake_llm import FakeLLM

SAMPLE = os.path.join(service.ROOT, 'private', 'sample', 'sample1.json')
KEY = 'sk-test-0123456789'


def plan(*tests, kind='理由', rest=''):
    return json.dumps({'类型': kind, '理解': '复述', '没法检验的部分': rest, '检验': [
        {'想弄清': '？', '改动': e if isinstance(e, list) else [e], '理由成立时': expect, '预测': {'方向': 'B', '大小': '中'}} for e, expect in tests]}, ensure_ascii=False)


def say(text, verdict='', names=()):
    return json.dumps({'结论': verdict, '起作用的': list(names), '讲解': text}, ensure_ascii=False)


def strip(*names):
    return {'op': 'strip', 'names': list(names)}


class Base(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        old, os.environ['NAZEKIRU_HOME'] = os.environ['NAZEKIRU_HOME'], self.home
        self.addCleanup(os.environ.__setitem__, 'NAZEKIRU_HOME', old)      # 恢复原值；删掉的话，后面的测试会用到使用者的真实目录

    def fake(self, *replies):
        s = FakeLLM(list(replies))
        self.addCleanup(s.close)
        llm.save({'base_url': s.url, 'model': 'fake', 'key': KEY})
        return s


class 流程(Base):
    @classmethod
    def setUpClass(cls):
        sample = os.path.exists(SAMPLE)
        with open(SAMPLE if sample else service.DEMO, encoding='utf-8') as h:
            cls.a = Analysis(h.read(), 0 if sample else 2)
        cls.sample = sample
        cls.at = (8, 82) if sample else next(iter(cls.a.factors))
        cls.F = cls.a.detail(*cls.at)['factors']
        cls.names = [x['name'] for x in cls.F['items']]

    @classmethod
    def tearDownClass(cls):
        cls.a.close()

    def setUp(self):
        super().setUp()
        self.a.answers.clear()
        self.a.trace.clear()

    def ask(self, text='点数落后，应该进攻', mode='ask', at=None, given=True):
        j = explain.ask(self.a, *(at or self.at), text, mode, given=given)
        job = explain.job(j['id'])
        for _ in range(600):
            if job.state != 'running':
                return job
            time.sleep(.05)
        self.fail('没有结束')

    def need_sample(self):
        if not self.sample:
            self.skipTest('没有私有样本')

    def test_理由不成立的例子(self):
        """理由是“点数落后，应该进攻” → 不成立，关键是两家立直（立直和别的要素放在一起比的看法）"""
        self.need_sample()
        s = self.fake({'text': '```json\n' + plan((strip('点数状况'), 'B'), (strip('接近终局'), 'B')) + '\n```', 'thinking': '先拆名次'},
                      say('这个理由在这一手里不成立。点数状况和接近终局影响不明显，关键是对面立直（−5.47）和上家立直（−3.51）。', '不支持', ['对面立直', '上家立直']))
        job = self.ask(given=False)
        a = job.answer
        self.assertEqual((job.state, a['verdict'], a['by'], a['blocked'], a['calls'], a['tokens']), ('done', '不支持', 'LLM', 0, 2, 200))
        self.assertEqual([t['relation'] for t in a['tests']], ['影响不明显', '影响不明显'])
        self.assertEqual([t['guess_ok'] for t in a['tests']], ['不符', '不符'])
        first = s.requests[0]['body']['messages'][1]['content']
        for hidden in ('-5.47', '-3.51', '-2.11', '7.43', '要素表'):           # 写预测时看不到任何重跑数值
            self.assertNotIn(hidden, first)
        self.assertIn('-5.47', s.requests[1]['body']['messages'][1]['content'])
        self.assertEqual(self.a.detail(*self.at)['answers'], [a])

    def test_立直当作前提时_LLM_拿到的就是界面上的数(self):
        g = self.F['given']
        s = self.fake(plan((strip(self.names[0]), 'B')), *[say('看不出来。', '看不出来')] * 3)
        self.assertEqual(self.ask('', 'explain').state, 'done')
        first, last = (r['body']['messages'] for r in s.requests[:2])
        self.assertNotIn('要素表', first[1]['content'])                                  # 写预测时仍然看不到数值
        facts = json.loads(last[1]['content'].split('事实：\n')[1])['要素表']
        self.assertEqual({x['要素']: x['影响'] for x in facts['各项']}, {x['name']: round(x['value'], 2) for x in g['items']})
        self.assertEqual((facts['含立直的局面'], facts['合计']), (round(g['base'], 2), round(self.F['total'], 2)))
        self.assertEqual([(x['要素'], x['只去掉它后的合计']) for x in facts['前提']], [(x['name'], round(self.F['total'] - x['single'], 2)) for x in g['riichi']])
        self.assertNotIn('局面本身', facts)
        x, said = self.F.get('safe'), json.loads(last[1]['content'].split('事实：\n')[1]).get('危险的作用')
        self.assertEqual(said and said['合计会变成'], x and round(x['total'], 2))                # “这张牌如果是现物”也和界面上的一样
        self.assertEqual('危险的作用' in last[0]['content'], bool(x))
        self.assertIn('别家立直是这一手的前提', last[0]['content'])
        self.assertEqual('立直以外没有影响明显的要素' in last[0]['content'], not any(x['clear'] or x.get('solo') for x in g['items']))

    def test_副露和巡目写清楚比的是什么(self):
        d = self.a.detail(*self.at)
        f = d['factors']
        one = next(x for x in f['items'])
        d['factors'] = {**f, 'turn': [12, 7], 'items': [{**one, 'name': '巡目'}, {**one, 'name': '下家副露'}]}
        rows = explain.build_facts(d, False)['要素表']['各项']
        self.assertEqual([x.get('比的是') for x in rows], ['第 12 巡和早 5 巡的第 7 巡', None])
        d.update(riichi=False, threat=['对面', '上家'])
        self.assertIn('按副露三组以上的对面、上家算', explain.build_facts(d, True)['危险度说明'])
        for lang, who, turns in (('zh', '对面', '早 3 巡'), ('en', 'Toimen', '3 turns earlier'), ('ja', '対面', '3巡早')):
            e = explain._edit_in({'op': 'closed', 'who': who})
            self.assertEqual(e, {'op': 'closed', 'who': '对面'})
            self.assertIn(turns, explain.describe(explain._edit_in({'op': 'earlier', 'turns': '3'})).to(lang))
        for name in ("Toimen's calls", '対面の副露', '对面副露'):
            self.assertEqual(explain._edit_in(strip(name))['names'], ['对面副露'])
        for name in ('Turn count', '巡目の深さ', '巡目'):
            self.assertEqual(explain._edit_in(strip(name))['names'], ['巡目'])

    def test_编造的数字会被拦下重写(self):
        s = self.fake(plan((strip(self.names[0]), 'B')), say('这样打的放铳率高了 23.4%。', '支持'), say('评分差变化很大。', '支持' if self.sample else ''), say('还是 99.9。'))
        job = self.ask()
        a = job.answer
        self.assertEqual(len(s.requests), 4)
        self.assertEqual((job.state, a['by'], a['blocked']), ('done', '程序', 3))       # 三次都不合格，改由程序按数值写
        self.assertNotIn('99.9', a['text'])
        self.assertIn(self.names[0], a['text'])
        reasons = json.dumps([t for t in self.a.trace if t['步骤'] == '程序拦下了这段结论'], ensure_ascii=False)
        for w in ('23.4', '放铳率', '99.9'):
            self.assertIn(w, reasons)

    def test_不合法的改动退回修改且不透露数值(self):
        s = self.fake(plan(({'op': 'river', 'who': '左家', 'index': 0, 'to': '1万'}, 'B'), (strip(self.names[0]), 'B')),
                      plan((strip(self.names[1]), 'B')), say('看不出来。', '看不出来'), say('看不出来。', '看不出来'), say('看不出来。', '看不出来'))
        a = self.ask().answer
        fix = s.requests[1]['body']['messages'][-1]['content']
        self.assertIn('who 只能是', fix)
        self.assertNotRegex(fix, r'\d\.\d')
        self.assertEqual([bool(t['error']) for t in a['tests']], [True, False, False])    # 失败的也保留，不挑证据
        self.assertEqual(a['reruns'], 3)

    def test_提示词里是主_AI_的名字(self):
        s = self.fake(plan((strip(self.names[0]), 'B')), say('看不出来。', '看不出来'), say('看不出来。', '看不出来'), say('看不出来。', '看不出来'))
        with mock.patch.dict(self.a.ais[0], kind='akochan'):
            self.assertEqual(self.ask().state, 'done')
        for r in s.requests[:2]:                                        # 提检验、写结论各一次
            text = r['body']['messages'][0]['content']
            self.assertIn('Akochan', text)
            self.assertNotRegex(text, 'Mortal|<AI>')

    def test_没法检验时也能回答(self):
        self.fake(plan(rest='对手的习惯没法靠改牌谱检验'), say('这一点没法检验，看不出来。', '看不出来'))
        a = self.ask('对面平时很凶').answer
        self.assertEqual((a['tests'], a['verdict'], a['untestable']), ([], '看不出来', '对手的习惯没法靠改牌谱检验'))

    def test_如果类问题(self):
        self.fake(plan((strip(self.names[0]), ''), kind='如果'), say('改动之后的变化看下面的数值。'))
        a = self.ask('如果没有这一项会怎样').answer
        self.assertEqual((a['kind'], a['verdict'], a['tests'][0]['relation']), ('如果', '', None))

    def test_讲解任意一手(self):
        """每种决定（切牌、鸣牌）都能走完，不只是难局"""
        hands = self.a.overview()['hands']
        picks = [next(h for h in hands if not h['factors'] and h['actual'] in service.engine().ACT[:37]), next(h for h in hands if h['actual'] == 'pass')]
        for h in picks:
            at = (h['round'], h['event'])
            names = self.a.detail(*at)['table']['strippable']
            edit = strip(names[0]) if names else {'op': 'dora', 'indicator': '北'}
            self.fake(plan((edit, 'A')), '不是 JSON', say('没有找到明确原因。'), say('没有找到明确原因。'))
            job = self.ask('', 'explain', at)
            self.assertEqual((job.state, job.answer['kind']), ('done', '讲解'), job.error)

    def test_自选两边时跟着比较那两边(self):
        """不是难局的手也行：评估过就有要素表可讲"""
        h = next(h for h in self.a.overview()['hands'] if not h['factors'] and h['actual'] in service.engine().ACT[:37] and self.a.detail(h['round'], h['event'])['table']['strippable'])
        at = h['round'], h['event']
        x, y = [c['act'] for c in self.a.detail(*at)['candidates'] if c['act'] != h['actual']][:2]
        while self.a.compare(*at, x, y).get('pending'):
            pass
        s = self.fake(plan((strip(self.a.detail(*at)['table']['strippable'][0]), 'B')), say('影响看下面的数值。', '看不出来'))
        j = explain.ask(self.a, *at, '想知道这两张差在哪', 'ask', x, y)
        job = explain.job(j['id'])
        for _ in range(600):
            if job.state != 'running':
                break
            time.sleep(.05)
        self.assertEqual(job.state, 'done', job.error)
        self.assertEqual((job.a, job.b), ([x], [y]))
        self.assertIn('要素表', s.requests[1]['body']['messages'][1]['content'])

    def test_预测记录在重跑之前(self):
        self.fake(plan((strip(self.names[0]), 'A（打这张）')), say('看不出来。'), say('看不出来。'), say('看不出来。'))
        self.assertEqual(self.ask().state, 'done')
        steps = [t['步骤'] for t in self.a.trace]
        i = steps.index('重跑前定下的假设和预测')
        self.assertLess(i, next(k for k, s in enumerate(steps) if s.startswith('改条件重跑')))
        self.assertIn('预测：移向', self.a.trace[i]['假设和预测'])

    def test_各种接口写法都能读(self):
        think = {'text': '<think>想一想</think>' + plan(), 'usage': 0}
        self.fake(think, {'text': say('看不出来。', '看不出来'), 'stream': False})
        a = self.ask().answer
        self.assertTrue(a['estimated'])
        self.assertEqual([t['LLM 的思考'] for t in self.a.trace if 'LLM 的思考' in t], ['想一想', '该服务商未提供'])

    def test_不认识_stream_options_时去掉重试(self):
        s = self.fake({'status': 400, 'body': {'error': {'message': 'Unknown parameter: stream_options'}}}, plan(), say('看不出来。', '看不出来'))
        self.assertEqual(self.ask().state, 'done')
        self.assertNotIn('stream_options', s.requests[1]['body'])

    def test_出错时有清楚的中文提示且不泄露_key(self):
        for reply, want in (({'status': 401, 'body': {'error': {'message': f'Incorrect API key provided: {KEY}'}}}, 'key 不对'), ({'status': 402, 'body': {}}, '余额不足'),
                            ({'status': 404, 'body': {}}, '/v1'), ({'status': 429, 'body': {}}, '太频繁'), ({'status': 503, 'body': {}}, '暂时出错'),
                            ({'status': 302, 'body': {}, 'headers': {'Location': 'http://127.0.0.1:9/'}}, '跳转')):
            s = self.fake(reply)
            job = self.ask()
            self.assertEqual(job.state, 'error')
            self.assertIn(want, job.error)
            self.assertNotIn(KEY, job.error)
            self.assertEqual(len(s.requests), 1)
        self.assertEqual(s.requests[0]['auth'], 'Bearer ' + KEY)
        self.assertNotIn(KEY, json.dumps(self.a.trace, ensure_ascii=False))
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        llm.save({'base_url': f'http://127.0.0.1:{port}/v1', 'model': 'fake', 'key': KEY})
        self.assertIn('连不上', self.ask().error)

    def test_立直时切哪张也能问(self):
        with open(service.DEMO, encoding='utf-8') as h:
            j = json.load(h)
        a = Analysis(json.dumps({**j, 'rounds': j['rounds'][7:8]}), 0)
        self.addCleanup(a.close)
        at, whole = next(k for k in a.decisions if a._after_reach(*k)), self.a
        self.a = a
        self.addCleanup(setattr, self, 'a', whole)
        s = self.fake(plan(({'op': 'flat_scores'}, 'B')), say('没有找到明确原因。', '看不出来'), say('没有找到明确原因。', '不支持'))
        job = self.ask(at=at)
        self.assertEqual((job.state, job.error), ('done', None))
        self.assertIn('刚宣布立直，要选切哪张', s.requests[0]['body']['messages'][1]['content'])
        self.assertEqual(len(job.answer['tests']), 1)
        self.assertIsNone(job.answer['tests'][0].get('error'))

    def test_写结论时断线也保留重跑结果(self):
        self.fake(plan((strip(self.names[0]), 'B')), {'status': 500, 'body': {}})
        job = self.ask()
        self.assertEqual((job.state, job.answer['by']), ('done', '程序'))
        self.assertIn('暂时出错', job.answer['warning'])
        self.assertEqual(len(job.answer['tests']), 1)

    def test_回应发到一半断开(self):
        """不是连接被重置，而是对方好好地关了：IncompleteRead、BadStatusLine 都不属于 OSError"""
        for broken, name in (({'text': '{"结论": "', 'cut': True}, 'IncompleteRead'), ({'text': '', 'garbage': True}, 'BadStatusLine')):
            self.fake(plan((strip(self.names[0]), 'B')), broken)                          # 写结论时断：已经重跑的结果要留下
            job = self.ask()
            self.assertEqual((job.state, job.answer['by'], len(job.answer['tests'])), ('done', '程序', 1), name)
            self.assertIn('中断', job.answer['warning'])
            self.assertIn(name, job.answer['warning'])
            self.fake(broken)                                                            # 一开始就断：说清楚，不说成程序出错
            job = self.ask()
            self.assertEqual(job.state, 'error')
            self.assertIn('中断', job.error)
            self.fake(broken)
            with self.assertRaises(llm.LLMError) as c:                                   # 设置页的“测试连接”
                llm.test()
            self.assertIn('中断', str(c.exception.args[0]))
        self.fake({'status': 500, 'body': {}, 'headers': {'Transfer-Encoding': 'chunked'}})      # 连报错的正文都没收全，也要说出 500
        self.assertIn('500', self.ask().error)

    def test_token_上限(self):
        self.fake({'text': plan(), 'usage': 3999}, say('不该走到这里'))
        llm.save({'tokens': 4000})
        self.assertIn('上限', self.ask().error)
        self.fake({'text': '很长' * 9000, 'usage': 0})
        llm.save({'tokens': 4000})
        self.assertIn('已中断', self.ask().error)

    def test_停止(self):
        self.fake({'text': '慢' * 600, 'delay': .05}, plan())
        j = explain.ask(self.a, *self.at, '理由', 'ask')
        with self.assertRaises(UserError):
            explain.ask(self.a, *self.at, '又问一次', 'ask')
        time.sleep(.3)
        self.assertEqual(explain.job(j['id']).cancel()['state'], 'cancelled')
        time.sleep(.5)
        self.assertEqual(explain.job(j['id']).state, 'cancelled')
        self.assertNotIn(self.at, self.a.answers)


class 网页接口(Base):
    def test_从提问到导出且全程不含_key(self):
        s = make_server(0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.addCleanup(lambda: [analyses.popitem()[1].close() for _ in list(analyses)])
        seen = []

        def call(method, path, body=None):
            c = http.client.HTTPConnection('127.0.0.1', s.server_address[1], timeout=120)
            c.request(method, '/api/' + path, None if body is None else json.dumps(body), {'Content-Type': 'application/json'})
            r = c.getresponse()
            text = r.read().decode()
            c.close()
            seen.append(text)
            return r.status, json.loads(text)
        _, o = call('POST', 'analyses', {'demo': True, 'seat': 2})
        h = next(h for h in o['hands'] if h['factors'])
        at = {'round': h['round'], 'event': h['event']}
        code, r = call('POST', f'analyses/{o["id"]}/ask', {**at, 'text': '理由'})
        self.assertEqual((code, '还没有设置' in r['error']), (400, True))
        name = call('GET', f'analyses/{o["id"]}/hands/{h["round"]}/{h["event"]}')[1]['table']['strippable'][0]
        fake = FakeLLM([plan((strip(name), 'B')), {'text': say('看不出来。', '看不出来'), 'thinking': f'我看到了 {KEY}'}, say('看不出来。', '不支持'), say('看不出来。', '不支持')])
        self.addCleanup(fake.close)
        self.assertTrue(call('POST', 'llm', {'base_url': fake.url, 'key': KEY, 'model': 'fake'})[1]['ready'])
        call('GET', 'llm')
        _, j = call('POST', f'analyses/{o["id"]}/ask', {**at, 'text': '理由'})
        while j['state'] == 'running':
            time.sleep(.1)
            _, j = call('GET', 'jobs/' + j['id'])
        self.assertEqual(j['state'], 'done', j['error'])
        self.assertEqual(len(call('GET', f'analyses/{o["id"]}/hands/{h["round"]}/{h["event"]}')[1]['answers']), 1)
        trace = json.dumps(call('GET', f'analyses/{o["id"]}/trace/export')[1], ensure_ascii=False)
        self.assertIn('发给 LLM 的原文', trace)
        self.assertIn('我看到了 ***', trace)
        self.assertNotIn(KEY, ''.join(seen))


class 设置(Base):
    def test_key_不外露且换服务商要重填(self):
        llm.save({'base_url': 'https://a.example/v1', 'model': 'm', 'key': KEY})
        self.assertNotIn(KEY, json.dumps(llm.public()))
        self.assertTrue(llm.public()['ready'])
        llm.save({'base_url': 'https://a.example/v2'})
        self.assertEqual(llm.load()['key'], KEY)
        self.assertFalse(llm.save({'base_url': 'https://b.example/v1'})['has_key'])
        self.assertFalse(llm.save({'base_url': 'http://127.0.0.1:1234/v1', 'key': ''})['has_key'])
        self.assertTrue(llm.public()['ready'])                                  # 本机服务可以不填 key

    def test_提示词不写死是哪个_AI(self):
        for lang in i18n.LANGS:
            for p in (prompts.DEFAULT, prompts.PLAN, prompts.WRITE):
                self.assertNotIn('Mortal', p[lang])
            self.assertTrue('<AI>' in prompts.PLAN[lang] and '<AI>' in prompts.WRITE[lang] and '<AI>' not in prompts.DEFAULT[lang])

    def test_测试连接用界面语言(self):
        self.addCleanup(i18n.set_lang, 'zh')
        for lang, word in (('en', 'OK'), ('ja', 'はい'), ('zh', '可以')):
            s = self.fake(word)
            i18n.set_lang(lang)
            llm.test()
            self.assertIn(word, s.requests[0]['body']['messages'][0]['content'])

    @unittest.skipUnless(os.name == 'nt', '加密用的是 Windows 的功能')
    def test_key_加密保存(self):
        f = llm.settings_file()
        llm.save({'base_url': 'https://a.example/v1', 'model': 'm', 'key': KEY})
        self.assertNotIn(KEY, f.read_text(encoding='utf-8'))
        self.assertEqual((llm.load()['key'], llm.public()['key_state']), (KEY, 'sealed'))
        # 以前的版本存的明文：照样能用，启动时换成加密的，别的设置不变
        old = {'base_url': 'https://a.example/v1', 'model': 'm', 'key': KEY, 'extra': {'temperature': .3}, 'prompt': '我的提示词', 'tests': 3, 'tokens': 9000}
        f.write_text(json.dumps(old), encoding='utf-8')
        self.assertEqual((llm.load(), llm.public()['key_state']), (old, 'plain'))
        llm.seal_old()
        self.assertNotIn(KEY, f.read_text(encoding='utf-8'))
        self.assertEqual((llm.load(), llm.public()['key_state']), (old, 'sealed'))
        # 换了电脑或账号，解不开：当作没有 key，并且说出来
        f.write_text(json.dumps({**json.loads(f.read_text(encoding='utf-8')), 'key_sealed': 'AAAA'}), encoding='utf-8')
        self.assertEqual((llm.load()['key'], llm.public()['has_key'], llm.public()['key_state']), ('', False, 'lost'))
        self.assertFalse(llm.save({'clear_key': True})['key_state'])

    def test_填错时拒绝(self):
        for host, local_ in (('127.0.0.1', 1), ('localhost', 1), ('[::1]', 1), ('192.168.1.5', 1), ('100.101.102.103', 1), ('nas', 1), ('nas.local', 1), ('nas.lan', 1),
                             ('a.example', 0), ('100.128.0.1', 0), ('8.8.8.8', 0), ('192.168.1.5.a.example', 0)):       # 局域网和 Tailscale 上自己的电脑可以用 http
            self.assertEqual(llm._is_local(f'http://{host}:11434/v1'), bool(local_), host)
        for q in ({'base_url': 'http://a.example/v1'}, {'base_url': 'a.example'}, {'base_url': 'https://u:p@a.example'}, {'key': '密钥'}, {'key': 'a b'},
                  {'extra': '[1]'}, {'extra': '{'}, {'extra': '{"model":"x"}'}, {'tokens': 'abc'}):
            with self.assertRaises(UserError, msg=q):
                llm.save(q)
        self.assertEqual(llm.save({'tests': 999, 'tokens': 1})['tests'], 10)
        self.assertEqual(llm.load()['tokens'], 4000)


class 结论检查(unittest.TestCase):
    facts = {
        '局面': {'局': '南3局1本场', '巡目': 10, '供托': 2}, '手牌': ['1万', '6万', '7万'], '四家': [{'谁': '自家', '点数': 19100, '顺位': 3, '牌河': ['9索', '4饼(摸切)']}],
        'AI 的倾向': [{'选择': '打 白', '倾向': '61%', '向听': 2, '进张': 33, '危险度': 2}],
        '要素表': {'局面本身': 7.27, '合计': -2.11, '各项': [
            {'要素': '对面立直', '影响': -5.57, '是否明显': True, '只去掉它后的合计': 1.47}, {'要素': '上家立直', '影响': -3.54, '是否明显': True, '只去掉它后的合计': 0.31},
            {'要素': '点数状况', '影响': -.08, '是否明显': False, '只去掉它后的合计': -2.03}]},
        '检验结果': [{'改动': '去掉点数状况', '剥离': ['点数状况'], '改动前合计': -2.11, '改动后合计': -2.03, '变化': .08, '是否明显': False, '对理由': '影响不明显'}],
    }

    def test_合格的说法(self):
        for t in ('点数状况影响不明显，关键是对面立直（−5.57）和上家立直（−3.54）。', '你在南3局1本场第 10 巡打 7万，AI 有 61% 的倾向打白。', '对面立直把评分差往下拉了 5.6，影响最大。',
                  '你现在 19100 点，是 3 位；打白后还有 33 枚进张、两向听。', '只去掉对面立直，合计会变成 +1.47。', '因为点数落后就该进攻，这一点影响不明显。', '1.91万点不高，但点数几乎没有影响。', '对面立直和上家立直 −3.54，两家都要防。',
                  '如果没有对面立直，合计会翻到 1.5 左右，也就是转而支持打 7万。', 'AI 更想打白，原因是对面立直，和点数状况无关。', '点数状况没有让 AI 改变选择。'):
            self.assertEqual(check.check_text(t, self.facts), [], t)

    def test_不合格的说法(self):
        for t, why in (('放铳率大约 12.5%。', '12.5'), ('对面立直影响 +5.57。', '+5.57'), ('上家立直 −5.57，更重要。', '对不上'), ('关键是点数状况。', '不明显'), ('主要因为你点数落后。', '不明显'), ('点数状况也要看，这是主要原因。', '不明显'), ('点数状况让你更应该进攻。', '不明显'),
                       ('9万还没出现。', '9万'), ('危险增加了三成。', '比例'), ('影响大了 2 倍。', '比例'), ('打白的期望值更高。', '期望值'), ('打完是 1 向听。', '数字 1'), ('打完一向听。', '一向听'),
                       ('评分差 −2.5。', '2.5'), ('点数占比最大。', '占比'), ('两项合计 −9.11。', '9.11'), ('还剩 12 枚。', '12')):
            self.assertIn(why, '；'.join(check.check_text(t, self.facts)), t)

    def test_可以复述玩家自己写的牌和数字(self):
        t = '你担心的 4-7索 影响不明显，差 8000 点也一样，关键是对面立直（−5.57）。'
        self.assertTrue(check.check_text(t, self.facts))
        self.assertEqual(check.check_text(t, self.facts, said='怕 47s 放铳，而且还差8000点就能到 3 位'), [])
        self.assertTrue(check.check_text('放铳率 30%。', self.facts, said='放铳率 30% 左右'))                      # 没算过的说法仍然拦
        self.assertTrue(check.check_text('对面立直影响 8.5。', self.facts, said='差 8.5 千点'))                     # 玩家的数字不能安到要素头上
        self.assertTrue(check.check_text('还差 12000 点。', {**self.facts, '没法检验的部分': '还差 12000 点'}))        # LLM 自己写的不能拿来作证

    def test_副露和巡目(self):
        rows = [{'要素': i18n.T(n), '影响': v, '是否明显': abs(v) >= .5, '只去掉它后的合计': 1.0} for n, v in (('巡目', .2), ('下家副露', -.9))]
        rows[0]['比的是'] = i18n.T('第 {a} 巡和早 {n} 巡的第 {b} 巡', a=12, b=7, n=5)
        facts = {'局面': {'局': '东1局', '第几巡': 12}, '要素表': {'局面本身': 1.6, '合计': .9, '各项': rows}}
        ok = {'zh': ['主要原因是下家副露（−0.9）。', '第 12 巡和第 7 巡相比，影响不明显。', '现在是 12 巡目，合计 0.9。'],
              'en': ["The main reason is Shimocha's calls (−0.9).", 'Turn 12 compared with turn 7 makes no clear difference.', 'The turn count has no clear effect.'],
              'ja': ['決め手は下家の副露（−0.9）です。', '12巡目なので手は進んでいますが、合計は 0.9 です。', '巡目の深さにはっきりした影響はありません。']}
        bad = {'zh': ['主要是因为巡目已经深了。', '下家副露的影响是 −0.2。'], 'en': ['The turn count is the main reason.', "It is mainly because it is late in the hand.", "Shimocha's calls: −0.2."],
               'ja': ['決め手は巡目の深さです。', '下家の副露の影響は −0.2 です。']}
        for lang in ok:
            for t in ok[lang]:
                self.assertEqual(check.check_text(t, facts, lang), [], t)
            for t in bad[lang]:
                self.assertTrue(check.check_text(t, facts, lang), t)

    def test_单独去掉时明显的要素(self):
        f = json.loads(json.dumps(self.facts))
        t = '点数状况平均下来不明显，但只去掉它时合计会变成 −2.03，所以也起了作用。'
        f['要素表']['各项'][2]['注意'] = '……'
        self.assertEqual(check.check_text(t, f), [])
        self.assertIn('不明显', '；'.join(check.check_text('所以点数状况起了作用。', self.facts)))
        self.assertIn('点数状况', check.clear_names(f))

    def test_立直当作前提时(self):
        t = {**self.facts['要素表'], '前提': [{'要素': '对面立直', '只去掉它后的合计': 1.47, '是否明显': True}, {'要素': '上家立直', '只去掉它后的合计': -1.9, '是否明显': False}],
             '各项': [x for x in self.facts['要素表']['各项'] if '立直' not in x['要素']]}
        f = {**self.facts, '要素表': t}
        self.assertEqual(check.clear_names(f), ['对面立直'])
        self.assertEqual(check.check_text('只去掉对面立直，合计会变成 +1.47。点数状况影响不明显。', f), [])
        self.assertIn('对不上', '；'.join(check.check_text('对面立直 −2.11，影响最大。', f)))
        self.assertIn('不明显', '；'.join(check.check_text('关键是上家立直。', f)))
        f['危险的作用'] = {'牌': '7万', '如果是谁的现物': ['对面'], '合计会变成': 2.86, '是否明显': True}
        self.assertEqual([str(x) for x in check.clear_names(f)], ['对面立直', '7万的危险'])
        self.assertEqual(check.check_text('7万如果是对面的现物，合计会变成 +2.86，关键是它的危险。', f), [])
        f['危险的作用']['是否明显'] = False
        self.assertEqual(check.clear_names(f), ['对面立直'])

    def test_结论由重跑结果决定(self):
        v = lambda *k: check.allowed_verdicts([{'对理由': x} for x in k])
        self.assertEqual(v(), ['看不出来'])
        self.assertEqual(v('影响不明显', '相反'), ['不支持', '看不出来'])
        self.assertEqual(v('符合', '相反'), ['部分支持'])
        self.assertEqual(v('符合', '影响不明显'), ['部分支持'])              # 有一条不成立，就不能说全部成立
        self.assertEqual(v('符合', '符合'), ['支持', '部分支持'])
        self.assertEqual(check.clear_names(self.facts), ['对面立直', '上家立直'])

    def test_后半句否定不绕过弱要素_别名数值和字牌也能拦(self):
        self.assertTrue(check.check_text('因为你的点数落后，所以没有防守的余地。', self.facts, 'zh'))
        self.assertTrue(check.check_text('Because of your score, you should not fold.', self.facts, 'en'))
        self.assertTrue(check.check_text('点数（-5.57）影响很大。', self.facts, 'zh'))             # 别名张冠李戴
        self.assertTrue(check.check_text('可以考虑打红中。', self.facts, 'zh'))                    # 编造字牌
        self.assertTrue(check.check_text('You should discard Green dragon.', self.facts, 'en'))
        self.assertEqual(check.check_text('因为点数落后就该打 7万，这一点影响不明显。', self.facts, 'zh'), [])
        # 三麻：拔北宝牌不误伤弱要素“手里的宝牌”
        sanma_facts = {
            **self.facts,
            '要素表': {'局面本身': 0.5, '合计': 3.2, '各项': [
                {'要素': '自己拔的北', '影响': 2.8, '是否明显': True, '只去掉它后的合计': 0.4},
                {'要素': '手里的宝牌', '影响': 0.1, '是否明显': False, '只去掉它后的合计': 3.1},
            ]},
        }
        self.assertEqual(check.check_text('拔北带来的宝牌是主要原因。', sanma_facts, 'zh'), [])
        self.assertEqual(check.check_text('北抜きドラが主な理由なので攻めます。', sanma_facts, 'ja'), [])
        # 解析选项词和方向容错
        self.assertEqual(prompts.word('中（0.5到2）'), '中')
        self.assertEqual(explain._side_in('A (slightly unclear)'), 'A')
        self.assertEqual(explain._side_in('A or B (unclear)'), '不明显')

    def test_换个说法的弱要素也拦(self):
        """“对面的立直”和“对面立直”是同一件事，不能换个说法就放过去"""
        facts = {'局面': {'局': '东2局', '第几巡': 9}, '要素表': {'前提': [{'要素': '对面立直', '只去掉它后的合计': 1.9, '是否明显': False}], '含立直的局面': 1.2, '合计': 2.0, '各项': [
            {'要素': '巡目', '影响': 0.1, '是否明显': False, '只去掉它后的合计': 1.9}, {'要素': '点数状况', '影响': 0.9, '是否明显': True, '只去掉它后的合计': 1.1}]}}
        for lang, bad in (('zh', ['主要原因是对面的立直。', '去掉对面的立直后影响是 0.90。', '主要原因是巡数已经深了。']),
                          ('en', ['The main reason is the riichi by Toimen.', 'The main reason is the turn.']), ('ja', ['主な理由は対面立直です。', '主な理由は巡目です。'])):
            for x in bad:
                self.assertTrue(check.check_text(x, facts, lang), x)
        for x in ('对面已经立直，这是前提。', '去掉对面的立直以后，合计是 1.90。', '对面的立直影响不明显。', '第 9 巡目，点数落后是主要原因。'):
            self.assertEqual(check.check_text(x, facts, 'zh'), [], x)

    def test_说得对的句子不误拦(self):
        """误拦一句，LLM 就要白白重写一次。这些句子里没有“中”“发”这些牌，也没有张冠李戴"""
        facts = {
            '局面': {'局': '东2局'}, '手牌': ['3万', '5索'], '选择': ['打 3万', '打 5索'],
            '要素表': {'局面本身': 1.2, '合计': 2.0, '各项': [
                {'要素': '点数状况', '影响': 0.9, '是否明显': True, '只去掉它后的合计': 1.1},
                {'要素': '手里的宝牌', '影响': 0.2, '是否明显': False, '只去掉它后的合计': 1.8},
            ]},
            '检验结果': [{'改动': '开局点数改成 40000 / 20000 / 20000 / 20000', '改动前合计': 2.0, '改动后合计': 0.85, '变化': -1.15, '是否明显': True}],
        }
        fine = {
            'zh': ['其中对面立直的影响最大。', '对手立直后，切中张比切幺九牌危险。', '留中间的牌更容易连上。', 'AI 选中了 3万。', '这一手中牌的价值不高。', '改了点数之后变成 0.85。',
                   '你觉得点数落后就该进攻。', '你说关键是宝牌，但它没有明显影响。', '你认为宝牌是原因，但数据不支持。'],
            'en': ['You keep the green light to attack.', 'Drop the north player from consideration.', 'It keeps the red five.', 'Changing the scores moves it to 0.85.',
                   'You named the dora as the key, but it had no clear effect.'],
            'ja': ['切る中で一番安全なのは 3萬です。', '手の中を切り替える必要はありません。', '途中を切り上げる。', '点数を変えると 0.85 になります。', 'ドラが理由だと考えたようですが、影響ははっきりしません。'],
        }
        for lang, lines in fine.items():
            for x in lines:
                self.assertEqual(check.check_text(x, facts, lang), [], x)
        wrong = {'zh': ['应该先切中，再看。', '拆掉白对子。', '打 北 更安全。', '宝牌的影响是 +0.90。'], 'en': ['Cut East first.', 'Keep the red dragon.', 'The dora effect is +0.90.'],
                 'ja': ['中を切るべきです。', '北切りが安全です。', 'ドラの影響は +0.90 です。']}
        for lang, lines in wrong.items():
            for x in lines:
                self.assertTrue(check.check_text(x, facts, lang), x)
        self.assertEqual(check.check_text('留中没有问题。', facts, 'zh', '为什么不留中呢'), [])      # 玩家自己提过的牌可以复述

    def test_服务商不吐字时也能马上停(self):
        """连着但一直不来下一个字：点停止要立刻放开，连接也要真的断掉（Windows 上只 shutdown 或 close 都断不了）"""
        hold = threading.Event()
        self.addCleanup(hold.set)
        with socket.create_server(('127.0.0.1', 0)) as srv:
            def serve():
                c, _ = srv.accept()
                with c:
                    c.recv(65536)
                    c.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\ndata: {"choices":[{"delta":{"content":"x"}}]}\n\n')
                    hold.wait(20)
            threading.Thread(target=serve, daemon=True).start()
            stop, got, resp, end = threading.Event(), threading.Event(), [], []

            def ask():
                try:
                    llm.chat({'base_url': f'http://127.0.0.1:{srv.getsockname()[1]}', 'key': '', 'model': 'm', 'extra': {}}, [{'role': 'user', 'content': 'hi'}], 4000,
                             lambda *a: got.set(), stop.is_set, lambda r: resp.append(r))
                except llm.Cancelled:
                    end.append('停了')
            t = threading.Thread(target=ask, daemon=True)
            t.start()
            self.assertTrue(got.wait(10))
            time.sleep(.2)                                 # 等它进入下一次读取
            stop.set()
            at = time.perf_counter()
            llm.abort_response(resp[0])
            self.assertLess(time.perf_counter() - at, 1)
            t.join(3)
            self.assertEqual(end, ['停了'])

    def test_思考很长时不越来越慢(self):
        """每来几个字就把全文重新整理一遍，几万字的思考会占满一个 CPU。改成隔一会儿更新一次，内容和字数估算不变"""
        parts = [('想' if i % 3 else 'ab ') for i in range(30000)]

        class _Long:
            headers = type('H', (), {'get_content_type': lambda s: 'text/event-stream'})()

            def __init__(self, broken=False):
                self.broken = broken

            def __iter__(self):
                for x in parts:
                    yield ('data: ' + json.dumps({'choices': [{'delta': {'reasoning_content': x}}]}) + '\n').encode()
                if self.broken:
                    raise ConnectionResetError
                yield b'data: {"choices":[{"delta":{"content":"OK"},"finish_reason":"stop"}]}\n'

            def __enter__(self): return self
            def __exit__(self, *a): pass
        cfg, ask, whole = {'base_url': 'http://127.0.0.1/v1', 'model': 'm', 'key': '', 'extra': {}}, [{'role': 'user', 'content': 'hi'}], ''.join(parts)
        shown, t = [], time.perf_counter()
        with mock.patch.object(llm, '_open', return_value=_Long()):
            r = llm.chat(cfg, ask, 10**6, lambda text, thinking: shown.append((text, thinking)))
        self.assertLessEqual(len(shown), (time.perf_counter() - t) / llm.SHOW_EVERY + 3)
        self.assertEqual((r['text'], r['thinking'], shown[-1]), ('OK', whole, ('OK', whole)))
        self.assertEqual(r['tokens'], llm.estimate('hi') + llm.estimate(whole + 'OK'))
        shown.clear()
        with mock.patch.object(llm, '_open', return_value=_Long(True)), self.assertRaises(llm.LLMError):
            llm.chat(cfg, ask, 10**6, lambda text, thinking: shown.append(thinking))
        self.assertEqual(shown[-1], whole)                                       # 中途断开，收到的也都留在过程记录里
        with mock.patch.object(llm, '_open', return_value=_Long()):
            r = llm.chat(cfg, ask, 5000)
        self.assertEqual(r['finish'], 'budget')
        self.assertLessEqual(abs(r['tokens'] - 5000), 3)

    def test_空SSE心跳不中断(self):
        class _FakeResp:
            headers = type('H', (), {'get_content_type': lambda s: 'text/event-stream'})()
            def __iter__(self):
                yield b'data:\n'
                yield b'\n'
                yield b'data: {"choices":[{"delta":{"content":"OK"},"finish_reason":"stop"}]}\n'
                yield b'data: [DONE]\n'
            def __enter__(self): return self
            def __exit__(self, *a): pass
        with mock.patch.object(llm, '_open', return_value=_FakeResp()):
            r = llm.chat({'base_url': 'http://127.0.0.1/v1', 'model': 'm', 'key': '', 'extra': {}}, [{'role': 'user', 'content': 'hi'}], 4000)
        self.assertEqual(r['text'], 'OK')


if __name__ == '__main__':
    unittest.main()
