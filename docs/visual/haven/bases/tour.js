{
  const number = (n) => String(n + 1).padStart(2, "0");
  const picture = (file, alt) =>
    '<a href="bases/' +
    file +
    '.webp"><img loading="lazy" src="bases/' +
    file +
    '.webp" alt="' +
    alt +
    '"></a>';
  const fronts = {
    iron: "Iron Pass",
    sluice: "Sluice Nine",
    narrows: "The Narrows",
  };
  for (const d of havenBases) {
    const section = document.createElement("section");
    section.id = d.id;
    section.className = "base";
    section.style.setProperty("--team", d.color);
    const [x, y, k] = d.layout;
    const anchor = (stop) => d.id + "-" + stop.file;
    const pins = d.stops
      .map((stop) => {
        const left = (x + k * stop.en[0]) / 22.4,
          top = (y - k * stop.en[1]) / 16.6;
        return (
          '<a style="left:' +
          left +
          "%;top:" +
          top +
          '%" aria-label="' +
          stop.title +
          '" title="' +
          stop.title +
          '" href="#' +
          anchor(stop) +
          '"></a>'
        );
      })
      .join("");
    const directory = d.stops
      .map(
        (stop, i) =>
          '<a href="#' +
          anchor(stop) +
          '">' +
          number(i) +
          " " +
          stop.title +
          "</a>",
      )
      .join("");
    const views = d.stops
      .map(
        (stop, i) =>
          '<article id="' +
          anchor(stop) +
          '">' +
          picture(stop.file, stop.title) +
          "<div><small>" +
          number(i) +
          " / " +
          d.name +
          "</small><h3>" +
          stop.title +
          "</h3><p>" +
          stop.copy +
          '</p><a href="#' +
          d.id +
          '"><small>↑ Compound plan</small></a></div></article>',
      )
      .join("");
    section.innerHTML =
      "<small>" +
      d.area +
      " / " +
      d.range.toLocaleString("en-US") +
      " m from port / " +
      d.ship +
      " shuttle</small><h2>" +
      d.name +
      '</h2><p>Choose a pin or a stop below. The compound uses the game’s local axes. The regional sheet uses the crossing grid.</p><div class="cityplan"><img loading="lazy" src="bases/' +
      d.id +
      '-site.webp" alt="' +
      d.name +
      ' compound plan">' +
      pins +
      '</div><div class="portindex">' +
      directory +
      '</div><nav><a href="bases/' +
      d.id +
      '-site.webp">Full plan ↗</a><a href="#' +
      d.id +
      '-sheets">Rooms and routes ↓</a><a href="bases/' +
      d.id +
      '.json">Site data</a></nav>' +
      views +
      '<div id="' +
      d.id +
      '-sheets"><h3>Inside and beyond the gate</h3><div class="pair"><figure>' +
      picture(d.id + "-rooms", d.name + " room layouts") +
      "<figcaption>Four workspaces · 1 m grid</figcaption></figure><figure>" +
      picture(d.id + "-area", d.area + " and routes") +
      "<figcaption>" +
      d.area +
      " · 200 m grid</figcaption></figure></div></div><small>Proposed field job</small><h3>" +
      d.trial[0] +
      '</h3><aside></aside><p class="status" aria-live="polite"></p><nav><a href="#bases">All bases ↑</a><a href="#' +
      d.front +
      '">Continue to ' +
      fronts[d.front] +
      ' →</a><a href="bases/README.md">Field notes</a></nav>';
    const row = section.querySelector("aside");
    for (const [i, t] of ["Briefing", "On shift", "Return"].entries()) {
      const b = document.createElement("button");
      b.textContent = t;
      b.onclick = () => {
        for (const other of row.children) {
          other.classList.toggle("active", b === other);
          other.setAttribute("aria-pressed", b === other);
        }
        section.querySelector(".status").textContent = d.trial[i + 1];
      };
      row.appendChild(b);
    }
    row.firstChild.click();
    document.querySelector("#base-tours").appendChild(section);
  }
}
