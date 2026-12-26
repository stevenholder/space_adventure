const sharp = require("sharp");
const path = require("node:path");
const file = (id) =>
  path.join(__dirname, (id === "port" ? "../" : "") + id + ".webp");
const groups = [
  [
    ["predawn", "Last watch"],
    ["dawn", "Sunrise"],
    ["port", "High sun"],
    ["shower", "Afternoon rain"],
    ["afterglow", "Afterglow"],
    ["midnight", "Midnight"],
  ],
  [
    ["basin", "Estuary meadows   /   Tidal fog"],
    ["sound", "North Sound   /   Coastal squall"],
    ["fen", "Lantern wetlands   /   Luminous mist"],
    ["rim", "Cinder Rim   /   Ash wind"],
    ["mist", "Mistwood   /   After the cloudburst"],
    ["grass", "Southern highlands   /   Passing front"],
    ["brine", "Brine Sea and salt basin   /   Salt wall"],
    ["outer", "Basalt uplands   /   Frost and steam"],
  ],
  [
    ["transit", "Net End   /   The galactic band"],
    ["rings", "Haven Port overlook   /   The ringed world"],
    ["ascent", "Above the coast   /   Through the cloud deck"],
    ["limb", "Haven Station   /   Across the terminator"],
  ],
];
// Average five narrow bands of pixels sorted by display brightness.
// Use the uncompressed swatch values for the printed sRGB codes.
async function palette(src) {
  const raw = await sharp(src).removeAlpha().resize(240, 135).raw().toBuffer();
  const pixels = [];
  for (let i = 0; i < raw.length; i += 3) {
    const [r, g, b] = raw.subarray(i, i + 3);
    pixels.push([r, g, b, 0.2126 * r + 0.7152 * g + 0.0722 * b]);
  }
  pixels.sort((a, b) => a[3] - b[3]);
  return [5, 25, 50, 80, 97].map((q) => {
    const bin = pixels.slice((q - 1) * 324, (q + 1) * 324);
    return (
      "#" +
      [0, 1, 2]
        .map((c) =>
          Math.round(bin.reduce((sum, p) => sum + p[c], 0) / bin.length)
            .toString(16)
            .padStart(2, "0"),
        )
        .join("")
        .toUpperCase()
    );
  });
}
async function sheet(index) {
  const studies = groups[index],
    cols = index === 0 ? 3 : 2,
    w = index === 0 ? 800 : 960,
    h = (w * 9) / 16;
  const width = cols * (w + 40) + 40,
    height = 280 + (studies.length / cols) * (h + 175);
  const layers = [];
  let s =
    '<svg xmlns="http://www.w3.org/2000/svg" width="' +
    width +
    '" height="' +
    height +
    '">';
  function text(x, y, val, size, c = "#fff1d7") {
    s +=
      '<text font-family="Segoe UI,sans-serif" font-size="' +
      size +
      '" font-weight="600" fill="' +
      c +
      '" x="' +
      x +
      '" y="' +
      y +
      '">' +
      val +
      "</text>";
  }
  const gold = "#ffcb83";
  text(
    40,
    58,
    "HAVEN     /     LIGHT AND ATMOSPHERE      •      0" + (1 + index),
    26,
    gold,
  );
  text(
    40,
    136,
    [
      "A day at Haven Port",
      "Weather across eight habitats",
      "From the coast to orbit",
    ][index],
    57,
  );
  for (const [j, [id, label]] of studies.entries()) {
    const x = 40 + (j % cols) * (w + 40),
      y = 186 + Math.floor(j / cols) * (h + 175);
    layers.push({
      left: x,
      top: y,
      input: await sharp(file(id)).resize(w, h).png().toBuffer(),
    });
    text(x, y + h + 46, String(j + 1).padStart(2, "0") + "    " + label, 30);
    const colors = await palette(file(id));
    colors.forEach((col, i) => {
      const left = x + (i * w) / 5;
      s +=
        '<rect x="' +
        left +
        '" y="' +
        (y + h + 68) +
        '" width="' +
        (w / 5 - 4) +
        '" height="38" fill="' +
        col +
        '" stroke="#708289"/>';
      text(left, y + h + 136, col, 22, "#c1d6d4");
    });
  }
  text(
    40,
    height - 45,
    "sRGB samples     /     Dark to light     •     5th, 25th, 50th, 80th and 97th brightness percentiles     /     Whole frame",
    25,
    gold,
  );
  layers.push({ input: Buffer.from(s + "</svg>") });
  await sharp({ create: { width, height, channels: 3, background: "#102028" } })
    .composite(layers)
    .webp({ quality: 94, smartSubsample: true })
    .toFile(file(["cycle-sheet", "weather-sheet", "sky-sheet"][index]));
}
async function main() {
  for (let i = 0; i < groups.length; i++) await sheet(i);
}
if (require.main === module) main();
module.exports = groups;
