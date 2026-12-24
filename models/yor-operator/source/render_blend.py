"""Render the saved .blend: camera, size, samples, output, optional action / yaw / light."""

import bpy, sys, math, time

f, cam, w, h, smp, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
kv = dict(a.split("=") for a in sys.argv[7:])
bpy.ops.wm.open_mainfile(filepath=f)
sc = bpy.context.scene
arm = bpy.data.objects["YOR Rig"]
sc.camera = bpy.data.objects[cam]
if "action" in kv:
    arm.animation_data.action = bpy.data.actions[kv["action"]]
sc.frame_set(int(kv.get("frame", 1)))
if "yaw" in kv:
    arm.rotation_euler[2] = math.radians(float(kv["yaw"]))
if "lens" in kv:
    sc.camera.data.lens = float(kv["lens"])
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
sc.cycles.samples = smp
sc.render.filepath = out
t = time.time()
bpy.ops.render.render(write_still=True)
print("rendered", out, round(time.time() - t, 1), "s")
