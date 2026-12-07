
(function(){
var $=function(i){return document.getElementById(i)},r=document.documentElement,b=document.body,side=$("side"),menu=$("menu");
if($("year"))$("year").textContent=new Date().getFullYear();
$("theme").addEventListener("click",function(){var n=r.getAttribute("data-theme")==="dark"?"light":"dark";r.setAttribute("data-theme",n);try{localStorage.setItem("theme",n)}catch(e){}$("tc").setAttribute("content",n==="dark"?"#0c0b10":"#ffffff")});
function nav(o){side.classList.toggle("open",o);b.classList.toggle("nav-open",o);menu.setAttribute("aria-expanded",o?"true":"false");menu.setAttribute("aria-label",o?"Close menu":"Open menu")}
menu.addEventListener("click",function(){nav(!side.classList.contains("open"))});
$("scrim").addEventListener("click",function(){nav(false)});
side.addEventListener("click",function(e){if(e.target.tagName==="A")nav(false)});
document.addEventListener("keydown",function(e){if(e.key==="Escape")nav(false)});

var box=$("posts"),pager=$("pager"),ORDER="newest",PER=10,page=1,all=[];
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function fmt(d){var x=new Date(d);return isNaN(x)?"":x.toLocaleDateString("en-GB",{day:"numeric",month:"long",year:"numeric"})}
function tm(p){var t=new Date(p.date).getTime();return isNaN(t)?0:t}
function row(p){
  var img=p.image?'<img class="thumb" src="'+esc(p.image)+'" alt="" loading="lazy" width="140" height="140">':'<div class="noimg"></div>';
  return '<a class="post" href="post.html?p='+encodeURIComponent(p.slug)+'">'+img+'<div><h2>'+esc(p.title)+'</h2><time datetime="'+esc(p.date)+'">'+fmt(p.date)+'</time>'+(p.summary?'<p>'+esc(p.summary)+'</p>':'')+'</div></a>';
}
function pagerHTML(pages){
  var seen={},list=[],h,prev=0,i;
  [1,pages,page-1,page,page+1].forEach(function(n){if(n>=1&&n<=pages&&!seen[n]){seen[n]=1;list.push(n)}});
  list.sort(function(a,b){return a-b});
  h='<button type="button" data-p="'+(page-1)+'"'+(page===1?" disabled":"")+'>Previous</button>';
  for(i=0;i<list.length;i++){
    if(prev&&list[i]-prev>1)h+='<span class="gap">...</span>';
    h+='<button type="button" data-p="'+list[i]+'" aria-label="Page '+list[i]+'"'+(list[i]===page?' aria-current="page"':"")+'>'+list[i]+'</button>';
    prev=list[i];
  }
  return h+'<button type="button" data-p="'+(page+1)+'"'+(page===pages?" disabled":"")+'>Next</button>';
}
function render(moved){
  var pages=Math.max(1,Math.ceil(all.length/PER)),cur;
  page=Math.min(Math.max(page,1),pages);
  box.innerHTML=all.slice((page-1)*PER,page*PER).map(row).join("");
  box.setAttribute("aria-busy","false");
  if(pages>1){pager.innerHTML=pagerHTML(pages);pager.hidden=false}else{pager.innerHTML="";pager.hidden=true}
  if(moved){cur=pager.querySelector('[aria-current="page"]');if(cur)cur.focus({preventScroll:true})}
}
pager.addEventListener("click",function(e){
  var b=e.target.closest?e.target.closest("button[data-p]"):null;
  if(!b||b.disabled)return;
  page=parseInt(b.getAttribute("data-p"),10)||1;
  render(true);
  window.scrollTo({top:0,behavior:window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"});
});
fetch("posts/index.json",{cache:"no-cache"}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){
  all=(d.posts||[]).filter(function(p){return p&&p.slug&&p.published!==false});
  all.sort(function(a,b){return ORDER==="oldest"?tm(a)-tm(b):tm(b)-tm(a)});
  if(!all.length){box.innerHTML='<div class="empty">No posts yet. The first update is on its way. Follow us on social media to catch it.</div>';box.setAttribute("aria-busy","false");return}
  render(false);
}).catch(function(){box.innerHTML='<div class="empty">Posts could not load right now. Please try again shortly.</div>';box.setAttribute("aria-busy","false")});
})();
