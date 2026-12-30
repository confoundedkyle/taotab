const {clickNav}=require('./nav-helper.cjs');
/* Front-end acceptance: real navigation, filters, triage jumps, workload totals,
   semantic tags, offline behavior, and narrow-screen layout in both themes. */
const assert=require('node:assert/strict');
const {chromium,firefox,webkit}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const url=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'../index.html'))).href;
const pages=['Overview','Requisitions','Pipeline','Interviews','Hiring panels','Documents','Feedback','Team notes','Saved state','Recovery','Archive','Settings','Quick start'];
const engine=process.env.BROWSER_ENGINE||'chromium';
(async()=>{const browser=await ({chromium,firefox,webkit}[engine]).launch(engine==='chromium'?{executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox','--disable-dev-shm-usage']}:{headless:true,timeout:60000});
try{for(const [width,height] of [[1440,900],[768,1024],[390,844],[320,640]].filter(v=>!process.env.UX_WIDTH||String(v[0])===process.env.UX_WIDTH)){
const p=await browser.newPage({viewport:{width,height},hasTouch:width<=620});p.setDefaultTimeout(20000);
const errors=[],remote=[];p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});
const nav=async n=>{await clickNav(p,n);assert.equal(await p.locator('nav [aria-current=page]').count(),1);assert.equal(await p.locator('nav [aria-current=page]').getAttribute('data-id'),n)};
const noOverflow=async desc=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),desc+' horizontal body overflow');
await p.goto(url);await noOverflow('start screen');assert.equal(await p.locator('.loginstory h1').innerText(),'ATS offline?\nA+ Plan B.');assert(await p.locator('.loginstory h1').evaluate(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&e.scrollWidth<=e.clientWidth+1}),'launch tagline clipped');assert.equal(await p.locator('.appfooter > span').innerText(),'taoTAB Lite · Created by Kyle Byrd · A TAOMAXXING project');assert.equal(await p.locator('.appfooter a').getAttribute('href'),'https://taomaxxing.substack.com/');
await p.locator('#demo').click();await p.locator('nav').waitFor();await p.waitForFunction(()=>scrollY===0);
const groupLabels=['Recruiting','Interviewing','Files & Notes','Recovery','Settings & Help'];
const groups=p.locator('nav > .navgroup');
assert.deepEqual(await groups.locator('.group-label').allTextContents(),groupLabels);
const discoverable=async()=>{const result=await p.locator('nav').evaluate(nav=>{const r=nav.getBoundingClientRect();return {width:nav.scrollWidth,client:nav.clientWidth,headings:[...nav.querySelectorAll(':scope > button')].map(b=>{const t=b.getBoundingClientRect();return {label:b.innerText,visible:t.left>=r.left-1&&t.right<=r.right+1&&t.top>=0&&t.bottom<=innerHeight&&t.width>0&&t.height>=44}})}});assert(result.width<=result.client+1,'navigation must not require horizontal scrolling');assert.equal(result.headings.length,6);assert(result.headings.every(x=>x.visible),'all umbrella headings visible: '+JSON.stringify(result.headings))};
await discoverable();
for(let i=0;i<groupLabels.length;i++){const group=groups.nth(i);await group.focus();if(width<=620)await group.tap();else await group.press('Enter');assert.equal(await group.getAttribute('aria-expanded'),'true');const menu=p.locator('#'+await group.getAttribute('aria-controls'));assert(await menu.isVisible());assert(await menu.locator('button').evaluateAll(bs=>bs.every(b=>{const r=b.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&r.top>=0&&r.bottom<=innerHeight&&r.width>0&&r.height>=40})));await discoverable();await group.press('Escape');assert.equal(await group.getAttribute('aria-expanded'),'false');assert(!(await menu.isVisible()));assert(await group.evaluate(el=>el===document.activeElement))}
assert.equal(await p.locator('.brand .logo').count(),0);
await nav('Recovery');await nav('Overview');
await p.locator('[data-action=jump][data-id=workloadSection]').click();assert(await p.locator('#workloadSection').evaluate(e=>e===document.activeElement));await p.locator('[data-action=jump][data-id=actionQueue]').click();assert(await p.locator('#actionQueue').evaluate(e=>e===document.activeElement));
const sums=await p.locator('#workloadSection tbody tr').evaluateAll(rows=>rows.map(r=>Array.from(r.cells).slice(1).map(c=>Number(c.innerText))));const expected=await p.evaluate(()=>{const req=records('reqs').filter(r=>r.status==='Open'),can=records('candidates').filter(c=>c.status==='Active'&&c.stage!=='Closed');return[req.length,req.reduce((n,r)=>n+r.headcount,0),req.filter(r=>r.tier==='P0').length,can.length,can.filter(c=>c.due&&c.due<=today()).length,can.filter(c=>c.due&&c.due<today()).length]});assert.deepEqual(expected,sums.reduce((a,r)=>a.map((n,i)=>n+r[i]),[0,0,0,0,0,0]));for(let i=1;i<sums.length;i++){assert(sums[i-1][5]>=sums[i][5],'overdue sort');if(sums[i-1][5]===sums[i][5])assert(sums[i-1][4]>=sums[i][4],'due sort')}
await p.locator('.stat-card [data-id=Pipeline]').click();await p.waitForFunction(()=>page==='Pipeline');await p.locator('#search').fill('Avery');assert.equal(await p.locator('.candidate').count(),1);await p.locator('[data-action=clearFilters]').click();assert.equal(await p.locator('#search').inputValue(),'');assert.equal(await p.locator('.candidate').count(),5);await p.locator('#status').selectOption('Rejected');assert.equal(await p.locator('.candidate').count(),0);await p.locator('[data-action=clearFilters]').click();assert.equal(await p.locator('.candidate').count(),5);
await nav('Requisitions');assert.equal(await p.locator('.pill.P0').innerText(),'P0 · Critical');assert.equal(await p.locator('.pill.P0').getAttribute('data-tone'),'critical');
let viewCount=0;for(const theme of ['light','dark']){if(theme==='dark')await p.locator('[data-action=theme]').click();for(const n of pages){await nav(n);await noOverflow(theme+' '+n);await discoverable();assert(await p.locator('main h1').isVisible());viewCount++}}
assert.deepEqual(errors,[]);assert.deepEqual(remote,[]);console.log('PASS',engine,width+'×'+height,viewCount+' themed views, workload and triage, navigation, tags and filters');await p.close()}
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)})
