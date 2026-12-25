import {createHash} from 'node:crypto';
import {readFileSync, mkdirSync, copyFileSync, constants, readdirSync} from 'node:fs';
import {resolve, join} from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';

const here = fileURLToPath(new URL('.', import.meta.url));
const [source, output] = process.argv.slice(2);
assert(source && output, 'Usage: node stage.mjs PRIVATE_GAME_DIR NEW_RUN_DIR');
const hashes = JSON.parse(readFileSync(join(here,'inputs.json')));
for (const [name, digest] of Object.entries(hashes)) {
  const bytes = readFileSync(join(source, name));
  assert.equal(createHash('sha256').update(bytes).digest('hex'), digest, name + ' differs from the approved study');
}
const out = resolve(output);
mkdirSync(out);
mkdirSync(join(out,'game'));
copyFileSync(join(here,'project.godot.in'),join(out,'game','project.godot'));
for (const [dir, files] of [[source,Object.keys(hashes)], [join(here,'game'),readdirSync(join(here,'game'))],
  [here,['compare.cjs','encode.py','metrics.cjs']]]) {
  for (const name of files) {
    copyFileSync(join(dir,name),join(out,dir === here ? '' : 'game',name),constants.COPYFILE_EXCL);
  }
}
for (const tag of ['250-2160','500-2160','Compare']) mkdirSync(join(out,'frames'+tag));
console.log('Verified',Object.keys(hashes).length,'private inputs. Staged',out);
