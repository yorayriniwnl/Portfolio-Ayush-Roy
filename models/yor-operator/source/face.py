"""Eyes: sclera + recessed iris + clear cornea. Built around each eye centre, looking down -Y, then turned to the gaze."""

from kit import *

_e = D["v"][14598:14670]
_c = (_e.min(0) + _e.max(0)) / 2
EYE = {s: np.array([s * abs(_c[0]), _c[1] + 0.0002, _c[2]]) for s in (1, -1)}
ER = float((_e.max(0) - _e.min(0))[2] / 2) * 0.995


def gaze_dir():
    """Direction from the head to the camera, in rest-pose head space."""
    target = np.array(HERO.get("camera", (-0.85, -6.2, 1.62)))
    Rh, Ph = HERO["R"]["head"], HERO["P"]["head"]
    c = Ph + Rh @ (np.array([0, -0.13, 1.6816]) - B["head"]["head"])
    g = Rh.T @ nz(target - c)
    g[2] *= 0.55
    g[0] *= 0.82
    return nz(g)


def eyeball(s, g):
    o = EYE[s]
    R = align([0, -1, 0], g)
    K = dict(bone="head", group="Eyes")
    sd = "L" if s > 0 else "R"
    irisr, dep = ER * 0.455, 0.0026
    th0 = np.arcsin(irisr / ER)

    def rings(prof, k=48):
        return loft(
            [
                np.c_[r * np.cos(a), np.full(k, -y), r * np.sin(a)]
                for r, y in prof
                for a in [np.linspace(0, 2 * np.pi, k, endpoint=False)]
            ]
        )

    t = np.linspace(np.pi - 0.02, th0 * 1.02, 26)
    v, f = rings([(ER * np.sin(x), ER * np.cos(x)) for x in t])
    v = xf(v, R, np.zeros(3)) * [1.085, 1.01, 1.0] + o + [s * 0.0004, 0, 0]
    Part(f"Eye white {sd}", v, f, "sclera", **K)
    y0 = ER * np.cos(th0)
    v, f = rings(
        [
            (irisr * 1.03, y0 + 0.0001),
            (irisr, y0 - 0.0006),
            (irisr * 0.92, y0 - 0.0012),
            (irisr * 0.60, y0 - 0.0014),
            (irisr * 0.45, y0 - 0.0013),
        ]
    )
    Part(f"Iris {sd}", xf(v, R, o), f, "iris", uv=None, **K)
    v, f = rings([(irisr * 0.455, y0 - 0.0013), (irisr * 0.38, y0 - 0.0016), (0.00005, y0 - 0.0024)])
    Part(f"Pupil {sd}", xf(v, R, o), f, "pupil", **K)
    prof = [((ER + 0.00025) * np.sin(x), (ER + 0.00025) * np.cos(x)) for x in np.linspace(1.35, th0 * 1.25, 14)]
    rc = prof[-1][0]
    yc = prof[-1][1]
    b = np.linspace(1, 0, 12)[1:]
    prof += [(rc * q + 1e-6, yc + dep * (1 - q**2) * (0.55 + 0.45 * (1 - q**2)) + 0.0004 * (1 - q)) for q in b]
    v, f = rings(prof)
    Part(f"Cornea {sd}", xf(v, R, o), f, "cornea", **K)


def build():
    g = gaze_dir()
    print("gaze (rest space)", g.round(3))
    [eyeball(s, g) for s in (1, -1)]


if __name__ == "__main__":
    build()
    pickle.dump([p.__dict__ for p in PARTS], open("parts_eyes.pkl", "wb"))
    print(len(PARTS), "parts")
