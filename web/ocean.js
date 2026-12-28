'use strict';
// Both spreads are readable at rest. Only starlight and notes respond to taps.
function openOcean(item){
 const personal=item.id==='topics', scope=personal&&partialText?'':' · '+textScope;
 const section=personal?item.label:'全公司';
 const termsLine=terms.map(([label,days])=>`<span><b>${esc(label)}</b> · ${n(days)} 天</span>`).join('');
 const subtitle=personal&&W.topicChange?`<p>${esc(W.topicChange)}</p>`:'';
 const aside=personal&&termsLine?`<div class="mention-days">提及天数　${termsLine}</div>`:'';
 stage.innerHTML=`<article class="ocean-page ${personal?'star-page':'sea-post'}">
   <div class="ocean-title">
    <div class="chapter"><i>${pad(at)}</i><span>${section}${scope}</span></div>
    <h1>${item.title}</h1>${subtitle}${aside}${denoted(item)}
   </div>
   ${personal?starField():bottleSea()}
 </article>`;
 const page=stage.firstElementChild;
 if(!personal)page.style.setProperty('--sheet','url("'+art.bottles+'")');
 if(personal)bindStars(page);else bindMail(page);
}
function swatch(i,extra='',cols=4,rows=3){
 const x=i%cols*100/(cols-1),y=Math.floor(i/cols)*100/(rows-1);
 return `<i class="sewn ${extra}" aria-hidden="true" style="--ix:${x}%;--iy:${y}%"></i>`;
}
function fitOcean(){stage.querySelector('.sea-chart,.post-groups')?.arrange?.()}

function bottleSea(){
 const peak=Math.max(1,...sharedKinds.flatMap(([k])=>shared[k].map(([,num])=>num)));
 const groups=sharedKinds.map(([kind,name])=>{
   const list=shared[kind],spoken=kind==='phrases';
   const mine=spoken?allPhrases:topics;
   const bottles=list.map(([word,hits],i)=>{
     const match=mine.some(([s])=>s===word);
     const pic=spoken?3+(i%2):i%3;
     const w=(hits/peak)**1.38;
     return `<li><button type="button" class="bottle${match?' familiar':''}" data-index="${i}" data-category="${kind}"
        style="--s:${w};--pause:-${i*1.27}s" aria-label="${esc(word)}，${n(hits)} 人${match?'，你的榜上也有':''}，打开漂流瓶">
       ${swatch(pic,'glass bottle-'+pic,3,2)}
       <span><strong>${esc(word)}</strong><b>${n(hits)} <small>人</small></b></span>
     </button></li>`
   }).join('');
   return `<section class="post-group ${kind}"><h2>${name}</h2><ol>${bottles}</ol></section>`;
 }).join('');
 const same=sharedKinds.some(([k])=>shared[k].some(([label])=>(k==='topics'?topics:allPhrases).some(([x])=>x===label)));
 return `${swatch(5,'post-boat',3,2)}
 <div class="post-groups">${groups}
 <div class="postal-legend">${same?'<span>你的榜上也有</span>':''}${shared.phrases?.length?'相近说法合并统计，每人只算一次':''}</div>
 </div>`;
}
// The note is a playful reply, separate from the aggregate itself. It never
// presents a cluster's representative expression as a personal quotation.
function marginNote(word,kind){
 const lines=[
  [/太蠢/,'这一瓶，能不能别让开发部捞着？'],
  [/理解错/,'我先用一句话复述一遍。你点头了，我再往下写。'],
  [/说人话/,'刚才那段的意思是，我没听懂。'],
  [/再短|简洁|精简/,'收到。\\n（后面那段已经删了）'],
  [/结论|重点/,'结论先上船。那一大段前情提要，让它坐下一班。'],
  [/举个例子/,'比如，想让一封信漂得远一点，先把瓶塞拧紧。'],
  [/格式/,'这回连你留的空行，我都绕着走。'],
  [/继续/,'好，等我换一卷纸。'],
  [/再来|换个/,'这一版，我先把文件名里的「最终」删了。'],
  [/表格/,'两张表对不上？咱们把改前和改后并排列出来，只看有差异的那几行。'],
  [/公式/,'下次写公式，咱们再附一行算例。这样你换个数，就能验算。'],
  [/周报/,'本周进展，捞到一封信。\\n下周计划，回信。'],
  [/代码|脚本/,'先拿三行数据试一试，跑通了再让整船货出发。'],
  [/翻译/,'把这句话准备说给谁听也告诉我吧，写信跟聊天，语气可差远了。'],
  [/邮件/,'下次试试开头就写清楚，想请对方做什么、什么时候需要回复。'],
  [/文案|润色/,'咱们先把最想让对方记住的那一句，放在开头。'],
  [/演示|纪要/,'下回试试只留一页，会上最需要拍板的是哪一件事？']
 ];
 return (lines.find(([re])=>re.test(word))?.[1]||
  (kind==='topics'?'这只瓶子我放在船头了。下次聊到这件事，咱们从最难的地方开始。':'这句话，隔着瓶塞我都听见了。')).replaceAll('\\n','<br>');
}
function placeBottles(chart){
 const width=chart.clientWidth, phone=width<500, wide=width>890;
 if(!width)return;
 const groups=[...chart.querySelectorAll('ol')].map(list=>[...list.children]);
 const letters=groups.flat(), count=letters.length;
 const yStart=Math.max(...[...chart.children].map(e=>e.offsetTop+e.offsetHeight))+(phone?10:14);
 const room=stage.clientHeight-chart.offsetTop-yStart-parseFloat(getComputedStyle(chart.parentElement).paddingBottom)-2;
 // Use one absolute scale for both colours. Rank only determines the path,
 // never the sizes. Nearly tied populations keep nearly identical labels.
 const scale=Math.max(.74,Math.min(1.43,width/1150,room/490));
 const compact=count>9 && letters.filter(li=>li.querySelector('strong').textContent.length>=9).length>6;
 const zoom=compact ? (phone ? .51 : .3) : (count<7 ? 1.28 : 1);
 const base=phone?12:Math.max(13,15.5*scale);
 const range=(phone?Math.min(width/45,9):21*scale)*zoom;
 const bottle=phone?Math.min(width/11,35):43*scale;
 const extra=phone?Math.max(19,Math.min(width/10,40)*zoom):92*scale*zoom;
 chart.style.setProperty('--base',base+'px');
 chart.style.setProperty('--range',range+'px');
 chart.style.setProperty('--bottle',bottle+'px');
 chart.style.setProperty('--extra',extra+'px');
 const cols=phone?(count<5?1:2):wide?5:width>710?4:3;
 let cap=Math.min(width*.47,width/cols*1.4);
 if(compact||phone)cap=(width+10)/cols-10;
 if(count<5)cap=cols===1?width*.9:width*.44;
 for(const li of letters)li.style.maxWidth=cap+'px';
 const sizes=new Map(letters.map(li=>[li,{w:li.offsetWidth,h:li.offsetHeight}]));
 // The two currents pass through each other. Reverse alternating runs so
 // the large bottles gather at different points along their crests.
 const lanes=[[6,2,7,1,9,4,0,8,3,5],[8,3,5,0,6,7,1,9,2,4]];
 const queue=groups.flatMap((g,i)=>g.length<7||g.length>10||!wide?g:lanes[i].map(k=>g[k]).filter(Boolean));
 // Cross the streams without disturbing keyboard or reading order.
 if(groups.length===2&&groups.every(g=>g.length===10)){
   for(const [a,b] of (wide?[[2,10],[8,13],[5,15]]:[[5,11],[8,13]])) [queue[a],queue[b]]=[queue[b],queue[a]];
 }
 const rows=[];
 for(const li of queue){
   const {w,h}=sizes.get(li);
   let row=rows.at(-1);
   if(!row||row.items.length===cols||row.w+w+8*row.items.length>width){
     row={w:0,h:0,items:[]};rows.push(row);
   }
   row.w+=w;row.h=Math.max(row.h,h);row.items.push(li);
 }
 // Allocate free space as rolling swells; check the real extent of every
 // earlier label before laying down its neighbour on the next swell.
 const gap=phone?5:8;
 const occupied=[];
 let depth=0;
 rows.forEach((row,r)=>{
   const n=row.items.length;
   const free=width-row.w;
   const inset=wide&&rows.length>1&&r===rows.length-1?Math.min(176,Math.max(0,free-10*n)):0;
   const step=(free-inset)/n;
   let x=inset+step*(n===1 ? .5 : .5+.4*Math.sin(r*4.1));
   row.items.forEach(li=>{
     const {w,h}=sizes.get(li);
     const centre=(x+w*.5)/width;
     const swell=Math.sin(centre*7.5+r*1.61-.7);
     let y=depth+(row.h-h)*.5+swell*(phone?8:row.h*.27);
     for(const other of occupied){
       if(other.r<r && x+w+gap>other.x && other.right+gap>x)y=Math.max(y,other.bottom+gap);
     }
     occupied.push({li,r,x,right:x+w,y,bottom:y+h});
     x+=w+step;
   });
   depth+=row.h*(phone ? .88 : .77)+gap;
 });
 const top=Math.min(...occupied.map(p=>p.y));
 const used=Math.max(...occupied.map(p=>p.bottom))-top;
 // If the inset map would cover the final letters, move the waterline up.
 const reserve=wide&&occupied.some(p=>p.x+chart.parentElement.offsetLeft<220&&p.bottom>top+used-65)?65:0;
 const slack=Math.max(0,room-used-reserve);
 for(const {li,r,x,y} of occupied){
   li.style.left=Math.floor(x)+'px';
   li.style.top=Math.round(yStart+y-top+slack*(r+.5)/rows.length)+'px';
 }
 chart.style.height=Math.ceil(yStart+used+slack+reserve)+'px';
}

function bindMail(page){
 const chart=page.querySelector('.post-groups');
 chart.arrange=()=>placeBottles(chart);
 chart.arrange();
 for(const el of page.querySelectorAll('.bottle')){
   el.onclick=()=>{
     const kind=el.dataset.category,[word,total]=shared[kind][+el.dataset.index];
     const spoken=kind==='phrases';
     pop('船长批注',`<div class="bottle-note">
       <strong>${spoken?'「'+esc(word)+'」':esc(word)}</strong>
       <small>${n(total)} 人${spoken?'用过这类说法':'聊过这个话题'}</small>
       <p>${marginNote(word,kind)}</p>
       ${el.classList.contains('familiar')?'<span>你的榜上也有</span>':''}
     </div>`,'mail-dialog');
     const glass=el.querySelector('.glass').cloneNode();
     glass.classList.add('uncork');
     glass.style.setProperty('--sheet',page.style.getPropertyValue('--sheet'));
     dialog.querySelector('.heading').append(glass);
     if(effects){
       const b=el.getBoundingClientRect(),r=dialog.getBoundingClientRect();
       const x=b.left+b.width*.3-r.left-r.width*.5,y=b.top+b.height*.5-r.top-r.height*.5;
       dialog.animate([{opacity:.35,translate:x+'px '+y+'px',scale:'.22 .06',rotate:'-9deg'},
         {opacity:1,scale:'1 .1',translate:'0 0',rotate:'0deg',offset:.43},
         {scale:'1 1.025',offset:.87},{scale:'1',opacity:1,rotate:'0deg'}],{duration:490,easing:'ease-out'});
       const cork=document.createElement('i');
       cork.className='post-cork';cork.setAttribute('aria-hidden','true');glass.append(cork);
       const lift=cork.animate([{transform:'translate(0,0)'},{transform:'translate(14px,-22px) rotate(46deg)',opacity:1,offset:.42},{transform:'translate(48px,18px) rotate(128deg)',opacity:0}],{delay:360,duration:480,fill:'both'});
       lift.onfinish=()=>cork.remove();
     }
   };
 }
}
