const { chromium, webkit, devices } = require('playwright');
const assert=require('node:assert/strict');
const proMaxOnly=process.env.FLEET_WEBKIT==='1';
const profiles=proMaxOnly?[
 ['14/15 Pro Max Safari',430,932],['16+ Pro Max Safari',440,956],['Pro Max compact Safari viewport',430,780],['Display Zoom portrait viewport',390,780]
]:[
 ['SE 1 / compact',320,568],['SE 2/3 / 6–8',375,667],
 ['mini / X / XS',375,812],['XR / 11',414,896],
 ['12 / 13 / 14',390,844],['14 Pro / 15',393,852],
 ['14/15 Pro Max',430,932],['16+ Pro Max',440,956],['Pro Max compact viewport',430,780]
];
(async()=>{
 const browser=await (proMaxOnly?webkit:chromium).launch({headless:true});
 const click=async(page,a,scope='#app')=>{const locator=page.locator(scope+' [data-action="'+a+'"]:visible').first();if(scope==='#modal'&&!(await locator.count())){const nav=page.locator('.fleet-page-nav:visible');if(await nav.count()){for(let n=0;n<150&&!(await locator.count());n++){let next=nav.locator('button').last();if(await next.isDisabled())break;await next.click();}}}await locator.click({timeout:5000});await page.waitForTimeout(120)};
 const inspect=async(page,label,modal=false)=>{
   const d=await page.evaluate((modal)=>{
    const e=document.querySelector(modal?'#modal>.panel':'#app');
    if(!e)return {missing:true};
    const rect=e.getBoundingClientRect(),cs=getComputedStyle(e),vp=visualViewport;
    const overflow=e.scrollWidth-e.clientWidth;
    const scroller=modal?e.querySelector('.profile-scroll')||e:e;
    const controls=[...e.querySelectorAll('button:not(.cell):not([disabled]),input:not([type=hidden]),select')].filter(x=>x.getClientRects().length&&getComputedStyle(x).visibility!=='hidden');
    const outside=controls.filter(x=>{const r=x.getBoundingClientRect();return r.width>0&&(r.left<rect.left-2||r.right>rect.right+2)}).map(x=>x.textContent.trim().slice(0,40));
    return {overflow,scroll:scroller.scrollHeight-scroller.clientHeight,outside,rect:{left:rect.left,right:rect.right,top:rect.top,bottom:rect.bottom},zoom:cs.zoom,height:vp.height,width:vp.width,visibility:cs.visibility,rotate:getComputedStyle(document.querySelector('#rotate-device')).display};
   },modal);
   assert(!d.missing,label+' missing');
   assert(d.visibility==='visible'&&d.rotate==='none',label+' hidden: '+JSON.stringify(d));
   assert(d.overflow<=3&&d.outside.length===0,label+' horizontal overflow: '+JSON.stringify(d));
   assert(d.rect.left>=-2&&d.rect.right<=d.width+2&&d.rect.top>=-2&&d.rect.bottom<=d.height+2,label+' viewport: '+JSON.stringify(d));
   assert(d.zoom==='1'||d.zoom==='normal',label+' zoom '+d.zoom);if(modal){assert(d.scroll<=3,label+' modal scroll '+JSON.stringify(d));assert(await page.locator('#modal>.panel').evaluate(e=>e.scrollHeight<=e.clientHeight+3),label+' panel scroll');}
 };
 for(const [name,w,h] of profiles){
 for(const landscape of [false,true]){
 const width=landscape?h:w,height=landscape?w:h;
 const context=await browser.newContext({...devices['iPhone 13'],viewport:{width,height},screen:{width,height},isMobile:true,hasTouch:true,deviceScaleFactor:proMaxOnly?3:2});
 const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 // Test only the responsive UI; the external Supabase production API has a separate workflow.
 await page.route('**/api/**',route=>route.fulfill({json:{ok:true,version:'2.4.0',profiles:true,players:[],waiting:0}}));
 await page.route('**/functions/v1/naval-game',route=>route.fulfill({json:{ok:true,version:'2.4.0',profiles:true,players:[],waiting:0}}));
 await page.goto('http://127.0.0.1:8080/index.html');await page.locator('#fleet-splash').waitFor({state:'hidden',timeout:7000});
 if(proMaxOnly){await page.evaluate(landscape=>{const s=document.documentElement.style;s.setProperty('--fleet-safe-top',landscape?'0px':'59px');s.setProperty('--fleet-safe-bottom',landscape?'21px':'34px');s.setProperty('--fleet-safe-left',landscape?'59px':'0px');s.setProperty('--fleet-safe-right',landscape?'59px':'0px');window.dispatchEvent(new Event('resize'));},landscape);await page.waitForTimeout(150);}
 const tag=name+' '+(landscape?'landscape':'portrait');
 if(!landscape){assert(await page.locator('#rotate-device').isVisible(),tag+' rotation prompt');assert(await page.locator('.wrap').evaluate(e=>e.inert),tag+' blocked portrait');assert(await page.locator('#modal').evaluate(e=>e.inert),tag+' blocked portrait modal');console.log('PASS',tag,'rotation gate');await context.close();continue;}
 await inspect(page,tag+' home');
 const checkHomeTracks=async(label)=>{const boxes=await page.locator('#app').evaluate(e=>{
  const r=q=>{const x=e.querySelector(q).getBoundingClientRect();return {top:x.top,bottom:x.bottom,height:x.height,left:x.left,right:x.right}};
  return {cover:r('.fleet-cover'),top:r('.fleet-cover-top'),title:r('.fleet-cover-copy h2'),identity:r('.home-identity'),rank:r('.home-rank'),score:r('.home-score'),modes:[...e.querySelectorAll('.modegrid>.mode')].map(m=>{const b=m.getBoundingClientRect(),t=m.querySelector('b').getBoundingClientRect();return {height:b.height,inside:t.top>=b.top-1&&t.bottom<=b.bottom+1}})};
 });assert(boxes.top.bottom<=boxes.title.top+1&&boxes.title.bottom<=boxes.cover.bottom+1,label+' cover collision '+JSON.stringify(boxes));assert(boxes.rank.bottom<=boxes.score.top+1,label+' rank/score collision '+JSON.stringify(boxes));assert(boxes.modes.every(m=>m.height>=35&&m.inside),label+' mode title clipped '+JSON.stringify(boxes));};
 await checkHomeTracks(tag);
 if(width>=780&&height>=375){await page.setViewportSize({width,height:280});await page.waitForTimeout(250);await checkHomeTracks(tag+' short Safari');await page.setViewportSize({width,height});await page.waitForTimeout(250);}
 assert(await page.locator('#app').evaluate(e=>e.scrollHeight<=e.clientHeight+2),tag+' home scroll');
 assert(await page.locator('#header-profile').isVisible(),tag+' avatar');
 if(!landscape){const metrics=await page.locator('#app').evaluate(e=>{const w=e.closest('.wrap'),r=e.getBoundingClientRect(),d=e.querySelector('.home-links').getBoundingClientRect();const tops=[...e.querySelectorAll('.mode .symbol')].map(x=>x.getBoundingClientRect().top);return {iconDelta:Math.max(...tops)-Math.min(...tops),dockGap:r.bottom-d.bottom,wrapGap:w.getBoundingClientRect().bottom-r.bottom-parseFloat(getComputedStyle(w).paddingBottom)}});assert(metrics.iconDelta<=3,tag+' icon alignment '+JSON.stringify(metrics));assert(metrics.dockGap<=5&&metrics.wrapGap<=5,tag+' unused home space '+JSON.stringify(metrics));const hero=await page.locator('.premium-hero').evaluate(e=>{let p=getComputedStyle(e,'::before');return {mask:p.webkitMaskImage||p.maskImage,position:p.position,background:p.backgroundImage.includes('data:image')}});assert(hero.mask.includes('gradient')&&hero.position==='absolute'&&hero.background,tag+' hero fade missing');}
 assert(await page.locator('.home-identity').isVisible(),tag+' career card');
 const scoreLayout=await page.locator('.home-score').evaluate(e=>[...e.children].map(c=>{const box=c.getBoundingClientRect(),label=c.querySelector('small'),r=document.createRange();r.selectNodeContents(label);return {label:label.textContent,inside:[...r.getClientRects()].every(b=>b.left>=box.left-1&&b.right<=box.right+1&&b.top>=box.top-1&&b.bottom<=box.bottom+1)}}));
 assert.equal(scoreLayout.length,3,tag+' three statistics');
 assert(scoreLayout.every(x=>x.inside),tag+' statistics labels overlap: '+JSON.stringify(scoreLayout));
 assert(await page.locator('.home-resources').isVisible(),tag+' resources');
 assert(await page.locator('.modegrid>.mode').count()===3,tag+' mode tiles');
 assert(await page.locator('#app').evaluate(e=>{const r=e.getBoundingClientRect();return [...e.querySelectorAll('.modegrid>.mode,.home-shortcut,.resource-item')].every(x=>{let a=x.getBoundingClientRect();return a.top>=r.top-1&&a.bottom<=r.bottom+1&&a.width>20&&a.height>20})}),tag+' clipped controls');
 await click(page,'profile-open','header');await inspect(page,tag+' login',true);
 await click(page,'profile-show-register','#modal');await inspect(page,tag+' register',true);
 await click(page,'profile-show-login','#modal');await click(page,'hq-recover','#modal');await inspect(page,tag+' recover',true);
 await click(page,'close','#modal');await page.evaluate(()=>localStorage.setItem('naval-profile-supabase-v1',JSON.stringify({token:'fixture',passwordSet:true,profile:{id:'0000aaaa',nick:'TestFleet',rating:0,totalScore:0,wins:0,losses:0}})));await click(page,'online');await inspect(page,tag+' online lobby',true);await click(page,'close','#modal');await page.evaluate(()=>localStorage.removeItem('naval-profile-supabase-v1'));await click(page,'hq-open');await inspect(page,tag+' HQ',true);
 for(const tab of ['career','missions','achievements','friends','history','settings']){await click(page,'hq-'+tab,'#modal');await inspect(page,tag+' HQ '+tab,true);}
 await click(page,'close','#modal');await click(page,'profile-top');await inspect(page,tag+' leaderboard',true);await click(page,'close','#modal');
 await click(page,'bot');await inspect(page,tag+' campaign',true);await click(page,'camp-shop','#modal');await inspect(page,tag+' shop',true);await click(page,'camp-open','#modal');await click(page,'close','#modal');
 await click(page,'home-more');await inspect(page,tag+' more',true);if(landscape)assert(await page.locator('#modal>.panel').evaluate(e=>e.scrollHeight<=e.clientHeight+2),tag+' more scroll');await click(page,'camp-free','#modal');await inspect(page,tag+' country',true);await click(page,'normal','#modal');await inspect(page,tag+' setup');{assert(await page.locator('#app').evaluate(e=>e.scrollHeight<=e.clientHeight+2),tag+' setup scroll');assert(await page.locator('#app').evaluate(e=>{const a=e.getBoundingClientRect(),g=e.querySelector('.grid').getBoundingClientRect(),b=e.querySelector('[data-action=ready]').getBoundingClientRect();return g.bottom<=a.bottom+1&&b.bottom<=a.bottom+1&&g.height>=100}),tag+' setup field or ready clipped');if(!landscape)assert(await page.locator('header').isHidden(),tag+' redundant header');}
 await click(page,'random');await click(page,'ready');await inspect(page,tag+' battle');assert(await page.locator('#app').evaluate(e=>{let r=e.getBoundingClientRect();return [...e.querySelectorAll('.grid')].filter(g=>g.getClientRects().length).every(g=>{let b=g.getBoundingClientRect();return b.top>=r.top-1&&b.bottom<=r.bottom+1&&b.height>=100})&&[...e.querySelectorAll('.tabs button,.stats,.battle-actions>.btn,.spaced>.btn')].filter(x=>x.getClientRects().length).every(x=>{let b=x.getBoundingClientRect();return b.top>=r.top-1&&b.bottom<=r.bottom+1})}),tag+' battle clipped');
 const boards=await page.locator('.screen-battle .boardpanel:visible').count();
 assert.equal(boards,landscape?2:1,tag+' boards');
 if(!landscape){await page.locator('[data-view="own"]').click();await inspect(page,tag+' own board');assert(await page.locator('#app').evaluate(e=>e.scrollHeight<=e.clientHeight+2),tag+' own board scroll');}
 if(landscape){await page.setViewportSize({width:height,height:width});await page.waitForTimeout(180);assert(await page.locator('#rotate-device').isVisible(),tag+' rotated back gate');await page.setViewportSize({width,height});await page.waitForTimeout(180);assert(await page.locator('#rotate-device').isHidden(),tag+' returned landscape');assert(await page.locator('.wrap').evaluate(e=>!e.inert),tag+' returned controls');assert(await page.locator('.screen-battle').count()===1,tag+' battle preserved');}
 assert.equal(errors.length,0,tag+' JavaScript errors: '+errors.join('; '));
 console.log('PASS',tag);await context.close();
 }}
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});