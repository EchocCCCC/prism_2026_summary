'use strict';
const dialog=$('paper'),stage=$('stage'),foot=$('foot'),root=document.body;
const effects=!matchMedia('(prefers-reduced-motion: reduce)').matches;
let at=0, playing=false, canAuto=true, flipTimer=0, notifyTimer;

const world=$('world'),peek=$('peek'),mobile=matchMedia('(max-aspect-ratio: 11/10)');
if(P.demo)$('demo').textContent='模拟数据';
const cover=`<div class="hero"><div class="cover-text">
 ${opening.querySelector('.cover-text').innerHTML}
 <p>${P.weeks>1?'最长连续使用 <b>'+n(P.weeks)+' 周</b>，周周见':'今年，我们从'+esc(P.yearPort)+'出发'}</p>
 </div>${act('start','<kbd>Enter ↵</kbd> 开船','start')}</div>`;
let clockChoice='late',afterHours=darkAt(P.late);
if(art.shores?.daydesk)art.daydesk=art.shores.daydesk;
// Each background uses picture coordinates. Values are rendered as live type in the illustration.
// Each scene uses a full original. Alternative views are separate files.
const scenes={
 cover:['surf','sky'],first:['pier','sky'],ports:['deck','sky'],habit:['diary','paper'],
 compass:['alarms','paper'],clock:clockScene(),rest:['cove','sky'],
 peak:['inbox','paper'],people:['flotilla','sky'],record:['ascent','sky'],topics:['stargaze','midnight'],company:['postsea','sky'],
 words:['airwaves','sky'],voice:['pinboard','sky'],letter:['letterdesk','sand'],medal:['laurels','sky']
};
function landscape(id){
 const [file]=scenes[id],frame=document.createElement('div');
 frame.className='land scene-'+id;
 function panel(name,extra=''){
   const el=document.createElement('div'),img=new Image();
   el.className='panel full tile-'+name+extra;
   img.alt='';img.draggable=false;img.src=art[name];el.append(img);frame.append(el)
 }
 panel(file);
 if(['cover','first','ports'].includes(id))panel(file+'up',' vertical');
 if(id==='voice')panel('postcards',' vertical');
 if(file==='watchlight')panel('lamplit',' coffee');
 return frame
}
function hang(item){
 const id=item.id,fig=stage.querySelector('.figure'),seat=stage.querySelector('.mount');
 if(!fig)return;
 // Coordinates of the blank objects inside each panorama, relative to the full artwork.
 const slots={
  ports:[77.9,39.6,23.6,24.4,0,'全年',''],
  habit:[56,42,39.3,33,0,'最长连续使用',''],
  compass:[49.6,65.2,29,14.6,0,'',''],
  clock:afterHours?[50,16.8,70,18.5,0,'','']:[50,16.9,46,15,0,'',''],
  peak:[52.2,66.2,46,31.8,0,'单日最多',P.peakDay],
  words:[47.7,22.6,71,23.7,-1,'','']
 };
 const slot=slots[id];if(!slot)return;
 const [x,y,w,h,angle,pre,post]=slot;
 seat.innerHTML=`<div class="print" style="--cx:${x}%;--cy:${y}%;--fw:${w}%;--fh:${h}%;--slant:${angle}deg"><div class="stamp">${pre?'<small>'+esc(pre)+'</small>':''}<div class="inked"></div>${post?'<small>'+esc(post)+'</small>':''}</div></div>`;
 seat.querySelector('.inked').append(fig);
 const word=fig.querySelector('strong');
 if(id==='words'){
   if(phrase)seat.querySelector('.print').insertAdjacentHTML('beforeend',sayingRank(1));
   if(quoteFrequency){
     const caption=document.createElement('span');
     caption.className='quote-frequency';
     caption.textContent=quoteFrequency;
     seat.querySelector('.stamp').append(caption);
   }
   const lines=speechLines(word.textContent);
   if(lines.length>1)word.replaceChildren(lines[0],document.createElement('br'),lines[1]);
 }
}
function setScene(id,instant){
 const [,theme]=scenes[id];
 root.dataset.theme=theme;root.classList.remove('awake');
 const backing=id==='letter'?art.stationery:['words','people','medal'].includes(id)?art.seaweave:null;
 if(backing)world.style.setProperty('--backing','url("'+backing+'")');
 else world.style.removeProperty('--backing');
 const next=landscape(id),old=world.lastElementChild;
 if(old)world.replaceChildren(old);
 world.append(next);
 if(!instant&&effects&&old){
   const a=next.animate([{opacity:0},{opacity:1}],{duration:470,easing:'ease-out'});
   a.onfinish=()=>old.remove()
 }else old?.remove()
}
function openLamp(){
 const open=root.classList.toggle('awake');
 const btn=document.querySelector('.lamp');
 if(btn){
  btn.setAttribute('aria-pressed',open);
  btn.setAttribute('aria-label',open?'回到窗外':'敲一敲窗');
  btn.querySelector('span').textContent=open?'在呢。咖啡还热着。':'船长，还在吗？';
 }
}
const chapters=pages.map((v,i)=>`<button data-go="${v.id}" class="stop" aria-label="${pad(i)} ${esc(v.label)}"><i></i></button>`);
foot.innerHTML=`<button class="back" data-act="prev" aria-label="上一页">${right}</button><div class="stops">${chapters.join('')}</div><button class="forward" data-act="next" aria-label="下一页">${right}</button><output id="meter"></output>`;
const stops=[...foot.querySelectorAll('.stop')], prev=foot.querySelector('.back'), forward=foot.querySelector('.forward');
function clearLens(){
 peek.hidden=true;peek.replaceChildren();
 stops.forEach(el=>el.style.removeProperty('--heat'));
 foot.classList.remove('engaged')
}
function point(el){
 if(!el||el.disabled)return;
 const index=el===prev?at-1:el===forward?(at+1)%pages.length:stops.indexOf(el);
 if(index<0)return;
 const item=pages[index];
 foot.classList.add('engaged');
 for(let i=0;i<stops.length;i++)stops[i].style.setProperty('--heat',Math.exp(-.46*Math.pow(i-index,2)).toFixed(3));
 const b=el.getBoundingClientRect();
 peek.replaceChildren(landscape(item.id));
 const label=document.createElement('span');label.textContent=pad(index)+'   '+item.label;
 peek.append(label);peek.hidden=false;peek.style.top=Math.max(64,Math.min(innerHeight-64,b.top+b.height/2))+'px'
}
for(const el of [prev,...stops,forward]){
 el.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')point(el)});
 el.addEventListener('focus',()=>{if(el.matches(':focus-visible'))point(el)})
}
foot.addEventListener('pointerleave',clearLens);foot.addEventListener('focusout',clearLens);
function nav(){
 clearLens();prev.disabled=!at;
 const next=pages[at+1];
 forward.setAttribute('aria-label',next?'下一页':'再次阅读');
 stops.forEach((el,i)=>{
   if(i===at)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
   el.classList.toggle('past',i<at)
 });
 $('meter').innerHTML='<b>'+pad(at)+'</b><span> / '+pad(pages.length-1)+'</span>'
}
function message(txt){
 clearTimeout(notifyTimer);$('note').textContent=txt;$('note').hidden=false;
 notifyTimer=setTimeout(()=>$('note').hidden=true,2300)
}
function sound(want){
 playing=VoyageSound.set(want,()=>{
   sound(false);
   message('当前浏览器暂时无法播放音乐')
 });
 $('sound').setAttribute('aria-pressed',String(playing));$('sound').setAttribute('aria-label',playing?'暂停音乐':'开启音乐');
 if(want&&!playing)message('当前浏览器暂时无法播放音乐')
}
function pop(title,html,cls=''){
 dialog.querySelector('.heading .uncork')?.remove();
 dialog.className=cls;$('subject').textContent=title;$('inside').innerHTML=html;dialog.scrollTop=0;
 if(!dialog.open)dialog.showModal();
 dialog.querySelector('.heading button').focus({preventScroll:true})
}
const denoted=item=>partialText&&['words','topics','letter'].includes(item.id)?
 `<small class="scope">${textScope} · 已分析 ${esc(W.coverage)} / ${esc(textTotal)} 条</small>`:'';

// Coordinates are relative to each woven scene, not the browser window.
// A short report can omit scenes. Only count stitches that are reachable.
const stitches={
 first:['工牌',64.8,71.1,45.8,83.6],
 habit:['笔筒',91.1,74.9],
 rest:['电脑贴纸',77.05,61.0],
 peak:['信箱',91,77.3]
};
// Only the island desk has a stitched U. Both hours share the same laptop.
if(art.studio?.dutyplace){
 stitches.habit=['笔筒',89.4,87.8];
 stitches.clock=['工位电脑',49.5,79.8];
}
const foundStitches=new Set();
const stitchCount=pages.filter(page=>stitches[page.id]).length;
// Take the starting position from the stitched badge in the current orientation.
function unfoldPass(){
 const pass=stage.querySelector('.boarding-pass'),pin=stage.querySelector('.thread-u');
 if(!pass||!pin||!effects)return;
 pass.getAnimations().forEach(a=>a.cancel());
 const a=pin.getBoundingClientRect(),b=pass.getBoundingClientRect();
 const dx=a.left+a.width/2-b.left-b.width/2,dy=a.top+a.height/2-b.top-b.height/2;
 pass.animate([
   {opacity:0,transform:`translate(${dx}px,${dy}px) scale(.13) rotate(-12deg)`},
   {opacity:1,offset:.24},
   {transform:'translate(0,0) scale(1.035) rotate(1.4deg)',offset:.8},
   {opacity:1,transform:'none'}
 ],{duration:820,easing:'cubic-bezier(.2,.76,.3,1)',fill:'backwards'});
}
function zoomPass(button,expanded){
 button.setAttribute('aria-pressed',String(expanded));
 button.title=expanded?'缩小工牌':'放大工牌';
}
function mountStitch(seat,id){
 const [label,x,y,mx=x,my=y]=stitches[id];
 const pin=document.createElement('button');
 pin.type='button';pin.className='thread-u';pin.dataset.stitch=id;
 pin.style.cssText='--x:'+x+'%;--y:'+y+'%;--mx:'+mx+'%;--my:'+my+'%';
 pin.setAttribute('aria-label',label+'上的 U');
 pin.setAttribute('aria-pressed',String(foundStitches.has(id)));
 pin.onclick=()=>{
   if(id==='first'&&earlyMeet){
     zoomPass(stage.querySelector('.boarding-pass'),false);
     unfoldPass();
   }
   foundStitches.add(id);
   pin.setAttribute('aria-pressed','true');
   message(foundStitches.size===stitchCount?'U 都找齐了！去'+byId('medal').label+'领「联合寻宝员」勋章吧':label+'上的 U　'+foundStitches.size+' / '+stitchCount);
 };
 seat.append(pin);
 return pin;
}
function bindIllustration(id){
 const seat=stage.querySelector('.mount');
 if(!seat)return;
 if(stitches[id])mountStitch(seat,id);
 if(id==='first'&&earlyMeet){
   const pass=stage.querySelector('.boarding-pass');
   pass.onclick=()=>zoomPass(pass,pass.getAttribute('aria-pressed')!=='true');
   pass.onblur=()=>zoomPass(pass,false);
 }
 if(id!=='ports')return;
 // The laptop and wheel use the same artwork coordinates in both orientations.
 const wheel=document.createElement('button');
 wheel.type='button';wheel.className='helm';
 wheel.setAttribute('aria-label','转动船舵，依次查看各端消息数');
 wheel.innerHTML='<svg aria-hidden="true" viewBox="-112 -112 224 224" preserveAspectRatio="none">'+
   '<circle r="58" stroke-dasharray="53 129.21"/><circle r="18" stroke-dasharray="16 40.55"/></svg>';
 seat.append(wheel);
}
function go(id,instant=false){
 const idx=pages.findIndex(p=>p.id===id);
 if(idx<0)return;
 const rev=idx<at;
 at=idx;const item=pages[idx];
 if(document.activeElement?.closest('#stage'))document.activeElement.blur();
 if(dialog.open)dialog.close();
 $('note').hidden=true;root.className=at?'reading':'cover';root.dataset.page=id;$('demo').hidden=!P.demo;
 if(location.hash!=='#'+id)try{history.replaceState(null,'','#'+id)}catch{}
 setScene(id,instant);nav();
 if(!at)stage.innerHTML=cover;
 else if(id==='topics'||id==='company')openOcean(item);
 else{
  const showScope=id==='company'||(['topics','words'].includes(id)&&W.coverage>0&&!partialText);
  const chapter=id==='words'&&quote?'广播站':id==='company'?'全公司':item.label;
  stage.innerHTML=`<article class="spread">
   <section class="copy"><div class="mount"></div><div class="prose">
    <div class="chapter"><i>${pad(at)}</i><span>${chapter}${showScope?' · '+textScope:''}</span></div>
    <h1>${item.title}</h1>
    <div class="story">${item.body}</div>${denoted(item)}
    <div class="actions">${item.actions}</div>
   </div></section></article>`;
  hang(item);bindIllustration(id)
 }
 if(id==='voice')annualVoice.bind();
 if(id==='clock'){
  bindClockMoments();
  if(afterHours)stage.insertAdjacentHTML('beforeend','<button class="lamp" data-act="knock" aria-label="敲一敲窗" aria-pressed="false"><span>船长，还在吗？</span></button>');
 }
 if(id==='cover')stage.insertAdjacentHTML('beforeend','<button class="ride" data-act="ride" aria-label="乘 Enter 键开船"></button>');
 bindPlay(id);
 bindKeepsake(id);
 bindHelm(id);
 stage.scrollTop=0;fit();
 if(id==='first'&&earlyMeet)unfoldPass();
 if(!instant){
  VoyageSound.chime(at);
  if(effects){
   const mode={duration:585,easing:'cubic-bezier(.16,1,.3,1)',fill:'backwards'};
   [...stage.querySelectorAll('.chapter,h1,.story>*,.actions,.edition,.stamp')].forEach((el,i)=>{
     if(el.matches('h1:has(.boarding-pass)'))return;
     if(el.closest('.ocean-page')){
       // Allow taps at their final coordinates even during page entry.
       el.animate([{opacity:0},{opacity:1}],{duration:360,easing:'ease-out'});
     }else{
       el.animate([{opacity:0,transform:'translateY('+(rev?-26:26)+'px)'},{opacity:1,transform:'none'}],{...mode,delay:Math.min(i*58,340)});
     }
   });
   const number=['topics','ports'].includes(id)?null:stage.querySelector('.figure strong');
   if(number&&/^[0-9,]+$/.test(number.textContent)){
     const final=number.textContent,value=Number(final.replaceAll(',','')),start=performance.now();
     function count(t){
       if(!number.isConnected)return;
       const progress=Math.min(1,Math.max(0,(t-start)/735));
       number.textContent=n(Math.round(value*(1-(1-progress)**3)));
       if(progress<1)requestAnimationFrame(count);else {number.textContent=final;fit()}
     }
     requestAnimationFrame(count)
   }
  }
 }
}
function fit(){
 const prose=stage.querySelector('.prose');
 if(!prose){fitOcean();return;}
 const h=stage.clientHeight,w=stage.clientWidth,id=root.dataset.page,port=mobile.matches;
 const sizing=root.style;
 root.classList.remove('snug','crisp','tiny');
 const voice=id==='voice',clock=id==='clock';
 const speech=port&&id==='words';
 if(speech)sizing.setProperty('--ph','0px');
 const extent=port?(id==='company'?h*.58:voice?h*.86:clock?h*.50:id==='first'?h*.52:h*.53):h*(id==='letter'?.82:.76);
 for (const c of ['snug','crisp','tiny']){
   if(prose.offsetHeight<=extent)break;
   root.classList.add(c)
 }
 // Leave the entire dynamic illustration visible even on a 320px-wide phone.
 if(port){
   const available=h-prose.offsetHeight-Math.max(59,h*.09)-(speech?h*.05:0);
   const ratio={company:.8,rest:.97};
   const wanted=Math.min(w*(ratio[id]||1),h*.534);
   const low=Math.min(w*.56,h*(['record','rest'].includes(id)?.24:.32));
   sizing.setProperty('--ph',Math.round(Math.max(low,Math.min(available,wanted)))+'px');
   if(speech){
    const space=prose.querySelector('.quote-space');
    sizing.setProperty('--quote-y',(prose.offsetTop+space.offsetTop)+'px');
   }
 }
 fitStamp();
}
function fitStamp(){
 const box=stage.querySelector('.print'),mark=box?.firstElementChild;
 if(mark){
   mark.style.fontSize='100px';
   const caption=mark.querySelector('.quote-frequency');
   const ink=caption?mark.querySelector('.inked'):mark;
   const available=box.clientHeight-(caption?.offsetHeight||0);
   const approx=Math.min(box.clientWidth/Math.max(ink.scrollWidth,1),available/Math.max(ink.scrollHeight,1));
   let v=Math.min(320,Math.max(10,100*approx));
   mark.style.fontSize=v+'px';
   // Some short labels have a minimum text size. Re-measure after the first fit.
   for(let i=0;i<5;i++){
     const f=Math.min(box.clientWidth/mark.offsetWidth,box.clientHeight/mark.offsetHeight);
     if(f>=.998)break;
     v*=f*.982;
     mark.style.fontSize=v+'px'
   }
 }
}
function turn(step){
 if(dialog.open)return;
 if(at===0&&step>0){startReading();return}
 if(pages[at+step])go(pages[at+step].id)
}
function startReading(){if(canAuto){sound(true);canAuto=false}helmLaunch();go('first')}
function list(){
 const musicCredit='<small class="music-credit">配乐 <a href="https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1400037" target="_blank" rel="noopener noreferrer">Carefree · Kevin MacLeod</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a> · 首尾交叠循环</small>';
 pop('航海目录',act('ledger',svg('sail')+'<span>数据附页</span>'+right,'open-ledger')+'<div class="entries">'+pages.map((v,i)=>jump(v.id,'<b>'+pad(i)+'</b>'+v.label,i===at?'here':'')).join('')+'</div>'+period+musicCredit,'contents')
}
const strips=[
 ['申请多休几天假','船长，能帮大伙儿多请几天假吗？','我只是个船长，不是董事长。<br>我的也没批。'],
 ['想用全球旗舰模型','申请单上写着 O / A / G / X。船长刚盖完章，海鸥警官就到了。','等一下！我说的是合理，没说合法啊！'],
 ['Token 无限供应','周五 17:59，无限额度的金币快淹没船长了。','领导说「周一要用，搞个 O 家同款！」<br>电脑上弹出「今日额度已用完」。船长问「这个弹窗，能给我留着吗？」']
];
function comic(idx){
 const [name,a,b]=strips[idx];
 pop(name,'<img class="reply" alt="'+esc((a+' '+b).replaceAll('<br>',' '))+'" src="'+art.replies[idx]+'">','strip')
}
async function save(){
 const g=souvenirSheet(),c=g.canvas;
 const img=new Image();img.src=art.surfup;
 await Promise.all([souvenirPaper(g),img.decode()]);
 // Keep the entire surfboard in frame and allow room above the feather.
 const inset=76,w=c.width-2*inset,h=c.height-2*inset;
 const height=w*img.naturalHeight/img.naturalWidth;
 g.save();g.beginPath();g.roundRect(inset,inset,w,h,15);g.clip();
 g.drawImage(img,inset,inset+h-height,w,height);g.restore();
 const line=(t,y,font,col='#0c3261')=>{g.fillStyle=col;g.textAlign='center';g.font=font;g.fillText(t,c.width/2,y+inset,w-74)};
 line('P R I S M    /    2 0 2 6    航 海 日 志',85,'bold 38px sans-serif');
 line('同行 '+n(P.days)+' 天',230,'bold 136px '+getComputedStyle(root).fontFamily);
 line(n(P.total)+' 条消息'+(P.weeks>1?'   ·   最长连续使用 '+n(P.weeks)+' 周':''),318,'bold 49px sans-serif','#8c3217');
 line(range+(P.demo?'   ·   模拟数据':''),382,'32px sans-serif');
 const uri=c.toDataURL('image/jpeg',.95);pop('你的年度海报','<img class="poster" alt="年度航海日志 · 使用 '+n(P.days)+' 天" src="'+uri+'"><a class="pick" download="PRISM-2026-航海日志.jpg" href="'+uri+'">下载海报 '+right+'</a>','save');
}
function perform(cmd){
 if(/^comic[012]$/.test(cmd))return comic(+cmd.slice(-1));
 switch(cmd){
   case 'start':case 'ride':startReading();break;
   case 'knock':openLamp();break;
   case 'prev':turn(-1);break;
   case 'next':if(at===pages.length-1)go('cover');else turn(1);break;
   case 'list':list();break;
   case 'ledger':pop('数据附页',ledgerContent(pages[at].id),'ledger');break;
   case 'audio':canAuto=false;sound(!playing);break;
   case 'close':dialog.close();break;
   case 'save':save().catch(()=>message('图片生成失败，请在浏览器中重新打开。'));break;
 }
}
document.addEventListener('click',e=>{
 let b=e.target.closest('button');
 if(!b){if(e.target===dialog) {let rc=dialog.getBoundingClientRect();if(e.clientX<rc.left||e.clientY<rc.top||e.clientX>rc.right||e.clientY>rc.bottom)dialog.close()}return}
 if(b.dataset.go){if(!at&&b.dataset.go==='first')startReading();else go(b.dataset.go)}else perform(b.dataset.act||b.dataset.explore)
});
document.addEventListener('keydown',e=>{
 if(dialog.open||e.metaKey||e.altKey||e.ctrlKey||e.target.closest?.('input,textarea,[data-scene-drag]')||e.repeat)return;
 if(e.key==='Escape'&&stage.querySelector('.boarding-pass[aria-pressed=true]')){
   zoomPass(stage.querySelector('.boarding-pass'),false);
   return;
 }
 if(root.classList.contains('awake')&&e.key==='Escape'){openLamp();return}
 if(e.key==='Enter'&&!e.target.closest('button,a,input')){
   if(!at)startReading();
   else if(root.dataset.page==='clock'&&afterHours)openLamp();
   else turn(1);e.preventDefault();return;
 }
 if(['ArrowRight','ArrowDown','PageDown'].includes(e.key))turn(1);
 else if(['ArrowLeft','ArrowUp','PageUp'].includes(e.key))turn(-1);
 else if(e.key==='Home')go('cover');else if(e.key==='End')go('medal');else return;
 e.preventDefault()
});
let start=null;
document.addEventListener('touchstart',e=>{
 const t=e.touches[0];start=(!dialog.open&&!e.target.closest?.('input,textarea,[data-scene-drag]')&&e.touches.length===1)?[t.clientX,t.clientY,stage.scrollTop]:null
},{passive:true});
document.addEventListener('touchend',e=>{
 if(!start||!e.changedTouches.length)return;
 const t=e.changedTouches[0],dx=start[0]-t.clientX,dy=start[1]-t.clientY;
 const horizontal=Math.abs(dx)>Math.abs(dy);
 if(horizontal||stage.scrollHeight<=stage.clientHeight+3||(dy<0&&start[2]<=0)||(dy>0&&stage.scrollHeight-stage.clientHeight-start[2]<2)){
  const d=horizontal?dx:dy;if(Math.abs(d)>50)turn(Math.sign(d))
 }
 start=null
},{passive:true});
let rolling=0;
document.addEventListener('wheel',e=>{
 if(dialog.open||e.ctrlKey||Math.abs(e.deltaY)<2)return;
 const now=performance.now();
 if(now<flipTimer){flipTimer=now+210;return}
 if(e.deltaY<0&&stage.scrollTop>0||e.deltaY>0&&stage.scrollTop+stage.clientHeight+2<stage.scrollHeight)return;
 if(Math.sign(rolling)!==Math.sign(e.deltaY))rolling=0;
 rolling+=e.deltaY*(e.deltaMode?20:1);
 if(Math.abs(rolling)>58){turn(Math.sign(rolling));flipTimer=now+620;rolling=0}
},{passive:true});
window.addEventListener('resize',()=>{clearLens();fit()});
function enter(){
 const start=location.hash==='#writing'?'words':location.hash.slice(1);
 go(byId(start)?start:'cover',true);

}
window.addEventListener('hashchange',enter);
enter();
document.fonts.ready.then(fit);
