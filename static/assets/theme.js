// Apply a saved theme choice before first paint; with none saved the system setting rules.
// Also marks the page as scripted, so margin notes on narrow screens can wait for a tap without a flash.
document.documentElement.classList.add("js");
try { var t = localStorage.getItem("theme"); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch (e) {}
