'use strict';
// Both souvenirs use the same print size and the same framed paper.
function souvenirSheet(){
 const board=document.createElement('canvas');
 board.width=1200;board.height=1560;
 const c=board.getContext('2d');
 c.imageSmoothingQuality='high';
 return c
}
async function souvenirPaper(c){
 const paper=new Image();paper.src=art.stationery;
 await paper.decode();
 const {width:w,height:h}=c.canvas;
 const scale=Math.max(w/paper.naturalWidth,h/paper.naturalHeight);
 const pw=scale*paper.naturalWidth,ph=scale*paper.naturalHeight;
 c.fillStyle='#fff8e9';c.fillRect(0,0,w,h);
 c.drawImage(paper,(w-pw)/2,(h-ph)/2,pw,ph);
 for(const [inset,tone,size,dash] of [[49,'#0f406d',3,[]],[62,'#ad6a20',2,[10,8]]]){
   c.beginPath();c.roundRect(inset,inset,w-inset*2,h-inset*2,24);
   c.lineWidth=size;c.strokeStyle=tone;c.setLineDash(dash);c.stroke()
 }
 c.setLineDash([])
}
// The scene stays fully readable. These objects replay the letter or make local souvenirs.
function bindKeepsake(id) {
 if(id!=='letter' && id!=='medal')return;
 const mount=stage.querySelector('.mount');
 const collected=stitchCount>0 && foundStitches.size===stitchCount;
 function prop(key,label,action){
   const button=document.createElement('button');
   button.type='button';
   button.className='ks-prop ks-'+key;
   button.setAttribute('aria-label',label);
   if(key!=='wax')button.setAttribute('aria-haspopup','dialog');
   button.innerHTML='<span aria-hidden="true">'+label+'</span>';
   button.onclick=()=>action(button);
   mount.append(button);
 }
 if(id==='letter'){
   prop('wax','重新拆信',unseal);
   prop('quill','写给明年的自己',write);
 }else{
   prop('gold','领取年度纪念证书',award);
   if(collected){
     const badge=document.createElement('button');
     badge.type='button';
     badge.className='ks-finder';
     badge.setAttribute('aria-label','联合寻宝员，已集齐隐藏的 U，查看纪念证书');
     badge.setAttribute('aria-haspopup','dialog');
     badge.innerHTML='<i aria-hidden="true">U</i> 联合寻宝员';
     badge.onclick=award;
     mount.append(badge);
   }
 }

 function unseal(button){
   const prose=stage.querySelector('.prose');
   if(!effects){
     message('船长来信已展开');
     return;
   }
   if(stage.querySelector('.ks-fold'))return;
   const from=button.getBoundingClientRect(), to=prose.getBoundingClientRect();
   const dx=from.x+from.width/2-to.x-to.width/2;
   const dy=from.y+from.height/2-to.y-to.height/2;
   const flight=document.createElement('div');
   flight.className='ks-fold';
   flight.setAttribute('aria-hidden','true');
   flight.style.backgroundImage='url("'+art.stationery+'")';
   prose.append(flight);
   const a=flight.animate([
     {transform:'translate('+dx+'px,'+dy+'px) rotate(-12deg) scale(.08)',opacity:0},
     {transform:'translate('+dx+'px,'+(dy-from.height*.68)+'px) rotate(-8deg) scale(.28)',opacity:.98,offset:.21},
     {transform:'rotate(1deg) scale(1.06,1.04)',opacity:1,offset:.66},
     {transform:'rotate(0deg) scale(1.14,1.12)',opacity:0}
   ],{duration:840,easing:'cubic-bezier(.27,.02,.17,1)'});
   a.onfinish=a.oncancel=()=>flight.remove();
   for(const [i,node] of [...prose.querySelectorAll('h1,.letter,.sign')].entries()){
     node.animate([{opacity:.04,transform:'perspective(700px) rotateX(-16deg) translateY(8px)'},{opacity:1,transform:'none'}],
       {delay:349+i*76,duration:530,easing:'ease-out',fill:'backwards'});
   }
 }

 // Keep the draft only in this dialog. No shared storage, postback or implicit save.
 function write(){
   pop('写给明年的自己',
     '<label for="ks-note">2027 年，拆这封信的时候……</label>'+
     '<textarea id="ks-note" rows="6" maxlength="600" autocomplete="off" spellcheck="false" aria-describedby="ks-privacy" placeholder="想给那时候的自己留一句什么？"></textarea>'+
     '<div class="ks-meta"><button type="button" class="ks-erase">清空</button><output for="ks-note"></output></div>'+
     '<p id="ks-privacy">只在这里写，不会发送。关闭后草稿清空，想留住它就下载到本机。</p>'+
     '<button type="button" class="pick ks-download">下载信笺 '+right+'</button>', 'ks-editor');
   const note=$('ks-note'), clear=dialog.querySelector('.ks-erase'), saveNote=dialog.querySelector('.ks-download');
   const counter=dialog.querySelector('.ks-meta output');
   function edit(){
     counter.textContent=note.value.length+' / 600';
     clear.disabled=!note.value;
     saveNote.disabled=!note.value.trim();
   }
   note.oninput=edit;
   clear.onclick=()=>{note.value='';edit();note.focus()};
   saveNote.onclick=()=>{
     if(!note.value.trim())return;
     const a=document.createElement('a');
     a.download='写给2027年的自己.txt';
     a.href='data:text/plain;charset=utf-8,'+encodeURIComponent('\uFEFF写给 2027 年的自己\r\n\r\n'+note.value.replace(/\n/g,'\r\n')+'\r\n\r\n—— 2026 年的我\r\n');
     a.click();
   };
   const discard=()=>{note.value='';edit()};
   window.addEventListener('pagehide',discard);
   dialog.addEventListener('close',()=>{
     window.removeEventListener('pagehide',discard);
     note.value='';note.remove();
   },{once:true});
   edit();
   note.focus({preventScroll:true});
 }

 function award(){
   // Build the same keepsake for preview and download. The artwork is already embedded.
   const c=souvenirSheet(),board=c.canvas;
   const sans=' '+getComputedStyle(root).fontFamily;
   function type(t,x,y,size,ink,maxWidth,weight=650){
     c.font=weight+' '+size+'px'+sans;
     c.fillStyle=ink;c.textAlign='center';c.textBaseline='middle';
     c.fillText(t,x,y,maxWidth);
   }
   const sea='#0f406d', ochre='#ad6a20', red='#ac391e';
   const captain=world.querySelector('.scene-medal .tile-laurels img');
   // Keep the native image in the document for browsers that require a long press to save.
   pop('年度纪念证书','<div class="ks-certificate" role="status">正在印制</div>','save ks-award');
   const slot=dialog.querySelector('.ks-certificate');
   Promise.all([souvenirPaper(c),captain.decode()]).then(()=>{
     if(!slot.isConnected || !dialog.open)return;
     type('P R I S M    /    2 0 2 6',600,132,34,ochre,800);
     type('年度航海纪念证书',600,230,78,sea,1010,750);
     c.save();c.beginPath();c.arc(600,614,295,0,Math.PI*2);c.clip();
     c.drawImage(captain,300,314,600,600);c.restore();
     for(const r of [295,309]){
       c.beginPath();c.arc(600,614,r,0,Math.PI*2);
       c.lineWidth=r===295?7:2;c.strokeStyle=r===295?'#d89c44':ochre;
       c.setLineDash(r===295?[]:[9,8]);c.stroke();
     }
     c.setLineDash([]);
     if(collected){
       c.beginPath();c.roundRect(390,869,420,82,41);c.fillStyle=sea;c.fill();
       type('U    联合寻宝员',600,911,41,'#ffe5a2',360);
     }
     const column=1000/keepsakes.length;
     keepsakes.forEach(([title,num,unit],i)=>{
       const x=100+column*(i+.5);
       type(n(num)+' '+unit,x,1062,71,sea,column-28,750);
       type(title,x,1141,35,sea,column-16,500);
     });
     type(range,600,1252,36,ochre,890,500);
     type('PRISM 船长',600,1382,45,red,700);
     if(P.demo)type('模拟数据',600,1445,27,sea,800,500);
     const image=new Image();
     image.className='poster';
     image.alt='年度航海纪念证书'+(collected?' · 联合寻宝员':'')+(P.demo?' · 模拟数据':'');
     image.src=board.toDataURL('image/jpeg',.95);
     const download=document.createElement('a');
     download.className='pick';download.download='PRISM-2026-年度航海纪念证书.jpg';
     download.href=image.src;download.innerHTML='下载纪念证书 '+right;
     slot.replaceChildren(image,download);
   }).catch(()=>{if(slot.isConnected)slot.textContent='证书暂时无法生成，请重试'});
 }
}
