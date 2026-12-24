"""Shared Blender helpers for look-dev renders."""

import bpy, numpy as np, time
from mathutils import Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    return bpy.context.scene


def mesh_obj(name, v, faces, mat=None, smooth=True, uv=None, fuv=None, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(x) for x in np.asarray(v, float)], [], [tuple(int(i) for i in f) for f in faces])
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if uv is not None:
        l = me.uv_layers.new(name="UVMap")
        arr = np.array([uv[i] for f in (fuv if fuv is not None else faces) for i in f], np.float32)
        l.data.foreach_set("uv", arr.ravel())
    o = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(o)
    if mat:
        me.materials.append(mat)
    return o


def mat(name, col, rough=0.6, metal=0, **k):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for a, x in k.items():
        b.inputs[a.replace("_", " ")].default_value = x
    return m


def area(pos, tgt, col, power, size, name="Area"):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = power
    d.color = col
    d.size = size
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    return o


def cam(pos, tgt, lens=85, ortho=None):
    c = bpy.data.cameras.new("Cam")
    o = bpy.data.objects.new("Cam", c)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    c.lens = lens
    if ortho:
        c.type = "ORTHO"
        c.ortho_scale = ortho
    bpy.context.scene.camera = o
    return o


def world(col=(0.4, 0.42, 0.46), s=0.6):
    b = bpy.context.scene.world.node_tree.nodes["Background"]
    b.inputs[0].default_value = (*col, 1)
    b.inputs[1].default_value = s


def studio(c, r=1.0, k=1.0):
    c = Vector(c)
    area(c + Vector((-1.6, -2.2, 1.6)) * r, c, (1, 0.95, 0.9), 130 * r * r * k, 1.2 * r)
    area(c + Vector((2.2, -1.4, 0.5)) * r, c, (0.75, 0.85, 1), 40 * r * r * k, 1.5 * r)
    area(c + Vector((1.2, 2.0, 1.4)) * r, c, (1, 0.5, 0.45), 110 * r * r * k, 1 * r)


def render(path, w=600, h=800, samples=16, bounces=3, vt="AgX", look=None, transparent=False, exposure=0):
    s = bpy.context.scene
    t = time.time()
    s.render.engine = "CYCLES"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = bounces
    s.cycles.use_adaptive_sampling = True
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.render.resolution_percentage = 100
    s.view_settings.view_transform = vt
    s.view_settings.exposure = exposure
    if look:
        s.view_settings.look = look
    s.render.film_transparent = transparent
    s.render.filepath = path
    s.render.use_persistent_data = True
    bpy.ops.render.render(write_still=True)
    print("rendered", path, round(time.time() - t, 1), "s", flush=True)
