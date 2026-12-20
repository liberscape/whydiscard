"""检查更新：使用者点了“检查更新”才连一次 GitHub，只看最新发布的版本号，不下载、不安装。

看的是发布页 /releases/latest 跳转到哪个版本。不用 GitHub 的 API：它对没登录的访问按 IP 限次数，很多人共用一个代理时会被拒绝。
预发布版不算在内（GitHub 的 latest 不含它们）。
"""
import re
import urllib.error
import urllib.request

from . import REPO, __version__
from .i18n import T
from .service import UserError

TIMEOUT = 15


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):   # 只要跳转的地址，不用打开那一页
        return None


def _number(version):
    return tuple(map(int, version.split('.')))


def check():
    req = urllib.request.Request(REPO + '/releases/latest', method='HEAD', headers={'User-Agent': 'WhyDiscard'})
    try:
        with urllib.request.build_opener(_Stay).open(req, timeout=TIMEOUT):
            to = ''
    except urllib.error.HTTPError as e:
        to = e.headers.get('Location') or '' if e.code in (301, 302, 303, 307, 308) else ''
        e.close()
    except OSError:                        # 连不上、超时、证书不对
        raise UserError(T('连不上 GitHub，没法检查。请检查网络或代理，或者稍后再试。')) from None
    m = re.search(r'/releases/tag/v?(\d+(?:\.\d+)+)$', to)
    if not m:
        raise UserError(T('没有读到最新的版本号，请打开发布页看一下。'))
    new = m.group(1)
    return {'current': __version__, 'latest': new, 'newer': _number(new) > _number(__version__), 'url': REPO + '/releases/latest'}
