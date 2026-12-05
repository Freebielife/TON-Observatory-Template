function tradeTon(row){
 if(row.quote!=="USDT")return Number(row.ton);
 const rate=(snapshot.rates?.rows||[]).filter(r=>r[0]<=row.time&&row.time-r[0]<=2*day).at(-1)?.[1];
 return rate>0?Number(row.quoteAmount)/rate:NaN;
}
function quoteVolume(rows){
 const values=rows.map(tradeTon);return values.every(Number.isFinite)?format(values.reduce((a,b)=>a+b,0))+" TON":"—";
}
