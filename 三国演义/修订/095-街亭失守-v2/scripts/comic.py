#!/usr/bin/env python3
"""Render the existing Chinese storyboard format on Linux or macOS."""
import argparse
import io
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile

import fitz
from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 595.276, 841.89
INK, PAPER, GOLD, RED = "#1b2030", "#fffaf0", "#e7be77", "#9d3724"
FONT_CANDIDATES = (
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf", 0),
    ("/System/Library/Fonts/PingFang.ttc", 0),
    ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
)
COUNTS = {"封面": 6, "页": 2, "话": 7, "叙": 4, "声": 6}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(s):
    v = float(s)
    require(math.isfinite(v), "数值必须有限")
    return v


def safe_name(s):
    require(s and s not in (".", "..") and "/" not in s and "\\" not in s,
            "书名或图号不能包含路径分隔符")
    return s


def font_choice(path, index):
    if path:
        return str(Path(path).expanduser()), 0 if index is None else index
    for candidate, default_index in FONT_CANDIDATES:
        if Path(candidate).is_file():
            return candidate, default_index if index is None else index
    raise ValueError("找不到中文字体，请安装 Noto Sans CJK SC 或用 --font 指定字体")


def parse(script):
    """Parse with line numbers, rejecting ambiguous/malformed commands."""
    pages = []
    title = None
    for line_no, raw in enumerate(script.read_text(encoding="utf-8-sig").splitlines(), 1):
        fields = raw.split()
        if not fields:
            continue
        cmd = fields[0]
        try:
            if cmd == "格":
                require(len(fields) >= 8, "格指令至少需要三个顶点")
            elif cmd in COUNTS:
                require(len(fields) == COUNTS[cmd], f"{cmd} 指令字段数量错误")
            else:
                raise ValueError(f"未知指令 {cmd}")
            if not pages:
                require(cmd == "封面", "第一条指令必须是封面")
            if cmd == "封面":
                require(not pages, "只能有一个封面")
                title = safe_name(fields[1])
                pages.append([])
            elif cmd == "页":
                pages.append([])
            pages[-1].append((line_no, fields))
        except ValueError as exc:
            raise ValueError(f"{script.name}:{line_no}: {exc}") from exc
    require(pages, "分镜为空")
    return title, pages


class Renderer:
    def __init__(self, work, dpi, font_path, font_index):
        self.work = work
        self.scale = dpi / 72
        self.size = (round(W * self.scale), round(H * self.scale))
        self.font_path = font_path
        self.font_index = font_index
        self.fonts = {}

    def p(self, x, y):
        return round(x * self.scale), round(y * self.scale)

    def box(self, x, y, w, h):
        return (*self.p(x, y), *self.p(x + w, y + h))

    def font(self, size):
        px = max(1, round(size * self.scale))
        if px not in self.fonts:
            self.fonts[px] = ImageFont.truetype(self.font_path, px, index=self.font_index)
        return self.fonts[px]

    def text_size(self, text, size, stroke=0):
        box = self.font(size).getbbox(text, stroke_width=stroke)
        return (box[2] - box[0]) / self.scale, (box[3] - box[1]) / self.scale

    def inside(self, x0, y0, x1, y1):
        require(0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H, "元素超出 A4 页面")

    def text(self, s, x, y, size, fill=INK):
        require(size > 0, "字号必须为正")
        font = self.font(size)
        bbox = font.getbbox(s)
        tw, th = self.text_size(s, size)
        if tw and th:
            self.inside(x - tw / 2, y - th / 2, x + tw / 2, y + th / 2)
        cx, cy = self.p(x, y)
        self.draw.text((cx - (bbox[0] + bbox[2]) / 2, cy - (bbox[1] + bbox[3]) / 2),
                       s, font=font, fill=fill)

    def rect(self, x, y, w, h, fill):
        self.draw.rectangle(self.box(x, y, w, h), fill=fill)

    def art(self, image_id, points, fx, fy, zoom):
        safe_name(image_id)
        require(0 <= fx <= 1 and 0 <= fy <= 1 and zoom >= 1, "焦点必须在 0–1、倍率至少 1")
        require(len(points) >= 3, "分格至少三个顶点")
        xs, ys = zip(*points)
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        self.inside(x0, y0, x1, y1)
        area = sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(points, points[1:] + points[:1]))
        require(abs(area) > 0.001, "分格面积为零")
        left, top, right, bottom = self.box(x0, y0, x1-x0, y1-y0)
        bw, bh = right-left, bottom-top
        require(bw > 0 and bh > 0, "分格像素尺寸过小")
        with Image.open(self.work / "原画" / (image_id + ".jpg")) as src:
            src = ImageOps.exif_transpose(src).convert("RGB")
            iw, ih = src.size
            k = max(bw/iw, bh/ih) * zoom
            require(math.isfinite(k) and k > 0, "倍率过大")
            # Crop before resize: even a very large zoom does not allocate a huge bitmap.
            cw, ch = bw/k, bh/k
            sx = max(0, min(iw-cw, iw*fx-cw/2))
            sy = max(0, min(ih-ch, ih*fy-ch/2))
            piece = src.resize((bw, bh), Image.Resampling.LANCZOS,
                               box=(sx, sy, min(iw, sx+cw), min(ih, sy+ch)))
        mask = Image.new("L", (bw, bh))
        pix = [self.p(*pt) for pt in points]
        ImageDraw.Draw(mask).polygon([(x-left, y-top) for x, y in pix], fill=255)
        self.page.paste(piece, (left, top), mask)
        self.draw.line(pix + pix[:1], fill=INK, width=max(1,round(1.5*self.scale)), joint="curve")

    def balloon(self, x, y, tx, ty, s):
        lines = s.split("/")
        require(all(lines), "对白不能含空行")
        size = 14.5
        a = max(max(self.text_size(t, size)[0] for t in lines)/2 + 17,
                max(map(len, lines))*8.4 + 17)
        b = len(lines)*11 + 14
        self.inside(x-a, y-b, x+a, y+b)
        require(0 <= tx <= W and 0 <= ty <= H, "气泡尖角超出页面")
        width = max(1,round(1.6*self.scale))
        angle = math.atan2((ty-y)/b, (tx-x)/a)
        def edge(d):
            return self.p(x+a*math.cos(angle+d)*.92, y+b*math.sin(angle+d)*.92)
        triangle = [edge(-.15), self.p(tx,ty), edge(.15)]
        # Tail first, then ellipse overlays its base without an interior seam.
        self.draw.polygon(triangle, fill="white", outline=INK, width=width)
        self.draw.ellipse(self.box(x-a,y-b,2*a,2*b),fill="white",outline=INK,width=width)
        # Repaint the outside portion of the tail with its border, hiding the base seam.
        self.draw.polygon(triangle,fill="white")
        self.draw.line(triangle,fill=INK,width=width)
        for i, t in enumerate(lines):
            self.text(t,x,y+(i-(len(lines)-1)/2)*19,size)

    def narration(self, x, y, s):
        lines = s.split("/")
        require(all(lines), "旁白不能含空行")
        w = max(max(self.text_size(t,14)[0] for t in lines)+24,
                max(map(len,lines))*14+24)
        h = len(lines)*20+12
        self.inside(x,y,x+w,y+h)
        self.rect(x,y,w,h,INK)
        self.rect(x,y,3,h,GOLD)
        for i,t in enumerate(lines):
            self.text(t,x+w/2,y+16+20*i,14,PAPER)

    def sound(self,x,y,angle,size,s):
        require(size > 0, "字号必须为正")
        font = self.font(size)
        stroke = max(1,round(size*self.scale*.055))
        bbox = font.getbbox(s,stroke_width=stroke)
        w,h = bbox[2]-bbox[0]+4,bbox[3]-bbox[1]+4
        require(0 < w <= self.size[0] and 0 < h <= self.size[1], "拟声词尺寸过大")
        layer=Image.new("RGBA",(w,h))
        ImageDraw.Draw(layer).text((2-bbox[0],2-bbox[1]),s,font=font,fill=PAPER,
                                  stroke_width=stroke,stroke_fill=INK)
        layer=layer.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
        px,py=self.p(x,y)
        lx,ly=px-layer.width//2,py-layer.height//2
        require(lx>=0 and ly>=0 and lx+layer.width<=self.size[0] and ly+layer.height<=self.size[1],
                "拟声词超出页面")
        self.page.paste(layer,(lx,ly),layer)

    def render(self,title,commands,page_no):
        self.page=Image.new("RGB",self.size,PAPER)
        self.draw=ImageDraw.Draw(self.page)
        for line_no,f in commands:
            try:
                def n(i):
                    return number(f[i])
                cmd=f[0]
                if cmd=="封面":
                    self.art(f[3],[(28,28),(567,28),(567,665),(28,665)],n(4),n(5),1)
                    self.rect(30,662,535,150,INK)
                    self.rect(30,662,535,3,GOLD)
                    self.text(f[2],W/2,698,15,GOLD)
                    label=" ".join(title)
                    size=min(55,480/len(title)/1.3)
                    while self.text_size(label,size)[0]>500 and size>1:
                        size*=.95
                    self.text(label,W/2,753,size,PAPER)
                elif cmd=="页":
                    self.text(title,82,27,11,RED)
                    self.rect(143,27,310,.65,"#cdbca3")
                    self.text(f[1],513,27,11)
                    self.text(f"◆   样板 {page_no-1:02d}   ◆",W/2,819,11,RED)
                elif cmd=="格":
                    pts=[tuple(number(v) for v in p.split(",")) for p in f[5:]]
                    require(all(len(p)==2 for p in pts),"顶点格式必须为 x,y")
                    self.art(f[1],pts,n(2),n(3),n(4))
                elif cmd=="话":
                    self.balloon(n(1),n(2),n(3),n(4),f[6])
                elif cmd=="叙":
                    self.narration(n(1),n(2),f[3])
                elif cmd=="声":
                    self.sound(n(1),n(2),n(3),n(4),f[5])
            except (ValueError,OSError) as exc:
                raise ValueError(f"分镜.txt:{line_no}: {exc}") from exc
        return self.page


def build(work, dpi, font_path, font_index):
    title,pages=parse(work/"分镜.txt")
    renderer=Renderer(work,dpi,font_path,font_index)
    tmp=work/"tmp"
    tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="comic-",dir=tmp) as staging:
        stage=Path(staging)
        preview=stage/"预览"
        reading=stage/"reading"
        pictures=reading/"pages"
        preview.mkdir()
        pictures.mkdir(parents=True)
        pdf_path=stage/(title+".pdf")
        md_path=reading/(title+".md")
        with fitz.open() as pdf:
            for i,commands in enumerate(pages,1):
                im=renderer.render(title,commands,i)
                encoded=io.BytesIO()
                im.save(encoded,format="JPEG",quality=95,subsampling=0)
                page=pdf.new_page(width=W,height=H)
                page.insert_image(page.rect,stream=encoded.getvalue())
                thumb=im.resize((900,1273),Image.Resampling.LANCZOS)
                thumb.save(preview/f"{i:02}.png")
                thumb.save(pictures/f"{i:02}.jpg",quality=90,subsampling=0)
            pdf.set_metadata({"title":title})
            pdf.save(pdf_path,garbage=4,deflate=True)
        md_path.write_text("# "+title+"\n\n"+"".join(
            f"![第{i}页](pages/{i:02}.jpg)\n\n" for i in range(1,len(pages)+1)),encoding="utf-8")
        require(md_path.stat().st_size<10_000_000,"Markdown 超出 10 MB")
        with fitz.open(pdf_path) as check:
            require(len(check)==len(pages),"PDF 页数不符")
            require(all(abs(p.rect.width-W)<.02 and abs(p.rect.height-H)<.02 for p in check),"PDF 纸型不符")
        require(all((pictures/f"{i:02}.jpg").is_file() for i in range(1,len(pages)+1)),
                "阅读版配图不完整")
        out=tmp/"build"/"pdf"
        out.mkdir(parents=True,exist_ok=True)
        os.replace(pdf_path,out/pdf_path.name)
        # Only replace generated previews/reading folder after all rendering succeeds.
        for src,dst in [(preview,tmp/"预览"),(reading,tmp/"build"/"reading"/title)]:
            dst.parent.mkdir(parents=True,exist_ok=True)
            if dst.exists():
                shutil.rmtree(dst)
            shutil.move(str(src),str(dst))
    print(f"A4 · {len(pages)} 页")
    print(f"PDF: tmp/build/pdf/{title}.pdf")
    print(f"Markdown: tmp/build/reading/{title}/{title}.md ({(tmp/'build'/'reading'/title/(title+'.md')).stat().st_size} bytes)")
    return len(pages)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir",type=Path,default=Path.cwd())
    parser.add_argument("--dpi",type=int,default=300)
    parser.add_argument("--font",default=os.environ.get("COMIC_FONT"))
    parser.add_argument("--font-index",type=int,default=None)
    args=parser.parse_args()
    try:
        require(72<=args.dpi<=600,"DPI 必须在 72–600")
        path,index=font_choice(args.font,args.font_index)
        build(args.work_dir.resolve(),args.dpi,path,index)
    except (ValueError,OSError) as exc:
        print(f"构建失败: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())

