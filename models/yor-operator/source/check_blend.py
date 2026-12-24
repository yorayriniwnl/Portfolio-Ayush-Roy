"""Open the saved file in a clean process and prove it is what it claims to be."""

import bpy, sys, numpy as np, pickle

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
sc = bpy.context.scene
arm = bpy.data.objects["YOR Rig"]
dg = bpy.context.evaluated_depsgraph_get()
print(
    "scene",
    sc.name,
    "| camera",
    sc.camera.name,
    "| action",
    arm.animation_data.action.name,
    "| fps",
    sc.render.fps,
    sc.frame_start,
    sc.frame_end,
)
print(
    "missing images/libs",
    [i.name for i in bpy.data.images if not i.packed_file and i.source == "FILE"],
    len(bpy.data.libraries),
)
print("actions", [(a.name, tuple(a.frame_range)) for a in bpy.data.actions])


def ev(name, mods=("ARMATURE",)):
    o = bpy.data.objects[name]
    keep = {m.name: m.show_viewport for m in o.modifiers}
    for m in o.modifiers:
        m.show_viewport = m.type in mods
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    c = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", c)
    e.to_mesh_clear()
    W = np.array(o.matrix_world)
    for m in o.modifiers:
        m.show_viewport = keep[m.name]
    return c.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]


sc.frame_set(1)
for n, f in (("Jacket", "jacket.pkl"), ("Trousers", "trousers.pkl"), ("Hood", "hood.pkl")):
    P = pickle.load(open(f, "rb"))["P2"]
    print(n, "hero pose vs cloth simulation: max error %.3f mm" % (np.abs(ev(n) - P).max() * 1000))
z = [ev(n)[:, 2] for n in ("Boots", "Head")]
print("lowest boot point %.4f m, top of head %.3f m" % (z[0].min(), z[1].max()))
bad = [
    (o.name, sum(1 for v in o.data.vertices if not v.groups))
    for o in bpy.data.objects
    if o.type == "MESH" and o.find_armature()
]
print("objects without full weights", [b for b in bad if b[1]])
print(
    "meshes",
    len(bad),
    "verts",
    sum(len(o.data.vertices) for o in bpy.data.objects if o.type == "MESH"),
    "strands",
    len(bpy.data.objects["Hair"].data.curves),
)
kb = bpy.data.objects["Jacket"].data.shape_keys.key_blocks
print(
    "hero keys",
    [round(k.value, 3) for k in kb[1:]],
    "drivers valid",
    all(d.driver.is_valid for d in bpy.data.objects["Jacket"].data.shape_keys.animation_data.drivers),
)
arm.animation_data.action = bpy.data.actions["YOR Relaxed pose"]
sc.frame_set(1)
bpy.context.view_layer.update()
print("relaxed keys", [round(k.value, 3) for k in kb[1:]])
arm.animation_data.action = bpy.data.actions["YOR Idle"]
first = None
mx = 0
for f in range(1, 98, 4):
    sc.frame_set(f)
    H = np.array(arm.pose.bones["head"].matrix)[:3, 3]
    F = np.array(arm.pose.bones["foot_l"].matrix)[:3, 3]
    first = (H, F) if f == 1 else first
    mx = max(mx, np.abs(F - first[1]).max())
print("loop closes to %.3f mm, foot slip %.3f mm" % (np.abs(H - first[0]).max() * 1000, mx * 1000))
