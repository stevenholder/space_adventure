// Compare atlas geography with the six existing origins without moving either.
const { data, distance } = require("./wilderness/network.cjs");
const dir = "../../../server/data/haven/";
const R = require(dir + "planets.json").planets.find(
  (p) => p.id === "haven",
).radius;
const D = Math.PI / 180;
const zones = {
  relay: 0,
  outpost: 15,
  camp: 14,
  compact: 1,
  assembly: 3,
  league: 2,
};
function project([lon, lat]) {
  const x = Math.sin(lon * D) * Math.cos(lat * D),
    z = Math.sin(lat * D),
    y = Math.cos(lon * D) * Math.cos(lat * D);
  const h = Math.hypot(x, z),
    k = h ? (R * Math.atan2(h, y)) / h : 0;
  return [x * k, z * k];
}
const pins = Object.entries(zones).map(([zone, index]) => {
  const [x, y, z] = require(dir + "zones/" + zone + ".json").origin_dir;
  const game = [Math.atan2(-x, y) / D, Math.atan2(z, Math.hypot(x, y)) / D];
  const planned = data.nodes[index];
  return {
    zone,
    name: data.names[index],
    game: project(game),
    atlas: project(planned),
    range: Math.round(distance([0, 0], game)),
    offset: distance(game, planned).toFixed(1),
  };
});
if (require.main === module)
  console.table(
    pins.map(({ zone, name, range, offset }) => ({
      zone,
      name,
      range,
      offset,
    })),
  );
module.exports = pins;
