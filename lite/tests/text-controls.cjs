const {clickNav}=require('./nav-helper.cjs');
/* Control-level user QA: click/type/fill, save, reopen, edit every record field,
   test current validation, special characters, leading multiline blank lines,
   search focus, credentials, settings, panelist export, and encrypted reload. */
const assert=require('node:assert/strict');
const {chromium,firefox,webkit}=require('playwright');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs/promises');
const path=require('node:path');
const URL=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'../index.html'))).href;
const engine=process.env.BROWSER_ENGINE||'chromium',pass='QA-control-only-2026';
const pages={reqs:'Requisitions',candidates:'Pipeline',panelists:'Hiring panels',interviews:'Interviews',documents:'Documents',feedback:'Feedback',notes:'Team notes',incident:'Recovery'};
const trimmed=new Set(['title','name','atsId','interviewer','author','email','firstName','lastName','atsJobId','atsCandidateId','atsApplicationId','atsStageId','atsBaselineStageId']);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function waitFor(p,fn,arg){for(let i=0;i<350;i++){if(await p.evaluate(fn,arg))return;await sleep(30);}throw Error('Expected browser state not observed: '+String(fn).slice(0,130));}
const narrative=(s)=>'\n'+s+' & <literal> "quoted" — 李\n\nSecond line\n';
const textish='input:not([type=file]):not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit]),textarea';
const normValue=(n,v)=>n==='headcount'?Number(v):trimmed.has(n)?String(v).trim():String(v);
(async()=>{const browser=await ({chromium,firefox,webkit}[engine]).launch(engine==='chromium'?{executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox','--disable-dev-shm-usage']}:{headless:true,timeout:60000});const totals=[];try{
for(const [width,height,touch] of [[1440,900,false],[390,844,true],[320,640,true]].filter(v=>!process.env.CONTROL_WIDTH||String(v[0])===process.env.CONTROL_WIDTH)){
 const ctx=await browser.newContext({viewport:{width,height},hasTouch:touch,acceptDownloads:true});const p=await ctx.newPage();p.setDefaultTimeout(10000);const errors=[],remote=[],textKeys=new Set();let typed=0,roundtrips=0,selects=0,validations=0; p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});p.on('dialog',d=>d.accept());
 const click=async l=>touch?l.tap():l.click();const action=(a,id)=>p.locator('[data-action="'+a+'"]'+(id===undefined?'':'[data-id="'+id+'"]')+':visible').first();
 const nav=async n=>{await clickNav(p,n);await waitFor(p,v=>page===v,n)};
 const editor=p.locator('#editor');const field=n=>editor.locator('[name="'+n+'"]');
 const recs=()=>p.evaluate(()=>structuredClone(localStore.records));
 const read=async id=>(await recs()).find(x=>x.id===id);
 async function type(l,v,surface,n){
   await l.waitFor({state:'visible'});assert(await l.isEditable(),surface+' '+n+' not editable');await click(l);const bounds=await l.evaluate(e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,width:innerWidth}});assert(bounds.left>=-1&&bounds.right<=bounds.width+1,surface+' '+n+' clipped horizontally '+JSON.stringify(bounds));
   const t=await l.evaluate(e=>({tag:e.tagName,type:e.type,required:e.required,label:e.getAttribute('aria-label')||Array.from(e.labels||[]).map(x=>x.textContent.trim()).join(' ')}));
   assert(t.label,surface+' '+n+' has no label');
   if(['text','email','password','search','textarea'].includes(t.type)||t.tag==='TEXTAREA'){
    await l.fill('');await p.keyboard.type('Q');assert.equal(await l.inputValue(),'Q',surface+' '+n+' actual keyboard keystroke');
   }
   await l.fill(String(v));assert.equal(await l.inputValue(),String(v),surface+' '+n+' value not accepted');
   assert(await l.evaluate(e=>e===document.activeElement),surface+' '+n+' focus lost');
   if(t.required){await l.fill('');assert.equal(await l.evaluate(e=>e.checkValidity()),false,surface+' '+n+' required blank');await l.fill(String(v));validations++}
   textKeys.add(surface+':'+n);typed++;
 }
 async function fillAll(values,surface){
  for(const [n,v] of Object.entries(values)){
    const l=field(n);assert.equal(await l.count(),1,surface+' missing '+n);
    if(await l.evaluate(e=>e.tagName==='SELECT')){await l.selectOption(String(v));assert.equal(await l.inputValue(),String(v));selects++;}
    else await type(l,v,surface,n);
  }
  const actual=await editor.locator(textish+',select').evaluateAll(xs=>xs.filter(e=>e.getClientRects().length).map(e=>e.name||e.id));
  assert.deepEqual([...new Set(actual)].sort(),Object.keys(values).sort(),surface+' untested field');
 }
 async function open(kind,mode,id){
  await nav(pages[kind]);if(mode==='new')await click(action('new',kind));
  else{if(kind==='reqs'){await click(action('reqDetail',id));await p.locator('main h1').filter({hasText:'Requisition detail'}).waitFor();}await click(action('edit',id));}
  await p.locator('#modal').waitFor({state:'visible'});if(['reqs','candidates'].includes(kind))await click(editor.locator('details.wide > summary'));
 }
 async function save(){await click(p.locator('#editor button[type=submit]'));try{await p.locator('#modal').waitFor({state:'hidden',timeout:10000})}catch(e){throw Error('Save failed: '+await p.locator('#formerror').textContent()+'; '+e.message.split('\n')[0])}}
 async function existingValues(values,surface){
   for(const [n,v] of Object.entries(values)){assert.equal(await field(n).inputValue(),String(normValue(n,v)),surface+' '+n+' saved value lost on reopen');roundtrips++;}
 }
 async function stored(id,values,surface){
  const r=await read(id);assert(r);
  for(const [n,v] of Object.entries(values)){
    if(n.startsWith('score_')){assert.equal(JSON.parse(r.scores)[Number(n.split('_')[1])].rating,String(v));continue}
    assert.equal(r[n],normValue(n,v),surface+' stored '+n);
  }
 }
 const finalMap=new Map();
 async function record(kind,first,second){
  const pre=new Set((await recs()).map(r=>r.id));await open(kind,'new');
  await fillAll(first,'new '+kind);
  if(kind==='documents')await editor.locator('[name=upload]').setInputFiles({name:'qa-control.txt',mimeType:'text/plain',buffer:Buffer.from('QA document bytes')});
  // User-facing invalid form branches must preserve the entered values and not write anything.
  if(kind==='reqs'){
   await field('title').fill('   ');await click(editor.locator('button[type=submit]'));await waitFor(p,()=>document.querySelector('#formerror').textContent.includes('Missing title'));assert.equal(await field('title').inputValue(),'   ');await field('title').fill(first.title);validations++;
   await field('headcount').fill('0');assert.equal(await field('headcount').evaluate(e=>e.checkValidity()),false);await field('headcount').fill('100001');assert.equal(await field('headcount').evaluate(e=>e.checkValidity()),false);await field('headcount').fill(String(first.headcount));validations+=2;
  }
  if(kind==='candidates'){
   await field('email').fill('bad email');assert.equal(await field('email').evaluate(e=>e.checkValidity()),false);await field('email').fill(first.email);validations++;
   await field('atsCandidateId').fill('invalid space');await click(editor.locator('button[type=submit]'));await waitFor(p,()=>document.querySelector('#formerror').textContent.includes('ATS mapping IDs'));assert.equal(await field('atsCandidateId').inputValue(),'invalid space');await field('atsCandidateId').fill(first.atsCandidateId);validations++;
  }
  if(kind==='notes'){
   let tooLong='x'.repeat(30100);await field('text').fill(tooLong);await click(editor.locator('button[type=submit]'));await waitFor(p,()=>document.querySelector('#formerror').textContent.includes('Record too long'));assert.equal(await field('text').inputValue(),tooLong);await field('text').fill(first.text);validations++;
  }
  assert.equal((await recs()).length,pre.size,'Unexpected write during validation');
  await save();const r=(await recs()).find(x=>!pre.has(x.id)&&x.kind===kind);assert(r,'new '+kind+' not saved');await stored(r.id,first,'new '+kind);
  await open(kind,'edit',r.id);await existingValues(first,'new reopen '+kind);await fillAll(second,'edit '+kind);await save();await stored(r.id,second,'edit '+kind);
  await open(kind,'edit',r.id);await existingValues(second,'edit reopen '+kind);await click(p.locator('#cancel'));await p.locator('#modal').waitFor({state:'hidden'});
  finalMap.set(kind,{id:r.id,values:second});return r.id;
 }
 try{
 await p.goto(URL);
 for(const [n,v] of Object.entries({name:'QA Browser – 李',password:pass,confirm:pass}))await type(p.locator('#loginform [name="'+n+'"]'),v,'login',n);
 await p.locator('[name=confirm]').fill('different-passphrase');await click(p.locator('[name=action][value=new]'));await waitFor(p,()=>document.querySelector('#loginerror').textContent.includes('match'));assert.equal(await p.locator('[name=password]').inputValue(),pass);validations++;
 await p.locator('[name=confirm]').fill(pass);await click(p.locator('[name=action][value=new]'));await p.locator('nav').waitFor();
 const reqFirst={title:'QA Role & "Platform"',atsId:'QA-R1',team:'Research – 李',roleLevel:'L5',tier:'P0',status:'Open',headcount:2,location:'Remote & Utah',recruiter:'QA Recruiter',manager:'QA Manager',jd:narrative('Initial JD'),scorecard:'Quality\nOwnership',nextAction:narrative('Initial next action'),atsJobId:'qa-job-101'};
 const reqSecond={...reqFirst,title:'QA Role revised',atsId:'QA-R2',team:'Team revised',roleLevel:'L6',tier:'P1',headcount:3,location:'Hybrid',recruiter:'QA Recruiter 2',manager:'QA Manager 2',jd:narrative('Edited JD'),scorecard:'Evidence\nOwnership',nextAction:narrative('Edited next action'),atsJobId:'qa-job-102'};
 const req=await record('reqs',reqFirst,reqSecond);
 const cFirst={name:'QA Candidate',reqId:req,atsId:'QA-C1',email:'qa1@example.invalid',source:'Referral',stage:'Screen',status:'Active',owner:'QA Recruiter',due:'2027-01-04',nextAction:narrative('Candidate action'),firstName:'Avery',lastName:'李',atsCandidateId:'qa-candidate-1',atsApplicationId:'qa-app-1',atsStageId:'qa-stage-2',atsBaselineStageId:'qa-stage-1'};
 const cSecond={...cFirst,name:'QA Candidate revised',atsId:'QA-C2',email:'qa2@example.invalid',source:'Direct',stage:'Interview',owner:'QA Recruiter 2',due:'2027-01-05',nextAction:narrative('Revised candidate action'),firstName:'Ávery',lastName:'Lee',atsCandidateId:'qa-candidate-2',atsApplicationId:'qa-app-2',atsStageId:'qa-stage-3',atsBaselineStageId:'qa-stage-2'};
 const cand=await record('candidates',cFirst,cSecond);
 const pf={reqId:req,name:'QA Panelist',role:'Engineer',employeeId:'QA-E01',panelSeat:'PEER',focus:narrative('Panel focus')},ps={...pf,name:'QA Panelist revised',role:'Lead engineer',employeeId:'QA-E02',panelSeat:'XFN',focus:narrative('Revised panel focus')};await record('panelists',pf,ps);
 const inf={title:'QA interview',candidateId:cand,reqId:req,when:'2027-01-04T10:30:25',timezone:'America/Denver',status:'Scheduled',location:'https://example.invalid/qa',panel:ps.name,focus:narrative('Interview focus'),interviewStage:'Screen',roundNumber:'1',roundsTotal:'4',durationMinutes:'30',priorDirection:'Pending',roundOutcome:'Pending',newEvidence:narrative('Round evidence')},ins={...inf,title:'QA interview revised',when:'2027-01-05T11:45:33',timezone:'America/Los_Angeles',status:'Completed',location:'QA conference room',panel:ps.name,focus:narrative('Revised interview focus'),interviewStage:'Interview',roundNumber:'3',roundsTotal:'5',durationMinutes:'55',priorDirection:'Pass',roundOutcome:'No Pass',newEvidence:narrative('Revised round evidence')};
 // A second roster member exercises the editable comma-separated panel text.
 await nav('Hiring panels');await click(action('newPanelist',req));await field('name').fill('QA Extra Panelist');await field('role').fill('Manager');await field('focus').fill('Evidence');await save();ins.panel=ps.name+', QA Extra Panelist';
 const int=await record('interviews',inf,ins);
 const df={reqId:req,title:'QA document',candidateId:cand,category:'Resume',description:narrative('Document description')},ds={...df,title:'QA document revised',category:'Portfolio',description:narrative('Revised document description')};await record('documents',df,ds);
 const ff={interviewId:int,candidateId:cand,interviewer:ps.name,recommendation:'Yes',focus:'QA evidence & focus',score_0:'4',score_1:'3',text:narrative('Feedback observation: explained the rollback and described the test sequence used to verify a successful recovery.'),candidateRef:'QA-C2',recordRole:'QA Role revised',roleLevel:'L6',interviewStage:'Interview',roundNumber:'3',roundsTotal:'5',employeeId:'QA-E02',panelSeat:'XFN',noticeDays:'0',exposure:'none',passDecision:'Pass'},fs2={...ff,interviewer:'QA Extra Panelist',recommendation:'Mixed',focus:'Revised evidence focus',score_0:'5',score_1:'Not assessed',text:narrative('Revised feedback observation: identified the duplicate write risk, explained the mitigation, and verified that the data remained intact.'),candidateRef:'QA-C2',recordRole:'QA Role historical',roleLevel:'L5',interviewStage:'Decision',roundNumber:'4',roundsTotal:'6',employeeId:'QA-E03',panelSeat:'EXT',noticeDays:'5',exposure:'scorecard',passDecision:'No Pass'};await record('feedback',ff,fs2);
 const nf={reqId:req,candidateId:cand,role:'Recruiter',author:'QA Author',text:narrative('Team note')},ns={...nf,role:'Hiring manager',author:'QA Author revised',text:narrative('Revised team note')};await record('notes',nf,ns);
 const outf={title:'QA outage',status:'Active',owner:'QA Owner',started:'2026-12-30T11:20:35',summary:narrative('Incident summary')},outs={...outf,title:'QA outage revised',status:'Recovery',owner:'QA Owner revised',started:'2026-12-30T12:30:45',summary:narrative('Revised incident summary')};await record('incident',outf,outs);
 for(const page of ['Requisitions','Pipeline','Interviews','Documents','Feedback','Team notes','Archive']){
  await nav(page);const l=p.locator('#search');await l.waitFor();await click(l);await p.keyboard.type('QA');assert.equal(await l.inputValue(),'QA',page+' keyboard search rerender');assert(await l.evaluate(e=>document.activeElement===e),page+' search loses focus');await l.fill('');assert.equal(await l.inputValue(),'');typed++;textKeys.add('search:'+page);
 }
 await nav('Settings');const stages='Sourcing\nScreen\nHiring manager\nInterview\nDecision\nHandoff\nQA custom\nClosed';await type(p.locator('#stagesEdit'),stages,'Settings','stagesEdit');await click(action('saveStages'));await waitFor(p,()=>localStore.settings?.stages.includes('QA custom'));assert.equal(await p.locator('#stagesEdit').inputValue(),stages);roundtrips++;
 await click(action('logout'));await p.locator('#loginform').waitFor();await p.locator('[name=password]').fill(pass);await click(p.locator('[name=action][value=unlock]'));await p.locator('nav').waitFor();
 for(const [kind,v] of finalMap)await stored(v.id,v.values,'encrypted reload '+kind);
 // Standalone panelist feedback textboxes (no login).
 await click(action('logout'));await p.locator('#loginform').waitFor();
 const request={format:'taotab-feedback-request/1',interviewId:'qa-interview',candidateId:'qa-candidate',interviewer:'QA Panelist',interviewTitle:'Synthetic loop',reqTitle:'Synthetic req',candidateLabel:'Synthetic candidate',focus:'Quality',competencies:['Quality','Ownership']};
 await p.locator('#requestFile').setInputFiles({name:'request.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(request))});await click(p.locator('#openRequest'));await p.locator('#responseForm').waitFor();
 const response=p.locator('#responseForm'),pt=narrative('Panelist evidence: the candidate explained the problem, identified the root cause and demonstrated a complete verification plan.');await type(response.locator('[name=focus]'),'QA panelist focus & <literal>','panelist','focus');await type(response.locator('[name=text]'),pt,'panelist','text');await response.locator('[name=recommendation]').selectOption('Yes');await response.locator('[name=score_0]').selectOption('4');await response.locator('[name=score_1]').selectOption('3');
 const panelFields={candidateRef:'QA-C-PANEL',recordRole:'Synthetic role',roleLevel:'L4',interviewStage:'Screen',roundNumber:'1',roundsTotal:'3',employeeId:'QA-E-PANEL',noticeDays:'0'};for(const [n,v] of Object.entries(panelFields))await type(response.locator('[name="'+n+'"]'),v,'panelist',n);for(const [n,v] of Object.entries({panelSeat:'EXT',exposure:'conversation',passDecision:'No Pass'})){await response.locator('[name="'+n+'"]').selectOption(v);selects++}assert.deepEqual((await response.locator(textish).evaluateAll(xs=>xs.map(e=>e.name))).sort(),['focus','text',...Object.keys(panelFields)].sort());
 const [d]=await Promise.all([p.waitForEvent('download'),click(response.locator('button[type=submit]'))]);const saved=JSON.parse(await fs.readFile(await d.path(),'utf8'));assert.equal(saved.text,pt);assert.equal(saved.focus,'QA panelist focus & <literal>');for(const [k,v] of Object.entries({...panelFields,panelSeat:'EXT',exposure:'conversation',passDecision:'No Pass'})){assert.equal(saved[k],v);roundtrips++;}roundtrips+=2;
 assert.deepEqual(errors,[]);assert.deepEqual(remote,[]);
 const result={width,height,touch,textboxesTyped:typed,uniqueTextSurfaceFields:textKeys.size,savedFieldRoundtrips:roundtrips,selects,validations,recordTypes:finalMap.size};totals.push(result);console.log('PASS',engine,JSON.stringify(result));
 }finally{await ctx.close();}
}
console.log(JSON.stringify({engine,totals}));}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1});
