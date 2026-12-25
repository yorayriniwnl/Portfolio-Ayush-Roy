"""Web version, step 1: collect every part in the hero pose, drop faces nobody can see, simplify to an error limit."""

import pickle, numpy as np, time, sys, collections
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pose import *
from subd import refine
from embreex import rtcore_scene as rtcs
from embreex.mesh_construction import TriangleMesh
import meshoptimizer as mo

D = pickle.load(open("anat.pkl", "rb"))
H = pickle.load(open("hero.pkl", "rb"))
names = list(D["bones"])
M = H["M"]
stage = H.get("stage")  # only the seated figure has one: camera and light positions, and the chair around it
t0 = time.time()
FILES = [
    "parts_head.pkl",
    "parts_torso.pkl",
    "parts_trims.pkl",
    "parts_hands.pkl",
    "parts_boots.pkl",
    "parts_legs.pkl",
    "parts_eyes.pkl",
    "parts_hood.pkl",
]
if stage:
    FILES.append("parts_rifle.pkl")


def limit(W, k=4):
    W = W.copy()
    o = np.argsort(-W, 1)[:, k:]
    np.put_along_axis(W, o, 0, 1)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def tri(F):
    return np.array([(f[0], f[i], f[i + 1]) for f in F for i in range(1, len(f) - 1)], np.int64)


def oct6(c, r):
    v = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.0]]) * r + c
    return v, np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)])


pieces, decals = [], []


def eye_cap(q, V, F):
    """Front cap of the eye, up to just past the iris edge."""
    sys.argv, keep = sys.argv[:1], sys.argv
    import face as FC

    sys.argv = keep
    s = 1 if q["name"].endswith("L") else -1
    g = FC.gaze_dir()
    c = V - FC.EYE[s]
    r = np.linalg.norm(np.cross(c, g), axis=1) / (FC.ER * 0.455)
    return [f for f in F if r[list(f)].max() < 1.10 and (c[list(f)] @ g).min() > 0]


for f in FILES:
    for q in pickle.load(open(f, "rb")):
        n = q["name"]
        V = np.asarray(q["V"], float)
        W = np.asarray(q["W"], float) if q["W"] is not None else np.eye(len(names))[[names.index(q["bone"])] * len(V)]
        P = np.asarray(q["P"], float) if q["P"] is not None else skin(V, W, M)
        teeth = n.startswith("Zip teeth") and stage  # close enough to the camera to be real geometry
        if "stitch" in n.lower() or n == "Lapel seam" or (n.startswith("Zip teeth") and not stage):
            decals.append(dict(name=n, group=q["group"], mat=q["mat"], P=P, F=q["F"]))
            continue
        if n == "Ball chain":  # beads become octahedra with round shading
            F0 = tri(q["F"])
            import scipy.sparse as sp
            from scipy.sparse.csgraph import connected_components

            e = np.vstack([F0[:, [0, 1]], F0[:, [1, 2]]])
            nc, lab = connected_components(sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(V), len(V))))
            vs, fs, ws, vr = [], [], [], []
            for c in range(nc):
                i = lab == c
                ce = P[i].mean(0)
                r = np.linalg.norm(P[i] - ce, axis=1).max()
                a, b = oct6(ce, r * 1.12)
                fs.append(b + 6 * c)
                vs.append(a)
                vr.append(oct6(V[i].mean(0), r * 1.12)[0])
                ws.append(np.repeat(W[i][:1], 6, 0))
            pieces.append(
                dict(
                    name=n,
                    group=q["group"],
                    mat=q["mat"],
                    V=np.vstack(vr),
                    P=np.vstack(vs),
                    W=np.vstack(ws),
                    F=np.vstack(fs),
                    smooth=180,
                    keep=True,
                )
            )
            continue
        F = q["F"]
        if n.startswith(("Iris", "Pupil")):
            continue
        if n.startswith("Cornea"):
            F = eye_cap(q, V, F)
            q = dict(q, mat="iris", name=n.replace("Cornea", "Iris"))
            n = q["name"]
        if q["sub"] and n != "Mask" and all(len(x) == 4 for x in F):
            F, S = refine(np.array(F), len(V), 1)
            V, P, W = S @ V, S @ P, S @ W
        pieces.append(
            dict(
                name=n,
                group=q["group"],
                mat=q["mat"],
                V=V,
                P=P,
                W=limit(W),
                F=tri(F),
                smooth=40 if not q["sub"] else 75,
                keep=bool(teeth),
            )
        )
for n, fn, mk in (
    ("Jacket", "jacket.pkl", "cloth"),
    ("Trousers", "trousers.pkl", "pants"),
    ("Hood", "hood.pkl", "hood"),
):
    g = pickle.load(open(fn, "rb"))
    W = limit(g["W2"])
    pieces.append(
        dict(
            name=n,
            group="Garments",
            mat=mk,
            V=unskin(g["P2"], W, M),
            P=g["P2"],
            W=W,
            F=tri(g["F2"]),
            smooth=180,
            keep=False,
        )
    )
bf = [f for f, g in zip(D["faces"], D["groups"]) if g == "body"]
Z = D["v"][:, 2]
X = np.abs(D["v"][:, 0])
bf = np.array([f for f in bf if Z[f].min() > 1.505 and X[f].max() < 0.115])
u = np.unique(bf)
mp = -np.ones(len(D["v"]), int)
mp[u] = np.arange(len(u))
F, S = refine(mp[bf], len(u), 1)
V = S @ D["v"][u]
W = limit(S @ D["W"][u].astype(float))
pieces.append(dict(name="Head", group="Head", mat="skin", V=V, P=skin(V, W, M), W=W, F=tri(F), smooth=180, keep=False))
off = np.r_[0, np.cumsum([len(p["P"]) for p in pieces])]
VV = np.vstack([p["P"] for p in pieces]).astype(np.float32)
FF = np.vstack([p["F"] + o for p, o in zip(pieces, off)])
pid = np.repeat(np.arange(len(pieces)), [len(p["F"]) for p in pieces])
print(len(pieces), "parts", len(FF), "triangles gathered", round(time.time() - t0, 1), "s", flush=True)
RV, RF = stage["room"] if stage else (np.empty((0, 3)), np.empty((0, 3), int))
AV, AF = np.vstack([VV, RV]).astype(np.float32), np.vstack([FF, RF + len(VV)]).astype(np.int32)
np.savez("web_high.npz", V=AV, F=AF)
sc = rtcs.EmbreeScene()
TriangleMesh(sc, AV, AF)
a, b, c = (VV[FF[:, k]] for k in range(3))
N = np.cross(b - a, c - a)
L = np.linalg.norm(N, axis=1)
N /= np.maximum(L, 1e-20)[:, None]
bad = L < 1e-12


def dirs(n, seed):
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    t = np.pi * (1 + 5**0.5) * i + seed
    r = np.sqrt(1 - z * z)
    d = np.stack([r * np.cos(t), r * np.sin(t), z], 1)
    return d[d[:, 2] > -0.40]


def sample(todo, rnd):
    """One point on each triangle: the middle first, then random ones."""
    w = rng.dirichlet((2, 2, 2), len(todo)).astype(np.float32) if rnd else np.full((len(todo), 3), 1 / 3, np.float32)
    return a[todo] * w[:, :1] + b[todo] * w[:, 1:2] + c[todo] * w[:, 2:]


seen = np.zeros(len(FF))
rng = np.random.default_rng(1)


def seen_from(todo, seed=1):
    """Which of these triangles can be seen from at least one of the scene's camera or light positions."""
    global rng
    rng = np.random.default_rng(seed)
    left = todo
    for rnd in range(3):
        for e in stage["eyes"].astype(np.float32):
            x = sample(left, rnd)
            d = e - x
            far = np.linalg.norm(d, axis=1)
            d /= far[:, None]
            o = x + N[left] * np.sign((N[left] * d).sum(1))[:, None] * 2.5e-4
            h = sc.run(o.astype(np.float32), d.astype(np.float32), dists=far.astype(np.float32), query="INTERSECT")
            left = left[h >= 0]
    return np.setdiff1d(todo, left, assume_unique=True)


if stage:
    todo = np.where(~bad)[0]
    with ProcessPoolExecutor(4, get_context("fork")) as pool:  # four slices side by side
        for i in pool.map(seen_from, [todo[k::4] for k in range(4)], range(1, 5)):
            seen[i] = 1
else:  # seen from a sphere of directions, floor excluded
    for rnd, nd in enumerate((26, 40, 60)):
        todo = np.where((seen == 0) & ~bad)[0]
        for d in dirs(nd, rnd * 1.7).astype(np.float32):
            s = np.sign(N[todo] @ d)[:, None]
            o = sample(todo, rnd) + N[todo] * s * 2.5e-4
            h = sc.run(o.astype(np.float32), np.repeat(d[None], len(todo), 0), query="INTERSECT")
            seen[todo] += h < 0
            if rnd:
                todo = todo[h >= 0]
vis = seen > 0
if stage:  # one more ring of triangles, so that no edge looks torn where one surface dips under another
    touched = np.zeros(len(VV), bool)
    touched[FF[vis]] = True
    vis |= touched[FF].any(1) & ~bad & (L < 6e-5)  # small ones only: a whole hidden side would waste texture
print("visible", int(vis.sum()), "of", len(FF), round(time.time() - t0, 1), "s", flush=True)
TOL = dict(
    Garments=0.0017,
    Head=0.0006,
    Eyes=0.00008,
    Mask=0.0009,
    Gloves=0.0013,
    Boots=0.0024,
    Clothing=0.0010,
    Vest=0.0014,
    Headset=0.0007,
    Watch=0.0005,
    Patch=0.0005,
    Harness=0.0008,
    Belt=0.0014,
    Gauntlets=0.0013,
)
TOL["Dog tags"] = 0.0004
TOL["Trousers gear"] = 0.0017
TOL["Hood trim"] = 0.0005
TOL["Prop"] = 0.0007
k = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
out = []
cnt = collections.Counter()
for i, p in enumerate(pieces):
    F = p["F"][vis[pid == i]]
    if not len(F):
        continue
    if not p["keep"]:
        u, inv = np.unique(F, return_inverse=True)
        F = inv.reshape(-1, 3)
        q = {x: p[x][u] for x in "VPW"}
        pos = q["P"].astype(np.float32)
        key = np.round(pos * 2e5).astype(np.int64)
        _, first, w = np.unique(key, axis=0, return_index=True, return_inverse=True)
        F = first[w.ravel()][F]
        F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        dst = np.zeros(F.size, np.uint32)
        m = mo.simplify(
            dst,
            F.ravel().astype(np.uint32),
            pos,
            target_index_count=0,
            target_error=(
                0.00012
                if p["mat"] in ("red_print", "silver_thread", "blue_print", "red_thread", "red_enamel", "lume")
                else TOL.get(p["group"], 0.0008)
            )
            * k,
            options=mo.SIMPLIFY_ERROR_ABSOLUTE | mo.SIMPLIFY_PRUNE,
        )
        S = dst[:m].reshape(-1, 3).astype(np.int64)
        if not len(S):
            continue
        full = F
        u, inv = np.unique(S, return_inverse=True)
        p = dict(p, F=inv.reshape(-1, 3), full=(pos, full, u), **{x: q[x][u] for x in "VPW"})
    else:
        p = dict(p, F=F)
    out.append(p)
    cnt[p["group"]] += len(p["F"])
print(
    "kept",
    len(out),
    "parts,",
    sum(cnt.values()),
    "triangles,",
    sum(len(p["P"]) for p in out),
    "vertices |",
    dict(cnt.most_common()),
    round(time.time() - t0, 1),
    "s",
)


def face_viewers(p):
    """Turn the triangles so that their front is the side people see: the scene shifts its shadows along the normals."""
    P, F = p["P"], p["F"]
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    area = np.linalg.norm(n, axis=1)
    n /= np.maximum(area, 1e-20)[:, None]
    mid = P[F].mean(1)
    front = np.zeros(len(F))
    for e in stage["eyes"]:
        d = e - mid
        far = np.linalg.norm(d, axis=1)
        d /= far[:, None]
        c = (n * d).sum(1)
        o = mid + n * np.sign(c)[:, None] * 0.0015 + d * 0.0010
        front += c * (
            sc.run(o.astype(np.float32), d.astype(np.float32), dists=far.astype(np.float32), query="INTERSECT") < 0
        )
    whole = -1 if (front * area).sum() < 0 else 1
    back = np.where(front * whole < 0)[0]
    turn = np.full(len(F), whole)
    if len(back):  # then the patches seen from their other side, such as the inside of a lapel
        G = coo_matrix(
            (np.ones(3 * len(back)), (np.repeat(np.arange(len(back)), 3), F[back].ravel())), (len(back), len(P))
        ).tocsr()
        k, lab = connected_components(G @ G.T)
        big = np.bincount(lab, area[back], k) / 2 > 1.0e-4  # 1 cm2
        turn[back[big[lab]]] = -whole
    side = turn[:, None].repeat(3, 1)
    u, inv = np.unique(F * 2 + (side < 0), return_inverse=True)  # a vertex on both sides becomes two
    F = inv.reshape(-1, 3)
    F[turn < 0] = F[turn < 0][:, ::-1]
    i, s = u // 2, np.where(u % 2, -1.0, 1.0)
    q = dict(p, F=F, side=s, **{x: p[x][i] for x in "VPW"})
    if "full" in p:
        q["full"] = (*p["full"][:2], p["full"][2][i])
    return q, whole < 0, float(area[turn != whole].sum() / 2)


if stage:
    turned = [face_viewers(p) for p in out]
    out = [q for q, _, _ in turned]
    print(
        sum(w for _, w, _ in turned),
        "parts turned the right way round, and",
        round(sum(a for *_, a in turned) * 1e4),
        "cm2 of linings",
    )
if stage:  # stitches on faces that were dropped must not land on whatever lies behind them
    import bpy  # noqa: F401 - mathutils only exists once bpy is loaded
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    tree = BVHTree.FromPolygons(VV.tolist(), FF.tolist())
    left = 0
    for q in decals:
        T = tri(q["F"])
        e = np.vstack([T[:, [0, 1]], T[:, [1, 2]]])
        n, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(q["P"]), len(q["P"]))))
        mid = (
            np.stack([np.bincount(lab, q["P"][:, k], n) for k in range(3)], 1) / np.bincount(lab, minlength=n)[:, None]
        )
        ok = np.array([(lambda h: h[2] is not None and vis[h[2]])(tree.find_nearest(Vector(m), 0.01)) for m in mid])
        u, k = np.unique(T[ok[lab[T[:, 0]]]], return_inverse=True)
        q["P"], q["F"] = q["P"][u], k.reshape(-1, 3)
        left += int((~ok).sum())
    decals = [q for q in decals if len(q["F"])]
    print("stitches out of sight:", left)
pickle.dump(dict(parts=out, decals=decals), open("web_parts.pkl", "wb"))
