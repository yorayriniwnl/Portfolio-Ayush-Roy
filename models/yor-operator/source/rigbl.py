"""Blender armature that reproduces the numpy pose exactly."""

import bpy, numpy as np
from mathutils import Matrix


def make_armature(bones, name="Rig", coll=None):
    a = bpy.data.armatures.new(name)
    o = bpy.data.objects.new(name, a)
    (coll or bpy.context.scene.collection).objects.link(o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    for n, b in bones.items():
        e = a.edit_bones.new(n)
        e.head = b["head"]
        e.tail = b["tail"]
        e.roll = b["roll"]
        if b["parent"]:
            e.parent = a.edit_bones[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return o


def basis_from(o, names, M):
    rest = {n: np.array(o.data.bones[n].matrix_local) for n in names}
    pose = {n: M[i] @ rest[n] for i, n in enumerate(names)}
    out = {}
    for n in names:
        p = o.data.bones[n].parent
        X = np.linalg.inv(rest[n])
        out[n] = Matrix(
            (X @ pose[n] if p is None else X @ rest[p.name] @ np.linalg.inv(pose[p.name]) @ pose[n]).tolist()
        )
    return out


def set_pose(o, names, M, frame=None):
    for n, m in basis_from(o, names, M).items():
        pb = o.pose.bones[n]
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = m
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if o.data.bones[n].parent is None or n == "pelvis":
                pb.keyframe_insert("location", frame=frame)


def add_weights(ob, W, names, eps=1e-4):
    for j, n in enumerate(names):
        i = np.where(W[:, j] > eps)[0]
        if not len(i):
            continue
        g = ob.vertex_groups.new(name=n)
        w = W[i, j]
        q = np.round(w, 4)
        for val in np.unique(q):
            g.add(i[q == val].tolist(), float(val), "REPLACE")


def group(ob, name, w):
    g = ob.vertex_groups.new(name=name)
    q = np.round(np.clip(w, 0, 1), 3)
    for val in np.unique(q):
        if val > 0:
            g.add(np.where(q == val)[0].tolist(), float(val), "REPLACE")
    return g


def limit_weights(W, k=4):
    W = W.copy()
    o = np.argsort(-W, 1)[:, k:]
    np.put_along_axis(W, o, 0, 1)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)
