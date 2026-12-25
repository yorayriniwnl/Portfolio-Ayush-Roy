"""Zip lapels, shoulder patch, sleeve seams (posed on the simulated jacket) and the dog tags (rest pose)."""

from kit import *
from scipy.ndimage import gaussian_filter1d
from shapely import affinity as af

G = pickle.load(open("jacket.pkl", "rb"))
JV, JF, JW, JP = G["V2"], G["F2"], G["W2"], G["P2"]
M = HERO["M"]
JSP = Surf(JP, JF)
JT = bvh(JP, np.vstack([JF[:, [0, 1, 2]], JF[:, [0, 2, 3]]]))
JTRI = np.vstack([JF[:, [0, 1, 2]], JF[:, [0, 2, 3]]])
JN = normals(JP, JF)
JN *= np.sign((JN * (JP - JP.mean(0))).sum(1).mean())
nzr = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def jw(X, hard=0):
    """jacket skin weights at posed points"""
    out = np.empty((len(X), JW.shape[1]))
    for i, x in enumerate(X):
        p, n, k, _ = JT.find_nearest(Vector(x))
        t = JTRI[k]
        a, b, c = JP[t]
        q = np.array(p)
        A = np.array([[(b - a) @ (b - a), (b - a) @ (c - a)], [(b - a) @ (c - a), (c - a) @ (c - a)]])
        s = np.linalg.solve(A + np.eye(2) * 1e-14, [(q - a) @ (b - a), (q - a) @ (c - a)])
        out[i] = JW[t[0]] * (1 - s.sum()) + JW[t[1]] * s[0] + JW[t[2]] * s[1]
    return lw(np.clip(out, 0, None))


def PP(name, V, F, mat, W=None, **k):
    return Part(name, V, F, mat, W=jw(V) if W is None else W, posed=True, group=k.pop("group", "Clothing"), **k)


def lapels():
    L = max((l for l in loops(JF, len(JV)) if JV[l, 2].mean() > 1.3), key=len)
    L = np.array(L)
    r = JV[L]
    k0 = np.argmin(r[:, 2])
    L = np.roll(L, -k0)
    r = JV[L]
    for s, seq in ((1, L), (-1, np.r_[L[:1], L[:0:-1]])):
        r = JV[seq]
        first = np.where(np.abs(r[:, 0]) > 0.02)[0]
        if np.sign(r[first[0], 0]) != s:
            seq = np.r_[L[:1], L[:0:-1]] if s == 1 else L
            r = JV[seq]
        end = np.where((r[:, 2] > 1.452) | (np.arange(len(r)) > 150))[0][0]
        seq = seq[1:end]
        P = gaussian_filter1d(JP[seq], 1.2, axis=0, mode="nearest")
        N = nzr(gaussian_filter1d(JN[seq], 3, axis=0, mode="nearest"))
        Q = resample(np.c_[P, N], step=0.004)
        P, N = Q[:, :3], nzr(Q[:, 3:])
        t = nzr(np.gradient(P, axis=0))
        out = np.cross(t, N)
        mid = HERO["R"]["spine_03"] @ np.array([1, 0, 0])
        out *= np.sign((out @ mid).mean()) * s
        sd = "L" if s > 0 else "R"
        v, f = sweep(P + out * 0.0030 + N * 0.0022, rrect(0.0088, 0.0030, 0.0014, 4), N)
        PP(f"Lapel piping {sd}", v, f, "red_cloth")
        for d in (-0.0004, 0.0064):
            v, f = stitches(P + out * d + N * 0.0037, N, step=0.0036, r=0.00032)
            PP("Piping stitch", v, f, "thread_red")
        v, f = sweep(P - out * 0.0030 + N * 0.0008, rrect(0.0085, 0.0011, 0.0005, 2), N)
        PP(f"Zip tape {sd}", v, f, "webbing")
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        q = np.stack([np.interp(np.arange(0, run[-1], 0.0031), run, c) for c in np.c_[P, N, out].T], 1)
        b = []
        for i in range(len(q) - 1):
            tt = nz(q[i + 1, :3] - q[i, :3])
            n, o = nz(q[i, 3:6]), nz(q[i, 6:])
            R = basis(o, tt, np.cross(o, tt))
            v, f = cube(0.0042, 0.0017, 0.0024)
            b.append((xf(v, R, q[i, :3] - o * 0.0062 + n * 0.0012), f))
        v, f = merge(*b)
        PP(f"Zip teeth {sd}", v, f, "zip")
        v, f = sweep(P + out * 0.0145 + N * 0.0014, rrect(0.0012, 0.0012, 0.0004, 1), N)
        PP("Lapel seam", v, f, "thread_dark")
        if s > 0:  # slider parked at the bottom of the V
            o, n, t0, u = P[3], N[3], t[3], out[3]
            R = basis(np.cross(t0, n), t0, n)
            v, f = cube(0.0085, 0.012, 0.0055)
            PP("Zip slider", xf(v, R, o - u * 0.004 + n * 0.002), f, "steel", bevel=0.0014)
            ring = outline(rbox(0.0065, 0.016, 0.003), 0.0014)
            v, f = tubep(np.c_[ring, np.zeros(len(ring))] + [0, -0.011, 0.0025], 0.0008, 6, True)
            PP("Zip pull", xf(v, R, o - u * 0.004 + n * 0.004), f, "steel")
            v, f = sweep(
                np.array([[0, -0.018, 0.003], [0, -0.028, 0.003], [0, -0.040, 0.0025]]),
                rrect(0.0042, 0.0016, 0.0006, 2),
                (0, 0, 1),
            )
            PP("Zip cord", xf(v, R, o - u * 0.004 + n * 0.004), f, "red_cloth")


def shoulder_patch():
    A, E = HERO["P"]["upperarm_r"], HERO["P"]["lowerarm_r"]
    up = nz(A - E)
    ez = nz(np.array([-0.93, -0.36, 0.10]))
    ez = nz(ez - (ez @ up) * up)
    ex = np.cross(up, ez)
    c = A + (E - A) * 0.40
    place = surf_place(JSP, c, ex, up, ez, 0.0012, 0.12)
    # smooth the seat so the badge does not follow every wrinkle
    gx, gy = np.meshgrid(np.linspace(-0.05, 0.05, 13), np.linspace(-0.065, 0.065, 15), indexing="ij")
    g0 = place(np.c_[gx.ravel(), gy.ravel()], np.zeros(gx.size))
    H = ((g0 - c) @ ez).reshape(gx.shape)
    from scipy.ndimage import gaussian_filter, maximum_filter

    H2 = gaussian_filter(maximum_filter(H, 3), 1.6)
    from scipy.interpolate import RectBivariateSpline

    fz = RectBivariateSpline(gx[:, 0], gy[0], H2)

    def pl(xy, h):
        z = fz.ev(xy[:, 0], xy[:, 1])
        dx, dy = fz.ev(xy[:, 0], xy[:, 1], dx=1), fz.ev(xy[:, 0], xy[:, 1], dy=1)
        n = nzr(-dx[:, None] * ex - dy[:, None] * up + ez)
        return c + xy[:, :1] * ex + xy[:, 1:2] * up + z[:, None] * ez + n * h[:, None]

    base = rbox(0.082, 0.114, 0.004)
    X, F = pillow(base, 0.008, 0.0026, 0.0014, 2)
    PP("Shoulder patch", pl(X[:, :2], X[:, 2]), F, "patch", group="Patch")
    q = outline(base, 0.004, 0.0025)
    P = pl(q, np.full(len(q), 0.0026))
    v, f = stitches(P, pl(q, np.full(len(q), 0.01)) - P, step=0.003, r=0.0005, closed=True)
    PP("Patch border", v, f, "thread_grey", group="Patch")

    def art(g, h, z, mat, name, s=1.0, o=(0, 0), sx=1.0):
        X, T = S2.solid(g, h / s, 0.0008 / s, 0.4)
        PP(name, pl(X[:, :2] * [s * sx, s] + np.array(o), X[:, 2] * s + z), T, mat, smooth=False, group="Patch")

    art(S2.wings(), 0.0022, 0.0026, "silver_thread", "Patch dagger", 0.050, (0, 0.026), 1.0)
    t = S2.text("SAS")
    b = t.bounds
    k = 0.0125 / (b[3] - b[1])
    t = af.translate(t, -(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2)
    art(t, 0.002, 0.0026, "silver_thread", "Patch lettering", k, (0, -0.0095), 1.25)
    for k, m in (("blue", "blue_print"), ("white", "silver_thread"), ("red", "red_thread")):
        art(S2.flag()[k], 0.0025, 0.0026, m, "Patch flag " + k, 0.0225, (0, -0.0345))


def dogtags():
    """Two ball chains, a ring, and the red enamel tag; hangs from the neck and rests on the shirt and the carrier edge."""
    tor = pickle.load(open("parts_torso.pkl", "rb"))
    hd = pickle.load(open("parts_head.pkl", "rb"))
    AV, AF, o = [], [], 0
    for p in [p for p in tor if p["name"] in ("Shirt", "Front carrier")] + [p for p in hd if p["name"] == "Mask"]:
        AV.append(p["V"])
        AF += [tuple(i + o for i in f) for f in p["F"]]
        o += len(p["V"])
    S = Surf(np.vstack(AV), AF)
    K = dict(bone="spine_03", group="Dog tags")

    def lay(xz, off):
        xz = resample(np.asarray(xz, float), step=0.004)
        y = np.array([S.ray((x, -1, z), (0, 1, 0), 2)[0][1] for x, z in xz])
        y = y - off
        for _ in range(60):
            ys = np.r_[y[0], (y[:-2] + y[2:]) / 2, y[-1]]
            y = np.minimum(y, ys * 0.98 + y * 0.02)  # taut: never dips behind its chord
        return np.c_[xz[:, 0], gaussian_filter1d(y, 1.5, mode="nearest"), xz[:, 1]]

    R0 = np.array([0.0, 1.384])
    for off, a, sag, r in ((0.0016, 0.068, 0.006, 0.00125), (0.0032, 0.050, 0.014, 0.00115)):
        for s in (-1, 1):
            t = np.linspace(0, 1, 9)
            x = s * (a * (1 - t) ** 1.12) + 0.0 * t
            z = 1.482 * (1 - t) + R0[1] * t - sag * np.sin(np.pi * t)
            P = lay(np.c_[x, z], off)
            v, f = beads(P, r, r * 2.35, 1)
            Part("Ball chain", v, f, "chain", **K)
            v, f = tubep(P, r * 0.35, 4)
            Part("Chain core", v, f, "chain", **K)
    y = lay(np.array([[0, 1.392], [0, 1.30]]), 0.0055)
    yz = lambda z: np.interp(z, y[::-1, 2], y[::-1, 1])
    c = lambda z, dy=0: np.array([0, yz(z) - dy, z])
    tan = nz(c(1.32) - c(1.375))
    nrm = nz(np.cross([1, 0, 0], tan))
    nrm = nrm if nrm[1] < 0 else -nrm
    Rb = basis((1, 0, 0), -tan, nrm if np.cross((1, 0, 0), -tan) @ nrm > 0 else -nrm)

    def tor_(o, r, w, R, n=28):
        v, f = tubep(np.c_[circ(r, n), np.zeros(n)], w, 8, True)
        return xf(v, R, o), f

    v, f = tor_(c(1.384), 0.0072, 0.0017, Rb)
    Part("Chain ring", v, f, "chain", **K)
    v, f = merge(
        *[
            (
                xf(ball(0.0018, 1)[0] + [0.0072 * np.cos(a), 0.0072 * np.sin(a), 0.0010], Rb, c(1.384)),
                ball(0.0018, 1)[1],
            )
            for a in np.arange(0, 6.28, 0.785)
        ]
    )
    Part("Ring studs", v, f, "steel", **K)
    side = basis(nrm, -tan, np.cross(nrm, -tan))
    v, f = tor_(c(1.3725, 0.0004), 0.0036, 0.0009, side, 18)
    Part("Chain link", v, f, "chain", **K)
    v, f = tor_(c(1.3645), 0.0052, 0.0011, Rb)
    Part("Tag ring", v, f, "chain", **K)
    o = c(1.3370, 0.0010)
    g = rbox(0.0215, 0.0390, 0.0050).difference(S2.Point(0, 0.0150).buffer(0.0022))
    X, F = pillow(g, 0.003, 0.0020, 0.0006, 2)
    Part("Tag", xf(X, Rb, o), F, "steel", **K)
    inner = rbox(0.0180, 0.0355, 0.0038).difference(S2.Point(0, 0.0150).buffer(0.0034))
    X, F = pillow(inner, 0.003, 0.0007, 0.0004, 2)
    Part("Tag enamel", xf(X + [0, 0, 0.0019], Rb, o), F, "red_enamel", **K)
    g = rbox(0.0215, 0.0390, 0.0050).difference(rbox(0.0188, 0.0363, 0.0040))
    X, F = pillow(g, 0.0015, 0.0012, 0.0005, 2)
    Part("Tag rim", xf(X + [0, 0, 0.0017], Rb, o), F, "steel", **K)
    # crossed blades on the enamel
    bl = S2.P(
        [
            (-0.0008, -0.0110),
            (0, -0.0135),
            (0.0008, -0.0110),
            (0.0008, 0.0060),
            (0.0030, 0.0060),
            (0.0030, 0.0072),
            (0.0008, 0.0072),
            (0.0008, 0.0105),
            (-0.0008, 0.0105),
            (-0.0008, 0.0072),
            (-0.0030, 0.0072),
            (-0.0030, 0.0060),
            (-0.0008, 0.0060),
        ]
    )
    g = S2.unary_union([af.rotate(bl, a, origin=(0, -0.001)) for a in (-32, 0, 32)])
    g = af.translate(g, 0, -0.0035)
    X, T = S2.solid(g, 0.002, 0.0007, 0.3)
    Part("Tag emblem", xf(X + [0, 0, 0.0025], Rb, o), T, "steel", smooth=False, **K)


if __name__ == "__main__":
    lapels()
    shoulder_patch()
    dogtags()
    pickle.dump([p.__dict__ for p in PARTS], open("parts_trims.pkl", "wb"))
    print(len(PARTS), "parts", sum(len(p.V) for p in PARTS), "verts")
