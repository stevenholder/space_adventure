// From a checkout with marked 15.0.12 available, run node book.cjs.
// MASTER.md is the source. The generated edition reads without a server.
const fs = require("node:fs");
const { marked } = require("marked");
const pins = require("./placement.cjs");
const source = fs.readFileSync("MASTER.md", "utf8").replace(/\r/g, "");
const version = source.match(/game source at `([\da-f]+)`/)[1];
const nav = [];
function diagram() {
  const point = ([e, n]) => [
    Math.round(490 + e * 0.3),
    Math.round(420 - n * 0.3),
  ];
  const rings = [500, 1000, 1500]
    .map(
      (r) =>
        '<circle cx="490" cy="420" r="' +
        r * 0.3 +
        '" fill="none" stroke="#43606b" stroke-dasharray="5 7"/>',
    )
    .join("");
  const marks = pins
    .map(({ name, game, atlas, offset, zone }) => {
      const [x, y] = point(game),
        [u, v] = point(atlas);
      const [tx, ty] = {
        relay: [490, 465],
        outpost: [706, 327],
        camp: [280, 317],
        compact: [614, 50],
        assembly: [844, 555],
        league: [124, 570],
      }[zone];
      return `<path d="M${u} ${v} L${x} ${y}" stroke="#ffbf77" stroke-width="4"/>
 <path d="M${u} ${v - 12} l12 12 -12 12 -12 -12Z" stroke="#ffbf77" stroke-width="3" fill="none"/>
 <circle cx="${x}" cy="${y}" r="7" fill="#78e0d5"/>
 <text x="${tx}" y="${ty}">${name}</text>
 <text x="${tx}" y="${ty + 26}" fill="#ffbf77" font-size="20">${offset} m</text>`;
    })
    .join("");
  return `<figure><svg viewBox="0 0 980 800" role="img" aria-label="Locations plotted around the port. Circles are game origins and diamonds are atlas positions. Offsets are in the placement table." text-anchor="middle" font-size="24" fill="#fff1d7"><rect width="980" height="800" fill="#10252f"/>${rings}
 <path d="M490 50V678 M12 420H968" stroke="#43606b"/>${marks}
 <text x="82" y="55">North ↑</text>
 <text x="490" y="754" font-size="20">500 m rings   /   Distance from port</text></svg>
 <figcaption>● Game origin　 ◇ Strategic atlas pin　 /　 The line joins two versions of the same site.</figcaption></figure>`;
}
let body = marked
  .parse(source)
  .replace(/<h2>(.*?)<\/h2>/g, (_, title) => {
    let id = title.toLowerCase().replace(/’/g, "").replaceAll(" ", "-");
    nav.push(
      '<a href="#' +
        id +
        '">' +
        String(nav.length + 1).padStart(2, "0") +
        "　" +
        title +
        "</a>",
    );
    return '<h2 id="' + id + '">' + title + "</h2>";
  })
  .replace(/<table>/g, '<div class="grid" tabindex="0"><table>')
  .replaceAll("</table>", "</table></div>")

  .replace("much better than bearing.</p>", (m) => m + diagram())
  .replace(/href="(\.\.\/[^"]+)"/g, (_, url) => {
    const file = require("path").posix.normalize("docs/visual/haven/" + url);
    return (
      'href="https://github.com/stevenholder/space_adventure/blob/' +
      version +
      "/" +
      file +
      '"'
    );
  })
  .replace(/<img src=/g, '<img loading="lazy" src=')
  .replace(
    "<h1>Haven • Master world design</h1>",
    '<div class="tag">MASTER WORLD DESIGN</div><h1>Haven</h1>',
  );
const html = `<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Haven • Master world design and roadmap</title>
<style>
*{box-sizing:border-box}
html{background:#102028;color:#fff1d7;font:18px/1.65 "Segoe UI",sans-serif;scroll-padding-top:24px}
body{margin:0 auto;max-width:1500px;padding:4vw;display:grid;grid-template-columns:285px minmax(0,1fr);gap:4vw}
nav{align-self:start;position:sticky;top:24px;max-height:90vh;overflow:auto}
nav a{display:block;border-bottom:1px solid #39535c;padding:10px 0;text-decoration:none;font-size:16px}
a{color:#94dfd4;text-underline-offset:.2em}
a:hover,a:focus,nav a[aria-current],.tag,strong{color:#ffcb83}
.tag,nav b{font:700 15px/2 Consolas,monospace;letter-spacing:.15em}
h1,h2,h3{font:normal clamp(36px,4vw,64px)/1.1 Georgia;margin:1em 0 .5em}
h1{font-size:clamp(74px,10vw,144px);margin:8px 0}
h2{padding-top:.6em;border-top:1px solid #53717c}
h3{font-size:31px}
p,li{max-width:78ch;color:#d0e0df}
li{margin:.75em 0}
p:has(img),figure{margin:32px 0;max-width:none}
img,svg{width:100%;display:block}
svg text{paint-order:stroke;stroke:#10252f;stroke-width:5px}
figcaption{font-size:15px;padding:12px;background:#19333d}
.grid{overflow:auto}
table{border-collapse:collapse;font-size:16px;line-height:1.5;width:100%;min-width:620px}
th,td{padding:14px;text-align:left;vertical-align:top;border-bottom:1px solid #3b5963}
td:first-child,th{color:#ffcb83}
th,tr:nth-child(even){background:#19333d}
code{font-size:.92em;overflow-wrap:anywhere}
@media(max-width:980px){body{display:block}nav{position:static;display:flex;flex-wrap:wrap;gap:0 14px;margin-bottom:30px}nav a{font-size:14px;padding:5px 0}nav b{width:100%}html{font-size:16px}}
@media print{nav{display:none}body{display:block;padding:0}html{font-size:11pt}*{color:#111!important;background:white!important}svg text{stroke:none}img,svg{max-height:36vh;object-fit:contain}h2,h3{break-after:avoid}figure,tr{break-inside:avoid}table{font-size:9pt;min-width:0}.grid{overflow:visible}}
</style>
<nav aria-label="Book chapters"><b>SUNWARD DIVIDE</b><a href="Explore.html">← Explore the atlas</a>${nav.join("")}<a href="MASTER.md">Markdown source ↗</a></nav>
<main>${body}</main>
<script>
const chapters=[...document.querySelectorAll('h2')]
function markChapter(){
 const current=chapters.filter(h=>h.getBoundingClientRect().top<=90).at(-1)
 for(const a of document.querySelectorAll('nav a[href^="#"]')){
 if(a.hash==='#'+current?.id)a.setAttribute('aria-current','location')
 else a.removeAttribute('aria-current')
 }
}
addEventListener('scroll',markChapter)
markChapter()
</script></html>
`;
fs.writeFileSync("Master.html", html);
