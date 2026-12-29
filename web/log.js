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
// Each month occupies one column. Resolve week boundaries within that column,
// including partial weeks that straddle the start or end of the report.
function calendarX(date, length, inclusiveEnd=false){
 const [year,month,day]=date.split('.').map(Number);
 const days=new Date(Date.UTC(year,month,0)).getUTCDate();
 const index=12*(year-Number(P.start.slice(0,4)))+month-1;
 return 100*Math.min(1,Math.max(0,(index+(day-1+Number(inclusiveEnd))/days)/length));
}
function route(months){
 const max=Math.max(1,...months), x=i=>100*(i+.5)/months.length, y=v=>10+v/max*64;
 const a=calendarX(P.weekStart,months.length), b=calendarX(P.weekEnd,months.length,true);
 // Monthly counts stay on the line. The pin above it reads dates only, never the monthly y-axis.
 let peak='',pin=0;
 if(P.peakWeekCount && P.peakWeekStart && P.peakWeekEnd){
  const l=calendarX(P.peakWeekStart,months.length), r=calendarX(P.peakWeekEnd,months.length,true);
  pin=(l+r)/2;
  peak=`<aside class="peak-pin" style="--week:${r-l}%">
    <span>消息最多的一周 <strong>${n(P.peakWeekCount)} 条</strong>
    <time>${esc(P.peakWeekStart)} — ${esc(P.peakWeekEnd)}</time></span>
    <i aria-hidden="true"></i></aside>`;
 }
 const path='M'+Math.min(a,x(0))+','+(100-y(months[0]))+
  months.map((v,i)=>' L'+x(i)+','+(100-y(v))).join(' ')+' H'+Math.max(b,x(months.length-1));
 const digits=n(max).length;
 return `<div class="year-plot" style="--pin:${pin}%;--from:${a}%;--range:${b-a}%;--digits:${digits}">
 <div class="plot-heading">每月消息数<span>（条）</span></div>
 ${peak}
 <div class="sticks route">
 <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
  <defs>
   <linearGradient id="wake" x1="0" y1="0" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".21"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient>
   <clipPath id="weeks-on-line"><rect x="${a}" width="${b-a}" height="100"/></clipPath>
  </defs>
  <path d="${path} V100 H${Math.min(a,x(0))} Z" fill="url(#wake)"/>
  <path class="stroke" d="${path}" pathLength="1" fill="none" stroke="currentColor" stroke-width="2" vector-effect="non-scaling-stroke"/>
  <path class="stroke consecutive" d="${path}" pathLength="1" fill="none" stroke="var(--red)" stroke-width="3" vector-effect="non-scaling-stroke" clip-path="url(#weeks-on-line)"/>
 </svg>
 ${months.map((v,i)=>`<div style="--h:${y(v)}%;--lag:${x(i)*7}ms" class="${v===max?'top ':''}${x(i)>=a&&x(i)<b?'during':''}"><b>${n(v)}</b><small>${i+1}</small></div>`).join('')}
 </div></div>`
}
function rhythmBars(counts,names,byHour=false){
 const high=Math.max(1,...counts);
 const cls=byHour?'dial-series':'sticks';
 return `<div class="rhythm-bars ${cls}${n(high).length>2?' many-digits':''}" style="--digits:${n(high).length}">${counts.map((v,i)=>
  `<div class="${v===high?'top':''}"><b>${n(v)}</b><i style="height:${v/high*72}%"></i><small>${names[i]}</small></div>`
 ).join('')}</div>`;
}
function hourBars(){
 const hourly=P.hourCounts?.length===24;
 const counts=hourly?P.hourCounts:P.bandCounts;
 if(!counts?.length)return '';
 const max=Math.max(...counts), step=24/counts.length;
 const names=counts.map((_,i)=>pad(i*step));
 const peaks=names.filter((_,i)=>counts[i]===max);
 const highlight=peaks.length===1?peaks[0]+':00–'+pad(Number(peaks[0])+step)+':00':peaks.length+' 个时段并列';
 return `<div class="rhythm-section hours-plot" data-slices="${counts.length}">
  <div class="plot-heading">${hourly?'每小时':'每 4 小时'}消息数<span>（条）</span><strong>${highlight} · ${n(max)} 条</strong></div>
  ${rhythmBars(counts,names,true)}</div>`;
}
function bars(a,suffix){
 let max=Math.max(1,...a.map(r=>r[1]));
 if(!a.length)return '';
 return `<div class="bars">${a.map(([k,x])=>`<div><span>${esc(k)}</span><i><u style="width:${x/max*100}%"></u></i><b>${n(x)} ${suffix}</b></div>`).join('')}</div>`
}
const pages=[{id:'cover',label:'封面'}], add=(id,label,title,body,actions='')=>pages.push({id,label,title,body,actions});
const earlyMeet=!!(P.met&&P.first);
const entrances=[
 ['web','网页端','打开网页端','https://biv.uaes.com'],
 ['desktop','桌面端','下载桌面端','https://biv.uaes.com/customized_service/ai_platform/api/v1/prism-desktop/download/latest'],
 ['lark','飞书端','打开飞书端','https://applink.feishu.cn/client/bot/open?appId=cli_aac9ae68e538dbea']
];
const firstScope=P.first?'首次使用':'统计期内首次使用';
const firstVisits=entrances.filter(([key])=>P.firstByPort?.[key]!==undefined).map(([key,label,action,url])=>{
 const time=P.firstByPort?.[key];
 return {label,time,action,url,year:time===P.yearFirst&&label===P.yearPort}
});
function visitTimeline(){
 const events=firstVisits.filter(v=>v.time).map(v=>({
  time:v.time, label:v.label+(v.year?' · 今年首条':'初见'), port:v.label
 }));
 if(earlyMeet&&!events.some(v=>v.time===P.first&&v.port===P.firstPort))
  events.push({time:P.first,label:P.firstPort+(P.first===P.yearFirst?' · 今年首条':'初见'),port:P.firstPort});
 if(!events.some(v=>v.time===P.yearFirst&&v.port===P.yearPort))
  events.push({time:P.yearFirst,label:'今年首条 · '+P.yearPort,port:P.yearPort});
 events.sort((a,b)=>a.time.localeCompare(b.time));
 const path=events.map(({time,label})=>`<li><time>${esc(time)}</time><span>${esc(label)}</span></li>`).join('');
 const links=firstVisits.filter(v=>!v.time).map(({action,url})=>
  `<a target="_blank" rel="noopener noreferrer" href="${url}">${action} ↗</a>`).join('');
 return `<div class="visits"><ol>${path}</ol>${links?'<div class="unvisited">'+links+'</div>':''}</div>`;
}
const brief=(...items)=>items.filter(Boolean).map(t=>'<div class="brief">'+t+'</div>').join('');
const meetingTitle=earlyMeet?
 `<button class="boarding-pass" type="button" aria-pressed="false" title="放大工牌">
    <img alt="" draggable="false" src="${art.passcard}">
    <span class="time-together">
      <span>我们已经认识了</span>
      <span class="days-onboard"><strong>${n(P.met)}</strong> 天</span>
      <span class="pass-period">${esc(P.first.slice(0,10))} — ${esc(P.end)}</span>
    </span>
  </button>`:'统计期内的第一次见面';
add('first','登船那天',meetingTitle,visitTimeline());
const samePeriod=P.previousWeb!=null&&P.previousWeb+P.web>0;
add('ports','三个入口',`这一年，有 <b>${n(P.days)} 天</b><br>你捎来了消息`,
 hero(P.total,'条消息')+bars([['网页端',P.web],['飞书端',P.lark],['桌面端',P.desktop]],'条')+
 (samePeriod?rows([['网页端同期','去年 '+n(P.previousWeb)+' 条 → 今年 '+n(P.web)+' 条']]):'')+
 brief(P.first100&&P.last100&&`最初 100 条 <b>${n(P.first100)} 天</b>　最近 100 条 <b>${n(P.last100)} 天</b>`));
const months=P.monthCounts.slice(0,Number(P.end.slice(5,7)));
const weekRange=P.weekStart+' — '+P.weekEnd;
if(P.months>1||P.days>1)add('habit','全年航线',P.weeks>1?'连续 <em>'+n(P.weeks)+' 周</em>，每周都见':'这一周，我们见过面',
 hero(P.weeks,'周')+'<div class="streak-key">'+esc(weekRange)+'</div>'+route(months));
const maxDays=Math.max(...P.weekdays);
const weekdaysMost=wk.filter((_,i)=>P.weekdays[i]===maxDays).map(day=>'周'+day);
const dayNames=weekdaysMost.length===7?'一周七天':weekdaysMost.join('、');
const hourBand=t=>t+'–'+pad(Number(t.slice(-5,-3))+1)+':00';
if(P.days>1)add('compass','航海罗盘','发消息的时间分布',
 (weekdaysMost.length>1?hero(maxDays,'天'):hero(dayNames))+
 `<div class="rhythm-section chart"><div class="plot-heading">使用天数
 <strong>${weekdaysMost.length>1?dayNames+'并列最多，各 '+n(maxDays)+' 天':n(maxDays)+' 个'+dayNames}</strong></div>
 ${rhythmBars(P.weekdays,wk.map(day=>'周'+day))}</div>`+
 hourBars()+
 (P.peakHourDays>1?`<div class="frequent-time">有 <b>${n(P.peakHourDays)} 天</b>，你在 <b>${esc(hourBand(P.peakHour))}</b> 发过消息</div>`:'')+
 mini([['09:00 前',P.beforeNine],['上下午都来',P.twice],['至少发 10 条',P.daysTen]].filter(([,d])=>d).map(([label,d])=>[label,d+' 天'])));
// The two records can both fall in daylight, or both after dark.
function darkAt(value){
 const hour=Number(value?.slice(-5,-3));
 return hour>=19||hour<6
}
function clockMoments(){
 function moment(key,label,avgLabel,average){
  const value=P[key],night=darkAt(value);
  const icon=night?'<path d="M21 14a9.4 9.4 0 1 1-11-11A8.5 8.5 0 0 0 21 14Z"/><path d="M17 3v5m-2.5-2.5h5"/>':
   '<circle cx="12" cy="12" r="5"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2.2 2.2m11.6 11.6L20 20M4 20l2.2-2.2M17.8 6.2 20 4"/>';
  return `<div><button type="button" data-clock-choice="${key}" aria-pressed="${key==='late'}">
   <span><svg viewBox="0 0 24 24" aria-hidden="true">${icon}</svg>${label}</span>
   <b>${esc(value.slice(-5))}</b><time>${esc(value.slice(0,10))}</time>
   </button>${val(average)?`<div class="daily-time">${avgLabel}<b>${esc(average)}</b></div>`:''}</div>`
 }
 return '<div class="clock-moments" role="group" aria-label="切换工位时刻">'+
  moment('early','最早一条','平均每天第一条',P.avgFirst)+
  moment('late','最晚一条','平均每天最后一条',P.avgLast)+'</div>'
}
if(P.total>1)add('clock','消息时刻','这一年，最早和最晚',
 hero(P.late.slice(-5))+clockMoments()+
 brief(P.sameDays>1&&'有 '+n(P.sameDays)+' 天，你都在 <b>'+esc(P.sameTime)+'</b> 发来消息。'));

// The illustrated pages carry one main fact. The directory keeps the underlying counts.
function writtenFigure(value,unit){
 const size=String(n(value)).length;
 return `<div class="written${size>=5?' wide':''}">${hero(value,unit)}<svg aria-hidden="true" viewBox="0 0 198 22" preserveAspectRatio="none"><path d="M3 14C49 3 82 6 118 10S169 18 194 5" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" fill="none"/><path d="M10 19 Q58 9 87 12" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg></div>`
}
function elapsed(minutes){
 const h=Math.floor(minutes/60),m=minutes%60;
 return [h?h+' 小时':'',m?m+' 分钟':''].filter(Boolean).join(' ');
}
function restHighlight(b,label){
 const time=b.minutes?esc(b.first)+'–'+esc(b.last):esc(b.first);
 const span=b.count===1?'只发了一条':b.minutes?'相隔 '+elapsed(b.minutes):'都在同一分钟';
 return `<section class="day-note">
   <h2>${label}</h2>
   <div class="day-count">${n(b.count)} <small>条</small></div>
   <div>${esc(b.date)}${b.kind&&b.kind!=='普通周末'?' · '+esc(b.kind):''}</div>
   <div>${time}</div><div>${span}</div>
 </section>`;
}
function daysOff(){
 const periods=[['周末',P.weekendDays,P.weekendMessages],['节假日',P.holidayDays,P.holidayMessages]];
 const active=periods.filter(([,days])=>days);
 const breakdown=active.length===1?'<span>都在'+(P.holidayDays?'节假日':'周末')+'</span>':active.map(([label,days,total])=>
   `<span>${label}</span><b>${n(days)} 天</b><b>${n(total)} 条</b>`).join('');
 const holidays=[...new Set(P.holidayNames||[])].map(name=>'<span>'+esc(name)+'</span>');
 const peak=P.restPeak, holiday=P.holidayPeak;
 if(peak&&P.restDays===1){
  const time=peak.minutes?esc(peak.first)+'–'+esc(peak.last):esc(peak.first);
  return '<div class="island-total">'+writtenFigure(P.restDays,'天')+
   '<div class="only-date"><b'+(P.holidayDays?' class="holiday-stamp"':'')+'>'+esc(peak.kind)+'</b><div>'+esc(peak.date)+'</div><div>'+time+'</div></div></div>'+
   (peak.minutes?brief('首尾相隔 '+elapsed(peak.minutes)):peak.count>1?brief('消息都发在同一分钟。'):'');
 }
 const highlights=[];
 const same=holiday&&holiday.date===peak?.date&&P.weekendDays;
 if(peak)highlights.push(restHighlight(peak,same?'休息日、节假日同一天最多':'消息最多的休息日'));
 if(holiday&&holiday.date!==peak?.date)highlights.push(restHighlight(holiday,P.holidayDays===1?'节假日的消息':'消息最多的节假日'));
 return `<div class="island-total${P.restDays>=100?' three-digit':''}">${writtenFigure(P.restDays,'天')}
   <div class="island-split">${breakdown}</div></div>`+
  (holidays.length?'<div class="holidays" aria-label="发过消息的假期">'+holidays.join('')+'</div>':'')+
  (highlights.length?'<div class="day-notes">'+highlights.join('')+'</div>':'');
}
if(P.restDays)add('rest','休假岛',`休息日里的 ${n(P.restMessages)} 条消息`,daysOff(),
 act('comic0','船长，能多放几天假吗？'+right));

// Only compare counts from the same calendar day. Icons represent counts, not a time series.
function envelopeShare(part,total){
 const percent=Math.round(100*part/total);
 const label=part===total?'当天的全部消息':percent===100?'超过当天的 99%':percent===0?'不到当天的 1%':'占当天的 '+percent+'%';
 const envelopes=total<=48?`<div aria-hidden="true" class="envelopes" style="--cols:${Math.ceil(total/Math.ceil(total/12))}">${
  Array.from({length:total},(_,i)=>`<svg class="${i<part?'burst':''}" viewBox="0 0 24 17"><rect x="1" y="1" width="22" height="15" rx="2" fill="currentColor"/><path d="M2 2.5 12 10 22 2.5" fill="none" stroke="#fff6e6" stroke-width="1.6"/></svg>`).join('')
 }</div>`:`<div class="mail-bar" aria-hidden="true"><i style="width:${100*part/total}%"></i></div>`;
 return `<div class="share-label">${label}</div>${envelopes}`;
}
function peakStory(){
 const day=P.burstStart?.slice(0,10);
 const dense=P.burstCount>1&&day&&P.burstEnd;
 const related=dense&&day===P.peakDay&&P.burstCount<=P.peakCount;
 const main=dense?`<time>${esc(P.burstStart)}–${esc(P.burstEnd)}</time>
  <div class="mail-count"><strong>${n(P.burstCount)}</strong> 条消息${related?envelopeShare(P.burstCount,P.peakCount):''}</div>`:'';
 const mean=P.total/P.days;
 const ratio=Number((P.peakCount/mean).toFixed(1));
 const facts=[
  P.days>1&&['使用日平均消息数',Number(mean.toFixed(1)),'条'],
  P.days>1&&ratio>1&&['最多那天是日均的',ratio,'倍']
 ].filter(Boolean);
 const comparison=facts.map(([key,value,unit])=>`<div><span>${key}</span><b>${n(value)}</b> ${unit}</div>`).join('');
 const fallback=P.peakCount===1?`今年用了 ${n(P.days)} 天，每天各一条。`:'每半小时里，你最多发来一条消息。';
 return hero(P.peakCount,'条')+`<div class="mail">${main||p(fallback)}${comparison&&P.peakCount>1?'<div class="mail-facts">'+comparison+'</div>':''}</div>`;
}
if(P.total>1)add('peak','瞭望台',P.burstCount>1?(P.burstEnd==='24:00'?'消息最密集的时段':'消息最密的半小时'):'消息最多的一天',peakStory());

const milestone=P.milestone>1;
const nearby=P.windowSeconds===600&&P.others>0;
function companyMoments(){
 const peak=(label,count,date)=>`<section><h2>${label}</h2><b>${n(count)} <small>人</small></b><time>${esc(date)}</time></section>`;
 const day=P.busiestDay, hour=P.busiestHour;
 const sameDay=hour&&day===hour.slice(0,10);
 const peaks=[
  day&&peak('最热闹的一天',P.busiestPeople,day),
  hour&&peak('最热闹的一小时',P.busiestHourPeople,hourBand(sameDay?hour.slice(-5):hour))
 ].filter(Boolean).join('');
 const later=P.joinedAfter>0?`<div class="later">在你之后，又有 <b>${n(P.joinedAfter)} 人</b> 第一次使用 PRISM。</div>`:'';
 return (peaks?`<div class="crew-peaks">${peaks}</div>`:'')+later;
}
function companyFigure(number,unit,caption){
 return `<div class="crew-total">${writtenFigure(number,'')}<div><strong>${unit}</strong><span>${caption}</span></div></div>`;
}
if(milestone||nearby||P.companySize||P.grandTotal||P.busiestPeople){
 const marker=milestone||nearby;
 const title=milestone?'你的第 '+n(P.milestone)+' 条消息':nearby?'今年第一条消息':'这一年，我们一起登船';
 const when=marker&&P.moment?`<div class="moment">${esc(P.moment)}${P.momentPort?' · '+esc(P.momentPort):''}</div>`:'';
 // A suppressed window is not a zero count. Use a clearly labelled total instead.
 const highlight=nearby?companyFigure(P.others,'位同事','这一时刻也发来了消息。'):
  P.companySize?companyFigure(P.companySize,'人','今年用过 PRISM。'):
  P.grandTotal?companyFigure(P.grandTotal,'人','历年来用过 PRISM。'):
  companyFigure(P.days,'天','今年有你的来信。');
 add('people','共同记忆',title,when+highlight+companyMoments());
}
const measures=['消息总数','使用天数','连续使用周数','单日最多消息'];
const units=['条','天','周','条'];
const records=P.records?.length?P.records:(P.maxima||[]).map((max,i)=>{
 const value=[P.total,P.days,P.weeks,P.peakCount][i];
 return {max,value,gap:max-value};
});
function recordNote(){
 const size=P.companySize||records[0]?.participants;
 const ties=records.map((r,i)=>r.tiedFirst>1?measures[i]+'有 '+n(r.tiedFirst)+' 人并列第一':'');
 return `<small class="scope">${[size&&n(size)+' 人参与比较',...ties].filter(Boolean).join(' · ')}</small>`;
}
function recordGap(r,unit){
 return r.gap?n(r.gap)+' '+unit:r.tiedFirst>1?'并列第一':'已达纪录';
}
// A boat marks the fraction of the company maximum. Percentiles use a different denominator.
function courses(){
 return '<div class="courses">'+records.map((r,i)=>{
  const unit=units[i],label=measures[i];
  const pct=Math.min(100,Math.max(0,100*r.value/Math.max(1,r.max)));
  const peers=r.percent==null?'':`<span>超过 ${r.percent.toFixed(1)}% 的用户</span>`;
  return `<section class="course" style="--sail:${pct}%">
   <div class="race-head"><h2>${label}</h2><strong>${r.gap?'还差 ':''}${recordGap(r,unit)}</strong></div>
   <div class="lanes" role="meter" aria-label="${label}" aria-valuenow="${r.value}" aria-valuemin="0" aria-valuemax="${r.max}" aria-valuetext="${n(r.value)} ${unit}，公司最高 ${n(r.max)} ${unit}">
    <i></i><span>${svg('sail')}</span>
   </div>
   <div class="ends"><span>你 <b>${n(r.value)} ${unit}</b></span>${peers}<span>最高 <b>${n(r.max)} ${unit}</b></span></div>
  </section>`;
 }).join('')+'</div>'+recordNote();
}
function rankings(){
 if(!records.length)return '';
 const relative=records.some(r=>r.percent!=null);
 const headings=['项目','你','公司最高','还差',...(relative?['超过用户']:[])];
 const highlights=records.map((r,i)=>{
  const u=units[i],percent=r.percent!=null?r.percent.toFixed(1)+'%':'—';
  return `<tr><th scope="row">${measures[i]}</th><td>${n(r.value)}${u}</td><td>${n(r.max)}${u}</td><td>${recordGap(r,u)}</td>${relative?'<td>'+percent+'</td>':''}</tr>`;
 }).join('');
 return `<table class="comparison"><thead><tr>${headings.map(t=>'<th>'+t+'</th>').join('')}</tr></thead><tbody>${highlights}</tbody></table>`+recordNote();
}
if(records.length)add('record','公司纪录','离公司纪录还差多少？',courses());
else if(P.days>1)add('record','我的纪录','最长连续使用',writtenFigure(P.weeks,'周')+p(weekRange));
// Only the foreground is condensed. The appendix keeps the original labels and counts.
// Profiles made before textTotal only covered web Chat, even when other ports had messages.
const textTotal=P.textTotal??P.chat, textScope=P.textTotal==null?'网页 Chat':'网页与飞书';
const partialText=W.coverage>0&&W.coverage<textTotal;
const topicLabel=partialText?'常聊话题':'年度话题', phraseLabel=partialText?'口头禅':'年度口头禅';
const foldLabel=s=>(s||'').trim().toLowerCase();
function languageItems(list,legacy,limit=3){
 const items=list??(legacy?[legacy]:[]),seen=new Set();
 return items.filter(([text])=>{
   const key=foldLabel(text);
   if(!key||seen.has(key))return false;
   seen.add(key);
   return true;
 }).slice(0,limit);
}
const allPhrases=languageItems(W.phrases,W.phrase,10);
const phrases=allPhrases.slice(0,3);
const phrase=phrases[0], expressions=phrases.map(([text])=>foldLabel(text));
const opener=W.starter&&!expressions.includes(foldLabel(W.starter[0]))?W.starter:null;
if(opener)expressions.push(foldLabel(opener[0]));
// Words count distinct messages. Older scans counted individual character occurrences.
const useWords=Array.isArray(W.annualWords);
const commonLabel=useWords?'常用词':'常用字', commonUnit=useWords?'条消息':'次';
const repeatedLabels=new Set(allPhrases.map(([text])=>foldLabel(text)));
if(opener)repeatedLabels.add(foldLabel(opener[0]));
const commonItems=useWords
 ?languageItems(W.annualWords).filter(([word])=>!repeatedLabels.has(foldLabel(word)))
 :languageItems(W.annualChars,W.annualChar);
const visibleItems=useWords?commonItems:commonItems.filter(([ch])=>!expressions.some(text=>text.includes(foldLabel(ch))));
const firstItem=visibleItems[0];
const topics=(W.topics||[]).slice(0,10);
const shownWords=new Set(expressions);
const terms=(W.terms||[]).slice(0,3).filter(([term])=>{
 const key=foldLabel(term);
 if(shownWords.has(key)||expressions.some(text=>text.includes(key))||topics.some(([topic])=>foldLabel(topic).includes(key)))return false;
 shownWords.add(key);
 return true;
});
if(topics.length||terms.length||W.topicChange){
 add('topics',topics.length||W.topicChange?topicLabel:'关键词',
   topics.length?(partialText?'这些消息里，常聊什么？':'这一年，我们常聊什么？'):'你常提到哪些词？','');
}
// Keep the reviewed order, including ties. A fallback opener or word is not a saying.
const sayingRank=place=>`<span class="saying-rank rank-${place}">TOP ${place}</span>`;
const writingData=!!(phrase||opener||firstItem||W.characters||W.longest||W.thanks);
function habits(){
 const numbers=[
  quote&&W.characters&&[partialText?'已分析字数':'累计输入',W.characters,'字'],
  (quote||W.characters)&&W.longest&&['最长一条',W.longest,'字'],
  (quote||W.characters||W.longest)&&W.thanks&&['单独道谢',W.thanks,'次']
 ].filter(Boolean);
 const more=phrases.slice(1);
 const long=more.some(([text])=>Array.from(text).length>7);
 const also=more.map(([text,count],i)=>`<div>${sayingRank(i+2)}<strong>「${esc(text)}」</strong><span class="phrase-count">${n(count)} 条消息</span></div>`).join('');
 const remaining=visibleItems.slice(phrase||opener?0:1);
 const commonClass=useWords?'common-words'+(remaining.some(([word])=>word.length>5)?' long':''):'common-chars';
 const common=remaining.map(([word,count])=>
   `<span><strong>${esc(word)}</strong> ${n(count)} ${commonUnit}</span>`).join('');
 const openerLine=phrase&&opener?`<div class="pen-notes"><span><b>${n(opener[1])} 条消息</b>以「${esc(opener[0])}」开头</span></div>`:'';
 const stats=numbers.map(([label,value,unit])=>`<div><dt>${label}</dt><dd>${n(value)} <small>${unit}</small></dd></div>`).join('');
 const details=!!(stats||common||openerLine);
 if(!also&&!details)return '';
 return `<section class="habits">
   ${also?`<div class="other-phrases${long?' long':''}">${also}</div>`:''}
   ${allPhrases.length>3?`<button type="button" class="more-sayings" data-explore="ledger">查看前 ${allPhrases.length} 句${right}</button>`:''}
   ${details?`<h2>书写习惯${common&&(phrase||opener)?' · '+commonLabel:''}</h2>`:''}
   ${common?`<div class="${commonClass}" aria-label="${commonLabel}">${common}</div>`:''}
   ${stats?'<dl>'+stats+'</dl>':''}${openerLine}
  </section>`;
}
const wordLabel=phrase?phraseLabel:opener?'常用开场':firstItem?commonLabel:'书写习惯';
const quote=phrase||opener||firstItem;
const countOnly=W.characters?['你在这些消息里写了',n(W.characters)+' 字']:
 W.longest?['最长的那条消息，写了',n(W.longest)+' 字']:['你单独说「谢谢」的次数',n(W.thanks)+' 次'];
const wordTitle=quote?wordLabel:countOnly[0];
// The first reviewed phrase stays attached to its own count, even when the
// editorial order differs from the frequency ranking.
const quoteFrequency=quote?n(quote[1])+' '+(phrase||opener?'条消息':commonUnit):'';
const featuredWords=quote?quote[0]:countOnly[1];
function speechLines(text){
 const chars=Array.from(text);
 if(chars.length<=8)return [text];
 const cut=Math.ceil(chars.length/2);
 return [chars.slice(0,cut).join(''),chars.slice(cut).join('')];
}
if(writingData)add('words',wordLabel,wordTitle,hero(featuredWords)+'<div class="quote-space" aria-hidden="true"></div>'+habits());
// The public cloud contains aggregate labels and unique-person counts only.
const shared=P.companyLanguage;
const sharedKinds=Object.entries({topics:'年度话题',phrases:'年度口头禅'}).filter(([kind])=>shared?.[kind]?.length);
if(sharedKinds.length){
 add('company','海上邮局','<em>'+n(shared.people)+'</em> 人的漂流瓶','');
}
const pleas=[
 ['holiday','想多休几天','工作强度太大了，希望多休几天假'],
 ['models','想用全球旗舰模型','O 社、A 社、G 社、X 社，<span class="model-request">能不能都合理引进来？</span>'],
 ['token','想要无限额度','Token 根本不够用，强烈要求取消额度限制！']
];
add('voice','用户年度心声','哪句说中了你？',annualVoice.summary(),annualVoice.options(pleas));
const letter=W.letter||W.oneLine||`这一年，有 ${P.days} 天，我在日志上记下了你的来信。\\n\\n谢谢你愿意把问题交给我。明年，愿你有更多时间，做一件自己喜欢的事。`;
add('letter','船长来信','写给你，',`<div class="letter">${esc(letter).replaceAll('\\n','\n').replace(/\n+/g,'<br>')}</div><div class="sign">PRISM 船长</div>`);
const keepsakes=[['使用天数',P.days,'天'],['发来消息',P.total,'条'],P.weeks>1&&['最长连续使用',P.weeks,'周']].filter(Boolean);
const logTotals=keepsakes.map(([label,value,unit])=>`<div><strong class="${value>=10000?'long':''}"><b>${n(value)}</b> ${unit}</strong><span>${label}</span></div>`).join('');
add('medal','年度留念',`给今年存个档<svg class="wake" viewBox="0 0 266 27" aria-hidden="true"><path d="M4 19Q57 3 125 12T243 8M24 24Q54 16 96 15"/></svg>`,
 `<div class="log-totals">${logTotals}</div>`+period,act('save','保存年度海报 '+right,'pick'));
const byId=id=>pages.find(x=>x.id===id);
