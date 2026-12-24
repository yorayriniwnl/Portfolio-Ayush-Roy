"""Web version, step 4: bake the Blender materials onto the atlas (run once per pass so passes can go in parallel)."""

import bpy, sys, pickle, numpy as np, bl, mats, face, time

what, R, spp = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
t0 = time.time()
d = pickle.load(open("web_uv.pkl", "rb"))
parts = [p for p in d["parts"] if not p["flat"]]
W0, H0 = d["R"]


def scalp(X, parts):
    """1 where hair grows, so the skin under the hair cards is dark."""
    HLX = np.array([0, 15, 30, 42, 52, 62, 72, 84, 96, 108, 120, 135, 150, 165, 180.0])
    HLZ = np.array(
        [1.752, 1.754, 1.757, 1.752, 1.738, 1.722, 1.694, 1.676, 1.690, 1.672, 1.640, 1.606, 1.590, 1.584, 1.582]
    )
    d_ = X - [0, -0.045, 1.705]
    az = np.abs(np.degrees(np.arctan2(d_[:, 0], -d_[:, 1])))
    return np.clip((X[:, 2] - np.interp(az, HLX, HLZ) + 0.004) / 0.010, 0, 1).astype(np.float32)


sc = bl.reset()
L = mats.library((face.EYE[1], face.gaze_dir(), face.ER))
mk = sorted({p["mat"] for p in parts})
V, T, UV, N, X, mi, o = [], [], [], [], [], [], 0
for p in parts:
    s = p["src"]
    V.append(p["P"][s])
    X.append(p["V"][s])
    N.append(p["N"])
    UV.append(p["uv"])
    T.append(p["T"] + o)
    mi += [mk.index(p["mat"])] * len(p["T"])
    o += len(s)
V, X, N, UV, T = (np.vstack(a) for a in (V, X, N, UV, T))
me = bpy.data.meshes.new("low")
me.from_pydata(V.tolist(), [], T.tolist())
me.polygons.foreach_set("material_index", np.array(mi, np.int32))
me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
l = me.uv_layers.new(name="UV")
l.data.foreach_set("uv", UV[T.ravel()].astype(np.float32).ravel())
a = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
a.data.foreach_set("vector", X.astype(np.float32).ravel())
sk = me.attributes.new("scalp", "FLOAT", "POINT")
sk.data.foreach_set("value", scalp(X, parts))
me.normals_split_custom_set_from_vertices(N.tolist())
ob = bpy.data.objects.new("low", me)
sc.collection.objects.link(ob)
[me.materials.append(L[k]) for k in mk]
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
img = bpy.data.images.new("bake", R, R, alpha=False, float_buffer=True)
img.colorspace_settings.name = "Non-Color"
HARD = (
    "nylon",
    "nylon2",
    "webbing",
    "leather",
    "leather2",
    "croc",
    "glove_plate",
    "polymer",
    "soft_touch",
    "patch",
    "red_cloth",
    "red_leather",
    "boot",
    "velcro",
)


def socket_value(nt, b, name):
    i = b.inputs[name]
    return i.links[0].from_socket if i.is_linked else i.default_value


for k in mk:
    m = L[k]
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    im = nt.nodes.new("ShaderNodeTexImage")
    im.image = img
    nt.nodes.active = im
    out = nt.nodes["Material Output"]
    if what == "normal":
        if k in HARD:  # rounded edges, so hard parts catch the light like the real bevels do
            bv = nt.nodes.new("ShaderNodeBevel")
            bv.samples = 4
            bv.inputs["Radius"].default_value = 0.0016
            roots_ = [n for n in nt.nodes if n.type == "BUMP" and not n.inputs["Normal"].is_linked]
            [nt.links.new(bv.outputs[0], n.inputs["Normal"]) for n in roots_]
            if not b.inputs["Normal"].is_linked:
                nt.links.new(bv.outputs[0], b.inputs["Normal"])
        continue
    e = nt.nodes.new("ShaderNodeEmission")
    if what == "pos":
        g = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(g.outputs["Position"], e.inputs[0])
    elif what == "nrm":
        g = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(g.outputs["Normal"], e.inputs[0])
    else:
        v = socket_value(nt, b, dict(base="Base Color", rough="Roughness", metal="Metallic")[what])
        if k == "skin" and what == "base":
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_name = "scalp"
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            nt.links.new(at.outputs["Fac"], mx.inputs[0])
            nt.links.new(v, mx.inputs[6])
            mx.inputs[7].default_value = (0.0045, 0.004, 0.0045, 1)
            v = mx.outputs[2]
        if k in ("iris", "sclera") and what == "rough":
            v = 0.07 if k == "iris" else 0.16
        if hasattr(v, "is_output"):
            nt.links.new(v, e.inputs[0])
        else:
            e.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
    nt.links.new(e.outputs[0], out.inputs[0])
sc.render.engine = "CYCLES"
sc.cycles.samples = spp
sc.cycles.use_denoising = False
sc.cycles.use_adaptive_sampling = False
sc.render.bake.margin = 0 if what in ("pos", "nrm") else 6
sc.render.bake.margin_type = "EXTEND"
sc.render.bake.use_clear = True
bpy.ops.object.bake(type="NORMAL" if what == "normal" else "EMIT", normal_space="TANGENT", margin=sc.render.bake.margin)
px = np.empty(R * R * 4, np.float32)
img.pixels.foreach_get(px)
px = px.reshape(R, R, 4)[::-1]
np.save(f"../out/bake_{what}.npy", px[..., :3].astype(np.float32))
print(
    what, R, "baked", round(time.time() - t0, 1), "s", "range", px[..., :3].min().round(3), px[..., :3].max().round(3)
)
