const assert = require("node:assert/strict");
const plan = require("./plan.json");
const fs = require("node:fs");
const sharp = require("sharp");
module.exports = async function verifyPort() {
  const files = [...plan.stops.map((s) => s[0]), "city", "field", "square"];
  assert.equal(new Set(files).size, 13);
  for (const name of files) {
    const m = await sharp("port/" + name + ".webp").metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1600);
  }
  assert.deepEqual(plan.lifts, [
    [0, 35],
    [0, 45],
    [0, 55],
    [0, 65],
  ]);
  assert.equal(plan.bays.length, 6);
  const source = "../../../" + plan.source;
  if (fs.existsSync(source)) {
    const zone = JSON.parse(fs.readFileSync(source));
    const en = ([x, y, z]) => [x === 0 ? 0 : -x, z];
    assert.deepEqual(
      plan.walls,
      zone.layout.pieces.map((p) => [en(p.from), en(p.to)]),
    );
    for (const p of [
      ...zone.props,
      ...zone.entities.filter((p) => p.type === "npc"),
    ])
      assert(
        plan.anchors.some(
          ([id, e, n]) =>
            id === (p.asset || p.def) && e === -p.pos[0] && n === p.pos[2],
        ),
      );
  }
  for (const [name, e, n, w, h] of plan.blocks) {
    for (const [kind, ...l] of plan.roads) {
      for (let j = 1; j < l.length; j++)
        for (let i = 0; i <= 500; i++) {
          const [x, y] = l[j].map((v, k) => v + ((l[j - 1][k] - v) * i) / 500);
          const d = Math.hypot(
            Math.max(0, Math.abs(x - e) - w / 2),
            Math.max(0, Math.abs(y - n) - h / 2),
          );
          assert(
            d >= (kind === "walk" ? 0.55 : 2),
            name + " at " + [e, n] + " intersects " + kind + " near " + [x, y],
          );
        }
    }
  }
  console.log(
    files.length,
    "Haven Port WebPs,",
    plan.blocks.length,
    "proposed footprints and",
    plan.walls.length,
    "wall runs",
  );
};
