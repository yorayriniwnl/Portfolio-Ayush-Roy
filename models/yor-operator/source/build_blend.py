"""Assemble the finished .blend: rigged figure, actions, studio, cameras and a finishing compositor."""

import bpy, sys, math, assemble as A, rigbl, hero as H

README = """YOR OPERATOR
============

PLAY      Press Space. The active action "YOR Idle" is a seamless 4 second breathing loop.
VIEW      Press Z and choose Rendered to see the final light live. Middle mouse leaves the camera view.
RENDER    Press F12. Bloom and vignette are added by the compositor. Cameras: "Cam Full figure", "Cam Portrait",
          "Cam Close-up". Select one in the Outliner, then View > Cameras > Set Active Object as Camera.
POSE      Select "YOR Rig", go to Pose Mode and rotate the bones. Ready-made actions (Action Editor drop-down):
          YOR Idle, YOR Hero pose, YOR Relaxed pose, YOR Turntable.
          The left sleeve has two corrective shapes that switch themselves on when the arm goes up.
SPEED     The figure is dense. For fast posing hide the collections "Stitching" and "Hair" in the viewport.
LOOK      Colours live in the materials: "Jacket camo cloth" (crimson patches), "Red print" (YA marks), "Hair".

Scale is real: 1 unit = 1 metre, figure 1.80 m, feet on the floor, facing -Y.
Body proportions and skeleton start from the MakeHuman base mesh (CC0). Clothing, gear, emblems and hair were made for this model.
"""


def key(arm, names, Ms, frames, name, asset=False, cyclic=False):
    """One action from a list of skinning matrices."""
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = act
    last = {}
    for M, f in zip(Ms, frames):
        for n, m in rigbl.basis_from(arm, names, M).items():
            pb = arm.pose.bones[n]
            pb.rotation_mode = "QUATERNION"
            pb.matrix_basis = m
            q = pb.rotation_quaternion.copy()
            if n in last and q.dot(last[n]) < 0:
                q.negate()
                pb.rotation_quaternion = q
            last[n] = q
            pb.keyframe_insert("rotation_quaternion", frame=f, group=n)
            if arm.data.bones[n].parent is None or n == "pelvis":
                pb.keyframe_insert("location", frame=f, group=n)
    act.use_frame_range = True
    act.frame_start, act.frame_end = frames[0], max(frames[-1], frames[0] + 1)
    act.use_cyclic = cyclic
    if asset:
        act.asset_mark()
        act.asset_data.description = "Pose for the YOR operator rig"
    return act


def tidy_rig(arm):
    """Bones sorted into collections and coloured by side."""
    a = arm.data
    a.display_type = "STICK"
    arm.show_in_front = True
    for c in list(a.collections):
        a.collections.remove(c)
    C = {n: a.collections.new(n) for n in ("Torso", "Head", "Arm L", "Arm R", "Hand L", "Hand R", "Leg L", "Leg R")}
    for b in a.bones:
        s = " L" if b.name.endswith("_l") else " R" if b.name.endswith("_r") else ""
        k = b.name.split("_")[0]
        w = (
            "Head"
            if k in ("head", "neck")
            else (
                "Arm" + s
                if k in ("clavicle", "upperarm", "lowerarm")
                else (
                    "Hand" + s
                    if k in ("hand", "thumb", "index", "middle", "ring", "pinky")
                    else "Leg" + s if k in ("thigh", "calf", "foot", "ball") else "Torso"
                )
            )
        )
        C[w].assign(b)
        b.color.palette = {" L": "THEME04", " R": "THEME01"}.get(s, "THEME09")


def finish(sc):
    """Compositor: bloom on the hot reds and a soft vignette."""
    g = bpy.data.node_groups.new("YOR Finish", "CompositorNodeTree")
    sc.compositing_node_group = g
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N = g.nodes
    L = g.links
    rl = N.new("CompositorNodeRLayers")
    gl = N.new("CompositorNodeGlare")
    I = {i.name: i for i in gl.inputs}
    I["Type"].default_value = "Bloom"
    I["Quality"].default_value = "High"
    I["Threshold"].default_value = 1.1
    I["Strength"].default_value = 0.32
    I["Size"].default_value = 0.62
    el = N.new("CompositorNodeEllipseMask")
    E = {i.name: i for i in el.inputs}
    if "Size" in E:
        E["Size"].default_value = (1.05, 1.05)
    bk = N.new("CompositorNodeBlur")
    B = {i.name: i for i in bk.inputs}
    B["Size"].default_value = (320, 320)
    mx = N.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 0.35
    out = N.new("NodeGroupOutput")
    L.new(rl.outputs["Image"], I["Image"])
    L.new(gl.outputs[0], mx.inputs[6])
    L.new(el.outputs[0], B["Image"])
    L.new(bk.outputs[0], mx.inputs[7])
    L.new(mx.outputs[2], out.inputs[0])
    for n, x in ((rl, 0), (gl, 300), (el, 0), (bk, 300), (mx, 620), (out, 860)):
        n.location = (x, -320 if n in (el, bk) else 0)


CHARCOAL, INK, STEEL, RED = (0.045, 0.043, 0.05), (0.020, 0.019, 0.022), (0.50, 0.49, 0.48), (0.42, 0.012, 0.020)


def desk(M):
    """What you see on opening the file: the figure through its camera, in readable flat colours."""
    for k, m in M.items():
        n = k.lower()
        c = (
            RED
            if "red" in n
            else (
                STEEL
                if any(w in n for w in ("steel", "chain", "zip", "silver", "lume", "crystal"))
                else (
                    (0.50, 0.27, 0.17)
                    if n == "skin"
                    else (
                        (0.80, 0.76, 0.72)
                        if n == "sclera"
                        else (
                            (0.06, 0.055, 0.055)
                            if n == "iris"
                            else (
                                CHARCOAL
                                if any(
                                    w in n
                                    for w in (
                                        "jacket",
                                        "pants",
                                        "cloth",
                                        "hood",
                                        "shirt",
                                        "mask",
                                        "nylon",
                                        "webbing",
                                        "patch",
                                    )
                                )
                                else INK
                            )
                        )
                    )
                )
            )
        )
        m.diffuse_color = (*c, 1)
        m.metallic = 0.8 if c is STEEL else 0
        m.roughness = 0.35 if c is STEEL else 0.6
    for n, c in (
        ("Studio floor", (0.03, 0.028, 0.03, 1)),
        ("Ring glow", (1, 0.10, 0.07, 1)),
        ("Haze", (0.02, 0.004, 0.005, 0.0)),
    ):
        bpy.data.materials[n].diffuse_color = c
    for o in bpy.data.objects:
        if o.type == "MESH" and [m.name for m in o.data.materials] == ["Haze"]:
            o.display_type = "BOUNDS"
    for s in bpy.data.screens:
        for a in s.areas:
            if a.type != "VIEW_3D":
                continue
            v = a.spaces.active
            v.shading.color_type = "MATERIAL"
            v.shading.show_cavity = True
            v.shading.cavity_type = "BOTH"
            v.overlay.show_relationship_lines = False
            if s.name == "Layout":
                v.region_3d.view_perspective = "CAMERA"


def main(path):
    sc, arm, objs, M = A.scene()
    A.studio(1, "dark")
    names = A.names
    tidy_rig(arm)
    K = H.idle()
    hero = H.hero(quiet=True)[2]
    key(arm, names, [H.relaxed()[2]], [1], "YOR Relaxed pose", True)
    key(arm, names, [hero], [1], "YOR Hero pose", True)
    t = key(arm, names, [hero], [1], "YOR Turntable")
    for f, z in ((1, 0), (121, 360)):
        arm.rotation_euler[2] = math.radians(z)
        arm.keyframe_insert("rotation_euler", index=2, frame=f)
    for fc in t.layers[0].strips[0].channelbags[0].fcurves:
        if fc.data_path == "rotation_euler":
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"
    t.frame_end = 121
    arm.rotation_euler[2] = 0
    key(arm, names, list(K) + [K[0]], [1 + 6 * i for i in range(len(K) + 1)], "YOR Idle", cyclic=True)
    arm.rotation_euler[2] = 0
    cc = A.coll("Cameras")
    for n, k in (("Cam Close-up", "face"), ("Cam Portrait", "portrait"), ("Cam Full figure", "hero")):
        p, t_, l = A.SHOT[k]
        cam = A.camera(n, p, t_, l, c=cc)
        cam.data.passepartout_alpha = 0.9
    sc.camera = cam
    sc.frame_start, sc.frame_end, sc.render.fps = 1, 96, 24
    sc.frame_set(1)
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1350, 100
    c = sc.cycles
    c.samples = 160
    c.preview_samples = 24
    c.use_denoising = True
    c.use_adaptive_sampling = True
    c.max_bounces = 5
    c.transparent_max_bounces = 10
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    r.compositor_device = "CPU"
    finish(sc)
    desk(M)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    x = bpy.data.texts.new("READ ME")
    x.write(README)
    sc.name = "YOR Studio"
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    import os

    print(
        "saved",
        path,
        round(os.path.getsize(path) / 1e6, 1),
        "MB",
        {k: len(getattr(bpy.data, k)) for k in ("objects", "meshes", "materials", "actions", "images")},
    )


if __name__ == "__main__":
    main(sys.argv[1])
