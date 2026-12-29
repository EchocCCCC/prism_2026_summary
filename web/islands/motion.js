// All distances use the same world-space units. +x points east and +z towards the lens.
// The tracked skiff, water particles and island feet share one perspective projection.
const surface=document.createElement('canvas'),ctx=surface.getContext('2d',{alpha:false});
surface.id='seaway';surface.setAttribute('aria-hidden','true');world.before(surface);
const PI=Math.PI, tau=PI*2, {sin,cos,abs,min,max,pow,sqrt}=Math;
const mix=(a,b,t)=>a+(b-a)*t, clamp=(v,a=0,b=1)=>min(b,max(a,v));
const remap=(v,a,b)=>clamp((v-a)/(b-a));
function ease(x){x=clamp(x);return x*x*(3-2*x)}
function s(a,b,v){return ease((v-a)/(b-a))}
function smoother(a,b,v){let x=remap(v,a,b);return x*x*x*(10+x*(6*x-15))}
function noise(n){let v=sin(n*165.234+43.543)*4357.73;return v-Math.floor(v)}
let W,H,U,portrait,dpr,L;
const duration=1900, focal=1.48, power=.647;
const leap={leave:.052, board:.358, jump:1.436, rest:1.764};
// World time drives the hull and particles. Stage time keeps the jumps and landing independent.
function impact(t,frequency,decay){
 return t<=0?0:sin(t*frequency)*Math.exp(-decay*t)
}
const img={},layers={};
function resize(){
 W=innerWidth; H=innerHeight;
 portrait=mobile.matches;
 U=portrait?min(W/1.055,H*.602):min(W/1.58,H);
 sizeSea(false);
 L=portrait?1.57:clamp(2.055*W/(U*1.65),2.055,3.6);
}
// Give the resting shore full display density up to 4K. Limit pixels
// during a crossing, when both islands and the moving boat are drawn.
function sizeSea(landed){
 const budget=landed?8294400:3686400;
 dpr=min(window.devicePixelRatio||1,landed?3:2.35,Math.sqrt(budget/(W*H)));
 const w=Math.round(W*dpr),h=Math.round(H*dpr);
 if(surface.width!==w||surface.height!==h){surface.width=w;surface.height=h}
 ctx.setTransform(w/W,0,0,h/H,0,0);
 ctx.imageSmoothingEnabled=true;
 ctx.imageSmoothingQuality=landed?'high':'medium';
}
// Smooth, near constant velocity between two eased endpoints. Oar impulses never reverse the craft.
function along(t){
 const T=1.546, ramp=.43, coast=.604, e=T-coast, total=T-(ramp+coast)*.5;
 t=clamp(t,0,T);
 let x=t<ramp ? t*t*t/(ramp*ramp)*(1-.5*t/ramp)
 : t<e ? t-ramp*.5
 : total-((T-t)**3)/(coast*coast)*(1-.5*(T-t)/coast);
 return x/total;
}
function location(t,impulse=true){
 const f=along(t),chop=impulse?sin(t*tau/power-1.4)*.0065*sin(f*PI):0;
 const x=f+chop;
 return {x:L*x,z:1.045*max(0,sin((x-.106*sin(PI*x))*PI))**1.22,f:x};
}
// Both docks share a camera model. Camera pose at rest depends on the dock
// alone, so returning from the opposite direction does not flip the landscape.
function rig(age,time,trip){
 const {from,to,back}=trip,dir=back?-1:1;
 const t=max(0,(age-.312)*1.304),p=location(t),track=location(t,false);
 const out=smoother(.19,.98,age),push=smoother(1.02,leap.rest,age);
 const travel=out-push, lens=focal+.1*(1-travel);
 const cz=1.27+1.04*travel, scale=lens/(cz-track.z);
 const boatX=port=>port.key==='work'?(portrait?.763:.616):(portrait?.245:.369);
 const dockX=port=>port.key==='work'?(portrait?.49:.346):(portrait?.521:.663);
 const blend=s(.035,1.512,t);
 const framing=mix(boatX(from),.5,s(0,.75,t))+mix(0,boatX(to)-.5,s(.784,1.546,t))-.047*dir*sin(PI*blend);
 const cx=track.x-dir*(framing-.5)*W/(scale*U);
 const horizon=(portrait?.629:.553)*H-U*.1*travel;
 const py=(portrait?.81:.828)*H-U*.15*sin(PI*blend);
 const eye=(py-horizon)/U/scale;
 function project(x,z,h=0){
  const a=lens/max(.13,cz-z)*U;
  return {x:.5*W+dir*(x-cx)*a,y:horizon+(eye-h)*a,k:a}
 }
 function island(port,origin){
  const dock=boatX(port), shore=dockX(port), z=-.21;
  const near=(focal+.1)/1.27*U,far=(focal+.1)/(1.27-z)*U;
  const dx=(shore-.5)*W/far-(dock-.5)*W/near;
  const b=project(origin+dir*dx,z);
  b.w=b.k*(portrait?min(.90*W,.70*H):min(W*.53,H*.889))/far;
  return b;
 }
 const boat=project(p.x,p.z), speed=(along(t+.012)-along(t-.012))/.024;
 const light=mix(trip.fromDay,trip.toDay,smoother(.225,1.31,t));
 const wind=sin(time*2.85+.2)*.0038;
 const bob=wind-.004*sin(t*tau/power-1.86)*speed+.0017*cos(time*5.9);
 const angle=sin(time*2.12-.23)*.017-speed*(.033+.032*sin(t*tau/power-.37))+.043*sin(16*(t-1.29))*s(1.22,1.45,t)*(1-s(1.45,1.79,t));
 const onboard=impact(age-leap.board,37,14),dismount=impact(age-leap.jump,32,10.5);
 const shift=s(leap.board,leap.board+.05,age)-s(leap.jump-.02,leap.jump+.025,age);
 boat.y+=(bob+.025*onboard-.018*dismount+.006*shift)*boat.k;
 boat.w=(portrait?.355:.304)*boat.k;
 boat.angle=dir*(angle-.119*onboard-.095*dismount+.056*s(leap.jump-.07,leap.jump,age)*(1-s(leap.jump,leap.jump+.105,age)));
 const r={age,t,time,back,lens,p,project,cz,cx,horizon,boat,speed,light,trip,dir};
 r[from.key]=island(from,from===to?track.x:0);
 if(from!==to)r[to.key]=island(to,L);
 return r;
}
