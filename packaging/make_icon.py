"""画出为何切 / WhyDiscard 的图标（点棒天平 · D1 经典锐尖版）。
所有图标文件都由这里生成，改了图形再运行一次：

    python packaging/make_icon.py

图形：松绿麻将牌底上，一根微倾（-11.5°）的象牙色千点立直棒（正中朱红点）架在锐尖支点之上，
象征「攻防要素的精确权衡」。不依赖任何字体或文字，中英日三语通用。

只用 numpy，不依赖绘图库。产出：
- app/web/icon.svg          页头、网页标签、README、分享图用的矢量图
- app/web/icon.ico          窗口、任务栏、托盘、桌面快捷方式、exe 用（含 16 档 Windows 尺寸）
- docs/images/icon-512.png  GitHub 发布页头像等要位图的地方
GitHub 的分享图（docs/images/social.png）见 packaging/social.html。

小尺寸不能直接把大图缩小：倾斜边缘与红点会落到半像素上发虚发粉，支点在绿底上也会发暗。
所以这里按像素档位分 5 套光学坐标（16 / 20 / 24 / 32 / 48+）：
- 16 像素（100% 托盘、标题栏）：红点锁定在中心 2×2 整像素，支点提亮并拉开与点棒的空气缝；
- 20 / 24 / 32 像素（125%/150% 缩放托盘、任务栏、页头）：纯扁平矢量，红点对齐整像素圆心；
- 48～512 像素（桌面快捷方式、GitHub）：保留牌背厚度、微内高光与点棒柔和投影。
"""
import math
import os
import struct
import zlib

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
# Windows 在 100%～400% 缩放下会要的尺寸：标题栏和托盘 16 起，任务栏 24 起，桌面 48 起
SIZES = (16, 20, 24, 28, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 128, 256)

GREEN = '#1f6b4e'       # 牌背主松绿（与 app/web/style.css 的 --accent 一致）
DEEP = '#11402e'        # 大尺寸牌背厚度深绿
STICK = '#faf7ef'       # 象牙立直棒（大图）
STICK_HI = '#fdfbf6'    # 象牙立直棒（小图略提亮，抵消抗锯齿发灰）
RED = '#dc3d2a'         # 千点棒中心朱红点
ANGLE = -11.5           # 倾斜角度（度）：保留微妙不平衡张力


def svg():
    """64×64 矢量图。外框四边落在偶数格（4..60, 2..62），在 32/64/128/256/512 下对齐整像素。"""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<rect x="4" y="6" width="56" height="56" rx="13" fill="{DEEP}"/>'
        f'<rect x="4" y="2" width="56" height="56" rx="13" fill="{GREEN}"/>'
        '<rect x="5" y="3" width="54" height="54" rx="12" fill="none" stroke="#ffffff" stroke-opacity=".13" stroke-width="1"/>'
        '<path d="M31.1 35.8Q32 34.4 32.9 35.8L41.2 48.3Q42 49.5 40.5 49.5H23.5Q22 49.5 22.8 48.3Z" fill="#9cd7ba"/>'
        f'<g transform="rotate({ANGLE} 32 27.4)">'
        '<rect x="9.5" y="24.9" width="45" height="8.3" rx="2.5" fill="#0a2419" fill-opacity=".28"/>'
        f'<rect x="9.5" y="23.25" width="45" height="8.3" rx="2.5" fill="{STICK}"/>'
        f'<circle cx="32" cy="27.4" r="2.9" fill="{RED}"/>'
        '<circle cx="31.25" cy="26.65" r=".85" fill="#ffffff" fill-opacity=".24"/>'
        '</g>'
        '</svg>\n'
    )


# ---- 纯 numpy 几何光栅化原语 ----

def _rgb(color):
    return np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], float) / 255.0


def _over(dst_rgb, dst_a, mask, color, alpha=1.0):
    """Porter-Duff source-over 合成（浮点，预乘在降采样阶段做）"""
    sa = mask.astype(float) * alpha
    out_a = sa + dst_a * (1.0 - sa)
    c = _rgb(color) if isinstance(color, str) else np.asarray(color, float)
    out_rgb = (c * sa[..., None] + dst_rgb * (dst_a * (1.0 - sa))[..., None]) / np.maximum(out_a[..., None], 1e-9)
    return out_rgb, out_a


def _rrect_sdf(x, y, x0, y0, w, h, r):
    """圆角矩形有符号距离（内部 ≤ 0）"""
    cx, cy = x0 + w / 2.0, y0 + h / 2.0
    qx = np.abs(x - cx) - (w / 2.0 - r)
    qy = np.abs(y - cy) - (h / 2.0 - r)
    outside = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
    inside = np.minimum(np.maximum(qx, qy), 0.0)
    return outside + inside - r


def _rrect(x, y, x0, y0, w, h, r):
    return _rrect_sdf(x, y, x0, y0, w, h, r) <= 0.0


def _rot_rrect(x, y, cx, cy, angle_deg, w, h, r):
    """绕 (cx, cy) 旋转 angle_deg（与 SVG rotate 方向一致）的圆角矩形"""
    rad = math.radians(angle_deg)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = x - cx, y - cy
    u = dx * c + dy * s
    v = -dx * s + dy * c
    return _rrect(u, v, -w / 2.0, -h / 2.0, w, h, r)


def _tri(x, y, cx, ay, by, bw, r=0.0):
    """等腰锐尖三角形：顶点 (cx, ay)，底边 y = by，半宽 bw，可选圆角半径 r。"""
    h = by - ay
    if r <= 0.0:
        # 左侧边 (cx, ay) -> (cx - bw, by) 与右侧边 (cx, ay) -> (cx + bw, by)
        d_left = -h * (x - cx) - bw * (y - ay)
        d_right = h * (x - cx) - bw * (y - ay)
        return (d_left <= 0.0) & (d_right <= 0.0) & (y <= by)

    # 先按内切偏移 r 收缩成内三角形，再以半径 r 膨胀，得到严格相切圆角
    hyp = math.hypot(bw, h)
    ay_in = ay + r * hyp / bw
    by_in = by - r
    bw_in = max(1e-6, (by_in - ay_in) * (bw / h))
    h_in = max(1e-6, by_in - ay_in)

    d_left = -h_in * (x - cx) - bw_in * (y - ay_in)
    d_right = h_in * (x - cx) - bw_in * (y - ay_in)
    inside = (d_left <= 0.0) & (d_right <= 0.0) & (y <= by_in)

    # 到收缩三角形三条边的最小距离平方
    pts = [(cx, ay_in), (cx + bw_in, by_in), (cx - bw_in, by_in)]
    min_d2 = np.full_like(x, np.inf)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        ex, ey = x1 - x0, y1 - y0
        t = np.clip(((x - x0) * ex + (y - y0) * ey) / (ex * ex + ey * ey), 0.0, 1.0)
        d2 = (x - x0 - t * ex) ** 2 + (y - y0 - t * ey) ** 2
        min_d2 = np.minimum(min_d2, d2)
    return inside | (min_d2 <= r * r)


def _circle(x, y, cx, cy, r):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def raster(n):
    """生成 n×n RGBA 位图（uint8）。按尺寸自动选用 5 档光学调优坐标。"""
    k = 16 if n <= 48 else 8 if n <= 128 else 4            # 每像素 k×k 超采样
    g = (np.arange(n * k) + 0.5) / k
    x, y = np.meshgrid(g, g)
    rgb = np.zeros(x.shape + (3,), float)
    a = np.zeros(x.shape, float)

    if n <= 16:
        # 16px 托盘/标题栏专版：整像素外框 + 提亮支点 + 中心 2×2 整像素红点
        s = n / 16.0
        rgb, a = _over(rgb, a, _rrect(x, y, 0, 0, 16 * s, 16 * s, 3.5 * s), GREEN)
        rgb, a = _over(rgb, a, _tri(x, y, 8 * s, 9.6 * s, 14 * s, 3.8 * s, 0.0), '#c3ead6')
        rgb, a = _over(rgb, a, _rot_rrect(x, y, 8 * s, 6 * s, ANGLE, 13 * s, 3.4 * s, 0.9 * s), STICK_HI)
        rgb, a = _over(rgb, a, _rrect(x, y, 7 * s, 5 * s, 2 * s, 2 * s, 0.6 * s), RED)
    elif n <= 20:
        # 20px（125% 缩放托盘/标题栏）
        s = n / 20.0
        rgb, a = _over(rgb, a, _rrect(x, y, 0, 0, 20 * s, 20 * s, 4.5 * s), GREEN)
        rgb, a = _over(rgb, a, _tri(x, y, 10 * s, 11.8 * s, 17 * s, 4.4 * s, 0.0), '#bce5d0')
        rgb, a = _over(rgb, a, _rot_rrect(x, y, 10 * s, 8 * s, ANGLE, 15.6 * s, 3.8 * s, 1.05 * s), STICK_HI)
        rgb, a = _over(rgb, a, _circle(x, y, 10 * s, 8 * s, 1.55 * s), RED)
    elif n <= 28:
        # 24px / 28px（100% 任务栏、150% 托盘）
        s = n / 24.0
        rgb, a = _over(rgb, a, _rrect(x, y, 1 * s, 1 * s, 22 * s, 22 * s, 5.0 * s), GREEN)
        rgb, a = _over(rgb, a, _tri(x, y, 12 * s, 13.8 * s, 19.6 * s, 4.5 * s, 0.0), '#b4e0ca')
        rgb, a = _over(rgb, a, _rot_rrect(x, y, 12 * s, 10 * s, ANGLE, 17.2 * s, 3.8 * s, 1.15 * s), '#fcfaf4')
        rgb, a = _over(rgb, a, _circle(x, y, 12 * s, 10 * s, 1.65 * s), RED)
    elif n <= 40:
        # 30～40px（页头、200% 托盘、125～150% 任务栏）：纯扁平高锐度版
        s = n / 32.0
        rgb, a = _over(rgb, a, _rrect(x, y, 1 * s, 1 * s, 30 * s, 30 * s, 7.0 * s), GREEN)
        rgb, a = _over(rgb, a, _tri(x, y, 16 * s, 17.8 * s, 25.8 * s, 5.2 * s, 0.4 * s), '#a6dac0')
        rgb, a = _over(rgb, a, _rot_rrect(x, y, 16 * s, 13.5 * s, ANGLE, 23 * s, 4.4 * s, 1.4 * s), STICK)
        rgb, a = _over(rgb, a, _circle(x, y, 16 * s, 13.5 * s, 1.6 * s), RED)
    else:
        # 48～512px（桌面快捷方式、GitHub 头像与大图）：含牌背厚度、微内高光与柔和投影
        s = n / 64.0
        rgb, a = _over(rgb, a, _rrect(x, y, 4 * s, 6 * s, 56 * s, 56 * s, 13 * s), DEEP)
        rgb, a = _over(rgb, a, _rrect(x, y, 4 * s, 2 * s, 56 * s, 56 * s, 13 * s), GREEN)
        rim_d = _rrect_sdf(x, y, 5 * s, 3 * s, 54 * s, 54 * s, 12 * s)
        rgb, a = _over(rgb, a, np.abs(rim_d) <= 0.5 * s, '#ffffff', 0.13)
        rgb, a = _over(rgb, a, _tri(x, y, 32 * s, 34.8 * s, 49.5 * s, 10.0 * s, 0.9 * s), '#9cd7ba')
        # 点棒投影（与 SVG rotate 坐标系一致：先在旋转后局部往下偏 1.65）
        rad = math.radians(ANGLE)
        sx, sy = -1.65 * s * math.sin(rad), 1.65 * s * math.cos(rad)
        rgb, a = _over(rgb, a, _rot_rrect(x, y, 32 * s + sx, 27.4 * s + sy, ANGLE, 45 * s, 8.3 * s, 2.5 * s), '#0a2419', 0.28)
        rgb, a = _over(rgb, a, _rot_rrect(x, y, 32 * s, 27.4 * s, ANGLE, 45 * s, 8.3 * s, 2.5 * s), STICK)
        rgb, a = _over(rgb, a, _circle(x, y, 32 * s, 27.4 * s, 2.9 * s), RED)
        gx, gy = -0.75 * s, -0.75 * s
        grx = gx * math.cos(rad) - gy * math.sin(rad)
        gry = gx * math.sin(rad) + gy * math.cos(rad)
        rgb, a = _over(rgb, a, _circle(x, y, 32 * s + grx, 27.4 * s + gry, 0.85 * s), '#ffffff', 0.24)

    # 预乘 alpha 降采样，避免浅色任务栏圆角边缘发黑
    pre = (rgb * a[..., None]).reshape(n, k, n, k, 3).mean((1, 3))
    alpha = a.reshape(n, k, n, k).mean((1, 3))
    out_rgb = pre / np.maximum(alpha[..., None], 1e-9)
    return np.dstack([out_rgb * 255.0, alpha * 255.0]).round().clip(0, 255).astype(np.uint8)


def png(img):
    h, w, _ = img.shape
    raw = b''.join(b'\0' + img[i].tobytes() for i in range(h))
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')


def ico(images):
    """{尺寸: PNG} → .ico"""
    head, offset, entries = struct.pack('<HHH', 0, 1, len(images)), 6 + 16 * len(images), b''
    for s, data in images.items():
        entries += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return head + entries + b''.join(images.values())


def main():
    out = {
        'app/web/icon.svg': svg().encode('utf-8'),
        'app/web/icon.ico': ico({s: png(raster(s)) for s in SIZES}),
        'docs/images/icon-512.png': png(raster(512)),
    }
    for name, data in out.items():
        path = os.path.normpath(os.path.join(ROOT, name))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
        print(name, len(data), 'bytes')


if __name__ == '__main__':
    main()
