(function () {
  var m = (location.search.match(/[?&]p=([^&#]+)/) || [])[1], slug = "";
  try { slug = decodeURIComponent(m || ""); } catch (e) {}
  var out = document.getElementById("nf");
  function notFound() {
    document.getElementById("t").textContent = "Post not found";
    out.innerHTML = 'That post does not exist, or it has not finished publishing yet. <a href="/news/">See all news</a>.';
  }
  if (!slug) { notFound(); return; }
  fetch("/news/posts/index.json", { cache: "no-cache" }).then(function (r) {
    if (!r.ok) throw 0;
    return r.json();
  }).then(function (d) {
    var p = (d.posts || []).filter(function (x) { return x.slug === slug; })[0];
    if (p && p.url) location.replace(p.url); else notFound();
  }).catch(notFound);
})();
