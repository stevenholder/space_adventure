const { sin, cos, asin, atan2, hypot, sqrt, PI } = Math;
const { lines } = require("../anchors.json"),
  sluice = require("../sluice.json"),
  far = require("../freehold/geography.cjs");
const D = PI / 180,
  R = sluice.radius;
function nearGeo([x, y]) {
  const a = (x - 600) / 560,
    b = (600 - y) / 560,
    r = a * a + b * b,
    k = 2 * sqrt(1 - r);
  return [atan2(a * k, 1 - 2 * r) / D, asin(b * k) / D];
}
function vec([l, p]) {
  return [sin(l * D) * cos(p * D), sin(p * D), cos(l * D) * cos(p * D)];
}
function nearPoint(geo) {
  let [x, y, z] = vec(geo),
    f = 560 / sqrt(2 * (1 + z));
  return [600 + f * x, 600 - f * y];
}
function local(id) {
  const g = sluice.sites[id].geo,
    u = vec(g),
    [l, p] = g.map((v) => v * D);
  const e = [cos(l), 0, -sin(l)],
    n = [-sin(p) * sin(l), cos(p), -sin(p) * cos(l)];
  return ([x, y]) => {
    let d = hypot(x, y) / R;
    const [a, b, c] = u.map(
      (v, i) => v * cos(d) + ((x * e[i] + y * n[i]) * sin(d)) / (R * d || 1),
    );
    return [atan2(a, c) / D, asin(b) / D];
  };
}
const sites = [...sluice.sites.slice(0, 19), ...far.points].map(
  ({ name, geo }, id) => ({ name: id === 0 ? "Haven Port" : name, geo, id }),
);
const nodes = sites.map((s) => s.geo),
  edges = [];
const distance = (u, v) =>
  2 * R * asin(Math.min(1, hypot(...vec(u).map((t, i) => t - vec(v)[i])) / 2));
function node(g) {
  const i = nodes.findIndex((v) => distance(g, v) < 1);
  if (i !== -1) return i;
  nodes.push(g);
  return nodes.length - 1;
}
function road(side, project, kind, name, coords) {
  let points = coords.map(project);
  for (let j = 1; j < points.length; j++) {
    let a = node(points[j - 1]),
      b = node(points[j]);
    if (a !== b)
      edges.push({ a, b, name, kind, side, m: distance(nodes[a], nodes[b]) });
  }
}
function inner(name, l, kind = "road") {
  road(0, nearGeo, kind, name, l);
}
inner("North causeway", lines[0]);
inner("Potters’ road", lines[1].slice(0, 2));
inner("Survey road", lines[2]);
inner("Western shelf", lines[3].slice(1, 4));
inner("Southern saddle", lines[3].slice(3, 6));
inner("Estuary road", lines[3].slice(7));
inner("Relay spur", lines[4], "foot");
inner("Freight spur", lines[5], "foot");
inner("Clay link", lines[6]);
for (let d of [require("../iron.json"), require("../narrows.json"), sluice]) {
  const id = d.ids?.[3] ?? 18;
  const routes =
    d.roads ||
    d.routes.map(([name, ...l], i) => [
      ["road", "aid", "enemy", "foot", "road", "road", "enemy"][i],
      name,
      ...l,
    ]);
  for (let [kind, name, ...l] of routes) {
    // The far-side survey supersedes unfinished depot stubs.
    if (["South track", "Rim track", "Skiff lane"].includes(name)) continue;
    if (["Lift causeway", "Trestle", "Main deck"].includes(name))
      l.splice(1, 0, [0, 0]);
    if (name === "Cable stairs") l.push([-72, 0]);
    if (name === "Crown trail") l.push([-54, 0]);
    if (name === "Pier path") l.push([0, -84]);
    road(0, local(id), kind, name, l);
  }
}
const outerNames = [
  "Keel haul",
  "Dustgate road",
  "Salt road",
  "Relay ridge",
  "Drift road",
  "Skerry ferry",
  "Salt footway",
  "Herd path",
  "Skylight trail",
  "Cave launch",
  "Glass trail",
  "South bypass",
];
far.roads.forEach(([mode, ...l], i) =>
  road(
    1,
    far.inverse,
    mode === "haul" ? "enemy" : mode === "trail" ? "foot" : "boat",
    outerNames[i],
    l.map((q) => (typeof q === "number" ? far.points[q].xy : q)),
  ),
);
const data = { names: sites.map((s) => s.name), edges, nodes };
module.exports = {
  local,
  sites,
  data,
  nearPoint,
  farPoint: far.project,
  nearGeo,
  distance,
};
