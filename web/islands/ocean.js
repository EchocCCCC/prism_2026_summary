// Shells of light, islands and wavelets have separate depths. No full-page frames.
function disk(x,y,r,color){ctx.beginPath();ctx.arc(x,y,r,0,tau);ctx.fillStyle=color;ctx.fill()}
function stroke(color,w){ctx.lineWidth=w;ctx.strokeStyle=color;ctx.stroke()}
function halo(x,y,rx,ry,c){
 ctx.save();ctx.translate(x,y);ctx.scale(rx,ry);
 let g=ctx.createRadialGradient(0,0,0,0,0,1);
 g.addColorStop(0,c);g.addColorStop(1,c.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(-1,-1,2,2);ctx.restore()
}
function cached(w,h,fn){
 let el=document.createElement('canvas');el.width=w;el.height=h;
 const g=el.getContext('2d');g.imageSmoothingQuality='high';fn(g,w,h);return el
}
function prep(){
 for(const id of ['work','workday','holiday','pier','lighthouse','observatory','post','treasure','skiff','hero','sling']){
  let original=img[id];
  const h=(original.height/original.width*680)|0;
  layers[id]=cached(680,h,(g,w,h)=>g.drawImage(original,0,0,w,h));
  layers[id+'Small']=cached(320,Math.round(h*320/680),(g,w,h)=>g.drawImage(original,0,0,w,h));
  if(id==='holiday'){
    const temp=layers[id+'Small'],ch=temp.height;
    const rgba=temp.getContext('2d').getImageData(0,0,320,ch).data;
    const base=Array.from({length:320},(_,i)=>{
     for(let j=ch-1;j>ch*.78;j--)if(rgba[4*(i+j*320)+3]>108)return (j+1)/320;
     return .55
    });
    layers.shore=base.map((_,i)=>base.slice(max(0,min(i-3,313)),max(7,min(i+4,320))).reduce((a,b)=>a+b,0)/7)
   }
  if(id==='hero'||id==='sling')continue;
  layers[id+'R']=cached(448,120,(g,w,h)=>{
   g.save();g.translate(w*.5,-.05*h);g.scale(1,-1);
   g.drawImage(original,-w*.5,-h,w,h);g.restore();
   g.globalCompositeOperation='destination-in';
   let gradient=g.createLinearGradient(0,0,0,120);
   gradient.addColorStop(0,'#fff');gradient.addColorStop(.88,'transparent');
   g.fillStyle=gradient;g.fillRect(0,0,w,h)
  })
 }
}
function getArt(id,w){
 const pixels=w*dpr,small=layers[id+'Small'];
 return pixels<=small.width?small:pixels<=layers[id].width?layers[id]:img[id]
}
function backdrop(R){
 const {t,time,horizon,light,out,push}=R;
 const drift=along(t),shift=-.062*R.dir*sin(PI*drift);
 // Distant panorama moves more slowly than the foreground. Register the real horizon in both textures.
 function expose(image,level,opacity){
  if(opacity<=0)return;
  let factor=max(W*1.10/image.width,(horizon+2)/(level*image.height),(H-horizon+2)/((1-level)*image.height));
  let w=image.width*factor,h=image.height*factor;
  let x=(W-w)/2+w*shift;
  ctx.globalAlpha=opacity;
  ctx.drawImage(image,x,horizon-level*h,w,h);
  ctx.globalAlpha=1;
 }
 expose(img.dusk,.6115,light<1?1:0);
 expose(img.noon,.638,light);
 if(light>0&&light<1){
  const sunset=4*light*(1-light);
  ctx.save();ctx.globalAlpha=.66*sunset;
  let g=ctx.createLinearGradient(0,horizon-U*.45,0,horizon+U*.23);
  for(let [r,c] of [[0,'#fc958000'],[.44,'#ff9b6ab0'],[.65,'#fff5b3'],[.74,'#ffbc697a'],[1,'#ff965000']])g.addColorStop(r,c);
  ctx.fillStyle=g;ctx.fillRect(0,0,W,H);ctx.restore();
 }
 sunUp(R);
 if(light<1){
  ctx.save();
  for(let i=1;i<=62;i++){
   const x=noise(i*3+101)*(W+U*.4)-.34*U*drift,y=(.035+noise(i*3+1724)*.7)*horizon;
   let a=(.54+.44*cos(i*3.6+time*(1+noise(i)*2.3)));
   let z=U*(.00086+.00054*noise(72+i))*a;
   ctx.globalAlpha=(1-light)*(.47+.5*a);
   disk(x,y,z,'#ffffed');
   if(i%6==2&&!(y<70&&x<270))star(x,y,z*5.8,'#ffe3a8');
  }
  ctx.restore()
 }
 // Crest glints are anchored on the ocean plane, not on the viewport.
 ctx.lineCap='round';
 for(let j=0;j<258;j++){
  let z=1.04-3.35*noise(j+94)**1.72;
  let width=1.07*W*(R.cz-z)/R.lens/U;
  let x=noise(j+40)*width+.008*sin(time*1.43+j);
  let dx=x-R.cx;dx-=Math.round(dx/width)*width;
  let p=R.project(R.cx+dx,z),v=.5+.5*sin(.9*j+time*(1.66+noise(j+8)*1.34));
  if(p.y>H+10||p.y<=horizon)continue;
  let w=.0019*p.k*(.83+noise(j+133)*6.2);
  ctx.globalAlpha=(.08+.47*light+.11*(1-light))*v;
  ctx.beginPath();ctx.moveTo(p.x-w,p.y);ctx.quadraticCurveTo(p.x,p.y-.001*p.k,p.x+w,p.y);stroke(j%5?'#fffef2':'#ffdf8c',min(2.2,max(.75,.0019*p.k)));
  if(j%11===0&&v>.67){
   star(p.x,p.y,min(9,.0072*p.k)*s(.67,1,v),'#fffceb')
  }
 }
 ctx.globalAlpha=1;
}
function star(x,y,r,c){
 ctx.save();ctx.translate(x,y);ctx.beginPath();ctx.moveTo(0,-r);
 for(let i=0;i<4;i++){ctx.quadraticCurveTo(0,0,r,0);ctx.rotate(PI/2)}
 ctx.fillStyle=c;ctx.fill();ctx.restore()
}
function reflection(key,p,time,strength){
 const w=p.w,depth=(key==='skiff'?.118:.24)*w;
 let el=layers[key+'R'];
 ctx.save();
 for(let j=0;j<24;j++){
  let wiggle=w*(.0028+.0007*j)*sin(j*2.14+time*2.8+3.4*cos(j*1.14+time));
  ctx.globalAlpha=strength*(.62+.33*sin(j*2.96+time*3));
  ctx.drawImage(el,0,j*5,448,5,p.x-w*.5+wiggle,p.y+j*depth/24-.008*w,w,depth*(.039+.016*sin(j*1.54)));
 }
 ctx.restore()
}
function shore(R,key){
 let p=R[key],{x,y,w}=p;
 if(x+w*.6<0||x-w*.6>W)return;
 const t=R.time,isOffice=key==='work',isBed=key==='holiday',h=w*img[key].height/img[key].width;
 halo(x,y-w*.056,w*.6,w*.113,isOffice?'#00154edf':'#026a75d1');
 const artKey=isOffice&&R.trip.officeDay?'workday':key;
 reflection(artKey,p,t,isOffice?.66:.55);
 if(!isOffice){halo(x-w*.156,y-.028*w,.484*w,w*.108,'#90ffff91');halo(x+w*.28,y-.108*w,.31*w,w*.088,'#005649c5')}
 if(isBed){
  ctx.save();ctx.lineJoin='round';
  for(let i=0;i<5;i++){
   ctx.beginPath();
   for(let j=4;j<316;j+=2){
    let u=j/320;
    const offset=(.0034+.0022*sin(2.61*t+u*17))*i;
    let v=layers.shore[j]+offset+.0017*cos(81*u+2*t+i);
    ctx.lineTo(x+(u-.5)*w,y-h+v*w);
   }
   stroke(['#eefffc96','#7cd5cb84','#e4fefea6','#91efe473','#8de9ee45'][i],w*[.008,.004,.0026,.005,.007][i]);
  }
  ctx.restore()
 }
 ctx.drawImage(getArt(artKey,w),x-w/2,y-h,w,h);
 if(isOffice)officeLighting(R);
 if(!isOffice&&!isBed)return;
 // Thin broken, tide-following rim at the far edge of the wash.
 for(let j=0;j<31;j++){
  let u=noise(7*j+5)-.5;
  const k=.005+.027*noise(811+j),cy=y-w*(isOffice?.263*u*u:h/w-layers.shore[Math.floor((u+.5)*320)])+w*(.014+.008*sin(t*3+j));
  ctx.globalAlpha=.33+.26*sin(2.46*t+j);
  ctx.beginPath();ctx.moveTo(x+w*(u-k),cy);ctx.quadraticCurveTo(x+w*u,cy+w*.005,x+w*(u+k),cy);
  stroke('#e0feff',w*(.0011+.0018*noise(j*2+40)));
 }
 ctx.globalAlpha=1;
}
function gulls(R){
 const {time,t,light}=R;
 if(light<=0)return;
 ctx.save();
 for(let i=0;i<3;i++){
  let x=(portrait?.74:.42)*W+U*(.10*i+.482*(1-along(t))-.031*sin(.74*time-.3*i)),
  y=H*(portrait?.16:.125)+U*([.043,-.011,.078][i]+.016*sin(time*2.22+i));
  let w=(portrait?.032:.024)*U*[.71,1,.57][i];
  let flutter=sin(time*6.3+i*1.7),wing=(-.32-.21*flutter)*w;
  ctx.globalAlpha=.95*light;ctx.save();ctx.translate(x,y);ctx.rotate(-.14+.135*i);
  for(let dir of [-1,1]){
   ctx.save();ctx.scale(dir,1);ctx.beginPath();ctx.moveTo(-.026*w,0);
   ctx.bezierCurveTo(.18*w,wing-.13*w,.53*w,wing-.13*w,w,wing+.05*w);
   ctx.quadraticCurveTo(.48*w,wing+.006*w,0,.156*w);ctx.closePath();
   stroke('#5f8dac69',w*.083);ctx.fillStyle='#fffbed';ctx.fill();ctx.restore()
  }
  ctx.restore()
 }
 ctx.restore()
}
function sunUp(R){
 const {light,t,time,horizon}=R;
 if(light===0||light===1)return;
 const opacity=s(.42,.712,t)*(1-s(.858,1.234,t));
 if(opacity<=0)return;
 // Sunrise stays on the distant plane while the camera tracks by the near wake.
 const x=W*.565-.16*U*(R.cx-L*.46);
 const y=horizon+U*(.028-.171*(R.trip.fromDay?1-s(.35,1.21,t):s(.50,1.26,t)));
 const r=U*.038;
 ctx.save();
 ctx.globalAlpha=opacity;
 halo(x,y,U*.478,U*.254,'#ffd493c2');
 halo(x,y,3.91*r,3.75*r,'#fff1b0f5');
 ctx.save();ctx.beginPath();ctx.rect(0,0,W,horizon);ctx.clip();
 disk(x,y,r,'#fff4bf');disk(x,y,.89*r,'#ffface');
 for(let j=-16;j<=16;j++){
  const h=j/17,dx=r*Math.sqrt(1-h*h);ctx.globalAlpha=opacity*noise(j+44)*.62;
  ctx.beginPath();ctx.moveTo(x-dx,y+h*r);ctx.lineTo(x+dx,y+h*r);stroke('#fffef0',.0018*U)
 }
 ctx.restore();
 for(let j=0;j<58;j++){
  const dep=noise(70*j+82);
  const rx=x+(.5-noise(j+23))*U*(.041+.32*dep);
  const ry=horizon+U*.397*dep**1.74;
  const ww=(.03+.29*noise(j+8))*r*(.64+.5*sin(5*time+j));
  ctx.beginPath();ctx.moveTo(rx-ww,ry);ctx.lineTo(rx+ww,ry);
  ctx.globalAlpha=opacity*(1-dep)*.8;stroke('#fff3ae',U*(.0009+.0028*dep))
 }
 ctx.restore()
}
