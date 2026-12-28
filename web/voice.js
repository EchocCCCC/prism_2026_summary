'use strict';
// Local HTML and demo reports must never send a request. The host can opt
// in only when serving a real report from the same origin as the service.
const annualVoice=(()=>{
 const demo=P.demo===true;
 const path=document.querySelector('meta[name="prism-voice-endpoint"]')?.content;
 function destination(){
   if(P.demo!==false||!isSecureContext||!/^https?:$/.test(location.protocol)||!path?.startsWith('/'))return;
   try{
     const url=new URL(path,location.origin);
     if(url.origin===location.origin&&url.pathname===path)return url.href;
   }catch{}
 }
 const endpoint=destination();
 const heart='<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 20.6 3.3 12C-2 6.5 5.4-1.8 12 5.7 18.6-1.8 26 6.5 20.7 12Z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>';
 const pen='<svg aria-hidden="true" viewBox="0 0 24 24"><path d="m4 16 12-12q1-1 2 0l2 2q1 1 0 2L8 20l-5 1zM14 6l4 4m-5 10h8" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>';
 function summary(){
   const count=P.rsiFeedbackCount;
   return Number.isSafeInteger(count)&&count>=0?
     '<div class="voice-rsi">RSI 自动收集了你的 <b>'+n(count)+'</b> 条反馈</div>':'';
 }
 function options(items){
   const cards=items.map(([choice,title,line],i)=>`
     <div class="plea">
       <button type="button" class="thumb" data-act="comic${i}" aria-label="查看漫画，${title}">
         <img draggable="false" alt="" src="${art.covers[i]}">
       </button>
       <strong>${title}</strong>
       <div class="voice-line">${line}</div>
       <button type="button" data-boost="${choice}" aria-label="为「${title}」助力">${heart}<b>助力</b></button>
     </div>`).join('');
   return '<div class="voice-cards">'+cards+'</div>'+
     act('voice-write',pen+'其他想说的'+right,'voice-write');
 }

 // Keep drafts and unfinished events in this tab only. An unconfirmed
 // submission reuses its ID on retry even after closing the comic or form.
 let draft='';
 const events=new Map();
 async function send(key,payload){
   const previous=events.get(key);
   if(previous?.state==='pending')return;
   const event=previous?.state==='failed'&&previous.data.text===payload.text?previous:
     {data:{year:2026,...payload}};
   events.set(key,event);
   if(!endpoint){
     event.state=demo?'demo':'offline';
     update();
     return;
   }
   event.state='pending';
   update();
   const controller=new AbortController();
   const timer=setTimeout(()=>controller.abort(),10000);
   try{
     event.data.eventId??=crypto.randomUUID();
     const response=await fetch(endpoint,{
       method:'POST',credentials:'same-origin',mode:'same-origin',redirect:'error',
       headers:{'Content-Type':'application/json'},body:JSON.stringify(event.data),signal:controller.signal
     });
     if(!response.ok||(await response.json())?.ok!==true)throw Error();
     event.state='sent';
     if(key==='message'){draft='';delete event.data.text}
   }catch{event.state='failed'}
   finally{clearTimeout(timer);update()}
 }
 function update(){
   stage.querySelectorAll('[data-boost]').forEach(btn=>{
     const state=events.get(btn.dataset.boost)?.state;
     btn.disabled=state==='pending';
     btn.querySelector('b').textContent=state==='failed'?'重试':state==='pending'?'提交中':'助力';
   });
   if(!dialog.open)return;
   const output=dialog.querySelector('.voice-status');
   if(output){
     const key=output.dataset.choice,state=events.get(key)?.state;
     output.textContent=({pending:'正在提交助力…',sent:'助力成功',demo:'演示助力 +1，未提交',offline:'助力暂未开放，先看看漫画吧',failed:'未收到确认'})[state];
     if(state==='failed'){
       const retry=document.createElement('button');
       retry.textContent='重试';
       retry.onclick=()=>send(key,{kind:'boost',choice:key});
       output.append(retry);
     }
   }
   const field=dialog.querySelector('#voice-message');
   if(!field)return;
   const state=events.get('message')?.state;
   const submit=dialog.querySelector('[data-act=voice-send]');
   field.readOnly=state==='pending';
   if(field.value!==draft)field.value=draft;
   dialog.querySelector('.voice-length').textContent=draft.length+' / 500';
   dialog.querySelector('.voice-result').textContent=({
     pending:'正在提交…',sent:'反馈已提交',demo:'演示完成，留言未发送',failed:'未收到确认，留言已保留，可重试'
   })[state]||'';
   submit.disabled=!draft.trim()||field.readOnly||state==='demo';
   submit.textContent=state==='failed'?'重试':demo?'模拟提交':'提交留言';
 }
 function write(){
   if(!demo&&!endpoint){
     pop('其他想说的','<p>留言暂未开放</p>','voice-editor');
     return;
   }
   const hint=demo?'模拟体验，留言不会发送':'留言会提交给 PRISM 团队，请勿填写敏感信息';
   pop('其他想说的',`
     <label for="voice-message">${hint}</label>
     <textarea id="voice-message" maxlength="500" rows="5" placeholder="希望 PRISM 还能帮你做什么？" autocomplete="off" spellcheck="false"></textarea>
     <div class="voice-meta"><div class="voice-result" role="status"></div><div class="voice-length"></div></div>
     <button type="button" data-act="voice-send">提交留言</button>`,'voice-editor');
   const field=$('voice-message');
   field.oninput=()=>{
     if(events.get('message')?.state==='pending')return;
     draft=field.value;
     const last=events.get('message');
     if(last?.data.text!==draft.trim())events.delete('message');
     update();
   };
   dialog.querySelector('[data-act=voice-send]').onclick=()=>{
     const text=draft.trim();
     if(text&&text.length<=500)send('message',{kind:'message',text});
   };
   update();field.focus();
 }
 function bind(){
   stage.querySelector('[data-act=voice-write]').onclick=write;
   stage.querySelectorAll('[data-boost]').forEach((btn,i)=>btn.onclick=()=>{
     const choice=btn.dataset.boost;
     comic(i);
     dialog.classList.add('assisted');
     const status=document.createElement('div');
     status.className='voice-status';status.dataset.choice=choice;
     status.setAttribute('role','status');
     $('inside').append(status);
     send(choice,{kind:'boost',choice});
   });
   update();
 }
 return {summary,options,bind};
})();
