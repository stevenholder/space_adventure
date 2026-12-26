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
} = require("../deck-sheet.cjs")(__dirname, "ORBITAL TRAINING");
const {
  rooms,
  openings,
  walk,
  skip,
  targets,
  fixtures,
} = require("./layout.json");
const orange = "#ff873e";
function plan(X, Y, u) {
  const p = ([x, z]) => [X + x * u, Y + z * u];
  const label = (x, y, t, c = white, n = 26) => txt(...p([x, y]), t, n, c);
  const path = (l, c = orange, n = 7, d) => line(l.map(p), c, n, d);
  function shell(ids, doors) {
    for (let i of ids) {
      let [x, y, w, h] = rooms[i];
      grid(...p([x, y]), w * u, h * u, u);
    }
    for (let i of doors) {
      let [x, y, a, b] = openings[i];
      path(
        [
          [x, y],
          [a, b],
        ],
        floor,
        12,
      );
    }
  }
  function object(t, x, y, w, h, c = blue, n = 23) {
    let [a, b] = p([x - w / 2, y - h / 2]);
    if (t) room(a, b, w * u, h * u, t, c, n);
    else rect(a, b, w * u, h * u, c);
  }
  function mark(i, t, c = blue, n = 21) {
    object(t, ...fixtures[i].slice(1), c, n);
  }
  return { p, label, path, shell, object, mark };
}
async function overview() {
  begin(
    "A    /    PRIVATE SESSION",
    "First steps in orbit",
    "1 m grid    •    North −Z ↑    /    East +X →",
  );
  let { p, label, path, shell, object, mark } = plan(120, 720, 26);
  shell([0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5, 6]);
  for (let i = 0; i < fixtures.length; i++) mark(i, "", steel);
  for (let t of targets) {
    disc(...p(t), 28, amber);
    disc(...p(t), 12, amber);
  }
  for (let [x, z] of targets)
    path(
      [
        [x, z + 1.3],
        [x, -2.4],
      ],
      steel,
      3,
      "8 9",
    );
  path(
    [
      [0, 4],
      [0, 24],
    ],
    blue,
    10,
  );
  path(
    [
      [4, 24],
      [16, 24],
    ],
    blue,
    10,
  );
  path(
    [
      [24, 24],
      [40, 24],
    ],
    blue,
    10,
  );
  path(walk);
  path(skip, mint, 5, "12 10");
  for (let [i, [x, y]] of walk.entries())
    if ([0, 1, 2, 4, 7].includes(i)) {
      rect(...p([x - 0.7, y - 0.7]), 36, 36, bg, amber, 18);
      label(x, y + 0.24, "0" + ([0, 1, 2, 4, 7].indexOf(i) + 1), white, 18);
    }
  path(
    [
      [20, 16.5],
      [20, 19.5],
    ],
    mint,
    11,
  );
  label(4.5, 9.4, "Salvage");
  label(20, 9.4, "Fabrication");
  label(32, -9, "RANGE", white, 24);
  label(31, 9.4, "Exit →");
  label(8, 21.5, "Arrivals");
  label(30, 21.5, "Departures");
  label(16, 16.7, "Gate", mint, 23);
  label(42, 15, "Seal", blue, 22);
  note(
    100,
    300,
    "01    /    Sunrise",
    "Begin at the observation glass. Turn north",
    "through the orange door to find the motor.",
  );
  note(
    100,
    498,
    "Shortcut    /    Mint dots",
    "The gate opens only on confirmation.",
    "Both routes end at the same dock.",
  );
  note(
    1380,
    310,
    "02    /    Salvage",
    "Check the motor and both racks. Go east",
    "to reach the fabrication bench.",
  );
  note(
    1380,
    556,
    "03    /    Fabrication",
    "Build the Pocket Pulser, then continue east.",
    "Face north at the bend to see three targets.",
  );
  note(
    1380,
    800,
    "04    /    Range",
    "Hit all three targets and complete a reload.",
    "Follow the orange turn south to departures.",
  );
  note(
    1380,
    1048,
    "05    /    Shuttle",
    "Check the manifest by the two readers.",
    "The optional flight preview returns here.",
    "Confirm separately to board.",
  );
  await save(
    "route",
    "Orange    /    Qualification walk      •      Mint    /    Confirmed skip      •      Blue    /    Observation glass",
  );
}
async function shop() {
  begin(
    "B    /    02 + 03",
    "Motor to workbench",
    "1 m grid    •    North −Z ↑    /    26 × 12 m",
  );
  let { shell, mark, path, object, label } = plan(110, 296, 75);
  shell([0, 1], [0, 1, 2]);
  mark(0, "Motor", amber, 30);
  mark(1, "Cases");
  mark(2, "Reel");
  mark(3, "Fabrication bench", amber, 28);
  object("R 01", 1.65, 1.06, 3.07, 1.23);
  object("R 02", 11.97, 1.06, 3.07, 1.23);
  label(2.1, 2.35, "Satellite", mint, 23);
  label(12, 2.35, "Regulator + magazine", mint, 21);
  for (let x of [5.8, 10.2]) object("", x, 3.8, 0.7, 1.56, steel);
  object("Harness", 20, 2.75, 4.66, 0.56, blue);
  object("Storage", 20, 11, 2.84, 1.15);
  for (let i of [16.87, 23.13]) object("Lockers", i, 11.16, 3, 1.23);
  path([
    [8, 12],
    [8, 6],
    [26, 6],
  ]);
  for (let x of [8, 20]) {
    path(
      [
        [x, 6],
        [x, 4.9],
      ],
      mint,
      6,
      "12 9",
    );
    label(
      x === 8 ? 9.8 : x,
      6.8,
      x === 8 ? "02    /    Reclaim" : "03    /    Assemble",
      amber,
      26,
    );
  }
  label(8, 12.76, "↑   From arrivals");
  label(24.3, 5.57, "Range   →");
  note(
    160,
    860,
    "Salvage",
    "Strip all three marked items.",
    "Pick up the loose magazine.",
  );
  note(
    1240,
    868,
    "Fabrication",
    "The bench faces the orange line.",
    "Return to collect the finished tool.",
  );
  await save(
    "work",
    "Mint dashes    /    Interaction approach      •      Secondary fixtures simplified for orientation",
  );
}
async function range() {
  begin(
    "C    /    04",
    "Practice lanes",
    "1 m grid    •    North −Z ↑    /    18 m lane extension",
  );
  let { p, path, mark, label } = plan(180 - 26 * 48, 1124, 48);
  grid(180, 260, 576, 1008, 48);
  rect(204, 1124, 528, 115, "#365b59");
  mark(8, "Continuous rail", amber);
  for (let [i, [x, z]] of targets.entries()) {
    path(
      [
        [x, -3],
        [x, z],
      ],
      steel,
      6,
      "18 12",
    );
    for (let r of [48, 32, 14]) disc(...p([x, z]), r, amber);
    label(x, -16.4, "0" + (i + 1));
    for (let j = 0; j < 5; j++)
      path(
        [
          [x - 1.3, -3.4 - j * 2.5],
          [x - 1, -3.4 - j * 2.5],
        ],
        white,
        4,
      );
  }
  path([
    [32, 2.95],
    [32, 0.5],
    [36, 0.5],
    [36, 2.95],
  ]);
  label(32, 4, "From 03");
  label(36, 4, "To 05");
  note(
    884,
    334,
    "A    /    North wall",
    "The return tracks end at three fixed target carriers.",
    "A lit outline indicates a target that still needs a hit.",
  );
  note(
    884,
    564,
    "B    /    Approach",
    "Stay on the green side of the rail. All three faces are visible",
    "from the centre. Refill and reload at the line.",
  );
  note(
    884,
    790,
    "C    /    Clearance",
    "Each target counts once. Complete a reload as well.",
    "Wait for the qualification caption before heading south.",
  );
  note(
    884,
    1030,
    "D    /    Follow 05",
    "Leave by the east turn. The floor stripes lead straight",
    "through the departure doorway to the shuttle readers.",
  );
  await save(
    "range",
    "Green    /    Practice zone south of the barrier      •      Carrier centres 3.75 m apart",
  );
}
async function boarding() {
  begin(
    "D    /    01 + 05",
    "From sunrise to the shuttle",
    "1 m grid    •    North −Z ↑    /    East +X →",
  );
  let { p, label, path, shell, object, mark } = plan(110, 370 - 12 * 44, 44);
  shell([4, 5, 6], [0, 4, 5, 6]);
  for (let x of [5, 14, 26, 35]) object("Seats", x, 23, 5.48, 1.2, blue, 20);
  path(
    [
      [0, 12],
      [0, 24],
    ],
    blue,
    10,
  );
  path(
    [
      [4, 24],
      [16, 24],
    ],
    blue,
    11,
  );
  path(
    [
      [24, 24],
      [40, 24],
    ],
    blue,
    11,
  );
  path([
    [8, 12],
    [8, 18],
  ]);
  path([
    [36, 12],
    [36, 18],
    [39, 18],
  ]);
  path(skip, mint, 8, "16 12");
  path(
    [
      [20, 16.5],
      [20, 19.5],
    ],
    mint,
    12,
  );
  for (let i of [6, 7, 9]) mark(i, "", amber);
  mark(4, "Board", blue, 18);
  mark(5, "Bags");
  for (let x of [23.07, 32.91])
    object("Plants", x, 13.24, 2.51, 1.04, mint, 18);
  for (let x of [8, 39]) disc(...p([x, 18]), 16, white);
  label(8, 11.15, "To salvage ↑", amber);
  label(36, 11.15, "From range ↓", amber);
  label(8, 17, "Start");
  label(16, 17, "Confirm skip", mint);
  label(30, 17, "Departures");
  label(42, 15.25, "4 m link");
  label(42, 21.25, "Hatch", amber);
  label(10, 21.5, "Observation lounge", blue);
  label(31, 21.5, "Planet glass", blue);
  label(38, 21, "Pass", amber, 22);
  note(
    110,
    1042,
    "01    /    Arrivals",
    "Start at (8, 18). The sunrise is the first",
    "landmark. Turn north for training or",
    "head east to the confirmation gate.",
  );
  note(
    826,
    1042,
    "05    /    Review",
    "The two readers frame the approach.",
    "Use the dock to check your kit or preview",
    "the descent over the relay dish.",
  );
  note(
    1510,
    1042,
    "05    /    Board",
    "The shuttle lies along the east wall.",
    "Review the manifest and confirm to travel.",
    "A preview alone leaves you at the dock.",
  );
  await save(
    "dock",
    "Mint    /    Direct route through the gate      •      Amber    /    Pass readers and sealed hatch",
  );
}
async function hangars() {
  begin(
    "B1    /    PROPOSED SERVICE DECK",
    "Two maintenance bays",
    "1 m grid    •    40 × 24 m    /    North −Z ↑",
  );
  let { p, label, path, object } = plan(100, 280, 43);
  grid(100, 280, 1720, 1032, 43);
  path(
    [
      [0, 5],
      [40, 5],
    ],
    white,
    6,
  );
  path(
    [
      [24, 5],
      [24, 24],
    ],
    white,
    6,
  );

  for (let [a, b, t] of [
    [0, 10, "Spares"],
    [10, 19, "Crane control"],
    [19, 24, "Lift"],
    [24, 33, "Motor store"],
    [33, 40, "Charging"],
  ]) {
    object(t, (a + b) / 2, 2.5, b - a, 5, blue, 24);
  }
  for (let x of [5, 15, 21, 28, 36])
    path(
      [
        [x - 1, 5],
        [x + 1, 5],
      ],
      floor,
      12,
    );
  path(
    [
      [3, 24],
      [21, 24],
    ],
    blue,
    14,
  );
  path(
    [
      [27, 24],
      [37, 24],
    ],
    blue,
    14,
  );
  for (let x of [4, 20])
    path(
      [
        [x, 7],
        [x, 22],
      ],
      amber,
      5,
      "16 8",
    );
  object("Shuttle|cradle", 12, 14.6, 6, 13, blue, 29);
  for (let x of [7, 17]) object("Pod", x, 10.5, 2.4, 4.8, blue, 23);
  path(
    [
      [21, 5],
      [21, 6.5],
      [22.5, 6.5],
      [22.5, 21],
      [15.5, 21],
    ],
    mint,
    7,
    "12 10",
  );
  path(
    [
      [24, 14],
      [24, 17],
    ],
    floor,
    14,
  );
  path(
    [
      [22.5, 15.5],
      [27, 15.5],
      [27, 6.5],
      [28, 6.5],
      [28, 5],
    ],
    mint,
    7,
    "12 10",
  );
  disc(...p([32, 15]), 180, white);
  object("Tug stand", 32, 15, 6, 4, amber, 26);
  object("Cart", 30, 8, 3, 2, blue, 22);
  label(12, 23, "A    /    18 m opening", blue);
  label(32, 23, "B    /    10 m opening", blue);
  for (let [y, t, c] of [
    [350, "A   Shuttle", white],
    [426, "Crane rails", amber],
    [495, "Service walk", mint],
    [853, "B   Recovery", white],
    [928, "Motor cart", blue],
    [1002, "Tug pad", amber],
  ])
    txt(1885, y, t, 26, c, "start");
  await save(
    "hangars",
    "Concept only    /    Crew lift to the service spine. The live boarding route stays on the upper deck.",
  );
}
async function main() {
  await overview();
  await shop();
  await range();
  await boarding();
  await hangars();
}
main();
