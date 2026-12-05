/* FNET Susu app shell: welcome screen, install prompt, updates, offline banner, slow-navigation loader. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var root = document.documentElement;
  var standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;

  // ------------------------------------------------------------ welcome screen
  var splash = $("splash");
  if (splash && root.classList.contains("welcome")) {
    var done = function () { if (!splash.isConnected) return; splash.classList.add("is-leaving"); setTimeout(function () { splash.remove(); root.classList.remove("welcome"); }, 320); };
    var long = root.classList.contains("welcome-first");
    setTimeout(done, long ? 1700 : 950);
    splash.addEventListener("click", done);
    addEventListener("keydown", done, { once: true });
  } else if (splash) splash.remove();

  // ------------------------------------------------------------ service worker + updates
  var signedOut = !!document.querySelector(".login-wrap");
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").then(function (reg) {
      var offer = function (w) { if (!w || !navigator.serviceWorker.controller) return; var t = $("update-toast"); if (!t) return; t.hidden = false; $("update-now").onclick = function () { $("update-now").disabled = true; w.postMessage("skip-waiting"); }; $("update-later").onclick = function () { t.hidden = true; }; };
      if (reg.waiting) offer(reg.waiting);
      reg.addEventListener("updatefound", function () { var w = reg.installing; w && w.addEventListener("statechange", function () { if (w.state === "installed") offer(w); }); });
      setInterval(function () { if (document.visibilityState === "visible") reg.update().catch(function () {}); }, 30 * 60000);
    }).catch(function () {});
    var reloading = false;
    navigator.serviceWorker.addEventListener("controllerchange", function () { if (!reloading && navigator.serviceWorker.controller && $("update-toast") && !$("update-toast").hidden) { reloading = true; location.reload(); } });
    // a shared phone must not keep the last person's route: drop it at sign-out and on the sign-in page
    var clearPrivate = function () { navigator.serviceWorker.controller && navigator.serviceWorker.controller.postMessage("clear-private"); };
    if (signedOut) navigator.serviceWorker.ready.then(clearPrivate);
    // field bankers: keep the offline payment screen and the route list fresh in this phone's cache
    if (/^\/field\//.test(location.pathname) && navigator.onLine) navigator.serviceWorker.ready.then(function () {
      ["/field/offline-pay/", "/field/accounts.json"].forEach(function (u) { fetch(u, { credentials: "same-origin" }).catch(function () {}); });
    });
    document.addEventListener("submit", function (e) { if (/\/logout\/?$/.test(e.target.action || "")) clearPrivate(); }, true);
  }

  // ------------------------------------------------------------ offline banner
  var net = $("net-status");
  var setNet = function () { if (net) net.hidden = navigator.onLine; root.classList.toggle("is-offline", !navigator.onLine); };
  addEventListener("online", setNet); addEventListener("offline", setNet); setNet();

  // ------------------------------------------------------------ install
  var sheet = $("install-sheet"), deferred = null;
  var ua = navigator.userAgent;
  var ios = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  var macSafari = !ios && /Macintosh/.test(ua) && /Safari/.test(ua) && !/Chrome|Chromium|Edg|Firefox/.test(ua);
  var LATER = "fnet-install-later", DAYS30 = 30 * 864e5;
  var mode = function () { return deferred ? "prompt" : ios ? "ios" : macSafari ? "mac" : "menu"; };
  function openSheet(manual) {
    if (!sheet) return;
    if (standalone) { if (manual) { sheet.dataset.mode = "installed"; sheet.showModal(); } return; }
    sheet.dataset.mode = mode();
    if (!manual && sheet.dataset.mode === "menu") return;  // never nag where we cannot help
    if (typeof sheet.showModal === "function") sheet.showModal();
  }
  addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); deferred = e; maybeAuto(); });
  addEventListener("appinstalled", function () { deferred = null; localStorage.setItem(LATER, String(Date.now() + 10 * 365 * 864e5)); sheet && sheet.open && sheet.close(); });
  function maybeAuto() {
    // once per visit at most, only from the second page onwards, and not again for 30 days after "Not now"
    if (standalone || sessionStorage.getItem("fnet-install-asked") || Number(localStorage.getItem(LATER) || 0) > Date.now()) return;
    if (Number(sessionStorage.getItem("fnet-pages") || 0) < 2) return;
    if (!(deferred || ios || macSafari)) return;
    sessionStorage.setItem("fnet-install-asked", "1");
    setTimeout(function () { if (!document.querySelector("dialog[open]")) openSheet(false); }, 2500);
  }
  sessionStorage.setItem("fnet-pages", String(Number(sessionStorage.getItem("fnet-pages") || 0) + 1));
  if (sheet) {
    $("install-go") && $("install-go").addEventListener("click", function () {
      if (!deferred) return;
      deferred.prompt();
      deferred.userChoice.then(function (c) { if (c.outcome !== "accepted") localStorage.setItem(LATER, String(Date.now() + DAYS30)); }).finally(function () { deferred = null; sheet.close(); });
    });
    sheet.addEventListener("click", function (e) {
      if (e.target.closest("[data-install-later]")) { localStorage.setItem(LATER, String(Date.now() + DAYS30)); sheet.close(); }
      else if (e.target.closest("[data-install-close]") || e.target === sheet) sheet.close();
    });
  }
  document.querySelectorAll("[data-install]").forEach(function (b) { b.addEventListener("click", function () { openSheet(true); }); });
  maybeAuto();

  // ------------------------------------------------------------ slow navigation loader
  // shown only if the next page takes longer than half a second: real waiting, never a decoration
  var loader = $("nav-loader"), timer = null;
  var start = function () { clearTimeout(timer); timer = setTimeout(function () { if (loader) loader.hidden = false; }, 500); };
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.target && a.target !== "_self" || a.hasAttribute("download") || a.origin !== location.origin) return;
    if (a.getAttribute("href").charAt(0) === "#" || /^javascript:/i.test(a.getAttribute("href")) || /format=xlsx|\.xlsx|\.csv|\.pdf/i.test(a.href)) return;
    if (a.pathname === location.pathname && a.search === location.search && a.hash) return;
    start();
  });
  document.addEventListener("submit", function (e) { setTimeout(function () { if (!e.defaultPrevented) start(); }, 0); });
  addEventListener("pageshow", function () { clearTimeout(timer); if (loader) loader.hidden = true; });
})();
