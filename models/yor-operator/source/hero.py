"""The hero pose (one hand on the headset) and the relaxed pose, as bone matrices."""

import pickle, numpy as np
from pose import *

D = pickle.load(open("anat.pkl", "rb"))
RIG = Rig(D["bones"])
B = D["bones"]
L = lambda a, b: np.linalg.norm(B[a]["head"] - B[b]["head"])


def limb(S, W, l1, l2, pole):
    E = ik2(S, W, l1, l2, pole)
    return E - np.asarray(S), np.asarray(W) - E


def arm(spec, sd, a, b, hd, pn, share=0.62):
    """Hinge-correct elbow, with most of the hand's roll carried along the forearm."""
    ra, rb = RIG.rest_dir(f"upperarm_{sd}"), nz(B[f"hand_{sd}"]["head"] - B[f"lowerarm_{sd}"]["head"])
    ra = nz(B[f"lowerarm_{sd}"]["head"] - B[f"upperarm_{sd}"]["head"])
    hr = nz(np.cross(ra, rb))
    hp = np.cross(nz(a), nz(b))
    hp = nz(hp) if np.linalg.norm(hp) > 0.05 else None
    if hp is None:
        hp = align(ra, a) @ hr
    Ru = frame(a, hp) @ frame(ra, hr).T
    Rf0 = frame(b, hp) @ frame(rb, hr).T
    rn, rh = RIG.palm(sd)
    n0 = Rf0 @ rn
    u = nz(b)
    p0 = nz(n0 - (n0 @ u) * u)
    p1 = np.asarray(pn, float)
    p1 = nz(p1 - (p1 @ u) * u)
    tw = np.arctan2(np.cross(p0, p1) @ u, p0 @ p1)
    Rf = rot(u, tw * share) @ Rf0
    Ru2 = rot(nz(a), tw * 0.12) @ Ru
    spec[f"upperarm_{sd}"] = lambda Rp, r: Ru2
    spec[f"lowerarm_{sd}"] = lambda Rp, r: Rf
    return np.degrees(tw)


def hero(br=0.0, sw=0.0, hy=0.0, hp=0.0, quiet=False):
    """The artwork's stance. br breath, sw weight shift, hy / hp head turn and nod: all zero gives the still pose."""
    spec = {}
    root = np.array([-0.018 + 0.0045 * sw, 0, -0.012 - 0.0012 * abs(sw)])
    solve = lambda: RIG.solve(spec, root)
    spec["pelvis"] = euler(x=-1, y=3.2 + 0.45 * sw, z=5 + 0.3 * sw)
    spec["spine_01"] = euler(x=1 - 0.15 * br, y=-2 - 0.25 * sw, z=-1)
    spec["spine_02"] = euler(x=1.5 - 0.45 * br, y=-2.2 - 0.25 * sw, z=-2)
    spec["spine_03"] = euler(x=2 - 0.75 * br, y=-2.2, z=-3)
    spec["neck_01"] = euler(x=4 + 0.6 * br + 0.4 * hp, y=2, z=7 + 0.4 * hy)
    spec["head"] = euler(x=4 + 0.6 * br + 0.6 * hp, y=2.5, z=11 + 0.6 * hy)
    R, P = solve()
    for sd, ank, pole, toe in (
        ("r", (-0.115, 0.035, 0.074), (-0.12, -1, 0), -14),
        ("l", (0.200, -0.115, 0.074), (0.42, -1, 0), 27),
    ):
        a, b = limb(P[f"thigh_{sd}"], ank, L(f"thigh_{sd}", f"calf_{sd}"), L(f"calf_{sd}", f"foot_{sd}"), pole)
        spec[f"thigh_{sd}"] = aim(a, twist=-toe * 0.35)
        spec[f"calf_{sd}"] = aim(b, twist=-toe * 0.3)
        spec[f"foot_{sd}"] = (lambda t: lambda Rp, r: rot([0, 0, 1], np.radians(t)))(toe)
    spec["clavicle_l"] = euler(y=-1.5 - 0.7 * br, z=-6)
    spec["clavicle_r"] = euler(y=-2.5 + 0.9 * br)
    R, P = solve()
    # his right arm hangs loose, just clear of the vest
    hd, pn = nz((0.03, -0.30, -0.95)), nz((0.92, 0.34, -0.08))
    twr = arm(spec, "r", (-0.27 - 0.006 * br, 0.07, -0.96), (-0.05 - 0.004 * br, -0.33 - 0.008 * br, -0.94), hd, pn)
    spec.update(
        hand_pose(
            RIG, "r", hd, pn, [(14, 22, 12), (20, 30, 16), (26, 36, 20), (30, 40, 24)], thumb=(4, 8, 12), spread=2
        )
    )
    # his left hand comes up to the ear cup
    Rh, Ph = R["head"], P["head"]
    ear = Ph + Rh @ (np.array([0.132, -0.010, 1.664]) - B["head"]["head"])
    hd = nz((-0.62, 0.40, 0.68))
    pn = nz((-0.74, 0.10, -0.62))
    pn = nz(pn - (pn @ hd) * hd)
    wrist = ear - hd * 0.172 - pn * 0.030
    a, b = limb(P["upperarm_l"], wrist, L("upperarm_l", "lowerarm_l"), L("lowerarm_l", "hand_l"), (0.70, -0.50, -0.62))
    tw = arm(spec, "l", a, b, hd, pn)
    if not quiet:
        print(
            "twist r",
            round(twr, 1),
            "ear",
            ear.round(3),
            "S",
            P["upperarm_l"].round(3),
            "twist l",
            round(tw, 1),
            "elbow",
            (P["upperarm_l"] + a).round(3),
            "wrist",
            wrist.round(3),
            "interior",
            np.degrees(np.arccos(-nz(a) @ nz(b))).round(1),
        )
    spec.update(
        hand_pose(
            RIG, "l", hd, pn, [(8, 14, 10), (10, 18, 12), (26, 34, 18), (38, 44, 24)], thumb=(4, 10, 12), spread=3
        )
    )
    R, P = solve()
    return R, P, RIG.mats(R, P)


def relaxed():
    """Standing easy: both arms down, eyes front."""
    spec = {}
    root = np.array([0, 0, -0.008])
    solve = lambda: RIG.solve(spec, root)
    spec["pelvis"] = euler(x=-1)
    spec["spine_01"] = euler(x=1)
    spec["spine_02"] = euler(x=1.5)
    spec["spine_03"] = euler(x=2)
    spec["neck_01"] = euler(x=3)
    spec["head"] = euler(x=3)
    R, P = solve()
    for sd, k in (("r", -1), ("l", 1)):
        a, b = limb(
            P[f"thigh_{sd}"],
            (k * 0.135, -0.01, 0.074),
            L(f"thigh_{sd}", f"calf_{sd}"),
            L(f"calf_{sd}", f"foot_{sd}"),
            (k * 0.22, -1, 0),
        )
        toe = k * 16
        spec[f"thigh_{sd}"] = aim(a, twist=-toe * 0.35)
        spec[f"calf_{sd}"] = aim(b, twist=-toe * 0.3)
        spec[f"foot_{sd}"] = (lambda t: lambda Rp, r: rot([0, 0, 1], np.radians(t)))(toe)
        spec[f"clavicle_{sd}"] = euler(y=k * 2.5)
    for sd, k in (("r", -1), ("l", 1)):
        hd, pn = nz((-k * 0.03, -0.30, -0.95)), nz((-k * 0.92, 0.34, -0.08))
        arm(spec, sd, (k * 0.27, 0.07, -0.96), (k * 0.05, -0.33, -0.94), hd, pn)
        spec.update(
            hand_pose(
                RIG, sd, hd, pn, [(14, 22, 12), (20, 30, 16), (26, 36, 20), (30, 40, 24)], thumb=(4, 8, 12), spread=2
            )
        )
    R, P = solve()
    return R, P, RIG.mats(R, P)


def idle(n=16):
    """One seamless breathing loop as n key poses; key 0 is the hero pose itself."""
    out = []
    for i in range(n):
        t = 2 * np.pi * i / n
        out.append(
            hero(
                br=np.sin(t),
                sw=0.9 * np.sin(t + 0.6) - 0.9 * np.sin(0.6),
                hy=1.5 * (np.sin(t - 0.9) + np.sin(0.9)),
                hp=0.9 * np.sin(2 * t),
                quiet=True,
            )[2]
        )
    return np.array(out)


if __name__ == "__main__":
    R, P, M = hero()
    v = skin(D["v"], D["W"], M)
    print("min z", v[:13380, 2].min(), "max", v[:13380, 2].max())
    pickle.dump(dict(R=R, P=P, M=M, v=v), open("hero.pkl", "wb"))
