"""Build the self-contained illustrated annual log. No network required."""
import json, base64, re
from pathlib import Path
HERE = Path(__file__).parent
def render(data):
    def read(name): return (HERE/name).read_text(encoding='utf-8')
    def js(value):
        return json.dumps(value, ensure_ascii=False, separators=(',',':')).replace('<',r'\u003c')
    def encoded(path,fmt='webp'):
        return 'data:image/'+fmt+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
    art={name:encoded(HERE/'silk'/(name+'.webp'))
         for name in ('night','horizon','upward','induction','welcome','devices','tides','memory','letters','manuscript','summit','title')}
    if data.get('companyLanguage'):
        for name in ('broadcast','cloud'):
            art[name]=encoded(HERE/'silk'/(name+'.webp'))
    if data.get('restDays'):
        art['cove']=encoded(HERE/'silk/cove.webp')
    names=('holiday','models','token')
    art['covers']=[encoded(HERE/'silk'/('cover-'+name+'.webp')) for name in names]
    art['replies']=[encoded(HERE.parent/'card'/'images'/(name+'.jpg'),'jpeg') for name in names]
    parts={'art':js(art),'report':js(data),'style':read('style.css')+'\n'+read('poster.css')+'\n'+read('reading.css')+'\n'+read('appendix.css'),'logo':read('logo.svg')}
    parts['style']+='\n'+read('voice.css')
    if len((data.get('webText') or {}).get('topics') or [])>1:
        yarn=encoded(HERE/'silk/yarn.webp')
        parts['style']+='\n.topic-cloud{--yarn:url("'+yarn+'")}'
    for page in ('music','voice','log','appendix','site'):
        parts[page]=read(page+'.js')
    return re.sub(r'@@(\w+)@@',lambda m:parts[m[1]],read('index.html'))
def build(data,out_dir):
    dest=Path(out_dir)
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'full.html').write_text(render(data),encoding='utf-8')
if __name__=='__main__':
    import sys
    build(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig')),sys.argv[2])
