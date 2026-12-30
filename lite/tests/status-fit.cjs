/* User-facing responsive acceptance: no fixed status, action or navigation text
   breaks across lines, clipped text, or body overflow on demo and live layouts.
   Dynamic names and narrative content may wrap. Tables keep their own scroll. */
const assert=require('node:assert/strict');
const {chromium,firefox,webkit}=require('playwright');
const {clickNav}=require('./nav-helper.cjs');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const engine=process.env.BROWSER_ENGINE||'chromium';
const url=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'../index.html'))).href;
const pages=['Overview','Requisitions','Pipeline','Interviews','Hiring panels','Documents','Feedback','Team notes','Saved state','Recovery','Archive','Settings','Quick start'];
async function audit(p,where){
 const result=await p.evaluate(()=>{
   const sel='.pill[data-tone],.incident,.topbar .small,button.primary:not(.link),button.secondary:not(.link),button.ghost:not(.link),.navgroup,.navlink';
   const issues=[];let count=0,choices=0;
   for(const el of document.querySelectorAll(sel)){
     const r=el.getBoundingClientRect(),style=getComputedStyle(el);if(!r.width||!r.height||style.visibility==='hidden')continue;count++;
     if(parseFloat(style.fontSize)<12)issues.push({type:'small font',text:el.innerText,size:style.fontSize});
     const walk=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);let node;
     while(node=walk.nextNode()){if(!node.textContent.trim())continue;const range=document.createRange();range.selectNodeContents(node);const rects=[...range.getClientRects()].filter(x=>x.width>0&&x.height>0);const lines=new Set(rects.map(x=>Math.round(x.y)));if(lines.size>1||rects.some(x=>x.left<r.left-1||x.right>r.right+1)){issues.push({text:node.textContent.trim(),type:lines.size>1?'wrap':'clip',width:Math.round(r.width),class:el.className});break}}
     // Table/pipeline contents may be off screen in their own scroll region;
     // all other fixed controls must remain inside the visible page horizontally.
     if(!el.closest('.tablewrap,.board')&&(r.left<-1||r.right>innerWidth+1))issues.push({text:el.innerText,type:'outside viewport',width:Math.round(r.width)});
   }
   for(const el of document.querySelectorAll('#tier,#status,select[name=status],select[name=tier],select[data-move]')){
     const r=el.getBoundingClientRect();if(!r.width||!r.height)continue;const st=getComputedStyle(el),canvas=document.createElement('canvas').getContext('2d');canvas.font=[st.fontWeight,st.fontSize,st.fontFamily].join(' ');const avail=r.width-parseFloat(st.paddingLeft)-parseFloat(st.paddingRight)-parseFloat(st.borderLeftWidth)-parseFloat(st.borderRightWidth);
     for(const opt of el.options){choices++;const needed=canvas.measureText(opt.text).width;if(needed>avail+3)issues.push({type:'select text too narrow',text:opt.text,width:r.width,avail,needed})}
   }
   return {issues,count,choices,body:document.documentElement.scrollWidth-innerWidth}
 });
 assert(result.body<=1,where+' body overflow '+result.body);assert.deepEqual(result.issues,[],where+' '+JSON.stringify(result.issues));return [result.count,result.choices]
}
(async()=>{const b=await ({chromium,firefox,webkit}[engine]).launch(engine==='chromium'?{executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox','--disable-dev-shm-usage']}:{headless:true,timeout:60000});try{
 for(const [w,h] of [[320,640],[390,844],[621,900],[768,1024],[1440,900]].filter(x=>!process.env.FIT_WIDTH||String(x[0])===process.env.FIT_WIDTH)){
 const ctx=await b.newContext({viewport:{width:w,height:h},hasTouch:w<=620});const p=await ctx.newPage(),errors=[],requests=[];p.setDefaultTimeout(20000);p.on('dialog',d=>d.accept());p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});let count=0,choices=0;const inspect=async name=>{const [a,b]=await audit(p,w+' '+name);count+=a;choices+=b};
 await p.goto(url);await inspect('login');await p.locator('#demo').click();await p.locator('nav').waitFor();
 // Enrich only the fictional demo to cover less common status and category lengths.
 await p.evaluate(async()=>{const t=new Date().toISOString(),copy=(id,patch)=>({...localStore.records.find(r=>r.id===id),...patch,updated:t});const rows=[
  copy('req1',{id:'fit-req4',title:'QA long technical requisition title that should wrap as needed',atsId:'FIT4',tier:'P3',status:'Filled'}),
  copy('req2',{id:'fit-req5',title:'QA closed requisition',atsId:'FIT5',tier:'P2',status:'Closed'}),
  copy('c1',{id:'fit-candidate1',name:'QA candidate with a longer name than usual',status:'On hold'}),
  copy('c2',{id:'fit-candidate2',name:'QA candidate withdrawn',status:'Withdrawn'}),
  copy('c3',{id:'fit-candidate3',name:'QA candidate rejected',status:'Rejected'}),
  copy('c4',{id:'fit-candidate4',name:'QA candidate handoff',status:'Handoff'}),
  copy('i1',{id:'fit-interview1',status:'Completed',roundOutcome:'No Pass',title:'QA interview complete'}),
  copy('i1',{id:'fit-interview2',status:'Reschedule',roundOutcome:'Pending',title:'QA interview reschedule'}),
  copy('i1',{id:'fit-interview3',status:'Cancelled',title:'QA interview cancelled'}),
  copy('d1',{id:'fit-document',title:'QA long document title',category:'Interview guide'}),
  copy('f1',{id:'fit-feedback1',interviewId:'fit-interview1',recommendation:'Strong yes',passDecision:'No Pass',text:'QA evidence: documentation and reliability.'}),
  copy('f1',{id:'fit-feedback2',interviewId:'fit-interview2',recommendation:'Mixed',passDecision:'Pending'}),
  copy('f1',{id:'fit-feedback3',interviewId:'fit-interview3',recommendation:'Not assessed'}),
  {id:'fit-note1',kind:'notes',rev:1,updated:t,reqId:'req1',candidateId:'c1',role:'Hiring manager',author:'QA manager with a longer name',text:'Long narrative wraps normally.'},
  {id:'fit-note2',kind:'notes',rev:1,updated:t,reqId:'req1',role:'TA operations',author:'QA operations',text:'Archived note',archivedAt:t}
 ];localStore.records.push(...rows);localStore.records.find(r=>r.kind==='incident').status='Recovery';await refresh()});
 const before=await p.evaluate(()=>JSON.stringify(localStore.records));
 for(const theme of ['light','dark']){if(theme==='dark')await p.locator('[data-action=theme]').first().click();for(const name of pages){await clickNav(p,name);await inspect(theme+' '+name)}
  await clickNav(p,'Recovery');for(const detail of await p.locator('main .page details').filter({has:p.locator('.reconrow')}).all()){if(!await detail.evaluate(e=>e.open))await detail.locator('summary').click()}await inspect(theme+' expanded reconciliation');
  await clickNav(p,'Overview');for(let i=0;i<5;i++){const button=p.locator('nav .navgroup').nth(i);if(await button.getAttribute('aria-expanded')==='false')await button.click();await inspect(theme+' menu '+i)}
  await clickNav(p,'Requisitions');await p.locator('[data-action=reqDetail][data-id=req1]').click();await inspect(theme+' req detail');
  await clickNav(p,'Interviews');await p.locator('[data-action=edit][data-id=i1]').click();await inspect(theme+' interview editor');await p.locator('#cancel').click();await p.locator('#modal').waitFor({state:'hidden'});
  await clickNav(p,'Pipeline');await p.locator('[data-action=edit][data-id=c1]').click();await inspect(theme+' candidate editor');await p.locator('#cancel').click();await p.locator('#modal').waitFor({state:'hidden'});
 }
 assert.equal(await p.evaluate(()=>JSON.stringify(localStore.records)),before,'UI inspection mutated records');
 // All top status lengths, including actual live browser autosave and file-only.
 await clickNav(p,'Overview');await p.evaluate(async()=>{localStore.records.find(r=>r.kind==='incident').status='Active';await refresh()});await inspect('outage active');await p.evaluate(async()=>{localStore.records.find(r=>r.kind==='incident').status='Resolved';await refresh()});await inspect('standby');
 await p.locator('[data-action=logout]').click();await p.locator('#loginform').waitFor();
 const pass='QA-status-fit-2026';await p.locator('[name=password]').fill(pass);await p.locator('[name=confirm]').fill(pass);await p.locator('button[value=new]').click();await p.locator('nav').waitFor();await inspect('live browser autosave');await clickNav(p,'Saved state');await p.locator('[data-action=enableFileOnly]').click();await p.waitForFunction(()=>fileOnly);await inspect('live file-only');assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
 console.log('PASS',engine,w+'×'+h,count+' fixed-control checks',choices+' status/priority/stage option fit checks; light/dark, demo/live, no wrapping or clipped labels');await ctx.close()
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})
