(function () {
  var $ = function (i) { return document.getElementById(i); };
  var root = document.documentElement, body = document.body;
  var side = $("side"), tog = $("sideToggle");

  if ($("year")) $("year").textContent = new Date().getFullYear();

  /* light / night mode */
  $("theme").addEventListener("click", function () {
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("theme", next); } catch (e) {}
    $("tc").setAttribute("content", next === "dark" ? "#0c0b10" : "#ffffff");
  });

  /* sidebar: a slim icon rail that expands. On phones it is always visible and
     opens as a full-height panel; on larger screens it collapses and widens. */
  var small = window.matchMedia("(max-width: 860px)");
  function label() {
    var open = small.matches ? side.classList.contains("open") : root.getAttribute("data-side") !== "min";
    tog.setAttribute("aria-expanded", open ? "true" : "false");
    tog.setAttribute("aria-label", open ? "Collapse sidebar" : "Expand sidebar");
    tog.setAttribute("title", open ? "Collapse sidebar" : "Expand sidebar");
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
  $("scrim").addEventListener("click", function () { nav(false); });
  side.addEventListener("click", function (e) { if (small.matches && e.target.closest && e.target.closest("a")) nav(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") nav(false); });
  function onSmall() { nav(false); }
  if (small.addEventListener) small.addEventListener("change", onSmall); else if (small.addListener) small.addListener(onSmall);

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
