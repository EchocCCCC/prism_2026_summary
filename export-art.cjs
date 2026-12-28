// Re-export only the illustrations in the current report. Each sheet is kept intact.
const sharp=require('sharp'),path=require('node:path');
const web=path.join(__dirname,'web');
const frames=['horizon','upward','induction','welcome','devices','tides','memory','letters','manuscript','summit','broadcast'];
const sources={...Object.fromEntries(frames.map(name=>[name,'frames'])),night:'plates',title:'art'};
(async()=>{
 for(const name of process.argv.length>2?process.argv.slice(2):Object.keys(sources)){
   if(!Object.hasOwn(sources,name))throw new Error('Unknown illustration '+name);
   const source=path.join(web,sources[name],name+'.png'),out=path.join(web,'silk',name+'.webp');
   await sharp(source).webp({quality:92,effort:5}).toFile(out);
 }
})().catch(e=>{console.error(e);process.exitCode=1});
