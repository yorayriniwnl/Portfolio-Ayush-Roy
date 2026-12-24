"""Forward kinematics + linear blend skinning in numpy (matches Blender's armature deform exactly)."""

import numpy as np


def nz(a):
    a = np.asarray(a, float)
    return a / np.linalg.norm(a)


def rot(axis, ang):
    a = nz(axis)
    c, s = np.cos(ang), np.sin(ang)
    x, y, z = a
    return np.array(
        [
            [c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
            [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
            [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)],
        ]
    )


def align(a, b):
    a, b = nz(a), nz(b)
    c = np.cross(a, b)
    d = a @ b
    n = np.linalg.norm(c)
    if n < 1e-9:
        return np.eye(3) if d > 0 else rot([1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0], np.pi)
    return rot(c, np.arctan2(n, d))


def frame(d, n):  # columns: dir, normal(orthogonalised), side
    d = nz(d)
    n = np.asarray(n, float)
    n = nz(n - (n @ d) * d)
    return np.stack([d, n, np.cross(d, n)], 1)


class Rig:
    def __init__(s, bones):
        s.b = bones
        s.names = list(bones)

    def rest_dir(s, n):
        return nz(s.b[n]["tail"] - s.b[n]["head"])

    def palm(s, sd):
        h = s.b[f"hand_{sd}"]["head"]
        i = s.b[f"index_01_{sd}"]["head"]
        p = s.b[f"pinky_01_{sd}"]["head"]
        m = s.b[f"middle_01_{sd}"]["head"]
        n = np.cross(i - p, m - h)
        n = nz(n) * (-1 if sd == "l" else 1)
        return n, nz(m - h)  # palm normal (out of the palm), hand direction

    def solve(s, spec, root=(0, 0, 0)):
        """spec[bone] = callable(Rparent, rest_dir) -> 3x3 world rotation. Missing bones follow their parent."""
        R, P = {}, {}
        for n in s.names:
            b = s.b[n]
            p = b["parent"]
            Rp = R[p] if p else np.eye(3)
            P[n] = P[p] + Rp @ (b["head"] - s.b[p]["head"]) if p else b["head"] + np.asarray(root, float)
            R[n] = spec[n](Rp, s.rest_dir(n)) if n in spec else Rp
        return R, P

    def mats(s, R, P):
        M = np.tile(np.eye(4), (len(s.names), 1, 1))
        for i, n in enumerate(s.names):
            M[i, :3, :3] = R[n]
            M[i, :3, 3] = P[n] - R[n] @ s.b[n]["head"]
        return M


def aim(d, twist=0):  # swing from the parent pose onto direction d, then twist about it
    def f(Rp, r):
        R = align(Rp @ r, d) @ Rp
        return rot(d, np.radians(twist)) @ R

    return f


def euler(x=0, y=0, z=0):  # extra world-axis rotation on top of the parent
    return (
        lambda Rp, r: rot([0, 0, 1], np.radians(z)) @ rot([0, 1, 0], np.radians(y)) @ rot([1, 0, 0], np.radians(x)) @ Rp
    )


def skin(v, W, M):
    T = np.einsum("ij,jkl->ikl", W, M)
    return np.einsum("ikl,il->ik", T[:, :3, :3], v) + T[:, :3, 3]


def unskin(v, W, M):
    T = np.einsum("ij,jkl->ikl", W, M)
    Ti = np.linalg.inv(T)
    return np.einsum("ikl,il->ik", Ti[:, :3, :3], v) + Ti[:, :3, 3]


def hand_pose(rig, sd, direction, normal, curls, thumb=(10, 15, 20), spread=0, thumb_in=0):
    """curls: 4 fingers x 3 joints in degrees (index..pinky)."""
    spec = {}
    pn, hd = rig.palm(sd)
    F0 = frame(hd, pn)
    F1 = frame(direction, normal)
    Rh = F1 @ F0.T
    spec[f"hand_{sd}"] = lambda Rp, r: Rh
    ax = np.cross(hd, pn)
    for k, f in enumerate(("index", "middle", "ring", "pinky")):
        for j in range(3):

            def g(Rp, r, j=j, k=k):
                a = Rh @ ax if j == 0 else Rp @ ax
                R = rot(a, np.radians(curls[k][j])) @ Rp
                if j == 0 and spread:
                    R = rot(Rh @ pn, np.radians(spread * (1.5 - k)) * (1 if sd == "l" else -1)) @ R
                return R

            spec[f"{f}_0{j+1}_{sd}"] = g
    for j in range(3):

        def g(Rp, r, j=j):
            # thumb flexes across the palm: axis roughly along the palm normal x thumb direction mix
            t = Rp @ r
            tgt = nz(Rh @ (pn * 0.75 + hd * 0.5))
            a = np.cross(t, tgt)
            a = a / max(np.linalg.norm(a), 1e-6)
            R = rot(a, np.radians(thumb[j])) @ Rp
            if j == 0 and thumb_in:
                R = rot(Rh @ hd, np.radians(thumb_in) * (1 if sd == "l" else -1)) @ R
            return R

        spec[f"thumb_0{j+1}_{sd}"] = g
    return spec


def ik2(S, W, l1, l2, pole):
    """Elbow position for shoulder S, wrist W with bone lengths and a pole direction."""
    S, W = np.asarray(S, float), np.asarray(W, float)
    d = W - S
    L = np.linalg.norm(d)
    L = min(L, (l1 + l2) * 0.999)
    u = nz(d)
    a = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = np.sqrt(max(l1 * l1 - a * a, 0))
    p = np.asarray(pole, float)
    p = nz(p - (p @ u) * u)
    return S + u * a + p * h
