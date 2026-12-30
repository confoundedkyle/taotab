/* Open the labeled group the same way a recruiter does, then select a page. */
async function clickNav(p,name){
  const target=p.locator('nav [data-action=nav][data-id='+JSON.stringify(name)+']');
  if(!await target.isVisible()){
    const id=await target.evaluate(el=>el.closest('.navlinks')?.id);
    if(!id)throw Error('Navigation page not found: '+name);
    await p.locator('nav [aria-controls='+JSON.stringify(id)+']').click();
  }
  await target.click();
  await p.waitForFunction(v=>page===v,name);
}
module.exports={clickNav};
