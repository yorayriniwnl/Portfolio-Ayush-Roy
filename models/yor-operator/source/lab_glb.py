"""The seated figure for the Lab scene: posed geometry in the scene's own coordinates, no skeleton -> .glb"""

import os, pickle, sys
import numpy as np
import meshoptimizer as mo
from embreex import rtcore_scene as rtcs
from embreex.mesh_construction import TriangleMesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import web_hair, web_look
from gltf import Glb, nzr

OUT = sys.argv[1] if len(sys.argv) > 1 else "../final/yor-operator-seated.glb"
H = pickle.load(open("hero.pkl", "rb"))
names = list(pickle.load(open("anat.pkl", "rb"))["bones"])
parts = pickle.load(open("web_final.pkl", "rb"))["parts"]
stage = H["stage"]
Cm = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]])
place = lambda X: X @ Cm.T * stage["scale"] + stage["origin"]  # figure -> scene
HEAD = {"Head", "Eyes", "Mask", "Headset"}  # the scene turns these a little, together with the hair


def gather(ps):
    o = np.r_[0, np.cumsum([len(p["src"]) for p in ps])]
    X = np.vstack([p["P"][p["src"]] for p in ps])
    N = np.vstack([p["N"] for p in ps])
    uv = np.vstack([p["uv"] for p in ps])
    F = np.vstack([p["T"] + k for p, k in zip(ps, o)])
    order = np.zeros(F.size, np.uint32)
    mo.optimize_vertex_cache(order, F.ravel().astype(np.uint32), F.size, len(X))
    return X, N, uv, order.reshape(-1, 3)


def scene_of(V, F):
    sc = rtcs.EmbreeScene()
    TriangleMesh(sc, np.asarray(V, np.float32), np.asarray(F, np.int32))
    return sc


def hits(sc, o, d, far):
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    return (
        sc.run(
            o.astype(np.float32),
            d.astype(np.float32),
            dists=np.broadcast_to(far, len(o)).astype(np.float32),
            query="INTERSECT",
        )
        >= 0
    )


def hair():
    """The locks in their posed place: worn under the headset, parted at the eyes, and only those a camera can see."""
    V, N, uv, F = web_hair.build()
    M = H["M"][names.index("head")]
    move = lambda X: X @ M[:3, :3].T + M[:3, 3]
    V, N = move(V), N @ M[:3, :3].T
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]]])
    n, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(V), len(V))))
    share = lambda mask: np.bincount(lab, mask, n) / np.bincount(lab, minlength=n)

    set_ = [p for p in parts if p["group"] == "Headset"]
    o = np.r_[0, np.cumsum([len(p["P"]) for p in set_])]
    headset = scene_of(np.vstack([p["P"] for p in set_]), np.vstack([p["F"] + k for p, k in zip(set_, o)]))
    out = V - move(web_hair.C0)
    over = hits(headset, V, -out, 0.05) & ~hits(headset, V, out, 0.05)
    keep = share(over) < 0.10

    cam = H["camera"]
    for p in parts:
        if p["name"].startswith("Iris"):
            c = p["P"].mean(0)
            u = (cam - c) / np.linalg.norm(cam - c)
            t = (V - c) @ u
            r = np.linalg.norm(V - c - t[:, None] * u, axis=1)
            keep &= share((t > 0.012) & (r < 0.013)) == 0

    solid = np.load("web_high.npz")
    sc = scene_of(solid["V"], solid["F"])
    seen = np.zeros(len(V), bool)
    for e in stage["eyes"]:
        i = np.where(~seen)[0]
        d = e - V[i]
        far = np.linalg.norm(d, axis=1)
        seen[i] = ~hits(sc, V[i] + d / far[:, None] * 0.004, d, far)
    keep &= share(seen) > 0.15
    F = F[keep[lab[F[:, 0]]]]
    u, k = np.unique(F, return_inverse=True)
    print("hair strips kept", int(keep.sum()), "of", n, "->", len(u), "verts", len(F), "tris")
    return V[u], N[u], uv[u], k.reshape(-1, 3)


g = Glb()
pivot = place(H["P"]["head"])
nodes = [
    dict(name="operator-root", children=[1, 2]),
    dict(name="operator-body"),
    dict(name="operator-head", children=[3, 4]),
]
nodes[2]["translation"] = pivot.round(5).tolist()
nodes += [dict(name="operator-head-geometry"), dict(name="operator-hair")]
meshes = []
count = []
for node, (X, N, uv, F), mat, base in (
    (1, gather([p for p in parts if p["group"] not in HEAD]), 0, np.zeros(3)),
    (3, gather([p for p in parts if p["group"] in HEAD]), 0, pivot),
    (4, hair(), 1, pivot),
):
    p, c, k = g.prim(place(X) - base, N @ Cm.T, uv, F, mat)
    nodes[node].update(mesh=len(meshes), translation=c.tolist(), scale=[k] * 3)
    meshes.append(dict(name=nodes[node]["name"], primitives=[p]))
    count.append((nodes[node]["name"], len(X), len(F)))
imgs = [g.image(open(f"../out/web_{n}.webp", "rb").read(), n) for n in ("base", "orm", "normal")] + web_hair.pictures(g)
g.save(
    OUT,
    extensionsUsed=["KHR_mesh_quantization", "EXT_texture_webp"],
    extensionsRequired=["KHR_mesh_quantization", "EXT_texture_webp"],
    scene=0,
    scenes=[dict(name="YOR Operator, seated", nodes=[0])],
    nodes=nodes,
    meshes=meshes,
    images=imgs,
    samplers=web_look.SAMPLER,
    textures=web_look.textures(),
    materials=web_look.materials(sheen=False),
)
print(count, "| pivot", pivot.round(3), "| file", os.path.getsize(OUT), "bytes")
