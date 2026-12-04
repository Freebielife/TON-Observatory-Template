"""Shared v2 presentation and collectors, applied after isolated v1 generation.

The frozen reference remains a checked migration input, not a live dependency.
All project identity, precision, links and custom badges come from config.
"""
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / 'v2'
USDT_MASTER = 'EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs'
DYOR_MASTER = 'EQCQZpelevHNsbw5IUtwSa4Cs8kqWww0KsYeDri9kwS18eCz'
VENUES = {'stonfi': 'STON.fi', 'dedust': 'DeDust'}


def check_v2():
    expected = json.loads((ROOT / 'V2_MANIFEST.json').read_text())['files']
    actual = {p.relative_to(V2).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in V2.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    if actual != expected:
        raise ValueError('V2 source or artwork manifest mismatch')
    return len(actual)


def replace(text, old, new):
    if old not in text:
        raise ValueError('V2 migration anchor missing: ' + old[:100])
    return text.replace(old, new, 1)


def block(text, start, end, value):
    a = text.index(start)
    b = text.index(end, a + len(start))
    return text[:a] + value + text[b:]


def upgrade_app(output, cfg):
    path = output / 'web/app.js'
    s = path.read_text()
    from scripts.scaffold_observatory import raw_address
    token_storage = cfg['slug'] + '-' + raw_address(cfg['master']).split(':')[1][:12]
    def snippet(name):
        return (V2 / 'web' / (name + '.js')).read_text().replace('__SYMBOL__', cfg['symbol']).replace('__TOKEN_STORAGE__', token_storage).replace('/1e9', '/1e'+str(cfg['decimals']))
    s = replace(s, 'function chart(){', snippet('quote') + 'function chart(){')
    s = replace(s, ' const capWithUnit=n=>', ' renderMarketFacts(model);\n const capWithUnit=n=>')
    s = s.replace('Number(row.ton)', 'tradeTon(row)', 1)  # volume bars, before helper
    s = replace(s, ' const step=(end-start)/bins.length;', ' let incomplete=false;\n const step=(end-start)/bins.length;')
    s = replace(s, 'if(!Number.isFinite(value)||value<=0)continue;', 'if(!Number.isFinite(value)){incomplete=true;continue;}if(value<=0)continue;')
    s = s.replace('format(totals.buy)+" TON"', '(incomplete?"—":format(totals.buy)+" TON")').replace('format(totals.sell)+" TON"','(incomplete?"—":format(totals.sell)+" TON")')
    s = s.replace('Number(r.ton)>=threshold', 'tradeTon(r)>=threshold')
    s = replace(s, 'const hasGram=r.ton!=null&&Number(r.ton)>0;\n   gram.append(el("strong",hasGram?format(r.ton):"—","opAmountValue"),el("small","TON","opAmountUnit"));',
                'const quote=r.quoteAmount??r.ton;\n   gram.append(el("strong",quote!=null&&Number(quote)>0?format(quote,4):"—","opAmountValue"),el("small",r.quote||"TON","opAmountUnit"));')
    s = s.replace('format(sum(buys,"ton"))+" TON"', 'quoteVolume(buys)').replace('format(sum(sells,"ton"))+" TON"','quoteVolume(sells)')
    s = s.replace('format(sum(within(burns),"project"))','format(sum(within(burns),"tokenAmount"))').replace('Number(r.units)/1e9','Number(r.units)/1e'+str(cfg['decimals']))
    s = s.replace('"👛 "+t("people")','t("people")').replace('if(cls==="burn")heading.append(el("span","🔥","statFire"));','if(!cls)heading.classList.add("withOldIcon","peopleIcon");')
    s = s.replace('"💎 Diamond Hands"','"TOP 10"').replace('"🔁 Best Sellers"','"Best Sellers"').replace('"🔥 Burn"','"Burn"').replace('"🔥","projectBadge burner"','"Burn","projectBadge burner"').replace('"⚙️","serviceGear"','"·","serviceGear"')
    for symbol in ('📈 ', '📊 ', '🔄 ', '🏆 ', '⚙️ ', '🔗 ', '🔁 ', '❄️ ', '🔒 ', '🔥 '):
        s = s.replace(symbol, '')
    # Configured quote is explicitly rendered in the market heading, and prices
    # are never silently presented as circulating market capitalization.
    s = re.sub(r'("price"\s*:\s*")[^"]+"', lambda m:m[1]+('Полная оценка '+cfg['symbol']+' (FDV)' if 'Полная' not in m[0] and re.search(r'[А-Яа-я]',m[0]) else cfg['symbol']+' fully diluted valuation (FDV)')+'"', s)
    s = re.sub(r'("capMethod"\s*:\s*")[^"]+"', lambda m:m[1]+('Последняя цена × весь выпуск (FDV). Капитализация обращения не подтверждена.' if re.search(r'[А-Яа-я]',m[0]) else 'Last trade price × total supply (FDV); circulating supply unverified.')+'"',s)
    s = re.sub(r'("activityHint"\s*:\s*")[^"]+"',lambda m:m[1]+('Подтверждённые сделки в настроенных парах TON/USDT и сжигания.' if re.search(r'[А-Яа-я]',m[0]) else 'Verified trades in configured TON/USDT pairs and burns.')+'"',s)
    s = replace(s, 'const $=id=>', 'texts.ru.buildLabel="Сборка";texts.en.buildLabel="Build";\nconst $=id=>')
    s = replace(s, 'more.textContent=holdersExpanded?(lang==="ru"?"⌃ Свернуть до 10":"⌃ Show top 10"):(lang==="ru"?"⌄ Показать топ 20":"⌄ Show top 20");\n more.onclick=()=>{holdersExpanded=!holdersExpanded;ranks()};',
        'more.replaceChildren(el("span",undefined,"oldIcon "+(holdersExpanded?"rankArrowUp":"rankArrowDown")),el("span",holdersExpanded?(lang==="ru"?"Свернуть до топ 10":"Show top 10"):(lang==="ru"?"Показать топ 20":"Show top 20")));\n more.onclick=()=>{const collapsing=holdersExpanded;holdersExpanded=!holdersExpanded;ranks();if(collapsing)more.scrollIntoView({block:"nearest",behavior:"instant"})};')
    # Existing explicitly selected Unicode emoji branch remains ahead of this.
    embedded = ['dedust','ston','tonco','dyor','telegram','ton','usdt','dexscreener','fragment','tonviewer','jvault','getgems','x','tonraffles']
    if not cfg.get('flag_emoji'):
        embedded.insert(0,'project')
    s = replace(s, ' if(applyApprovedBrand(icon,kind))return icon;',
        ' if('+json.dumps(embedded)+'.includes(kind)){icon.classList.add("hasMotionFlag");const face=el("span",undefined,"flagFace");face.style.setProperty("--flag",kind==="project"?"var(--project-flag)":"var(--flag-"+kind+")");icon.append(face);return icon;}\n if(applyApprovedBrand(icon,kind))return icon;')
    s = replace(s, 'if(headerIcon&&!headerIcon.querySelector(".brandTile"))applyApprovedBrand(headerIcon,"project");', 'if(headerIcon&&!headerIcon.querySelector(".brandGlyph"))headerIcon.append(brandMarkNode("project"));')
    s = replace(s,'if(host.includes("geckoterminal"))return"gecko";', 'if(host.includes("geckoterminal"))return"gecko";\n if(host==="dyor.io"||host.endsWith(".dyor.io"))return"dyor";')
    s = replace(s,'const tokenKind=raw===native?"ton":raw===tether?"usdt":null;', 'const tokenKind=raw===native?"ton":raw===tether?"usdt":raw===rawLookupAddress('+json.dumps(DYOR_MASTER)+')?"dyor":null;')
    s = replace(s,'if(!brand)continue;', 'if(!brand || anchor.matches(".tradeActions [data-t=projectChannel]"))continue;')
    configured=[{'address':p['address'],'token':USDT_MASTER if p['quote']=='USDT' else 'EQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAM9c','symbol':p['quote'],'dex':VENUES[p['dex']],'source':'Configured verified pool','liquidityUsd':None} for p in cfg['pools']]
    s = block(s,'function renderPools(){','function renderSupply(){','const configuredPools='+json.dumps(configured,separators=(',',':'))+';\n'+snippet('pools'))
    s = block(s,'function renderSupply(){','function render(){',snippet('supply'))
    s = s[:s.index('function render(){')]+snippet('controls')
    path.write_text(s)


def upgrade_page(output, cfg):
    path=output/'web/page.html';s=path.read_text()
    url='https://t.me/TrenchingApp?start=ref_freebie_'+cfg['master']
    buy='<a href="'+html.escape(url,quote=True)+'" target="_blank" rel="noopener noreferrer"><span class="brandGlyph brand-kito hasApprovedArtwork" aria-hidden="true"><span class="brandTile kitoTradeTile"></span></span><span><span class="tradeLabelRu" lang="ru">Быстрая покупка</span><span class="tradeLabelEn" lang="en">Quick buy</span></span></a>'
    channel='<a href="'+html.escape(cfg['links']['telegram'],quote=True)+'" target="_blank" rel="noopener noreferrer" data-t="projectChannel"></a>'
    s=re.sub(r'<div class="introLinks">.*?</div>',lambda _: '<div class="introLinks tradeActions">'+channel+buy+'</div>',s,count=1,flags=re.S)
    s=replace(s,'<div class="eyebrow heroChain">','<div class="eyebrow heroChain"><span class="brandInline" data-brand="project">'+cfg['symbol']+'</span>')
    primary=next(p for p in cfg['pools'] if p['address']==cfg['primary_pool'])
    if primary['quote']=='USDT':
        s=replace(s,'data-brand="ton">TON</span></div><h2 data-t="price">','data-brand="usdt">USDT</span></div><h2 data-t="price">')
    s=s.replace('<small id="syncDetail"></small>','').replace('<div id="plot"></div>','<div id="marketFacts" class="marketFacts"></div><div id="plot"></div>')
    s=s.replace('<a href="#supply" data-t="navSupply">','<a href="#supply" data-t="navSupply" hidden>')
    # Keep an explicitly configured official staking link, while hiding the
    # section until verified data exists. The useful-links entry stays visible.
    old_supply=re.search(r'<section id="supply" .*?</section>',s,re.S).group(0)
    external=re.search(r'<div class="resourceList supplyExternal">.*?</div>',old_supply,re.S)
    s=s.replace(old_supply,'<section id="supply" class="panel resources supplyPanel" hidden><h2 data-t="supplyTitle"></h2><div class="supplyGrid"></div>'+(external.group(0) if external else '')+'</section>')
    s=re.sub(r'<section id="pools" .*?</section>', '<section id="pools" class="panel resources" aria-labelledby="pools-title"><h2 id="pools-title"><span lang="ru">Торговые пулы</span><span lang="en">Trading pools</span></h2><div id="discoveredPools"></div></section>',s,count=1,flags=re.S)
    s=replace(s,'<p class="contract" id="contractAddress"></p><div class="resourceList">','<p class="contract" id="contractAddress"></p><div class="resourceList contractActions">')
    s=replace(s,'<button id="copy"></button>','<button id="copy"></button>'+buy)
    s=replace(s,'</span><a href="#top" data-t="up">',' · <span data-t="buildLabel"></span> __BUILD_ID__</span><a href="#top" data-t="up">')
    s=s.replace('<span aria-hidden="true">ⓘ </span>','<span class="oldIcon old045" aria-hidden="true"></span>').replace('<dt>🔥</dt>','<dt data-t="burn"></dt>').replace('<span aria-hidden="true">⚙️</span>','<span aria-hidden="true"></span>')
    path.write_text(s)


def install(output,cfg):
    check_v2()
    for name in ('pools.py','supply.py','trade_history.py','verify.py'):
        shutil.copy2(V2/name,output/name)
    shutil.copy2(V2/'refresh_observatory.py',output/'scripts/refresh_observatory.py')
    (output/'collect.py').write_text('"""Compatibility entry point for the canonical v2 refresh."""\nfrom scripts.refresh_observatory import refresh\n\nif __name__ == "__main__":\n    refresh()\n')
    test=output/'tests/test_refresh_sources.py';src=test.read_text();src=replace(src,"patch.object(runner.pools, 'collect', return_value={'asOf': NOW, 'rows': []}),", "patch.object(runner.pools, 'collect', return_value={'asOf': NOW, 'rows': []}),\n            patch.object(runner.supply, 'staking', return_value={'asOf': NOW, 'principal': '0'}),\n            patch.object(runner.supply, 'vesting', return_value={'asOf': NOW, 'reserved': '0'}),");test.write_text(src)
    source=(V2/'trades.py').read_text().replace('__PRIMARY__',repr(cfg['primary_pool']))
    source=source.replace('__POOLS__',repr({p['address']:(p['dex'],VENUES[p['dex']]) for p in cfg['pools']})).replace('__QUOTES__',repr({p['address']:p['quote'] for p in cfg['pools']}))
    (output/'trades.py').write_text(source)
    (output/'web/market-cap.js').write_text((V2/'web/market-cap.js').read_text().replace('__PRIMARY_JSON__',json.dumps(cfg['primary_pool'])))
    for folder in ('flags','old-icons'):
        shutil.copytree(V2/'assets'/folder,output/'assets'/folder)
    upgrade_app(output,cfg);upgrade_page(output,cfg)
    style=output/'web/telegram-taste.css';style.write_text(style.read_text()+'\n'+(V2/'web/trade-actions.css').read_text()+'\n'+(V2/'web/upgrade.css').read_text())
    builder=output/'build.py';s=builder.read_text();s=replace(s,'import json','import json\nimport hashlib')
    s=replace(s,'template = template.replace("/*ICONS*/", embedded_script())','''template = template.replace("/*ICONS*/", embedded_script())
graphics = []
for folder, prefix in (("flags", "flag"), ("old-icons", "old")):
    for path in sorted((ROOT / "assets" / folder).glob("*.webp")):
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        graphics.append(f'--{prefix}-{path.stem}: url("data:image/webp;base64,{data}");')
template = template.replace("/*V2_GRAPHICS*/", ":root{" + "".join(graphics) + "}")''')
    s=replace(s,'budget = limit - len(template.replace("__SNAPSHOT__", "").encode("utf-8"))','build_id = hashlib.sha256((template + json.dumps(snapshot, sort_keys=True, ensure_ascii=False)).encode("utf-8")).hexdigest()[:10]\ntemplate = template.replace("__BUILD_ID__", build_id)\nbudget = limit - len(template.replace("__SNAPSHOT__", "").encode("utf-8"))')
    builder.write_text(s)
    project=output/'project.json';p=json.loads(project.read_text());primary=next(x for x in cfg['pools'] if x['address']==cfg['primary_pool']);p['methodology'].update(valuation='FDV only: last observed configured primary quote × total supply; circulating supply unverified',primary_quote=primary['quote'],circulating_supply_status='unverified',sellers='verified TON and USDT swaps',usd='USDT approximates USD; TON/USD historical rates');project.write_text(json.dumps(p,ensure_ascii=False,indent=2))
    snapshot=output/'data/snapshot.json';data=json.loads(snapshot.read_text());data['methodology']=p['methodology'];data['engineVersion']=p['engine_version'];snapshot.write_text(json.dumps(data,ensure_ascii=False))
    readme=output/'README.md';s=readme.read_text().replace('Only native TON swap pairs supported. Locks, staking and custom project NFT badges are configured through project.json and verified against TonAPI.', 'Confirmed native TON and canonical USDT swaps are supported. Primary pair is selected at verified discovery. FDV is not circulating market cap. Pool, JVault and TON Raffles checks run daily; unknown sources retain their last verified data. Custom project badges remain independently configured.');readme.write_text(s)
