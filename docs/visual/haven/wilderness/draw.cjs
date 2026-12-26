const sharp = require("sharp"),
  fs = require("fs"),
  path = require("path");
const regions = require("./regions.json");
const { data, nearPoint, farPoint } = require("./network.cjs");
const { hypot, sin, cos, floor, min, max, abs, round } = Math;
const file = (n) => path.join(__dirname, n);
const ink = "#102028",
  paper = "#fff1d7",
  mint = "#8ff5bf",
  gold = "#ffcc77",
  blue = "#89dcf1",
  rust = "#ff9474";
const colors = { road: paper, aid: paper, foot: mint, boat: blue, enemy: rust };
const names = regions.map((r) => r[1]);
const palette = [
  [103, 134, 77],
  [82, 118, 116],
  [155, 144, 72],
  [163, 85, 55],
  [36, 108, 85],
  [131, 122, 81],
  [171, 130, 98],
  [99, 80, 75],
];
const tone = palette.map((rgb) => "rgb(" + rgb.join(",") + ")");
const seeds = [
  [600, 600, 0],
  [542, 547, 0],
  [610, 481, 0],
  [480, 428, 1],
  [595, 325, 1],
  [713, 301, 1],
  [395, 390, 1],
  [771, 458, 2],
  [816, 564, 2],
  [924, 502, 2],
  [330, 766, 3],
  [457, 669, 3],
  [344, 606, 3],
  [785, 772, 4],
  [872, 658, 4],
  [905, 772, 4],
  [571, 827, 5],
  [675, 911, 5],
  [506, 928, 5],
];
const outer = [
  [725, 1220, 6],
  [600, 798, 6],
  [917, 1428, 6],
  [381, 1066, 6],
  [1020, 730, 7],
  [1300, 924, 7],
  [1414, 1318, 7],
  [1109, 386, 7],
];
let seed = 17;
const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const noise = Float32Array.from({ length: 65536 }, random);
function n(x, y) {
  let i = floor(x),
    j = floor(y),
    a = x - i,
    b = y - j,
    k = i + j * 256;
  a = a * a * (3 - 2 * a);
  b = b * b * (3 - 2 * b);
  return (
    ((1 - a) * noise[k & 65535] + a * noise[(k + 1) & 65535]) * (1 - b) +
    ((1 - a) * noise[(k + 256) & 65535] + a * noise[(k + 257) & 65535]) * b -
    0.5
  );
}
// Render all scales from the same continuous habitat field.
function relief(w, h, cx, cy, k, far, disc = 0) {
  let buf = Buffer.alloc(w * h * 3),
    last = new Float32Array(w),
    spots = far ? outer : seeds;
  for (let y = 0; y < h; y++) {
    let prev = 0;
    for (let x = 0; x < w; x++) {
      let e = cx + (x - w / 2) / k,
        v = cy + (y - h / 2) / k,
        i = (y * w + x) * 3;
      if (disc && (x - w / 2) ** 2 + (y - h / 2) ** 2 > disc * disc) {
        buf[i] = 16;
        buf[i + 1] = 32;
        buf[i + 2] = 40;
        continue;
      }
      let u = e / (far ? 2 : 1),
        t = v / (far ? 2 : 1),
        f = n(u / 33, t / 33),
        b = n(u / 11, t / 11),
        fine = n(u / 3, t / 3),
        g = f * 40 + b * 15 + fine * 5;
      let d = 1e8,
        id = 0;
      for (let j = 0; j < spots.length; j++) {
        let q = spots[j],
          a = (e + g - q[0]) ** 2 + (v - g * 0.6 - q[1]) ** 2;
        if (a < d) {
          id = q[2];
          d = a;
        }
      }
      let coast = far
        ? hypot((e - 715) / 179, (v - 805) / 126) - 1 + g / 125
        : min(
            hypot((e - 395) / 57, (v - 383) / 70) - 1 + g / 168,
            hypot((e - 565) / 77, (v - 435) / 23) - 1 + g / 141,
            hypot((e - 602) / 54, (v - 286) / 10) - 1 + g / 92,
          );
      let z =
        0.6 * n(u / 91, t / 91) +
        0.44 * f +
        0.2 * b +
        0.08 * fine +
        0.02 * n(u, t);
      let relief = [0.58, 0.98, 0.56, 1.42, 1.14, 1.2, 0.62, 1.33][id];
      let rock = abs(z) * relief;
      let tint = palette[id],
        extra = 0;
      if (coast < 0) {
        tint = coast < -0.13 ? [23, 68, 83] : [36, 99, 108];
        rock *= 0.12;
      } else if (coast < 0.04) tint = [152, 153, 111];
      else if (
        id === 6 &&
        hypot((e - 833) / 216, (v - 1208) / 141) + g / 75 < 1 &&
        z < 0.12
      )
        tint = [187, 166, 133];
      else if (id === 5 && v + g > 906 && rock > 0.23) tint = [177, 188, 180];
      else if (rock > 0.34) tint = [90, 88, 78];
      else if (id === 4 && fine > 0.1) extra = -14;
      let shade =
        max(
          -42,
          min(42, ((x ? rock - prev : 0) + (y ? rock - last[x] : 0)) * 870),
        ) +
        rock * 48 +
        extra;
      if (coast > 0 && (rock * 14) % 1 < 0.075) shade -= 17;
      last[x] = prev = rock;
      for (let c = 0; c < 3; c++)
        buf[i + c] = min(239, max(12, tint[c] + shade));
    }
  }
  return {
    input: buf,
    raw: { width: w, height: h, channels: 3 },
    left: 0,
    top: 0,
  };
}
let s;
function rect(x, y, w, h, c, b = "none", r = 0) {
  s +=
    '<rect x="' +
    x +
    '" y="' +
    y +
    '" width="' +
    w +
    '" height="' +
    h +
    '" rx="' +
    r +
    '" fill="' +
    c +
    '" stroke="' +
    b +
    '" stroke-width="3"/>';
}
function text(x, y, t, size = 26, c = paper, align = "middle") {
  s +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    align +
    '" stroke="' +
    ink +
    '" stroke-width="5" stroke-linejoin="round" paint-order="stroke" font-size="' +
    size +
    '" fill="' +
    c +
    '">' +
    t +
    "</text>";
}
function line(pts, c, width = 4, d = "none") {
  s +=
    '<polyline points="' +
    pts.join(" ") +
    '" stroke="' +
    c +
    '" stroke-width="' +
    width +
    '" stroke-dasharray="' +
    d +
    '" fill="none" stroke-linecap="round" stroke-linejoin="round"/>';
}
const num = (i) => String(i + 1).padStart(2, "0");
function pin(x, y, name, c = gold, r = 21) {
  rect(x - r, y - r, 2 * r, 2 * r, ink, c, r);
  text(x, y + 8, name, 22, c);
}
function start(n, title, tag) {
  s =
    '<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="1800" font-family="Arial,sans-serif" font-weight="bold">';
  text(74, 77, "HAVEN    /    WILDERNESS     •     " + n, 29, gold, "start");
  text(74, 159, title, 59, paper, "start");
  text(2326, 151, tag, 28, blue, "end");
  line(
    [
      [74, 195],
      [2326, 195],
    ],
    "#506871",
    3,
  );
}
async function save(name, base, caption) {
  text(74, 1744, caption, 27, mint, "start");
  text(2326, 1744, "SUNWARD DIVIDE", 25, gold, "end");
  s += "</svg>";
  await sharp({
    create: { width: 2400, height: 1800, channels: 3, background: ink },
  })
    .composite([...base, { input: Buffer.from(s), left: 0, top: 0 }])
    .webp({ quality: 91, smartSubsample: true })
    .toFile(file(name + ".webp"));
}
function wrap(x, y, str, size = 26, c = paper, width = 37) {
  let t = "";
  for (let word of str.split(" ")) {
    if (t.length + word.length > width) {
      text(x, y, t, size, c, "start");
      t = "";
      y += size * 1.39;
    }
    t += (t ? " " : "") + word;
  }
  text(x, y, t, size, c, "start");
}
const roadViews = [
  [600, 558, 1.82],
  [950, 920, 0.94],
];
function project(side, [cx, cy, k]) {
  return ([x, y]) => [890 + (x - cx) * k, 945 + (y - cy) * k];
}
function drawRoads(side, p, detail) {
  let points = data.nodes.map((g) => p((side ? farPoint : nearPoint)(g)));
  s +=
    '<clipPath id="box"><rect x="70" y="225" width="1640" height="1440"/></clipPath><g clip-path="url(#box)">';
  if (side === 0) {
    let river = require("../sluice.json").river;
    const { local } = require("./network.cjs");
    line(river.map(local(18)).map(nearPoint).map(p), blue, 8);
    line(
      [
        [648, 475],
        [659, 541],
        [697, 614],
        [682, 660],
        [715, 692],
        [749, 714],
        [778, 778],
      ].map(p),
      blue,
      6,
    );
  } else {
    line(
      [
        [550, 712],
        [630, 694],
        [721, 715],
        [911, 675],
        [1008, 768],
      ].map(p),
      "#205062",
      28,
    );
    line(
      [
        [827, 811],
        [860, 958],
        [898, 1184],
        [935, 1343],
      ].map(p),
      blue,
      6,
    );
    line(
      [
        [1405, 1150],
        [1470, 1070],
        [1500, 1090],
      ].map(p),
      blue,
      5,
    );
  }
  features(side, p);
  let roads = data.edges.filter((r) => r.side === side);
  for (let pass = 0; pass < 2; pass++)
    for (let r of roads) {
      let l = [points[r.a], points[r.b]];
      line(
        l,
        pass ? colors[r.kind] : ink,
        pass ? 5 : 10,
        pass && (r.kind === "foot" || r.kind === "boat") ? "6 10" : "none",
      );
    }
  s += "</g>";
  rect(70, 225, 1640, 1440, "none", "#769496");
  return points;
}
function features(side, p) {
  const stroke = (pts, c, w) => line(pts.map(p), c, w);
  if (!side) {
    stroke(
      [
        [702, 440],
        [724, 461],
        [746, 465],
        [758, 483],
        [781, 499],
        [772, 532],
        [794, 557],
      ],
      "#326b78",
      22,
    );
    stroke(
      [
        [702, 440],
        [724, 461],
        [746, 465],
        [758, 483],
        [781, 499],
        [772, 532],
        [794, 557],
      ],
      blue,
      3,
    );
    stroke(
      [
        [747, 805],
        [764, 783],
        [775, 772],
        [794, 756],
        [791, 726],
      ],
      "#54acb5",
      12,
    );
    stroke(
      [
        [531, 827],
        [566, 792],
        [614, 806],
        [634, 832],
        [660, 838],
      ],
      blue,
      5,
    );
    stroke(
      [
        [416, 591],
        [452, 630],
        [431, 655],
        [416, 717],
      ],
      "#80cdd1",
      4,
    );
  }
  let v = 53;
  function rng() {
    return (v = (v * 16807) % 2147483647) / 2147483647;
  }
  let clusters = side
    ? [
        [1411, 1032, 155, 107, "crag"],
        [1197, 776, 90, 43, "crag"],
        [904, 1231, 116, 62, "salt"],
        [1270, 1160, 99, 53, "reed"],
      ]
    : [
        [718, 499, 45, 61, "reed"],
        [827, 521, 43, 48, "reed"],
        [745, 732, 43, 58, "tree"],
        [824, 714, 35, 58, "tree"],
        [905, 670, 40, 69, "tree"],
        [515, 546, 39, 46, "tree"],
        [650, 583, 25, 28, "tree"],
        [577, 902, 156, 41, "crag"],
        [359, 772, 47, 62, "crag"],
        [430, 366, 22, 36, "crag"],
        [603, 790, 50, 28, "reed"],
      ];
  for (let [e, n, w, h, type] of clusters)
    for (let i = 0; i < 30; i++) {
      let a = 6.28 * rng(),
        r = Math.sqrt(rng()),
        [x, y] = p([e + cos(a) * r * w, n + sin(a) * r * h]);
      if (type === "tree") {
        line(
          [
            [x, y],
            [x, y + 9],
          ],
          "#102c28",
          3,
        );
        line(
          [
            [x - 10, y],
            [x - 5, y - 5],
            [x + 4, y - 5],
            [x + 10, y],
          ],
          "#8ab593",
          3,
        );
      } else if (type === "reed") {
        line(
          [
            [x - 6, y - 6],
            [x - 3, y + 3],
            [x, y - 9],
            [x + 3, y + 3],
            [x + 6, y - 5],
          ],
          "#f4da8688",
          2,
        );
      } else if (type === "crag") {
        line(
          [
            [x - 11, y + 6],
            [x, y - 10],
            [x + 10, y + 6],
          ],
          "#23232ba8",
          4,
        );
        line(
          [
            [x - 10, y + 4],
            [x, y - 10],
          ],
          "#efddc9aa",
          3,
        );
      } else
        line(
          [
            [x - 6, y],
            [x, y - 5],
            [x + 6, y],
            [x, y + 5],
            [x - 6, y],
          ],
          "#ffe7c6a8",
          2,
        );
    }
}
function labelSites(points, side, landmarks = []) {
  let placed = [];
  const inFrame = ([x, y], margin) =>
    x > 70 + margin &&
    x < 1710 - margin &&
    y > 225 + margin &&
    y < 1665 - margin;
  function add([x, y], r) {
    placed.push([x - r, y - r, x + r, y + r]);
  }
  const visible = data.names.flatMap((t, i) =>
    (side ? i >= 19 : i <= 21) && inFrame(points[i], 13) ? [i] : [],
  );
  for (let i of visible) add(points[i], 17);
  for (let q of landmarks) add(q, 24);
  for (let i of visible) {
    let [x, y] = points[i];
    rect(x - 10, y - 10, 20, 20, ink, i >= 19 ? rust : paper, 10);
    let label = data.names[i],
      w = label.length * 15.2 + 20;
    for (let [a, b] of [
      [0, -37],
      [0, 41],
      [w / 2 + 20, 0],
      [-w / 2 - 20, 0],
      [w / 2 + 15, -36],
      [-w / 2 - 15, 36],
      [0, 78],
      [0, -78],
    ]) {
      let l = x + a - w / 2,
        r = l + w,
        u = y + b - 18,
        v = u + 36;
      if (
        l < 74 ||
        r > 1705 ||
        u < 229 ||
        v > 1660 ||
        placed.some(([f, g, h, j]) => l < h && r > f && u < j && v > g)
      )
        continue;
      placed.push([l, u, r, v]);
      if (abs(b) > 50)
        line(
          [
            [x, y],
            [x, y + b],
          ],
          paper,
          2,
        );
      text(x + a, y + b + 9, label, 26);
      break;
    }
  }
  landmarks.forEach(([x, y], i) => pin(x, y, "ABC"[i]));
  return visible;
}
function key(y) {
  for (let [i, [c, t]] of [
    [paper, "Settlement road"],
    [rust, "Freehold freight"],
    [mint, "Foot trail"],
    [blue, "Boat crossing"],
  ].entries()) {
    let x = 1765 + (i % 2) * 290,
      b = y + floor(i / 2) * 53;
    line(
      [
        [x, b],
        [x + 48, b],
      ],
      c,
      5,
      i > 1 ? "6 8" : "none",
    );
    text(x + 62, b + 8, t, 21, c, "start");
  }
}
async function district(i) {
  let [
    code,
    title,
    animal,
    common,
    side,
    view,
    centre,
    road,
    flora,
    scene,
    fauna,
    trip,
    marks,
  ] = regions[i];
  start(
    num(i),
    title,
    (side ? "Freehold" : "Basin and front") + "    /    " + road,
  );
  let p = project(side, view),
    points = drawRoads(side, p, true);
  labelSites(points, side, marks.map(p));
  let x = 1760;
  text(x, 285, "FIELD STOPS", 26, gold, "start");
  marks.forEach(([, , label], j) => {
    pin(x + 23, 354 + j * 65, "ABC"[j]);
    text(x + 68, 364 + j * 65, label, 29, paper, "start");
  });
  text(x, 593, "VEGETATION", 25, gold, "start");
  wrap(x, 650, flora, 28, mint);
  wrap(x, 718, scene, 26);
  text(x, 944, common, 32, gold, "start");
  wrap(x, 1005, fauna, 26);
  text(x, 1234, road, 32, gold, "start");
  wrap(x, 1292, trip, 26);
  key(1560);
  await save(
    code + "-map",
    [{ ...relief(1640, 1440, ...view, side), left: 70, top: 225 }],
    "Local survey    /    " +
      (side ? "North up at the antipode" : "North up at Haven Port") +
      "    •    Solid blue lines trace waterways. Habitat edges are illustrative.",
  );
}
async function network(side) {
  const view = roadViews[side],
    p = project(side, view);
  start(
    "ROAD BOOK",
    side ? "Freehold tracks" : "Basin and crossing roads",
    side ? "Far-side equal-area chart" : "Port-centred equal-area chart",
  );
  let pts = drawRoads(side, p);
  labelSites(pts, side);
  const list = side
    ? [
        [
          "The Keel to Spillway",
          "Follow the Salt road through Saltwake. The south bypass offers a second way out of Switchyard.",
        ],
        [
          "Switchyard to Ash Camp",
          "Take the Dustgate road past the weigh station and Bristlefold.",
        ],
        [
          "Breaker to Spillway",
          "The Drift road skirts the Brine Sea. Leave the truck at Driftbank for Skerry Light.",
        ],
        [
          "Cairn Relay to Driftbank",
          "Walk to Hollow Mile. Take the launch to Skerry Light, then the ferry to the nets.",
        ],
      ]
    : [
        [
          "North coast",
          "Leave Haven Port by the north causeway. Turn west at Breakwater for Net End or east for Reedmarket.",
        ],
        [
          "Western shelf",
          "Net End and Kiln share a shelf road. The Clay link branches inland to the firing yards.",
        ],
        [
          "Southern saddle",
          "Take the ridge road from Kiln to Canopy past Herd Rest. The pass stays clear of the three fronts.",
        ],
        [
          "Eastern river",
          "The shuttle road meets the Market road south of Reedmarket. Continue via High Leaf to Sluice Nine.",
        ],
      ];
  for (let [i, [t, b]] of list.entries()) {
    text(1760, 307 + i * 303, t, 32, gold, "start");
    wrap(1760, 367 + i * 303, b, 27);
  }
  key(1550);
  await save(
    side ? "outer-roads" : "inner-roads",
    [{ ...relief(1640, 1440, ...view, side), left: 70, top: 225 }],
    "Depots link the two charts    /    Breaker, Ash Camp and Spillway appear on both. Use the road finder for distances.",
  );
  return pts.map(([x, y]) => [round(x), round(y)]);
}
async function overview() {
  start(
    "FIELD INDEX",
    "Eight habitats of Haven",
    "Equal-area discs   /   Different scales",
  );
  let base = [];
  for (let side = 0; side < 2; side++) {
    let x = side ? 1765 : 635,
      y = 838,
      k = 525 / (side ? 700 : 336),
      cx = side ? 950 : 600,
      cy = side ? 920 : 600;
    base.push({
      ...relief(1050, 1050, cx, cy, k, side, 525),
      left: x - 525,
      top: y - 525,
    });
    text(
      x,
      272,
      side ? "FREEHOLD    /    64%" : "BASIN AND FRONT    /    36%",
      29,
      gold,
    );
    let p = ([e, n]) => [x + (e - cx) * k, y + (n - cy) * k];
    for (let [j, r] of regions.entries())
      if (r[4] === side) pin(...p(r[6]), num(j), paper, 32);
  }
  for (let [j, r] of regions.entries()) {
    let x = 104 + (j % 4) * 574,
      y = 1461 + floor(j / 4) * 106;
    rect(x - 1, y - 31, 62, 62, tone[j], paper, 31);
    text(x + 30, y + 9, num(j), 25);
    text(x + 83, y + 10, r[1], 32, paper, "start");
  }
  await save(
    "biomes",
    base,
    "North up at each disc centre    •    The outer rims meet. Shading suggests relief and vegetation, not territorial control.",
  );
}
async function main() {
  await overview();
  for (let i = 0; i < 8; i++) await district(i);
  let panels = [await network(0), await network(1)];
  const edges = data.edges.map(({ m, ...rest }) => ({
    ...rest,
    m: round(m * 10) / 10,
  }));
  fs.writeFileSync(
    file("roads.js"),
    "const roadData = " +
      JSON.stringify({ names: data.names, edges, panels }, null, 2) +
      ";\n",
  );
}
if (require.main === module) main();
module.exports = { relief, roadViews };
