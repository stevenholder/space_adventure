const fs = require("fs"),
  path = require("path"),
  sharp = require("sharp");
const sites = require("./layout.cjs");
const ink = "#102028",
  paper = "#fff1d7",
  gold = "#ffcd82",
  mint = "#87f3c8",
  blue = "#8ed9ee",
  water = "#205467",
  clay = "#f29871";
const serial = (n) => String(n + 1).padStart(2, "0");
let svg, seed;
function rand() {
  seed = (seed * 16807) % 2147483647;
  return seed / 2147483647;
}
function rect(x, y, w, h, c, edge = "none", r = 0, b = 2) {
  svg +=
    '<rect x="' +
    x +
    '" y="' +
    y +
    '" width="' +
    w +
    '" height="' +
    h +
    '" fill="' +
    c +
    '" rx="' +
    r +
    '" stroke="' +
    edge +
    '" stroke-width="' +
    b +
    '"/>';
}
function dot(x, y, r, c, edge = "none", b = 3) {
  svg +=
    '<circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="' +
    r +
    '" fill="' +
    c +
    '" stroke="' +
    edge +
    '" stroke-width="' +
    b +
    '"/>';
}
function line(l, c, b = 3, d = "none") {
  svg +=
    '<polyline points="' +
    l.join(" ") +
    '" stroke="' +
    c +
    '" stroke-linejoin="round" stroke-linecap="round" stroke-width="' +
    b +
    '" stroke-dasharray="' +
    d +
    '" fill="none"/>';
}
function text(x, y, t, z = 26, c = paper, a = "middle", outline = 0) {
  svg +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    a +
    '" fill="' +
    c +
    '" stroke="' +
    ink +
    '" stroke-width="' +
    outline +
    '" stroke-linejoin="round" paint-order="stroke" font-size="' +
    z +
    '">' +
    t +
    "</text>";
}
function start(n, t, sub) {
  seed = 3117;
  svg =
    '<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="1600" font-family="Arial, sans-serif" font-weight="bold">';
  rect(0, 0, 2400, 1600, ink);
  text(
    72,
    79,
    "HAVEN    /    NEUTRAL SETTLEMENTS     •     " + n,
    29,
    gold,
    "start",
  );
  text(72, 155, t, 60, paper, "start");
  text(2328, 147, sub, 29, blue, "end");
  line(
    [
      [72, 204],
      [2328, 204],
    ],
    "#51626a",
  );
}
async function save(key, caption) {
  line(
    [
      [72, 1490],
      [2328, 1490],
    ],
    "#51626a",
  );
  text(72, 1553, caption, 27, mint, "start");
  text(2328, 1553, "SUNWARD DIVIDE", 25, gold, "end");
  let f = path.join(__dirname, key);
  svg += "</svg>\n";
  fs.writeFileSync(f + ".svg", svg);
  await sharp(Buffer.from(svg))
    .webp({ quality: 95, smartSubsample: true })
    .toFile(f + ".webp");
}
function texture(x, y, w, h, site) {
  rect(x, y, w, h, site.terrain);
  for (let i = -5; i < 40; i++) {
    let l = [];
    for (let j = 0; j <= 80; j++)
      l.push([
        x + (w * j) / 80,
        y +
          h *
            (i / 33 +
              0.055 * Math.sin(i * 0.18 + j * 0.134) +
              0.019 * Math.cos(j * 0.312) +
              rand() * 0.003),
      ]);
    line(l, i % 4 ? "#fff1d723" : "#191b2350", i % 4 ? 2 : 4);
  }
  for (let i = 0; i < 220; i++) {
    let u = x + w * rand(),
      v = y + h * rand(),
      r = 4 + 11 * rand();
    line(
      [
        [u - r, v + 4],
        [u, v - 5],
        [u + r, v],
      ],
      "#101a1f40",
      3,
    );
  }
}
function river(l, b) {
  line(l, "#10202888", b + 12);
  line(l, "#76b4b0", b + 5);
  line(l, water, b);
  line(l, "#77bac988", 2, "14 34");
}
function clip(x, y, w, h, id) {
  svg +=
    '<clipPath id="' +
    id +
    '"><rect x="' +
    x +
    '" y="' +
    y +
    '" width="' +
    w +
    '" height="' +
    h +
    '"/></clipPath><g clip-path="url(#' +
    id +
    ')">';
}
function end() {
  svg += "</g>";
}
function marker(x, y, n, c = gold, r = 23) {
  dot(x, y, r, ink, c, 3);
  text(x, y + 8, n, 23, c);
}
function siteTerrain(site, p) {
  const { key } = site;
  if (key === "net") {
    river(
      [
        [-88, 53],
        [-53, 47],
        [-24, 57],
        [0, 49],
        [22, 42],
        [36, 48],
        [81, 44],
      ].map(p),
      357,
    );
    for (let [x, y] of [
      [-56, 39],
      [-44, 45],
      [47, 48],
      [54, 40],
    ])
      dot(...p([x, y]), 28, "#353f44", "#8aa9a8");
  }
  if (key === "clay") {
    for (let i = 0; i < 6; i++)
      line(
        [
          [-70, 4 + i * 6],
          [-48, 23 + i * 5],
          [-34, 34 + i * 5],
          [11, 36 + i * 6],
          [45, 43 + i * 6],
          [71, 30 + i * 6],
        ].map(p),
        "#e9986399",
        7,
      );
    river(
      [
        [-70, 49],
        [-63, 41],
        [-38, 51],
        [-21, 56],
      ].map(p),
      35,
    );
  }
  if (key === "reed") {
    river(
      [
        [-70, -31],
        [-48, -32],
        [-22, -31],
        [0, -39],
        [4, -60],
      ].map(p),
      220,
    );
    river(
      [
        [-53, -29],
        [-52, 0],
        [-58, 15],
        [-49, 32],
        [-62, 61],
      ].map(p),
      149,
    );
  }
  if (key === "herd")
    river(
      [
        [75, 11],
        [65, 18],
        [66, 27],
        [71, 51],
        [73, 62],
      ].map(p),
      58,
    );
  for (let i = 0; i < 34; i++) {
    let x = rand() * 120 - 60,
      y = -46 + rand() * 6;
    if (key === "reed" || key === "net") x = 20 + rand() * 43;
    if (key === "herd") {
      y = 39 + rand() * 13;
      x = -65 + rand() * 96;
    }
    let [a, b] = p([x, y]);
    dot(a + 5, b + 9, 16, "#10202855");
    dot(a, b, 15, "#344c3a", "#869065", 2);
  }
}
async function drawSite(site, i) {
  const { name, blocks, roads, walks, pins, notes, key } = site;
  start(
    serial(i) + " A",
    name + "    /    Site plan",
    site.tag + "    •    10 m grid    /    North ↑",
  );
  const p = ([x, y]) => [840 + x * 10.8, 856 - y * 10.8];
  clip(84, 262, 1512, 1188, "field");
  texture(84, 262, 1512, 1188, site);
  siteTerrain(site, p);
  for (let i = -7; i <= 7; i++)
    line(
      [
        [i * 10, -55],
        [i * 10, 55],
      ].map(p),
      "#ffedcb35",
      2,
    );
  for (let i = -5; i <= 5; i++)
    line(
      [
        [-70, i * 10],
        [70, i * 10],
      ].map(p),
      "#ffedcb35",
      2,
    );
  for (let l of roads) {
    line(l.map(p), ink, 92);
    line(l.map(p), "#9e7645", 85);
    line(l.map(p), gold, 4, "20 17");
  }
  for (let l of walks) {
    line(l.map(p), ink, 13);
    line(l.map(p), mint, 6, "9 10");
  }
  for (let [t, e, n, w, h] of blocks) {
    let [x, y] = p([e, n]),
      a = w * 5.4,
      b = h * 5.4;
    if (t !== "Pen" && !t.startsWith("Kiln"))
      rect(x - a + 9, y - b + 11, 2 * a, 2 * b, "#111c2488", "none", 7);
    if (t.startsWith("Kiln")) {
      dot(x, y, a, "#793c26", paper);
      dot(x, y, a - 14, "none", clay);
    } else if (t === "Pen") {
      svg +=
        '<ellipse cx="' +
        x +
        '" cy="' +
        y +
        '" rx="' +
        a +
        '" ry="' +
        b +
        '" fill="#4c492f" stroke="' +
        paper +
        '" stroke-width="5"/>';
    } else {
      rect(x - a, y - b, 2 * a, 2 * b, "#203942", paper, 6, 4);
      line(
        [
          [x - a + 11, y - b + 11],
          [x + a - 11, y - b + 11],
        ],
        steel,
        4,
      );
    }
    let num = pins.findIndex(([u, v]) => u === e && v === n);
    if (num >= 0) marker(x, y, serial(num));
    else text(x, y + 8, t, 20);
  }
  let [tx, ty] = p(site.trailPts[0]);
  dot(tx, ty, 12, ink, mint);
  text(
    tx + (key === "herd" ? -24 : 24),
    ty - 19,
    site.landmark,
    24,
    mint,
    key === "herd" ? "end" : "start",
    6,
  );
  rect(111, 1353, 278, 75, ink, "none", 7);
  line(
    [
      [135, 1392],
      [351, 1392],
    ],
    paper,
    5,
  );
  for (let x of [135, 243, 351])
    line(
      [
        [x, 1382],
        [x, 1402],
      ],
      paper,
      4,
    );
  text(243, 1382, "20 m", 20);
  end();
  rect(84, 262, 1512, 1188, "none", "#829598");
  for (let [j, [name, ...lines]] of notes.entries()) {
    let y = 329 + j * 218;
    marker(1676, y - 9, serial(j));
    text(1722, y, name, 34, gold, "start");
    lines.forEach((t, n) => text(1656, y + 56 + 40 * n, t, 28, paper, "start"));
  }
  text(
    1656,
    1383,
    site.trail + "    /    " + site.distance + " m loop",
    29,
    mint,
    "start",
  );
  await save(
    key + "-plan",
    "Ochre    /    Vehicle access      •      Mint dashes    /    Walks and trailheads      •      Local metres east and north of centre",
  );
}
const steel = "#68838a";
async function drawRooms(site, i) {
  start(
    serial(i) + " B",
    site.name + "    /    Inside",
    "1 m grid    •    Footprint studies    /    North ↑",
  );
  for (let [
    j,
    { w, h, building, title, fixtures, route, caption },
  ] of site.rooms.entries()) {
    let left = 80 + 1160 * j,
      u = Math.min(1050 / w, 685 / h),
      cx = left + 524,
      cy = 809;
    let p = ([x, y]) => [cx + (x - w / 2) * u, cy - (y - h / 2) * u];
    text(left, 303, serial(j) + "   /   " + title, 42, gold, "start");
    text(
      left,
      365,
      building + "     •     " + w + " × " + h + " m",
      29,
      blue,
      "start",
    );
    let [a, b] = p([0, h]);
    rect(a, b, w * u, h * u, "#203841", paper, 5, 7);
    for (let x = 1; x < w; x++)
      line(
        [
          [x, 0],
          [x, h],
        ].map(p),
        x % 5 ? "#34505c" : "#51626a",
        1.5,
      );
    for (let y = 1; y < h; y++)
      line(
        [
          [0, y],
          [w, y],
        ].map(p),
        y % 5 ? "#34505c" : "#51626a",
        1.5,
      );
    for (let [t, x, y, width, height] of fixtures) {
      let [l, r] = p([x - width / 2, y + height / 2]);
      let item = bleached(t);
      rect(l + 4, r + 6, width * u, height * u, "#0f1b22aa", "none", 6);
      rect(
        l,
        r,
        width * u,
        height * u,
        item ? "#244b50" : "#172933",
        item ? blue : "#b99c74",
        6,
        3,
      );
      let [xx, yy] = p([x, y]);
      if (height > 2) {
        line(
          [
            [l + 10, r + 10],
            [l + width * u - 10, r + 10],
          ],
          item ? blue : gold,
          3,
        );
        for (let ix = 0; ix < Math.floor(width / 2); ix++)
          rect(l + 10 + ix * u * 2, r + height * u - 13, u, 5, steel);
      }
      text(xx, yy + 8, t, Math.min(26, (width * u * 1.65) / t.length), paper);
    }
    line(route.map(p), ink, 13);
    line(route.map(p), mint, 6, "11 11");
    let [ex, ey] = p(route[0]);
    for (let [x, y] of [route[0], route.at(-1)]) {
      let [l, r] = p([x, y]);
      if (y === 0 || y === h)
        line(
          [
            [l - u * 0.75, r],
            [l + u * 0.75, r],
          ],
          mint,
          10,
        );
      if (x === 0 || x === w)
        line(
          [
            [l, r - u * 0.75],
            [l, r + u * 0.75],
          ],
          mint,
          10,
        );
    }
    text(ex, ey + (route[0][1] === 0 ? 39 : -19), "IN", 23, mint);
    dot(...p(route.at(-1)), 10, mint, ink, 2);
    caption
      .split("|")
      .forEach((row, k) => text(left, 1280 + k * 43, row, 31, paper, "start"));
    line(
      [
        [left, 1414],
        [left + 5 * u, 1414],
      ],
      gold,
      5,
    );
    for (let step = 0; step <= 5; step++)
      line(
        [
          [left + u * step, 1404],
          [left + u * step, 1424],
        ],
        gold,
        3,
      );
    text(left + 5 * u + 19, 1423, "5 m", 25, gold, "start");
  }
  await save(
    site.key + "-rooms",
    "Mint    /    Entrance and suggested circulation      •      Each room has its own scale bar. Fixtures use proposed dimensions.",
  );
}
function bleached(t) {
  return /Wash|Soak|Rinse|Water|Cold|Clean|Slip|Exam|Kit/.test(t);
}
async function trails() {
  start(
    "FIELD GUIDE",
    "Four walks beyond the last roof",
    "25 m grid    •    Distance from trailhead    /    North ↑",
  );
  for (let [i, site] of sites.entries()) {
    let x = 76 + (i % 2) * 1150,
      y = 265 + Math.floor(i / 2) * 602;
    let { name, trail, trailPts, stops, distance } = site;
    let [ex, ey] = trailPts[0];
    let xx = trailPts.map((t) => t[0]),
      yy = trailPts.map((t) => t[1]);
    let a = (Math.min(...xx) + Math.max(...xx)) / 2,
      b = (Math.min(...yy) + Math.max(...yy)) / 2;
    let p = ([e, n]) => [x + 286 + (e - a) * 2.85, y + 277 - (n - b) * 2.85];
    clip(x, y, 570, 544, "map" + i);
    texture(x, y, 570, 544, site);
    if (i === 0) {
      river(
        [
          [-256, 91],
          [-205, 82],
          [-142, 92],
          [-96, 59],
          [-41, 84],
        ].map(p),
        263,
      );
      for (let [e, n] of [
        [-211, 63],
        [-164, 78],
        [-118, 52],
      ])
        dot(...p([e, n]), 30, "#3d4950", "#c4dddb");
    }
    if (i === 1)
      river(
        [
          [-140, 216],
          [-88, 198],
          [-55, 192],
          [-62, 140],
          [-91, 76],
          [-60, 48],
          [-59, 0],
        ].map(p),
        20,
      );
    if (i === 2) {
      river(
        [
          [-161, 211],
          [-187, 155],
          [-190, 116],
          [-141, 89],
          [-101, 60],
          [-122, -30],
        ].map(p),
        94,
      );
      river(
        [
          [-140, 90],
          [-235, 63],
        ].map(p),
        33,
      );
    }
    if (i === 3)
      river(
        [
          [72, -20],
          [73, 40],
          [135, 89],
          [165, 134],
          [163, 185],
          [223, 210],
        ].map(p),
        31,
      );
    for (let r = -8; r <= 8; r++) {
      line(
        [
          [ex + r * 25, ey + 220],
          [ex + r * 25, ey - 220],
        ].map(p),
        "#ffffff44",
        1.5,
      );
      line(
        [
          [ex - 220, ey + r * 25],
          [ex + 220, ey + r * 25],
        ].map(p),
        "#ffffff44",
        1.5,
      );
    }
    if (i === 3) {
      line(
        [
          [63, 42],
          [85, 46],
        ].map(p),
        ink,
        27,
      );
      line(
        [
          [63, 42],
          [85, 46],
        ].map(p),
        gold,
        20,
      );
    }
    line(trailPts.map(p), ink, 14);
    line(trailPts.map(p), mint, 6, "9 10");
    for (let [j, k] of [0, 2, 4, 6].entries())
      marker(...p(trailPts[k]), j ? serial(j - 1) : "S", j ? gold : mint);
    end();
    rect(x, y, 570, 544, "none", steel);
    text(x + 610, y + 46, name, 37, paper, "start");
    text(x + 610, y + 102, distance + " m loop", 29, mint, "start");
    for (let [j, t] of stops.entries()) {
      text(
        x + 610,
        y + 191 + j * 68,
        serial(j) + "    " + t,
        28,
        gold,
        "start",
      );
    }
    let hints = [
      ["Go out at low water.", "Come back above the surf."],
      ["Test the slip by the stream.", "Return on the dry shelf."],
      ["Watch for translucent grazers.", "Stay on the raised boards."],
      ["Give calves room at the ford.", "Count the herd from the blind."],
    ];
    hints[i].forEach((t, j) =>
      text(x + 610, y + 433 + j * 41, t, 26, paper, "start"),
    );
  }
  await save(
    "trails",
    "S    /    Start at the mint dot on the site plan. Loop distances follow the mapped path and exclude the walk from town.",
  );
}
async function locator() {
  start(
    "ROAD GUIDE",
    "From Haven Port to the commons",
    "Basin roads    •    Original equal-area survey    /    North ↑",
  );
  const { sites: anchors, lines } = require("../anchors.json");
  const p = ([x, y]) => [815 + 1.84 * (x - 600), 840 + 1.84 * (y - 600)];
  const positions = anchors.map(({ x, y }) => p([x, y]));
  clip(72, 242, 1506, 1200, "basin");
  rect(72, 242, 1506, 1200, "#172f37");
  for (let [radius, c] of [
    [336, "#594638"],
    [274.34, "#314b42"],
  ]) {
    let [x, y] = p([600, 600]);
    svg +=
      '<ellipse cx="' +
      x +
      '" cy="' +
      y +
      '" rx="' +
      radius * 1.84 +
      '" ry="' +
      radius * 1.84 +
      '" fill="' +
      c +
      '"/>';
  }
  for (let i = 0; i < 340; i++) {
    let x = 70 + rand() * 1510,
      y = 243 + rand() * 1198;
    line(
      [
        [x - 7, y],
        [x, y - 8],
        [x + 7, y],
      ],
      "#ffffff14",
      3,
    );
  }
  for (let r of [90, 180, 274.34, 336]) {
    svg +=
      '<ellipse cx="815" cy="840" rx="' +
      r * 1.84 +
      '" ry="' +
      r * 1.84 +
      '" fill="none" stroke="#ffffff44" stroke-width="2" stroke-dasharray="7 8"/>';
  }
  for (let [j, l] of lines.slice(0, 11).entries()) {
    line(l.map(p), ink, 13);
    line(l.map(p), j < 3 ? gold : j === 3 || j === 6 ? mint : steel, 6);
  }
  for (let [j, { name }] of anchors.slice(0, 19).entries()) {
    let [x, y] = positions[j],
      neutral = j >= 10 && j <= 13;
    if (neutral) marker(x, y, serial(j - 10), gold, 31);
    else dot(x, y, j < 4 ? 15 : 10, ink, j < 4 ? paper : blue);
    let shifts = [
      [0, 51],
      [0, 49],
      [-12, 54],
      [5, 55],
      [-20, 42],
      [12, 42],
      [-25, -27],
      [0, 43],
      [0, 42],
      [0, -24],
      [-73, -49],
      [0, 67],
      [63, -49],
      [0, 68],
      [-30, 40],
      [34, 44],
      [0, 54],
      [-82, 18],
      [78, 17],
    ];
    let [dx, dy] = shifts[j];
    text(
      x + dx,
      y + dy,
      name,
      neutral ? 35 : j < 4 ? 30 : 22,
      neutral ? gold : j < 4 ? paper : blue,
      "middle",
      7,
    );
  }
  end();
  rect(72, 242, 1506, 1200, "none", steel);
  for (let [i, site] of sites.entries()) {
    let y = 328 + i * 226;
    let { x, y: v } = anchors[site.id];
    let km = 3 * Math.asin(Math.hypot(x - 600, v - 600) / 560);
    text(1640, y, serial(i) + "   " + site.name, 36, gold, "start");
    text(
      1640,
      y + 55,
      km.toFixed(2) + " km from Haven Port",
      27,
      blue,
      "start",
    );
    text(
      1640,
      y + 99,
      [
        "Take the coast road from Breakwater.",
        "On the direct road to Kiln.",
        "East of Breakwater on the basin road.",
        "Between Kiln and Canopy.",
      ][i],
      26,
      paper,
      "start",
    );
  }
  for (let [j, [c, t]] of [
    [gold, "Port roads"],
    [mint, "Basin road and link"],
    [steel, "Local spurs and front roads"],
  ].entries()) {
    let y = 1248 + j * 57;
    line(
      [
        [1640, y],
        [1737, y],
      ],
      c,
      7,
    );
    text(1761, y + 9, t, 26, paper, "start");
  }
  await save(
    "basin",
    "Distances follow the shortest surface arc. Road journeys are longer. Only the inner road network is shown.",
  );
}
async function main() {
  for (let [i, site] of sites.entries()) {
    await drawSite(site, i);
    await drawRooms(site, i);
  }
  await trails();
  await locator();
}
main();
