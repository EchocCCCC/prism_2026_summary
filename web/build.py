"""Build the self-contained illustrated annual log. No network required."""
import json, base64, re
from pathlib import Path
HERE = Path(__file__).parent
def render(data, *, islands=False):
    def read(name): return (HERE/name).read_text(encoding='utf-8')
    def js(value):
        return json.dumps(value, ensure_ascii=False, separators=(',',':')).replace('<',r'\u003c')
    def encoded(path,fmt='webp'):
        return 'data:image/'+fmt+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
    art={name:encoded(HERE/'silk'/(name+'.webp'))
         for name in ('surf','surfup','pier','pierup','deck','deckup','laurels','pinboard','postcards','letterdesk','stationery','seaweave','title')}
    # Standalone close-ups only travel with the chapters that use them.
    if data.get('met') and data.get('first'):
        art['passcard']=encoded(HERE/'silk/passcard.webp')
    if data.get('days',0)>1 or data.get('months',0)>1:
        art['diary']=encoded(HERE/'silk/diary.webp')
    if data.get('days',0)>1 or data.get('records') or data.get('maxima'):
        art['ascent']=encoded(HERE/'silk/ascent.webp')
    nearby=data.get('windowSeconds')==600 and (data.get('others') or 0)>0
    if (data.get('milestone') or 0)>1 or nearby or any(data.get(k) for k in ('companySize','grandTotal','busiestPeople')):
        art['flotilla']=encoded(HERE/'silk/flotilla.webp')
    if data.get('total',0)>1:
        art['inbox']=encoded(HERE/'silk/inbox.webp')
        # Both timestamps can be selected, including an early message before dawn.
        hours=[(data.get(k) or '')[-5:-3] for k in ('early','late')]
        if not islands:
            art['daydesk']=encoded(HERE/'islands/assets/daydesk.webp')
        if any(h.isdigit() and not 6<=int(h)<19 for h in hours):
            for name in ('watchlight','lamplit'):
                art[name]=encoded(HERE/'silk'/(name+'.webp'))
        if data.get('days',0)>1:
            art['alarms']=encoded(HERE/'silk/alarms.webp')
    words=data.get('webText') or {}
    if any(words.get(k) for k in ('phrases','phrase','starter','annualWords','annualChars','annualChar','characters','longest','thanks')):
        art['airwaves']=encoded(HERE/'silk/airwaves.webp')
    if words.get('topics') or words.get('terms') or words.get('topicChange'):
        art['stargaze']=encoded(HERE/'silk/stargaze.webp')
    if data.get('companyLanguage'):
        art['bottles']=encoded(HERE/'silk/bottles.webp')
        art['postsea']=encoded(HERE/'silk/postsea.webp')
    if data.get('restDays'):
        art['cove']=encoded(HERE/'silk/cove.webp')
    names=('holiday','models','token')
    art['covers']=[encoded(HERE/'silk'/('cover-'+name+'.webp')) for name in names]
    art['replies']=[encoded(HERE.parent/'card'/'images'/(name+'.jpg'),'jpeg') for name in names]
    if islands:
        if data.get('total', 0)>1:
            art['studio']={p.stem:encoded(p) for p in sorted((HERE/'islands/desk').glob('*.webp'))}
        # An island has one stream of objects, including those seen in the distance.
        art['props']={p.stem:encoded(p) for p in sorted((HERE/'islands/props').glob('*.webp'))}
        art['shores']={p.stem:encoded(p) for p in sorted((HERE/'islands/assets').glob('*.webp'))}
        # Individual close-ups belong to their islands. Keep the regular edition intact.
        for p in sorted((HERE/'islands/places').glob('*.webp')):
            if p.stem in art:
                art[p.stem]=encoded(p)
        # The lit window also appears between two chapters for daytime readers.
        if 'watchlight' not in art:
            art['watchlight']=encoded(HERE/'silk/watchlight.webp')
    # The monthly language evidence belongs in the private profile only.
    if 'trendBase' in words:
        data = dict(data, webText={k: v for k, v in words.items()
                                   if k not in ('trendBase', 'topicTrends', 'phraseTrends')})
    # Send the cover first so the large inline scene library can load behind it.
    front={k:art.pop(k) for k in ('surf','surfup','title')}
    parts={'front':js(front),'art':js(art),'report':js(data),'style':read('style.css')+'\n'+read('poster.css')+'\n'+read('reading.css')+'\n'+read('appendix.css'),'logo':read('logo.svg')}
    parts['style']+='\n'+read('voice.css')
    scenes=('ocean','stars','play','helm','keepsake')
    for scene in scenes:
        parts['style']+='\n'+read(scene+'.css')
    for page in ('music','voice','log','appendix',*scenes,'site'):
        parts[page]=read(page+'.js')
    parts['score']=base64.b64encode((HERE/'audio'/'Carefree.mp3').read_bytes()).decode('ascii')
    parts['style']+='\n'+read('rhythm.css')+'\n'+read('daylight.css')
    parts['site']=read('daylight.js')+'\n;'+parts['site']
    if islands:
        parts['style']+='\n'+read('islands/chart.css')+'\n'+read('islands/reader.css')
        for name in ('inspiration', 'locations', 'studio', 'scenery'):
            parts['style']+='\n'+read('islands/'+name+'.css')
        modules=('motion','ocean','office','captain','action','berth','facade','harbors','places','studio','scenery','reader')
        parts['site']+='\n;'+read('islands/chart.js')+'\n;(()=>{\n'+(
            '\n'.join(read('islands/'+m+'.js') for m in modules))+'\n})();'
    return re.sub(r'@@(\w+)@@',lambda m:parts[m[1]],read('index.html'))
def build(data,out_dir, *, islands=False):
    dest=Path(out_dir)
    dest.mkdir(parents=True,exist_ok=True)
    (dest/('voyage.html' if islands else 'full.html')).write_text(render(data,islands=islands),encoding='utf-8')
if __name__=='__main__':
    import sys
    build(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig')),sys.argv[2])
