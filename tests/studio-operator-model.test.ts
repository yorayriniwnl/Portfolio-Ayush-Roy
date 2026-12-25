import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

type Gltf = {
  nodes: { name?: string; children?: number[]; mesh?: number }[];
  meshes: { primitives: unknown[] }[];
  skins?: unknown[];
  animations?: unknown[];
  extensionsRequired?: string[];
};

/** A .glb starts with a 12-byte header, then its JSON chunk: length, type, text. */
function readGltf(path: string): Gltf {
  const file = readFileSync(path);
  assert.equal(file.toString("latin1", 0, 4), "glTF", `${path} is not a binary glTF file`);
  return JSON.parse(file.toString("utf8", 20, 20 + file.readUInt32LE(12))) as Gltf;
}

test("the Lab's operator model matches what the scene expects of it", () => {
  const model = readGltf("public/models/yor-operator.glb");
  const scene = readFileSync("src/components/experience/YorWorldShowcaseScene.tsx", "utf8");

  // The scene turns this node a little, so the whole head has to hang from it.
  assert.match(scene, /models\.operator\.getObjectByName\("operator-head"\)/);
  const head = model.nodes.find((node) => node.name === "operator-head");
  const parts = (head?.children ?? []).map((index) => model.nodes[index]);
  assert.deepEqual(parts.map((node) => node.name).sort(), ["operator-hair", "operator-head-geometry"]);
  assert.ok(parts.every((node) => node.mesh !== undefined), "the head node must carry its meshes");

  // The scene copies the model with clone(), which does not carry a skeleton over.
  assert.equal(model.skins ?? undefined, undefined, "the Lab needs the seated model, not the rigged one");
  assert.equal(model.animations ?? undefined, undefined);

  // A plain GLTFLoader reads these two; anything else would need a decoder the site does not ship.
  assert.deepEqual([...(model.extensionsRequired ?? [])].sort(), ["EXT_texture_webp", "KHR_mesh_quantization"]);
  assert.ok(model.meshes.reduce((total, mesh) => total + mesh.primitives.length, 0) <= 4, "keep draw calls low");
});
