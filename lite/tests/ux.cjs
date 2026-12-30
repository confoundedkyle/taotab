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
const nav=async n=>{await p.locator('nav [data-id="'+n+'"]').click();await p.waitForFunction(v=>page===v,n);assert.equal(await p.locator('nav [aria-current=page]').count(),1);assert.equal(await p.locator('nav [aria-current=page]').getAttribute('data-id'),n)};
const noOverflow=async desc=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),desc+' horizontal body overflow');
await p.goto(url);await noOverflow('start screen');assert.equal(await p.locator('.appfooter > span').innerText(),'taoTAB Lite · Created by Kyle Byrd · A TAOMAXXING project');assert.equal(await p.locator('.appfooter a').getAttribute('href'),'https://taomaxxing.substack.com/');
await p.locator('#demo').click();await p.locator('nav').waitFor();
if(width<=620){assert(await p.locator('#mobileNav').isVisible());await p.locator('#mobileNav').selectOption('Recovery');await p.waitForFunction(()=>page==='Recovery');assert.equal(await p.locator('nav [aria-current=page]').getAttribute('data-id'),'Recovery');await p.locator('#mobileNav').selectOption('Overview');await p.waitForFunction(()=>page==='Overview');}
else assert(!(await p.locator('#mobileNav').isVisible()));
await p.locator('[data-action=jump][data-id=workloadSection]').click();assert(await p.locator('#workloadSection').evaluate(e=>e===document.activeElement));await p.locator('[data-action=jump][data-id=actionQueue]').click();assert(await p.locator('#actionQueue').evaluate(e=>e===document.activeElement));
const sums=await p.locator('#workloadSection tbody tr').evaluateAll(rows=>rows.map(r=>Array.from(r.cells).slice(1).map(c=>Number(c.innerText))));const expected=await p.evaluate(()=>{const req=records('reqs').filter(r=>r.status==='Open'),can=records('candidates').filter(c=>c.status==='Active'&&c.stage!=='Closed');return[req.length,req.reduce((n,r)=>n+r.headcount,0),req.filter(r=>r.tier==='P0').length,can.length,can.filter(c=>c.due&&c.due<=today()).length,can.filter(c=>c.due&&c.due<today()).length]});assert.deepEqual(expected,sums.reduce((a,r)=>a.map((n,i)=>n+r[i]),[0,0,0,0,0,0]));for(let i=1;i<sums.length;i++){assert(sums[i-1][5]>=sums[i][5],'overdue sort');if(sums[i-1][5]===sums[i][5])assert(sums[i-1][4]>=sums[i][4],'due sort')}
await p.locator('.stat-card [data-id=Pipeline]').click();await p.waitForFunction(()=>page==='Pipeline');await p.locator('#search').fill('Avery');assert.equal(await p.locator('.candidate').count(),1);await p.locator('[data-action=clearFilters]').click();assert.equal(await p.locator('#search').inputValue(),'');assert.equal(await p.locator('.candidate').count(),5);await p.locator('#status').selectOption('Rejected');assert.equal(await p.locator('.candidate').count(),0);await p.locator('[data-action=clearFilters]').click();assert.equal(await p.locator('.candidate').count(),5);
await nav('Requisitions');assert.equal(await p.locator('.pill.P0').innerText(),'P0 · Critical');assert.equal(await p.locator('.pill.P0').getAttribute('data-tone'),'critical');
let viewCount=0;for(const theme of ['light','dark']){if(theme==='dark')await p.locator('[data-action=theme]').click();for(const n of pages){await nav(n);await noOverflow(theme+' '+n);assert(await p.locator('main h1').isVisible());viewCount++}}
assert.deepEqual(errors,[]);assert.deepEqual(remote,[]);console.log('PASS',engine,width+'×'+height,viewCount+' themed views, workload and triage, navigation, tags and filters');await p.close()}
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)})
