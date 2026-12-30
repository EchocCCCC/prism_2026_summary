'use strict';
// From the repository root with playwright and sharp on NODE_PATH:
// node web/islands/verify.cjs out/voyage.html [out/ten/voyage.html]
// SHEETS=1 skips timed journeys. MOTION_ONLY=1 skips screenshots.
const fs=require('node:fs'), path=require('node:path'), {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'), {chromium}=require('playwright'), sharp=require('sharp');
const repo=path.resolve(__dirname,'../..'), out=path.join(repo,'.qa','islands');
const files=(process.argv.length>2?process.argv.slice(2):['out/voyage.html']).map(f=>path.resolve(f));
// Keep this oracle independent of the route table supplied by the reader.
const deskSpots=['habit','compass','clock'];
const islands=[
 ['启航港',['first','ports']],['时光岛',deskSpots],['度假岛',['rest']],
 ['灯塔岛',['peak','people','record']],['灵感岛',['topics','words','company']],
 ['回信港',['voice','letter']],['宝藏岛',['medal']]
];
const order=['cover',...islands.flatMap(([,ids])=>ids)];
const islandOf=id=>islands.find(([,ids])=>ids.includes(id));
const railFor=id=>deskSpots.includes(id)
 ? {set:'#long-desk',track:'.desk-track'}
 : {set:'#island-set',track:'.island-track'};
const views={desktop:{width:1366,height:820},mobile:{width:390,height:844}};
const report={errors:[],warnings:[],sets:{},trips:[],checks:[]};
const clean=e=>String(e.message||e).replace(/data:[^ ]{200,}/g,'[data]').slice(0,450);
function problem(where,e){const msg=where+' '+clean(e);report.errors.push(msg);console.error(msg)}
const flag=name=>process.env[name]==='1';
const waitIdle=async(page,id)=>{
 await page.waitForFunction(id=>document.body.dataset.page===id&&!document.body.hasAttribute('data-sailing'),id);
 await page.evaluate(async()=>{
   await document.fonts.ready;
   await Promise.all([...document.images].filter(i=>i.src&&i.loading!=='lazy').map(i=>i.decode()));
   await new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)));
 });
};
async function open(browser,file,preset,motion,short=false){
 const p=await browser.newPage({viewport:views[preset],deviceScaleFactor:1,offline:true,
   hasTouch:preset==='mobile',reducedMotion:motion?'no-preference':'reduce'});
 p.setDefaultTimeout(5500);
 p.on('pageerror',e=>problem(preset+' JS',e));
 p.on('request',r=>{if(/^(?:https?|wss?):/i.test(r.url()))problem(preset,'network '+new URL(r.url()).origin)});
 p.on('websocket',()=>problem(preset,'WebSocket'));
 p.on('crash',()=>problem(preset,'browser crashed'));
 p.on('console',m=>{if(m.type()==='error')problem(preset+' console',m.text())});
 await p.goto(pathToFileURL(file).href+'#cover');
 await p.evaluate(()=>window.voyage.ready);
 await p.waitForSelector('#opening',{state:'detached'});
 await waitIdle(p,'cover');
 const meta=await p.evaluate(()=>({ids:pages.map(o=>o.id),count:P.total,dots:document.querySelectorAll('#foot .stop').length}));
 assert.equal(meta.dots,meta.ids.length,'chapter navigation');
 if(short){
   assert.equal(meta.count,10,'Second file should be the 10-message fixture');
   assert.deepEqual(meta.ids,order.filter(v=>meta.ids.includes(v)));
   for(const v of ['cover','first','ports','people','voice','letter','medal'])assert(meta.ids.includes(v),'Missing '+v);
 }else assert.deepEqual(meta.ids,order,'Expected a cover and 15 chapters');
 return {p,ids:meta.ids};
}
// All stops for this island must be readable and reachable without opening
// the full chart, even when individual chapters are omitted from a profile.
async function inspectSpots(page,id,ids){
 const [name,places]=islandOf(id)||['',[]];
 const errors=await page.evaluate(({id,name,expected,rail})=>{
   const visible=el=>el&&el.getClientRects().length&&el.checkVisibility({visibilityProperty:true,opacityProperty:true});
   const roots=[...document.querySelectorAll('#spots')].filter(visible);
   if(id==='cover')return roots.length?['Unexpected island navigation on cover']:[];
   if(roots.length!==1)return ['Expected one visible island navigation bar'];
   const bar=roots[0],label=bar.querySelector('.spot-island'),bad=[];
   const buttons=[...bar.querySelectorAll('button[data-go]')].filter(visible);
   const actual=buttons.map(b=>b.dataset.go);
   if(!visible(label)||!label.innerText.replace(/\s/g,'').includes(name))bad.push('Expected island '+name);
   if(actual.join()!==expected.join())bad.push('Spots '+actual+' should be '+expected);
   if(['habit','compass'].includes(id)&&bar.dataset.art!=='workday' || id==='clock'&&bar.dataset.art!==(afterHours?'work':'workday'))bad.push('Unexpected light '+id);
   if((name==='时光岛'||expected.length>1)&&!visible(document.querySelector(rail.set+' '+rail.track)))
     bad.push('Missing shared scenery at '+id);
   const outbound=document.querySelector('#outbound'),next=pages[pages.findIndex(p=>p.id===id)+1];
   const leaving=expected.at(-1)===id&&!!next;
   if(!!visible(outbound)!==leaving || leaving&&outbound.dataset.target!==next.id)bad.push('Wrong sailing destination '+id);
   const current=buttons.filter(b=>b.getAttribute('aria-current')==='page');
   if(current.length!==1||current[0].dataset.go!==id)bad.push('Wrong current spot '+id);
   const names=buttons.map(b=>b.innerText.trim());
   if(names.includes('')||new Set(names).size!==names.length)bad.push('Missing or duplicate spot labels');
   const controls=[...document.querySelectorAll('header button,#demo,#foot button,#chart-key')]
     .filter(el=>!bar.contains(el)&&visible(el));
   for(const el of [label,...buttons].filter(visible)){
     const a=el.getBoundingClientRect(),what=el.dataset.go||name;
     if(a.left<-1||a.top<-1||a.right>innerWidth+1||a.bottom>innerHeight+1)bad.push('Spot offscreen '+what);
     if(el!==label&&el.dataset.go!==id){
       const hit=document.elementFromPoint(a.x+a.width/2,a.y+a.height/2);
       if(!el.contains(hit)||el.disabled)bad.push('Spot blocked '+what);
     }
     for(const peer of controls){
       const b=peer.getBoundingClientRect();
       if(a.left<b.right-2&&b.left<a.right-2&&a.top<b.bottom-2&&b.top<a.bottom-2)
         bad.push('Spot '+what+' overlaps '+(peer.id||peer.className));
     }
   }
   return bad;
 },{id,name,expected:places.filter(spot=>ids.includes(spot)),rail:railFor(id)});
 assert.deepEqual(errors,[],errors.join('; '));
}
// Verify the rendered labels, not just the existence of the corresponding JSON.
function inspect(id){
 const main=document.querySelector('#stage'),bad=[],warn=[],compact=t=>String(t).replace(/\s+/g,'');
 const txt=compact(main.textContent),all=sel=>Array.from(main.querySelectorAll(sel));
 const check=(yes,what)=>{if(!yes)bad.push(what)};
 const str=x=>typeof x==='number'?x.toLocaleString('en-US'):String(x);
 const has=(...vals)=>vals.forEach(x=>{if(x!=null)check(txt.includes(compact(str(x))),'Missing '+str(x).slice(0,28))});
 const visible=el=>el&&el.getClientRects().length&&el.checkVisibility({visibilityProperty:true,opacityProperty:true});
 const need=(sel,count=1)=>check(all(sel).filter(visible).length===count,'Expected '+count+' visible '+sel);
 const series=(sel,source)=>{
   const labels=all(sel);
   check(labels.length===source.length&&labels.every((el,i)=>visible(el)&&compact(el.textContent)===str(source[i])),'Series mismatch '+sel);
 };
 check(document.body.dataset.page===id&&location.hash==='#'+id,'URL or page mismatch');
 check(!main.getAnimations({subtree:true}).some(a=>a.id==='data-entry'),'Instant navigation must show all data immediately');
 check(!/undefined|NaN|\[objectObject\]/.test(txt),'Missing value printed');
 check(!document.querySelector('dialog[open]'),'dialog open');
 check(document.querySelector('#foot .stop[aria-current=page]')===document.querySelectorAll('#foot .stop')[pages.findIndex(x=>x.id===id)],'Wrong active navigation dot');
 switch(id){
  case 'cover':{
    need('.cover-text [data-act=start] .enter-cap');need('.mount [data-act=ride]');has('开船');
    const cap=document.querySelector('#stage .enter-cap');
    if(cap.src!==art.enter||cap.naturalWidth<600)throw Error('Missing stitched Enter key');
    break;
  }
  case 'first':has(P.yearFirst,...Object.values(P.firstByPort||{}).filter(Boolean));need('.visits');if(P.met)has(P.met);break;
  case 'ports':need('.bars u',3);has(P.web,P.lark,P.desktop,P.total,P.days);break;
  case 'habit':need('.route svg .stroke',2);series('.route b',P.monthCounts.slice(0,Number(P.end.slice(5,7))));need('.route .consecutive');has(P.weeks,P.weekStart,P.weekEnd);if(P.peakWeekCount)has(P.peakWeekStart,P.peakWeekEnd);break;
  case 'compass':has('发消息的时间分布');series('.sticks b',P.weekdays);need('.sticks i',7);if(P.hourCounts?.length===24){series('.dial-series b',P.hourCounts);need('.dial-series i',24)}break;
  case 'clock':
    need('.mount .thread-u');has(P.avgFirst,P.avgLast,P.early.slice(0,10),P.early.slice(-5),P.late.slice(0,10),P.late.slice(-5));
    need('[data-clock-choice]',2);need('[data-clock-choice=early][aria-pressed=true]');
    check(!main.querySelector('.lamp,.play-cafe,[data-act=knock]'),'Obsolete night action');
    break;
  case 'rest':has(P.restDays,P.restMessages,...(P.holidayNames||[]),P.restPeak?.date,P.holidayPeak?.date);need('.island-total');break;
  case 'peak':has(P.peakCount,P.peakDay);if(P.burstCount>1)has(P.burstStart,P.burstCount);break;
  case 'people':if(P.milestone>1)has(P.milestone);has(P.busiestPeople);if(P.windowSeconds===600&&P.others>0)has(P.others,'这一时刻');break;
  case 'record':if(P.records?.length){
    need('.record-signal.beacon');need('.course [role=meter]',P.records.length);
    all('.course [role=meter]').forEach((m,i)=>{
     const r=P.records[i];check(+m.ariaValueNow===r.value&&+m.ariaValueMax===r.max,'Record mismatch '+i);
     has(r.value,r.max);if(r.gap)has('还差'+str(r.gap));
    });
   }break;
  case 'topics':{
    const topics=(P.webText?.topics||[]).slice(0,10);need('.harbour .polaris',topics.length);
    for(const [s,c] of topics)has(s,str(c)+'条');break;
  }
  case 'words':{
    const w=P.webText||{},top=w.phrases?.[0]??w.phrase??w.starter;
    has(top?.[0],w.characters);
    const ranks=(w.phrases??(w.phrase?[w.phrase]:[])).slice(0,3).map((_,i)=>'TOP '+(i+1));
    need('.saying-rank',ranks.length);
    const labels=all('.print .saying-rank,.other-phrases .saying-rank').map(el=>el.textContent).sort();
    check(labels.join()===ranks.join(),'Unexpected saying ranks');
    if(ranks.length){
      const first=all('.print .saying-rank')[0];
      check(first?.textContent==='TOP 1'&&first.getBoundingClientRect().bottom<=all('.stamp strong')[0].getBoundingClientRect().top,'TOP 1 overlaps the saying');
    }
    if(top){
      need('.stamp .quote-frequency');
      check(all('.stamp strong')[0]?.textContent===top[0],'Wrong featured phrase');
      check(compact(all('.stamp .quote-frequency')[0]?.textContent)===str(top[1])+'条消息','Count separated from featured phrase');
    }
    break;
  }
  case 'company':for(const kind of ['topics','phrases']){
    const entries=P.companyLanguage?.[kind]||[];
    need('.bottle[data-category="'+kind+'"]',entries.length);for(const [s,c] of entries)has(s,str(c)+'人');
   }break;
  case 'voice':need('[data-boost]',3);need('[data-act=voice-write]');has('想用全球旗舰模型','O 社、A 社、G 社、X 社',P.rsiFeedbackCount);break;
  case 'letter':need('.letter');if(P.webText?.letter)has(P.webText.letter.replaceAll('\\n',''));break;
  case 'medal':series('.log-totals b',[P.days,P.total,...(P.weeks>1?[P.weeks]:[])]);need('[data-act=save]');break;
 }
 const bounds=main.getBoundingClientRect(),walk=document.createTreeWalker(main,NodeFilter.SHOW_TEXT);
 const cap=main.scrollHeight+bounds.top;
 const fixed=Array.from(document.querySelectorAll('header button,#foot button,#chart-key,#spots button,#spots .spot-island')).filter(visible).map(el=>el.getBoundingClientRect());
 for(let t=walk.nextNode();t&&warn.length<10;t=walk.nextNode()){
  const el=t.parentElement;
  if(!t.data.trim()||el.closest('[aria-hidden=true],svg,.sr,.ks-prop,.thread-u')||!visible(el))continue;
  const range=document.createRange();range.selectNodeContents(t);
  for(const r of range.getClientRects()){
   if(!r.width||!r.height)continue;
   const where=el.className||el.localName;
   if(r.left<-2||r.right>innerWidth+2||r.top+main.scrollTop<bounds.top-2||r.bottom+main.scrollTop>cap+2)
     warn.push('Text outside scroll area '+where+' @'+Math.round(r.x)+','+Math.round(r.y));
   else if(fixed.some(box=>box.left<r.right-2&&box.right>r.left+2&&box.bottom>r.top+2&&box.top<r.bottom-2))
     warn.push('Check control overlap '+where+' @'+Math.round(r.x)+','+Math.round(r.y));
  }
 }
 if(main.scrollWidth>main.clientWidth+3)warn.push('Horizontal overflow '+(main.scrollWidth-main.clientWidth)+'px');
 return {bad,warn,scroll:Math.max(0,main.scrollHeight-main.clientHeight)};
}
async function checkSouvenirs(p,name){
 const actions=p.locator('#stage .actions button');
 const data=await actions.evaluateAll(nodes=>nodes.map(btn=>{
   const r=btn.getBoundingClientRect(),css=getComputedStyle(btn);
   return {w:r.width,h:r.height,y:r.top,wrapped:btn.scrollWidth>btn.clientWidth+1,
     style:[css.backgroundColor,css.color,css.fontSize,css.fontWeight,css.borderRadius],
     hits:btn.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))}
 }));
 assert.equal(data.length,2);
 const [a,b]=data;
 assert.deepEqual(a.style,b.style);
 assert.ok(Math.abs(a.w-b.w)<1&&a.h===b.h&&a.h>=44&&a.y===b.y,'Uneven souvenir actions');
 assert.ok(data.every(o=>o.hits&&!o.wrapped),'Clipped or inaccessible souvenir action');
 for(const [i,heading] of ['你的年度海报','年度纪念证书'].entries()){
   await actions.nth(i).click();
   try{
     await p.locator('dialog .poster').waitFor({state:'visible'});
     assert.equal(await p.locator('#subject').textContent(),heading);
     const result=await p.locator('dialog .poster').evaluate(async im=>{
       await im.decode();
       return [im.naturalWidth,im.naturalHeight,im.src===document.querySelector('dialog a[download]').href]
     });
     assert.deepEqual(result,[1200,1560,true],heading);
   }finally{await p.keyboard.press('Escape')}
 }
 report.checks.push(name+' souvenir actions and two 1200 × 1560 downloads');
}
async function checkDiscoveries(p,preset,ids){
 const openAt=async id=>{await p.evaluate(id=>window.go(id,true),id);await waitIdle(p,id)};
 const press=async selector=>{
   const button=p.locator(selector);
   if(preset==='mobile')await button.tap();else await button.click();
 };
 await openAt('record');
 const marks=()=>p.locator('.course [role=meter]').evaluateAll(list=>list.map(x=>[x.ariaValueNow,x.ariaValueMax]));
 const actual=await marks();
 await press('.record-signal.beacon');
 await p.waitForSelector('.record-signal.lit');
 assert.deepEqual(await marks(),actual);
 const pins=['first','habit','clock','rest','peak'].filter(id=>ids.includes(id));
 for(const [index,id] of pins.entries()){
   await openAt(id);
   await press('.mount .thread-u');
   assert.equal(await p.locator('.thread-u').getAttribute('aria-pressed'),'true');
   if(id==='habit'&&ids.includes('compass')){
     await openAt('compass');
     const cup='.thread-u[data-stitch="habit"]';
     if(await p.locator(cup).count()){
       assert.equal(await p.locator(cup).getAttribute('aria-pressed'),'true');
       await press(cup);
       assert.equal(await p.evaluate(()=>foundStitches.size),index+1,'One shared pen cup');
     }
   }
   if(id==='clock'){
     const checkMoment=async choice=>{
       const time=await p.evaluate(k=>P[k].slice(-5),choice);
       const night=time<'06:00'||time>='19:00';
       assert.equal(await p.locator('[data-clock-choice][aria-pressed=true]').getAttribute('data-clock-choice'),choice);
       assert.equal(await p.locator('.desk-station time').textContent(),time);
       assert.equal(await p.locator('#spots').getAttribute('data-art'),night?'work':'workday');
       assert.equal(await p.locator('body').getAttribute('data-theme'),night?'midnight':'paper');
     };
     await checkMoment('early');
     await press('[data-clock-choice=late]');
     await checkMoment('late');
     await press('.mount .thread-u');
     assert.equal(await p.evaluate(()=>foundStitches.size),index+1,'Day and night share a U');
     await press('[data-clock-choice=early]');
     await p.keyboard.press('Enter');await waitIdle(p,'clock');await checkMoment('late');
     const next=ids[ids.indexOf('clock')+1];
     await p.keyboard.press('Enter');await waitIdle(p,next);
     if(next==='rest'){
       await p.keyboard.press('Enter');await waitIdle(p,ids[ids.indexOf(next)+1]);
     }
     await openAt('clock');await checkMoment('early');
     report.checks.push(preset+' early → late → '+next+' via Enter, early on return');
   }
 }
 await openAt('medal');
 assert.equal(await p.locator('.ks-finder').count(),1);
 await press('.ks-finder');
 await p.locator('dialog .poster').waitFor({state:'visible'});
 assert.equal(await p.locator('#subject').textContent(),'年度纪念证书');
 await p.keyboard.press('Escape');
 report.checks.push(preset+' lighthouse and '+pins.length+' U badges, day/night deduplication and certificate');
}
async function sheets(browser,file,short){
 for(const [preset,dimensions] of Object.entries(views)){
  const {p,ids}=await open(browser,file,preset,false,short);
  try{
  const name=(short?'ten-':'')+preset;
  const width=preset==='desktop'?386:220,height=Math.round(width*dimensions.height/dimensions.width),head=20,columns=4;
  const pieces=[],depths=report.sets[name]={};
  await p.setViewportSize(dimensions);
  for(const [index,id] of ids.entries()){
   const key=name+'-'+String(index).padStart(2,'0')+'-'+id;
   try{
    await p.evaluate(id=>window.go(id,true),id);await waitIdle(p,id);
    const data=await p.evaluate(inspect,id);depths[id]=data.scroll;
    data.bad.forEach(x=>problem(key,x));data.warn.forEach(x=>report.warnings.push(key+' '+x));
    try{await inspectSpots(p,id,ids)}catch(e){problem(key,e)}
    const shot=await p.screenshot({path:path.join(out,key+'.jpg'),type:'jpeg',quality:93,animations:'disabled',scale:'css'});
    const left=width*(index%columns),top=(height+head)*Math.floor(index/columns);
    const input=await sharp(shot).resize(width,height).jpeg({quality:90,chromaSubsampling:'4:4:4'}).toBuffer();
    pieces.push({input,left,top:top+head});
    const title='<svg width="'+width+'" height="'+head+'"><text font-family="Arial" font-size="13" x="6" y="14" fill="#f8f8ef">'+index+'  '+id+'</text></svg>';
    pieces.push({input:Buffer.from(title),left,top});
    if(id==='medal')await checkSouvenirs(p,name);
   }catch(e){problem(key,e)}
  }
  const target=path.join(out,name+'.jpg');
  await sharp({create:{width:columns*width,height:Math.ceil(ids.length/columns)*(head+height),channels:3,background:'#0c3256'}})
   .composite(pieces).jpeg({quality:92,chromaSubsampling:'4:4:4'}).toFile(target);
  console.log(target);
  // Verify the completed collection after the uncollected sample screenshots.
  await checkDiscoveries(p,preset,ids);
  }finally{await p.close()}
 }
}
// Sample presentation frames from inside the page, so Node and screenshot
// overhead are excluded. A second click or key must never skip a stop.
async function navigate(p,preset,from,to,launch,guard=false){
 const between=from!=='cover'&&to!=='cover';
 const cross=from==='cover'||(between&&islandOf(from)!==islandOf(to)),local=between&&!cross;
 const rail=local?railFor(from):null;
 await p.evaluate(({from,to,guard,rail})=>{
   const frames=[],modes=new Set(),detours=new Set();
   const sea=document.querySelector('canvas#seaway');
   // Capture the original nodes before input. Replacing the scene at the
   // midpoint, even with an identical-looking copy, must fail this check.
   const set=rail?document.querySelector(rail.set):null,track=set?.querySelector(rail.track);
   const positions=new Set();
   let railHidden=false,railReplaced=false;
   let seaSeen=false,panorama=false;
   window.__trip=null;
   let active=false,started=0,seen=false;
   const sailing=()=>document.body.hasAttribute('data-sailing');
   const frame=t=>{
    if(!active)return;
    const now=performance.now();frames.push(t);
    if(sailing()){seen=true;modes.add(document.body.dataset.sailing)}
    if(!seaSeen&&sea?.getClientRects().length&&sea.checkVisibility({visibilityProperty:true,opacityProperty:true}))seaSeen=true;
    if(document.body.hasAttribute('data-panorama'))panorama=true;
    if(rail){
     if(set!==document.querySelector(rail.set)||track!==set?.querySelector(rail.track))railReplaced=true;
     if(!track?.checkVisibility({visibilityProperty:true,opacityProperty:true}))railHidden=true;
     else if(sailing())positions.add(Math.round(track.getBoundingClientRect().left));
    }
    const id=document.body.dataset.page;
    if(id!==from&&id!==to)detours.add(id);
    if((document.body.dataset.page!==to||sailing())&&now-started<5100){
     if(guard&&seen&&now-started>240&&sailing()){
      guard=false;document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}));
     }
     requestAnimationFrame(frame);return;
    }
    active=false;
    const times=frames.slice(1).map((x,i)=>x-frames[i]).sort((a,b)=>a-b);
    const q=p=>+(times[Math.ceil(p*times.length)-1]||0).toFixed(1);
    window.__trip={id,seen,modes:[...modes],seaSeen,panorama,detours:[...detours],
      ...(rail?{railHidden,railReplaced,positions:positions.size}:{}),
      ms:Math.round(now-started),frames:frames.length,p95:q(.95),max:q(1)};
   };
   const begin=()=>{
    if(active)return;
    active=true;started=performance.now();
    removeEventListener('click',begin,true);removeEventListener('keydown',begin,true);
    requestAnimationFrame(frame);
   };
   addEventListener('click',begin,true);addEventListener('keydown',begin,true);
 },{from,to,guard,rail});
 await launch();
 await p.waitForFunction(()=>!!window.__trip);
 const t=await p.evaluate(()=>window.__trip);
 report.trips.push({preset,from,to,cross,local,...t});
 const where=preset+' '+from+' → '+to;
 console.log(where,t.ms+'ms','p95 '+t.p95+'ms');
 assert.equal(t.id,to,where);
 if(t.detours.length)problem(where,'Unexpected intermediate pages '+t.detours);
 if(local){
   if(t.modes.join()!=='local')problem(where,'Expected local transition, saw '+t.modes);
   if(t.seaSeen||t.panorama)problem(where,'Same-island change showed the sea or island overview');
   const spots=islandOf(from)[1];
   const target=Math.abs(spots.indexOf(from)-spots.indexOf(to))===2?1750:1350;
   if(Math.abs(t.ms-target)>150)problem(where,'Expected '+target+'ms camera pan, measured '+t.ms+'ms');
   if(t.railHidden||t.railReplaced)problem(where,rail.set+' or '+rail.track+' was hidden or replaced');
   if(t.positions<3)problem(where,'Expected horizontal camera motion, saw '+t.positions+' positions');
 }
 if(cross&&(!t.seaSeen||t.modes.join()!=='crossing'))problem(where,'Missing sailing scene');
 if(cross&&(!t.seen||Math.abs(t.ms-4200)>150))problem(where,'Expected 4200ms crossing, measured '+t.ms+'ms');
 if(!cross&&t.ms>2060)problem(where,'Travel over 2s');
 if(t.p95>35)report.warnings.push(where+' slow frames, p95 '+t.p95+'ms');
 if(to==='compass'){
   // The first chart should be ahead of the second on arrival. No bar
   // moves relative to its axis, and navigation is already available.
   const reveal=await p.evaluate(async()=>{
     const plots=[...document.querySelectorAll('.rhythm-section')];
     const opacity=()=>plots.map(el=>Number(getComputedStyle(el).opacity));
     const before=opacity(),active=!document.getElementById('stage').inert;
     await Promise.all(plots.flatMap(el=>el.getAnimations().filter(a=>a.id==='data-entry').map(a=>a.finished)));
     return {before,after:opacity(),active};
   });
   const [week,hour]=reveal.before;
   if(!reveal.active||!(week>hour&&hour>0)||!reveal.after.every(x=>x===1))
     problem(where,'Expected two staggered plots without a navigation delay '+JSON.stringify(reveal));
   report.checks.push(preset+' both plots fade in, from '+reveal.before.map(x=>x.toFixed(2)).join(', ')+' to full opacity');
 }
 await waitIdle(p,to);
}
async function exercise(browser,preset){
 const {p,ids}=await open(browser,files[0],preset,true);
 try{
  let here='cover';
  const move=async(to,launch,guard=false)=>{
    await navigate(p,preset,here,to,launch,guard);here=to;
    await inspectSpots(p,to,ids);
  };
  const jump=to=>move(to,()=>p.locator('#foot .stop').nth(ids.indexOf(to)).click());
  const next=(to,guard)=>move(to,()=>p.keyboard.press('ArrowRight'),guard);
  const prev=to=>move(to,()=>p.keyboard.press('ArrowLeft'));
  const spot=to=>move(to,()=>{
    const button=p.locator('#spots button[data-go="'+to+'"]');
    return preset==='mobile'?button.tap():button.click();
  });
  const chart=async to=>{
   await p.locator('#chart-key').click();
   await p.locator('dialog.chart-map').waitFor({state:'visible'});
   const links=p.locator('dialog .ck-page');
   assert.deepEqual(await links.evaluateAll(nodes=>nodes.map(n=>n.dataset.go)),ids.slice(1),'island map order');
   assert.equal(await p.locator('dialog .ck-page[aria-current=page]').getAttribute('data-go'),here);
   await waitIdle(p,here);
   await p.locator('dialog.chart-map').evaluate(el=>Promise.all(el.getAnimations().map(a=>a.finished)));
   await p.screenshot({path:path.join(out,preset+'-map.jpg'),type:'jpeg',quality:93});
   await move(to,()=>p.locator('dialog .ck-page[data-go='+to+']').click());
   assert(!await p.locator('dialog').isVisible(),'Map remained open');
   report.checks.push(preset+' map');
  };
  if(preset==='desktop'){
    await move('first',()=>p.locator('#stage [data-act=start]').click(),true);
    for(const id of ids.slice(2)){
      if(id==='rest'){
        await p.keyboard.press('Enter');
        await waitIdle(p,'clock');
        assert.equal(await p.getAttribute('[data-clock-choice=late]','aria-pressed'),'true');
        await move('rest',()=>p.keyboard.press('Enter'),true);
      }else if(id==='peak'){
        await p.locator('.play-computer').click();
        await move('peak',()=>p.keyboard.press('Enter'));
      }else await next(id);
    }
    await p.locator('#stage .ks-gold').click();
    await p.locator('dialog .poster').waitFor({state:'visible'});
    await p.keyboard.press('Escape');report.checks.push('treasure certificate');
    await prev('letter');await chart('topics');
    await jump('clock');await next('rest');await prev('clock');
    await spot('habit');await next('compass');await prev('habit');await spot('clock');
    report.checks.push('desktop direct local navigation and both arrows');
    await p.locator('#menu').click();
    assert.deepEqual(await p.locator('dialog.contents .entries [data-go]').evaluateAll(els=>els.map(e=>e.dataset.go)),ids);
    assert(!/数据附页|配乐|Carefree/i.test(await p.innerText('dialog.contents')));
    await p.keyboard.press('Escape');report.checks.push('desktop tour, reverse, jump, menu');
  }else{
    await move('first',()=>p.keyboard.press('Enter'));
    await p.evaluate(()=>window.go('clock',true));await waitIdle(p,'clock');here='clock';
    await p.locator('#shore-view').tap();await waitIdle(p,'clock');
    assert.equal(await p.evaluate(()=>voyage.near),0);
    await p.locator('#seaway').tap();await waitIdle(p,'clock');
    assert.equal(await p.evaluate(()=>voyage.near),1);
    await spot('habit');await spot('clock');
    report.checks.push('mobile direct local navigation');
    await move('rest',()=>p.locator('#outbound').tap());
    await p.locator('.mount .thread-u').tap();
    await p.locator('.play-computer').tap();
    assert.equal(await p.locator('.play-computer').getAttribute('title'),'再合一次');
    report.checks.push('mobile lens, U and laptop');
    await next('peak');await prev('rest');await chart('voice');
    await p.locator('#menu').click();await move('medal',()=>p.locator('dialog [data-go=medal]').click());
    report.checks.push('mobile round trip and menu');
  }
  // Complete every directed local route on both viewports. Untimed jumps
  // only set up routes that weren't already covered by the full report.
  for(const [name,spots] of islands){
    if(spots.length<2)continue;
    const [a,b,c]=spots;
    const route=c?[a,b,c,a,c,b,a]:[a,b,a];
    for(let i=1;i<route.length;i++){
      const from=route[i-1],to=route[i];
      if(report.trips.some(t=>t.preset===preset&&t.from===from&&t.to===to))continue;
      if(here!==from){
        await p.evaluate(id=>window.go(id,true),from);
        await waitIdle(p,from);here=from;
        await inspectSpots(p,from,ids);
      }
      await spot(to);
    }
    report.checks.push(preset+' '+name+' every local camera route');
  }
 }finally{await p.close()}
}
async function run(){
 assert(files.length<=2,'Use the full demo and optionally the 10-message demo');
 assert(!(flag('MOTION_ONLY')&&flag('SHEETS')),'Select one run mode');
 files.forEach(f=>assert(fs.statSync(f).isFile(),'Missing input '+f));
 const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||(fs.existsSync(chrome)?chrome:undefined)});
 try{
  if(!flag('MOTION_ONLY'))for(const [i,f] of files.entries()){
   try{await sheets(browser,f,i===1)}catch(e){problem(i?'ten':'full',e)}
  }
  if(!flag('SHEETS'))for(const preset of Object.keys(views)){
   try{await exercise(browser,preset)}catch(e){problem(preset+' navigation',e)}
  }
 }finally{await browser.close()}
}
fs.mkdirSync(out,{recursive:true});
run().catch(e=>problem('run',e)).finally(()=>{
 const dest=path.join(out,'results.json');
 fs.writeFileSync(dest,JSON.stringify(report,null,2)+'\n');
 if(report.warnings.length)console.warn(report.warnings.slice(0,8).join('\n'));
 console.log(report.errors.length+' errors, '+report.warnings.length+' warnings, '+report.trips.length+' trips. '+dest);
 if(report.errors.length)process.exitCode=1;
});
