// The two charts share depot IDs. A line crossing alone is not a junction.
function findPath(data, start, end, blocked = [], trucks = false) {
  const { edges, nodes, panels } = data;
  const size = nodes?.length ?? panels[0].length;
  if (blocked.includes(start) || blocked.includes(end)) return null;
  const adj = Array.from({ length: size }, () => []);
  for (const edge of edges) {
    let { a, b, kind } = edge;
    if (blocked.includes(a) || blocked.includes(b)) continue;
    if (trucks && (kind === "foot" || kind === "boat")) continue;
    adj[a].push(edge);
    adj[b].push({ ...edge, a: b, b: a });
  }
  const dist = Array(size).fill(Infinity),
    previous = [],
    done = new Set();
  dist[start] = 0;
  while (true) {
    let u = -1;
    for (let i = 0; i < size; i++)
      if (!done.has(i) && dist[i] < (u === -1 ? Infinity : dist[u])) u = i;
    if (u < 0) return null;
    if (u === end) break;
    done.add(u);
    for (let edge of adj[u]) {
      let v = edge.b,
        d = dist[u] + edge.m;
      if (d < dist[v]) {
        dist[v] = d;
        previous[v] = edge;
      }
    }
  }
  const legs = [];
  for (let at = end; at !== start; at = previous[at].a)
    legs.unshift(previous[at]);
  return { m: dist[end], legs };
}
if (typeof module !== "undefined") module.exports = findPath;
