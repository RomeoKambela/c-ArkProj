(function () {
  var $ = function (i) { return document.getElementById(i); };
  var root = document.documentElement, body = document.body;
  var side = $("side"), tog = $("sideToggle"), menu = $("menu"), pref = $("railPref");

  if ($("year")) $("year").textContent = new Date().getFullYear();

  /* light / night mode */
  $("theme").addEventListener("click", function () {
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("theme", next); } catch (e) {}
    $("tc").setAttribute("content", next === "dark" ? "#0c0b10" : "#ffffff");
  });

  /* sidebar: slim icon rail that expands. Phones: always visible, opens as a full-height panel.
     Larger screens: collapses and widens. */
  var small = window.matchMedia("(max-width: 860px)");
  function label() {
    var open = small.matches ? side.classList.contains("open") : root.getAttribute("data-side") !== "min";
    tog.setAttribute("aria-expanded", open ? "true" : "false");
    tog.setAttribute("aria-label", open ? "Collapse sidebar" : "Expand sidebar");
    tog.setAttribute("title", open ? "Collapse sidebar" : "Expand sidebar");
    if (menu) menu.setAttribute("aria-expanded", side.classList.contains("open") ? "true" : "false");
    if (pref) pref.textContent = root.getAttribute("data-rail") === "off" ? "Show icon bar" : "Hide icon bar";
  }
  function nav(open) {
    side.classList.toggle("open", open);
    body.classList.toggle("nav-open", open);
    label();
  }
  label();
  tog.addEventListener("click", function () {
    if (small.matches) { nav(!side.classList.contains("open")); return; }
    var next = root.getAttribute("data-side") === "min" ? "max" : "min";
    root.setAttribute("data-side", next);
    try { localStorage.setItem("side", next); } catch (e) {}
    label();
  });
  if (menu) menu.addEventListener("click", function () { nav(true); });
  if (pref) pref.addEventListener("click", function () {
    var next = root.getAttribute("data-rail") === "off" ? "on" : "off";
    root.setAttribute("data-rail", next);
    try { localStorage.setItem("rail", next); } catch (e) {}
    nav(false);
  });
  $("scrim").addEventListener("click", function () { nav(false); });
  side.addEventListener("click", function (e) { if (small.matches && e.target.closest && e.target.closest("a")) nav(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") nav(false); });
  function onSmall() { nav(false); }
  if (small.addEventListener) small.addEventListener("change", onSmall); else if (small.addListener) small.addListener(onSmall);

  /* site settings from the dashboard: announcement bar, contact button */
  window.CA = window.CA || {};
  window.CA.settings = fetch("/data/settings.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; });
  window.CA.settings.then(function (s) {
    var a = s.announcement;
    if (a && a.enabled && a.text) {
      var bar = document.createElement("div");
      bar.className = "banner";
      bar.setAttribute("role", "region");
      bar.setAttribute("aria-label", "Announcement");
      var t = document.createElement("span");
      t.textContent = a.text;
      bar.appendChild(t);
      if (a.link_url && /^(https?:\/\/|\/|mailto:)/.test(a.link_url)) {
        var l = document.createElement("a");
        l.href = a.link_url;
        l.textContent = a.link_text || "Learn more";
        bar.appendChild(l);
      }
      var x = document.createElement("button");
      x.type = "button"; x.setAttribute("aria-label", "Dismiss announcement"); x.textContent = "x";
      x.addEventListener("click", function () { bar.remove(); });
      bar.appendChild(x);
      body.insertBefore(bar, body.firstChild);
    }
    var c = s.contact, btn = $("contact");
    if (c && btn) {
      if (c.enabled === false) btn.hidden = true;
      if (c.email && /^[^@\s]+@[^@\s]+$/.test(c.email)) { btn.href = "mailto:" + c.email + "?subject=ComicsArk%20enquiry"; btn.title = c.email; }
      if (c.label) { var sp = btn.querySelector("span"); if (sp) sp.textContent = c.label; }
    }
  });

  /* tap or click a picture to see it full size */
  document.addEventListener("click", function (e) {
    var im = e.target.closest ? e.target.closest(".cover, .body img") : null;
    if (!im || im.tagName !== "IMG") return;
    var lb = document.createElement("div");
    lb.className = "lb";
    lb.setAttribute("role", "dialog");
    lb.setAttribute("aria-label", "Full size picture");
    var big = document.createElement("img");
    big.alt = im.alt || "";
    big.src = im.getAttribute("data-full") || im.currentSrc || im.src;
    lb.appendChild(big);
    function close() { lb.remove(); document.removeEventListener("keydown", esc); }
    function esc(k) { if (k.key === "Escape") close(); }
    lb.addEventListener("click", close);
    document.addEventListener("keydown", esc);
    body.appendChild(lb);
  });

  /* share buttons: copy link and the phone share sheet */
  var copyBtn = document.querySelector("[data-copy]"), nativeBtn = document.querySelector("[data-native]");
  if (copyBtn) {
    copyBtn.addEventListener("click", function () {
      var url = copyBtn.getAttribute("data-copy"), old = copyBtn.textContent;
      function done() { copyBtn.textContent = "Link copied"; setTimeout(function () { copyBtn.textContent = old; }, 1800); }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done, function () { window.prompt("Copy this link:", url); });
      } else {
        var t = document.createElement("textarea");
        t.value = url; document.body.appendChild(t); t.select();
        try { document.execCommand("copy"); done(); } catch (e) { window.prompt("Copy this link:", url); }
        document.body.removeChild(t);
      }
    });
  }
  if (nativeBtn && navigator.share) {
    nativeBtn.hidden = false;
    nativeBtn.addEventListener("click", function () {
      navigator.share({ title: nativeBtn.getAttribute("data-title"), url: nativeBtn.getAttribute("data-url") }).catch(function () {});
    });
  }
})();
