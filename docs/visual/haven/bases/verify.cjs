const assert = require("node:assert/strict");
const fs = require("node:fs");
const sharp = require("sharp");
const path = require("node:path");
const file = (n) => path.join(__dirname, n);
module.exports = async function verify() {
  const images = [];
  const views = JSON.parse(
    fs.readFileSync(file("views.js"), "utf8").split(" = ")[1],
  );
  for (const v of views) {
    const d = require("./" + v.id + ".json"),
      [x, y, k] = v.layout;
    assert.deepEqual(d.stops, v.stops);
    const zone = file("../../../../server/data/haven/zones/" + d.id + ".json");
    if (fs.existsSync(zone)) {
      const r = JSON.parse(fs.readFileSync(zone));
      assert.deepEqual(r.origin_dir, d.origin);
      for (const stop of d.stops) {
        const p = r.props.filter(
          (p) => p.asset.split(".").pop() === stop.asset,
        )[stop.index].pos;
        assert(p[0] === -stop.en[0] && p[2] === stop.en[1]);
      }
    }
    assert.equal(d.stops.length, 6);
    for (const stop of d.stops) {
      const u = x + stop.en[0] * k,
        w = y - stop.en[1] * k;
      assert(u > 63 && u < 1527 && w > 139 && w < 1513);
      images.push(stop.file);
    }
    for (const suffix of ["rooms", "area", "site"]) {
      let stem = d.id + "-" + suffix;
      assert(fs.existsSync(file(stem + ".svg")));
      images.push(stem);
    }
    const rooms = require("./rooms.json")[v.id];
    assert.equal(rooms.length, 4);
    for (const [name, width, height, , items, walk] of rooms) {
      for (const [t, u, w, b, h] of items) {
        assert(
          u >= b / 2 && u + b / 2 <= width && w >= h / 2 && w + h / 2 <= height,
          name + " " + t,
        );
        for (let j = 1; j < walk.length; j++) {
          const [a, b0] = walk[j - 1],
            [c, d0] = walk[j];
          const dx = Math.max(
            0,
            Math.min(a, c) - u - b / 2,
            u - b / 2 - Math.max(a, c),
          );
          const dy = Math.max(
            0,
            Math.min(b0, d0) - w - h / 2,
            w - h / 2 - Math.max(b0, d0),
          );
          assert(dx > 0 || dy > 0, name + " walk crosses " + t);
        }
      }
    }
  }
  assert.equal(images.length, 27);
  assert.deepEqual(
    images.map((n) => n + ".webp").sort(),
    fs
      .readdirSync(__dirname)
      .filter((f) => f.endsWith(".webp"))
      .sort(),
  );
  for (const name of images) {
    const m = await sharp(file(name + ".webp")).metadata();
    assert(m.width >= 1500 && m.format === "webp");
  }
  console.log("Three bases, 18 pins, 12 workspace paths and 27 WebPs verified");
};
