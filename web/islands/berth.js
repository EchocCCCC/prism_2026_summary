// Real time in ms. Leave the opening on its own clock so a slower passage
// doesn't delay boarding. The stage age for jumping and rowing is in seconds.
const crossingTiming={ms:4200,depart:620,land:3370};
// Spend the extra time on the water. The curve is monotone, with no stop
// at its midpoint. The camera, oars, wake and chart use the same clock.
function crossingPhase(u){
 return u+.36*(u-ease(u));
}
const openingTiming={ms:1550,depart:326,land:1140};
const afterLanding=20;
let beachTop=0;
function beachLens(r,near){
 r.near=near;
 if(near<=0)return;
 const p=r.holiday, b=r.boat;
 const anchoredX=p.x-.088*p.w;
 const anchoredY=p.y-(img.holiday.height/img.holiday.width-.383)*p.w;
 const targetW=portrait?min(W*1.84,max(.47*H,(H-beachTop-24)/.664)):min(.80*W,1.46*H);
 const targetX=portrait?.497*W:W*.716;
 const targetY=portrait?H-25-.284*targetW:H*.575;
 // Distant sky stays almost still, the palms, berth and actor share the
 // focal plane. The moored skiff slips below the near edge of the lens.
 const scale=pow(targetW/p.w,near);
 const x=mix(anchoredX,targetX,near),y=mix(anchoredY,targetY,near);
 p.x=x+(p.x-anchoredX)*scale; p.y=y+(p.y-anchoredY)*scale;
 p.k*=scale;p.w*=scale;
 const foreground=scale*(1+.32*near);
 b.x=x+(b.x-anchoredX)*foreground;
 b.y=max(y+(b.y-anchoredY)*foreground+near*.16*H,mix(b.y,H+.42*b.w*foreground,near));
 b.w*=foreground; b.k*=foreground;
 r.horizon=mix(r.horizon,portrait?targetY-.089*targetW:H*.536,near);
}
