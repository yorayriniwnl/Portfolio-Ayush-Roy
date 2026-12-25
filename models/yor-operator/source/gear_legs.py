"""Combat boots (rest pose) plus cargo pockets, knee pads and thigh strap (posed on the simulated trousers)."""

from kit import *
from scipy.ndimage import gaussian_filter1d, gaussian_filter
from scipy.interpolate import PchipInterpolator, RectBivariateSpline
from shapely.geometry import Polygon, LineString, box
from shapely import affinity as af
from shapely.ops import unary_union

nzr = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def foot_plan(s):
    """Sole outline (his left when s=+1) around the foot: x towards the outside, y forward negative."""
    c = np.array(
        [
            [-0.028, 0.040],
            [-0.034, 0.012],
            [-0.036, -0.030],
            [-0.040, -0.075],
            [-0.047, -0.125],
            [-0.047, -0.160],
            [-0.040, -0.196],
            [-0.024, -0.222],
            [-0.002, -0.232],
            [0.022, -0.224],
            [0.040, -0.200],
            [0.052, -0.165],
            [0.055, -0.128],
            [0.050, -0.085],
            [0.043, -0.040],
            [0.039, 0.005],
            [0.034, 0.040],
            [0.018, 0.062],
            [-0.004, 0.068],
            [-0.020, 0.058],
        ]
    )
    return Polygon(spline(c, 160, True) * [1, 1])


_lf = BF[(BV[BF][:, :, 2] < 0.40).all(1)]
_lf, _, (_lv,) = compact(_lf, BV)
_lf, _S = refine(_lf, len(_lv), 3)
DV = _S @ _lv  # dense lower legs for slicing


def boot(s):
    sd = "l" if s > 0 else "r"
    SD = sd.upper()
    G = dict(group="Boots")
    cx = 0.2015
    plan = foot_plan(s)
    w = lambda V: body_weights(V)
    zs = np.r_[np.arange(0.020, 0.115, 0.0045), np.arange(0.115, 0.283, 0.0075)]
    yf = PchipInterpolator(
        [0.020, 0.040, 0.055, 0.066, 0.076, 0.086, 0.098, 0.112, 0.130, 0.152, 0.180, 0.215, 0.250, 0.283],
        [
            -0.232,
            -0.232,
            -0.226,
            -0.214,
            -0.192,
            -0.163,
            -0.134,
            -0.112,
            -0.096,
            -0.085,
            -0.0785,
            -0.076,
            -0.077,
            -0.079,
        ],
    )
    wd = PchipInterpolator([0.020, 0.045, 0.065, 0.085, 0.110, 0.14], [1.0, 1.0, 0.93, 0.82, 0.76, 0.74])
    NT = 72
    th = np.linspace(0, 2 * np.pi, NT, endpoint=False)
    rings = []
    from scipy.spatial import ConvexHull

    side = DV[:, 0] * s > 0.05

    def leg_c(z):
        q = DV[side & (np.abs(DV[:, 2] - z) < 0.006)][:, :2] * [s, 1] - [cx, 0]
        q = q[q[:, 1] > -0.075]
        return q.min(0) * 0.5 + q.max(0) * 0.5

    LC = np.array([leg_c(z) for z in np.linspace(0.09, 0.28, 12)])
    LC = gaussian_filter1d(LC, 1.0, axis=0, mode="nearest")
    lc = lambda z: np.array([np.interp(z, np.linspace(0.09, 0.28, 12), LC[:, i]) for i in (0, 1)])
    print("leg centre", LC.round(3).tolist())
    for z in zs:
        P = DV[side & (np.abs(DV[:, 2] - z) < 0.005)][:, :2] * [s, 1] - [cx, 0]
        g = af.scale(plan, wd(z), 1, origin=(0.004, 0)).intersection(box(-1, float(yf(z)), 1, 1))
        if z > 0.055 and len(P) > 3:
            sel = P[P[:, 1] > -0.090]
            h = Polygon(sel[ConvexHull(sel).vertices]).buffer(0.0130 + 0.0035 * float(SM(0.18, 0.28, z)))
            sh = h if z > 0.125 else h.intersection(box(-1, float(yf(z)), 1, 1))
            k = float(SM(0.085, 0.135, z))
            g = sh if k > 0.999 else unary_union([sh, af.scale(g, 1 - 0.12 * k, 1 - 0.10 * k, origin=(0, 0.01))])
        rr = 0.020 if z > 0.05 else 0.012
        g = g.buffer(-rr).buffer(rr * 2).buffer(-rr)
        g = max(S2.polys(g), key=lambda p: p.area)
        m = float(SM(0.070, 0.125, z))
        c = np.array([0.002, float(np.interp(z, [0.02, 0.07, 0.12], [-0.075, -0.062, -0.030]))]) * (1 - m) + lc(z) * m
        R = 1.0
        pts = []
        for a in th:
            d = np.array([np.sin(a), -np.cos(a)])
            q = g.exterior.intersection(LineString([c, c + d]))
            q = [np.array(p.coords[0]) for p in (q.geoms if hasattr(q, "geoms") else [q])] if not q.is_empty else [c]
            pts.append(max(q, key=lambda p: np.linalg.norm(p - c)))
        rings.append(np.array(pts))
    A = np.array(rings)
    A = gaussian_filter(A, (1.3, 0.8, 0), mode=("nearest", "wrap", "nearest"))
    V = np.concatenate([A, np.broadcast_to(zs[:, None, None], A.shape[:2] + (1,))], 2)
    # creases across the instep and ankle
    xm = lambda X: np.stack([(X[..., 0] + cx) * s, X[..., 1], X[..., 2]], -1)
    N = np.cross(np.gradient(V, axis=1), np.gradient(V, axis=0))
    N = nzr(N)
    N *= np.sign((N * (V - V.mean(1, keepdims=True)))[..., :2].sum(-1).mean())
    z = V[..., 2]
    y = V[..., 1]
    cr = np.exp(-(((z - 0.128) / 0.030) ** 2)) * (
        -0.0012 * np.cos((z + 0.25 * y) * 330) - 0.0008 * np.cos((z - 0.15 * y) * 560 + 2)
    )
    cr += np.exp(-(((y + 0.128) / 0.022) ** 2)) * SM(0.06, 0.08, z) * SM(0.12, 0.10, z) * (-0.0010 * np.cos(y * 520))
    V = V + N * cr[..., None]
    nz_, nt = V.shape[:2]
    X = xm(V).reshape(-1, 3)
    F = [
        (i * nt + j, i * nt + (j + 1) % nt, (i + 1) * nt + (j + 1) % nt, (i + 1) * nt + j)
        for i in range(nz_ - 1)
        for j in range(nt)
    ]
    F = F if s > 0 else [f[::-1] for f in F]
    Part(f"Boot upper {SD}", X, F, "boot", W=w(X), sub=1, **G)
    S = Surf(X, F)
    # toe cap and heel counter: raised overlays cut from the same surface
    fc = np.array(F).reshape(nz_ - 1, nt, 4)

    def overlay(name, mask, off, mat):
        fs = [tuple(f) for f in fc.reshape(-1, 4) if mask[f].all()]
        u, inv = np.unique(np.array(fs), return_inverse=True)
        Nn = N.reshape(-1, 3) * [s, 1, 1]
        top = X[u] + Nn[u] * off
        f2 = inv.reshape(-1, 4)
        from collections import Counter

        C_, D_ = Counter(), {}
        for f in f2:
            for i in range(4):
                a, b = f[i], f[(i + 1) % 4]
                C_[(min(a, b), max(a, b))] += 1
                D_[(min(a, b), max(a, b))] = (a, b)
        E = [D_[k] for k, c in C_.items() if c == 1]
        n = len(u)
        base = X[u] - Nn[u] * 0.001
        sideF = [(b, a, a + n, b + n) for a, b in E]
        VV = np.vstack([top, base])
        Part(name, VV, [tuple(f) for f in f2] + sideF, mat, W=w(VV), bevel=0.0008, **G)

    yy, zz = V[..., 1].ravel(), V[..., 2].ravel()
    overlay(f"Toe cap {SD}", (yy < -0.150 - 0.10 * (zz - 0.05)) & (zz < 0.20), 0.0022, "boot")
    overlay(f"Heel counter {SD}", (yy > 0.012 + 0.25 * (zz - 0.02)) & (zz < 0.115), 0.0020, "boot")

    # sole: wedge with a heel block, lugs and a welt
    out = lambda b, n=120: resample(np.array(plan.buffer(b).exterior.coords)[:-1], n=n, closed=True)
    lv = [
        (0.0, -0.0035),
        (0.0015, -0.0012),
        (0.0060, 0.0012),
        (0.0150, 0.0028),
        (0.0200, 0.0030),
        (0.0228, 0.0018),
        (0.0236, -0.004),
    ]
    q = out(0)
    R_ = [np.c_[out(b), np.full(120, z)] for z, b in lv]
    R_ = [r[np.roll(np.arange(120), 0)] for r in R_]
    v, f = loft(R_, cap0=True, cap1=True)
    v = xm(v)
    f = f if s > 0 else [x[::-1] for x in f]
    Part(f"Sole {SD}", v, f, "sole", W=w(v), **G)
    P = out(0.0052, 170)
    lug = []
    for i in range(0, 170, 5):
        t = nz(P[(i + 1) % 170] - P[i - 1])
        n = np.array([t[1], -t[0]])
        n = n if n @ (P[i] - [0, -0.08]) > 0 else -n
        p = P[i] - n * 0.0030
        heel = p[1] > 0.004
        v, f = cube(0.0072, 0.0074, 0.0125 if not heel else 0.0150)
        R = np.array([[t[0], n[0], 0], [t[1], n[1], 0], [0, 0, 1]])
        lug.append((v @ R.T + np.array([p[0], p[1], 0.0066]), f))
    v, f = merge(*lug)
    v = xm(v)
    Part(f"Sole lugs {SD}", v, f, "sole", W=w(v), bevel=0.0008, **G)
    W0 = np.c_[out(0.0014, 150), np.full(150, 0.0250)]
    v, f = stitches(xm(W0), np.tile([0, 0, 1.0], (150, 1)), step=0.0052, r=0.0007, closed=True, lift=0.0)
    Part("Welt stitching", v, f, "thread_red", W=w(v), **G)
    v, f = tubep(xm(np.c_[out(-0.0010, 150), np.full(150, 0.0243)]), 0.0022, 6, True)
    Part(f"Welt {SD}", v, f, "boot", W=w(v), **G)
    # front centreline for tongue and laces
    fz = np.linspace(0.090, 0.262, 60)
    lat = np.linspace(-0.032, 0.032, 17)
    xl = lambda z: 0.002 * (1 - SM(0.09, 0.15, z)) + np.interp(z, np.linspace(0.09, 0.28, 12), LC[:, 0]) * SM(
        0.09, 0.15, z
    )
    H = np.array(
        [
            [
                (lambda h: h[0][1] if h else np.nan)(
                    S.ray(np.array([(cx + float(xl(z)) + x) * s, -0.40, z]), (0, 1, 0), 0.6)
                )
                for x in lat
            ]
            for z in fz
        ]
    )
    H = np.where(np.isfinite(H), H, np.nanmax(H))
    H = gaussian_filter(H, (1.2, 0.8))
    fy = RectBivariateSpline(fz, lat, H)

    def fp(x, z, off):
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        y = fy.ev(z, x)
        n = nzr(np.stack([fy.ev(z, x, dy=1) * 1.0, -np.ones_like(y), fy.ev(z, x, dx=1)], -1))
        p = np.stack([x + xl(z), y, z], -1) + n * np.asarray(off)[..., None]
        return np.stack([(p[..., 0] + cx) * s, p[..., 1], p[..., 2]], -1), n * [s, 1, 1]

    zt = np.linspace(0.093, 0.272, 30)
    P, n = fp(0 * zt, np.minimum(zt, 0.262), 0.0016 + 0 * zt)
    P[:, 2] = zt
    v, f = sweep(P, rrect(0.030, 0.0050, 0.002, 4), n)
    Part(f"Tongue {SD}", v, f, "boot", W=w(v), **G)
    for sg in (-1, 1):
        P, n = fp(sg * (0.0215 + 0 * zt[:-2]), zt[:-2], 0.0012 + 0 * zt[:-2])
        v, f = sweep(P, rrect(0.0150, 0.0034, 0.0014, 3), n)
        Part(f"Eyestay {SD}", v, f, "boot", W=w(v), **G)
        for dd in (-0.0060, 0.0060):
            line = fp(sg * (0.0215 + dd + 0 * zt[:-2]), zt[:-2], 0.0031 + 0 * zt[:-2])[0]
            v, f = stitches(line, n, step=0.0036, r=0.00036)
            Part("Eyestay stitching", v, f, "thread_dark", W=w(v), **G)
    ez = np.linspace(0.103, 0.256, 8)
    eye = []
    for z in ez:
        for sg in (-1, 1):
            p, n = fp(np.array([sg * 0.0205]), np.array([z]), np.array([0.0034]))
            t = nz(np.cross(n[0], [0, 0, 1]))
            R = basis(t, np.cross(n[0], t), n[0])
            v, f = tubep(np.c_[circ(0.0027, 14), np.zeros(14)], 0.0009, 6, True)
            eye.append((xf(v, R, p[0]), f))
    v, f = merge(*eye)
    Part("Eyelets", v, f, "steel", W=w(v), **G)
    L = []

    def lace(a, b, h):
        t = np.linspace(0, 1, 13)
        x = a[0] * (1 - t) + b[0] * t
        z = a[1] * (1 - t) + b[1] * t
        p, n = fp(x, z, 0.0040 + h * np.sin(np.pi * t))
        return tubep(p, 0.0019, 7, up=n, scale=None)

    L.append(lace((-0.0205, ez[0]), (0.0205, ez[0]), 0.0022))
    for i in range(7):
        L.append(lace((-0.0205, ez[i]), (0.0205, ez[i + 1]), 0.0024))
        L.append(lace((0.0205, ez[i]), (-0.0205, ez[i + 1]), 0.0044))
    # bow
    top = np.array([0, 0.258])
    for sg in (-1, 1):
        q = spline(
            np.array(
                [
                    [0, 0.258, 0.0075],
                    [sg * 0.012, 0.262, 0.0110],
                    [sg * 0.027, 0.250, 0.0095],
                    [sg * 0.030, 0.236, 0.0062],
                    [sg * 0.017, 0.243, 0.0072],
                    [0, 0.257, 0.0085],
                ]
            ),
            34,
        )
        p, n = fp(np.clip(q[:, 0], -0.032, 0.032), q[:, 1], q[:, 2])
        L.append(tubep(p, 0.0018, 7, up=n))
        q = spline(
            np.array(
                [
                    [0, 0.257, 0.0080],
                    [sg * 0.007, 0.246, 0.0085],
                    [sg * 0.010, 0.228, 0.0062],
                    [sg * 0.0125, 0.208, 0.0058],
                ]
            ),
            24,
        )
        p, n = fp(q[:, 0], q[:, 1], q[:, 2])
        L.append(tubep(p, 0.0018, 7, up=n))
    p, n = fp(np.array([0.0]), np.array([0.2575]), np.array([0.0088]))
    v, f = ball(0.0042, 2)
    L.append((v + p[0], f))
    v, f = merge(*L)
    Part(f"Laces {SD}", v, f, "lace", W=w(v), **G)

    # buckled straps over the ankle and the cuff
    def strap(z0, slope, wid, mat="leather2"):
        a = np.linspace(0, 2 * np.pi, 60, endpoint=False)
        pts = []
        q0 = lc(z0)
        yc = q0[1]
        xc = cx + q0[0]
        for q in a:
            d = np.array([np.sin(q) * s, -np.cos(q), 0])
            o = np.array([xc * s, yc, z0 + slope * (-np.cos(q))])
            h = S.ray(o + d * 0.3, -d, 0.3)
            r = (h[0] - o) @ d if h else np.nan
            pts.append(r)
        r = np.array(pts)
        ok = np.isfinite(r)
        r = np.interp(np.arange(60), np.where(ok)[0], r[ok], period=60)
        r = gaussian_filter1d(
            np.maximum(r + 0.0030, 0) + 0.0062 * np.exp(-((((a + np.pi) % (2 * np.pi) - np.pi) / 0.55) ** 4)),
            1.6,
            mode="wrap",
        )
        P = np.stack([xc * s + np.sin(a) * s * r, yc - np.cos(a) * r, z0 + slope * (-np.cos(a))], -1)
        n = nzr(np.stack([np.sin(a) * s, -np.cos(a), 0 * a], -1))
        v, f = sweep(P, rrect(wid, 0.0034, 0.0012, 3), n, closed=True)
        Part(f"Boot strap {SD}", v, f, mat, W=w(v), **G)
        for dd in (-wid * 0.36, wid * 0.36):
            v, f = stitches(P + n * 0.0018 + [0, 0, dd], n, step=0.0044, r=0.0004, closed=True)
            Part("Boot strap stitching", v, f, "thread_dark", W=w(v), **G)
        i = 10
        o, nn_ = P[i], n[i]
        t = nz(P[i + 1] - P[i - 1])
        put(
            "Boot buckle",
            buckle(wid * 1.35, wid * 1.35, 0.0021, 0.0045),
            o + nn_ * 0.0036,
            np.cross(t, nn_),
            t,
            nn_,
            W=w,
            **G,
        )
        i = 15
        o, nn_ = P[i], n[i]
        t = nz(P[i + 1] - P[i - 1])
        ex = np.cross(t, nn_)
        c = resample(rrect(wid * 1.10, 0.0070, 0.002, 3), n=18, closed=True)
        q = np.array([o + ex * x + nn_ * y for x, y in c])
        v, f = sweep(q, rrect(0.0070, 0.0014, 0.0005, 2), np.array([nz(p - o) for p in q]), closed=True)
        Part("Strap keeper", v, f, mat, W=w(v), **G)

    strap(0.150, -0.020, 0.0230)
    strap(0.232, 0.0, 0.0230)
    top = X.reshape(nz_, nt, 3)[-1]
    c = top.mean(0)
    v, f = tubep(top, 0.0056, 10, True, up=nzr(top - c))
    Part(f"Boot collar {SD}", v, f, "leather", W=w(v), **G)
    xb = (cx + lc(0.262)[0]) * s
    h = S.ray((xb, 0.4, 0.262), (0, -1, 0), 0.6)[0]
    P = np.array(
        [
            [xb, h[1] + 0.0025 + 0.010 * np.sin(np.pi * t), 0.245 + 0.052 * np.sin(np.pi * t * 0.5) if t < 1 else 0.297]
            for t in np.linspace(0, 1, 14)
        ]
    )
    v, f = sweep(P, rrect(0.0150, 0.0018, 0.0007, 2), (0, 1, 0.2))
    Part("Pull tab", v, f, "red_cloth", W=w(v), **G)


# ---- on the trousers --------------------------------------------------------
G = pickle.load(open("trousers.pkl", "rb"))
TPV, TPF, TPW = G["P2"], G["F2"], G["W2"]
TSP = Surf(TPV, TPF)
TRI = np.vstack([TPF[:, [0, 1, 2]], TPF[:, [0, 2, 3]]])
TT = bvh(TPV, TRI)


def tw(X):
    out = np.empty((len(X), TPW.shape[1]))
    for i, x in enumerate(X):
        p, n, k, _ = TT.find_nearest(Vector(x))
        t = TRI[k]
        a, b, c = TPV[t]
        q = np.array(p)
        A = np.array([[(b - a) @ (b - a), (b - a) @ (c - a)], [(b - a) @ (c - a), (c - a) @ (c - a)]])
        g = np.linalg.solve(A + np.eye(2) * 1e-14, [(q - a) @ (b - a), (q - a) @ (c - a)])
        out[i] = TPW[t[0]] * (1 - g.sum()) + TPW[t[1]] * g[0] + TPW[t[2]] * g[1]
    return lw(np.clip(out, 0, None))


class Leg:
    """Smooth cylinder around a posed limb: x = arc, y = along the limb, up positive."""

    def __init__(s, A, E, face, off=0.002, sm=(1.6, 1.6)):
        s.A, s.E = np.asarray(A, float), np.asarray(E, float)
        s.u = nz(s.A - s.E)
        s.L = np.linalg.norm(s.A - s.E)
        f = np.asarray(face, float)
        s.n = nz(f - (f @ s.u) * s.u)
        s.b = np.cross(s.u, s.n)
        s.t = np.linspace(-0.15, 1.15, 40)
        s.a = np.radians(np.arange(-180, 180, 7.5))
        R = np.full((40, len(s.a)), np.nan)
        for i, t in enumerate(s.t):
            for j, a in enumerate(s.a):
                o = s.A + (s.E - s.A) * t
                d = s.n * np.cos(a) + s.b * np.sin(a)
                h = TSP.ray(o + d * 0.001, d, 0.16)
                R[i, j] = (h[0] - o) @ d if h else np.nan
        m = np.nanmedian(R)
        R = np.where(np.isfinite(R), R, m)
        from scipy.ndimage import maximum_filter

        R = gaussian_filter(maximum_filter(R, (3, 3), mode=("nearest", "wrap")), sm, mode=("nearest", "wrap")) + off
        s.R = R
        s.f = RectBivariateSpline(s.t, np.r_[s.a, np.pi], np.c_[R, R[:, 0]], kx=2, ky=2)

    def at(s, a, t, h):
        a = (np.asarray(a) + np.pi) % (2 * np.pi) - np.pi
        r = s.f.ev(t, a) + h
        return (
            s.A
            + (s.E - s.A) * np.asarray(t)[..., None]
            + (np.cos(a)[..., None] * s.n + np.sin(a)[..., None] * s.b) * r[..., None]
        )

    def place(s, a0, t0):
        r0 = float(s.f.ev(t0, (a0 + np.pi) % (2 * np.pi) - np.pi))
        return lambda xy, h: s.at(a0 + xy[:, 0] / r0, t0 - xy[:, 1] / s.L, np.asarray(h))


def pp(name, V, F, mat, **k):
    Part(name, V, F, mat, W=tw(V), posed=True, group=k.pop("group", "Trousers gear"), **k)


def ppanel(name, g, pl, Th, r, mat, h=0.009, stitch=None, thread="thread_dark", k=4, z0=0.0):
    X, F = pillow(g, h, Th, r, k)
    pp(name, pl(X[:, :2], X[:, 2] + z0), F, mat)
    if stitch:
        q = outline(g, 0.004, stitch)
        P = pl(q, np.full(len(q), Th + z0))
        v, f = stitches(P, pl(q, np.full(len(q), Th + z0 + 0.01)) - P, step=0.0038, r=0.0004, closed=True)
        pp(name + " stitching", v, f, thread)


def pockets():
    J = HERO["P"]
    Rp = HERO["R"]
    for s, sd in ((1, "l"), (-1, "r")):
        Rt = Rp[f"thigh_{sd}"]
        L = Leg(J[f"thigh_{sd}"], J[f"calf_{sd}"], Rt @ np.array([s * 0.93, -0.36, 0]))
        pl = L.place(0.0, 0.56)
        w, h = 0.125, 0.150
        ppanel("Cargo pocket", rbox(w, h, 0.010), pl, 0.0200, 0.0110, "pants", h=0.011, stitch=0.0065)
        for x in (-0.022, 0.022):
            q = np.linspace(-h / 2 + 0.004, h / 2 - 0.02, 16)
            P = pl(np.c_[np.full(16, x), q], np.full(16, 0.0192))
            n = nzr(pl(np.c_[np.full(16, x), q], np.full(16, 0.05)) - P)
            v, f = sweep(P, rrect(0.0075, 0.0030, 0.0014, 3), n)
            pp("Pocket pleat", v, f, "pants")
        fl = rpoly(
            [
                (-w / 2 - 0.004, h / 2 + 0.012),
                (w / 2 + 0.004, h / 2 + 0.012),
                (w / 2 + 0.004, h / 2 - 0.030),
                (w * 0.24, h / 2 - 0.047),
                (-w * 0.24, h / 2 - 0.047),
                (-w / 2 - 0.004, h / 2 - 0.030),
            ],
            0.006,
        )
        top = lambda xy, q: pl(xy, q + 0.0180 * SM(h / 2 + 0.012, h / 2 - 0.012, xy[:, 1]) + 0.0008)
        ppanel("Pocket flap", fl, top, 0.0048, 0.0032, "pants", h=0.009, stitch=0.0045, thread="thread_red")
        for x in (-0.034, 0.034):
            o = top(np.array([[x, h / 2 - 0.026]]), np.array([0.0046]))[0]
            o2 = top(np.array([[x, h / 2 - 0.026]]), np.array([0.02]))[0]
            n = nz(o2 - o)
            t = nz(np.cross(L.u, n))
            v, f = dome(0.0056, 0.0026)
            R = basis(t, np.cross(n, t), n)
            pp("Pocket snap", xf(v, R, o), f, "gunmetal")
        # moulded knee pad
        Rc = Rp[f"calf_{sd}"]
        k = J[f"calf_{sd}"]
        u1, u2 = nz(J[f"thigh_{sd}"] - k), nz(J[f"foot_{sd}"] - k)
        fwd = (Rt + Rc) @ np.array([0, -1.0, 0])
        Lk = Leg(k + u1 * 0.14, k + u2 * 0.14, fwd, off=0.003, sm=(2.2, 2.2))
        pk = Lk.place(0.0, 0.5)
        g = rpoly(
            [
                (-0.052, -0.055),
                (-0.034, -0.092),
                (0.034, -0.092),
                (0.052, -0.055),
                (0.058, 0.030),
                (0.040, 0.078),
                (-0.040, 0.078),
                (-0.058, 0.030),
            ],
            0.014,
        )
        ppanel("Knee pad", g, pk, 0.0125, 0.0095, "nylon2", h=0.010, stitch=0.0060)
        g2 = rpoly(
            [
                (-0.036, -0.045),
                (-0.022, -0.072),
                (0.022, -0.072),
                (0.036, -0.045),
                (0.041, 0.024),
                (0.026, 0.056),
                (-0.026, 0.056),
                (-0.041, 0.024),
            ],
            0.012,
        )
        X, F = pillow(g2, 0.008, 0.0085, 0.0075, 4)
        bulge = 0.0060 * np.exp(-((X[:, 0] / 0.034) ** 2) - ((X[:, 1] + 0.004) / 0.050) ** 2)
        pp("Knee shell", pk(X[:, :2], X[:, 2] + 0.0115 + bulge * (X[:, 2] > 0.001)), F, "polymer")
        for y in (-0.050, -0.026, 0.030):
            xx = np.linspace(-0.026, 0.026, 13)
            q = np.c_[xx, np.full(13, y) - 0.10 * (xx / 0.05) ** 2 * 0.05]
            b = 0.0060 * np.exp(-((q[:, 0] / 0.034) ** 2) - ((q[:, 1] + 0.004) / 0.050) ** 2)
            P = pk(q, 0.0115 + 0.0084 + b)
            n = nzr(pk(q, 0.06 + b) - P)
            v, f = sweep(P, rrect(0.0042, 0.0024, 0.0010, 2), n)
            pp("Knee rib", v, f, "rubber")
        rings = [(Lk, 0.5 - y / Lk.L) for y in (-0.066, 0.050)]
        if u1 @ u2 > -0.5:  # sitting: one strap goes round the thigh and one round the calf
            up, low = Leg(J[f"thigh_{sd}"], k, fwd), Leg(k, J[f"foot_{sd}"], fwd)
            rings = [(up, 1 - 0.062 / up.L), (low, 0.078 / low.L)]
        for Lg, t in rings:
            a = np.linspace(0.42, 2 * np.pi - 0.42, 46)
            P = Lg.at(a, np.full(46, t), np.full(46, 0.0010))
            n = nzr(Lg.at(a, np.full(46, t), np.full(46, 0.02)) - P)
            v, f = sweep(P, rrect(0.0220, 0.0026, 0.0010, 2), n)
            pp("Knee strap", v, f, "webbing")
    # thigh rig on his right: two straps and a small utility pouch
    Rt = Rp["thigh_r"]
    L = Leg(J["thigh_r"], J["calf_r"], Rt @ np.array([-0.55, -0.83, 0]))
    for t in (0.315, 0.400):
        a = np.linspace(0, 2 * np.pi, 64, endpoint=False)
        P = L.at(a, np.full(64, t), np.full(64, 0.0012))
        n = nzr(L.at(a, np.full(64, t), np.full(64, 0.02)) - P)
        v, f = sweep(P, rrect(0.0240, 0.0030, 0.0012, 2), n, closed=True)
        pp("Thigh strap", v, f, "webbing")
        i = 3
        o, nn_ = P[i], n[i]
        tg = nz(P[i + 1] - P[i - 1])
        [
            pp("Thigh buckle", xf(v, basis(np.cross(tg, nn_), tg, nn_), o + nn_ * 0.0032), f, m)
            for v, f, m in buckle(0.0300, 0.0260, 0.0020, 0.004)
        ]


if __name__ == "__main__":
    import sys

    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("all", "boots"):
        boot(1)
        boot(-1)
        pickle.dump([p.__dict__ for p in PARTS], open("parts_boots.pkl", "wb"))
        print("boots", len(PARTS), sum(len(p.V) for p in PARTS))
        PARTS.clear()
    if what in ("all", "pockets"):
        pockets()
        pickle.dump([p.__dict__ for p in PARTS], open("parts_legs.pkl", "wb"))
        print("legs", len(PARTS), sum(len(p.V) for p in PARTS))
