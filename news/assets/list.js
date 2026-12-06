
(function(){
var $=function(i){return document.getElementById(i)},r=document.documentElement,b=document.body,side=$("side"),menu=$("menu");
if($("year"))$("year").textContent=new Date().getFullYear();
$("theme").addEventListener("click",function(){var n=r.getAttribute("data-theme")==="dark"?"light":"dark";r.setAttribute("data-theme",n);try{localStorage.setItem("theme",n)}catch(e){}$("tc").setAttribute("content",n==="dark"?"#0c0b10":"#ffffff")});
function nav(o){side.classList.toggle("open",o);b.classList.toggle("nav-open",o);menu.setAttribute("aria-expanded",o?"true":"false");menu.setAttribute("aria-label",o?"Close menu":"Open menu")}
menu.addEventListener("click",function(){nav(!side.classList.contains("open"))});
$("scrim").addEventListener("click",function(){nav(false)});
side.addEventListener("click",function(e){if(e.target.tagName==="A")nav(false)});
document.addEventListener("keydown",function(e){if(e.key==="Escape")nav(false)});

var box=$("posts");
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function fmt(d){var x=new Date(d);return isNaN(x)?"":x.toLocaleDateString("en-GB",{day:"numeric",month:"long",year:"numeric"})}
fetch("posts/index.json",{cache:"no-cache"}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(list){
  list=(list.posts||[]).filter(function(p){return p.published!==false}).sort(function(a,b){return new Date(b.date)-new Date(a.date)});
  if(!list.length){box.innerHTML='<div class="empty">No posts yet. The first update is on its way. Follow us on social media to catch it.</div>';return}
  box.innerHTML=list.map(function(p){
    var img=p.image?'<img class="thumb" src="'+esc(p.image)+'" alt="" loading="lazy" width="140" height="140">':'<div class="noimg"></div>';
    return '<a class="post" href="post.html?p='+encodeURIComponent(p.slug)+'">'+img+'<div><h2>'+esc(p.title)+'</h2><time datetime="'+esc(p.date)+'">'+fmt(p.date)+'</time>'+(p.summary?'<p>'+esc(p.summary)+'</p>':'')+'</div></a>';
  }).join("");
}).catch(function(){box.innerHTML='<div class="empty">Posts could not load right now. Please try again shortly.</div>'});
})();
