"""Hood worn down: lofted cowl draped over a hidden inner form, relaxed with cloth simulation on the posed figure."""

from kit import *
from scipy.interpolate import PchipInterpolator
import time

G = pickle.load(open("jacket.pkl", "rb"))
M = HERO["M"]
UE = 141.0
K = np.array(
    [  # angle from the back, r_seam, z_seam, r_rim, z_rim, r_out, z_out
        [0, 0.068, 1.500, 0.094, 1.598, 0.158, 1.372],
        [35, 0.070, 1.500, 0.094, 1.596, 0.170, 1.405],
        [70, 0.076, 1.500, 0.100, 1.584, 0.187, 1.496],
        [95, 0.084, 1.494, 0.108, 1.566, 0.188, 1.506],
        [118, 0.098, 1.470, 0.120, 1.530, 0.172, 1.462],
        [132, 0.112, 1.442, 0.130, 1.486, 0.158, 1.432],
        [UE, 0.121, 1.418, 0.133, 1.446, 0.148, 1.412],
    ]
)
FI = [PchipInterpolator(K[:, 0], K[:, i]) for i in range(1, 7)]


def profile(u, n, inset=0.0, wob=1.0):
    a = np.radians(u)
    rs, zs, rr, zr, ro, zo = (float(g(abs(u))) for g in FI)
    w = wob * (0.005 * np.sin(a * 5 + 0.6) + 0.004 * np.sin(a * 9 + 2))
    ro += w
    rr += w * 0.4
    zr += wob * 0.005 * np.sin(a * 4 + 1)
    h = zr - zo
    dent = wob * (0.010 + 0.006 * np.sin(a * 3 + 0.5))
    k = np.array(
        [
            [rs, zs],
            [rs + 0.35 * (rr - rs), zs + 0.55 * (zr - zs)],
            [rr - 0.003, zr - 0.007],
            [rr + 0.012, zr + 0.003],
            [rr + 0.030, zr - 0.010],
            [rr + (ro - rr) * 0.62 - dent * 0.2, zr - 0.30 * h],
            [ro - 0.004 - dent * 0.5, zo + 0.45 * h],
            [ro + 0.003, zo + 0.16 * h],
            [ro - 0.003, zo + 0.002],
            [ro - 0.018, zo - 0.004],
            [ro - 0.046, zo + 0.014],
        ]
    )
    return resample(spline(k, 160), n=n)


def loft(nu, nv, inset=0.0, ue=UE, wob=1.0):
    U = np.linspace(-ue, ue, nu)
    V = np.empty((nu, nv, 3))
    for i, u in enumerate(U):
        q = profile(u, nv, wob=wob)
        a = np.radians(u)
        V[i] = np.c_[q[:, 0] * np.sin(a), -0.010 + q[:, 0] * np.cos(a), q[:, 1]]
    F = np.array(
        [
            (i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j)
            for i in range(nu - 1)
            for j in range(nv - 1)
        ]
    )
    X = V.reshape(-1, 3)
    if inset:
        N = normals(X, F)
        c = np.repeat(V.mean(1), nv, 0)
        N *= np.sign((N * (X - c)).sum(1).mean())
        X = X - N * inset
    return X, F


def weights(X):
    w = body_weights(X)
    k = np.zeros(len(names))
    k[[I[n] for n in ("spine_03", "spine_02", "clavicle_l", "clavicle_r", "neck_01")]] = 1
    w = w * k
    w[:, I["spine_03"]] += 0.35
    return w / w.sum(1, keepdims=True)


def outward(X, F, T, d):
    P, N = nearest(T, X)
    e = ((X - P) * N).sum(1)
    need = (e < d) & (np.linalg.norm(X - P, axis=1) < 0.05)
    X = X.copy()
    X[need] = (P + N * d)[need]
    return X


def colliders():
    tor = pickle.load(open("parts_torso.pkl", "rb"))
    hd = pickle.load(open("parts_head.pkl", "rb"))
    A = [(G["P2"], G["F2"]), (skin(BV, BW, M), BF)]
    for p in tor + hd:
        if p["name"].startswith(("Shoulder strap", "Harness webbing", "Back carrier")) or p["name"] == "Mask":
            A.append((skin(p["V"], p["W"], M), p["F"]))
    chest = HERO["P"]["spine_03"] + [0.016, 0, 0.136]  # nothing below this, or far beside it, can touch the hood
    V, F, o = [], [], 0
    for v, f in A:
        for q in f:
            q = [int(i) for i in q]
            c = v[q].mean(0)
            if c[2] < chest[2] or abs(c[0] - chest[0]) > 0.27:
                continue
            F += [(q[0] + o, q[i] + o, q[i + 1] + o) for i in range(1, len(q) - 1)]
        V.append(v)
        o += len(v)
    V = np.vstack(V)
    F = np.array(F)
    u, inv = np.unique(F, return_inverse=True)
    return V[u], inv.reshape(-1, 3)


def main(expand=0.13, bend=2.2, nf=26, nu=150, nv=52):
    import bpy
    from bl import reset, mesh_obj
    from rigbl import group

    t0 = time.time()
    V, F = loft(nu, nv)
    W = lw(smooth(weights(V), F, 80))
    P0 = skin(V, W, M)
    fv, ff = loft(70, 26, inset=0.0075)
    fw = lw(smooth(weights(fv), ff, 40))
    fp = skin(fv, fw, M)
    cv, cf = colliders()
    T = bvh(cv, cf)
    u = np.repeat(np.abs(np.linspace(-1, 1, nu)), nv)
    v = np.tile(np.linspace(0, 1, nv), nu)
    for _ in range(3):
        P0 = outward(smooth(P0, F, 1, 0.3), F, T, 0.005)
    # close the filler profile so it is a solid form
    n2 = 26
    ff = [tuple(f) for f in ff] + [(i * n2 + n2 - 1, i * n2, (i + 1) * n2, (i + 1) * n2 + n2 - 1) for i in range(69)]
    sc = reset()
    sc.frame_start = 1
    sc.frame_end = nf
    d = mesh_obj("d", cv, cf)
    dm = d.modifiers.new("D", "DECIMATE")
    dm.ratio = 9000 / len(cf)
    de = d.evaluated_get(bpy.context.evaluated_depsgraph_get())
    q = np.empty(len(de.data.vertices) * 3, np.float32)
    de.data.vertices.foreach_get("co", q)
    cv = q.reshape(-1, 3).astype(float)
    cf = [tuple(p.vertices) for p in de.data.polygons]
    bpy.data.objects.remove(d)
    for nme, a, b in (("col", cv, cf), ("fill", fp, ff)):
        o = mesh_obj(nme, a, b)
        o.modifiers.new("C", "COLLISION")
        o.collision.thickness_outer = 0.003
        o.collision.cloth_friction = 12
        o.collision.use_culling = False
    pin = np.maximum.reduce([SM(0.09, 0.0, v), SM(0.975, 1.0, u), 0.25 * SM(0.93, 1.0, v)])
    shr = SM(0.03, 0.20, v) * SM(1.0, 0.72, v) * SM(0.98, 0.72, u)
    o = mesh_obj("cloth", P0, F)
    group(o, "pin", np.maximum(pin, 0.02))
    group(o, "shr", shr)
    m = o.modifiers.new("Cl", "CLOTH")
    s = m.settings
    o.shape_key_add(name="Basis")
    k = o.shape_key_add(name="Rest")
    k.data.foreach_set("co", V.astype(np.float32).ravel())
    k.value = 0
    s.rest_shape_key = k
    s.quality = 7
    s.mass = 0.35
    s.air_damping = 1.5
    s.tension_stiffness = s.compression_stiffness = 22
    s.shear_stiffness = 9
    s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = 8
    s.shear_damping = 5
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
    c.use_self_collision = True
    c.self_distance_min = 0.003
    c.self_friction = 5
    m.point_cache.frame_start = 1
    m.point_cache.frame_end = nf
    co = np.empty(len(V) * 3, np.float32)
    print("hood setup", round(time.time() - t0, 1), "s; collider tris", len(cf), len(ff), "cloth", len(V), flush=True)
    for f in range(1, nf + 1):
        sc.frame_set(f)
        if f < 4 or f % 5 == 0:
            print("hood frame", f, round(time.time() - t0, 1), flush=True)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    e.data.vertices.foreach_get("co", co)
    P = co.reshape(-1, 3).astype(float)
    print("hood done", round(time.time() - t0, 1), "s", P.min(0).round(3), P.max(0).round(3), flush=True)
    F2, S = refine(F, len(V), 1)
    P2 = outward(smooth(S @ P, F2, 1, 0.4), F2, T, 0.003)
    pickle.dump(
        dict(
            V1=V,
            F1=F,
            W1=W,
            P1=P,
            V2=S @ V,
            F2=F2,
            W2=lw(S @ W),
            P2=P2,
            uv=S @ np.c_[np.repeat(np.linspace(-1, 1, nu), nv), v],
        ),
        open("hood_sim.pkl", "wb"),
    )


if __name__ == "__main__":
    main()
