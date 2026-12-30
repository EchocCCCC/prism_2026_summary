'use strict';
// Only the expanded list of reviewed sayings belongs here.
function sayingDetails(){
 const items=allPhrases.map(([text,count],index)=>
   `<li><b>${pad(index+1)}</b><span>${esc(text)}</span><strong>${n(count)} 条消息</strong></li>`
 ).join('');
 const scope=partialText?' · 已分析 '+n(W.coverage)+' / '+n(textTotal)+' 条':'';
 return `<small>${textScope}${scope}</small><ol>${items}</ol>`;
}
