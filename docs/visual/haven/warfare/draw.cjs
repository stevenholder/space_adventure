const sharp = require("sharp"),
  path = require("node:path");
const { relief, roadViews } = require("../wilderness/draw.cjs");
const {
  data,
  nearPoint,
  farPoint,
  local,
  distance,
} = require("../wilderness/network.cjs");
const find = require("../wilderness/path.js");
const ink = "#0c1c26",
  paper = "#fff4da",
  gold = "#ffd078",
  mint = "#84f4c0",
  rust = "#ff8768",
  blue = "#78dafa",
  muted = "#aac2ca";
const fronts = ["narrows", "iron", "sluice"],
  names = ["The Narrows", "Iron Pass", "Sluice Nine"];
let s;
function rect(x, y, w, h, c, r = 0) {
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
    '" rx="' +
    r +
    '"/>';
}
function text(x, y, t, z = 29, c = paper, a = "start", halo = 0) {
  s +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" fill="' +
    c +
    '" font-family="Segoe UI, sans-serif" font-size="' +
    z +
    '" font-weight="600" text-anchor="' +
    a +
    '" stroke="' +
    ink +
    '" stroke-width="' +
    halo +
    '" paint-order="stroke" stroke-linejoin="round">' +
    t +
    "</text>";
}
function line(p, c, w = 5, d = "none") {
  s +=
    '<polyline points="' +
    p.join(" ") +
    '" stroke="' +
    c +
    '" stroke-width="' +
    w +
    '" stroke-dasharray="' +
    d +
    '" fill="none" stroke-linejoin="round" stroke-linecap="round"/>';
}
function route(p, c, w = 8, d = "none", arrow = true) {
  line(p, ink, w + 6);
  line(p, c, w, d);
  if (!arrow) return;
  let i = 1;
  for (let j = 2; j < p.length; j++) if (span(j) > span(i)) i = j;
  function span(j) {
    return Math.hypot(p[j][0] - p[j - 1][0], p[j][1] - p[j - 1][1]);
  }
  if (span(i) < 45) return;
  let [x, y] = p[i - 1],
    [a, b] = p[i];
  s +=
    '<g transform="translate(' +
    [(x + a) / 2, (y + b) / 2] +
    ") rotate(" +
    (Math.atan2(b - y, a - x) * 180) / Math.PI +
    ')"><path d="M-14 -15 L20 0 L-14 15 L-8 0 Z" fill="' +
    c +
    '" stroke="' +
    ink +
    '" stroke-width="3"/></g>';
}
function pin([x, y], name, c, dx = 0, dy = -29) {
  rect(x - 18, y - 18, 36, 36, ink, 18);
  rect(x - 12, y - 12, 24, 24, c, 12);
  text(
    x + dx,
    y + dy,
    name,
    29,
    paper,
    dx > 0 ? "start" : dx < 0 ? "end" : "middle",
    9,
  );
}
function start(title, tag) {
  s = '<svg width="2400" height="1800" xmlns="http://www.w3.org/2000/svg">';
  text(70, 76, "HAVEN   /   SUPPLY &amp; RECOVERY     +     " + tag, 28, gold);
  text(70, 166, title, 67);
  text(2320, 161, "FIELD ATLAS     /     PROPOSAL", 26, muted, "end");
  rect(70, 201, 2250, 2, "#385461");
}
async function save(id, caption, bases = []) {
  text(70, 1749, caption, 27, muted);
  await sharp({
    create: { width: 2400, height: 1800, channels: 3, background: ink },
  })
    .composite([...bases, { input: Buffer.from(s + "</svg>") }])
    .webp({ quality: 94, smartSubsample: true })
    .toFile(path.join(__dirname, id + ".webp"));
}
function block(y, title, lines, c = gold) {
  text(1760, y, title, 34, c);
  lines.forEach((t, i) => text(1760, y + 53 + 42 * i, t, 27));
}
function key(y, c, label, dash = "none") {
  line(
    [
      [1760, y],
      [1840, y],
    ],
    c,
    8,
    dash,
  );
  text(1865, y + 9, label, 26);
}
const km = (m) => (m / 1000).toFixed(2) + " km";
async function supply(side) {
  const [cx, cy, k] = roadViews[side],
    project = side ? farPoint : nearPoint;
  const pts = data.nodes.map((g) => {
    let [x, y] = project(g);
    return [890 + (x - cx) * k, 945 + (y - cy) * k];
  });
  start(
    side ? "Switchyard to the depots" : "Haven Port to the crossings",
    side ? "02    /    FREEHOLD" : "01    /    ALLIANCE",
  );
  s +=
    '<clipPath id="land"><rect x="70" y="225" width="1640" height="1440"/></clipPath><g clip-path="url(#land)">';
  rect(70, 225, 1640, 1440, "#08162166");
  for (let e of data.edges.filter((e) => e.side === side))
    line([pts[e.a], pts[e.b]], "#aec1b9", 3);
  function run(a, b, c) {
    let r = find(data, a, b, [], true);
    if (r.legs.some((l) => l.side !== side)) throw Error("Wrong chart");
    route([pts[a], ...r.legs.map((l) => pts[l.b])], c, 9);
    return km(r.m);
  }
  if (side) run(23, 22, gold);
  for (let i = 0; i < 3; i++) {
    let src = side ? 22 : 0,
      via = side ? 19 + i : 1 + i,
      first = run(src, via, side ? rust : mint);
    let last = side
      ? km(find(data, via, i + 16, [], true).m)
      : run(via, i + 16, blue);
    if (!side) run(19 + i, 16 + i, rust);
    s += "</g>";
    block(
      310 + i * 316,
      "0" + (i + 1) + "   " + names[i],
      [
        data.names[via] + "   /   " + first,
        "Then " + last + " to deck centre",
        ...(side
          ? [
              ["Fuel for the skiff crews", "at the cave hoist."],
              ["Rations and spares for", "the quarry patrol."],
              ["Release the tanker from", "the high bend."],
            ][i]
          : [
              ["Send the medic ahead.", "Hold buses at the gate."],
              ["Move the truss via Red Cut.", "Tow support leaves Axle."],
              ["Filter loads pass Spore.", "Stage at the west turnout."],
            ][i]),
      ],
      side ? rust : mint,
    );
    s += '<g clip-path="url(#land)">';
  }
  const shifts = {
    4: [-24, 10],
    5: [24, 10],
    16: [22, 0],
    17: [-25, 12],
    18: [24, 10],
    20: side ? [-21, -24] : [22, 0],
    21: side ? [22, 12] : [-24, -20],
    7: [0, 46],
    8: [0, 46],
    22: [0, -32],
    19: side ? [0, 46] : [-24, 6],
    25: [0, 44],
    27: [0, -30],
  };
  for (let i of side
    ? [19, 20, 21, 22, 23, 24, 25, 26, 27, 28]
    : [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 21])
    pin(
      pts[i],
      data.names[i],
      i >= 19 ? rust : i >= 16 ? gold : mint,
      ...(shifts[i] || []),
    );
  s += "</g>";
  key(
    1290,
    side ? gold : mint,
    side ? "The Keel to Switchyard" : "Port dispatch",
  );
  key(
    1360,
    side ? rust : blue,
    side ? "Outbound depot supply" : "Base to crossing",
  );
  key(
    1430,
    side ? "#aec1b9" : rust,
    side ? "Other routes" : "Opposing approach",
  );
  block(
    1530,
    side ? "Read across charts" : "Road distances",
    side
      ? ["Last legs appear on chart 01.", "Depots join the two surveys."]
      : ["Shortest road legs via each base.", "Other roads shown in grey."],
  );
  await save(
    side ? "freehold-lines" : "alliance-lines",
    "Different scales   /   " +
      (side ? "Far side" : "Port side") +
      " equal-area view   •   North up at centre   •   Distances follow the road bends on a 1,500 m sphere.",
    [{ ...relief(1640, 1440, cx, cy, k, side), left: 70, top: 225 }],
  );
}

const cues = [
  [
    ["Check the west buoys.", "Send a launch from Lifeline."],
    ["Clear the channel and lower", "the lift. Confirm both locks."],
    ["Release the ambulance first.", "Bring the bus back to Net End."],
  ],
  [
    ["Report the stalled load.", "Bring the tow rig from Axle."],
    ["Take the switch house. Tow east.", "Seat the Red Cut section."],
    ["Check the new joints and send", "the first load of clay liners."],
  ],
  [
    ["Hold the filter truck 110 m west.", "Watch for the Spillway tanker."],
    ["Secure control. Fit the coupling", "inside the pump house."],
    ["Confirm three jets. Return the", "truck and resupply the clinic."],
  ],
];
async function district(i) {
  const id = fronts[i],
    d = require("../" + id + ".json"),
    sites = d.nodes || [12, 9, 8, 18, 21, 3].map((j) => d.sites[j]);
  const roads =
    d.roads ||
    d.routes.map(([n, ...l], j) => [
      ["road", "aid", "enemy", "foot", "road", "road", "enemy"][j],
      n,
      ...l,
    ]);
  const [cx, cy, k] = [
      [-245, -120, 0.9],
      [90, 98, 0.765],
      [-20, 263, 0.645],
    ][i],
    p = ([x, y]) => [890 + (x - cx) * k, 945 - (y - cy) * k];
  start(
    names[i] +
      "   /   " +
      ["Shore relief", "Steel and recovery", "Water and filters"][i],
    "0" + (3 + i) + "    /    LOCAL SURVEY",
  );
  s +=
    '<clipPath id="grid"><rect x="70" y="225" width="1640" height="1440"/></clipPath><g clip-path="url(#grid)">';
  rect(70, 225, 1640, 1440, ["#24484c", "#4e3d34", "#23473e"][i]);
  for (let j = -1800; j < 1800; j += 200) {
    line([p([j, 2000]), p([j, -2000])], "#ffffff28", 2);
    line([p([-2000, j]), p([2000, j])], "#ffffff28", 2);
  }
  let river = [
    roads
      .find((r) => r[1] === "Skiff lane")
      ?.slice(2)
      .concat([[1100, 50]]),
    [
      [-290, 1200],
      [-90, 800],
      [-106, 510],
      [10, 206],
      [0, 0],
      [-112, -276],
      [-127, -620],
      [160, -980],
    ],
    d.river,
  ][i];
  line(river.map(p), i === 1 ? "#221c19" : "#163340", i === 0 ? 105 : 64);
  line(river.map(p), i === 1 ? "#35231d" : "#1a516c", i === 0 ? 80 : 41);
  const colors = {
    road: paper,
    foot: gold,
    enemy: rust,
    boat: rust,
    aid: mint,
  };
  let legs = [];
  for (let [type, n, ...l] of roads) {
    if (["South track", "Rim track"].includes(n)) continue;
    if (["Freehold supply", "Tow link"].includes(n)) l.reverse();
    let pts = l.map(p),
      dashed = ["foot", "boat"].includes(type);
    let deck = ["Lift causeway", "Trestle", "Main deck"].includes(n);
    route(pts, colors[type], deck ? 15 : 9, dashed ? "12 14" : "none", !deck);
    if (!deck && !["foot", "boat"].includes(type)) {
      const geo = l.map(local(16 + i)),
        m = geo.slice(1).reduce((sum, g, j) => sum + distance(g, geo[j]), 0);
      legs.push([n, km(m), colors[type]]);
    }
  }
  const shifts = [
    [
      [0, 48],
      [-26, 8],
      [24, 20],
      [28, -30],
      [25, -20],
      [25, 26],
    ],
    [
      [0, -30],
      [25, -20],
      [0, 47],
      [0, 58],
      [28, 0],
      [36, 22],
    ],
    [
      [0, 49],
      [24, -15],
      [0, 46],
      [24, 43],
      [0, -30],
      [-28, 0],
    ],
  ][i];
  sites.forEach(({ name, en }, j) =>
    pin(p(en), name, [paper, gold, mint, gold, rust, mint][j], ...shifts[j]),
  );
  rect(1370, 254, 304, 94, ink, 9);
  text(1394, 290, "N ↑     GRID   200 m", 26);
  line(
    [
      [1394, 321],
      [1394 + k * 200, 321],
    ],
    gold,
    6,
  );
  s += "</g>";
  text(1760, 290, "Road book", 34, gold);
  legs.forEach(([n, len, c], j) => {
    text(1760, 352 + j * 52, n, 28, c);
    text(2310, 352 + j * 52, len, 27, paper, "end");
  });
  key(647, paper, "Local traffic");
  key(703, mint, "Reinforcements");
  key(759, rust, "Freehold supply");
  key(815, gold, ["Pier path", "Cable stairs", "Crown trail"][i], "12 14");
  if (!i) key(871, rust, "Skiff approach", "12 14");
  cues[i].forEach((lines, j) =>
    block(
      982 + 246 * j,
      ["01   Interruption", "02   Recovery", "03   First dispatch"][j],
      lines,
      [rust, gold, mint][j],
    ),
  );
  await save(
    id + "-lines",
    "Road book measures each named line end to end.   /   Arrows show dispatch direction.   /   " +
      [
        "Red dashes follow the channel.",
        "Dark band marks the fissure.",
        "Blue band marks the river.",
      ][i],
  );
}

// Plot the lift along the sheet, with geographic north pointing right.
async function deck(i) {
  const id = fronts[i],
    d = require("../" + id + ".json"),
    b = d.bridge;
  const span = d.span || b.deck[0],
    width = d.width || b.deck[1],
    bounds = d.supports || [-18, 18];
  const buildings = d.buildings || b.structures;
  const orient = ([x, y]) => (i === 0 ? [y, -x] : [x, y]);
  start(
    names[i] +
      "   /   " +
      ["Lift sequence", "Tow sequence", "Pump sequence"][i],
    "0" + (6 + i) + "    /    DECK STATES",
  );
  text(
    75,
    268,
    span +
      " × " +
      width +
      " m     •     " +
      [
        "South to north   /   North →",
        "West to east   /   North ↑",
        "West to east   /   North ↑",
      ][i],
    29,
    gold,
  );
  text(1690, 268, "Plan view     /     Symbols enlarged", 27, muted, "end");
  const titles = [
    ["Channel contested", "Launch passing", "Deck locked • road open"],
    ["Lane blocked", "Tow and replacement", "Heavy freight"],
    ["Freehold control", "Pump isolated", "Water restored"],
  ][i];
  for (let j = 0; j < 3; j++) {
    const y = 548 + 450 * j,
      k = 5.25,
      p = ([x, z]) => [890 + x * k, y - z * k],
      c = [rust, gold, mint][j];
    rect(70, y - 231, 1630, 432, "#192f39", 15);
    for (let x = -140; x <= 140; x += 20)
      line([p([x, 36]), p([x, -35])], "#ffffff16", 2);
    rect(
      ...p([-span / 2, 43]),
      span * k,
      81 * k,
      i === 1 ? "#302a2a" : "#163e51",
    );
    text(
      i === 0 ? 410 : 100,
      y - 174,
      "0" + (j + 1) + "   " + titles[j],
      31,
      c,
    );
    if (i === 2)
      for (let x of b.gates) {
        const [gx, gy] = p([x, -6]);
        rect(gx - 46, gy, 92, 47, "#52636b");
        if (j === 2)
          for (let t of [-26, 0, 26])
            line(
              [
                [gx + t, gy + 22],
                [gx + t, gy + 148],
              ],
              blue,
              13,
            );
      }
    const road = (a, z, color) => {
      rect(...p([a, width / 2]), (z - a) * k, width * k, color);
      line([p([a, 0]), p([z, 0])], paper, 3, "17 18");
    };
    road(-150, -span / 2, "#556367");
    road(span / 2, 150, "#556367");
    road(-span / 2, bounds[0], "#61737b");
    road(bounds[1], span / 2, "#61737b");
    if (i === 0 && j === 1) {
      route([p([0, 27]), p([0, -29])], blue, 10);
      text(...p([6, 20]), "Raised", 25, blue);
    } else
      road(
        ...bounds,
        i === 1 ? ["#6b4038", "#9f6d38", "#c0432d"][j] : "#61737b",
      );
    for (let x of [-span / 2, ...bounds, span / 2])
      line([p([x, 7]), p([x, -7])], ink, 5);
    if (i === 1)
      line(
        [p([-88, 0]), p([-88, -16]), p([84, -16]), p([84, 0])],
        gold,
        6,
        "12 10",
      );
    if (i === 2) {
      for (let l of b.stairs) line(l.map(p), gold, 6, "12 10");
      line([p([-54, -11]), p([54, -11])], gold, 6, "12 10");
    }
    buildings.forEach(([, e, n, w, h], ix) => {
      let [x, z] = orient([e, n]),
        [a, f] = i ? [w, h] : [h, w];
      rect(...p([x - a / 2, z + f / 2]), a * k, f * k, "#58747b", 3);
      let [X, Y] = p([x, z]);
      rect(X - 19, Y - 19, 38, 38, ink, 19);
      text(X, Y + 9, String(ix + 1), 25, paper, "middle");
    });
    function vehicle(x, z, col, len = 16) {
      let [X, Y] = p([x, z]);
      rect(X - (len * k) / 2 - 4, Y - 19, len * k + 8, 38, ink, 6);
      rect(X - (len * k) / 2, Y - 15, len * k, 30, col, 4);
      rect(X - 6, Y - 13, 12, 26, ink);
    }
    if (j < 2)
      for (let x of [-span / 2 - 5, span / 2 + 5])
        line([p([x, 6]), p([x, -6])], rust, 9);
    if (j === 2) {
      const dir = i === 1 ? -1 : 1;
      route([p([-dir * 133, 0]), p([dir * 134, 0])], mint, 9);
      vehicle(-dir * 40, 0, mint);
      vehicle(-dir * 87, 0, mint);
    } else if (i === 0) {
      vehicle(-131, 0, paper);
      if (j === 0) route([p([-10, 32]), p([0, 12])], rust, 9);
      else vehicle(0, -18, blue, 9);
    } else if (i === 1) {
      vehicle(0, 0, rust, 23);
      if (j === 1) {
        vehicle(32, 0, gold);
        route([p([44, 0]), p([65, 0])], gold, 8);
      } else vehicle(105, 0, paper);
    } else {
      vehicle(-110, 0, paper);
      if (j === 0) vehicle(21, 0, rust, 24);
      else vehicle(112, 0, gold);
    }
    block(
      y - 76,
      ["01   Hold", "02   Work order", "03   Release"][j],
      cues[i][j],
      c,
    );
  }
  buildings.forEach(([t], j) =>
    text(1760, 245 + 45 * j, j + 1 + "    " + t, 27, paper),
  );
  const tips = [
    ["Lift travel   +8 to +26 m", "West at top of sheet"],
    ["Lower walk   10 m below", "Stairs south of the road"],
    ["Walk   +11 m     Deck   +18 m", "Three jets confirm service"],
  ][i];
  tips.forEach((t, j) => text(1760, 1560 + j * 43, t, 26, muted));
  text(100, 1682, "20 m", 25, gold);
  line(
    [
      [198, 1674],
      [303, 1674],
    ],
    gold,
    5,
  );
  text(
    375,
    1682,
    "White   Waiting      /      Coral   Hazard or stop      /      Gold   Recovery or walk      /      Mint   Released traffic",
    24,
  );
  await save(
    id + "-states",
    "Building footprints follow the crossing survey.   /   Vehicle positions illustrate the queue.   /   Check deck clearances in the playable blockout.",
  );
}
async function main() {
  for (let i = 0; i < 2; i++) await supply(i);
  for (let i = 0; i < 3; i++) {
    await district(i);
    await deck(i);
  }
}
main();
