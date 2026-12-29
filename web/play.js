/* These optional reactions leave all report values in place. Each SVG shares
   the original illustration's coordinate system and has no personal data. */
function bindPlay(id){
 const seat=stage.querySelector('.mount');
 if(!seat)return;
 function button(host,name,label,action){
   const node=document.createElement('button');
   node.type='button';node.className=name;
   node.setAttribute('aria-label',label);
   node.onclick=action;host.append(node);return node;
 }
 function drawing(host,content,size='1254 1254'){
   host.insertAdjacentHTML('beforeend',`<svg class="play-drawing" viewBox="0 0 ${size}" aria-hidden="true">${content}</svg>`);
 }
 function announce(host,cls){
   const note=document.createElement('output');
   note.className='play-say '+cls;
   note.setAttribute('role','status');
   host.append(note);return note;
 }
 function replay(el){
   el.classList.remove('performing');
   void el.offsetWidth;
   el.classList.add('performing');
 }
 const star='<path d="M0-34Q4-4 27 0Q4 4 0 34Q-4 4-27 0Q-4-4 0-34Z" fill="#fff8c9" stroke="#feb831" stroke-width="4"/>';
 if(id==='people'){
   // Follow the sewn paper boats, from the captain's pier to the horizon.
   const boats=[[445,867,171],[155,817,130],[338,645,93],[626,690,86],[739,582,53],[620,533,48],[451,533,48]];
   let dim;
   button(seat,'play-fleet','点亮纸船',()=>{
     clearTimeout(dim);
     replay(seat);
     caption.textContent=nearby?'原来你也在呀':'收到啦';
     dim=setTimeout(()=>{seat.classList.remove('performing');caption.textContent=''},4400);
   });
   const caption=announce(seat,'play-escort');
   drawing(seat,`<defs>
     <radialGradient id="harbor-glow"><stop stop-color="#fff7a2"/><stop offset=".44" stop-color="#ffc142" stop-opacity=".49"/><stop offset="1" stop-color="#ffad0c" stop-opacity="0"/></radialGradient>
   </defs>
   ${boats.map(([x,y,r],i)=>`<g transform="translate(${x} ${y}) scale(${r/100})">
      <g class="play-beacon" style="--delay:${i*.19}s">
       <ellipse rx="79" ry="62" fill="url(#harbor-glow)"/>
       <path d="M-78 59q70-17 151-2m-117 12q42-6 79-3" fill="none" stroke="#fff4ba" stroke-width="4" stroke-dasharray="14 8 23 9" stroke-linecap="round"/>
       <g transform="translate(-9 -6) scale(.57)">${star}</g>
      </g>
   </g>`).join('')}
   `);
 }
 if(id==='clock'&&afterHours){
   // The close-up has its own camera on portrait screens. Only the mug
   // intercepts a tap. The rest of the scene still toggles the window.
   const scene=document.createElement('div');
   scene.className='play-cafe';stage.append(scene);
   const sip=button(scene,'play-mug','喝一口咖啡',()=>{
     replay(scene);
     const lamp=stage.querySelector('.lamp span');
     if(lamp)lamp.textContent='醒了，刚才说到哪儿了？';
   });
   sip.title='喝一口咖啡';
   drawing(scene,`<defs><radialGradient id="play-coffee">
     <stop stop-color="#fff7cb" stop-opacity=".9"/><stop offset="1" stop-color="#ffb658" stop-opacity="0"/>
   </radialGradient></defs>
   <g class="play-alert">
    <ellipse cx="942" cy="840" rx="198" ry="78" fill="url(#play-coffee)"/>
    <g fill="#fff8d4"><circle cx="543" cy="524" r="8"/><circle cx="645" cy="524" r="8"/></g>
    <g transform="translate(483 501) scale(.82)">${star}</g>
    <g transform="translate(690 482) scale(.56)">${star}</g>
    <path d="M573 209l-18-90m95 72 32-105m36 125 44-54" stroke="#ffdf84" stroke-width="13" stroke-linecap="round"/>
   </g>
   <path class="play-steam" d="M947 824c-11-79 134-137 61-226-37-49-126-43-100-120q18-50 67 4c58-88 155 22-6 86" fill="none" stroke="#fff1c8" stroke-width="11" stroke-linecap="round" pathLength="1"/>`);
 }
 if(id==='rest'){
   // The voyage has a standalone cutout. In the regular edition the
   // laptop belongs to the beach illustration, so first fill the area behind it.
   const island=art.shores?.laptop;
   if(island){
    drawing(seat,`<defs>
      <clipPath id="play-lid"><path d="M68 281 99 53Q103 27 127 22L426 1Q461 0 460 35L423 244Q420 267 399 273L83 306Q64 304 68 281Z"/></clipPath>
      <linearGradient id="keyboard" x2="0" y2="1"><stop stop-color="#f7f0de"/><stop offset="1" stop-color="#b6c4d1"/></linearGradient>
     </defs>
     <g class="play-laptop">
      <path d="M5 228L343 194 413 255Q418 269 398 273L83 304Q71 306 61 297L4 244Q0 239 5 228Z" fill="#7689a1"/>
      <path d="M7 226L343 192 411 255 75 293Z" fill="url(#keyboard)" stroke="#e6e8e4" stroke-width="6" stroke-linejoin="round"/>
      <path d="M35 236l294-30m-282 42 294-30m-282 42 294-30m-282 42 294-30" stroke="#8393a9" stroke-width="8" stroke-dasharray="20 4"/>
      <g class="play-lid"><image href="${island}" clip-path="url(#play-lid)" width="460" height="307"/></g>
     </g>`,'460 307');
   }else drawing(seat,`<defs>
     <image id="play-cove" width="1672" height="941" href="${art.cove}"/>
     <clipPath id="play-lid"><path d="M1164 657l25-102q3-12 16-13l107-10q16-2 13 14l-27 90q-38 19-126 31-12 1-8-10"/></clipPath>
     <clipPath id="play-base"><path d="M1102 662q0-8 9-9l81-10 75-2q-99 38-165 21"/></clipPath>
     <clipPath id="play-gap"><path d="M1093 667l4-18 62-8 27-94q3-8 13-9l119-12q17 0 11 23l-30 89q-99 40-206 29"/></clipPath>
     <clipPath id="play-chest"><path d="M1171 530l77 137-170 6v-83Z"/></clipPath>
     <clipPath id="play-edge"><path d="M1191 535l67 129-67 3Z"/></clipPath>
     <clipPath id="play-rope"><path d="M1180 616Q1262 606 1354 572L1354 670H1180Z"/></clipPath>
     <clipPath id="play-eyes"><path d="M1085 535l4-24 55-7 1 25-2 4-20 2-6 2Z"/></clipPath>
   </defs>
   <g class="play-scenery">
    <g clip-path="url(#play-gap)">
     <use href="#play-cove" x="620" style="filter:brightness(.90) saturate(1.3)"/>
     <g clip-path="url(#play-rope)"><use href="#play-cove" transform="translate(-887 -85) scale(1.6 1.2)"/></g>
     <g clip-path="url(#play-chest)"><use href="#play-cove" transform="translate(-475 -695) scale(1.5 2.1)"/></g>
     <g clip-path="url(#play-edge)"><use href="#play-cove" transform="translate(2215 -173) scale(-1 1.318)"/></g>
    </g>
    <g class="play-laptop">
     <path d="M1104 656L1236 623 1296 633Q1242 656 1167 666L1104 661Z" fill="#8a8590"/>
     <use href="#play-cove" clip-path="url(#play-base)"/>
     <g class="play-lid"><use href="#play-cove" clip-path="url(#play-lid)"/></g>
    </g>
    <g class="play-shades" clip-path="url(#play-eyes)"><use href="#play-cove" y="-91" x="17"/></g>
    <g class="play-snooze" fill="#fff9cf" stroke="#14619a" stroke-width="6" paint-order="stroke" font-family="Georgia,serif" font-weight="bold" transform="rotate(-12 1159 403)">
      <text x="1165" y="412" font-size="38">z</text><text x="1190" y="387" font-size="47">Z</text><text x="1220" y="353" font-size="58">Z</text>
    </g>
   </g>`,'1672 941');
   // Project the rotating lid about its fixed hinge. Each illustration
   // supplies the hinge origin, hinge axis and open / shut edge vectors.
   const [x,y,h,k,u,v,a,b]=island?[74,293,337,-35,33,-264,-67,-68]:[1166,662,132,-26,25,-111,-61,-13];
   const area=h*v-k*u,offset=k*x-h*y;
   const lid=seat.querySelector('.play-lid'),sticker=seat.querySelector('.thread-u');
   const note=announce(seat,'play-ping');
   let taps=0,reply,frame,opening=1;
   function swing(target,finish){
     cancelAnimationFrame(frame);
     const start=performance.now(),from=opening;
     const duration=effects?Math.abs(target-from)*420:0;
     function step(now){
       if(!seat.isConnected)return;
       const p=duration?Math.max(0,Math.min(1,(now-start)/duration)):1;
       opening=from+(target-from)*(.5-.5*Math.cos(p*Math.PI));
       const angle=opening*Math.PI/2,up=Math.sin(angle)-1,down=Math.cos(angle);
       // A point at signed distance zero from the hinge stays fixed.
       const dx=(a*down+u*up)/area,dy=(b*down+v*up)/area;
       lid.setAttribute('transform','matrix('+[1-k*dx,-k*dy,h*dx,1+h*dy,offset*dx,offset*dy].join(' ')+')');
       if(p<1)frame=requestAnimationFrame(step);
       else finish();
     }
     step(start);
   }
   function open(){
     seat.dataset.holiday='opening';
     swing(1,()=>{
       seat.dataset.holiday=taps?'ping':'';
       if(sticker)sticker.hidden=false;
       note.textContent=['','在吗？','就一个小问题'][taps];
     });
   }
   const laptop=button(seat,'play-computer','合上电脑',()=>{
     clearTimeout(reply);
     $('note').hidden=true;
     taps=(taps+1)%4;
     note.textContent='';
     const label=['合上电脑','再合一次','再合一次','打开电脑'][taps];
     laptop.setAttribute('aria-label',label);
     if(matchMedia('(hover:none)').matches)laptop.title=label;
     if(!taps){open();return}
     if(sticker)sticker.hidden=true;
     seat.dataset.holiday=taps===3?'gone':'closed';
     swing(0,()=>{
       if(taps===3)note.textContent='休假中';
       else reply=setTimeout(open,930);
     });
   });
 }
 if(id==='words'&&phrases.length){
   // The stage never replaces the phrase or count with the reaction.
   const note=announce(seat,'play-quip');
   drawing(seat,`<defs>
     <pattern id="play-canvas" patternUnits="userSpaceOnUse" width="18" height="18">
       <path d="M0 0H18V18H0Z" fill="#fff5db"/>
       <path d="M0 5H18M5 0V18M13 0V18" fill="none" stroke="#e4bf88" stroke-opacity=".4" stroke-width="2"/>
     </pattern>
   </defs>
   <g class="play-ripples" fill="none" stroke-linecap="round" stroke="#fffbdf" stroke-width="12">
     <path d="M337 755q-19 24 1 57M302 737q-38 45-1 92M261 712q-53 67 0 141"/>
     <path d="M527 755q19 24 0 57M562 737q38 45 1 92"/>
   </g>
   <g class="play-strip" fill="url(#play-canvas)" stroke="#8c4d29" stroke-width="5" stroke-linejoin="round">
    <path d="M159 737l122-11 29 58-7 171-128 10 12-158Z"/>
    <path d="M165 754l114-9m-103 23 111-8m-100 31 108-10m-90 41 75-6m-71 31 72-6m-71 31 72-6m-72 31 73-6m-76 31 72-6" fill="none" stroke="#447bac" stroke-width="8"/>
   </g>
   <g class="play-paper" fill="url(#play-canvas)" stroke="#8c4d29" stroke-width="5" stroke-linejoin="round">
      <path d="M100 752l223-26-35 134-200 25Z"/><path d="M92 808l231-82-35 134Z" fill="#ffda83"/>
      <path d="M100 752l100 63 123-89Z"/>
      <circle cx="202" cy="814" r="17" stroke="#8c3422" fill="#c53c28"/>
   </g>
   <g class="play-boat" stroke="#975628" stroke-width="5" stroke-linejoin="round">
    <path d="M116 876l85-116 42 111-72 11Z" fill="url(#play-canvas)"/>
    <path d="M201 760l-11 90-61 27Z" fill="#f9d899"/>
    <path d="M67 819l119 38 117-61-45 94-127 13Z" fill="url(#play-canvas)"/>
    <path d="M67 819l119 38-55 46Z" fill="#f6ce8c"/>
    <path d="M201 759l-4-68 78 30-76 9" fill="#e24e32" stroke="#8b3624"/>
   </g>
   <g class="play-lens" stroke="#915120" stroke-linecap="round">
    <path d="M828 771l53 66" stroke-width="41"/><path d="M828 771l53 66" stroke="#ffbd41" stroke-width="24"/>
    <circle cx="757" cy="728" r="76" fill="#8de4ff66" stroke-width="27"/><circle cx="757" cy="728" r="76" stroke="#ffc95f" fill="none" stroke-width="18"/>
    <path d="M705 729q0-29 33-43" stroke="#fffdf4" stroke-width="11" fill="none"/>
   </g>
   <g class="play-hat">
     <defs>
       <pattern id="play-navy" patternUnits="userSpaceOnUse" width="21" height="12" patternTransform="rotate(-13)">
         <rect width="21" height="12" fill="#0a1d48"/>
         <path d="M1 1Q6 3 10 10M20 1Q16 3 11 10" fill="none" stroke="#14346e" stroke-width="6" stroke-linecap="round"/>
         <path d="M1 2L9 8M20 2L13 8" fill="none" stroke="#264c8f" stroke-width="2"/>
       </pattern>
       <path id="play-braid" d="M654 693Q706 846 887 713"/>
     </defs>
     <path d="M654 693Q705 612 780 644Q847 658 887 713Q706 846 654 693Z" fill="url(#play-navy)"/>
     <g fill="none" stroke-linecap="round">
      <use href="#play-braid" stroke="#081939" stroke-width="24"/>
      <use href="#play-braid" stroke="#a85507" stroke-width="17"/>
      <use href="#play-braid" stroke="#ffbb24" stroke-width="13" stroke-dasharray="2 8"/>
      <use href="#play-braid" stroke="#fff196" stroke-width="6" stroke-dasharray="2 8" transform="translate(-1 -3)"/>
     </g>
   </g>`);
   let finish;
   function speak(line){
     let icon='ripples',answer='听到了！';
     if(/太蠢|笨|理解错|不对|傻|胡说|错了|瞎编/.test(line)){
       icon='hat';answer='帽檐借我挡挡';
     }else if(/别改|不要改|别动|只改|保留|只列|格式/.test(line)){
       icon='lens';answer='就动这一处';
     }else if(/继续|完整|代码|展开|详细|写完/.test(line)){
       icon='strip';answer='纸够，接着来';
     }else if(/短|精简|简洁|简单|压缩|少写/.test(line)){
       icon='paper';answer='好';
     }else if(/举个例|举例|例子/.test(line)){
       icon='boat';answer='比如这只船';
     }else if(/结论|重点|直接|废话|说人话/.test(line)){
       answer='重点放第一行';
     }else if(/谢谢|辛苦|感谢/.test(line)){
       icon='boat';answer='顺风送你一程';
     }else if(/重|一版|一遍|再试|改写|优化/.test(line)){
       icon='paper';answer='换张纸再来';
     }
     clearTimeout(finish);
     seat.dataset.reply=icon;
     note.textContent=answer;
     replay(seat);
     finish=setTimeout(()=>{
       seat.classList.remove('performing');note.textContent='';
       delete seat.dataset.reply;
     },3500);
   }
   const trigger=button(seat,'play-quote','让船长回应「'+phrase[0]+'」',()=>speak(phrase[0]));
   trigger.title='听听船长怎么回';
   stage.querySelectorAll('.other-phrases>div').forEach((row,index)=>{
     const [text]=phrases[index+1];
     button(row,'play-other','让船长回应「'+text+'」',()=>speak(text)).title='听听船长怎么回';
   });
 }
}
