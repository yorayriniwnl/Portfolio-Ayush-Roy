"""The seated pose for the Lab scene: elbow on the armrest, fist against the mask, the other hand on the lap."""

import pickle, sys
import numpy as np
from pose import *
from hero import RIG, B, D, L, limb, arm

# The Lab chair, in the figure's own metres (the scene is built at SCALE times life size).
SCALE = 1.4
ORIGIN = np.array([-0.5, 0.04, 0.0])  # the scene point under the figure's origin: middle of the chair, on the floor
SEAT_Z, PAD_Z, PAD_X = 0.436, 0.657, 0.307


def to_figure(v):
    v = (np.asarray(v, float) - ORIGIN) / SCALE
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


CAMERA = to_figure([0.2, 1.77, 3.24])  # where the Lab's camera starts


def stage():
    """What the web version needs to know about the Lab: where eyes and lights can be, and what stands in the way."""
    view = []
    for r in (2.6, 5.0):  # a little more than the scene's own camera limits allow
        for polar in (0.26, 0.35, 0.44, 0.53):
            for turn in (0, -0.12, 0.12, -0.24, 0.24, -0.36, 0.36):
                p, t = np.pi * polar, np.pi * turn
                view.append([0.12 + r * np.sin(p) * np.sin(t), 1.12 + r * np.cos(p), r * np.sin(p) * np.cos(t)])
    view += [[-1.4, 2.8, 2.3], [2.1, 2.4, 2.0]]  # the two spotlights, so nothing drops out of the shadows
    boxes = np.array(
        [
            [[-3, -0.5, -3], [3, 0.04, 3]],  # floor
            [[-0.94, 0.47, -0.58], [-0.06, 0.64, 0.20]],  # cushion
            [[-0.94, 0.60, -0.62], [-0.06, 1.51, -0.385]],  # backrest
            [[-0.99, 0.76, -0.38], [-0.87, 0.95, 0.215]],  # armrests
            [[-0.13, 0.76, -0.38], [-0.01, 0.95, 0.215]],
        ]
    )
    V = np.array([[b[i][0], b[j][1], b[k][2]] for b in boxes for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    q = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    F = np.vstack([q + 8 * i for i in range(len(boxes))])
    return dict(
        scale=SCALE,
        origin=ORIGIN,
        eyes=to_figure(np.array(view)),
        room=(to_figure(V), np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])),
    )


def seated(q=None, info=None, arms=True):
    """arms=False leaves the arms as they are at rest: the clothes settle on that first, then the arms move."""
    q = dict(DEFAULT, **(q or {}))
    spec = {}
    hip = np.array([q["hx"], q["hy"], q["hz"]])
    root = hip - (B["thigh_l"]["head"] + B["thigh_r"]["head"]) / 2 + (B["pelvis"]["head"] * 0)
    solve = lambda: RIG.solve(spec, root)
    # x: forward bend, y: lean towards his left, z: turn
    spec["pelvis"] = euler(x=q["px"], y=q["py"], z=q["pz"])
    for i, n in enumerate(("spine_01", "spine_02", "spine_03")):
        spec[n] = euler(x=q["sx"] / 3, y=q["sy"] / 3, z=q["sz"] / 3)
    spec["neck_01"] = euler(x=q["nx"] * 0.45, y=q["ny"] * 0.45, z=q["nz"] * 0.4)
    spec["head"] = euler(x=q["nx"] * 0.55, y=q["ny"] * 0.55, z=q["nz"] * 0.6)
    R, P = solve()
    # keep the hip joints where the seat holds them, whatever the pelvis does
    root = root + hip - (P["thigh_l"] + P["thigh_r"]) / 2
    solve = lambda: RIG.solve(spec, root)
    R, P = solve()
    for sd, k in (("r", -1), ("l", 1)):
        ank = np.array([k * q["ax_" + sd], q["ay_" + sd], 0.074])
        a, b = limb(
            P[f"thigh_{sd}"],
            ank,
            L(f"thigh_{sd}", f"calf_{sd}"),
            L(f"calf_{sd}", f"foot_{sd}"),
            (k * q["splay"], -0.5, 1),
        )
        toe = k * q["toe"]
        spec[f"thigh_{sd}"] = leg_frame(sd, a, b, "thigh")
        spec[f"calf_{sd}"] = leg_frame(sd, a, b, "calf")
        spec[f"foot_{sd}"] = (lambda t: lambda Rp, r: rot([0, 0, 1], np.radians(t)))(toe)
    spec["clavicle_l"] = euler(y=-q["shrug_l"], z=q["cz_l"])
    spec["clavicle_r"] = euler(y=q["shrug_r"], z=q["cz_r"])
    R, P = solve()
    if not arms:
        return R, P, RIG.mats(R, P)
    # left arm: fist to the mask, elbow swung down towards the armrest
    Rh, Ph = R["head"], P["head"]
    face = Ph + Rh @ (np.array(q["cheek"]) - B["head"]["head"])
    hd, pn = nz(Rh @ np.array(q["lhd"])), Rh @ np.array(q["lpn"])
    pn = nz(pn - (pn @ hd) * hd)
    wl = face - hd * q["lreach"] - pn * q["ldepth"] + np.array(q["lnudge"])
    a, b = limb(P["upperarm_l"], wl, L("upperarm_l", "lowerarm_l"), L("lowerarm_l", "hand_l"), q["lpole"])
    twl = arm(spec, "l", a, b, hd, pn, share=0.55)
    El = P["upperarm_l"] + a
    spec.update(hand_pose(RIG, "l", hd, pn, q["lcurl"], thumb=q["lthumb"], spread=1))
    # right arm: hand draped over the stock of the prop, given in the prop's own axes
    Rr, cr = rifle_frame()
    hd, pn = nz(Rr @ np.array(q["rhd"])), Rr @ np.array(q["rpn"])
    pn = nz(pn - (pn @ hd) * hd)
    wr = cr + Rr @ np.array(q["rknuckle"]) - hd * L("hand_r", "middle_01_r")
    a, b = limb(P["upperarm_r"], wr, L("upperarm_r", "lowerarm_r"), L("lowerarm_r", "hand_r"), q["rpole"])
    twr = arm(spec, "r", a, b, hd, pn)
    Er = P["upperarm_r"] + a
    spec.update(hand_pose(RIG, "r", hd, pn, q["rcurl"], thumb=q["rthumb"], spread=2))
    R, P = solve()
    if info is not None:
        ang = lambda sd: np.degrees(
            np.arccos(-nz(P[f"lowerarm_{sd}"] - P[f"upperarm_{sd}"]) @ nz(P[f"hand_{sd}"] - P[f"lowerarm_{sd}"]))
        )
        info.update(
            elbow_l=El,
            elbow_r=Er,
            wrist_l=wl,
            reach_l=np.linalg.norm(wl - P["upperarm_l"]),
            twist_l=twl,
            twist_r=twr,
            bend_l=ang("l"),
            bend_r=ang("r"),
            face=face,
            shoulder_l=P["upperarm_l"],
            shoulder_r=P["upperarm_r"],
            knee_l=P["calf_l"],
            knee_r=P["calf_r"],
            head=Ph,
        )
    return R, P, RIG.mats(R, P)


def rifle_frame():
    c, yaw, pitch, roll = RIFLE
    R = rot([0, 0, 1], np.radians(yaw)) @ rot([0, 1, 0], np.radians(pitch)) @ rot([1, 0, 0], np.radians(roll))
    return R, np.array(c)


def leg_frame(sd, a, b, which):
    """Hinge-true knee: the thigh and the calf bend about one shared axis."""
    ra = nz(B[f"calf_{sd}"]["head"] - B[f"thigh_{sd}"]["head"])
    rb = nz(B[f"foot_{sd}"]["head"] - B[f"calf_{sd}"]["head"])
    hr = np.array([1.0, 0, 0])
    hp = nz(np.cross(nz(b), nz(a)))
    hp = hp if hp[0] > 0 else -hp
    F = lambda d, h: frame(d, nz(h - (h @ nz(d)) * nz(d)))
    Rw = F(a, hp) @ F(ra, hr).T if which == "thigh" else F(b, hp) @ F(rb, hr).T
    return lambda Rp, r: Rw


# The rifle prop on the lap: centre of its receiver, then yaw, pitch and roll in degrees.
RIFLE = ((-0.015, -0.318, 0.672), -15.0, 9.0, -10.0)

DEFAULT = dict(
    hx=0.0,
    hy=0.045,
    hz=0.522,
    px=-6,
    py=3,
    pz=0,
    sx=16,
    sy=10,
    sz=2,
    nx=13,
    ny=9,
    nz=3,
    ax_l=0.215,
    ay_l=-0.47,
    ax_r=0.205,
    ay_r=-0.33,
    splay=0.10,
    toe=14,
    shrug_l=4,
    shrug_r=0,
    cz_l=-4,
    cz_r=4,
    cheek=(0.052, -0.128, 1.628),
    lhd=(-0.55, -0.05, 0.83),
    lpn=(-0.45, 0.80, -0.30),
    lreach=0.150,
    ldepth=0.030,
    lpole=(0.35, 0.1, -1),
    lcurl=[(62, 78, 40), (66, 82, 44), (70, 84, 46), (74, 86, 48)],
    lthumb=(26, 34, 38),
    rknuckle=(-0.205, -0.0185, 0.0865),
    rhd=(0.311, -0.96, -0.124),
    rpn=(0.0, -0.20, -1.0),
    rpole=(-0.55, 0.45, -0.75),
    rcurl=[(0.1, 36.4, 20.0), (21.5, 44.4, 24.4), (23.0, 43.9, 24.2), (12.4, 39.2, 21.6)],
    rthumb=(-5.3, 11.2, 8.9),
    lnudge=(-0.0090, 0.0020, 0.0044),
)

if __name__ == "__main__":
    i = {}
    R, P, M = seated(info=i)
    [print(k, np.round(v, 3)) for k, v in i.items()]
    pickle.dump(
        dict(R=R, P=P, M=M, via=seated(arms=False)[2], camera=CAMERA, stage=stage(), v=skin(D["v"], D["W"], M)),
        open("hero.pkl", "wb"),
    )
