const fs = require("fs"),
  sharp = require("sharp"),
  { points, roads, sample, inverse } = require("./geography.cjs"),
  plans = require("./plans.json");
const ink = "#112028",
  paper = "#fff0d1",
  rust = "#ff936c",
  blue = "#8ddfe6",
  gold = "#ffca70",
  mint = "#a5e3b6";
const palette = {
  hub: paper,
  settlement: gold,
  post: rust,
  wild: mint,
  depot: "#ffb09a",
};
let s, k, X, Y;
function box(x, y, w, h, c, edge = "none", b = 2) {
  s +=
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
    '" stroke="' +
    edge +
    '" stroke-width="' +
    b +
    '"/>';
}
function line(l, c, b = 2, d = "none") {
  s +=
    '<polyline points="' +
    l.map((a) => a.join(",")).join(" ") +
    '" stroke-linejoin="round" stroke-linecap="round" fill="none" stroke="' +
    c +
    '" stroke-width="' +
    b +
    '" stroke-dasharray="' +
    d +
    '"/>';
}
function circle(x, y, r, c, f = "none", b = 3) {
  s +=
    '<circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="' +
    r +
    '" stroke="' +
    c +
    '" fill="' +
    f +
    '" stroke-width="' +
    b +
    '"/>';
}
function label(x, y, t, z = 24, c = paper, a = "middle") {
  s +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    a +
    '" stroke="' +
    ink +
    '" stroke-linejoin="round" stroke-width="5" paint-order="stroke" font-size="' +
    z +
    '" font-weight="bold" fill="' +
    c +
    '">' +
    t +
    "</text>";
}
function start(title, sub) {
  s =
    '<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="1820" font-family="Arial,sans-serif">';
  box(0, 0, 2400, 1820, ink);
  label(50, 78, title, 49, paper, "start");
  label(2350, 71, sub, 25, gold, "end");
}
async function save(n, t) {
  label(52, 1772, t, 24, blue, "start");
  s += "</svg>";
  fs.writeFileSync(n + ".svg", s + "\n");
  await sharp(Buffer.from(s))
    .webp({ quality: 95, smartSubsample: true })
    .toFile(n + ".webp");
}
function clip(id, shape) {
  s +=
    '<clipPath id="' +
    id +
    '">' +
    shape +
    '</clipPath><g clip-path="url(#' +
    id +
    ')">';
}
function end() {
  s += "</g>";
}
let seed = 919;
function rand() {
  return (seed = (seed * 16807) % 2147483647) / 2147483647;
}
function terrain(x, y, w, h, fill) {
  box(x, y, w, h, fill);
  for (let j = -4; j <= h / 26 + 5; j++) {
    let l = [];
    for (let i = 0; i < w + 10; i += 9)
      l.push([
        x + i,
        y +
          26 * j +
          42 * Math.sin(i / 112 + j * 0.24) +
          19 * Math.cos(i / 48 - j * 0.11) +
          4 * rand(),
      ]);
    line(l, j % 5 ? "#ffeda326" : "#100e1455", 2);
  }
}
function note(x, y, t, desc, c = gold) {
  label(x, y, t, 29, c, "start");
  desc
    .split("|")
    .forEach((v, i) => label(x, y + 43 + i * 33, v, 22, paper, "start"));
}
async function territory() {
  start(
    "FREEHOLD    /    Outer country",
    "01   •   Far-side equal-area projection",
  );
  clip("disc", '<circle cx="950" cy="920" r="700"/>');
  terrain(240, 210, 1420, 1420, "#744f3d");
  for (let i = 0; i < 15; i++) {
    circle(899, 1215, 259 - i * 10, "#c8a97935", "#dfc88c10", 5);
  }
  for (let j = 0; j < 6; j++)
    line(
      [
        [740, 905],
        [821, 1057],
        [871 + j * 8, 1155],
        [860 + j * 12, 1240],
        [950, 1357],
      ],
      "#78ccd68a",
      3,
    );
  for (let j = 0; j < 9; j++)
    line(
      [
        [549 + j * 10, 873],
        [564 + j * 10, 753],
        [650 + j * 10, 662],
        [753 + j * 10, 628],
        [828 + j * 10, 701],
        [834 + j * 10, 813],
        [690 + j * 10, 912],
      ],
      j ? "#20485b" : "#7eb0ad",
      96,
    );
  // A flooded cut carries skiffs right up to the western cave entrance.
  line(
    [
      [807, 700],
      [911, 675],
      points[13].xy,
    ],
    "#20485b",
    53,
  );
  for (let i = 0; i < 430; i++) {
    let x = 965 + rand() * 608,
      y = 404 + rand() * 730;
    if (Math.hypot(x - 1240, y - 730) < 300)
      line(
        [
          [x - 9, y],
          [x, y - 12],
          [x + 9, y],
        ],
        "#281c1d88",
        3,
      );
  }
  for (let i = 0; i < 12; i++) {
    let q = (i * Math.PI) / 6;
    line(
      [
        [950, 920],
        [950 + 700 * Math.cos(q), 920 + 700 * Math.sin(q)],
      ],
      "#fff4be21",
    );
  }
  for (let r of [175, 350, 525]) circle(950, 920, r, "#fff4be24");
  for (let road of roads) {
    let l = sample(road),
      m = road[0];
    line(l, ink, 10);
    line(
      l,
      m === "boat" ? blue : m === "trail" ? mint : gold,
      5,
      m === "boat" ? "18 9" : m === "trail" ? "3 10" : "none",
    );
  }
  end();
  circle(950, 920, 700, rust, "none", 4);
  for (let [i, p] of points.entries()) {
    let [x, y] = p.xy,
      c = palette[p.type];
    circle(x, y, 21, c, ink);
    label(x, y + 7, String(i + 1).padStart(2, "0"), 19, c);
    label(x, y + (i === 3 ? -34 : 48), p.name, 24, c);
  }
  for (let [x, y, t] of [
    [744, 846, "B R I N E   S E A"],
    [1126, 917, "B A S A L T   R I M"],
    [1087, 1250, "S A L T   B A S I N"],
    [906, 535, "N O R T H   S H E L F"],
  ])
    label(x, y, t, 18);
  note(
    1745,
    250,
    "01 – 03   Forward depots",
    "Breaker supplies the Narrows.|Ash Camp pushes toward Iron Pass.|Spillway feeds Sluice Nine.",
    rust,
  );
  note(
    1745,
    490,
    "04 – 05   Dispatch",
    "Loads leave the Keel over the salt creek.|Switchyard sorts trucks for the outer roads.",
    paper,
  );
  note(
    1745,
    714,
    "06 – 08   Settlements",
    "Salt cakes, herd wool and reclaimed parts|travel to the city in civilian trucks.",
  );
  note(
    1745,
    926,
    "09 – 11   Outposts",
    "Relay, weigh station and beacon report|road conditions and boat arrivals.",
    rust,
  );
  note(
    1745,
    1130,
    "12 – 14   Wilderness",
    "Follow a herd trail or the skylights of|the lava tube away from the freight lanes.",
    mint,
  );
  [
    ["Freight road", gold],
    ["Foot trail", mint],
    ["Boat lane", blue],
  ].forEach(([t, c], i) => {
    line(
      [
        [1745, 1340 + i * 65],
        [1840, 1340 + i * 65],
      ],
      c,
      6,
      ["none", "4 10", "18 9"][i],
    );
    label(1870, 1347 + i * 65, t, 23, paper, "start");
  });
  await save(
    "territory",
    "The coral rim marks the 64% Freehold boundary. North is up at the centre opposite Haven Port. Distances stretch toward the rim.",
  );
}
const P = ([x, y]) => [X + x * k, Y - y * k];
const stroke = (l, c, w, d) => line(l.map(P), c, w * k, d);
const tag = (x, y, t, z = 21, c = paper) => label(...P([x, y]), t, z, c);
function site(idx, x, y, w, h, scale) {
  let [id, name, g, structures, routes] = plans[idx];
  k = scale;
  X = x + w / 2;
  Y = y + h / 2;
  clip(
    id,
    '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '"/>',
  );
  terrain(
    x,
    y,
    w,
    h,
    [
      "#846345",
      "#644b3d",
      "#937b5a",
      "#784d30",
      "#46574f",
      "#544840",
      "#774937",
      "#3c514c",
      "#967d5c",
      "#7b4e37",
      "#3c4b45",
    ][idx],
  );
  if (id === "keel") {
    stroke(
      [
        [-180, -70],
        [-90, -91],
        [-4, -83],
        [34, -89],
        [160, -70],
      ],
      "#7fb1b1",
      10,
    );
    stroke(
      [
        [-139, 0],
        [94, 0],
      ],
      "#3e3b35",
      76,
    );
    for (let i = -125; i < 80; i += 14)
      stroke(
        [
          [i, -33],
          [i, 34],
        ],
        "#c5ad8b",
        3,
      );
    circle(...P([89, 0]), 34 * k, paper, "#514e44", 7);
  }
  if (id === "yard") {
    circle(X, Y, k * 34, ink, "none", 12 * k);
    circle(X, Y, k * 34, "#b3996d", "none", 9 * k);
  }
  if (id === "drift" || id === "beacon")
    stroke(
      [
        [-80, -20],
        [0, -26],
        [80, -16],
      ],
      "#21506a",
      40,
    );
  if (id === "cairn")
    stroke(
      [
        [-1, 40],
        [0, -39],
      ],
      "#201e25",
      12,
    );
  if (id === "salt")
    stroke(
      [
        [-120, 15],
        [-45, 29],
        [45, -8],
        [110, -2],
      ],
      "#599b9c",
      10,
    );
  if (id === "graze")
    stroke(
      [
        [-125, 8],
        [-28, 20],
        [24, -18],
        [86, -50],
      ],
      "#608382",
      7,
    );
  if (id === "cleft") {
    stroke(
      [
        [-90, -26],
        [-47, -6],
        [0, 12],
        [39, -5],
        [79, -12],
      ],
      "#132f31",
      41,
    );
  }
  for (let i = -25; i <= 25; i++) {
    stroke(
      [
        [g * i, -200],
        [g * i, 200],
      ],
      "#fffcf124",
      1 / k,
    );
    stroke(
      [
        [-200, g * i],
        [200, g * i],
      ],
      "#fffcf124",
      1 / k,
    );
  }
  for (let [kind, ...l] of routes) {
    const walk = kind === "walk",
      b = walk ? 1.6 : kind === "spur" ? 5 : 8;
    stroke(l, ink, b + 1);
    stroke(l, walk ? mint : "#d1af73", b, walk ? "6 8" : "none");
  }
  for (let [t, e, n, b, c] of structures) {
    let [u, v] = P([e, n]);
    let fill = /Spring|Pool|Pans/.test(t)
      ? "#377487"
      : /Homes|Huts|Yurt|Crew|Clinic/.test(t)
        ? "#894e32"
        : "#263536";
    if (/Yurt|Corral|Light|Mast|Exchange|Skylight|Spring|Dispatch/.test(t))
      circle(u, v, (k * Math.min(b, c)) / 2, gold, fill);
    else box(u - (b * k) / 2, v - (c * k) / 2, b * k, c * k, fill, gold, 3);
    label(u, v + 6, t, idx < 2 ? 22 : 19);
  }
  if (idx === 0) {
    tag(-4, -99, "↓ Switchyard", 24);
    tag(-92, 52, "S A L V A G E");
    tag(64, 54, "H U L L   S P I N E");
    tag(82, -88, "Salt creek");
  }
  if (idx === 1) {
    tag(0, 85, "↑ Keel road", 24);
    tag(-91, -75, "Spillway spur");
    tag(90, -75, "Dustgate spur");
    tag(0, -82, "Crew stairs");
  }
  end();
}
async function hubs() {
  for (let j = 0; j < 2; j++) {
    start(
      plans[j][1] +
        "    /    " +
        (j ? "Freight interchange" : "Freighter city"),
      "0" + (j + 2) + "    •    10 m grid    /    Local north ↑",
    );
    site(j, 45, 143, 1630, 1440, j ? 6.8 : 5.2);
    const notes = j
      ? [
          [
            "01    Dispatch",
            "A 34 m radius ring keeps through loads|moving around the tower.",
          ],
          [
            "02    West apron",
            "Pod crane and fuel cages share a lane.|A second bay holds an empty chassis.",
          ],
          [
            "03    Repair loop",
            "Turn a damaged truck out of the queue.|Return it past the tyre racks.",
          ],
          [
            "04    Crew stairs",
            "A proposed underpass reaches dispatch|without crossing the ring at grade.",
          ],
          [
            "05    Gate assignments",
            "Use the Keel road for incoming freight.|Sort loads by the next open spur.",
          ],
        ]
      : [
          [
            "01    Creek gate",
            "The approach crosses the salt creek.|Turn freight west before the market.",
          ],
          [
            "02    Rib yard",
            "Strip old panels at the cranes. Keep|a return lane open for empty haulers.",
          ],
          [
            "03    Arcade",
            "Foot traffic threads between stalls.|The clinic faces the street.",
          ],
          [
            "04    Crew decks",
            "An upper walk connects recovered|cabins above the north service row.",
          ],
          [
            "05    Exchange",
            "The old engine ring houses dispatch.|The east door opens toward stores.",
          ],
        ];
    notes.forEach(([t, c], i) => note(1730, 231 + i * 242, t, c));
    line(
      [
        [1730, 1486],
        [1730 + k * 60, 1486],
      ],
      paper,
      5,
    );
    label(1730, 1530, "0", 21, paper, "start");
    label(1730 + k * 60, 1530, "60 m", 21, paper, "end");
    await save(
      plans[j][0] + "-plan",
      "Ochre lanes   /   freight     •     Mint dots   /   pedestrian access     •     Local origin at map centre. Building sizes are proposed footprints.",
    );
  }
}
async function groups() {
  const data = [
    [
      "Settlements",
      "villages",
      [
        "Separate the wet pans from the food stalls.",
        "The south lane gives the herd a quiet gate.",
        "Unload a skiff below the old cargo hull.",
      ],
    ],
    [
      "Outposts",
      "posts",
      [
        "Walk across the split to the relay mast.",
        "The lay-by lets an empty rig wait off the scale.",
        "Climb from the skiff dock to the battery hut.",
      ],
    ],
    [
      "Wilderness",
      "wilds",
      [
        "Use the exposed rib to spot the dry ford.",
        "Wait above the herd path at the spring.",
        "Link two skylights along the upper shelf.",
      ],
    ],
  ];
  for (let [i, [t, id, notes]] of data.entries()) {
    start(
      "FREEHOLD    /    " + t,
      "0" +
        (4 + i) +
        "    •    " +
        (i === 2 ? 10 : 5) +
        " m grid   /   Local north ↑",
    );
    for (let j = 0; j < 3; j++) {
      const n = i * 3 + j + 2,
        y = 130 + j * 522;
      site(n, 45, y, 1300, 487, i === 2 ? 4.25 : 6.8);
      const [key, name] = plans[n],
        p = points.find((t) => t.art === key);
      note(1405, y + 90, name, notes[j]);
      label(
        1405,
        y + 229,
        p.geo[0] + "° longitude     /     " + p.geo[1] + "° latitude",
        23,
        blue,
        "start",
      );
      const dist = i === 2 ? 80 : 40;
      line(
        [
          [1405, y + 335],
          [1405 + k * dist, y + 335],
        ],
        paper,
        5,
      );
      label(1405, y + 380, "0", 20, paper, "start");
      label(1405 + k * dist, y + 380, dist + " m", 20, paper, "end");
    }
    await save(
      id,
      "Each panel has its own local origin at the centre. Mint dots follow the walking route. Footprints mark proposed limits for a first blockout.",
    );
  }
}
async function build() {
  await territory();
  await hubs();
  await groups();
  fs.writeFileSync(
    "region.json",
    JSON.stringify({ radius: 1500, points, roads }, null, 2) + "\n",
  );
}
build();
async function interiors() {
  start(
    "FREEHOLD    /    Life inside the hull",
    "07    •    Room studies    /    1 m grid",
  );
  require("./interiors.json").forEach(([name, job, w, h, items, walk], i) => {
    const x = 50 + (i % 2) * 1160,
      y = 135 + Math.floor(i / 2) * 788;
    box(x, y, 1135, 756, "#20333b");
    label(x + 40, y + 64, name, 34, paper, "start");
    label(x + 1090, y + 61, w + " × " + h + " m", 25, gold, "end");
    k = Math.min(992 / w, 505 / h);
    X = x + 568 - (w * k) / 2;
    Y = y + 394 + (h * k) / 2;
    box(X, Y - h * k, w * k, h * k, "#59493e", gold, 4);
    for (let u = 1; u < w; u++)
      stroke(
        [
          [u, 0],
          [u, h],
        ],
        "#ffffff33",
        1 / k,
      );
    for (let v = 1; v < h; v++)
      stroke(
        [
          [0, v],
          [w, v],
        ],
        "#ffffff33",
        1 / k,
      );
    for (let [t, e, n, b, c] of items) {
      let [u, v] = P([e, n]);
      box(u - (b * k) / 2, v - (c * k) / 2, b * k, c * k, "#15272e", paper, 2);
      label(u, v + 7, t, 22);
    }
    stroke(walk, mint, 5 / k, "9 8");
    circle(...P(walk.at(-1)), 7, mint, mint);
    label(x + 568, y + 710, job, 25, gold);
  });
  await save(
    "interiors",
    "Proposed rooms. Green dashes trace circulation. Each plan uses its own lower-left corner as the origin.",
  );
}
build().then(interiors);
