"""Phần dùng chung của no_khung.py và meo_khung.py: canh theo khuôn mặt, đặt con vào khung, sinh khung giữa.
Khung 48x48 đơn vị, góc trên trái (-8, -12), 8 điểm ảnh một đơn vị; mặt hướng trái, đất ở y = 29.6. Ảnh luôn ở dạng RGBA đã nhân alpha."""
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as nd

K, N, OX, OY, GROUND = 8, 384, -8, -12, 29.6


def flat(f, g=200): return (f[..., :3] + g * (1 - f[..., 3:] / 255)).clip(0, 255).astype(np.uint8)


def face(f, mat):
    """Tìm khuôn mặt mẫu trong một con: (tỉ lệ, x, y của tâm mặt)."""
    im = flat(f); best = (-1,)
    for z in np.arange(.66, 1.1, .02):
        t = cv2.resize(mat, None, fx=z, fy=z, interpolation=cv2.INTER_AREA)
        if t.shape[0] >= im.shape[0] or t.shape[1] >= im.shape[1]: continue
        r = cv2.matchTemplate(im, t, cv2.TM_CCOEFF_NORMED); _, v, _, p = cv2.minMaxLoc(r)
        if v > best[0]: best = (v, z, p[0] + t.shape[1] / 2, p[1] + t.shape[0] / 2)
    return best


def put(f, unit, x, y):
    """Đặt con vào khung: điểm (x, y) của ảnh rơi đúng vào (16.4 hoặc chỗ mặt, mặt đất)."""
    z = K / unit; f = cv2.GaussianBlur(f, (0, 0), .35 / z) if z < .8 else f
    return cv2.warpAffine(f, np.float32([[z, 0, x], [0, z, y]]), (N, N), flags=cv2.INTER_AREA if z < .5 else cv2.INTER_LINEAR)


flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); flow.setFinestScale(0); flow.setPatchSize(12); flow.setPatchStride(3)
clahe = cv2.createCLAHE(5, (6, 6))
GY, GX = np.mgrid[0:N, 0:N].astype(np.float32)


def smooth(v, al):
    """Làm mượt dòng chuyển động trong phạm vi con thú để lông và chân không bị xé."""
    v = np.dstack([cv2.medianBlur(v[..., i], 5) for i in range(2)]); w = al / 255 + .002
    return cv2.GaussianBlur(v * w[..., None], (0, 0), 7) / cv2.GaussianBlur(w, (0, 0), 7)[..., None]


def depth(al):
    """Khoảng cách tới đường viền, dương ở trong."""
    m = al > 128; return (nd.distance_transform_edt(m) - nd.distance_transform_edt(~m)).astype(np.float32)


def between(a, b, n):
    """n - 1 khung giữa a và b: nắn cả hai theo dòng chuyển động, trộn màu, còn đường viền thì nội suy theo khoảng cách nên không có vệt mờ."""
    ga, gb = [clahe.apply(cv2.cvtColor(flat(f, 255), cv2.COLOR_RGB2GRAY)) for f in (a, b)]
    ab, ba = smooth(flow.calc(ga, gb, None), a[..., 3]), smooth(flow.calc(gb, ga, None), b[..., 3]); res = []
    def warp(f, v, s):
        w = v                                                       # dòng chuyển động đọc tại điểm đến
        for _ in range(4): w = cv2.remap(v, GX - w[..., 0] * s, GY - w[..., 1] * s, cv2.INTER_LINEAR)
        return cv2.remap(f, GX - w[..., 0] * s, GY - w[..., 1] * s, cv2.INTER_LINEAR)
    for i in range(1, n):
        t = i / n; p, q = warp(a, ab, t), warp(b, ba, 1 - t); k = t * t * (3 - 2 * t)
        mix = p * (1 - k) + q * k; al = mix[..., 3:]; shape = np.clip(depth(p[..., 3]) * (1 - t) + depth(q[..., 3]) * t + .5, 0, 1)
        shape = cv2.GaussianBlur(shape, (0, 0), .6); rgb = mix[..., :3] * 255 / np.maximum(al, 1)
        _, (iy, ix) = nd.distance_transform_edt(al[..., 0] < 60, return_indices=True); rgb = rgb[iy, ix]
        # lông mềm ở viền giữ nguyên, chỉ thay ở chỗ hai dáng lệch nhau
        off = cv2.GaussianBlur((np.abs(p[..., 3] - q[..., 3]) > 90).astype(np.float32), (0, 0), 2)[..., None].clip(0, .5) * 2
        a1 = al / 255 * (1 - off) + shape[..., None] * off; res.append(np.dstack([rgb * a1, a1 * 255]))
    return res


def chain(keys, n, loop=False):
    r = []; e = len(keys)
    for i in range(e if loop else e - 1): r += [keys[i]] + between(keys[i], keys[(i + 1) % e], n)
    return r if loop else r + [keys[-1]]


def save(path, f):
    f = f.clip(0, 255); al = f[..., 3:]; rgb = np.where(al > 1, f[..., :3] * 255 / np.maximum(al, 1), 0)
    Image.fromarray(np.dstack([rgb, al]).clip(0, 255).astype(np.uint8), 'RGBA').save(path, optimize=True)
