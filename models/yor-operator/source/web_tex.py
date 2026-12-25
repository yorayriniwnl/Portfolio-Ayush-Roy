"""Web version, step 5: contact shadows, stitches, swatches -> three compact textures."""

import pickle, numpy as np, time, scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom
from embreex import rtcore_scene as rtcs
from embreex.mesh_construction import TriangleMesh
import bpy  # noqa: F401 - mathutils only exists once bpy is loaded
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from PIL import Image

t0 = time.time()
d = pickle.load(open("web_uv.pkl", "rb"))
parts = d["parts"]
hi = np.load("web_high.npz")
sc = rtcs.EmbreeScene()
TriangleMesh(sc, hi["V"].astype(np.float32), hi["F"].astype(np.int32))
rng = np.random.default_rng(2)
B = lambda n: np.load(f"../out/bake_{n}.npy")[::-1].copy()  # row 0 = v 0, which is also glTF's convention


def ao(P, N, rays=36, far=0.20):
    """Share of the sky each point sees within 20 cm, measured on the full-detail model."""
    P, N = P.astype(np.float32), N.astype(np.float32)
    h = sc.run(P + N * 0.005, -N, dists=np.full(len(P), 0.010, np.float32), query="DISTANCE")
    o = np.where((h < 0.0099)[:, None], P + N * (0.005 - h[:, None] + 0.0006), P + N * 0.002).astype(np.float32)
    a = np.abs(N[:, 0]) > 0.8
    t = np.cross(N, np.where(a[:, None], [0, 1, 0], [1, 0, 0]))
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    b = np.cross(N, t)
    acc = np.zeros(len(P))
    ph = rng.random(len(P)) * 6.28318
    for i in range(rays):
        u = (i + 0.5) / rays
        r, z = np.sqrt(u), np.sqrt(1 - u)
        f = ph + i * 2.39996
        dr = (t * (r * np.cos(f))[:, None] + b * (r * np.sin(f))[:, None] + N * z).astype(np.float32)
        acc += sc.run(o, dr, dists=np.full(len(P), far, np.float32), query="INTERSECT") < 0
    return acc / rays


def ao2(P, N, rays=36, far=0.20):
    return np.maximum(ao(P, N, rays, far), ao(P, -N, rays, far))  # cloth is seen from either side


def fill(img, mask):
    i = distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return img[i[0], i[1]]


pos, nrm = B("pos"), B("nrm")
mask = np.abs(nrm).sum(2) > 0.1
y, x = np.where(mask)
A = np.zeros(mask.shape)
n = nrm[y, x]
n /= np.linalg.norm(n, axis=1, keepdims=True)
A[y, x] = ao2(pos[y, x], n, 28)
w = gaussian_filter(mask.astype(float), 0.7)
A = np.where(mask, gaussian_filter(A * mask, 0.7) / np.maximum(w, 1e-6), 0)
print("texel AO", len(y), "mean", round(A[mask].mean(), 3), round(time.time() - t0, 1), "s", flush=True)
mask &= ~(np.abs(pos).sum(2) < 1e-6)
A = fill(A, mask)
base = np.clip(B("base"), 0, 1)
R = base.shape[0]
rough = np.clip(B("rough")[..., 0], 0, 1)
normal = B("normal")
metal = np.zeros((R, R))
rough2 = np.kron(rough, np.ones((2, 2)))
# ---- stitches and zip teeth, splatted at sub-texel accuracy
low = [p for p in parts if not p["flat"]]
V = np.vstack([p["P"][p["src"]] for p in low])
UV = np.vstack([p["uv"] for p in low])
o = np.r_[0, np.cumsum([len(p["src"]) for p in low])]
T = np.vstack([p["T"] + k for p, k in zip(low, o)])
tree = BVHTree.FromPolygons([Vector(v) for v in V], [tuple(map(int, t)) for t in T], epsilon=0.0)
COL = dict(
    thread_dark=(0.075, 0.070, 0.074),
    thread_grey=(0.12, 0.115, 0.12),
    thread_red=(0.42, 0.0088, 0.0155),
    red_thread=(0.44, 0.0088, 0.0165),
    silver_thread=(0.52, 0.48, 0.44),
    zip=(0.62, 0.59, 0.57),
)


def uv_of(p, far):
    c, _, t, dist = tree.find_nearest(Vector(p), far)
    if c is None:
        return None
    a, b, cc = V[T[t]]
    e0, e1, e2 = b - a, cc - a, np.array(c) - a
    d00, d01, d11, d20, d21 = e0 @ e0, e0 @ e1, e1 @ e1, e2 @ e0, e2 @ e1
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-18:
        return None
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den
    return UV[T[t, 0]] * (1 - v - w) + UV[T[t, 1]] * v + UV[T[t, 2]] * w


SW = dict(
    thread_grey=((0.085, 0.080, 0.084), 0.6, 0),
    steel=((0.56, 0.54, 0.53), 0.26, 1),
    steel_polished=((0.70, 0.69, 0.68), 0.12, 1),
    gunmetal=((0.115, 0.112, 0.120), 0.32, 1),
    chain=((0.62, 0.60, 0.58), 0.22, 1),
    zip=((0.60, 0.57, 0.55), 0.30, 1),
    red_metal=((0.52, 0.012, 0.022), 0.26, 1),
    red_print=((0.46, 0.0095, 0.0175), 0.42, 0),
    red_enamel=((0.32, 0.0055, 0.0115), 0.18, 0),
    black=((0.005, 0.005, 0.0055), 0.5, 0),
    black_ceramic=((0.007, 0.007, 0.0078), 0.14, 0),
    polymer=((0.0165, 0.016, 0.0175), 0.38, 0),
    soft_touch=((0.019, 0.0185, 0.02), 0.5, 0),
    rubber=((0.012, 0.0118, 0.0125), 0.66, 0),
    sole=((0.010, 0.0098, 0.0102), 0.70, 0),
    lace=((0.023, 0.0215, 0.0225), 0.7, 0),
    dial=((0.004, 0.004, 0.0045), 0.3, 0),
    lume=((0.62, 0.58, 0.50), 0.5, 0),
    velcro=((0.008, 0.0078, 0.0088), 0.92, 0),
    red_leather=((0.24, 0.006, 0.010), 0.44, 0),
    silver_thread=((0.54, 0.50, 0.46), 0.6, 0),
    blue_print=((0.009, 0.014, 0.052), 0.6, 0),
    leather=((0.0135, 0.012, 0.0125), 0.38, 0),
    leather2=((0.017, 0.0135, 0.013), 0.42, 0),
    croc=((0.0125, 0.011, 0.0115), 0.36, 0),
    nylon=((0.0115, 0.0112, 0.0126), 0.68, 0),
    nylon2=((0.015, 0.0144, 0.0158), 0.66, 0),
    webbing=((0.023, 0.0215, 0.023), 0.62, 0),
    red_cloth=((0.34, 0.007, 0.013), 0.68, 0),
    glove=((0.011, 0.0102, 0.011), 0.36, 0),
    glove_plate=((0.0135, 0.0125, 0.0135), 0.32, 0),
    boot=((0.012, 0.0105, 0.0108), 0.36, 0),
    patch=((0.009, 0.0085, 0.0098), 0.8, 0),
    pants=((0.0070, 0.0066, 0.0078), 0.62, 0),
    cloth=((0.0070, 0.0066, 0.0078), 0.56, 0),
    hood=((0.0070, 0.0066, 0.0078), 0.56, 0),
    shirt=((0.0085, 0.0083, 0.0095), 0.78, 0),
    mask=((0.0098, 0.0095, 0.0108), 0.72, 0),
    thread_dark=((0.040, 0.037, 0.040), 0.6, 0),
    red_thread=((0.42, 0.0085, 0.016), 0.6, 0),
    thread_red=((0.40, 0.0085, 0.015), 0.6, 0),
    crystal=((0.004, 0.004, 0.0045), 0.06, 0),
    skin=((0.52, 0.30, 0.20), 0.48, 0),
    brass=((0.78, 0.50, 0.20), 0.36, 0.7),
)
gone = [m for m in d["swatch"]["mats"] if m not in SW]
assert not gone, gone
cov = {}
done = miss = 0
for q in d["decals"]:
    P = q["P"]
    tris = np.array([(f[0], f[i], f[i + 1]) for f in q["F"] for i in range(1, len(f) - 1)])
    e = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]]])
    nc, lab = connected_components(sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(P), len(P))))
    od = np.argsort(lab, kind="stable")
    cut = np.flatnonzero(np.diff(lab[od])) + 1
    zipm = q["mat"] == "zip"
    C = cov.setdefault(q["mat"], np.zeros((R, R)))
    for ids in np.split(od, cut):
        p = P[ids]
        c = p.mean(0)
        u, s, vt = np.linalg.svd(p - c, full_matrices=False)
        L = (p - c) @ vt[0]
        W = (p - c) @ vt[1]
        a, b = c + vt[0] * L.min(), c + vt[0] * L.max()
        ua, ub = uv_of(a, 0.008), uv_of(b, 0.008)
        ln = L.max() - L.min()
        wd = max(W.max() - W.min(), 1e-4)
        if ua is None or ub is None or np.linalg.norm(ua - ub) * R > ln * d["tpu"] * 2.4 + 1.5:
            miss += 1
            continue
        done += 1
        k = 7
        m = 3
        g = np.linspace(0, 1, k)[:, None]
        line = (ua * (1 - g) + ub * g) * R
        dr = line[-1] - line[0]
        dl = max(np.linalg.norm(dr), 1e-6)
        pr = np.array([-dr[1], dr[0]]) / dl
        wpx = max(wd * dl / max(ln, 1e-6), 0.55)
        pts = np.concatenate([line + pr * wpx * f for f in np.linspace(-0.5, 0.5, m) * (2 / 3)]) - 0.5
        amt = max(dl, 0.8) * wpx / len(pts)
        i0 = np.floor(pts).astype(int)
        fr = pts - i0
        for dx in (0, 1):
            for dy in (0, 1):
                np.add.at(
                    C,
                    (np.clip(i0[:, 1] + dy, 0, R - 1), np.clip(i0[:, 0] + dx, 0, R - 1)),
                    amt * np.abs(1 - dx - fr[:, 0]) * np.abs(1 - dy - fr[:, 1]),
                )
for k, C in cov.items():
    a = np.clip(C * 1.25, 0, 1)[..., None]
    base = base * (1 - a) + np.array(COL.get(k, SW.get(k, ((0.04, 0.037, 0.04),))[0])) * a
    rough2 = rough2 * (1 - a[..., 0]) + (0.28 if k == "zip" else 0.6) * a[..., 0]
    metal = np.maximum(metal, a[..., 0] * (k == "zip"))
print("stitches drawn", done, "skipped", miss, round(time.time() - t0, 1), "s", flush=True)
# ---- shade the colour a little with the contact shadows; the rest goes to the occlusion channel
A2 = np.clip(zoom(A, 2, order=1), 0, 1)
base = base * (0.42 + 0.58 * np.clip(A2 * 1.25, 0, 1) ** 1.15)[..., None]
bx = d["swatch"]["box"] * R
wide = d["swatch"]["wide"]
ms = d["swatch"]["mats"]
x0, y0, x1, y1 = bx
n = len(ms)
flatN = np.array([0.5, 0.5, 1.0])
X0, Y0, X1, Y1 = (int(np.clip(np.floor(v), 0, R)) for v in (x0 - 1, y0 - 1, x1 + 2, y1 + 2))
gy, gx = np.mgrid[Y0:Y1, X0:X1]
s = (gx + 0.5 - x0) / (x1 - x0) if wide else (gy + 0.5 - y0) / (y1 - y0)
t = np.clip(((gy + 0.5 - y0) / (y1 - y0) if wide else (gx + 0.5 - x0) / (x1 - x0)) * 1.16 - 0.08, 0, 1)
k = np.clip((s * n).astype(int), 0, n - 1)
cc = np.array([SW[m][0] for m in ms])
base[Y0:Y1, X0:X1] = cc[k] * (0.30 + 0.70 * t)[..., None]
rough2[Y0:Y1, X0:X1] = np.array([SW[m][1] for m in ms])[k]
metal[Y0:Y1, X0:X1] = np.array([SW[m][2] for m in ms])[k]
A2[Y0:Y1, X0:X1] = t
normal[Y0 // 2 : Y1 // 2 + 1, X0 // 2 : X1 // 2 + 1] = flatN
aoP = 0
for p in parts:
    if not p["flat"]:
        continue
    a = np.clip(ao2(p["P"], p["N"], 24, 0.12) * 1.15, 0, 1)
    i = ms.index(p["mat"])
    u = (i + 0.5) / n
    v = (a + 0.08) / 1.16
    p["uv"] = (
        np.c_[np.full(len(a), x0 + (x1 - x0) * u), y0 + (y1 - y0) * v] / R
        if wide
        else np.c_[x0 + (x1 - x0) * v, np.full(len(a), y0 + (y1 - y0) * u)] / R
    )
    aoP += len(a)
if pickle.load(open("hero.pkl", "rb")).get("stage"):  # the Lab is a dim room: open up the blacks, leave the rest alone
    lum = base @ np.array([0.2126, 0.7152, 0.0722])
    base = base * (1 + 1.5 * np.exp(-lum / 0.05))[..., None]
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 1e-9, 1) ** (1 / 2.4) - 0.055)


def pool(a, k):
    return a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, *a.shape[2:]).mean((1, 3))


rough2 = np.where(
    metal > 0.5, rough2, rough2 + 0.17 * np.clip((rough2 - 0.47) / 0.07, 0, 1) * (rough2 < 0.82)
)  # the weave is too fine for the texture, so it goes into the roughness
b8 = (np.clip(srgb(base), 0, 1) * 255 + 0.5).astype(np.uint8)
orm = np.stack([pool(A2, 2), pool(rough2, 2), pool(metal, 2)], 2)
o8 = (np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8)
nv = normal * 2 - 1
nv /= np.maximum(np.linalg.norm(nv, axis=2, keepdims=True), 1e-6)
bad = ~np.isfinite(nv).all(2) | (nv[..., 2] < 0.05)
nv[bad] = [0, 0, 1]
n8 = ((nv * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


def save(im, name, q):
    Image.fromarray(im).save(f"../out/web_{name}.webp", quality=q, method=6)
    Image.fromarray(im).save(f"../out/web_{name}.png")
    import os

    print(name, im.shape[:2], round(os.path.getsize(f"../out/web_{name}.webp") / 1e3), "KB")


save(b8, "base", 76)
save(o8, "orm", 58)
save(n8, "normal", 80)
pickle.dump(d, open("web_final.pkl", "wb"))
print("swatch vertices", aoP, "total", round(time.time() - t0, 1), "s")
