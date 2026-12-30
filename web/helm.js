'use strict';

// A mechanical switch, synthesized on the existing music bus so mute also mutes the key.
function helmKeyTap(ctx,master){
 const buffer=ctx.createBuffer(1,Math.ceil(ctx.sampleRate*.128),ctx.sampleRate);
 const samples=buffer.getChannelData(0);
 for(const [start,level,pitch] of [[0,.17,830],[.069,.086,1270]]){
  for(let i=Math.round(start*ctx.sampleRate);i<samples.length;i++){
   const t=i/ctx.sampleRate-start;
   samples[i]+=level*((Math.random()*2-1)*Math.exp(-365*t)+
    Math.sin(2*Math.PI*t*pitch)*Math.exp(-157*t)+.5*Math.sin(2130*t)*Math.exp(-124*t));
  }
 }
 const source=ctx.createBufferSource();
 source.buffer=buffer;
 source.connect(master);
 source.start();
}

// Press the embroidered title key and the matching surfboard together.
function helmLaunch(){
 VoyageSound.keyTap();
 if(!effects)return;
 const key=stage.querySelector('.enter-cap');
 key?.animate([
  {translate:'0 0'}, {translate:'0 .18em',offset:.32},
  {translate:'0 -.05em',offset:.79}, {translate:'0 0'}
 ],{id:'press-enter',duration:240,easing:'ease-in-out'});
 const plate=world.querySelector('.scene-cover .panel:not(.vertical):not([hidden])');
 if(!plate)return;
 const panel=plate.offsetWidth?plate:plate.parentElement.querySelector('.vertical');
 const cap=panel.firstElementChild.cloneNode();
 cap.className='stitched-keycap';
 panel.append(cap);
 const stroke=cap.animate([
  {translate:'0 0',filter:'brightness(1)'},
  {translate:'0 var(--travel)',filter:'brightness(.91)',offset:.34},
  {translate:'0 calc(-.18 * var(--travel))',filter:'brightness(1.04)',offset:.77},
  {translate:'0 0',filter:'brightness(1)'}
 ],{id:'enter-key',duration:250,easing:'ease-in-out'});
 stroke.onfinish=stroke.oncancel=()=>cap.remove();
}

// Scene controls never gate the counts or change the actual value of a meter.
function bindHelm(id){
 const mount=stage.querySelector('.mount');
 function button(cls,title){
  const b=document.createElement('button');
  b.type='button';
  b.className=cls;
  b.setAttribute('aria-label',title);
  b.title=title;
  return b;
 }
 if(id==='ports'){
  const wheel=mount.querySelector('.helm'),screen=mount.querySelector('.stamp');
  wheel.setAttribute('aria-label','转动船舵，点亮下一行');
  const rows=[...stage.querySelectorAll('.bars>div')];
  const ports=[['网页端',P.web,'display'],['飞书端',P.lark,'plane'],['桌面端',P.desktop,'keys'],['全年',P.total]];
  const cycle=[0,1,2,3].filter(i=>ports[i][1]>0);
  const label=screen.querySelector('small'),number=screen.querySelector('strong');
  const total=document.createElement('span');
  total.className='port-total';
  total.textContent='全年 '+n(P.total)+' 条';
  total.hidden=true;
  screen.append(total);
  screen.setAttribute('aria-live','polite');
  let active=3;
  function highlight(i){
   active=i;
   label.textContent=ports[i][0];
   number.textContent=n(ports[i][1]);
   total.hidden=i===3;
   rows.forEach((row,k)=>{
    row.classList.toggle('current',k===i);
    row.querySelector('button').setAttribute('aria-pressed',String(k===i));
    mount.querySelector('.port-'+ports[k][2]).setAttribute('aria-pressed',String(k===i));
   });
   fitStamp();
   if(effects){
    wheel.classList.remove('turning');
    void wheel.offsetWidth;
    wheel.classList.add('turning');
   }
   message(label.textContent+' · '+n(ports[i][1])+' 条消息');
  }
  rows.forEach((row,i)=>{
   const [name,count,obj]=ports[i];
   const desc='点亮'+name+' · '+n(count)+' 条消息';
   const zone=button('port-zone port-'+obj,desc),line=button('port-row',desc);
   for(const el of [zone,line]){
    el.setAttribute('aria-pressed','false');
    el.onclick=()=>highlight(active===i?3:i);
   }
   row.append(line);
   mount.append(zone);
  });
  wheel.onclick=()=>highlight(cycle[(cycle.indexOf(active)+1)%cycle.length]);
 }

 if(id==='compass'){
  // A short red indicator in the upper half of the dial never crosses the printed weekday.
  const night=document.createElement('div');
  night.className='watch-sky';
  night.setAttribute('aria-hidden','true');
  night.innerHTML='<svg viewBox="0 0 100 100"><path transform="translate(3.8 0)" fill="#ffe5a3" stroke="#eba448" stroke-width=".22" d="M13 9.5a5.5 5.5 0 1 0 5.2 7A5.45 5.45 0 0 1 13 9.5Z"/>'+
  [[13,28,1.3],[23,6,.7],[26,11,1.15],[34,4,.5],[66,6,1.05],[75,9,.5],[84,4,.77],[93,10,1.2],[93,31,.8],[94,59,.84],[13,64,1],[21,82,.7],[84,77,.9]].map(([x,y,size])=>
   '<path transform="translate('+x+' '+y+') scale('+size+')" stroke="#ffefbb" stroke-linecap="round" stroke-width=".37" d="M0 -1V1M-.75 0H.75"/>').join('')+'</svg>';
  world.querySelector('.scene-compass:last-child').append(night);
  const dial=button('sun-dial','拨动红针，切换昼夜');
  dial.dataset.sceneDrag='';
  dial.setAttribute('role','slider');
  dial.setAttribute('aria-valuemin','0');
  dial.setAttribute('aria-valuemax','100');
  dial.innerHTML='<i class="sun-pointer"></i><i class="pin-cap"></i>';
  mount.append(dial);
  let value=100,drag=null;
  function turnTo(amount){
   value=Math.max(0,Math.min(100,Math.round(amount)));
   dial.setAttribute('aria-valuenow',String(value));
   dial.setAttribute('aria-valuetext',value<22?'夜晚':value<67?'黄昏':'白天');
   dial.style.setProperty('--angle',(value*1.66-83)+'deg');
   root.classList.toggle('watch-night',value<22);
   root.classList.toggle('watch-dusk',value>=22&&value<67);
  }
  turnTo(value);
  function fromPoint(event){
   const b=dial.getBoundingClientRect();
   const a=Math.atan2(event.clientX-b.left-b.width/2,Math.max(0,b.bottom-event.clientY));
   turnTo(50+a*180/(Math.PI*1.66));
  }
  dial.onpointerdown=e=>{
   if(!e.isPrimary||e.button!==0)return;
   dial.setPointerCapture(e.pointerId);
   drag={id:e.pointerId,x:e.clientX,y:e.clientY};
  };
  dial.onpointermove=e=>{
   if(drag?.id!==e.pointerId)return;
   if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>3)drag.moved=true;
   if(drag.moved)fromPoint(e);
  };
  dial.onpointerup=e=>{
   if(drag?.id!==e.pointerId)return;
   if(!drag.moved)turnTo(value>50?0:100);
   drag=null;
  };
  dial.onlostpointercapture=()=>{drag=null};
  dial.onclick=e=>{if(!e.detail)turnTo(value>50?0:100)};
  dial.onkeydown=e=>{
   const next={ArrowLeft:value-10,ArrowDown:value-10,ArrowRight:value+10,ArrowUp:value+10,Home:0,End:100}[e.key];
   if(next!==undefined){e.preventDefault();turnTo(next)}
  };
 }

 if(id!=='record')return;
 const tower=!!art.props?.booklight;
 const hint=tower?'点亮灯塔':'转动罗盘';
 const hasCourses=!!stage.querySelector('.course');
 const signal=button('record-signal '+(tower?'beacon':'compass'),hasCourses?hint+'，让小船驶到你的纪录':hint);
 signal.innerHTML='<span>'+hint+'</span>'+(tower?'<i aria-hidden="true"></i>':'');
 mount.append(signal);
 const runs=[];
 let timer;
 signal.onclick=()=>{
  clearTimeout(timer);
  signal.classList.remove('lit');
  void signal.offsetWidth;
  signal.classList.add('lit');
  signal.firstElementChild.textContent=tower?'灯塔已亮':'已校准';
  runs.forEach((run,i)=>run(i*85));
  timer=setTimeout(()=>{
    signal.classList.remove('lit');
    signal.firstElementChild.textContent=hint;
  },1600);
 };

 stage.querySelectorAll('.course').forEach(course=>{
  const lane=course.querySelector('.lanes');
  const home=parseFloat(course.style.getPropertyValue('--sail'))/100;
  const nav=button('boat-run',lane.getAttribute('aria-label')+'，让小船试航');
  nav.dataset.sceneDrag='';
  nav.innerHTML='<i>'+svg('sail')+'</i>';
  // Keep the real meter stationary, including its accessible value and blue end marker.
  const route=document.createElement('div');
  route.className='boat-trial';
  lane.replaceWith(route);
  route.append(lane,nav);
  const boat=nav.firstElementChild;
  let pointer=null,flight=null,startX,moved,still;
  function prepare(){
   clearTimeout(still);
   flight?.cancel();
   nav.classList.add('sailing');
   boat.style.left='var(--sail)';
  }
  function reset(){
   nav.classList.remove('sailing');
   boat.style.left='';
  }
  function point(x){
   const bounds=lane.getBoundingClientRect();
   boat.style.left=100*Math.min(1,Math.max(0,(x-bounds.left)/bounds.width))+'%';
  }
  function release(){
   pointer=null;
   if(!effects){reset();return}
   const away=boat.style.left;
   flight=boat.animate([
     {left:away,transform:'rotate(4deg)'},
     {left:away,transform:'rotate(-7deg)',offset:.16},
     {left:'var(--sail)',transform:'rotate(0deg)',offset:.92},
     {left:'var(--sail)',opacity:0}
   ],{duration:560,easing:'cubic-bezier(.2,.73,.31,1)'});
   flight.onfinish=reset;
  }
  // Only the red trial boat sails. The blue marker stays at the actual result.
  runs.push(delay=>{
   if(pointer!==null||!effects)return;
   prepare();
   flight=boat.animate([
     {left:'0%',opacity:0},
     {opacity:1,offset:.1},
     {left:'var(--sail)',opacity:1,offset:.85},
     {left:'var(--sail)',opacity:0}
   ],{duration:1100,delay,fill:'backwards',easing:'ease-in-out'});
   flight.onfinish=reset;
  });
  function trial(){
   prepare();
   if(!effects){still=setTimeout(reset,700);return}
   boat.style.left=home>.75?'0%':'100%';
   flight=boat.animate([{left:'var(--sail)'},{left:boat.style.left}],{duration:510,easing:'ease-out'});
   flight.onfinish=release;
  }
  nav.onpointerdown=e=>{
   if(!e.isPrimary||e.button!==0)return;
   prepare();
   nav.setPointerCapture(e.pointerId);
   pointer=e.pointerId;
   startX=e.clientX;
   moved=false;
  };
  nav.onpointermove=e=>{
   if(pointer!==e.pointerId)return;
   if(Math.abs(e.clientX-startX)>5)moved=true;
   if(moved)point(e.clientX);
  };
  nav.onpointerup=e=>{
   if(pointer!==e.pointerId)return;
   pointer=null;
   if(moved)release();else trial();
  };
  nav.onlostpointercapture=e=>{if(pointer===e.pointerId)release()};
  nav.onclick=e=>{if(!e.detail&&pointer===null)trial()};
 });
}
