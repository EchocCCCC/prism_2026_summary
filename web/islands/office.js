// One desk in the ground-floor bay. Coordinates use the full width of the office art.
function atOffice(R){
 const p=R.work;
 const w=p.w;
 const f=remap(R.age,0,leap.leave), lean=sin(f*PI*.5);
 return {x:p.x+.149*w,y:p.y+(.459-2/3)*w+.0021*w*lean,h:w*.0782,
    roll:.032+.016*cos(R.time*2.3)+.008*Math.sin(R.time*9.1)-.074*lean}
}
function officeBasis(R){
 const p=R.work;ctx.translate(p.x-p.w*.5,p.y-p.w*2/3);ctx.scale(p.w/600,p.w/600)
}
function officeLighting(R){
 // The captain turns out the light. The glass keeps reflecting the blue night.
 const own=R.trip.from===R.trip.to|| (R.trip.from.key==='work'?R.age<leap.leave:R.age>=leap.rest);
 // In daylight the empty room, including its lamp, is already on the plate.
 const daylight=R.trip.officeDay;
 if(daylight&&!own)return;
 let dim=own?0:1;
 ctx.save();officeBasis(R);
 ctx.save();ctx.beginPath();ctx.rect(316.6,213.1,138,68.1);ctx.clip();
 const span=600*.388;
 const left=385.5-span*.5,top=247-span*.444;
 if(own) {
  ctx.drawImage(daylight?img.daydesk:img.watchlight,left,top,span,span);
  if(daylight){ctx.restore();ctx.restore();return}
  ctx.globalAlpha=(1-dim)*(.22+.04*cos(2.9*R.time));
  halo(left+.43*span,top+.4*span,.128*span,.11*span,'#ffbf47a1')
 }else{dim=1}
 ctx.globalAlpha=dim;
 let g=ctx.createLinearGradient(317,214,403,280);
 g.addColorStop(0,'#050d24');g.addColorStop(.57,'#081737');g.addColorStop(1,'#001027');
 ctx.fillStyle=g;ctx.fillRect(316,212,140,70);
 if(dim>0){
  ctx.globalAlpha=.12*dim;ctx.fillStyle='#4385cf';
  for(let i of [0,42,86]){
   ctx.beginPath();ctx.moveTo(312+i,257);ctx.lineTo(347+i,228);ctx.lineTo(359+i,227);ctx.lineTo(312+i,269);ctx.fill()
  }
  ctx.globalAlpha=.75*dim;ctx.fillStyle='#020816';ctx.fillRect(319,266,132,6);
  ctx.beginPath();ctx.moveTo(363,280);ctx.lineTo(363,262);ctx.quadraticCurveTo(371,255,380,262);ctx.lineTo(381,280);ctx.fill();
  ctx.fillStyle='#123258';ctx.fillRect(319,266,132,.8)
 }
 ctx.restore();ctx.restore()
}
function clipRail(h){
 // The curve follows the top of the front wooden rail in the side view.
 ctx.beginPath();ctx.moveTo(-.499,-.184);
 ctx.bezierCurveTo(-.338,-.146,.164,-.121,.37,-.195);
 ctx.quadraticCurveTo(.458,-.218,.493,-.257);
 ctx.lineTo(.5,0);ctx.lineTo(-.5,0);ctx.closePath();ctx.clip()
}
