'use strict';
const $=id=>document.getElementById(id), svg=id=>'<svg aria-hidden="true"><use href="#'+id+'"/></svg>';
const esc=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=v=>typeof v==='number'?v.toLocaleString('en-US'):esc(v), pad=x=>String(x).padStart(2,'0');
const val=x=>x!==undefined&&x!==null&&x!==''&&x!==false, W=P.webText||{}, wk=[...'一二三四五六日'];
const p=t=>'<p>'+t+'</p>', hero=(x,u)=>`<div class="figure"><strong>${n(x)}</strong>${u?'<em>'+esc(u)+'</em>':''}</div>`;
const act=(id,label,kind='textLink')=>`<button class="${kind}" data-act="${id}">${label}</button>`;
const jump=(id,label,kind='')=>`<button class="${kind}" data-go="${id}">${label}</button>`;
const right=svg('dir');
const rows=a=>'<dl>'+a.filter(([k,x])=>val(x)).map(([k,x])=>`<div><dt>${esc(k)}</dt><dd>${n(x)}</dd></div>`).join('')+'</dl>';
const mini=a=>'<div class="minis">'+a.map(([k,x])=>`<span><b>${n(x)}</b>${esc(k)}</span>`).join('')+'</div>';
const range=`${P.start} — ${P.end}`, period=`<small class="date">${range}</small>`;
function weekdayChart(a,names){
 let max=Math.max(...a,1);
 return `<div class="chart" aria-label="按星期统计使用天数"><div class="sticks">${a.map((v,i)=>`<div class="${v===max?'top':''}"><b>${n(v)}</b><i style="height:${Math.max(1,Math.round(v/max*69))}%"></i><small>${names[i]}</small></div>`).join('')}</div></div>`
}
function route(months){
 const max=Math.max(1,...months);
 const x=i=>(i+.5)/months.length*100;
 const y=v=>9+v/max*57;
 const path=months.map((v,i)=>`${i?'L':'M'}${x(i)},${100-y(v)}`).join(' ');
 return `<div class="chart"><div class="cap">每月消息数<output for="month"></output></div><div class="sticks route">
 <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
 <defs><linearGradient id="wake" x1="0" y1="0" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".34"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
 <path d="${path} V100 H${x(0)} Z" fill="url(#wake)"/>
 <path class="stroke" d="${path}" pathLength="1" fill="none" stroke="currentColor" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>
 ${months.map((v,i)=>`<div style="--h:${y(v)}%;--lag:${x(i)*9}ms" class="${v===max?'top':''}">${svg('sail').replace('<svg ','<svg class="ship" ')}<small>${i+1}</small></div>`).join('')}
 <input type="range" class="month-input" id="month" aria-label="查看各月消息数" min="0" max="${months.length-1}" value="${months.indexOf(max)}"></div></div>`
}
function hourPlot(){
 if(P.hourCounts?.length!==24)return '';
 const a=P.hourCounts, max=Math.max(1,...a);
 return `<div class="hours"><div class="cap">滑动查看消息数<output for="hour"></output></div>
 <div class="wave">${a.map(v=>`<i style="height:${Math.max(5,v/max*96)}%"></i>`).join('')}
 <input type="range" id="hour" min="0" max="23" aria-label="查看各小时消息数" value="${a.indexOf(max)}"></div>
 <div class="hourMarks" aria-hidden="true"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div></div>`
}
function bars(a,suffix){
 let max=Math.max(1,...a.map(r=>r[1]));
 if(!a.length)return '';
 return `<div class="bars">${a.map(([k,x])=>`<div><span>${esc(k)}</span><i><u style="width:${x/max*100}%"></u></i><b>${n(x)} ${suffix}</b></div>`).join('')}</div>`
}
const pages=[{id:'cover',label:'封面'}], add=(id,label,title,body,actions='')=>pages.push({id,label,title,body,actions});
const earlyMeet=P.met&&P.first!==P.yearFirst;
const timeline='<div class="times">'+[
 earlyMeet&&[P.first,'初次见面 · '+P.firstPort],
 [P.yearFirst,'今年首条 · '+P.yearPort]
].filter(Boolean).map(([t,label])=>`<p><b>${esc(t)}</b>${esc(label)}</p>`).join('')+'</div>';
add('first','登船那天',earlyMeet?'还记得第一次登船吗？':'今年，你从'+esc(P.yearPort)+'出发',
 (earlyMeet?hero(P.met,'天')+timeline:hero(P.yearFirst.slice(-5))+
  (P.total>1?p('从第一条消息起，我们见了 <b>'+n(P.days)+' 天</b>。'):p('这是你今年的第一条消息。'))));
const samePeriod=P.previousChat!=null&&P.previousChat+P.chat>0;
add('ports','三个入口',`这一年，有 <b>${n(P.days)} 天</b><br>你捎来了消息`,
 hero(P.total,'条消息')+bars([['网页端',P.web],['飞书端',P.lark],['桌面端',P.desktop]],'条')+
 (P.web||samePeriod?rows([['其中，网页 Chat',!samePeriod?n(P.chat)+' 条':null],
 ['网页 Chat 同期',samePeriod?'去年 '+n(P.previousChat)+' 条 → 今年 '+n(P.chat)+' 条':null]]):''));
const months=P.monthCounts.slice(0,Number(P.end.slice(5,7)));
const weekRange=P.weekStart+' — '+P.weekEnd;
if(P.months>1||P.days>1)add('habit','全年航线',P.weeks>1?'那段日子，周周见。':'相遇的这一周。',
 hero(P.weeks,'周')+p(weekRange)+route(months));
const dayIndex=P.weekdays.indexOf(Math.max(...P.weekdays));
const hourBand=t=>t+'–'+pad(Number(t.slice(-5,-3))+1)+':00';
if(P.days>2)add('compass','航海罗盘','一周里，哪天最常见？',
 hero('周'+wk[dayIndex])+
 p(`有 <b>${n(P.weekdays[dayIndex])} 个周${wk[dayIndex]}</b>，你给我发过消息。`)+
 weekdayChart(P.weekdays,wk));
const lastHour=Number(P.late?.slice(-5,-3)), nightHours=lastHour>=19||lastHour<6;
if(P.total>1)add('clock',nightHours?'夜航船舱':'消息时刻',nightHours?'那晚，灯还亮着。':'你最晚的一条消息',
 hero(P.late.slice(-5))+p(P.late.slice(0,10)+(nightHours?'，你发来这一年最晚的消息。':'，收到了你的消息。'))+
 mini([['平均每天第一条',P.avgFirst],['平均每天最后一条',P.avgLast]])+
 hourPlot());

// The illustrated pages carry one main fact. The directory keeps the underlying counts.
function writtenFigure(value,unit){
 const size=String(n(value)).length;
 return `<div class="written${size>=5?' wide':''}">${hero(value,unit)}<svg aria-hidden="true" viewBox="0 0 198 22" preserveAspectRatio="none"><path d="M3 14C49 3 82 6 118 10S169 18 194 5" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" fill="none"/><path d="M10 19 Q58 9 87 12" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg></div>`
}
function restMoment(b){
 if(!b)return '';
 if(b.count===1){
   if(P.restDays===1)return p(`${esc(b.date)} ${esc(b.first)}，你发来了一条消息。`);
   return '';
 }
 const h=Math.floor(b.minutes/60),m=b.minutes%60;
 const duration=[h?h+' 小时':'',m?m+' 分钟':''].filter(Boolean).join(' ');
 const interval=b.minutes?'首尾相隔 '+duration:'都在 '+esc(b.first)+' 这一分钟';
 const intro=esc(b.date)+(P.restDays>1?'，消息最多的休息日':'');
 return `<div class="memory"><span>${intro}</span><div>${n(b.count)} 条消息，${interval}。</div></div>`
}
const datesOff=[P.weekendDays?'周末 '+n(P.weekendDays)+' 天':'',P.holidayDays?'节假日 '+n(P.holidayDays)+' 天':''];
const restMix=P.restDays<2?'':P.weekendDays&&P.holidayDays?
 [...datesOff,'共 '+n(P.restMessages)+' 条消息'].join(' · '):
 (P.holidayDays?'节假日':'周末')+'共发来 '+n(P.restMessages)+' 条消息';
if(P.restDays)add('rest','休假岛','休息日，我们也见了',
 writtenFigure(P.restDays,'天')+
 (restMix?`<div class="caption">${restMix}</div>`:'')+
 restMoment(P.restPeak), act('comic0','船长，能多放几天假吗？'+right));

if(P.total>1)add('peak','瞭望台',P.peakCount===1?'来一次，发一条。':P.peakDay===P.burstStart?.slice(0,10)?'这一天，消息最多。':'哪段时间发得最密？',
 hero(P.peakCount,'条')+(P.burstCount>1?
 `<div class="moment">${esc(P.burstStart)}–${esc(P.burstEnd)}</div>`+
 p(`${P.burstEnd==='24:00'?'这段时间':'这半小时里'}，你发来了 <b>${n(P.burstCount)} 条消息</b>。`):
 p(P.peakCount>1?'那天的消息，都是隔了一会儿才发来的。':'今年，每个见面的日子都有一条来信。')));

const milestone=P.milestone>1;
if(milestone||P.companySize||P.grandTotal){
 const when=(milestone||P.others)&&P.moment?`<div class="moment">${esc(P.moment)}${P.momentPort?' · '+esc(P.momentPort):''}</div>`:'';
 const what=milestone?'第 '+n(P.milestone)+' 条消息':'今年第一条消息';
 if(P.others)add('people','共同记忆','你的'+what,
  when+'<div class="sync">这一分钟，还有</div>'+writtenFigure(P.others,'位同事')+p('给 PRISM 发了消息。'));
 else if(milestone)add('people','共同记忆','你的第 '+n(P.milestone)+' 条消息',
  when+(P.companySize?p(`这一年，公司有 <b>${n(P.companySize)} 人</b>用过 PRISM。`):p('这一刻，记进航海日志。')));
 else add('people','共同记忆','一起登船的有',
  writtenFigure(P.companySize||P.grandTotal,'人')+p(P.companySize?'我们都给 PRISM 发过消息。':'这是历年来登船的总人数。'));
}
function rankings(){
 const records=P.records;
 if(!records?.length)return '';
 const headings=['项目','你','公司最高','还差','超过用户'];
 const ties=records.map((r,i)=>r.tiedFirst>1?['消息总数','使用天数','连续周数','单日最多'][i]+'有 '+n(r.tiedFirst)+' 人并列第一':'').filter(Boolean);
 const highlights=records.map((r,i)=>{
  const u=['条','天','周','条'][i];
  return `<tr><th scope="row">${['消息总数','使用天数','连续周数','单日最多'][i]}</th><td>${n(r.value)}${u}</td><td>${n(r.max)}${u}</td><td>${r.gap?n(r.gap)+u:'持平'}</td><td>${r.percent!=null?r.percent.toFixed(1)+'%':'—'}</td></tr>`
 }).join('');
 return `<table><thead><tr>${headings.map(t=>'<th>'+t+'</th>').join('')}</tr></thead><tbody>${highlights}</tbody></table>`+
 `<small class="scope">${n(P.companySize)} 人参与比较${ties.length?' · '+ties.join('，'):''}</small>`
}
const record=P.records?.[2];
function race(r){
 const pct=Math.max(0,Math.min(100,r.value/Math.max(r.max,1)*100));
 return `<div class="course" style="--sail:${pct}%">
  <div class="lanes" aria-hidden="true"><i></i><span>${svg('sail')}</span></div>
  <div class="ends"><span>你 <b>${n(r.value)} 周</b></span><span>公司最高 <b>${n(r.max)} 周</b></span></div>
 </div>`
}
if(P.days>1||record)add('record',record?'连续使用周数':'我的纪录',record?(record.gap?'追平公司纪录，还差':record.tiedFirst>1?'你和同事并列第一。':'你保持着公司纪录。'):'最长连续使用',
 writtenFigure(record?.gap||P.weeks,'周')+
 (record?race(record)+(record.percent>0&&record.gap?p('超过了 <b>'+n(Number(record.percent.toFixed(1)))+'%</b> 的 PRISM 活跃用户。'):''):p(weekRange)));
const topics=W.topics||[],terms=W.terms||[];
if(topics.length||terms.length){
 const t=terms[0],q=topics[0];
 const line=W.topicChange||W.oneLine;
 add('topics','航海手稿',t?'你反复提起的词':'你常让我帮忙的事',
 hero((t||q)[0])+(line?p(esc(line)):'')+
 (topics.length&&t?'<small class="scope">网页 Chat · 常聊的话题</small>'+bars(topics.slice(0,3),'条'):
 t?bars(terms.slice(1,4),'天'):bars(topics.slice(1,4),'条')));
}
const phrase=W.phrase;
add('words','漂流瓶',phrase?'这句话，我记住了。':'轮到你给我提意见了。',
 phrase?hero(phrase[0])+p('网页 Chat 里，有 <b>'+n(phrase[1])+' 条消息</b>都这么说。'):hero('我听着呢！')+p('有些话，我一开口你就知道下一句了。'),
 act('vote','你最想让我戒掉哪句话？'+right,'textLink'));
if(W.characters||W.annualChar){
 const c=W.annualChar,partial=W.coverage<P.chat;
 const total=W.characters?(partial?'这':'你写下的')+' '+n(W.characters)+' 个字里，':'';
 add('writing','船长书桌',c?(partial?'这些消息里的常用字':'你的年度用字'):'你一共写下',
 (c?hero(c[0])+`<div class="penline">${total?total+'<br>':''}这个字出现了 <b>${n(c[1])} 次</b>。</div>`:hero(W.characters,'个字'))+
 (W.starter?`<div class="opening">有 ${n(W.starter[1])} 条消息以「${esc(W.starter[0])}」开头。</div>`:''));
}
const pleas=['工作强度太大了，希望多休几天假。','公司内 AI 太蠢了。希望合理引入 ChatGPT、cl**de。','Token 根本不够用，强烈要求取消额度限制！'];
add('voice','用户心声','船长，我有话想说。','',
 pleas.map((q,i)=>act('comic'+i,`<div class="thumb"><img draggable="false" alt="" src="${art.covers[i]}"></div><strong>${['想多休几天','想换个模型','想要无限额度'][i]} ${right}</strong><span>${q}</span>`,'plea')).join(''));
const letter=W.letter||`这一年，有 ${P.days} 天，我在日志上记下了你的来信。\\n\\n谢谢你愿意把问题交给我。明年，愿你有更多时间，做一件自己喜欢的事。`;
add('letter','船长来信','写给你，',`<div class="letter">${esc(letter).replaceAll('\\n','\n').replace(/\n+/g,'<br>')}</div><div class="sign">PRISM 船长</div>`);
add('medal','年度勋章','船长把这枚勋章送给你。',hero('远航家')+p(`${n(P.total)} 条消息，${n(P.days)} 天相伴。<br>明年第一句，还是你先说吧。`)+period,
 act('save','保存年度海报 '+right,'pick')+act('leave','下班 '+right,'textLink'));
const byId=id=>pages.find(x=>x.id===id);
