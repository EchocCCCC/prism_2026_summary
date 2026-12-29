// Departure and arrival share the same anchored space. A chapter's own DOM
// remains the source of truth for statistics, charts and text interactions.
const routes=[
 ['启航港','pier',['first','ports'],1,.226,.82,.215],
 ['时光岛','work',['habit','compass','clock'],1],
 ['度假岛','holiday',['rest'],1],
 ['灯塔岛','lighthouse',['peak','people','record'],1,.254,.855,.221],
 ['灵感岛','observatory',['topics','words','company'],0,.221,.874,.205],
 ['回信港','post',['voice','letter'],1,.205,.849,.236],
 ['宝藏岛','treasure',['medal'],1,.263,.878,.281]
].map(([name,key,ids,day,x,y,h],ordinal)=>({name,key,ids:ids.filter(byId),day,x,y,h,ordinal})).filter(o=>o.ids.length);
const station=id=>routes.find(o=>o.ids.includes(id))||routes[0];
const spotNames={
 first:'登船口',ports:'驾驶舱',habit:'计划台',compass:'窗边钟',clock:'船长工位',
 rest:'椰林吊床',peak:'收信处',people:'纸船栈桥',record:'山顶灯塔',
 topics:'观星台',words:'广播站',company:'海上邮局',voice:'留言墙',letter:'船长书桌',medal:'藏宝滩'
};
// A late message changes the light in one room, never the whole itinerary.
const dayAt=id=>id==='clock'&&afterHours?0:station(id).day;
const dayArt=(port,id)=>port.key==='work'&&dayAt(id)?'workday':port.key;
const passage=(a,b)=>({
 from:station(a),to:station(b),fromDay:dayAt(a),toDay:dayAt(b),
 officeDay:dayAt(station(a).key==='work'?a:b),
 back:pages.findIndex(p=>p.id===b)<pages.findIndex(p=>p.id===a)
});
function standing(r,port){
 if(port.key==='holiday')return bed(r).body;
 if(port.key==='work')return atOffice(r);
 const q=r[port.key],w=q.w;
 const hit=r.trip.from===port?0:impact(r.age-leap.rest,23,8);
 return {x:q.x+w*(port.x-.5),y:q.y-(1-port.y)*w*img[port.key].height/img[port.key].width,
   h:port.h*w,roll:.021*cos(r.time*2.35)+hit*.19}
}
function glimmer(p,x,y,size,time,color){
 const f=.5+.5*sin(time*2.4+x*13);
 const sx=p.x+(x-.5)*p.w,sy=p.y-(1-y)*p.w*2/3;
 halo(sx,sy,size*p.w*2.5,size*p.w*2.5,'#ffbc4996');
 star(sx,sy,size*p.w*(.25+f),color)
}
function trimDock(r,k){
 const p=r[k];
 if(p.x+p.w*.55<0||p.x-p.w*.55>W)return;
 if(k==='treasure'){
  for(const [x,y] of [[.691,.517],[.772,.729],[.574,.827],[.64,.777],[.881,.598]])
   glimmer(p,x,y,.019,r.time,'#ffffdf')
 }else if(k==='lighthouse')glimmer(p,.828,.182,.034,r.time,'#fff7c1');
 else if(k==='post')glimmer(p,.625,.282,.012,r.time,'#fffdf0');
 else if(k==='pier')glimmer(p,.896,.451,.020,r.time,'#fff9cb');
 else if(k==='observatory')glimmer(p,.568,.205,.024,r.time,'#b8f5ff')
}
function actor(r){
 const {age,trip}=r,{from,to,back}=trip;
 const S=r.holiday?bed(r):null;
 if(S)swingSeat(r,S,false);
 function capture(at){
  const f=rig(at,r.time+(at-r.age)*.67,trip);
  f.prep=1;return f;
 }
 const berthed=age<leap.leave?from:age>=leap.rest?to:null;
 let q;
 if(berthed){
  if(berthed.key==='holiday')inSeat(S.body,S);
  else if(berthed.key!=='work'){
    const still=standing(r,berthed);
    halo(still.x,still.y,.603*still.h,.078*still.h,'#441c0fc2');
    paintCaptain(still)
  }
 }else if(age<leap.board){
   const start=standing(capture(leap.leave),from),end=aboard(capture(leap.board));
   q=jump(start,end,remap(age,leap.leave,leap.board),U*(portrait?.165:.21),.247*r.dir)
 }else if(age<leap.jump)q=aboard(r);
 else {
   const start=aboard(capture(leap.jump)),end=standing(capture(leap.rest),to);
   q=jump(start,end,remap(age,leap.jump,leap.rest),U*(portrait?.168:.225),.238*r.dir)
 }
 if(q)q.west=back;
 if(S&&q&&((from.key==='holiday'&&age<leap.leave+.08)||(to.key==='holiday'&&age>leap.rest-.08)))q.underRim=S;
 if(S&&berthed)swingSeat(r,S,true);
 craft(r,q);
 if(S&&!berthed)swingSeat(r,S,true);
}
function treasureLens(r,near){
 const p=r.treasure,k=p.w,b=r.boat;
 const width=portrait?min(W*1.08,max(.58*W,(H-beachTop-28)*1.48)):min(W*.673,H*1.165);
 p.w=k*pow(width/k,near);
 p.x=mix(p.x,portrait?W*.486:W*.679,near);
 p.y=mix(p.y,portrait?H-48:H*.91,near);
 b.y+=near*.535*H;b.x-=near*.18*W;
 r.horizon=mix(r.horizon,portrait?.71*H:.596*H,near)
}
function panorama(r){
 backdrop(r);gulls(r);
 for(const key of [r.trip.from.key,...(r.trip.from!==r.trip.to?[r.trip.to.key]:[])]){
   if(key!=='sea'){shore(r,key);trimDock(r,key)}
 }
 actor(r)
}
// The full-window plate and the miniature bay show the same lamp. Framing
// uses the actual CSS illustration bounds, including the portrait crop.
function windowLens(r,near,bounds){
 const d=1-near,P=position(r,d,bounds);
 if(d>.155){
  ctx.save();ctx.translate(P.px,P.py);ctx.scale(P.z,P.z);ctx.translate(-P.tx,-P.ty);
  panorama(r);ctx.restore()
 }
 if(d<.825)closeup(r,d,P)
}
const faces={
 cover:[.72,.56,.60,.685],first:[.644,.429,.455,.71],ports:[.53,.42,.385,.669],
 habit:[.287,.45],compass:[.698,.33],clock:[.512,.48],peak:[.56,.296],
 people:[.785,.727],record:[.529,.614],topics:[.837,.675],words:[.592,.59],
 company:[.925,.17,.79,.12],voice:[.5,.5],letter:[.541,.622]
};
let placement=null;
function compose(id){
 world.style.removeProperty('transform');
 const panel=world.querySelector('.land');
 const a=panel.getBoundingClientRect();
 const f=faces[id]||[.5,.5];
 const x=a.left+a.width*(portrait&&f[2]?f[2]:f[0]);
 const y=a.top+a.height*(portrait&&f[3]?f[3]:f[1]);
 const copy=stage.querySelector('.prose');
 beachTop=portrait&&copy?max(.35*H,copy.getBoundingClientRect().bottom+5):0;
 placement={box:a,x,y}
}
function plate(r,port,id,near){
 // Move the optical axis towards the captain before opening out into the
 // shared ocean. The sky and the water move less than the foreground.
 const {x,y}=placement,a=id==='cover'?aboard(r):standing(r,port),v=s(.08,1,near);
 const z=pow(portrait?1.54:1.82,v);
 const cx=a.x,cy=a.y-a.h*.625;
 const mx=mix(cx,x,v),my=mix(cy,y,v);
 ctx.save();ctx.translate(mx,my);ctx.scale(z,z);ctx.translate(-cx,-cy);
 panorama(r);ctx.restore();
 if(near>0){
   const f=.46+.54*v;
   world.style.transformOrigin='0 0';
   world.style.transform='translate3d('+(mx-x*f)+'px,'+(my-y*f)+'px,0) scale('+f+')';
   world.style.opacity=s(.27,.77,near);
   const feather=1-s(.67,.99,near);
   const size=(1.9-1.64*feather)*max(W,H);
   // Feather both the moving lens and the panel edges on ultrawide screens.
   const edge=10*(1-v);
   const rim=axis=>'linear-gradient('+axis+',transparent,#000 '+edge+'%,#000 '+(100-edge)+'%,transparent)';
   world.style.maskImage=near<.999?[
     'radial-gradient(circle at '+x+'px '+y+'px,#000 '+(size*.42)+'px,transparent '+size+'px)',
     rim('to right'),rim('to bottom')
   ].join(','):'none'
 }
}
function frame(r,id,near,showLabel=false){
 ctx.lineJoin=ctx.lineCap='round';
 if(!near){
  world.style.opacity='0';panorama(r);
 }else if(id==='rest'||id==='medal'){
  world.style.opacity='0';
  if(id==='rest')beachLens(r,near);
  else treasureLens(r,near);
  panorama(r);
 }else if(id==='clock'&&afterHours){
  windowLens(r,near,placement.box);
  world.style.opacity=s(.705,.98,near)
 }else plate(r,station(id),id,near);
 if(showLabel)labelPort(r,station(id),1-s(.02,.38,near));
}
function labelPort(r,port,alpha){
 if(alpha<.001)return;
 const dark=dayAt(home())===0;
 const size=portrait?min(W*.09,H*.048):min(W*.041,H*.068);
 const x=portrait?.5*W:port.key==='work'?.751*W:.21*W;
 const y=portrait?.242*H:.385*H;
 ctx.save();ctx.globalAlpha=alpha;ctx.textAlign='center';
 ctx.font='700 '+size+'px "PingFang SC","Microsoft YaHei",sans-serif';
 ctx.fillStyle=dark?'#fff5cf':'#092e55';
 ctx.fillText(port.name,x,y);
 ctx.font='600 '+max(12,size*.312)+'px Arial,sans-serif';
 ctx.fillStyle=dark?'#ffce6d':'#145483';
 ctx.fillText('—   '+pad(routes.indexOf(port)+1)+'  /  '+pad(routes.length)+'   —',x,y-size*1.39);
 ctx.restore()
}
