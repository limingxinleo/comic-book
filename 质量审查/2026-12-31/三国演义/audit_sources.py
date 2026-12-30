from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import urllib.request,urllib.parse,json,re,csv,hashlib,time,collections
ROOT=Path(__file__).parent
SHA='c2ef8c956ef0be17b8b866ba85e68f3acc316272'
BASE=f'https://raw.githubusercontent.com/limingxinleo/comic-book/{SHA}/'
dirs=json.loads((ROOT/'episodes.json').read_text())
assert len(dirs)==120 and [int(x[:3]) for x in dirs]==list(range(1,121))
def get(path):
    url=BASE+urllib.parse.quote(path,safe='/')
    for _ in range(3):
        try:
            with urllib.request.urlopen(url,timeout=25) as f:return f.read()
        except Exception as e:
            err=e;time.sleep(1)
    raise RuntimeError(f'{url}: {err}')
def audit(ep):
    p=f'三国演义/{ep}/分镜.txt'; dest=ROOT/'sources'/ep/'分镜.txt';dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.is_file():dest.write_bytes(get(p))
    raw=dest.read_bytes()
    pages=[]; current=None; unknown=[]
    for n,ln in enumerate(raw.decode('utf-8-sig').splitlines(),1):
        f=ln.split()
        if not f:continue
        cmd=f[0]
        if cmd in ['封面','页']:
            current={'page':len(pages)+1,'kind':cmd,'scene':' '.join(f[1:]),'话':0,'叙':0,'格':0,'声':0,'格图号':[],'格坐标':[],'叙坐标':[],'叙中引号':0,'叙文字':[],'话文字':[]}
            pages.append(current)
        elif cmd in ['话','叙','格','声'] and current is not None:
            current[cmd]+=1
            if cmd=='格':
                if len(f)>1:current['格图号'].append(f[1])
                current['格坐标'].append(f[5:])
            elif cmd=='叙':
                current['叙坐标'].append(f[1:3]);s=' '.join(f[3:]); current['叙文字'].append(s)
                if any(x in s for x in '“”「」『』'):current['叙中引号']+=1
            elif cmd=='话':
                current['话文字'].append(' '.join(f[5:]))
        else:unknown.append([n,ln])
    body=[p for p in pages if p['kind']=='页']
    sums={cmd:sum(p[cmd] for p in body) for cmd in ['话','叙','格','声']}
    num=int(ep[:3])
    one=sum(p['格']==1 for p in body)
    narration_pages=sum(p['叙']>0 for p in body)
    dialogue_pages=sum(p['话']>0 for p in body)
    grid3=sum(p['格']>=3 for p in body)
    quote=sum(p['叙中引号'] for p in body)
    # Only source evidence: 格 is renderer-instruction count, not actual visual panel count.
    return {'集号':num,'卷':(num-1)//10+1,'目录':ep,'正文页数':len(body),'封面数':sum(p['kind']=='封面' for p in pages),
        '话数':sums['话'],'含话页':dialogue_pages,'叙数':sums['叙'],'含叙页':narration_pages,'格数':sums['格'],'仅一格指令页':one,'至少三格指令页':grid3,'声数':sums['声'],
        '含引号叙数':quote,'叙至少3条页':sum(p['叙']>=3 for p in body),'来源commit':SHA,'source_sha256':hashlib.sha256(raw).hexdigest(),'source_url':BASE+urllib.parse.quote(p,safe='/'),'未知指令':len(unknown),'逐页':pages,'异常行':unknown}
res=[]
with ThreadPoolExecutor(max_workers=12) as ex:
    fs={ex.submit(audit,e):e for e in dirs}
    for f in as_completed(fs):
        try:res.append(f.result())
        except Exception as e:print('ERROR',fs[f],e,flush=True)
        if len(res)%20==0:print('got',len(res),flush=True)
res.sort(key=lambda d:d['集号'])
assert len(res)==120
(ROOT/'120集分镜明细.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
columns=[k for k in res[0] if k not in ['逐页','异常行']]
with (ROOT/'120集分镜统计.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=columns);w.writeheader();w.writerows({k:r[k] for k in columns} for r in res)
summary={
    'episodes':len(res),'body_pages':sum(r['正文页数'] for r in res),'dialogue_count':sum(r['话数'] for r in res),'dialogue_pages':sum(r['含话页'] for r in res),'narration_count':sum(r['叙数'] for r in res),
    'grid_count':sum(r['格数'] for r in res),'one_grid_pages':sum(r['仅一格指令页'] for r in res),'narration_ge3_pages':sum(r['叙至少3条页'] for r in res),'zero_dialogue':sum(r['话数']==0 for r in res),
    'zero_dialogue_dirs':[r['目录'] for r in res if r['话数']==0],
    'has_dialogue_dirs':[(r['目录'],r['话数'],r['含话页'],r['叙数'],r['格数']) for r in res if r['话数']>0],
    'distribution':{k:dict(collections.Counter(r[k] for r in res)) for k in ['正文页数','话数','含话页','叙数','格数','仅一格指令页','含引号叙数']},
    'volumes':[{ '卷':v,'正文页':sum(r['正文页数'] for r in res if r['卷']==v),'零话集':sum(r['话数']==0 for r in res if r['卷']==v),'话数':sum(r['话数'] for r in res if r['卷']==v),'含话页':sum(r['含话页'] for r in res if r['卷']==v),'叙数':sum(r['叙数'] for r in res if r['卷']==v),'仅一格页':sum(r['仅一格指令页'] for r in res if r['卷']==v)} for v in range(1,13)]}
(ROOT/'分镜汇总.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='zero_dialogue_dirs'},ensure_ascii=False,indent=2))
