"""Left sleeve correctives. Base shape: the relaxed right sleeve, mirrored. Two shape keys bring back the folds
that were simulated for the raised arm; bone angles drive them, so any pose in between works by itself."""

import numpy as np
from scipy.spatial import cKDTree
from pose import *
import hero as HR

SM = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def split(V, W, shell, names):
    """V: hero drape taken back to the rest pose. Returns base, shoulder key, elbow key (sums give V back exactly)."""
    I = {n: i for i, n in enumerate(names)}
    d, j = cKDTree(shell).query(shell * [-1, 1, 1])
    left = shell[:, 0] > 0.02
    sym = float(np.percentile(d[left], 99.5))
    mir = V[j] * [-1, 1, 1]
    arm = sum(
        W[:, I[n]]
        for n in names
        if n.endswith("_l")
        and n.split("_")[0] in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")
    )
    k = SM(0.04, 0.45, arm) * left
    base = V * (1 - k[:, None]) + mir * k[:, None]
    delta = V - base
    a, b = HR.B["upperarm_l"]["head"], HR.B["lowerarm_l"]["head"]
    t = ((shell - a) @ (b - a)) / ((b - a) @ (b - a))
    e = SM(0.35, 0.80, t)[:, None]
    return base, base + delta * (1 - e), base + delta * e, sym


def angle(A, B):
    R = A[:3, :3].T @ B[:3, :3]
    return float(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))


def ranges(rest, names):
    """Driver ranges (radians) from the relaxed pose to the breathing hero pose. rest: bone name -> 3x3 rest matrix."""
    I = {n: i for i, n in enumerate(names)}
    X = lambda M, n: M[I[n], :3, :3] @ rest[n]
    K = HR.idle()
    Q = HR.relaxed()[2]
    E = np.tile(np.eye(4), (len(names), 1, 1))
    out = {}
    for key, (p, q) in dict(shoulder=("clavicle_l", "upperarm_l"), elbow=("upperarm_l", "lowerarm_l")).items():
        f = lambda M: angle(X(M, p), X(M, q))
        hi = min(f(k) for k in K)
        lo = max(f(Q), f(E))
        out[key] = dict(bones=(p, q), lo=lo + 0.05, hi=hi - 0.035, relaxed=f(Q), rest=f(E), hero=f(K[0]))
    return out
