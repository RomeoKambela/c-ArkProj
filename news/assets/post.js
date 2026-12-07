
(function(){
var $=function(i){return document.getElementById(i)},r=document.documentElement,b=document.body,side=$("side"),menu=$("menu");
if($("year"))$("year").textContent=new Date().getFullYear();
$("theme").addEventListener("click",function(){var n=r.getAttribute("data-theme")==="dark"?"light":"dark";r.setAttribute("data-theme",n);try{localStorage.setItem("theme",n)}catch(e){}$("tc").setAttribute("content",n==="dark"?"#0c0b10":"#ffffff")});
function nav(o){side.classList.toggle("open",o);b.classList.toggle("nav-open",o);menu.setAttribute("aria-expanded",o?"true":"false");menu.setAttribute("aria-label",o?"Close menu":"Open menu")}
menu.addEventListener("click",function(){nav(!side.classList.contains("open"))});
$("scrim").addEventListener("click",function(){nav(false)});
side.addEventListener("click",function(e){if(e.target.tagName==="A")nav(false)});
document.addEventListener("keydown",function(e){if(e.key==="Escape")nav(false)});

function esc(t){return String(t).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function inline(t){
  t=esc(t);
  t=t.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g,'<img src="$2" alt="$1" loading="lazy">');
  t=t.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g,'<a href="$2" rel="noopener">$1</a>');
  t=t.replace(/\*\*([^*]+)\*\*/g,"<strong>$1</strong>").replace(/(^|[^*])\*([^*]+)\*/g,"$1<em>$2</em>");
  return t}
function video(u){
  var m=u.match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?v=|embed\/|shorts\/))([\w-]{11})/);
  if(m)return '<iframe src="https://www.youtube-nocookie.com/embed/'+m[1]+'" title="Video" loading="lazy" allowfullscreen></iframe>';
  return ""}
function md(src){
  var lines=src.replace(/\r/g,"").split("\n"),out=[],para=[],list=null;
  function flush(){if(para.length){out.push("<p>"+inline(para.join(" "))+"</p>");para=[]}if(list){out.push("<ul>"+list.map(function(i){return"<li>"+inline(i)+"</li>"}).join("")+"</ul>");list=null}}
  lines.forEach(function(l){
    var t=l.trim(),h;
    if(!t){flush();return}
    if(/^<iframe|^<video/.test(t)){flush();return}
    var v=video(t);if(v&&/^https?:\/\/\S+$/.test(t)){flush();out.push(v);return}
    if(h=t.match(/^(#{2,3})\s+(.*)/)){flush();out.push("<h"+h[1].length+">"+inline(h[2])+"</h"+h[1].length+">");return}
    if(/^>\s?/.test(t)){flush();out.push("<blockquote>"+inline(t.replace(/^>\s?/,""))+"</blockquote>");return}
    if(/^[-*]\s+/.test(t)){if(para.length){out.push("<p>"+inline(para.join(" "))+"</p>");para=[]}(list=list||[]).push(t.replace(/^[-*]\s+/,""));return}
    if(list){flush()}
    para.push(t)});
  flush();return out.join("\n")}
var slug=(location.search.match(/[?&]p=([a-z0-9-]+)/)||[])[1];
function fail(){$("t").textContent="Post not found";$("m").textContent="";$("c").innerHTML="";$("b").removeAttribute("aria-busy");$("b").innerHTML='<p>That post does not exist. <a href="./">See all news</a>.</p>';document.title="Post not found | ComicsArk";var n=document.createElement("meta");n.name="robots";n.content="noindex";document.head.appendChild(n)}
if(!slug){fail()}else{
  Promise.all([fetch("posts/index.json",{cache:"no-cache"}).then(function(r){return r.json()}),fetch("posts/"+slug+".md",{cache:"no-cache"}).then(function(r){if(!r.ok)throw 0;return r.text()})]).then(function(res){
    var meta=(res[0].posts||[]).filter(function(p){return p.slug===slug})[0]||{title:slug,date:""};
    var url="https://comicsark.com/news/post.html?p="+slug,img=meta.image?new URL(meta.image,"https://comicsark.com/news/").href:"https://comicsark.com/LogoV1.1.png";
    var d=meta.date?new Date(meta.date):null;
    $("t").textContent=meta.title;
    $("m").textContent=(d&&!isNaN(d)?d.toLocaleDateString("en-GB",{day:"numeric",month:"long",year:"numeric"}):"")+(meta.author?" | "+meta.author:"");
    $("c").innerHTML=meta.image?'<img class="cover" src="'+esc(meta.image)+'" alt="'+esc(meta.image_alt||meta.title)+'" width="1200" height="675">':"";
    $("b").innerHTML=md(res[1]);$("b").removeAttribute("aria-busy");
    document.title=meta.title+" | ComicsArk News";
    var desc=meta.summary||"News and updates from ComicsArk.";
    document.querySelector('meta[name=description]').content=desc;
    $("canon").href=url;$("ogu").content=url;$("ogti").content=meta.title;$("ogd").content=desc;$("ogi").content=img;
    var tw=document.createElement("meta");tw.name="twitter:title";tw.content=meta.title;document.head.appendChild(tw);
    var ld=document.createElement("script");ld.type="application/ld+json";
    ld.text=JSON.stringify({"@context":"https://schema.org","@type":"BlogPosting","headline":meta.title,"description":desc,"image":img,"datePublished":meta.date||undefined,"author":{"@type":"Organization","name":meta.author||"ComicsArk"},"publisher":{"@type":"Organization","name":"ComicsArk","logo":{"@type":"ImageObject","url":"https://comicsark.com/LogoV1.1.png"}},"mainEntityOfPage":url});
    document.head.appendChild(ld);
    var e=encodeURIComponent(url),tt=encodeURIComponent(meta.title);
    $("sx").href="https://x.com/intent/tweet?text="+tt+"&url="+e;
    $("sf").href="https://www.facebook.com/sharer/sharer.php?u="+e;
    $("sb").href="https://bsky.app/intent/compose?text="+tt+"%20"+e;
    $("st").href="https://www.threads.net/intent/post?text="+tt+"%20"+e;
    $("s").hidden=false;
  }).catch(fail)}
})();
