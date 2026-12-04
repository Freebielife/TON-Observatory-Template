function renderSupply(){
 const ru=lang==="ru", frozen=snapshot.vesting, staking=snapshot.staking;
 const locked=Number(frozen?.reserved)>0, staked=Number(staking?.principal)>0;
 const section=$("supply"), nav=document.querySelector('#nav a[href="#supply"]');
 section.hidden=nav.hidden=!(locked||staked);
 if(section.hidden)return;
 const heading=locked&&staked?t("supplyTitle"):locked?(ru?"Заморозка":"Locks"):(ru?"Стейкинг":"Staking");
 section.querySelector("h2").textContent=nav.textContent=heading;
 const model=marketCapSeries(snapshot,30*day,60,"USD"), total=Number(snapshot.holders?.totalSupply);
 const price=model.latestCap>0&&total>0&&snapshot.trades.asOf-model.latest?.time<=2*day?model.latestCap/total:null;
 const grid=section.querySelector(".supplyGrid");grid.classList.toggle("singleSupply",locked!==staked);
 const cards=[];
 for(const [proof,amount,label] of [[frozen,frozen?.reserved,ru?"Заморозка":"Locks"],[staking,staking?.principal,ru?"Стейкинг":"Staking"]]){
  if(!(Number(amount)>0))continue;
  const card=el("article",undefined,"supplyCard");if(locked&&staked)card.append(el("h3",label));
  const sources=Object.entries(proof.sources||{}).filter(([_,x])=>Number(x.principal)>0);
  const names=sources.length?sources.map(([name])=>name):[proof.source||""];
  if(names.length===1){const line=el("div",undefined,"supplySource");const name=names[0];const brand=/jvault/i.test(name)?"jvault":/raffles/i.test(name)?"tonraffles":null;if(brand)line.append(brandMarkNode(brand));line.append(el("span",name));card.append(line);}
  const amountLine=el("div",undefined,"supplyAmount");amountLine.append(brandMarkNode("project"),el("strong",format(amount)+" __SYMBOL__"));card.append(amountLine);
  if(price!==null){const line=el("div",undefined,"supplyValue");const dollar=el("span","$","usdGlyph");dollar.setAttribute("aria-hidden","true");line.append(dollar,el("span","≈ "+format(Number(amount)*price,2)+" USD"));card.append(line);}
  else card.append(el("small",ru?"Оценка: нет данных":"Valuation unavailable"));
  for(const [name,source] of sources.length>1?sources:[]){const line=el("div",undefined,"supplySource");line.append(brandMarkNode(/jvault/i.test(name)?"jvault":"tonraffles"),el("span",name+" · "+format(source.principal)+" __SYMBOL__ · "+stamp(source.asOf)));card.append(line);}
  const key=proof===frozen?"vesting":"staking";card.append(el("small",(snapshot.errors||[]).includes(key)?(ru?"Последние известные данные: ":"Last known data: ")+stamp(proof.proofAsOf||proof.asOf):(ru?"Проверено: ":"Checked: ")+stamp(proof.proofAsOf||proof.asOf),"supplyDate"));
  if(proof.nextUnlock)card.append(el("small",(ru?"Разблокировка: ":"Unlock: ")+stamp(proof.nextUnlock)));cards.push(card);
 }
 grid.replaceChildren(...cards);
}
