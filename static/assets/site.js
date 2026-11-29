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

  // Email: the page carries the address encoded (base64 of the reversed address); build the real link here.
  for (const el of document.querySelectorAll(".em[data-e]")) {
    try {
      const address = atob(el.dataset.e).split("").reverse().join("");
      const a = document.createElement("a");
      a.href = "mailto:" + address;
      a.textContent = address;
      el.replaceChildren(a);
      el.removeAttribute("data-e");
    } catch (e) { /* keep the outline image */ }
  }

  // Thumb tabs: only where they're shown (wide screens), and only if the page has the sections.
  const nav = document.querySelector(".thumbs");
  const cover = document.querySelector(".cover");
  const wide = matchMedia("(min-width: 1180px)");
  if (nav && cover) {
    const tabs = [...nav.querySelectorAll("a")];
    const sections = tabs.map(a => document.querySelector(a.hash)).filter(Boolean);
    let queued = false;
    let pinned = null;   // the tab just clicked: stays lit until its jump has finished
    const mark = section => tabs.forEach(a => a.classList.toggle("on", a.hash === "#" + section.id));
    const update = () => {
      queued = false;
      if (!wide.matches || !sections.length) return;
      nav.classList.toggle("shown", cover.getBoundingClientRect().bottom < innerHeight * 0.2);
      if (pinned) return mark(pinned);
      // At the very bottom the last sections can't scroll up to the line, so the last one wins.
      if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4) return mark(sections.at(-1));
      const line = innerHeight * 0.2;
      let current = sections[0];
      for (const s of sections) if (s.getBoundingClientRect().top <= line) current = s;
      mark(current);
    };
    tabs.forEach(a => a.addEventListener("click", () => {
      pinned = document.querySelector(a.hash);
      if (pinned) mark(pinned);
      const release = () => { pinned = null; removeEventListener("scrollend", release); };
      addEventListener("scrollend", release);
      setTimeout(release, 1200);   // browsers without scrollend, or no scroll needed
    }));
    const request = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
    addEventListener("scroll", request, { passive: true });
    addEventListener("resize", request);
    wide.addEventListener?.("change", request);
    update();
  }

  // Theme: "auto" (the default) follows the system; light/dark are remembered on this device only.
  const root = document.documentElement;
  const group = document.querySelector(".theme");
  const buttons = [...document.querySelectorAll("[data-theme-choice]")];
  const show = choice => buttons.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.themeChoice === choice)));
  let saved = "auto";
  try { const v = localStorage.getItem("theme"); if (v === "light" || v === "dark") saved = v; } catch (e) {}
  show(saved);
  if (group) group.hidden = false;   // the switch only works with JS, so it only appears with JS
  buttons.forEach(b => b.addEventListener("click", () => {
    const choice = b.dataset.themeChoice;
    if (choice === "auto") delete root.dataset.theme; else root.dataset.theme = choice;
    try { choice === "auto" ? localStorage.removeItem("theme") : localStorage.setItem("theme", choice); } catch (e) {}
    show(choice);
  }));
})();
