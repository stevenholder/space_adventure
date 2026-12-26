const canvas = document.getElementById("globe"),
  ctx = canvas.getContext("2d"),
  sel = document.getElementById("target"),
  img = new Image(),
  D = Math.PI / 180,
  { sin, cos, asin, atan2, sqrt } = Math;
let pixels, lon, lat, start;
sites.forEach((s, i) => sel.add(new Option(s.name, i)));
function focusSite(i) {
  sel.value = i;
  let s = sites[i];
  [lon, lat] = s.geo.map((v) => v * D);
  document.querySelector("#coords").textContent =
    s.geo.map((v) => v.toFixed(1) + "°").join("  /  ") +
    "   •   " +
    Math.round(1500 * Math.acos(Math.cos(lon) * Math.cos(lat))) +
    " m from Haven Port";
  draw();
}
sel.onchange = () => focusSite(+sel.value);
function draw() {
  if (!pixels) return;
  let out = ctx.createImageData(820, 820),
    b = out.data,
    C = cos(lat),
    S = sin(lat);
  for (let y = 0; y < 820; y++)
    for (let x = 0; x < 820; x++) {
      let u = (x - 410) / 390,
        v = (410 - y) / 390,
        q = 1 - u * u - v * v;
      if (q < 0) continue;
      let z = sqrt(q),
        l = lon + atan2(u, z * C - v * S),
        p = asin(Math.max(-1, Math.min(1, z * S + v * C)));
      let i = 4 * (y * 820 + x),
        j =
          4 *
          (Math.min(719, Math.floor(360 - (p * 4) / D)) * 1440 +
            Math.floor(((((l / D + 150) % 360) + 360) % 360) * 4));
      for (let k = 0; k < 3; k++)
        b[i + k] =
          pixels[j + k] * (0.68 + 0.54 * z - 0.18 * u) +
          [26, 70, 95][k] * (1 - z) ** 3;
      b[i + 3] = 255;
    }
  ctx.putImageData(out, 0, 0);
  sites.forEach(({ geo: [l, p], t, name }, i) => {
    l = l * D - lon;
    p *= D;
    let z = cos(p) * cos(l) * C + sin(p) * S;
    if (z < 0) return;
    let x = 410 + 390 * cos(p) * sin(l),
      y = 410 - 390 * (sin(p) * C - cos(p) * cos(l) * S);
    ctx.beginPath();
    ctx.arc(x, y, 7, 0, 7);
    ctx.strokeStyle = "#102028";
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = [
      "ivory",
      "skyblue",
      "salmon",
      "lightgreen",
      "gold",
      "orange",
      "coral",
    ][t];
    ctx.fill();
    if (i == sel.value) {
      ctx.strokeStyle = "white";
      ctx.beginPath();
      ctx.arc(x, y, 14, 0, 7);
      ctx.stroke();
      ctx.font = "bold 23px Arial";
      ctx.textAlign = "center";
      ctx.strokeStyle = "#102028";
      ctx.lineWidth = 6;
      x = Math.max(100, Math.min(720, x));
      y = Math.max(36, y - 22);
      ctx.strokeText(name, x, y);
      ctx.fillText(name, x, y);
    }
  });
}
canvas.onpointerdown = (e) => {
  start = [e.clientX, e.clientY, lon, lat];
  canvas.setPointerCapture(e.pointerId);
};
canvas.onpointermove = (e) => {
  if (!start) return;
  lon = start[2] - ((e.clientX - start[0]) * 3) / canvas.clientWidth;
  lat = Math.max(
    -1.57,
    Math.min(
      1.57,
      start[3] + ((e.clientY - start[1]) * 3) / canvas.clientWidth,
    ),
  );
  draw();
};
canvas.onlostpointercapture = () => (start = null);
img.onload = () => {
  let c = document.createElement("canvas");
  c.width = 1440;
  c.height = 720;
  let a = c.getContext("2d");
  a.drawImage(img, 0, 0);
  pixels = a.getImageData(0, 0, 1440, 720).data;
  focusSite(17);
};
img.src = texture;
