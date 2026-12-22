"""对外联网都从这里走：验证网站证书时，除了 Windows 自带的根证书，再加上随软件带的一份（certifi，Mozilla 公认的根证书）。

Windows 刚装好时只有少数根证书，其余的要等系统自己用到才下载，而 Python 只读已经有的，不会触发下载。
结果是在新电脑上连 GitHub、OpenAI 等都报“证书验证失败”，看起来像是网络不通。
Windows 里的仍然要读：有的公司和安全软件会在那里加自己的证书。
"""
import hashlib
import ssl
import urllib.request

# eMudhra 的几张中间证书，私钥已经泄露：有人能用它们冒充任何网站，截走填在软件里的 key。
# 名单（公钥的 SHA-256）和 Python 3.13.18 的 ssl 模块相同。官方从那一版起不再提供 3.13 的 Windows 程序，
# 随软件带的 3.13.17 没有这道检查，所以在这里补上；以后换成带检查的 Python，这一段就可以删掉。
DISTRUSTED = {
    '43bffa19d6ef651451f6841e019931e96f6f2eaeff28ab4b6f1ce4576de2717b',
    '49dd353dc2b919a3770645117d0e60c16115e7d1bc259eefe734b00ea434fe5f',
    '5c0660a2b164910d8ff589c18e14552e9e0ec237dcefe2cb736d41a4811f81a0',
    '63ecefee431d49523bc1136c4e72d0206a477086caf606cd5cf025686c109cf8',
    '92c063d67e8f14db71d288e11266ffdaf69cbf115f7bab14f3bc2f68d25e0e30',
    'e0254c7fcdc265e2f0f8a428dabb75ab4ae039b4872d62f5ee57f0877d5a8a41',
    'ebed6475c2c2d80fcb199f3fe8dd6e6b3ce60b77eb15d4e42c3dec0c6f5b5105',
    'ec4ffa1ad0ac88081314b7aaffef6a91f97cd57291bb5ba686c5415f5eb4f6b6',
}


def _key_digest(der):
    """一张证书（DER）里公钥那一段（SubjectPublicKeyInfo）的 SHA-256"""
    def inside(at):                        # 从 at 开始的那一项，内容的起点和终点
        n, at = der[at + 1], at + 2
        if n & 0x80:
            k = n & 0x7f
            n, at = int.from_bytes(der[at:at + k]), at + k
        return at, at + n
    at = inside(inside(0)[0])[0]
    for _ in range(5 + (der[at] == 0xa0)):  # 跳过版本（可以没有）、序号、签名算法、颁发者、有效期、持有者
        at = inside(at)[1]
    return hashlib.sha256(der[at:inside(at)[1]]).hexdigest()


class _Socket(ssl.SSLSocket):
    def do_handshake(self, *a, **k):       # 握手成功、还没有发出任何内容的时候检查
        super().do_handshake(*a, **k)
        if any(_key_digest(c) in DISTRUSTED for c in self.get_verified_chain()):
            raise ssl.SSLCertVerificationError('certificate chain uses a compromised CA key')


def context():
    c = ssl.create_default_context()
    c.sslsocket_class = _Socket
    try:
        import certifi
        c.load_verify_locations(certifi.where())
    except ImportError:                    # 从源码运行时没装：只用系统的
        pass
    return c


def opener(*handlers):
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context()), *handlers)
