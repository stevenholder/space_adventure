const assert = require("node:assert/strict"),
  fs = require("fs"),
  path = require("path"),
  sharp = require("sharp");
const file = (n) => path.join(__dirname, n);
const { data, sites } = require("./network.cjs"),
  find = require("./path.js");
module.exports = async function () {
  let d = JSON.parse(
    fs
      .readFileSync(file("roads.js"), "utf8")
      .trim()
      .replace(/^const roadData = /, "")
      .replace(/;$/, ""),
  );
  assert.deepEqual(d.names, data.names);
  assert.deepEqual(
    d.edges,
    data.edges.map(({ m, ...e }) => ({ ...e, m: Math.round(m * 10) / 10 })),
  );
  assert.equal(sites.length, 33);
  for (let e of d.edges) {
    for (let id of [e.a, e.b]) {
      let [x, y] = d.panels[e.side][id];
      assert(
        x >= 70 && x <= 1710 && y >= 225 && y <= 1665,
        e.name + " outside chart",
      );
    }
  }
  for (let i = 0; i < 33; i++)
    for (let j = i + 1; j < 33; j++) {
      let r = find(d, i, j);
      assert(r && r.m > 0);
      assert(Math.abs(find(d, j, i).m - r.m) < 0.001);
      let drive = find(d, i, j, [], true);
      if (drive)
        assert(
          drive.legs.every((e) => e.kind !== "foot" && e.kind !== "boat") &&
            drive.m >= r.m - 0.001,
        );
    }
  assert(!find(d, 0, 23, [16, 17, 18], true));
  assert(
    find(d, 0, 23, [16, 17, 18]).legs.some((l) => l.name === "Cable stairs"),
  );
  assert(find(d, 0, 29).legs.some((l) => l.kind === "boat"));
  for (let r of require("./regions.json"))
    assert(
      find(d, ...r[13]).legs.some((l) => l.name === r[7]),
      r[7],
    );
  const html = fs.readFileSync(file("../Explore.html"), "utf8");
  const imgs = fs.readdirSync(__dirname).filter((n) => n.endsWith(".webp"));
  assert.equal(imgs.length, 27);
  for (let n of imgs) {
    let m = await sharp(file(n)).metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1200);
    assert(html.includes('href="wilderness/' + n + '"'), n);
    if (/(-map|-roads|biomes)\.webp$/.test(n))
      assert.deepEqual([m.width, m.height], [2400, 1800]);
  }
  console.log(
    "8 habitats, 27 wilderness WebPs, 528 location pairs and crossing closures verified",
  );
};
