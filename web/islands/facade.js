// One focus target, the captain's eyes, anchors three levels of facade detail.
// The high-detail front elevation is the existing watchlight illustration.
const changeMS=700;
function primeFacade(){
 const wall=img.watchlight;
 const N=wall.width;
 for(const [key,inner,outer] of [['wall',.41,.50],['bays',.263,.458],['desk',.158,.233]]){
  layers[key]=cached(N,N,(g,w,h)=>{
    g.drawImage(wall,0,0,w,h);
    g.globalCompositeOperation='destination-in';
    for(const horizontal of [true,false]){
      const k=g.createLinearGradient(0,0,horizontal?w:0,horizontal?0:h);
      let mid=horizontal?.50:key==='desk'?.445:.50;
      k.addColorStop(max(0,mid-outer),'#ffffff00');
      k.addColorStop(mid-inner,'white');
      k.addColorStop(mid+inner,'white');
      k.addColorStop(min(1,mid+outer),'#ffffff00');
      g.fillStyle=k;g.fillRect(0,0,w,h);
    }
  })
 }
 // Woven backing extends the facade above, below and to the sides on narrow devices.
 layers.weft=cached(256,256,(g,w,h)=>{
  g.fillStyle='#07132a';g.fillRect(0,0,w,h);
  for(let j=0;j<w;j+=4){
   g.fillStyle='#20335b55';g.fillRect(j,0,1,h);g.fillRect(0,j,w,1);
   g.fillStyle='#020c2366';g.fillRect(j+2,0,1,h);g.fillRect(0,j+2,w,1)
  }
  for(let j=0;j<1400;j++){
   g.fillStyle=j%2?'#38639328':'#00091440';g.fillRect(noise(j*4.3)*w,noise(j*8.9)*h,1,1)
  }
 });
 layers.cloth=ctx.createPattern(layers.weft,'repeat')
}
function position(R,d,a){
 const desk=R.work;
 const size=a.width;
 const full=R.work.w*.388;
 const z=Math.pow(size/full,1-d);
 // Same flat bay in both lenses, aligned to the jambs and the sill.
 const tx=desk.x+desk.w*(.1425+.009*.388);
 const ty=desk.y+desk.w*(247/600-2/3+.038*.388);
 const px=mix(a.left+.509*size,tx,d);
 const py=mix(a.top+.482*size,ty,d);
 const k=full*z;
 return {px,py,tx,ty,z,k,left:px-k*.509,top:py-k*.482};
}
function closeup(R,d,P){
 const {left,top,px,py,k}=P;
 const full=1-s(.155,.564,d),middle=1-s(.24,.575,d),inner=1-s(.422,.653,d);
 ctx.save();
 if(full>0){
   ctx.globalAlpha=full;ctx.fillStyle=layers.cloth;ctx.fillRect(0,0,W,H);
   // Only dark neighboring bays extend sideways. The lamp never repeats.
   ctx.save();ctx.globalAlpha*=.62;
   for(let offset of [-1,1]){
    const pad=.304*k;
    let x=offset<0?left-pad:left+k;
    let sx=offset<0?.667:.031;
    ctx.drawImage(img.watchlight,sx*1254,0,.304*1254,1254,x,top,pad,k);
   }
   ctx.restore();
   ctx.drawImage(layers.wall,left,top,k,k);
   const g=ctx.createRadialGradient(px,py,.235*k,px,py,.62*k);
   g.addColorStop(0,'#010b1f00');g.addColorStop(.55,'#030e2663');g.addColorStop(1,'#040c20eb');
   ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
 }
 if(middle>0){ctx.globalAlpha=middle;ctx.drawImage(layers.bays,left,top,k,k)}
 if(inner>0){
   ctx.globalAlpha=inner;ctx.drawImage(layers.desk,left,top,k,k);
   ctx.globalAlpha=inner*(.24+.045*sin(R.time*2.7));
   halo(left+.43*k,top+.4*k,.128*k,.11*k,'#ffbf47a1');
   // Steam from the striped mug stays in the pool of light.
   ctx.save();ctx.beginPath();ctx.rect(left+.382*k,top+.423*k,.05*k,.10*k);ctx.clip();
   for(let i=0;i<2;i++){
    for(let j=0;j<10;j++){
     const q=((R.time*.53+i*.53+j*.019)%1+1)%1;
     const ax=left+k*(.409+.0045*sin(8*q+R.time*1.7+i)+i*.007);
     const ay=top+k*(.521-q*.061);
     ctx.globalAlpha=.19*inner*(1-q)*sin(j*.31);
     disk(ax,ay,k*.0015,'#fffbd9')
    }
   }
   ctx.restore()
 }
 ctx.restore();
}
