const fs = require("node:fs");
const definitions = [
  [
    "compact",
    "Breakwater Compact",
    "narrows",
    "North Sound",
    "Rivet",
    1200,
    "#87cdfd",
    [
      [
        "sound",
        "Causeway gate",
        "arch",
        0,
        "Follow the blue lintel across the inlet. The bank and dispatch counter sit inside the gate. Look through the quay to the radar dome above Harbour Ops.",
      ],
      [
        "sea",
        "Sea Gate",
        "landing",
        0,
        "Rivet lands on caissons 2.4 m above the water. Take the sheltered path past Marine Rescue, then cross the raised causeway. The separate vehicle lift serves the outer end of the apron.",
      ],
      [
        "triage",
        "Marine triage",
        "depot",
        0,
        "Bring a sealed case to the counter between the two cots. The medic can move from either patient to the bench without passing through the queue.",
      ],
      [
        "dispatch",
        "Harbour Ops",
        "depot",
        1,
        "Trace the last call from the west buoy on the chart table. One console receives the Fog Bell report while the other assigns a crew to Lifeline.",
      ],
      [
        "chill",
        "Cold store",
        "depot",
        2,
        "Take a blue case from a rack to the chiller. Pass it to the porter on the quay and follow the same case to the rescue crew.",
      ],
      [
        "hoist",
        "Watch room",
        "watch",
        0,
        "Climb three flights to the glass gallery. From 15.36 m up, track the orange launch from the water to its cradle. Keep the crane sweep open below.",
      ],
    ],
    [
      "Carry the cold case",
      "A clinic at Lifeline is down to its last case. Find the west depot and wait for the handler to release the next one.",
      "Meet the porter by the cradle. The duty officer has a boat report from Fog Bell and can choose a road or launch transfer.",
      "The launch returns, the porter brings back the empty case and the medic resets the cots. The player can speak to a recruiter or return to port.",
    ],
  ],
  [
    "league",
    "Kiln League",
    "iron",
    "Cinder Rim",
    "Switchback",
    1500,
    "#ff9b78",
    [
      [
        "ridge",
        "Haul gate",
        "gate",
        0,
        "Follow the paired steel braces at the road cut. The scanner is the handoff from the public road to the works. Look up to see ore crossing the wall.",
      ],
      [
        "apron",
        "Plate yard",
        "landing",
        0,
        "Leave Switchback on the marked lane for the apron gate. The saw shed and plate crane flank the route. Keep the vehicle lift separate from the shuttle circle.",
      ],
      [
        "smelt",
        "Smelting hall",
        "works",
        0,
        "A smelter checks the furnace mouth from a screened console. Watch a charge move from the hopper to the furnace before taking a sample to the bench.",
      ],
      [
        "casting",
        "Casting hall",
        "works",
        1,
        "Follow the crane rail to a row of billet moulds. The player collects cooled parts from the aisle side. The crane and hot end stay behind the rail.",
      ],
      [
        "fitting",
        "Fitting hall",
        "works",
        2,
        "The millwright measures a bearing at the bench. Match it to the wheel hub on the central stand, then send the completed assembly to Axle.",
      ],
      [
        "quarry",
        "Quarry elevator",
        "elevator",
        0,
        "Climb through the quarry gate to the upper bench. From here the trestles point back to the stockyard. Listen for ore striking the hopper below.",
      ],
    ],
    [
      "Return a truck to service",
      "A recovery rig at Axle has lost a bearing. Ride with the ore crew and collect a tagged sample at the elevator.",
      "Compare the finished billet with the damaged part at the fitting bench. A Red Cut flatbed can take the new hub west.",
      "The rig returns to Iron Pass. An empty transport rack comes back to the yard for the next shift.",
    ],
  ],
  [
    "assembly",
    "Canopy Assembly",
    "sluice",
    "Mistwood Lagoon",
    "Lumen",
    1400,
    "#96edba",
    [
      [
        "ford",
        "Lagoon approach",
        "arch",
        0,
        "From the ford, follow the pair of jade arches along the low walk. Three ribbons of falling water mark the far bank. Keep the view across the pool open.",
      ],
      [
        "garden",
        "Garden landing",
        "landing",
        0,
        "Lumen sets down among curved planters on the raised deck. A separate lift serves the bluff side. The connecting gangway reaches the upper arch without descending to the water.",
      ],
      [
        "intake",
        "Specimen desk",
        "stall",
        0,
        "Hand a wet sample to the surveyor at the low counter. The workbench is within reach. Leave the ten steps to the growing rooms free of specimen crates.",
      ],
      [
        "grow",
        "Growing rooms",
        "house",
        4,
        "Three glazed wings meet at a teak junction. Compare fresh growth in one bed with a control sample in the next. A clear centre aisle lets a grower reach either side.",
      ],
      [
        "seed",
        "Seed archive",
        "seedhouse",
        0,
        "Slip through the side door beside the upper arch. Amber drawers hold the dry reference stock apart from the wet lab. Match the sample to a seed lot.",
      ],
      [
        "survey",
        "Survey cupola",
        "lab",
        0,
        "Cross to the end of the survey deck. A pair of desks faces the lagoon beneath the cupola. Compare the field report from High Leaf with a filter sample from Spore.",
      ],
    ],
    [
      "Trace a cloudy sample",
      "A grower spots sediment in the lagoon. Collect a sealed tube at the low counter and walk it up to the glasshouses.",
      "Match the sample to the seed archive, then use the survey desk to identify the affected channel. Send the report to High Leaf.",
      "Spore receives the correct filter order. The next truck brings the empty sample carriers back to the desk.",
    ],
  ],
];
const en = ([x, y, z]) => [-x, z];
for (const [
  id,
  name,
  front,
  area,
  ship,
  range,
  color,
  shots,
  trial,
] of definitions) {
  const zone = require("../../../../server/data/haven/zones/" + id + ".json");
  const props = zone.props.map(({ asset, pos, yaw }) => [
    asset.split(".").pop(),
    ...en(pos),
    pos[1],
    yaw,
  ]);
  const stops = shots.map(([file, title, asset, index, copy]) => ({
    file,
    title,
    asset,
    index,
    copy,
    en: props.filter((p) => p[0] === asset)[index].slice(1, 3),
  }));
  const data = {
    id,
    name,
    front,
    area,
    ship,
    range,
    color,
    stops,
    trial,
    origin: zone.origin_dir,
    units:
      "Local metres. Prop rows are short asset name, minus X, Z, height, yaw degrees.",
    props,
    staff: zone.entities
      .filter((p) => p.type === "npc")
      .map(({ def, pos }) => [def, ...en(pos), pos[1]]),
  };
  fs.writeFileSync(id + ".json", JSON.stringify(data, null, 2) + "\n");
}
