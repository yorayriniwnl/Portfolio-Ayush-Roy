"""Plate carrier, shoulder harness, belt, pouches, shirt, jacket trims. Rest pose, seated on the pinned zones of the jacket."""

from kit import *
from garments import LIMB
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.interpolate import RegularGridInterpolator
from scipy.spatial import cKDTree

G = pickle.load(open("jacket.pkl", "rb"))
JV, JF, JW, JP = G["V2"], G["F2"], G["W2"], G["P2"]
BS = Surf(BV, BF)
TS = Surf(BV, BF[((LIMB(BW)[BF] < 0.35) & (np.abs(BV[BF][:, :, 0]) < 0.27)).all(1)])


class Torso:
    """Smooth wrap-around surface (angle, height) -> point. phi = 0 front, +90 his left, 180 back."""

    def __init__(s, off=0.013, hull=True, z0=0.90, z1=1.46):
        s.cy = -0.030
        s.zs = np.arange(z0, z1 + 1e-9, 0.01)
        s.ph = np.radians(np.arange(-180, 180, 4))
        R = np.full((len(s.zs), len(s.ph)), np.nan)
        for i, z in enumerate(s.zs):
            for j, p in enumerate(s.ph):
                d = np.array([np.sin(p), -np.cos(p), 0])
                h = TS.ray(np.array([0, s.cy, z]) + d * 0.6, -d, 0.6)
                if h:
                    R[i, j] = (h[0] - np.array([0, s.cy, z])) @ d + off
        for i in range(len(s.zs)):
            r = R[i]
            ok = np.isfinite(r)
            r = np.interp(np.arange(len(r)), np.where(ok)[0], r[ok], period=len(r)) if ok.any() else r
            if hull:
                from scipy.spatial import ConvexHull

                P = np.c_[r * np.sin(s.ph), -r * np.cos(s.ph)]
                H = P[ConvexHull(P).vertices]
                H = np.vstack([H, H[:1]])
                out = []
                for p in s.ph:
                    d = np.array([np.sin(p), -np.cos(p)])
                    best = 0
                    for a, b in zip(H[:-1], H[1:]):
                        M = np.array([d, a - b]).T
                        dt = np.linalg.det(M)
                        if abs(dt) > 1e-12:
                            t, u = np.linalg.solve(M, a)
                            if -1e-9 <= u <= 1 + 1e-9 and t > best:
                                best = t
                    out.append(best)
                r = np.array(out)
            R[i] = r
        R = gaussian_filter(np.where(np.isfinite(R), R, np.nanmean(R)), (1.6, 1.4), mode=("nearest", "wrap"))
        s.R = R
        ph = np.r_[s.ph, np.pi]
        s.f = RegularGridInterpolator(
            (s.zs, ph), np.c_[R, R[:, :1]], method="linear", bounds_error=False, fill_value=None
        )

    def r(s, p, z):
        p = (np.asarray(p) + np.pi) % (2 * np.pi) - np.pi
        return s.f(np.stack(np.broadcast_arrays(np.asarray(z, float), p), -1))

    def raw(s, p, z):
        r = s.r(p, z)
        return np.stack([r * np.sin(p), s.cy - r * np.cos(p), np.broadcast_to(z, r.shape)], -1)

    def at(s, p, z, off=0.0):
        p, z = np.broadcast_arrays(np.asarray(p, float), np.asarray(z, float))
        e = 0.02
        a = s.raw(p + e, z) - s.raw(p - e, z)
        b = s.raw(p, z + e) - s.raw(p, z - e)
        n = np.cross(a, b)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        return s.raw(p, z) + n * np.asarray(off)[..., None], n

    def phi(s, x, z, back=False):
        x = np.asarray(x, float)
        q = np.zeros_like(x)
        for _ in range(12):
            r = s.r(np.pi - q if back else q, z)
            q = np.arcsin(np.clip(x / r, -0.995, 0.995))
        return np.pi - q if back else q

    def front(s, z0, x0=0, off=0.0, back=False, rotz=0.0):
        """placement function for 2D art: x to the viewer's right, y up."""
        c, sn = np.cos(rotz), np.sin(rotz)

        def f(xy, h):
            u, v = xy[:, 0] * c - xy[:, 1] * sn, xy[:, 0] * sn + xy[:, 1] * c
            x = (-(u) if back else u) + x0
            z = v + z0
            return s.at(s.phi(x, z, back), z, h + off)[0]

        return f

    def wrap(s, p0, z0, off=0.0):
        """placement around the waist: x is arc length towards +phi."""

        def f(xy, h):
            r = float(np.ravel(s.r(np.array([p0]), np.array([z0])))[0])
            return s.at(p0 + xy[:, 0] / r, z0 + xy[:, 1], h + off)[0]

        return f


T = Torso()
# height -> spine weights, so rigid panels bend evenly with the back
_z = np.linspace(0.88, 1.50, 32)
_m = (np.abs(BV[:, 0]) < 0.11) & (LIMB(BW) < 0.05)
_w = np.array([BW[_m & (np.abs(BV[:, 2] - z) < 0.022)].mean(0) for z in _z])
_w = gaussian_filter1d(_w, 1.2, axis=0)
_w /= _w.sum(1, keepdims=True)


def spine_w(V):
    return lw(np.stack([np.interp(V[:, 2], _z, _w[:, k]) for k in range(_w.shape[1])], 1))


def strap_w(V):
    a = SM(1.36, 1.46, V[:, 2])[:, None]
    return lw((1 - a) * spine_w(V) + a * body_weights(V))


VG = dict(group="Vest")


def panel(
    name,
    g,
    place,
    Th,
    r,
    mat,
    h=0.009,
    W=spine_w,
    group="Vest",
    tape=None,
    stitch=None,
    k=4,
    lip=0.25,
    thread="thread_dark",
):
    X, F = pillow(g, h, Th, r, k, lip)
    V = place(X[:, :2], X[:, 2])
    Part(name, V, F, mat, W=W(V), group=group)
    if tape:
        q = outline(g, 0.006, r * 0.12)
        P = place(q, np.full(len(q), Th * 0.62))
        c = place(q, np.full(len(q), Th * 0.62 + 0.01))
        v, f = tubep(P, tape, 6, True, up=nzr(c - P))
        Part(name + " binding", v, f, "webbing", W=W(v), group=group)
    if stitch:
        q = outline(g, 0.004, stitch)
        P = place(q, np.full(len(q), Th))
        c = place(q, np.full(len(q), Th + 0.01))
        v, f = stitches(P, c - P, closed=True)
        Part(name + " stitching", v, f, thread, W=W(v), group=group)


def nzr(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def rib(name, place, x0, x1, y, w, off, mat="webbing", bulge=0.0016, cell=0.038, W=spine_w, group="Vest", th=0.0016):
    """One row of load-bearing webbing, tacked down at even intervals."""
    n = max(1, round((x1 - x0) / cell))
    xs = np.linspace(x0, x1, n * 6 + 1)
    b = bulge * np.sqrt(np.abs(np.sin(np.pi * (xs - x0) / (x1 - x0) * n)))
    prof = rrect(w, th, th * 0.45, 2)
    rings = []
    for x, bb in zip(xs, b):
        rings.append(place(np.c_[np.full(len(prof), x), y + prof[:, 0]], off + bb + th / 2 + prof[:, 1]))
    V, F = loft(rings, cap0=True, cap1=True)
    Part(name, V, F, mat, W=W(V), group=group)
    out = []
    for x in np.linspace(x0, x1, n + 1):
        for dx in (-0.0009, 0.0009):
            yy = np.linspace(y - w * 0.40, y + w * 0.40, 5)
            P = place(np.c_[np.full(5, x + dx), yy], np.full(5, off + th + 0.0003))
            c = place(np.c_[np.full(5, x + dx), yy], np.full(5, off + th + 0.0103))
            out.append(tubep(P, 0.00055, 4, up=nzr(c - P)))
    v, f = merge(*out)
    Part(name + " bartacks", v, f, "thread_dark", W=W(v), group=group)


def frame_at(place, x, y, h):
    """local axes of a placement function at (x, y)"""
    e = 1e-3
    q = np.array([[x, y], [x + e, y], [x, y + e]])
    P = place(q, np.full(3, h))
    ex, ey = nz(P[1] - P[0]), nz(P[2] - P[0])
    ez = nz(np.cross(ex, ey))
    return P[0], ex, nz(np.cross(ez, ex)), ez


def snap(place, x, y, h, r=0.0052, W=spine_w, group="Vest", mat="gunmetal"):
    o, ex, ey, ez = frame_at(place, x, y, h)
    v, f = dome(r, 0.0024)
    put("Snap", [(v, f, mat)], o, ex, ey, ez, W=W, group=group)
    v, f = cyl(r * 0.45, 0.0006, 12)
    put("Snap centre", [(v + [0, 0, 0.0025], f, "black")], o, ex, ey, ez, W=W, group=group)


PT = 0.024  # carrier thickness


def carrier():
    f = T.front(0.0)
    out = rpoly(
        [(-0.150, 1.008), (0.150, 1.008), (0.153, 1.232), (0.118, 1.338), (-0.118, 1.338), (-0.153, 1.232)], 0.016
    )
    panel("Front carrier", out, f, PT, 0.016, "nylon", tape=0.0021, stitch=0.012)
    for i, y in enumerate((1.152, 1.188, 1.224)):
        rib("Front MOLLE", f, -0.128, 0.128, y, 0.0235, PT + 0.0002, cell=0.0366)
    # loop field with the YOR name tape and a small emblem tag
    g = rbox(0.150, 0.040, 0.004, 0, 1.283)
    panel("Name field", g, f, 0.0022, 0.001, "velcro", h=0.012, k=2)
    X = rbox(0.128, 0.031, 0.003, 0, 1.283)
    panel(
        "Name tape",
        X,
        lambda xy, h: f(xy, h + PT + 0.0016),
        0.0018,
        0.0008,
        "patch",
        h=0.010,
        k=2,
        stitch=0.0016,
        thread="red_thread",
    )
    t = S2.text("YOR")
    b = t.bounds
    k = 0.0195 / (b[3] - b[1])
    from shapely import affinity as af

    t = af.scale(af.translate(t, -(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2), k * 1.35, k, origin=(0, 0))
    xx, tt = S2.solid(t, 0.004, 0.0010, 0.4)
    V = f(xx[:, :2] + [0, 1.283], xx[:, 2] + PT + 0.0036)
    Part("YOR name", V, tt, "red_thread", W=spine_w(V), smooth=False, **VG)
    # three magazine pouches with flaps, pull tabs and snaps
    for i, x in enumerate((-0.088, 0, 0.088)):
        g = rbox(0.077, 0.118, 0.007, x, 1.070)
        pl = lambda xy, h: f(xy, h + PT)
        panel("Magazine pouch", g, pl, 0.0300, 0.0105, "nylon2", h=0.010, stitch=None)
        for y in (1.040, 1.066):
            rib("Pouch webbing", pl, x - 0.034, x + 0.034, y, 0.0140, 0.0300, cell=0.034, bulge=0.0008)
        fl = rpoly(
            [
                (x - 0.040, 1.137),
                (x + 0.040, 1.137),
                (x + 0.040, 1.100),
                (x + 0.026, 1.078),
                (x - 0.026, 1.078),
                (x - 0.040, 1.100),
            ],
            0.005,
        )
        top = lambda xy, h, x=x: f(xy, h + PT + 0.0290 + 0.0030 * SM(1.137, 1.12, xy[:, 1]))
        panel("Pouch flap", fl, top, 0.0040, 0.003, "leather", h=0.008, k=3, stitch=0.0040)
        snap(top, x, 1.093, 0.0040)
        q = np.linspace(1.086, 1.058, 7)
        pth = top(np.c_[np.full(7, x), q], 0.0046 - 0.0036 * SM(1.080, 1.060, q))
        nn = nzr(top(np.c_[np.full(7, x), q], np.full(7, 0.02)) - top(np.c_[np.full(7, x), q], np.zeros(7)))
        v, ff = sweep(pth[4:], rrect(0.012, 0.0012, 0.0004, 2), nn[4:])
        Part("Pull tab", v, ff, "red_cloth", W=spine_w(v), **VG)
    # back
    b = T.front(0.0, back=True)
    out = rpoly(
        [(-0.145, 1.008), (0.145, 1.008), (0.148, 1.25), (0.112, 1.395), (-0.112, 1.395), (-0.148, 1.25)], 0.016
    )
    panel("Back carrier", out, b, PT, 0.016, "nylon", tape=0.0021, stitch=0.012)
    for y in (1.036, 1.072, 1.108):
        rib("Back MOLLE", b, -0.128, 0.128, y, 0.0235, PT + 0.0002, cell=0.0366)
    g = rbox(0.190, 0.170, 0.012, 0, 1.225)
    panel(
        "Back patch",
        g,
        lambda xy, h: b(xy, h + PT),
        0.0030,
        0.0015,
        "patch",
        h=0.010,
        k=2,
        stitch=0.004,
        thread="red_thread",
    )
    xx, tt = S2.solid(S2.ya(), 0.05, 0.0016 / 0.125, 0.4)
    V = b(xx[:, :2] * 0.125 + [0, 1.225], xx[:, 2] * 0.125 + PT + 0.0030)
    Part("Back YA", V, tt, "red_thread", W=spine_w(V), smooth=False, **VG)
    y = np.linspace(-0.045, 0.045, 15)
    P = b(np.c_[y, np.full(15, 1.352)], PT + 0.004 + 0.022 * np.sqrt(np.clip(1 - (y / 0.047) ** 2, 0, 1)))
    c = b(np.c_[y, np.full(15, 1.352)], np.full(15, 0.2))
    v, ff = sweep(P, rrect(0.022, 0.0065, 0.003, 4), nzr(c - P))
    Part("Drag handle", v, ff, "webbing", W=spine_w(v), **VG)
    # cummerbund: three bands each side with quick-release buckles
    for s in (-1, 1):
        for z in (1.040, 1.082, 1.124):
            ph = np.linspace(np.radians(50), np.radians(130), 25) * s
            P, n = T.at(ph, np.full(25, z), 0.0080)
            v, ff = sweep(P, rrect(0.0375, 0.0075, 0.003, 3), n)
            Part("Cummerbund", v, ff, "nylon", W=spine_w(v), **VG)
            P2, n2 = T.at(ph, np.full(25, z), 0.0127)
            v, ff = sweep(P2, rrect(0.0200, 0.0018, 0.0008, 2), n2)
            Part("Cummerbund webbing", v, ff, "webbing", W=spine_w(v), **VG)
        for z in (1.055, 1.108):
            o, n = T.at(np.array([np.radians(62) * s]), np.array([z]), 0.0150)
            ez = n[0]
            ey = np.array([0, 0, 1.0])
            ex = nz(np.cross(ey, ez))
            ey = np.cross(ez, ex)
            clip = []
            v, ff = cube(0.020, 0.027, 0.0062)
            clip.append((v + [0.011, 0, 0], ff, "polymer"))
            v, ff = cube(0.022, 0.0205, 0.0052)
            clip.append((v + [-0.008, 0, 0], ff, "polymer"))
            v, ff = cube(0.010, 0.0035, 0.0066)
            for yy in (-0.0128, 0.0128):
                clip.append((v + [-0.0055, yy, 0], ff, "polymer"))
            put("Quick-release buckle", clip, o[0], ex, ey, ez, W=spine_w, group="Vest", bevel=0.0012)


def strap_path(sx):
    """Centreline of a shoulder strap: up the chest plate, over the trapezius, down the back."""
    P = []
    ax = np.array([0, -0.022, 1.36])
    for a in np.radians(np.linspace(-62, 236, 90)):
        d = np.array([0, -np.cos(a), np.sin(a)])
        t = (np.degrees(a) + 62) / 298
        x = sx * (0.112 - 0.016 * SM(0.1, 0.45, t) - 0.004 * SM(0.5, 0.9, t))
        o = np.array([x, ax[1], ax[2]])
        h = BS.ray(o + d * 0.5, -d, 0.5)
        r = np.linalg.norm(h[0] - o) if h else np.nan
        p = o + d * (r + 0.0125)
        P.append(p)
    P = np.array(P)
    P = resample(gaussian_filter1d(P, 2.5, axis=0), n=120)
    return P


def harness():
    for s in (-1, 1):
        sd = "R" if s < 0 else "L"
        fr, bk = T.front(0.0), T.front(0.0, back=True)
        P = strap_path(s)
        top = P[(P[:, 2] > 1.385)]
        zf = np.linspace(1.176, 1.355, 16)
        A = fr(
            np.c_[np.full(16, s * 0.110) - s * 0.006 * SM(1.25, 1.355, zf), zf],
            PT + 0.0055 - 0.004 * SM(1.31, 1.355, zf),
        )
        zb = np.linspace(1.375, 1.30, 7)
        C = bk(np.c_[-np.full(7, s * 0.094), zb], np.full(7, PT + 0.0040))
        Q = np.vstack([A, top, C])
        Q = resample(Q, step=0.0065)
        Q = gaussian_filter1d(Q, 2.0, axis=0, mode="nearest")
        Tn = nzr(np.gradient(Q, axis=0))
        sidev = np.zeros_like(Q)
        sidev[:, 0] = 1
        N = nzr(np.cross(sidev, Tn))
        cen = np.array([0, -0.03, 1.33])
        N *= np.sign((N * (Q - cen)).sum(1).mean())
        N = nzr(gaussian_filter1d(N, 2, axis=0, mode="nearest"))
        v, ff = sweep(Q, rrect(0.0540, 0.0100, 0.0040, 4), N)
        Part(f"Shoulder strap {sd}", v, ff, "leather", W=strap_w(v), sub=0, group="Harness")
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
        pick = lambda l: (
            np.array([np.interp(l, L, Q[:, k]) for k in range(3)]),
            nz([np.interp(l, L, N[:, k]) for k in range(3)]),
            nz([np.interp(l, L, Tn[:, k]) for k in range(3)]),
        )
        for sg in (-1, 1):
            off = np.cross(Tn, N) * sg * 0.0232
            v, ff = stitches(Q + off + N * 0.0050, N, step=0.0044, r=0.00045)
            Part("Strap stitching", v, ff, "thread_dark", W=strap_w(v), group="Harness")
        v, ff = sweep(Q[1:-4] + N[1:-4] * 0.0068, rrect(0.0290, 0.0030, 0.0012, 3), N[1:-4])
        Part(f"Harness webbing {sd}", v, ff, "webbing", W=strap_w(v), group="Harness")
        for l0, w, h, kind in (
            (0.040, 0.046, 0.030, "roller"),
            (0.088, 0.046, 0.030, "roller"),
            (0.143, 0.043, 0.064, "long"),
            (0.196, 0.046, 0.026, "roller"),
        ):
            o, n, t = pick(l0)
            ex = nz(np.cross(t, n))
            o = o + n * 0.0112
            bits = buckle(w, h, 0.0023, 0.0045, roller=kind == "roller", prong=kind == "roller", bar=kind == "roller")
            if kind == "long":
                for yy in (-h * 0.18, h * 0.18):
                    v, ff = cyl(0.0019, w, 10)
                    bits.append((v[:, [2, 1, 0]] * [1, 1, -1] + [0, yy, 0], ff, "steel"))
                for xx in (-w * 0.5, w * 0.5):
                    for yy in (-h * 0.5, h * 0.5):
                        v, ff = ball(0.0036, 1)
                        bits.append((v + [xx * 0.93, yy * 0.95, 0], ff, "steel"))
            put(f"Harness buckle {sd}", bits, o, ex, t, n, W=strap_w, group="Harness")
        for l0 in (0.064, 0.118, 0.170):
            o, n, t = pick(l0)
            ex = nz(np.cross(t, n))
            c = resample(rrect(0.0345, 0.0085, 0.002, 3), n=20, closed=True)
            q = np.array([o + n * 0.0068 + ex * a + n * b for a, b in c])
            v, ff = sweep(
                q, rrect(0.0095, 0.0016, 0.0006, 2), np.array([nz(p - o - n * 0.0068) for p in q]), closed=True
            )
            Part("Strap keeper", v, ff, "leather", W=strap_w(v), group="Harness")
        o, n, t = pick(0.012)
        ex = nz(np.cross(t, n))
        put(
            "Strap end rivet",
            [(dome(0.0044, 0.0022)[0] + [xx, 0, 0], dome(0.0044, 0.0022)[1], "steel") for xx in (-0.008, 0.008)],
            o + n * 0.0083,
            ex,
            t,
            n,
            W=strap_w,
            group="Harness",
        )


def belt():
    G2 = dict(group="Belt")
    ph = np.radians(np.arange(-180, 180, 3.0))
    z = np.full(len(ph), 0.984)
    P, n = T.at(ph, z, 0.0062)
    v, f = sweep(P, rrect(0.0440, 0.0062, 0.002, 3), n, closed=True)
    Part("Belt", v, f, "leather", W=spine_w(v), **G2)
    for dz in (-0.0185, 0.0185):
        Q, m = T.at(ph, z + dz, 0.0094)
        v, f = stitches(Q, m, step=0.005, r=0.00045, closed=True)
        Part("Belt stitching", v, f, "thread_dark", W=spine_w(v), **G2)
    fr = T.front(0.984)
    o, ex, ey, ez = frame_at(fr, 0, 0, 0.0130)
    bits = buckle(0.052, 0.062, 0.0030, 0.008)
    R90 = rot([0, 0, 1], np.pi / 2)
    put("Belt buckle", [(xf(v, R90), f, m) for v, f, m in bits], o, ex, ey, ez, W=spine_w, **G2)
    for x in (-0.052, 0.056):
        P, n = T.at(T.phi(np.array([x - 0.006, x + 0.006]), np.array([0.984, 0.984])), np.array([0.984, 0.984]), 0.0098)
        v, f = sweep(P, rrect(0.0480, 0.0036, 0.0012, 3), n)
        Part("Belt keeper", v, f, "leather", W=spine_w(v), **G2)
    for i in range(5):
        snap(fr, 0.074 + i * 0.013, 0, 0.0092, r=0.0022, group="Belt", mat="steel")

    def pouch(p0, w, h, d, z0, mat="nylon2", tab="leather"):
        pl = T.wrap(np.radians(p0), z0, 0.009)
        panel("Hip pouch", rbox(w, h, 0.009), pl, d, 0.012, mat, h=0.010, group="Belt", W=spine_w)
        fl = rpoly(
            [
                (-w / 2 - 0.002, h / 2 + 0.004),
                (w / 2 + 0.002, h / 2 + 0.004),
                (w / 2 + 0.002, h * 0.02),
                (w * 0.30, -h * 0.12),
                (-w * 0.30, -h * 0.12),
                (-w / 2 - 0.002, h * 0.02),
            ],
            0.006,
        )
        top = lambda xy, q: pl(xy, q + d - 0.001 + 0.003 * SM(h / 2 + 0.004, h / 2 - 0.01, xy[:, 1]))
        panel("Hip pouch flap", fl, top, 0.0045, 0.003, tab, h=0.009, k=3, stitch=0.004, group="Belt", W=spine_w)
        o, ex, ey, ez = frame_at(top, 0, -h * 0.06, 0.0062)
        put("Pouch buckle", buckle(0.026, 0.020, 0.0017, 0.0035), o, ex, ey, ez, W=spine_w, group="Belt")
        q = np.linspace(h * 0.40, -h * 0.34, 12)
        pth = top(np.c_[np.zeros(12), q], np.where(q > -h * 0.12, 0.0050, 0.0012))
        c = top(np.c_[np.zeros(12), q], np.full(12, 0.05))
        pth = gaussian_filter1d(pth, 1, axis=0, mode="nearest")
        v, f = sweep(pth, rrect(0.0175, 0.0022, 0.0009, 2), nzr(c - pth))
        Part("Pouch strap", v, f, "webbing", W=spine_w(v), group="Belt")

    pouch(-82, 0.085, 0.108, 0.036, 0.965)
    pouch(78, 0.070, 0.090, 0.032, 0.968)
    pouch(110, 0.060, 0.115, 0.030, 0.962, "leather", "nylon2")
    pouch(172, 0.130, 0.085, 0.040, 0.972)


def shirt():
    m = (LIMB(BW) < 0.55) & (BV[:, 2] > 1.12) & (BV[:, 2] - 0.10 * (BV[:, 1] + 0.02) < 1.535)
    F = BF[m[BF].all(1)]
    F, _, (V, W) = compact(F, BV, BW)
    F, S = refine(F, len(V), 1)
    V = S @ V
    W = lw(S @ W)
    V = smooth(V, F, 14, 0.5)
    z = V[:, 2]
    d = 0.0052 + 0.0025 * SM(1.46, 1.50, z)
    V = offset_from2(V, F, d)
    N = normals(V, F)
    w = np.exp(-((V[:, 0] / 0.09) ** 2)) * SM(1.20, 1.26, z) * SM(1.49, 1.42, z) * (V[:, 1] < 0)
    fold = (
        np.sin(V[:, 0] * 150 + 3.0 * np.sin(z * 22) + z * 30) * 0.0016
        + np.sin((z - np.abs(V[:, 0]) * 0.9) * 120 + 1.3) * 0.0012
    )
    V = V + N * (w * fold)[:, None]
    V = tuck(V, F, W)
    Part("Shirt", V, F, "shirt", W=W, sub=1, group="Clothing")
    lp = [l for l in loops(F, len(V)) if V[l, 2].mean() > 1.49]
    L = max(lp, key=len)
    P = resample(V[L], step=0.006, closed=True)
    c = P.mean(0)
    up = nzr((P - c) * [1, 1, 0])
    v, f = sweep(P, rrect(0.0065, 0.0034, 0.0014, 3)[:, ::-1], up, closed=True)
    Part("Shirt collar", v, f, "shirt", W=body_weights(v), group="Clothing")


def tuck(V, F, W, gap=0.0030):
    """Keep the shirt under the draped jacket, whatever the pose does to the two of them."""
    M = HERO["M"]
    T_ = bvh(JP, JF)
    rim = cKDTree(JP[np.unique(np.concatenate([np.asarray(l) for l in loops(JF, len(JP))]))])
    P = skin(V, W, M)
    for k in range(5):
        Q, N = nearest(T_, P)
        s = ((P - Q) * N).sum(1)
        near = np.linalg.norm(P - Q, axis=1) < 0.03
        d = np.where(near, np.clip(s + gap, 0, None), 0) * SM(0.004, 0.016, rim.query(Q)[0])
        if k < 4:
            d = np.maximum(d, smooth(d[:, None], F, 2, 0.5)[:, 0])
        P = P - N * d[:, None]
    return unskin(P, W, M)


def offset_from2(V, F, d):
    for k in range(4):
        P, N = nearest(BS.T, V)
        e = V - P
        s = np.sign((e * N).sum(1))
        l = np.linalg.norm(e, axis=1, keepdims=True)
        n = np.where(l > 1e-4, e / np.maximum(l, 1e-9) * s[:, None], N)
        n = np.where((n * N).sum(1, keepdims=True) > 0.3, n, N)
        V = smooth(P + n * np.broadcast_to(d, len(V))[:, None], F, 3, 0.5)
    return V


if __name__ == "__main__":
    carrier()
    harness()
    belt()
    shirt()
    pickle.dump([p.__dict__ for p in PARTS], open("parts_torso.pkl", "wb"))
    print(len(PARTS), "parts", sum(len(p.V) for p in PARTS), "verts")
