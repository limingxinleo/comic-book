from pathlib import Path
import json,urllib.request,urllib.parse,time,concurrent.futures,hashlib
from PIL import Image,ImageOps,ImageDraw,ImageFont
ROOT=Path(__file__).parent
SHA='c2ef8c956ef0be17b8b866ba85e68f3acc316272'
BASE=f'https://raw.githubusercontent.com/limingxinleo/comic-book/{SHA}/'
vols=['01-乱世初起','02-群雄逐鹿','03-官渡风云','04-卧龙出山','05-赤壁争锋','06-荆州争衡','07-蜀地立业','08-汉魏更迭','09-托孤南征','10-北伐中原','11-五丈星陨','12-三分归晋']
data=json.loads((ROOT/'120集分镜明细.json').read_text())
# representative episodes: underlying episode start/end and known dialogue/crossover
reps={1:[1,10],2:[12,20],3:[21,29],4:[34,37],5:[43,50],6:[55,59],7:[65,68],8:[71,80],9:[81,90],10:[95,96],11:[103,104],12:[118,120]}
samples=[]
for ep in data:
    n=ep['集号'];v=ep['卷'];d=ep['目录']
    p={4,8}
    # Read all dialogue pages in very-low-dialogue episodes: as "exceptions", not random sample.
    if 0<ep['话数']<=7:
        p|={x['page'] for x in ep['逐页'] if x['kind']=='页' and x['话']>0}
    elif ep['话数']>0:
        p.add(max((x for x in ep['逐页'] if x['kind']=='页'),key=lambda x:(x['话'],-x['page']))['page'])
    if n in reps[v]:
        p|={2,6,10,12}
    for num in sorted(p):
        samples.append({'集号':n,'卷':v,'目录':d,'page':num,'kind':'reading','代表':n in reps[v]})
    if n in reps[v]:
        samples.append({'集号':n,'卷':v,'目录':d,'page':4,'kind':'original','代表':True})
print('jobs',len(samples),flush=True)
def fetch(item):
    n,v,d,num,kind=item['集号'],item['卷'],item['目录'],item['page'],item['kind']
    if kind=='reading':
        path=f'三国演义/output/{vols[v-1]}/{d}/pages/{num:02}.jpg'
    else:
        path=f'三国演义/{d}/原画/{num:02}.jpg'
    # original assets earlier volumes may use multiple uncut originals; mark 404, never substitute.
    url=BASE+urllib.parse.quote(path,safe='/')
    loc=ROOT/'visual'/kind/d/f'{num:02}.jpg';loc.parent.mkdir(parents=True,exist_ok=True)
    for k in range(2):
        try:
            if not loc.is_file():
                with urllib.request.urlopen(url,timeout=30) as f: loc.write_bytes(f.read())
            with Image.open(loc) as img: img.verify()
            with Image.open(loc) as img: size=list(img.size)
            return dict(item,path=str(loc.relative_to(ROOT)),url=url,sha256=hashlib.sha256(loc.read_bytes()).hexdigest(),pixels=size,status='ok')
        except Exception as e:
            if loc.is_file():loc.unlink()
            if '404' in str(e):break
            time.sleep(.7)
    return dict(item,path=str(loc.relative_to(ROOT)),url=url,status='failed',error=str(e))
done=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
    futures=[ex.submit(fetch,i) for i in samples]
    for f in concurrent.futures.as_completed(futures):
        done.append(f.result())
        if len(done)%40==0:print('got',len(done),'ok',sum(d['status']=='ok' for d in done),flush=True)
done.sort(key=lambda d:(d['卷'],d['集号'],d['kind'],d['page']))
(ROOT/'视觉抽样索引.json').write_text(json.dumps(done,ensure_ascii=False,indent=2)+'\n')
print('done',len(done),'ok',sum(d['status']=='ok' for d in done),flush=True)
font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',17,index=2)
sheets=ROOT/'contact';sheets.mkdir(exist_ok=True)
def sheet(items,name,cols=5,w=300,h=441):
    rows=(len(items)+cols-1)//cols
    out=Image.new('RGB',(cols*w,rows*h),'#ededed');draw=ImageDraw.Draw(out)
    for i,s in enumerate(items):
        x=(i%cols)*w;y=(i//cols)*h
        if s['status']=='ok':
            with Image.open(ROOT/s['path']) as im:
                im=im.convert('RGB');im.thumbnail((w-8,h-32))
                out.paste(im,(x+(w-im.width)//2,y))
        ep=data[s['集号']-1];p=ep['逐页'][s['page']-1]
        label=f"{s['集号']:03d}p{s['page']:02d} {s['kind'][0]} 话{p['话']} 叙{p['叙']}"
        draw.text((x+4,y+h-29),label,font=font,fill='#111111')
    out.save(sheets/name,quality=92)
for v in range(1,13):
    items=[s for s in done if s['卷']==v and s['kind']=='reading' and s['page'] in (4,8)]
    sheet(items,f'卷{v:02}-全量每集2页.jpg')
    items=[s for s in done if s['卷']==v and s['kind']=='reading' and (s['代表'] or s['page'] not in (4,8))]
    sheet(items,f'卷{v:02}-代表例外.jpg')
    items=[s for s in done if s['卷']==v and s['kind']=='original']
    sheet(items,f'卷{v:02}-原画.jpg',cols=2,w=400,h=625)
