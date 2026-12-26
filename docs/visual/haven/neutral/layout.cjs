const anchors = require("../anchors.json").sites;
const rooms = require("./rooms.json");
const layouts = {
  net: require("../narrows.json").compounds[0],
  clay: require("../iron.json").compounds[0],
  reed: require("../sluice.json")
    .details.find(([id]) => id === 12)
    .slice(3),
};
module.exports = require("./sites.json").map((site) => {
  const { key, id } = site;
  const [blocks, roads] = site.compound || layouts[key];
  let distance = 0;
  site.trailPts.slice(1).forEach(([x, y], i) => {
    let [a, b] = site.trailPts[i];
    distance += Math.hypot(x - a, y - b);
  });
  return {
    ...site,
    name: anchors[id].name,
    blocks,
    roads,
    distance: Math.round(distance),
    rooms: rooms[key].map(([building, title, fixtures, route, caption]) => {
      const [, , , w, h] = blocks.find(([name]) => name === building);
      return { building, title, fixtures, route, caption, w, h };
    }),
  };
});
