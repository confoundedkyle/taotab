const assert=require('node:assert/strict');
const {chromium,firefox,webkit}=require('playwright');
const fs=require('node:fs/promises');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const URL=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'../index.html'))).href;
const profiles=['generic','ashby','greenhouse','workday','icims','adp','oracle','ukg','successfactors','paylocity','paradox','smartrecruiters','lever','workable','bamboohr','teamtailor','jazzhr'];const apiProfiles=new Set(['ashby','greenhouse','workday','icims','oracle','successfactors','smartrecruiters','lever','workable','bamboohr','teamtailor']);const checks=[];
function zipEntries(zip){const map=new Map();let at=0;while(zip.readUInt32LE(at)===0x04034b50){const flags=zip.readUInt16LE(at+6),method=zip.readUInt16LE(at+8),len=zip.readUInt32LE(at+18),n=zip.readUInt16LE(at+26),ex=zip.readUInt16LE(at+28);assert.equal(method,0);assert.equal(flags,0x800);const name=zip.subarray(at+30,at+30+n).toString();assert(!map.has(name)&&!name.includes('..'));let start=at+30+n+ex;map.set(name,zip.subarray(start,start+len));at=start+len}assert.equal(zip.readUInt32LE(at),0x02014b50);assert.equal(zip.readUInt32LE(zip.length-22),0x06054b50);assert.equal(zip.readUInt16LE(zip.length-12),map.size);return map}
async function waitFor(page,fn,arg,options={}){const until=Date.now()+(options.timeout||10000);do{if(await page.evaluate(fn,arg))return;await new Promise(r=>setTimeout(r,30))}while(Date.now()<until);throw new Error('Timed out checking browser state: '+String(fn).slice(0,160));}
(async()=>{const name=process.env.BROWSER_ENGINE||'chromium';const engine={chromium,firefox,webkit}[name];const b=await engine.launch(name==='chromium'?{executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox']}:{headless:process.env.BROWSER_HEADED!=='1',timeout:60000});try{
for(const profile of profiles){
const c=await b.newContext({acceptDownloads:true,viewport:{width:1280,height:900}});const p=await c.newPage();let remote=[],errors=[];p.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});p.on('dialog',d=>d.accept());p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(8000);
const nav=n=>p.locator('nav [data-id="'+n+'"]').click();
const action=(a,id)=>p.locator('[data-action="'+a+'"]'+(id===undefined?'':'[data-id="'+id+'"]')).first();
const f=n=>p.locator('#editor [name="'+n+'"]');
const fill=async vals=>{for(const [k,v] of Object.entries(vals)){if(await f(k).evaluate(e=>e.tagName)==='SELECT')await f(k).selectOption(v);else await f(k).fill(v)}};
const save=async()=>{await p.locator('#editor button[type=submit]').click();await p.locator('#modal').waitFor({state:'hidden'})};
const mapping=()=>p.locator('#editor details.wide > summary').click();
const dl=async fn=>{const [d]=await Promise.all([p.waitForEvent('download'),fn()]);return {bytes:await fs.readFile(await d.path()),name:d.suggestedFilename()}};
try{
await p.goto(URL);await p.locator('[name=password]').fill('QA-Synthetic-passphrase');await p.locator('[name=confirm]').fill('QA-Synthetic-passphrase');await p.locator('button[value=new]').click();await p.locator('nav').waitFor();
await nav('Settings');await p.locator('#atsProfile').selectOption(profile);await action('saveAtsProfile').click();await waitFor(p,v=>localStore.settings?.atsProfile===v,profile);
await nav('Requisitions');await action('new','reqs').click();await fill({title:'Synthetic QA Engineer',atsId:'REQ-TEST'});await mapping();await fill({atsJobId:profile==='ashby'?'00000000-0000-4000-8000-000000000001':profile==='greenhouse'?'12345':''});await save();const req=await p.evaluate(()=>localStore.records.find(r=>r.kind==='reqs'));
await nav('Pipeline');await action('new','candidates').click();await fill({name:'Synthetic Candidate',email:'qa@example.invalid',reqId:req.id,owner:'QA Owner',due:'2026-12-30',nextAction:'QA follow up'});await mapping();await fill({firstName:'Synthetic',lastName:'Candidate'});await save();const cand=await p.evaluate(()=>localStore.records.find(r=>r.kind==='candidates'));
await action('new','candidates').click();await fill({name:'Existing candidate',email:'existing@example.invalid',reqId:req.id,atsId:'EXISTING-1'});await mapping();await fill({firstName:'Existing',lastName:'Candidate',atsCandidateId:'123456',atsApplicationId:'123457',atsStageId:'123458',atsBaselineStageId:'123459'});await save();
await action('candidateDocument',cand.id).click();await fill({title:'Synthetic resume',category:'Resume'});const payload=Buffer.from('Synthetic sample resume, qa@example.invalid\n');await p.locator('#editor [name=upload]').setInputFiles({name:'sample.txt',mimeType:'text/plain',buffer:payload});await save();
await nav('Recovery');assert.match(await p.locator('main').innerText(),/Return to/);const d=await dl(()=>action('atsPackage').click());assert.match(d.name,new RegExp('taotab-'+profile+'-recovery'));
const zip=zipEntries(d.bytes);assert(zip.has('workspace.json')&&zip.has('README.txt')&&zip.has('candidate-review.csv')&&zip.has('reports/reconciliation.csv'));
const state=JSON.parse(zip.get('workspace.json'));assert.equal(state.settings.atsProfile,profile);assert(!state.fictionalDemo);
assert.match(zip.get('candidate-review.csv').toString(),/Existing ATS reference/);
const doc=[...zip.entries()].find(([n])=>n.startsWith('documents/'));assert(doc&&doc[1].equals(payload));
if(profile!=='generic'){
 const csv=zip.get(profile+'/candidate-import-REVIEW-FIRST.csv').toString();assert.match(csv,/qa@example.invalid/);assert(!csv.includes('existing@example.invalid'));
 assert(zip.has(profile+'/README.txt')&&zip.has(profile+'/recovery-mapping.csv')&&zip.has(profile+'/document-mapping.csv'));
 if(apiProfiles.has(profile)){assert.equal(zip.get('recover.py').toString(),await fs.readFile(path.join(__dirname,'../ats/recover.py'),'utf8'));assert.equal(zip.get('TAOTAB-LICENSE.txt').toString(),await fs.readFile(process.env.LITE_LICENSE_PATH||path.join(__dirname,'../../LICENSE'),'utf8'));}else assert(!zip.has('recover.py')&&!zip.has('TAOTAB-LICENSE.txt'));
 if(profile==='ashby')assert.match(zip.get('ashby/followups-REVIEW-FIRST.csv').toString(),/QA follow up/);
 if(profile==='greenhouse'){assert.match(csv,/First name/);assert.match(csv,/Last name/);const resumes=zipEntries(zip.get('greenhouse/resumes-REVIEW-FIRST.zip'));assert([...resumes.values()].some(x=>x.equals(payload)))}
}else assert(!zip.has('recover.py'));
if(process.env.QA_ZIP_OUT)await fs.writeFile(path.join(process.env.QA_ZIP_OUT,profile+'.zip'),d.bytes);
await action('logout').click();await p.locator('[name=password]').fill('QA-Synthetic-passphrase');await p.locator('button[value=unlock]').click();await p.locator('nav').waitFor();await nav('Settings');assert.equal(await p.locator('#atsProfile').inputValue(),profile);
if(profile!=='generic'){await p.locator('#atsProfile').selectOption('generic');await action('saveAtsProfile').click();await waitFor(p,()=>document.querySelector('#toast').textContent.includes('Clear existing provider-specific'));assert.equal(await p.evaluate(()=>localStore.settings.atsProfile),profile)}
assert.deepEqual(remote,[]);assert.deepEqual(errors,[]);checks.push(profile);console.log('PASS',name,profile,'ZIP, fields, offline state, excluded existing candidate, original bytes, profile persistence');
}finally{await c.close()}
}
const p=await b.newPage({acceptDownloads:true});p.on('dialog',d=>d.accept());await p.goto(URL);await p.locator('#demo').click();await p.locator('nav [data-id=Settings]').click();await p.locator('#atsProfile').selectOption('ashby');await p.locator('[data-action=saveAtsProfile]').click();await waitFor(p,()=>localStore.settings?.atsProfile==='ashby');await p.locator('nav [data-id=Recovery]').click();const [d]=await Promise.all([p.waitForEvent('download'),p.locator('[data-action=atsPackage]').click()]);assert.equal(JSON.parse(zipEntries(await fs.readFile(await d.path())).get('workspace.json')).fictionalDemo,true);console.log('PASS',name,'demo safety marker');checks.push('demo');await p.close()
}finally{await b.close();console.log('Package checks passed:',checks.length)}})().catch(e=>{console.error(e);process.exitCode=1})
