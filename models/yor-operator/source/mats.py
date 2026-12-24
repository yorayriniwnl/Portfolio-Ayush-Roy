"""Procedural materials. Patterns read the stored rest position, so they stay glued to the cloth in any pose."""

import bpy


class N:
    """Tiny node-tree builder."""

    def __init__(s, name):
        s.m = bpy.data.materials.new(name)
        s.m.use_nodes = True
        s.t = s.m.node_tree
        s.b = s.t.nodes["Principled BSDF"]
        s.out = s.t.nodes["Material Output"]
        a = s.add("ShaderNodeAttribute", attribute_name="rest")
        s.p = a.outputs["Vector"]

    def add(s, typ, **k):
        n = s.t.nodes.new(typ)
        for a, v in k.items():
            setattr(n, a, v)
        return n

    def link(s, a, b):
        s.t.links.new(a, b)
        return b

    def set(s, **k):
        for a, v in k.items():
            i = s.b.inputs[a.replace("_", " ")]
            if hasattr(v, "is_output") or isinstance(v, bpy.types.NodeSocket):
                s.link(v, i)
            else:
                i.default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 and i.type == "RGBA" else v
        return s

    def noise(s, scale, detail=3, rough=0.55, dist=0.0, vec=None, out="Fac"):
        n = s.add("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = dist
        s.link(vec or s.p, n.inputs["Vector"])
        return n.outputs[out] if out in n.outputs else n.outputs[0]

    def voro(s, scale, feature="F1", out="Distance", rand=1.0, vec=None):
        n = s.add("ShaderNodeTexVoronoi", feature=feature)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        s.link(vec or s.p, n.inputs["Vector"])
        return n.outputs[out]

    def scale(s, x, y, z):
        n = s.add("ShaderNodeVectorMath", operation="MULTIPLY")
        s.link(s.p, n.inputs[0])
        n.inputs[1].default_value = (x, y, z)
        return n.outputs[0]

    def ramp(s, f, *st, mode="LINEAR"):
        n = s.add("ShaderNodeValToRGB")
        r = n.color_ramp
        r.interpolation = mode
        while len(r.elements) < len(st):
            r.elements.new(0.5)
        for e, (p, c) in zip(r.elements, st):
            e.position = p
            e.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        s.link(f, n.inputs[0])
        return n.outputs[0]

    def math(s, op, a, b=None, clamp=False):
        n = s.add("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                s.link(v, n.inputs[i])
        return n.outputs[0]

    def mix(s, f, a, b, blend="MIX"):
        n = s.add("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        i = n.inputs
        for sock, v in ((i[0], f), (i[6], a), (i[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = (*v, 1)
            else:
                s.link(v, sock)
        return n.outputs[2]

    def bump(s, h, dist=0.001, strength=1.0, prev=None):
        n = s.add("ShaderNodeBump")
        n.inputs["Distance"].default_value = dist
        n.inputs["Strength"].default_value = strength
        s.link(h, n.inputs["Height"])
        if prev:
            s.link(prev, n.inputs["Normal"])
        return n.outputs[0]

    def layer(s, f=1.45):
        n = s.add("ShaderNodeLayerWeight")
        n.inputs["Blend"].default_value = f
        return n.outputs["Facing"]


CRIMSON, INK = (0.120, 0.0038, 0.0080), (0.0070, 0.0066, 0.0078)


def camo(n, red=0.56, grey=0.50, scale=1.0, lines=0.8):
    """Black cloth with angular crimson shards, smaller dark shards breaking them up, and thin red panel lines."""
    d = n.add("ShaderNodeVectorMath", operation="ADD")
    n.link(n.scale(1.0, 1.0, 0.62), d.inputs[0])
    w = n.add("ShaderNodeVectorMath", operation="SCALE")
    n.link(n.noise(9, 2, out="Color"), w.inputs[0])
    w.inputs[3].default_value = 0.020
    n.link(w.outputs[0], d.inputs[1])
    P = d.outputs[0]
    S1, S2 = 15 * scale, 44 * scale
    big = n.voro(S1, out="Position", vec=P)
    small = n.voro(S2, out="Position", vec=P)
    k = n.noise(5.4 * scale, 2, 0.5, vec=big)
    j = n.noise(13 * scale, 2, 0.5, vec=small)
    r = n.ramp(k, (red, 0.0), (red + 0.002, 1.0))
    chip = n.ramp(j, (0.625, 0.0), (0.627, 1.0))
    hole = n.ramp(j, (0.392, 1.0), (0.394, 0.0))
    near = n.ramp(k, (red - 0.085, 0.0), (red - 0.083, 1.0))
    r = n.math("MAXIMUM", n.math("SUBTRACT", r, hole, True), n.math("MULTIPLY", chip, near))
    g = n.ramp(n.noise(8 * scale, 2, 0.5, vec=small), (grey, 0.0), (grey + 0.002, 1.0))
    base = n.mix(g, INK, (0.0140, 0.0131, 0.0146))
    tone = n.mix(n.noise(30, 4), CRIMSON, tuple(x * 0.62 for x in CRIMSON))
    tone = n.mix(
        n.ramp(n.noise(19 * scale, 2, 0.5, vec=small), (0.53, 0.0), (0.532, 0.55)),
        tone,
        tuple(x * 0.40 for x in CRIMSON),
    )
    e = n.voro(S1, "DISTANCE_TO_EDGE", vec=P)
    l = n.math(
        "MULTIPLY",
        n.ramp(e, (0.0, 1.0), (0.0125, 1.0), (0.020, 0.0)),
        n.ramp(n.noise(6.5 * scale, 3, 0.5, vec=n.scale(1.0, 0.8, 1.2)), (0.50, 0.0), (0.57, 1.0)),
    )
    col = n.mix(n.math("MULTIPLY", l, lines), base, (0.170, 0.0062, 0.0105))
    return n.mix(r, col, tone), r


def fabric(name, col, rough=0.72, grain=1100, amt=0.00022, sheen=0.25, tint=(0.30, 0.20, 0.20), wr=0.0, ripstop=False):
    n = N(name)
    micro = n.noise(grain, 2, 0.6)
    nm = n.bump(micro, amt, 0.55)
    if wr:
        nm = n.bump(n.noise(52, 5, 0.6, 0.6, vec=n.scale(1, 1, 0.7)), wr, 0.6, nm)
    if ripstop:
        sep = n.add("ShaderNodeSeparateXYZ")
        n.link(n.p, sep.inputs[0])
        w = None
        for ax in (0, 2):
            v = n.math("ABSOLUTE", n.math("SINE", n.math("MULTIPLY", sep.outputs[ax], 3.14159 / 0.0052)))
            l = n.ramp(v, (0.0, 1.0), (0.16, 0.0))
            w = l if w is None else n.math("MAXIMUM", w, l)
        nm = n.bump(w, 0.00022, 0.45, nm)
    if callable(col):
        c, _ = col(n)
    else:
        c = n.mix(n.noise(24, 4), col, tuple(x * 0.62 for x in col))
    n.set(
        Base_Color=c,
        Roughness=n.ramp(n.noise(60, 3), (0.3, rough - 0.07), (0.7, rough + 0.06)),
        Normal=nm,
        Sheen_Weight=sheen,
        Sheen_Roughness=0.45,
        Sheen_Tint=(*tint, 1.0),
        Specular_IOR_Level=0.38,
    )
    return n.m


def leather(name, col, rough=0.40, croc=False, coat=0.10):
    n = N(name)
    v = n.voro(620, "DISTANCE_TO_EDGE")
    g = n.ramp(v, (0.0, 0.0), (0.16, 1.0))
    nm = n.bump(g, 0.00016, 0.55)
    if croc:
        c = n.voro(105, "DISTANCE_TO_EDGE", rand=0.62, vec=n.scale(1, 1, 1.35))
        nm = n.bump(n.ramp(c, (0.0, 0.0), (0.11, 0.82), (0.4, 1.0)), 0.0011, 0.9, nm)
    nm = n.bump(n.noise(75, 5, 0.62), 0.0007, 0.35, nm)
    wear = n.ramp(n.noise(46, 6, 0.68), (0.52, 0.0), (0.74, 1.0))
    c = n.mix(wear, col, tuple(min(1, x * 2.1 + 0.006) for x in col))
    n.set(
        Base_Color=c,
        Roughness=n.ramp(n.noise(120, 5, 0.65), (0.30, rough - 0.09), (0.72, rough + 0.14)),
        Normal=nm,
        Coat_Weight=coat,
        Coat_Roughness=0.28,
    )
    return n.m


def plastic(name, col, rough=0.42, coat=0.0):
    n = N(name)
    n.set(
        Base_Color=col,
        Roughness=n.ramp(n.noise(85, 5, 0.65), (0.3, rough - 0.06), (0.72, rough + 0.10)),
        Normal=n.bump(n.noise(1500, 2), 0.00010, 0.4),
        Coat_Weight=coat,
        Coat_Roughness=0.1,
    )
    return n.m


def metal(name, col, rough=0.24, scr=0.10):
    n = N(name)
    s = n.noise(160, 6, 0.7, vec=n.scale(1, 0.25, 1))
    n.set(
        Base_Color=n.mix(n.ramp(n.noise(70, 5), (0.45, 0.0), (0.75, 1.0)), col, tuple(x * 0.55 for x in col)),
        Metallic=1.0,
        Roughness=n.ramp(s, (0.35, rough), (0.68, rough + scr * 1.6)),
        Normal=n.bump(s, 0.00010, 0.30),
    )
    return n.m


def flat(name, col, rough=0.5, metallic=0.0, coat=0.0, emit=0.0):
    n = N(name)
    n.set(Base_Color=col, Roughness=rough, Metallic=metallic, Coat_Weight=coat, Coat_Roughness=0.04)
    (n.set(Emission_Color=col, Emission_Strength=emit) if emit else None)
    return n.m


def thread(name, col, rough=0.55):
    n = N(name)
    w = n.noise(2300, 2)
    n.set(
        Base_Color=n.mix(n.ramp(w, (0.35, 0.0), (0.65, 1.0)), tuple(x * 0.55 for x in col), col),
        Roughness=rough,
        Normal=n.bump(w, 0.00025, 0.8),
        Sheen_Weight=0.25,
        Sheen_Tint=(*[min(1, x * 1.5 + 0.1) for x in col], 1.0),
    )
    return n.m


def skin():
    n = N("Skin")
    sep = n.add("ShaderNodeSeparateXYZ")
    n.link(n.p, sep.inputs[0])
    base = n.mix(n.noise(32, 5, 0.6), (0.560, 0.330, 0.225), (0.480, 0.262, 0.172))
    ez = 1.6816
    # warmer, darker skin gathered around the lids
    d = None
    for s in (1, -1):
        c = n.add("ShaderNodeVectorMath", operation="DISTANCE")
        n.link(n.p, c.inputs[0])
        c.inputs[1].default_value = (s * 0.0315, -0.146, ez - 0.0015)
        d = c.outputs["Value"] if d is None else n.math("MINIMUM", d, c.outputs["Value"])
    lid = n.ramp(d, (0.0, 1.0), (0.0115, 0.95), (0.027, 0.0))
    base = n.mix(n.math("MULTIPLY", lid, 0.80), base, (0.170, 0.058, 0.044))
    pores = n.voro(1250, "F1")
    nm = n.bump(pores, 0.00012, 0.45)
    nm = n.bump(n.noise(260, 4), 0.00022, 0.35, nm)
    n.set(
        Base_Color=base,
        Roughness=n.ramp(n.noise(90, 4), (0.3, 0.40), (0.7, 0.54)),
        Normal=nm,
        Subsurface_Weight=0.22,
        Subsurface_Scale=0.0045,
        Subsurface_Radius=(1.0, 0.32, 0.18),
        Specular_IOR_Level=0.42,
    )
    return n.m


def eyes(centres, axis, er):
    """Sclera, iris and cornea. Iris detail is polar around the gaze axis."""
    out = {}
    n = N("Eye white")
    v = n.noise(420, 6, 0.72, 1.4)
    n.set(
        Base_Color=n.mix(n.ramp(v, (0.52, 0.0), (0.66, 1.0)), (0.43, 0.392, 0.366), (0.33, 0.19, 0.165)),
        Roughness=0.20,
        Subsurface_Weight=0.08,
        Subsurface_Scale=0.002,
    )
    out["sclera"] = n.m
    n = N("Iris")
    sep = n.add("ShaderNodeSeparateXYZ")
    n.link(n.p, sep.inputs[0])
    s = n.math("SIGN", sep.outputs[0])
    cn = n.add("ShaderNodeCombineXYZ")
    n.link(n.math("MULTIPLY", s, abs(centres[0])), cn.inputs[0])
    cn.inputs[1].default_value = centres[1]
    cn.inputs[2].default_value = centres[2]
    sub = n.add("ShaderNodeVectorMath", operation="SUBTRACT")
    n.link(n.p, sub.inputs[0])
    n.link(cn.outputs[0], sub.inputs[1])
    cr = n.add("ShaderNodeVectorMath", operation="CROSS_PRODUCT")
    n.link(sub.outputs[0], cr.inputs[0])
    cr.inputs[1].default_value = tuple(axis)
    ln = n.add("ShaderNodeVectorMath", operation="LENGTH")
    n.link(cr.outputs[0], ln.inputs[0])
    r = n.math("DIVIDE", ln.outputs["Value"], er * 0.455)
    nm = n.add("ShaderNodeVectorMath", operation="NORMALIZE")
    n.link(cr.outputs[0], nm.inputs[0])
    fib = n.noise(9.0, 5, 0.7, 0.3, vec=nm.outputs[0])
    col = n.ramp(
        r,
        (0.43, (0.008, 0.007, 0.007)),
        (0.56, (0.036, 0.030, 0.026)),
        (0.80, (0.024, 0.021, 0.020)),
        (0.94, (0.006, 0.006, 0.007)),
    )
    col = n.mix(n.ramp(fib, (0.38, 0.0), (0.66, 0.85)), col, (0.072, 0.062, 0.054))
    col = n.mix(n.ramp(r, (0.84, 0.0), (0.98, 1.0)), col, (0.004, 0.0025, 0.002))
    n.set(Base_Color=col, Roughness=0.9, Specular_IOR_Level=0.0, Emission_Color=col, Emission_Strength=0.05)
    out["iris"] = n.m
    out["pupil"] = flat("Pupil", (0.0008, 0.0008, 0.0008), 0.4)
    n = N("Cornea")
    g = n.add("ShaderNodeBsdfGlass")
    g.inputs["IOR"].default_value = 1.33
    g.inputs["Roughness"].default_value = 0.0
    t = n.add("ShaderNodeBsdfTransparent")
    gl = n.add("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.015
    fr = n.add("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.42
    mx = n.add("ShaderNodeMixShader")
    n.link(fr.outputs[0], mx.inputs[0])
    n.link(t.outputs[0], mx.inputs[1])
    n.link(gl.outputs[0], mx.inputs[2])
    n.link(mx.outputs[0], n.out.inputs[0])
    n.t.nodes.remove(g)
    out["cornea"] = n.m
    return out


def hair(name="Hair", melanin=1.0, red=0.16, rough=0.20, radial=0.36, var=0.10):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    h = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    h.parametrization = "MELANIN"
    for k, v in (
        ("Melanin", melanin),
        ("Melanin Redness", red),
        ("Roughness", rough),
        ("Radial Roughness", radial),
        ("Random Color", var),
        ("Random Roughness", 0.15),
        ("Coat", 0.05),
    ):
        h.inputs[k].default_value = v
    nt.links.new(h.outputs[0], o.inputs[0])
    return m


def library(eye=None):
    red = (0.42, 0.0085, 0.0160)
    L = dict(
        cloth=fabric(
            "Jacket camo cloth",
            lambda n: camo(n, 0.555, 0.50, 1.0, 0.85),
            0.54,
            1300,
            0.00018,
            0.05,
            (0.24, 0.16, 0.17),
            0.0011,
        ),
        hood=fabric(
            "Hood camo cloth",
            lambda n: camo(n, 0.550, 0.50, 1.0, 0.85),
            0.54,
            1300,
            0.00018,
            0.05,
            (0.24, 0.16, 0.17),
            0.0011,
        ),
        pants=fabric(
            "Trouser ripstop",
            lambda n: camo(n, 0.600, 0.50, 0.85, 0.75),
            0.60,
            1200,
            0.00020,
            0.05,
            (0.22, 0.18, 0.19),
            0.0011,
            True,
        ),
        shirt=fabric(
            "Shirt jersey", (0.0085, 0.0083, 0.0095), 0.78, 1500, 0.00025, 0.06, (0.25, 0.22, 0.24), wr=0.0008
        ),
        mask=fabric("Mask jersey", (0.0098, 0.0095, 0.0108), 0.72, 1600, 0.00024, 0.07, (0.26, 0.22, 0.24), wr=0.0004),
        nylon=fabric("Cordura", (0.0115, 0.0112, 0.0126), 0.68, 820, 0.00042, 0.08, (0.25, 0.23, 0.24)),
        nylon2=fabric("Cordura light", (0.0150, 0.0144, 0.0158), 0.66, 820, 0.00042, 0.08, (0.25, 0.23, 0.24)),
        webbing=fabric("Webbing", (0.0230, 0.0215, 0.0230), 0.62, 980, 0.00050, 0.18),
        velcro=fabric("Velcro", (0.0080, 0.0078, 0.0088), 0.92, 620, 0.0009, 0.5),
        patch=fabric("Patch twill", (0.0090, 0.0085, 0.0098), 0.80, 1200, 0.0003, 0.25),
        leather=leather("Leather", (0.0135, 0.0120, 0.0125), 0.36),
        leather2=leather("Strap leather", (0.0170, 0.0135, 0.0130), 0.40),
        croc=leather("Croc leather", (0.0125, 0.0110, 0.0115), 0.32, True, 0.2),
        red_leather=leather("Red leather", (0.24, 0.0060, 0.0100), 0.42),
        glove=leather("Glove leather", (0.0110, 0.0102, 0.0110), 0.34, coat=0.15),
        glove_plate=leather("Glove plate", (0.0135, 0.0125, 0.0135), 0.30, coat=0.25),
        boot=leather("Boot leather", (0.0120, 0.0105, 0.0108), 0.34, coat=0.18),
        polymer=plastic("Polymer", (0.0165, 0.0160, 0.0175), 0.36),
        soft_touch=plastic("Soft touch", (0.0190, 0.0185, 0.0200), 0.50),
        rubber=plastic("Rubber", (0.0120, 0.0118, 0.0125), 0.66),
        sole=plastic("Sole rubber", (0.0100, 0.0098, 0.0102), 0.70),
        black=plastic("Black", (0.0050, 0.0050, 0.0055), 0.5),
        black_ceramic=plastic("Black ceramic", (0.0070, 0.0070, 0.0078), 0.10, 0.6),
        steel=metal("Steel", (0.56, 0.54, 0.53), 0.22),
        steel_polished=metal("Steel polished", (0.70, 0.69, 0.68), 0.09, 0.05),
        gunmetal=metal("Gunmetal", (0.115, 0.112, 0.120), 0.28),
        chain=metal("Chain", (0.62, 0.60, 0.58), 0.17),
        zip=metal("Zip", (0.60, 0.57, 0.55), 0.25),
        red_metal=metal("Red anodised", (0.52, 0.012, 0.022), 0.22),
        red_print=flat("Red print", red, 0.42, emit=0.10),
        red_enamel=flat("Red enamel", (0.30, 0.0050, 0.0110), 0.16, 0.0, 1.0),
        red_thread=thread("Red thread", red),
        thread_red=thread("Red stitching", (0.40, 0.0085, 0.0150)),
        red_cloth=thread("Red cloth", (0.34, 0.0070, 0.0130), 0.68),
        thread_dark=thread("Dark stitching", (0.040, 0.037, 0.040)),
        thread_grey=thread("Grey stitching", (0.085, 0.080, 0.084)),
        silver_thread=thread("Silver thread", (0.52, 0.48, 0.44)),
        blue_print=thread("Navy thread", (0.0090, 0.0140, 0.0520)),
        lace=thread("Lace", (0.0230, 0.0215, 0.0225), 0.7),
        dial=flat("Dial", (0.0040, 0.0040, 0.0045), 0.35, 0.0, 0.4),
        lume=flat("Lume", (0.62, 0.58, 0.50), 0.5, emit=0.12),
    )
    L["skin"] = skin()
    n = N("Watch crystal")
    t = n.add("ShaderNodeBsdfTransparent")
    gl = n.add("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.02
    fr = n.add("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.45
    mx = n.add("ShaderNodeMixShader")
    n.link(fr.outputs[0], mx.inputs[0])
    n.link(t.outputs[0], mx.inputs[1])
    n.link(gl.outputs[0], mx.inputs[2])
    n.link(mx.outputs[0], n.out.inputs[0])
    L["crystal"] = n.m
    if eye:
        L.update(eyes(*eye))
    L["hair"] = hair()
    L["brow"] = hair("Brow and lash", 1.0, 0.10, 0.35, 0.5, 0.05)
    return L
