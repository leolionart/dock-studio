"""Cắt từng con mèo khỏi bảng vẽ nền trắng. Lông nhạt (Bơ) và lông trắng (Su) gần trùng màu nền nên phải dò viền kỹ hơn bảng của Nô."""
import numpy as np
from PIL import Image
from scipy import ndimage as nd

LIGHT = {'muc': 100, 'bo': 208, 'su': 212}


def sheet(path, cols, rows, who):
    """Các con theo thứ tự đọc: (RGBA đã nhân alpha, góc trái, góc trên, đáy)."""
    a = np.asarray(Image.open(path).convert('RGB')).astype(np.float32); H, W = a.shape[:2]; raw = a.min(2); low = nd.gaussian_filter(raw, .7)
    lab, _ = nd.label(low > 243); edge = set(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]) - {0}; bg = np.isin(lab, list(edge)); far = nd.distance_transform_edt(~bg)
    # lỗ nền kẹt giữa ria, chân: gần như trắng tinh và nằm sát nền
    pl, n = nd.label((low > 247) & ~bg)
    if n:
        ids = range(1, n + 1); ar, mn = nd.sum(pl > 0, pl, ids), nd.mean(raw, pl, ids); mx, ds, dk = nd.maximum(raw, pl, ids), nd.minimum(far, pl, ids), nd.minimum(nd.gaussian_filter(raw, 9), pl, ids)
        keep = [i + 1 for i in range(n) if who == 'muc' and ar[i] > 110 and mn[i] > 248.5 and mx[i] >= 251 and ds[i] < 200 or ds[i] < 45 and mx[i] >= 252 and (ar[i] > 110 and mn[i] > 250.5 or dk[i] < 190 and ar[i] > 4)]
        bg |= nd.binary_dilation(np.isin(pl, keep), iterations=2) & (low > 236)
    lab, n = nd.label(~bg); ids = range(1, n + 1); size = nd.sum(~bg, lab, ids); com = nd.center_of_mass(~bg, lab, ids); res = {}
    for i in range(n):
        if size[i] < 20000: continue
        m = lab == i + 1; ys, xs = np.where(m); y0, x0 = max(0, ys.min() - 12), max(0, xs.min() - 12); sl = np.s_[y0:ys.max() + 13, x0:xs.max() + 13]
        res[int(com[i][0] // (H / rows)), int(com[i][1] // (W / cols))] = (one(a[sl], m[sl], LIGHT[who]), x0, y0, ys.max() + 1)
    return [res[k] for k in sorted(res)]


def one(c, s, light):
    core = nd.binary_opening(nd.binary_erosion(s, iterations=8), iterations=2); dep = nd.distance_transform_edt(s); g = nd.gaussian_filter(c.mean(2), .6)
    _, (jy, jx) = nd.distance_transform_edt(dep <= 18, return_indices=True); rd = nd.gaussian_filter(c.mean(2), 4)[jy, jx]
    gap = s & (dep <= 20) & (g > rd + 45) & (g > light) & (rd < 175) & (c.max(2) - c.min(2) < 22); core &= ~nd.binary_dilation(gap, iterations=2)
    _, (iy, ix) = nd.distance_transform_edt(~core, return_indices=True); near = nd.gaussian_filter(c, (2, 2, 0))[iy, ix]; ref = near.mean(2)
    t = np.clip((222 - ref) / 35, 0, 1); ea = np.clip((250 - c.mean(2)) / np.maximum(250 - ref - 12, 1), 0, 1)
    inner = nd.binary_erosion(s, iterations=3) & ~gap & ((ea > .97) | core | (t < .3)) | core; soft = nd.gaussian_filter(nd.binary_erosion(s).astype(np.float32), 1)
    al = np.where(inner, 1, (ea * t + soft * (1 - t)) * s)[..., None]
    un = np.clip((c - 252 * (1 - al)) / np.maximum(al, .25), 0, 255); near = np.where(al > .5, np.minimum(un, c), near)      # bỏ phần trắng của nền lẫn vào viền
    return np.dstack([np.where(inner[..., None], c, near) * al, al * 255]).astype(np.float32)
