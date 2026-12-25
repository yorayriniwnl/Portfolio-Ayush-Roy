"""Jacket and trousers: even quad shells cut from the body, then draped with a real cloth simulation."""

import bpy, pickle, numpy as np, sys, time
from subd import *
from pose import *
from body import D, names, B, BF, BV, BW, I, lw, SM, along, bvh, nearest, offset_from
from mathutils import Vector
import scipy.sparse.csgraph as cg

NECK = lambda v: v[:, 2] - 1.487 - 0.30 * (v[:, 1] + 0.02)


def vest_zone(v):
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    plate = SM(0.180, 0.150, x) * SM(0.965, 0.985, z) * np.where(y < -0.02, SM(1.375, 1.345, z), SM(1.43, 1.40, z))
    band = SM(0.965, 0.985, z) * SM(1.215, 1.18, z)
    strap = SM(0.048, 0.066, x) * SM(0.142, 0.122, x) * SM(1.30, 1.34, z)
    return np.maximum(np.maximum(plate, band), strap)


def island(F, n):
    A, _, _ = adjacency(F, n)
    _, lab = cg.connected_components(A)
    m = np.bincount(lab[F[:, 0]]).argmax()
    return F[lab[F[:, 0]] == m]


def transfer(V, F, X, *attrs):
    """Barycentric transfer of per-vertex attributes from quad mesh (V,F) to points X."""
    T3 = np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
    T = bvh(V, T3)
    idx = np.empty(len(X), int)
    P = np.empty_like(X)
    for i, x in enumerate(X):
        p, n, k, _ = T.find_nearest(Vector(x))
        idx[i] = k
        P[i] = p
    a, b, c = (V[T3[idx, k]] for k in range(3))
    v0, v1, v2 = b - a, c - a, P - a
    d00, d01, d11, d20, d21 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1), (v2 * v0).sum(1), (v2 * v1).sum(1)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    w1 = np.clip((d11 * d20 - d01 * d21) / den, 0, 1)
    w2 = np.clip((d00 * d21 - d01 * d20) / den, 0, 1)
    w0 = np.clip(1 - w1 - w2, 0, 1)
    s = w0 + w1 + w2
    w = np.stack([w0, w1, w2], 1) / s[:, None]
    return [np.einsum("ij,ij...->i...", w, a_[T3[idx]]) for a_ in attrs]


TF0 = np.array([f for f, g in zip(D["faces"], D["groups"]) if g == "helper-tights"])
TF, TU, (TV, TW) = compact(TF0, D["v"], D["W"])
TW = lw(TW)
LIMB = lambda W: W[
    :, [I["upperarm_l"], I["lowerarm_l"], I["hand_l"], I["upperarm_r"], I["lowerarm_r"], I["hand_r"]]
].sum(1)


def fore(v, W):
    return np.where(
        LIMB(W) > 0.5, np.where(v[:, 0] > 0, along(v, "lowerarm_l", "hand_l"), along(v, "lowerarm_r", "hand_r")), -1
    )


HEM = 0.795


def hem_rows(F, V, W, n, flare):
    """Continue the jacket below the hips as a level, slightly flared skirt."""
    L = min(loops(F, len(V)), key=lambda l: V[l, 2].mean())
    c = V[L].mean(0)
    prev = L
    fs = [F]
    e = next((f[i], f[(i + 1) % 4]) for f in F for i in range(4) if {f[i], f[(i + 1) % 4]} == {L[0], L[1]})
    flip = e == (L[0], L[1])
    base = V[L].copy()
    r = base - c
    r[:, 2] = 0
    r /= np.linalg.norm(r, axis=1, keepdims=True)
    for k in range(1, n + 1):
        t = k / n
        nv = base + r * flare * t
        nv[:, 2] = base[:, 2] * (1 - t) + HEM * t
        i0 = len(V)
        V = np.vstack([V, nv])
        W = np.vstack([W, W[L]])
        cur = [i0 + i for i in range(len(L))]
        q = [[prev[(i + 1) % len(L)], prev[i], cur[i], cur[(i + 1) % len(L)]] for i in range(len(L))]
        fs.append(np.array([x if flip else x[::-1] for x in q]))
        prev = cur
    return np.vstack(fs), V, W


def jacket_shell():
    v = TV
    z = v[:, 2]
    ok = (fore(v, TW) < 0.985) & (z > 0.895) & (NECK(v) < 0.012)
    F = island(TF[ok[TF].all(1)], len(v))
    F, _, (V, W) = compact(F, v, TW)
    fc = np.where((np.abs(V[:, 0]) < 1e-3) & (V[:, 1] < -0.02) & (V[:, 2] > 1.185))[0]
    left = V[F].mean(1)[:, 0] > 0
    mp = np.arange(len(V))
    new = np.arange(len(fc)) + len(V)
    mp[fc] = new
    F2 = F.copy()
    F2[left] = mp[F[left]]
    V = np.vstack([V, V[fc]])
    W = np.vstack([W, W[fc]])
    side = np.zeros(len(V))
    side[fc] = -1
    side[new] = 1
    F = F2
    V = smooth(V, F, 3, 0.5)
    F, V, W = hem_rows(F, V, W, 5, 0.030)
    side = np.r_[side, np.zeros(len(V) - len(side))]
    F, S = refine(F, len(V), 1)
    V = S @ V
    W = lw(S @ W)
    side = S @ side
    T = bvh(BV, BF)
    z = V[:, 2]
    vz = vest_zone(V)
    a = LIMB(W)
    cuff = SM(0.62, 0.76, fore(V, W))
    d = 0.024 + 0.018 * SM(0.3, 0.9, a) - 0.006 * SM(1.40, 1.46, z) * (1 - a)
    d = d * (1 - vz) + 0.013 * vz
    d = d * (1 - cuff) + 0.010 * cuff
    d = smooth(d[:, None], F, 4)[:, 0]
    hem = z < 0.895
    V1 = offset_from(V, F, T, d, 4, 3, hem.astype(float))
    V1[hem] = V[hem] + normals(V, F)[hem] * 0.016
    V1 = smooth(V1, F, 5, 0.5)
    x, y, z = V1.T
    ow = 0.008 + 0.044 * SM(1.20, 1.47, z) ** 1.1
    fr = SM(-0.02, -0.06, y) * SM(1.18, 1.215, z)
    sg = np.where(np.abs(side) > 1e-3, np.sign(side), np.sign(x))
    sg[sg == 0] = 1
    q = np.clip(np.abs(x) / 0.130, 0, 1)
    V1[:, 0] = x + sg * ow * (1 - q) ** 1.6 * fr
    V1[:, 1] -= fr * 0.010 * (1 - q) ** 3
    return F, V1, W


def trouser_shell():
    v = TV
    z = v[:, 2]
    ok = (z < 1.05) & (z > 0.115) & (LIMB(TW) < 0.01)
    F = island(TF[ok[TF].all(1)], len(v))
    F, _, (V, W) = compact(F, v, TW)
    V = smooth(V, F, 4, 0.5)
    F, S = refine(F, len(V), 1)
    V = S @ V
    W = lw(S @ W)
    T = bvh(BV, BF)
    z = V[:, 2]
    d = 0.005 + 0.026 * SM(0.97, 0.82, z) + 0.010 * SM(0.62, 0.48, z)
    boot = SM(0.285, 0.235, z)
    d = d * (1 - boot) + 0.007 * boot
    N = normals(V, F)
    gap = np.full(len(V), 9.0)
    for i in np.where(np.abs(V[:, 0]) < 0.13)[0]:
        h = T.ray_cast(Vector(V[i] + N[i] * 0.004), Vector(N[i]), 0.2)
        if h[0] is not None:
            gap[i] = h[3]
    d = np.minimum(d, np.maximum(gap * 0.38, 0.003))
    d = smooth(d[:, None], F, 6)[:, 0]
    return F, offset_from(V, F, T, d, 4, 3), W


def prepare(which):
    F, V, W = (jacket_shell if which == "jacket" else trouser_shell)()
    return dict(F1=F, V1=V, W1=W)


def params(which, V, W, F):
    x, y, z = V.T
    if which == "jacket":
        vz = vest_zone(V)
        a = LIMB(W)
        cuff = SM(0.62, 0.74, fore(V, W))
        bd = np.zeros(len(V))
        U, _, c = edges_of(F)
        bd[U[c == 1].ravel()] = 1
        front = bd * (y < -0.02) * (z > 1.18) * (np.abs(x) < 0.12)
        ring = SM(-0.022, -0.004, NECK(V)) * (a < 0.5)
        pin = np.maximum.reduce([vz * 0.97, cuff, front * 0.9, ring])
        shr = np.clip(SM(0.15, 0.8, a) * (1 - cuff) + 0.45 * (1 - vz) * (1 - a), 0, 1)
        return pin, shr
    boot = SM(0.285, 0.235, z)
    belt = SM(0.985, 1.01, z)
    return np.maximum(belt, boot), np.clip(0.55 + 0.45 * SM(0.62, 0.45, z), 0, 1) * (1 - boot) * (1 - belt)


def lap(V, W):
    """Sitting down: the front of the jacket's skirt goes with the thighs, the back stays with the hips."""
    x, y, z = V.T
    f = SM(0.955, 0.885, z) * (LIMB(W) < 0.1)
    front, left = SM(0.07, -0.02, y), SM(-0.07, 0.07, x)
    T = np.zeros_like(W)
    T[:, I["pelvis"]] = 1 - front
    T[:, I["thigh_l"]] = front * left
    T[:, I["thigh_r"]] = front * (1 - left)
    return lw(W * (1 - f)[:, None] + T * f[:, None])


def clear(P, F, T, keep, gap=0.006, n=12):
    """Lift every point that starts inside the surface T, or too close to it, back out."""
    for k in range(n):
        Q, N = nearest(T, P)
        e = ((P - Q) * N).sum(1)
        s = np.where(e < 0, -1, 1) * np.linalg.norm(P - Q, axis=1)
        need = s < gap
        P = P.copy()
        P[need] = Q[need] + N[need] * gap
        if k < n - 3:
            P = smooth(P, F, 1, 0.35, keep)
    return P


def collider():
    """Slimmer arms and legs around the joints so folded limbs never trap the cloth."""
    v = BV.copy()
    for s in "lr":
        for a, b in ((f"upperarm_{s}", f"lowerarm_{s}"), (f"lowerarm_{s}", f"hand_{s}")):
            A, E = B[a]["head"], B[b]["head"]
            u = (E - A) / np.linalg.norm(E - A)
            w = BW[:, I[a]]
            c = A + ((v - A) @ u)[:, None] * u
            t = np.clip(along(v, a, b), 0, 1)
            k = 0.10 + 0.16 * SM(0.35, 0.0, 1 - t if a[0] == "u" else t)
            v = v + (c - v) * (w * k)[:, None]
    return v


def sim(
    V,
    F,
    W,
    pin,
    shr,
    M,
    start=None,
    frames=(75, 100),
    quality=8,
    expand=0.10,
    mass=0.35,
    tension=30,
    bend=3.0,
    self_col=True,
    label="",
    sub=1,
    soft=0.02,
    extra=None,
    air=1.5,
    stop=None,
    path=None,
):
    """start=None: animate rest->pose. start=P: body already posed, relax from P with rest lengths from V.
    path=[(frame, pose), ...]: walk the body through these poses; start is then the cloth's shape in the first one."""
    from bl import reset, mesh_obj
    from rigbl import make_armature, set_pose, add_weights, group

    t0 = time.time()
    sc = reset()
    last = frames[1]
    sc.frame_start = 1
    sc.frame_end = last
    arm = make_armature(B)
    eye = np.tile(np.eye(4), (len(names), 1, 1))
    moving = start is None or path is not None
    for f, m in path or ([(1, eye), (frames[0], M)] if moving else []):
        set_pose(arm, names, m, f)
    cv = collider()
    b = mesh_obj("body", cv if moving else skin(cv, BW, M), BF)
    if moving:
        add_weights(b, BW, names)
        b.modifiers.new("A", "ARMATURE").object = arm
    if sub:
        b.modifiers.new("S", "SUBSURF").levels = sub
    cols = [b]
    for ev, ef, ew in extra or []:
        e = mesh_obj("extra", ev, ef)
        if moving and ew is not None:
            add_weights(e, ew, names)
            e.modifiers.new("A", "ARMATURE").object = arm
        cols.append(e)
    for c in cols:
        c.modifiers.new("C", "COLLISION")
        c.collision.thickness_outer = 0.003
        c.collision.cloth_friction = 10
        c.collision.use_culling = False
    o = mesh_obj("cloth", V if start is None else start if path is None else unskin(start, W, path[0][1]), F)
    group(o, "pin", np.maximum(pin, soft))
    group(o, "shr", shr)
    if moving:
        add_weights(o, W, names)
        o.modifiers.new("A", "ARMATURE").object = arm
    m = o.modifiers.new("Cl", "CLOTH")
    s = m.settings
    if start is not None:
        o.shape_key_add(name="Basis")
        k = o.shape_key_add(name="Rest")
        k.data.foreach_set("co", V.astype(np.float32).ravel())
        k.value = 0
        s.rest_shape_key = k
    s.quality = quality
    s.mass = mass
    s.air_damping = air
    s.tension_stiffness = s.compression_stiffness = tension
    s.shear_stiffness = tension * 0.4
    s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = 10
    s.shear_damping = 6
    s.bending_damping = 0.6
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 1.0
    s.vertex_group_shrink = "shr"
    s.shrink_min = 0
    s.shrink_max = -expand
    c = m.collision_settings
    c.use_collision = True
    c.collision_quality = 3
    c.distance_min = 0.003
    c.use_self_collision = self_col
    c.self_distance_min = 0.0025
    c.self_friction = 3
    m.point_cache.frame_start = 1
    m.point_cache.frame_end = last
    co = np.empty(len(V) * 3, np.float32)
    for f in range(1, last + 1):
        sc.frame_set(f)
        if f % 25 == 0 or f == last:
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            e.data.vertices.foreach_get("co", co)
            q = co.reshape(-1, 3)
            print(label, "frame", f, q.min(0).round(2), q.max(0).round(2), round(time.time() - t0, 1), "s", flush=True)
            if not np.isfinite(q).all() or np.abs(q).max() > 4:
                print(label, "EXPLODED")
                break
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    e.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3).astype(float).copy()


# A loose pass on the coarse shell follows the body into the pose; a crisp pass on the refined shell adds the wrinkles.
PASSES = dict(
    trousers=dict(
        coarse=dict(expand=0.12, frames=(45, 65), soft=0.02),
        fine=dict(expand=0.22, bend=0.12, tension=20.0, frames=(1, 20)),
    ),
    jacket=dict(
        coarse=dict(expand=0.20, frames=(70, 88), soft=0.05),
        fine=dict(expand=0.24, bend=0.3, frames=(1, 22)),
    ),
)


# Sitting: nothing falls while the legs swing up. The clothes settle on the seated body, then the arms move.
SITTING = dict(
    trousers=dict(coarse=dict(expand=0.12, frames=(1, 40), soft=0.02), fine=PASSES["trousers"]["fine"]),
    jacket=dict(coarse=dict(expand=0.20, frames=(74, 88), soft=0.05), fine=PASSES["jacket"]["fine"]),
)


def drape(which):
    stance = pickle.load(open("hero.pkl", "rb"))
    pose, via = stance["M"], stance.get("via")
    how = PASSES if via is None else SITTING
    under = pickle.load(open("trousers.pkl", "rb")) if which == "jacket" else None  # the jacket falls over the trousers
    g = prepare(which)
    print(which, len(g["V1"]), [len(l) for l in loops(g["F1"], len(g["V1"]))])
    V, F, W = g["V1"], g["F1"], g["W1"]
    pin, shrink = params(which, V, W, F)
    extra = [(under["V1"], under["F1"], under["W1"])] if under else None
    kw = dict(label=which + "/coarse", self_col=False, quality=9, **how[which]["coarse"])
    if via is None:
        g["P1"] = sim(V, F, W, pin, shrink, pose, extra=extra, **kw)
    else:
        if under:
            W = lap(V, W)
            extra = [(under["P2"], under["F2"], None)]
            kw["path"] = [(1, via), (12, via), (kw["frames"][0], pose)]
        first = clear(skin(V, W, via), F, bvh(skin(BV, BW, via), BF), pin)
        if under:
            first = clear(first, F, bvh(under["P2"], under["F2"]), pin, n=6)
        g["P0"] = first
        g["P1"] = sim(V, F, W, pin, shrink, pose, start=first, extra=extra, **kw)
    F, S = refine(F, len(V), 1)
    V, W = S @ V, lw(S @ W)
    pin, shrink = params(which, V, W, F)
    extra = [(under["P2"], under["F2"], None)] if under else None
    kw = dict(label=which + "/fine", extra=extra, self_col=True, quality=7, soft=0.006, **how[which]["fine"])
    g["P2"] = sim(V, F, W, pin, shrink, pose, start=S @ g["P1"], **kw)
    g.update(V2=V, F2=F, W2=W)
    pickle.dump(g, open(which + ".pkl", "wb"))


if __name__ == "__main__":
    drape(sys.argv[1])
