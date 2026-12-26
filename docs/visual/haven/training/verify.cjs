const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  path = require("node:path"),
  sharp = require("sharp");
const { walk, skip, fixtures, targets } = require("./layout.json");
module.exports = async function () {
  const file = (n) => path.join(__dirname, n);
  const read = (n) => fs.readFileSync(file(n), "utf8");
  const html = read("../Explore.html"),
    notes = read("README.md");
  for (let [route, length] of [
    [walk, 66],
    [skip, 31],
  ]) {
    assert.deepEqual(route[0], [8, 18]);
    assert.deepEqual(route.at(-1), [39, 18]);
    let total = 0;
    for (let i = 1; i < route.length; i++) {
      let [x, z] = route[i - 1],
        [a, b] = route[i];
      assert(x === a || z === b);
      total += Math.hypot(x - a, z - b);
      for (let [name, u, v, w, d] of fixtures) {
        let dx = Math.max(
          0,
          Math.min(x, a) - u - w / 2,
          u - w / 2 - Math.max(x, a),
        );
        let dz = Math.max(
          0,
          Math.min(z, b) - v - d / 2,
          v - d / 2 - Math.max(z, b),
        );
        assert(Math.hypot(dx, dz) > 0.35, name);
      }
    }
    assert.equal(total, length);
  }
  for (let [i, [x, z]] of targets.entries())
    assert.deepEqual([x, z], [28.25 + 3.75 * i, -14.8]);
  for (let [x, z] of [walk[0], walk[1], walk[2], walk[4], walk[7], skip[1]]) {
    assert(
      html
        .replace(/\s/g, "")
        .includes(
          "left:" +
            Number(((120 + 26 * x) / 22).toFixed(3)) +
            "%;top:" +
            Number(((720 + 26 * z) / 15).toFixed(3)) +
            "%",
        ),
    );
  }
  const images = fs.readdirSync(__dirname).filter((n) => n.endsWith(".webp"));
  assert.equal(images.length, 15);
  for (let n of images) {
    let m = await sharp(file(n)).metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1200);
    assert(html.includes('href="training/' + n + '"'), n);
    assert(notes.includes("(" + n + ")"), n);
    if (n.endsWith("-plan.webp")) {
      assert.deepEqual([m.width, m.height], [2200, 1500]);
      assert(fs.existsSync(file(n.replace(".webp", ".svg"))));
    }
  }
  console.log(
    "Training station verified. 66 m training walk, 31 m shortcut, six pins and 15 WebPs.",
  );
};
