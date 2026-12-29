'use strict';
// The little chart is always in the corner. The larger one is a native
// dialog over the current scene, and uses the reader's own page links.
window.chartKey=(()=>{
  let ports=[],current='',button,route,marker,caption,active=-1;
  let nodes=[],points=[],landmarks=[],places={},span=0;
  const pitch=40,mapHeight=56;
  const index=id=>ports.findIndex(port=>port.ids.includes(id));
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const ship='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2 4 14h8zM14 5l6 9h-6zM2 16h20l-4 5H6z"/></svg>';
  const enlarge='<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 7V2h5m2 0h5v5m0 2v5H9m-2 0H2V9" stroke="currentColor" stroke-width="1.7" fill="none"/></svg>';
  function picture(el,port){
    const image=new Image();
    image.alt='';image.draggable=false;
    const src=art.shores[port.key==='work'?'workday':port.key];
    image.src=typeof src==='string'?src:src.src;
    el.prepend(image);
  }
  // A bend stays tangent to its neighbours, including on the return leg.
  function waypoint(pos){
    const i=Math.min(points.length-1,Math.max(0,Math.floor(pos)));
    const a=points[i],b=points[i+1]||a,t=pos-i;
    return [a[0]+t*(b[0]-a[0]),a[1]+(3-2*t)*t*t*(b[1]-a[1])];
  }
  function pin(pos){
    const [x,y]=waypoint(pos);
    marker.style.left=x/span*100+'%';
    marker.style.top=y/mapHeight*100+'%';
    route.setAttribute('stroke-dasharray',(points.length===1?0:pos/(points.length-1))+' 1');
  }
  function mark(i){
    if(active===i)return;
    active=i;
    caption.textContent='第 '+(i+1)+' / '+ports.length+' 站';
    button.setAttribute('aria-label','打开航线全图，当前在'+ports[i].name+'，'+caption.textContent);
    nodes.forEach((node,j)=>node.classList.toggle('ck-active',j===i));
  }
  function update(id){
    current=id;
    if(!button)return;
    const i=index(id);
    button.hidden=i<0;
    button.removeAttribute('aria-disabled');
    button.classList.remove('ck-sailing');
    if(i>=0){mark(i);pin(i)}
  }
  function move(fromId,toId,f){
    if(!button)return;
    const a=index(fromId),b=index(toId);
    if(a<0||b<0||a===b)return;
    if(f>=1){update(toId);return}
    if(!button.classList.contains('ck-sailing')){
      button.classList.add('ck-sailing');
      button.setAttribute('aria-disabled','true');
      button.hidden=false;
    }
    mark(f<.5?a:b);
    pin(reduced.matches?a:a+(b-a)*Math.max(0,f));
  }

  // Link the actual island centres. A short report reflows even when whole
  // islands are absent, with no missing labels or orphaned chart segments.
  function trace(){
    const field=dialog.querySelector('.ck-sea');
    if(!dialog.open||!field)return;
    const box=field.getBoundingClientRect();
    const width=box.width,height=box.height;
    if(!width||!height)return;
    const coords=landmarks.map(el=>{
      const r=el.getBoundingClientRect();
      return [r.left+r.width/2-box.left,r.top+r.height*.60-box.top];
    });
    let path='M'+coords[0].join(' ');
    for(let i=1;i<coords.length;i++){
      const [x,y]=coords[i-1],[u,v]=coords[i];
      if(Math.abs(y-v)<20){
        const raised=(i%2?-.14:.105)*Math.abs(x-u);
        path+=' C'+[x+(u-x)*.36,y+raised,u-(u-x)*.36,v+raised,u,v].join(' ');
      }else{
        const edge=x>width/2?width+6:-6;
        path+=' C'+[edge,y,edge,v,u,v].join(' ');
      }
    }
    const lane=field.querySelector('.ck-lane');
    lane.setAttribute('viewBox','0 0 '+width+' '+height);
    for(const line of lane.children)line.setAttribute('d',path);
  }
  function locate(){
    const field=dialog.querySelector('.ck-sea');
    if(!field)return;
    const width=field.clientWidth;
    const cols=Math.min(ports.length,width<580?2:width<860?3:ports.length>4?Math.ceil(ports.length/2):ports.length);
    const rows=Math.ceil(ports.length/cols);
    field.style.setProperty('--cols',cols);
    field.style.setProperty('--rows',rows);
    Array.from(field.querySelectorAll('.ck-port')).forEach((el,i)=>{
      const row=Math.floor(i/cols),remaining=Math.min(ports.length-row*cols,cols);
      const offset=row%2?cols-1-i%cols:i%cols;
      const start=offset*2+1+(row%2?-1:1)*(cols-remaining);
      el.style.gridColumn=start+' / span 2';
      el.style.gridRow=row+1;
    });
    trace()
  }
  function open(){
    if(button.hidden||button.hasAttribute('aria-disabled')||dialog.open)return;
    const all=ports.map((port,i)=>{
      const selected=port.ids.includes(current);
      const links=port.ids.map(id=>{
        const num=pad(pages.findIndex(page=>page.id===id));
        const label=esc(places[id]);
        return jump(id,'<small>'+num+'</small><span>'+label+'</span>','ck-page'+(id===current?' ck-current':''));
      }).join('');
      return '<li class="ck-port'+(selected?' ck-here':'')+'">'+
        jump(port.ids[0],'<span class="ck-art"></span><b>'+esc(port.name)+'</b>','ck-port-go')+
        '<div class="ck-chapters">'+links+'</div></li>';
    }).join('');
    const route='<svg class="ck-lane" aria-hidden="true" preserveAspectRatio="none"><path/><path/></svg>';
    pop('航线全图','<div class="ck-sea">'+route+'<ol>'+all+'</ol></div>','chart-map');
    const field=dialog.querySelector('.ck-sea');
    field.querySelector('.ck-current')?.setAttribute('aria-current','page');
    landmarks=Array.from(field.querySelectorAll('.ck-art'));
    landmarks.forEach((mark,i)=>{
      mark.parentElement.setAttribute('aria-label','前往'+ports[i].name+'，'+places[ports[i].ids[0]]);
      picture(mark,ports[i]);
    });
    if(art.seaweave)dialog.style.setProperty('--ck-water','url("'+art.seaweave+'")');
    // One handler for island and chapter clicks. The reader will receive the
    // same data-go event, even if this is the page already under the chart.
    field.onclick=ev=>{if(ev.target.closest('button[data-go]'))dialog.close()};
    const resize=new ResizeObserver(locate);
    resize.observe(field);
    for(const el of landmarks)resize.observe(el);
    locate();
    const inside=dialog.querySelector('#inside');
    const here=field.querySelector('.ck-here');
    if(here&&inside.scrollHeight>inside.clientHeight){
      const a=here.getBoundingClientRect(),b=inside.getBoundingClientRect();
      if(a.bottom>b.bottom)inside.scrollTop=a.top-b.top-(b.height-a.height)/2;
    }
    dialog.addEventListener('close',()=>{
      resize.disconnect();
      if(!dialog.open||!dialog.classList.contains('chart-map')){
        landmarks=[];dialog.style.removeProperty('--ck-water');field.remove();
      }
    },{once:true});
  }

  function init(stops,names){
    places=names;
    button?.remove();active=-1;
    ports=stops.map(p=>({...p,ids:p.ids.filter(id=>id!=='cover'&&byId(id))})).filter(p=>p.ids.length);
    if(!ports.length){button=null;return}
    // Short reports keep the illustrated stops at the same scale.
    span=ports.length*pitch;
    points=ports.map((_,i)=>[pitch*(i+.5),[39,20,30,42,26,19,40][i]||32]);
    const path='M'+points.map(([x,y],i)=>{
      if(!i)return x+','+y;
      const [a,b]=points[i-1];
      return ' C'+[a+(x-a)/3,b,x-(x-a)/3,y,x,y].join(' ');
    }).join('');
    button=document.createElement('button');button.id='chart-key';button.hidden=true;
    button.setAttribute('aria-haspopup','dialog');button.setAttribute('aria-controls','paper');
    button.type='button';
    button.style.setProperty('--ck-steps',ports.length);
    button.style.setProperty('--ck-span',span+' / '+mapHeight);
    button.innerHTML='<span class="ck-mini" aria-hidden="true"><svg class="ck-line" viewBox="0 0 '+span+' '+mapHeight+'"><path d="'+path+'"/><path pathLength="1" d="'+path+'"/></svg>'+
      ports.map((_,i)=>'<i style="left:'+points[i][0]/span*100+'%;top:'+points[i][1]/mapHeight*100+'%"></i>').join('')+
      '<span class="ck-vessel"><span class="ck-flag"></span>'+ship+'</span></span><span class="ck-where"><small>航线全图 '+enlarge+'</small><b></b></span>';
    nodes=Array.from(button.querySelectorAll('i'));
    nodes.forEach((el,i)=>picture(el,ports[i]));
    caption=button.querySelector('b');marker=button.querySelector('.ck-vessel');
    route=button.querySelector('.ck-line path:last-child');
    button.onclick=open;
    document.body.append(button);
    update(current||document.body.dataset.page);
  }
  return {init,update,move};
})();
