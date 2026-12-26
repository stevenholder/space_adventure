const sharp = require("sharp"),
  fs = require("fs");
const ink = "#102028",
  paper = "#fff2d6",
  gold = "#ffd180",
  aqua = "#94dacf",
  red = "#ff9075";
let s, X, Y, K, C;
function box(x, y, w, h, c, stroke = "none", b = 1) {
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
    stroke +
    '" stroke-width="' +
    b +
    '"/>';
}
function label(x, y, t, z = 22, c = paper, align = "middle") {
  s +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    align +
    '" fill="' +
    c +
    '" font-size="' +
    z +
    '" font-weight="bold" stroke="' +
    ink +
    '" stroke-width="5" stroke-linejoin="round" paint-order="stroke">' +
    t +
    "</text>";
}
function line(l, c, b, d = "none") {
  s +=
    '<polyline points="' +
    l.map((v) => v.join(",")).join(" ") +
    '" fill="none" stroke="' +
    c +
    '" stroke-width="' +
    b +
    '" stroke-dasharray="' +
    d +
    '" stroke-linejoin="round" stroke-linecap="round"/>';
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
const P = ([x, y]) => [X + x * K, Y - y * K];
const route = (l, c, b, d) => line(l.map(P), c, b * K, d);
const title = (x, y, t, z, c) => label(...P([x, y]), t, z, c);
function block(x, y, w, h, c, edge = paper, angle = 0) {
  const [u, v] = P([x, y]);
  s += '<g transform="rotate(' + angle + " " + u + " " + v + ')">';
  box(u - (w * K) / 2, v - (h * K) / 2, w * K, h * K, c, edge, 2);
  s += "</g>";
}
function start(d, name, sub) {
  C = d.color;
  s =
    '<svg xmlns="http://www.w3.org/2000/svg" width="2240" height="1660" font-family="Arial,sans-serif">';
  box(0, 0, 2240, 1660, ink);
  label(42, 72, d.name + "    /    " + name, 46, paper, "start");
  label(2190, 66, sub, 24, C, "end");
}
function clip() {
  s +=
    '<clipPath id="map"><rect x="40" y="116" width="1510" height="1420"/></clipPath><g clip-path="url(#map)">';
}
function note(i, t, desc, step = 145, col = C) {
  let y = 193 + i * step;
  label(1600, y, t, 27, col, "start");
  desc
    .split("|")
    .forEach((v, j) => label(1600, y + 40 + j * 31, v, 21, paper, "start"));
}
function grid(g) {
  for (let i = -70; i <= 70; i++) {
    let v = i * g;
    route(
      [
        [v, -75 * g],
        [v, 75 * g],
      ],
      "#ffffff26",
      1 / K,
    );
    route(
      [
        [-75 * g, v],
        [75 * g, v],
      ],
      "#ffffff26",
      1 / K,
    );
  }
}
function ruler(n) {
  line(
    [
      [1600, 1460],
      [1600 + n * K, 1460],
    ],
    paper,
    5,
  );
  label(1600, 1506, "0", 20, paper, "start");
  label(1600 + n * K, 1506, n + " m", 20, paper, "end");
}
function terrain(d) {
  let val = 183,
    rand = () => (val = (val * 16807) % 2147483647) / 2147483647;
  const rock = d.id === "league";
  box(
    40,
    116,
    1510,
    1420,
    rock ? "#744f3c" : d.id === "assembly" ? "#215452" : "#1c4c62",
  );
  for (let i = 0; i < 45; i++) {
    let l = [];
    for (let j = 0; j < 1650; j += 12)
      l.push(
        rock
          ? [
              i * 40 +
                55 * Math.cos(j / 118 + i * 0.2) +
                12 * Math.sin(j / 39) +
                rand() * 8,
              j,
            ]
          : [j, 100 + i * 34 + 24 * Math.cos(j / 127 + i * 0.52) + rand() * 4],
      );
    line(l, rock ? "#f3d68c44" : "#92f5f51c", 2);
  }
}
async function save(name, footer) {
  label(42, 1610, footer, 22, aqua, "start");
  s += "</svg>";
  fs.writeFileSync(name + ".svg", s + "\n");
  await sharp(Buffer.from(s))
    .webp({ quality: 95, smartSubsample: true })
    .toFile(name + ".webp");
}
const views = [];
const layout = {
  compact: [1154, 673, 14],
  league: [842, 665, 12],
  assembly: [1095, 626, 15],
};
async function compound(d) {
  start(d, "Compound", "02   •   5 m grid   /   Local +Z ↑");
  [X, Y, K] = layout[d.id];
  clip();
  terrain(d);
  const group = (t) => d.props.filter((p) => p[0] === t);
  const place = (type, w, h, c, edge = paper) =>
    group(type).forEach(([, x, y, , a]) => block(x, y, w, h, c, edge, -a));
  if (d.id === "compact") {
    block(0, 7, 35, 36, "#476678", ink);
    block(-10.8, -2, 13.2, 14, "#1c4c62", "#1c4c62");
    block(-27.5, 19, 30, 24, "#476678", ink);
    route(
      [
        [0, -68],
        [0, 14],
      ],
      "#7696a0",
      6,
    );
    route(
      [
        [-34, -38],
        [-24, -19],
        [-24, 9],
        [-1, 9],
      ],
      "#91a7a7",
      5,
    );
    route(
      [
        [-34, -38],
        [-64, -35],
      ],
      "#91a7a7",
      6,
    );
    place("depot", 10, 8, "#254359", C);
    place("watch", 8, 9, "#254359", C);
    place("refuge", 9, 4, "#26465a");
    place("cradle", 6, 3, "#694e36", gold);
    place("launch", 5, 2, "#be6632", gold);
    route(
      [
        [-9.3, 10.39],
        [-9.3, -2.59],
      ],
      gold,
      0.28,
      "5 5",
    );
    circle(...P([-9.3, 3.9]), 6.49 * K, gold, "none", 2);
    title(-13, -7, "Hoist sweep", 18, gold);
    title(-37, -14, "Refuge");
    title(0, -49, "↑ Causeway");
    title(-32, 4, "Watch deck", 19);
    title(-24, -5, "Sea walk", 18);
    title(0, 33, "N O R T H   S O U N D", 22, aqua);
  } else if (d.id === "league") {
    block(-2, 0, 32, 41, "#6a594c", ink, -17.325);
    route(
      [
        [64, 20],
        [11.456, 3.573],
        [0, 0],
        [-4.94, 22.552],
        [-9, 33],
      ],
      "#b69670",
      4,
    );
    route(
      [
        [0, 0],
        [1.84, -19.33],
        [8.689, -41.286],
        [-11, -48],
      ],
      "#baa07e",
      5,
    );
    for (let j = 0; j < 5; j++)
      route(
        [
          [-46, 27 + j * 3],
          [-23, 31 + j * 3],
          [-4, 33 + j * 3],
          [17, 27 + j * 3],
        ],
        "#ceb181",
        1,
      );
    route(
      [
        [-15.36, 30.28],
        [-8.72, 8.97],
      ],
      ink,
      3,
    );
    route(
      [
        [-15.36, 30.28],
        [-8.72, 8.97],
      ],
      gold,
      1.7,
      "6 5",
    );
    place("works", 10, 9, "#603631", C);
    place("bunker", 5, 4, "#4f3b2b");
    place("sawshed", 10, 6, "#493832");
    place("bays", 9, 6, "#4f3b2b");
    place("trestle", 2.5, 2, "#795d48", gold);
    title(-25, 41, "Upper bench");
    title(-33, 19, "Ore conveyor", 21, gold);
    title(-30, 9, "Hopper");
    title(32, 13, "To Haven Port →");
    title(26, -17, "Saw shed");
    title(-20, -27, "Plate crane");
    place("furnace", 2.4, 2.4, "#c77838", gold);
    title(33, -48, "Hot shop");
    title(39, 33, "C I N D E R   R I M", 23, aqua);
  } else {
    for (const [, x, y] of group("bluff"))
      circle(...P([x, y]), 6 * K, "#233c38", "#384c41");
    for (const [, x, y] of group("falls")) {
      circle(...P([x, y]), 4 * K, aqua, "#3b8786");
      circle(...P([x, y]), 2.8 * K, aqua, "none", 4);
    }
    for (const [, x, y] of group("crown"))
      circle(...P([x, y]), 2.2 * K, "#48704f", "#315745");
    route(
      [
        [-67, 24],
        [-18, 6.2],
        [2.84, -0.975],
      ],
      "#ac8759",
      4,
    );
    route(
      [
        [-50, 5],
        [-28.55, -9.225],
        [-6.18, -16.91],
        [-3, -18],
      ],
      "#ac8759",
      4,
    );
    route(
      [
        [-8.44, -10.1],
        [-12.3, -21.36],
      ],
      "#ac8759",
      5,
    );
    place("deck", 6, 6, "#a08257", "#705b44");
    place("house", 5.5, 5.8, "#326e68", C);
    place("lab", 7, 6, "#2c4548");
    place("seedhouse", 6, 5, "#704f35");
    place("stall", 4, 2, "#7c5937");
    place("stairs", 3, 3, "#d1ac76");
    title(-42, 21, "Ford trail");
    title(-37, -32, "Bluffs");
    title(4, -42, "Three spillways", 22, aqua);
    title(14, 15, "North wing");
    title(21, -6, "East wing");
    title(9, -15, "South wing");
    title(-30, 12, "Low walk", 19);
  }
  grid(5);
  place("rampart", d.id === "compact" ? 5.9 : 3.95, 0.55, "#c4afa1", "#dec7ac");
  for (const type of ["gate", "arch", "seagate"])
    place(type, 5, 0.65, "#c67d42", gold);
  const [, lx, ly] = group("landing")[0],
    [, vx, vy] = group("liftdeck")[0] || group("liftyard")[0];
  for (const [x, y, r] of [
    [lx, ly, 14],
    [vx, vy, 8],
  ]) {
    circle(...P([x, y]), r * K, C, "#283d47", 4);
    circle(...P([x, y]), (r - 1.5) * K, "#8aacae", "none", 2);
  }
  title(vx, vy, "LIFT", 21);
  title(lx, ly - 6, d.ship, 23, C);
  place("kiosk", 1.5, 1.5, gold);
  for (const [i, stop] of d.stops.entries()) {
    const [x, y] = P(stop.en);
    circle(x, y, 23, C, ink, 4);
    label(x, y + 8, "0" + (i + 1), 21);
  }
  s += "</g>";
  d.stops.forEach(({ title, en }, i) =>
    note(
      i,
      "0" + (i + 1) + "    " + title,
      "−X   " + en[0].toFixed(1) + " m       Z   " + en[1].toFixed(1) + " m",
      143,
    ),
  );
  note(
    6,
    "Shuttle / " + d.ship,
    "Pad height   +" +
      group("landing")[0][3] +
      " m   •   Lift marked separately.",
    143,
    gold,
  );
  note(
    7,
    "Origin",
    "Local zone centre at (0, 0).|Right is game −X. Up is game +Z.",
    143,
    gold,
  );
  ruler(25);
  await save(
    d.id + "-site",
    "Numbered views match the atlas. Pin centres follow the zone data. Floor edges, approach paths and terrain are schematic.",
  );
}
async function rooms(d) {
  start(d, "Workspaces", "03    •    Proposed fit-out    /    1 m grid");
  require("./rooms.json")[d.id].forEach(
    ([name, w, h, job, fixtures, walk], i) => {
      const x = 40 + (i % 2) * 1090,
        y = 122 + Math.floor(i / 2) * 720;
      box(x, y, 1060, 690, "#1a323b");
      label(x + 28, y + 48, "0" + (i + 1) + "   " + name, 29, C, "start");
      label(x + 1020, y + 48, w + " × " + h + " m", 23, paper, "end");
      K = Math.min(760 / w, 492 / h);
      X = x + 530 - (K * w) / 2;
      Y = y + 352 + (K * h) / 2;
      box(X, Y - h * K, w * K, h * K, "#3b5054", paper, 5);
      for (let j = 1; j < w; j++)
        route(
          [
            [j, 0],
            [j, h],
          ],
          "#ffffff26",
          1 / K,
        );
      for (let j = 1; j < h; j++)
        route(
          [
            [0, j],
            [w, j],
          ],
          "#ffffff26",
          1 / K,
        );
      for (let [t, a, b, m, n] of fixtures) {
        block(a, b, m, n, "#152931", C);
        title(
          a,
          b - 6 / K,
          t,
          Math.min(21, (m * K) / Math.max(t.length * 0.55, 1.2)),
          paper,
        );
      }
      route(
        [
          [w / 2 - 0.85, 0],
          [w / 2 + 0.85, 0],
        ],
        "#1a323b",
        9 / K,
      );
      route(walk, gold, 5 / K, "8 8");
      circle(...P(walk.at(-1)), 6, gold, gold);
      label(x + 530, y + 652, job, 22, paper);
    },
  );
  await save(
    d.id + "-rooms",
    "Each view faces in from its entrance. Gold dots trace a task. Dimensions are proposed planning envelopes, independent of mesh bounds.",
  );
}
async function area(d) {
  const crossing = require("../" + d.front + ".json");
  const nodes =
    crossing.nodes || [12, 9, 8, 18, 21, 3].map((i) => crossing.sites[i]);
  const roads =
    crossing.roads ||
    crossing.routes.map(([name, ...l], i) => [
      ["road", "aid", "enemy", "foot", "road", "road", "enemy"][i],
      name,
      ...l,
    ]);
  const isSea = d.id === "compact",
    isRock = d.id === "league";
  const [g, x, y] = isSea
    ? [0.89, 1030, 690]
    : isRock
      ? [0.69, 755, 881]
      : [0.62, 790, 1000];
  K = g;
  X = x;
  Y = y;
  start(d, d.area, "01    •    Crossing grid    /    200 m    /    N ↑");
  clip();
  terrain(d);
  if (isSea) {
    const banks = [
      [-1320, 85],
      [-650, 65],
      [-455, 25],
      [-200, 0],
      [200, 0],
      [575, 28],
      [780, 135],
    ];
    route(
      banks.map(([e, n]) => [e, n - 640]),
      "#415b51",
      1150,
    );
    route(
      banks.map(([e, n]) => [e, n + 540]),
      "#495954",
      954,
    );
    route(
      [
        [-235, 540],
        [-396, 416],
        [-499, 238],
        [-575, 62],
      ],
      "#1c4c62",
      155,
    );
    route(
      [
        [-1120, -165],
        [-940, -750],
      ],
      "#1c4c62",
      90,
    );
  } else if (isRock) {
    const seam = [
      [6, 1240],
      [-95, 620],
      [0, 120],
      [0, 0],
      [-37, -380],
      [80, -915],
    ];
    route(seam, "#c18c60", 133);
    route(seam, "#29222b", 110);
  } else {
    route(crossing.river, "#97cfc8", 83);
    route(crossing.river, "#246483", 69);
    route(
      [
        [-1240, 1170],
        [-850, 1270],
        [-912, 1470],
      ],
      "#346b78",
      90,
    );
  }
  grid(200);
  const colors = {
    road: paper,
    aid: aqua,
    foot: gold,
    boat: "#7ec9ff",
    enemy: red,
  };
  for (const [type, , ...l] of roads) {
    route(l, ink, 10 / K);
    route(
      l,
      colors[type],
      5 / K,
      ["enemy", "foot", "boat"].includes(type) ? "11 8" : undefined,
    );
  }
  for (const [i, n] of nodes.entries()) {
    const [u, v] = P(n.en),
      c = i === 5 ? C : i === 4 ? red : i === 3 ? gold : paper;
    if (i === 5) circle(u, v, 46, C, "none", 3);
    circle(u, v, 18, c, ink);
    label(u, v + 7, String(i + 1), 21, c);
    const align = u > 1250 ? "end" : u < 270 ? "start" : "middle";
    label(u, v - (i === 5 ? 60 : 30), n.name, 26, c, align);
  }
  s += "</g>";
  const [a, b] = nodes[5].en;
  nodes.forEach((n, i) =>
    note(
      i,
      "0" + (i + 1) + "    " + n.name,
      i === 5
        ? "Home base   •   " + d.range + " m from Haven Port"
        : Math.round(Math.hypot(n.en[0] - a, n.en[1] - b)) +
            " m from base on this sheet",
      138,
      i === 4 ? red : C,
    ),
  );
  note(
    6,
    "Read the routes",
    "Ivory   /   civilian road     •     Mint   /   support|Gold   /   trail     •     Coral   /   Freehold" +
      (isSea ? "|Blue   /   boat lane" : ""),
    138,
    gold,
  );
  note(7, "First field job", d.trial[0], 152);
  ruler(400);
  await save(
    d.id + "-area",
    "Ring   /   faction base      •      Distances use the district plane. The globe gives surface arcs. Terrain and route edges are illustrative.",
  );
}
async function build() {
  for (const id of ["compact", "league", "assembly"]) {
    const d = require("./" + id + ".json");
    views.push({
      ...d,
      props: undefined,
      staff: undefined,
      layout: layout[id],
    });
    await compound(d);
    await rooms(d);
    await area(d);
  }
  fs.writeFileSync(
    "views.js",
    "const havenBases = " + JSON.stringify(views, null, 2) + "\n",
  );
}
build();
