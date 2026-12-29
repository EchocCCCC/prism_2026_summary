// A physical coordinate system in units of the alarm clock's height. Each
// prop is mounted once. A change of page moves the camera, never the props.
const baySpots=['habit','compass','clock'];
const byDesk=id=>!!art.studio&&baySpots.includes(id);
const studio=document.createElement('div');
studio.id='long-desk'; studio.setAttribute('aria-hidden','true');
studio.innerHTML=`
 <div class="bay-shore"><img alt=""><div class="bay-stars"></div></div>
 <div class="bay-sunset"></div>
 <div class="bay-glass"><div class="bay-sash"></div></div>
 <div class="bay-table"><div class="bay-seam"></div></div>
 <div class="desk-track">
   <div class="desk-page"><img alt=""><div class="page-ink"><span>最长连续使用</span><span><b></b> 周</span></div></div>
   <div class="desk-bell"><img alt=""><span class="bell-ink"></span></div>
   <div class="desk-station"><div class="lamp-pool"></div><img alt=""><time></time></div>
 </div>
 <div class="bay-edge"></div>
 <div class="bay-paper"></div><div class="bay-paper evening"></div>`;
const prop=name=>studio.querySelector(name);
const deskTrack=prop('.desk-track'),coast=prop('.bay-shore'),casement=prop('.bay-glass'),
 bench=prop('.bay-table'),edge=prop('.bay-edge'),sunset=prop('.bay-sunset');
const deskImages=[];
if(art.studio){
 for(const [name,sel] of Object.entries({window:'.bay-shore',datepiece:'.desk-page',bellpiece:'.desk-bell',dutyplace:'.desk-station'})){
  const el=prop(sel+' img');el.src=art.studio[name];el.draggable=false;deskImages.push(el)
 }
 prop('.page-ink b').textContent=n(P.weeks);
 prop('.bell-ink').textContent=weekdaysMost.length===1?dayNames:maxDays+' 天';
 // The vertical posts are structural landmarks picked up as the camera moves.
 for(let j=-5;j<=7;j++){
   const post=document.createElement('i');post.style.left=(j*.795+.39)*100+'%';
   casement.append(post)
 }
}
const scenicScene=setScene;
setScene=function setVoyageScene(id,instant){
 if(!byDesk(id)){studio.remove();scenicScene(id,instant);return}
 studio.classList.toggle('day-stop',!afterHours);
 prop('time').textContent=P[clockChoice].slice(-5);
 root.dataset.theme=scenes[id][1];root.classList.remove('awake');
 world.style.removeProperty('--backing');
 // The original plate is kept behind the set only for the optional coffee
 // close-up and the side menu preview. It stays hidden during the pan.
 const panel=landscape(id);
 if(studio.parentElement!==world)world.replaceChildren(studio,panel);
 else world.querySelector('.land').replaceWith(panel)
};
const bayFocus=[0,1,2.09];
function deskView(id){
 const i=baySpots.indexOf(id);
 const spot=bayFocus[i];
 const h=portrait?min(H*.385,W*.89):min(H*.689,W*.413);
 const station=i===2;
 const size=h*[1.10,.96,1.005][i];
 const base=portrait?H-max(54,H*.086):H*.839;
 const center=portrait?W*.49:W*(station?.706:.70);
 const top=portrait?stage.querySelector('.prose').getBoundingClientRect().bottom+10:0;
 const usable=portrait?max(H*.16,min(size,(base-top)/[.81,.982,.94][i])):size;
 return {spot,size:usable,x:center,y:base,dark:dayAt(id)?0:1}
}
// The alarm-clock shot may also include the pen cup and laptop. Reuse
// their collection keys and project the patches from the shared desk.
function adjacentStitches(seat,a){
 const scale=a.size/deskTrack.offsetWidth;
 for(const [key,item] of [['habit','.desk-page'],['clock','.desk-station']]){
  if(!byId(key)||!stitches[key])continue;
  const obj=prop(item),[,x,y]=stitches[key];
  const dx=scale*(obj.offsetLeft+obj.offsetWidth*x/100)-a.spot*a.size;
  const dy=scale*(obj.offsetTop+obj.offsetHeight*y/100);
  let pin=seat.querySelector('[data-stitch="'+key+'"]');
  if(a.x+dx<0||a.x+dx>W){pin?.remove();continue}
  if(!pin)pin=mountStitch(seat,key);
  pin.style.left=(a.size*.5+dx)+'px';
  pin.style.top=(a.size*.98+dy)+'px';
  pin.style.width=max(36,a.size*.105)+'px';
 }
}
function placeDesk(id){
 const a=deskView(id),seat=stage.querySelector('.mount');
 const w=a.size;
 if(id==='habit'){
  const size=w*.814;
  locate(seat,a.x-size*.412,a.y-size*.988,size,size);
  const pin=stage.querySelector('.thread-u');
  pin.style.width='max(33px,13%)'
 }else if(id==='compass'){
  locate(seat,a.x-w*.5,a.y-w*.98,w,w);
  adjacentStitches(seat,a);
  const dial=seat.querySelector('.sun-dial');
  dial.style.cssText+=';left:18%;top:22.1%;width:64%;height:32.2%';
 }else if(id==='clock'){
  // Anchor the hit area to the station's final position, even mid-pan.
  const station=prop('.desk-station'),scale=w/deskTrack.offsetWidth;
  locate(seat,a.x-a.spot*w+station.offsetLeft*scale,a.y+station.offsetTop*scale,
    station.offsetWidth*scale,station.offsetHeight*scale)
 }
 // At the end of a zoom through the window aim at the captain's eyes.
 placement.x=a.x;placement.y=a.y-w*(id==='clock'?.258:.42);
 if(id==='clock'){
  const span=w*2.08;
  placement.box={left:a.x-span*.509,top:placement.y-span*.482,width:span,height:span}
 }
 if(!flight?.desk)aimDesk(a)
}
function aimDesk({spot,size,x,y,dark},passing=0){
 const slide=(el,d,k=1,offset=0)=>{
   el.style.transform='translate3d('+(x-spot*d*size)+'px,'+(y+size*offset)+'px,0) scale('+(size*k/600)+')'
 };
 // Distant landmarks only move a fraction of the foreground distance.
 const shift=(spot-1)*size;
 const shoreW=W+size*.64+2;
 coast.style.width=shoreW+'px';
 coast.style.transform='translate3d('+(W*.50-shoreW*.5-shift*.278)+'px,0,0)';
 slide(casement,.746);slide(bench,1);slide(deskTrack,1);slide(edge,1.106,1,.131);
 studio.style.setProperty('--dusk',dark);
 sunset.style.opacity=4*dark*(1-dark)*.77;
 studio.style.setProperty('--desk-top',(y-size*.92)+'px');
 studio.style.setProperty('--passing',passing);
}
function deskPan(f,t){
 if(!f.enter){
  f.enter=deskView(f.from);
  if(f.from==='compass'&&root.classList.contains('watch-night'))f.enter.dark=1;
  if(f.from==='compass'&&root.classList.contains('watch-dusk'))f.enter.dark=.5;
  root.classList.remove('watch-night','watch-dusk')
 }
 if(t>=.46&&!f.swapped){
   f.swapped=true;mount(f.to,true);world.style.opacity='1';
   f.exit=deskView(f.to);
 }
 const a=f.enter,b=f.exit||a;
 // The lens opens up in mid-travel so adjacent objects share the frame.
 const u=0.5-0.5*cos(PI*t),lift=sin(PI*t)**2;
 const light=s(.16,.89,t);
 const target={
   spot:mix(a.spot,bayFocus[baySpots.indexOf(f.to)],u),
   size:mix(a.size,b.size,s(.46,.97,t))*(1-.215*lift),
   x:mix(a.x,b.x,s(.46,.97,t))-(portrait?0:W*.107*lift),
   y:mix(a.y,b.y,u)-H*(portrait?.022:.044)*lift,
   dark:mix(a.dark,1-dayAt(f.to),light)
 };
 aimDesk(target,s(.26,.458,t)*(1-s(.54,.72,t)));
 // Only the statistical legend changes. All three data labels stay on
 // their respective props even when the text on the left changes.
 stage.style.opacity=t<.46?1-s(.095,.316,t):s(.665,.895,t);
 const seat=stage.querySelector('.mount');
 if(seat)seat.style.opacity=1-s(.02,.16,t)+s(.85,1,t)
}
