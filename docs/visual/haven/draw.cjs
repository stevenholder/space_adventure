const fs = require("fs"),
  { sin, cos, asin, acos, atan2, PI, hypot, round, sqrt } = Math;
const { sites, lines } = require("./anchors.json"),
  R = 1500,
  D = PI / 180;
function globe(x, y) {
  let a = (x - 600) / 560,
    b = (600 - y) / 560,
    r = a * a + b * b,
    k = 2 * sqrt(1 - r);
  return [a * k, b * k, 1 - 2 * r];
}
function geo([x, y, z]) {
  return [atan2(x, z) / D, asin(y) / D];
}
const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0),
  U = globe(879, 746),
  [lon, lat] = geo(U).map((v) => v * D),
  E = [cos(lon), 0, -sin(lon)],
  N = [-sin(lat) * sin(lon), cos(lat), -sin(lat) * cos(lon)];
function local(v) {
  let d = acos(Math.min(1, dot(v, U))),
    k = d ? (R * d) / sin(d) : 0;
  return [round(k * dot(v, E)), round(k * dot(v, N))];
}
for (let s of sites) {
  let v = globe(s.x, s.y);
  s.geo = geo(v);
  s.en = local(v);
}
const freehold = require("./freehold/geography.cjs");
for (const [name, lon, lat] of freehold.newSites) {
  const x = sin(lon * D) * cos(lat * D),
    y = sin(lat * D),
    z = cos(lon * D) * cos(lat * D);
  const factor = 560 / sqrt(2 * (1 + z));
  sites.push({
    name,
    x: 600 + x * factor,
    y: 600 - y * factor,
    geo: [lon, lat],
    t: 6,
  });
}
const sharp = require("sharp");
const palette = [
    "#fff5d6",
    "#80cfff",
    "#ff997b",
    "#91f2bc",
    "#ffd47d",
    "#ffb842",
    "#ff8762",
  ],
  ink = "#102028",
  cream = palette[0],
  gold = palette[4],
  mint = palette[3],
  red = palette[6],
  blue = "#92dfeb";
let a, w, h;
function box(x, y, b, c, f, stroke = "none", width = 1) {
  a +=
    '<rect x="' +
    x +
    '" y="' +
    y +
    '" width="' +
    b +
    '" height="' +
    c +
    '" fill="' +
    f +
    '" stroke="' +
    stroke +
    '" stroke-width="' +
    width +
    '"/>';
}
function begin(W, H, t, sub) {
  w = W;
  h = H;
  a =
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="' +
    w +
    '" height="' +
    h +
    '" font-family="Arial,sans-serif">';
  box(0, 0, w, h, ink);
  txt(42, 68, t, 48);
  txt(w - 42, 62, sub, 23, gold, "end");
}
async function save(name) {
  const source = a + "</svg>";
  if (name !== "Planet") fs.writeFileSync(name + ".svg", source);
  await sharp(Buffer.from(source))
    .webp({ quality: 94, smartSubsample: true })
    .toFile(name + ".webp");
}
function txt(x, y, t, z = 22, c = cream, align = "start") {
  a +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    align +
    '" font-size="' +
    z +
    '" fill="' +
    c +
    '" font-weight="bold" stroke="' +
    ink +
    '" stroke-width="5" stroke-linejoin="round" paint-order="stroke">' +
    t +
    "</text>";
}
function path(l, c, b = 2, d = "", f = "none") {
  a +=
    '<polyline points="' +
    l.map((p) => p.join(",")).join(" ") +
    '" fill="' +
    f +
    '" stroke="' +
    c +
    '" stroke-width="' +
    b +
    '" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="' +
    (d || "none") +
    '"/>';
}
function dotAt(x, y, r, c, s = ink, b = 3) {
  a +=
    '<circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="' +
    r +
    '" fill="' +
    c +
    '" stroke="' +
    s +
    '" stroke-width="' +
    b +
    '"/>';
}
let seed = 9,
  rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const noise = Float32Array.from({ length: 65536 }, rand);
function n(x, y) {
  let i = Math.floor(x),
    j = Math.floor(y),
    u = x - i,
    v = y - j,
    k = (i + j * 256) & 65535;
  u *= u * (3 - 2 * u);
  v *= v * (3 - 2 * v);
  return (
    (noise[k] * (1 - u) + noise[(k + 1) & 65535] * u) * (1 - v) +
    (noise[(k + 256) & 65535] * (1 - u) + noise[(k + 257) & 65535] * u) * v
  );
}
async function ground(W, H, planet) {
  let b = Buffer.alloc(W * H * 3),
    last = new Float32Array(W);
  for (let y = 0; y < H; y++) {
    let prev = 0;
    for (let x = 0; x < W; x++) {
      let z = 0;
      for (let q = 128; q >= 2; q /= 2)
        z += (n(x / q, y / q) - 0.5) * Math.pow(q / 128, 0.65);
      let l = (x / 6 - 150) * D,
        p = (90 - y / 6) * D,
        r = acos(cos(l) * cos(p)),
        u = cos(p) * sin(l),
        v = sin(p);
      let f =
        z * 0.25 + 0.065 * sin(l * 11 + p * 9) + 0.025 * cos(l * 17 - p * 14);
      let sea =
        (hypot((l + 1.03) / 0.89, (p - 0.69) / 0.4) < 1 + f && p < 1.17) ||
        hypot((l - 2.5) / 0.74, (p - 0.08) / 0.59) < 0.85 + f * 1.8;
      let c = planet
        ? sea
          ? [26, 69, 84]
          : r + f * 0.65 > 2.2
            ? [130, 98, 75]
            : r + f * 0.5 > 1.29
              ? [97, 71, 58]
              : u + f < -0.2
                ? [107, 85, 64]
                : [53, 96, 78]
        : x > 930 + z * 100
          ? [94, 77, 58]
          : [47, 86, 73];
      let t = (z - prev + z - last[x]) * 340 + z * 33 + rand() * 8;
      prev = last[x] = z;
      for (let j = 0; j < 3; j++)
        b[(y * W + x) * 3 + j] = Math.max(9, Math.min(220, c[j] + t));
    }
  }
  let img = await sharp(b, { raw: { width: W, height: H, channels: 3 } })
    .png()
    .toBuffer();
  a +=
    '<image x="40" y="100" width="' +
    W +
    '" height="' +
    H +
    '" xlink:href="data:image/png;base64,' +
    img.toString("base64") +
    '"/>';
}
const P = ([x, y, z]) => {
  let [l, p] = geo([x, y, z]);
  return [940 + (l < -150 ? l + 360 : l) * 6, 640 - p * 6];
};
function world([e, n]) {
  let d = hypot(e, n) / R;
  return U.map(
    (u, i) => u * cos(d) + ((e * E[i] + n * N[i]) * sin(d)) / (R * d || 1),
  );
}
const at = (i) => sites[i].en;
const routes = [
  [
    "Market road",
    at(12),
    [-660, 1140],
    [-570, 935],
    [-300, 860],
    [-210, 630],
    at(9),
    [-160, 447],
    [-140, 234],
    [-205, 170],
    [-165, 63],
    [-110, 0],
    [-54, 0],
  ],
  [
    "Filter run",
    at(3),
    [-425, -485],
    at(8),
    [-191, -596],
    [-260, -380],
    [-162, -204],
    [-110, 0],
  ],
  [
    "Freehold supply",
    [54, 0],
    [168, 0],
    [265, 127],
    [490, 164],
    [530, 387],
    [710, 489],
    at(21),
  ],
  [
    "Crown trail",
    at(9),
    [-90, 402],
    [-69, 291],
    [-108, 242],
    [-73, 199],
    [-112, 158],
    [-68, 106],
    [-96, 78],
    [-75, 63],
    [-99, 49],
    [-76, 30],
    [-58, 0],
  ],
  ["Shuttle road", at(3), [-640, 115], [-450, 458], [-570, 935]],
  ["Main deck", [-54, 0], [54, 0]],
  [
    "South track",
    [168, 0],
    [281, -222],
    [235, -530],
    [350, -810],
    [300, -1050],
  ],
];
const river = [
  [430, 1670],
  [340, 1290],
  [224, 1180],
  [210, 804],
  [60, 640],
  [127, 390],
  [35, 240],
  [0, 96],
  [0, 0],
  [0, -110],
  [110, -270],
  [25, -530],
  [91, -735],
  [56, -1100],
];
function route(l, i) {
  let c = [cream, mint, red, gold, "#b2c9cb", cream, red][i];
  path(l, ink, 9);
  path(l, c, 5, i === 3 ? "4 9" : i === 2 || i === 6 ? "14 7" : "");
}
async function planet() {
  begin(
    2240,
    1360,
    "HAVEN    /    Planetary survey",
    "01     •     1,500 m radius     /     North up",
  );
  await ground(2160, 1080, true);
  for (let i = 0; i <= 12; i++) {
    let x = 40 + 180 * i;
    path(
      [
        [x, 100],
        [x, 1180],
      ],
      "#ffffff33",
      1,
    );
    if (i > 0 && i < 12) txt(x, 1170, 30 * i - 150 + "°", 17, cream, "middle");
  }
  for (let i = 1; i < 6; i++) {
    let y = 100 + i * 180;
    path(
      [
        [40, y],
        [2200, y],
      ],
      "#ffffff33",
      1,
    );
    txt(51, y - 8, 90 - 30 * i + "°", 17);
  }
  for (let r of [274.4, 336])
    path(
      Array.from({ length: 361 }, (_, i) =>
        P(globe(600 + r * cos(i * D), 600 + r * sin(i * D))),
      ),
      r < 300 ? mint : gold,
      3,
      "8 8",
    );
  for (let [i, l] of lines.entries()) {
    if (i === 14 || i === 10 || i === 7 || i === 8) continue;
    if (i === 3) {
      lines.push([l[7], l[8]]);
      l = l.slice(0, 6);
    }
    if (i === 9) l = l.slice(0, 2);
    if (i === 13) l = l.slice(1, -1);
    if (i === 11) l = l.slice(1, -1);
    if (i === 12) l = l.slice(1, -2);
    let arr = [];
    for (let j = 1; j < l.length; j++) {
      let [x, y] = l[j - 1],
        [b, c] = l[j];
      for (let k = 0; k <= 80; k++) {
        let p = P(globe(x + ((b - x) * k) / 80, y + ((c - y) * k) / 80));
        if (arr.length && Math.abs(arr.at(-1)[0] - p[0]) > 1000) {
          path(arr, red, 4, "12 6");
          arr = [];
        }
        arr.push(p);
      }
    }
    if (arr.length) {
      path(arr, ink, 7);
      path(
        arr,
        i >= 11 && i < 15 ? red : cream,
        3,
        i >= 11 && i < 15 ? "11 6" : "",
      );
    }
  }
  for (const d of regions) {
    const proj = (p) => P(d.basis.world(p));
    for (const [type, name, ...points] of d.roads)
      if (type !== "foot")
        path(points.map(proj), colors[type], 3, type === "enemy" ? "10 5" : "");
  }
  const join = (d, p, q) =>
    path([P(d.basis.world(p)), P(globe(...q))], red, 3, "11 6");
  join(regions[0], [-408, -780], [284, 893]);
  join(regions[1], [-77, 452], [807, 277]);
  path(river.map(world).map(P), blue, 5);
  routes.forEach(([name, ...l], i) => route(l.map(world).map(P), i));
  path([P(world(routes[6].at(-1))), P(globe(653, 958))], red, 3, "11 6");
  for (const road of freehold.roads) {
    const draw = (segment) =>
      path(
        segment,
        road[0] === "haul" ? red : road[0] === "boat" ? blue : gold,
        3,
        road[0] === "haul" ? "11 6" : "3 7",
      );
    let segment = [];
    for (const pt of freehold.sample(road)) {
      const [lon, lat] = freehold.inverse(pt);
      const p = [940 + (lon < -150 ? lon + 360 : lon) * 6, 640 - lat * 6];
      if (segment.length && Math.abs(segment.at(-1)[0] - p[0]) > 1080) {
        draw(segment);
        segment = [];
      }
      segment.push(p);
    }
    draw(segment);
  }
  const skin = await sharp(Buffer.from(a + "</svg>"))
    .extract({ left: 40, top: 100, width: 2160, height: 1080 })
    .resize(1440, 720)
    .webp({ quality: 85 })
    .toBuffer();
  fs.writeFileSync(
    "surface.js",
    "const texture='data:image/webp;base64," + skin.toString("base64") + "'\n",
  );
  let shifts = [
    [0, 38],
    [0, 31],
    [-18, 7],
    [-15, -14],
    [-14, -9],
    [14, -9],
    [-16, 4],
    [-14, 20],
    [17, 13],
    [16, 34],
    [-16, 7],
    [-15, 20],
    [18, 0],
    [-14, 34],
    [-14, -12],
    [15, -12],
    [0, -20],
    [-16, 6],
    [18, 5],
    [-15, 12],
    [-16, -17],
    [15, -12],
    [17, -8],
    [0, 40],
    [0, 32],
    [15, -12],
    [0, -17],
    [14, -12],
    [15, -12],
    [0, -18],
    [14, -14],
    [-15, -8],
    [0, -18],
  ];
  for (let [i, s] of sites.entries()) {
    let [x, y] = P(globe(s.x, s.y)),
      [dx, dy] = shifts[i],
      c = palette[s.t];
    if (i <= 3 || i === 23) dotAt(x, y, 16, "none", c);
    dotAt(x, y, 9, c);
    txt(
      x + dx,
      y + dy,
      s.name,
      i <= 3 || i === 23 ? 25 : 21,
      c,
      dx < 0 ? "end" : dx ? "start" : "middle",
    );
  }
  for (let [x, y, t] of [
    [350, 348, "N O R T H   S O U N D"],
    [427, 1038, "C I N D E R   R I M"],
    [1720, 365, "O U T E R   R A N G E"],
    [1580, 934, "S A L T   C A L D E R A"],
    [1430, 746, "M I S T W O O D"],
  ])
    txt(x, y, t, 19, "#c7ccc0");
  txt(42, 1236, "24%   Protected basin", 25, mint);
  txt(440, 1236, "12%   Shifting front", 25, gold);
  txt(810, 1236, "64%   Freehold territory", 25, red);
  txt(
    2194,
    1236,
    "Solid   /   colonial road      •      Dashed   /   Freehold track",
    23,
    cream,
    "end",
  );
  txt(
    42,
    1302,
    "Full globe, 30° grid   •   Edges join at 150° W. Areas stretch near the poles. Dashed rings mark the two control boundaries.",
    22,
    blue,
  );
  await save("Planet");
}

const colors = { road: cream, aid: mint, enemy: red, foot: gold, boat: blue };
function basis(index) {
  const s = sites[index],
    u = globe(s.x, s.y),
    [l, p] = s.geo.map((a) => a * D);
  const e = [cos(l), 0, -sin(l)],
    n = [-sin(p) * sin(l), cos(p), -sin(p) * cos(l)];
  return {
    local(id) {
      const site = sites[id],
        v = globe(site.x, site.y),
        d = acos(Math.min(1, dot(v, u)));
      return id === index
        ? [0, 0]
        : [e, n].map((b) => round((dot(b, v) * R * d) / sin(d)));
    },
    world([x, y]) {
      const d = hypot(x, y) / R;
      return u.map(
        (v, i) => v * cos(d) + ((x * e[i] + y * n[i]) * sin(d)) / (R * d || 1),
      );
    },
  };
}
const regions = [
  {
    key: "iron",
    title: "Iron Pass",
    ids: [11, 6, 7, 17, 20, 2],
    origin: [1000, 1070],
    art: ["clay", "axle", "redcut", "iron", "ash", "ironair"],
    roads: [
      [
        "road",
        "Firing road",
        11,
        [810, 403],
        [624, 298],
        [380, 457],
        [255, 433],
        6,
        [167, 228],
        [118, 142],
        [181, 95],
        [125, 0],
        [72, 0],
      ],
      [
        "aid",
        "Truss run",
        2,
        [465, -378],
        7,
        [152, -468],
        [228, -314],
        [109, -182],
        [125, 0],
      ],
      ["road", "Kiln bypass", 11, [832, 105], [795, -108], 2],
      ["road", "Tow link", 2, [305, 4], [380, 197], [255, 433]],
      [
        "enemy",
        "Ash convoy",
        20,
        [-670, 622],
        [-470, 680],
        [-373, 487],
        [-208, 366],
        [-292, 197],
        [-155, 0],
        [-72, 0],
      ],
      [
        "enemy",
        "Rim track",
        [-155, 0],
        [-260, -120],
        [-168, -369],
        [-370, -537],
        [-408, -780],
      ],
      [
        "foot",
        "Cable stairs",
        6,
        [92, 220],
        [69, 154],
        [115, 125],
        [84, 88],
        [117, 65],
        [84, 29],
        [84, -16],
        [-88, -16],
        [-88, 0],
      ],
      ["road", "Trestle", [-72, 0], [72, 0]],
    ],
    compounds: [
      [
        [
          ["Pottery", -28, 22, 22, 14],
          ["Kiln A", 2, 22, 14, 14],
          ["Kiln B", 22, 22, 14, 14],
          ["Market", -18, -24, 30, 12],
          ["Clay", 29, -29, 20, 12],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [60, 0],
          ],
          [
            [2, 0],
            [4, -28],
            [11, -40],
            [48, -40],
            [50, 0],
          ],
        ],
      ],
      [
        [
          ["Shop", -26, 24, 25, 18],
          ["Hoist", 16, 23, 24, 15],
          ["Tow pad", -31, -24, 26, 15],
          ["Parts", 21, -32, 19, 12],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [40, 0],
            [48, 16],
            [48, 50],
          ],
          [
            [0, 0],
            [0, -50],
          ],
        ],
      ],
      [
        [
          ["Truss A", -22, 32, 49, 9],
          ["Truss B", -22, 16, 49, 9],
          ["Crane", 23, 23, 10, 20],
          ["Welding", -22, -28, 33, 17],
          ["Cabins", 32, -30, 20, 14],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [43, 0],
            [43, 50],
          ],
          [
            [10, 0],
            [10, -50],
          ],
        ],
      ],
      [
        [
          ["Wheel", -24, 30, 24, 21],
          ["Stores", 15, 27, 30, 17],
          ["Radio", 42, 32, 9, 9],
          ["Cases", -19, -23, 26, 12],
          ["Repair", 26, -26, 24, 18],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [60, 0],
          ],
          [
            [-45, 0],
            [-45, -41],
            [0, -41],
            [0, 0],
          ],
        ],
      ],
    ],
    span: 144,
    width: 12,
    deck: 44,
    walk: 34,
    supports: [-24, 24],
    buildings: [
      ["Switch house", 101, 23, 24, 14],
      ["Tow bay", 120, -31, 34, 14],
      ["Barricade", -109, 18, 21, 8],
    ],
  },
  {
    key: "narrows",
    title: "The Narrows",
    ids: [10, 4, 5, 16, 19, 1],
    origin: [1200, 850],
    art: ["net", "bell", "life", "narrows", "breaker", "narrowsair"],
    roads: [
      [
        "road",
        "Net road",
        10,
        [-747, -743],
        [-704, -498],
        [-522, -414],
        [-470, -255],
        4,
        [-290, -142],
        [-184, -93],
        [0, -110],
        [0, -84],
      ],
      [
        "aid",
        "Ambulance run",
        1,
        [222, -478],
        [304, -285],
        5,
        [246, -156],
        [142, -108],
        [0, -110],
      ],
      ["road", "Coast bus", 10, [-561, -717], [-345, -565], 1],
      ["road", "Quay link", 1, [-103, -379], [0, -248], [0, -110]],
      [
        "enemy",
        "Depot ramp",
        19,
        [-77, 452],
        [-173, 312],
        [-59, 230],
        [0, 125],
        [0, 84],
      ],
      [
        "boat",
        "Skiff lane",
        19,
        [-396, 416],
        [-499, 238],
        [-512, 56],
        [-340, 21],
        [-183, 4],
        [0, 0],
        [210, 7],
        [380, 14],
      ],
      ["foot", "Pier path", 5, [280, -71], [174, -77], [72, -68], [19, -84]],
      ["road", "Lift causeway", [0, -84], [0, 84]],
    ],
    compounds: [
      [
        [
          ["Fish hall", -21, 18, 28, 13],
          ["Pier", 16, 32, 12, 31],
          ["Nets", 38, 19, 16, 11],
          ["Homes", -24, -22, 32, 16],
          ["Bus", 29, -24, 23, 12],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [60, 0],
          ],
          [
            [1, 0],
            [1, -50],
          ],
        ],
      ],
      [
        [
          ["Horn", -21, 20, 18, 18],
          ["Radio", 21, 18, 14, 14],
          ["Watch", -25, -24, 24, 16],
          ["Bunks", 25, -23, 26, 14],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [60, 0],
          ],
          [
            [0, 0],
            [0, -50],
          ],
        ],
      ],
      [
        [
          ["Pontoon", -20, 33, 12, 29],
          ["Ramp", 14, 19, 20, 10],
          ["Triage A", -22, -23, 30, 17],
          ["Triage B", 24, -23, 30, 17],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [60, 0],
          ],
          [
            [0, 0],
            [0, -50],
          ],
        ],
      ],
      [
        [
          ["Fuel", -26, 26, 25, 12],
          ["Hoist", 9, 17, 16, 12],
          ["Shelter", 35, 25, 21, 16],
          ["Dock", -12, -26, 42, 11],
          ["Mast", 35, -21, 9, 9],
        ],
        [
          [
            [-60, 0],
            [0, 0],
            [60, 0],
          ],
          [
            [23, 0],
            [23, -12],
          ],
        ],
      ],
    ],
    span: 168,
    width: 12,
    deck: 8,
    lift: 18,
    supports: [-24, 24],
    buildings: [
      ["Signal", 23, -102, 16, 20],
      ["Triage", -30, -110, 26, 14],
      ["North stop", -23, 109, 14, 21],
    ],
  },
];
for (const d of regions) {
  d.basis = basis(d.ids[3]);
  d.nodes = d.ids.map((id, j) => ({
    name: sites[id].name,
    geo: sites[id].geo,
    en: d.basis.local(id),
    art: d.art[j] || null,
  }));
  d.roads = d.roads.map(([kind, name, ...l]) => [
    kind,
    name,
    ...l.map((p) => (typeof p === "number" ? d.basis.local(p) : p)),
  ]);
}
function grid(x, y, b, c, g) {
  for (let i = x; i <= x + b; i += g)
    path(
      [
        [i, y],
        [i, y + c],
      ],
      "#ffffff2b",
      1,
    );
  for (let j = y; j <= y + c; j += g)
    path(
      [
        [x, j],
        [x + b, j],
      ],
      "#ffffff2b",
      1,
    );
}
function clip(id, x, y, b, c) {
  a +=
    '<clipPath id="' +
    id +
    '"><rect x="' +
    x +
    '" y="' +
    y +
    '" width="' +
    b +
    '" height="' +
    c +
    '"/></clipPath><g clip-path="url(#' +
    id +
    ')">';
}
function road(l, k) {
  path(l, ink, 10);
  path(
    l,
    colors[k],
    5,
    k === "enemy"
      ? "16 8"
      : k === "foot"
        ? "3 9"
        : k === "boat"
          ? "21 6 3 6"
          : "",
  );
}
const distance = (l) =>
  round(
    l.slice(1).reduce((s, [x, y], i) => s + hypot(x - l[i][0], y - l[i][1]), 0),
  );
async function district(d) {
  const iron = d.key === "iron",
    [x, y] = d.origin,
    m = ([u, v]) => [x + u * 0.85, y - v * 0.85];
  begin(
    2440,
    1880,
    d.title + "    /    Approaches",
    "01    •    200 m grid    /    North at crossing ↑",
  );
  clip("area", 40, 100, 1960, 1660);
  box(40, 100, 1960, 1660, iron ? "#785445" : "#35554e");
  for (let j = 0; j < 74; j++) {
    let l = [];
    for (let i = 0; i < 1720; i += 9)
      l.push([
        j * 32 +
          120 * sin(i / 177 + j * 0.16) +
          22 * cos(i / 42 + j * 0.27) +
          rand() * 5,
        90 + i,
      ]);
    path(l, j % 4 ? "#f0d69b32" : "#171c2566", j % 4 ? 2 : 5);
  }
  for (let i = 0; i < 1200; i++) {
    let u = rand() * 2000,
      v = rand() * 1800;
    path(
      [
        [u - 7, v],
        [u, v - 10],
        [u + 7, v],
      ],
      iron ? "#ffc48540" : "#132c3280",
      2,
    );
  }
  const seam = iron
    ? [
        [43, 1210],
        [-20, 850],
        [-92, 605],
        [-16, 420],
        [18, 210],
        [0, 70],
        [0, 0],
        [-5, -115],
        [-50, -334],
        [38, -599],
        [-80, -990],
      ]
    : [
        [-1590, 303],
        [-975, 174],
        [-682, 202],
        [-512, 56],
        [-340, 21],
        [-180, 4],
        [0, 0],
        [207, 6],
        [380, 14],
        [640, 91],
        [1030, 180],
      ];
  for (let [c, b] of [
    [iron ? "#ad7e54" : "#8ccac2", 130],
    [iron ? "#4a3332" : "#398193", 112],
    [iron ? "#241f26" : "#17475d", 90],
  ])
    path(seam.map(m), c, b);
  if (!iron) {
    path(
      [
        [-429, 1220],
        [-518, 742],
        [-426, 489],
        [-493, 238],
        [-512, 56],
      ].map(m),
      "#17475d",
      166,
    );
    path(
      [
        [-493, 238],
        [-396, 416],
        [-235, 540],
      ].map(m),
      "#17475d",
      79,
    );
    path(
      [
        [-1480, 150],
        [-1240, -200],
        [-1010, -397],
        [-952, -731],
      ].map(m),
      "#26647a",
      113,
    );
  }
  grid(x - 1700, y - 1360, 3400, 2720, 170);
  for (let [k, , ...l] of d.roads) road(l.map(m), k);
  a += "</g>";
  for (let [i, s] of d.nodes.entries()) {
    let [u, v] = m(s.en),
      c =
        i === 4
          ? red
          : i === 0
            ? gold
            : i === 3
              ? cream
              : iron
                ? "#ffae8d"
                : blue;
    dotAt(u, v, 24, ink, c, 4);
    txt(u, v + 8, i === 5 ? "H" : i + 1, 23, c, "middle");
    let side = u > 1670 || i === 1 ? -1 : 1;
    txt(u + side * 28, v - 31, s.name, 29, c, side < 0 ? "end" : "start");
  }
  const tags = iron
    ? [
        [375, 901, "Cinder rim"],
        [1192, 379, "Basalt steps"],
        [660, 1586, "To Switchyard ↓"],
        [1450, 1610, "Ironstone bench"],
      ]
    : [
        [336, 645, "Outer sound"],
        [603, 938, "West buoy"],
        [1711, 768, "East shoal"],
        [1327, 465, "North shelf"],
      ];
  for (let [u, v, t] of tags) txt(u, v, t, 23, blue);
  let z = 2030;
  txt(z, 170, "FIELD INDEX", 25, gold);
  d.nodes.forEach((s, i) => {
    txt(z, 242 + i * 103, (i === 5 ? "H" : i + 1) + "    " + s.name, 26);
    txt(z, 277 + i * 103, "E " + s.en[0] + "    N " + s.en[1] + " m", 21, blue);
  });
  txt(z, 913, "ROUTE LENGTHS", 25, gold);
  d.roads.forEach(([k, t, ...l], i) => {
    let Y = 985 + 77 * i;
    road(
      [
        [z, Y],
        [z + 55, Y],
      ],
      k,
    );
    txt(z + 71, Y + 6, t, 21);
    txt(2406, Y + 6, distance(l) + " m", 19, colors[k], "end");
  });
  path(
    [
      [z, 1680],
      [z + 340, 1680],
    ],
    cream,
    6,
  );
  txt(z, 1722, "0", 21);
  txt(z + 340, 1722, "400 m", 21, cream, "end");
  txt(
    42,
    1830,
    "Roads in ivory and green    /    Freehold freight in coral    /    Gold dots for walking" +
      (iron
        ? "    /    Black fissure marks the dry ravine"
        : "    /    Blue dashes for boats"),
    24,
    blue,
  );
  await save(d.key + "-district");
}
async function plots(d) {
  begin(
    2000,
    1870,
    d.title + "    /    Field sites",
    "02    •    10 m grid    /    North up ↑",
  );
  d.compounds.forEach(([list, roads], i) => {
    const x = 520 + (i % 2) * 960,
      y = 550 + Math.floor(i / 2) * 850,
      j = [0, 1, 2, 4][i],
      s = d.nodes[j],
      c = [gold, mint, mint, red][i],
      m = ([u, v]) => [x + 7 * u, y - 7 * v];
    txt(x - 430, y - 380, j + 1 + "    " + s.name, 32, c);
    clip("panel" + i, x - 420, y - 350, 840, 700);
    box(x - 420, y - 350, 840, 700, d.key === "iron" ? "#63483e" : "#355348");
    if (d.key === "narrows")
      box(
        x - 420,
        i === 3 ? y + 112 : y - 350,
        840,
        i === 3 ? 238 : 166,
        "#1d526a",
      );
    grid(x - 420, y - 350, 840, 700, 70);
    for (let l of roads) {
      path(l.map(m), ink, 61);
      path(l.map(m), "#97866d", 56);
      path(l.map(m), cream, 2, "12 10");
    }
    for (let [t, u, v, b, h] of list) {
      const [X, Y] = m([u, v]);
      if (/Kiln|Horn|Wheel/.test(t)) dotAt(X, Y, b * 3.5, "#162932", c, 4);
      else box(X - b * 3.5, Y - h * 3.5, 7 * b, 7 * h, "#162932", c, 4);
      txt(X, Y + 7, t, 20, cream, "middle");
    }
    dotAt(x, y, 6, gold);
    txt(x - 400, y + 334, "E " + s.en[0] + "   N " + s.en[1], 19, blue);
    a += "</g>";
  });
  txt(
    90,
    1837,
    "Gold dot    /    compound origin        •        8 m service lanes        •        Footprint centres and dimensions in " +
      d.key +
      ".json",
    24,
  );
  await save(d.key + "-sites");
}
async function works(d) {
  const iron = d.key === "iron",
    m = ([u, v]) => [530 + u * 3.2, 640 - v * 3.2];
  begin(
    2100,
    1280,
    d.title + "    /    Crossing works",
    "03    •    10 m plan grid   /   North up ↑",
  );
  box(50, 160, 960, 960, iron ? "#78564a" : "#3c594d");
  const gap = iron
    ? [
        [0, 150],
        [-16, 74],
        [0, 0],
        [12, -107],
        [4, -150],
      ]
    : [
        [-150, 4],
        [-60, 0],
        [0, 0],
        [92, 3],
        [150, 0],
      ];
  clip("gap", 50, 160, 960, 960);
  path(gap.map(m), iron ? "#b28253" : "#63aaa9", iron ? 434 : 522);
  path(gap.map(m), iron ? "#28212a" : "#20576f", iron ? 389 : 481);
  grid(50, 160, 960, 960, 32);
  if (iron) {
    path(
      [
        [-150, 0],
        [150, 0],
      ].map(m),
      "#96856a",
      39,
    );
    path(
      [
        [84, 52],
        [84, -16],
        [-88, -16],
        [-88, 0],
      ].map(m),
      gold,
      8,
    );
  } else {
    path(
      [
        [0, 150],
        [0, -150],
      ].map(m),
      "#96856a",
      39,
    );
    path(
      [
        [-150, 0],
        [150, 0],
      ].map(m),
      blue,
      6,
      "15 8",
    );
  }
  const len = d.span * 3.2;
  box(
    530 - (iron ? len / 2 : 19.2),
    640 - (iron ? 19.2 : len / 2),
    iron ? len : 38.4,
    iron ? 38.4 : len,
    "#636e6a",
    cream,
    3,
  );
  for (let v of d.supports) {
    let [x, y] = m(iron ? [v, 0] : [0, v]);
    box(
      x - (iron ? 5 : 33),
      y - (iron ? 27 : 6),
      iron ? 10 : 66,
      iron ? 54 : 12,
      iron ? red : blue,
    );
  }
  for (let [t, u, v, b, h] of d.buildings) {
    box(...m([u - b / 2, v + h / 2]), b * 3.2, h * 3.2, ink, gold, 3);
    txt(...m([u, v + h / 2 + 4]), t, 19, cream, "middle");
  }
  a += "</g>";
  txt(83, 215, iron ? "Dry ravine" : "North landing", 24);
  txt(
    83,
    1080,
    iron ? "Gold   /   inspection walk" : "South landing",
    22,
    gold,
  );
  txt(1080, 214, iron ? "SOUTH ELEVATION" : "WEST ELEVATION", 28, gold);
  const base = 789,
    top = base - d.deck * 6;
  box(1080, base, 964, 67, iron ? "#52362d" : "#266680");
  for (let x of [1080, iron ? 1886 : 1940])
    box(x, top, iron ? 158 : 104, base - top, "#74675b");
  const X = (v) => 1562 + v * 4.5;
  for (let v of d.supports)
    box(
      X(v) - 10,
      iron ? top : top - 210,
      20,
      iron ? 264 : 258,
      iron ? "#a9917c" : "#73b7d8",
    );
  path(
    [
      [X(-d.span / 2), top],
      [X(d.span / 2), top],
    ],
    cream,
    12,
  );
  if (iron) {
    for (let v = -72; v < 72; v += 12)
      path(
        [
          [X(v), top],
          [X(v + 6), top + 43],
          [X(v + 12), top],
        ],
        red,
        6,
      );
    path(
      [
        [X(-88), top + 60],
        [X(88), top + 60],
      ],
      gold,
      5,
    );
    for (let v of [-72, 72]) box(X(v) - 8, top, 16, 264, "#a9917c");
  } else
    path(
      [
        [X(-24), top - 108],
        [X(24), top - 108],
      ],
      gold,
      9,
      "12 9",
    );
  txt(
    1562,
    380,
    iron ? "3 × 48 m fixed spans" : "60 m  /  48 m lift  /  60 m",
    29,
    cream,
    "middle",
  );
  txt(
    1562,
    430,
    iron ? "Deck +44 m    •    Walk +34 m" : "Deck +8 m    •    Raised +26 m",
    22,
    blue,
    "middle",
  );
  txt(
    1080,
    924,
    iron ? "Datum   /   ravine floor" : "Datum   /   mean sea level",
    23,
  );
  txt(
    1080,
    986,
    iron
      ? "Axle tows stalled loads to the east turnout."
      : "Keep the boat lane clear before cycling the lift.",
    22,
  );
  txt(
    1080,
    1032,
    iron
      ? "Red Cut replaces a damaged section from the east."
      : "Gold dashes mark the raised deck position.",
    22,
  );
  txt(
    50,
    1210,
    "12 m roadway    •    Elevation has 1.33× vertical exaggeration. Check grades, clearance and turning space in engine.",
    24,
    blue,
  );
  await save(d.key + "-works");
}
async function build() {
  await planet();
  for (let d of regions) {
    await district(d);
    await plots(d);
    await works(d);
    fs.writeFileSync(
      d.key + ".json",
      JSON.stringify({ ...d, basis: undefined, radius: R }, null, 2) + "\n",
    );
  }
  fs.writeFileSync(
    "locations.js",
    "const sites = " +
      JSON.stringify(
        sites.map(({ name, geo, t }) => ({ name, geo, t })),
        null,
        2,
      ) +
      "\n",
  );
}
build();
