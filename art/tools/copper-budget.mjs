// Compare the four isolated -copperBudget runs. Requires no private models.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';

const dir = process.argv[2];
assert(dir, 'Usage: node art/tools/copper-budget.mjs OUTPUT/original');
const report = [];
for (const density of ['single', 'dense']) {
  let reference;
  for (const mode of ['baseline', 'candidate']) {
    const name = mode + '-' + density;
    const lines = readFileSync(join(dir, name + '.csv'), 'utf8').trim().split(/\r?\n/);
    assert.equal(lines.shift(), 'frame,distance,near,mid,far,interval_us,gpu_ms,draws,primitives,texture_bytes,buffer_bytes');
    assert.equal(lines.length, 480, name);
    const rows = lines.map((line, i) => {
      const r = line.split(',').map(Number);
      assert(r.length === 11 && r.every(Number.isFinite), name + ' invalid sample ' + i);
      assert.equal(r[0], i);
      assert.equal(r[2] + r[3] + r[4], density === 'single' ? 1 : 49);
      assert(r[5] > 0 && r[7] > 0 && r[8] > 0, name + ' requires a rendered run');
      return r;
    });
    const path = rows.map(r => r.slice(0, 5));
    reference ??= path;
    assert.deepEqual(path, reference, 'camera or distance bins differ');
    for (const k of [2, 3, 4]) assert(rows.some(r => r[k] > 0), 'missing distance bin');
    const mean = k => rows.reduce((sum, r) => sum + r[k], 0) / rows.length;
    const peakMiB = k => +(Math.max(...rows.map(r => r[k])) / 1048576).toFixed(2);
    const p95 = rows.map(r => r[5]).sort((a,b) => a-b)[455];
    report.push({name, frameMs: mean(5)/1000, p95Ms: p95/1000, gpuMs: mean(6) || null,
      draws: mean(7), primitives: mean(8), textureMiB: peakMiB(9), bufferMiB: peakMiB(10)});
  }
}
console.log(JSON.stringify(report, null, 2));
