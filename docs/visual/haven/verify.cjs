const assert = require("node:assert/strict");
const fs = require("node:fs");
const sharp = require("sharp");
function clearance(name, structures, roads) {
  let min = Infinity;
  for (const l of roads)
    for (let j = 1; j < l.length; j++)
      for (let f = 0; f <= 500; f++) {
        const [x, y] = l[j].map((v, k) => v + ((l[j - 1][k] - v) * f) / 500);
        for (const [label, u, v, b, h] of structures) {
          min = Math.min(
            min,
            label.startsWith("Bed ")
              ? Math.hypot(x - u, y - v) - b / 2 - 4
              : Math.hypot(
                  Math.max(0, Math.abs(x - u) - b / 2),
                  Math.max(0, Math.abs(y - v) - h / 2),
                ) - 4,
          );
        }
      }
  console.log(name, min.toFixed(2), "m clearance");
  assert(min >= 0);
}
async function check() {
  await require("./freehold/verify.cjs")();
  await require("./neutral/verify.cjs")();
  await require("./starter/verify.cjs")();
  await require("./wilderness/verify.cjs")();
  await require("./station/verify.cjs")();
  await require("./training/verify.cjs")();
  await require("./port/verify.cjs")();
  await require("./bases/verify.cjs")();
  const gallery = fs.readFileSync("Explore.html", "utf8");
  const atmosphere = require("./atmosphere/sheets.cjs");
  const notes = fs.readFileSync("atmosphere/README.md", "utf8");
  const studies = atmosphere
    .flat()
    .map(([id]) => id)
    .filter((id) => id !== "port");
  const sheets = ["cycle-sheet", "weather-sheet", "sky-sheet"];
  assert.equal(new Set(studies).size, 17);
  for (const id of [...studies, ...sheets]) {
    const file = id + ".webp",
      src = "atmosphere/" + file;
    const meta = await sharp(src).metadata();
    assert.equal(meta.format, "webp");
    assert(meta.width >= 1500 && meta.height >= 850, src);
    assert(
      gallery.includes('href="' + src + '"') &&
        notes.includes("](" + file + ")"),
      file,
    );
    if (!sheets.includes(id))
      assert(gallery.includes('src="' + src + '"'), file);
  }
  for (const [, base] of gallery.matchAll(/data-base="([^"]+)"/g))
    assert(fs.existsSync(base), base);
  console.log("17 atmosphere studies and three colour sheets verified");
  const fieldNotes = fs.readFileSync("warfare/README.md", "utf8");
  const fronts = ["narrows", "iron", "sluice"];
  const charts = [
    "alliance-lines",
    "freehold-lines",
    ...fronts.flatMap((id) => [id + "-lines", id + "-states"]),
  ];
  const scenes = [
    "dispatch",
    "column",
    "ambush",
    "rig",
    "relief",
    "spill",
    ...fronts.flatMap((id) =>
      ["raid", "repair", "open"].map((state) => id + "-" + state),
    ),
  ];
  for (const id of [...charts, ...scenes]) {
    const file = id + ".webp";
    const src = "warfare/" + file;
    const meta = await sharp(src).metadata();
    assert.equal(meta.format, "webp");
    if (charts.includes(id))
      assert.deepEqual([meta.width, meta.height], [2400, 1800]);
    else assert(meta.width >= 1500 && meta.height >= 850, src);
    assert(
      gallery.includes('src="' + src + '"') &&
        gallery.includes('href="' + src + '"'),
      src,
    );
    assert(fieldNotes.includes("](" + file + ")"), file);
  }
  console.log("8 logistics charts and 15 battlefront paintings verified");
  const guide = fs.readFileSync("people/README.md", "utf8");
  const paintings = fs.readdirSync("people").filter((f) => f.endsWith(".webp"));
  assert.equal(paintings.length, 15);
  for (const file of paintings) {
    const src = "people/" + file;
    const meta = await sharp(src).metadata();
    assert.equal(meta.format, "webp");
    assert(meta.width >= 1500 && meta.height >= 850, src);
    assert(gallery.includes('src="' + src + '"'), src);
    assert(gallery.includes('href="' + src + '"'), src);
    assert(guide.includes("](" + file + ")"), file);
  }
  console.log("15 People and Life studies verified");
  const photos = [
    "Planet",
    "port",
    "orbit",
    "quay",
    "kiln",
    "canopy",
    "commons",
    "front",
    "far",
    "reedmarket",
    "highleaf",
    "spore",
    "sluice",
    "spillway",
    "sluiceair",
  ];
  for (const name of [
    "basin",
    "sluice-district",
    "sluice-survey",
    "sluice-sites",
    "sluice-works",
  ]) {
    assert(fs.existsSync(name + ".svg"));
    photos.push(name);
  }
  const original = require("./sluice.json");
  assert.equal(original.sites.length, 24);
  assert.deepEqual(
    original.sites.find((s) => s.name === "Sluice Nine").en,
    [0, 0],
  );
  for (const [, name, , structures, roads] of original.details) {
    clearance(name, structures, roads);
  }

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
      clearance(d.nodes[[0, 1, 2, 4][i]].name, structures, roads);
    }
  }
  assert.deepEqual(
    photos.slice().sort(),
    fs
      .readdirSync(".")
      .filter((n) => n.endsWith(".webp"))
      .map((n) => n.slice(0, -5))
      .sort(),
  );
  for (const n of photos) {
    const m = await sharp(n + ".webp").metadata();
    assert.equal(m.format, "webp");
    assert(m.width >= 1200);
  }
  console.log(photos.length, "WebP sheets and paintings");
}
check();
