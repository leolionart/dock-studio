#!/usr/bin/env python3
"""Cắt khung chuyển động của Nô (đi, chạy, nhảy, xoay) từ các bảng vẽ nền trắng, rồi sinh thêm khung giữa cho mượt.
Dùng: python tools/no_khung.py <thư mục bảng> Assets/pets    (cần pillow, numpy, scipy, opencv-python-headless)
Bảng: dung1 di1 chay2 nhay1 xoay2 xoay1 lung1 (.png, 2720x1530). Khung ra 48x48 đơn vị, góc trên trái (-8, -12), 8 điểm ảnh một đơn vị;
mặt hướng trái, đất ở y = 29.6. Cỡ và chỗ đứng canh theo khuôn mặt nên đầu không giật khi đổi khung."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from khung import GROUND, K, OX, OY, chain, face as match, flat, put, save as write

src, out = sys.argv[1:3]
TALL = 27.0


def sheet(name, cols, rows):
    """Các con trong bảng theo thứ tự đọc: (ảnh RGBA đã nhân alpha, góc trái, góc trên, đáy)."""
    a = np.asarray(Image.open(f'{src}/{name}.png').convert('RGB')).astype(np.float32); H, W = a.shape[:2]
    low = nd.gaussian_filter(a.min(2), .7); lab, _ = nd.label(low > 240)
    edge = set(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]) - {0}; bg = np.isin(lab, list(edge))
    # khoảng trắng kẹt giữa các chân
    hole, n = nd.label((low > 246) & ~bg); size = nd.sum(hole > 0, hole, range(1, n + 1)) if n else []
    bg |= nd.binary_dilation(np.isin(hole, [i + 1 for i in range(n) if size[i] > 60]), iterations=2) & (low > 225)
    lab, n = nd.label(~bg); size = nd.sum(~bg, lab, range(1, n + 1)); com = nd.center_of_mass(~bg, lab, range(1, n + 1)); res = {}
    for i in range(n):
        if size[i] < 20000: continue
        m = lab == i + 1; ys, xs = np.where(m); y0, x0 = max(0, ys.min() - 4), max(0, xs.min() - 4); sl = np.s_[y0:ys.max() + 5, x0:xs.max() + 5]
        c, s = a[sl], m[sl]; inner = nd.binary_erosion(s, iterations=7)
        _, (iy, ix) = nd.distance_transform_edt(~inner, return_indices=True); near = nd.gaussian_filter(c, (2, 2, 0))[iy, ix]; ref = np.minimum(near.mean(2), 150)
        al = np.where(inner, 1, np.clip((246 - c.mean(2)) / (246 - ref - 10), 0, 1) * s); rgb = np.where(inner[..., None], c, np.minimum(near, c))
        res[(int(com[i][0] // (H / rows)), int(com[i][1] // (W / cols)))] = (np.dstack([rgb * al[..., None], al * 255]), x0, y0, ys.max() + 1)
    return [res[k] for k in sorted(res)]


def face(f): return match(f, MAT)


def save(name, f): write(f'{out}/chow-{name}.png', f)


dung = sheet('dung1', 3, 2); MAT = flat(dung[0][0])[150:400, 60:330]
U = (dung[0][3] - dung[0][1 + 1]) / TALL                          # điểm ảnh một đơn vị ở bảng đứng
_, _, fx, fy = face(dung[0][0]); w = dung[0][0].shape[1]; FX = (16.4 - OX) + (fx - w / 2) / U      # chỗ của mặt trong khung, tính theo đơn vị


def scaled(name, cols, rows):
    s = sheet(name, cols, rows); m = [face(f[0]) for f in s]; z = float(np.median(sorted((q for q in m), reverse=True)[:max(1, len(m) // 2)], axis=0)[1])
    print(name, len(s), 'tỉ lệ', round(z, 3), [(round(float(q[0]), 2), round(float(q[1]), 2)) for q in m]); return s, m, U * z


def frame(s, m, u, base=None, center=False, dx=0.0):
    """base: đáy của hàng trong bảng (giữ độ nhấc khỏi đất); không có thì bàn chân chạm đất."""
    f, x0, y0, bot = s; z = K / u; lift = ((base or bot) - bot) * z
    x = (16.4 - OX) * K - f.shape[1] / 2 * z + dx if center else FX * K - m[2] * z
    return put(f, u, x, (GROUND - OY) * K - (bot - y0) * z - lift)


d = [frame(s, face(s[0]), U) for s in dung[:4]]
for n, f in zip(['stand', 'stand-shut', 'lie', 'lie-shut'], d): save(n, f)
s, m, u = scaled('di1', 4, 2); walk = chain([frame(s[i], m[i], u) for i in (0, 5, 7, 1)], 6, True)
s, m, u = scaled('chay2', 4, 2); b = [max(q[3] for q in s[:4]), max(q[3] for q in s[4:])]; run = chain([frame(s[i], m[i], u, b[i // 4]) for i in (6, 7, 1, 3, 2, 4, 5, 0)], 3, True)
s, m, u = scaled('nhay1', 3, 2); jump = chain([frame(s[i], m[i], u) for i in range(5)], 4)
s, m, u = scaled('xoay2', 5, 1); u = (s[0][3] - s[0][2]) / TALL; z = K / u; d0 = FX * K - m[0][2] * z - ((16.4 - OX) * K - s[0][0].shape[1] / 2 * z)      # khung đầu trùng chỗ với dáng đứng
front = chain([frame(q, None, u, center=True, dx=d0 * (1 - i / 4)) for i, q in enumerate(s)], 3)
s, m, u = scaled('lung1', 4, 1); u = (s[0][3] - s[0][2]) / TALL; q = sheet('xoay1', 5, 1)[0]
rear = chain([frame(x, None, v, center=True) for x, v in [(q, (q[3] - q[2]) / (TALL - .6)), (s[1], u), (s[2], u), (s[3], u)]], 3)
for n, l in [('walk', walk), ('run', run), ('jump', jump), ('turn', front), ('rear', rear)]:
    print(n, len(l))
    for i, f in enumerate(l): save(f'{n}{i}', f)
