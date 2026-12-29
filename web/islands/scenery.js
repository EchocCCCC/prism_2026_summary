// An island is one physical set. Positions are measured along the boards in
// 600 px units, independent of the viewport and the number of available stops.
const sceneGroups={
 pier:['first','ports'],lighthouse:['peak','people','record'],
 observatory:['topics','words','company'],post:['voice','letter']
};
const onSet=id=>id!=='cover'&&sceneGroups[station(id).key]?.includes(id);
const castImages=Object.values(art.props).map(url=>{const a=new Image();a.src=url;return a});
const theater=document.createElement('div');
theater.id='island-set';
theater.setAttribute('aria-hidden','true');
const findSet=selector=>theater.querySelector(selector);
const mapProp={first:'passenger',ports:'bridge',peak:'mailbag',people:'hero',record:'booklight',topics:'scope',words:'host',letter:'ink'};
const marks={
 first:[0,1,.976],ports:[1.065,1,.947],
 peak:[0,1,.905],people:[1.18,1,.878],record:[2.30,.84,1],
 topics:[0,.87,.825],words:[1.17,1,.951],company:[2.98,1,1],
 voice:[0,1,1],letter:[3,1,.832]
};
const inkBox={
 ports:[47.4,26.2,47,24],peak:[50.6,57.6,50,34],words:[49.8,24.7,76.5,27]
};
let ensemble=null;
function paperRegatta(){
 // Keep these local coordinates in sync with the existing boat lanterns.
 const boats=[[445,867,171],[155,817,130],[338,645,93],[626,690,86],[739,582,53],[620,533,48],[451,533,48]];
 return `<svg class="sail-parade" viewBox="0 0 1254 1254" xmlns="http://www.w3.org/2000/svg">
   <defs>
    <pattern id="regatta-twill" width="11" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(24)">
     <path stroke="#925b2544" stroke-width="1.9" d="M0 0V14M6 0V14"/><path stroke="#fff9" stroke-width="2" d="M2 0V14M8 0V14"/>
    </pattern>
    <g id="folded-sail" stroke="#a76729" stroke-width="2.5" stroke-linejoin="round">
     <path fill="#fffdf1" d="M-60 16L3-65L60 13Z"/><path fill="#eed5a7" d="M3-65L5 18L60 13Z"/>
     <path d="M3-101V-58" stroke="#8c6034" stroke-width="5"/><path fill="currentColor" d="M4-101L54-88L4-75Z"/>
     <path fill="#fff8e6" d="M-113-18L1 11L109-23L61 43L-64 43Z"/>
     <path fill="#ddbd92" d="M1 11L60 43H-64Z"/>
     <path fill="url(#regatta-twill)" stroke="none" d="M-113-18L-41 0L3-65L45-2L109-23L61 43L-64 43Z"/>
     <path d="M-145 41Q-99 59-61 48Q-30 62 16 53T106 46M-99 70Q-70 58-31 73" fill="none" stroke="#ecfdff" stroke-width="6" stroke-linecap="round"/>
    </g>
   </defs>`+boats.map(([x,y,r],i)=>'<use href="#folded-sail" style="color:'+(i%2?'#ffb417':'#da3a1f')+'" transform="translate('+x+' '+y+') scale('+r/133+') rotate('+(i%2?5:-5)+')"/>').join('')+'</svg>'
}
function launchFlags(){
 return '<svg class="signal-line" viewBox="0 0 1700 210">'+
 '<path d="M0 0Q840 298 1700 0" stroke="#d7a563" stroke-width="5" fill="none"/>'+
 Array.from({length:22},(_,i)=>{
   const t=(i+.5)/22,x=1700*t,y=596*t*(1-t);
   return '<path fill="'+['#fffef5','#e3422c','#ffbc31','#1263ae'][i%4]+'" stroke="#83684740" stroke-width="2" transform="translate('+x+','+y+') rotate('+(19-38*t)+')" d="M-25 0H25L1 53Z"/>'
 }).join('')+'</svg>'
}
const dayRail='<div class="port-rails"><i></i><i></i><i></i><i></i><i></i></div>';
function buildSet(key){
 const night=key==='observatory',post=key==='post';
 const coastline=night?art.shores.dusk:art.shores.noon;
 theater.dataset.location=key;
 theater.innerHTML='<div class="set-distance"><img alt=""></div><div class="set-beyond"></div>'+
   '<div class="set-depth"></div><div class="set-middle"></div>'+
   '<div class="island-track"><div class="set-planks"></div></div>'+
   '<div class="set-shade"></div><div class="set-grain"></div>';
 const distance=findSet('.set-distance'),beyond=findSet('.set-beyond'),middle=findSet('.set-middle'),track=findSet('.island-track');
 distance.firstElementChild.src=coastline;
 const shade=findSet('.set-shade');
 const prop=(container,cls,url)=>{
   const el=document.createElement('img');el.className=cls;el.src=url;el.alt='';el.draggable=false;container.append(el);return el;
 };
 if(key==='pier'){
  middle.innerHTML=dayRail+launchFlags();
  prop(beyond,'port-land',art.shores.pier)
 }
 if(key==='lighthouse'){
  const beacon=document.createElement('div');beacon.className='set-beacon';beyond.append(beacon);
  prop(beacon,'',art.props.booklight)
 }
 if(night){
  prop(beyond,'port-land',art.shores.observatory);
  beyond.insertAdjacentHTML('beforeend','<div class="night-specks"></div>');
  if(art.bottles){
   const mail=document.createElement('div');mail.className='bottle-route sea-post';
   mail.innerHTML=[0,4,2,3,1,5].map(i=>swatch(i,'glass',3,2)).join('');
   theater.insertBefore(mail,shade)
  }
  // Glints on the pier remain attached to the posts, even on a direct pan.
  middle.innerHTML='<div class="rope-posts"><i></i><i></i><i></i><i></i></div>'
 }
 if(post){
  middle.classList.add('set-casement');
  middle.innerHTML='<div></div>';
  prop(track,'pinned-board',portrait?art.postcards:art.pinboard);
  prop(track,'letter-paper',art.stationery);
  const wall=document.createElement('div');wall.className='set-postcards';
  art.covers.forEach(src=>prop(wall,'',src));
  track.append(wall)
 }
 for(const id of sceneGroups[key]){
  if(!mapProp[id]||id==='record')continue;
  const [x,w,b]=marks[id];
  const piece=document.createElement('div');piece.className='island-piece prop-'+id;
  piece.style.cssText='width:'+w*600+'px;height:'+w*600+'px;left:'+(x-w/2)*600+'px;top:'+(-b*600)+'px';
  if(id==='people')piece.innerHTML=paperRegatta()+'<div class="pier-nose"><i></i></div><div class="field-glasses"><i></i><i></i></div>';
  prop(piece,'prop-image',art.props[mapProp[id]]||art.shores.hero);
  if(inkBox[id]&&byId(id)){
   const label=document.createElement('div');
   label.className='in-transit-ink';
   const [cx,cy]=inkBox[id];
   label.style.left=cx+'%';label.style.top=cy+'%';
   label.textContent=id==='ports'?n(P.total)+' 条消息':id==='peak'?n(P.peakCount)+' 条':'';
   if(id==='words'){
    const lines=speechLines(featuredWords);
    label.style.height=inkBox[id][3]+'cqw';
    label.style.fontSize=min(16/lines.length,75/max(1,Array.from(lines[0]).length))+'cqw';
    label.textContent=lines.join('\n');
    if(phrase)label.insertAdjacentHTML('beforeend',sayingRank(1));
    if(quoteFrequency){
     const caption=document.createElement('span');
     caption.className='quote-frequency';
     caption.textContent=quoteFrequency;
     label.append(caption);
    }
   }
   piece.append(label)
  }
  track.append(piece)
 }
 ensemble={key,distance,beyond,middle,track,shade,night,post,depth:findSet('.set-depth'),wall:findSet('.set-postcards'),bottles:findSet('.bottle-route'),
   beam:findSet('.set-beacon'),board:findSet('.pinned-board'),paper:findSet('.letter-paper')};
}
const deskOrReader=setScene;
setScene=function setAnchorage(id,instant){
 if(!onSet(id)){theater.remove();deskOrReader(id,instant);return}
 const key=station(id).key;
 root.dataset.theme=scenes[id][1];root.classList.remove('awake');
 world.style.removeProperty('--backing');
 if(key!==ensemble?.key)buildSet(key);
 const panel=document.createElement('div');panel.className='land scene-'+id;
 if(theater.parentElement!==world)world.replaceChildren(theater,panel);
 else world.querySelector('.land').replaceWith(panel)
};
function setView(id){
 const wide=!portrait;
 let x=wide?W*.705:W*.482;
 let y=wide?H*.859:H-max(51,H*.077);
 let size=wide?min(H*.704,W*.441):min(W*.893,H*.443);
 const end=stage.querySelector('.prose')?.getBoundingClientRect().bottom||0;
 if(!wide&&end&&id!=='voice'){
  size=min(size,max(.194*H,(y-end-11)/marks[id][2]))
 }
 if(ensemble.post)marks.letter[0]=max(wide?2.65:1.95,1.27*W/(wide?min(H*.704,W*.441):min(W*.893,H*.443)));
 if(id==='voice'){x=W*.49;y=H*.865}
 if(id==='peak'&&wide){size*=.87;x=W*.688}
 if(id==='words'&&portrait){
  const quote=stage.querySelector('.quote-space')?.getBoundingClientRect();
  const allotted=quote?.height||min(H*.34,W*.86);
  size=min(allotted*.962,W*.84);
  y=(quote?.top??H*.24)+.5*allotted+size*.466;
 }
 if(id==='letter'){x=W*(wide?.744:.51);size*=wide?.98:1.02}
 if(id==='record')size*=.95;
 if(id==='topics'){
  x=wide?W*.812:W*.704;y=H*(wide?.933:.921);
  size=wide?min(H*.495,W*.325):min(W*.54,H*.236)
 }
 if(id==='company'){x=W*.54;y=H*1.04;size=max(W*.55,H*.66)}
 if(id==='people')y-=size*.068;
 return {x,y,size,spot:marks[id][0],horizon:({topics:.834,words:.67,company:.187,people:.418,record:.59,peak:.356})[id]||.57}
}
function pinPlacement(id,v){
 const seat=stage.querySelector('.mount');
 if(!seat||!mapProp[id])return;
 const [,w,b]=marks[id],side=w*v.size;
 const x=v.x-side*.5,y=v.y-b*v.size;
 locate(seat,x,y,side,side);
 placement.x=v.x;placement.y=y+side*.44;
 const patch=(sel,css)=>{const el=seat.querySelector(sel);if(el)Object.assign(el.style,css)};
 if(inkBox[id]){
  const [a,c,d,h]=inkBox[id];
  patch('.print',{left:a+'%',top:c+'%',width:d+'%',height:h+'%'});
  fitStamp()
 }
 if(id==='first'||id==='peak'){
  const u=id==='first'?[40,73.2]:[90.8,69.7];
  patch('.thread-u',{left:u[0]+'%',top:u[1]+'%',width:'max(35px,10%)'})
 }
 if(id==='ports'){
  patch('.helm',{left:'47.4%',top:'73.7%',width:'38%'});
  patch('.port-display',{left:'18%',top:'10%',width:'59%',height:'33%'});
  patch('.port-plane',{left:'73.5%',top:'1%',width:'23%',height:'8%'});
  patch('.port-keys',{left:'17%',top:'44%',width:'62%',height:'10%'})
 }
 if(id==='words')patch('.play-quote',{left:'4%',top:'6%',width:'92%',height:'38%'});
}
function syncLettering(){
 const delta=portrait&&home()==='words'?-stage.scrollTop:0;
 theater.style.translate=delta?'0 '+delta+'px':'';
}
stage.addEventListener('scroll',syncLettering,{passive:true});
function placeScenery(id){
 syncLettering();
 const v=setView(id);
 if(id==='letter'){
  ensemble.paperFactor=v.size/600;
  ensemble.paperHeight=H-parseFloat(root.style.getPropertyValue('--ph'))+max(.027*H,15)
 }
 pinPlacement(id,v);
 if(!flight?.local||!flight.initial)aimSet(v,0);
 if(id==='words'&&portrait)theater.style.setProperty('--quote-station',v.y+'px');
}

// The focal point, horizon, and lens are continuous even when the report
// changes its live text. A detour never mounts an intermediate chapter.
function aimSet(v,passing){
 const {x,y,size,spot,horizon}=v;
 const {key,night,post,distance,beyond,middle,track,shade,beam,board,paper,depth}=ensemble;
 theater.style.setProperty('--flyover',passing);
 const factor=size/600;
 const origin=x-spot*size;
 const tr=(X,Y,z)=>'translate3d('+X+'px,'+Y+'px,0) scale('+z+')';
 track.style.transform=tr(origin,y,factor);
 middle.style.transform=tr(x-(spot*.83+.085)*size,y-size*.04,factor);
 const water=night?s(1.27,2.57,spot):0;
 const towerHorizon=y-size*(.76-.24*s(.17,1.01,spot));
 // Lift the pier to the top edge as the lens tilts down to the bottles.
 const horizonY=portrait&&!night?(key==='lighthouse'?towerHorizon:y-size*.528):horizon*H;
 // Anchor the photographed horizon. Only overscan by the space the pan
 // needs, and keep the original weave square in portrait and landscape.
 const level=night?.6115:.638;
 const source=distance.firstElementChild;
 const aspect=source.naturalWidth?source.naturalWidth/source.naturalHeight:1672/941;
 const imageH=max(H*.96,1.16*W/aspect,(horizonY+4)/level);
 const imageW=imageH*aspect,pan=(1-spot)*size*.17-W*.01;
 const slack=(imageW-W)/2-1;
 distance.style.width=imageW+'px';
 distance.style.height=imageH+'px';
 distance.style.transform=tr(-.5*(imageW-W)+clamp(pan,-slack,slack),horizonY-level*imageH,1);
 depth.style.setProperty('--water-depth',((1-level)*imageH-2)+'px');
 depth.style.transform='translateY('+horizonY+'px)';
 beyond.style.transform='translate3d('+(W*.5+(1-spot)*size*.153)+'px,'+horizonY+'px,0)';
 if(beam){
   // One lighthouse. At a distance only its upper section rises above the
   // horizon; the book-shaped terraces come into view on approach.
   const approach=s(.99,2.30,spot),base=mix(horizonY+size*.006,y,approach);
   const bw=mix(min(W*.135,H*.184)*(1+.29*spot),size*.84,approach);
   const anchor=mix(W*(portrait?.852:.883)-spot*W*.036,x,approach);
   const visibleHeight=mix(.402,.979,approach)*bw*1.2;
   beam.style.width=bw+'px';beam.style.height=visibleHeight+'px';
   beam.style.transform=tr(anchor-(W*.5+(1-spot)*size*.153)-bw/2,base-visibleHeight-horizonY,1);
   beyond.style.zIndex=approach>.62?'3':'0';
   beam.style.setProperty('--terrace',4*approach*(1-approach));
   track.style.setProperty('--climb',approach)
 }
 if(post){
   // The message board and the writing paper are fastened to the wall.
   // Measure both in camera units so a sheet never jumps on a resize.
   const px=(el,left,top,w,h)=>{el.style.left=left+'px';el.style.top=top+'px';el.style.width=w+'px';el.style.height=h+'px'};
   const main=portrait?min(W*.893,H*.443):min(H*.704,W*.441);
   const boardFactor=main/600;
   px(ensemble.wall,-.39*W/boardFactor,-.556*H/boardFactor,.776*W/boardFactor,.46*H/boardFactor);
   ensemble.wall.style.opacity=passing;
   px(board,-.46*W/boardFactor,-.782*H/boardFactor,.92*W/boardFactor,.893*H/boardFactor);
   const paperFactor=ensemble.paperFactor||main/600;
   findSet('.prop-letter').style.left=((marks.letter[0]-.5)*600)+'px';
   const paperX=marks.letter[0]*600-(portrait?.51:.744)*W/paperFactor;
   const top=portrait?H-max(51,H*.077):H*.859;
   const paperH=portrait?(ensemble.paperHeight||H*.58):H;
   px(paper,paperX,-top/paperFactor,(portrait?W:W*.505)/paperFactor,paperH/paperFactor);
 }
 shade.style.opacity=(night?(1-.5*water):1)*(1-passing);
 shade.style.setProperty('--edge',y-size*1.015+'px');
 if(night){
   // The pier moves off the left edge as we look down at the water.
   // Never switch off the track, including on the last frame.
   if(ensemble.bottles){
     ensemble.bottles.style.opacity=passing*s(1.23,1.94,spot);
     ensemble.bottles.style.transform=tr(x+(2.37-spot)*size,H*(.93-.47*water),min(W/850,H/720,1.6))
   }
   theater.style.setProperty('--radio',s(.22,1.14,spot)*(1-water));
   theater.style.setProperty('--sea-view',water)
 }
}
function panSet(f,t){
 if(!f.sc){
  f.sc={a:setView(f.from),b:setView(f.to)};
 }
 const {a,b}=f.sc;
 if(t>=.465&&!f.swapped){
   stage.style.transform='';
   f.swapped=true;mount(f.to,true);world.style.opacity='1';
   f.sc.exact=setView(f.to)
 }
 const final=f.sc.exact||b;
 const u=.5-.5*cos(PI*t),lift=sin(PI*t)**2,adj=s(.465,1,t);
 const curve=k=>mix(a[k],b[k],u)+(final[k]-b[k])*adj;
 const post=ensemble.post;
 const pose={
   spot:curve('spot'),horizon:curve('horizon'),
   x:curve('x')-(portrait?0:W*.107*lift),
   y:curve('y')-H*(portrait?.052:.043)*lift,
   size:curve('size')*(1-(post?(portrait?.59:.34):.214)*lift)
 };
 aimSet(pose,s(.24,.458,t)*(1-s(.54,.75,t)));
 const out=!f.swapped,id=out?f.from:f.to;
 const original=out?a:final;
 const z=pose.size/original.size;
 const offset=pose.x+(original.spot-pose.spot)*pose.size-z*original.x;
 const dy=pose.y-z*original.y;
 const carries=id==='voice'||id==='company'||id==='topics'||id==='letter';
 if(carries){
   stage.style.transformOrigin='0 0';
   stage.style.transform='translate3d('+offset+'px,'+dy+'px,0) scale('+z+')';
   stage.style.opacity=out?1-s(post?.318:.29,.463,t):s(.466,post?.613:.725,t)
 }else{
   stage.style.transform='';
   stage.style.opacity=out?1-s(.08,.31,t):s(.69,.912,t);
   const seat=stage.querySelector('.mount');
   if(seat)seat.style.opacity=1-s(.012,.065,t)+s(.933,1,t)
 }
}
