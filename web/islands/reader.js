// An optional transport for the regular report. The original reader continues
// to build every chapter. No metric or private data is copied into the voyage.
const mountChapter=go,key=window.chartKey;
// A single parsed declaration for the bottle sprite. Re-evaluating a 700 kB
// custom property on every bottle can stall the camera by half a second.
const sheet=document.createElement('style');
sheet.textContent=(art.bottles?'.sea-post .sewn{background-image:url("'+art.bottles+'")}':'')+
 '#peek .scene-medal .panel img{content:url("'+art.shores.treasure+'");object-fit:contain;background:linear-gradient(#acf 0%,#d8faff 65%,#28b6d3 66%)}';
document.head.append(sheet);
for(const [id,name] of [['rest','休息日'],['medal','宝藏岛'],['peak','消息高峰'],['clock','消息时刻'],['compass','一周节奏'],['habit','每月消息']]){
 const item=byId(id);
 if(!item)continue;
 item.label=name;
 const i=pages.indexOf(item);
 stops[i].setAttribute('aria-label',pad(i)+' '+name);
}
const lens=document.createElement('button');
const wash=document.createElement('div');
wash.id='shore-wash';wash.setAttribute('aria-hidden','true');surface.after(wash);
lens.id='shore-view';lens.type='button';lens.setAttribute('aria-pressed','false');
lens.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path/></svg><span></span>';
document.querySelector('.tools').prepend(lens);
const home=()=>root.dataset.page;
const live=id=>id==='rest'||id==='medal';
const clock=()=>performance.now()/1000;
let loaded=false,request=0,started=0,when=0,flight=null,near=1,quietAt=-5,lastDraw=-1;
let idleTrip=null;
function measure(){
  compose(home());
  if(byDesk(home()))placeDesk(home());
  if(onSet(home()))placeScenery(home());
  if(!live(home()))return;
  const r=rig(3,clock(),idleTrip),seat=stage.querySelector('.mount');
  if(home()==='medal'){
   treasureLens(r,1);
   const p=r.treasure;
   locate(seat,p.x-.5*p.w,p.y-2/3*p.w,p.w,2/3*p.w);
  }else{
   beachLens(r,1);
   const p=r.holiday,w=min(p.w*.139,portrait?W*.219:H*.215);
   const x=p.x+.038*p.w-w*.34;
   locate(seat,x,p.y-p.w*.072-w*.62,w,w*.667);
  }
}
function locate(node,x,y,w,h){
 const parent=node.offsetParent||stage, b=parent.getBoundingClientRect();
 node.style.cssText='position:absolute;right:auto;bottom:auto;width:'+w+'px;height:'+h+'px;left:'+(x-b.left)+'px;top:'+(y-b.top)+'px;overflow:visible';
}
function extras(id){
 updatePlaces(id);
 if(id==='medal'){
   const prose=stage.querySelector('.prose'),collect=stage.querySelector('.ks-gold');
   const label=document.createElement('button');
   label.type='button';
   label.className='pick treasure-link';
   label.innerHTML='领取纪念证书 '+right;
   label.setAttribute('aria-haspopup','dialog');
   prose.querySelector('[data-act=save]').setAttribute('aria-haspopup','dialog');
   label.onclick=()=>collect.click();
   prose.querySelector('.actions').append(label);
 }
}
function lensLabel(){
 const id=home(),wide=near<.5;
 const backName=({rest:'回到吊床',medal:'回到宝箱',clock:afterHours?'回到工位':'回到本页'})[id]||'回到本页';
 lens.hidden=id==='cover';
 lens.querySelector('span').textContent=wide?backName:(id==='clock'&&afterHours?'看楼外':'看全岛');
 lens.title=lens.querySelector('span').textContent;
 lens.setAttribute('aria-label',lens.title);
 lens.querySelector('path').setAttribute('d',!wide?'M9 3H3v6m12-6h6v6M3 15v6h6m6 0h6v-6':'M3 9h6V3m6 0v6h6M3 15h6v6m6 0v-6h6');
 lens.setAttribute('aria-pressed',String(wide));
 root.toggleAttribute('data-panorama',wide);
 root.toggleAttribute('data-moon',wide&&!dayAt(id));
}
function still(time){
 if(!loaded||flight)return;
 if(near===0||live(home())){
   const r=rig(leap.rest+.41+max(0,time-quietAt),time,idleTrip);
   r.prep=0;frame(r,home(),near,true)
 }
}
function idle(now){
 if(document.hidden||flight||!loaded)return;
 if((!near||live(home()))&&effects){
  if(now-lastDraw>=41){still(now/1000);lastDraw=now}
  request=requestAnimationFrame(idle)
 }
}
function rest(){
 cancelAnimationFrame(request);
 const id=home();
 clearWalk();flight=null;root.removeAttribute('data-sailing');
 stage.inert=!near;
 stage.style.opacity=near?'':'0';wash.style.opacity=live(id)&&near?'1':'0';
 world.style.maskImage=world.style.transform=world.style.transformOrigin='';
 const ocean=live(id)||!near;
 if(ocean)sizeSea(true);
 surface.hidden=!ocean;world.style.opacity=ocean?'0':'';
 lensLabel();key.update(id);measure();still(clock());
 if(ocean&&effects)request=requestAnimationFrame(idle)
}
// A panel arrives halfway through the pan. Start its figures during the
// final approach, keeping each plot, axis and label in one stationary layer.
function revealData(remaining){
 const groups=stage.querySelectorAll([
   '.story > :not(.courses,.habits,.quote-space)', '.courses > *', '.habits > *',
   '.prose > .scope', '.actions:not(:empty)', '.ocean-title > p', '.mention-days',
   '.sea-chart', '.post-groups > *'
 ].join(','));
 const start=max(0,remaining-330);
 groups.forEach((part,i)=>{
   part.animate([{opacity:0},{opacity:1}],{
     id:'data-entry',duration:540,delay:start+min(i,3)*90,
     easing:'cubic-bezier(.25,.1,.3,1)',fill:'backwards'
   });
 });
}
function mount(id,changing=false){
 if(dialog.open)dialog.close();
 stage.inert=false;
 world.style.transform=world.style.maskImage='';
 mountChapter(id,true);
 idleTrip=passage(id,id);
 extras(id);measure();
 if(id==='first'&&earlyMeet)unfoldPass();
 if(changing){
   stage.inert=true;stage.style.opacity='0';world.style.opacity='0';
   if(effects&&flight)revealData(flight.ms-when)
 }
}
function voyageSpec(from,to){
 const leg=passage(from,to),opening=from==='cover';
 if(opening)leg.from={name:'',key:'sea',day:1};
 const local=!opening&&leg.from===leg.to;
 const timing=opening?openingTiming:crossingTiming;
 const start=near>0?timing.depart:154;
 const desk=local&&near===1&&byDesk(from)&&byDesk(to);
 const lineup=sceneGroups[leg.from.key]||baySpots;
 const span=abs(lineup.indexOf(from)-lineup.indexOf(to));
 return {from,to,leg,local,desk,opening,start,landing:timing.land,initial:near,
   ms:local?(near===0?changeMS:span===2?1750:1350):timing.ms,swapped:false}
}
function fade(v,id){
 stage.style.opacity=s(.36,.958,v);
 wash.style.opacity=live(id)?s(.27,.94,v):0;
}
function film(f,elapsed,wall){
 const {from,to,leg,ms,local,opening,start,landing,initial}=f;
 const ratio=clamp(elapsed/ms);
 if(f.lens){
   near=mix(initial,f.end,smoother(0,1,ratio));
   fade(near,from);
   const r=rig(4,wall,idleTrip);r.prep=0;
   frame(r,from,near,true);return
 }
 if(f.desk){deskPan(f,ratio);return}
 if(local){
   if(initial)panSet(f,ratio);else enterFromWide(f,ratio,wall);
   return
 }
 if(ratio>=.49&&!f.swapped){
   f.swapped=true;mount(to,true);
   if(to==='first'){
    // Keep the animated pass visible as the lens reaches the pier.
    f.pass=stage.querySelector('.boarding-pass')?.getAnimations()?.find(a=>!a.animationName);
    if(f.pass){f.pass.pause();f.pass.currentTime=0}
   }
   if(opening)key.update(to);
 }
 const id=f.swapped?to:from;
 if(f.pass&&elapsed>=ms-215){
  f.pass.playbackRate=1.65;f.pass.play();f.pass=null
 }
 const stageAge=opening?leap.board+.098:0;
 const phase=remap(elapsed,start,landing);
 const age=mix(stageAge,leap.rest,opening?phase:crossingPhase(phase))+max(0,elapsed-landing)/1000;
 const r=rig(age,wall,leg);
 r.prep=remap(elapsed,start-148,start);
 near=f.swapped?smoother(landing+afterLanding,ms,elapsed):initial*(1-smoother(0,start,elapsed));
 fade(near,id);
 frame(r,id,near,false);
 if(!opening)key.move(from,to,along(r.t))
}
function tick(now){
 if(!flight||document.hidden)return;
 const f=flight;
 const elapsed=clamp(now-started,0,f.ms);
 when=elapsed;
 film(f,elapsed,now/1000);
 if(elapsed>=f.ms){
   if(!f.lens){
    if(!f.swapped)mount(f.to,true);
    near=1;quietAt=now/1000;
    VoyageSound.chime(at);
   }else near=f.end;
   rest();return
 }
 request=requestAnimationFrame(tick)
}
function run(f){
 clearLens();cancelAnimationFrame(request);
 if(dialog.open)dialog.close();
 if(root.classList.contains('awake'))openLamp();
 flight=f;root.dataset.sailing=f.lens?'lens':f.local?'local':'crossing';
 stage.inert=true;surface.hidden=!!(f.local&&f.initial);
 if(!surface.hidden)sizeSea(false);
 measure();when=0;started=performance.now();
 film(f,0,started/1000);
 request=requestAnimationFrame(tick)
}
function switchView(){
 if(!loaded||home()==='cover'||dialog.open)return;
 if(flight&&!flight.lens)return;
 const end=flight?1-flight.end:near>.5?0:1;
 if(!effects){near=end;rest();return}
 run({from:home(),to:home(),lens:true,end,initial:near,ms:max(140,changeMS*abs(near-end))})
}
lens.onclick=switchView;
surface.addEventListener('click',()=>{if(!flight&&!near)switchView()});
function navigate(id,instant=false){
 if(!byId(id))return;
 if(!loaded){ready.then(()=>loaded?navigate(id,instant):mountChapter(id,true));return}
 if(flight&&!instant)return;
 if(dialog.open)dialog.close();
 if(id===home()&&!instant){if(!near)switchView();return}
 if(instant||!effects||id==='cover'){
   clearWalk();cancelAnimationFrame(request);flight=null;near=1;
   mount(id);
   rest();
   return
 }
 run(voyageSpec(home(),id))
}
go=navigate;
document.addEventListener('keydown',e=>{
 if(dialog.open||e.ctrlKey||e.altKey||e.metaKey||e.target.closest('input,textarea'))return;
 if(e.key.toLowerCase()==='v'||(!near&&e.key==='Escape')){
  e.preventDefault();e.stopImmediatePropagation();if(!e.repeat)switchView();return
 }
 if(flight&&['Enter','ArrowRight','ArrowDown','ArrowLeft','ArrowUp','Home','End','PageDown','PageUp',' '].includes(e.key)){
  e.preventDefault();e.stopImmediatePropagation()
 }
},true);
window.addEventListener('resize',()=>{
 if(!loaded)return;
 resize();measure();
 if(flight?.local&&flight.initial){
  // Layout coordinates change on rotation. Re-establish both stops in the
  // new camera space before continuing the same journey.
  flight.sc=null;flight.enter=null;flight.exit=null;
  if(flight.swapped){
   if(flight.desk){flight.enter=deskView(flight.from);flight.exit=deskView(flight.to)}
   else flight.sc={a:setView(flight.from),b:setView(flight.to)}
  }
 }
 if(flight)film(flight,when,clock());else rest()
});
document.addEventListener('visibilitychange',()=>{
 if(document.hidden)cancelAnimationFrame(request);
 else if(flight){started=performance.now()-when;request=requestAnimationFrame(tick)}
 else if(loaded)rest()
});
key.init(routes,spotNames);
resize();lens.hidden=true;
idleTrip=passage(home(),home());
const ready=Promise.all(Object.entries({...art.shores,watchlight:art.watchlight}).map(async([k,url])=>{
 const i=new Image();i.src=url;await i.decode();img[k]=i
})).then(async()=>{
 await Promise.all([...deskImages,...castImages].map(node=>node.decode()));
 prep();primeFacade();await document.fonts.ready;
 loaded=true;mount(home());rest();
}).catch(err=>{
 go=mountChapter;lens.hidden=true;surface.hidden=true;wash.hidden=true;console.error(err);message('海图加载失败，可继续翻阅常规版')
});
window.voyage={ready,go:navigate,wide:switchView,get busy(){return !!flight},get near(){return near}};
