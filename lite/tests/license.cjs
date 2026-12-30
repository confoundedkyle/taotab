const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fs=require('node:fs/promises');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
(async()=>{
 const target=path.resolve(process.argv[2]||path.join(__dirname,'../index.html'));
 const root=path.resolve(__dirname,'../..');
 const terms=await fs.readFile(process.env.LITE_LICENSE_PATH||path.join(root,'LICENSE'),'utf8');
 const source=await fs.readFile(target,'utf8');
 assert(source.slice(0,source.indexOf('<html')).includes(terms.trim()));
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox']});
 try{
 const page=await browser.newPage({viewport:{width:1280,height:900}});const errors=[],requests=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
 await page.goto(pathToFileURL(target).href);
 for(const mode of ['login','demo']){
  const summary=page.locator('.license-details summary');await summary.waitFor();
  assert.match(await summary.textContent(),/MIT License/);
  await summary.focus();await page.keyboard.press('Enter');
  assert(await page.locator('.license-details').evaluate(e=>e.open));
  assert.equal(await page.locator('.license-text').textContent(),terms);
  assert.match(await page.locator('.license-details p').textContent(),/Teams and Enterprise.*separate/);
  await summary.click();assert(!(await page.locator('.license-details').evaluate(e=>e.open)));
  if(mode==='login')await page.locator('#demo').click();
 }
 await page.setViewportSize({width:390,height:844});await page.locator('.license-details summary').click();
 assert(await page.locator('.license-text').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
 assert.deepEqual(requests,[]);assert.deepEqual(errors,[]);
 console.log('PASS: existing MIT terms preserved exactly; free/paid edition notice and expanding license work offline on login and demo, including mobile.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
