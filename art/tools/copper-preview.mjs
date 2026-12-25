// Assemble local -artDir overlays without touching the shipped manifest.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('../', import.meta.url));
const out = path.resolve(process.argv[2]);
const marker = path.join(out,'.copper-review');
assert(fs.existsSync(marker) || !['server','original','lod0','lod1','lod2'].some(f=>fs.existsSync(path.join(out,f))),
  'Use a dedicated preview directory');
const rig = process.argv.includes('--rig');
const extras = rig ? [['review.rivet','RivetSolo'], ['review.rig','RivetRig'],
  ...[0,1,2].map(i=>['review.spent.'+i,'spent-'+i])] : [];
for (const [,name] of extras) assert(fs.existsSync(path.join(out,name+'.glb')), 'Missing '+name+'.glb');
fs.writeFileSync(marker,'Local preview\n');
fs.mkdirSync(path.join(out,'server/data'),{recursive:true});
fs.copyFileSync(path.resolve(root,'../server/data/items.json'),path.join(out,'server/data/items.json'));
const manifest = JSON.parse(fs.readFileSync(path.join(root,'manifest.json')));
const id = 'prop.node.ore.copper';
const row = manifest.assets.find(r => r.id === id);
assert(row.pbr && row.surfaces.ore.includes('Rocks'));
let sharedMaps;
const candidates = [5000,2500,1000].map((tris,i)=>{
  const file = path.join(out,'copper-'+i+'.glb');
  const data = fs.readFileSync(file);
  assert.equal(data.toString('ascii',0,4),'glTF');
  const gltf = JSON.parse(data.toString('utf8',20,20+data.readUInt32LE(12)));
  const mesh = gltf.meshes[gltf.nodes.find(n=>n.name==='ore').mesh];
  assert.equal(mesh.primitives.length,1);
  const prim = mesh.primitives[0];
  const mat = gltf.materials[prim.material];
  assert.equal(mat.name,'Rocks');
  assert(mat.pbrMetallicRoughness.baseColorTexture && mat.pbrMetallicRoughness.metallicRoughnessTexture);
  assert(!mat.normalTexture && gltf.images.every(im=>im.bufferView!=null));
  // The review client imports only the first tier's images. Reject a
  // mismatched set before it can silently paint another LOD incorrectly.
  const maps = [mat.pbrMetallicRoughness.baseColorTexture, mat.pbrMetallicRoughness.metallicRoughnessTexture].map(ref => {
    const image = gltf.images[gltf.textures[ref.index].source];
    const view = gltf.bufferViews[image.bufferView];
    const start = 28 + data.readUInt32LE(12) + (view.byteOffset ?? 0);
    assert.equal(view.buffer, 0);
    assert(view.byteLength > 0 && start + view.byteLength <= data.length);
    return data.subarray(start, start + view.byteLength);
  });
  sharedMaps ??= maps;
  assert(maps.every((bytes, j) => bytes.equals(sharedMaps[j])), "Copper LOD texture mismatch");
  assert.equal(gltf.accessors[prim.indices].count,3*tris);
  const {min,max} = gltf.accessors[prim.attributes.POSITION];
  assert(Math.abs(min[1])<0.001);
  [1.226,.95,1.181].forEach((size,j)=>assert(Math.abs(max[j]-min[j]-size)<.001));
  console.log(i,tris,data.length,min,max);
  return {id,file,tris,pbr:true,surfaces:row.surfaces,license:'Local review only',source:'Clean/Copper-Review.blend'};
});
for (const r of manifest.assets) if (r.file) r.file=path.resolve(root,r.file);
const held = path.join(out,'Rivet.glb');
if (rig || process.argv.includes('--field')) {
  for (const [id,name] of extras)
    manifest.assets.push({id,file:path.join(out,name+'.glb'),pbr:true,license:'Local review only'});
  assert(fs.existsSync(held),'Provide a review-only Rivet.glb with grip and muzzle sockets');
  Object.assign(manifest.assets.find(r=>r.id==='tool.drill'),
    {file:held,pbr:true,license:'Local review only',source:'Rivet Works V3 preview'});
}
if (rig || process.argv.includes('--field') || process.argv.includes('--budget')) {
  candidates.forEach((r,i)=>manifest.assets.push({...r,id:'review.copper.'+i}));
}
for (const [i,model] of [row,...candidates].entries()) {
  const dir = path.join(out,i?'lod'+(i-1):'original');
  fs.mkdirSync(dir,{recursive:true});
  for (const folder of ['icons','sfx'])
    fs.cpSync(path.join(root,folder),path.join(dir,folder),{recursive:true});
  fs.writeFileSync(path.join(dir,'manifest.json'),JSON.stringify({...manifest,assets:manifest.assets.map(r=>r===row?model:r)}));
}
