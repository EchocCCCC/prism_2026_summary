// Positions represent the centre of the base of a single triangular character.
// Stage anchors (workstation, rowboat, hammock) are projected independently.
function aboard(R){
 const {boat:b,age,t}=R,w=b.w;
 const exert=sin((t-driveAt)/power*tau)*R.speed;
 const release=s(leap.jump-.10,leap.jump,age);
 const balance=impact(age-leap.board,33,12);
 const dx=w*(.011-.019*exert+.079*release)*R.dir;
 const dy=w*(-.081+.025*release+.029*balance);
 return {x:b.x+dx*cos(b.angle)-dy*sin(b.angle),
   y:b.y+dx*sin(b.angle)+dy*cos(b.angle),
   h:.552*w,roll:b.angle+R.dir*(.115*exert+.092*balance+.084*release),west:R.back}
}
function bed(R){
 const {holiday:p,age,time}=R,w=p.w;
 const leaving=R.trip.from.key==="holiday"&&R.trip.to!==R.trip.from;
 const hit=leaving?age-leap.leave:age-leap.rest;
 // Small damped swing along the berth and a tighter response in the suspension.
 const dir=leaving?-1:1;
 const swing=dir*impact(hit,15,6.6), flex=dir*impact(hit,30.4,11.9);
 const load=leaving?1-s(0,.099,hit):s(0,.076,hit);
 const slack=sin(time*1.91)*load;
 const angle=.029*swing+.012*slack;
 const x=p.x+w*(-.088+.017*swing+.0057*slack);
 const y=p.y+w*(.303-img.holiday.height/img.holiday.width+.015*load+.023*flex+.0016*cos(time*2.48));
 const reclining=leaving?1-s(.05,1,R.prep):s(.012,.228,hit);
 const width=w*.451,settle=-.48*reclining-.081*swing;
 const by=.335*width, bx=-.004*w+.032*w*reclining;
 return {x,y,angle,width,body:{
  x:x+bx*cos(angle)-by*sin(angle),
  y:y+bx*sin(angle)+by*cos(angle),
  h:w*(.215+.035*reclining),roll:angle+settle+.012*sin(time*2.18)*load,
  shades:leaving?1-s(.02,.76,R.prep):s(.051,.211,hit),glint:leaving?1:remap(hit,.163,.557)
 }}
}
function rope(x1,y1,x2,y2,w){
 ctx.lineCap='round';
 ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);
 stroke('#714021',w*1.3);stroke('#ffeac0',w);
 ctx.setLineDash([.27*w,.5*w]);stroke('#ac693a',w*.89);ctx.setLineDash([])
}
function swingSeat(R,S,front){
 const p=R.holiday,w=p.w,m=S.width;
 if(p.x-.5*w>W||p.x+.5*w<0)return;
 ctx.save();
 if(!front){
  halo(S.x,p.y-.114*w,.175*w,.022*w,'#743e248c');
  for(let i of [-1,1]){
   let ex=S.x+i*.464*m*cos(S.angle)-.03*m*sin(S.angle);
   let ey=S.y+i*.464*m*sin(S.angle)+.03*m*cos(S.angle);
   let tx=p.x+(i<0?-.339:.168)*w,ty=p.y+w*(.288-img.holiday.height/img.holiday.width);
   rope(tx,ty,ex,ey,w*.008);
   ctx.save();ctx.translate(tx,ty);ctx.rotate(i===1?.19:.39);
   for(let k=-1;k<=1;k++){
    const path=(y,width,color)=>{
      ctx.beginPath();ctx.moveTo(-w*.027,(k*.008+y)*w);
      ctx.quadraticCurveTo(0,(k*.008+.008+y)*w,w*.027,(k*.008+y)*w);
      stroke(color,w*width)
    };
    path(.001,.0103,'#6d371b');
    path(.0004,.009,'#cd914b');
    path(-.0006,.0074,'#ffdc9b');
    for(let m=0;m<11;m++){
      let x=-.0247+m*.00496,y=k*.008+.004*(1-(x/.028)**2);
      ctx.beginPath();ctx.moveTo((x+.0018)*w,(y-.0032)*w);
      ctx.quadraticCurveTo((x-.0028)*w,y*w,(x-.0022)*w,(y+.0037)*w);
      stroke('#8c4d21bf',.00185*w);
      ctx.beginPath();ctx.moveTo((x+.0025)*w,(y-.003)*w);
      ctx.lineTo(x*w,(y+.0001)*w);stroke('#fff5cf',.00176*w)
    }
   }
   ctx.restore();
  }
 }
 ctx.translate(S.x,S.y);ctx.rotate(S.angle);ctx.scale(m,m);
 if(front){
  // Re-draw only the near fold, keeping the passenger tucked behind the fabric.
  ctx.beginPath();ctx.moveTo(-.40,.173);
  ctx.bezierCurveTo(-.243,.30,-.107,.326,0,.326);
  ctx.bezierCurveTo(.115,.326,.271,.29,.40,.173);
  ctx.lineTo(.427,.423);ctx.lineTo(-.426,.423);ctx.closePath();ctx.clip()
 }
 ctx.drawImage(getArt('sling',m),-.5,0,1,img.sling.height/img.sling.width);
 ctx.restore()
}
function inSeat(q,S){
 // Intersect the passenger with the cloth before drawing the nearer striped edge.
 ctx.save();
 const view=ctx.getTransform();
 ctx.translate(S.x,S.y);ctx.rotate(S.angle);ctx.scale(S.width,S.width);
 ctx.beginPath();ctx.moveTo(-1,-1);ctx.lineTo(1,-1);ctx.lineTo(1,.11);
 ctx.lineTo(.4,.204);ctx.bezierCurveTo(.22,.348,-.22,.425,-.4,.204);
 ctx.lineTo(-1,.165);ctx.closePath();ctx.clip();ctx.setTransform(view);
 paintCaptain(q);
 ctx.restore()
}
function spectacles(q){
 const alpha=q.shades;
 if(!alpha)return;
 ctx.save();ctx.globalAlpha=alpha;
 ctx.translate(35,-179-(1-alpha)*57);
 ctx.rotate(-.083);
 ctx.beginPath();ctx.moveTo(-94,-13);ctx.lineTo(-62,-11);ctx.moveTo(-8,-6);ctx.quadraticCurveTo(0,-13,9,-6);ctx.moveTo(60,-10);ctx.lineTo(68,-13);
 stroke('#0b1933',10);
 for(let side of [-1,1]){
  ctx.save();ctx.scale(side,1);ctx.translate(7,0);
  ctx.beginPath();ctx.moveTo(2,-12);
  ctx.quadraticCurveTo(15,-18,52,-15);ctx.quadraticCurveTo(60,-14,56,3);
  ctx.quadraticCurveTo(52,29,32,29);ctx.quadraticCurveTo(7,29,3,9);
  ctx.quadraticCurveTo(-1,-6,2,-12);ctx.closePath();
  let tone=ctx.createLinearGradient(0,-13,0,30);
  tone.addColorStop(0,'#091124');tone.addColorStop(.51,'#16385c');
  tone.addColorStop(.68,'#57afba');tone.addColorStop(.73,'#1d7092');tone.addColorStop(1,'#031a35');
  ctx.fillStyle=tone;ctx.fill();
  ctx.save();ctx.clip();
  // A sunlit fringe of the opposite palm, mirrored in the two lenses.
  ctx.translate(35+side*8,15);ctx.rotate(.14*side);ctx.scale(.79,.79);
  ctx.beginPath();ctx.moveTo(2,1);ctx.quadraticCurveTo(-2,-6,-3,-16);stroke('#0f2a43',1.7);
  ctx.translate(-3,-16);
  for(let j=0;j<5;j++){
   ctx.save();ctx.rotate(j*.78-1.53);
   ctx.beginPath();ctx.moveTo(0,0);ctx.quadraticCurveTo(4,-9,10,-6);
   ctx.quadraticCurveTo(5,-6,0,0);ctx.fillStyle='#0f273f';ctx.fill();ctx.restore()
  }
  ctx.restore();
  ctx.beginPath();ctx.moveTo(2,-12);
  ctx.quadraticCurveTo(15,-18,52,-15);ctx.quadraticCurveTo(60,-14,56,3);
  ctx.quadraticCurveTo(52,29,32,29);ctx.quadraticCurveTo(7,29,3,9);
  ctx.quadraticCurveTo(-1,-6,2,-12);ctx.closePath();
  stroke('#0a1936',7);ctx.setLineDash([.64,1.9]);stroke('#4f648d8c',4);ctx.setLineDash([]);
  ctx.beginPath();ctx.moveTo(8,-9);ctx.quadraticCurveTo(24,-14,50,-11);stroke('#58829c',2.2);
  disk(55,-13,2.3,'#ffda8a');

  ctx.beginPath();ctx.moveTo(33,-7);ctx.lineTo(25,5);stroke('#c4effe96',3.2);
  ctx.restore()
 }
 if(q.glint>0&&q.glint<1)star(46,-10,13*sin(PI*q.glint),'#fffedb');
 ctx.restore()
}
function paintCaptain(q){
 const m=q.h/360;
 ctx.save();ctx.translate(q.x,q.y);ctx.rotate(q.roll);ctx.scale(q.west?-m:m,m);
 ctx.drawImage(getArt('hero',m*540),-300,-360,540,360);
 spectacles(q);ctx.restore()
}
function jump(a,b,f,lift,turn){
 // A ballistic arc between moving supports. Take the endpoints at launch / impact
 // so the camera dolly never makes the airborne captain reverse direction.
 const m=f*.79+.21*ease(f);
 return {x:mix(a.x,b.x,m),y:mix(a.y,b.y,f)-lift*4*f*(1-f),
         h:mix(a.h,b.h,ease(f))*(1+.058*sin(PI*f)),
         roll:mix(a.roll,b.roll,f)+turn*sin(tau*f-.04)*sin(PI*f)}
}
