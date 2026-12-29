const fs=require('fs'),path=require('path'),{pathToFileURL}=require('url'),assert=require('node:assert/strict');
const {chromium}=require('playwright'),base=path.resolve(__dirname,'out'),qa=path.resolve(__dirname,'.qa');
fs.mkdirSync(qa,{recursive:true});
const uri=(name='full',dir=base)=>pathToFileURL(path.join(dir,name+'.html')).href;
const errors=[];
async function run(browser){
 const p=await browser.newPage({viewport:{width:390,height:844},reducedMotion:'reduce',hasTouch:true});
 p.setDefaultTimeout(3500);
 p.on('pageerror',e=>{console.log(e.message);errors.push(e.message)});p.on('request',r=>{if(/^http/.test(r.url()))errors.push(r.url())});
 const capture=async (key,opts={})=>{
   await p.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].filter(i=>i.src).map(i=>i.decode()));await new Promise(res=>requestAnimationFrame(()=>requestAnimationFrame(res)))});
   await p.screenshot({path:path.join(qa,key+'.jpg'),type:'jpeg',quality:91,...opts})
 };
 const view=async (width,height)=>{await p.setViewportSize({width,height});await p.goto(uri());await p.waitForSelector('#opening',{state:'detached'});await p.evaluate(()=>document.fonts.ready)};
 const see=async id=>p.evaluate(id=>{go(id,true);fit()},id);
 const check=async id=>assert.equal(await p.getAttribute('body','data-page'),id);
 const click=async t=>p.click('[data-act="'+t+'"]');
 const closed=async()=>{await p.keyboard.press('Escape');await p.waitForSelector('dialog',{state:'hidden'})};
 const sceneArt={cover:'surf',first:'pier',ports:'deck',clock:'watchlight',people:'flotilla',record:'ascent',topics:'stargaze',company:'postsea',voice:'pinboard',medal:'laurels'};
 const portraits={surf:'surfup',pier:'pierup',deck:'deckup',pinboard:'postcards'};
 const openingSizes={
   stargaze:[1672,941],postsea:[1672,941],surf:[1672,941],pier:[1672,941],deck:[1672,941],
   surfup:[862,1825],pierup:[864,1821],deckup:[911,1727]
 };
 // Measured on the original images, independently of the CSS hit areas and text slots.
 const stamps={deck:[.779,.396],deckup:[.65,.709],watchlight:[.5,.168],alarms:[.496,.652]};
 const targets={
   pier:['.thread-u',.648,.711],pierup:['.thread-u',.458,.836],
   deck:['.helm',.7385,.805],deckup:['.helm',.572,.897],watchlight:['.lamp',.5,.445]
 };
 const assertScene=async(id,name=sceneArt[id],preview=false)=>{
   const {width,height}=p.viewportSize();
   if(!preview&&(name==='pinboard'?width*10<=height*11:width*5<=height*3))name=portraits[name]||name;
   const where=p.viewportSize().width+'px '+(preview?'preview ':'')+id+' / '+name;
   const result=await p.evaluate(async({id,name,preview,size,stamp,target})=>{
     const scene=document.querySelector((preview?'#peek':'#world')+' .land.scene-'+id);
     const panel=scene?.querySelector('.panel.full.tile-'+name),img=panel?.querySelector('img');
     if(!img||scene.querySelector('.cell0,.cell1'))return 'missing standalone panel';
     await img.decode();
     if(img.currentSrc!==art[name])return 'unexpected source';
     const panorama=['pinboard','postcards','stargaze','postsea'].includes(name);
     const shape=Math.sign(img.naturalWidth-img.naturalHeight);
     if(size?img.naturalWidth!==size[0]||img.naturalHeight!==size[1]:
        shape!==(name==='pinboard'?1:name==='postcards'?-1:0)||Math.max(img.naturalWidth,img.naturalHeight)<1200)
       return 'unexpected dimensions '+img.naturalWidth+'x'+img.naturalHeight;
     const visible=el=>el.checkVisibility({opacityProperty:true,visibilityProperty:true});
     const r=img.getBoundingClientRect(),same=b=>['width','height','x','y'].every(k=>Math.abs(r[k]-b[k])<1);
     if(!visible(img)||r.right<=0||r.bottom<=0||r.left>=innerWidth||r.top>=innerHeight)return 'hidden artwork';
     if(size&&[...scene.querySelectorAll('.panel')].filter(visible).length!==1)return 'overlapping orientations';
     const frame=panel.getBoundingClientRect();
     if(name==='stargaze'&&!preview){
       if(Math.abs(r.right-frame.right)>1||Math.abs(r.bottom-frame.bottom)>1)return 'star field not anchored to lower right';
     }else if(!same(frame))return 'image offset inside panel';
     const fitted=getComputedStyle(img).objectFit;
     if(Math.abs(r.width/r.height-img.naturalWidth/img.naturalHeight)>.002&&
        !((panorama||preview)&&['cover','contain'].includes(fitted)))return 'stretched artwork';
     if(id==='clock'&&name!=='daydesk'){
       const coffee=scene.querySelector('.tile-lamplit.coffee');
       if(!coffee||visible(coffee)!==(name==='lamplit'))return 'wrong window state';
     }
     if(preview||name==='lamplit'||panorama||id==='cover')return null;
     if(!same(document.querySelector('.mount').getBoundingClientRect()))return 'art and overlay misaligned';
     const centered=(b,x,y)=>Math.abs(b.left+b.width/2-r.left-r.width*x)<2&&Math.abs(b.top+b.height/2-r.top-r.height*y)<2;
     if(stamp){
       const mark=document.querySelector('.mount .print .stamp');
       if(!mark||!visible(mark)||!mark.querySelector('strong')?.textContent.trim())return 'missing live text';
       const box=mark.parentElement.getBoundingClientRect(),ink=mark.getBoundingClientRect();
       if(!centered(ink,...stamp))return 'misplaced text '+JSON.stringify({ink,r});
       if(ink.width>box.width+3||ink.height>box.height+3||ink.left<0||ink.right>innerWidth||ink.top<0||ink.bottom>innerHeight)
         return 'text outside artwork slot '+JSON.stringify({ink,box});
     }
     if(target){
       const [selector,x,y]=target,button=document.querySelector(selector);
       const point={x:r.left+r.width*x,y:r.top+r.height*y};
       if(!button?.contains(document.elementFromPoint(point.x,point.y)))return selector+' artwork centre not clickable';
       if(id!=='clock'&&!centered(button.getBoundingClientRect(),x,y))return selector+' off centre';
       return point;
     }
     return null;
   },{id,name,preview,size:openingSizes[name],stamp:stamps[name],target:targets[name]});
   if(typeof result==='string')assert.fail(where+' '+result);
   return result;
 };
 // Some phone layouts scroll vertically to keep all labels legible. Measure in
 // document coordinates so scrolling cannot hide a moved label or button.
 const printed=async selector=>p.locator(selector).evaluateAll(async buttons=>{
   await document.fonts.ready;
   await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
   const main=document.querySelector('#stage');
   const rect=el=>{
     const r=el.getBoundingClientRect();
     return [r.left,r.top+main.scrollTop,r.right,r.bottom+main.scrollTop];
   };
   return buttons.map(button=>{
     const name=button.querySelector('span strong'),count=button.querySelector('span b');
     const img=button.querySelector('.glass,.polaris');
     const star=img.matches('.polaris');
     const ink=[name,count].map(rect);
     return {label:name.textContent, count:count.textContent.trim(), category:button.dataset.category,
       box:rect(button),ink,weight:parseFloat((star?button.parentElement:button).style.getPropertyValue(star?'--light':'--s')),
       size:parseFloat(getComputedStyle(img).width),typeSize:parseFloat(getComputedStyle(name).fontSize),
       lead:button.parentElement.classList.contains('lead'), lit:button.parentElement.classList.contains('alight'),
       familiar:button.classList.contains('familiar'),
       readable:[name,count,img].every(el=>el.checkVisibility({opacityProperty:true,visibilityProperty:true}))&&
        ink.every(([x,y,r,b])=>x>=-1&&r<=main.clientWidth+1&&y>=-1&&b<=main.scrollHeight+1&&r>x&&b>y)&&
        img.getBoundingClientRect().width>0&&(star?img.querySelectorAll('path').length>0:
           getComputedStyle(img).backgroundImage.startsWith('url("data:image/'))};
   });
 });
 const stablePositions=rows=>rows.map(({label,box,ink})=>[label,box,ink]);
 const checkInk=rows=>{
   const overlap=([x,y,r,b],[x2,y2,r2,b2])=>Math.min(r,r2)-Math.max(x,x2)>1&&Math.min(b,b2)-Math.max(y,y2)>1;
   rows.forEach(({label,ink,readable,weight},i)=>{
     const where=p.viewportSize().width+'px '+label;
     assert(readable,where+' clipped or missing illustration or text');
     assert(Number.isFinite(weight)&&weight>0,where+' invalid count weight');
     assert(!overlap(...ink),where+' name over count');
     for(const other of rows.slice(i+1))
       assert(!ink.some(a=>other.ink.some(b=>overlap(a,b))),where+' over '+other.label);
   });
 };
 const checkSizes=(rows,values,exponent)=>{
   const max=Math.max(...values);
   for(const [i,row] of rows.entries()){
     const where=p.viewportSize().width+'px '+row.label;
     assert(Math.abs(row.weight-(values[i]/max)**exponent)<1e-6,where+' count weight');
     for(const [j,other] of rows.entries()){
       if(values[i]===values[j])assert(Math.abs(row.size-other.size)<1,where+' tie');
       if(values[i]>values[j])assert(row.size>=other.size-.1&&row.typeSize>=other.typeSize-.1,
           where+' size order vs '+other.label);
     }
   }
   if(Math.max(...values)>2*Math.min(...values))
     assert(Math.max(...rows.map(r=>r.size))>Math.min(...rows.map(r=>r.size)),'uniform icons');
 };
 const assertStars=async(expected,lit=[])=>{
   const sorted=[...expected].sort((a,b)=>b[1]-a[1]);
   const rows=await printed('.sea-chart .harbour button');
   assert.deepEqual(rows.map(r=>[r.label,r.count]),sorted.map(([s,v])=>[s,v.toLocaleString('en-US')+' 条']));
   checkInk(rows);
   checkSizes(rows,sorted.map(([,v])=>v),.85);
   assert.deepEqual(rows.filter(r=>r.lit).map(r=>r.label),lit.map(i=>sorted[i][0]));
   assert.deepEqual(rows.map(r=>r.lead),sorted.map(([,v])=>v===sorted[0][1]));
   // The mask leaves each name and total legible, even on a wrapped label.
   const connected=await p.locator('.sea-chart').evaluate(chart=>{
     const frame=chart.getBoundingClientRect(),svg=chart.querySelector('.constellation');
     const points=(svg.querySelector('path').getAttribute('d')||'').split(/[ML]/).filter(Boolean).map(s=>s.split(' ').map(Number));
     const gaps=svg.querySelectorAll('mask rect');
     return gaps.length===chart.querySelectorAll('.polaris').length+1&&[...chart.querySelectorAll('.polaris')].every((el,i)=>{
       const r=el.getBoundingClientRect(), gap=gaps[i+1].getBBox();
       const text=el.nextElementSibling.getBoundingClientRect();
       return points.some(([x,y])=>Math.abs(frame.left+x-r.left-r.width/2)<1&&Math.abs(frame.top+y-r.top-r.height/2)<1)&&
          gap.width>=text.width-1&&gap.height>=text.height-1;
     });
   });
   assert(connected,'star centres and label mask at '+p.viewportSize().width+'px');
   return stablePositions(rows);
 };
 const companyEntries=data=>['topics','phrases'].flatMap(kind=>
   (data[kind]||[]).map(([label,people])=>({kind,label,people})));
 const peopleText=value=>value.toLocaleString('en-US')+' 人';
 const companyKinds=data=>['topics','phrases'].filter(kind=>data[kind]?.length);
 const assertPost=async data=>{
   const expected=companyEntries(data), rows=await printed('.post-group .bottle');
   assert.deepEqual(await p.locator('.post-group:visible h2').allTextContents(),
     companyKinds(data).map(k=>k==='topics'?'年度话题':'年度口头禅'));
   assert.equal(await p.locator('.company-tabs').count(),0);
   assert.deepEqual(rows.map(r=>[r.category,r.label,r.count]),
     expected.map(r=>[r.kind,r.label,peopleText(r.people)]));
   checkInk(rows);
   checkSizes(rows,expected.map(r=>r.people),1.38);
   const personal=await p.evaluate(()=>({topics,phrases:allPhrases}));
   for(const row of rows){
     const mine=personal[row.category].some(([s])=>s===row.label);
     assert.equal(row.familiar,mine,'personal match '+row.label);
   }
   const legend=await p.innerText('.postal-legend');
   assert.equal(legend.includes('你的榜上也有'),rows.some(row=>row.familiar));
   if(data.phrases?.length)assert(legend.includes('相近说法'));
   assert(await p.locator('main').evaluate(el=>el.scrollWidth<=el.clientWidth+2));
   return stablePositions(rows);
 };
 const checkBottle=async(data,kind,label,shot,repeat=1)=>{
   const i=data[kind].findIndex(([s])=>s===label);
   assert(i>=0,'unknown bottle '+label);
   const link=p.locator('.post-group.'+kind+' .bottle').nth(i);
   const before=await assertPost(data);
   await link.scrollIntoViewIfNeeded();
   const box=await link.boundingBox(),familiar=await link.evaluate(el=>el.classList.contains('familiar'));
   for(let pass=0;pass<repeat;pass++){
     // Repeat at identical coordinates. A locator would hide a reshuffle.
     await p.mouse.click(box.x+box.width/2,box.y+box.height/2);
     const note=p.locator('#paper.mail-dialog[open] .bottle-note');
     assert.equal(await note.locator('strong').innerText(),kind==='phrases'?'「'+label+'」':label);
     assert.equal(await note.locator('small').innerText(),peopleText(data[kind][i][1])+
        (kind==='phrases'?'用过这类说法':'聊过这个话题'));
     assert.equal(await note.locator('span').count(),Number(familiar));
     assert((await note.locator('p').innerText()).trim());
     if(shot&&pass===0)await capture(shot);
     await closed();
     assert.deepEqual(await assertPost(data),before,'positions changed after '+label);
   }
 };
 // A highlighted column must use the same baseline and scale as its peers.
 // Narrow screens can split the hours into two rows, each with its own baseline.
 const checkBarGeometry=async()=>{
   const issues=await p.locator('.rhythm-bars').evaluateAll(charts=>charts.flatMap(chart=>{
     const bars=[...chart.children].map(cell=>({
       count:Number(cell.querySelector('b').textContent.replaceAll(',','')),
       box:cell.getBoundingClientRect(),bar:cell.querySelector('i').getBoundingClientRect(),
       border:parseFloat(getComputedStyle(cell).borderBottomWidth)
     }));
     const max=Math.max(1,...bars.map(b=>b.count)),height=Math.max(...bars.map(b=>b.bar.height));
     return bars.flatMap(({count,box,bar,border},i)=>{
       const label=chart.className+' column '+i;
       if(Math.abs(box.bottom-border-bar.bottom)>.2)return [label+' above baseline'];
       if((count>0&&height===0)||Math.abs(bar.height-height*count/max)>.2)return [label+' incorrect scale'];
       return [];
     });
   }));
   assert.deepEqual(issues,[]);
 };
 const printedCounts=async(id,values)=>{
   const monthly=id==='habit',selector=monthly?'.route > div':'.dial-series > div';
   if(!monthly)await checkBarGeometry();
   const counts=await p.locator(selector).evaluateAll(nodes=>nodes.map(el=>{
     const value=el.querySelector('b'),tick=el.querySelector('small');
     return [tick.textContent,value.textContent,el.classList.contains('top'),
       [value,tick].every(n=>n.checkVisibility({opacityProperty:true,visibilityProperty:true})&&n.getBoundingClientRect().width>0)];
   }));
   assert.equal(await p.locator('.route input,.hours input').count(),0);
   assert.deepEqual(counts,values.map((v,i)=>[monthly?String(i+1):String(i).padStart(2,'0'),
      v.toLocaleString('en-US'),v===Math.max(...values),true]),id+' all counts visible without interaction');
 };
 const assertComic=async(selector,key)=>{
   const detail=await p.locator(selector).evaluate(async im=>{
     await im.decode();
     const box=im.getBoundingClientRect(),btn=im.closest('dialog').querySelector('button').getBoundingClientRect();
     return [im.naturalWidth>=900, im.naturalHeight>=im.naturalWidth, im.naturalHeight/im.naturalWidth<=1.4,
        Math.abs(box.width/box.height-im.naturalWidth/im.naturalHeight)<.01,
        btn.bottom<=box.top && btn.top>=0,box.bottom<=innerHeight+1 && box.left>=0 && box.right<=innerWidth+1];
   });
   assert(detail.every(Boolean),key+' '+JSON.stringify(detail));
   const actual=await p.locator(selector).evaluate(img=>img.src.split(',')[1]);
   const original=fs.readFileSync(path.join(__dirname,'card/images',key+'.jpg'));
   assert(Buffer.from(actual,'base64').equals(original),'wrong art for '+key);
 };
 await p.goto(uri());
 const demo=JSON.parse(fs.readFileSync(path.join(base,'profile.json'),'utf8'));
 const {webText:demoText,companyLanguage:demoCompany}=demo;
 assert.equal(demo.chat,186);
 assert.equal(demo.textTotal,demo.web+demo.lark);
 assert.equal(demoText.coverage,demo.textTotal);
 const wheelStates=[['全年',demo.total],['网页端',demo.web],['飞书端',demo.lark],['桌面端',demo.desktop]];
 const assertWheel=async(turn,notice=true)=>{
   const [label,count]=wheelStates[turn%wheelStates.length];
   const number=count.toLocaleString('en-US');
   await check('ports');
   assert.equal(await p.innerText('.mount .stamp small'),label,'channel after turn '+turn);
   assert.equal(await p.innerText('.mount .stamp strong'),number,'screen after turn '+turn);
   if(notice){
     const note=p.locator('#note');
     assert(await note.isVisible(),'missing wheel notice after turn '+turn);
     const text=(await note.textContent()).trim();
     assert(text.startsWith(label)&&text.includes(number),'wrong wheel notice after turn '+turn+': '+text);
   }
 };
 assert(demoCompany.people>=demoCompany.threshold);
 for(const items of [demoCompany.topics,demoCompany.phrases]){
   assert(items.length>0&&items.length<=10);
   assert(items.every(([,v])=>v>=demoCompany.threshold&&v<=demoCompany.people));
 }
 assert.equal(demoText.topics.length,10);
 assert.equal(demoText.phrases.length,3);assert.equal(demoText.annualWords.length,3);
 const verifyExpressions=text=>{
   for(const [say,n] of demoText.phrases)assert(text.includes(say)&&text.includes(n+' 条消息'),say);
   for(const [ch,n] of demoText.annualWords)assert(text.includes(ch)&&text.includes(n+' 条消息'),ch);
 };
 const idx=await p.evaluate(()=>pages.map(e=>e.id));
 assert.equal(idx.length,16);
 assert(await p.evaluate(names=>names.every(name=>art[name]?.startsWith('data:image/'))&&
   new Set(names.map(name=>art[name])).size===names.length&&
   !['devices','night','memory','summit','manuscript','atlas','water'].some(name=>name in art),
   [...Object.values(sceneArt),...Object.values(portraits),'lamplit','bottles']),'standalone illustrations must be unique and replace all five sheets');
 assert.deepEqual(idx.slice(10,14),['topics','words','company','voice']);
 const navigationIds=selector=>p.locator(selector+' [data-go]').evaluateAll(items=>items.map(b=>b.dataset.go));
 assert.deepEqual(await navigationIds('.stops'),idx);
 assert(!idx.includes('writing'));
 await p.goto(uri()+'#writing');await check('words');
 assert.equal(await p.locator('.habits').count(),1);
 for(const [w,h] of [[390,844],[1366,820],[320,568],[375,667],[430,932],[768,1024],[844,390],[1180,695],[1440,900]]){
  await view(w,h);
  for(const id of idx){
   await see(id);
   if(sceneArt[id]){
     const point=await assertScene(id);
     if(id==='ports'||id==='clock'){
       if(id==='ports')await assertWheel(0,false);
       await p.mouse.click(point.x,point.y);
       if(id==='ports'){
         await assertWheel(1);
         await see(id); // Clear the temporary message before capturing the page.
       }
       else{
         await assertScene(id,'lamplit');
         await p.keyboard.press('Escape');
         await assertScene(id);
       }
     }
   }
   if(w/h>1.1&&['ports','habit'].includes(id)){
     const gap=await p.evaluate(()=>{
       const art=document.querySelector('.mount').getBoundingClientRect();
       // Use the leftmost feather in each source artwork.
       const hat=art.left+art.width*(document.body.dataset.page==='ports'?.468:.045);
       return hat-document.querySelector('.prose').getBoundingClientRect().right;
     });
     assert(gap>=8,w+'px '+id+' data over captain');
   }
   if(id==='first'){
     assert.equal(await p.textContent('.time-together strong'),'457');
     const card=p.locator('.boarding-pass');
     assert.equal(await card.locator('.pass-period').textContent(),'2025.09.22 — 2026.12.22');
     const small=await card.boundingBox();
     assert(small.y>=0&&small.y+small.height<=(await p.locator('.visits').boundingBox()).y+2,'pass overlaps timeline');
     await card.click();
     const large=await card.boundingBox();
     assert(large.width>small.width&&large.x>=0&&large.x+large.width<w&&large.y>=0&&large.y+large.height<h,w+'px zoomed pass clipped');
     assert(large.y+large.height+4<(await p.locator('.visits time').first().boundingBox()).y,w+'px zoom over first date');
     await p.keyboard.press('Escape');
     assert.equal(await card.getAttribute('aria-pressed'),'false');
     await card.blur();
   }
   if(['habit','compass','peak','words','letter'].includes(id)){
     const ok=await p.evaluate(async()=>{
       const img=document.querySelector('#world .land:last-child .panel.full img');
       if(!img)return false;
       await img.decode();
       const r=img.getBoundingClientRect(),mount=document.querySelector('.mount').getBoundingClientRect();
       return img.naturalHeight>=1200&&Math.abs(r.width/r.height-img.naturalWidth/img.naturalHeight)<.002&&
         ['width','height','x','y'].every(k=>Math.abs(r[k]-mount[k])<1);
     });
     assert(ok,w+'px '+id+' cropped or stretched');
     if(id==='letter'&&w/h<=1.1){
       const room=await p.evaluate(()=>parseFloat(getComputedStyle(document.querySelector('#world'),':after').height)-document.querySelector('.sign').getBoundingClientRect().bottom);
       assert(room>14,w+'px signature outside paper');
     }
   }
   if(['habit','peak','rest'].includes(id)){
     const hit=await p.locator('.thread-u').evaluate(element=>{
       const r=element.getBoundingClientRect();
       return element.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
     });
     assert(hit,w+'px '+id+' artwork trigger covered');
   }
   if(id==='topics')await assertStars(demoText.topics);
   if(id==='compass'||id==='habit')await printedCounts(id,id==='habit'?demo.monthCounts:demo.hourCounts);
   if(id==='company'){
     await assertPost(demoCompany);
     await capture(w+'-company');
     await checkBottle(demoCompany,'phrases','你太蠢了',[390,1366].includes(w)?w+'-company-react':null);
     await checkBottle(demoCompany,'topics','编写公式',[390,1366].includes(w)?w+'-company-formula':null,2);
     await p.evaluate(()=>{stage.scrollTop=0});
   }
   const res=await p.evaluate(()=>{
      const main=document.querySelector('main'), btn=document.querySelector('.start'), copy=document.querySelector('.copy');
      const problem=[];
      if(main.scrollWidth>main.clientWidth+2)problem.push('horizontal');
      if(!main.querySelector(".ocean-page")&&main.scrollHeight>main.clientHeight+4){const extra=main.scrollHeight-main.clientHeight; problem.push('scroll '+extra)}
      if(btn&&btn.getBoundingClientRect().bottom>innerHeight*.78)problem.push('start');
      if(copy&&parseFloat(getComputedStyle(copy).fontSize)<12)problem.push('tiny');
      if(/undefined|NaN|null/.test(document.body.innerText))problem.push('missing');
      if(document.body.dataset.page==='medal'){
        const totals=document.querySelector('.log-totals');
        if(totals.scrollWidth>totals.clientWidth+1||[...totals.querySelectorAll('strong')].some(x=>x.getClientRects().length>1))problem.push('wrapped total');
      }
      if(document.body.dataset.page==='words'&&matchMedia('(max-aspect-ratio: 11/10)').matches){
        const speech=document.querySelector('.stamp').getBoundingClientRect();
        const frame=document.querySelector('.scene-words').getBoundingClientRect();
        const title=document.querySelector('.copy h1').getBoundingClientRect();
        const data=document.querySelector('.habits').getBoundingClientRect();
        if(speech.top<title.bottom||speech.bottom>data.top||Math.abs(frame.bottom-data.top)>24||Math.abs((speech.top+speech.bottom)/2-frame.top-.226*frame.height)>2)problem.push('speech bubble');
      }
      return problem
   });
   if(res.length){console.log(w,id,res);errors.push([w,id,res])}
   if(id!=='company'&&(id==='topics'||w===390||w===1366||([320,844].includes(w)&&['cover','first','ports','letter','voice','rest','words','peak','medal','people','record','compass','habit','clock'].includes(id))))await capture(w+'-'+id);
  }
 }
 console.log('16 pages x 9 sizes');
 // Rotate the same document. Reloading or calling go()/fit() here would hide stale slots and reset the wheel.
 await view(390,844);
 for(const id of ['cover','first','ports']){
   await see(id);
   let turn=0;
   for(const [width,height] of [[390,844],[844,390],[390,844]]){
     await p.setViewportSize({width,height});
     await p.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
     await check(id);
     const point=await assertScene(id);
     if(id==='cover')continue;
     if(id==='ports')await assertWheel(turn,false);
     await p.mouse.click(point.x,point.y);
     if(id==='first')assert.equal(await p.getAttribute('.thread-u','aria-pressed'),'true');
     else await assertWheel(++turn);
   }
 }
 for(const [w,h] of [[390,844],[1366,820],[320,568]]){
   await view(w,h);await p.keyboard.press('Enter');await check('first');
   for(const id of ['first','habit','rest','peak']){
     await see(id);await p.click('.thread-u');
     assert.equal(await p.getAttribute('.thread-u','aria-pressed'),'true');
     if(id==='first'){
       await p.click('.thread-u');assert((await p.textContent('#note')).endsWith('1 / 4'))
     }
   }
   assert.equal(await p.textContent('#note'),'U 都找齐了！去年度留念领「联合寻宝员」勋章吧');
   await see('ports');
   const wheel=p.locator('.helm');
   await assertWheel(0,false);
   await wheel.click();
   await assertWheel(1);
   for(const [index,key] of ['Enter','Space','Enter','Space'].entries()){
     await wheel.press(key);
     await assertWheel(index+2);
     await assertScene('ports');
   }
   await see('cover');await click('ride');await check('first');
   await see('clock');await click('knock');assert(await p.evaluate(()=>document.body.classList.contains('awake')));
   await capture(w+'-coffee');await p.keyboard.press('Escape');assert(!await p.evaluate(()=>document.body.classList.contains('awake')));
   await p.evaluate(()=>go('cover',true));await p.keyboard.press('Enter');await check('first');
 }
 console.log('Enter, boarding, window & coffee passed');
 await view(1366,820);await see('words');
 for(const id of [...Object.keys(sceneArt).filter(id=>id!=='clock'),'clock']){
   await p.hover('.stop[data-go='+id+']');await p.waitForSelector('#peek:not([hidden])');
   await assertScene(id,sceneArt[id],true);
 }
 await capture('nav');
 assert((await p.innerText('#peek')).includes('消息时刻'));
 assert(await p.evaluate(()=>{const w=k=>document.querySelector('.stop[data-go='+k+'] i').getBoundingClientRect().width;return w('clock')>w('rest')&&w('rest')>w('habit')}));
 await p.click('.stop[data-go=clock]');await check('clock');
 await p.click('[data-clock-choice=early]');await assertScene('clock','daydesk');
 await p.click('[data-clock-choice=late]');await assertScene('clock');
 await p.click('.back');await check('compass');
 await printedCounts('compass',demo.hourCounts);
 assert.equal(await p.locator('.dial-series b').nth(22).innerText(),'1');
 assert.equal(await p.locator('.dial-series b').nth(21).innerText(),'0');
 await p.mouse.move(0,0);await p.click('.forward');await check('clock');
 await view(390,844);
 // Check the audio graph, including the real offline MP3 decoder, rather than only the button.
 await p.evaluate(()=>{
   const start=AudioBufferSourceNode.prototype.start;
   window.scoreSources=[];
   AudioBufferSourceNode.prototype.start=function(...args){
     if(this.loop)window.scoreSources.push(this);
     return start.apply(this,args);
   };
 });
 await click('start');await check('first');
 await p.waitForFunction(()=>window.scoreSources[0]?.context.state==='running');
 assert(await p.evaluate(()=>{
   const s=window.scoreSources[0];
   return s.buffer.numberOfChannels===2&&s.buffer.duration>205&&s.buffer.duration<206&&
     Math.abs(s.loopEnd-s.loopStart-202.5)<1/s.buffer.sampleRate;
 }));
 assert.equal(await p.getAttribute('#sound','aria-pressed'),'true');await click('audio');
 await p.waitForFunction(()=>window.scoreSources[0].context.state==='suspended');
 assert.equal(await p.locator('#bag,[data-act=take]').count(),0);
 await p.evaluate(()=>{
  for(const [type,prop,y] of [['touchstart','touches',600],['touchend','changedTouches',365]])document.dispatchEvent(Object.assign(new Event(type),{[prop]:[{clientX:99,clientY:y}]}))
 });await check('ports');
 await click('audio');
 await p.waitForFunction(()=>window.scoreSources[0].context.state==='running');
 assert.equal(await p.evaluate(()=>window.scoreSources.length),1);
 await click('audio');
 await p.keyboard.press('ArrowLeft');await check('first');
 for(const id of idx.slice(1)){
  await check(id);
  assert.equal(await p.locator('[data-act=detail]').count(),0);
  const article=await p.innerText('#stage');
  assert(!/周年再会|U 盘|第一版|看看三个入口/.test(article));
  if(id==='compass'){
    await printedCounts('compass',demo.hourCounts);
    assert.equal(await p.locator('.dial-series b').nth(13).innerText(),'68');
    assert.equal(await p.locator('.dial-series b').nth(9).innerText(),'43');
  }
  if(id==='habit'){
    await printedCounts('habit',demo.monthCounts);
    assert.equal(await p.locator('.route .top').count(),1);
    assert.equal(await p.innerText('.route .top b'),'178');
    assert.equal(await p.locator('.route b').last().innerText(),'52');
    assert.equal(await p.locator('.route b').first().innerText(),'6');
    const pick=await p.locator('.route .top').evaluate(el=>{
      const a=el.getBoundingClientRect(),s=el.querySelector('b').getBoundingClientRect();
      return [s.bottom,a.bottom-a.height*parseFloat(el.style.getPropertyValue('--h'))/100];
    });
    assert(pick[1]>pick[0] && pick[1]-pick[0]<16,'month marker '+pick);
    await capture('month-first');
  }
  if(id==='first'){
    assert.deepEqual(await p.locator('.visits time').allTextContents(),[
     '2025.09.22 10:11','2026.01.16 16:34','2026.08.20 11:01','2026.09.22 13:21']);
    assert.equal(await p.locator('.visits a').count(),0)
  }
  if(id==='peak'){
    for(const t of ['15:53–16:23','58%','6.8','5.3'])assert(article.includes(t));
    assert.equal(await p.locator('.envelopes svg').count(),36);
    assert.equal(await p.locator('.envelopes .burst').count(),21)
  }
  if(id==='compass')assert(article.includes('17 个周二')&&article.includes('12:00–13:00')&&article.includes('13:00–14:00'));
  if(id==='habit')assert(article.includes('70 条')&&article.includes('2026.11.22'));
  if(id==='clock')assert(article.includes('06:41')&&article.includes('08:54'));
  if(id==='people'){
    for(const msg of ['这一时刻','125','1,286','486','3,752','第 500 条消息'])assert(article.includes(msg));
    assert(!/前后各|10 分钟/.test(article));
    assert.equal(await p.locator('.crew-peaks section').count(),2)
  }
  if(id==='record'){
    assert.equal(await p.locator('#stage .course').count(),4);
    await p.click('.record-signal.compass');
    assert.equal(await p.innerText('.record-signal'),'已校准');
    assert.equal(await p.locator('#stage table').count(),0);
    const boats=await p.locator('#stage .lanes').evaluateAll(lanes=>lanes.map(lane=>{
      const rect=lane.getBoundingClientRect(), bar=lane.querySelector('i').getBoundingClientRect();
      const sail=lane.querySelector('svg').getBoundingClientRect();
      const goal=rect.width*Number(lane.getAttribute('aria-valuenow'))/Number(lane.getAttribute('aria-valuemax'));
      return Math.abs(bar.width-goal)<1&&Math.abs(sail.left+sail.width/2-bar.right)<1&&sail.bottom<=rect.top;
    }));
    assert(boats.every(Boolean),'boats must sit at personal value / company high');
    for(const text of ['还差','35','49','4,206','3,578','268','176','191','155','92.7%','3,568'])assert(article.includes(text));
  }
  if(['topics','words','company'].includes(id)){
   assert((await p.textContent('#stage .chapter')).includes('网页与飞书'));
   assert.equal(await p.locator('#stage .scope').count(),0);
  }
  if(id==='topics'){
   assert(article.includes('年度话题')&&article.includes('SQL'));
   const mentions=p.locator('.mention-days span');
   assert.deepEqual(await mentions.allTextContents(),['Excel · 19 天','SQL · 9 天']);
   assert.equal((article.match(/周报/g)||[]).length,1);
   const positions=await assertStars(demoText.topics);
   const star=p.locator('.harbour button').nth(1);
   await star.click();
   assert.deepEqual(await assertStars(demoText.topics,[1]),positions);
   assert.equal(await p.locator('.starlight').count(),0,'no meteor with reduced motion');
   await assertScene('topics');
   await capture('topic-lit');
   await star.click();
   assert.deepEqual(await assertStars(demoText.topics),positions);
   assert.deepEqual(await mentions.allTextContents(),['Excel · 19 天','SQL · 9 天']);
  }
  if(id==='company'){
    await assertPost(demoCompany);
    await checkBottle(demoCompany,'phrases','你太蠢了','company-phrase');
    await checkBottle(demoCompany,'topics','翻译');
    await checkBottle(demoCompany,'phrases','再短一点');
  }
  if(id==='words')assert(article.includes('书写习惯')&&article.includes('帮我'));
  if(id==='words')assert(article.includes('26,408')&&article.includes('17 条消息')&&article.includes('1,316')&&article.includes('8 次'));
  if(id==='ports')assert(article.includes('网页端同期')&&article.includes('128 条')&&article.includes('246 条')&&!article.includes('Chat')&&article.includes('106 天')&&article.includes('21 天'));
  if(id==='rest'){
    for(const msg of ['2026.04.05','9 小时 37 分','09:22–18:59','09:22–19:06','29','176 条消息','2026.11.21','春节','清明节','劳动节','端午节','中秋节','国庆节'])assert(article.includes(msg));
    assert.equal(await p.locator('.day-note').count(),2);
    const dates=await p.locator('.day-note').evaluateAll(items=>items.map(item=>item.getBoundingClientRect().top));
    assert(Math.abs(dates[0]-dates[1])<1);
    assert.equal(await p.locator('.written strong').innerText(),'29');
    await click('comic0');assert((await p.getAttribute('.reply','alt')).includes('董事长'));await closed()
  }
  if(id==='words'){
    verifyExpressions(article);
    assert.equal(await p.locator('.stamp .quote-frequency').innerText(),'7 条消息');
    assert.equal(await p.locator('h1').innerText(),'年度口头禅');
    assert.equal(await p.locator('#stage .print .saying-rank').innerText(),'TOP 1');
    assert.deepEqual(await p.locator('#stage .other-phrases .saying-rank').allInnerTexts(),['TOP 2','TOP 3']);
    assert.equal(await p.locator('.other-phrases div').count(),2);
    assert.equal(await p.locator('.common-words span').count(),3);
    assert(article.includes('年度口头禅')&&article.includes('再短一点')&&article.includes('7 条消息'));
    assert(!article.includes('戒掉'));assert.equal(await p.locator('.actions button').count(),0)
  }
  if(id==='medal'){
    assert(article.includes('给今年存个档')&&!article.includes('下班'));
    assert.deepEqual(await p.locator('.log-totals b').allTextContents(),['92','628','14']);
    assert.equal(await p.locator('.actions button').count(),1);
  }
  if(id==='voice'){
    assert(article.includes('用户年度心声')&&article.includes('哪句说中了你？'));
    assert.equal(await p.textContent('.voice-rsi b'),'12');
    assert.equal(await p.locator('[data-boost]').count(),3);
    await p.click('[data-boost=holiday]');assert((await p.innerText('.voice-status')).includes('未提交'));
    await capture('voice-boost');await closed();
    await click('voice-write');assert(await p.isDisabled('[data-act=voice-send]'));
    await p.fill('#voice-message','希望下次能在对话里搜到上周发的文件');await capture('voice-write');
    await click('voice-send');assert((await p.innerText('.voice-result')).includes('未发送'));await closed()
  }
  if(id==='voice')for(let j=0;j<3;j++){
   assert(article.includes('想用全球旗舰模型')&&article.includes('O 社、A 社、G 社、X 社'));
   assert(await p.locator('.plea img').nth(j).evaluate(i=>i.src.startsWith('data:image/webp;')));
   await click('comic'+j);assert.equal(await p.locator('.reply').count(),1);if(j===2)assert((await p.getAttribute('.reply','alt')).includes('O 家同款'));await assertComic('.reply',['holiday','models','token'][j]);await capture('v'+j);await closed()
  }
  if(['rest','record','words','people','first','compass','clock','habit','topics','company'].includes(id)){
    await click('list');
    if(id==='rest'){
      assert.deepEqual(await navigationIds('.entries'),idx);
      await capture('contents');
    }
    await click('ledger');
    if(id==='rest'){
      const order=await p.locator('dialog.ledger details').evaluateAll(items=>items.map(el=>el.dataset.chapter));
      assert.deepEqual(order.filter(key=>['topics','words','company'].includes(key)),['topics','words','company']);
    }
    const opened=p.locator('dialog.ledger details[open]');
    assert.equal(await opened.count(),1);assert.equal(await opened.getAttribute('data-chapter'),id);
    const text=await opened.innerText();
    if(id==='rest'){
     assert(text.includes('9 小时 44 分钟')&&text.includes('2026.04.05')&&text.includes('清明节')&&text.includes('110 条'));
     await capture('appendix-rest')
    }
    if(id==='record'){
     assert.equal(await opened.locator('tbody tr').count(),4);assert(text.includes('3,568'));await capture('appendix-record')
    }
    if(id==='words')for(const [label,n] of [...demoText.phrases,...demoText.annualWords])assert(text.includes(label)&&text.includes(String(n)));
    if(id==='words')assert(text.includes('书写习惯')&&text.includes('再短一点')&&text.includes('指定回复格式')&&text.includes('1,316'));
    if(id==='people')assert(!text.includes('前后各')&&text.includes('这一时刻')&&text.includes('1,286')&&text.includes('4,080'));
    if(id==='first')assert(text.includes('106 天')&&text.includes('21 天')&&!/间隔|再次发消息/.test(text));
    if(id==='compass')assert(text.includes('09:00')&&text.includes('246'));
    if(id==='clock')assert(text.includes('06:41')&&text.includes('08:54'));
    if(id==='habit')assert(text.includes('2026.11.22')&&text.includes('178'));
    if(id==='topics'){
      for(const [name] of [...demoText.topics,...demoText.terms])assert(text.includes(name));
      assert(text.includes('13 天'));
    }
    if(['topics','words','company'].includes(id)){
      assert((await opened.locator('summary').textContent()).includes('网页与飞书'));
      for(const source of ['网页 Chat','网页 Coworks Pi','飞书 Pi（含群聊）','暂不含桌面端'])assert(text.includes(source));
      assert(!text.includes('样本输入'));
    }
    if(id==='company'){
      assert(text.includes('公司词云'));
      const headings=await opened.locator('h3').allTextContents();
      assert(headings.some(s=>s.includes('话题'))&&headings.some(s=>s.includes('口头禅')));
      const rows=await opened.locator('dl > div').evaluateAll(items=>items.map(row=>
        [row.querySelector('dt').textContent,row.querySelector('dd').textContent]));
      for(const {label,people} of companyEntries(demoCompany)){
        assert(rows.some(([k,v])=>k===label&&v===peopleText(people)),label+' in company appendix');
      }
      await capture('appendix-company');
    }
    await closed();await check(id)
  }
  if(id!=='medal')await p.click('.forward')
 }
 await click('save');const [down]=await Promise.all([p.waitForEvent('download'),p.click('.save a')]);assert(fs.statSync(await down.path()).size>30000);fs.copyFileSync(await down.path(),path.join(qa,'poster.jpg'));await closed();
 await p.click('.forward');await check('cover');
 await p.click('#menu');
 assert((await p.innerText('.music-credit')).includes('Carefree · Kevin MacLeod'));
 assert.equal(await p.locator('.music-credit a').last().getAttribute('href'),'https://creativecommons.org/licenses/by/4.0/');
 await p.click('.entries [data-go="voice"]');await check('voice');
 for(const [w,h] of [[320,568],[390,844],[1366,820]]){
   await p.setViewportSize({width:w,height:h});await p.goto(uri('card'));await capture('card-'+w);
   const els=p.locator('#report > details > summary');
   assert.equal(await els.count(),9);assert.equal(await p.locator('details[open]').count(),0);
   assert.equal(await p.locator('a').count(),1);
   for(let i=0;i<9;i++){await els.nth(i).click();assert.equal(await p.locator('details[open]').count(),1);await els.nth(i).click()}
   await p.click('#toggle');assert.equal(await p.locator('details[open]').count(),9);
   assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth+1));if(w===390){await p.evaluate(()=>window.scrollTo(0,0));await capture('card-all',{fullPage:true})}
   await p.click('#toggle');
   const toggle=async id=>p.click('[data-id="panel_'+id+'"] > summary');
   const part=id=>p.locator('[data-id="panel_'+id+'"]');
   const snap=async(id,key)=>{
     await part(id).evaluate(e=>e.scrollIntoView({block:'center'}));
     await part(id).screenshot({path:path.join(qa,key+'.jpg'),type:'jpeg',quality:96});
   };
   await toggle('topics');
   const shown=await part('topics').innerText();
   assert(shown.includes('网页与飞书')&&!shown.includes('网页 Chat'));
   assert(shown.includes('Excel · 19 天')&&shown.includes('SQL · 9 天')&&!shown.includes('周报 · 13 天'));
   const columns=await part('topics').locator('.grid .stack .md').allInnerTexts();
   assert.deepEqual(columns.flatMap(v=>v.split('\n')),demoText.topics.map(([t,c])=>t+' '+c+' 条'));
   assert(await part('topics').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
   await snap('topics','card-topics-'+w);
   await toggle('topics');
   await toggle('letter');
   assert((await part('letter').innerText()).includes('再短一点'));
   if(w===390)await snap('letter','card-letter');
   await toggle('letter');
   for(const [panel,children] of [['rest',['rest_holiday']],['voice',['voice_holiday','voice_models','voice_token']],['words',[]]]){
    await toggle(panel);
    if(panel==='words'){
      assert.equal(await part(panel).locator('details').count(),0);
      assert((await part(panel).innerText()).includes('网页与飞书'));
      verifyExpressions(await part(panel).innerText());
      assert(await part(panel).evaluate(e=>e.scrollWidth<=e.clientWidth+1));
      if(w===390)await snap(panel,'words-card-'+w);
    }
    if(panel==='voice')assert((await part('voice').innerText()).includes('用户年度心声'));
    if(w===390){
     await part(panel).evaluate(e=>e.scrollIntoView({block:'center'}));
     if(panel==='voice'){
       assert((await part('voice').innerText()).includes('O 社、A 社、G 社、X 社'));
       await snap(panel,'voice-wishes');
       await p.evaluate(()=>window.scrollTo(0,0));
     }
     await capture('card-'+panel,panel==='voice'?{fullPage:true}:{})
    }
    for(const child of children){
     const img=p.locator('.pic[data-id="'+child+'"]');
     const cheer='cheer_'+child.slice(6);
     if(panel==='voice'){
       const tag=part(cheer).locator('summary .tag');
       assert.equal(await tag.innerText(),'助力');
       assert(!await img.isVisible());await tag.click();
       assert(await img.isVisible());assert.equal(await p.locator('details[open]').count(),2);
       assert.equal(p.url(),uri('card'));assert(!await p.isVisible('#zoom'));
       assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
       if(w===390){
         await snap(cheer,cheer);
         if(child==='voice_holiday')await snap('voice','voice-expanded');
       }
     }
     await img.click();assert(await p.isVisible('#zoom'));assert.equal(p.url(),uri('card'));
     await assertComic('#zoom img',child.split('_')[1]);
     if(w===390)await capture('card-'+child);
     await p.keyboard.press('Escape');
     assert.equal(await p.locator('details[open]').count(),panel==='voice'?2:1);
     if(panel==='voice'){await toggle(cheer);assert(!await img.isVisible())}
    }
    await toggle(panel);
    assert.equal(await p.locator('details[open]').count(),0);
   }
   await p.click('a.primary_filled');await p.waitForSelector('.start');await check('cover')
 }
 const tenTiles=[];
 for(const key of ['ten','ten-private']){
   const dir=path.join(base,key);
   if(!fs.existsSync(path.join(dir,'full.html')))continue;
   const data=JSON.parse(fs.readFileSync(path.join(dir,'profile.json'),'utf8'));
   assert(data.demo&&data.total===10&&data.milestone===10);
   await p.goto(uri('full',dir));await p.setViewportSize({width:390,height:844});
   await see('people');await assertScene('people');
   const copy=await p.innerText('#stage');
   assert(copy.includes('第 10 条消息')&&copy.includes(data.moment)&&!copy.includes('前后各'));
   assert.equal(copy.includes('这一时刻'),key==='ten');
   if(key==='ten')assert.equal(await p.innerText('.crew-total .figure strong'),'9');
   else assert(copy.includes('128')&&!copy.includes('位同事'));
   await capture(key+'-people');
   await see('first');
   assert.equal(await p.locator('.visits time').count(),3);
   assert(!(await p.innerText('#stage')).includes('隔了'));
   await see('voice');assert.equal(await p.locator('.voice-rsi').count(),0);
   await see('peak');assert.equal(await p.locator('.envelopes .burst').count(),2);
   assert((await p.innerText('.share-label')).includes('全部'));
   if(key==='ten')await capture('ten-peak');
   await see('topics');
   await assertStars([['整理表格',3]]);
   assert.equal(await p.innerText('.mention-days span'),'Excel · 3 天');
   assert.equal(((await p.innerText('#stage')).match(/整理表格/g)||[]).length,1);
   if(key==='ten')await capture('ten-topics');
   await see('words');
   const words=await p.innerText('#stage');
   assert.equal(await p.locator('#stage .saying-rank').count(),0);
   assert(words.includes('常用开场')&&words.includes('帮我')&&words.includes('书写习惯')&&!words.includes('口头禅'));
   if(key==='ten'){await capture('ten-words');tenTiles.push('ten-people','ten-words')}
 }
 for(const key of ['small','one']){
  if(!fs.existsSync(path.join(qa,key,'full.html')))continue;
  await p.goto(uri('full',path.join(qa,key)));
  const labels=await p.evaluate(()=>pages.map(e=>e.id));
  if(key==='one')assert(!labels.includes('words')&&!labels.includes('peak'));
  assert.equal(await p.evaluate(()=>Boolean(art.flotilla)),labels.includes('people'));
  for(const id of labels){
    await see(id);
    await p.evaluate(()=>Promise.all([...document.querySelectorAll('#world .panel img')].map(i=>i.decode())));
    assert(!/undefined|NaN|null/.test(await p.innerText('body')));
    if(key==='one'&&id==='first'){
      assert.deepEqual(await p.locator('.visits a').evaluateAll(links=>links.map(a=>a.getAttribute('href'))),
        ['https://biv.uaes.com','https://biv.uaes.com/customized_service/ai_platform/api/v1/prism-desktop/download/latest']);
      assert((await p.innerText('#stage')).includes('统计期内'));
    }
    if(key==='one'&&id==='rest'){
      const solo=await p.innerText('#stage');
      assert(!solo.includes('相隔')&&solo.includes('劳动节')&&solo.includes('10:45'));
      assert.equal((solo.match(/2026\.05\.01/g)||[]).length,1);
      await click('list');await click('ledger');
      const data=await p.innerText('dialog.ledger details[open]');
      assert.equal((data.match(/2026\.05\.01/g)||[]).length,1);
      assert(data.includes('10:45'));await closed()
    }
    if(id==='topics'&&key==='small'){
      const total=await p.evaluate(()=>P.textTotal??P.chat);
      assert((await p.innerText('body')).includes('16 / '+total));
    }
    if(key==='small'&&['words','topics','first','ports'].includes(id)){
     for (const [width,height] of [[320,568],[390,844],[1366,820]]) {
       await p.setViewportSize({width,height});
       await see(id);
       if(id==='topics')await assertStars([['整理表格',3],['写周报',2],['排查代码问题',2]]);
       if(id==='first'){
         assert((await p.innerText('#stage')).includes('统计期内'));
         assert.equal(await p.locator('.time-together,.print').count(),0);
       }else if(id!=='topics'||await p.locator('.stamp').count()){
         const status=await p.evaluate(()=>{
           let el=document.querySelector('.stamp'),box=document.querySelector('.print');
           return [el.offsetWidth-box.clientWidth,el.offsetHeight-box.clientHeight,el.innerText]
         });
         assert(status[0]<4&&status[1]<4,JSON.stringify(status));
       }
       if(width===390)await capture('alt-'+id);
     }
    }
  }
  console.log(key,labels.length,'pages')
 }
 // Re-render embedded sample data without making external requests.
 const source=fs.readFileSync(path.join(base,'full.html'),'utf8');
 const patch=async fields=>{
   const data={...JSON.parse(fs.readFileSync(path.join(base,'profile.json'),'utf8')),...fields};
   await p.goto('about:blank');
   await p.setContent(source.replace(/const P=.*?, art=/,()=> 'const P='+JSON.stringify(data)+', art='));
   await p.waitForSelector('#opening',{state:'detached'});
 };
 await p.setViewportSize({width:320,height:568});
 await patch({late:'2026.10.12 18:59'});
 await see('clock');await assertScene('clock','daydesk');
 assert.equal(await p.locator('.lamp,.coffee').count(),0,'daytime clock must not show the night interaction');
 for(const [weekdays,text,top] of [[[17,17,17,13,10,10,8],'周一、周二、周三并列最多，各 17 天',3],[Array(7).fill(1),'一周七天并列最多，各 1 天',7]]){
   await patch({weekdays,firstByPort:{web:'2025.09.22 10:11',desktop:null,lark:null},windowSeconds:undefined});
   await see('compass');assert((await p.innerText('#stage')).includes(text));assert.equal(await p.locator('.chart .top').count(),top);
   await checkBarGeometry();
   if(top===3)await capture('tied-weekdays');
   await see('first');
   assert.deepEqual(await p.locator('.visits a').evaluateAll(links=>links.map(a=>a.getAttribute('href'))),
      ['https://biv.uaes.com/customized_service/ai_platform/api/v1/prism-desktop/download/latest','https://applink.feishu.cn/client/bot/open?appId=cli_aac9ae68e538dbea']);
   await capture('missing-ports');await see('people');assert(!(await p.innerText('#stage')).includes('这一时刻'));
 }
 await patch({first:null,met:null,previousWeb:null,firstByPort:{web:null,desktop:null,lark:'2026.01.16 16:34'},
   yearPort:'飞书端',milestone:1,webText:{topicChange:'先聊代码，再聊周报。',oneLine:'再短一点。'}});
 await see('first');assert((await p.innerText('#stage')).includes('统计期内'));
 assert.deepEqual(await p.locator('.visits a').evaluateAll(a=>a.map(x=>x.getAttribute('href'))),
   ['https://biv.uaes.com','https://biv.uaes.com/customized_service/ai_platform/api/v1/prism-desktop/download/latest']);
 await see('ports');assert(!(await p.innerText('#stage')).includes('去年'));
 await see('people');assert((await p.innerText('#stage')).includes('今年第一条消息'));
 await see('topics');assert((await p.innerText('#stage')).includes('先聊代码'));
 await see('letter');assert((await p.innerText('#stage')).includes('再短一点'));
 const sample=JSON.parse(fs.readFileSync(path.join(base,'profile.json'),'utf8'));
 // Partial coverage can exceed all web Chat messages. Legacy profiles retain their own denominator.
 for(const [textTotal,coverage,scope] of [[463,300,'网页与飞书'],[undefined,150,'网页 Chat'],[undefined,186,'网页 Chat']]){
   const total=textTotal??sample.chat,partial=coverage<total;
   const letter='这几页里，你说过「再短一点」。\n我记住了。';
   await patch({textTotal,webText:{coverage,topics:[['翻译',6],['写周报',5]],phrases:[['再短一点',3]],characters:720,letter}});
   for(const id of ['topics','words','letter']){
     await see(id);
     const caption=p.locator('#stage .scope');
     if(partial){
       assert.equal(await caption.innerText(),scope+' · 已分析 '+coverage+' / '+total+' 条');
       assert(!/年度话题|年度口头禅|累计输入/.test(await p.innerText('#stage')));
     }else{
       assert.equal(await caption.count(),0);
       if(id!=='letter')assert((await p.textContent('#stage .chapter')).includes(scope));
     }
     if(id==='letter')assert.equal(await p.innerText('#stage .letter'),letter);
   }
   await see('company');
   assert((await p.textContent('#stage .chapter')).includes(scope));
   assert.equal(await p.locator('#stage .scope').count(),0);
   await click('list');await click('ledger');
   for(const id of ['topics','words','company']){
     const entry=p.locator('dialog.ledger details[data-chapter="'+id+'"]');
     const body=await entry.textContent();
     assert((await entry.locator('summary').textContent()).includes(scope));
     assert.equal(body.includes('飞书 Pi'),textTotal!==undefined);
     assert.equal(body.includes(coverage+' / '+total),partial&&id!=='company');
   }
   await closed();
 }
 await patch({web:0,chat:0,lark:0,desktop:sample.total,textTotal:0,webText:{letter:'我在日志里记下了你的消息。\n共 92 天。'}});
 await see('letter');assert((await p.innerText('#stage .letter')).includes('92 天'));
 assert.equal(await p.locator('#stage .scope').count(),0);
 assert(!await p.evaluate(()=>pages.some(item=>['topics','words'].includes(item.id))));
 // A two-item review, with no legacy aliases, controls order. Omit repeated words in the reading view.
 await patch({webText:{coverage:16,phrases:[['换个方向试试',3],['先把顺序倒过来',5]],
     annualChars:[['序',16],['帆',12],['桨',4]],starter:['先把顺序倒过来',4]}});
 await see('words');
 assert.equal(await p.innerText('.stamp strong'),'换个方向试试');
 assert.equal(await p.innerText('.stamp .quote-frequency'),'3 条消息');
 assert.deepEqual(await p.locator('#stage .saying-rank').allTextContents().then(a=>a.sort()),['TOP 1','TOP 2']);
 assert.equal(await p.locator('.other-phrases div').count(),1);
 assert.equal(await p.locator('.pen-notes').count(),0);
 assert.deepEqual(await p.locator('.common-chars strong').allInnerTexts(),['帆','桨']);
 // The main scene stays compact. Its link opens the personal top ten.
 const moreSayings=Array.from({length:10},(_,i)=>['换个方向'+(i+1),13-i]);
 await patch({webText:{coverage:100,phrases:moreSayings,annualChars:[['图',25]]}});
 await see('words');
 assert.equal(await p.locator('.other-phrases div').count(),2);
 assert(!(await p.innerText('#stage')).includes('换个方向4'));
 await p.click('.more-sayings');
 const fullSayings=await p.innerText('dialog.ledger details[open]');
 for(const [text] of moreSayings)assert(fullSayings.includes(text));
 await closed();
 // An overlap affects the reading view, never the full measurements.
 await patch({webText:{coverage:sample.textTotal,topics:[['写周报',11],['翻译',11]],terms:[['周报',5],['Excel',3],['EXCEL',2]],
    phrase:['再改改',5],starter:['再改改',3],annualChar:['改',12],characters:321}});
 await see('topics');
 await assertStars([['写周报',11],['翻译',11]]);
 assert.equal(await p.locator('.topic-list .lead').count(),2);
 assert((await p.innerText('#stage')).includes('Excel'));
 assert.deepEqual(await p.locator('.mention-days span').allTextContents(),['Excel · 3 天']);
 await see('words');
 assert.equal(await p.locator('.pen-notes').count(),0);
 assert.equal(await p.innerText('.stamp strong'),'再改改');
 assert.deepEqual(await p.locator('#stage .saying-rank').allTextContents(),['TOP 1']);
 await click('list');await click('ledger');
 const appendix=await p.innerText('dialog.ledger details[open]');
 assert(appendix.includes('常用字')&&appendix.includes('12 次')&&appendix.includes('常用开场'));
 await closed();
 await patch({webText:{coverage:sample.textTotal,topics:[['写周报',12]],terms:[['周报',4]]}});
 await see('topics');await assertStars([['写周报',12]]);
 assert.equal(await p.locator('.mention-days').count(),0);
 // Without a separate keyword the leading topic still has its own star.
 const tiedTopics=[['整理表格',21],['排查代码问题',21],['做演示文稿',13],['翻译',6],['写周报',6]];
 await patch({webText:{coverage:sample.textTotal,topics:tiedTopics}});
 await see('topics');await assertStars(tiedTopics);
 // Long custom labels and large numbers need to fit without dropping a topic.
 const longTopics=Array.from({length:10},(_,i)=>['梳理季度经营情况报'+String.fromCharCode(65+i),1200-i]);
 await patch({textTotal:20000,webText:{coverage:18000,
   topics:longTopics,
   terms:[['Python',12],['数据处理',10],['跨行业研究',9]]}});
 await see('topics');
 await assertStars(longTopics);
 assert(await p.locator('main').evaluate(el=>el.scrollWidth<=el.clientWidth+2));
 assert((await p.innerText('#stage')).includes('18000 / 20000'));
 // Company aggregates are independent of whether the recipient has any personal chat text.
 const companyBase={people:2946,threshold:5};
 const ordinals=Array.from('一二三四五六七八九十');
 for(const companyLanguage of [undefined,{...companyBase,topics:[],phrases:[]}]){
   await patch({companyLanguage});
   assert.deepEqual(await p.evaluate(()=>pages.map(item=>item.id)),idx.filter(id=>id!=='company'));
   await see('topics');await click('list');await click('ledger');
   assert.equal(await p.locator('.ledger details[data-chapter=company]').count(),0);
   await closed();
 }
 for(const companyLanguage of [
   {...companyBase,topics:[['写周报',83]]},
   {...companyBase,topics:[['翻译',6]],phrases:[['继续',8],['展开',5]]},
   {...companyBase,topics:[],phrases:[['再短一点',1240],['说人话',746]]},
   {...companyBase,topics:ordinals.map((k,i)=>['梳理第'+k+'季度经营情况',1200-i]),
    phrases:ordinals.map((k,i)=>['请帮我把第'+k+'段再精简一点',1428-i])}
 ]){
   await patch({webText:undefined,companyLanguage});
   const chapters=await p.evaluate(()=>pages.map(item=>item.id));
   assert(!chapters.includes('topics')&&!chapters.includes('words')&&chapters.includes('company'));
   await see('company');await assertPost(companyLanguage);
   if(companyKinds(companyLanguage).length===2){
     const long=companyLanguage.phrases.length===10;
     if(long)await capture('company-long');
     await checkBottle(companyLanguage,'phrases',companyLanguage.phrases.at(-1)[0],long?'company-long-phrase':null);
   }else if(companyLanguage.phrases?.length){
     await checkBottle(companyLanguage,'phrases','说人话');
   }else{
     await checkBottle(companyLanguage,'topics','写周报');
   }
 }
 await patch({peakCount:48,burstCount:47,total:11230,days:182,weeks:31});
 await see('medal');assert(await p.locator('.log-totals').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
 await see('peak');assert.equal(await p.locator('.envelopes svg').count(),48);
 assert(await p.locator('main').evaluate(el=>el.scrollHeight<=el.clientHeight+3));
 await patch({burstStart:'2026.08.18 23:45',burstEnd:'24:00',webText:{characters:60}});
 await see('peak');assert.equal(await p.locator('.share-label').count(),0);
 assert(!(await p.innerText('#stage')).includes('半小时'));
 await see('words');assert((await p.innerText('#stage')).includes('60 字'));
 await patch({peakCount:61,total:2685,burstCount:10});
 await see('peak');assert.equal(await p.locator('.mail-bar').count(),1);
 assert.equal(await p.locator('.envelopes').count(),0);
 const atTop=sample.records.map(r=>({...r,value:r.max,gap:0}));
 await patch({records:atTop,restPeak:sample.holidayPeak});
 await see('record');
 assert.deepEqual(await p.locator('.race-head strong').allTextContents(),['已达纪录','已达纪录','并列第一','已达纪录']);
 assert(await p.locator('.lanes').evaluateAll(bars=>bars.every(b=>b.offsetWidth===b.querySelector('i').offsetWidth)));
 await see('rest');assert.equal(await p.locator('.day-note').count(),1);
 assert.equal(((await p.innerText('#stage')).match(/2026\.04\.05/g)||[]).length,1);
 await patch({records:null,maxima:null,companySize:null,others:null,firstByPort:undefined,holidayPeak:null,holidayDays:0,holidayNames:[]});
 await see('record');assert(!(await p.innerText('#stage')).includes('公司纪录'));
 await see('first');assert.equal(await p.locator('.visits a').count(),0);
 await see('rest');assert.equal(await p.locator('.holidays').count(),0);
 await p.goto(uri());await p.setViewportSize({width:844,height:390});await see('rest');
 for(const [width,height] of [[390,844],[320,568],[844,390],[1366,820]]){
   await p.setViewportSize({width,height});
   await p.evaluate(()=>fit());
   const copy=await p.innerText('#stage');
   assert.equal((copy.match(/2026\.11\.21/g)||[]).length,1);
   assert.equal(await p.locator('.written strong').innerText(),'29');
   await click('list');await click('ledger');
   assert.equal((await p.innerText('.ledger details[open]')).includes('9 小时 44 分钟'),true);
   if(width===1366)await capture('appendix-desktop');
   await p.locator('.ledger details[data-chapter="record"] summary').click();
   assert.equal(await p.locator('.ledger details[open]').count(),2);
   await p.evaluate(()=>document.querySelectorAll('.ledger details').forEach(d=>d.open=true));
   assert(await p.evaluate(()=>{const m=document.querySelector('.ledger');return m.scrollWidth<=m.clientWidth+2&&!/NaN|undefined|null/.test(m.innerText)}));
   await click('close');await check('rest');
 }
 assert.deepEqual(errors,[]);
 const grid=await browser.newPage({viewport:{width:1460,height:850}});
 const tiles=idx.map(id=>'390-'+id);
 for(const [k,g,w,cols] of [['accessories',['390-letter','390-rest','390-record','390-people'],320,4],['new-look',['390-first','390-peak','390-medal'],350,3],['pair',['390-words','390-voice'],350,2],['voice-options',['cheer_holiday','cheer_models','cheer_token'],316,3],['preview',tiles,244,4],['island-record',['390-rest','390-record'],350,2],['language',['390-topics','390-words','390-company'],350,3],['moments',['390-people','390-words',...tenTiles],316,2],['update',['390-people','390-words',...tenTiles.slice(0,1)],318,tenTiles.length?3:2],['triptych',['390-rest','390-people','390-record','390-words'],296,4],['stitch-day',['390-cover','390-ports','390-peak','390-clock'],296,4],['desktop',['1366-rest','1366-habit','1366-people','1366-record'],666,2],['overview',idx.map(id=>'1366-'+id),442,3]]){
  const s=g.map(name=>'<img src="data:image/jpeg;base64,'+fs.readFileSync(path.join(qa,name+'.jpg')).toString('base64')+'">').join('');
  await grid.setContent('<body style="margin:0;"><main style="padding:16px;width:max-content;display:grid;grid-template-columns:repeat('+cols+','+w+'px);gap:16px;background:#dae3ed"><style>img{width:100%;border-radius:3px}</style>'+s+'</main>');
  await grid.locator('main').screenshot({path:path.join(qa,k+'.jpg'),type:'jpeg',quality:95});
 }
 const cards=['holiday','models','token'].map(k=>'<img width="427" style="display:block;height:auto" src="data:image/jpeg;base64,'+fs.readFileSync(path.join(__dirname,'card/images',k+'.jpg')).toString('base64')+'">').join('');
 await grid.setContent('<body style="margin:0"><main style="width:max-content;display:flex;align-items:center;gap:16px;background:#e3eef7;padding:18px;">'+cards+'</main>');
 await grid.locator('main').screenshot({path:path.join(qa,'comic-gallery.jpg'),type:'jpeg',quality:95});
 await grid.close();
 await p.emulateMedia({reducedMotion:'no-preference'});
 await view(390,844);
 await click('start');await check('first');await p.waitForTimeout(500);
 assert((await p.locator('.copy').evaluate(b=>parseFloat(getComputedStyle(b).fontSize)))>=14);
 assert.equal(await p.locator('[data-explore=take]').count(),0);
 await p.evaluate(()=>go('habit'));await p.waitForTimeout(1460);await capture('moving-route');
 await p.evaluate(()=>go('clock'));await p.waitForTimeout(870);await capture('moving-clock');
 await p.evaluate(()=>go('record'));await p.waitForTimeout(1450);
 assert(await p.locator('.lanes').evaluateAll(bars=>bars.every(b=>{
   const sail=b.querySelector('svg').getBoundingClientRect();
   return Math.abs(sail.left+sail.width/2-b.querySelector('i').getBoundingClientRect().right)<1;
 })));
 await see('topics');
 await p.locator('.harbour button').first().click();
 await p.waitForSelector('.harbour.alight .starlight',{state:'attached'});
 await p.waitForSelector('.starlight',{state:'detached'});
 await p.evaluate(()=>go('voice'));await p.waitForTimeout(865);await capture('moving-voice');
 await p.click('#menu');await p.click('.entries [data-go=medal]');await check('medal');
 await p.click('.forward');await check('cover');
 assert.deepEqual(errors,[]);await p.close();console.log('Interactive checks passed')
}
(async()=>{const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||undefined});try{await run(browser)}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1})
