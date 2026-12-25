"""Web version, step 3: shading normals. Cloth keeps the normals of the full-detail mesh; hard parts get area-weighted ones."""

import pickle, numpy as np

d = pickle.load(open("web_uv.pkl", "rb"))


def fn(P, T):
    return np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])


def vn(P, T, n=None):
    N = np.zeros((len(P) if n is None else n, 3))
    f = fn(P, T)
    [np.add.at(N, T[:, k], f) for k in range(3)]
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-20)


for p in d["parts"]:
    P, T, src = p["P"], p["T"], p["src"]
    whole = vn(P, p["F"])
    if p["smooth"] >= 180 and "full" in p:
        pos, full, u = p["full"]
        whole = vn(pos.astype(float), full)[u] * p.get("side", np.ones(len(u)))[:, None]
        p["N"] = whole[src]
        continue
    own = vn(P[src], T)
    w = whole[src]
    keep = (own * w).sum(1) > np.cos(np.radians(p["smooth"]))
    p["N"] = np.where(keep[:, None], w, own) if not p["flat"] else w
for p in d["parts"]:  # thin sheets whose two sides cancel out: take the first face touching the vertex
    b = np.linalg.norm(p["N"], axis=1) < 0.5
    if b.any():
        f = fn(p["P"][p["src"]], p["T"])
        f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-20)
        first = np.zeros(len(p["N"]), int)
        first[p["T"][::-1].ravel()] = np.repeat(np.arange(len(p["T"]))[::-1], 3)
        p["N"][b] = f[first[b]]
        z = np.linalg.norm(p["N"], axis=1) < 0.5
        p["N"][z] = [0, 0, 1.0]
for p in d["parts"]:
    p.pop("full", None)
for p in d["parts"]:
    n = np.linalg.norm(p["N"], axis=1, keepdims=True)
    p["N"] = np.where(n > 1e-6, p["N"] / np.maximum(n, 1e-20), [0, 0, 1.0])
N = np.vstack([p["N"] for p in d["parts"]])
print("normals", N.shape, "bad", int((np.abs(np.linalg.norm(N, axis=1) - 1) > 1e-3).sum()))
pickle.dump(d, open("web_uv.pkl", "wb"))
