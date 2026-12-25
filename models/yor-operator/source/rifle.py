"""The ornamental rifle that lies on the lap in the Lab scene: plain shapes, gold scrollwork, no mechanism."""

from kit import *
from seated import SCALE, rifle_frame

R, C = rifle_frame()
G = dict(bone="pelvis", group="Prop", posed=True)


def add(name, V, F, mat, **k):
    """V is in the prop's own axes and scene units: x along the barrel, -y towards the camera, z up."""
    Part(name, np.asarray(V, float) / SCALE @ R.T + C, F, mat, **G, **k)


def block(name, pos, size, mat="polymer", r=0.008, taper=0.0, k=3):
    """Box with rounded edges; taper slims the far end."""
    sx, sy, sz = size
    r = min(r, sy * 0.45, sz * 0.45, sx * 0.45)
    a = np.linspace(0, np.pi / 2, k + 1)
    xs = np.r_[-sx / 2 + r - r * np.cos(a), sx / 2 - r + r * np.sin(a)]
    inset = np.r_[r - r * np.sin(a), r - r * np.cos(a)]
    rings = []
    for x, d in zip(xs, inset):
        s = 1 - taper * (x / sx + 0.5)
        q = rrect(sy * s - 2 * d, sz * s - 2 * d, max(r - d, 0.0004), 3)
        rings.append(np.c_[np.full(len(q), x), q] + pos)
    V, F = loft(rings, cap0=True, cap1=True)
    add(name, V, F, mat)


def rod(name, pts, r, mat="gunmetal", k=16, scale=None, up=(0, 0, 1)):
    V, F = tubep(np.array(pts, float), r, k, up=up, scale=scale)
    add(name, V, F, mat)


def scroll(cx, cz, side, s=1.0, flip=1):
    """One curl of the gold inlay with its stem and two leaves, a hair proud of the surface."""
    y = side * 0.0425
    a = np.linspace(0, 2.7 * np.pi, 40)
    r = (0.004 + 0.036 * (a / a[-1]) ** 1.15) * s
    curl = np.c_[cx + flip * np.cos(a) * r, np.full(40, y), cz + np.sin(a) * r]
    rod("Gold scroll", curl, 0.0019, "brass", 6, np.interp(a, [0, a[-1] * 0.15, a[-1]], [1.5, 1.0, 0.55]), (0, side, 0))
    stem = spline(
        [
            (cx - flip * 0.055 * s, y, cz - 0.040 * s),
            (cx - flip * 0.030 * s, y, cz - 0.045 * s),
            (cx + flip * 0.020 * s, y, cz - 0.040 * s),
            (cx + flip * 0.052 * s, y, cz - 0.012 * s),
            (cx + flip * 0.066 * s, y, cz + 0.022 * s),
        ],
        22,
    )
    rod(
        "Gold stem",
        stem,
        0.0017,
        "brass",
        6,
        np.interp(np.linspace(0, 1, 22), [0, 0.5, 1], [0.4, 1.0, 0.4]),
        (0, side, 0),
    )
    for x, z, ang in ((-0.034, -0.030, 2.3), (0.047, 0.004, 1.0)):
        t = np.linspace(0, 1, 9)
        d = np.array([flip * np.cos(ang), 0, np.sin(ang)])
        p = np.array([cx + flip * x * s, y, cz + z * s]) + d * (t[:, None] - 0.5) * 0.024 * s
        rod("Gold leaf", p, 0.0036 * s, "brass", 6, 0.12 + 0.88 * np.sin(np.pi * t) ** 0.8, (0, side, 0))


def build():
    block("Receiver", (0, 0, 0), (0.40, 0.082, 0.118), r=0.012)
    block("Foregrip", (0.37, 0, 0.012), (0.34, 0.068, 0.10), r=0.011, taper=0.10)
    block("Stock", (-0.36, 0, 0.015), (0.28, 0.065, 0.133), r=0.013)
    block("Shoulder pad", (-0.51, 0, 0.013), (0.035, 0.080, 0.176), "rubber", r=0.009)
    block("Pistol grip", (-0.103, 0, -0.118), (0.063, 0.055, 0.146), "rubber", r=0.014)
    block("Magazine", (0.085, 0, -0.150), (0.112, 0.062, 0.206), r=0.012)
    block("Magazine base", (0.088, 0, -0.248), (0.120, 0.068, 0.030), "gunmetal", r=0.006)
    block("Top rail", (0.15, 0, 0.072), (0.69, 0.050, 0.020), "gunmetal", r=0.003)
    for j in range(17):
        block("Rail tooth", (-0.178 + j * 0.0415, 0, 0.0895), (0.021, 0.064, 0.015), "gunmetal", r=0.0025, k=1)
    rod("Barrel", [(0.52, 0, 0.026), (0.60, 0, 0.026), (0.72, 0, 0.026), (0.84, 0, 0.026)], 0.0185, k=20)
    rod("Barrel ring", [(0.545, 0, 0.026), (0.565, 0, 0.026)], 0.026, k=20)
    rod(
        "Muzzle",
        [(0.825, 0, 0.026), (0.832, 0, 0.026), (0.893, 0, 0.026), (0.900, 0, 0.026)],
        0.0275,
        k=20,
        scale=[0.86, 1, 1, 0.86],
    )
    rod("Muzzle bore", [(0.8995, 0, 0.026), (0.9008, 0, 0.026)], 0.0125, "black", 16)
    for x in (0.846, 0.864, 0.882):
        rod("Muzzle groove", [(x - 0.0025, 0, 0.026), (x + 0.0025, 0, 0.026)], 0.0279, "black", 20)
    for side in (-1, 1):
        for j in range(5):
            block(
                "Foregrip slot",
                (0.265 + j * 0.052, side * 0.0325, -0.026),
                (0.030, 0.0042, 0.016),
                "rubber",
                r=0.002,
                k=1,
            )
        for j in range(5):
            block(
                "Magazine rib",
                (0.047 + j * 0.019, side * 0.0312, -0.146),
                (0.0055, 0.0040, 0.150),
                "brass",
                r=0.0014,
                k=1,
            )
        for x, z in (
            (-0.178, 0.040),
            (-0.178, -0.040),
            (0.178, 0.040),
            (0.178, -0.040),
            (0.02, 0.046),
            (-0.245, 0.060),
            (-0.475, -0.036),
            (0.225, 0.042),
            (0.525, 0.036),
        ):
            t = 0.0415 if abs(x) < 0.2 else 0.033
            V, F = dome(0.0062, 0.0030, 12)
            V = V[:, [0, 2, 1]] * [1, side, 1] + [x, side * t, z]
            add("Pin", V, [f[::-1] for f in F] if side > 0 else F, "steel")
        for cx, cz, s, fl in ((-0.105, 0.004, 0.98, 1), (0.055, 0.004, 0.98, -1)):
            scroll(cx, cz, side, s, fl)
        for cx, cz, s, fl in ((-0.425, 0.014, 1.12, 1), (-0.300, 0.014, 1.12, -1)):
            _side(cx, cz, side, s, fl, 0.0325)
        for cx, cz, s, fl in ((0.285, 0.022, 0.62, 1), (0.375, 0.022, 0.62, 1), (0.465, 0.022, 0.62, 1)):
            _side(cx, cz, side, s, fl, 0.0330)
    block("Counter", (0.150, -0.0425, 0.012), (0.074, 0.008, 0.034), "rubber", r=0.003, k=1)
    t = S2.text("06453")
    b = t.bounds
    k = 0.0200 / (b[3] - b[1])
    X, T = S2.solid(t, 0.004 / k, 0.0010 / k, 0.0)
    X = np.c_[(X[:, 0] - (b[0] + b[2]) / 2) * k, X[:, 2] * k, (X[:, 1] - (b[1] + b[3]) / 2) * k]
    add("Counter digits", X * [1, -1, 1] + [0.150, -0.0466, 0.012], T, "red_print", smooth=False)


def _side(cx, cz, side, s, fl, half):
    """A scroll on one of the slimmer parts: same art, moved to that part's own side face."""
    n = len(PARTS)
    scroll(cx, cz, side, s, fl)
    shift = R @ np.array([0, side * (half - 0.0425) / SCALE, 0])
    for p in PARTS[n:]:
        p.P = p.P + shift
        p.V = unskin(p.P, p.W if p.W is not None else np.eye(len(names))[np.full(len(p.V), I[p.bone])], HERO["M"])


if __name__ == "__main__":
    build()
    pickle.dump([p.__dict__ for p in PARTS], open("parts_rifle.pkl", "wb"))
    print(len(PARTS), "parts", sum(len(p.V) for p in PARTS), "verts")
