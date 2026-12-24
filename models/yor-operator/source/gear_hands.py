"""Armoured gloves, gauntlet cuffs, chronograph. Rest pose, carried by the hand and forearm weights."""

from kit import *
from scipy.ndimage import gaussian_filter1d, gaussian_filter
from garments import fore

RIG = Rig(B)
nzr = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
FING = ("thumb", "index", "middle", "ring", "pinky")


def glove_mesh(sd):
    hw = BW[:, [i for n, i in I.items() if n.endswith("_" + sd) and n.split("_")[0] in FING + ("hand",)]].sum(1)
    f = fore(BV, BW)
    ok = (hw > 0.5) | ((f > 0.90) & (BW[:, I[f"lowerarm_{sd}"]] > 0.3))
    F = BF[ok[BF].all(1)]
    F, u, (V, W) = compact(F, BV, BW)
    F, S = refine(F, len(V), 1)
    V, W = S @ V, lw(S @ W)
    T = bvh(BV, BF)
    tip = W[:, [I[f"{x}_03_{sd}"] for x in FING]].sum(1)
    V = smooth(V, F, 3, 0.5, keep=1 - tip * 0.9)  # soften nails away
    for _ in range(3):
        P, N = nearest(T, V)
        e = V - P
        l = np.linalg.norm(e, axis=1, keepdims=True)
        s = np.sign((e * N).sum(1))
        n = np.where(l > 1e-4, e / np.maximum(l, 1e-9) * s[:, None], N)
        n = np.where((n * N).sum(1, keepdims=True) > 0.3, n, N)
        V = smooth(P + n * 0.0019, F, 1, 0.5)
    # crease rings where the leather bunches at each joint
    N = normals(V, F)
    N *= np.sign((N * (V - P)).sum(1).mean())
    bump = np.zeros(len(V))
    for x in FING:
        for j in (2, 3):
            a, b = B[f"{x}_0{j}_{sd}"]["head"], B[f"{x}_0{j}_{sd}"]["tail"]
            u = nz(b - a)
            s = (V - a) @ u
            r = np.linalg.norm(V - a - s[:, None] * u, axis=1)
            bump += np.exp(-((r / 0.013) ** 4)) * (
                -0.0007 * np.exp(-((s / 0.0016) ** 2)) + 0.0004 * np.exp(-(((np.abs(s) - 0.0036) / 0.0016) ** 2))
            )
    return V + N * bump[:, None], F, W


class Limb:
    """Cylindrical coordinates around a bone, cast onto a surface."""

    def __init__(s, S, A, E, up, R=0.06):
        s.S, s.A, s.E = S, np.asarray(A, float), np.asarray(E, float)
        s.u = nz(s.E - s.A)
        s.L = np.linalg.norm(s.E - s.A)
        up = np.asarray(up, float)
        s.n = nz(up - (up @ s.u) * s.u)
        s.b = np.cross(s.u, s.n)
        s.R = R

    def hit(s, t, a):
        o = s.A + s.u * t * s.L
        d = s.n * np.cos(a) + s.b * np.sin(a)
        h = s.S.ray(o + d * s.R, -d, s.R)
        return (h[0] - o) @ d if h else np.nan

    def ring(s, t, k=36, off=0.0, hull=True, sm=1.2):
        a = np.linspace(0, 2 * np.pi, k, endpoint=False)
        r = np.array([s.hit(t, x) for x in a])
        ok = np.isfinite(r)
        r = np.interp(np.arange(k), np.where(ok)[0], r[ok], period=k)
        if hull:
            from scipy.spatial import ConvexHull

            p = np.c_[r * np.cos(a), r * np.sin(a)]
            from shapely.geometry import LineString

            H = S2.Polygon(p[ConvexHull(p).vertices]).buffer(off)
            r = np.array(
                [
                    np.linalg.norm(
                        np.array(H.exterior.intersection(LineString([(0, 0), (np.cos(x), np.sin(x))])).coords[0])
                    )
                    for x in a
                ]
            )
        else:
            r = r + off
        return a, gaussian_filter1d(r, sm, mode="wrap")

    def pts(s, t, a, r):
        return (
            s.A
            + s.u * (np.asarray(t)[..., None] * s.L)
            + (np.cos(a)[..., None] * s.n + np.sin(a)[..., None] * s.b) * np.asarray(r)[..., None]
        )


def fingers(sd, S, dorsal, V):
    G = dict(group="Gloves")
    w = lambda n: dict(bone=n, **G)
    for x in FING:
        js = (1, 2, 3) if x != "thumb" else (2, 3)
        for j in js:
            b = B[f"{x}_0{j}_{sd}"]
            A, E = b["head"], b["tail"]
            up = dorsal
            if x == "thumb":
                r = nz(E - A)
                up = nz(np.cross(r, np.cross(dorsal, r)))
                up = rot(r, np.radians(38) * (1 if sd == "l" else -1)) @ up
            L = Limb(S, A, E, up, 0.035)
            r0 = np.nanmedian([L.hit(t, a) for t in (0.3, 0.5, 0.7) for a in (-0.5, 0, 0.5)])
            t0, t1 = (0.26, 0.90) if j == 1 else (0.17, 0.88) if j == 2 else (0.16, 0.84)
            nt, na = 9, 13
            am = 1.02 if j < 3 else 0.95
            H = np.array(
                [[L.hit(t, a) for a in np.linspace(-am * 1.15, am * 1.15, na)] for t in np.linspace(t0, t1, nt)]
            )
            H = np.where(np.isfinite(H), H, r0)
            H = gaussian_filter(H, (1.6, 1.2))
            from scipy.interpolate import RectBivariateSpline

            f = RectBivariateSpline(np.linspace(t0, t1, nt), np.linspace(-am * 1.15, am * 1.15, na), H, kx=2, ky=2)
            wid, le = 2 * am * r0, (t1 - t0) * L.L
            g = rbox(wid, le, min(wid, le) * 0.24)
            X, F = pillow(g, 0.0032, 0.0019, 0.0013, 3, 0.2)
            a = X[:, 0] / r0
            t = (t0 + t1) / 2 + X[:, 1] / L.L
            P = L.pts(t, a, f.ev(t, a) + 0.0004 + X[:, 2] + 0.0007 * np.exp(-((a / 0.35) ** 2)))
            flip = np.cross(L.b, L.u) @ L.n < 0
            F = F[:, ::-1] if flip else F
            Part(f"Finger plate {x} {j}", P, F, "glove_plate", **w(f"{x}_0{j}_{sd}"))


def handback(sd, S, dorsal, hd):
    """Knuckle guard and the riveted YA plate."""
    b = lambda n: B[f"{n}_{sd}"]["head"]
    wr = b("hand")
    kn = np.array([b("index_01"), b("middle_01"), b("ring_01"), b("pinky_01")])
    ez = dorsal
    ey = nz(hd - (hd @ ez) * ez)
    ex = np.cross(ey, ez)
    c = wr + (kn[1:3].mean(0) - wr) * 0.50

    def field(c, w, h, sm=1.6, n=17):
        from scipy.interpolate import RectBivariateSpline

        g = np.linspace(-1, 1, n)
        D0 = np.array(
            [
                [
                    (lambda q: (q[0] - c) @ ez if q else np.nan)(
                        S.ray(c + ex * x * w + ey * y * h + ez * 0.06, -ez, 0.10)
                    )
                    for y in g
                ]
                for x in g
            ]
        )
        D0 = np.where(np.isfinite(D0), D0, np.nanmin(D0))
        f = RectBivariateSpline(g * w, g * h, gaussian_filter(D0, sm))
        return lambda x, y: f.ev(x, y)

    def pl(c, f, z0=0.0):
        def g(xy, h):
            e = 1e-3
            x, y = xy[:, 0], xy[:, 1]
            z = f(x, y)
            n = nzr(-((f(x + e, y) - z) / e)[:, None] * ex - ((f(x, y + e) - z) / e)[:, None] * ey + ez)
            return c + x[:, None] * ex + y[:, None] * ey + z[:, None] * ez + n * (h + z0)[:, None]

        return g

    f = field(c, 0.042, 0.040, 2.4)
    K = dict(bone=f"hand_{sd}", group="Gloves")
    g = rpoly(
        [(-0.0275, -0.026), (0.0275, -0.026), (0.0300, 0.010), (0.0255, 0.0265), (-0.0255, 0.0265), (-0.0300, 0.010)],
        0.006,
    )
    base = pl(c, f, 0.0006)
    X, F = pillow(g, 0.0042, 0.0038, 0.0024, 3, 0.3)
    Part("Hand plate", base(X[:, :2], X[:, 2]), F, "glove_plate", **K)
    rim = g.difference(g.buffer(-0.0052))
    X, F = pillow(rim, 0.0022, 0.0014, 0.0010, 2, 0.3)
    Part("Hand plate rim", base(X[:, :2], X[:, 2] + 0.0036), F, "leather", **K)
    q = outline(g, 0.0098, 0.0026)
    P = base(q, np.full(len(q), 0.0049))
    up = nzr(base(q, np.full(len(q), 0.02)) - P)
    rv = []
    for p, n in zip(P, up):
        t = nz(np.cross(n, ey))
        v, ff = ball(0.0014, 1)
        rv.append((xf(v * [1, 1, 0.7], basis(t, np.cross(n, t), n), p), ff))
    v, ff = merge(*rv)
    Part("Hand plate rivets", v, ff, "steel", **K)
    X, T = S2.solid(S2.ya(), 0.08, 0.0008 / 0.030, 0.4)
    Part(
        "Hand YA",
        base(X[:, :2] * 0.0300 * (1 if sd == "l" else -1) + [0, 0.0002], X[:, 2] * 0.030 + 0.0038),
        T,
        "red_print",
        smooth=False,
        **K,
    )
    # molded knuckles
    k0 = kn.mean(0)
    f2 = field(k0, 0.052, 0.020, 1.2)
    base2 = pl(k0, f2, 0.0004)
    kx = np.array([(k - k0) @ ex for k in kn])
    ky = np.array([(k - k0) @ ey for k in kn])
    lo, hi = kx.min() - 0.0105, kx.max() + 0.0105
    cy = lambda x: np.interp(x, np.sort(kx), ky[np.argsort(kx)])
    xs = np.linspace(lo, hi, 15)
    g = rpoly([(x, cy(x) - 0.0115) for x in xs] + [(x, cy(x) + 0.0085) for x in xs[::-1]], 0.004)
    X, F = pillow(g, 0.0028, 0.0022, 0.0016, 3, 0.25)
    bump = sum(
        0.0046 * np.exp(-(((X[:, 0] - a) / 0.0066) ** 2) - ((X[:, 1] - b + 0.0010) / 0.0072) ** 2)
        for a, b in zip(kx, ky)
    )
    W = body_weights(base2(X[:, :2], X[:, 2]))
    Part("Knuckle guard", base2(X[:, :2], X[:, 2] + bump * (X[:, 2] > 0.0004)), F, "glove_plate", W=W, group="Gloves")
    q = outline(g, 0.003, 0.0015)
    P = base2(q, np.full(len(q), 0.0019))
    v, ff = stitches(P, base2(q, np.full(len(q), 0.01)) - P, step=0.0028, r=0.0003, closed=True)
    Part("Knuckle stitching", v, ff, "thread_dark", W=body_weights(v), group="Gloves")


def front_dir(sd, d):
    return HERO["R"][f"lowerarm_{sd}"].T @ nz(d)


def cuffs(sd, dorsal):
    """Stacked leather bands with steel buckles."""
    A, E = B[f"lowerarm_{sd}"]["head"], B[f"hand_{sd}"]["head"]
    S = Surf(BV, BF)
    fd = front_dir(sd, (-0.35, -0.94, 0.05) if sd == "r" else (0.05, -0.98, 0.18))
    L = Limb(S, A, E, fd, 0.09)
    G = dict(group="Gauntlets")

    def band(t0, t1, off, th, mat, flare=0.0, strap=True, buck=True, name="Gauntlet band", edge=True, kw=None):
        k = 44
        ts = np.linspace(t0, t1, 7)
        a, ra = L.ring(t0, k, off)
        _, rb = L.ring(t1, k, off)
        rr = lambda t: ra + (rb - ra) * (t - t0) / (t1 - t0) + flare * (1 - (t - t0) / (t1 - t0)) ** 2
        out = [
            L.pts(np.full(k, t), a, rr(t) + th * (0.35 if i in (0, 6) else 0.8 if i in (1, 5) else 1.0))
            for i, t in enumerate(ts)
        ]
        inn = [L.pts(np.full(k, t), a, rr(t) - 0.001) for t in (ts[-1], ts[0])]
        V, F = loft(out + inn + [out[0]])
        n = len(V) - k
        F = [tuple(int(i) % n if i >= n else i for i in f) for f in F]
        Part(name, V[:n], F, mat, W=body_weights(V[:n]), sub=1, **G)
        if edge:
            for t in (t0 + (t1 - t0) * 0.13, t1 - (t1 - t0) * 0.13):
                P = resample(L.pts(np.full(k, t), a, rr(t) + th * 0.93), step=0.004, closed=True)
                N = nzr(P - (A + L.u * t * L.L))
                v, f = stitches(P, N, step=0.0036, r=0.00036, closed=True)
                Part("Gauntlet stitching", v, f, "thread_dark", W=body_weights(v), **G)
        if strap:
            t = (t0 + t1) / 2
            r = rr(t) + th + 0.0012
            P = L.pts(np.full(k, t), a, r)
            N = nzr(P - (A + L.u * t * L.L))
            v, f = sweep(P, rrect(0.0135, 0.0026, 0.0010, 3), N, closed=True)
            Part("Gauntlet strap", v, f, "leather2", W=body_weights(v), **G)
            o = P[0]
            n = N[0]
            tan = nz(P[1] - P[-1])
            put(
                "Gauntlet buckle",
                buckle(0.0205, 0.0230, 0.0016, 0.0032),
                o + n * 0.0024,
                np.cross(tan, n),
                tan,
                n,
                W=body_weights,
                **G,
            )
            kp = 5
            o = P[kp]
            n = N[kp]
            tan = nz(P[kp + 1] - P[kp - 1])
            ex = np.cross(tan, n)
            c = resample(rrect(0.0165, 0.0056, 0.0014, 3), n=18, closed=True)
            q = np.array([o + ex * x + n * y for x, y in c])
            v, f = sweep(q, rrect(0.0052, 0.0012, 0.0004, 2), np.array([nz(p - o) for p in q]), closed=True)
            Part("Strap keeper", v, f, "leather2", W=body_weights(v), **G)
            for m in (-9, -7):
                o, n = P[m], N[m]
                v, f = dome(0.0021, 0.0011, 12)
                tan = nz(P[m + 1] - P[m - 1])
                put("Gauntlet rivet", [(v, f, "steel")], o + n * 0.0012, np.cross(tan, n), tan, n, W=body_weights, **G)
        return L, rr

    if sd == "l":
        band(0.640, 0.752, 0.0145, 0.0042, "croc", 0.003)
        band(0.762, 0.872, 0.0135, 0.0042, "croc")
        band(0.884, 0.992, 0.0110, 0.0042, "croc")
    else:
        band(0.640, 0.752, 0.0145, 0.0042, "croc", 0.003)
        band(0.905, 1.000, 0.0092, 0.0036, "croc")
        watch(L)


def watch(L):
    """Chronograph on a steel bracelet, worn over the cuff, turned a little towards the viewer."""
    sd = "r"
    G = dict(group="Watch")
    t = 0.828
    ds = -RIG.palm(sd)[0]
    f = front_dir(sd, (0, -1, 0))
    up = nz(ds * 0.62 + f * 0.50)
    L = Limb(L.S, L.A, L.E, up, 0.09)
    k = 40
    a, r = L.ring(t, k, 0.0125)
    W = np.eye(len(names))[I["lowerarm_r"]] * 0.6 + np.eye(len(names))[I["hand_r"]] * 0.4
    w = lambda V: np.tile(W, (len(V), 1))
    P = resample(L.pts(np.full(len(a), t), a, r), n=240, closed=True)
    cen = L.A + L.u * t * L.L
    N = nzr(P - cen)
    o0 = P[0]
    n0 = nz(N[0])
    ax = L.u
    ex = nz(np.cross(ax, n0))
    per = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
    step = per / 240
    pitch = 0.0062
    hs = 0.0225
    s = np.arange(hs, per - hs, pitch)
    link, mid = [], []
    for x in s:
        i = int(round(x / step)) % 240
        tan = nz(P[(i + 2) % 240] - P[i - 2])
        n = nz(np.cross(ax, tan))
        n = n if n @ N[i] > 0 else -n
        R = basis(ax, tan if np.cross(ax, tan) @ n > 0 else -tan, n)
        taper = 1 - 0.22 * np.sin(np.pi * x / per)
        for xx, ww, hh, lst in (
            (-0.0066, 0.0062, 0.0030, link),
            (0, 0.0062, 0.0034, mid),
            (0.0066, 0.0062, 0.0030, link),
        ):
            v, ff = cube(ww * taper, pitch * 0.90, hh)
            lst.append((xf(v + [xx * taper, 0, 0], R, P[i]), ff))
    v, ff = merge(*link)
    Part("Bracelet", v, ff, "gunmetal", W=w(v), bevel=0.0005, **G)
    v, ff = merge(*mid)
    Part("Bracelet centre", v, ff, "black_ceramic", W=w(v), bevel=0.0005, **G)
    R = basis(ex, ax, n0) if np.cross(ex, ax) @ n0 > 0 else basis(-ex, ax, n0)
    o = o0 + n0 * 0.0020
    q = lambda V: xf(V, R, o)
    C = lambda name, r1, z0, z1, mat, k=48, r2=None, bv=0: (
        lambda v, f: Part(name, q(v + [0, 0, (z0 + z1) / 2]), f, mat, W=w(v), bevel=bv, **G)
    )(*cyl(r1, z1 - z0, k, r2))
    # case with lugs, bezel, dial, crystal
    C("Watch case", 0.0205, -0.0030, 0.0062, "steel", bv=0.0009)
    (lambda vf: Part("Watch bezel", q(vf[0]), vf[1], "black_ceramic", W=w(vf[0]), **G))(
        loft(
            [
                np.c_[circ(rr, 56), np.full(56, zz)]
                for rr, zz in ((0.0205, 0.0062), (0.0204, 0.0070), (0.0186, 0.0086), (0.0178, 0.0086), (0.0176, 0.0070))
            ]
        )
    )
    v, f = tubep(np.c_[circ(0.0183, 56), np.full(56, 0.0086)], 0.0009, 8, True)
    Part("Bezel ring", q(v), f, "steel_polished", W=w(v), **G)
    C("Watch dial", 0.0176, 0.0066, 0.0076, "dial")
    b = []
    for h in range(60):
        a1 = h * np.pi / 30
        big = h % 5 == 0
        v, f = cube(0.0011 if big else 0.0004, 0.0032 if big else 0.0014, 0.0004)
        b.append((xf(v + [0, 0.0154 if big else 0.0163, 0.0078], rot([0, 0, 1], -a1)), f))
    v, f = merge(*b)
    Part("Dial markers", q(v), f, "lume", W=w(v), smooth=False, **G)
    b = []
    for x, y in ((-0.0075, 0), (0.0075, 0), (0, -0.0078)):
        v, f = tubep(np.c_[circ(0.0040, 24) + [x, y], np.full(24, 0.0078)], 0.00028, 5, True)
        b.append((v, f))
        v, f = cube(0.0005, 0.0036, 0.0003)
        b.append((xf(v + [0, 0.0012, 0], rot([0, 0, 1], x * 300 + 1), (x, y, 0.0079)), f))
    v, f = merge(*b)
    Part("Sub-dials", q(v), f, "steel", W=w(v), **G)
    b = []
    for ang, ln, wd, z in ((-304, 0.0085, 0.0015, 0.0083), (-49, 0.0130, 0.0011, 0.0087)):
        v, f = cube(wd, ln, 0.0003)
        b.append((xf(v + [0, ln * 0.42, z], rot([0, 0, 1], np.radians(ang))), f))
    v, f = merge(*b)
    Part("Watch hands", q(v), f, "lume", W=w(v), smooth=False, **G)
    v, f = cube(0.0004, 0.0195, 0.0002)
    v2, f2 = cyl(0.0011, 0.0010, 12)
    v, f = merge((xf(v + [0, 0.0050, 0.0090], rot([0, 0, 1], np.radians(-150))), f), (v2 + [0, 0, 0.0088], f2))
    Part("Seconds hand", q(v), f, "red_print", W=w(v), smooth=False, **G)
    rings = [
        np.c_[circ(rr, 48), np.full(48, z)]
        for rr, z in ((0.0182, 0.0086), (0.0176, 0.0096), (0.0150, 0.0104), (0.0090, 0.0108), (0.0020, 0.0109))
    ]
    v, f = loft(rings, cap1=True)
    Part("Watch crystal", q(v), f, "crystal", W=w(v), **G)
    for yy, r1, ln in ((0, 0.0027, 0.0042), (0.0095, 0.0017, 0.0038), (-0.0095, 0.0017, 0.0038)):
        v, f = cyl(r1, ln, 16)
        xo = np.sqrt(0.0205**2 - yy**2) + ln * 0.4
        Part("Watch crown", q(v[:, [2, 1, 0]] * [1, 1, -1] + [xo, yy, 0.0018]), f, "steel", W=w(v), bevel=0.0004, **G)
    for sx in (-1, 1):
        for sy in (-1, 1):
            v, f = cube(0.0050, 0.0050, 0.0058)
            Part(
                "Watch lug",
                q(xf(v, rot([1, 0, 0], 0))[:, [1, 0, 2]] * [1, 1, 1] + [sx * 0.0195, sy * 0.0078, 0.0004]),
                f,
                "steel",
                W=w(v),
                bevel=0.0010,
                **G,
            )


def build():
    for sd in "lr":
        V, F, W = glove_mesh(sd)
        Part(f"Glove {sd.upper()}", V, F, "glove", W=W, sub=1, group="Gloves")
        S = Surf(V, F)
        pn, hd = RIG.palm(sd)
        d = -pn
        fingers(sd, S, d, V)
        handback(sd, S, d, hd)
        cuffs(sd, d)


if __name__ == "__main__":
    build()
    pickle.dump([p.__dict__ for p in PARTS], open("parts_hands.pkl", "wb"))
    print(len(PARTS), "parts", sum(len(p.V) for p in PARTS), "verts")
