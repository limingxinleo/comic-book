#!/usr/bin/env python3
"""Archive an already rendered/visually reviewed episode and maintain reading navigation."""
import argparse
import io
from pathlib import Path
import re
import shutil
import tempfile

import fitz
from PIL import Image

W, H = 595.276, 841.89
PAGES = 12


def check_pdf(path, expected=PAGES):
    with fitz.open(path) as doc:
        if len(doc) != expected or any(abs(p.rect.width-W) > .02 or abs(p.rect.height-H) > .02 for p in doc):
            raise ValueError(f"{path}: expected {expected} A4 pages")


def compressed_pdf(original, out):
    check_pdf(original)
    with fitz.open(original) as src, fitz.open() as pdf:
        for page in src:
            pix = page.get_pixmap(matrix=fitz.Matrix(180/72,180/72), alpha=False)
            image = Image.frombytes("RGB", (pix.width,pix.height), pix.samples)
            data = io.BytesIO()
            image.save(data, format="JPEG", quality=84, subsampling=2, optimize=True)
            target = pdf.new_page(width=W,height=H)
            target.insert_image(target.rect, stream=data.getvalue())
        pdf.set_metadata({"title":out.stem, "subject":"A4彩色漫画，12页"})
        pdf.save(out, garbage=4, deflate=True)
    check_pdf(out)


def valid_name(s):
    if not s or s in {".",".."} or "/" in s or "\\" in s:
        raise ValueError("Unsafe path name")
    return s


def archive(root, volume, episode, title):
    valid_name(volume);valid_name(episode);valid_name(title)
    work=root/episode
    original=work/"tmp/build/pdf"/(title+".pdf")
    source=work/"tmp/build/reading"/title/"pages"
    check_pdf(original)
    expected=[f"{i:02}.jpg" for i in range(1,PAGES+1)]
    if sorted(p.name for p in source.glob("*.jpg")) != expected:
        raise ValueError("Incomplete rendered reading images")
    vd=root/"output"/volume
    md=vd/(episode+".md")
    pages=vd/episode/"pages"
    pd=vd/"pdf"/(episode+".pdf")
    if any(p.exists() for p in (md,pages,pd)):
        raise FileExistsError("Existing archived episode: do not overwrite")
    vd.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="archive-",dir=work/"tmp") as name:
        stage=Path(name)
        (stage/"pages").mkdir()
        for filename in expected:
            with Image.open(source/filename) as im:
                im.convert("RGB").save(stage/"pages"/filename,quality=88,subsampling=0,optimize=True)
        compressed_pdf(original,stage/"episode.pdf")
        pages.parent.mkdir(parents=True,exist_ok=True)
        pd.parent.mkdir(parents=True,exist_ok=True)
        (stage/"pages").rename(pages)
        (stage/"episode.pdf").rename(pd)
    md.write_text("# 三国演义 · "+episode.replace("-", " ",1)+"\n\n"+
        "[返回全集阅读目录](../README.md) · [阅读版 PDF（180 DPI）](pdf/"+episode+".pdf)\n\n"+
        "".join(f"![第{i}页]({episode}/pages/{i:02}.jpg)\n\n" for i in range(1,PAGES+1)),encoding="utf-8")
    master=root/"tmp"/"print-masters"/volume/(episode+".pdf")
    master.parent.mkdir(parents=True,exist_ok=True)
    if master.exists():
        raise FileExistsError("Print master already exists")
    shutil.copy2(original,master)
    check_pdf(master)
    refresh_navigation(root)
    if md.stat().st_size >=10_000_000: raise ValueError("Markdown exceeds size cap")
    print(md,md.stat().st_size,pd,pd.stat().st_size)


def refresh_navigation(root):
    out=root/"output"
    entries=sorted((p for p in out.glob("[0-9][0-9]-*/[0-9][0-9][0-9]-*.md")),key=lambda p:p.name)
    def rel_path(p,folder):
        import os
        return os.path.relpath(p,folder).replace(os.sep,"/")
    index=["# 三国演义 · 全集阅读目录","","[全集规划](../全集目录.md)",""]
    # A print guide is created only after the release PDFs have been downloaded and verified.
    volume_names = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二")
    def verified_print_guide(folder):
        number = int(folder.name[:2])
        guide = root / f"第{volume_names[number - 1]}卷打印下载.md"
        return guide if guide.is_file() else None
    def verified_episode_asset(guide, md):
        """Use only the exact 12-page row in a verified release guide; never invent a slug."""
        if not guide:
            return None
        volume = md.parent.name[:2]
        episode = md.name[:3]
        title = md.stem.replace("-", " ", 1)
        prefix = f"https://github.com/limingxinleo/comic-book/releases/download/sanguo-vol-{volume}/sanguo-{episode}-"
        pattern = re.compile(re.escape(prefix) + r"[a-z0-9]+(?:-[a-z0-9]+)*-a4-300dpi\.pdf")
        matches = []
        for line in guide.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.split("|")]
            if len(cells) >= 6 and cells[1] == title and cells[2] == "12":
                matches.extend(u for u in re.findall(r"\]\(([^)]+)\)", line) if pattern.fullmatch(u))
        return matches[0] if len(matches) == 1 else None
    last=None
    for i,md in enumerate(entries):
        nav=["[返回全集阅读目录](../README.md)",f"[阅读版 PDF（180 DPI）](pdf/{md.stem}.pdf)"]
        guide = verified_print_guide(md.parent)
        direct_print = verified_episode_asset(guide, md)
        if direct_print:
            nav.append(f"[本集高清打印PDF（300 DPI）]({direct_print})")
        elif guide:
            nav.append(f"[高清打印（300 DPI）]({rel_path(guide, md.parent)})")
        # Link only adjacent numbered episodes (don't skip a hole).
        number=int(md.name[:3])
        if i and int(entries[i-1].name[:3])==number-1:
            nav.append(f"[上一集]({rel_path(entries[i-1],md.parent)})")
        if i+1<len(entries) and int(entries[i+1].name[:3])==number+1:
            nav.append(f"[下一集]({rel_path(entries[i+1],md.parent)})")
        text=md.read_text(encoding="utf-8")
        text,n=re.subn(r"^\[返回全集阅读目录\].*$"," · ".join(nav),text,count=1,flags=re.M)
        if n!=1: raise ValueError(f"Unrecognized Markdown navigation: {md}")
        for link in re.findall(r"\]\(([^)]+)\)",text):
            if link == direct_print:
                continue  # exact, validated release-guide asset; other links must be local files
            if not (md.parent/link).is_file(): raise ValueError(f"Broken link: {md}: {link}")
        if len(text.encode("utf-8"))>=10_000_000:raise ValueError("Markdown too large")
        md.write_text(text,encoding="utf-8")
        if md.parent!=last:
            last=md.parent
            index.extend(["",f"## 第{last.name[:2]}卷 {last.name[3:]}",""])
            if guide:
                index.extend([f"[高清打印（300 DPI）：合订本及十个分集]({rel_path(guide,out)})", ""])
            else:
                index.extend(["高清打印版待整卷发布。", ""])
        story_aliases = {
            "027-千里单骑": "（过五关斩六将）",
            "039-博望坡": "（火烧博望坡）",
            "041-长坂救主": "（长坂坡、赵云单骑救主）",
            "042-长坂桥": "（张飞大闹长坂桥）",
            "049-赤壁火起": "（火烧赤壁）",
            "050-华容道": "（败走华容道）",
            "067-逍遥津": "（张辽威震逍遥津）",
            "068-甘宁夜袭": "（甘宁百骑劫魏营）",
            "069-许都密谋": "（管辂知机、五臣死节）",
            "070-天荡山": "（张飞取瓦口隘、黄忠夺天荡山）",
            "071-定军山": "（黄忠斩夏侯渊、赵云汉水救将）",
            "072-争汉中": "（鸡肋、杨修之死）",
            "073-汉中王": "（五虎大将、关羽攻襄阳）",
            "074-水淹七军": "（庞德赴樊城）",
            "075-刮骨与渡江": "（刮骨疗毒、白衣渡江）",
            "076-败走麦城": "（徐晃大战沔水）",
            "077-关公身后": "（玉泉山显圣、关羽之死）",
            "078-曹操终章": "（华佗之死、曹操遗命）",
            "079-七步成诗": "（七步诗、刘封伏法）",
            "080-汉魏更迭": "（曹丕称帝、刘备称帝）",
            "081-先主征吴": "（张飞遇害）",
            "082-吴魏权衡": "（孙权受九锡）",
            "083-陆逊拜将": "（黄忠之死）",
            "084-火烧连营": "（夷陵之战、八阵图）",
            "085-白帝托孤": "（刘备托孤、安居平五路）",
            "086-吴魏交锋": "（秦宓天辩、徐盛破魏）",
            "087-初擒孟获": "（七擒孟获之一）",
            "088-再入南中": "（二擒、三擒孟获）",
            "089-五纵五擒": "（四擒、五擒孟获）",
            "090-七擒孟获": "（六擒、七擒孟获、火烧藤甲）",
            "092-赵云出阵": "（赵子龙力斩五将）",
            "093-姜维归蜀": "（骂死王朗）",
            "095-街亭失守": "（失街亭、空城计）",
            "096-挥泪斩马谡": "（周鲂断发、石亭之战）",
            "097-再出祁山": "（后出师表、赵云之死）",
            "098-陈仓攻守": "（王双之死、孙权称帝）",
            "099-魏军入蜀": "（孔明复任丞相、张苞之死）",
            "100-斗阵仲达": "（武侯斗阵、曹真之死）",
            "101-陇上神计": "（诸葛妆神、张郃之死）",
            "103-上方谷与禳星": "（火烧上方谷、五丈原禳星）",
            "104-五丈原陨星": "（诸葛亮之死、死诸葛走生仲达）",
            "105-锦囊余计": "（魏延之死、承露盘）",
            "106-高平陵之变": "（公孙渊兵败襄平、司马懿诈病）",
            "107-司马氏掌权": "（曹爽之死、姜维兵败牛头山）",
            "108-东吴雪战": "（丁奉东兴雪战、孙权之死、诸葛恪之死）",
            "109-魏帝被废": "（铁笼山受困、曹芳退位）",
            "110-姜维背水": "（文鸯单骑退雄兵、洮西之战、司马师之死）",
            "111-邓艾与姜维": "（段谷失利、诸葛诞起兵）",
            "112-寿春之战": "（于诠死节、姜维取长城）",
            "113-东吴内变": "（孙休继位、丁奉辅政）",
            "114-曹髦之死": "（南阙之变、姜维再北伐）",
            "115-姜维屯田": "（诏班师、沓中屯田）",
            "116-钟会入汉中": "（阳平失守、定军山武侯梦）",
            "117-偷渡阴平": "（江油失守、诸葛瞻战死绵竹）",
            "118-蜀汉归降": "（北地王之恸、二士争功）",
            "119-魏晋易代": "（姜维之死、乐不思蜀、晋代魏）",
            "120-三分归一": "（荐杜预、孙皓归降、天下一统）",
        }
        alias = story_aliases.get(md.stem, "")
        index.append(f"- [{md.stem.replace('-', ' ',1)}]({rel_path(md,out)}){alias} · [阅读版 PDF（180 DPI）]({rel_path(md.parent/'pdf'/(md.stem+'.pdf'),out)})")
    index.extend(["","后续各集制作并验收后逐集添加。",""])
    (out/"README.md").write_text("\n".join(index),encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--volume",required=True)
    p.add_argument("--episode",required=True)
    p.add_argument("--title",required=True)
    a=p.parse_args()
    archive(a.root.resolve(),a.volume,a.episode,a.title)
