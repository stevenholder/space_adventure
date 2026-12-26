const sharp = require("sharp"),
  fs = require("fs"),
  path = require("path");
const model = require("../../../../server/data/haven/system.json")
  .places.flatMap((p) => p.stations || [])
  .find((s) => s.id === "space.haven-station");
const bg = "#102028",
  floor = "#203842",
  white = "#fff1d7",
  blue = "#85cced",
  amber = "#ffbf68",
  mint = "#86f1ce",
  rust = "#ec9679",
  steel = "#4b6874";
let s;
function rect(x, y, w, h, c = bg, b = "none", r = 0, n = 3) {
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
    '" stroke-width="' +
    n +
    '"/>';
}
function txt(x, y, t, z = 26, c = white, a = "middle") {
  s +=
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    a +
    '" font-size="' +
    z +
    '" fill="' +
    c +
    '">' +
    t +
    "</text>";
}
function line(pts, c = steel, n = 3, d = "none") {
  s +=
    '<polyline points="' +
    pts.join(" ") +
    '" stroke="' +
    c +
    '" stroke-width="' +
    n +
    '" fill="none" stroke-dasharray="' +
    d +
    '"/>';
}
function disc(x, y, r, c, n = 4) {
  s +=
    '<circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="' +
    r +
    '" stroke="' +
    c +
    '" stroke-width="' +
    n +
    '" fill="none"/>';
}
function begin(no, name, sub) {
  s =
    '<svg xmlns="http://www.w3.org/2000/svg" width="2200" height="1500" font-family="Arial, sans-serif" font-weight="bold">';
  rect(0, 0, 2200, 1500);
  txt(70, 78, "HAVEN STATION    /    " + no, 30, amber, "start");
  txt(70, 151, name, 58, white, "start");
  txt(2130, 144, sub, 29, blue, "end");
  line([
    [70, 194],
    [2130, 194],
  ]);
}
async function save(k, t) {
  line([
    [70, 1394],
    [2130, 1394],
  ]);
  txt(70, 1454, t, 27, mint, "start");
  txt(2130, 1454, "SUNWARD DIVIDE    /    HAVEN", 24, amber, "end");
  let f = path.join(__dirname, k + "-plan");
  fs.writeFileSync(f + ".svg", s + "</svg>\n");
  await sharp(Buffer.from(s + "</svg>"))
    .webp({ quality: 96, smartSubsample: true })
    .toFile(f + ".webp");
}
function grid(x, y, w, h, u) {
  rect(x, y, w, h, floor, white, 8, 6);
  for (let i = u; i < w; i += u)
    line(
      [
        [x + i, y],
        [x + i, y + h],
      ],
      "#36515c",
      1,
    );
  for (let j = u; j < h; j += u)
    line(
      [
        [x, y + j],
        [x + w, y + j],
      ],
      "#36515c",
      1,
    );
}
function room(x, y, w, h, name, c = blue, z = 25) {
  rect(x, y, w, h, bg, c, 7);
  let lines = name.split("|");
  lines.forEach((t, i) =>
    txt(
      x + w / 2,
      y + h / 2 + z * (0.34 + (i - (lines.length - 1) / 2) * 1.23),
      t,
      z,
      c,
    ),
  );
}
function note(x, y, name, ...rows) {
  txt(x, y, name, 32, amber, "start");
  rows.forEach((t, i) => txt(x, y + 48 + i * 37, t, 26, white, "start"));
}
function row(x, y, scale, height, items, top) {
  for (let [t, w, c] of items) {
    room(x, y, w * scale, height, t, c, 23);
    let v = y + (top ? height : 0);
    line(
      [
        [x + (w * scale) / 2 - 18, v],
        [x + (w * scale) / 2 + 18, v],
      ],
      floor,
      9,
    );
    x += w * scale;
  }
}
async function flight() {
  begin(
    "00    /    FLIGHT DECK",
    "The double comb",
    "60 × 48 m    •    2 m grid    •    +Z toward mouth ↑",
  );
  grid(110, 290, 1200, 960, 40);
  line(
    [
      [110, 290],
      [1310, 290],
    ],
    blue,
    12,
  );
  txt(710, 258, "OPEN THRESHOLD     /     14 m CLEAR", 27, blue);
  for (let side of [-1, 1]) {
    for (let z of [-10, -2, 14])
      rect(710 + side * 587 - 13, 770 - z * 20 - 40, 26, 80, amber);
    for (let z of [-12, -4, 12])
      line(
        [
          [710 + side * 600, 770 - z * 20 - 38],
          [710 + side * 600, 770 - z * 20 + 38],
        ],
        steel,
        14,
      );
    for (let i of [10, 18, 26])
      rect(710 + side * i * 20 - 70, 1238, 140, 18, steel);
  }
  for (let [i, [x, z]] of model.pads.entries()) {
    let a = 710 + 20 * x,
      b = 770 - 20 * z,
      c = i === 1 ? amber : blue;
    line(
      [
        [a, 305],
        [a, b - 127],
      ],
      c,
      3,
      "12 11",
    );
    disc(a, b, 112, c, 6);
    disc(a, b, 94, c, 2);
    for (let j of [-1, 1]) rect(a + j * 112 - 5, b - 14, 10, 28, c);
    txt(a, b + 9, "0" + (i + 1), 54, c);
    txt(a, b + 46, i === 1 ? "SHUTTLE" : "LIFT", 19, c);
  }
  line(
    [
      [710, 770],
      [710, 1244],
    ],
    mint,
    9,
    "14 9",
  );
  rect(762, 1014, 40, 16, amber);
  txt(823, 1032, "Kiosk", 23, amber, "start");
  disc(710, 1110, 13, mint);
  txt(676, 1119, "Arrival", 24, mint, "end");
  rect(590, 1232, 240, 28, rust);
  txt(710, 1312, "ARRIVALS    /    SEALED", 29, rust);
  note(
    1420,
    297,
    "01    /    Approach",
    "Fly in from +Z between the amber brackets.",
    "The blue line marks the field. Follow a lane",
    "to the numbered target assigned to you.",
  );
  note(
    1420,
    536,
    "02    /    Shuttle",
    "The nose faces the mouth. Leave by the",
    "rear ramp and follow the mint walk between",
    "04 and 05. The kiosk is on the +X side.",
  );
  note(
    1420,
    780,
    "03    /    Service",
    "Four lifts handle visiting ships. Keep the",
    "six ochre hose stations at the walls. Grey",
    "panels flank the arrivals pressure door.",
  );
  note(
    1420,
    1020,
    "04    /    Proposed connections",
    "Beyond the seal, take the aft passage to",
    "either shoulder. Two lifts rise to the spar.",
  );
  room(1420, 1190, 213, 100, "W   /   Market", mint);
  room(1650, 1190, 230, 100, "Arrivals", rust);
  room(1898, 1190, 232, 100, "E   /   Homes", mint);
  await save(
    "flight",
    "Game coordinates for pad centres and arrival point. Target rings and taxi lines are diagrammatic.",
  );
}
async function spar(w) {
  begin(
    w ? "01 W    /    PUBLIC SPAR" : "01 E    /    RESIDENTIAL SPAR",
    w ? "Estuary Market" : "Window Row",
    "Proposal    •    +5 m    •    1 m grid    •    +Z ↑",
  );
  let x = 108;
  grid(x, 320, 1984, 320, 32);
  let top = w
    ? [
        ["Estuary lounge", 16],
        ["Tea", 5],
        ["Noodles", 6],
        ["Fruit", 5],
        ["Fish", 5],
        ["Bakery", 6],
        ["Clinic", 10, mint],
        ["Triage", 5, mint],
        ["W", 4, amber],
      ]
    : [
        ["E", 4, amber],
        ["Mail", 5],
        ["Window seats", 10],
        ["01", 5],
        ["02", 5],
        ["03", 5],
        ["04", 5],
        ["05", 5],
        ["06", 5],
        ["Family room", 13],
      ];
  let bottom = w
    ? [
        ["Lookout", 8],
        ["Timetable", 8],
        ["Tables", 8],
        ["Tools", 6],
        ["Parts", 6],
        ["Trade", 6],
        ["Lockers", 7],
        ["Pharmacy", 9],
        ["Exit", 4, rust],
      ]
    : [
        ["Exit", 4, rust],
        ["Laundry", 8],
        ["Showers", 7],
        ["07", 5],
        ["08", 5],
        ["09", 5],
        ["10", 5],
        ["11", 5],
        ["12", 5],
        ["Galley", 6],
        ["Dining", 7],
      ];
  for (let a of [top, bottom])
    require("assert").equal(
      a.reduce((n, r) => n + r[1], 0),
      62,
    );
  row(x, 320, 32, 128, top, true);
  row(x, 512, 32, 128, bottom, false);
  line(
    [
      [142, 480],
      [2060, 480],
    ],
    mint,
    6,
    "20 9",
  );
  txt(
    108,
    275,
    w ? "WEST   /   COLLECTOR END" : "EAST LIFT   /   FROM ARRIVALS",
    25,
    amber,
    "start",
  );
  txt(
    2092,
    275,
    w ? "FROM ARRIVALS   /   WEST LIFT" : "COLLECTOR END",
    25,
    amber,
    "end",
  );
  txt(
    110,
    754,
    w ? "DETAIL    /    6 × 4 m noodle stall" : "DETAIL    /    5 × 4 m cabin",
    33,
    white,
    "start",
  );
  grid(110, 810, w ? 780 : 650, 520, 65);
  if (w) {
    room(130, 830, 210, 130, "Cold store");
    room(345, 830, 264, 130, "Hot line", amber);
    room(620, 830, 245, 130, "Sink");
    room(130, 1180, 300, 120, "Order", mint);
    room(430, 1180, 252, 120, "Pickup", mint);
    line(
      [
        [785, 1330],
        [785, 1070],
        [270, 1070],
      ],
      mint,
      6,
      "11 9",
    );
  } else {
    room(130, 830, 280, 120, "Window desk");
    room(540, 830, 190, 290, "Stacked|bunks", amber);
    room(130, 1000, 155, 300, "Wash|pod");
    room(540, 1150, 190, 150, "Lockers");
    line(
      [
        [440, 1330],
        [440, 1030],
        [330, 1030],
      ],
      mint,
      6,
      "11 9",
    );
  }
  note(
    1010,
    842,
    w ? "A   /   Shuttle rush" : "A   /   Walking home",
    ...(w
      ? [
          "Turn left from the west lift. The clinic is the first stop.",
          "Queue inside each stall so the two-metre aisle stays clear.",
          "The timetable faces the lounge across the walk.",
        ]
      : [
          "Collect mail by the lift. Six pairs of homes share a quiet aisle.",
          "The window seats give visitors somewhere to wait.",
          "The galley opens opposite the common room at the far end.",
        ]),
  );
  note(
    1010,
    1090,
    w ? "B   /   Morning delivery" : "B   /   Night shift",
    ...(w
      ? [
          "Bring chilled trays up W before the first breakfast rush.",
          "Load the cold store through the stall opening on the right.",
          "Serve from the two counters facing the aisle.",
        ]
      : [
          "A recessed entry keeps shoes and bags off the walk.",
          "Pull the privacy screen across the bunks before dawn.",
          "Take washing to the shared machines beside the showers.",
        ]),
  );
  await save(
    w ? "west" : "east",
    "Detail grid 0.5 m    /    Mint dashes show circulation. Coral marks the escape stair to the aft passage.",
  );
}
async function crew(lower) {
  begin(
    lower ? "B1    /    SERVICE" : "02    /    TRAFFIC",
    lower ? "Freight and cooling" : "Control lantern",
    lower
      ? "Proposal    •    −11 m    •    1 m grid    •    +Z ↑"
      : "Proposal    •    +31 m    •    1 m grid    •    +Z ↑",
  );
  if (lower) {
    grid(100, 300, 1200, 960, 30);
    row(
      100,
      300,
      30,
      240,
      [
        ["Inbound|pods", 10],
        ["Seal check", 8],
        ["Tug charge", 9],
        ["Parts cage", 13],
      ],
      true,
    );
    row(
      220,
      660,
      30,
      270,
      [
        ["Sort", 5],
        ["Pump A", 7, amber],
        ["Heat loop", 8, amber],
        ["Pump B", 7, amber],
        ["Tools", 5],
      ],
      false,
    );
    row(
      100,
      1050,
      30,
      210,
      [
        ["Freight F", 8, mint],
        ["Cold store", 9],
        ["Valves", 7, amber],
        ["Suit room", 9],
        ["Stair", 7, rust],
      ],
      false,
    );
    line(
      [
        [220, 1050],
        [220, 990],
        [150, 990],
        [150, 600],
        [1240, 600],
        [1240, 990],
        [220, 990],
      ],
      mint,
      6,
      "16 10",
    );
    for (let i = 0; i < 4; i++)
      line(
        [
          [160, 565 + i * 22],
          [180, 578 + i * 22],
        ],
        amber,
        5,
      );
    note(
      1390,
      320,
      "A    /    Pod circuit",
      "F descends in the aft spine. A short link",
      "reaches the lower gate. Run clockwise to",
      "the seal desk and return past the tools.",
    );
    note(
      1390,
      610,
      "B    /    Coolant watch",
      "Two pumps feed the exchanger below.",
      "Use the valve station to isolate a pump.",
      "Keep the four-metre tug loop open.",
    );
    note(
      1390,
      900,
      "C    /    Broken seal",
      "Leave a suspect pod at inbound. Fetch",
      "the quartermaster from the parts cage.",
      "The cold store stays open for the market.",
    );
  } else {
    grid(100, 332, 1242, 782, 46);
    line(
      [
        [166, 324],
        [1270, 324],
      ],
      blue,
      12,
    );
    txt(721, 283, "+Z    /    APPROACH GLASS", 25, blue);
    for (let [i, t] of ["Inbound", "Pad desk", "Outbound"].entries()) {
      let x = 220 + i * 370;
      room(x, 431, 268, 105, t, blue);
      disc(x + 134, 593, 31, amber);
    }
    room(130, 700, 217, 118, "Weather");
    room(501, 700, 440, 118, "Traffic table", amber);
    room(1090, 700, 218, 118, "Radio");
    row(
      100,
      884,
      46,
      230,
      [
        ["Shift office", 7],
        ["Briefing", 6],
        ["Lift T", 4, mint],
        ["Logs", 6],
        ["Stair", 4, rust],
      ],
      false,
    );
    line(
      [
        [790, 888],
        [790, 850],
        [423, 850],
        [423, 659],
        [721, 659],
        [721, 630],
      ],
      mint,
      6,
      "12 8",
    );
    note(
      1410,
      336,
      "A    /    Watch floor",
      "Inbound calls the approach. The centre",
      "desk checks the pad and shuttle clock.",
      "Outbound watches the departing ship.",
    );
    note(
      1410,
      630,
      "B    /    Handover",
      "Enter from T at the back. Collect a watch",
      "slip from Logs and meet the other shift",
      "at the traffic table before taking a seat.",
    );
    note(
      1410,
      926,
      "C    /    Clear sightline",
      "Keep cabinets behind the operators.",
      "The three seats face the same field that",
      "pilots see between the amber brackets.",
    );
    txt(
      100,
      1240,
      "ACCESS    /    Aft staff stair to roof passage   →   T lift in lantern neck   →   watch floor",
      29,
      mint,
      "start",
    );
  }
  await save(
    lower ? "lower" : "tower",
    "Crew access    /    Coral marks the escape stair. Passenger routes stay clear of working decks.",
  );
}
async function section() {
  begin(
    "GUIDE    /    ORBIT",
    "Find your deck",
    "Proposed connections    •    schematic section",
  );
  for (let [y, h] of [
    [350, "+31"],
    [635, "+5"],
    [915, "0"],
    [1210, "−11"],
  ]) {
    txt(86, y + 9, h + " m", 29, blue, "start");
    line(
      [
        [220, y],
        [2110, y],
      ],
      steel,
      2,
      "4 12",
    );
  }
  for (let x of [262, 1938]) {
    for (let j = 0; j < 14; j++)
      rect(x - 55, 390 + j * 38, 110, 28, "#224970", blue, 3, 1);
    rect(x - 7, 365, 14, 580, white);
  }
  line(
    [
      [730, 900],
      [730, 630],
      [386, 630],
    ],
    mint,
    13,
  );
  line(
    [
      [1470, 900],
      [1470, 630],
      [1814, 630],
    ],
    mint,
    13,
  );
  line(
    [
      [730, 900],
      [1470, 900],
    ],
    mint,
    13,
  );
  line(
    [
      [1350, 900],
      [1350, 350],
      [1130, 350],
    ],
    amber,
    8,
    "16 9",
  );
  line(
    [
      [850, 900],
      [850, 1210],
      [1100, 1210],
    ],
    amber,
    8,
    "16 9",
  );
  room(
    880,
    259,
    440,
    182,
    "02    /    Traffic control|Watch floor and radio",
    amber,
    31,
  );
  room(352, 535, 430, 200, "01 W    /    Market|Clinic and lounge", mint, 31);
  room(1418, 535, 430, 200, "01 E    /    Homes|Cabins and galley", mint, 31);
  room(904, 790, 392, 228, "00    /    Flight|Pad 02 and Arrivals", white, 31);
  room(
    914,
    1120,
    475,
    185,
    "B1    /    Freight|Cold store and pumps",
    amber,
    31,
  );
  txt(660, 818, "W lift", 26, mint);
  txt(1540, 818, "E lift", 26, mint);
  txt(1390, 472, "Roof passage to T", 25, amber, "start");
  txt(820, 1100, "F lift", 26, amber, "end");
  note(
    258,
    1040,
    "Passenger walk",
    "From the shuttle ramp, follow the",
    "mint lights to the aft seal. The two",
    "shoulder lifts serve opposite wings.",
  );
  note(
    1510,
    1040,
    "Crew routes",
    "Follow the aft spine up to the",
    "lantern or down to the freight",
    "gate. Both bypass the hangar.",
  );
  await save(
    "guide",
    "Mint    /    Passenger route      •      Ochre    /    Crew access      •      Heights measured from the landing deck.",
  );
}
async function main() {
  await section();
  await flight();
  await spar(true);
  await spar(false);
  await crew(true);
  await crew(false);
}
main();
