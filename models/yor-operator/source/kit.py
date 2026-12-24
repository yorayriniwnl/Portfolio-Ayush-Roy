"""Modelling kit. Parts are authored in the rest pose, each with a material key and either one bone or skin weights."""

import bpy  # noqa: F401 - mathutils only exists once bpy is loaded
import numpy as np, pickle
from mathutils import Vector
from subd import *
from pose import *
import shapes2d as S2
from body import D, names, B, I, lw, SM, BV, BF, BW, bvh, nearest, along
from garments import TV, TF, TW, transfer

PARTS = []
HERO = pickle.load(open("hero.pkl", "rb"))


class Part:
    def __init__(
        s,
        name,
        V,
        F,
        mat,
        bone=None,
        W=None,
        bevel=0,
        seg=2,
        smooth=True,
        sub=0,
        uv=None,
        angle=35,
        group="Gear",
        posed=False,
    ):
        s.P = None
        if posed:  # authored on the posed figure: store the matching rest shape too
            V = np.asarray(V, float)
            W = W if W is not None else np.eye(len(names))[np.full(len(V), I[bone])]
            s.P = V
            V = unskin(V, W, HERO["M"])
            bone = None
        s.name, s.V, s.F, s.mat, s.bone, s.W, s.bevel, s.seg, s.smooth, s.sub, s.uv, s.angle, s.group = (
            name,
            np.asarray(V, float),
            [tuple(int(i) for i in f) for f in F],
            mat,
            bone,
            W,
            bevel,
            seg,
            smooth,
            sub,
            uv,
            angle,
            group,
        )
        PARTS.append(s)

    def weights(s):
        if s.W is not None:
            return s.W
        w = np.zeros((len(s.V), len(names)))
        w[:, I[s.bone]] = 1
        return w


_T = {}


def body_weights(X, smooth_to=None):
    if "b" not in _T:
        _T["b"] = 1
    (w,) = transfer(BV, BF, X, BW)
    return lw(w)


def xf(V, R=np.eye(3), t=(0, 0, 0)):
    return np.asarray(V, float) @ np.asarray(R).T + np.asarray(t)


def basis(x, y, z):
    return np.stack([nz(x), nz(y), nz(z)], 1)


# ---- primitives -------------------------------------------------------------
def cube(sx, sy, sz):
    V = np.array([[x, y, z] for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]) * [sx, sy, sz]
    return V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def sell(a, b, n=2.6, k=48, ph=0):
    t = np.linspace(0, 2 * np.pi, k, endpoint=False) + ph
    c, s = np.cos(t), np.sin(t)
    return np.c_[a * np.sign(c) * np.abs(c) ** (2 / n), b * np.sign(s) * np.abs(s) ** (2 / n)]


def loft(rings, close=True, cap0=False, cap1=False):
    n = len(rings[0])
    V = np.vstack(rings)
    F = []
    for i in range(len(rings) - 1):
        for j in range(n if close else n - 1):
            j2 = (j + 1) % n
            F.append((i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j))
    if cap0:
        F.append(tuple(range(n))[::-1])
    if cap1:
        F.append(tuple((len(rings) - 1) * n + j for j in range(n)))
    return V, F


def frames(P, up):
    P = np.asarray(P, float)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    up = np.broadcast_to(np.asarray(up, float), P.shape)
    U = up - (up * T).sum(1, keepdims=True) * T
    U /= np.maximum(np.linalg.norm(U, axis=1, keepdims=True), 1e-12)
    return T, U, np.cross(T, U)


def sweep(P, prof, up, closed=False, scale=None, caps=True):
    """prof (k,2): (side, up) offsets. up: one vector or one per point."""
    P = np.asarray(P, float)
    if closed:
        Pp = np.vstack([P[-1:], P, P[:1]])
        upp = np.broadcast_to(np.asarray(up, float), P.shape)
        upp = np.vstack([upp[-1:], upp, upp[:1]])
        T, U, N = (a[1:-1] for a in frames(Pp, upp))
    else:
        T, U, N = frames(P, up)
    sc = np.ones((len(P), 1)) if scale is None else np.asarray(scale, float).reshape(-1, 1)
    rings = [P[i] + sc[i] * (prof[:, :1] * N[i] + prof[:, 1:] * U[i]) for i in range(len(P))]
    if closed:
        V, F = loft(rings + [rings[0]])
        n = len(prof)
        m = len(P) * n
        V = V[:m]
        F = [tuple(i % m for i in f) for f in F]
        return V, F
    return loft(rings, cap0=caps, cap1=caps)


def rrect(w, h, r, k=3):
    r = min(r, w / 2 * 0.999, h / 2 * 0.999)
    out = []
    for cx, cy, a0 in (
        (w / 2 - r, h / 2 - r, 0),
        (-w / 2 + r, h / 2 - r, 90),
        (-w / 2 + r, -h / 2 + r, 180),
        (w / 2 - r, -h / 2 + r, 270),
    ):
        for i in range(k + 1):
            a = np.radians(a0 + 90 * i / k)
            out.append((cx + r * np.cos(a), cy + r * np.sin(a)))
    return np.array(out)


def circ(r, k=10):
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    return np.c_[np.cos(t), np.sin(t)] * r


def tubep(P, r, k=8, closed=False, up=(0, 0, 1), scale=None):
    return sweep(P, circ(r, k), up, closed, scale)


def cyl(r, h, k=24, r2=None):
    r2 = r if r2 is None else r2
    return loft([np.c_[circ(r, k), np.full(k, -h / 2)], np.c_[circ(r2, k), np.full(k, h / 2)]], cap0=True, cap1=True)


def spline(P, n, closed=False):
    P = np.asarray(P, float)
    m = len(P)
    out = []
    ts = np.linspace(0, m if closed else m - 1, n, endpoint=not closed)
    g = (lambda i: P[i % m]) if closed else (lambda i: P[min(max(i, 0), m - 1)])
    for t in ts:
        i = min(int(t), m - 1 if closed else m - 2)
        f = t - i
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        out.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f**3))
    return np.array(out)


def resample(P, step=None, n=None, closed=False):
    P = np.asarray(P, float)
    Q = np.vstack([P, P[:1]]) if closed else P
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    n = n or max(2, int(round(l[-1] / step)) + (0 if closed else 1))
    s = np.linspace(0, l[-1], n, endpoint=not closed)
    return np.stack([np.interp(s, l, Q[:, k]) for k in range(Q.shape[1])], 1)


def merge(*vf):
    V, F, o = [], [], 0
    for v, f in vf:
        V.append(v)
        F += [tuple(int(i) + o for i in q) for q in f]
        o += len(v)
    return np.vstack(V), F


def ball(r, lv=1):
    t = (1 + 5**0.5) / 2
    V = np.array(
        [
            (-1, t, 0),
            (1, t, 0),
            (-1, -t, 0),
            (1, -t, 0),
            (0, -1, t),
            (0, 1, t),
            (0, -1, -t),
            (0, 1, -t),
            (t, 0, -1),
            (t, 0, 1),
            (-t, 0, -1),
            (-t, 0, 1),
        ],
        float,
    )
    V /= np.linalg.norm(V[0])
    F = [
        (0, 11, 5),
        (0, 5, 1),
        (0, 1, 7),
        (0, 7, 10),
        (0, 10, 11),
        (1, 5, 9),
        (5, 11, 4),
        (11, 10, 2),
        (10, 7, 6),
        (7, 1, 8),
        (3, 9, 4),
        (3, 4, 2),
        (3, 2, 6),
        (3, 6, 8),
        (3, 8, 9),
        (4, 9, 5),
        (2, 4, 11),
        (6, 2, 10),
        (8, 6, 7),
        (9, 8, 1),
    ]
    for _ in range(lv):
        c, V, G = {}, list(V), []

        def m(a, b):
            k = (min(a, b), max(a, b))
            if k not in c:
                p = np.array(V[a]) + np.array(V[b])
                V.append(p / np.linalg.norm(p))
                c[k] = len(V) - 1
            return c[k]

        for a, b, d in F:
            x, y, z = m(a, b), m(b, d), m(d, a)
            G += [(a, x, z), (b, y, x), (d, z, y), (x, y, z)]
        F = G
        V = np.array(V)
    return np.array(V) * r, F


def beads(P, r, step, lv=0):
    Q = resample(P, step)
    v, f = ball(r, lv)
    return merge(*[(v + q, f) for q in Q])


# ---- surface tools ----------------------------------------------------------
class Surf:
    """Ray/closest queries against a mesh, used to seat gear on clothing."""

    def __init__(s, V, F):
        s.V = np.asarray(V, float)
        s.F = [tuple(f) for f in F]
        s.T = bvh(s.V, s.F)

    def ray(s, o, d, dist=1.0):
        h = s.T.ray_cast(Vector(o), Vector(nz(d)), dist)
        return None if h[0] is None else (np.array(h[0]), np.array(h[1]))

    def near(s, p):
        h = s.T.find_nearest(Vector(p))
        return np.array(h[0]), np.array(h[1])

    def drop(s, pts, off, d=None):
        out, nn = [], []
        for p in np.asarray(pts, float):
            q, n = s.near(p) if d is None else (s.ray(p, d) or s.near(p))
            n = n if (n @ (p - q) >= 0 or np.linalg.norm(p - q) < 1e-6) else -n
            out.append(q + n * off)
            nn.append(n)
        return np.array(out), np.array(nn)


def strap(name, P, N, w, t, mat, W=None, bone=None, r=None, group="Gear", bevel=0, k=2, uv=True):
    """Webbing strap along P with surface normals N."""
    V, F = sweep(P, rrect(w, t, r or t * 0.42, k), N)
    return Part(name, V, F, mat, bone=bone, W=body_weights(V) if (W is None and bone is None) else W, group=group)


def emblem(name, g, size, h, thick, mat, place, W=None, bone=None, group="Gear", dome=0.35):
    """2D art -> raised badge; place(xy, height) maps it onto a surface."""
    X, T = S2.solid(g, h / size, thick / size, dome)
    X = X * size
    V = place(X[:, :2], X[:, 2])
    return Part(
        name, V, T, mat, bone=bone, W=W if (bone or W is not None) else body_weights(V), group=group, smooth=False
    )


def plane_place(o, ex, ey, ez, curve=None):
    o, ex, ey, ez = (np.asarray(a, float) for a in (o, nz(ex), nz(ey), nz(ez)))

    def f(xy, h):
        z = h + (curve(xy) if curve else 0)
        return o + xy[:, :1] * ex + xy[:, 1:2] * ey + z[:, None] * ez

    return f


def surf_place(s, o, ex, ey, ez, off=0.0, far=0.06):
    """Project along -ez onto surface s."""
    o, ex, ey, ez = (np.asarray(a, float) for a in (o, nz(ex), nz(ey), nz(ez)))

    def f(xy, h):
        out = np.empty((len(xy), 3))
        for i, (x, y) in enumerate(xy):
            p = o + x * ex + y * ey
            r = s.ray(p + ez * far, -ez, far * 2.5)
            q, n = r if r else s.near(p)
            n = n if n @ ez > 0 else -n
            out[i] = q + n * (off + h[i])
        return out

    return f


# ---- soft panels ------------------------------------------------------------
def pillow(g, h, T, r, k=4, lip=0.25):
    """Padded panel: 2D outline -> mesh with a rounded edge. Returns X (x, y, height), triangles."""
    import triangle as tr

    r = max(r, 1e-5)
    th = np.linspace(0, np.pi / 2, k + 1)
    ds = r * (1 - np.cos(th))
    Vs, Ts, off = [], [], 0
    prof = lambda d: T * (lip + (1 - lip) * np.sqrt(np.clip(1 - (1 - np.clip(d / r, 0, 1)) ** 2, 0, 1)))
    for p in S2.polys(g):
        pts, seg, holes, base = [], [], [], []

        def ring(c, hh, first=False):
            c = np.array(c)[:-1]
            q = (
                resample(c, step=hh, closed=True)
                if not first
                else np.vstack(
                    [
                        c[i] + (c[(i + 1) % len(c)] - c[i]) * np.arange(n)[:, None] / n
                        for i in range(len(c))
                        for n in [max(1, int(np.ceil(np.linalg.norm(c[(i + 1) % len(c)] - c[i]) / hh)))]
                    ]
                )
            )
            i0 = len(pts)
            pts.extend(q.tolist())
            seg.extend([(i0 + i, i0 + (i + 1) % len(q)) for i in range(len(q))])
            return list(range(i0, i0 + len(q)))

        base.append(ring(p.exterior.coords, h, True))
        for c in p.interiors:
            base.append(ring(c.coords, h, True))
            holes.append(np.array(S2.Polygon(c).representative_point().coords[0]))
        for d in ds[1:]:
            for q in S2.polys(p.buffer(-d)) if not p.buffer(-d).is_empty else []:
                ring(q.exterior.coords, h)
                for c in q.interiors:
                    ring(c.coords, h)
        dct = dict(vertices=np.array(pts), segments=np.array(seg))
        if holes:
            dct["holes"] = np.array(holes)
        t = tr.triangulate(dct, f"pq15a{h*h*.7:.12f}")
        V2, T2 = t["vertices"], t["triangles"]
        e1, e2 = V2[T2[:, 1]] - V2[T2[:, 0]], V2[T2[:, 2]] - V2[T2[:, 0]]
        neg = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0
        T2[neg] = T2[neg][:, ::-1]
        from shapely import points, distance

        bd = p.boundary
        dist = distance(points(V2), bd)
        X = np.c_[V2, prof(dist)]
        n = len(V2)
        from collections import Counter

        U, Dd = Counter(), {}
        for a, b, c in T2:
            for u, v in ((a, b), (b, c), (c, a)):
                U[(min(u, v), max(u, v))] += 1
                Dd[(min(u, v), max(u, v))] = (u, v)
        E = np.array([Dd[q] for q, m in U.items() if m == 1])
        ub, inv = np.unique(E, return_inverse=True)
        inv = inv.reshape(E.shape) + n
        X = np.vstack([X, np.c_[V2[ub], np.zeros(len(ub))]])
        side = np.vstack([np.c_[E[:, 1], E[:, 0], inv[:, 0]], np.c_[E[:, 1], inv[:, 0], inv[:, 1]]])
        Vs.append(X)
        Ts.append(np.vstack([T2, side]) + off)
        off += len(X)
    return np.vstack(Vs), np.vstack(Ts)


def rpoly(pts, r=0.01):
    from shapely.geometry import Polygon

    p = Polygon(pts)
    return p.buffer(-r, quad_segs=5).buffer(r, quad_segs=5) if r > 0 else p


def rbox(w, h, r=0.006, x=0, y=0):
    return rpoly([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)], r)


def outline(g, step, inset=0):
    q = S2.polys(g.buffer(-inset) if inset else g)[0]
    return resample(np.array(q.exterior.coords)[:-1], step=step, closed=True)


def stitches(path, nrm, step=0.0036, r=0.00035, duty=0.6, lift=0.0002, closed=False, k=4):
    """Raised thread stitches along a 3D path."""
    A = np.c_[np.asarray(path, float), np.asarray(nrm, float)]
    A = np.vstack([A, A[:1]]) if closed else A
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A[:, :3], axis=0), axis=1))]
    n = max(2, int(round(s[-1] / step)))  # spacing is measured along the cloth only
    t = np.linspace(0, s[-1], n + 1)
    Q = np.stack([np.interp(t, s, A[:, c]) for c in range(6)], 1)
    out = []
    m = n
    Q = Q[:-1] if closed else Q
    for i in range(m):
        a, b = Q[i, :3], Q[(i + 1) % len(Q), :3]
        n = nz(Q[i, 3:])
        out.append(
            tubep(
                np.array(
                    [a + n * lift, a + (b - a) * duty * 0.5 + n * (lift + r * 0.6), a + (b - a) * duty + n * lift]
                ),
                r,
                k,
                up=n,
            )
        )
    return merge(*out)


def buckle(w, h, wire=0.0022, r=0.005, roller=True, prong=True, bar=True):
    """Roller buckle in local axes x = across the strap, y = along it, z = up. -> [(V, F, material)]"""
    ring = outline(rbox(w, h, r), 0.0028)
    out = [(*tubep(np.c_[ring, np.zeros(len(ring))], wire, 8, True), "steel")]
    if bar:
        v, f = cyl(wire * 0.85, w, 10)
        out.append((v[:, [2, 1, 0]] * [1, 1, -1], f, "steel"))
    if roller:
        v, f = cyl(wire * 1.55, w - r * 1.4, 14)
        out.append((v[:, [2, 1, 0]] * [1, 1, -1] + [0, h / 2, 0], f, "steel"))
    if prong:
        P = np.array(
            [
                [0, 0, wire * 0.9],
                [0, h * 0.12, wire * 1.6],
                [0, h * 0.32, wire * 1.9],
                [0, h * 0.5, wire * 2.2],
                [0, h * 0.5 + wire * 1.6, wire * 1.5],
            ]
        )
        v, f = sweep(spline(P, 9), rrect(0.0034, 0.0018, 0.0006, 2), (0, 0, 1))
        out.append((v, f, "steel"))
    return out


def put(name, parts, o, ex, ey, ez, W=None, bone=None, group="Gear", bevel=0, posed=False):
    R = basis(ex, ey, ez)
    for v, f, m in parts:
        V = xf(v, R, o)
        Part(name, V, f, m, W=(W(V) if callable(W) else W), bone=bone, group=group, bevel=bevel, posed=posed)


def dome(r, h, k=14):
    rings = [
        np.c_[circ(r * c, k), np.full(k, h * s)]
        for c, s in ((1, 0), (1, 0.25), (0.92, 0.62), (0.70, 0.88), (0.36, 0.98))
    ]
    return loft(rings, cap1=True)
