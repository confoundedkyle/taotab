/* Evidence rating explanations on feedback cards, requisition details,
   local editor and the standalone panelist form. Verify touch + keyboard,
   no changes to data, article href and explicit new-tab navigation. */
const assert=require('node:assert/strict');
const {chromium,firefox,webkit}=require('playwright');
const {clickNav}=require('./nav-helper.cjs');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const engine=process.env.BROWSER_ENGINE||'chromium';
const url=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'../index.html'))).href;
const article='https://taomaxxing.substack.com/p/the-way-of-knowing';
(async()=>{const b=await ({chromium,firefox,webkit}[engine]).launch(engine==='chromium'?{executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox','--disable-dev-shm-usage']}:{headless:true,timeout:60000});try{
for(const [w,h] of [[1440,900],[390,844],[320,640]].filter(x=>!process.env.RATING_WIDTH||String(x[0])===process.env.RATING_WIDTH)){
 const ctx=await b.newContext({viewport:{width:w,height:h},hasTouch:w<=620});const p=await ctx.newPage();p.setDefaultTimeout(15000);const errors=[],remote=[];p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});p.on('dialog',d=>d.accept());
 const dlg=p.locator('#helpDialog'),current=p.locator('#helpRatingCurrent'),body=p.locator('#helpMessage'),link=p.locator('#helpRatingDeepDive a'),close=p.locator('#closeHelp');
 const click=async b=>w<=620?b.tap():b.click();
 async function explain(btn,label,keyboard=false){
  if(keyboard){await btn.focus();await p.keyboard.press('Enter')}else await click(btn);
  await dlg.waitFor({state:'visible'});assert.equal(await current.innerText(),'Current: '+label);
  const msg=await body.innerText();assert.deepEqual(msg.split('\n').slice(0,4),['1 · Strong No','2 · No','3 · Yes','4 · Strong Yes']);for(const entry of ['No Pass','Pass','actual round outcome','At least 90 characters'])assert(msg.includes(entry),'missing '+entry);
  assert(await link.isVisible());assert.equal(await link.getAttribute('href'),article);assert.equal(await link.getAttribute('target'),'_blank');assert.match(await link.getAttribute('rel'),/noopener/);
  assert(await dlg.evaluate(d=>{const r=d.getBoundingClientRect(),c=d.querySelector('#helpContent'),cr=c.getBoundingClientRect(),footer=d.querySelector('#closeHelp').getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1&&c.scrollWidth<=c.clientWidth+1&&footer.bottom<=r.bottom+1&&cr.top>=r.top&&cr.bottom<=footer.top&&c.scrollTop===0}),'rating explanation or close clipped');const examples=dlg.locator('.help-example');assert.equal(await examples.count(),4);for(const [i,title] of ['1 · Strong No','2 · No','3 · Yes','4 · Strong Yes'].entries()){assert.equal(await examples.nth(i).locator('strong').innerText(),title);assert((await examples.nth(i).locator('p').innerText()).length>=90);}await examples.last().scrollIntoViewIfNeeded();assert(await examples.last().evaluate(e=>{const r=e.getBoundingClientRect(),c=e.closest('#helpContent').getBoundingClientRect();return r.bottom<=c.bottom+1&&r.top>=c.top-1}),'last example inaccessible');
  assert.equal(await p.evaluate(()=>document.activeElement.id),'closeHelp');
 }
 async function dismiss(btn,keyboard=false){if(keyboard)await p.keyboard.press('Escape');else await click(close);await dlg.waitFor({state:'hidden'});await p.waitForFunction(()=>helpInvoker===null);assert(await btn.evaluate(el=>el===document.activeElement),'focus not restored')}
 await p.goto(url);await p.locator('#demo').click();await p.locator('nav').waitFor();await clickNav(p,'Feedback');const button=p.locator('.rating-trigger').first();
 const before=await p.evaluate(()=>JSON.stringify(localStore.records));
 for(const theme of ['light','dark']){
   if(theme==='dark')await p.locator('[data-action=theme]').click();await explain(button,'3/4 · Yes',w>620);
   // Explicit click opens the precise article in a new tab; intercept only this
   // test navigation, so no candidate data leaves the local application.
   if(theme==='light'){
    let opened=0;await ctx.route(article,async route=>{opened++;await route.fulfill({status:200,contentType:'text/html',body:'<title>Article link test</title><p>Article URL reached</p>'})});
    const [popup]=await Promise.all([ctx.waitForEvent('page'),link.click()]);await popup.waitForURL(article);assert.equal(await popup.title(),'Article link test');assert.equal(opened,1);await popup.close();await ctx.unroute(article);
   }
   await dismiss(button,w>620);assert.equal(await p.evaluate(()=>JSON.stringify(localStore.records)),before);
   // A normal information button must not inherit a prior rating or URL.
   const other=p.locator('main h1 [data-help=feedback]');await click(other);await dlg.waitFor();assert(!(await link.isVisible()));assert(!(await current.isVisible()));await dismiss(other);
 }
 await p.locator('[data-action=edit][data-id=f1]').click();const editor=p.locator('#editor'),select=editor.locator('[name=recommendation]'),hint=editor.locator('[data-help=rating]');
 for(const [v,shown] of [['Strong no','1/4 · Strong No'],['No','2/4 · No'],['Yes','3/4 · Yes'],['Strong yes','4/4 · Strong Yes'],['Mixed','Mixed (legacy / not analysis-ready)'],['Not assessed','Not assessed']]){
   await select.selectOption(v);assert.equal(await editor.locator('[name=passDecision]').inputValue(),'Pass','existing panelist recommendation was overwritten');await explain(hint,shown);await dismiss(hint);assert.equal(await select.inputValue(),v);assert(await p.locator('#modal').evaluate(d=>d.open));
 }
 await p.locator('#cancel').click();await p.waitForFunction(()=>!document.querySelector('#modal').open);assert.equal(await p.evaluate(()=>JSON.stringify(localStore.records)),before);await p.locator('[data-action=new][data-id=feedback]').click();const fresh=p.locator('#editor'),freshRating=fresh.locator('[name=recommendation]'),freshDecision=fresh.locator('[name=passDecision]');assert.equal(await freshDecision.inputValue(),'');for(const [v,call] of [['Strong no','No Pass'],['No','No Pass'],['Yes','Pass'],['Strong yes','Pass'],['Not assessed',''],['Mixed','']]){await freshRating.selectOption(v);assert.equal(await freshDecision.inputValue(),call);if(call)assert.match(await fresh.locator('#decisionHint').innerText(),/Suggested from the rating/)}await freshRating.selectOption('Strong yes');await freshDecision.selectOption('No Pass');await freshRating.selectOption('Yes');assert.equal(await freshDecision.inputValue(),'No Pass','manual override lost');await p.locator('#cancel').click();await p.waitForFunction(()=>!document.querySelector('#modal').open);assert.equal(await p.evaluate(()=>JSON.stringify(localStore.records)),before,'draft changed stored data');
 await clickNav(p,'Requisitions');await p.locator('[data-action=reqDetail][data-id=req1]').click();const reqRating=p.locator('.rating-trigger').first();await explain(reqRating,'3/4 · Yes');await dismiss(reqRating);
 await p.locator('[data-action=logout]').click();await p.locator('#loginform').waitFor();
 const request={format:'taotab-feedback-request/1',interviewId:'synthetic-interview',candidateId:'synthetic-candidate',interviewer:'QA Panelist',interviewTitle:'Synthetic loop',reqTitle:'Synthetic role',candidateLabel:'Synthetic candidate',focus:'Ownership',competencies:['Ownership']};
 await p.locator('#requestFile').setInputFiles({name:'synthetic.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(request))});await p.locator('#openRequest').click();
 assert.match(await p.locator('.panel-guidance').innerText(),/Required: 90 characters/);assert.equal(await p.locator('.panel-guidance a').getAttribute('href'),article);const form=p.locator('#responseForm'),rating=form.locator('[name=recommendation]');const panelDecision=form.locator('[name=passDecision]');assert.equal(await panelDecision.inputValue(),'');for(const [v,call] of [['Strong no','No Pass'],['No','No Pass'],['Yes','Pass'],['Strong yes','Pass'],['Not assessed',''],['Mixed','']]){await rating.selectOption(v);assert.equal(await panelDecision.inputValue(),call);if(call)assert.match(await form.locator('#decisionHint').innerText(),/Suggested from the rating/)}await rating.selectOption('Strong yes');await panelDecision.selectOption('No Pass');await rating.selectOption('No');await rating.selectOption('Strong yes');assert.equal(await panelDecision.inputValue(),'No Pass','panelist override lost');const panelHint=form.locator('[data-help=rating]');await explain(panelHint,'4/4 · Strong Yes');await dismiss(panelHint);assert.equal(await rating.inputValue(),'Strong yes');
 assert.deepEqual(errors,[]);assert.deepEqual(remote,[]);console.log('PASS',engine,w+'×'+h,'card, detail, editor, panelist, 1–4 + legacy, article navigation, keyboard/touch, both themes, no record mutation');await ctx.close()
}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
