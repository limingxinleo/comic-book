#!/usr/bin/env python3
"""Combine a complete ten-episode volume into bookmarked A4 PDF, preserving each cover."""
import argparse
from pathlib import Path
import re
import fitz

W,H=595.276,841.89

def combine(root, volume, destination, masters=None):
    if not re.fullmatch(r"[0-9]{2}-.+",volume) or "/" in volume or "\\" in volume:
        raise ValueError("Invalid volume")
    num=int(volume[:2]);start=(num-1)*10+1
    pdfs=sorted((masters if masters is not None else root/"output"/volume/"pdf").glob("[0-9][0-9][0-9]-*.pdf"))
    if [int(p.name[:3]) for p in pdfs]!=list(range(start,start+10)):
        raise ValueError("Volume must have all ten distinct episode PDFs")
    if destination.exists(): raise FileExistsError("Do not overwrite an existing volume")
    destination.parent.mkdir(parents=True,exist_ok=True)
    bookmarks=[]; page_count=0
    with fitz.open() as combined:
        for path in pdfs:
            with fitz.open(path) as item:
                if len(item)<2 or any(abs(p.rect.width-W)>.02 or abs(p.rect.height-H)>.02 for p in item):
                    raise ValueError(f"Invalid A4 episode: {path}")
                bookmarks.append([1,path.stem,len(combined)+1])
                combined.insert_pdf(item); page_count+=len(item)
        combined.set_toc(bookmarks)
        combined.set_metadata({"title":f"唐诗三百首 第{num:02}卷 {volume[3:]}","subject":"10集彩色A4漫画"})
        combined.save(destination,garbage=4,deflate=True)
    with fitz.open(destination) as check:
        if len(check)!=page_count or check.get_toc()!=bookmarks or any(abs(p.rect.width-W)>.02 or abs(p.rect.height-H)>.02 for p in check):
            raise ValueError("Final volume page count, paper size, or bookmarks mismatched")
    print(f"{destination}: {page_count} pages, 10 bookmarks")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--volume",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--masters",type=Path,help="Directory containing the ten original 300 DPI episode print PDFs")
    a=p.parse_args();combine(a.root.resolve(),a.volume,a.output.resolve(),a.masters.resolve() if a.masters else None)

