"""Web version, step 6: hair locks, skeleton, breathing loop -> one self-contained .glb (KHR_mesh_quantization + WebP)."""

import pickle, numpy as np, json, struct, io, os, sys
from PIL import Image
from pose import *
import hero as HR, meshoptimizer as mo

OUT = sys.argv[1] if len(sys.argv) > 1 else "../final/yor-operator.glb"
d = pickle.load(open("web_final.pkl", "rb"))
parts = d["parts"]
names = HR.RIG.names
B = HR.B
I = {n: i for i, n in enumerate(names)}
Cm = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]])
nzr = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def quat(R):
    """Rotation matrices (n,3,3) -> xyzw, sign-continuous along the first axis."""
    import scipy.spatial.transform as st

    q = st.Rotation.from_matrix(R).as_quat()
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    return q


# ---------- hair
def hair_texture(S=512, seed=5, cols=8):
    """Eight lock variants: the left half for the shaded inner layer, the right half for the top layer."""
    r = np.random.default_rng(seed)
    W = S // cols
    img = np.zeros((S, S, 4), np.float32)
    s = np.linspace(0, 1, S)[:, None]
    px = (np.arange(W) + 0.5)[None]
    for v in range(cols):
        rgb = np.zeros((S, W))
        al = np.zeros((S, W))
        m = 34 if v < cols // 2 else 28
        tone = 0.55 if v < cols // 2 else 1.0
        for j in range(m):
            x0 = r.uniform(-0.88, 0.88)
            x1 = x0 * r.uniform(0.05, 0.55) + r.normal(0, 0.07)
            ln = r.uniform(0.88, 1.0) if r.random() > 0.28 else r.uniform(0.50, 0.86)
            x = (
                x0
                + (x1 - x0) * np.minimum(s / ln, 1) ** 1.4
                + 0.05 * np.sin(s * r.uniform(3, 8) + r.uniform(0, 6)) * np.minimum(s * 3, 1)
            ) * 0.5 + 0.5
            w = r.uniform(1.6, 3.2) * np.clip((ln - s) / 0.26, 0, 1) ** 0.7
            c = np.clip(w / 2 + 0.5 - np.abs(px - x * W), 0, 1) * (s < ln) * np.clip(w * 1.4, 0, 1)
            b = r.uniform(0.35, 1.7) * tone * (0.30 + 0.70 * np.clip(s / 0.45, 0, 1))
            rgb = rgb * (1 - c) + b * c
            al = al + (1 - al) * c
        img[:, v * W : (v + 1) * W, 0] = rgb
        img[:, v * W : (v + 1) * W, 3] = al
    a = img[..., 3]
    from scipy.ndimage import distance_transform_edt

    i = distance_transform_edt(a < 0.25, return_distances=False, return_indices=True)
    L = img[..., 0] / np.maximum(a, 1e-3)
    L = L[i[0], i[1]]
    col = np.array([0.0036, 0.0030, 0.0032]) * np.clip(L, 0.1, 2.0)[..., None]
    g = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.clip(col, 1e-9, 1) ** (1 / 2.4) - 0.055)
    return np.dstack([(g * 255 + 0.5).astype(np.uint8), (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)])


C0 = np.array([0, -0.045, 1.690])


def clusters(H, k, seed=3, q=65):
    """Group the groomed strands into k locks and pick one real, fairly long strand to stand for each."""
    from scipy.cluster.vq import kmeans2

    r = np.random.default_rng(seed)
    L = np.linalg.norm(np.diff(H, axis=1), axis=2).sum(1)
    H, L = H[L > 0.035], L[L > 0.035]
    X = np.concatenate([H[:, 0], H[:, 7] * 1.2, H[:, 13] * 1.3, H[:, 19] * 1.2], 1)
    c, lab = kmeans2(X, X[r.choice(len(X), k, False)], iter=6, minit="matrix", seed=seed)
    d = np.linalg.norm(X - c[lab], axis=1)
    pick, half = [], []
    for ids in np.split(np.argsort(lab, kind="stable"), np.cumsum(np.bincount(lab, minlength=k))[:-1]):
        if len(ids) < 6:
            continue
        lg = ids[L[ids] >= np.percentile(L[ids], q)]
        m = lg[d[lg].argmin()]
        pick.append(m)
        half.append(np.sqrt((np.linalg.norm(H[ids] - H[ids].mean(0), axis=2) ** 2).mean(0)))
    return H[pick], np.array(half), L[pick]


def ribbons(G, half, seed, rows, inner):
    """One flat strip per lock. Its normals lean outward at the edges, so it shades like a round lock."""
    r = np.random.default_rng(seed)
    t = np.linspace(0, 1, G.shape[1])
    V, Nn, UV, F = [], [], [], []
    o = 0
    for i in range(len(G)):
        k = rows[i]
        u = np.linspace(0, 1, k)
        X = np.stack([np.interp(u, t, G[i, :, c]) for c in range(3)], 1)
        T = nzr(np.gradient(X, axis=0))
        rad = nzr(X - C0)
        nn = nzr(rad - (rad * T).sum(-1, keepdims=True) * T)
        s = np.cross(T, nn)
        a = r.normal(0, 0.38)
        s2 = s * np.cos(a) + nn * np.sin(a)
        n2 = nn * np.cos(a) - s * np.sin(a)
        w = np.interp(u, t, half[i]) * np.interp(u, [0, 0.12, 0.55, 0.85, 1], [0.85, 1.0, 1.0, 0.85, 0.55])
        m = nzr(rad * 0.6 + n2 * 0.6)
        v = r.integers(0, 4) + (0 if inner[i] else 4)
        fl = 1 if r.random() < 0.5 else -1
        for sd in (-1, 1):
            V.append(X + s2 * (w * sd)[:, None])
            Nn.append(nzr(m + s2 * sd * 0.55))
            UV.append(np.c_[np.full(k, (v + 0.5 + 0.47 * sd * fl) / 8), u * 0.985 + 0.004])
        q = np.arange(k - 1)
        F.append(np.c_[o + q, o + k + q, o + k + q + 1])
        F.append(np.c_[o + q, o + k + q + 1, o + q + 1])
        o += 2 * k
    return np.vstack(V), np.vstack(Nn), np.vstack(UV), np.vstack(F)


def strays(H, n, seed, w=0.0011):
    """Single hairs that break up the outline."""
    r = np.random.default_rng(seed)
    d = np.linalg.norm((H[:, 13] - C0) * [1, 0.9, 0.8], axis=1)
    p = np.clip(d - np.percentile(d, 45), 1e-6, None) ** 1.5
    S = H[r.choice(len(H), n, False, p / p.sum())][:, [3, 8, 13, 19]]
    rad = nzr(S - C0)
    T = nzr(np.gradient(S, axis=1))
    s = nzr(np.cross(T, rad))
    W = np.array([1.0, 0.9, 0.6])[None, :, None] * w / 2
    V = np.concatenate([S[:, :3] - s[:, :3] * W, S[:, :3] + s[:, :3] * W, S[:, 3:]], 1)
    N = np.concatenate([rad[:, :3], rad[:, :3], rad[:, 3:]], 1)
    k = np.arange(n)[:, None] * 7
    f = np.vstack([k + [0, 3, 4], k + [0, 4, 1], k + [1, 4, 5], k + [1, 5, 2], k + [2, 5, 6]])
    uv = np.tile([[(6 + 0.5) / 8, y] for y in (0.25, 0.45, 0.6, 0.25, 0.45, 0.6, 0.62)], (n, 1))
    return V.reshape(-1, 3), nzr(N.reshape(-1, 3)), uv, f


def spikes(S, w):
    """Lashes and brow hairs as slim triangles."""
    a, m, b = S[:, 0], S[:, S.shape[1] // 2], S[:, -1]
    side = nzr(np.cross(b - a, [0, 1.0, 0]))
    V = np.stack([a - side * w / 2, a + side * w / 2, m + (m - (a + b) / 2) * 0.6 + side * w * 0.30, b], 1).reshape(
        -1, 3
    )
    N = np.tile([0, -1.0, 0.15], (len(V), 1))
    k = np.arange(len(S))[:, None] * 4
    return V, nzr(N), np.tile([0.0625, 0.5], (len(V), 1)), np.vstack([k + [0, 1, 2], k + [0, 2, 3]])


z = np.load("hair.npz")
h_ = z["hair"].astype(float)
fr = (h_[:, 19, 1] < -0.095) & (h_[:, 19, 2] < 1.775)
A_, B_ = clusters(h_[fr], 560, 3, 80), clusters(h_[~fr], 860, 4)
G, D, ln = (np.concatenate([a, b]) for a, b in zip(A_, B_))
print("front strands", int(fr.sum()), "locks", len(A_[0]))
half = np.clip(D * 0.70, 0.0032, 0.0060)
depth = np.linalg.norm((G[:, 12] - C0) * [1, 0.9, 0.8], axis=1)
rows = np.clip(np.round(ln / 0.026).astype(int) + 1, 3, 7)
H = [
    ribbons(G, half, 1, rows, depth < np.percentile(depth, 42)),
    strays(z["hair"].astype(float), 420, 4),
    spikes(z["lashes"], 0.00042),
    spikes(z["brows"][::2], 0.00075),
]
print("locks", len(G), "median half-width mm", round(float(np.median(half)) * 1e3, 1), "rows", rows.mean().round(1))
o = np.r_[0, np.cumsum([len(h[0]) for h in H])]
hV, hN, hUV = (np.vstack([h[c] for h in H]) for c in range(3))
hF = np.vstack([h[3] + k for h, k in zip(H, o)])
print("hair", len(hV), "verts", len(hF), "tris")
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
bin_, views, acc = bytearray(), [], []
J = dict(
    asset=dict(
        version="2.0",
        generator="YOR operator build scripts",
        copyright="YOR operator character. Body proportions based on the MakeHuman base mesh (CC0).",
    ),
    extensionsUsed=["KHR_mesh_quantization", "EXT_texture_webp", "KHR_materials_specular"],
    extensionsRequired=["KHR_mesh_quantization", "EXT_texture_webp"],
)


def view(b, target=None, stride=None):
    while len(bin_) % 4:
        bin_.append(0)
    v = dict(buffer=0, byteOffset=len(bin_), byteLength=len(b))
    (v.update(target=target) if target else None)
    (v.update(byteStride=stride) if stride else None)
    bin_.extend(b)
    views.append(v)
    return len(views) - 1


def accessor(a, ct, typ, norm=False, target=None, pad=None, mm=False):
    a = np.asarray(a)
    st = None
    raw = a
    if pad:
        raw = np.zeros((len(a), pad), a.dtype)
        raw[:, : a.shape[1]] = a
        st = raw.itemsize * pad
    x = dict(bufferView=view(raw.tobytes(), target, st), componentType=ct, count=len(a), type=typ)
    (x.update(normalized=True) if norm else None)
    (
        x.update(
            min=a.min(0).tolist() if a.ndim > 1 else [float(a.min())],
            max=a.max(0).tolist() if a.ndim > 1 else [float(a.max())],
        )
        if mm
        else None
    )
    acc.append(x)
    return len(acc) - 1


def quantise(X):
    lo, hi = X.min(0), X.max(0)
    c = (lo + hi) / 2
    s = float((hi - lo).max() / 2 * 1.0001)
    return np.round((X - c) / s * 32767).astype(np.int16), c, s


def prim(X, N, uv, F, mat, extra=None):
    q, c, s = quantise(X)
    at = dict(
        POSITION=accessor(q, 5122, "VEC3", True, 34962, 4, True),
        NORMAL=accessor(np.round(nzr(N) * 127).astype(np.int8), 5120, "VEC3", True, 34962, 4),
        TEXCOORD_0=accessor(np.round(np.clip(uv, 0, 1) * 65535).astype(np.uint16), 5123, "VEC2", True, 34962),
    )
    at.update(extra or {})
    return (
        dict(attributes=at, indices=accessor(F.ravel().astype(np.uint16), 5123, "SCALAR", target=34963), material=mat),
        c,
        s,
    )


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


def image(b, name):
    return dict(bufferView=view(b), mimeType="image/webp", name=name)


hb = io.BytesIO()
Image.fromarray(hair_texture()).save(hb, "WEBP", quality=82, alpha_quality=80, method=6)
Image.fromarray(hair_texture()).save("../out/web_hair.png")
ab = io.BytesIO()
g_ = np.clip(np.linspace(0, 1, 64) / 0.55, 0, 1)
lay = np.r_[np.full(4, 0.45), np.full(4, 1.0)]
Image.fromarray(
    (np.repeat((0.12 + 0.88 * g_[:, None] ** 1.2) * lay[None], 4, 1)[..., None] * 255).astype(np.uint8).repeat(3, 2)
).save(ab, "WEBP", quality=90, method=6)
imgs = [image(open(f"../out/web_{n}.webp", "rb").read(), n) for n in ("base", "orm", "normal")] + [
    image(hb.getvalue(), "hair"),
    image(ab.getvalue(), "hair-depth"),
]
J.update(
    scene=0,
    scenes=[dict(name="YOR Operator", nodes=[0, 1])],
    nodes=nodes,
    skins=[dict(name="YOR Rig", joints=list(range(J0, J0 + len(names))), inverseBindMatrices=ib, skeleton=J0)],
    meshes=[dict(name="Operator Body", primitives=[pb]), dict(name="Operator Hair", primitives=[ph])],
    animations=[dict(name="Idle", channels=ch_, samplers=sm)],
    images=imgs,
    samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
    textures=[dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=i))) for i in range(5)],
    materials=[
        dict(
            name="Operator",
            doubleSided=True,
            pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=1)),
            occlusionTexture=dict(index=1, strength=1.0),
            normalTexture=dict(index=2, scale=0.9),
            extensions=dict(KHR_materials_specular=dict(specularFactor=0.55)),
        ),
        dict(
            name="Hair",
            doubleSided=True,
            alphaMode="MASK",
            alphaCutoff=0.38,
            pbrMetallicRoughness=dict(baseColorTexture=dict(index=3), metallicFactor=0.0, roughnessFactor=0.37),
            occlusionTexture=dict(index=4),
            extensions=dict(KHR_materials_specular=dict(specularFactor=0.42)),
        ),
    ],
)
while len(bin_) % 4:
    bin_.append(0)
J.update(accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(bin_))])
js = json.dumps(J, separators=(",", ":")).encode()
js += b" " * (-len(js) % 4)
open(OUT, "wb").write(
    struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(bin_))
    + struct.pack("<I4s", len(js), b"JSON")
    + js
    + struct.pack("<I4s", len(bin_), b"BIN\0")
    + bytes(bin_)
)
print(
    "body",
    len(V),
    "verts",
    len(F),
    "tris | channels",
    len(ch_),
    "| hair texture",
    round(len(hb.getvalue()) / 1e3),
    "KB | file",
    round(os.path.getsize(OUT) / 1e6, 3),
    "MB",
)
