"""天凤牌谱的测试。python -m unittest app.tests.test_tenhou

真实的天凤牌谱不许再分发，所以仓库里没有。这里把 AI 自我对局按天凤的两种写法编码（Encoder），转回来应当和原来一样。
"""
import gzip
import http.client
import io
import json
import os
import re
import subprocess
import tempfile
import threading
import unittest
import urllib.error
from unittest import mock
from urllib.parse import quote

from app import i18n, service, tenhou
from app.server import make_server
from app.service import UserError
from app.tests.test_app import read

LINK = 'https://tenhou.net/0/?log=2026010203gm-0029-0000-0123abcd&tw=2'
SELFPLAY = os.path.join(service.PROTO, 'tests', 'data', 'selfplay.jsonl')
tiles = lambda s: re.findall(r'\d[mpsz]', s)
kind = lambda t: 'mpsz'.index(t[1]) * 9 + (int(t[0]) or 5) - 1


class Encoder:
    """紧凑格式的一局 → 天凤的写法。和 tenhou.py 各写各的，编码方式按公开资料"""
    def __init__(self, text, players, red=True, skip=True):
        head, *self.tokens = text.split(' ')
        wind, dealer, honba, kyotaku, scores, mark, *hands = head[1:].split('|')
        self.n, self.red, self.dealer = players, red, int(dealer)
        self.seed, self.scores = [int(wind) * (4 if skip or players == 4 else 3) + self.dealer, int(honba), int(kyotaku)], [int(x) for x in scores.split(',')]
        self.used, self.marks, self.pons = set(), [mark], {}
        self.mark_id = self.new(mark)
        self.hands = [[(t, self.new(t)) for t in tiles(h)] for h in hands]
        first = self.hands[self.dealer].pop()
        self.deal = [list(h) for h in self.hands]
        self.xml, self.takes, self.drops = [], [[] for _ in range(players)], [[] for _ in range(players)]
        self.last, self.result = None, None
        self.take(self.dealer, *first)

    def new(self, t):
        k = kind(t)
        ids = [4 * k] if t[0] == '0' else [i for i in range(4 * k, 4 * k + 4) if not (self.red and i in (16, 52, 88))]
        i = next(i for i in ids if i not in self.used)
        self.used.add(i)
        return i

    def out(self, s, t):
        """从手里拿出一张"""
        at = next(i for i, x in enumerate(self.hands[s]) if x[0] == t)
        return self.hands[s].pop(at)[1]

    @staticmethod
    def code(t):
        return 51 + 'mps'.index(t[1]) if t[0] == '0' else 10 * ('mpsz'.index(t[1]) + 1) + int(t[0])

    def take(self, s, t, i):
        self.hands[s].append((t, i))
        self.xml.append(f'<{"TUVW"[s]}{i}/>')
        self.takes[s].append(self.code(t))

    def dora(self, marks):
        for t in marks[len(self.marks):]:
            self.xml.append(f'<DORA hai="{self.new(t)}" />')
            self.marks.append(t)

    def run(self, ura=''):
        for n, raw in enumerate(self.tokens):
            m = re.search(r'd((?:\d[mpsz])+)$', raw) if raw[0] in 'TDGB' else None
            marks, x = tiles(m[1]) if m else [], raw[:m.start()] if m else raw
            s = int(x[1]) if x[0] in 'TDCGB' else 0
            if x[0] == 'T':
                self.dora(marks)
                self.take(s, x[2:4], self.new(x[2:4]))
            elif x[0] == 'D':
                riichi, own, t = '*' in x, '_' in x, x[2:4]
                if riichi:
                    self.xml.append(f'<REACH who="{s}" step="1"/>')
                self.dora(marks)                                       # 天凤的明杠：打牌的同时翻，写在打牌前面
                i = self.hands[s].pop()[1] if own else self.out(s, t)
                self.last = s, t, i
                self.xml.append(f'<{"DEFG"[s]}{i}/>')
                self.drops[s].append(f'r{60 if own else self.code(t)}' if riichi else 60 if own else self.code(t))
                if riichi and self.tokens[n + 1:n + 2] and self.tokens[n + 1][0] != 'H':
                    self.scores[s] -= 1000
                    self.xml.append(f'<REACH who="{s}" ten="" step="2"/>')
            elif x[0] == 'C':
                self.call(s, *x[1:].split(':')[1:])
            elif x[0] == 'G':
                self.kan(s, *x[1:].split(':')[1:])
                self.dora(marks)
            elif x[0] == 'B':
                i = self.hands[s].pop()[1] if '_' in x else self.out(s, '4z')
                self.last = s, '4z', i
                self.xml.append(f'<N who="{s}" m="{i << 8 | 32}" />')
                self.drops[s].append('f44')
                self.dora(marks)
            else:
                self.end(x, ura)
        return self

    def call(self, s, ty, ts, fr):
        at = next(i for i, x in enumerate(fr) if int(x) != s)
        own = [x for i, x in enumerate(tiles(ts)) if i != at]
        who, t, i = self.last
        ids = [self.out(s, x) for x in own]
        rel, code = (who - s) % 4, [str(self.code(x)) for x in own]
        if ty == '0':
            three = sorted([*ids, i])
            k = min(x // 4 for x in three)
            m = (k // 9 * 7 + k % 9) * 3 + three.index(i) << 10 | 4 | rel
            for n, y in enumerate(three):
                m |= (y & 3) << 3 + 2 * n
        elif ty == '1':
            left = next(y for y in range(i // 4 * 4, i // 4 * 4 + 4) if y not in (*ids, i))
            m = (i // 4 * 3 + sorted([*ids, i]).index(i)) << 9 | (left & 3) << 5 | 8 | rel
            self.pons[s, i // 4] = m, [*code], 3 - rel
        else:
            m = i << 8 | rel
        self.xml.append(f'<N who="{s}" m="{m}" />')
        at = 0 if ty == '0' else 3 - rel if ty == '1' or rel > 1 else 3
        code.insert(at, 'cpm'[int(ty)] + str(self.code(t)))
        self.takes[s].append(''.join(code))
        if ty == '2':
            self.drops[s].append(0)

    def kan(self, s, ty, ts):
        t = tiles(ts)[0]
        k = kind(t)
        if ty == '3':
            four = [self.hands[s].pop(next(i for i, x in enumerate(self.hands[s]) if kind(x[0]) == k)) for _ in range(4)]
            self.xml.append(f'<N who="{s}" m="{four[0][1] // 4 * 4 << 8}" />')
            c = [str(self.code(x)) for x, _ in sorted(four, reverse=True)]
            self.drops[s].append(''.join(c[:3]) + 'a' + c[3])
        else:
            i = self.out(s, t)
            m, code, at = self.pons[s, k]
            self.xml.append(f'<N who="{s}" m="{m & ~(3 << 5) & ~8 | (i & 3) << 5 | 16}" />')
            plain = [*code, str(self.code(self.pon_tile(s, k)))]
            plain.insert(at, 'k' + str(self.code(t)))
            self.drops[s].append(''.join(plain))
            self.last = s, t, i

    def pon_tile(self, s, k):
        x = next(x for x in self.takes[s] if isinstance(x, str) and 'p' in x and kind_of(x) == k)
        c = int(re.search(r'p(\d\d)', x)[1])
        return tenhou._code(c)

    def end(self, x, ura):
        pad = lambda xs: [*xs, *[0] * (4 - len(xs))]
        sc = lambda delta: ','.join(f'{a // 100},{b // 100}' for a, b in zip(pad(self.scores), pad(delta)))
        if x[0] == 'H':
            delta, rest = x[1:].split('>')
            delta, wins = [int(y) for y in delta.split(',')], rest.split('=')[1].split('&')
            self.result = ['和了']
            for n, w in enumerate(wins):
                s, own, t, d = int(w[1]), w[2] == 'z', w[3:], delta if n == 0 else [0] * self.n
                i = self.hands[s][-1][1] if own else self.last[2]
                who = s if own else self.last[0]
                marks = f'doraHaiUra="{",".join(str(4 * kind(y) + 3 if y[0] != "0" else 4 * kind(y)) for y in tiles(ura))}" ' if ura else ''
                self.xml.append(f'<AGARI ba="0,0" machi="{i}" {marks}who="{s}" fromWho="{who}" sc="{sc(d)}" />')
                self.result += [d, [s, who, s, '满贯']]
                self.scores = [a + b for a, b in zip(self.scores, d)]
        elif x[0] == 'L':
            why, s = x[1:].split('@')
            name = [*zip(tenhou.ABORT, ('九種九牌', '四風連打', '四槓散了', '四家立直', '三家和了'))][int(why) - 1]
            self.xml.append(f'<RYUUKYOKU type="{name[0]}" ba="0,0" sc="{sc([0] * self.n)}" hai{s}="1,2" />')
            self.result = [name[1]]
        else:
            delta = [int(y) for y in x[1:].split(',') if y] or [0] * self.n
            self.xml.append(f'<RYUUKYOKU ba="0,0" sc="{sc(delta)}" />')
            self.result = ['流局', delta]

    def init(self):
        hai = ' '.join(f'hai{s}="{",".join(str(i) for _, i in (self.deal[s] if s < self.n else []))}"' for s in range(4))
        ten = ','.join(str(x // 100) for x in [*self.start, *[0] * (4 - self.n)])
        return f'<INIT seed="{self.seed[0]},{self.seed[1]},{self.seed[2]},3,4,{self.mark_id}" ten="{ten}" oya="{self.dealer}" {hai}/>'


def kind_of(call):
    return kind(tenhou._code(int(re.search(r'[a-z](\d\d)', call)[1])))


def encode(j, players, red=True, skip=True):
    """整份牌谱 → (mjlog, tenhou.net/6 的 JSON)"""
    xml, log = [], []
    for n, r in enumerate(j['rounds']):
        e = Encoder(r, players, red, skip)
        e.start = [*e.scores]
        ura = (j.get('ura') or [''] * len(j['rounds']))[n]
        e.run(ura)
        xml += [e.init(), *e.xml]
        seats = [x for s in range(players) for x in ([e.code(t) for t, _ in e.deal[s]], e.takes[s], e.drops[s])]
        log.append([e.seed, [*e.start, *[0] * (4 - players)], [e.code(t) for t in e.marks], [e.code(t) for t in tiles(ura)], *seats, *([[], [], []] if players == 3 else []), *([e.result] if e.result else [])])
    names = ' '.join(f'n{i}="{quote(x)}"' for i, x in enumerate([*j['names'], ''][:4]))
    kind_ = 1 | (0 if red else 2) | 8 | (16 if players == 3 else 0)
    head = f'<mjloggm ver="2.3"><SHUFFLE seed="x" ref=""/><GO type="{kind_}" lobby="0"/><UN {names} dan="1,1,1,1"/><TAIKYOKU oya="0"/>'
    return head + ''.join(xml) + '</mjloggm>', json.dumps({'title': ['', ''], 'name': [*j['names'], ''][:4], 'rule': {'disp': '般南喰赤', 'aka': 1}, 'log': log}, ensure_ascii=False)


def same(text):
    """只差写法的地方统一：副露里自己拿出来的几张不分先后；暗杠只写一张"""
    def one(x):
        if x[0] == 'C':
            s, ty, ts, fr = x[1:].split(':')
            t, at = tiles(ts), next(i for i, y in enumerate(fr) if y != s)
            return f'C{s}:{ty}:{"".join(sorted(y for i, y in enumerate(t) if i != at))}>{t[at]}:{fr[at]}'
        if x[0] == 'B':
            return x.replace('_', '')                                  # 手里本来有北、又摸到北时，JSON 分不出拔的是哪一张
        m = re.fullmatch(r'(G\d:3:)((?:\d[mpsz])+?)(d.*)?', x)
        return m[1] + tenhou._plain(tiles(m[2])[0]) + (m[3] or '') if m else x
    out, shown = [], ''
    for x in map(one, text.split(' ')):
        m = re.search(r'd(?:\d[mpsz])+$', x) if x[0] in 'TDGB' else None
        if m and m[0] == shown:                                        # 雀魂翻过以后每一步都重复写一遍指示牌
            x = x[:m.start()]
        shown = m[0] if m else shown
        out.append(x)
    return ' '.join(out)


def selfplay(limit):
    """AI 自我对局 → 紧凑格式，有杠的局优先。没有局结果"""
    js = '''const {enc}=require('./prototype/tests/encode'),fs=require('fs'),o=[];for(const l of fs.readFileSync(process.argv[1],'utf8').split('\\n').filter(x=>x))for(const r of JSON.parse(l).log)o.push(enc(r.filter(e=>!e.hule&&!e.pingju)));console.log(JSON.stringify(o))'''
    r = subprocess.run([os.environ.get('NAZEKIRU_NODE', 'node'), '-e', js, SELFPLAY], cwd=service.ROOT, capture_output=True, encoding='utf-8', check=True)
    x = json.loads(r.stdout)
    return sorted(x, key=lambda t: -len(re.findall(r' (?:G|C\d:2)', t)))[:limit]


def demo(path):
    """自带的示例牌谱。加杠的指示牌改成打牌时才翻：天凤是这样，JSON 里又没有写先后"""
    j = json.loads(read(path))
    return {**j, 'rounds': [re.sub(r'( G\d:2:\d[mpsz] T\d\d[mpsz])d(?:\d[mpsz])+', r'\1', r) for r in j['rounds']]}


class 转换(unittest.TestCase):
    def check(self, j, players, **kw):
        xml, js = encode(j, players, **kw)
        for text in (xml, js):
            self.assertTrue(tenhou.looks_like(text))
            got = json.loads(tenhou.convert(text))
            self.assertEqual((got['format'], got['names'], got['site']), (j['format'], j['names'], 'tenhou'))
            self.assertEqual(got['mode'], 12 if players == 3 else 2)
            for n, (a, b) in enumerate(zip(j['rounds'], got['rounds'], strict=True)):
                self.assertEqual(same(a), same(b), f'{text[:9]} 第 {n + 1} 局')
            self.assertEqual([len(tiles(x)) for x in got['ura']], [len(tiles(x)) for x in j.get('ura') or got['ura']])
        return xml, js

    def test_四人示例(self):
        self.check(demo(service.DEMO), 4)

    def test_三人示例(self):
        j = demo(service.DEMO_3P)
        self.check(j, 3)
        self.check(j, 3, skip=False)                                   # 三人的局数编号有两种

    def test_自我对局_各种鸣牌和杠(self):
        rounds = selfplay(300)
        self.assertGreater(sum(' G' in r or bool(re.search(r' C\d:2', r)) for r in rounds), 20)
        self.check({'format': 'majsoul-compact-1', 'names': ['A', 'B', 'C', 'D'], 'rounds': rounds}, 4)

    def test_没有赤牌的房间(self):
        plain = [re.sub(r'0([mps])', r'5\1', r) for r in selfplay(60)]
        xml, js = self.check({'format': 'majsoul-compact-1', 'names': ['A', 'B', 'C', 'D'], 'rounds': plain}, 4, red=False)
        for text in (xml, js):
            self.assertNotRegex(tenhou.convert(text), r'0[mps]')

    def test_副露编码(self):
        """不靠上面的编码器：两个手算过的副露"""
        r = mock.Mock()
        name = lambda i: i
        tenhou._xml_call(r, 0, 51786, name, None)                      # 从对面碰中
        r.call.assert_called_with(0, [132, 133], 135)
        tenhou._xml_call(r, 1, 57 << 8 | 32, name, 57)
        r.kita.assert_called_with(1, True)

    def test_JSON里的食断规则(self):
        """天凤自己的写法里没有“喰”就是不许食断；别的工具转出来的不这么写，不能当作不许"""
        j = json.loads(encode(demo(service.DEMO), 4)[1])
        for disp, ok in (('般南喰赤', True), ('鳳東喰赤速', True), ('般南赤', False), ('般東', False), ('三特南赤', False), ('玉の間南', True), ('雀魂 四人南', True), ('', True)):
            with self.subTest(disp):
                got = json.loads(tenhou.convert(json.dumps({**j, 'rule': {'disp': disp}})))
                self.assertEqual(got.get('kuitan', True), ok)

    def test_没有双倍役满(self):
        """天和加四暗刻单骑：雀魂算三倍役满，天凤算两倍"""
        r = 'N0|0|0|0|25000,25000,25000,25000|9s|1m1m1m2p2p2p3s3s3s4s4s4s5z5z|1m2m3m4m6m7m8m9m1p3p4p5p6p|7p8p9p1s2s5s6s7s8s1z2z3z4z|1p3p4p6p7p8p9p1s2s5s6s7s8s {}'
        for site, times in (({}, 3), ({'site': 'tenhou'}, 2)):
            pay = 16000 * times
            text = r.format(f'H{3 * pay},-{pay},-{pay},-{pay}>{25000 + 3 * pay},{25000 - pay},{25000 - pay},{25000 - pay}=s0z5z')
            with self.subTest(site):
                js = "const m=require('./prototype/lib/majsoul'),{replay}=require('./prototype/lib/replay'),fs=require('fs');const G=m.load(process.argv[1]);console.log(JSON.stringify(replay(G.rounds[0],0).end.win[0].score))"
                with tempfile.TemporaryDirectory() as tmp:
                    p = os.path.join(tmp, 'a.json')
                    with open(p, 'w', encoding='utf-8') as h:
                        json.dump({'format': 'majsoul-compact-1', 'names': [''] * 4, 'rounds': [text], **site}, h)
                    s = json.loads(subprocess.run([os.environ.get('NAZEKIRU_NODE', 'node'), '-e', js, p], cwd=service.ROOT, capture_output=True, encoding='utf-8', check=True).stdout)
                self.assertIsNotNone(s)
                self.assertEqual(s['points'], 3 * pay)


class 转换后复盘(unittest.TestCase):
    """要用引擎，GitHub 上的自动测试不跑这一组"""
    def test_转换后的牌谱各家视角都合法_结果和原来一样(self):
        run = service.load()
        with tempfile.TemporaryDirectory() as tmp:
            f = lambda n: os.path.join(tmp, n)
            for path, players in ((service.DEMO, 4), (service.DEMO_3P, 3)):
                j, got = demo(path), []
                for text in (json.dumps(j), *map(tenhou.convert, encode(j, players))):
                    with open(f('r.json'), 'w', encoding='utf-8') as h:
                        h.write(text)
                    run.node('prep', f('r.json'), 1, f('p.json'))
                    run.node('replay', f('p.json'), f('q.json'))
                    p, q = run.loadj(f('p.json')), run.loadj(f('q.json'))
                    got.append((p['rounds'], q))
                self.assertEqual(json.dumps(got[1]), json.dumps(got[2]))
                for a, b in zip(got[0][1], got[1][1], strict=True):
                    self.assertEqual((a['steps'], a['end']['scores'], a['end']['delta']), (b['steps'], b['end']['scores'], b['end']['delta']))
                    self.assertEqual([w['score'] is None for w in a['end'].get('win', [])], [w['score'] is None for w in b['end'].get('win', [])])


class 读不出来时(unittest.TestCase):
    def test_说清楚原因(self):
        xml, js = encode(json.loads(read(service.DEMO)), 4)
        j = json.loads(js)
        j['log'][1][5] = j['log'][1][5][:-2]
        for text in (xml.replace('hai1="', 'hai9="', 2), json.dumps(j), '<mjloggm ver="2.3"></mjloggm>', '{"log":[]}', '{"log":[[1]]}', '{"log":[7]}'):
            with self.subTest(text[:40]), self.assertRaises(UserError) as c:
                service.readable(text)
            self.assertRegex(c.exception.args[0], '第 [12] 局读不出来|没有对局内容')
            self.assertNotRegex(i18n.render(c.exception.args[0], 'en'), '[一-鿿]')

    def test_别的内容不当成天凤牌谱(self):
        for text in ('', 'abc', '[]', '{}', read(service.DEMO), LINK):
            self.assertFalse(tenhou.looks_like(text))


class 链接(unittest.TestCase):
    def reply(self, body):
        """假的天凤：记下请求，回 body"""
        r = mock.MagicMock()
        r.__enter__.return_value = io.BytesIO(body)
        o = mock.Mock()
        o.open.return_value = r
        return mock.patch('app.net.opener', return_value=o), o

    def test_只发编号(self):
        xml, _ = encode(json.loads(read(service.DEMO)), 4)
        for body in (xml.encode(), gzip.compress(xml.encode())):
            p, o = self.reply(body)
            with p:
                self.assertEqual(tenhou.fetch(LINK), xml)
            req = o.open.call_args[0][0]
            self.assertEqual((o.open.call_count, req.full_url, req.header_items()), (1, 'https://tenhou.net/0/log/?2026010203gm-0029-0000-0123abcd', [('User-agent', 'WhyDiscard')]))
        self.assertEqual([tenhou.viewpoint(LINK), tenhou.viewpoint(LINK[:-5]), tenhou.viewpoint(LINK[:-1] + '9')], [2, None, None])

    def test_取不到时说清楚(self):
        for bad in ('', 'https://example.com/', 'https://tenhou.net/0/?log=abc'):
            with mock.patch('app.net.opener') as o, self.assertRaises(UserError) as c:
                service.readable(bad, True)
            self.assertIn('不是天凤牌谱的链接', c.exception.args[0])
            o.assert_not_called()
        for error, said in ((urllib.error.HTTPError('', 404, '', {}, io.BytesIO()), '404'), (OSError(), '连不上天凤'), (TimeoutError(), '连不上天凤')):
            p, o = self.reply(b'')
            o.open.side_effect = error
            with p, self.assertRaises(UserError) as c:
                service.readable(LINK, True)
            self.assertIn(said, c.exception.args[0])
        def cut(n):                        # 传到一半断开。分块传输的抛 IncompleteRead；写明长度的 read(n) 不报错，要自己看还差多少
            raise http.client.IncompleteRead(b'<mjloggm')
        for read, left in ((cut, None), (lambda n: b'<mjloggm ver="2.3"><SHUFFLE', 900)):
            p, o = self.reply(b'')
            o.open.return_value.__enter__.return_value = mock.Mock(read=read, length=left)
            with p, self.assertRaises(UserError) as c:
                service.readable(LINK, True)
            self.assertIn('连不上天凤', c.exception.args[0])
        for body in (b'', b'<html>not found</html>', b'\x1f\x8bbroken', b'<mjloggm' + b' ' * (tenhou.MAX_LOG + 1)):
            p, _ = self.reply(body)
            with p, self.assertRaises(UserError) as c:
                service.readable(LINK, True)
            self.assertIn('没有给出这份牌谱', c.exception.args[0])


class 接口(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = make_server(0)
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown()
        cls.s.server_close()

    def inspect(self, body):
        c = http.client.HTTPConnection('127.0.0.1', self.s.server_address[1], timeout=60)
        self.addCleanup(c.close)
        c.request('POST', '/api/inspect', json.dumps(body), {'Content-Type': 'application/json'})
        r = c.getresponse()
        return r.status, json.loads(r.read())

    def test_给出转换好的牌谱和链接里的座位(self):
        text4 = read(service.DEMO)
        xml, js = encode(json.loads(text4), 4)
        for text in (xml, js):
            code, x = self.inspect({'text': text})
            self.assertEqual((code, x['rounds'], x['names'], 'seat' in x), (200, 9, json.loads(text4)['names'], False))
            self.assertEqual(self.inspect({'text': x['record']})[1].get('record'), None)       # 转换好的再给一次，不会再转
        with mock.patch('app.tenhou.fetch', return_value=xml):
            code, x = self.inspect({'link': LINK})
        self.assertEqual((code, x['seat'], x['rounds']), (200, 2, 9))
        self.assertNotIn('record', self.inspect({'text': text4})[1])
        self.assertNotIn('record', self.inspect({'demo': '4p'})[1])
        self.assertEqual(self.inspect({'link': 'https://example.com'})[0], 400)


if __name__ == '__main__':
    unittest.main()
