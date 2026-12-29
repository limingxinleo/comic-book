#!/usr/bin/env python3
"""Rebuild and verify the ten chapter print masters and one combined PDF."""
import argparse, hashlib, io, json, shutil, subprocess
from pathlib import Path
import fitz
from PIL import Image

ROOT=Path(__file__).resolve().parent.parent
VOLUME='01-乱世初起'
SLUGS=['taoyuan-jieyi','bian-duyou-yu-gongting','dongzhuo-rujing',
       'mengde-xiandao','sanying-zhan-lvbu','luoyang-fenghuo',
       'sunjian-zheng-jingzhou','lianhuan-ji','changan-zhi-bian','caocao-xingbing']
FONT_SHA='b76b0433203017ca80401b2ee0dd69350349871c4b19d504c34dbdd80541690a'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()

def page_images(doc):
    result=[]
    for page in doc:
        assert abs(page.rect.width-595.276)<.02 and abs(page.rect.height-841.89)<.02
        refs=[im for im in page.get_images(full=True) if im[2:4]==(2480,3508)]
        assert len(refs)==1, (page.number, refs)
        result.append(hashlib.sha256(doc.extract_image(refs[0][0])['image']).hexdigest())
    return result

def archive_reading_check(ep):
    title=ep.name.split('-',1)[1]
    source=ep/'tmp/build/reading'/title/'pages'
    target=ROOT/'output'/VOLUME/ep.name/'pages'
    for i in range(1,13):
        name=f'{i:02}.jpg'
        with Image.open(source/name) as im:
            out=io.BytesIO()
            im.convert('RGB').save(out,format='JPEG',quality=88,subsampling=0,optimize=True)
        assert out.getvalue()==(target/name).read_bytes(), f'Reading page drift: {ep.name}/{name}'

def main(font, destination):
    font=font.resolve()
    assert sha(font)==FONT_SHA, 'Unexpected Noto Sans CJK 2.004 font bytes'
    expected=json.loads((ROOT/'scripts/volume01-print-checksums.json').read_text())
    episodes=sorted(p for p in ROOT.iterdir() if p.is_dir() and p.name[:3].isdigit() and 1<=int(p.name[:3])<=10)
    assert [int(p.name[:3]) for p in episodes]==list(range(1,11))
    assert set(expected)=={p.name for p in episodes}
    destination=destination.resolve()
    destination.mkdir(parents=True,exist_ok=False)
    masters=destination.parent/'print-masters'
    masters.mkdir(parents=True,exist_ok=False)
    raster_sequence=[]
    items=[]
    for ep,slug in zip(episodes,SLUGS):
        subprocess.run(['sh','scripts/render.sh','--font',str(font),'--font-index','2'],cwd=ep,check=True)
        title=ep.name.split('-',1)[1]
        source=ep/'tmp/build/pdf'/(title+'.pdf')
        with fitz.open(source) as doc:
            assert len(doc)==12
            rasters=page_images(doc)
        assert rasters==expected[ep.name], f'300 DPI raster drift: {ep.name}'
        archive_reading_check(ep)
        raster_sequence+=rasters
        dest=destination/f'sanguo-{int(ep.name[:3]):03d}-{slug}-a4-300dpi.pdf'
        shutil.copy2(source,dest)
        shutil.copy2(source,masters/(ep.name+'.pdf'))
        items.append({'name':dest.name,'title':ep.name,'pages':12,'bytes':dest.stat().st_size,'sha256':sha(dest)})
        print(f'Validated {ep.name}: 12 A4 pages and exact raster/reading hashes',flush=True)
    combined=destination/'sanguo-vol-01-a4-300dpi.pdf'
    subprocess.run(['python3',str(ROOT/'scripts/combine_volume.py'),'--root',str(ROOT),'--volume',VOLUME,'--masters',str(masters),'--output',str(combined)],check=True)
    with fitz.open(combined) as doc:
        assert len(doc)==120
        assert [x[2] for x in doc.get_toc()]==list(range(1,121,12))
        assert page_images(doc)==raster_sequence
    items.insert(0,{'name':combined.name,'title':'第一卷 乱世初起','pages':120,'bytes':combined.stat().st_size,'sha256':sha(combined)})
    (destination/'manifest.json').write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n')
    notes=['# 三国演义漫画 · 第一卷 乱世初起','', '全10集，共120页。A4竖版彩色，300 DPI（2480×3508像素），合订本含10处书签。分集每份12页。','', '打印：A4、实际大小（100%）、双面长边翻转；每集6张纸，整卷60张纸。','', '| 内容 | 文件名 | 页数 |', '| --- | --- | --- |']
    for item in items:
        notes.append(f"| {item['title']} | `{item['name']}` | {item['pages']} |")
    notes+=['','合订版与十份分集母版逐页栅格哈希一致，并与源文件已验收版本一致。']
    (destination/'release-notes.md').write_text('\n'.join(notes)+'\n',encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--font',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    main(a.font,a.output)
