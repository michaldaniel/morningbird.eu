// Self-hosted Matomo, cookieless: no cookies, nothing stored on the visitor's device.
// Visitors with Do Not Track or Global Privacy Control switched on aren't tracked at all.
// Settings come from the script tag's data attributes. Keep in line with the privacy notice.
(function () {
  if (navigator.globalPrivacyControl || navigator.doNotTrack === "1" || window.doNotTrack === "1") return;
  var me = document.currentScript, u = me.dataset.url, site = me.dataset.site;
  var _paq = window._paq = window._paq || [];
  _paq.push(["disableCookies"]);
  _paq.push(["setDoNotTrack", true]);
  _paq.push(["trackPageView"]);
  _paq.push(["enableLinkTracking"]);
  _paq.push(["setTrackerUrl", u + "matomo.php"]);
  _paq.push(["setSiteId", site]);
  var g = document.createElement("script");
  g.async = true; g.src = u + "matomo.js"; document.head.appendChild(g);
})();
