const venueBrands = {"STON.fi":"ston", "DeDust":"dedust", "TONCO":"tonco", "Moon.cx":null};
function poolStatus(pool) {
 const reserves=pool.reserves || [];
 if(pool.status==="closed")return "closed";
 if(reserves.length===2 && reserves.every(r=>r.amount===0))return "empty";
 if(pool.liquidityUsd>0 || reserves.some(r=>r.amount>0))return "active";
 return "unknown";
}
function poolOrder(pool) {
 const status=poolStatus(pool);
 if(status==="active")return Number.isFinite(pool.liquidityUsd)?0:1;
 return {unknown:2,empty:3,closed:4}[status];
}
function poolCard(pool,section) {
 const ru=lang==="ru";
 const card=el("article",undefined,"poolCard");
 card.dataset.quoteAddress=pool.token;
 const status=poolStatus(pool);
 const labels=ru?{active:"Есть ликвидность",empty:"Без ликвидности",unknown:"Состояние неизвестно",closed:"Закрыт"}:
                  {active:"Has liquidity",empty:"No liquidity",unknown:"Status unknown",closed:"Closed"};
 card.append(el("h3","__SYMBOL__ / "+pool.symbol),el("p",labels[status]));
 if(Number.isFinite(pool.liquidityUsd)){
   const amount=pool.liquidityUsd.toLocaleString(lang,{style:"currency",currency:"USD",maximumFractionDigits:2});
   card.append(el("p",(ru?"Ликвидность · ":"Liquidity · ")+amount));
 }
 for(const r of pool.reserves||[])card.append(el("small",r.amount.toLocaleString(lang,{maximumSignificantDigits:7})+" "+r.symbol));
 const proofTime=pool.asOf;
 const saved=proofTime<section.asOf?(ru?"Последние известные данные · ":"Last known data · "):"";
 card.append(el("small",proofTime?saved+(pool.source||section.source||"GeckoTerminal")+" · "+stamp(proofTime):(ru?"Подтверждённый настроенный пул; ликвидность не проверена":"Configured verified pool; liquidity unchecked")));
 const actions=el("div",undefined,"poolActions");
 if(pool.source==="DEX Screener" || section.source==="DEX Screener"){
   const origin="https://dexscreener.com/ton/";
   const canonical=origin+encodeURIComponent(pool.address);
   const href=typeof pool.analytics==="string" && pool.analytics.toLowerCase()===canonical.toLowerCase()?pool.analytics:canonical;
   actions.append(link(href,ru?"Аналитика пары":"Pair analytics"));
 }
 actions.append(link("https://gram.org/address/"+encodeURIComponent(pool.address),ru?"Контракт пула":"Pool contract"));
 card.append(actions);
 return card;
}
function normalizeVenue(dex){const v=String(dex).toLowerCase();return v.includes("ston.fi")?"STON.fi":v.includes("dedust")?"DeDust":v.includes("tonco")?"TONCO":v.includes("moon")?"Moon.cx":dex;}
function renderPools() {
 const section=snapshot.pools||{},ru=lang==="ru",container=$("discoveredPools");
 const seen=new Set((section.rows||[]).map(p=>rawLookupAddress(p.address)));
 const available=[...(section.rows||[]),...configuredPools.filter(p=>!seen.has(rawLookupAddress(p.address)))];
 const open=new Set(Array.from(container.querySelectorAll("details[open]"),d=>d.dataset.venue));
 const groups=[];
 for(const [venue,brand] of Object.entries(venueBrands)){
   const rows=available.filter(p=>normalizeVenue(p.dex)===venue && rawLookupAddress(p.address))
     .map(p=>({...p,liquidityUsd:typeof p.liquidityUsd==="string"&&p.liquidityUsd.trim()!==""&&Number.isFinite(Number(p.liquidityUsd))?Number(p.liquidityUsd):p.liquidityUsd}));
   rows.sort((a,b)=>poolOrder(a)-poolOrder(b)||(b.liquidityUsd||0)-(a.liquidityUsd||0)||a.address.localeCompare(b.address));
   const details=el("details",undefined,"venue");
   details.dataset.venue=venue;details.open=open.has(venue);
   const title=el("summary");
   if(brand)title.append(brandMarkNode(brand));
   title.append(el("span",(ru?"Торговые пулы ":"Trading pools · ")+venue));
   const known=section.venues?.[venue]?.complete;
   const unknown=ru?"Нет данных":"No data";
   title.append(el("span",rows.length||known?String(rows.length):unknown,"venueCount"));
   const grid=el("div",undefined,"poolGrid");
   grid.append(...rows.map(p=>poolCard(p,section)));
   if(!rows.length)grid.append(el("p",known?(ru?"Пулы не найдены":"No pools found"):unknown));
   if(section.venues?.[venue]?.asOf)grid.append(el("small",(ru?"Проверено ":"Checked ")+stamp(section.venues[venue].asOf)));
   details.append(title,grid);groups.push(details);
 }
 container.replaceChildren(...groups);
}
