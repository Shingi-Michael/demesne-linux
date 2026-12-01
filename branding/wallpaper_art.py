"""Demesne's wallpapers, drawn in code: the planet edge, night, dusk and dawn.

Original art (no photos, no spiral galaxies), in the Milky Way palette of the
Demesne app. Only numpy and Pillow; branding/generate.py calls render().
Design review: the "Wallpapers, night and dawn" board (directions A Horizon,
B Ringed crescent, C Eclipse); Horizon is the shipped set.
"""
import numpy as np

W = H = 0
S = 1.0
X = Y = v = None


def _setup(w, h):
    global W, H, S, X, Y, v
    W, H, S = w, h, w / 1440.0
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    v = Y / H


def hexc(h): h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], float) / 255


def lerp(a, b, t): return a + (b - a) * t[..., None]
def vgrad(stops):  # list of (pos, hex) along v
    img = np.zeros((H, W, 3), np.float32)
    ps = [p for p, _ in stops]; cs = [hexc(c) for _, c in stops]
    for i in range(3):
        img[..., i] = np.interp(v, ps, [c[i] for c in cs])
    return img

def stars(seed, n, area=None, bright=1.0, big=0.04):
    rng = np.random.default_rng(seed)
    m = np.zeros((H, W), np.float32)
    xs = rng.random(n) * W; ys = rng.random(n) * H
    for x, y in zip(xs, ys):
        if area is not None and area(x / W, y / H) < rng.random(): continue
        b = bright * (0.25 + 0.75 * rng.random() ** 3)
        r = 1.2 if rng.random() > big else 2.2
        r *= max(S, 1)
        x0, x1 = int(max(x - 4 * r, 0)), int(min(x + 4 * r + 1, W))
        y0, y1 = int(max(y - 4 * r, 0)), int(min(y + 4 * r + 1, H))
        if x1 <= x0 or y1 <= y0: continue
        d2 = (X[y0:y1, x0:x1] - x) ** 2 + (Y[y0:y1, x0:x1] - y) ** 2
        m[y0:y1, x0:x1] = np.maximum(m[y0:y1, x0:x1], b * np.exp(-d2 / (r * r * 0.5)))
    return m

def disc(cx, cy, R):  # signed distance (px, positive outside)
    return np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) - R

def screen(a, b): return 1 - (1 - a) * (1 - b)

# ---------------------------------------------------------------- A Horizon
# A huge planet seen from low orbit: its curve runs across the bottom third,
# a thin lit rim with a soft atmosphere, open sky above for windows.
def horizon(dawn):
    cx, cy, R = W * 0.5, H * 0.62 + 2600 * S, 2600 * S
    d = disc(cx, cy, R)
    # light comes from the right: brighter rim to the right of centre
    ang = np.clip((X - W * 0.18) / (W * 0.82), 0, 1)
    if not dawn:
        sky = vgrad([(0, '#07080C'), (0.45, '#0A0C13'), (0.62, '#121726')])
        img = sky + stars(11, 900, area=lambda x, y: 1 - y * 0.9)[..., None] * hexc('#DCE3F5') * 0.9
        haze = np.exp(-np.clip(d, 0, None) / (70 * S)) * (d > 0)
        img = img + haze[..., None] * hexc('#3B5694') * 0.55 * (0.35 + 0.65 * ang)[..., None]
        rim = np.exp(-(d / (2.2 * S)) ** 2)
        img = img + rim[..., None] * hexc('#A9C4FF') * (0.25 + 0.95 * ang ** 1.6)[..., None]
        glow = np.exp(-((X - W * 0.86) ** 2 / (2 * (260 * S) ** 2) + (Y - H * 0.62) ** 2 / (2 * (60 * S) ** 2)))
        img = img + glow[..., None] * hexc('#8FB0FB') * 0.25
        body = vgrad([(0.6, '#0B0D14'), (1, '#050609')])
        inner = np.exp(-np.clip(-d, 0, None) / (120 * S))[..., None] * hexc('#1A2338') * 0.6
        img = np.where((d < 0)[..., None], body + inner * (0.3 + 0.7 * ang)[..., None], img)
    else:
        sky = vgrad([(0, '#C9D4F2'), (0.38, '#DCE0F3'), (0.6, '#F3E6EA')])
        img = sky
        haze = np.exp(-np.clip(d, 0, None) / (90 * S)) * (d > 0)
        img = screen(img, haze[..., None] * hexc('#FFE9DA') * 0.85 * (0.4 + 0.6 * ang)[..., None])
        rim = np.exp(-(d / (3.0 * S)) ** 2)
        img = screen(img, rim[..., None] * hexc('#FFFFFF') * (0.4 + 0.6 * ang)[..., None])
        sun = np.exp(-((X - W * 0.84) ** 2 + (Y - H * 0.615) ** 2) / (2 * (110 * S) ** 2))
        img = screen(img, sun[..., None] * hexc('#FFF6EC') * 0.9)
        body = vgrad([(0.6, '#9DA7C6'), (1, '#7E89AD')])
        inner = np.exp(-np.clip(-d, 0, None) / (140 * S))[..., None] * hexc('#E9DCE6') * 0.5
        img = np.where((d < 0)[..., None], screen(body, inner * (0.3 + 0.7 * ang)[..., None]), img)
    return img


# Dusk: between the two. Deep blue sky, the sun just under the rim on the
# right, a warm band along the edge that fades to blue.
def horizon_dusk():
    cx, cy, R = W * 0.5, H * 0.62 + 2600 * S, 2600 * S
    d = disc(cx, cy, R)
    ang = np.clip((X - W * 0.18) / (W * 0.82), 0, 1)
    sky = vgrad([(0, '#0C1022'), (0.35, '#1A2346'), (0.55, '#3A4372'), (0.63, '#6A5E86')])
    img = sky + stars(11, 500, area=lambda x, y: max(0.0, 1 - y * 1.8))[..., None] * hexc('#E4E9F8') * 0.8
    haze = np.exp(-np.clip(d, 0, None) / (80 * S)) * (d > 0)
    img = screen(img, haze[..., None] * hexc('#F2B98C') * 0.55 * (0.2 + 0.8 * ang ** 1.4)[..., None])
    rim = np.exp(-(d / (2.4 * S)) ** 2)
    img = screen(img, rim[..., None] * hexc('#FFE8CF') * (0.3 + 0.7 * ang ** 1.5)[..., None])
    sun = np.exp(-((X - W * 0.85) ** 2 / (2 * (230 * S) ** 2) + (Y - H * 0.62) ** 2 / (2 * (70 * S) ** 2)))
    img = screen(img, sun[..., None] * hexc('#FFD9B0') * 0.6)
    body = vgrad([(0.6, '#1A1D33'), (1, '#0C0E1A')])
    inner = np.exp(-np.clip(-d, 0, None) / (130 * S))[..., None] * hexc('#4A3F5E') * 0.55
    img = np.where((d < 0)[..., None], body + inner * (0.3 + 0.7 * ang)[..., None], img)
    return img

# --------------------------------------------------------------- B Crescent
# The planet from the approved wallpaper, pushed to the lower-left corner and
# made crisp: a dark disc with a thin crescent of light and one faint ring
# line, the ringed-planet sign at landscape scale.
def crescent(dawn):
    cx, cy, R = W * 0.2, H * 0.84, H * 0.40
    d = disc(cx, cy, R)
    # lit direction: from upper right
    lx, ly = 0.78, -0.62
    nx, ny = (X - cx) / np.maximum(np.sqrt((X - cx) ** 2 + (Y - cy) ** 2), 1), (Y - cy) / np.maximum(np.sqrt((X - cx) ** 2 + (Y - cy) ** 2), 1)
    lit = np.clip(nx * lx + ny * ly, 0, 1) ** 2.2
    # ring: thin ellipse around the planet, tilted
    t = np.deg2rad(-11)
    xr, yr = (X - cx) * np.cos(t) - (Y - cy) * np.sin(t), (X - cx) * np.sin(t) + (Y - cy) * np.cos(t)
    e = np.sqrt((xr / (R * 2.3)) ** 2 + (yr / (R * 0.34)) ** 2) - 1
    ring = np.exp(-(e * R * 0.34 / (1.1 * S)) ** 2) * (0.35 + 0.65 * np.clip((xr / (R * 2.3) + 1) / 2, 0, 1))
    ring_front = ring * ((yr > 0) | (d > 0))  # behind the disc only where outside it
    if not dawn:
        img = vgrad([(0, '#08090D'), (0.7, '#0A0C12'), (1, '#0D1019')])
        img = img + stars(23, 700, area=lambda x, y: 1)[..., None] * hexc('#DCE3F5') * 0.85
        glow = np.exp(-np.clip(d, 0, None) / (110 * S)) * (d > 0) * lit
        img = img + glow[..., None] * hexc('#5B79C2') * 0.45
        rim = np.exp(-(np.clip(d, -40 * S, None) / (2.0 * S)) ** 2) * lit
        img = img + rim[..., None] * hexc('#CFDCFF')
        img = np.where((d < 0)[..., None], hexc('#050609') + (np.exp(d / (30 * S)) * lit)[..., None] * hexc('#22304F') * 0.7, img)
        img = img + ring_front[..., None] * hexc('#8FB0FB') * 0.45
    else:
        img = vgrad([(0, '#EEF0F8'), (0.7, '#E9E8F3'), (1, '#F1E4E6')])
        glow = np.exp(-np.clip(d, 0, None) / (150 * S)) * (d > 0) * lit
        img = screen(img, glow[..., None] * hexc('#FFE6D6') * 0.8)
        rim = np.exp(-(np.clip(d, -40 * S, None) / (2.6 * S)) ** 2) * lit
        img = screen(img, rim[..., None] * hexc('#FFFFFF'))
        img = np.where((d < 0)[..., None], hexc('#A5AECB') + (np.exp(d / (40 * S)) * lit)[..., None] * (hexc('#F2E6EC') - hexc('#A5AECB')) * 0.6, img)
        img = img * (1 - ring_front[..., None] * 0.28) + ring_front[..., None] * hexc('#3054C0') * 0.28
    return img

# ---------------------------------------------------------------- C Eclipse
# The planet dead centre, low, with its star just behind it: a ring of light
# (the corona) and nothing else. Quietest of the three.
def eclipse(dawn):
    cx, cy, R = W * 0.5, H * 0.78, 190 * S
    d = disc(cx, cy, R)
    ang = np.arctan2(Y - cy, X - cx)
    tilt = 0.6 + 0.4 * np.clip(-np.sin(ang + 0.5), 0, 1)  # brighter top-right
    if not dawn:
        img = vgrad([(0, '#07080B'), (0.8, '#0B0D14'), (1, '#090A0F')])
        img = img + stars(5, 520)[..., None] * hexc('#DCE3F5') * 0.8
        corona = np.exp(-np.clip(d, 0, None) / (60 * S)) * (d > 0)
        corona2 = np.exp(-np.clip(d, 0, None) / (260 * S)) * (d > 0)
        img = img + (corona * 0.55 + corona2 * 0.18)[..., None] * hexc('#7F9EEB') * tilt[..., None]
        rim = np.exp(-(d / (1.8 * S)) ** 2)
        img = img + rim[..., None] * hexc('#E2EAFF') * tilt[..., None]
        img = np.where((d < 0)[..., None], hexc('#040508'), img)
    else:
        img = vgrad([(0, '#D7DDF3'), (0.7, '#EDE7F1'), (1, '#F2E5E7')])
        corona = np.exp(-np.clip(d, 0, None) / (70 * S)) * (d > 0)
        corona2 = np.exp(-np.clip(d, 0, None) / (300 * S)) * (d > 0)
        img = screen(img, (corona * 0.8 + corona2 * 0.35)[..., None] * hexc('#FFF1E6') * tilt[..., None])
        rim = np.exp(-(d / (2.4 * S)) ** 2)
        img = screen(img, rim[..., None] * hexc('#FFFFFF'))
        img = np.where((d < 0)[..., None], hexc('#8E99BB') + (np.exp(d / (25 * S)))[..., None] * (hexc('#C9CDE2') - hexc('#8E99BB')) * 0.5, img)
    return img


SETS = {
    "horizon": {"night": lambda: horizon(False), "dusk": horizon_dusk, "dawn": lambda: horizon(True)},
    "crescent": {"night": lambda: crescent(False), "dawn": lambda: crescent(True)},
    "eclipse": {"night": lambda: eclipse(False), "dawn": lambda: eclipse(True)},
}


# 4x4 ordered dither: hides 8-bit banding in the dark gradients and, unlike
# random noise, keeps the PNGs small (about half a megabyte at 2880x1800).
_BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 - 0.47


def render(direction, time, w, h):
    """The wallpaper as an RGB uint8 array."""
    _setup(w, h)
    img = SETS[direction][time]()
    img = img + np.tile(_BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w, None] / 255
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
