"""The body mesh with its skin weights, and small helpers that every garment and piece of gear shares."""

import bpy  # noqa: F401 - mathutils only exists once bpy is loaded
import pickle, numpy as np
from subd import *
from pose import *
from mathutils.bvhtree import BVHTree
from mathutils import Vector

D = pickle.load(open("anat.pkl", "rb"))
names = list(D["bones"])
B = D["bones"]
NB = 13380
BF = np.array([f for f, g in zip(D["faces"], D["groups"]) if g == "body"], int)
BV = D["v"][:NB]
I = {n: i for i, n in enumerate(names)}


def lw(W, k=4):
    W = W.copy()
    o = np.argsort(-W, 1)[:, k:]
    np.put_along_axis(W, o, 0, 1)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


BW = lw(D["W"][:NB])
SM = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def along(v, a, b):
    a, b = B[a]["head"], B[b]["head"]
    d = b - a
    return ((v - a) @ d) / (d @ d)


def bvh(v, F):
    return BVHTree.FromPolygons([tuple(x) for x in v], [tuple(int(i) for i in f) for f in F])


def nearest(T, v):
    P, N = np.empty_like(v), np.empty_like(v)
    for i, x in enumerate(v):
        p, n, _, _ = T.find_nearest(Vector(x))
        P[i] = p
        N[i] = n
    return P, N


def offset_from(v, F, T, d, it=3, sm=2, keep=None):
    """Push a shell to distance d(v) from the body, keeping it smooth."""
    for k in range(it):
        P, N = nearest(T, v)
        e = v - P
        s = np.sign((e * N).sum(1))
        s[s == 0] = 1
        l = np.linalg.norm(e, axis=1, keepdims=True)
        n = np.where(l > 1e-4, e / np.maximum(l, 1e-9) * s[:, None], N)
        n = np.where((n * N).sum(1, keepdims=True) > 0.2, n, N)
        v = P + n * d[:, None]
        v = smooth(v, F, sm, 0.5, keep)
    return v
