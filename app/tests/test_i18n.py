"""三语测试：有没有漏译、三种语言的流程和结论检查。python -m unittest app.tests.test_i18n"""
import ast
import glob
import http.client
import json
import os
import re
import threading
import time
import unittest

from app import check, i18n, llm, prompts, service
from app.i18n import CATALOG, T, from_engine, join, lookup, render
from app.server import analyses, make_server
from app.tests.fake_llm import FakeLLM, script
from app.tests.test_explain import KEY, Base, plan, say, strip

APP = os.path.join(service.ROOT, 'app')
HAN = re.compile('[一-鿿]')
KANA_HAN = re.compile('[\u3040-ヿ一-鿿]')


def read(p):
    with open(p, encoding='utf-8') as h:
        return h.read()


PY = {os.path.basename(p): read(p) for p in glob.glob(os.path.join(APP, '*.py'))}
JS = {os.path.basename(p): read(p) for p in sorted(glob.glob(os.path.join(APP, 'web', '*.js')))}
SCORE = read(os.path.join(service.ROOT, 'prototype', 'lib', 'score.js'))
SANMA = read(os.path.join(service.ROOT, 'prototype', 'lib', 'sanma.js'))
ENGINE_PY = {os.path.basename(p): read(p) for p in glob.glob(os.path.join(service.ROOT, 'prototype', 'py', '*.py'))}


def in_catalog(s):
    """能查到译文：对照表里有，或是局名、牌名这类按规则拼的"""
    return s in CATALOG or not HAN.search(s) or not HAN.search(lookup(s, 'en'))


def is_japanese(s):
    """日文编码里没有的字，多半是混进来的简体字"""
    try:
        s.encode('cp932')
        return True
    except UnicodeEncodeError as e:
        return s[e.start:e.end] in '−–—’✓≤≥±'


class 对照表(unittest.TestCase):
    def test_每条都有英日译文且参数一致(self):
        names = lambda s: sorted(set(re.findall(r'\{(\w+)', s)))
        for k, v in CATALOG.items():
            self.assertEqual(len(v), 2, k)
            for x in v:
                self.assertTrue(x.strip() or not k.strip(), k)
                self.assertEqual(names(x), names(k), k)
            self.assertIsNone(KANA_HAN.search(v[0]), k)
            self.assertTrue(is_japanese(v[1]), (k, v[1]))

    def test_提示词三语齐全(self):
        for table in (prompts.DEFAULT, prompts.PLAN, prompts.WRITE):
            self.assertEqual(set(table), set(i18n.LANGS))
            self.assertIsNone(KANA_HAN.search(table['en']))
            self.assertTrue(is_japanese(table['ja']))

    def test_后端的文字都有译文(self):
        found = 0
        for name, text in PY.items():
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) in ('T', 'say', 'join') and node.args:
                    which = node.args[1:] if getattr(node.func, 'id', '') == 'join' else node.args[:1]
                    for c in (c for a in which for c in ([a.body, a.orelse] if isinstance(a, ast.IfExp) else [a])):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str):
                            found += 1
                            with self.subTest(c.value):
                                self.assertTrue(in_catalog(c.value), f'{name}:{node.lineno} 没有译文')
                # 报错必须能翻译
                if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) in ('UserError', 'LLMError', 'Cancelled', 'ValueError') and node.args:
                    self.assertFalse(isinstance(node.args[0], (ast.Constant, ast.JoinedStr)), f'{name}:{node.lineno} 的报错没有包 T()')
        self.assertGreater(found, 100)

    def test_界面的文字都有译文(self):
        for name, text in JS.items():
            code = re.sub(r'(?m)(?<![:\'"])//.*$', '', text)
            for s in re.findall(r"\bT\((?:[^()'`]*\? )?'((?:[^'\\]|\\.)*)'(?!\[)", code) + re.findall(r"\bT\([^()'`]*\? '[^']*' : '((?:[^'\\]|\\.)*)'", code):
                with self.subTest(s):
                    self.assertTrue(in_catalog(s), f'{name} 没有译文')

    def test_役种都有译文(self):
        names = re.findall(r"(?m)^  '?[^\s:']+(?: .)?'?: '([^']+)'", SCORE.split('const NAME = {')[1].split('};')[0]) + re.findall(r"'([^']*(?:满|役满|风[^']*))'", SCORE.split('const named')[1].split('const up')[0])
        self.assertEqual(len(names), 46 + 6)
        for k in (*names, '满贯', '累计役满', '拔北宝牌'):
            with self.subTest(k):
                self.assertIn(k, CATALOG)

    def test_没有用不到的译文(self):
        everything = '\n'.join([*PY.values(), *JS.values(), *ENGINE_PY.values(), SCORE, SANMA])
        for k in CATALOG:
            if not re.fullmatch(r'赤?\{n\}[万饼索]', k):     # 牌名在代码里是拼出来的
                with self.subTest(k):
                    self.assertTrue(re.sub('#.*', '', k) in everything, '对照表里多余')

    def test_推理层和模型说明都有译文(self):
        """prototype/py 里认权重、跑 Mikiri 的报错，和 models.py 里已知 AI 的说明，都由界面按模板翻译"""
        found = 0
        for name, text in ENGINE_PY.items():
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Call) and getattr(node.func, 'id', '') in ('WeightError', 'EngineError') and node.args:
                    self.assertIsInstance(node.args[0], ast.Constant, f'{name}:{node.lineno}')
                    found += 1
                    self.assertIn(node.args[0].value, CATALOG, f'{name}:{node.lineno}')
        self.assertGreater(found, 10)
        from app import models
        for x in [*models.KNOWN.values(), *models.SOURCES]:
            if x.get('note'):
                self.assertIn(x['note'], CATALOG)
            if KANA_HAN.search(x['license']):
                self.assertIn(x['license'], CATALOG)
        for problem in ('不是 Mikiri（Miai）格式的模型', '找不到 Mikiri 引擎：把 Mikiri 的 win-x64.zip（或解压后的文件夹）放进模型文件夹', '不支持这个人数的麻将模型', '找不到三人麻将的引擎 sanma/libriichi.pyd，这一版软件可能不完整'):
            self.assertIn(problem, CATALOG)

    def test_算法层的报错都认得出(self):
        """prototype 抛出的是纯中文，靠 i18n.ENGINE 的模板翻译"""
        for p in glob.glob(os.path.join(service.ROOT, 'prototype', 'lib', '*.js')):
            for s in re.findall(r"throw (?:(?:new )?Error\()?([`'])(.*?)\1(\s*\+)?", read(p)):
                text = re.sub(r'\$\{[^}]*\}', '7', s[1].replace("${REL.join('、')}", '自家、下家、对面、上家')) + ('7' if s[2] else '')
                with self.subTest(s[1]):
                    HAN.search(text) and self.assertIsInstance(from_engine(text), i18n.Msg, f'{os.path.basename(p)}：{s[1]}')
        for t in i18n.ENGINE:
            self.assertIn(t, CATALOG)


class 换语言(unittest.TestCase):
    def test_局名牌名和嵌套(self):
        m = T('{round} 事件{n}', round=T('南3局1本场'), n=5)
        self.assertEqual(m, '南3局1本场 事件5')
        self.assertIsNone(HAN.search(m.to('en')))
        self.assertIn('南3局', m.to('ja'))
        self.assertIsNone(HAN.search(join([T('对面立直'), T('点数状况')]).to('en')))
        e = from_engine('改出来的牌谱不合法：手里没有 7万')
        self.assertIsNone(HAN.search(e.to('en')), e.to('en'))
        self.assertIn('7萬', e.to('ja'))

    def test_单复数(self):
        self.assertNotEqual(T('{n} 局，四家视角都没有矛盾', n=1).to('en').replace('1', ''), T('{n} 局，四家视角都没有矛盾', n=2).to('en').replace('2', ''))

    def test_没见过的语言用中文(self):
        i18n.set_lang('xx')
        self.assertEqual(i18n.lang(), 'zh')

    def test_LLM_的键名和选项三语都能读(self):
        x = {'类型': '理由', '检验': [{'预测': {'方向': '不明显', '大小': '小'}}]}
        for c in i18n.LANGS:
            back = prompts.canon(prompts.local(x, c))
            self.assertEqual(prompts.word(back['类型']), '理由')
            g = back['检验'][0]['预测']
            self.assertEqual((prompts.word(g['方向']), prompts.word(g['大小'])), ('不明显', '小'))


class 结论检查(unittest.TestCase):
    from app.tests.test_explain import 结论检查 as _base
    facts = {**_base.facts, '要素表': {'局面本身': 7.27, '合计': -2.11, '各项': [{**x, '要素': T(x['要素'])} for x in _base.facts['要素表']['各项']]}}
    del _base

    def ok(self, code, *texts):
        for t in texts:
            self.assertEqual(check.check_text(t, self.facts, code), [], t)

    def bad(self, code, *texts):
        for t, why in texts:
            got = check.check_text(t, self.facts, code)
            self.assertTrue(got, f'漏拦：{t}')
            self.assertIn(why, '；'.join(str(render(x, code)) for x in got), t)
            if code == 'en':
                self.assertIsNone(HAN.search(''.join(x.to('en') for x in got)), got)

    def test_英文(self):
        n = {k: lookup(k, 'en') for k in ('点数状况', '对面立直', '上家立直')}
        A, B, C = n['点数状况'], n['对面立直'], n['上家立直']
        self.ok('en', f'{A} has no clear effect; the key is {B} (−5.57) and {C} (−3.54).', 'In South 3-1, turn 10, you discarded 7m, while the AI leans 61% toward White.',
                f'{B} pulls the rating gap down by 5.6, the largest effect.', 'You have 19,100 points and are in 3rd place; after White you still have 33 tiles of ukeire at two shanten.',
                'With 19.1k you are not far behind, but your scores barely matter.', f'Without {B}, the total would be +1.47.', 'You discarded the 7m because two players are in riichi.',
                'The AI prefers White because of the riichi, not because of the scores.', f'{A} did not make the AI change its choice.', 'It comes down to push/fold: two riichi are out.', 'If someone declares double riichi this changes nothing.')
        self.bad('en', ('The deal-in rate is about 12.5%.', '12.5'), (f'{B} adds +5.57.', '+5.57'), (f'{C} (−5.57) matters more.', '5.57'), (f'The key is {A}.', A), ('This is mainly because your scores are low.', A),
                 (f'{A} also counts, and this is the main reason.', A), (f'{A} means you should push.', A), ('The 9m has not appeared.', '9m'), ('The risk is twice as high.', 'twice'), ('It accounts for half of the gap.', 'half'),
                 ('White has a higher expected value.', 'expected value'), ('White is the correct answer.', 'correct answer'), ('After that you are one shanten.', 'one shanten'), ('That leaves 12 tiles.', '12'), ('The gap is −2.5.', '2.5'),
                 ('Together they make −9.11.', '9.11'), ('White has better EV.', 'EV'), ('The effect is 3x larger.', '3'), ('Danger doubles.', 'double'))

    def test_日文(self):
        n = {k: lookup(k, 'ja') for k in ('点数状况', '对面立直', '上家立直')}
        A, B, C = n['点数状况'], n['对面立直'], n['上家立直']
        self.ok('ja', f'{A}にはっきりした影響はなく、決め手は{B}（−5.57）と{C}（−3.54）です。', '南3局1本場の10巡目、あなたは 7萬を切りましたが、AI は 61% で白切りに傾いています。', f'{B}が評価差を 5.6 下げていて、影響が最も大きいです。',
                'あなたは 19100 点で 3 位です。白を切っても受け入れは 33 枚、二向聴です。', '1.91万点は高くありませんが、点数の影響はほとんどありません。', f'{B}だけを除くと合計は +1.47 になります。',
                f'AI が白を選ぶのは{B}のためで、点数とは関係ありません。', f'{A}は AI の選択を変えていません。')
        self.bad('ja', ('放銃率は約 12.5% です。', '12.5'), (f'{B}は +5.57 です。', '+5.57'), (f'{C}（−5.57）のほうが重要です。', '5.57'), (f'決め手は{A}です。', A), ('主に点数で負けているためです。', A),
                 (f'{A}があるので攻めるべきです。', A), ('9萬はまだ見えていません。', '9萬'), ('危険が三割増えます。', '三割'), ('影響は 2 倍です。', '倍'), ('白のほうが期待値が高いです。', '期待値'), ('白切りが正解です。', '正解'),
                 ('切ると一向聴です。', '一向聴'), ('イーシャンテンになります。', 'イーシャンテン'), ('残りは 12 枚です。', '12'), ('評価差は −2.5 です。', '2.5'), ('合わせて −9.11 です。', '9.11'), ('半分は点数で決まります。', '半分'))


class 三语全程(Base):
    """同一份分析，三种语言各问一次；英文请求和回应里不许有汉字，日文里不许有简体字"""
    def test_提问_过程_导出(self):
        s = make_server(0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.addCleanup(lambda: [analyses.popitem()[1].close() for _ in list(analyses)])

        def call(method, path, code, body=None):
            c = http.client.HTTPConnection('127.0.0.1', s.server_address[1], timeout=120)
            c.request(method, f'/api/{path}?lang={code}', None if body is None else json.dumps(body), {'Content-Type': 'application/json'})
            r = c.getresponse()
            text = r.read().decode()
            c.close()
            return json.loads(text)

        def clean(code, text, what):
            if code == 'en':
                m = KANA_HAN.search(text)
                self.assertIsNone(m, f'{what}：{text[max(0, m.start() - 40):m.end() + 40] if m else ""}')
            if code == 'ja':
                for line in text.split('\n'):
                    self.assertTrue(is_japanese(line), f'{what}：{line[:300]}')
        fake = FakeLLM(script)
        self.addCleanup(fake.close)
        o = call('POST', 'analyses', 'zh', {'demo': True, 'seat': 2})
        h = next(h for h in o['hands'] if h['factors'])
        at = {'round': h['round'], 'event': h['event']}
        for code, word in (('en', 'set up'), ('ja', '設定')):
            self.assertIn(word, call('POST', f'analyses/{o["id"]}/ask', code, {**at, 'text': 'x'})['error'])
        llm.save({'base_url': fake.url, 'model': 'fake', 'key': KEY})
        for code in ('en', 'ja', 'zh'):
            for body in ({'text': '', 'mode': 'explain'}, {'text': 'OK?'}):
                fake.requests.clear()
                # 中文的记录会留在“之前问过”里，所以英、日先跑
                analyses[o['id']].answers.clear()
                j = call('POST', f'analyses/{o["id"]}/ask', code, {**at, **body})
                while j['state'] == 'running':
                    time.sleep(.05)
                    j = call('GET', 'jobs/' + j['id'], code)
                self.assertEqual(j['state'], 'done', j['error'])
                a = j['answer']
                self.assertEqual((a['by'], a['blocked']), ('LLM', 1), a)
                for r in fake.requests:
                    clean(code, '\n'.join(m['content'] for m in r['body']['messages']), '发给 LLM 的原文')
                clean(code, '\n'.join([a['text'], a['a'], a['b'], *(t['name'] for t in a['tests'])]), '回答')
                print_answers.append((code, a['text']))
            if code == 'en':
                full = json.dumps(call('GET', f'analyses/{o["id"]}/trace/export', 'en'), ensure_ascii=False)
                clean('en', full, '导出的过程记录')
            if code == 'ja':
                analyses[o['id']].trace[:] = [t for t in analyses[o['id']].trace]
                clean('ja', json.dumps(call('GET', f'analyses/{o["id"]}/trace/export', 'ja'), ensure_ascii=False, indent=1), '导出的过程记录')
        # 切换语言后，已有的记录跟着变；键保持不变，界面靠它判断
        zh, en = (call('GET', f'analyses/{o["id"]}/trace', c)['trace'] for c in ('zh', 'en'))
        self.assertEqual([x['步骤'] for x in zh[:2]], ['读取牌谱并检查是否合法', '载入日麻 AI'])
        self.assertIsNone(HAN.search(en[0]['步骤']))
        self.assertEqual([list(x) for x in zh], [list(x) for x in en])
        # 不合法的改动，报错也要翻译
        d = call('GET', f'analyses/{o["id"]}/hands/{at["round"]}/{at["event"]}', 'zh')
        cases = [{'name': 'x', 'edits': [{'op': 'river', 'who': '左家', 'index': 0, 'to': '1m'}]}, {'name': 'y', 'edits': [{'op': 'strip', 'names': ['没有这项']}]}]
        r = call('POST', f'analyses/{o["id"]}/whatif', 'ja', {**at, 'a': d['actual'], 'b': d['best'] if d['best'] != d['actual'] else d['choices'][1]['act'], 'cases': cases})
        self.assertIsNone(re.search('收到|可以', json.dumps(r, ensure_ascii=False)), r)

    def test_程序代写和中途出错也是对应语言(self):
        from app import explain
        from app.service import Analysis
        a = Analysis(read(service.DEMO), 2)
        self.addCleanup(a.close)
        self.addCleanup(i18n.set_lang, 'zh')
        at = next(iter(a.factors))
        name = a.detail(*at)['table']['strippable'][0]
        for code in ('en', 'ja'):
            i18n.set_lang(code)
            self.fake(plan((strip(lookup(name, code)), 'B')), {'status': 500, 'body': {}})
            j = explain.ask(a, *at, 'x', 'ask')
            while explain.job(j['id']).state == 'running':
                time.sleep(.05)
            ans = render(explain.job(j['id']).answer, code)
            self.assertEqual(ans['by'], '程序')
            text = ans['text'] + ans['warning'] + ans['tests'][0]['name']
            print_answers.append((code, text))
            self.assertTrue(not KANA_HAN.search(text) if code == 'en' else is_japanese(text), text)


print_answers = []


def tearDownModule():
    if os.environ.get('NAZEKIRU_SHOW'):
        for code, t in print_answers:
            print(code, t)


if __name__ == '__main__':
    unittest.main()
