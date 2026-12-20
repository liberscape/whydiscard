"""对外联网都从这里走：验证网站证书时，除了 Windows 自带的根证书，再加上随软件带的一份（certifi，Mozilla 公认的根证书）。

Windows 刚装好时只有少数根证书，其余的要等系统自己用到才下载，而 Python 只读已经有的，不会触发下载。
结果是在新电脑上连 GitHub、OpenAI 等都报“证书验证失败”，看起来像是网络不通。
Windows 里的仍然要读：有的公司和安全软件会在那里加自己的证书。
"""
import ssl
import urllib.request


def context():
    c = ssl.create_default_context()
    try:
        import certifi
        c.load_verify_locations(certifi.where())
    except ImportError:                    # 从源码运行时没装：只用系统的
        pass
    return c


def opener(*handlers):
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context()), *handlers)
