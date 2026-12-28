'use strict';
// Keep the labels laid out in rank order. The stitched lines follow the
// actual star centres and leave the text clear, including wrapped names.
function starField(){
 const sorted=topics.slice().sort((a,b)=>b[1]-a[1]);
 const peak=sorted[0]?.[1]||1;
 const list=sorted.map(([word,v],i)=>{
  const strength=Math.pow(v/peak,.85);
  return '<li class="harbour'+(v===peak?' lead':'')+'" style="--light:'+strength+';--delay:-'+(i*1.37)+'s">'+
   '<button type="button" aria-label="'+esc(word)+'，'+n(v)+' 条消息，点亮星星">'+
    '<svg class="polaris" aria-hidden="true" viewBox="-40 -40 80 80">'+
      '<path d="M-24-24L24 24M-24 24L24-24" stroke="#ffdf91" opacity=".72" stroke-width="1.3"/>'+
      '<path fill="#ffc662" d="M0-40Q2-6 8-5L35 0 8 5Q2 6 0 40Q-2 6-8 5L-35 0-8-5Q-2-6 0-40"/>'+
      '<path fill="#fffce5" d="M0-32Q2-3 27 0Q2 3 0 32Q-2 3-27 0Q-2-3 0-32"/>'+
    '</svg>'+
    '<span class="place"><strong>'+esc(word)+'</strong><b>'+n(v)+' <small>条</small></b></span>'+
   '</button></li>';
 }).join('');
 return '<div class="sea-chart" data-size="'+sorted.length+'">'+
  '<svg class="constellation" aria-hidden="true"><mask id="star-clear" maskUnits="userSpaceOnUse"></mask>'+
   '<g mask="url(#star-clear)"><path/><path/></g></svg>'+
  '<ol class="topic-list" aria-label="各话题的消息条数">'+list+'</ol></div>';
}
function bindStars(page){
 const chart=page.querySelector('.sea-chart');
 const nodes=[...page.querySelectorAll('.harbour')];
 const title=page.querySelector('.ocean-title');
 const paths=chart.querySelectorAll('.constellation path');
 const mask=chart.querySelector('mask');
 // Coordinates in the open sky. The telescope occupies the lower right.
 const points=[[31,39,23],[56,15,19],[51,57,23],[9,57,15],[75,24,16],
               [21,75,18],[91,10,14],[42,81,17],[9,33,17],[33,61,11]];
 chart.arrange=()=>{
  if(!nodes.length)return;
  page.classList.toggle('star-long',nodes.some(node=>node.querySelector('strong').textContent.length>8));
  const w=chart.clientWidth,compact=matchMedia('(max-width:760px),(max-aspect-ratio:11/10)').matches;
  const base=title.offsetHeight, gap=compact?8:12;
  const h=stage.clientHeight-page.offsetTop-chart.offsetTop;
  const slots=nodes.map((node,i)=>{
   const [x,y,width]=compact?[i%2?74:24,0,46]:points[i];
   const short=!compact&&h<445;
   node.style.left=x+'%';
   node.querySelector('button').style.maxWidth=(width*w/100)+'px';
   return {x,y:short&&i===4?16:y,width,node};
  });
  slots.forEach(s=>{const el=s.node.querySelector('button');s.height=el.offsetHeight;s.width=el.offsetWidth*100/w});
  let height;
  if(compact){
   const rows=Math.ceil(slots.length/2);
   const space=Math.max(51,(h-Math.min(.53*w,stage.clientHeight*.26))/Math.max(4,rows+.3));
   let top=0;
   for(let i=0;i<slots.length;i+=2){
    const a=slots[i],b=slots[i+1],line=Math.max(space,a.height+gap,(b?.height||0)+gap);
    a.cy=top+line*.48;
    if(b)b.cy=top+line*.78;
    top+=line;
   }
   height=top+space*.29;
  }else{
   // Stretch the field only when long labels need additional breathing room.
   height=Math.max(h,420);
   for(const a of slots){
    if(a.x-a.width/2<45)height=Math.max(height,(base+gap+a.height/2)*100/a.y);
    for(const b of slots){
     if(b.y>=a.y||Math.abs(a.x-b.x)>=(a.width+b.width)/2)continue;
     height=Math.max(height,((a.height+b.height)/2+gap)*100/(a.y-b.y));
    }
   }
   slots.forEach(s=>s.cy=height*s.y/100);
  }
  page.classList.toggle('star-scroll',height>h+2);
  chart.style.height=Math.floor(height)+'px';
  slots.forEach(s=>s.node.style.top=s.cy+'px');
  const origin=chart.getBoundingClientRect();
  const centers=slots.map(({node})=>{
   const r=node.querySelector('.polaris').getBoundingClientRect();
   return [r.left+r.width/2-origin.left,r.top+r.height/2-origin.top];
  });
  mask.innerHTML='<rect width="100%" height="100%" fill="white"/>'+slots.map(({node})=>{
   const r=node.querySelector('.place').getBoundingClientRect();
   return '<rect x="'+(r.left-origin.left-4)+'" y="'+(r.top-origin.top-2)+'" width="'+(r.width+8)+'" height="'+(r.height+4)+'" rx="5"/>';
  }).join('');
  const lines=compact?[[0,1,2,4,5,7,8,9],[1,3,5],[4,6,8]]:
    [[8,0,1,4,6],[8,3,5,7,2,1],[0,9,2],[3,9]];
  const d=lines.map(line=>line.filter(i=>centers[i]).map((i,k)=>(k?'L':'M')+centers[i].join(' ')).join('')).join('');
  paths.forEach(path=>path.setAttribute('d',d));
 };
 nodes.forEach(node=>{
  const star=node.querySelector('.polaris');
  node.querySelector('button').addEventListener('click',()=>{
   node.classList.toggle('alight');
   if(!effects)return;
   star.animate([{scale:'1'},{scale:'1.5',rotate:'32deg'},{scale:'1',rotate:'90deg'}],{duration:640,easing:'ease-out'});
   const trail=document.createElement('i');
   trail.className='starlight';
   node.querySelector('button').append(trail);
   const direction=node.offsetLeft>chart.clientWidth*.55?-1:1;
   if(direction<0){trail.style.rotate='20deg';trail.style.scale='-1 1'}
   const spark=trail.animate([{opacity:0,transform:'scaleX(.1)'},{opacity:1,offset:.32},
     {opacity:0,transform:'translate('+chart.clientWidth*.27+'px,0) scaleX(1.5)'}],{duration:720,easing:'ease-out'});
   spark.onfinish=()=>trail.remove();
  });
 });
 chart.arrange();
}
