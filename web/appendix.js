'use strict';
// Only the existing, already scoped personal summary is available to the appendix.
function ledgerContent(activeId) {
  const sections = [];
  const has = x => x !== undefined && x !== null && x !== '' && x !== false;
  const count = (x,unit='条') => Number.isFinite(x) ? x.toLocaleString('en-US')+' '+unit : '';
  const days = x => count(x,'天'), people = x => count(x,'人');
  const join = (...parts) => parts.filter(has).join(' · ');
  const span = (x,y) => x && y && x !== y ? x+' — '+y : x;
  const pair = (a,unit) => a ? join(a[0],count(a[1],unit)) : '';
  function block(key,title,body) {
    if (body) sections.push({key,title,body});
  }
  // Render only text, including for labels supplied by the text scan.
  function lines(items) {
    const content = items.filter(row=>row && has(row[1])).map(([key,value])=>
      '<div><dt>'+esc(key)+'</dt><dd>'+esc(value)+'</dd></div>').join('');
    return content ? '<dl>'+content+'</dl>' : '';
  }
  function subhead(label) { return '<h3>'+esc(label)+'</h3>'; }
  function ticks(label,values,labels) {
    if (!values?.length) return '';
    const max=Math.max(...values,1);
    return subhead(label)+'<div class="ledger-ticks" style="--cols:'+Math.min(values.length,values.length===7?7:6)+'">'+
      values.map((value,i)=>'<span'+(value===max?' class="most"':'')+'>'+esc(labels[i])+'<b>'+n(value)+'</b></span>').join('')+'</div>';
  }
  const firsts = lines([
    P.first && ['初次见面',join(P.first,P.firstPort)],
    ...firstVisits.map(({label,time})=>[label+firstScope,time||'暂无记录']),
    earlyMeet && ['相识至今',join(days(P.met),span(P.first.slice(0,10),P.end))],
    P.yearFirst && ['今年第一条',join(P.yearFirst,P.yearPort)],
    P.first100>0 && ['最初 100 条用时',days(P.first100)],
    P.last100>0 && ['最近 100 条用时',days(P.last100)]
  ]);
  block('first','初次使用',firsts);
  block('ports','三端消息',lines([
    ['全年合计',join(days(P.days),count(P.total))],
    ['网页端',count(P.web)], ['飞书端',count(P.lark)], ['桌面端',count(P.desktop)],
    samePeriod && ['网页端同期','去年 '+count(P.previousWeb)+' → 今年 '+count(P.web)]
  ]));
  const monthStart=Number(P.start.slice(5,7)),monthEnd=Number(P.end.slice(5,7));
  block('habit','月度与连续使用',lines([
    ['有消息的月份',count(P.months,'个月')],
    ['连续使用最久',join(count(P.weeks,'周'),span(P.weekStart,P.weekEnd))],
    ['消息最多的月份',join(P.month+' 月',count(P.monthCount))],
    ['消息最多的一周',join(count(P.peakWeekCount),span(P.peakWeekStart,P.peakWeekEnd))],
    ['一天至少 10 条',days(P.daysTen)]
  ])+ticks('每月消息数（条）',P.monthCounts.slice(monthStart-1,monthEnd),
           P.monthCounts.slice(monthStart-1,monthEnd).map((_,i)=>(monthStart+i)+' 月')));
  block('compass','每周与时段分布',lines([
    P.peakHour && ['最常来的时段',join(hourBand(P.peakHour),days(P.peakHourDays))],
    ['09:00 前发过消息',days(P.beforeNine)], ['上下午都发过消息',days(P.twice)]
  ])+ticks('按星期统计使用天数',P.weekdays,Array.from('一二三四五六日').map(d=>'周'+d))+
     ticks('每四小时消息数（条）',P.bandCounts,['00–04','04–08','08–12','12–16','16–20','20–24']));
  block('clock','早晚与常用时刻',lines([
    ['全年最早',P.early], ['全年最晚',P.late], ['每天首条平均时间',P.avgFirst],
    ['每天末条平均时间',P.avgLast], P.sameDays>1 && ['最常出现的时刻',join(P.sameTime,days(P.sameDays))]
  ]));
  function peak(label,b) {
    if (!b) return '';
    const h=Math.floor(b.minutes/60),m=b.minutes%60;
    const duration=[h?count(h,'小时'):'',m?count(m,'分钟'):''].filter(Boolean).join(' ');
    return subhead(label)+lines([
      [join(b.date,b.kind),count(b.count)],
      [b.count===1?'发送时间':'首末消息',b.count===1?b.first:!b.minutes?b.first+' 同一分钟':join(b.first+'–'+b.last,'相隔 '+duration)]
    ]);
  }
  if (P.restDays||P.weekends) {
    const same=P.restPeak && P.holidayPeak?.date===P.restPeak.date;
    block('rest','休假岛',lines([
      ['休息日合计',join(days(P.restDays),count(P.restMessages))],
      ['普通周末',join(days(P.weekendDays),count(P.weekendMessages))],
      ['节假日',join(days(P.holidayDays),count(P.holidayMessages))],
      ['有消息的自然周末',count(P.weekends,'个')],
      ['有消息的节假日',P.holidayNames?.join('、')]
    ])+peak(same?'休息日和节假日中消息最多的一天':'休息日中消息最多的一天',P.restPeak)+
       (same?'':peak('节假日中消息最多的一天',P.holidayPeak)));
  }
  block('peak','单日消息与密集时段',lines([
    P.peakDay && ['单日最多',join(P.peakDay,count(P.peakCount))],
    P.burstStart && P.burstEnd && ['消息最密集的时段',P.burstStart+'–'+P.burstEnd],
    ['该时段消息',count(P.burstCount)]
  ]));
  block('people','公司共同记忆',lines([
    P.moment && (milestone||nearby) && [milestone?'第 '+count(P.milestone)+'消息':'今年第一条消息',join(P.moment,P.momentPort)],
    nearby && ['这一时刻','另有 '+people(P.others)+' 发消息'],
    ['同期发过消息',people(P.companySize)],
    P.busiestDay && ['发消息人数最多的一天',join(P.busiestDay,people(P.busiestPeople))],
    P.busiestHour && ['发消息人数最多的一小时',join(hourBand(P.busiestHour),people(P.busiestHourPeople))],
    ['累计登船',people(P.grandTotal)], ['更早登船',people(P.earlier)], ['同日登船（含你）',people(P.sameDay)],
    ['更晚登船',join(people(P.joinedAfter),has(P.earlyPercent)?P.earlyPercent+'%':'')]
  ]));
  if (records.length) block('record','公司纪录',rankings());
  const sources=P.textTotal==null?'':'可分析的正文来源为网页 Chat、网页 Coworks Pi 和飞书 Pi（含群聊），暂不含桌面端。';
  const coverage=partialText?'已分析'+textScope+' '+n(W.coverage)+' / '+n(textTotal)+' 条消息。':'';
  const scope=sources||coverage?'<small>'+coverage+sources+'</small>':'';
  const terms=items=>items?.length?items:[];
  const topics=(terms(W.topics).length?subhead(topicLabel)+lines(W.topics.map(([k,v])=>[k,count(v)])):'')+
    (terms(W.terms).length?subhead('关键词')+lines(W.terms.map(([k,v])=>[k,days(v)])):'')+
    lines([W.topicChange && ['话题变化',W.topicChange],W.together && ['同一条消息提及',join(W.together[0]+' 和 '+W.together[1],count(W.together[2]))],
      ['跨月关键词',pair(W.months,'个月')]]);
  if (topics) block('topics','话题与关键词 · '+textScope,scope+topics);
  const sayings=lines(allPhrases.map((entry,i)=>[i?'口头禅':phraseLabel,pair(entry)]));
  const writing=lines([
    ...commonItems.map(entry=>[commonLabel,pair(entry,commonUnit)]), [partialText?'样本输入':'累计输入',count(W.characters,'字')],
    ['最长提问',count(W.longest,'字')], ['常用开场',pair(W.starter)], ['常用动词',W.verbs?.join('、')],
    ['指定回复格式',pair(W.format)], ['少于 5 字',count(W.short)], ['超过 500 字',count(W.long)],
    ['英文短消息',count(W.english)], ['带礼貌用语',count(W.polite)], ['单独道谢',count(W.thanks)],
    ['请我精简',count(W.shorter)], ['请我展开',count(W.detail)]
  ]);
  if (sayings||writing) block('words',(sayings?'口头禅与书写习惯':'书写习惯')+' · '+textScope,
    scope+sayings+(sayings&&writing?subhead('书写习惯'):'')+writing);
  if(sharedKinds.length){
    const categories=sharedKinds.map(([kind,title])=>
      subhead(title)+lines(shared[kind].map(([label,total])=>[label,people(total)])));
    block('company','公司词云 · '+textScope,
      '<small>'+sources+'汇总了 '+people(shared.people)+' 的可分析消息。话题按人数统计，口头禅合并相近说法，每人每组只计一次。</small>'+categories.join(''));
  }
  const current = ({writing:'words',letter:'words',medal:'record'})[activeId]||activeId;
  const first = sections.find(s=>s.key===current)||sections[0];
  // Start with the current chapter in view without changing dialog focus or scrolling the page.
  const ordered = first ? [first,...sections.filter(s=>s!==first)] : [];
  return '<div class="ledger-range">'+esc(span(P.start,P.end))+(P.demo?'　模拟数据':'')+'</div>'+
    ordered.map(s=>'<details data-chapter="'+s.key+'"'+(s===first?' open':'')+'><summary>'+esc(s.title)+
      '</summary><div class="ledger-data">'+s.body+'</div></details>').join('');
}
