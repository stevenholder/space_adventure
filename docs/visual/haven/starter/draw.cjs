const {
  bg,
  floor,
  white,
  blue,
  amber,
  mint,
  rust,
  steel,
  rect,
  txt,
  line,
  disc,
  begin,
  save,
  grid,
  room,
  note,
} = require("../deck-sheet.cjs")(__dirname, "HAVEN   /   STARTER AREAS");
const {
  port,
  camp,
  scrap,
  herd,
  en,
  anchors,
  routes,
  resources,
} = require("./survey.cjs");
const walks = require("./walks.json");
const num = (i) => String(i + 1).padStart(2, "0");
const names = {
  "node.wreck": "Wreck",
  "node.ore.iron": "Iron",
  "node.ore.copper": "Copper",
  "node.carbon": "Carbon",
  "node.crystal": "Crystal",
};
function pin([x, y], n, c = amber, r = 23) {
  rect(x - r, y - r, 2 * r, 2 * r, bg, c, r, 4);
  txt(x, y + 8, n, 22, c);
}
function field(x, y, w, h, u, c) {
  rect(x, y, w, h, c, steel, 6, 3);
  for (let a = u; a < w; a += u)
    line(
      [
        [x + a, y],
        [x + a, y + h],
      ],
      "#ffffff22",
      1,
    );
  for (let a = u; a < h; a += u)
    line(
      [
        [x, y + a],
        [x + w, y + a],
      ],
      "#ffffff22",
      1,
    );
}
function path(p, pts, c, width = 7, d = "none") {
  line(pts.map(p), bg, width + 6);
  line(pts.map(p), c, width, d);
}
function legend(key, p) {
  resources[key].forEach((e, i) => {
    let [a, b] = en(e);
    pin(p([a, b]), num(i));
    pin([1360, 350 + i * 75], num(i));
    txt(1410, 359 + i * 75, names[e.def], 29, white, "start");
    txt(2100, 359 + i * 75, a + "   /   " + b, 28, blue, "end");
  });
  txt(1336, 265, "RECOVERY POINTS", 25, amber, "start");
  txt(2100, 265, "EAST   /   NORTH    m", 24, blue, "end");
}
function local(key, title, no, origin) {
  begin(
    no,
    title,
    "1 m grid   /   North ↑     •     " +
      (origin ? "Port mast" : "Site mast") +
      " datum",
  );
  let p = ([e, n]) => [660 + (e - origin) * 40, 800 - n * 40];
  field(
    100,
    280,
    1120,
    1040,
    40,
    key === "mine"
      ? "#41443f"
      : key === "camp"
        ? "#28443c"
        : key === "scrap"
          ? "#514138"
          : floor,
  );
  for (let x = -10; x <= 10; x += 5)
    txt(p([x + origin, 0])[0], 1356, "" + (x + origin), 23, blue);
  for (let n = -10; n <= 10; n += 5)
    txt(72, p([0, n])[1] + 8, "" + n, 23, blue);
  let box = (e, n, w, h, t, c = blue, z = 24) => {
    let [x, y] = p([e, n]);
    if (t) room(x - w * 20, y - h * 20, w * 40, h * 40, t, c, z);
    else rect(x - w * 20, y - h * 20, w * 40, h * 40, c);
  };
  return { p, box };
}
async function regional() {
  begin(
    "01    /    OUTBOUND",
    "Two trails from Haven Port",
    "Port-centred surface distances   /   North ↑",
  );
  const p = ([e, n]) => [1180 + 2 * e, 1090 - 2 * n];
  field(80, 290, 2000, 1000, 200, "#27413e");
  for (let i = 0; i < 23; i++) {
    let pts = [];
    for (let j = 0; j <= 100; j++)
      pts.push([
        80 + j * 20,
        335 +
          39 * i +
          27 * Math.sin(j * 0.18 + i * 0.3) +
          11 * Math.cos(j * 0.42),
      ]);
    line(pts, "#f2f2bc1c", 2);
  }
  line(
    [
      [119, 162],
      [155, 132],
      [187, 113],
      [282, 99],
      [350, 174],
      [439, 188],
    ].map(p),
    blue,
    9,
  );
  for (let i = 0; i < 22; i++) {
    let x = 206 + i * 27,
      y = 508 + Math.sin(i * 0.4) * 35;
    line(
      [
        [x - 18, y],
        [x, y - 32],
        [x + 20, y],
      ],
      steel,
      5,
    );
  }
  for (let k of ["camp", "scrap"]) {
    let c = k === "camp" ? mint : amber;
    path(p, routes[k], c, 7, "16 11");
    let [x, y] = p(anchors[k]);
    disc(x, y, 44, c, 3);
    pin([x, y], k === "camp" ? "04" : "03", c, 28);
  }
  disc(...p(anchors.camp), 168, mint, 2);
  txt(491, 390, "Silent Relay   /   520 m NW", 32, mint, "start");
  txt(491, 441, "84 m base scouting radius", 25, white, "start");
  txt(1950, 502, "Old Scrapyard   /   420 m NE", 32, amber, "end");
  txt(1950, 548, "Look for the freight pennant", 25, white, "end");
  pin(p([27, 0]), "01", amber, 29);
  pin(p([-26, 0]), "02", mint, 29);
  pin(p(anchors.herd), "H", blue);
  txt(1018, 1160, "Herd", 23, blue);
  txt(598, 920, "Insulator ridge", 29, mint);
  txt(1565, 696, "Freight strap bend", 29, amber);
  txt(1180, 1235, "Haven Port   /   See the gate map", 32);
  txt(1040, 1010, "West mine", 28, mint);
  txt(1430, 1157, "East Salvage Yard", 28, amber);
  line(
    [
      [143, 1206],
      [343, 1206],
    ],
    white,
    5,
  );
  txt(243, 1185, "100 m");
  await save(
    "roads",
    "100 m grid    •    Dashed trails and terrain are proposals. Site centres use the game planet and zone directions.",
  );
}
async function gates() {
  begin(
    "02    /    CLOSE TO HOME",
    "The first 80 metres",
    "5 m grid    •    North ↑    /    Port mast at zero",
  );
  const p = ([x, y]) => [1475 + 15 * x, 610 - 15 * y];
  field(125, 310, 1950, 600, 75, floor);
  rect(1205, 310, 540, 510, "#254951", white, 6, 4);
  line(
    [
      [1205, 610],
      [1745, 610],
    ],
    floor,
    65,
  );
  line(
    [
      [1196, 610],
      [1755, 610],
    ],
    mint,
    5,
    "8 9",
  );
  for (let [x, t] of [
    [-18, "West gate"],
    [18, "East gate"],
  ]) {
    pin(p([x, 0]), x < 0 ? "02" : "01", x < 0 ? mint : amber);
    txt(p([x, 0])[0], 682, t, 24);
  }
  for (let key of ["mine", "yard"])
    for (let item of resources[key])
      disc(...p(en(item)), 10, key === "mine" ? mint : amber, 7);
  for (let [id, label, x, y] of [
    ["quartermaster", "Vex", 1630, 446],
    ["dispatcher", "Oru", 1400, 705],
    ["workbench", "Bench", 1340, 477],
    ["forge", "Forge", 1330, 380],
  ]) {
    let [a, b] = p(en(port.entities.find((e) => e.def === "npc." + id)));
    line(
      [
        [x, y - 6],
        [a, b],
      ],
      steel,
    );
    disc(a, b, 7, blue, 6);
    txt(x, y, label, 24);
  }
  txt(1475, 790, "HAVEN PORT", 27, amber);
  disc(...p(anchors.herd), 90, mint, 4);
  pin(p(anchors.herd), "H", mint);
  txt(275, 760, "Green Blobs", 25, mint);
  path(
    p,
    [
      [-31, 0],
      [-44, 0],
      [-60, 10],
      [-68, 19],
    ],
    mint,
    6,
    "12 10",
  );
  txt(670, 386, "Camp spur ↑", 26, mint);
  txt(1060, 385, "West mine", 28, mint);
  txt(1910, 385, "Salvage Yard", 27, amber);
  txt(1920, 846, "Old yard →", 25, amber);
  note(
    124,
    1032,
    "01   /   First Scrap",
    "Take ten scrap back to a board.",
    "A drill made from scratch needs",
    "a separate ten scrap.",
  );
  note(
    851,
    1032,
    "02   /   West mine",
    "Craft two Sorted Parts. Spend them",
    "and four scrap on the Crude Drill.",
    "Equip the tool before heading west.",
  );
  note(
    1572,
    1032,
    "H   /   Pest Control",
    "Accept the job before hunting.",
    "The herd wanders around a point",
    "80 m west of the port mast.",
  );
  await save(
    "gates",
    "Gold rings    /    Engine wrecks      •      Mint rings    /    Mineral deposits and herd spread      •      Port buildings omitted",
  );
}
async function yard() {
  const { p, box } = local(
    "yard",
    "East Salvage Yard",
    "03    /    FIRST SCRAP",
    27,
  );
  for (let q of port.props.filter((q) =>
    q.asset.startsWith("haven.reclaim."),
  )) {
    let [e, n] = en(q),
      kind = q.asset.split(".").at(-1);
    if (kind === "fence")
      box(e, n, q.yaw ? 0.15 : 6.1, q.yaw ? 6.1 : 0.15, "", steel);
    if (kind === "stock") box(e, n, 1.4, 2.92, "", steel);
    if (kind === "hopper") box(e, n, 3, 2.8, "Bin");
    if (kind === "trestle")
      for (let dx of [-1.45, 1.45]) box(e + dx, n, 1, 1.2, "", amber);
    if (kind === "hull") box(e, n, 5.65, 3.25, "Hull");
    if (kind === "lockups") box(e, n, 4.8, 2.07, "Lockups");
  }
  path(
    p,
    [
      [31, 4.45],
      [31, -4.45],
    ],
    blue,
    5,
    "9 8",
  );
  pin(p([30, -7.82]), "C", amber, 17);
  path(p, walks.yard[0], mint, 6, "12 8");
  pin(p([18, 0]), "G", mint);
  txt(...p([18, 1.3]), "Gate", 24, mint);
  txt(...p([35, 1]), "Gantry", 27, blue);
  txt(...p([35, 0]), "travel", 24, blue);
  legend("yard", p);
  note(
    1340,
    681,
    "G   /   Salvage gate",
    "Look for red stripes on the three engines.",
    "Take the short walk north to the first wreck,",
    "then work south toward the cab.",
  );
  note(
    1340,
    936,
    "C   /   Crane cab",
    "The moving plate bundle travels between bins",
    "on a 40-second cycle. Salvage comes from the",
    "wrecks on the ground.",
  );
  note(
    1340,
    1196,
    "Return or continue",
    "Head west for the board. For Lost Freight,",
    "take the northeast fork to the old yard.",
  );
  await save(
    "yard",
    "Mint    /    Suggested walk      •      Blue dashes    /    Overhead travel      •      Grey bars    /    Stock and fences",
  );
}
async function mine() {
  let { p, box } = local(
    "mine",
    "West mine",
    "04    /    ORE FOR THE FOUNDRY",
    -26,
  );
  for (let i = 0; i < 5; i++)
    line(
      [
        [-38 + i, 6],
        [-35 + i, 10],
        [-32 + i, 11],
        [-24 + i, 10],
        [-20 + i, 8],
      ].map(p),
      "#afa18577",
      5,
    );
  box(-35, 3, 6, 4, "Assay|shelter", blue);
  path(p, walks.mine[0], mint, 6, "10 8");
  path(p, walks.mine[1], mint, 6, "10 8");
  pin(p([-18, 0]), "G", mint);
  txt(...p([-18, 1.3]), "Gate", 24, mint);
  txt(...p([-35, -4]), "← Herd", 26, mint);
  legend("mine", p);
  note(
    1340,
    815,
    "G   /   Western gate",
    "Take the north bend for two iron seams.",
    "The southern sweep connects copper, crystal",
    "and carbon before the return to the forge.",
  );
  note(
    1340,
    1103,
    "Beyond the cut",
    "The shelter is a proposed landmark.",
    "Continue west for the herd or take the",
    "northwest spur to the abandoned camp.",
  );
  await save(
    "mine",
    "Gold    /    Live resources      •      Mint    /    Proposed walk      •      Blue    /    Proposed open shelter",
  );
}
async function ruins(key) {
  let old = key === "scrap",
    site = old ? scrap : camp;
  let { p, box } = local(
    key,
    old ? "Old Scrapyard" : "Silent Relay",
    old ? "05    /    LOST FREIGHT" : "06    /    ABANDONED CAMP",
    0,
  );
  if (old) {
    for (let i = 0; i < 4; i++)
      line(
        [
          [-13, 2 + i],
          [-10, 5 + i],
          [-10, 8 + i],
          [-7, 11 + i * 0.45],
        ].map(p),
        "#9f7355",
        4,
      );
    line(
      [
        [6, -12],
        [8, -10],
        [11, -9],
        [13, -6],
      ].map(p),
      blue,
      10,
    );
    txt(...p([9.7, -11.5]), "Runoff", 22, blue);
  } else {
    for (let [x, y] of [
      [-12, 9],
      [-11, 11],
      [-10, 8],
      [-12, 6],
      [12, 10],
      [10, 11],
      [10, -4],
      [12, -3],
      [11, -6],
      [-12, -11],
      [-10, -10],
    ]) {
      disc(...p([x, y]), 28, "#507850", 12);
      disc(...p([x, y]), 11, "#809463", 5);
    }
    line(
      [
        [3, 6],
        [2, 4],
        [1, 4],
        [1, 2],
        [0, 1],
      ].map(p),
      rust,
      4,
      "11 8",
    );
    txt(...p([8.9, -2.5]), "Fern edge", 22, mint);
  }
  const map = {
    mast: ["", 1, 1],
    tower: [old ? "Freight|lookout" : "Dish|tower", 7.8, 7.8],
    shack: [old ? "Weigh|shack" : "Bunk|shack", 6.8, 6.8],
  };
  for (let item of site.layout.pieces) {
    let [x, y] = en(item);
    if (item.kind === "cover4") {
      let r = (item.yaw * Math.PI) / 180;
      let cs = Math.cos(r),
        sn = Math.sin(r);
      let pts = [
        [-1, -1],
        [1, -1],
        [1, 1],
        [-1, 1],
        [-1, -1],
      ].map(([a, b]) => [
        x + 1.95 * (a * cs - b * sn),
        y + 1.95 * (b * cs + a * sn),
      ]);
      line(pts.map(p), steel, 5);
      txt(...p([x, y - 0.2]), "Cover", 22);
    } else {
      let [t, w, h] = map[item.kind];
      box(x, y, w, h, t, t ? blue : amber, 28);
    }
  }
  for (let q of site.props) {
    let [x, y] = en(q);
    box(x, y, 1, 1, "", rust);
    txt(...p([x, y + 1.4]), q.asset === "prop.barrels" ? "Drums" : "Gen.", 21);
  }
  txt(...p([0, -1.6]), "Mast", 23, amber);
  for (let l of walks[key]) path(p, l, mint, 6, "11 9");
  legend(key, p);
  if (old) {
    note(
      1340,
      735,
      "Follow the orange pennant",
      "Enter from the southwest beside the shack.",
      "The mast marks the centre. Look past it for",
      "the second wreck on the west side.",
    );
    note(
      1340,
      1000,
      "Lost Freight    /    200 credits",
      "The job asks for ten scrap. Return to Vex",
      "or Oru at Haven Port. The scale and cargo",
      "tags tell the story of the missing load.",
    );
  } else {
    note(
      1340,
      735,
      "Follow the broken cable",
      "Enter from the southeast. The tilted dish",
      "stands east of the mast. Find the abandoned",
      "bunks to the southwest.",
    );
    note(
      1340,
      1000,
      "Silent Relay    /    75 credits",
      "Scout the camp with the mission active.",
      "Discovery can happen before you reach the",
      "mast. Searching the wrecks is optional.",
    );
  }
  await save(
    key,
    "Mint    /    Suggested walk      •      Coral    /    Equipment      •      Building outlines follow the collision boxes.",
  );
}
async function interiors() {
  begin(
    "07    /    INTERIOR STUDIES",
    "Inside the starter sites",
    "Proposed rooms    •    1 m grid    /    North ↑",
  );
  for (let [
    i,
    [name, w, h, items, route, caption],
  ] of require("./rooms.json").entries()) {
    let x = 76 + (i % 2) * 1050,
      y = 267 + Math.floor(i / 2) * 548;
    txt(x, y, name, 32, amber, "start");
    let scale = Math.min(440 / w, 406 / h),
      X = x + 218 - (w * scale) / 2,
      Y = y + 60 + h * scale;
    let p = ([a, b]) => [X + a * scale, Y - b * scale];
    grid(X, y + 60, w * scale, h * scale, scale);
    for (let [t, e, n, b, d] of items) {
      let [a, v] = p([e - b / 2, n + d / 2]);
      room(
        a,
        v,
        b * scale,
        d * scale,
        t,
        blue,
        Math.min(23, (b * scale * 1.65) / t.length),
      );
    }
    path(p, route, mint, 5, "7 6");
    let [a, b] = p(route[0]);
    line(
      [
        [a - 0.42 * scale, b],
        [a + 0.42 * scale, b],
      ],
      mint,
      9,
    );
    disc(...p(route.at(-1)), 7, mint);
    txt(x + 492, y + 96, w + " × " + h + " m", 29, blue, "start");
    caption.forEach((t, j) =>
      txt(x + 492, y + 164 + j * 39, t, 25, white, "start"),
    );
  }
  await save(
    "rooms",
    "Mint    /    Suggested entry and circulation. These rooms are concept studies. The live shacks have solid collision.",
  );
}
async function wild() {
  begin(
    "08    /    WILDERNESS",
    "Read the approaches",
    "Port-centred bearings   /   North ↑",
  );
  for (let [i, [key, name, mid, scale, caption]] of [
    [
      "herd",
      "Western meadow",
      [-74, 0],
      12,
      [
        "West from the mine",
        "Watch from the ledge.",
        "The herd can wander.",
        "The camp spur turns",
        "north before the grass.",
      ],
    ],
    [
      "scrap",
      "Freight valley",
      [252, 149],
      2.2,
      [
        "Northeast fork",
        "Cross the stream at the",
        "shallows. Follow the",
        "strap caught in the roots",
        "to the lookout.",
      ],
    ],
    [
      "camp",
      "Insulator ridge",
      [-337, 194],
      2.15,
      [
        "Northwest spur",
        "Follow the broken poles",
        "above the falls. The last",
        "bend enters the base",
        "discovery radius.",
      ],
    ],
  ].entries()) {
    let x = 80 + i * 700;
    txt(x, 294, name, 35, amber, "start");
    let p = ([e, n]) => [
      x + 312 + (e - mid[0]) * scale,
      665 - (n - mid[1]) * scale,
    ];
    field(
      x,
      354,
      624,
      624,
      scale * (i ? 50 : 10),
      ["#44553e", "#56463b", "#254741"][i],
    );
    if (!i) {
      disc(...p(anchors.herd), herd.spread * scale, mint, 5);
      path(
        p,
        [
          [-49, 0],
          [-60, 0],
          [-66, -6],
          [-72, -8],
        ],
        amber,
        6,
        "12 10",
      );
      path(
        p,
        [
          [-49, 0],
          [-68, 25],
        ],
        mint,
        6,
        "12 10",
      );
      pin(p([-72, -8]), "A");
      pin(p(anchors.herd), "H", mint);
      txt(x + 156, 856, "Basalt ledge", 24);
      txt(x + 389, 558, "Camp spur", 24, mint);
    } else if (i === 1) {
      line(
        [
          [155, 132],
          [187, 113],
          [282, 99],
          [350, 174],
          [389, 180],
        ].map(p),
        blue,
        8,
      );
      path(p, routes.scrap.slice(3), amber, 6, "13 10");
      pin(p(anchors.scrap), "03");
      pin(p([187, 113]), "B");
      txt(x + 125, 624, "Shallows", 23);
      txt(x + 470, 548, "Tower", 23);
    } else {
      line(
        [
          [-467, 235],
          [-425, 139],
          [-390, 96],
          [-342, 65],
        ].map(p),
        blue,
        7,
      );
      path(p, routes.camp.slice(5), mint, 6, "13 10");
      pin(p(anchors.camp), "04", mint);
      pin(p([-329, 182]), "C", mint);
      txt(x + 214, 438, "Dish", 24);
      txt(x + 280, 845, "Falls", 24, blue);
    }
    txt(x, 1030, (i ? "50" : "10") + " m grid", 24, blue, "start");
    note(x, 1110, ...caption);
  }
  await save(
    "wild",
    "A    /    Watch point      •      B    /    Stream crossing      •      C    /    Broken pole      •      Proposed trail landmarks",
  );
}
async function main() {
  await regional();
  await gates();
  await yard();
  await mine();
  await ruins("scrap");
  await ruins("camp");
  await interiors();
  await wild();
}
main();
