from pathlib import Path
import json,csv,collections,statistics
ROOT=Path(__file__).parent
docs=json.loads((ROOT/'120集分镜明细.json').read_text())
index=json.loads((ROOT/'视觉抽样索引.json').read_text())
layout={int(row.split()[0]):row.split()[1:] for row in (ROOT/'measured_layouts.txt').read_text().splitlines()}
assert len(layout)==120 and len(index)==436 and all(s['status']=='ok' for s in index)
for r in docs:
    i=r['集号'];a,b=layout[i]
    r['p04实图分格']=a;r['p08实图分格']=b
    samples=[s for s in index if s['集号']==i and s['kind']=='reading']
    r['实查阅读页数']=len(samples);r['实查阅读页码']=[s['page'] for s in samples]
    r['实查原画页码']=[s['page'] for s in index if s['集号']==i and s['kind']=='original']
    r['优先级']=('P0-零话' if r['话数']==0 else 'P1-极少话(1–7)' if r['话数']<=7 else 'P2-旁白至少对白2倍' if r['叙数']>=2*r['话数'] else 'P3-旁白多于对白' if r['叙数']>r['话数'] else 'P4-对白相对较多')
    r['基准实图纯横条页']=int(a.startswith('H'))+int(b.startswith('H'))
    r['视觉范围说明']='仅复核列明页码；不能外推整集全部11正文页'
cols=[k for k in docs[0] if k not in ['逐页','异常行']]
with (ROOT/'120集源与实图审计.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows({k:','.join(map(str,r[k])) if isinstance(r[k],list) else r[k] for k in cols} for r in docs)
(ROOT/'120集源与实图审计.json').write_text(json.dumps(docs,ensure_ascii=False,indent=2)+'\n')
print('tiers',collections.Counter(r['优先级'] for r in docs))
visual_counts=collections.Counter(c for v in layout.values() for c in v)
print('layouts',visual_counts)
for v in range(1,13):
    s=[r for r in docs if r['卷']==v]
    print(v,collections.Counter(r['优先级'][:2] for r in s))
