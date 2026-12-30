const {clickNav}=require('./nav-helper.cjs');
/* Every visible information control, plus conditional editor/feedback surfaces.
   Run with BROWSER_ENGINE=chromium/firefox/webkit. Mobile cases use real touch events. */
const assert=require('node:assert/strict');
const {chromium,firefox,webkit}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const URL=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'../index.html'))).href;
const engine=process.env.BROWSER_ENGINE||'chromium';
const widths=[[1440,900,false,false],[390,844,true,true],[320,640,true,false]];
const pages=['Overview','Requisitions','Pipeline','Interviews','Hiring panels','Documents','Feedback','Team notes','Saved state','Recovery','Archive','Settings','Quick start'];
const editors={reqs:['Requisitions','req1'],candidates:['Pipeline','c1'],interviews:['Interviews','i1'],panelists:['Hiring panels','p1'],documents:['Documents','d1'],feedback:['Feedback','f1'],notes:['Team notes',null],incident:['Recovery','inc1']};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function waitFor(p,fn,arg){for(let i=0;i<250;i++){if(await p.evaluate(fn,arg))return;await sleep(30);}throw Error('Expected browser state not observed: '+String(fn).slice(0,130));}
(async()=>{const browser=await ({chromium,firefox,webkit}[engine]).launch(engine==='chromium'?{executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox','--disable-dev-shm-usage']}:{headless:true,timeout:60000});let totals={instances:0,keyboard:0,surfaces:0,viewports:[]};try{
for(const [width,height,touch,dark] of widths.filter(v=>!process.env.CONTROL_WIDTH||String(v[0])===process.env.CONTROL_WIDTH)){
 const ctx=await browser.newContext({viewport:{width,height},hasTouch:touch,acceptDownloads:true});const p=await ctx.newPage();p.setDefaultTimeout(8500);const errors=[],remote=[],topics=new Set(),keyboardTopics=new Set();p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});p.on('dialog',d=>d.accept());
 const detail=p.locator('#helpDialog');const click=async l=>touch?l.tap():l.click();
 const nav=async name=>{await clickNav(p,name);await waitFor(p,n=>page===n,name)};
 const action=(a,id)=>p.locator('[data-action="'+a+'"]'+(id===undefined?'':'[data-id="'+id+'"]')+':visible').first();
 const formValues=root=>root.locator('input,textarea,select').evaluateAll(xs=>xs.map(e=>[e.name||e.id,e.value,e.checked??null]));
 let instances=0,keyboard=0,surfaces=0;
 async function assertDialog(button,k,surface){
   await detail.waitFor({state:'visible'});assert.equal(await detail.evaluate(d=>d.open),true);
   const msg=await p.locator('#helpMessage').textContent();const expected=await p.evaluate(k=>HELP[k],k);assert(expected?.trim(),k);assert.equal(msg,expected);
   assert.match(await p.locator('#helpTitle').textContent(),/\S/);
   assert.equal(await button.getAttribute('aria-haspopup'),'dialog');
   const visible=await detail.evaluate(d=>{const q=d.querySelector('#helpMessage'),r=d.getBoundingClientRect(),t=q.getBoundingClientRect(),c=d.querySelector('#helpContent'),cr=c.getBoundingClientRect(),x=(t.left+t.right)/2,y=(Math.max(t.top,cr.top)+Math.min(t.bottom,cr.bottom))/2,top=document.elementFromPoint(x,y),footer=d.querySelector('#closeHelp').getBoundingClientRect();return {onscreen:r.left>=-1&&r.top>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1,textInView:t.left>=cr.left-1&&t.right<=cr.right+1&&Math.min(t.bottom,cr.bottom)>Math.max(t.top,cr.top),uncovered:!!top&&(top===q||q.contains(top)),textFit:q.scrollWidth<=q.clientWidth+1,footerVisible:footer.bottom<=r.bottom+1};});
   assert(Object.values(visible).every(Boolean),surface+' '+k+' '+JSON.stringify(visible));
   assert.equal(await p.evaluate(()=>document.activeElement?.id),'closeHelp');
 }
 async function audit(surface,root=p.locator('#app'),inEditor=false){
   const list=root.locator('button[data-help]:visible');const count=await list.count();assert(count>0,surface+' has no visible help controls');
   for(let i=0;i<count;i++){
    const button=list.nth(i),k=await button.getAttribute('data-help');assert(k);
    assert.equal(await button.getAttribute('type'),'button');if(await button.evaluate(b=>b.classList.contains('help-trigger'))){const dims=await button.evaluate(b=>{const r=b.getBoundingClientRect(),s=b.firstElementChild.getBoundingClientRect();return [r.width,r.height,s.width,s.height]});assert(dims[0]>=24&&dims[1]>=24&&dims[2]<=18.5&&dims[3]<=18.5,'icon or tap target size '+dims);}assert(!(await button.evaluate(b=>!!b.closest('label'))),surface+' '+k+' nested in a label');
    const before=await formValues(root);
    await click(button);await assertDialog(button,k,surface);
    if(inEditor)assert(await p.locator('#modal').evaluate(d=>d.open),'editor closed by help');
    await click(p.locator('#closeHelp'));await detail.waitFor({state:'hidden'});
    await waitFor(p,()=>!helpDialog.open&&helpInvoker===null);
    assert.deepEqual(await formValues(root),before,surface+' '+k+' changed an input');
    if(inEditor)assert(await p.locator('#modal').evaluate(d=>d.open),'editor closed when dismissing help');
    if(!touch&&!keyboardTopics.has(k)){
      await button.focus();await p.keyboard.press('Enter');await assertDialog(button,k,surface+' keyboard');await p.keyboard.press('Escape');await detail.waitFor({state:'hidden'});
      await waitFor(p,()=>!helpDialog.open&&helpInvoker===null);
      assert(await button.evaluate(b=>document.activeElement===b),surface+' '+k+' focus not returned');
      assert.deepEqual(await formValues(root),before);if(inEditor)assert(await p.locator('#modal').evaluate(d=>d.open),'Escape closed the editor too');
      keyboardTopics.add(k);keyboard++;
    }
    topics.add(k);instances++;
   }
   surfaces++;
 }
 try{
  await p.goto(URL);if(dark)await click(action('theme'));
  await p.locator('[name=name]').fill('QA "Tester" – 李');await p.locator('[name=password]').fill('QA-only-passphrase-2026');await p.locator('[name=confirm]').fill('QA-only-passphrase-2026');
  await audit('start screen');
  // Help must not trigger the file input or toggle the checkbox (snapshots checked in audit).
  await click(p.locator('#demo'));await p.locator('nav').waitFor();
  await nav('Team notes');await click(action('new','notes'));await p.locator('#editor [name=reqId]').selectOption('req1');await p.locator('#editor [name=text]').fill('Synthetic note for control audit');await click(p.locator('#editor button[type=submit]'));await p.locator('#modal').waitFor({state:'hidden'});const noteId=await p.evaluate(()=>localStore.records.find(r=>r.kind==='notes'&&r.text==='Synthetic note for control audit').id);
  if(process.env.CONTROL_NOTE_ONLY){
    await click(action('edit',noteId));await audit('edit notes',p.locator('#modal'),true);await click(p.locator('#cancel'));assert.deepEqual(errors,[]);assert.deepEqual(remote,[]);totals.instances+=instances;totals.keyboard+=keyboard;totals.surfaces+=surfaces;totals.viewports.push({width,height,touch,dark,instances,keyboard,surfaces,distinctTopics:topics.size});console.log('PASS',engine,width+'x'+height,'note edit help, retained fields');continue;
  }
  for(const name of pages){await nav(name);await audit(name);}
  await nav('Requisitions');await click(action('reqDetail','req1'));await p.locator('main h1').filter({hasText:'Requisition detail'}).waitFor();await audit('requisition detail');
  for(const [kind,[page,id]] of Object.entries({...editors,notes:['Team notes',noteId]})){
    for(const mode of ['new','edit']){
      if(mode==='edit'&&!id)continue;
      await nav(page);
      if(mode==='edit'&&kind==='reqs'){await click(action('reqDetail',id));await click(action('edit',id));}
      else if(mode==='new')await click(action('new',kind));
      else await click(action('edit',id));
      await p.locator('#modal').waitFor({state:'visible'});
      if(kind==='reqs'||kind==='candidates')await click(p.locator('#editor details.wide > summary'));
      if(kind==='interviews'&&mode==='new')await p.locator('#editor [name=candidateId]').selectOption('c1');
      if(kind==='feedback'&&mode==='new')await p.locator('#editor [name=interviewId]').selectOption('i1');
      // Type into a free text field (where present) to check modal focus does not lose in-progress input.
      const first=p.locator('#editor input[type=text]:visible,#editor textarea:visible').first();if(await first.count())await first.fill('QA draft & <literal>');
      await audit(mode+' '+kind,p.locator('#modal'),true);await click(p.locator('#cancel'));await p.locator('#modal').waitFor({state:'hidden'});
    }
  }
  // Linked panelist request without any workspace login.
  await click(action('logout'));await p.locator('#loginform').waitFor();
  const request={format:'taotab-feedback-request/1',interviewId:'qa-interview',candidateId:'qa-candidate',interviewer:'QA Panelist',interviewTitle:'Synthetic interview',reqTitle:'Synthetic req',candidateLabel:'Synthetic candidate',focus:'Quality',competencies:['Quality','Ownership']};
  await p.locator('#requestFile').setInputFiles({name:'qa-request.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(request))});await click(p.locator('#openRequest'));await p.locator('#responseForm').waitFor();
  await audit('standalone panelist feedback');
  const allTopics=await p.evaluate(()=>Object.keys(HELP).sort());assert.deepEqual([...topics].sort(),allTopics,'Not every help definition was reachable.');
  assert.deepEqual(remote,[]);assert.deepEqual(errors,[]);
  totals.instances+=instances;totals.keyboard+=keyboard;totals.surfaces+=surfaces;totals.viewports.push({width,height,touch,dark,instances,keyboard,surfaces,distinctTopics:topics.size});
  console.log('PASS',engine,width+'x'+height,instances+' information controls',keyboard+' keyboard topics',surfaces+' surfaces',topics.size+' unique help topics');
 }finally{await ctx.close();}
}
console.log(JSON.stringify({engine,...totals}));}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1});
