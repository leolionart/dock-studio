#!/usr/bin/env python3
"""Dựng hình ba mèo Mực (black), Bơ (british), Su (gray) từ các bảng vẽ nền trắng.
Dùng: python tools/meo_khung.py <muc|bo|su> dist/3-meo Assets/pets    (cần pillow, numpy, scipy, opencv-python-headless)
Cần <kho>/chuyen-dong/<mèo>-dung1.png và các dáng đã cắt ở <kho>/dang/<mèo>/. Khung đi, chạy, nhảy không vẽ từng hình mà tách bốn chân ở dáng đứng
rồi cho bước, nên lông, hoa áo không đổi giữa hai khung. Khung và toạ độ giống no_khung.py."""
import sys
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from khung import GROUND, K, OX, OY, put, save as write
from meo_cat import sheet

who, src, out = sys.argv[1:4]
KIND = {'muc': 'black', 'bo': 'british', 'su': 'gray'}[who]
U = 20.7 / {'muc': 1, 'bo': 1.05, 'su': .92}[who]           # điểm ảnh một đơn vị ở bảng đứng; Bơ béo nên to hơn một chút, Su chân dài nên thu lại


def save(name, f): write(f'{out}/{KIND}-{name}.png', f)


stand = sheet(f'{src}/chuyen-dong/{who}-dung1.png', 3, 2, who); f0, _, _, _ = stand[0]
BOT = np.where(f0[..., 3].max(1) > 128)[0].max() + 1


def rest(f):
    """Đặt một con đứng yên: giữa khung, chân chạm đất."""
    z = K / U; bot = np.where(f[..., 3].max(1) > 128)[0].max() + 1; col = np.where(f[..., 3].max(0) > 128)[0]
    return put(f, U, (16.4 - OX) * K - (col[0] + col[-1]) / 2 * z, (GROUND - OY) * K - bot * z)


# --- Tách chân ở dáng đứng
# mỗi chân: cột trái, cột phải, chỗ chân ra khỏi bụng (ff trước xa, fn trước gần, hf sau xa, hn sau gần)
LEGS = {'muc': dict(ff=(115, 226, 428), fn=(226, 350, 430), hf=(365, 480, 430), hn=(480, 600, 425)),
        'bo': dict(ff=(110, 218, 425), fn=(218, 345, 430), hf=(360, 470, 432), hn=(470, 600, 425)),
        'su': dict(ff=(125, 212, 451), fn=(198, 310, 465), hf=(415, 531, 456), hn=(531, 645, 456))}[who]
TAIL = (580, 245) if who == 'su' else (560, 232)
PAD = 170


def rig():
    """Thân đã bỏ chân, và từng chân kèm phần đùi nằm khuất dưới thân."""
    f = cv2.copyMakeBorder(f0, PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)); yy, xx = np.mgrid[0:f.shape[0], 0:f.shape[1]].astype(np.float32); hole = np.zeros(f.shape[:2], np.float32); legs = {}
    for n, (x0, x1, y) in LEGS.items():
        x0, x1, y = x0 + PAD, x1 + PAD, y + PAD; lab, c = nd.label((f[..., 3] > 30) & (xx >= x0) & (xx < x1) & (yy >= y)); leg = lab == 1 + np.argmax(nd.sum(lab > 0, lab, range(1, c + 1)))
        top = np.where(leg[y + 12])[0]; side = np.clip((xx - top[0]) / 6, 0, 1) * np.clip((top[-1] - xx) / 6, 0, 1); near = cv2.dilate(leg.astype(np.uint8), np.ones((5, 5))).astype(np.float32)
        hole = np.maximum(hole, near * np.clip((yy - y) / (3 if who == 'su' and n[0] == 'f' else 12), 0, 1)); low = near * (yy >= y + 12)
        legs[n] = (f * np.maximum(low, side * np.clip((yy - y + 62) / 14, 0, 1) * (yy < y + 12))[..., None], ((top[0] + top[-1]) / 2, y - 45.0))
    body = f * (1 - hole[..., None]); lab, c = nd.label(body[..., 3] > 8); main = lab == 1 + np.argmax(nd.sum(lab > 0, lab, range(1, c + 1)))
    return body * cv2.dilate(main.astype(np.uint8), np.ones((3, 3)))[..., None], legs      # bỏ mẩu lông vụn rời khỏi thân


def turned(f, o, deg, dx=0.0, dy=0.0, sx=1.0, sy=1.0):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg)); m = np.float32([[c * sx, -s * sy, 0], [s * sx, c * sy, 0]]); m[:, 2] = [o[0] + dx - m[0, 0] * o[0] - m[0, 1] * o[1], o[1] + dy - m[1, 0] * o[0] - m[1, 1] * o[1]]
    return cv2.warpAffine(f, m, (f.shape[1], f.shape[0]), flags=cv2.INTER_LINEAR)


def over(a, b): return b + a * (1 - b[..., 3:] / 255)


def wag(f, deg):
    """Uốn đuôi quanh gốc, càng gần ngọn càng mạnh."""
    yy, xx = np.mgrid[0:f.shape[0], 0:f.shape[1]].astype(np.float32); ox, oy = TAIL[0] + PAD, TAIL[1] + PAD; d = np.hypot(xx - ox, yy - oy)
    w = np.clip((xx - ox + 60) / 60, 0, 1) * np.clip((oy + 20 - yy) / 60, 0, 1); a = -np.radians(deg) * w * np.clip(d / 200, 0, 1.2)
    mx, my = ox + (xx - ox) * np.cos(a) - (yy - oy) * np.sin(a), oy + (xx - ox) * np.sin(a) + (yy - oy) * np.cos(a); return cv2.remap(f, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR)


def pose(legs, pitch=0.0, drop=0.0, tail=0.0, stretch=1.0, air=None):
    """legs: {chân: (góc, nhấc)}, góc dương là đưa ra trước. pitch dương là ngửa ngực lên. air: độ cao của bàn chân thấp nhất, None là chạm đất."""
    body, parts = RIG; body = wag(body, tail); mid = (330 + PAD, 330 + PAD); res = np.zeros_like(body)
    for n in ('hf', 'ff', 'hn', 'fn'):
        g, o = parts[n]; a, up = legs[n]; res = over(res, turned(g, o, a, 0, -up))
    res = turned(over(res, turned(body, mid, 0, 0, drop)), mid, pitch, 0, 0, stretch, 2 - stretch); z = K / U
    bot = np.where(res[..., 3].max(1) > 128)[0].max() + 1 if air is None else BOT + PAD - air
    return put(res, U, (16.4 - OX) * K - (PAD + f0.shape[1] / 2) * z, (GROUND - OY) * K - bot * z)


def step(u, a, up, duty):
    """Một bước của một chân: chạm đất thì lùi đều, nhấc lên thì vung ra trước."""
    u %= 1
    if u < duty: return a * (1 - 2 * u / duty), 0.0
    q = (u - duty) / (1 - duty); return a * -np.cos(np.pi * q), up * np.sin(np.pi * q)


def walk():
    r = []
    for i in range(24):
        u = i / 24; r.append(pose({n: step(u + o, 21, 20, .6) for n, o in dict(hn=0, fn=.75, hf=.5, ff=.25).items()}, pitch=.7 * np.sin(4 * np.pi * u), drop=3 - 3 * np.cos(4 * np.pi * u), tail=7 * np.sin(2 * np.pi * u)))
    return r


def run():
    r = []
    for i in range(24):
        u = i / 24; w = np.sin(2 * np.pi * u)
        r.append(pose({n: step(u + o, a, 26, .42) for n, o, a in (('ff', .0, 40), ('fn', .09, 38), ('hf', .52, 42), ('hn', .6, 40))}, pitch=-4.5 * w, drop=4 * np.cos(4 * np.pi * u), tail=-10 + 8 * np.sin(2 * np.pi * u - 1), stretch=1 + .03 * np.cos(2 * np.pi * u)))
    return r


def jump():
    """Thu mình, bật, lướt, chúi xuống. Các mốc: (góc trước, góc sau, nhấc trước, nhấc sau, ngửa, hạ thân, đuôi, giãn)."""
    key = [(8, 8, 0, 0, 0, 46, -16, 1.03), (52, -36, 22, 0, 17, 0, -10, 1.03), (58, -44, 34, 4, 12, 0, -6, 1.04), (50, -40, 30, 10, 0, 0, 0, 1.04), (34, -42, 4, 16, -13, 0, 6, 1.02)]; r = []
    for i in range(17):
        j = min(3, i // 4); t = i / 4 - j; t = t * t * (3 - 2 * t); a, b, c, d, p, h, w, s = [x * (1 - t) + y * t for x, y in zip(key[j], key[j + 1])]
        r.append(pose({'ff': (a + 6, c), 'fn': (a - 4, c * .7), 'hf': (b - 5, d), 'hn': (b + 4, d)}, p, h, w, s))
    return r


RIG = rig()
for n, make in [('walk', walk), ('run', run), ('jump', jump)]:
    for i, f in enumerate(make()): save(f'{n}{i}', f)
for n, i in [('stand', 0), ('stand-shut', 1), ('lie', 2), ('lie-shut', 3), ('sit', 4), ('sit-shut', 5)]: save(n, rest(stand[i][0]))

# --- Dáng nguyên con, đã cắt sẵn
for n, k in [('sleep', 'ngu'), ('belly', 'ngua-bung'), ('eat', 'om-bat-an' if who == 'bo' else 'an'), ('sulk', 'doi'), ('lick', 'liem-chan'), ('wave', 'vay-chan'), ('stretch', 'vuon-vai')]:
    p = f'{src}/dang/{who}/{who}-{k}.png'; a = np.asarray(Image.open(p).convert('RGBA')).astype(np.float32).copy(); a[..., :3] *= a[..., 3:] / 255; save(n, rest(a))
