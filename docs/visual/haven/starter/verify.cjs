const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  path = require("node:path"),
  sharp = require("sharp");
const {
  port,
  camp,
  scrap,
  en,
  resources,
  anchors,
  missions,
} = require("./survey.cjs");
const file = (n) => path.join(__dirname, n);
function checkWalk(l, blocks, label) {
  for (let i = 1; i < l.length; i++)
    for (let j = 0; j <= 200; j++) {
      let [x, z] = l[i].map((v, k) => v + ((l[i - 1][k] - v) * j) / 200);
      for (let [name, e, n, w, d, yaw = 0] of blocks) {
        let a = (yaw * Math.PI) / 180,
          dx = x - e,
          dz = z - n;
        let u = Math.cos(a) * dx + Math.sin(a) * dz,
          v = -Math.sin(a) * dx + Math.cos(a) * dz;
        let gap = Math.hypot(
          Math.max(0, Math.abs(u) - w / 2),
          Math.max(0, Math.abs(v) - d / 2),
        );
        assert(gap >= 0.3, label + " at " + [x, z] + " near " + name);
      }
    }
}
module.exports = async function () {
  const html = fs.readFileSync(file("../Explore.html"), "utf8");
  for (let [site, d] of [
    ["herd", 80],
    ["camp", 520],
    ["scrap", 420],
  ])
    assert.equal(Math.round(Math.hypot(...anchors[site])), d);
  assert.deepEqual(
    en(port.props.find((o) => o.asset === "haven.salvage")),
    [18, 0],
  );
  assert.deepEqual(
    en(port.props.find((o) => o.asset === "haven.quarry")),
    [-18, 0],
  );
  for (let [name, count, reward] of [
    ["First Scrap", 10, 180],
    ["Lost Freight", 10, 200],
    ["Pest Control", 4, 200],
    ["Silent relay", undefined, 75],
  ]) {
    let m = missions.find((m) => m.name === name);
    assert.equal(m.count, count);
    assert.equal(m.reward, reward);
  }
  let walks = require("./walks.json");
  for (let [key, num] of Object.entries({
    yard: 3,
    mine: 5,
    camp: 4,
    scrap: 4,
  })) {
    assert.equal(resources[key].length, num);
    for (let q of resources[key]) {
      const [x, y] = en(q);
      assert(
        walks[key].flat().some(([a, b]) => Math.hypot(x - a, y - b) <= 2.5),
        q.def,
      );
    }
  }
  const sizes = {
    tower: [7.8, 7.8],
    shack: [6.8, 6.8],
    mast: [1, 1],
    cover4: [3.9, 3.9],
  };
  for (let [key, site] of Object.entries({ camp, scrap })) {
    let blocks = site.layout.pieces.map((q) => [
      q.kind,
      ...en(q),
      ...sizes[q.kind],
      q.yaw,
    ]);
    for (let l of walks[key]) checkWalk(l, blocks, key);
  }
  const yard = {
    stock: [2.92, 1.4],
    hopper: [3, 2.8],
    lockups: [4.8, 2.07],
    hull: [5.65, 3.25],
    fence: [6.1, 0.15],
  };
  const boxes = port.props.flatMap((q) => {
    let name = q.asset.replace("haven.reclaim.", "");
    return yard[name] ? [[name, ...en(q), ...yard[name], q.yaw]] : [];
  });
  checkWalk(walks.yard[0], boxes, "yard");
  for (let [title, w, h, items, route] of require("./rooms.json")) {
    for (let [t, x, y, b, d] of items)
      assert(x >= b / 2 && x + b / 2 <= w && y >= d / 2 && y + d / 2 <= h, t);
    checkWalk(route, items, title);
  }
  console.log(
    "Starter missions, three surface distances, 16 resource approaches and four rooms verified",
  );
  const images = fs.readdirSync(__dirname).filter((n) => n.endsWith(".webp"));
  assert.equal(images.length, 21);
  for (let n of images) {
    let m = await sharp(file(n)).metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1200);
    assert(html.includes('href="starter/' + n + '"'), n);
    if (n.endsWith("-plan.webp")) {
      assert.deepEqual([m.width, m.height], [2200, 1500]);
      assert(fs.existsSync(file(n.replace(".webp", ".svg"))));
    }
  }
};
