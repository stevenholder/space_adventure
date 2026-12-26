const assert = require("node:assert/strict"),
  fs = require("fs"),
  sharp = require("sharp");
const { roads, sample, points, inverse } = require("./geography.cjs");
const plans = require("./plans.json");
const file = (n) => require("path").join(__dirname, n);
module.exports = async function verify() {
  for (const p of points) {
    const geo = inverse(p.xy);
    assert(geo.every((v, i) => Math.abs(p.geo[i] - v) < 1e-6));
  }
  const connected = new Set([4]);
  for (let pass = 0; pass < roads.length; pass++)
    for (const road of roads) {
      const ids = road.slice(1).filter(Number.isInteger);
      if (ids.some((i) => connected.has(i)))
        ids.forEach((i) => connected.add(i));
      for (let [x, y] of sample(road))
        assert(Math.hypot(x - 950, y - 920) <= 700);
    }
  assert.equal(connected.size, 14);
  for (const [key, name, g, blocks, routes] of plans) {
    for (let [type, ...l] of routes) {
      if (type === "walk") continue;
      for (let [t, u, v, b, h] of blocks) {
        if (t === "Scale") continue;
        let min = Infinity;
        for (let i = 1; i < l.length; i++)
          for (let j = 0; j <= 300; j++) {
            let [x, y] = l[i].map((q, k) => q + ((l[i - 1][k] - q) * j) / 300);
            min = Math.min(
              min,
              Math.hypot(
                Math.max(0, Math.abs(x - u) - b / 2),
                Math.max(0, Math.abs(y - v) - h / 2),
              ),
            );
          }
        assert(
          min >= (type === "spur" ? 2.5 : 4),
          name + " " + t + " lane clearance " + min,
        );
      }
    }
  }
  const sites = JSON.parse(
    fs.readFileSync(file("../locations.js"), "utf8").split("=")[1],
  );
  assert.equal(sites.length, 33);
  points.forEach((p, i) =>
    assert(
      p.geo.every((v, j) => Math.abs(v - sites[i + 19].geo[j]) < 0.01),
      p.name,
    ),
  );
  assert.deepEqual(require("./region.json").points, points);
  const webps = fs.readdirSync(__dirname).filter((n) => n.endsWith(".webp"));
  assert.equal(webps.length, 23);
  const html = fs.readFileSync(file("../Explore.html"), "utf8");
  for (const n of webps) {
    const meta = await sharp(file(n)).metadata();
    assert.equal(meta.format, "webp");
    assert(meta.width >= 1200);
    assert(html.includes('href="freehold/' + n + '"'), n);
  }
  for (const n of [
    "territory",
    "keel-plan",
    "yard-plan",
    "interiors",
    "posts",
    "villages",
    "wilds",
  ]) {
    assert(fs.existsSync(file(n + ".svg")) && webps.includes(n + ".webp"));
  }
  console.log(
    "14 connected Freehold sites, outer boundary and lane samples verified",
  );
};
