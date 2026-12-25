"""A small .glb writer: one binary buffer, quantised vertex data (KHR_mesh_quantization) and WebP pictures."""

import json, struct
import numpy as np

nzr = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


class Glb:
    def __init__(s):
        s.bin, s.views, s.acc = bytearray(), [], []

    def view(s, b, target=None, stride=None):
        while len(s.bin) % 4:
            s.bin.append(0)
        v = dict(buffer=0, byteOffset=len(s.bin), byteLength=len(b))
        (v.update(target=target) if target else None)
        (v.update(byteStride=stride) if stride else None)
        s.bin.extend(b)
        s.views.append(v)
        return len(s.views) - 1

    def accessor(s, a, ct, typ, norm=False, target=None, pad=None, mm=False):
        a = np.asarray(a)
        st = None
        raw = a
        if pad:
            raw = np.zeros((len(a), pad), a.dtype)
            raw[:, : a.shape[1]] = a
            st = raw.itemsize * pad
        x = dict(bufferView=s.view(raw.tobytes(), target, st), componentType=ct, count=len(a), type=typ)
        (x.update(normalized=True) if norm else None)
        (
            x.update(
                min=a.min(0).tolist() if a.ndim > 1 else [float(a.min())],
                max=a.max(0).tolist() if a.ndim > 1 else [float(a.max())],
            )
            if mm
            else None
        )
        s.acc.append(x)
        return len(s.acc) - 1

    def prim(s, X, N, uv, F, mat, extra=None):
        """One mesh -> its primitive, plus the centre and the scale that undo the quantisation."""
        assert len(X) < 65536
        lo, hi = X.min(0), X.max(0)
        c = (lo + hi) / 2
        k = float((hi - lo).max() / 2 * 1.0001)
        q = np.round((X - c) / k * 32767).astype(np.int16)
        at = dict(
            POSITION=s.accessor(q, 5122, "VEC3", True, 34962, 4, True),
            NORMAL=s.accessor(np.round(nzr(N) * 127).astype(np.int8), 5120, "VEC3", True, 34962, 4),
            TEXCOORD_0=s.accessor(np.round(np.clip(uv, 0, 1) * 65535).astype(np.uint16), 5123, "VEC2", True, 34962),
        )
        at.update(extra or {})
        i = s.accessor(F.ravel().astype(np.uint16), 5123, "SCALAR", target=34963)
        return dict(attributes=at, indices=i, material=mat), c, k

    def image(s, b, name):
        return dict(bufferView=s.view(b), mimeType="image/webp", name=name)

    def save(s, path, **J):
        while len(s.bin) % 4:
            s.bin.append(0)
        J = dict(
            dict(
                asset=dict(
                    version="2.0",
                    generator="YOR operator build scripts",
                    copyright="YOR operator character. Body proportions based on the MakeHuman base mesh (CC0).",
                )
            ),
            **J,
        )
        J.update(accessors=s.acc, bufferViews=s.views, buffers=[dict(byteLength=len(s.bin))])
        js = json.dumps(J, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(s.bin)))
            f.write(
                struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(s.bin), b"BIN\0") + bytes(s.bin)
            )
