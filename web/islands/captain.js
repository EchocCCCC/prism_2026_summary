// The blade follows an elliptical arc projected about a brass rowlock.
// Drive goes astern while submerged. The shaft returns feathered above the surface.
const driveAt=.186, driveTime=.39;
function strokePose(t){
 let start=clamp(t,0,driveAt+power+driveTime), pass=(start-driveAt)/power;
 let phase=pass-Math.floor(pass), fy=phase*power;
 let sweep=fy<driveTime?1-ease(fy/driveTime):ease((fy-driveTime)/(power-driveTime));
 const reach=1.02*sweep*2-1.09;
 let release=fy<driveTime ? 0 : sin(PI*remap(fy,driveTime,power))**1.42;
 let seat=s(.065,.19,t)*(1-s(1.20,1.42,t));
 let dx=mix(-.432,.531*sin(reach),seat);
 let dy=mix(.111,.192+.122*cos(reach)-release*.151,seat);
 let wet=clamp((dy-.234)*16);
 return {dx,dy,wet,release,seat}
}
function scull(R,far){
 let {boat:b,t}=R;
 let {dx,dy,wet,release,seat}=strokePose(t);
 if(R.back)dx=-dx*seat+dx*(1-seat);
 ctx.save();ctx.translate(b.x,b.y);ctx.rotate(b.angle);
 const w=b.w;ctx.scale(w,w);ctx.translate(far?.024:-.071,far?-.207:-.154);
 if(far){dy=mix(.059,dy*.22-.033-.092*release,seat);dx=dx*mix(.85,1.13,seat)}
 let len=Math.hypot(dx,dy);
 let a=Math.atan2(dy,dx);ctx.rotate(a);
 let thickness=far?.009:.0127;
 // Shaft, lit top edge, stitches and blade are independently rendered geometry.
 function grad(h){
  let g=ctx.createLinearGradient(0,-h,0,h);
  ['#723217','#db812a','#ffd271','#ffeda4','#cc7218','#77310f'].forEach((c,i)=>g.addColorStop(i/5,c));return g
 }
 ctx.beginPath();ctx.moveTo(-.049,0);ctx.lineTo(len*.82,0);stroke('#542c19',thickness*2.45);stroke(grad(thickness),thickness*1.95);
 const blade=.041*(1-release*.63)*(far?.68:1),neck=len*.64;
 ctx.beginPath();ctx.moveTo(neck,-thickness*.79);
 ctx.bezierCurveTo(len*.77,-thickness*.8,len*.74,-blade,len*.844,-blade);
 ctx.lineTo(len-.024,-blade);ctx.quadraticCurveTo(len+.006,-blade,len,0);
 ctx.quadraticCurveTo(len+.006,blade,len-.024,blade);ctx.lineTo(len*.844,blade);
 ctx.bezierCurveTo(len*.74,blade,len*.77,thickness*.8,neck,thickness*.79);ctx.closePath();
 stroke('#70300c',.004);ctx.fillStyle=grad(blade*1.23);ctx.fill();
 ctx.beginPath();ctx.moveTo(len*.8,-blade*.44);ctx.lineTo(len-.022,-blade*.52);
 stroke('#71381782',.0038);ctx.beginPath();ctx.moveTo(len*.8,blade*.46);ctx.lineTo(len-.025,blade*.55);stroke('#fff3b6ab',.004);
 for(let i=0;i<6;i++){
  let x=neck+(.027-i*.008);
  ctx.beginPath();ctx.moveTo(x,-thickness);ctx.lineTo(x+.003,thickness);stroke(i%2?'#452710':'#fcbc52',.0075)
 }
 if(!far){
  disk(.0,.0,.029,'#38220b');disk(0,0,.025,'#e08a32');disk(.002,.005,.019,'#ffe38a');
  disk(.001,.001,.013,'#824218');disk(.003,.003,.008,'#cca153')
 }
 ctx.restore();
 if(!far&&wet>0){
  const x=b.x+w*((dx-.071)*cos(b.angle)-(dy-.154)*sin(b.angle)),
  y=b.y+w*((dy-.154)*cos(b.angle)+(dx-.071)*sin(b.angle));
  froth(x,y-.01*w,w*.11,wet,2*t+1);
 }
}
// Every trail particle is located where it was shed. Moving the camera doesn't drag the wake along with it.
function wake(R){
 const {project,boat:b}=R, dir=R.back?-1:1;
 const t=R.t;
 const shed=at=>location(at);
 if(t<.045||t>2.16)return;
 ctx.save();
 for(let side of [-1,1]){
  for(let j=0;j<3;j++){
   for(let i=0;i<32;i++){
    const age=.56*i/32+.007, born=t-age;
    if(born<.03||born>1.56)continue;
    const speed=s(0,.35,born)*(1-s(.976,1.5,born));
    let p=shed(born),start=.304*(portrait?1.164:1);
    let z=p.z+side*start*(.063+age*(.69+.093*j)+.014*sin(36*age+7*t+j));
    let x=p.x-start*(.17+.066*j+.19*age);
    let f=project(x,z),r=f.k*start;
    let power=speed*(1-s(.018,.56,age))*(.76+.19*sin(i*2.11+j));
    ctx.globalAlpha=power*(j==0?.9:.54);
    ctx.beginPath();ctx.moveTo(f.x,f.y);
    ctx.quadraticCurveTo(f.x-dir*.07*r,f.y-(.004+.01*sin(j+i))*r,f.x-dir*.153*r,f.y+.003*r);
    stroke(j==1?'#99eaff':'#fffcea',min(8,r*(.004+.012*power)));
   }
  }
 }
 // Little beads break from the oar on each release. A ring hangs briefly at each catch.
 for(let n=0;n<2;n++){
  let enter=driveAt+n*power;
  for(let i=0;i<23;i++){
   let born=enter+.019+.243*noise(6*n+i+36), age=t-born;
   if(age<0||age>.36)continue;
   let a=shed(born),sp=strokePose(born);
   let f=project(a.x+(sp.dx-dir*.075)*.309-age*(.12+.32*noise(2*i+261)),a.z+.106+age*.14);
   let r=f.k*.309,h=age*(.51+.93*noise(1+i+53*n)-4.52*age);
   if(h<-.003)continue;
   ctx.globalAlpha=(.92-.32*noise(i+60))*s(0,.036,age)*(1-s(.216,.35,age));
   disk(f.x,f.y-(h-.023)*r,r*(.005+.008*noise(i+6)),'#f6fffb');
  }
  let age=t-(enter+.235);
  if(age>0&&age<.44){
   let p=shed(enter+.235),f=project(p.x-.14,p.z+.192);
   ctx.globalAlpha=.62*(1-s(.04,.44,age));ctx.beginPath();
   ctx.ellipse(f.x,f.y,(.014+.213*age)*f.k,(.004+.034*age)*f.k,0,0,tau);
   stroke('#e5fbff',.002*f.k)
  }
 }
 ctx.restore()
}
function froth(x,y,w,opacity,t){
 ctx.save();ctx.globalAlpha=opacity;
 for(let i=0;i<3;i++){
  ctx.beginPath();ctx.moveTo(x-w*.58,y+.061*w*i);
  ctx.quadraticCurveTo(x,y-w*(.22+.087*sin(t*17+i)),x+w*.66,y+w*.074*i);
  stroke(i==2?'#f7ffff':'#73dafc',w*.12)
 }
 for(let j=0;j<8;j++){
   let u=(t*2.18+noise(j+138))%1;
   disk(x+(noise(j*3+20)-.5)*w*1.55,y-.47*w*4*u*(1-u)*noise(j+89),.04*w*(1-u)+.013*w,'#fffdf2')
 }
 ctx.restore()
}
function craft(R,actor){
 const {boat:b,time,speed}=R,{x,y,w}=b;
 if(y-w*.45>H||x+w<0||x-w>W)return;
 const t=R.t;
 ctx.save();
 halo(x,y,w*.556,w*.085,'#00234ab0');
 reflection('skiff',b,time,.55);
 wake(R);
 scull(R,true);
 ctx.save();ctx.translate(x,y);ctx.rotate(b.angle);
 const im=getArt('skiff',w);
 const h=w*img.skiff.height/img.skiff.width;
 ctx.drawImage(im,-w/2,-h,w,h);
 ctx.restore();
 if(actor){
  if(actor.underRim)inSeat(actor,actor.underRim);else paintCaptain(actor);
  // Only the rail in front of the passenger occludes their lower edge.
  ctx.save();ctx.translate(x,y);ctx.rotate(b.angle);
  ctx.scale(w,w);
  clipRail(h/w);
  ctx.drawImage(im,-.5,-h/w,1,h/w);
  ctx.restore();
 }
 // The waterline clips the lower planks. Bow foam grows on the drive and settles in the shallows.
 for(let side of [-1,1]){
  for(let j=0;j<4;j++){
   let rise=.007+.004*cos(time*6+2*j);
   ctx.beginPath();
   for(let i=0;i<=32;i++){
    let f=i/32,u=(.44*f)*side;
    let dx=x+u*w,wave=y+w*(u*b.angle+.004*j-.021-.018*f**5+rise*sin(f*11+time*4+j*.6));
    if(i===0)ctx.moveTo(dx,wave);else ctx.lineTo(dx,wave)
   }
   ctx.globalAlpha=.62-.058*j;stroke(['#09729e','#5ecbda','#ebfeff','#68e1eb'][j],(.010-.00127*j)*w);
  }
 }
 ctx.globalAlpha=1;
 if(speed>.001){
   froth(x+.413*w,y+w*(b.angle*.4-.033),.154*w*speed,.94,2.4+t);
   froth(x-.392*w,y-w*(b.angle*.38+.012),.189*w*speed,.93,4+t);
 }
 const land=R.age-leap.board;
 if(land>0&&land<.235){
  const f=s(0,.041,land)*(1-s(.053,.235,land));
  for(const sign of [-1,1])froth(x+w*.365*sign,y-w*.028,w*.156*f,f,land+3);
 }
 let stop=s(1.265,1.477,t)*(1-s(1.49,1.856,t));
 if(stop>.0001){
  ctx.save();ctx.globalAlpha=stop*.9;ctx.beginPath();
  ctx.ellipse(x+(R.back?-1:1)*w*.396,y-w*.011,w*(.05+.32*(t-1.231)),w*(.012+.065*(t-1.231)),0,-2.14,2.14);stroke('#fffcdd',w*.007);ctx.restore();
  froth(x+(R.back?-1:1)*.423*w,y-w*.03,w*.142*stop,.9,4+t)
 }
 scull(R,false);
 ctx.restore()
}
