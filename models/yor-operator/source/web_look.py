"""The two materials both web versions share."""

SAMPLER = [dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)]


def textures(n=5):
    return [dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=i))) for i in range(n)]


def materials(sheen=True):
    """Pictures in order: base colour, occlusion-roughness-metal, normal, hair, hair depth. `sheen` tones down the highlights."""
    out = [
        dict(
            name="Operator",
            doubleSided=True,
            pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=1)),
            occlusionTexture=dict(index=1, strength=1.0),
            normalTexture=dict(index=2, scale=0.9),
            extensions=dict(KHR_materials_specular=dict(specularFactor=0.55)),
        ),
        dict(
            name="Hair",
            doubleSided=True,
            alphaMode="MASK",
            alphaCutoff=0.38,
            pbrMetallicRoughness=dict(baseColorTexture=dict(index=3), metallicFactor=0.0, roughnessFactor=0.37),
            occlusionTexture=dict(index=4),
            extensions=dict(KHR_materials_specular=dict(specularFactor=0.42)),
        ),
    ]
    if not sheen:
        for m in out:
            del m["extensions"]
    return out
