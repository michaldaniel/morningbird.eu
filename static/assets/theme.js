// Apply a saved theme choice before first paint; with none saved the system setting rules.
try { var t = localStorage.getItem("theme"); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch (e) {}
