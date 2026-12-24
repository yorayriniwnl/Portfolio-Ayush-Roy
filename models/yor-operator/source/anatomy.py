"""Shape the CC0 MakeHuman/MPFB2 base mesh into the operator's body, face and skeleton."""

import gzip, json, pathlib, numpy as np

DATA = pathlib.Path(__file__).resolve().parent.parent / "anny_x/anny/data/mpfb2"
S = 0.1  # decimetres -> metres


def to_bl(v):  # MakeHuman (x right, y up, z front) -> Blender (z up, facing -Y)
    v = np.asarray(v, float)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1) * S


def load_obj():
    verts, uvs, faces, fuv, groups = [], [], [], [], []
    g = None
    for line in open(DATA / "3dobjs/base.obj"):
        if line.startswith("v "):
            verts.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("vt "):
            uvs.append([float(x) for x in line.split()[1:3]])
        elif line.startswith("g "):
            g = line.split()[1]
        elif line.startswith("f "):
            idx = [p.split("/") for p in line.split()[1:]]
            f = [int(p[0]) - 1 for p in idx]
            t = [int(p[1]) - 1 if len(p) > 1 and p[1] else 0 for p in idx]
            if len(f) == 4 and f[3] == f[0]:
                f, t = f[:3], t[:3]
            faces.append(f)
            fuv.append(t)
            groups.append(g)
    return np.array(verts), np.array(uvs), faces, fuv, groups


def target(rel):
    p = DATA / "targets" / (rel + ".target.gz")
    idx, d = [], []
    with gzip.open(p, "rt") as fh:
        for l in fh:
            if l.startswith("#") or not l.strip():
                continue
            a = l.split()
            idx.append(int(a[0]))
            d.append([float(x) for x in a[1:4]])
    return np.array(idx, int), np.array(d, float).reshape(-1, 3)


def apply(v, rel, w):
    if abs(w) < 1e-6:
        return
    i, d = target(rel)
    if len(i):
        v[i] += d * w


def split(x, lo, mid, hi):
    return {lo: 1 - 2 * x, mid: 2 * x} if x < 0.5 else {mid: 2 - 2 * x, hi: 2 * x - 1}


def build(muscle=0.62, weight=0.42, height=0.62, prop=0.85, race=None, face=None, body=None):
    v, uv, faces, fuv, groups = load_obj()
    race = race or dict(caucasian=0.5, asian=0.34, african=0.16)
    M = split(muscle, "minmuscle", "averagemuscle", "maxmuscle")
    W = split(weight, "minweight", "averageweight", "maxweight")
    for r, w in race.items():
        apply(v, f"macrodetails/{r}-male-young", w)
    for m, wm in M.items():
        for k, wk in W.items():
            if wm * wk < 1e-6:
                continue
            apply(v, f"macrodetails/universal-male-young-{m}-{k}", wm * wk)
            if height > 0.5:
                apply(v, f"macrodetails/height/male-young-{m}-{k}-maxheight", wm * wk * (2 * height - 1))
            elif height < 0.5:
                apply(v, f"macrodetails/height/male-young-{m}-{k}-minheight", wm * wk * (1 - 2 * height))
            if prop > 0.5:
                apply(v, f"macrodetails/proportions/male-young-{m}-{k}-idealproportions", wm * wk * (2 * prop - 1))
    for rel, w in (body or {}).items():
        apply(v, rel, w)
    for rel, w in (face or {}).items():
        if rel.startswith("*"):  # mirrored pair
            d, n = rel[1:].split("/")
            for s in "lr":
                apply(v, f"{d}/{s}-{n}", w)
        else:
            apply(v, rel, w)
    return v, uv, faces, fuv, groups


def skeleton(v, name="game_engine"):
    rig = (
        json.load(open(DATA / f"rigs/standard/rig.{name}.json"))["bones"]
        if "bones" in json.load(open(DATA / f"rigs/standard/rig.{name}.json"))
        else json.load(open(DATA / f"rigs/standard/rig.{name}.json"))
    )
    vg = json.load(open(DATA / "mesh_metadata/basemesh_vertex_groups.json"))

    def pt(spec):
        st = spec["strategy"]
        if st == "CUBE":
            a, b = vg[spec["cube_name"]][0]
            return v[a : b + 1].mean(0)
        if st == "MEAN":
            return v[spec["vertex_indices"]].mean(0)
        if st == "VERTEX":
            return v[spec["vertex_index"]]
        if st == "XYZ":
            return np.array([v[spec["vertex_indices"][k]][k] for k in range(3)])
        raise ValueError(st)

    bones = {
        n: dict(
            head=to_bl(pt(b["head"])),
            tail=to_bl(pt(b["tail"])),
            roll=b["roll"],
            parent=b["parent"],
            connect=b["use_connect"],
        )
        for n, b in rig.items()
    }
    # parents first
    order = []

    def visit(n):
        if n in order:
            return
        if bones[n]["parent"]:
            visit(bones[n]["parent"])
        order.append(n)

    for n in bones:
        visit(n)
    return {n: bones[n] for n in order}


def weights(nv, names, name="game_engine"):
    w = json.load(open(DATA / f"rigs/standard/weights.{name}.json"))["weights"]
    A = np.zeros((nv, len(names)), np.float32)
    for j, n in enumerate(names):
        for i, x in w.get(n, []):
            A[i, j] = x
    s = A.sum(1, keepdims=True)
    A = np.where(s > 0, A / np.maximum(s, 1e-9), 0)
    return A


FACE = {
    # lean, angular young face; narrow, slightly up-tilted eyes and a straight bridge, as in the artwork
    "head/head-oval": 0.35,
    "head/head-fat-decr": 0.45,
    "head/head-angle-in": 0.15,
    "chin/chin-width-decr": 0.35,
    "chin/chin-triangle": 0.35,
    "chin/chin-prominent-incr": 0.2,
    "*cheek/cheek-bones-incr": 0.35,
    "*cheek/cheek-volume-decr": 0.35,
    "nose/nose-width1-decr": 0.35,
    "nose/nose-width2-decr": 0.25,
    "nose/nose-point-width-decr": 0.3,
    "nose/nose-hump-decr": 0.2,
    "nose/nose-scale-horiz-decr": 0.25,
    "nose/nose-flaring-decr": 0.3,
    "forehead/forehead-temple-incr": 0.1,
    "*eyes/eye-scale-incr": 0.80,
    "*eyes/eye-corner2-up": 0.45,
    "*eyes/eye-corner1-down": 0.1,
    "*eyes/eye-height2-incr": 0.60,
    "*eyes/eye-height1-incr": 0.45,
    "*eyes/eye-height3-incr": 0.40,
    "*eyes/eye-eyefold-angle-up": 0.3,
    "*eyes/eye-eyefold-down": 0.15,
    "*eyes/eye-bag-decr": 0.5,
    "eyebrows/eyebrows-trans-down": 0.35,
    "eyebrows/eyebrows-angle-up": 0.45,
    "eyebrows/eyebrows-trans-forward": 0.15,
    "neck/neck-scale-horiz-decr": 0.1,
}
BODY = {"torso/torso-vshape-incr": 0.25, "neck/neck-scale-vert-incr": 0.2}

if __name__ == "__main__":
    v, uv, faces, fuv, groups = build(face=FACE, body=BODY)
    sk = skeleton(v)
    names = list(sk)
    A = weights(len(v), names)
    b = to_bl(v)
    # A slightly larger head carries the hair and headset better (weight-blended around the head joint).
    j = names.index("head")
    piv = sk["head"]["head"].copy()
    hw = A[:, j].copy()
    hw[14598:15328] = 1
    hw[13380:13606] = 1  # eyes, lashes, teeth, tongue follow the skull
    k = 1.055
    b = b + (b - piv) * ((k - 1) * hw)[:, None]
    sk["head"]["tail"] = piv + (sk["head"]["tail"] - piv) * k
    ground = b[:13380, 2].min()
    H = b[:13380, 2].max() - ground
    sc = 1.80 / H
    off = np.array([0, 0, -ground])
    b = (b + off) * sc
    for s in sk.values():
        s["head"] = (s["head"] + off) * sc
        s["tail"] = (s["tail"] + off) * sc
    print("height", b[:13380, 2].max(), "scale", sc)
    import pickle

    pickle.dump(dict(v=b, uv=uv, faces=faces, fuv=fuv, groups=groups, bones=sk, W=A), open("anat.pkl", "wb"))
    print(
        {
            n: np.round(s["head"], 3).tolist()
            for n, s in sk.items()
            if n
            in (
                "pelvis",
                "head",
                "neck_01",
                "upperarm_l",
                "lowerarm_l",
                "hand_l",
                "thigh_l",
                "calf_l",
                "foot_l",
                "ball_l",
            )
        }
    )
    print("unweighted body verts", (A[:13380].sum(1) == 0).sum())
