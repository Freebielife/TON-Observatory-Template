/* Read-only browser smoke test of generated public observatory pages. */
const { chromium } = require('playwright');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');

const projects = ['REDO','LOOT','DUREV','MTONGA','YODA','DUST','JETTON','GRM','GROYP','STORM','Hamster','CATI','STON','UTYA','EVAA','CHERRY','TONNEL',
  'Build','GEM','HYDRA','DYOR','JVT','WOOF','KINGY','UTON','RAFF','PHOENIX','BOLT','NAPIWAS','ARNI','Joystick','TONY','VNUK','FISH','GEMSTON','XROCK','ANON','WEB3','ARBUZ','NOT-MEME','Lambo'];

async function main() {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'observatory-ui-'));
  const browser = await chromium.launch({headless:true, ...(process.env.CHROME_BIN?{executablePath:process.env.CHROME_BIN}:{})});
  let failures = 0;
  try {
    for (const repo of projects) {
      const errors = [];
      try {
        const res = await fetch(`https://raw.githubusercontent.com/Freebielife/${repo}/main/index.html`, {cache:'no-store'});
        if (!res.ok) throw new Error(`HTML HTTP ${res.status}`);
        const bytes = Buffer.from(await res.arrayBuffer());
        if (bytes.length > 2500000) throw new Error(`HTML exceeds limit: ${bytes.length}`);
        if (!bytes.includes(Buffer.from('snapshot.offlinePreview'))) throw new Error('HTML has not been rebuilt with the new offline preview logic');
        const file = path.join(dir, `${repo}.html`);
        await fs.writeFile(file, bytes);
        for (const width of [320, 393, 1440]) {
          const page = await browser.newPage({viewport:{width,height:900}});
          try {
            page.on('pageerror', e => errors.push(`${width}: ${e.message}`));
            page.on('request', req => {if(['script','stylesheet','image','font'].includes(req.resourceType()) && /^https?:/.test(req.url())) errors.push(`${width}: external rendering resource`);});
            await page.route('http**/*', route => route.abort());
            await page.goto(pathToFileURL(file).href, {waitUntil:'domcontentloaded'});
            await page.locator('#syncDetail').waitFor({state:'attached'});
            await page.locator('#views button').first().waitFor({state:'visible'});
            const inspect = () => page.evaluate(() => ({
              overflow:document.documentElement.scrollWidth>innerWidth,
              brokenImages:[...document.images].filter(i=>i.complete&&!i.naturalWidth).length,
              invalidAnchors:[...document.querySelectorAll('a[href]')].filter(a=>a.getAttribute('href').startsWith('#')&&!document.getElementById(a.hash.slice(1))).length,
              ranks:document.querySelectorAll('#rank .rankingRow').length,
              rankText:document.querySelector('#rank')?.textContent||'',
              holderMismatch:typeof snapshot!=='undefined' && snapshot.refreshStatus?.holders?.error==='HolderSupplyMismatch',
              operations:document.querySelector('#feed')?.children.length,
              emptyButtons:[...document.querySelectorAll('button')].filter(b=>b.getClientRects().length&&!b.textContent.trim()&&!b.getAttribute('aria-label')).length,
              language:document.documentElement.lang,
            }));
            for(const lang of ['ru','en']) {
              await page.locator(`#${lang}`).click();
              const result = await inspect();
              // uTON is an archived protocol with a verified supply mismatch; its
              // existing fail-closed warning is correct, not a fabricated rank.
              const validArchivedRank=repo==='UTON'&&result.holderMismatch&&!result.ranks&&result.rankText.includes(lang==='ru'?'Баланс кошелька превышает выпуск':'A wallet balance exceeds the supply');
              if(result.overflow || result.brokenImages || result.invalidAnchors || result.emptyButtons || result.language!==lang || (!result.ranks&&!validArchivedRank) || !result.operations) errors.push(`${width}/${lang}: ${JSON.stringify({...result,rankText:result.rankText.slice(0,300)})}`);
            }
            for (const id of ['holdersMore','more']) {
              const button = page.locator(`#${id}`);
              if (await button.isVisible()) {await button.click(); await button.click();}
            }
            await page.locator('#views button').nth(1).click();
            await page.locator('#views button').first().click();
          } finally {await page.close();}
        }
        if(repo==='REDO') {
          const page = await browser.newPage({viewport:{width:393,height:900}});
          try {
            await page.goto(pathToFileURL(file).href, {waitUntil:'domcontentloaded'});
            await page.waitForFunction(() => typeof snapshot!=='undefined' && !snapshot.offlinePreview && snapshot.trades?.rows?.length>10000, undefined, {timeout:60000});
            console.log(JSON.stringify({repo,fullHistoryRestored:true}));
          } catch(e){errors.push(`full archive load: ${e.message}`);}
          finally {await page.close();}
        }
        console.log(JSON.stringify({repo,bytes:bytes.length,ok:errors.length===0,errors}));
      } catch(e) {errors.push(e.message); console.log(JSON.stringify({repo,ok:false,errors}));}
      if (errors.length) failures++;
    }
  } finally {await browser.close();}
  if(failures) process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1});
