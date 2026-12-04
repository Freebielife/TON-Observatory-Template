function tradeTon(row){
 if(row.quote!=="USDT")return Number(row.ton);
 const rate=(snapshot.rates?.rows||[]).filter(r=>r[0]<=row.time&&row.time-r[0]<=2*day).at(-1)?.[1];
 return rate>0?Number(row.quoteAmount)/rate:NaN;
}
function quoteVolume(rows){
 const values=rows.map(tradeTon);return values.every(Number.isFinite)?format(values.reduce((a,b)=>a+b,0))+" TON":"—";
}
function renderMarketFacts(model){
 const ru=lang==="ru", facts=$("marketFacts"), row=model.latest;
 const supply=Number(snapshot.holders?.totalSupply), top=snapshot.holders?.holders?.[0];
 const outside=top&&supply>0?Number(tokenUnits(snapshot.holders.totalSupply)-tokenUnits(top.tokenAmount))/1e9:null;
 const unitPrice=row?Number(row.quoteAmount??row.ton)/Number(row.tokenAmount):null;
 const items=[[(ru?"Цена __SYMBOL__":"__SYMBOL__ price"),unitPrice===null?"—":unitPrice.toLocaleString(lang,{maximumFractionDigits:9})+" "+(row.quote||"TON")],[(ru?"Капитализация обращения":"Circulating market cap"),ru?"Не подтверждена":"Unverified"],[(ru?"Крупнейший держатель":"Largest holder"),top?Number(top.share).toLocaleString(lang,{maximumFractionDigits:6})+"%":"—"],[(ru?"Вне этого кошелька":"Outside this wallet"),outside!==null?format(outside,2)+" __SYMBOL__":"—"],[(ru?"Последняя сделка":"Last trade"),row?stamp(row.time):"—"],[(ru?"Оценка вне кошелька":"Value outside wallet"),outside!==null&&unitPrice!==null&&row.quote==="USDT"?"≈ $"+format(outside*unitPrice,2):"—"]];
 facts.replaceChildren(...items.map(([label,value])=>{const element=el("div",undefined,"marketFact");element.append(el("span",label),el("strong",value));return element;}),el("p",ru?"FDV — цена последней сделки × весь выпуск. Оценка вне крупнейшего кошелька также не является капитализацией обращения. USDT приблизительно равен USD; курс TON/USD — исторический.":"FDV = last trade price × total supply. Value outside the largest wallet is not circulating market cap either. USDT approximates USD; TON/USD uses historical rates.","marketFactNote"));
}
