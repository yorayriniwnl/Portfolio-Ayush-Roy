"""Hair for the web versions: about 1,400 flat locks picked from the groomed strands, plus stray hairs, brows and lashes."""

import io
import numpy as np
from PIL import Image
from gltf import nzr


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


def build():
    """Vertices, normals, texture coordinates and faces of all the hair, in rest-pose head space."""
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
    return hV, hN, hUV, hF


def pictures(glb):
    """The lock texture, and a strip that darkens hair towards the roots."""
    hb = io.BytesIO()
    Image.fromarray(hair_texture()).save(hb, "WEBP", quality=82, alpha_quality=80, method=6)
    ab = io.BytesIO()
    g_ = np.clip(np.linspace(0, 1, 64) / 0.55, 0, 1)
    lay = np.r_[np.full(4, 0.45), np.full(4, 1.0)]
    Image.fromarray(
        (np.repeat((0.12 + 0.88 * g_[:, None] ** 1.2) * lay[None], 4, 1)[..., None] * 255).astype(np.uint8).repeat(3, 2)
    ).save(ab, "WEBP", quality=90, method=6)
    return [glb.image(hb.getvalue(), "hair"), glb.image(ab.getvalue(), "hair-depth")]
