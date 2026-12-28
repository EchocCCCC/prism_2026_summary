const {chromium}=require('playwright'),fs=require('fs'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH});try{
 const p=await b.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
 p.setDefaultTimeout(2500); const errors=[];p.on('pageerror',e=>errors.push(e));
 const html=fs.readFileSync(__dirname+'/out/full.html','utf8');
 let current=html,records=[],response='ok';
 await p.route('**/*',async route=>{
 const request=route.request();
 if(request.url()==='https://voice.test/')return await route.fulfill({contentType:'text/html',body:current});
 records.push({url:request.url(),payload:request.postDataJSON(),method:request.method()});
 if(response==='pending')await new Promise(r=>setTimeout(r,500));
 if(response==='fail')return await route.fulfill({status:503,body:''});
 if(response==='redirect')return await route.fulfill({status:302,headers:{location:'https://voice.test/redirected'}});
 if(response==='html')return await route.fulfill({status:200,body:'Sign-in required'});
 return await route.fulfill({json:{ok:true}})
 });
 const open=async({demo=false,path='/voice',zero=false,missing=false,csp=true}={})=>{
 current=html.replace(/const P=(.*?), art=/,(_,serialized)=>{const d=JSON.parse(serialized);d.demo=demo;if(zero)d.rsiFeedbackCount=0;if(missing)delete d.rsiFeedbackCount;return 'const P='+JSON.stringify(d)+', art='})
 .replace('name="prism-voice-endpoint" content=""','name="prism-voice-endpoint" content="'+path+'"');
 if(csp)current=current.replace("connect-src 'none'","connect-src 'self'");
 await p.goto('about:blank');await p.goto('https://voice.test/#voice');
 const rsi=p.locator('.voice-rsi b');if(missing)assert.equal(await rsi.count(),0);else assert.equal(await rsi.textContent(),zero?'0':'12');
 };
 const close=()=>p.keyboard.press('Escape'),press=what=>p.click('[data-act='+what+']');
 const boost=key=>p.click('[data-boost='+key+']'),result=txt=>p.locator('.voice-result').filter({hasText:txt}).waitFor();
 await open({demo:true});await boost('token');assert((await p.innerText('.voice-status')).includes('未提交'));await close();
 await press('voice-write');await p.fill('#voice-message','<script>demo</script>');await press('voice-send');await result('未发送');await close();
 for(const path of ['', 'https://x.test/post','//x.test/post','/voice?x=1']){
  await open({path,missing:true});await boost('holiday');assert((await p.innerText('.voice-status')).includes('暂未开放'));await close();
  await press('voice-write');assert.equal(await p.locator('textarea').count(),0);await close();
 }
 assert.equal(records.length,0);
 await open({zero:true});await press('comic2');await close();assert.equal(records.length,0);
 for(const id of ['holiday','models','token']){
   await boost(id);await p.locator('.voice-status').filter({hasText:'助力成功'}).waitFor();await close();
 }
 assert.equal(records.length,3);
 for(const {url,payload,method} of records){
   assert.equal(url,'https://voice.test/voice');assert.equal(method,'POST');
   assert.deepEqual(Object.keys(payload).sort(),['choice','eventId','kind','year']);
   assert.equal(payload.year,2026);assert.equal(payload.kind,'boost');
 }
 assert.deepEqual(records.map(r=>r.payload.choice),['holiday','models','token']);
 await boost('token');await close();assert.equal(records.length,4);assert.equal(new Set(records.map(r=>r.payload.eventId)).size,4);
 response='redirect';await boost('token');await p.locator('.voice-status button').waitFor();assert.equal(records.length,5);
 response='ok';await p.locator('.voice-status button').click();await p.locator('.voice-status').filter({hasText:'助力成功'}).waitFor();
 assert.equal(records.length,6);assert.deepEqual(records[4],records[5]);await close();
 response='html';await press('voice-write');await p.fill('#voice-message','  ');assert(await p.isDisabled('[data-act=voice-send]'));
 await p.fill('#voice-message','  <script>hi</script>  ');await p.keyboard.press('Enter');assert.equal(await p.getAttribute('body','data-page'),'voice');
 await press('voice-send');await result('未收到确认');assert.equal(records.length,7);
 await close();await press('voice-write');assert.equal((await p.inputValue('#voice-message')).trim(),'<script>hi</script>');
 response='pending';await press('voice-send');assert(await p.isDisabled('[data-act=voice-send]'));await close();await press('voice-write');await result('已提交');
 assert.equal(records.length,8);assert.deepEqual(records[6],records[7]);assert.equal(records[7].payload.text,'<script>hi</script>');assert.equal(await p.inputValue('#voice-message'),'');
 assert.deepEqual(Object.keys(records[7].payload).sort(),['eventId','kind','text','year']);assert.deepEqual(errors,[]);
 console.log('Voice demo, unconfigured, disallowed origins, RSI 0/hidden, preview, 4 boosts, redirect failure, retry, whitespace, pending, message and success checks passed');
}finally{await b.close()}})()
