// Cover sizing, thumb tabs (appear after the cover, highlight the section in view) and the theme switch.
(() => {
  // Grow the cover (and inner-page band) to the next whole square, so the tile column ends flush
  // instead of leaving a strip under its last square. Without JS the column simply stops early.
  const snap = () => {
    for (const box of document.querySelectorAll(".cover, .band")) {
      const column = box.querySelector(".column");
      if (!column) continue;
      box.style.minHeight = "";
      const cs = getComputedStyle(column);
      const sq = parseFloat(cs.gridTemplateColumns), gap = parseFloat(cs.rowGap);
      const pad = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom);
      if (!(sq > 0)) continue;
      const rows = Math.ceil((box.getBoundingClientRect().height - pad + gap) / (sq + gap) - 0.001);
      box.style.minHeight = (rows * (sq + gap) - gap + pad) + "px";
    }
  };
  snap();
  addEventListener("resize", snap);
  document.fonts?.ready.then(snap);

  const nav = document.querySelector(".thumbs");
  const cover = document.querySelector(".cover");
  if (nav && cover) {
    const tabs = [...nav.querySelectorAll("a")];
    const sections = tabs.map(a => document.querySelector(a.hash)).filter(Boolean);
    const update = () => {
      nav.classList.toggle("shown", cover.getBoundingClientRect().bottom < innerHeight * 0.2);
      const line = innerHeight * 0.45;
      let current = sections[0];
      for (const s of sections) if (s.getBoundingClientRect().top <= line) current = s;
      tabs.forEach(a => a.classList.toggle("on", a.hash === "#" + current.id));
    };
    addEventListener("scroll", update, { passive: true });
    addEventListener("resize", update);
    update();
  }

  // Theme: "auto" (the default) follows the system; light/dark are remembered on this device only.
  const root = document.documentElement;
  const buttons = [...document.querySelectorAll("[data-theme-choice]")];
  const show = choice => buttons.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.themeChoice === choice)));
  let saved = "auto";
  try { saved = localStorage.getItem("theme") || "auto"; } catch (e) {}
  show(saved);
  buttons.forEach(b => b.addEventListener("click", () => {
    const choice = b.dataset.themeChoice;
    if (choice === "auto") delete root.dataset.theme; else root.dataset.theme = choice;
    try { choice === "auto" ? localStorage.removeItem("theme") : localStorage.setItem("theme", choice); } catch (e) {}
    show(choice);
  }));
})();
