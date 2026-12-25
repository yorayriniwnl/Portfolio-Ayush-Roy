"""Web version, step 2: one UV atlas. Patterned surfaces are unwrapped; small single-colour hardware uses colour swatches."""

import pickle, numpy as np, xatlas, time, collections
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

t0 = time.time()
d = pickle.load(open("web_parts.pkl", "rb"))
parts = d["parts"]
FLAT = {
    "steel",
    "steel_polished",
    "gunmetal",
    "chain",
    "zip",
    "red_metal",
    "red_print",
    "red_enamel",
    "silver_thread",
    "blue_print",
    "lume",
    "black",
    "black_ceramic",
    "dial",
    "lace",
    "crystal",
    "red_leather",
    "velcro",
    "thread_dark",
    "thread_grey",
    "thread_red",
    "red_thread",
    "sole",
    "rubber",
    "brass",
}
DENS = dict(
    Eyes=4.0,
    Head=1.6,
    Mask=1.3,
    Headset=1.35,
    Watch=1.5,
    Patch=1.6,
    Vest=1.05,
    Garments=1.0,
    Harness=1.0,
    Boots=0.80,
    Belt=0.95,
    Gauntlets=1.0,
    Gloves=1.0,
    Clothing=1.15,
)
DENS["Dog tags"] = 1.4
DENS["Trousers gear"] = 0.85
DENS["Hood trim"] = 1.0
DENS["Prop"] = 0.95
SP = dict(Trousers=0.80, Shirt=0.70)


def area(p):
    a, b, c = (p["P"][p["F"][:, k]] for k in range(3))
    return np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2


for p in parts:
    p["flat"] = p["mat"] in FLAT or (area(p) < 0.0009 and p["group"] not in ("Eyes", "Head", "Mask"))
    if p["flat"]:
        p["src"] = np.arange(len(p["P"]))
        p["T"] = p["F"]
        p["uv"] = None
idx = [i for i, p in enumerate(parts) if not p["flat"]]
SW, SL = 100, 440


def pack(tpu):
    at = xatlas.Atlas()
    for i in idx:
        p = parts[i]
        k = SP.get(p["name"], DENS.get(p["group"], 1.0))
        at.add_mesh((p["P"] * k).astype(np.float32), p["F"].astype(np.uint32))
    q = np.array([[0, 0, 0], [SW, 0, 0], [SW, SL, 0], [0, SL, 0]], np.float32) / tpu
    at.add_mesh(q, np.array([[0, 1, 2], [0, 2, 3]], np.uint32))  # reserved corner for swatches
    co = xatlas.ChartOptions()
    co.max_cost = 14.0
    co.normal_deviation_weight = 0.8
    co.roundness_weight = 0.01
    co.straightness_weight = 2.0
    co.normal_seam_weight = 1.0
    co.max_iterations = 3
    po = xatlas.PackOptions()
    po.resolution = 2048
    po.padding = 3
    po.bilinear = True
    po.rotate_charts = True
    po.texels_per_unit = tpu
    at.generate(co, po)
    if at.atlas_count != 1:
        return None
    size = (at.width, at.height, at.chart_count, at.get_utilization(0))
    return tpu, size, [at[k] for k in range(len(idx) + 1)]


need = sum(area(parts[i]) * SP.get(parts[i]["name"], DENS.get(parts[i]["group"], 1.0)) ** 2 for i in idx)
top = 10 * np.ceil(np.sqrt(0.90 * (2048**2 - SW * SL) / need) / 10)
# the densest packing that still fits one page, four tries at a time
with ProcessPoolExecutor(4, get_context("fork")) as pool:
    first = lambda tries: next((r for r in pool.map(pack, tries) if r), None)
    best = next(r for k in range(0, 16, 4) if (r := first(top - 40.0 * np.arange(k, k + 4))))
    best = first(best[0] + np.array([30.0, 20.0, 10.0])) or best
tpu, (width, height, charts, used), at = best
print(
    "atlas",
    width,
    height,
    "charts",
    charts,
    "used",
    round(used, 3),
    "texels/m",
    tpu,
    round(time.time() - t0, 1),
    "s",
)
for j, i in enumerate(idx):
    vm, ix, uv = at[j]
    p = parts[i]
    p["src"] = vm.astype(np.int64)
    p["T"] = ix.astype(np.int64)
    p["uv"] = uv.astype(np.float64)
vm, ix, uv = at[len(idx)]
box = np.r_[uv.min(0), uv.max(0)]
wide = (box[2] - box[0]) * width > (box[3] - box[1]) * height
mats_ = sorted({p["mat"] for p in parts if p["flat"]})
print("swatch box px", np.round(box * width, 1), "wide" if wide else "tall", len(mats_), "colours")
d["swatch"] = dict(box=box, wide=bool(wide), mats=mats_)
fl = [p for p in parts if p["flat"]]
un = [p for p in parts if not p["flat"]]
print(
    "swatch parts",
    len(fl),
    sum(len(p["P"]) for p in fl),
    "verts | unwrapped",
    len(un),
    sum(len(p["P"]) for p in un),
    "->",
    sum(len(p["src"]) for p in un),
    "verts, area m2",
    round(sum(area(p) for p in un), 2),
)
g = collections.Counter()
[g.update({p["group"]: len(p["src"])}) for p in parts]
print("total", sum(g.values()), dict(g.most_common(9)))
d["R"] = (width, height)
d["tpu"] = float(tpu)
pickle.dump(d, open("web_uv.pkl", "wb"))
