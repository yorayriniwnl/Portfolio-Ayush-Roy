"""Assemble the operator: joined meshes with skin weights, armature, strands, materials, lights and cameras."""

import bpy, numpy as np, pickle, math, sys, time
from mathutils import Vector, Matrix
from pose import *
from subd import refine
import rigbl, mats, bl

D = pickle.load(open("anat.pkl", "rb"))
H = pickle.load(open("hero.pkl", "rb"))
names = list(D["bones"])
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
BW0 = 0.0014
GRID = lambda X, b=17: (np.round(np.asarray(X, np.float64) * 2**b) / 2**b).astype(
    np.float32
)  # 8 micron grid: invisible, and the file packs far better


def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def weights(q):
    if q["W"] is not None:
        return np.asarray(q["W"], np.float32)
    w = np.zeros((len(q["V"]), len(names)), np.float32)
    w[:, names.index(q["bone"])] = 1
    return w


def put_mesh(name, V, F, W, mi, mlist, M, c, bev=None, sharp=42, arm=None, rest=None):
    """One object from arrays: rest attribute, vertex groups, sharp edges and bevel weights."""
    me = bpy.data.meshes.new(name)
    V = GRID(V)
    ln = np.array([len(f) for f in F])
    st = np.r_[0, np.cumsum(ln)[:-1]]
    idx = np.fromiter((i for f in F for i in f), np.int32, int(ln.sum()))
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(len(idx))
    me.loops.foreach_set("vertex_index", idx)
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", st.astype(np.int32))
    me.polygons.foreach_set("material_index", np.asarray(mi, np.int32))
    me.update(calc_edges=True)
    me.validate()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    for k in mlist:
        me.materials.append(M[k])
    a = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", GRID(V if rest is None else rest, 15).ravel())
    (me.set_sharp_from_angle(angle=math.radians(sharp)) if sharp else None)
    o = bpy.data.objects.new(name, me)
    c.objects.link(o)
    if bev is not None and bev.max() > 0 and len(me.vertices) == len(V):
        ne = len(me.edges)
        ev = np.empty(ne * 2, np.int32)
        me.edges.foreach_get("vertices", ev)
        ev = ev.reshape(-1, 2)
        sh = np.zeros(ne, bool)
        me.attributes["sharp_edge"].data.foreach_get("value", sh) if "sharp_edge" in me.attributes else None
        w = np.minimum(bev[ev[:, 0]], bev[ev[:, 1]]) / BW0 * sh
        b = me.attributes.new("bevel_weight_edge", "FLOAT", "EDGE")
        b.data.foreach_set("value", np.clip(w, 0, 1).astype(np.float32))
    rigbl.add_weights(o, W, names)
    if arm:
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = arm
        o.parent = arm
    if bev is not None and bev.max() > 0:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width = BW0
        m.segments = 2
        m.limit_method = "WEIGHT"
        m.use_clamp_overlap = True
    return o


def build(M, root, arm, skip=()):
    groups = {}
    for f in FILES:
        for q in pickle.load(open(f, "rb")):
            if q["name"] in skip:
                continue
            groups.setdefault(
                "Stitching" if "stitch" in q["name"].lower() or q["name"] == "Lapel seam" else q["group"], []
            ).append(q)
    objs = {}
    for g, qs in groups.items():
        c = coll(g, root)
        Vs, Fs, Ws, mi, bv, ml, o = [], [], [], [], [], [], 0
        for q in qs:
            V, F, W = np.asarray(q["V"], float), q["F"], weights(q)
            if q["sub"] and all(len(f) == 4 for f in F):
                F2, S = refine(np.array(F), len(V), q["sub"])
                V = S @ V
                W = (S @ W).astype(np.float32)
                F = [tuple(f) for f in F2.tolist()]
            if q["mat"] not in ml:
                ml.append(q["mat"])
            Vs.append(V)
            Ws.append(W)
            Fs += [tuple(int(i) + o for i in f) for f in F]
            mi += [ml.index(q["mat"])] * len(F)
            bv.append(np.full(len(V), q["bevel"]))
            o += len(V)
        objs[g] = put_mesh(g, np.vstack(Vs), Fs, np.vstack(Ws), mi, ml, M, c, np.concatenate(bv), arm=arm)
    cl = coll("Garments", root)
    for n, fn, mk, th in (
        ("Jacket", "jacket.pkl", "cloth", 0.0020),
        ("Trousers", "trousers.pkl", "pants", 0.0020),
        ("Hood", "hood.pkl", "hood", 0.0024),
    ):
        g = pickle.load(open(fn, "rb"))
        W = rigbl.limit_weights(g["W2"])
        V = unskin(g["P2"], W, H["M"])
        base = V
        if n == "Jacket":
            import sleeve

            base, k1, k2, sym = sleeve.split(V, W, g["V2"], names)
            print(
                "sleeve mirror error (99.5%%): %.2f mm" % (sym * 1000),
                "keys rebuild the hero drape to",
                "%.1e" % np.abs(k1 + k2 - base - V).max(),
            )
        o = put_mesh(
            n,
            base,
            [tuple(f) for f in g["F2"].tolist()],
            W,
            [0] * len(g["F2"]),
            [mk],
            M,
            cl,
            sharp=None,
            arm=arm,
            rest=V,
        )
        s = o.modifiers.new("Thickness", "SOLIDIFY")
        s.thickness = th
        s.offset = 1
        s = o.modifiers.new("Subdivision", "SUBSURF")
        s.levels = 0
        s.render_levels = 1
        objs[n] = o
        if n == "Jacket":
            o.shape_key_add(name="Basis")
            rg = sleeve.ranges({b.name: np.array(b.matrix_local)[:3, :3] for b in arm.data.bones}, names)
            for kn, X, r in (("Raised shoulder folds L", k1, rg["shoulder"]), ("Bent elbow folds L", k2, rg["elbow"])):
                k = o.shape_key_add(name=kn)
                k.data.foreach_set("co", GRID(X).ravel())
                dr = k.driver_add("value").driver
                dr.type = "SCRIPTED"
                v = dr.variables.new()
                v.name = "bend"
                v.type = "ROTATION_DIFF"
                print(kn, {a: round(float(np.degrees(b)), 1) for a, b in r.items() if a != "bones"})
                for tg, bn in zip(v.targets, r["bones"]):
                    tg.id = arm
                    tg.bone_target = bn
                dr.expression = "clamp((bend - %.4f) / %.4f, 0, 1)" % (r["lo"], r["hi"] - r["lo"])
    bf = [f for f, g in zip(D["faces"], D["groups"]) if g == "body"]
    Z = D["v"][:, 2]
    X = np.abs(D["v"][:, 0])
    bf = [f for f in bf if Z[f].min() > 1.505 and X[f].max() < 0.115]
    u = np.unique(np.array(bf))
    mp = -np.ones(len(D["v"]), int)
    mp[u] = np.arange(len(u))
    W = rigbl.limit_weights(D["W"][u].astype(float))
    o = put_mesh(
        "Head",
        D["v"][u],
        [tuple(mp[f]) for f in bf],
        W,
        [0] * len(bf),
        ["skin"],
        M,
        coll("Head", root),
        sharp=None,
        arm=arm,
    )
    s = o.modifiers.new("Subdivision", "SUBSURF")
    s.levels = 1
    s.render_levels = 2
    objs["Head"] = o
    return objs


def strands(name, X, r0, r1, m, arm, c, bone="head", pts=12):
    if X.shape[1] > pts:  # fewer control points, drawn as smooth Catmull-Rom curves
        from scipy.interpolate import interp1d

        t = np.linspace(0, 1, X.shape[1])
        X = interp1d(t, X, axis=1)(np.linspace(0, 1, pts))
    N, n = X.shape[:2]
    d = bpy.data.hair_curves.new(name)
    d.add_curves([n] * N)
    a = d.attributes.get("radius") or d.attributes.new("radius", "FLOAT", "POINT")
    a.data.foreach_set(
        "value", np.tile(np.interp(np.linspace(0, 1, n), [0, 0.6, 1], [r0, r0 * 0.85, r1]), N).astype(np.float32)
    )
    o = bpy.data.objects.new(name, d)
    c.objects.link(o)
    d.materials.append(m)
    b = arm.data.bones[bone]
    o.parent = arm
    o.parent_type = "BONE"
    o.parent_bone = bone
    T = np.linalg.inv(np.array(b.matrix_local) @ np.array(Matrix.Translation((0, b.length, 0))))
    q = X.reshape(-1, 3) @ T[:3, :3].T + T[:3, 3]
    d.attributes["position"].data.foreach_set("vector", GRID(q, 15).ravel())
    d.set_types(type="CATMULL_ROM")
    return o


def scene(full=True):
    import face

    sc = bl.reset()
    sc.unit_settings.system = "METRIC"
    root = coll("YOR Operator")
    arm = rigbl.make_armature(D["bones"], "YOR Rig", root)
    eye = (face.EYE[1], face.gaze_dir(), face.ER)
    M = mats.library(eye)
    objs = build(M, root, arm)
    z = np.load("hair.npz")
    hc = coll("Hair", root)
    objs["Hair"] = strands("Hair", z["hair"], 1.35e-4, 0.40e-4, M["hair"], arm, hc)
    objs["Brows"] = strands("Brows", z["brows"], 1.55e-4, 0.35e-4, M["brow"], arm, hc)
    objs["Lashes"] = strands("Lashes", z["lashes"], 2.0e-4, 0.35e-4, M["brow"], arm, hc)
    rigbl.set_pose(arm, names, H["M"])
    bpy.context.view_layer.update()
    return sc, arm, objs, M


def light(name, pos, tgt, col, power, size, shape="RECTANGLE", sy=None, spread=None, c=None):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = power
    d.color = col
    d.shape = shape
    d.size = size
    d.size_y = sy or size
    if spread:
        d.spread = math.radians(spread)
    o = bpy.data.objects.new(name, d)
    (c or bpy.context.scene.collection).objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    return o


RED = (1.0, 0.045, 0.055)
RING = ((0.31, 2.05, 1.43), 0.84)


def studio(k=1.0, mode="dark", backdrop=True, red=1.0):
    """Warm key, cool fill, crimson rims. mode 'clean' is the neutral turntable light."""
    sc = bpy.context.scene
    c = coll("Studio")
    w = sc.world.node_tree.nodes["Background"]
    w.inputs[0].default_value = (0.060, 0.045, 0.052, 1)
    w.inputs[1].default_value = 0.45 * k
    if mode == "clean":
        w.inputs[0].default_value = (0.30, 0.31, 0.34, 1)
        w.inputs[1].default_value = 0.55 * k
        light("Key", (-2.4, -3.4, 3.0), (0, 0, 1.2), (1.0, 0.95, 0.90), 330 * k, 1.6, sy=2.2, c=c)
        light("Fill", (3.2, -3.0, 1.6), (0, 0, 1.0), (0.80, 0.87, 1.0), 120 * k, 2.4, c=c)
        light("Rim left", (2.2, 2.3, 2.3), (0, 0, 1.2), (1.0, 0.90, 0.86), 200 * k, 0.8, sy=2.0, c=c)
        light("Rim right", (-2.4, 2.4, 2.0), (0, 0, 1.1), (0.86, 0.92, 1.0), 170 * k, 0.8, sy=2.0, c=c)
    else:
        light("Key", (-1.75, -3.3, 2.75), (0.02, -0.05, 1.40), (1.0, 0.86, 0.74), 165 * k, 0.9, sy=1.2, c=c)
        light("Face", (-0.75, -2.9, 1.55), (0.02, -0.10, 1.62), (1.0, 0.84, 0.74), 9 * k, 0.45, spread=60, c=c)
        light("Fill", (2.9, -3.2, 1.7), (0, 0, 1.1), (0.62, 0.70, 1.0), 34 * k, 2.2, c=c)
        light("Rim left", (2.0, 2.1, 2.2), (0, 0, 1.25), RED, 250 * k * red, 0.6, sy=1.9, c=c)
        light("Rim right", (-1.75, 2.5, 2.0), (0, 0, 1.15), RED, 200 * k * red, 0.6, sy=1.9, c=c)
        light("Hair light", (0.35, 1.5, 3.1), (0, 0, 1.68), (1.0, 0.22, 0.18), 34 * k, 0.7, c=c)
        light("Low kick", (-1.5, -2.8, 0.30), (0, 0, 0.50), (1.0, 0.50, 0.40), 34 * k, 1.2, c=c)
        light("Leg light", (1.9, -3.4, 0.9), (0, 0, 0.45), (1.0, 0.84, 0.74), 34 * k, 1.0, c=c)
    if backdrop:
        eclipse(c, mode)
    return c


def eclipse(c, mode="dark"):
    """Wet black floor, the poster's burning ring and star, and a haze card."""
    import shapes2d as S2
    from kit import tubep

    N_ = mats.N("Studio floor")
    n1 = N_.noise(1.1, 6, 0.6)
    N_.set(
        Base_Color=(0.0045, 0.0040, 0.0046) if mode == "dark" else (0.030, 0.030, 0.033),
        Roughness=N_.ramp(n1, (0.30, 0.16), (0.72, 0.46)),
        Specular_IOR_Level=0.28,
        Normal=N_.bump(N_.noise(26, 5), 0.0012, 0.25),
    )
    o = bl.mesh_obj("Floor", [(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [(0, 1, 2, 3)], N_.m, coll=c)
    a = o.data.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.array([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], np.float32).ravel())
    if mode != "dark":
        return
    ctr = np.array(RING[0])
    R = RING[1]
    hot = mats.N("Ring glow")
    hot.t.nodes.clear()
    e = hot.add("ShaderNodeEmission")
    e.inputs[0].default_value = (1.0, 0.022, 0.018, 1)
    e.inputs[1].default_value = 2.4
    ou = hot.add("ShaderNodeOutputMaterial")
    hot.link(e.outputs[0], ou.inputs[0])
    t = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    w = 0.0075 * (1 + 0.55 * np.cos(t - 2.2))
    P = np.stack([R * np.cos(t), 0 * t, R * np.sin(t)], 1) + ctr
    v, f = tubep(P, 1.0, 8, True, up=(0, 1, 0), scale=w)
    bl.mesh_obj("Eclipse ring", v, f, hot.m, coll=c)
    X, T = S2.solid(S2.star(), 0.05, 0.01)
    v = np.stack([X[:, 0] * 0.20, -X[:, 2], X[:, 1] * 0.24], 1) + ctr + [0, -0.02, R]
    bl.mesh_obj("Eclipse star", v, T, hot.m, coll=c)
    hz = mats.N("Haze")
    hz.t.nodes.clear()
    tc = hz.add("ShaderNodeTexCoord")
    ln = hz.add("ShaderNodeVectorMath", operation="LENGTH")
    hz.link(tc.outputs["Object"], ln.inputs[0])
    g = hz.ramp(ln.outputs["Value"], (0.0, 0.10), (0.165, 0.26), (0.213, 0.92), (0.27, 0.42), (0.52, 0.11), (0.95, 0.0))
    ns = hz.noise(1.5, 6, 0.62, 0.5, vec=tc.outputs["Object"])
    q = hz.math("MULTIPLY", g, hz.ramp(ns, (0.28, 0.25), (0.75, 1.0)))
    e = hz.add("ShaderNodeEmission")
    e.inputs[0].default_value = (0.70, 0.020, 0.024, 1)
    hz.link(hz.math("MULTIPLY", q, 0.135), e.inputs[1])
    ou = hz.add("ShaderNodeOutputMaterial")
    hz.link(e.outputs[0], ou.inputs[0])
    s = 4.0
    h = bl.mesh_obj("Haze", [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], hz.m, coll=c)
    h.location = ctr + [0, 0.25, 0]
    h.scale = (s, s, s)


def camera(name, pos, tgt, lens, fstop=None, c=None):
    d = bpy.data.cameras.new(name)
    o = bpy.data.objects.new(name, d)
    (c or bpy.context.scene.collection).objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    d.lens = lens
    d.sensor_width = 36
    d.clip_start = 0.05
    if fstop:
        d.dof.use_dof = True
        d.dof.focus_distance = (Vector(tgt) - Vector(pos)).length
        d.dof.aperture_fstop = fstop
    return o


SHOT = dict(
    hero=((-0.85, -6.2, 1.18), (0.045, 0, 0.985), 93),
    portrait=((-0.60, -2.60, 1.66), (0.035, -0.05, 1.560), 100),
    face=((-0.40, -1.75, 1.70), (0.0, -0.10, 1.660), 110),
    chest=((-0.7, -2.3, 1.40), (0.02, -0.08, 1.33), 85),
    hand=((-1.6, -1.9, 1.10), (-0.27, -0.05, 0.92), 110),
    side=((3.4, -4.4, 1.45), (0.05, 0, 0.95), 100),
    back=((-2.3, 5.3, 1.55), (0, 0, 0.95), 105),
    legs=((-1.0, -3.4, 0.75), (0.03, -0.02, 0.42), 85),
)
if __name__ == "__main__":
    t0 = time.time()
    a = sys.argv[1:]
    kv = dict(x.split("=") for x in a if "=" in x)
    shot = a[0]
    w, h, smp = (int(x) for x in a[1:4])
    sc, arm, objs, M = scene()
    arm.rotation_euler[2] = math.radians(float(kv.get("yaw", 0)))
    print("assembled", round(time.time() - t0, 1), "s", flush=True)
    studio(float(kv.get("k", 1)), kv.get("mode", "dark"))
    p, t, l = SHOT[shot]
    p = tuple(float(x) for x in kv["pos"].split(",")) if "pos" in kv else p
    t = tuple(float(x) for x in kv["tgt"].split(",")) if "tgt" in kv else t
    sc.camera = camera("Cam", p, t, l * float(kv.get("z", 1)))
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = kv.get("look", "AgX - Medium High Contrast")
    sc.cycles.transparent_max_bounces = 8
    bl.render(
        kv.get("out", f"../out/L_{shot}.png"),
        w,
        h,
        smp,
        4,
        "AgX",
        kv.get("look", "AgX - Medium High Contrast"),
        exposure=float(kv.get("ev", 0)),
    )
