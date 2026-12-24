"""Web version, step 1: collect every part in the hero pose, drop faces nobody can see, simplify to an error limit."""

import pickle, numpy as np, time, sys, collections
from pose import *
from subd import refine
from embreex import rtcore_scene as rtcs
from embreex.mesh_construction import TriangleMesh
import meshoptimizer as mo

D = pickle.load(open("anat.pkl", "rb"))
H = pickle.load(open("hero.pkl", "rb"))
names = list(D["bones"])
M = H["M"]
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
        if "stitch" in n.lower() or n == "Lapel seam" or n.startswith("Zip teeth"):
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
                keep=False,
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
# visibility from a sphere of directions, floor excluded
off = np.r_[0, np.cumsum([len(p["P"]) for p in pieces])]
VV = np.vstack([p["P"] for p in pieces]).astype(np.float32)
FF = np.vstack([p["F"] + o for p, o in zip(pieces, off)])
pid = np.repeat(np.arange(len(pieces)), [len(p["F"]) for p in pieces])
print(len(pieces), "parts", len(FF), "triangles gathered", round(time.time() - t0, 1), "s", flush=True)
np.savez("web_high.npz", V=VV, F=FF.astype(np.int32))
sc = rtcs.EmbreeScene()
TriangleMesh(sc, VV, FF.astype(np.int32))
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


seen = np.zeros(len(FF))
shot = np.zeros(len(FF))
rng = np.random.default_rng(1)
for rnd, nd in enumerate((26, 40, 60)):
    todo = np.where((seen == 0) & ~bad)[0]
    for d in dirs(nd, rnd * 1.7).astype(np.float32):
        w = (
            rng.dirichlet((2, 2, 2), len(todo)).astype(np.float32)
            if rnd
            else np.full((len(todo), 3), 1 / 3, np.float32)
        )
        s = np.sign(N[todo] @ d)[:, None]
        o = a[todo] * w[:, :1] + b[todo] * w[:, 1:2] + c[todo] * w[:, 2:] + N[todo] * s * 2.5e-4
        h = sc.run(o.astype(np.float32), np.repeat(d[None], len(todo), 0), query="INTERSECT")
        seen[todo] += h < 0
        if rnd:
            todo = todo[h >= 0]
vis = seen > 0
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
pickle.dump(dict(parts=out, decals=decals), open("web_parts.pkl", "wb"))
