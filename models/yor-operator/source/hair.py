"""Shaggy layered hair, brows and lashes as strands. Grown in the rest pose and carried by the head bone."""

from kit import *
from scipy.ndimage import gaussian_filter, median_filter
from scipy.interpolate import RegularGridInterpolator
import sys

nzr = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
C0 = np.array([0, -0.045, 1.705])
rng = np.random.default_rng(11)
_hf = BF[(BV[BF][:, :, 2] > 1.50).all(1)]
HS = Surf(BV, _hf)
_az = np.radians(np.arange(-180, 181, 5.0))
_el = np.radians(np.arange(-60, 91, 5.0))


def dirs(az, el):
    return np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], -1)


_R = np.array(
    [
        [
            (lambda h: np.linalg.norm(h[0] - C0) if h else 0.10)(HS.ray(C0 + dirs(a, e) * 0.35, -dirs(a, e), 0.33))
            for e in _el
        ]
        for a in _az
    ]
)
_R[-1] = _R[0]
_R = np.minimum(_R, 0.150)
_R = gaussian_filter(median_filter(_R, 3, mode="nearest"), 0.8, mode="nearest")
_f = RegularGridInterpolator((_az, _el), _R, bounds_error=False, fill_value=None)


def h_of(p):
    d = p - C0
    r = np.linalg.norm(d, axis=-1)
    el = np.arcsin(np.clip(d[..., 2] / r, -1, 1))
    az = np.arctan2(d[..., 0], -d[..., 1])
    return r - _f(np.stack([az, el], -1))


def n_of(p):
    e = 2e-3
    g = np.stack([h_of(p + np.eye(3)[k] * e) - h_of(p - np.eye(3)[k] * e) for k in range(3)], -1)
    return nzr(g)


def azel(p):
    d = p - C0
    return np.degrees(np.arctan2(d[..., 0], -d[..., 1])), d[..., 2]


HLX = np.array([0, 15, 30, 42, 52, 62, 72, 84, 96, 108, 120, 135, 150, 165, 180.0])
HLZ = np.array(
    [1.752, 1.754, 1.757, 1.752, 1.738, 1.722, 1.694, 1.676, 1.690, 1.672, 1.640, 1.606, 1.590, 1.584, 1.582]
)


def hairline(az):
    return np.interp(np.abs(az), HLX, HLZ)


CROWN = C0 + np.array([0.012, 0.052, 0.110])
# headband: height of the pad above the scalp, by angle in the xz plane
_pad = np.vstack([q["V"] for q in pickle.load(open("parts_head.pkl", "rb")) if q["name"] == "Headset pad"])
YB = float(_pad[:, 1].mean())
_pr = np.hypot(_pad[:, 0] - C0[0], _pad[:, 2] - C0[2])
_pa = np.arctan2(_pad[:, 0], _pad[:, 2] - C0[2])
_pb = np.linspace(-2, 2, 41)
_pi = np.array([_pr[np.abs(_pa - b) < 0.12].min() if (np.abs(_pa - b) < 0.12).any() else np.nan for b in _pb])
_pi = np.interp(_pb, _pb[np.isfinite(_pi)], _pi[np.isfinite(_pi)])


def h_cap(p):
    """Greatest height the hair may stand above the scalp near the headband."""
    a = np.arctan2(p[..., 0], p[..., 2] - C0[2])
    r = np.interp(a, _pb, _pi)
    d = np.abs(p[..., 1] - YB)
    rp = np.linalg.norm(p - C0, axis=-1)
    rs = rp - h_of(p)
    return np.maximum(r - rs - 0.0015, 0.003) + np.maximum(d - 0.0155, 0) * 1.75


def roots(n, seed=3, rmin=None):
    r = np.random.default_rng(seed)
    F, S = refine(_hf, len(BV), 1)
    V = S @ BV
    T3 = np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
    a, b, c = (V[T3[:, k]] for k in range(3))
    A = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    k = r.choice(len(T3), n * 9, p=A / A.sum())
    u = r.random((n * 9, 2))
    u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
    P = a[k] + (b[k] - a[k]) * u[:, :1] + (c[k] - a[k]) * u[:, 1:]
    az, _ = azel(P)
    ear = (np.abs(P[:, 0]) > 0.070) & (P[:, 2] < 1.70) & (P[:, 1] > -0.040) & (P[:, 1] < 0.020)
    ok = (P[:, 2] > hairline(az) + 0.0015 * np.sin(az * 0.9)) & ~ear & (np.abs(h_of(P)) < 0.012)
    P = P[ok]
    if rmin:  # blue-noise thinning
        from scipy.spatial import cKDTree

        keep = np.ones(len(P), bool)
        T = cKDTree(P)
        for i in range(len(P)):
            if keep[i]:
                j = np.array(T.query_ball_point(P[i], rmin))
                keep[j[j > i]] = False
        P = P[keep]
    return P


def grow(P0, seed=5, n=26, Lmax=0.185, wild=1.0):
    r = np.random.default_rng(seed)
    N = len(P0)
    p = P0.copy()
    n0 = n_of(p)
    az0, z0 = azel(P0)
    el = np.clip((P0[:, 2] - 1.60) / 0.20, 0, 1)
    lay = 0.15 + 0.85 * el**1.3
    step = Lmax / (n - 1)
    out = [p.copy()]
    jit = r.normal(size=(N, 3))
    lift = r.uniform(0.55, 1.25, N) * (0.55 + 0.45 * el)
    layer = lay * r.uniform(0.35, 1.20, N)

    def flow(p, nn):
        d = p - CROWN
        t = d - (d * nn).sum(1, keepdims=True) * nn
        dist = np.linalg.norm(t, axis=1, keepdims=True)
        t = nzr(t)
        sw = np.cross(nn, t)
        t = t + sw * 0.55 * np.exp(-((dist / 0.055) ** 2))
        az, _ = azel(p)
        fr = SM(70, 25, np.abs(az))[:, None] * SM(1.86, 1.72, p[:, 2])[:, None]
        side = np.where(p[:, 0] > -0.012, 1.0, -1.0)[:, None]
        t = t + fr * np.array([1.0, 0, 0]) * side * 0.30
        t = t - (t * nn).sum(1, keepdims=True) * nn
        return nzr(t)

    d = nzr(n0 * lift[:, None] * 1.15 + flow(p, n0) * 0.75 + jit * 0.16 * wild)
    for k in range(1, n):
        s = k / (n - 1)
        nn = n_of(p)
        h = h_of(p)
        f = flow(p, nn)
        g = np.array([0, 0, -1.0])
        free = SM(1.705, 1.655, p[:, 2])[:, None]
        up = (np.maximum(0, 1 - s / 0.20) * lift)[:, None]
        t = (
            f * (1.0 - 0.6 * free)
            + g * (0.22 + 0.95 * s + 1.1 * free)
            + nn * (up * 1.2 + 0.10 * (1 - s))
            + jit * 0.10 * wild
        )
        d = nzr(d + (nzr(t) - d) * (0.26 + 0.10 * s))
        p = p + d * step
        h = h_of(p)
        nn = n_of(p)
        lo = (0.0060 + 0.0430 * layer) * SM(0, 0.18, s) * (1 - 0.30 * free[:, 0]) + 0.0012
        cap = h_cap(p)
        lo = np.minimum(lo, cap * 0.92)
        push = np.where(h < lo, lo - h, 0) + np.where(h > cap, cap - h, 0)
        p = p + nn * push[:, None]
        out.append(p.copy())
    return np.stack(out, 1)


def cup_hit(p):
    return (np.abs(p[..., 0]) > 0.066) & (((p[..., 1] + 0.004) / 0.0410) ** 2 + ((p[..., 2] - 1.660) / 0.0500) ** 2 < 1)


CZX = np.array([0, 14, 26, 38, 50, 62, 74, 90, 104, 118, 135, 150, 180.0])
CZZ = np.array([1.688, 1.686, 1.680, 1.668, 1.645, 1.630, 1.628, 1.66, 1.600, 1.578, 1.560, 1.552, 1.548])


def cut(G, seed=7, zoff=0.0, spread=0.011, Lr=(0.62, 1.0)):
    """Haircut: end every lock at a height that depends on where it falls."""
    r = np.random.default_rng(seed)
    N, n = G.shape[:2]
    az, _ = azel(G)
    zc = np.interp(np.abs(az), CZX, CZZ) + r.normal(0, spread, N)[:, None] + zoff
    long = (r.random(N) < 0.10)[:, None]
    zc = zc - long * 0.018
    stop = (G[..., 2] < zc) | cup_hit(G)
    L = np.r_[0:n] / (n - 1)
    lim = r.uniform(*Lr, N)[:, None]
    stop |= L[None] > lim
    first = np.where(stop.any(1), stop.argmax(1), n - 1).astype(float)
    first = np.maximum(first, 3)
    return first


def trim(G, first, n):
    N, m = G.shape[:2]
    s = np.linspace(0, 1, n)[None] * first[:, None]
    i = np.clip(s.astype(int), 0, m - 2)
    f = (s - i)[..., None]
    a = np.take_along_axis(G, i[..., None], 1)
    b = np.take_along_axis(G, i[..., None] + 1, 1)
    return a * (1 - f) + b * f


def style(G, seed=9, wave=1.0, flick=1.0):
    """Waves and flicked ends."""
    r = np.random.default_rng(seed)
    N, n = G.shape[:2]
    s = np.linspace(0, 1, n)[None]
    T = nzr(np.gradient(G, axis=1))
    nn = n_of(G.reshape(-1, 3)).reshape(G.shape)
    B_ = nzr(np.cross(T, nn))
    L = np.linalg.norm(np.diff(G, axis=1), axis=2).sum(1)[:, None]
    A = r.uniform(0.0035, 0.0100, N)[:, None] * wave * SM(0.12, 0.6, s) * np.minimum(L / 0.09, 1.2)
    fr = L / r.uniform(0.070, 0.115, N)[:, None]
    ph = r.uniform(0, 6.28, N)[:, None]
    w = 2 * np.pi * fr * s + ph
    side = r.choice([-1, 1], N)[:, None]
    e = np.clip((s - 0.60) / 0.40, 0, 1) ** 2
    am = r.uniform(0.0, 1.0, N)[:, None] ** 1.2 * 0.038 * flick * np.minimum(L / 0.08, 1.2)
    az, _ = azel(G)
    front = SM(48, 20, np.abs(az))
    am = am * (1 - 0.55 * front)
    sw = r.normal(0, 0.75, N)[:, None] * 0.024 * flick
    return G + B_ * (A * np.sin(w) + e * sw)[..., None] + nn * (A * 0.55 * np.cos(w) * side + e * am)[..., None]


def clump(G, m, rc, seed=13, frizz=1.0, sub=4, tip=0.10, npt=None):
    """Turn each guide lock into m strands that gather towards the tip."""
    r = np.random.default_rng(seed)
    N, n = G.shape[:2]
    s = np.linspace(0, 1, n)
    T = nzr(np.gradient(G, axis=1))
    ref = n_of(G[:, 0])
    U = nzr(ref[:, None] - (ref[:, None] * T).sum(-1, keepdims=True) * T)
    Vv = np.cross(T, U)
    out = np.empty((N, m, n, 3), np.float32)
    sc = r.uniform(0.75, 1.3, N)
    subc = r.normal(size=(N, sub, 2)) * 0.55
    k = r.integers(0, sub, (N, m))
    base = np.take_along_axis(subc, k[..., None], 1) + r.normal(size=(N, m, 2)) * 0.42
    rad = rc * (np.interp(s, [0, 0.22, 0.5, 0.8, 1], [1.0, 0.86, 0.56, 0.27, tip]))
    fz_ph = r.uniform(0, 6.28, (N, m, 2))
    fz_f = r.uniform(1.2, 3.0, (N, m, 1))
    fa = r.gamma(1.6, 0.00045, (N, m, 1)) * frizz
    cut_ = r.uniform(0.80, 1.0, (N, m))
    cut_[r.random((N, m)) < 0.12] *= 0.82
    for i in range(N):
        L = cut_[i][:, None] * s[None] * (n - 1)
        a = np.clip(L.astype(int), 0, n - 2)
        f = (L - a)[..., None]
        ip = lambda X: X[a] * (1 - f) + X[a + 1] * f
        g, u, v = ip(G[i]), ip(U[i]), ip(Vv[i])
        rr = np.interp(L / (n - 1), s, rad) * sc[i]
        o1 = base[i][:, :1] * rr * 0.75 + fa[i] * np.sin(fz_f[i] * 6.28 * s[None] + fz_ph[i][:, :1]) * SM(0, 0.3, s)
        o2 = base[i][:, 1:] * rr * 1.25 + fa[i] * np.cos(fz_f[i] * 5.1 * s[None] + fz_ph[i][:, 1:]) * SM(0, 0.3, s)
        out[i] = g + u * o1[..., None] + v * o2[..., None]
    return out.reshape(-1, n, 3)


def head(quality=1.0):
    P = roots(5200, 3, 0.0092)
    G = grow(P, 5)
    G = trim(G, cut(G), 20)
    G = style(G)
    full = clump(G, int(82 * quality), 0.0074, 13, 0.42, 3, 0.05)
    P2 = roots(2400, 21, 0.0125)
    G2 = grow(P2, 23, wild=1.9)
    G2 = trim(G2, cut(G2, 25, -0.005, 0.014, (0.55, 1.0)), 20)
    G2 = style(G2, 27, 1.35, 1.55)
    wisps = clump(G2, int(22 * quality), 0.0036, 29, 0.7, 2, 0.08)
    P3 = roots(int(1000 * quality), 31)
    G3 = grow(P3, 33, wild=2.0)
    G3 = trim(G3, cut(G3, 35, 0.002, 0.02, (0.28, 0.70)), 20)
    fly = style(G3, 37, 2.6, 1.2).astype(np.float32)
    S = np.concatenate([full, wisps, fly])
    print("guides", len(G), len(G2), "strands", len(S))
    return S, G, G2


def surf_curve(uvz, off=0.0004):
    """points on the face by (x, z) seen from the front"""
    out, nn = [], []
    for x, z in uvz:
        h = HS.ray((x, -1, z), (0, 1, 0), 1.2)
        n = h[1] if h[1][1] < 0 else -h[1]
        out.append(h[0] + n * off)
        nn.append(n)
    return np.array(out), np.array(nn)


def brows(m=430, seed=41):
    r = np.random.default_rng(seed)
    out = []
    ez = float((D["v"][14598:14670, 2].min() + D["v"][14598:14670, 2].max()) / 2)
    for s in (1, -1):
        t = r.beta(1.15, 1.25, m)
        x = 0.0130 + 0.0405 * t
        zc = ez + 0.0140 + 0.0070 * t - 0.0095 * np.clip(t - 0.62, 0, 1) ** 1.4 * 2.0
        w = 0.0044 * (1 - 0.62 * t**2.2) * (0.75 + 0.25 * SM(0, 0.10, t))
        q = r.uniform(-1, 1, m)
        z = zc + q * w * 0.62
        P, N = surf_curve(np.c_[s * x, z])
        ang = np.radians(np.interp(t, [0, 0.12, 0.35, 0.7, 1], [78, 52, 26, 8, -12]) - q * 12 + r.normal(0, 7, m))
        ln = np.interp(t, [0, 0.3, 1], [0.0068, 0.0088, 0.0070]) * r.uniform(0.75, 1.15, m)
        d = np.stack([s * np.cos(ang), np.zeros(m), np.sin(ang)], 1)
        d = nzr(d - (d * N).sum(1, keepdims=True) * N)
        u = np.linspace(0, 1, 8)[None, :, None]
        bend = np.cross(N, d) * (-s * 0.18)
        C = (
            P[:, None]
            + (d[:, None] * u + bend[:, None] * u**2 * 0.6) * ln[:, None, None]
            + N[:, None] * (np.sin(u * 2.4) * 0.0011)
        )
        out.append(C)
    return np.concatenate(out).astype(np.float32)


def lashes(seed=43):
    """Rooted on the lid rims found from the lash guide geometry."""
    r = np.random.default_rng(seed)
    v = D["v"]
    out = []
    info = {}
    for s, sd in ((1, "l"), (-1, "r")):
        for grp, up in ((f"helper-{sd}-eyelashes-1", 0), (f"helper-{sd}-eyelashes-2", 1)):
            ids = sorted({i for f, g in zip(D["faces"], D["groups"]) if g == grp for i in f})
            p = v[ids]
            c = np.array([s * abs(_EC[0]), _EC[1], _EC[2]])
            info[grp] = p[:, 2].mean() - c[2]
            top = p[:, 2].mean() > c[2]
            m = 95 if top else 48
            lo, hi = np.quantile(p[:, 0], [0.03, 0.97])
            xb = np.linspace(lo, hi, 9)
            rim = []
            for a in xb:
                k = np.abs(p[:, 0] - a) < (hi - lo) / 11
                q = p[k] if k.any() else p[np.argsort(np.abs(p[:, 0] - a))[:4]]
                rim.append(q[np.argmin(np.linalg.norm(q - c, axis=1))])
            rim = np.array(rim)
            t = r.random(m)
            base = np.stack([np.interp(t, np.linspace(0, 1, 9), rim[:, j]) for j in range(3)], 1)
            o = nzr(base - c)
            outx = (base[:, 0] - c[0]) / 0.016
            ln = (0.0072 if top else 0.0040) * r.uniform(0.7, 1.1, m) * (0.72 + 0.36 * SM(-1, 1, outx * s))
            d0 = nzr(
                o * 1.0 + np.array([0, -0.45, -0.10 if top else -0.25]) + np.stack([outx * 0.45, 0 * outx, 0 * outx], 1)
            )
            upv = np.array([0, -0.1, 1.0]) if top else np.array([0, -0.1, -0.6])
            u = np.linspace(0, 1, 8)[None, :, None]
            C = (
                base[:, None]
                + (d0[:, None] * u + (upv * (0.62 if top else 0.35))[None, None] * u**2) * ln[:, None, None]
            )
            out.append(C)
    print("lash groups", {k: round(float(x), 4) for k, x in info.items()})
    return np.concatenate(out).astype(np.float32)


_ev = D["v"][14598:14670]
_EC = (_ev.min(0) + _ev.max(0)) / 2
_EC[0] = abs(_EC[0])


def tame(S, a=0.152, b=0.186, y0=-0.050, seed=51):
    """Cut any strand where it leaves an egg-shaped envelope around the head; the edge is random so no cut line shows."""
    r = np.random.default_rng(seed)
    n = S.shape[1]
    k = r.normal(1.0, 0.055, len(S))[:, None]
    e = np.hypot(S[..., 0] / (a * k), (S[..., 1] - y0) / (b * k))
    out = e > 1
    bad = np.where(out.any(1))[0]
    t = np.linspace(0, 1, n)
    S = S.copy()
    for i in bad:
        j = max(int(np.argmax(out[i])), 6)
        u = t * t[j]
        S[i] = np.stack([np.interp(u, t, S[i][:, c]) for c in range(3)], 1)
    print("trimmed", len(bad), "of", len(S), "strands")
    return S.astype(np.float32)


if __name__ == "__main__":
    q = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    S, G, G2 = head(q)
    print(
        "extent",
        np.round(np.percentile(np.abs(S[..., 0]).max(1), [50, 90, 98, 100]), 3),
        np.round(np.percentile(S[..., 1], [0, 2, 98, 100]), 3),
    )
    S = tame(S)
    b, l = brows(), lashes()
    np.savez("hair.npz", hair=S, guides=G, guides2=G2, brows=b, lashes=l)
    print("saved", S.shape, b.shape, l.shape)
