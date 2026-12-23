// Run from art/ after bpy/colonist_runtime.py. Swap geometry in place so the
// skeleton, bind matrices, animation tracks and gameplay mounts stay intact.
import { readFileSync, writeFileSync } from 'node:fs'
import { writeGlbWithUris } from './import_pack.mjs'
import { NodeIO } from '@gltf-transform/core'

const io = new NodeIO()
const read = path => JSON.parse(readFileSync(path, 'utf8'))
const manifest = read('manifest.json')
const skin = [.68, .49, .37]
const hair = { waves: [.25, .098, .046], crop: [.069, .044, .032],
  sweep: [.85, .91, 1], high_bun: [.092, .042, .022], fade: [.026, .017, .014] }
const colors = { skin, boot: skin, linen: [.57, .45, .32], elastic: [.017, .026, .039],
  amber: [.94, .235, .017], binding: [.32, .25, .19] }

async function replace(asset, template, source, style) {
  const parts = read('build/' + source + '.json')
  const doc = await io.read(template)
  const root = doc.getRoot()
  const joints = root.listSkins()[0].listJoints().map(j => j.getName())
  const buffer = root.listBuffers()[0]
  const old = new Set()
  for (const mesh of root.listMeshes()) {
    for (const p of mesh.listPrimitives()) {
      for (const a of [p.getIndices(), ...p.listAttributes()]) old.add(a)
      p.dispose()
    }
  }
  for (const obj of [...old, ...root.listMaterials(), ...root.listTextures()]) obj?.dispose()

  const mats = new Map()
  const portrait = style ? null : doc.createMaterial('skin').setMetallicFactor(0)
    .setRoughnessFactor(.76).setBaseColorFactor([...skin, 1])
    .setBaseColorTexture(doc.createTexture().setMimeType('image/png').setImage(readFileSync('build/' + asset.id + '.png')))
  const acc = (type, array) => doc.createAccessor().setBuffer(buffer).setType(type).setArray(array)
  asset.tris = 0
  asset.surfaces = {}
  for (const mesh of root.listMeshes()) {
    const name = mesh.getName()
    asset.surfaces[name] = Object.keys(parts[name]).map(id => id === 'roots' ? 'hair' : id)
    for (const [id, {vertices, indices}] of Object.entries(parts[name])) {
      if (style && id === 'roots') {
        mats.set(id, mats.get('hair').clone().setAlphaMode('BLEND').setDoubleSided(false))
      }
      if (!mats.has(id)) {
        const mat = doc.createMaterial(id).setMetallicFactor(0).setRoughnessFactor(id === 'eye' ? .26 : id === 'boot' ? .74 : .72)
          .setBaseColorFactor([...(colors[id] ?? [1, 1, 1]), 1])
        if (id === 'suit') {
          mat.setBaseColorTexture(doc.createTexture().setMimeType('image/png').setImage(readFileSync('build/knit.png')))
        }
        if (style) {
          mat.setDoubleSided(style !== 'fade').setBaseColorFactor([...hair[style], 1])
          // All five rig fits use the same maps. Keep one copy in art/tex.
          asset.textures = []
          const map = suffix => {
            const name = style + suffix + '.png'
            const file = 'tex/hair-' + name
            const data = readFileSync('build/' + name)
            if (!asset.id.includes('@')) writeFileSync(file, data)
            asset.textures.push(file)
            return doc.createTexture().setMimeType('image/png').setImage(data).setURI('../' + file)
          }
          mat.setBaseColorTexture(map('')).setNormalTexture(map('-normal'))
          mat.setRoughnessFactor(style === 'fade' ? .79 : style === 'crop' ? .76 : style === 'high_bun' ? .66 : .78)
          // Waves and Sweep taper in geometry, so MSAA can cover even subpixel tips.
          const masked = style === 'crop' || style === 'high_bun'
          mat.setAlphaMode(style === 'fade' ? 'BLEND' : masked ? 'MASK' : 'OPAQUE')
        }
        mats.set(id, mat)
      }
      const ids = [], weights = []
      for (const [, , , influences] of vertices) {
        for (let i = 0; i < 4; i++) {
          const [bone, weight] = influences[i] ?? [joints[0], 0]
          const index = joints.indexOf(bone)
          if (index < 0) throw Error('Missing joint ' + bone)
          ids.push(index)
          weights.push(weight)
        }
      }
      const floats = i => new Float32Array(vertices.flatMap(v => v[i]))
      const p = doc.createPrimitive().setMaterial(mats.get(id))
        .setIndices(acc('SCALAR', new Uint16Array(indices)))
        .setAttribute('POSITION', acc('VEC3', floats(0)))
        .setAttribute('NORMAL', acc('VEC3', floats(1)))
        .setAttribute('JOINTS_0', acc('VEC4', new Uint8Array(ids)))
        .setAttribute('WEIGHTS_0', acc('VEC4', new Float32Array(weights)))
      if (name === 'head' && id === 'skin') {
        // Project the portrait on the face. Slide the rear UVs into the
        // neutral lower margin to avoid projecting the lips onto the nape.
        p.setMaterial(portrait).setAttribute('TEXCOORD_0', acc('VEC2', new Float32Array(
          vertices.flatMap(([[x, y, z]]) => [.5 + x / .256,
            Math.min(.99, (1.766 - y + Math.max(0, z + .095) * 4) / .256)]))))
      } else if (name === 'head' || style) p.setAttribute('COLOR_0', acc('VEC3', floats(2)))
      if (id === 'suit') p.setAttribute('TEXCOORD_0', acc('VEC2', new Float32Array(
        vertices.flatMap(([[x, y, z]]) => [x + z, y]))))
      if (style) p.setAttribute('TEXCOORD_0', acc('VEC2', floats(4)))
      mesh.addPrimitive(p)
      asset.tris += indices.length / 3
    }
  }
  if (asset.tris > (style ? 9000 : 15000)) throw Error(asset.id + ' exceeds budget')
  if (style) await writeGlbWithUris(doc, asset.file)
  else await io.write(asset.file, doc)
}

for (const asset of manifest.assets.filter(a => ['char.player', 'char.player.f'].includes(a.id))) {
  if (process.argv.includes('--hair-only')) continue
  asset.description = 'Colonist in a jersey undershirt and fitted briefs. Blender study reduced for the original player rig, first-person cuts and Scout fittings.'
  asset.source_url = 'tools/bpy/colonist_runtime.py'
  await replace(asset, asset.file, asset.id)
  asset.surfaces.hair = ['hair']
}
for (const style of ['fade', 'waves', 'crop', 'high_bun', 'sweep']) {
  for (const body of ['', 'char.player', 'char.player.f', 'char.ubc', 'char.ubc.f']) {
    const id = 'hair.' + style + (body && '@' + body)
    const suffix = (body && '.' + body) + '.glb'
    let asset = manifest.assets.find(a => a.id === id)
    if (!asset) {
      asset = { id, file: 'hair/' + style + suffix, license: 'CC0', author: 'Space Adventure',
        source: 'tools/bpy/colonist_runtime.py', description: 'Separate Blender groom fitted to the head joint.', pbr: true }
      manifest.assets.push(asset)
    }
    await replace(asset, 'hair/buzzed' + suffix, id, style)
  }
}
writeFileSync('manifest.json', JSON.stringify(manifest, null, 2) + '\n')
