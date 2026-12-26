const assert = require("node:assert/strict");
const fs = require("node:fs");
const sharp = require("sharp");
async function check() {
  const photos = ["Planet"];
  for (const key of ["iron", "narrows"]) {
    const d = require("./" + key + ".json");
    assert.deepEqual(d.nodes[3].en, [0, 0]);
    assert.equal(d.roads.at(-1)[3][key === "iron" ? 0 : 1], d.span / 2);
    photos.push(...d.art);
    for (const suffix of ["district", "sites", "works"]) {
      const stem = key + "-" + suffix;
      photos.push(stem);
      assert(fs.existsSync(stem + ".svg"));
    }
    for (const [i, [structures, roads]] of d.compounds.entries()) {
      let min = Infinity;
      for (const l of roads)
        for (let j = 1; j < l.length; j++)
          for (let f = 0; f <= 500; f++) {
            const [x, y] = l[j].map(
              (v, k) => v + ((l[j - 1][k] - v) * f) / 500,
            );
            for (const [, u, v, b, h] of structures) {
              min = Math.min(
                min,
                Math.hypot(
                  Math.max(0, Math.abs(x - u) - b / 2),
                  Math.max(0, Math.abs(y - v) - h / 2),
                ) - 4,
              );
            }
          }
      console.log(d.nodes[[0, 1, 2, 4][i]].name, min.toFixed(2), "m clearance");
      assert(min >= 0);
    }
  }
  for (const n of photos) {
    const m = await sharp(n + ".webp").metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1200);
  }
  console.log(photos.length, "WebP sheets and paintings");
}
check();
