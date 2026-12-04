function renderChartControls(){
 $("currency").setAttribute("aria-label",lang==="ru"?"Валюта капитализации":"Market cap currency");
 $("periods").setAttribute("aria-label",lang==="ru"?"Период графика":"Chart period");
 select("currency",["TON","USD"],currency==="USD"?1:0,i=>{
   currency=i?"USD":"TON";
   try{localStorage.setItem("observatory-__TOKEN_STORAGE__-currency",currency)}catch{}
   renderChartControls();chart();
 });
 select("periods",t("periodNames"),period,i=>{period=i;renderChartControls();chart()});
}
function render(){
 for(const node of document.querySelectorAll('[data-t="navMarket"],[data-t="price"],[data-t="wallets"],[data-t="summary"],[data-t="activity"],[data-t="navLiquidity"],[data-t="links"],[data-t="supplyTitle"],[data-t="navSupply"],#badgeFilterToggle,#copy,#syncStatus,#refreshData,#pools-title,.tradeActions [data-t="projectChannel"]'))node.classList.add("withOldIcon");
 document.documentElement.lang=lang;document.querySelectorAll("[data-t]").forEach(n=>n.textContent=t(n.dataset.t));for(const l of ["ru","en"]){$(l).classList.toggle("on",l===lang);$(l).setAttribute("aria-pressed",l===lang);$(l).onclick=()=>{lang=l;try{localStorage.setItem("observatory-__TOKEN_STORAGE__-lang",l)}catch{}render()}}
 renderChartControls();$("badgeFilterSearch").placeholder=t("filterSearchPlaceholder");$("copy").textContent=t("copy");$("contract").href="https://gram.org/jetton/"+MASTER;$("contractAddress").textContent=MASTER;updateBurnTotals();chart();stats();list();ranks();renderLookup();renderSupply();renderPools();decorateBrandLinks();renderSyncStatus()}
$("copy").onclick=async()=>{try{await navigator.clipboard.writeText(MASTER);$("copy").textContent=t("copied")}catch{window.prompt(t("copy"),MASTER)}};
$("walletSearchForm").onsubmit=findWallet;
$("largeTrades").onchange=$("minTradeSize").oninput=()=>{expanded=false;list()};
$("feedDomains").onchange=()=>{expanded=false;list()};
$("more").onclick=()=>{expanded=!expanded;list()};
$("badgeFilterToggle").onclick=()=>{
 const panel=$("badgeFilterPanel");panel.hidden=!panel.hidden;
 $("badgeFilterToggle").setAttribute("aria-expanded",String(!panel.hidden));
 if(!panel.hidden)$("badgeFilterSearch").focus();
};
$("badgeFilterSearch").oninput=renderBadgeFilterList;
$("clearBadgeFilters").onclick=()=>{
 selectedBadgeFilters.clear();$("badgeFilterSearch").value="";
 $("feedDomains").checked=false;$("largeTrades").checked=false;
 expanded=false;list();
};
render();
let chartWidth=$("plot").clientWidth, resizeFrame;
function resizeChart(){
 cancelAnimationFrame(resizeFrame);
 resizeFrame=requestAnimationFrame(()=>{
   const width=$("plot").clientWidth;
   if(width!==chartWidth){chartWidth=width;chart();}
 });
}
if(window.ResizeObserver)new ResizeObserver(resizeChart).observe($("plot"));
else window.addEventListener("resize",resizeChart);
function renderSyncStatus(){
 const ru=lang==="ru", loading=syncState.phase==="loading", failed=syncState.phase==="error";
 const fresh=snapshot.updated>1?(ru?"Данные обновлены ":"Data updated ")+stamp(snapshot.updated):(ru?"Нет данных":"No data");
 const result=loading?(ru?"Проверяем…":"Checking…"):failed?(ru?"Ошибка проверки":"Refresh failed"):"";
 $("syncStatus").textContent=[fresh,result].filter(Boolean).join(" · ");
 $("refreshData").textContent=ru?"Обновить":"Refresh";
 $("refreshData").disabled=loading;
}
const refresh=createSnapshotLoader({
 getSnapshot:()=>snapshot,
 applySnapshot:next=>{
  for(const key of ["zeroBurns","identity","fragmentNumbers","pools","vesting","staking"]){
    if(snapshot[key]&&(!next[key]||snapshot[key].asOf>next[key].asOf))next[key]=snapshot[key];
  }
  const keys=["trades","holders","rates","methodology","burns","zeroBurns","domains","identity","badges","fragmentNumbers","pools","staking","vesting","errors"];
  const changed=new Set(keys.filter(k=>JSON.stringify(snapshot[k])!==JSON.stringify(next[k])));
  snapshot=next;
  const any=(...keys)=>keys.some(k=>changed.has(k));
  if(any("burns","zeroBurns"))updateBurnTotals();
  if(any("trades","holders","rates","methodology","burns","zeroBurns"))chart();
  if(any("trades","burns","zeroBurns","rates","errors"))stats();
  if(any("trades","holders","burns","zeroBurns","domains","identity","badges","fragmentNumbers","rates","errors")){
    list();ranks();renderLookup();
  }
  if(any("vesting","staking","holders","trades","rates","methodology","errors"))renderSupply();
  if(any("pools")){renderPools();decorateBrandLinks();}

 },
 onState:state=>{syncState={...syncState,...state};renderSyncStatus()}
});
$('refreshData').onclick=()=>refresh();
refresh();
setInterval(()=>{if(!document.hidden)refresh()},300000);
setInterval(renderSyncStatus,60000);
window.addEventListener('online',refresh);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});

const jumps=Array.from(document.querySelectorAll("#nav a"));
const pageHeader=document.querySelector("header");
function measureHeader(){
 document.documentElement.style.scrollPaddingTop=(pageHeader.offsetHeight+12)+"px";
}
measureHeader();
if(window.ResizeObserver)new ResizeObserver(measureHeader).observe(pageHeader);
function activeSection(){
 const y=window.scrollY+pageHeader.offsetHeight+28;
 const narrow=window.matchMedia("(max-width:800px)").matches;
 const hash=window.location.hash;
 let target=jumps[0];
 for(const jump of jumps){
   const section=document.querySelector(jump.hash);
   if(jump.hidden||section.hidden)continue;
   if(section.getBoundingClientRect().top+window.scrollY>y)continue;
   if(!narrow&&jump.hash==="#wallets"&&hash!=="#wallets")continue;
   target=jump;
 }
 for(const jump of jumps){
   jump.classList.toggle("on",jump===target);
   if(jump===target)jump.setAttribute("aria-current","location");else jump.removeAttribute("aria-current");
 }
}
let navFrame=0;
window.addEventListener("scroll",()=>{
 if(!navFrame)navFrame=requestAnimationFrame(()=>{navFrame=0;activeSection()});
},{passive:true});
window.addEventListener("hashchange",activeSection);
activeSection();

// Keep return information on this browser history entry only.
for(const buy of document.querySelectorAll('a[href^="https://t.me/TrenchingApp?"]')){
 buy.addEventListener("click",()=>{
   try{
     const pools=Array.from(document.querySelectorAll(".venue[open]"),d=>d.dataset.venue);
     history.scrollRestoration="manual";
     const anchor=buy.closest("#links")?"links":"hero";
     history.replaceState({...history.state,observatoryReturn:{anchor,offset:buy.getBoundingClientRect().top,y:window.scrollY,pools}}, "");
   }catch{}
 });
}
window.addEventListener("pageshow",event=>{
 const saved=history.state?.observatoryReturn;
 if(!saved || !Array.isArray(saved.pools) || !Number.isFinite(saved.y))return;
 const state={...history.state};
 delete state.observatoryReturn;
 try{history.replaceState(state,"")}catch{}
 if(event.persisted){history.scrollRestoration="auto";return;}
 for(const group of document.querySelectorAll(".venue"))group.open=saved.pools.includes(group.dataset.venue);
 requestAnimationFrame(()=>requestAnimationFrame(()=>{
   const selector=saved.anchor==="links"?".contractActions":".tradeActions";
   const buy=document.querySelector(selector+' a[href^="https://t.me/TrenchingApp?"]');
   const top=buy && Number.isFinite(saved.offset)?window.scrollY+buy.getBoundingClientRect().top-saved.offset:saved.y;
   window.scrollTo({top,behavior:"instant"});
   history.scrollRestoration="auto";
 }));
});
