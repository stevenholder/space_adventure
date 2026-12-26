// Keep every study as a normal full-size link when scripts are unavailable.
for (const panel of document.querySelectorAll(".light-study")) {
  const range = panel.querySelector("input"),
    stage = panel.querySelector(".light-frame"),
    original = stage.querySelector("img:first-child"),
    study = stage.querySelector("img:last-child"),
    links = [...panel.querySelectorAll(".light-strip a")],
    full = panel.querySelector(".light-full"),
    source = panel.querySelector(".light-source"),
    title = panel.querySelector("h3"),
    note = panel.querySelector(".light-caption");
  function wipe() {
    stage.style.setProperty("--edge", range.value + "%");
    range.setAttribute(
      "aria-valuetext",
      range.value + "% reference, " + (100 - range.value) + "% study",
    );
  }
  function show(link) {
    for (const item of links) item.removeAttribute("aria-current");
    link.setAttribute("aria-current", "true");
    original.src = source.href = link.dataset.base;
    original.alt = link.dataset.label + " reference";
    study.src = full.href = link.getAttribute("href");
    title.textContent = study.alt = link.querySelector("img").alt;
    note.textContent = link.dataset.note;
    source.textContent = link.dataset.label + " ↗";
    if (range.value === "100") range.value = "0";
    wipe();
  }
  range.oninput = wipe;
  function drag(event) {
    const bounds = stage.getBoundingClientRect();
    range.value = (100 * (event.clientX - bounds.left)) / bounds.width;
    wipe();
  }
  stage.onpointerdown = (e) => {
    if (!e.isPrimary || e.button !== 0) return;
    stage.setPointerCapture(e.pointerId);
    drag(e);
  };
  stage.onpointermove = (e) => {
    if (stage.hasPointerCapture(e.pointerId)) drag(e);
  };
  stage.ondragstart = () => false;
  for (const link of links)
    link.addEventListener("click", (e) => {
      if (e.ctrlKey || e.shiftKey || e.metaKey || e.altKey) return;
      e.preventDefault();
      show(link);
    });
  show(links[0]);
  panel.querySelector(".light-view").hidden = false;
}
