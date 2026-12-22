"""LLM 接口：兼容 OpenAI 格式的聊天接口，标准库实现。

设置存在本机用户目录的 .nazekiru/llm.json，不进项目；key 用 Windows 账号加密后再存（见 local.seal），不写进过程记录。
别的系统没有对应的办法，key 是明文，文件只有自己能读。
"""
import http.client
import ipaddress
import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from . import i18n, local, net, prompts
from .i18n import T
from .service import UserError

TIMEOUT = 180                              # 两次收到数据之间最多等多久（秒）
SHOW_EVERY = .2                          # 边收边显示时，最多每隔几秒更新一次过程记录
LIMITS = {'tests': (1, 10, 4), 'tokens': (4000, 400000, 40000)}     # 下限、上限、默认


def settings_file():
    return local.home() / 'llm.json'


def load():
    raw = local.read_json(settings_file())
    c = {'base_url': '', 'model': '', 'key': '', 'extra': {}, 'prompt': '', **{k: v[2] for k, v in LIMITS.items()}}
    c.update({k: raw[k] for k in c if k in raw})
    if raw.get('key_sealed'):
        c['key'] = local.unseal(raw['key_sealed']) or ''
    return c


def _write(c):
    sealed = local.seal(c['key']) if c['key'] else None
    f = settings_file()
    local.write_json(f, {**{k: v for k, v in c.items() if k != 'key'}, **({'key_sealed': sealed} if sealed else {'key': c['key']})})
    if os.name != 'nt':
        f.chmod(0o600)


def seal_old():
    """以前的版本存的是明文 key：换成加密的。软件启动时做一次"""
    if local.read_json(settings_file()).get('key') and os.name == 'nt':
        try:
            _write(load())
        except OSError:
            pass                           # 写不了就维持原样，设置页会照实说是明文


def _key_state():
    """key 现在怎么存着：sealed 加密、plain 明文、lost 解不开、空是没有"""
    raw = local.read_json(settings_file())
    if raw.get('key_sealed'):
        return 'sealed' if local.unseal(raw['key_sealed']) else 'lost'
    return 'plain' if raw.get('key') else ''


def public():
    """给界面看的设置：只说有没有 key，不给出 key 本身"""
    c = load()
    has_key = bool(c.pop('key'))
    return {**c, 'extra': json.dumps(c['extra'], ensure_ascii=False) if c['extra'] else '', 'has_key': has_key, 'key_state': _key_state(),
            'ready': bool(c['base_url'] and c['model'] and (has_key or _is_local(c['base_url']))),
            'default_prompt': prompts.DEFAULT[i18n.lang()], 'file': str(settings_file()), 'ranges': {k: v[:2] for k, v in LIMITS.items()}}


_TAILSCALE = ipaddress.ip_network('100.64.0.0/10')         # Tailscale 之类把自己的几台电脑连起来用的地址，路上是加密的


def _is_local(url):
    """本机或局域网地址：允许 http，也允许不填 key"""
    host = urlsplit(url).hostname or ''
    if host.endswith(('.local', '.lan')):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return bool(host) and '.' not in host          # localhost，或 http://nas:11434 这样的局域网电脑名：不带点的名字出不了局域网
    return ip.is_private or ip in _TAILSCALE


def save(q):
    c = load()
    url = str(q.get('base_url', c['base_url'])).strip().rstrip('/')
    if url:
        p = urlsplit(url)
        if p.scheme not in ('http', 'https') or not p.hostname:
            raise UserError(T('接口地址要以 https:// 开头，例如 https://服务商的域名/v1'))
        if p.username or p.password or p.query:
            raise UserError(T('接口地址里不要带用户名、密码或参数，key 请填在下面一栏。'))
        if p.scheme == 'http' and not _is_local(url):
            raise UserError(T('这个地址是 http，key 会明文传输。请改用 https。'))
    key = str(q.get('key') or '').strip()
    if key and (not key.isascii() or re.search(r'\s', key)):
        raise UserError(T('key 里有空格、中文或全角字符，请重新复制。'))
    if not key and c['key'] and urlsplit(url).netloc != urlsplit(c['base_url']).netloc:
        c['key'] = ''                      # 换了服务商就不能把旧 key 发给它
    if q.get('clear_key'):
        c['key'] = ''
    c.update(base_url=url, key=key or c['key'], model=str(q.get('model', c['model'])).strip())
    if 'prompt' in q:
        text = str(q['prompt']).strip()
        c['prompt'] = '' if text in prompts.DEFAULT.values() else text
    if 'extra' in q:
        try:
            c['extra'] = json.loads(q['extra']) if str(q['extra']).strip() else {}
            assert isinstance(c['extra'], dict)
        except (ValueError, AssertionError):
            raise UserError(T('额外参数要写成 JSON 对象，例如 {"temperature": 0.3}')) from None
        if set(c['extra']) & {'messages', 'model', 'stream'}:
            raise UserError(T('额外参数不能包含 messages、model、stream。'))
    for k, (low, high, default) in LIMITS.items():
        if k in q:
            try:
                c[k] = min(high, max(low, int(q[k] or default)))
            except (TypeError, ValueError):
                raise UserError(T('次数和 token 上限要填整数。')) from None
    _write(c)
    return public()


class LLMError(UserError):
    pass


class Cancelled(Exception):
    pass


def estimate(text):
    """服务商不返回用量时的粗略估计：汉字约 1 个 token，其余约 3.5 个字符 1 个"""
    return _tokens(*_count(text))


def _count(text):
    """(汉字等宽字符数, 总字数)。边收边累加时用，不必每次从头数"""
    return sum(ord(c) > 0x2E80 for c in text), len(text)


def _tokens(wide, size):
    return int(wide + (size - wide) / 3.5) + 1


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):   # 跟随跳转会把 key 发到别的地址
        return None


def _explain(code, detail):
    hint = {
        400: '服务商不接受这个请求，可能是模型名或额外参数不对', 401: 'key 不对或已失效', 402: '账户余额不足',
        403: '这个 key 没有权限使用该模型', 404: '接口地址或模型名不对（多数服务商的地址以 /v1 结尾）',
        413: '内容太长，超过了这个模型的上限', 429: '请求太频繁，或额度已用完',
    }.get(code) or ('接口地址发生了跳转，请填写跳转后的最终地址' if 300 <= code < 400 else '服务商暂时出错，请稍后再试' if code >= 500 else '服务商拒绝了请求')
    return T('{hint}（HTTP {code}）。{detail}', hint=T(hint), code=code, detail=T('服务商的说明：{text}', text=detail) if detail else '')


def _detail(body):
    try:
        j = json.loads(body)
        e = j.get('error', j)
        text = e.get('message', '') if isinstance(e, dict) else e
    except (ValueError, AttributeError):
        text = '' if body.lstrip().startswith('<') else body
    return str(text).strip()[:300]


def _body(e):
    """出错时服务商给的说明。连它也没收完整就当没有，不能盖过真正的错误"""
    try:
        return e.read(4000).decode('utf-8', 'replace')
    except (OSError, http.client.HTTPException):
        return ''


def _open(cfg, body):
    url = cfg['base_url']
    if not url.endswith('/chat/completions'):
        url += '/chat/completions'
    headers = {'Content-Type': 'application/json', 'Accept': 'text/event-stream', 'User-Agent': 'WhyDiscard'}
    if cfg['key']:
        headers['Authorization'] = 'Bearer ' + cfg['key']
    handlers = [_NoRedirect] + ([urllib.request.ProxyHandler({})] if _is_local(cfg['base_url']) else [])
    req = urllib.request.Request(url, json.dumps(body, ensure_ascii=False).encode(), headers)
    return net.opener(*handlers).open(req, timeout=TIMEOUT)


def _split_think(text):
    """有些服务商把思考写在正文的 <think> 里，拆出来"""
    m = re.match(r'\s*<think>(.*?)(?:</think>|$)', text, re.S)
    return (text[m.end():].strip(), m.group(1).strip()) if m else (text.strip(), '')


def _piece(choice):
    d = choice.get('delta') or choice.get('message') or {}
    content = d.get('content') or ''
    if isinstance(content, list):          # 少数服务商用分段格式
        content = ''.join(x.get('text', '') for x in content if isinstance(x, dict))
    return content, d.get('reasoning_content') or d.get('reasoning') or ''


def abort_response(r):
    """从另一个线程断开正在读的连接，读的那边马上出错结束。
    r.close() 和 sock.close() 都不行：前者要等正在进行的读取（可能要两分钟），后者在有人读时并不真的关"""
    sock = getattr(getattr(getattr(r, 'fp', None), 'raw', None), '_sock', None)
    if sock is None:
        return
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        fd = sock.detach()
        if fd >= 0:
            socket.close(fd)
    except OSError:
        pass


def chat(cfg, messages, budget, progress=lambda text, thinking: None, cancelled=lambda: False, on_open=None):
    """发一次请求，边收边回报。返回 {text, thinking, tokens, estimated, seconds, model, finish}"""
    redact = lambda s: s.replace(cfg['key'], '***') if cfg['key'] else s
    prompt = sum(estimate(m['content']) for m in messages)
    body = {**cfg['extra'], 'model': cfg['model'], 'messages': messages, 'stream': True, 'stream_options': {'include_usage': True}}
    start, usage, finish, model = time.perf_counter(), None, None, cfg['model']
    raws, thinks, wide, size, shown = [], [], 0, 0, None

    def show():
        text, inner = _split_think(''.join(raws))
        progress(text, ''.join(thinks) or inner)
    try:
        try:
            r = _open(cfg, body)
        except urllib.error.HTTPError as e:
            text = _body(e)
            if e.code not in (400, 422) or 'stream_options' not in text:
                raise LLMError(_explain(e.code, redact(_detail(text)))) from None
            del body['stream_options']     # 有的服务商不认识这个参数
            r = _open(cfg, body)
        if on_open:
            on_open(r)
        try:
            with r:
                if 'json' in r.headers.get_content_type():             # 不支持流式，一次给完
                    lines = [b'data: ' + r.read()]
                else:
                    lines = r
                for line in lines:
                    if cancelled():
                        raise Cancelled(T('使用者停止了这次提问'))
                    line = line.strip()
                    if not line.startswith(b'data:'):
                        continue
                    data = line[5:].strip()
                    if not data:                                       # OpenRouter 等中转服务发的空 SSE 心跳
                        continue
                    if data == b'[DONE]':
                        break
                    j = json.loads(data)
                    if j.get('error'):
                        raise LLMError(T('服务商中途报错：{text}', text=redact(_detail(data.decode('utf-8', 'replace')))))
                    usage, model = j.get('usage') or usage, j.get('model') or model
                    for c in (j.get('choices') or [])[:1]:
                        a, b = _piece(c)
                        finish = c.get('finish_reason') or finish
                        if a or b:
                            raws.append(a)
                            thinks.append(b)
                            w, n = _count(a + b)
                            wide, size = wide + w, size + n
                            now = time.perf_counter()
                            if shown is None or now - shown >= SHOW_EVERY:     # 每收到几个字都把全文重新整理一遍，越长越慢
                                shown = now
                                show()
                    if prompt + _tokens(wide, size) > budget:
                        finish = 'budget'
                        break
        finally:
            if raws:                                                   # 中途断开时，过程记录里也要有断开前收到的全部内容
                show()
            if on_open:
                on_open(None)
    except urllib.error.HTTPError as e:
        raise LLMError(_explain(e.code, redact(_detail(_body(e))))) from None
    except (TimeoutError, socket.timeout):
        if cancelled():
            raise Cancelled(T('使用者停止了这次提问')) from None
        raise LLMError(T('等了 {n} 秒没有回应，请稍后再试。', n=TIMEOUT)) from None
    except urllib.error.URLError as e:
        if cancelled():
            raise Cancelled(T('使用者停止了这次提问')) from None
        if isinstance(e.reason, (TimeoutError, socket.timeout)):
            raise LLMError(T('连接超时，请检查网络或代理。')) from None
        raise LLMError(T('连不上 {host}，请检查网络、代理或接口地址。', host=urlsplit(cfg['base_url']).netloc)) from None
    except (OSError, ValueError, http.client.HTTPException) as e:     # HTTPException：发到一半就断开（IncompleteRead）、回的不是 HTTP（BadStatusLine），它不属于 OSError
        if cancelled():
            raise Cancelled(T('使用者停止了这次提问')) from None
        raise LLMError(T('服务商的回应中断或格式不对（{e}）。请检查接口地址，或稍后再试。', e=type(e).__name__)) from None
    raw, thinking = ''.join(raws), ''.join(thinks)
    text, inner = _split_think(raw)
    tokens = (usage or {}).get('total_tokens') or sum((usage or {}).get(k) or 0 for k in ('prompt_tokens', 'completion_tokens'))
    return {'text': redact(text), 'thinking': redact(thinking or inner), 'tokens': tokens or prompt + estimate(raw + thinking),
            'estimated': not tokens, 'seconds': round(time.perf_counter() - start, 1), 'model': str(model), 'finish': finish}


def test():
    """设置页的“测试连接”：发一句很短的话"""
    cfg = load()
    if not public()['ready']:
        raise UserError(T('请先填好接口地址、key 和模型名并保存。'))
    r = chat(cfg, [{'role': 'user', 'content': prompts.PING[i18n.lang()]}], 4000)
    if not r['text'] and not r['thinking']:
        raise LLMError(T('连上了，但没有收到内容。请检查模型名。'))
    return {'model': r['model'], 'tokens': r['tokens'], 'seconds': r['seconds'], 'thinking': bool(r['thinking'])}
