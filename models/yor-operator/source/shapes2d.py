"""2D artwork: YA emblem, winged dagger, flag, lettering. Everything is polygons, triangulated finely enough to wrap onto curved surfaces."""

import numpy as np, triangle as tr
from shapely.geometry import Polygon, box, LineString, Point
from shapely.ops import unary_union
from shapely import affinity as af


def P(pts):
    p = Polygon(pts)
    return p if p.is_valid else p.buffer(0)


def ya():
    """The YA mark from the artwork's poster, traced in an 800-unit box (y down), returned centred, height 1, y up."""
    y_left = P([(46, 120), (200, 120), (308, 304), (262, 374), (150, 214), (100, 160)])
    y_slash = P([(418, 114), (562, 102), (522, 152), (206, 588), (126, 642), (176, 520)])
    a_left = P([(530, 158), (516, 292), (392, 520), (270, 634), (326, 520), (498, 222)])
    a_right = P([(530, 158), (562, 222), (652, 500), (722, 722), (606, 590), (536, 380), (508, 290)])
    bar = P([(440, 404), (560, 402), (714, 411), (600, 426), (432, 436)])
    g = unary_union([y_left, y_slash.difference(y_left.buffer(9)), a_left, a_right, bar])
    return norm(g, flip=True)


def norm(g, flip=False):
    if flip:
        g = af.scale(g, 1, -1, origin=(0, 0))
    x0, y0, x1, y1 = g.bounds
    s = 1 / (y1 - y0)
    return af.scale(af.translate(g, -(x0 + x1) / 2, -(y0 + y1) / 2), s, s, origin=(0, 0))


def star():
    """Four-point spark that sits over the poster logo."""
    a = [(0, 1), (0.07, 0.07), (0.45, 0), (0.07, -0.07), (0, -1), (-0.07, -0.07), (-0.45, 0), (-0.07, 0.07)]
    return P(a)


def wings():
    """Winged dagger, drawn from scratch: blade, guard, grip and layered feathers."""
    parts = [
        P([(-0.045, 0.42), (0.045, 0.42), (0.052, -0.28), (0, -0.50), (-0.052, -0.28)]),
        P([(-0.15, 0.40), (0.15, 0.40), (0.13, 0.47), (-0.13, 0.47)]),
        P([(-0.03, 0.46), (0.03, 0.46), (0.035, 0.64), (-0.035, 0.64)]),
        Point(0, 0.675).buffer(0.05),
    ]
    f = []
    for row, (n, r0, L, w) in enumerate(((7, 0.13, 0.62, 0.058), (5, 0.12, 0.40, 0.055), (4, 0.11, 0.24, 0.05))):
        for i in range(n):
            t = i / (n - 1)
            a = np.radians(8 + 62 * t - row * 4)
            base = np.array([0.10 + 0.02 * i * (row == 0), -0.20 + 0.075 * i + 0.03 * row])
            l = L * (1 - 0.28 * (1 - t) ** 2) * (1 - 0.10 * abs(t - 0.7))
            d = np.array([np.cos(a), np.sin(a)])
            n2 = np.array([-d[1], d[0]])
            tip = base + d * l
            q = [
                base - n2 * w * 0.45,
                base + d * l * 0.55 - n2 * w * 0.62,
                tip - n2 * w * 0.15,
                tip + n2 * w * 0.25,
                base + d * l * 0.5 + n2 * w * 0.42,
                base + n2 * w * 0.40,
            ]
            f.append(P(q).buffer(0.008))
    out = []
    done = None
    for p in f[::-1]:  # overlap feathers with thin gaps so each one reads
        q = p if done is None else p.difference(done.buffer(0.014))
        done = p if done is None else done.union(p)
        out.append(q)
    R = unary_union(out)
    dag = unary_union(parts)
    W = unary_union([R, af.scale(R, -1, 1, origin=(0, 0))]).difference(dag.buffer(0.02))
    return norm(unary_union([W, dag]))


def flag():
    """Union flag layers, 2:1.2, returned as {name: polygon}."""
    w, h = 1.0, 0.6
    F = box(-w, -h, w, h)
    d1 = LineString([(-w * 1.2, -h * 1.2), (w * 1.2, h * 1.2)])
    d2 = LineString([(-w * 1.2, h * 1.2), (w * 1.2, -h * 1.2)])
    white = unary_union(
        [d1.buffer(0.12, cap_style=2), d2.buffer(0.12, cap_style=2), box(-w, -0.2, w, 0.2), box(-0.2, -h, 0.2, h)]
    ).intersection(F)
    cross = unary_union([box(-w, -0.12, w, 0.12), box(-0.12, -h, 0.12, h)]).intersection(F)
    s = (
        unary_union(
            [
                d1.parallel_offset(0.04, "right").buffer(0.04, cap_style=2),
                d2.parallel_offset(0.04, "right").buffer(0.04, cap_style=2),
            ]
        )
        .intersection(F)
        .difference(box(-w, -0.2, w, 0.2).union(box(-0.2, -h, 0.2, h)))
    )
    red = unary_union([cross, s])
    white = white.difference(red)
    return dict(blue=F.difference(white.union(red)), white=white, red=red)


def text(body, font=None, size=1.0):
    """Lettering via Blender's own font outlines -> polygons (height ~ size)."""
    import bpy

    cu = bpy.data.curves.new("t", "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 4
    if font:
        cu.font = font
    cu.fill_mode = (
        "NONE" if hasattr(cu, "fill_mode") and "NONE" in cu.bl_rna.properties["fill_mode"].enum_items else cu.fill_mode
    )
    o = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(o)
    me = o.to_mesh()
    V = np.array([v.co[:2] for v in me.vertices])
    nb = {}
    ed = [tuple(e.vertices) for e in me.edges]
    if me.polygons:  # filled: recover the outline from boundary edges
        from collections import Counter

        c = Counter(tuple(sorted(k)) for p in me.polygons for k in p.edge_keys)
        ed = [e for e, n in c.items() if n == 1]
    for a, b in ed:
        nb.setdefault(a, []).append(b)
        nb.setdefault(b, []).append(a)
    seen, rings = set(), []
    for s in nb:
        if s in seen:
            continue
        L = [s]
        seen.add(s)
        while True:
            nx = [k for k in nb[L[-1]] if k not in seen]
            if not nx:
                break
            L.append(nx[0])
            seen.add(nx[0])
        if len(L) > 2:
            rings.append(Polygon(V[L]).buffer(0))
    o.to_mesh_clear()
    bpy.data.objects.remove(o)
    rings.sort(key=lambda r: -r.area)
    g = Polygon()
    for r in rings:
        g = g.symmetric_difference(r)
    return g


def polys(g):
    return [g] if g.geom_type == "Polygon" else [p for p in g.geoms if p.geom_type == "Polygon" and p.area > 1e-9]


def mesh2d(g, h):
    """Quality triangulation with max edge about h. Returns V(n,2), T(m,3), boundary edges."""
    Vs, Ts, off = [], [], 0
    for p in polys(g):
        p = p.simplify(h * 0.02)
        pts, seg, holes = [], [], []
        for r in [p.exterior] + list(p.interiors):
            c = np.array(r.coords)[:-1]
            dens = []
            for i in range(len(c)):
                a, b = c[i], c[(i + 1) % len(c)]
                n = max(1, int(np.ceil(np.linalg.norm(b - a) / h)))
                dens += [a + (b - a) * k / n for k in range(n)]
            i0 = len(pts)
            pts += dens
            seg += [(i0 + k, i0 + (k + 1) % len(dens)) for k in range(len(dens))]
        for r in p.interiors:
            holes.append(np.array(Polygon(r).representative_point().coords[0]))
        d = dict(vertices=np.array(pts), segments=np.array(seg))
        if holes:
            d["holes"] = np.array(holes)
        t = tr.triangulate(d, f"pq20a{h*h*.6:.12f}")
        Vs.append(t["vertices"])
        Ts.append(t["triangles"] + off)
        off += len(t["vertices"])
    V, T = np.vstack(Vs), np.vstack(Ts)
    e1, e2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
    neg = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0
    T[neg] = T[neg][:, ::-1]
    return V, T


def solid(g, h, thick, dome=0.0):
    """Extruded badge: returns (uv-plane xy + height) vertices, triangles, with a softly raised centre."""
    V, T = mesh2d(g, h)
    from collections import Counter

    n = len(V)
    U = Counter()
    D = {}
    for t in T:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            U[tuple(sorted((a, b)))] += 1
            D[tuple(sorted((a, b)))] = (a, b)
    E = [D[k] for k, c in U.items() if c == 1]
    bd = np.zeros(n, bool)
    bd[np.array(E).ravel()] = True
    top = np.full(n, thick)
    top[bd] = thick * (1 - dome)
    X = np.vstack([np.c_[V, top], np.c_[V, np.zeros(n)]])
    side = [[b, a, a + n] for a, b in E] + [[b, a + n, b + n] for a, b in E]
    return X, np.vstack([T, np.array(side)])


if __name__ == "__main__":
    from bl import reset

    reset()
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (1500, 380), (20, 18, 20))
    dr = ImageDraw.Draw(im)

    def draw(g, cx, cy, s, col):
        for p in polys(g):
            dr.polygon([(cx + x * s, cy - y * s) for x, y in p.exterior.coords], fill=col)
            for r in p.interiors:
                dr.polygon([(cx + x * s, cy - y * s) for x, y in r.coords], fill=(20, 18, 20))

    draw(ya(), 190, 190, 300, (200, 30, 38))
    draw(wings(), 560, 190, 300, (205, 198, 190))
    fl = flag()
    for k, c in (("blue", (30, 34, 60)), ("white", (210, 205, 200)), ("red", (170, 24, 32))):
        draw(fl[k], 920, 190, 130, c)
    draw(text("SAS"), 1170, 120, 120, (210, 205, 200))
    draw(text("YOR"), 1370, 120, 120, (200, 30, 38))
    draw(star(), 1270, 280, 80, (230, 60, 60))
    im.save("../out/art2d.png")
    X, T = solid(ya(), 0.06, 0.02)
    print("ya solid", X.shape, T.shape, "text area", text("SAS").area)
