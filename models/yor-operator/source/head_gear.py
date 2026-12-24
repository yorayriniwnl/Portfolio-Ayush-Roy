"""Headset and mask."""

from kit import *

HC = np.array([0, -0.004, 1.660])
H = "head"


def headset():
    for s in (-1, 1):
        sd = "R" if s < 0 else "L"
        R = basis((0, s, 0), (0, 0, 1), (s, 0, 0))  # local: x=forward/back, y=up, z=outwards
        # rake the cup back a touch, like the artwork
        tilt = rot([1, 0, 0], np.radians(-6))
        R = tilt @ R
        O = np.array([s * 0.0745, HC[1], HC[2]])
        A, Bv = 0.0365, 0.0465

        def ring(d, k, n=2.7, seg=56):
            return xf(np.c_[sell(A * k if k > 0.3 else A * k, Bv * k - (0), n, seg), np.full(seg, d)], R, O)

        prof = [
            (0.006, 0.55),
            (0.001, 0.60),
            (-0.0015, 0.70),
            (-0.001, 0.82),
            (0.003, 0.94),
            (0.009, 1.005),
            (0.016, 1.0),
            (0.0205, 0.955),
        ]
        V, F = loft([ring(d, k) for d, k in prof])
        Part(f"Headset cushion {sd}", V, F, "leather", H, sub=1, group="Headset")
        prof = [
            (0.0195, 0.90),
            (0.0200, 1.0),
            (0.0215, 1.035),
            (0.0320, 1.045),
            (0.0355, 1.025),
            (0.0372, 0.985),
            (0.0372, 0.93),
        ]
        V, F = loft([ring(d, k) for d, k in prof])
        Part(f"Headset housing {sd}", V, F, "polymer", H, bevel=0.0009, group="Headset")
        P = ring(0.0374, 0.957)[:]
        V, F = tubep(P, 0.0017, 8, True, up=R[:, 2])
        Part(f"Headset ring {sd}", V, F, "red_metal", H, group="Headset")
        prof = [
            (0.0360, 0.925),
            (0.0415, 0.925),
            (0.0445, 0.905),
            (0.0463, 0.865),
            (0.0475, 0.78),
            (0.0483, 0.60),
            (0.0487, 0.30),
            (0.0488, 0.02),
        ]
        V, F = loft([ring(d, k) for d, k in prof], cap1=True)
        Part(f"Headset plate {sd}", V, F, "soft_touch", H, group="Headset")
        # bolts on the plate
        for a in (38, 142, 218, 322):
            t = np.radians(a)
            c = np.array([A * 0.80 * np.cos(t) * 1.02, Bv * 0.80 * np.sin(t) * 1.04, 0.0478])
            v, f = cyl(0.0021, 0.0018, 16)
            Part(f"Headset bolt {sd}", xf(v + c, R, O), f, "steel", H, bevel=0.0004, group="Headset")
            v, f = cyl(0.0010, 0.0022, 6)
            Part(f"Headset bolt hex {sd}", xf(v + c, R, O), f, "black", H, group="Headset")
        g = S2.ya()
        emblem(
            f"Headset YA {sd}",
            g,
            0.046,
            0.004,
            0.0009,
            "red_print",
            plane_place(
                O + R @ np.array([0, 0.001, 0.0484]),
                R[:, 0],
                R[:, 1],
                R[:, 2],
                lambda q: -0.0026 * ((q[:, 0] / A) ** 2 + (q[:, 1] / Bv) ** 2),
            ),
            bone=H,
            group="Headset",
        )
        # yoke: a flat steel fork that hugs the cup, bolted front and back
        th = np.radians(np.linspace(-12, 192, 41))
        P = np.c_[
            A * 1.15 * np.sign(np.cos(th)) * np.abs(np.cos(th)) ** (2 / 2.6),
            Bv * 1.13 * np.sign(np.sin(th)) * np.abs(np.sin(th)) ** (2 / 2.6),
            np.full(41, 0.0275),
        ]
        P = resample(xf(P, R, O), n=41)
        V, F = sweep(P, rrect(0.0085, 0.0026, 0.0009, 2), np.array([nz(p - O - R[:, 2] * 0.0275) for p in P]))
        Part(f"Headset yoke {sd}", V, F, "gunmetal", H, group="Headset")
        for e, sg in ((P[0], 1), (P[-1], -1)):
            Rb = basis(R[:, 1], R[:, 2], R[:, 0])
            v, f = cyl(0.0062, 0.0075, 24)
            Part(
                f"Headset pivot {sd}",
                xf(v, Rb, e - R[:, 0] * sg * 0.0005),
                f,
                "gunmetal",
                H,
                bevel=0.0009,
                group="Headset",
            )
            v, f = cyl(0.0036, 0.0092, 6)
            Part(f"Headset pivot bolt {sd}", xf(v, Rb, e), f, "steel", H, bevel=0.0004, group="Headset")
        # cable port + strain relief under the cup
        v, f = cyl(0.0042, 0.012, 16, 0.0032)
        Part(
            f"Headset port {sd}",
            xf(v[:, [0, 2, 1]] * [1, -1, 1] + [0.004, -Bv * 1.07, 0.029], R, O),
            f,
            "rubber",
            H,
            bevel=0.0006,
            group="Headset",
        )
        top = O + R @ np.array([0, Bv * 1.13, 0.0275])
        yield s, top, R


def arch(top, n=61, lift=0.113):
    """Band centreline: rises from the yokes and clears the hair."""
    x0 = abs(top[0])
    z0 = top[2]
    t = np.linspace(0, np.pi, n)
    k = 2.35
    c, s = np.cos(t), np.sin(t)
    return np.c_[
        np.sign(c) * np.abs(c) ** (2 / k) * x0 * 1.03,
        np.full(n, top[1]) + 0.010 * np.sin(t),
        z0 + lift * np.abs(s) ** (2 / k),
    ]


def band():
    tops = {s: (t, R) for s, t, R in headset()}
    P = resample(arch(tops[1][0]), n=121)
    C = np.array([0, P[0, 1], P[0, 2] + 0.02])
    up = np.array([nz(p - C) for p in P])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    Lt = L[-1]
    at = lambda a, b, n: (
        np.stack([np.interp(np.linspace(a, b, n), L, P[:, k]) for k in range(3)], 1),
        np.stack([np.interp(np.linspace(a, b, n), L, up[:, k]) for k in range(3)], 1),
    )
    G = dict(group="Headset")
    q, u = at(0, 0.052, 12)
    V, F = sweep(q, rrect(0.0120, 0.0028, 0.001, 2), u)
    Part("Headset slider L", V, F, "steel", H, **G)
    q, u = at(Lt - 0.052, Lt, 12)
    V, F = sweep(q, rrect(0.0120, 0.0028, 0.001, 2), u)
    Part("Headset slider R", V, F, "steel", H, **G)
    for a in (0.0135, 0.021, 0.0285):
        for b in (a, Lt - a):
            q, u = at(b - 0.0012, b + 0.0012, 2)
            V, F = sweep(q, rrect(0.0085, 0.0034, 0.0008, 2), u)
            Part("Headset notch", V, F, "black", H, **G)
    for a in (0.0385, Lt - 0.0385):
        q, u = at(a - 0.0055, a + 0.0055, 4)
        V, F = sweep(q, rrect(0.0205, 0.0072, 0.002, 3), u)
        Part("Headset stitched cuff", V, F, "red_leather", H, bevel=0.0006, **G)
    q, u = at(0.047, Lt - 0.047, 70)
    V, F = sweep(q - u * 0.0045, rrect(0.0290, 0.0110, 0.0052, 5), u)
    Part("Headset pad", V, F, "leather", H, **G)
    n = 9
    a0, a1 = 0.046, Lt - 0.046
    w = (a1 - a0) / n
    for i in range(n):
        q, u = at(a0 + i * w + 0.0011, a0 + (i + 1) * w - 0.0011, 7)
        V, F = sweep(q + u * 0.0032, rrect(0.0325, 0.0058, 0.0018, 3), u)
        Part("Headset band plate", V, F, "soft_touch" if i % 2 == 0 else "leather", H, bevel=0.0008, **G)
        if i % 2 == 0:
            m, um = at(a0 + (i + 0.5) * w - 0.0065, a0 + (i + 0.5) * w + 0.0065, 3)
            for y in (-0.012, 0.012):
                v, f = cyl(0.0019, 0.0016, 14)
                Rz = basis(np.cross((0, 1, 0), um[1]), (0, 1, 0), um[1])
                Part(
                    "Headset rivet",
                    xf(v, Rz, m[1] + um[1] * 0.0064 + np.array([0, y, 0])),
                    f,
                    "steel",
                    H,
                    bevel=0.0004,
                    **G,
                )
    return P


def eyes_line():
    e = D["v"][14598:14742]
    return e[:, 2].mean(), e[:, 1].min()


def mask():
    """Gaiter pulled up over the nose: head surface -> taut membrane -> folds."""
    ez, _ = eyes_line()
    nU, nV = 168, 84
    s = Surf(BV, BF)
    ph = np.linspace(-np.pi, np.pi, nU, endpoint=False)  # 0 = front
    af = np.abs(ph) / np.pi
    ztop = ez - 0.0195 - 0.004 * SM(0, 0.16, af) - 0.006 * SM(0.16, 0.50, af) - 0.062 * SM(0.52, 0.86, af)
    zbot = 1.474 - 0.012 * np.cos(ph)
    V = np.empty((nV, nU, 3))
    for j in range(nV):
        t = j / (nV - 1)
        z = ztop * (1 - t) + zbot * t
        cy = np.interp(z, [1.45, 1.50, 1.56, 1.60, 1.68], [-0.006, -0.018, -0.038, -0.050, -0.052])
        for i, a in enumerate(ph):
            d = np.array([np.sin(a), -np.cos(a), 0])
            o = np.array([0, cy[i], z[i]])
            h = s.ray(o + d * 0.30, -d, 0.30)
            q = h[0] if h else o + d * 0.06
            rm = np.interp(z[i], [1.40, 1.45, 1.50, 1.54, 1.60], [0.112, 0.100, 0.088, 0.092, 0.2])
            e = (q - o) @ d
            V[j, i] = o + d * min(e, rm)
    F = np.array(
        [
            (j * nU + i, (j + 1) * nU + i, (j + 1) * nU + (i + 1) % nU, j * nU + (i + 1) % nU)
            for j in range(nV - 1)
            for i in range(nU)
        ]
    )
    X = V.reshape(-1, 3)
    T = s.T
    top = np.zeros(len(X))
    top[: nU * 2] = 1

    def outside(X, d):
        P, N = nearest(T, X)
        e = ((X - P) * N).sum(1)
        need = e < d
        X = X.copy()
        X[need] = (P + N * np.broadcast_to(d, len(X))[:, None])[need]
        return X

    # stretched fabric: many smoothing steps that may never enter the skin bridge the lips, chin and nostrils
    for k in range(90):
        X = smooth(X, F, 2, 0.5)
        X = outside(X, 0.0032)
    tv = np.repeat(np.linspace(0, 1, nV), nU)
    a = np.tile(ph, nV)
    N = normals(X, F)
    N *= np.sign((N * (X - np.array([0, -0.03, 1.56]))).sum(1).mean())
    # relaxed lower half swells away from the neck and gathers over the collar
    z = X[:, 2]
    sw = SM(1.560, 1.505, z)
    X = X + N * (sw * (0.0105 + 0.007 * np.cos(a) * (np.abs(a) < 2.2)))[:, None]
    # folds: pulled from the nose tip towards the ears, plus gathers under the jaw
    k1 = np.sin((X[:, 2] - 1.60) * 330 + np.abs(a) * 5.2 + 1.1 * np.sin(a * 3))
    f1 = SM(0.18, 0.55, np.abs(a)) * SM(1.75, 1.2, np.abs(a)) * SM(0.06, 0.16, tv) * SM(0.62, 0.42, tv)
    k2 = np.sin(tv * 46 + 1.6 * np.sin(a * 2 + 0.4) + 0.8 * np.sin(a * 5 + 1.7))
    f2 = SM(0.50, 0.66, tv)
    k3 = np.sin(a * 9 + 2.4 * np.sin(tv * 9))
    X = X + N * (0.0011 * k1 * f1 + 0.0026 * k2 * f2 + 0.0010 * k3 * f2)[:, None]
    X = outside(smooth(X, F, 2, 0.5), 0.0026)
    W = body_weights(X)
    W = lw(smooth(W, F, 12))
    return X, F, W, ph, nU, nV


def build_mask():
    X, F, W, ph, nU, nV = mask()
    N = normals(X, F)
    N *= np.sign((N * (X - np.array([0, -0.03, 1.56]))).sum(1).mean())
    th = 0.0016
    n = len(X)
    # give the panel thickness with a rolled hem on the visible top edge
    inner = X - N * th
    F2 = [tuple(f) for f in F] if (normals(X, F) * N).sum() > 0 else [tuple(f[::-1]) for f in F]
    V = np.vstack([X, inner[: nU * 10]])
    for j in range(9):
        for i in range(nU):
            i2 = (i + 1) % nU
            F2.append((n + j * nU + i, n + j * nU + i2, n + (j + 1) * nU + i2, n + (j + 1) * nU + i))
    F2 += [(i, (i + 1) % nU, n + (i + 1) % nU, n + i) for i in range(nU)]
    W2 = np.vstack([W, W[: nU * 10]])
    Part("Mask", V, F2, "mask", W=W2, sub=1, group="Mask")
    hem = X[2 * nU : 3 * nU] * 0.35 + X[nU : 2 * nU] * 0.65
    P = hem + N[nU : 2 * nU] * 0.0004
    v, f = tubep(P, 0.00085, 6, True, up=N[nU : 2 * nU])
    Part("Mask hem", v, f, "mask", W=body_weights(v), group="Mask")
    s = Surf(X, F)
    # stitching just under the hem
    Q = resample(X[4 * nU : 5 * nU] * 0.5 + X[3 * nU : 4 * nU] * 0.5, step=0.0033, closed=True)
    st = []
    for i in range(0, len(Q) - 1):
        d = Q[(i + 1) % len(Q)] - Q[i]
        q, nn = s.near(Q[i])
        nn = nn if nn @ (q - np.array([0, -0.03, 1.58])) > 0 else -nn
        st.append(tubep(np.array([q + nn * 0.0002, q + d * 0.55 + nn * 0.0002]), 0.00032, 5, up=nn))
    v, f = merge(*st)
    Part("Mask stitching", v, f, "thread_dark", W=body_weights(v), group="Mask")
    # YA mark on his right cheek, turned to follow the hem
    a = np.radians(-38)
    c = np.array([np.sin(a) * 0.1, -0.05 - np.cos(a) * 0.1, 1.612])
    ez = nz((np.sin(a), -np.cos(a), 0.05))
    ey = nz(np.array([0, 0, 1]) - ez * ez[2])
    ex = np.cross(ey, ez)
    r = rot(ez, np.radians(-7))
    ex, ey = r @ ex, r @ ey
    emblem(
        "Mask YA",
        S2.ya(),
        0.038,
        0.0022,
        0.0007,
        "red_thread",
        surf_place(s, c, ex, ey, ez, 0.0002, 0.08),
        group="Mask",
    )


def build():
    band()
    build_mask()


if __name__ == "__main__":
    build()
    pickle.dump([p.__dict__ for p in PARTS], open("parts_head.pkl", "wb"))
    print(len(PARTS), "parts", sum(len(p.V) for p in PARTS), "verts")
