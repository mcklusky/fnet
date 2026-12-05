/* Guided customer registration: steps, on-device ID reading, live duplicate check.
   The ID image never leaves the phone; OCR only pre-fills fields the staff member confirms. */
(function () {
  "use strict";
  var form = document.getElementById("reg-form");
  if (!form) return;
  var steps = [].slice.call(form.querySelectorAll(".step"));
  var dots = [].slice.call(document.querySelectorAll("#stepper li"));
  var $ = function (id) { return document.getElementById(id); };
  var cur = 1;

  // ---------------------------------------------------------------- steps
  function show(n) {
    cur = n;
    steps.forEach(function (s) { s.hidden = +s.dataset.step !== n; });
    dots.forEach(function (d, i) { d.classList.toggle("is-on", i + 1 === n); d.classList.toggle("is-done", i + 1 < n); });
    if (n === 4) review();
    var first = steps[n - 1].querySelector("input:not([type=hidden]):not(.sr-only),select");
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (first && n > 1) setTimeout(function () { first.focus({ preventScroll: true }); }, 150);
  }
  function valid(n) {
    var bad = [].slice.call(steps[n - 1].querySelectorAll("[required]")).filter(function (el) { return !el.value.trim(); });
    if (n === 2 && dupId) bad.push($("id_number"));
    if (n === 2 && dupPhone && !form.accept_phone_duplicate.checked) bad.push(form.accept_phone_duplicate);
    bad.forEach(function (el) { el.setAttribute("aria-invalid", "true"); });
    if (bad.length) bad[0].focus();
    return !bad.length;
  }
  form.addEventListener("click", function (e) {
    if (e.target.closest("[data-next]")) { if (valid(cur)) show(cur + 1); }
    else if (e.target.closest("[data-prev]")) show(cur - 1);
    var amt = e.target.closest("[data-amt]");
    if (amt) { $("daily_amount").value = amt.dataset.amt; mark(); }
  });
  form.addEventListener("input", function (e) { e.target.removeAttribute("aria-invalid"); if (e.target.dataset) delete e.target.dataset.ocr; e.target.closest(".field") && e.target.closest(".field").classList.remove("is-check"); });
  form.addEventListener("submit", function (e) { if (cur !== 4 || !valid(2) || !valid(3)) { e.preventDefault(); if (cur !== 4) show(cur + 1 > 4 ? 4 : cur); } });

  // occupation "Other", daily amount for susu only
  function occ() { $("occ-other").hidden = $("occupation").value !== "Other"; }
  function prod() { var o = $("product").selectedOptions[0]; $("daily-wrap").hidden = o && o.dataset.kind && o.dataset.kind !== "SUSU"; }
  function mark() { [].forEach.call(form.querySelectorAll("[data-amt]"), function (b) { b.classList.toggle("is-on", b.dataset.amt === $("daily_amount").value); }); }
  $("occupation").addEventListener("change", occ); $("product").addEventListener("change", prod);
  $("daily_amount").addEventListener("input", mark);
  occ(); prod(); mark();

  // ---------------------------------------------------------------- review
  function val(name) {
    var el = form.elements[name];
    if (!el) return "";
    if (el.tagName === "SELECT") return el.selectedOptions[0] ? el.selectedOptions[0].textContent : "";
    if (el.length && !el.tagName) { var c = [].filter.call(el, function (r) { return r.checked; })[0]; return c ? c.nextElementSibling.textContent : ""; }
    return el.value;
  }
  function review() {
    var occupation = $("occupation").value === "Other" ? $("occupation_other").value : val("occupation");
    var rows = [["Name", val("full_name")], ["Phone", val("phone")], [val("id_type") || "ID", maskId(val("id_number"))],
      ["Date of birth", val("date_of_birth")], ["Gender", val("gender")], ["Region", val("region")], ["Town", val("area")],
      ["Occupation", occupation], ["Field banker", form.elements.officer ? val("officer") : "You"], ["Line", val("line")],
      ["Product", val("product")]];
    if (!$("daily-wrap").hidden) rows.push(["Daily amount", "GH¢" + (+val("daily_amount") || 0).toFixed(2)]);
    rows.push(["ID read by scan", $("id_scanned").value === "1" ? "Yes, checked by you" : "No, typed"]);
    var dl = $("review"); dl.textContent = "";
    rows.forEach(function (r) { var d = document.createElement("div"), t = document.createElement("dt"), v = document.createElement("dd"); t.textContent = r[0]; v.textContent = r[1] || "—"; d.append(t, v); dl.append(d); });
  }
  function maskId(v) { v = (v || "").trim(); if (v.length < 6) return v; var head = v.slice(0, 4), tail = v.slice(-4); return head + v.slice(4, -4).replace(/[0-9A-Z]/gi, "•") + tail; }

  // ------------------------------------------------------- duplicate check
  var dupId = false, dupPhone = false, timer;
  function check() {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var q = new URLSearchParams({ phone: $("phone").value, id: $("id_number").value });
      fetch(form.dataset.check + "?" + q, { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
        if (!d) return;
        dupId = d.id.length > 0; dupPhone = d.phone.length > 0;
        say($("dup-id"), dupId ? "Already registered: " + d.id.join(", ") + ". Find them under Customers instead." : "");
        say($("dup-phone"), d.phone_ok === false ? "Check the number: Ghana numbers have 10 digits, e.g. 024 123 4567." :
          dupPhone ? "This phone belongs to " + d.phone.join(", ") + "." : "");
        $("phone-dup-ok").hidden = !dupPhone;
      }).catch(function () { /* offline: the server checks again on submit */ });
    }, 400);
  }
  function say(el, msg) { el.textContent = msg; el.hidden = !msg; }
  $("phone").addEventListener("input", check); $("id_number").addEventListener("input", check);
  if ($("phone").value || $("id_number").value) check();

  // ------------------------------------------------------------------ OCR
  var worker = null, base = form.dataset.tess, busy = false;
  function loadLib() {
    if (window.Tesseract) return Promise.resolve();
    return new Promise(function (ok, fail) { var s = document.createElement("script"); s.src = base + "tesseract.min.js"; s.onload = ok; s.onerror = fail; document.head.append(s); });
  }
  function progress(p, msg) { $("scan-status").hidden = false; $("scan-bar").style.width = Math.round(p * 100) + "%"; if (msg) $("scan-msg").textContent = msg; }
  function getWorker() {
    if (worker) return worker;
    worker = loadLib().then(function () {
      return Tesseract.createWorker("eng", 1, {
        workerPath: base + "worker.min.js", corePath: base + "core", langPath: base + "lang", gzip: true,
        logger: function (m) { if (m.status === "recognizing text") progress(0.3 + m.progress * 0.7, "Reading the card…"); else progress(0.15, "Getting the reader ready…"); }
      });
    });
    worker.catch(function () { worker = null; });
    return worker;
  }
  // grayscale + scale to a size Tesseract reads well; the canvas stays in memory only
  function prepare(file) {
    return createImageBitmap(file).then(function (bmp) {
      var scale = Math.min(1, 1800 / Math.max(bmp.width, bmp.height));
      var c = document.createElement("canvas"); c.width = Math.round(bmp.width * scale); c.height = Math.round(bmp.height * scale);
      var g = c.getContext("2d"); g.filter = "grayscale(1) contrast(1.35)"; g.drawImage(bmp, 0, 0, c.width, c.height);
      bmp.close && bmp.close();
      return c;
    });
  }
  form.addEventListener("change", function (e) {
    var side = e.target.dataset && e.target.dataset.scan;
    if (!side || !e.target.files[0] || busy) return;
    var file = e.target.files[0]; e.target.value = "";
    var prev = $("prev-" + side), url = URL.createObjectURL(file);
    prev.style.backgroundImage = "url(" + url + ")"; prev.classList.add("has-img");
    busy = true; progress(0.05, "Getting the reader ready…");
    Promise.all([getWorker(), prepare(file)]).then(function (r) { return r[0].recognize(r[1]); }).then(function (res) {
      var got = parse(res.data.text || "");
      var n = fill(got);
      progress(1, n ? "Read " + n + " detail" + (n > 1 ? "s" : "") + ". Check them on the next step." : "Could not read this photo. Try again in good light, card flat and filling the frame, or type the details.");
      if (n) $("id_scanned").value = "1";
    }).catch(function () {
      progress(0, "The reader could not start on this phone. Type the details on the next step.");
    }).then(function () { busy = false; $("scan-status").querySelector(".spinner").hidden = true; URL.revokeObjectURL(url); });
    $("scan-status").querySelector(".spinner").hidden = false;
  });

  // Ghana Card front labels and the 3-line ID-1 MRZ on the back
  function parse(text) {
    var out = {}, raw = text.replace(/\r/g, ""), lines = raw.split("\n").map(function (l) { return l.trim(); }).filter(Boolean);
    var up = raw.toUpperCase();
    var id = up.replace(/[O]/g, "0").match(/GHA[\s\-–—.]*(\d{9})[\s\-–—.]*(\d)\b/);
    if (id) out.id_number = "GHA-" + id[1] + "-" + id[2];
    // MRZ
    var mrz = lines.map(function (l) { return l.toUpperCase().replace(/\s/g, "").replace(/[«]/g, "<"); }).filter(function (l) { return (l.match(/</g) || []).length >= 3; });
    mrz.forEach(function (l) {
      var m = l.match(/^(\d{6})\d([MF<])(\d{6})/);
      if (m) { out.dob = mrzDate(m[1]); if (m[2] !== "<") out.gender = m[2]; }
      var n = l.match(/^([A-Z]+(?:<[A-Z]+)*)<<([A-Z]+(?:<[A-Z]+)*)/);
      if (n && !/^I[DC<]/.test(l)) out.name = title(n[2].replace(/</g, " ") + " " + n[1].replace(/</g, " "));
      var d = l.match(/GHA(\d{9})(\d)/);
      if (d && !out.id_number) out.id_number = "GHA-" + d[1] + "-" + d[2];
    });
    // front labels: value is on the line after the label
    function after(re) {
      for (var i = 0; i < lines.length - 1; i++) if (re.test(lines[i])) { var v = lines[i + 1].replace(/[^A-Za-z' \-]/g, "").trim(); if (v.length > 1) return v; }
      return "";
    }
    var sur = after(/surname|nom\b/i), first = after(/first\s*names?|pr[eé]noms?|given/i);
    if ((sur || first) && !out.name) out.name = title((first + " " + sur).trim());
    if (!out.dob) {
      var dm = raw.match(/(\d{2})[\/.\- ](\d{2})[\/.\- ](\d{4})/);
      if (dm && +dm[2] <= 12 && +dm[1] <= 31) out.dob = dm[3] + "-" + dm[2] + "-" + dm[1];
    }
    if (!out.gender) { var sx = up.match(/SEX[^A-Z\n]*(?:SEXE)?[^A-Z\n]*\n?\s*\b([MF])\b/); if (sx) out.gender = sx[1]; }
    return out;
  }
  function mrzDate(s) { var yy = +s.slice(0, 2), now = new Date().getFullYear() % 100; return (yy > now ? "19" : "20") + s.slice(0, 2) + "-" + s.slice(2, 4) + "-" + s.slice(4, 6); }
  function title(s) { return s.toLowerCase().replace(/\s+/g, " ").trim().replace(/(^|[\s\-'])([a-z])/g, function (m, a, b) { return a + b.toUpperCase(); }); }
  function fill(got) {
    var n = 0;
    function put(id, v) { var el = $(id); if (!v || !el) return; el.value = v; el.dataset.ocr = "1"; el.closest(".field").classList.add("is-check"); n++; }
    put("full_name", got.name); put("id_number", got.id_number);
    if (got.dob && !isNaN(Date.parse(got.dob))) put("date_of_birth", got.dob);
    if (got.gender) { var r = form.querySelector('input[name=gender][value="' + got.gender + '"]'); if (r) { r.checked = true; r.closest(".field").classList.add("is-check"); n++; } }
    if (got.id_number) { var g = form.querySelector('input[name=id_type][value="GHANA_CARD"]'); if (g) g.checked = true; check(); }
    $("ocr-help").hidden = !n;
    return n;
  }
})();
