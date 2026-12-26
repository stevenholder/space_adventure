const data = "../../../../server/data/haven/";
const { radius } = require(data + "planets.json").planets.find(
  (p) => p.id === "haven",
);
const zone = (k) => require(data + "zones/" + k + ".json");
const port = zone("relay"),
  camp = zone("camp"),
  scrap = zone("outpost");
const herd = require(data + "wildlife.json").herds.find(
  (h) => h.def === "mob.blob.green_blob",
);
const { missions } = require(data + "missions.json");
// Coordinates in this survey are east, north. The game's local X points west.
const en = ({ pos: [x, , z] }) => [-x, z];
function project({ origin_dir: [x, y, z] }) {
  const r = Math.hypot(x, z);
  if (!r) return [0, 0];
  const k = (radius * Math.atan2(r, y)) / r;
  return [-x * k, z * k];
}
const anchors = {
  camp: project(camp),
  scrap: project(scrap),
  herd: project(herd),
};
const routes = {
  scrap: [
    [27, 0],
    [50, 0],
    [77, 36],
    [128, 48],
    [176, 92],
    [201, 135],
    [278, 144],
    [311, 174],
    anchors.scrap,
  ],
  camp: [
    [-26, 0],
    [-49, 0],
    [-68, 25],
    [-116, 46],
    [-158, 105],
    [-209, 114],
    [-260, 173],
    [-329, 182],
    [-375, 233],
    anchors.camp,
  ],
};
const nodes = (z) => z.entities.filter((e) => e.type === "node");
const resources = {
  yard: nodes(port).filter((e) => e.def === "node.wreck"),
  mine: nodes(port).filter((e) => e.pos[0] > 18),
  camp: nodes(camp),
  scrap: nodes(scrap),
};
module.exports = {
  radius,
  port,
  camp,
  scrap,
  herd,
  en,
  project,
  anchors,
  routes,
  resources,
  missions,
};
