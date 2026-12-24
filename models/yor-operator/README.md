# YOR operator

A rigged 3D character of the masked "YA" operator from the portfolio artwork, built in Blender.

![Portrait of the operator, one hand on the headphones](renders/portrait.webp)

| File | What it is |
| --- | --- |
| `yor-operator.glb` | Web version, 2.6 MB: 68,618 triangles, 53 joints, a 4-second breathing loop called `Idle` |
| `renders/` | Five stills rendered from the Blender file |
| `source/` | The scripts that build everything, and `build.sh`, which runs them in order |

The Blender file, `yor-operator.blend`, is 30 MB, so it is not in git. `source/build.sh` makes it.

## The Blender file

Open it with Blender 5.3 or newer. It holds the figure at real scale (1.78 m to the top of the head), the studio light and three cameras.

- **Pose it:** select `YOR Rig`, switch to Pose Mode and rotate the bones. The rig includes the fingers.
- **Play it:** press Space. The actions are `YOR Idle`, `YOR Hero pose`, `YOR Relaxed pose` and `YOR Turntable`.
- **Render it:** press F12. The compositor adds the glow and vignette.
- **Speed it up:** hide the `Hair` and `Stitching` collections while posing.

## On the web

The `.glb` loads with the plain three.js `GLTFLoader`. It needs no Draco or Meshopt decoder.

```js
const gltf = await new GLTFLoader().loadAsync("/models/yor-operator.glb");
scene.add(gltf.scene);

const mixer = new THREE.AnimationMixer(gltf.scene);
mixer.clipAction(gltf.animations[0]).play();
```

The site does not use this model yet. The Lab scene expects a seated operator with a node named `operator-head`; this figure stands, and its head joint is named `head`. The file fits the 2.5 MiB limit that `scripts/check-asset-budget.mjs` sets for `public/models/yor-operator.glb`.

## Rebuild it

You need Python 3.13, `unzip` and about 2 GB of disk. Blender itself comes from the `bpy` package.

```bash
models/yor-operator/source/build.sh
```

The result lands in `artifacts/yor-operator/final`, which git ignores. A build takes about 10 minutes on four cores, plus the first download.

Expect the same figure, not a byte-identical file. The folds in the clothing settle a few millimetres differently from the version in this folder, because its clothes were draped before the last small changes to the body.

To render a still from the finished file:

```bash
cd artifacts/yor-operator/work && ../venv/bin/python render_blend.py ../final/yor-operator.blend "Cam Portrait" 1200 1500 160 "$PWD/../out/portrait.png"
```

| Scripts | Job |
| --- | --- |
| `anatomy.py`, `hero.py`, `pose.py` | Body, face, skeleton and poses |
| `body.py`, `garments.py`, `hood.py`, `hood_fix.py`, `sleeve.py` | Clothing, draped by cloth simulation |
| `head_gear.py`, `gear_*.py`, `trims.py`, `shapes2d.py`, `kit.py` | Mask, headset, vest, straps, gloves, boots and emblems |
| `face.py`, `hair.py` | Eyes, and 51,260 strands of hair, brows and lashes |
| `mats.py`, `assemble.py`, `build_blend.py` | Materials, studio light, and the `.blend` itself |
| `check_blend.py`, `render_blend.py` | Checks and renders of the saved file |
| `web_*.py` | The web version: simplify, unwrap, bake, write the `.glb` |

## Credits

Body proportions and the skeleton start from the [MakeHuman](http://www.makehumancommunity.org/) base mesh (CC0). The clothing, gear, emblems, hair and materials were made for this model.
