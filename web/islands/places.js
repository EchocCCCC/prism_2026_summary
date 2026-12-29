// Global chapter numbers describe the report. These shorter names mark physical
// places on each island. Both lists are filtered by the same available page IDs.
const spots=document.createElement('nav'), depart=document.createElement('button');
spots.id='spots';spots.hidden=true;spots.setAttribute('aria-label','本岛景点');
spots.innerHTML='<span class="spot-name"><img alt=""><b class="spot-island"></b><small></small></span><span class="spot-tabs"></span>';
const tabStrip=spots.querySelector('.spot-tabs');
document.querySelector('header').insertBefore(spots,document.querySelector('.tools'));
depart.id='outbound';depart.type='button';depart.hidden=true;
document.querySelector('.tools').prepend(depart);
depart.onclick=()=>{if(depart.dataset.target)navigate(depart.dataset.target)};
// Keep enough space for the second line of navigation above the artwork.
const originalFit=fit;
fit=function fitIsland(){
 originalFit();
 if(!mobile.matches)return;
 const id=root.dataset.page;
 if(!['habit','compass','clock','peak','people','record','words','rest'].includes(id))return;
 const prose=stage.querySelector('.prose'),copy=stage.querySelector('.copy');
 if(!prose||!copy)return;
 const pad=parseFloat(getComputedStyle(copy).paddingTop);
 const photo=parseFloat(root.style.getPropertyValue('--ph'));
 const quote=prose.querySelector('.quote-space');
 const bottom=quote?Math.max(58,innerHeight*.065):9;
 const available=stage.clientHeight-pad-(prose.offsetHeight-(quote?.offsetHeight||0))-bottom;
 const height=Math.min(photo,Math.max(available,Math.min(innerWidth*.53,innerHeight*.255)));
 root.style.setProperty('--ph',Math.floor(height)+'px');
 if(quote)root.style.setProperty('--quote-y',(prose.offsetTop+quote.offsetTop)+'px');
 fitStamp()
};
let dock=null;
function updatePlaces(id){
 spots.hidden=id==='cover';
 depart.hidden=true;
 if(spots.hidden){delete root.dataset.island;return}
 const port=station(id),current=port.ids.indexOf(id);
 root.dataset.island=port.key;
 const next=pages[at+1],dest=next&&station(next.id);
 if(dock!==port){
   dock=port;
   spots.querySelector('.spot-island').textContent=port.name;
   spots.dataset.count=port.ids.length;
   tabStrip.replaceChildren(...port.ids.map(target=>{
     const b=document.createElement('button');b.type='button';b.dataset.go=target;
     b.textContent=spotNames[target];
     b.setAttribute('aria-label',spotNames[target]+' · '+byId(target).label);
     return b
   }))
 }
 const islandArt=dayArt(port,id);
 if(spots.dataset.art!==islandArt){
   spots.dataset.art=islandArt;
   spots.querySelector('img').src=art.shores[islandArt];
 }
 const index=spots.querySelector('small');
 index.textContent=(current+1)+' / '+port.ids.length;
 index.hidden=port.ids.length<2;
 spots.setAttribute('aria-label',port.name+'，第 '+(current+1)+' 个景点，共 '+port.ids.length+' 个');
 spots.classList.toggle('evening',!dayAt(id));
 for(const b of tabStrip.children){
   if(b.dataset.go===id)b.setAttribute('aria-current','page');
   else b.removeAttribute('aria-current');
 }
 if(dest&&dest!==port){
   depart.hidden=false;
   depart.dataset.target=next.id;
   depart.innerHTML=svg('sail')+'去'+dest.name;
   depart.setAttribute('aria-label','坐船去'+dest.name+' · '+spotNames[next.id])
 }
 for(const [arrow,target] of [[prev,pages[at-1]],[forward,next]]){
   const sail=target&&target.id!=='cover'&&station(target.id)!==port;
   arrow.classList.toggle('voyage-arrow',!!sail);
   arrow.setAttribute('aria-label',!target||target.id==='cover'?'回到封面':
    (sail?'坐船去'+station(target.id).name+' · ':arrow===prev?'上一景 · ':'下一景 · ')+spotNames[target.id]);
 }
}
for(const [i,p] of pages.entries()){
 if(!i)continue;
 const port=station(p.id);
 stops[i].classList.toggle('new-island',port.ids[0]===p.id);
 stops[i].setAttribute('aria-label',pad(i)+' '+port.name+' · '+spotNames[p.id]+' · '+p.label);
}

// Only an explicit visit to the panorama starts on a distant shot.
function enterFromWide(f,t,wall){
 if(!f.swapped){f.swapped=true;mount(f.to,true)}
 near=smoother(0,1,t);
 const r=rig(4,wall,idleTrip);r.prep=0;
 fade(near,f.to);frame(r,f.to,near,false)
}
function clearWalk(){
 stage.style.translate=stage.style.transform=stage.style.transformOrigin='';
 stage.querySelector('.mount')?.style.removeProperty('opacity')
}
