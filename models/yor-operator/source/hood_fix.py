"""Blend the simulated hood with its clean loft near the front ends, then add a hem, drawcords and eyelets."""

from kit import *
import hood as HD
from scipy.ndimage import gaussian_filter1d

g = pickle.load(open("hood_sim.pkl", "rb"))
M = HERO["M"]
nu, nv = 150, 52
F1 = g["F1"]
cv, cf = HD.colliders()
T = bvh(cv, cf)
L = skin(g["V1"], g["W1"], M)
u = np.repeat(np.linspace(-1, 1, nu), nv)
v = np.tile(np.linspace(0, 1, nv), nu)
# soft vertical gathers so the clean ends still read as cloth
N = normals(L, F1)
c = np.repeat(L.reshape(nu, nv, 3).mean(1), nv, 0)
N *= np.sign((N * (L - c)).sum(1).mean())
k = SM(0.50, 0.80, np.abs(u))
fold = np.sin(u * 46 + np.sin(v * 7) * 1.2) * 0.0030 + np.sin(u * 83 + v * 5 + 1) * 0.0014
L = L + N * (fold * SM(0.05, 0.3, v) * SM(1.0, 0.75, v) * SM(1.0, 0.93, np.abs(u)))[:, None]
P = g["P1"] * (1 - k[:, None]) + L * k[:, None]
from garments import LIMB

_jk = pickle.load(open("jacket.pkl", "rb"))
_q = _jk["F2"][(LIMB(_jk["W2"])[_jk["F2"]] < 0.30).all(1)]
_AV = [_jk["P2"]]
_AF = [tuple(f) for f in _q.tolist()]
_o = len(_jk["P2"])
for p in pickle.load(open("parts_torso.pkl", "rb")):
    if p["name"].startswith(("Shoulder strap", "Harness webbing")):
        X = skin(p["V"], p["W"], M)
        _AV.append(X)
        _AF += [tuple(int(i) + _o for i in f) for f in p["F"]]
        _o += len(X)
T_NOARM = bvh(np.vstack(_AV), _AF)
from scipy.ndimage import gaussian_filter, maximum_filter

Ax = HERO["P"]["spine_03"] + HERO["R"]["spine_03"] @ (np.array([0, -0.02, 1.385]) - B["spine_03"]["head"])


def lift(P, gap):
    """How far each vertex must move outwards to clear the straps and jacket below it."""
    out = np.zeros(len(P))
    D_ = P - Ax
    r = np.linalg.norm(D_, axis=1)
    D_ = D_ / r[:, None]
    for i in range(len(P)):
        h = T_NOARM.ray_cast(Vector(Ax + D_[i] * (r[i] + 0.030)), Vector(-D_[i]), r[i] + 0.030)
        if h[0] is not None:
            out[i] = max(0, (np.array(h[0]) - Ax) @ D_[i] + gap - r[i])
    return out, D_


def over(P, fade, gap=0.0045, size=(5, 5), sig=1.6, n=None):
    """Raise the cloth as one smooth swell, so it rides over a strap without copying its edges."""
    n = n or (nu, nv)
    d, D_ = lift(P, gap)
    d = d * fade
    d = gaussian_filter(maximum_filter(d.reshape(n), size, mode="nearest"), sig, mode="nearest").ravel()
    return P + D_ * d[:, None]


def tabs(P, start=0.875):
    """Close the open front ends: press each one flat, round it off and lay it on whatever is underneath."""
    X = P.reshape(nu, nv, 3).copy()
    a = np.abs(np.linspace(-1, 1, nu))
    t = np.clip((a - start) / (1 - start), 0, 1)
    c = X.mean(1)
    for i in np.where(t > 0)[0]:
        near, n = nearest(T_NOARM, c[i : i + 1])
        n = nz(n[0] * np.sign(n[0] @ (c[i] - near[0]) or 1.0))
        q = X[i] - c[i]
        h = (q @ n)[:, None] * n
        k = SM(0, 0.75, t[i])
        thin = min(0.006 / np.ptp(q @ n), 1.0)  # two layers of cloth, never quite touching
        flat = c[i] + (q - h) * max(np.sqrt(1 - t[i] ** 2), 0.10) + h * (1 - (1 - thin) * k)
        low = ((flat - near[0]) @ n).min()  # what still floats above the strap comes down onto it
        X[i] = flat - n * max(low - 0.0055, 0.0) * k
    return X.reshape(-1, 3)


fade = SM(0.10, 0.30, v)
P = tabs(P)
for _ in range(3):
    P = over(smooth(P, F1, 2, 0.40), fade)
P = over(smooth(P, F1, 1, 0.35), fade, 0.0030, (3, 3), 0.9)
F2, S = refine(F1, len(P), 1)
P2 = S @ P
left, _ = lift(P2, 0.0)
print("hood vertices still under a strap:", int((left * SM(0.10, 0.30, S @ v) > 0.0004).sum()), "of", len(P2))
out = dict(V1=g["V1"], F1=F1, W1=g["W1"], P1=P, V2=S @ g["V1"], F2=F2, W2=lw(S @ g["W1"]), P2=P2, uv=S @ np.c_[u, v])
pickle.dump(out, open("hood.pkl", "wb"))
HP = P.reshape(nu, nv, 3)
G = dict(group="Hood trim", posed=True)


def wts(X):
    from scipy.spatial import cKDTree

    d, i = cKDTree(P).query(X, k=4)
    w = 1 / np.maximum(d, 1e-6)
    w /= w.sum(1, keepdims=True)
    return lw(np.einsum("ij,ijk->ik", w, g["W1"][i]))


Np = normals(P, F1)
cc = np.repeat(HP.mean(1), nv, 0)
Np *= np.sign((Np * (P - cc)).sum(1).mean())
NP = Np.reshape(nu, nv, 3)
# double row of red stitching that follows the rim, seated on the final surface
HSF = Surf(P2, F2)
cen = lambda q: cc.reshape(nu, nv, 3)[:, 0]
for j in (21, 24):
    A = gaussian_filter1d(HP[48:-48, j], 1.2, axis=0)
    Nn = gaussian_filter1d(NP[48:-48, j], 1.2, axis=0)
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]
    t = np.arange(0, seg[-1], 0.0030)
    A = np.stack([np.interp(t, seg, A[:, k]) for k in range(3)], 1)
    Nn = np.stack([np.interp(t, seg, Nn[:, k]) for k in range(3)], 1)
    Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
    # settle each stitch on the finished surface, along the cloth's own normal
    off = []
    for x, n in zip(A, Nn):
        h = HSF.ray(x + n * 0.012, -n, 0.024)
        off.append((h[0] - x) @ n if h else 0.0)
    off = gaussian_filter1d(np.array(off), 1.0)
    C = A + Nn * (off + 0.0026)[:, None]
    vv, ff = stitches(C, Nn, step=0.0042, r=0.0005)
    Part("Hood stitching", vv, ff, "thread_red", W=wts(vv), **G)
# drawcords drop from eyelets at the front ends
tor = pickle.load(open("parts_torso.pkl", "rb"))
jk = pickle.load(open("jacket.pkl", "rb"))
AV = [jk["P2"], P2]
AF = [tuple(f) for f in _q.tolist()]  # without the sleeves: a raised forearm must not catch the cords
o = len(jk["P2"])
AF += [tuple(i + o for i in f) for f in F2.tolist()]
o += len(P2)
for p in tor:
    if p["name"].startswith(("Shoulder strap", "Harness webbing", "Front carrier", "Shirt")):
        X = skin(p["V"], p["W"], M)
        AV.append(X)
        AF += [tuple(i + o for i in f) for f in p["F"]]
        o += len(X)
S_ = Surf(np.vstack(AV), AF)
wsp = np.eye(len(names))[I["spine_03"]]
for s, i in ((1, nu - 13), (-1, 12)):
    a, n = HP[i, 27], NP[i, 27]
    R = basis(np.cross([0, 0, 1], n), np.cross(n, np.cross([0, 0, 1], n)), n)
    vv, ff = tubep(np.c_[circ(0.0040, 18), np.zeros(18)], 0.0013, 8, True)
    Part("Hood eyelet", xf(vv, R, a + n * 0.0022), ff, "gunmetal", W=wts(xf(vv, R, a)), **G)
    ln = 0.150 if s > 0 else 0.132
    zz = np.linspace(0, ln, 40)
    xs = a[0] + s * (-0.010 * SM(0, 0.05, zz) - 0.004 * np.sin(zz * 32))
    y = (
        np.array([(lambda h: h[0][1] if h else a[1])(S_.ray((x, -1, a[2] - z), (0, 1, 0), 2)) for x, z in zip(xs, zz)])
        - 0.0036
    )
    for _ in range(200):
        y = np.minimum(y, np.r_[y[0], (y[:-2] + y[2:]) / 2, y[-1]])
    y[0] = a[1] + n[1] * 0.001
    C = np.c_[xs, gaussian_filter1d(y, 1.3, mode="nearest"), a[2] - zz]
    ws = lambda X: np.tile(wsp, (len(X), 1))
    vv, ff = tubep(C, 0.0022, 8, up=(0, -1, 0))
    Part("Drawcord", vv, ff, "lace", W=ws(vv), **G)
    e = C[-1]
    d = nz(C[-1] - C[-4])
    R = basis(np.cross(d, [0, -1, 0]), np.cross(d, np.cross(d, [0, -1, 0])), d)
    vv, ff = cyl(0.0033, 0.0190, 14, 0.0029)
    Part("Cord tip", xf(vv, R, e + d * 0.004), ff, "red_metal", W=ws(vv), bevel=0.0006, **G)
    vv, ff = ball(0.0046, 2)
    Part("Cord knot", xf(vv * [1, 1, 0.8], R, e - d * 0.012), ff, "lace", W=ws(vv), **G)
pickle.dump([p.__dict__ for p in PARTS], open("parts_hood.pkl", "wb"))
print(len(PARTS), "hood parts")
