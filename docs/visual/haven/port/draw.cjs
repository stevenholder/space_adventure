const fs = require("node:fs"),
  sharp = require("sharp");
const { walls, stops, roads, blocks } = require("./plan.json");
let svg, scale, X, Y;
const dark = "#102028",
  ivory = "#fff1d3",
  gold = "#ffc46b",
  sea = "#7cdfe2",
  jade = "#94e2b2",
  orange = "#ff956c",
  slate = "#38545c";
const xy = ([e, n]) => [X + scale * e, Y - scale * n];
function rect(x, y, w, h, c, s = "none", sw = 1) {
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
    '" stroke="' +
    s +
    '" stroke-width="' +
    sw +
    '"/>';
}
function label(x, y, t, z = 23, c = ivory, anchor = "middle") {
  svg +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" fill="' +
    c +
    '" text-anchor="' +
    anchor +
    '" font-size="' +
    z +
    '" font-weight="bold" stroke="' +
    dark +
    '" stroke-width="5" stroke-linejoin="round" paint-order="stroke">' +
    t +
    "</text>";
}
function line(l, c, b, d = "none") {
  svg +=
    '<polyline points="' +
    l.map((p) => p.join(",")).join(" ") +
    '" fill="none" stroke="' +
    c +
    '" stroke-width="' +
    b +
    '" stroke-dasharray="' +
    d +
    '" stroke-linejoin="round" stroke-linecap="round"/>';
}
function ring(x, y, r, c, f = "none", b = 3) {
  svg +=
    '<circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="' +
    r +
    '" fill="' +
    f +
    '" stroke="' +
    c +
    '" stroke-width="' +
    b +
    '"/>';
}
function box(e, n, w, h, c, s = dark, b = 2) {
  rect(...xy([e - w / 2, n + h / 2]), w * scale, h * scale, c, s, b);
}
function text(e, n, t, size = 21, c = ivory) {
  let [x, y] = xy([e, n]);
  label(x, y + size * 0.32, t, size, c);
}
function road(pts, c, w, d) {
  line(pts.map(xy), c, w * scale, d);
}
function begin(title, sub, x, y, k, fill) {
  X = x;
  Y = y;
  scale = k;
  svg =
    '<svg xmlns="http://www.w3.org/2000/svg" width="2380" height="1800" font-family="Arial,sans-serif">';
  rect(0, 0, 2380, 1800, dark);
  label(48, 73, title, 49, ivory, "start");
  label(2332, 66, sub + "    /    N ↑", 25, gold, "end");
  svg +=
    '<clipPath id="panel"><rect x="44" y="116" width="1680" height="1560"/></clipPath><g clip-path="url(#panel)">';
  rect(44, 116, 1680, 1560, fill);
}
function grid(g) {
  for (let i = -200; i <= 200; i += g) {
    road(
      [
        [i, -200],
        [i, 200],
      ],
      "#ffffff24",
      1 / scale,
    );
    road(
      [
        [-200, i],
        [200, i],
      ],
      "#ffffff24",
      1 / scale,
    );
  }
}
function wall() {
  for (let l of walls) road(l, ivory, 0.6);
}
function end(foot, meters) {
  svg += "</g>";
  label(48, 1744, foot, 22, sea, "start");
  line(
    [
      [1800, 1600],
      [1800 + meters * scale, 1600],
    ],
    ivory,
    6,
  );
  label(1800, 1643, "0", 20, ivory, "start");
  label(1800 + meters * scale, 1643, meters + " m", 20, ivory, "end");
}
function note(i, t, desc, c = gold) {
  svg += "</g>";
  let y = 185 + i * 134;
  label(1780, y, t, 28, c, "start");
  desc
    .split("|")
    .forEach((s, j) => label(1780, y + 40 + j * 31, s, 21, ivory, "start"));
  svg += '<g clip-path="url(#panel)">';
}
async function save(n) {
  svg += "</svg>";
  fs.writeFileSync(n + ".svg", svg + "\n");
  await sharp(Buffer.from(svg))
    .webp({ quality: 96, smartSubsample: true })
    .toFile(n + ".webp");
}
function tag(x, y, num, c) {
  ring(x, y, 22, c, dark);
  label(x, y + 8, String(num).padStart(2, "0"), 21, c);
}
function city() {
  begin(
    "HAVEN PORT    /    City plan",
    "01    •    20 m grid",
    884,
    986,
    6,
    "#415e50",
  );
  for (let j = 0; j < 30; j++) {
    let l = [];
    for (let i = -140; i < 160; i += 3)
      l.push([
        68 + j * 3 + 9 * Math.sin(i / 21 + j / 7) + 3 * Math.cos(i / 7),
        i,
      ]);
    road(l, "#bed59850", 0.3);
  }
  for (let i = 0; i < 10; i++)
    road(
      [
        [-168, 170],
        [-118 - i * 4, 102],
        [-123 - i * 4, 70],
        [-107 - i * 4, 32],
        [-114 - i * 4, -19],
        [-136 - i * 4, -55],
        [-164, -120],
      ],
      i ? "#215466" : "#549596",
      i ? 29 : 31,
    );
  grid(20);
  for (let e of [70, 94, 116, 136, -65])
    for (let n of [12, 31, 42, 58, 78, 88])
      ring(...xy([e, n]), 6, "#27463e", "#78a069", 2);
  for (let n of [38, 52, 66]) {
    box(-114, n, 22, 2, "#be9469");
    box(-120, n + 3, 8, 3, ivory);
  }
  for (const [kind, ...l] of roads) {
    let foot = kind === "walk";
    road(l, dark, foot ? 2.6 : 5.6);
    road(l, foot ? jade : "#cfad7e", foot ? 1.1 : 4, foot ? "5 6" : undefined);
  }
  for (let [name, e, n, w, h, type] of blocks) {
    const c = {
      home: "#a8684e",
      civic: "#826846",
      dock: "#357d85",
      work: "#686862",
    }[type];
    box(e, n, w, h, c, ivory, 2);
    if (type === "home") {
      box(e, n, w - 2, h - 2, "#ce9271", dark, 1);
      box(e - 3, n + 2, 6, 2, "#668875");
      box(e + 3, n, 2, 5, slate);
    } else if (
      !["Hall", "Fish market", "Pier", "Ferry", "Cold store"].includes(name)
    )
      text(e, n, name, 15);
  }
  box(0, 50, 68, 56, "#284450");
  box(0, 4, 36, 36, "#284450");
  wall();
  for (let n of [35, 45, 55, 65]) box(0, n, 8, 8, slate, sea);
  ring(...xy([-17, 44]), 66, sea);
  box(-20, 68, 20, 10, slate, sea);
  for (let e of [13.5, 23.7])
    for (let n of [36, 42, 48]) box(e, n, 6, 4, slate, gold);
  for (let e of [-14, 14]) box(e, 17, 6, 6, slate, ivory);
  box(-7, 4, 8, 7, "#a75430");
  box(7, 4, 8, 7, "#ad8c4c");
  for (let e of [-10, 10]) box(e, -7.6, 9, 7, slate, ivory);
  for (const [i, [id, t, p, desc]] of stops.entries()) {
    const c = i >= 6 ? jade : gold;
    tag(...xy(p), i + 1, c);
    note(i, String(i + 1).padStart(2, "0") + "    " + t, desc, c);
  }
  for (let [e, n, t] of [
    [0, 136, "↑ Breakwater"],
    [-83, 123, "T I D E   S T A I R S"],
    [-83, 52, "Cold store"],
    [-101, -21, "Ferry steps"],
    [-28, -15, "Quarry"],
    [30, -15, "Salvage"],
    [88, 119, "R I D G E   L A N E"],
    [91, 15, "Courtyard flats"],
    [0, -87, "S O U T H   C O M M O N"],
    [-104, -94, "↙ Kiln"],
    [106, -94, "Canopy ↘"],
    [0, 92, "North gate"],
    [-62, -62, "Growers’ lane"],
    [92, -68, "Garden steps"],
  ])
    text(e, n, t, 22);
  end(
    "Gold pins   /   Existing core       •       Green pins   /   Proposed district views       •       Sand roads   /   Vehicles       •       Green dots   /   Walks",
    60,
  );
  return save("city");
}
function airfield() {
  begin(
    "NORTH FIELD    /    Arrivals and freight",
    "02    •    5 m grid",
    884,
    2096,
    24,
    "#2d4854",
  );
  grid(5);
  box(-20, 68, 24.5, 13, "#224553", sea);
  for (let r of [13.5, 11])
    ring(
      ...xy([-17, 44]),
      r * scale,
      r === 11 ? gold : sea,
      "none",
      r === 11 ? 6 : 2,
    );
  for (let n of [35, 45, 55, 65]) {
    box(0, n, 8, 8, "#39616b", sea);
    text(0, n, "L0" + (n - 25) / 10, 27);
  }
  road(
    [
      [-26, 30],
      [26, 30],
    ],
    "#d59864",
    1.55,
  );
  road(
    [
      [-8, 21],
      [-8, 26],
      [-17, 32.2],
    ],
    gold,
    0.46,
  );
  road(
    [
      [-7, 22],
      [-7, 68],
      [-8.2, 68],
    ],
    jade,
    0.37,
    "10 6",
  );
  for (let [e, n, t, w, h] of [
    [-25.4, 28.2, "Shelter", 7, 2.2],
    [-32.2, 43.6, "P", 2, 3],
    [3.6, 26.4, "K1", 2, 2],
    [7.1, 50, "K2", 2, 2],
    [18.6, 55.4, "Carrier", 9, 4.5],
    [9.7, 30, "Portal", 4, 2],
    [-4, 22, "D", 2, 1.7],
    [-8.25, 78, "Lines", 8, 1.6],
  ]) {
    box(e, n, w, h, "#32404b", ivory);
    text(e, n, t, 19);
  }
  for (let j = 0; j < 3; j++) {
    let n = 36 + j * 6;
    box(28.7, n, 3.4, 4, "#675342", gold);
    text(28.7, n, "Rack", 18);
    for (let i = 0; i < 2; i++) {
      let e = i ? 23.7 : 13.5;
      box(e, n, 6.6, 4, "#846544", gold);
      text(e, n, "B0" + (1 + i * 3 + j), 23);
    }
  }
  wall();
  text(-4, 22, "D", 18);
  text(-8.25, 78, "Lines", 19);
  for (let [e, n, t] of [
    [-17, 44, "01   /   Orbital"],
    [-20, 68, "02   /   Base lines"],
    [-17, 34, "Ramp"],
    [18, 69, "F R E I G H T"],
    [0, 80.6, "North gate"],
    [0, 20.5, "Field"],
    [-8, 20.5, "Shuttle"],
    [8, 20.5, "Cargo"],
    [19, 27, "Cart lane"],
  ])
    text(e, n, t, 23);
  [
    [
      "01    Orbital shuttle",
      "11 m ring, 13.5 m turning radius.|Keep the approach clear above paint.",
    ],
    [
      "02    Base shuttle",
      "Board from the east end of the pad.|Green marks the walk from the gate.",
    ],
    [
      "L01 – L04    Ship lifts",
      "Centres at N 35, 45, 55 and 65.|Keep vehicles off the lift row.",
    ],
    [
      "K1 + K2    Kiosks",
      "First terminal faces the field gate.|Second faces the cargo yard.",
    ],
    [
      "B01 – B06    Freight",
      "Two banks flank the carrier aisle.|Racks line the east wall.",
    ],
    [
      "Cart lane    /    N 30",
      "Pause carts at either crossing when|passengers come through.",
    ],
    [
      "D    Departures",
      "Read the board beside the shuttle gate.|The three lines board is farther north.",
    ],
    ["P    Ground power", "West of the shuttle turning circle."],
    [
      "South gates",
      "Shuttle, field and cargo lanes open|into the square on sheet 03.",
    ],
  ].forEach((v, i) => note(i, ...v));
  end(
    "North up    /    Positions from the live layout    •    Footprint sizes are illustrative    •    South edge connects to Beacon Square",
    15,
  );
  return save("field");
}
function square() {
  begin(
    "BEACON SQUARE    /    First steps",
    "03    •    2 m grid",
    884,
    1090,
    36,
    "#2e4850",
  );
  grid(2);
  road(
    [
      [0, 23],
      [0, -17],
    ],
    "#9cb8ac55",
    3.8,
  );
  road(
    [
      [-21, 0],
      [21, 0],
    ],
    "#9cb8ac55",
    3.8,
  );
  for (let [e, n, w, h, c] of [
    [-13.9, 17, 6.4, 7, slate],
    [13.9, 17, 6.4, 7, slate],
    [-6.95, 3.65, 7, 6, "#904e35"],
    [6.65, 3.78, 7, 6, "#946c35"],
    [-10, -7.6, 10, 7, slate],
    [10, -7.6, 10, 7, slate],
  ])
    box(e, n, w, h, c, ivory);
  wall();
  for (let [e, n, t] of [
    [-13.9, 17, "West lookout"],
    [13.9, 17, "East lookout"],
    [-6.95, 3.65, "Forge"],
    [6.65, 3.78, "Market"],
    [-10, -7.6, "Mess hall"],
    [10, -7.6, "Bunkhouse"],
    [0, 24.2, "Field"],
    [-8, 24.2, "Shuttle"],
    [8, 24.2, "Cargo"],
    [0, 11, "Landing"],
    [-16, 1.5, "Quarry"],
    [15, 1.5, "Salvage"],
    [0, -15, "South Common ↓"],
  ])
    text(e, n, t, 22);
  let services = [
    [
      "Beacon arch",
      0,
      0,
      "Mast above the lane. Keep the|walk to South Common open.",
    ],
    ["Vex", 3.76, 4.55, "Starter assignments"],
    ["Oru", -2.04, 1.8, "Dispatch and mission list"],
    ["Mira", 6.65, 6.05, "Trade at the market counter"],
    ["Bank", 6, -2.7, "Store supplies before heading out"],
    ["Workbench", -4.6, 5.35, "Assemble the first drill"],
    ["Forge", -6.5, 6.9, "Process ore from the west gate"],
  ];
  services.forEach(([t, e, n, p], i) => {
    tag(...xy([e, n]), i + 1, gold);
    note(i, "0" + (i + 1) + "    " + t, p);
  });
  note(
    8,
    "Watch level   /   +15.36 m",
    "Climb either tower for the airfield view.|The east tower overlooks freight.",
    sea,
  );
  note(
    9,
    "Shift change",
    "Keep the mess and bunks connected|across the south lane.",
    sea,
  );
  end(
    "Mast origin    /    East is positive on this sheet. Game data uses X positive west. All distances in metres.",
    10,
  );
  return save("square");
}
async function build() {
  await city();
  await airfield();
  await square();
}
build();
