const {clickNav}=require('./nav-helper.cjs');
const assert=require('node:assert/strict');
const {chromium,firefox,webkit}=require('playwright');
const fs=require('node:fs/promises');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const URL=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'../index.html'))).href;
const api=new Set(['ashby','greenhouse','workday','icims','oracle','successfactors','smartrecruiters','lever','workable','bamboohr','teamtailor']);
const expected=['generic','workday','icims','adp','oracle','ukg','successfactors','paylocity','paradox','greenhouse','smartrecruiters','ashby','lever','workable','bamboohr','teamtailor','jazzhr'];
function entries(b){let m=new Map(),at=0;while(b.readUInt32LE(at)===0x04034b50){const n=b.readUInt16LE(at+26),e=b.readUInt16LE(at+28),len=b.readUInt32LE(at+18),key=b.subarray(at+30,at+30+n).toString();assert(!m.has(key)&&!key.includes('..'));at+=30+n+e;m.set(key,b.subarray(at,at+len));at+=len;}assert.equal(b.readUInt32LE(at),0x02014b50);assert.equal(b.readUInt32LE(b.length-22),0x06054b50);assert.equal(b.readUInt16LE(b.length-12),m.size);return m}
(async()=>{let name=process.env.BROWSER_ENGINE||'chromium';let browser=await ({chromium,firefox,webkit}[name]).launch(name==='chromium'?{executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox']}:{headless:true,timeout:60000});try{
 const p=await browser.newPage({acceptDownloads:true});p.setDefaultTimeout(15000);const remote=[],errors=[];p.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});p.on('pageerror',e=>errors.push(e.message));p.on('dialog',d=>d.accept());await p.goto(URL);await p.locator('#demo').click();
 const nav=n=>clickNav(p,n);const helper=await fs.readFile(path.join(__dirname,'../ats/recover.py'),'utf8');
 for(const profile of expected){await nav('Settings');assert.deepEqual(await p.locator('#atsProfile option').evaluateAll(x=>x.map(e=>e.value)),expected);await p.locator('#atsProfile').selectOption(profile);await p.locator('[data-action=saveAtsProfile]').click();{let deadline=Date.now()+15000;while(!(await p.evaluate(v=>localStore.settings?.atsProfile===v,profile))){if(Date.now()>deadline)throw Error("ATS profile did not save");await new Promise(r=>setTimeout(r,30));}}await nav('Recovery');
 const [d]=await Promise.all([p.waitForEvent('download'),p.locator('[data-action=atsPackage]').click()]);const m=entries(await fs.readFile(await d.path()));assert.match(d.suggestedFilename(),new RegExp('taotab-'+profile+'-demo-recovery'));
 assert(m.has('workspace.json')&&m.has('candidate-review.csv')&&m.has('reports/attachment-index.csv'));
 const state=JSON.parse(m.get('workspace.json'));assert.equal(state.fictionalDemo,true);assert.equal(state.settings.atsProfile,profile);
 if(profile!=='generic'){assert(m.has(profile+'/README.txt')&&m.has(profile+'/recovery-mapping.csv')&&m.has(profile+'/candidate-import-REVIEW-FIRST.csv')&&m.has(profile+'/document-mapping.csv'));}
 if(api.has(profile)){assert.equal(m.get('recover.py').toString(),helper);assert.equal(m.get('TAOTAB-LICENSE.txt').toString(),await fs.readFile(process.env.LITE_LICENSE_PATH||path.join(__dirname,'../../LICENSE'),'utf8'));}else assert(!m.has('recover.py')&&!m.has('TAOTAB-LICENSE.txt'));
 console.log('PASS',name,profile,'selected, package downloaded, demo protected, helper/exports verified');
 }
 assert.deepEqual(remote,[]);assert.deepEqual(errors,[]);console.log('Profile matrix checks passed:',expected.length);
 }finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1})
