# YOR operator

A rigged 3D character of the masked "YA" operator from the portfolio artwork, built in Blender. The standing figure is in this folder. The same character, sitting down, is in the site's [Lab scene](#in-the-lab-scene).

![Portrait of the operator, one hand on the headphones](renders/portrait.webp)

| File | What it is |
| --- | --- |
| `yor-operator.glb` | Web version, 2.6 MB: 68,618 triangles, 53 joints, a 4-second breathing loop called `Idle` |
| `renders/` | Five stills rendered from the Blender file, and one picture of the Lab scene |
| [`public/models/yor-operator.glb`](../../public/models/yor-operator.glb) | The seated version for the Lab, 2.3 MB: 80,347 triangles in three meshes, no skeleton |
| `source/` | The scripts that build everything, and `build.sh`, which runs them in order |

The Blender file, `yor-operator.blend`, is 30 MB, so it is not in git. `source/build.sh` makes it.

## The Blender file

Open it with Blender 5.3 or newer. It holds the figure at real scale (1.78 m to the top of the head), the studio light and three cameras.

- **Pose it:** select `YOR Rig`, switch to Pose Mode and rotate the bones. The rig includes the fingers.
- **Play it:** press Space. The actions are `YOR Idle`, `YOR Hero pose`, `YOR Relaxed pose` and `YOR Turntable`.
- **Render it:** press F12. The compositor adds the glow and vignette.
- **Speed it up:** hide the `Hair` and `Stitching` collections while posing.

## On the web

The `.glb` in this folder loads with the plain three.js `GLTFLoader`. It needs no Draco or Meshopt decoder. To serve it from the site, copy it into `public/models` under a name of its own; the `yor-operator.glb` there is the seated version.

```js
const gltf = await new GLTFLoader().loadAsync("/models/yor-operator-standing.glb");
scene.add(gltf.scene);

const mixer = new THREE.AnimationMixer(gltf.scene);
mixer.clipAction(gltf.animations[0]).play();
```

## In the Lab scene

The `/lab` page loads the seated version. It has the same body, gear and hair, in its own pose and with its own draped clothes.

![The operator sitting in the Lab's red-lit study beside the husky](renders/lab.webp)

- **It is a still model.** The scene turns the `operator-head` node and stretches the whole figure, both very slightly, so it seems to breathe. A test checks that the model keeps the node names the scene needs.
- **It has an open back.** Surfaces that the Lab's camera and lights can never reach are left out, so the detail goes where it shows. If you widen the limits in `studio-camera.ts`, change `stage()` in `source/seated.py` to match and rebuild.
- **It fits the file limit.** `scripts/check-asset-budget.mjs` allows 2.5 MiB for this file.

## Rebuild it

You need Python 3.13, `unzip` and about 2 GB of disk. Blender itself comes from the `bpy` package.

```bash
models/yor-operator/source/build.sh
```

The result lands in `artifacts/yor-operator/final`, which git ignores. A build takes about 10 minutes on four cores, plus the first download.

Expect the same figure, not a byte-identical file. The folds in the clothing settle a few millimetres differently from the version in this folder, and the hood ends, shirt and zip come out a little neater, because those steps were improved after it was made.

To rebuild the seated version, which takes about 10 minutes, and put it in the Lab:

```bash
models/yor-operator/source/build.sh --lab
cp artifacts/yor-operator/final/yor-operator-seated.glb public/models/yor-operator.glb
```

To render a still from the finished file:

```bash
cd artifacts/yor-operator/work && ../venv/bin/python render_blend.py ../final/yor-operator.blend "Cam Portrait" 1200 1500 160 "$PWD/../out/portrait.png"
```

| Scripts | Job |
| --- | --- |
| `anatomy.py`, `hero.py`, `pose.py` | Body, face, skeleton and poses |
| `seated.py`, `rifle.py`, `lab_glb.py` | The Lab version: its pose, the ornamental rifle on its lap, and its `.glb` |
| `body.py`, `garments.py`, `hood.py`, `hood_fix.py`, `sleeve.py` | Clothing, draped by cloth simulation |
| `head_gear.py`, `gear_*.py`, `trims.py`, `shapes2d.py`, `kit.py` | Mask, headset, vest, straps, gloves, boots and emblems |
| `face.py`, `hair.py` | Eyes, and 51,260 strands of hair, brows and lashes |
| `mats.py`, `assemble.py`, `build_blend.py` | Materials, studio light, and the `.blend` itself |
| `check_blend.py`, `render_blend.py` | Checks and renders of the saved file |
| `web_*.py`, `gltf.py` | The web versions: simplify, unwrap, bake, write the `.glb` |

## Credits

Body proportions and the skeleton start from the [MakeHuman](http://www.makehumancommunity.org/) base mesh (CC0). The clothing, gear, emblems, hair and materials were made for this model.
