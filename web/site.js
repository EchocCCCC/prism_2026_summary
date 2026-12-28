'use strict';
const dialog=$('paper'),stage=$('stage'),foot=$('foot'),root=document.body;
const effects=!matchMedia('(prefers-reduced-motion: reduce)').matches;
let at=0, playing=false, canAuto=true, endMode=false, flipTimer=0, notifyTimer;

const world=$('world'),peek=$('peek'),mobile=matchMedia('(max-aspect-ratio: 11/10)');
const cover=`<div class="hero"><div class="cover-text">
 <div class="edition"><i></i> <span>2026</span> 个人年度报告 <i></i></div>
 <h1><img src="${art.title}" alt="航海日志"></h1>
 <p>${P.weeks>1?'最长连续使用 <b>'+n(P.weeks)+' 周</b>，周周见。':'今年，我们从'+esc(P.yearPort)+'出发。'}</p>
 </div>${act('start','<kbd>Enter ↵</kbd> 开船','start')}</div>`;
const afterHours=nightHours;
// Each background uses picture coordinates. Values are rendered as live type in the illustration.
const scenes={
 cover:['horizon',0,'sky'],first:['induction',0,'sky'],ports:['devices',0,'sky'],habit:['devices',1,'paper'],
 compass:['tides',1,'paper'],clock:afterHours?['night',0,'midnight']:['tides',1,'paper'],rest:['tides',0,'sky'],
 peak:['summit',1,'paper'],people:['memory',0,'sky'],record:['summit',0,'sky'],topics:['manuscript',0,'mint'],
 words:['letters',1,'sky'],voice:['memory',1,'sky'],
 letter:['letters',0,'sand'],medal:['memory',1,'sky'],leave:['stories',3,'sand'],off:['campus',3,'sand']
};
function landscape(id){
 const [file,cell]=scenes[id], frame=document.createElement('div');
 frame.className='land scene-'+id;
 function panel(name,slot,extra=''){
   const el=document.createElement('div'),img=new Image();
   el.className='panel tile-'+name+' cell'+slot+extra;
   if(['horizon','induction','upward','welcome'].includes(name))el.classList.add('full');
   if(['stories','campus'].includes(name))el.classList.add('quad');
   img.alt='';img.draggable=false;img.src=art[name];el.append(img);frame.append(el)
 }
 panel(file,cell);
 if(file==='horizon')panel('upward',0,' vertical');
 if(file==='induction')panel('welcome',0,' vertical');
 if(file==='night')panel(file,1,' coffee');
 return frame
}
function hang(item){
 const id=item.id,fig=stage.querySelector('.figure'),seat=stage.querySelector('.mount');
 if(!fig)return;
 // Coordinates of the blank objects inside each panorama, relative to the full artwork.
 const slots={
  first:[66,75,34,31,-3,earlyMeet?'我们已经认识了':'今年的第一声问候',earlyMeet?P.first.slice(0,10)+'  —  '+P.end:P.yearFirst.slice(0,10)],
  ports:[73.1,42,21.5,24,0,'',''],
  habit:[66.6,37,29,35,0,'最长连续使用',''],
  compass:[69.7,65.9,19,15,0,'',''],
  clock:afterHours?[50,24,76,24,0,'','']:[69.7,66,20,15,0,'',''],
  peak:[71.5,68.8,31,29,-1,'单日最多',P.peakDay],
  topics:[78.6,40.3,29.8,43,0,terms[0]?'常用词':'常聊的话题',terms[0]?n(terms[0][1])+' 天提起':n(topics[0]?.[1])+' 条消息'],
  words:[68.6,22.5,42,26,-1,'','']
 };
 const slot=slots[id];if(!slot)return;
 const [x,y,w,h,angle,pre,post]=slot;
 seat.innerHTML=`<div class="print" style="--cx:${x}%;--cy:${y}%;--fw:${w}%;--fh:${h}%;--slant:${angle}deg"><div class="stamp">${pre?'<small>'+esc(pre)+'</small>':''}<div class="inked"></div>${post?'<small>'+esc(post)+'</small>':''}</div></div>`;
 seat.querySelector('.inked').append(fig);
 const word=fig.querySelector('strong');
 if(id==='words'||id==='topics'){
   const chars=Array.from(word.textContent);
   if(chars.length>(id==='words'?8:7)){
     const cut=Math.ceil(chars.length/2);
     word.replaceChildren(chars.slice(0,cut).join(''),document.createElement('br'),chars.slice(cut).join(''));
   }
 }
}
function setScene(id,instant){
 const [,,theme]=scenes[id];
 root.dataset.theme=theme;root.classList.remove('awake');
 const next=landscape(id),old=world.lastElementChild;
 if(old)world.replaceChildren(old);
 world.append(next);
 if(!instant&&effects&&old){
   const a=next.animate([{opacity:0},{opacity:1}],{duration:470,easing:'ease-out'});
   a.onfinish=()=>old.remove()
 }else old?.remove()
}
function openLamp(){
 const open=root.classList.toggle('awake');
 const btn=document.querySelector('.lamp');
 if(btn){
  btn.setAttribute('aria-pressed',open);
  btn.setAttribute('aria-label',open?'回到窗外':'敲一敲窗');
  btn.querySelector('span').textContent=open?'在呢。咖啡还热着。':'船长，还在吗？';
 }
}
const chapters=pages.map((v,i)=>`<button data-go="${v.id}" class="stop" aria-label="${pad(i)} ${esc(v.label)}"><i></i></button>`);
foot.innerHTML=`<button class="back" data-act="prev" aria-label="上一页">${right}</button><div class="stops">${chapters.join('')}</div><button class="forward" data-act="next" aria-label="下一页">${right}</button><output id="meter"></output>`;
const stops=[...foot.querySelectorAll('.stop')], prev=foot.querySelector('.back'), forward=foot.querySelector('.forward');
function clearLens(){
 peek.hidden=true;peek.replaceChildren();
 stops.forEach(el=>el.style.removeProperty('--heat'));
 foot.classList.remove('engaged')
}
function point(el){
 if(!el||el.disabled||endMode)return;
 const index=el===prev?at-1:el===forward?(at+1)%pages.length:stops.indexOf(el);
 if(index<0)return;
 const item=pages[index];
 foot.classList.add('engaged');
 for(let i=0;i<stops.length;i++)stops[i].style.setProperty('--heat',Math.exp(-.46*Math.pow(i-index,2)).toFixed(3));
 const b=el.getBoundingClientRect();
 peek.replaceChildren(landscape(item.id));
 const label=document.createElement('span');label.textContent=pad(index)+'   '+item.label;
 peek.append(label);peek.hidden=false;peek.style.top=Math.max(64,Math.min(innerHeight-64,b.top+b.height/2))+'px'
}
for(const el of [prev,...stops,forward]){
 el.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')point(el)});
 el.addEventListener('focus',()=>{if(el.matches(':focus-visible'))point(el)})
}
foot.addEventListener('pointerleave',clearLens);foot.addEventListener('focusout',clearLens);
function nav(){
 clearLens();prev.disabled=!at;
 const next=pages[at+1];
 forward.setAttribute('aria-label',next?'下一页':'再次阅读');
 stops.forEach((el,i)=>{
   if(i===at)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
   el.classList.toggle('past',i<at)
 });
 $('meter').innerHTML='<b>'+pad(at)+'</b><span> / '+pad(pages.length-1)+'</span>'
}
function message(txt){
 clearTimeout(notifyTimer);$('note').textContent=txt;$('note').hidden=false;
 notifyTimer=setTimeout(()=>$('note').hidden=true,2300)
}
function sound(want){
 playing=VoyageSound.set(want);
 $('sound').setAttribute('aria-pressed',String(playing));$('sound').setAttribute('aria-label',playing?'暂停音乐':'开启音乐');
 if(want&&!playing)message('当前浏览器暂时无法播放音乐')
}
function pop(title,html,cls=''){
 dialog.className=cls;$('subject').textContent=title;$('inside').innerHTML=html;dialog.scrollTop=0;
 if(!dialog.open)dialog.showModal();
 dialog.querySelector('.heading button').focus({preventScroll:true})
}
const denoted=item=>W.coverage&&W.coverage<P.chat&&['words','topics','letter'].includes(item.id)?
 `<small class="scope">网页 Chat · 已分析 ${W.coverage} / ${P.chat} 条</small>`:'';

function bindHours(){
 const slider=$('hour');
 if(!slider)return;
 const plot=slider.parentElement,output=stage.querySelector('.hours output');
 const bars=[...plot.querySelectorAll('i')];
 function show(hour){
   const label=pad(hour)+':00–'+pad(hour+1)+':00 · '+n(P.hourCounts[hour])+' 条';
   output.textContent=label;slider.value=hour;slider.setAttribute('aria-valuetext',label);
   bars.forEach((bar,i)=>bar.classList.toggle('current',i===hour))
 }
 slider.oninput=()=>show(+slider.value);
 slider.onpointermove=e=>{
   if(e.pointerType==='mouse'&&!e.buttons){
     const bounds=plot.getBoundingClientRect();
     show(Math.max(0,Math.min(23,Math.floor((e.clientX-bounds.left)*24/bounds.width))))
   }
 };
 show(+slider.value)
}
function bindMonths(){
 const input=$('month');
 if(!input)return;
 const route=input.parentNode, label=stage.querySelector('.chart output'), points=[...route.querySelectorAll(':scope>div')];
 function pick(idx){
   const txt=(idx+1)+' 月 · '+n(months[idx])+' 条';
   input.value=idx;input.setAttribute('aria-valuetext',txt);label.textContent=txt;
   points.forEach((el,i)=>el.classList.toggle('top',i===idx));
 }
 input.oninput=()=>pick(+input.value);
 input.onpointermove=e=>{
  if(e.pointerType!=='mouse'||e.buttons)return;
  const bounds=input.getBoundingClientRect();
  pick(Math.min(months.length-1,Math.max(0,Math.floor((e.clientX-bounds.left)*months.length/bounds.width))));
 };
 pick(Math.max(0,months.indexOf(Math.max(...months))))
}
function go(id,instant=false){
 const idx=pages.findIndex(p=>p.id===id);
 if(idx<0)return;
 const rev=idx<at;
 at=idx;endMode=false;const item=pages[idx];
 if(document.activeElement?.closest('#stage'))document.activeElement.blur();
 if(dialog.open)dialog.close();
 $('note').hidden=true;root.className=at?'reading':'cover';root.dataset.page=id;$('demo').hidden=!P.demo;
 if(location.hash!=='#'+id)try{history.replaceState(null,'','#'+id)}catch{}
 setScene(id,instant);nav();
 if(!at)stage.innerHTML=cover;
 else{
  stage.innerHTML=`<article class="spread">
   <section class="copy"><div class="mount"></div><div class="prose">
    <div class="chapter"><i>${pad(at)}</i><span>${item.label}${(id==='topics'||(id==='words'&&writingData))&&W.coverage>=P.chat?' · 网页 Chat':''}</span></div>
    <h1>${item.title}</h1>
    <div class="story">${item.body}</div>${denoted(item)}
    <div class="actions">${item.actions}</div>
   </div></section></article>`;
  hang(item)
 }
 if(id==='habit')bindMonths();
 if(id==='clock'){
  bindHours();
  if(afterHours)stage.insertAdjacentHTML('beforeend','<button class="lamp" data-act="knock" aria-label="敲一敲窗" aria-pressed="false"><span>船长，还在吗？</span></button>');
 }
 if(id==='cover')stage.insertAdjacentHTML('beforeend','<button class="ride" data-act="ride" aria-label="乘 Enter 键开船"></button>');
 stage.scrollTop=0;fit();
 if(!instant){
  VoyageSound.chime(at);
  if(effects){
   const mode={duration:585,easing:'cubic-bezier(.16,1,.3,1)',fill:'backwards'};
   [...stage.querySelectorAll('.chapter,h1,.story>*,.actions,.edition,.stamp')].forEach((el,i)=>{
     el.animate([{opacity:0,transform:'translateY('+(rev?-26:26)+'px)'},{opacity:1,transform:'none'}],{...mode,delay:Math.min(i*58,340)})
   });
   const number=stage.querySelector('.figure strong');
   if(number&&/^[0-9,]+$/.test(number.textContent)){
     const final=number.textContent,value=Number(final.replaceAll(',','')),start=performance.now();
     function count(t){
       if(!number.isConnected)return;
       const progress=Math.min(1,Math.max(0,(t-start)/735));
       number.textContent=n(Math.round(value*(1-(1-progress)**3)));
       if(progress<1)requestAnimationFrame(count);else {number.textContent=final;fit()}
     }
     requestAnimationFrame(count)
   }
  }
 }
}
function fit(){
 const prose=stage.querySelector('.prose');
 if(!prose)return;
 const h=stage.clientHeight,w=stage.clientWidth,id=root.dataset.page,port=mobile.matches;
 const sizing=root.style;
 root.classList.remove('snug','crisp','tiny');
 const voice=id==='voice',clock=id==='clock'&&afterHours;
 const speech=port&&id==='words';
 if(speech)sizing.setProperty('--ph','0px');
 const extent=port?(voice?h*.86:clock?h*.50:id==='first'?h*.345:h*.53):h*(id==='letter'?.82:.76);
 for (const c of ['snug','crisp','tiny']){
   if(prose.offsetHeight<=extent)break;
   root.classList.add(c)
 }
 // Leave the entire dynamic illustration visible even on a 320px-wide phone.
 if(port){
   const available=h-prose.offsetHeight-Math.max(59,h*.09)-(speech?h*.05:0);
   const ratio={first:.99,words:1.04,letter:.85,ports:.80,peak:.86,record:.80,people:.97,topics:.87,rest:.97,habit:.79,compass:.96,medal:.98};
   const wanted=clock?.53*h:Math.min(w*(ratio[id]||.9),h*.534);
   const low=Math.min(w*.56,h*(['record','rest'].includes(id)?.24:.32));
   sizing.setProperty('--ph',Math.round(Math.max(low,Math.min(available,wanted)))+'px');
   if(speech){
    const space=prose.querySelector('.quote-space');
    sizing.setProperty('--quote-y',(prose.offsetTop+space.offsetTop)+'px');
   }
 }
 const box=stage.querySelector('.print'),mark=box?.firstElementChild;
 if(mark){
   mark.style.fontSize='100px';
   
   
   const approx=Math.min(box.clientWidth/Math.max(mark.scrollWidth,1),box.clientHeight/Math.max(mark.scrollHeight,1));
   let v=Math.min(320,Math.max(10,100*approx));
   mark.style.fontSize=v+'px';
   // Some short labels have a minimum text size. Re-measure after the first fit.
   for(let i=0;i<5;i++){
     const f=Math.min(box.clientWidth/mark.offsetWidth,box.clientHeight/mark.offsetHeight);
     if(f>=.998)break;
     v*=f*.982;
     mark.style.fontSize=v+'px'
   }
 }
}
function turn(step){
 if(dialog.open||endMode)return;
 if(at===0&&step>0){startReading();return}
 if(pages[at+step])go(pages[at+step].id)
}
function startReading(){if(canAuto){sound(true);canAuto=false}go('first')}
function list(){
 pop('航海目录',act('ledger',svg('sail')+'<span>数据附页</span>'+right,'open-ledger')+'<div class="entries">'+pages.map((v,i)=>jump(v.id,'<b>'+pad(i)+'</b>'+v.label,i===at?'here':'')).join('')+'</div>'+period,'contents')
}
const vows=[
 ['你说得非常对！','你说得非常对！我以后一定……','船长默默捂住了嘴。'],
 ['这是一个非常好的问题！','这是一个非常好的……','好，我直接说答案。'],
 ['我完全理解你的感受。','我完全理解你不想听这句话的感受。','等一下，让我重来。'],
 ['如果你愿意，我还可以……','已关闭主动建议。如果你愿意，我还可以……','算了，我先走了。'],
 ['明明不会，却说得特别自信。','我保证以后百分之百……','这次我先查一下。']
];
const strips=[
 ['申请多休几天假','船长，能帮大伙儿多请几天假吗？','我只是个船长，不是董事长。<br>我的也没批。'],
 ['想用 ChatGPT 和 cl**de','公司内 AI 太蠢了，希望合理引入 ChatGPT、cl**de。船长刚盖完章，海鸥警官就到了。','等一下！我说的是合理，没说合法啊！'],
 ['Token 无限供应','周五 17:59，无限额度的金币快淹没船长了。','领导：帮我搞个 GPT 7 出来。<br>电脑上弹出「今日额度已用完」。船长问「这个弹窗，能给我留着吗？」']
];
function vote(){pop('你最想让我戒掉哪句话？',vows.map(([t],i)=>act('vow'+i,esc(t)+right,'option')).join(''),'voting')}
function comic(idx){
 const [name,a,b]=strips[idx];
 pop(name,'<img class="reply" alt="'+esc((a+' '+b).replaceAll('<br>',' '))+'" src="'+art.replies[idx]+'">','strip')
}
function signal(){
 try{
  const ctx=new (window.AudioContext||window.webkitAudioContext)();
  for(const [i,hz] of [740,988].entries()){
    const tone=ctx.createOscillator(),v=ctx.createGain(),t=ctx.currentTime+i*.135;
    tone.frequency.value=hz;v.gain.setValueAtTime(.001,t);v.gain.exponentialRampToValueAtTime(.085,t+.012);v.gain.exponentialRampToValueAtTime(.0001,t+.33);
    tone.connect(v).connect(ctx.destination);tone.start(t);tone.stop(t+.35)
  }
  setTimeout(()=>ctx.close(),900)
 }catch{}
}
function leave(){
 const notifyWithSound=playing;sound(false);endMode=true;if(dialog.open)dialog.close();
 root.className='night ending';root.dataset.page='leave';clearLens();setScene('leave',false);
 stage.innerHTML=`<section class="dark"><h1>今天就到这里。</h1>
 <div id="ding"><small>领导　·　刚刚</small><p>在吗？有个小需求。</p></div>${act('stop','强制下班 '+right,'pick')}${act('return','回去看看勋章','textLink')}</section>`;
 const delay=effects?1050:0;stage.scrollTop=0;
 setTimeout(()=>{if(root.dataset.page==='leave'){$('ding').classList.add('lit');if(notifyWithSound)signal()}},delay)
}
function stop(){
 root.dataset.page='off';setScene("off",false);stage.innerHTML=`<section class="dark off"><h1>2026，辛苦了。</h1>${p('剩下的事，明年再说。')}${act('return','返回勋章','textLink')}${act('restart','再看一遍 '+right,'textLink')}</section>`;stage.scrollTop=0
}
async function save(){
 const c=document.createElement('canvas');c.width=1080;c.height=1560;const g=c.getContext('2d');
 const img=new Image();img.src=art.upward;await img.decode();
 const height=1960;
 g.drawImage(img,0,1560-height,1080,height);
 const line=(t,y,font,col='#0c3261')=>{g.fillStyle=col;g.textAlign='center';g.font=font;g.fillText(t,540,y,974)};
 line('P R I S M    /    2 0 2 6    年 度 勋 章',96,'bold 38px sans-serif');
 line('远 航 家',278,'bold 156px "Kaiti SC","KaiTi","Songti SC",serif');
 line(n(P.total)+' 条消息   ·   '+n(P.days)+' 天相伴',385,'bold 51px sans-serif','#8c3217');
 line(range+(P.demo?'   ·   模拟数据':''),457,'32px sans-serif');
 const uri=c.toDataURL('image/jpeg',.94);pop('你的年度海报','<img class="poster" alt="远航家年度勋章" src="'+uri+'"><a class="pick" download="PRISM-2026-远航家.jpg" href="'+uri+'">下载海报 '+right+'</a>','save');
}
function perform(cmd){
 if(/^comic[012]$/.test(cmd))return comic(+cmd.slice(-1));
 if(/^vow[0-4]$/.test(cmd)){
   let [t,a,b]=vows[+cmd.slice(-1)];return pop('船长的回复','<small>你选了「'+esc(t)+'」</small><blockquote>'+a+'</blockquote>'+p(b)+act('vote','换一句','pick')+act('close','返回日志','textLink'))
 }
 switch(cmd){
   case 'start':case 'ride':startReading();break;
   case 'knock':openLamp();break;
   case 'prev':turn(-1);break;
   case 'next':if(at===pages.length-1)go('cover');else turn(1);break;
   case 'list':list();break;
   case 'ledger':pop('数据附页',ledgerContent(pages[at].id),'ledger');break;
   case 'audio':canAuto=false;sound(!playing);break;
   case 'close':dialog.close();break;
   case 'vote':vote();break;
   case 'save':save().catch(()=>message('图片生成失败，请在浏览器中重新打开。'));break;
   case 'leave':leave();break;
   case 'return':go('medal');break;
   case 'stop':stop();break;
   case 'restart':go('cover');break
 }
}
document.addEventListener('click',e=>{
 let b=e.target.closest('button');
 if(!b){if(e.target===dialog) {let rc=dialog.getBoundingClientRect();if(e.clientX<rc.left||e.clientY<rc.top||e.clientX>rc.right||e.clientY>rc.bottom)dialog.close()}return}
 if(b.dataset.go){if(!at&&b.dataset.go==='first')startReading();else go(b.dataset.go)}else perform(b.dataset.act||b.dataset.explore)
});
document.addEventListener('keydown',e=>{
 if(dialog.open||e.metaKey||e.altKey||e.ctrlKey||e.target.matches?.('input[type=range]')||e.repeat)return;
 if(root.classList.contains('awake')&&e.key==='Escape'){openLamp();return}
 if(endMode){if(e.key==='Escape')go('medal');return}
 if(e.key==='Enter'&&!e.target.closest('button,a,input')){
   if(!at)startReading();
   else if(root.dataset.page==='clock'&&afterHours)openLamp();
   else turn(1);e.preventDefault();return;
 }
 if(['ArrowRight','ArrowDown','PageDown'].includes(e.key))turn(1);
 else if(['ArrowLeft','ArrowUp','PageUp'].includes(e.key))turn(-1);
 else if(e.key==='Home')go('cover');else if(e.key==='End')go('medal');else return;
 e.preventDefault()
});
let start=null;
document.addEventListener('touchstart',e=>{
 const t=e.touches[0];start=(!dialog.open&&!e.target.matches?.('input[type=range]')&&e.touches.length===1)?[t.clientX,t.clientY,stage.scrollTop]:null
},{passive:true});
document.addEventListener('touchend',e=>{
 if(!start||!e.changedTouches.length)return;
 const t=e.changedTouches[0],dx=start[0]-t.clientX,dy=start[1]-t.clientY;
 const horizontal=Math.abs(dx)>Math.abs(dy);
 if(horizontal||stage.scrollHeight<=stage.clientHeight+3||(dy<0&&start[2]<=0)||(dy>0&&stage.scrollHeight-stage.clientHeight-start[2]<2)){
  const d=horizontal?dx:dy;if(Math.abs(d)>50)turn(Math.sign(d))
 }
 start=null
},{passive:true});
let rolling=0;
document.addEventListener('wheel',e=>{
 if(dialog.open||endMode||e.ctrlKey||Math.abs(e.deltaY)<2)return;
 const now=performance.now();
 if(now<flipTimer){flipTimer=now+210;return}
 if(e.deltaY<0&&stage.scrollTop>0||e.deltaY>0&&stage.scrollTop+stage.clientHeight+2<stage.scrollHeight)return;
 if(Math.sign(rolling)!==Math.sign(e.deltaY))rolling=0;
 rolling+=e.deltaY*(e.deltaMode?20:1);
 if(Math.abs(rolling)>58){turn(Math.sign(rolling));flipTimer=now+620;rolling=0}
},{passive:true});
window.addEventListener('resize',()=>{clearLens();fit()});
function enter(){
 const start=location.hash==='#writing'?'words':location.hash.slice(1);
 go(byId(start)?start:'cover',true);

}
window.addEventListener('hashchange',enter);
enter();
document.fonts.ready.then(fit);
