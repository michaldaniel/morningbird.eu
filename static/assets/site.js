// Cover sizing, email links, thumb tabs (appear after the cover, highlight the section in view),
// margin notes and the theme switch. Breakpoints match site.css.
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
  const footer = document.querySelector(".backcover");
  const wide = matchMedia("(width >= 1180px)");
  if (nav && cover) {
    const tabs = [...nav.querySelectorAll("a")];
    const sections = tabs.map(a => document.querySelector(a.hash)).filter(Boolean);
    let queued = false;
    let pinned = null;   // the tab just clicked: stays lit until its jump has finished
    const mark = section => tabs.forEach(a => a.classList.toggle("on", a.hash === "#" + section.id));
    const update = () => {
      queued = false;
      if (!wide.matches || !sections.length) return;
      // in once the cover has scrolled away, out again before the back cover's tiles reach them
      const clear = !footer || footer.getBoundingClientRect().top > nav.getBoundingClientRect().bottom + 12;
      nav.classList.toggle("shown", cover.getBoundingClientRect().bottom < innerHeight * 0.2 && clear);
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

  // Margin notes. Wide screens: each note's title sits on the baseline of its term's first line (a
  // term that wraps would otherwise pull its note down to the last line); a note that would run into
  // the one above is pushed down. A note from What I bring goes under its table instead, since the
  // table fills the notes column. Narrower screens: the term is a toggle, and its note opens after the
  // paragraph or list item, so the sentence is never split. (Without JS a note simply reads in place.)
  const items = [...document.querySelectorAll(".mn")].map(mn =>
    ({ mn, term: mn.querySelector(".mn-term"), note: mn.querySelector(".mn-note") }));
  if (items.length) {
    const margin = matchMedia("(width >= 1440px)");
    const findable = "onbeforematch" in document.body;   // hidden="until-found": find-in-page opens a note
    const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize);
    const baseline = el => {   // y of the first line's baseline: a zero-size inline-block sits on it
      const probe = document.createElement("span");
      probe.style.cssText = "display:inline-block;width:0;height:0";
      el.prepend(probe);
      const y = probe.getBoundingClientRect().top;
      probe.remove();
      return y;
    };
    const settle = () => {
      let floor = -Infinity;
      const space = 0.875 * rem();   // the least space between two notes
      for (const { mn, term, note } of items) {
        note.style.marginTop = "";
        if (!margin.matches || !mn.contains(note)) continue;
        const top = note.getBoundingClientRect().top;
        const want = Math.max(top + baseline(term) - baseline(note.querySelector("b")), floor + space);
        note.style.marginTop = (want - top) + "px";
        floor = note.getBoundingClientRect().bottom;
      }
    };
    const place = () => {
      const last = new Map();   // block -> the note placed after it most recently, to keep page order
      for (const { mn, term, note } of items) {
        note.classList.remove("open");
        note.removeAttribute("hidden");
        if (margin.matches) {
          const table = term.closest(".spec");
          if (table) { (last.get(table) || table).after(note); last.set(table, note); }
          else term.after(note);
          ["role", "tabindex", "aria-expanded", "aria-controls"].forEach(a => term.removeAttribute(a));
          continue;
        }
        const block = term.closest("li, p") || mn;   // a note in any other element opens in place
        if (block.matches("li")) block.append(note);
        else (last.get(block) || block).after(note);
        last.set(block, note);
        term.setAttribute("role", "button");
        term.tabIndex = 0;
        term.setAttribute("aria-controls", note.id);
        term.setAttribute("aria-expanded", "false");
        if (findable) note.setAttribute("hidden", "until-found");
      }
    };
    const setOpen = ({ term, note }, open) => {
      note.classList.toggle("open", open);
      if (open) note.removeAttribute("hidden");
      else if (findable) note.setAttribute("hidden", "until-found");
      term.setAttribute("aria-expanded", String(open));
    };
    const toggle = item => { if (!margin.matches) setOpen(item, !item.note.classList.contains("open")); };
    items.forEach(item => {
      item.note.addEventListener("beforematch", () => setOpen(item, true));   // found by the browser's find
      item.term.addEventListener("click", () => toggle(item));
      item.term.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(item); }
      });
    });
    const refresh = () => { place(); settle(); };
    refresh();
    let queued = false;   // at most one settle per frame while resizing
    addEventListener("resize", () => {
      if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; settle(); }); }
    });
    margin.addEventListener?.("change", refresh);
    document.fonts?.ready.then(settle);
  }

  // Theme: "auto" (the default) follows the system; light/dark are remembered on this device only.
  const root = document.documentElement;
  const group = document.querySelector(".theme");
  const buttons = [...document.querySelectorAll("[data-theme-choice]")];
  const show = choice => buttons.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.themeChoice === choice)));
  let saved = "auto";
  try { const v = localStorage.getItem("theme"); if (v === "light" || v === "dark") saved = v; } catch (e) {}
  // the browser's bar colour: the chosen theme's, or with "auto" each media variant its own
  const bar = () => document.querySelectorAll('meta[name="theme-color"]').forEach(m =>
    m.content = m.dataset[root.dataset.theme || (m.media.includes("dark") ? "dark" : "light")]);
  show(saved);
  if (group) group.hidden = false;   // the switch only works with JS, so it only appears with JS
  buttons.forEach(b => b.addEventListener("click", () => {
    const choice = b.dataset.themeChoice;
    if (choice === "auto") delete root.dataset.theme; else root.dataset.theme = choice;
    try { choice === "auto" ? localStorage.removeItem("theme") : localStorage.setItem("theme", choice); } catch (e) {}
    show(choice);
    bar();
  }));
})();
