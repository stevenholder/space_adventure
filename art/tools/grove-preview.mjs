// Assemble a local -artDir overlay for the grove review (#369) without touching the shipped manifest.
// node art/tools/grove-preview.mjs TREES PLANTS OUTPUT   (all outside the checkout; see art/docs/grove-preview.md)
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('../', import.meta.url));
const [trees, plants, out] = process.argv.slice(2).map(p => path.resolve(p));
assert(out, 'Usage: grove-preview.mjs TREES PLANTS OUTPUT');
const inside = path.relative(path.resolve(root, '..'), out);
assert(inside.startsWith('..') || path.isAbsolute(inside), 'Keep the review files outside the checkout');
const marker = path.join(out, '.grove-review');
assert(!fs.existsSync(out) || fs.existsSync(marker) || !fs.readdirSync(out).length, 'Use a dedicated preview directory');

const license = 'Local review only', added = [];
function model(id, file, tris, parts, maps) {
  const data = fs.readFileSync(file);
  assert.equal(data.toString('ascii', 0, 4), 'glTF', file);
  const gltf = JSON.parse(data.toString('utf8', 20, 20 + data.readUInt32LE(12)));
  const nodes = gltf.nodes.filter(n => n.mesh != null);
  for (const n of nodes) assert(!n.rotation && !n.scale && !n.matrix, file + ': a turned or scaled mesh');
  for (const part of parts) assert(nodes.some(n => n.name.includes(part)), file + ': no ' + part);
  assert.equal((gltf.images ?? []).length, maps, file + ': embedded maps');
  const count = nodes.flatMap(n => gltf.meshes[n.mesh].primitives).reduce((sum, p) => sum + gltf.accessors[p.indices].count / 3, 0);
  assert.equal(count, tris, file + ': triangles');
  added.push({ id, file, tris, pbr: true, license });
  console.log(id, tris, data.length);
}
[29999, 12000, 4000].forEach((tris, i) => model('review.grove.tree.' + i, path.join(trees, `Tree${i}.glb`), tris,
  ['Braid', 'Blades', 'Clusters', 'Branches', 'Fruit'], 0));
[8000, 3600, 1800].forEach((tris, i) => model('review.grove.plant.' + i, path.join(plants, `V3-LOD${i}.glb`), tris, [], 2));
for (const [name, w, h] of [['Bark', 2048, 2048], ['Normal', 2048, 2048], ['Leaves', 1024, 512], ['Emerald', 2000, 1600], ['Golden', 2000, 1600]]) {
  const file = path.join(trees, name + '.png'), data = fs.readFileSync(file);
  assert.equal(data.toString('ascii', 1, 4), 'PNG', file);
  assert.deepEqual([data.readUInt32BE(16), data.readUInt32BE(20)], [w, h], file + ': size');
  added.push({ id: 'review.grove.map.' + name.toLowerCase(), file, license });
}

fs.mkdirSync(path.join(out, 'server/data'), { recursive: true });
fs.writeFileSync(marker, 'Local preview\n');
fs.copyFileSync(path.resolve(root, '../server/data/items.json'), path.join(out, 'server/data/items.json'));
const manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.json')));
for (const r of manifest.assets) if (r.file) r.file = path.resolve(root, r.file);
manifest.assets.push(...added);
const dir = path.join(out, 'grove');
for (const folder of ['icons', 'sfx']) fs.cpSync(path.join(root, folder), path.join(dir, folder), { recursive: true });
fs.writeFileSync(path.join(dir, 'manifest.json'), JSON.stringify(manifest));
console.log('overlay:', dir);
