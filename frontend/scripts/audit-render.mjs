// Copier dans frontend/scripts/ et exécuter avec pnpm exec node scripts/audit-render.mjs.
// Audit en lecture seule, sans actions métier. Les captures peuvent contenir des données privées.
import { chromium } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
const base = process.env.SMOKE_BASE_URL || 'http://127.0.0.1:21130';
const out = resolve(process.env.AUDIT_OUT || 'artifacts/render-audit');
const allThemes = ['sandstone','blueCanvas','midnightHarbor','deepCurrent','sunburst','neonCircuit','candyCarnival','mauveAurora','facetLight','facetDark'];
const routes = (process.env.AUDIT_ROUTES || '/,/ethikos/insights,/ethikos/decide/public,/ethikos/deliberate/elite,/ethikos/impact/outcomes,/ekoh/dashboard,/keenkonnect/dashboard,/konnected/dashboard,/kreative/dashboard,/teambuilder,/teambuilder/create,/reports,/reports/usage,/kontrol/dashboard').split(',');
const widths = (process.env.AUDIT_WIDTHS || '390,768,1024,1440').split(',').map(Number);
const themes = (process.env.AUDIT_THEMES || 'sandstone,facetLight,facetDark').split(',').flatMap(t=>t==='all'?allThemes:[t]);
const languages = (process.env.AUDIT_LANGS || 'fr').split(',');
const rows=[]; await mkdir(out,{recursive:true});
const browser=await chromium.launch({headless:true});
try {
for (const language of languages) for (const theme of themes) for (const width of widths) {
  const context = await browser.newContext({viewport:{width,height:900},locale:language==='fr'?'fr-CA':'en-CA',...(process.env.PLAYWRIGHT_AUTH_STATE ? {storageState:process.env.PLAYWRIGHT_AUTH_STATE}: {})});
  await context.addCookies([{name:'konnaxion.language',value:language,url:base}]);
  await context.addInitScript(({theme,language})=>{try{localStorage.setItem('themeType',theme);localStorage.setItem('konnaxion.language',language);}catch{}},{theme,language});
  for(const route of routes){
    const page=await context.newPage(); const errors=[], requests=[]; const name=[route.replace(/[^\w-]/g,'_')||'home',width,theme,language].join('--');
    const row={route,width,theme,language,errors,requests};
    const safeUrl=u=>{try{const x=new URL(u);return x.origin+x.pathname;}catch{return '<unknown>';}};
    page.on('pageerror',e=>errors.push(String(e)));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
    page.on('requestfailed',r=>requests.push({url:safeUrl(r.url()),error:r.failure()?.errorText}));
    page.on('response',r=>{if(r.status()>=400)requests.push({url:safeUrl(r.url()),status:r.status()});});
    try{
      const response=await page.goto(new URL(route,base).toString(),{waitUntil:'domcontentloaded',timeout:45000});
      row.status=response?.status();
      await page.locator('html').waitFor({state:'attached'});
      row.themeReady=await page.waitForFunction(t=>document.documentElement.dataset.theme===t,theme,{timeout:12000}).then(()=>true).catch(()=>false);
      row.languageReady=await page.waitForFunction(l=>document.documentElement.lang.toLowerCase().startsWith(l),language,{timeout:5000}).then(()=>true).catch(()=>false);
      row.idle=await page.waitForLoadState('networkidle',{timeout:6000}).then(()=>true).catch(()=>false);
      await page.evaluate(()=>Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,2000))]));
      await page.screenshot({path:resolve(out,name+'.png'),animations:'disabled',timeout:15000});
      row.screenshot=name+'.png';
      row.dom=await page.evaluate(()=>{
        const root=document.documentElement;const viewport=root.clientWidth;const visible=e=>!!(e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden');
        const sel=s=>[...document.querySelectorAll(s)].filter(visible);
        const rect=e=>{const r=e.getBoundingClientRect();return {left:Math.round(r.left),right:Math.round(r.right),width:Math.round(r.width),height:Math.round(r.height)};};
        const clipped=[...document.querySelectorAll('button,a,[role="button"],[role="combobox"],h1,h2')].filter(visible).filter(e=>{const r=e.getBoundingClientRect();return r.right>viewport+2||r.left< -2;}).slice(0,30).map(e=>({tag:e.tagName,text:(e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,100),...rect(e)}));
        const broken=[...document.images].filter(e=>e.complete&&!e.naturalWidth).map(e=>e.getAttribute('alt'));
        return {url:location.origin+location.pathname,viewport,scrollWidth:root.scrollWidth,overflow:root.scrollWidth-viewport,headerCount:sel('.facet-workspace-topbar').length,sidebarCount:sel('.facet-workspace-sider').length,headerHeight:sel('.facet-workspace-topbar').map(e=>rect(e).height),universeVisible:sel('.k-universe-select').length>0,worldVisible:sel('.k-world-select').length>0,theme:root.dataset.theme,lang:root.lang,bodyText:document.body.innerText.length,clipped,brokenImages:broken,loading:sel('.ant-spin-spinning,[aria-busy="true"]').length};
      });
      // Capturer la hauteur réelle du document uniquement sur demande.
      if(process.env.AUDIT_FULLPAGE==='1') await page.screenshot({path:resolve(out,name+'--full.png'),fullPage:true,animations:'disabled',timeout:15000});
      row.flags=[...(row.status>=400?['http-error']:[]),...(!row.themeReady?['theme-not-ready']:[]),...(!row.languageReady?['language-not-ready']:[]),...(row.dom.overflow>2?['document-overflow']:[]),...(row.dom.headerCount>1?['double-header']:[]),...(process.env.AUDIT_REQUIRE_SHELL==='1'&&(!row.dom.headerCount||!row.dom.worldVisible||!row.dom.universeVisible)?['shell-missing']:[]),...(row.dom.worldVisible&&!row.dom.universeVisible?['universe-hidden']:[]),...(row.dom.brokenImages.length?['broken-images']:[]),...(row.dom.clipped.length?['clipped-controls-review']:[]),...(row.dom.loading?['loading-review']:[]),...(errors.length?['console-review']:[])];
    }catch(e){row.error=String(e);row.flags=['capture-failed'];}
    rows.push(row); await writeFile(resolve(out,'results.json'),JSON.stringify(rows,null,2));
    console.log(`${name}: ${row.status||'-'} ${row.flags.join(',')||'no heuristic flags'}`);await page.close();
  }
  await context.close();
}
} finally {await browser.close();}
console.log(`${rows.length} cases — ${out}`);
const strict = process.env.AUDIT_STRICT === '1';
const hardFlags = ['capture-failed','http-error','theme-not-ready','language-not-ready','document-overflow','double-header','universe-hidden','shell-missing'];
if(rows.some(r=>r.flags.includes('capture-failed')||r.flags.includes('http-error')||(strict&&r.flags.some(f=>hardFlags.includes(f))))) process.exitCode=1;
