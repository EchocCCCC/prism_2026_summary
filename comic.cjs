// Dialogue, lettering and illustration are one artwork. Only the banner needs typesetting.
const fs=require('node:fs'),path=require('node:path');
const here=(...parts)=>path.join(__dirname,...parts);
async function exportReplies(){
 const sharp=require('sharp');
 const names=['holiday','models','token'];
 const out=here('card','images');
 fs.mkdirSync(out,{recursive:true});
 for(const k of names){
  const source=here('card','plates',k+'-dialogue.png');
  const image=await sharp(source).jpeg({quality:94,chromaSubsampling:'4:4:4'}).toFile(path.join(out,k+'.jpg'));
  // The unopened stories use the original wordless covers to keep the jokes hidden.
  await sharp(here('card','plates',k+'-stitch.png')).resize({width:540,withoutEnlargement:true})
       .webp({quality:89}).toFile(here('web','silk','cover-'+k+'.webp'));
  console.log(k,image.width,image.height,image.size);
 }
}
async function exportBanner(){
 const {chromium}=require('playwright');
const plate=name=>'data:image/png;base64,'+fs.readFileSync(path.join(__dirname,'card/plates/'+name+'-stitch.png')).toString('base64');
const logo=fs.readFileSync(path.join(__dirname,'web/logo.svg'),'utf8');
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||undefined});
 try{
 const p=await browser.newPage({viewport:{width:725,height:810},deviceScaleFactor:2});

 async function save(html,dest,test){
  await p.setContent('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'+html+'</html>');
  await p.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()))});
  if(test&&await p.evaluate(test))throw Error('Caption too long '+dest);
  await p.locator('main').screenshot({path:dest,type:'jpeg',quality:94});
 }
 await save(`<style>
 *{box-sizing:border-box;margin:0}main{width:725px;height:250px;position:relative;overflow:hidden;color:#062659}
 img{display:block;width:100%;height:100%;object-fit:cover}
 header{display:flex;align-items:center;gap:13px;position:absolute;top:55px;left:45px}
 svg{width:103px}
 header i{display:block;width:34px;border-top:1px solid #12356b}
 header b{font:600 19px/1.12 "Baskerville","Songti SC","SimSun",serif;letter-spacing:.1em}
 h1{font:700 68px/1.22 "Songti SC","SimSun",serif;letter-spacing:.075em;position:absolute;top:93px;left:41px;
 -webkit-text-stroke:.45px #072354;text-shadow:1px 1px 0 #ffffff80;white-space:nowrap}
 </style><body><main><img src="${plate('banner')}"><header>${logo}<i></i><b>2026 年度报告</b></header><h1>航海日志</h1></main></body>`,path.join(__dirname,'web/banner.jpg'),()=>document.querySelector("h1").getBoundingClientRect().right>362);
 }finally{await browser.close()}
}
(async()=>{
 if(!process.argv.includes('--banner'))await exportReplies();
 if(!process.argv.includes('--replies'))await exportBanner();
})().catch(e=>{console.error(e);process.exitCode=1})
