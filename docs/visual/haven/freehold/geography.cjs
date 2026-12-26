const { sin, cos, sqrt, PI, hypot, atan2, asin } = Math,
  D = PI / 180;
// Axes on the far-side equal-area plan follow geographic north at 180 degrees.
function project([lon, lat]) {
  const x = sin(lon * D) * cos(lat * D),
    y = sin(lat * D),
    z = cos(lon * D) * cos(lat * D),
    f = 875 / sqrt(2 * (1 - z));
  return [950 - x * f, 920 - y * f];
}
function inverse([u, v]) {
  const a = (u - 950) / 875,
    b = (920 - v) / 875,
    r = a * a + b * b,
    k = 2 * sqrt(1 - r);
  return [atan2(-a * k, 2 * r - 1) / D, asin(b * k) / D];
}
const newSites = [
  ["Saltwake", 140, -42, "brine", "settlement"],
  ["Bristlefold", -127, -28, "fold", "settlement"],
  ["Driftbank", 121, 24, "drift", "settlement"],
  ["Cairn Relay", -135, 20, "cairn", "post"],
  ["Dustgate", -112, -71, "weigh", "post"],
  ["Skerry Light", 147, 26, "beacon", "post"],
  ["Glass Run", 172, -35, "salt", "wild"],
  ["Ember Downs", -98, -17, "graze", "wild"],
  ["Hollow Mile", -172, 20, "cleft", "wild"],
];
const original = require("../anchors.json")
  .sites.slice(19, 24)
  .map(({ x, y, name }) => {
    const a = (x - 600) / 560,
      b = (600 - y) / 560,
      r = a * a + b * b,
      k = 2 * sqrt(1 - r);
    return [name, atan2(a * k, 1 - 2 * r) / D, asin(b * k) / D];
  });
const points = [...original, ...newSites].map(
  ([name, lon, lat, art, type], i) => ({
    name,
    geo: [lon, lat],
    art: art || ["breaker", "ash", "spillway", "yard", "keel"][i],
    type: type || (i < 3 ? "depot" : "hub"),
    xy: project([lon, lat]),
  }),
);
const roads = [
  ["haul", 4, [885, 1450], 3],
  ["haul", 3, [990, 1560], 9, [1260, 1370], 6, [1440, 1030], 1],
  ["haul", 4, [835, 1280], 5, [550, 1130], [470, 980], 2],
  ["haul", 1, [1400, 805], 8, [1240, 550], [1120, 435], 0],
  ["haul", 2, [354, 785], 7, [524, 551], [660, 425], [866, 358], 0],
  ["boat", 7, [630, 694], 10],
  ["trail", 5, [785, 1140], 11, [1040, 1070], 6],
  ["trail", 6, 12, 1],
  ["trail", 8, [1160, 732], 13],
  ["boat", 13, [911, 675], 10],
  ["trail", 4, 11],
  ["haul", 3, [630, 1460], [465, 1220], [470, 980], 2],
];
function sample([mode, ...l]) {
  const v = l.map((p) => (typeof p === "number" ? points[p].xy : p));
  return v
    .slice(1)
    .flatMap(([x, y], i) =>
      Array.from({ length: 41 }, (_, j) =>
        v[i].map((a, k) => a + (([x, y][k] - a) * j) / 40),
      ),
    );
}
module.exports = { newSites, points, roads, sample, inverse, project };
