// Re-export complete sheets, preserving each scene and its type coordinates.
const sharp=require('sharp'),path=require('node:path'),fs=require('fs');
const web=path.join(__dirname,'web');
(async()=>{
 for (const folder of ['frames','plates','art']){
  for(const name of fs.readdirSync(path.join(web,folder))){
   if(!name.endsWith('.png')||(folder==='plates'&&!['night.png','campus.png','stories.png'].includes(name))||(folder==='art'&&name!=='title.png'))continue;
   const source=path.join(web,folder,name),out=path.join(web,'silk',name.replace('.png','.webp'));
   await sharp(source).webp({quality:92,effort:5}).toFile(out);
  }
 }
})();
