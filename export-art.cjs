// Each entry is one complete composition. Preserve the source aspect ratio.
const sharp=require('sharp'),path=require('node:path');
const web=path.join(__dirname,'web');
const closeups=['diary','alarms','inbox','airwaves','letterdesk','passcard','watchlight','lamplit','flotilla','ascent','loupe','laurels'];
const opening=['surf','surfup','pier','pierup','deck','deckup'];
const frames=[...closeups,...opening,'stationery','seaweave','pinboard','postcards','broadcast','cloud','yarn','cove'];
const sources={...Object.fromEntries(frames.map(name=>[name,'frames'])),title:'art'};
(async()=>{
 for(const name of process.argv.length>2?process.argv.slice(2):Object.keys(sources)){
   if(!Object.hasOwn(sources,name))throw new Error('Unknown illustration '+name);
   const source=path.join(web,sources[name],name+'.png'),out=path.join(web,'silk',name+'.webp');
   const width={yarn:416,cloud:1000,passcard:1080,seaweave:960,stationery:1050}[name];
   const art=sharp(source);
   if(width)art.resize({width});
   const textile=closeups.includes(name)||opening.includes(name);
   await art.webp({quality:textile?96:92,effort:5,smartSubsample:textile}).toFile(out);
 }
})().catch(e=>{console.error(e);process.exitCode=1});
