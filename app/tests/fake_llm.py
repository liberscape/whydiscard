"""模拟的 LLM 服务（兼容 OpenAI 格式），供测试和调界面用，不连网、不花钱。

单独运行 python -m app.tests.fake_llm 会在 8399 端口开一个按固定套路回答的服务：
接口地址填 http://127.0.0.1:8399/v1，模型名随便填。它只是剧本，不代表真实 LLM 的水平。
"""
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import prompts
from app.i18n import LANGS, lookup


class FakeLLM:
    """replies 里每项对应一次请求：字符串、dict（见 _send）或 函数(messages) -> 前两者"""

    def __init__(self, replies, port=0, delay=0):
        self.replies, self.requests, self.delay = replies, [], delay
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                outer.requests.append({'path': self.path, 'auth': self.headers.get('Authorization'), 'body': body})
                r = outer.replies(body['messages']) if callable(outer.replies) else outer.replies.pop(0)
                r = r(body['messages']) if callable(r) else r
                outer._send(self, body, {'text': r} if isinstance(r, str) else r)

        self.server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}/v1'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def _send(self, h, body, r):
        if r.get('status', 200) != 200 or not r.get('stream', True):
            data = json.dumps(r['body'] if 'body' in r else {'model': 'fake', 'choices': [{'message': {'content': r['text']}, 'finish_reason': 'stop'}]}, ensure_ascii=False).encode()
            h.send_response(r.get('status', 200))
            h.send_header('Content-Type', 'application/json')
            for k, v in r.get('headers', {}).items():
                h.send_header(k, v)
            h.send_header('Content-Length', str(len(data)))
            h.end_headers()
            return h.wfile.write(data)
        if r.get('cut'):                       # 发到一半正常断开：分块传输没有写结束，对方读到的是 IncompleteRead
            h.protocol_version = 'HTTP/1.1'
            h.send_response(200)
            h.send_header('Content-Type', 'text/event-stream')
            h.send_header('Transfer-Encoding', 'chunked')
            h.end_headers()
            data = b'data: ' + json.dumps({'choices': [{'delta': {'content': r['text']}}]}, ensure_ascii=False).encode() + b'\n\n'
            h.wfile.write(b'%x\r\n%s\r\n' % (len(data), data) + b'400\r\ndata: {')
            h.close_connection = True
            return None
        if r.get('garbage'):                   # 回的不是 HTTP
            h.wfile.write(b'hello\r\n\r\n')
            return None
        h.send_response(200)
        h.send_header('Content-Type', 'text/event-stream')
        h.end_headers()
        parts = [('reasoning_content', r.get('thinking', '')), ('content', r['text'])]
        try:
            for key, text in parts:
                for i in range(0, len(text), 12):
                    time.sleep(r.get('delay', self.delay))
                    self._event(h, {'model': 'fake', 'choices': [{'delta': {key: text[i:i + 12]}}]})
            self._event(h, {'model': 'fake', 'choices': [{'delta': {}, 'finish_reason': r.get('finish', 'stop')}]})
            if r.get('usage', 100):
                self._event(h, {'choices': [], 'usage': {'total_tokens': r.get('usage', 100)}})
            h.wfile.write(b'data: [DONE]\n\n')
        except OSError:
            pass                               # 对方中途断开

    @staticmethod
    def _event(h, j):
        h.wfile.write(b'data: ' + json.dumps(j, ensure_ascii=False).encode() + b'\n\n')
        h.wfile.flush()


SAY = {
    'zh': ('{x}之后，评分差从 {a} 变成 {b}，{how}', '变化明显', '影响不明显', '。', '真正影响大的是{x}。', '没有找到明确原因。', '这张牌的放铳率是 37.5%。', '（剧本）', '数字必须来自事实，先逐项对照检验结果。'),
    'en': ('{x}: the rating gap goes from {a} to {b}, {how}', 'a clear change', 'no clear effect', '. ', 'What really matters is {x}.', 'No clear reason was found.', 'The deal-in rate of this tile is 37.5%.', '(scripted)', 'Every number must come from the facts.'),
    'ja': ('{x}と、評価差は {a} から {b} になり、{how}', '変化は明確です', 'はっきりした影響はありません', '。', '本当に影響が大きいのは{x}です。', '明確な理由は見つかりませんでした。', 'この牌の放銃率は 37.5% です。', '（台本）', '数値は事実から引用する。'),
}


def script(messages):
    """调界面用的剧本：剥离前两个标准要素，再按结果写结论；第一次故意编一个数字，用来看拦截。三种语言都会"""
    if len(messages) == 1:                     # 设置页的“测试连接”
        return 'OK'
    system, user = messages[0]['content'], messages[1]['content']
    lang = next(x for x in LANGS if any(p[x].split('\n')[0] in system for p in (prompts.PLAN, prompts.WRITE)))
    k, words = lambda x: lookup(x, lang), SAY[lang]
    out = lambda x: json.dumps(prompts.local(x, lang), ensure_ascii=False)
    if prompts.PLAN[lang].split('\n')[0] not in system:
        if len(messages) == 2:
            return {'thinking': '…', 'text': out({'结论': '', '起作用的': [], '讲解': words[6]})}
        facts = json.loads(user.split(k('事实：') + '\n', 1)[1])
        verdict = re.search(r'\{"\w+":"(.*?)"', system)[1].split(k(' 或 '))[0]
        table = [x for x in facts.get(k('要素表'), {}).get(k('各项'), []) if x[k('是否明显')]][:2]
        said = words[3].join(words[0].format(x=x[k('改动')], a=x[k('改动前合计')], b=x[k('改动后合计')], how=words[1] if x[k('是否明显')] else words[2]) for x in facts[k('检验结果')]) + words[3]
        said += words[4].format(x=k('、').join(x[k('要素')] for x in table)) if table else words[5]
        return {'thinking': words[8], 'text': out({'结论': verdict, '起作用的': [x[k('要素')] for x in table], '讲解': said})}
    facts = json.JSONDecoder().raw_decode(user.split(k('局面：') + '\n', 1)[1])[0]
    can = facts[k('可以剥离的标准要素')]
    names = [n for n in (k('点数状况'), k('接近终局')) if n in can] or can[:2]
    plan = {'类型': '理由', '理解': words[7], '没法检验的部分': '', '检验': [
        {'想弄清': n, '改动': [{'op': 'strip', 'names': [n]}], '理由成立时': 'B', '预测': {'方向': 'B', '大小': '中'}} for n in names]}
    return {'thinking': words[8], 'text': '```json\n' + out(plan) + '\n```'}


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    s = FakeLLM(script, 8399, .05)
    print('模拟 LLM：', s.url, flush=True)
    threading.Event().wait()
