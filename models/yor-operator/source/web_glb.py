"""Web version, step 6: hair locks, skeleton, breathing loop -> one self-contained .glb (KHR_mesh_quantization + WebP)."""

import os, pickle, sys
import numpy as np
from pose import *
import hero as HR, meshoptimizer as mo
import web_hair, web_look
from gltf import Glb, nzr

OUT = sys.argv[1] if len(sys.argv) > 1 else "../final/yor-operator.glb"
d = pickle.load(open("web_final.pkl", "rb"))
parts = d["parts"]
names = HR.RIG.names
B = HR.B
I = {n: i for i, n in enumerate(names)}
Cm = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]])


def quat(R):
    """Rotation matrices (n,3,3) -> xyzw, sign-continuous along the first axis."""
    import scipy.spatial.transform as st

    q = st.Rotation.from_matrix(R).as_quat()
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    return q


hV, hN, hUV, hF = web_hair.build()
# ---------- body
o = np.r_[0, np.cumsum([len(p["src"]) for p in parts])]
V = np.vstack([p["V"][p["src"]] for p in parts])
P = np.vstack([p["P"][p["src"]] for p in parts])
W = np.vstack([p["W"][p["src"]] for p in parts])
Nh = np.vstack([p["N"] for p in parts])
UV = np.vstack([p["uv"] for p in parts])
F = np.vstack([p["T"] + k for p, k in zip(parts, o)])
M0 = HR.hero(quiet=True)[2]
T = np.einsum("ij,jkl->ikl", W, M0)[:, :3, :3]
Nr = nzr(np.einsum("ikj,ik->ij", T, Nh))
assert len(V) < 65536  # normals taken back to the rest pose with the transpose, as skinning re-applies the matrix
ix = np.argsort(-W, 1)[:, :4]
w = np.take_along_axis(W, ix, 1)
w /= w.sum(1, keepdims=True)
wq = np.floor(w * 255 + 0.5).astype(int)
wq[:, 0] += 255 - wq.sum(1)
ix = np.where(wq > 0, ix, 0)
F2 = np.zeros(F.size, np.uint32)
mo.optimize_vertex_cache(F2, F.ravel().astype(np.uint32), F.size, len(V))
F = F2.reshape(-1, 3)
# ---------- glTF
g = Glb()
accessor, prim = g.accessor, g.prim
pb, cb, sb = prim(
    V @ Cm.T,
    Nr @ Cm.T,
    UV,
    F,
    0,
    dict(
        JOINTS_0=accessor(ix.astype(np.uint8), 5121, "VEC4", target=34962),
        WEIGHTS_0=accessor(wq.astype(np.uint8), 5121, "VEC4", True, 34962),
    ),
)
hh = B["head"]["head"]
ph, ch, sh = prim((hV - hh) @ Cm.T, hN @ Cm.T, hUV, hF, 1)
heads = np.array([B[n]["head"] for n in names]) @ Cm.T
ibm = np.tile(np.eye(4), (len(names), 1, 1))
ibm[:, :3, :3] *= sb
ibm[:, :3, 3] = cb - heads
ib = accessor(ibm.transpose(0, 2, 1).reshape(-1, 16).astype(np.float32), 5126, "MAT4")


def local(M):
    R = Cm @ M[:, :3, :3] @ Cm.T
    X = np.einsum("ikl,il->ik", M[:, :3, :3], np.array([B[n]["head"] for n in names])) + M[:, :3, 3]
    X = X @ Cm.T
    par = [names.index(B[n]["parent"]) if B[n]["parent"] else -1 for n in names]
    Rl = np.array([R[i] if p < 0 else R[p].T @ R[i] for i, p in enumerate(par)])
    Tl = np.array([X[i] if p < 0 else R[p].T @ (X[i] - X[p]) for i, p in enumerate(par)])
    return Rl, Tl, par


R0, T0, par = local(M0)
q0 = quat(R0)
nodes = [dict(name="YOR Operator", children=[]), dict(name="Operator Body", mesh=0, skin=0)]
J0 = len(nodes)
for i, n in enumerate(names):
    nodes.append(dict(name=n, translation=T0[i].round(6).tolist(), rotation=(q0[i] / np.linalg.norm(q0[i])).tolist()))
for i, p in enumerate(par):
    (nodes[0] if p < 0 else nodes[J0 + p]).setdefault("children", []).append(J0 + i)
nodes.append(dict(name="Operator Hair", mesh=1, translation=ch.tolist(), scale=[sh] * 3))
nodes[J0 + I["head"]].setdefault("children", []).append(len(nodes) - 1)
nk = 32
K = HR.idle(nk)
K = np.concatenate([K, K[:1]])
L = [local(k) for k in K]
times = accessor(np.linspace(0, 4, nk + 1).astype(np.float32), 5126, "SCALAR", mm=True)
ch_, sm = [], []
for i, n in enumerate(names):
    q = quat(np.array([l[0][i] for l in L]))
    tr = np.array([l[1][i] for l in L])
    if np.abs(q - q[0]).max() > 1e-4:
        sm.append(
            dict(
                input=times,
                output=accessor(np.round(q * 32767).astype(np.int16), 5122, "VEC4", True),
                interpolation="LINEAR",
            )
        )
        ch_.append(dict(sampler=len(sm) - 1, target=dict(node=J0 + i, path="rotation")))
    if np.abs(tr - tr[0]).max() > 1e-5:
        sm.append(dict(input=times, output=accessor(tr.astype(np.float32), 5126, "VEC3"), interpolation="LINEAR"))
        ch_.append(dict(sampler=len(sm) - 1, target=dict(node=J0 + i, path="translation")))


imgs = [g.image(open(f"../out/web_{n}.webp", "rb").read(), n) for n in ("base", "orm", "normal")] + web_hair.pictures(g)
g.save(
    OUT,
    extensionsUsed=["KHR_mesh_quantization", "EXT_texture_webp", "KHR_materials_specular"],
    extensionsRequired=["KHR_mesh_quantization", "EXT_texture_webp"],
    scene=0,
    scenes=[dict(name="YOR Operator", nodes=[0, 1])],
    nodes=nodes,
    skins=[dict(name="YOR Rig", joints=list(range(J0, J0 + len(names))), inverseBindMatrices=ib, skeleton=J0)],
    meshes=[dict(name="Operator Body", primitives=[pb]), dict(name="Operator Hair", primitives=[ph])],
    animations=[dict(name="Idle", channels=ch_, samplers=sm)],
    images=imgs,
    samplers=web_look.SAMPLER,
    textures=web_look.textures(),
    materials=web_look.materials(),
)
print(
    "body",
    len(V),
    "verts",
    len(F),
    "tris | channels",
    len(ch_),
    "| file",
    round(os.path.getsize(OUT) / 1e6, 3),
    "MB",
)
