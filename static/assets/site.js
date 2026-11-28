// Thumb tabs (appear after the cover, highlight the section in view) and the theme switch.
(() => {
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
