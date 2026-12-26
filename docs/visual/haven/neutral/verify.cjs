const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  path = require("node:path"),
  sharp = require("sharp");
const sites = require("./layout.cjs");
const file = (n) => path.join(__dirname, n);
function clearance([x, y], [name, e, n, w, h]) {
  return Math.hypot(
    Math.max(0, Math.abs(x - e) - w / 2),
    Math.max(0, Math.abs(y - n) - h / 2),
  );
}
function trace(line, blocks, width, label, ends = false) {
  for (let i = 1; i < line.length; i++) {
    let [x, y] = line[i - 1],
      [a, b] = line[i];
    for (let j = 0; j <= 250; j++) {
      let p = [x + ((a - x) * j) / 250, y + ((b - y) * j) / 250];
      for (let block of blocks) {
        const gap = clearance(p, block);
        if (ends && gap < width) {
          let endpoint = [line[0], line.at(-1)].some(
            (q) =>
              clearance(q, block) < 1e-5 &&
              Math.hypot(q[0] - p[0], q[1] - p[1]) <= width + 1e-5,
          );
          if (endpoint) continue;
        }
        assert(
          gap >= width - 1e-6,
          label + " / " + block[0] + " at " + p + " clearance " + gap,
        );
      }
    }
  }
}
module.exports = async function () {
  let html = fs.readFileSync(file("../Explore.html"), "utf8");
  const ids = require("../anchors.json").sites.flatMap((s, i) =>
    s.t === 4 ? [i] : [],
  );
  assert.deepEqual(
    sites.map((s) => s.id),
    ids,
  );
  for (const s of sites) {
    const section = html
      .split('<section id="nc-' + s.key + '">')[1]
      .split("</section>")[0];
    const positions = [...section.matchAll(/left: ([\d.]+)%; top: ([\d.]+)%/g)];
    assert.equal(positions.length, s.pins.length);
    s.pins.forEach(([x, y], i) => {
      assert(
        Math.abs(positions[i][1] * 24 - (840 + 10.8 * x)) < 0.01,
        s.name + " pin east",
      );
      assert(
        Math.abs(positions[i][2] * 16 - (856 - 10.8 * y)) < 0.01,
        s.name + " pin north",
      );
    });
    assert.deepEqual(s.trailPts[0], s.trailPts.at(-1));
    assert(
      s.walks.some(
        (l) => JSON.stringify(l.at(-1)) === JSON.stringify(s.trailPts[0]),
      ),
    );
    assert.equal(s.pins.length, s.notes.length);
    for (let [x, y] of s.pins)
      assert(s.blocks.some(([, e, n]) => x === e && y === n));
    for (let road of s.roads) trace(road, s.blocks, 4, s.name);
    for (let walk of s.walks) trace(walk, s.blocks, 0.35, s.name, true);
    for (let { building, w, h, route, fixtures } of s.rooms) {
      let [, cx, cy] = s.blocks.find((b) => b[0] === building);
      for (let [x, y] of route)
        assert(x >= 0 && x <= w && y >= 0 && y <= h, building);
      for (let [x, y] of [route[0], route.at(-1)]) {
        if (x !== 0 && x !== w && y !== 0 && y !== h) continue;
        let [e, n] = [x + cx - w / 2, y + cy - h / 2];
        assert(
          s.walks.some((l) =>
            l.some(([a, b]) => Math.hypot(e - a, n - b) < 0.01),
          ),
          building + " missing outside path " + [e, n],
        );
      }
      for (let [i, [t, x, y, b, d]] of fixtures.entries()) {
        assert(x >= b / 2 && x + b / 2 <= w && y >= d / 2 && y + d / 2 <= h, t);
        for (let [other, a, c, u, v] of fixtures.slice(i + 1))
          assert(
            Math.abs(a - x) >= (b + u) / 2 || Math.abs(c - y) >= (d + v) / 2,
            t + " overlaps " + other,
          );
      }
      trace(route, fixtures, 0.45, building, true);
    }
  }
  console.log(
    "Verified four neutral sites, 8 room walks, road clearances and trailheads",
  );
  let images = fs.readdirSync(__dirname).filter((n) => n.endsWith(".webp"));
  assert.equal(images.length, 27);
  for (let n of images) {
    let m = await sharp(file(n)).metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1200, n);
    assert(html.includes('href="neutral/' + n + '"'), n);
    if (fs.existsSync(file(n.replace(".webp", ".svg"))))
      assert.deepEqual([m.width, m.height], [2400, 1600]);
  }
  assert.equal(
    fs.readdirSync(__dirname).filter((n) => n.endsWith(".svg")).length,
    10,
  );
};
