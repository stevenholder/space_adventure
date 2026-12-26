const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  path = require("node:path"),
  sharp = require("sharp");
module.exports = async function () {
  const data = require("../../../../server/data/haven/system.json");
  const def = data.places
    .flatMap((p) => p.stations || [])
    .find((p) => p.id === "space.haven-station");
  assert.deepEqual(def.half, [30, 24]);
  assert.equal(def.height, 14);
  assert.deepEqual(def.arrive, [0, -17]);
  assert.deepEqual(def.kiosks[0].at, [3.6, -12.6]);
  assert.deepEqual(def.pads, [
    [-20, 6],
    [0, 6],
    [20, 6],
    [-10, -6],
    [10, -6],
  ]);
  const ferry = data.ferries.find((f) => f.id === "station");
  assert.equal(ferry.far.pad, 1);
  assert.equal(ferry.flight, 60);
  assert.deepEqual(ferry.stand, [60, 60]);
  let file = (n) => path.join(__dirname, n);
  const html = fs.readFileSync(file("../Explore.html"), "utf8");
  const notes = fs.readFileSync(file("README.md"), "utf8");
  let images = fs.readdirSync(__dirname).filter((f) => f.endsWith(".webp"));
  assert.equal(images.length, 18);
  for (const n of images) {
    let m = await sharp(file(n)).metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1200);
    assert(html.includes('href="station/' + n + '"'), n);
    assert(notes.includes("(" + n + ")"), n);
    if (n.endsWith("-plan.webp")) {
      assert.deepEqual([m.width, m.height], [2200, 1500]);
      assert(fs.existsSync(file(n.replace(".webp", ".svg"))));
    }
  }
  console.log(
    "Haven Station verified against pad, arrival and shuttle data. 18 WebPs checked.",
  );
};
