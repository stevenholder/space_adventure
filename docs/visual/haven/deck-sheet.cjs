const sharp = require("sharp"),
  fs = require("fs"),
  path = require("path");
module.exports = function (directory, title) {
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
    txt(70, 78, title + "    /    " + no, 30, amber, "start");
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
    let f = path.join(directory, k + "-plan");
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
  return {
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
  };
};
