#!/usr/bin/env python3
"""Compare reviewed print master to a genuinely empty temporary rebuild.
Run after visual review and before archive; append approved checksum separately."""
import argparse, hashlib, json, shutil, subprocess, tempfile
from pathlib import Path
import fitz
from prepare_volume_release import page_images, sha, FONT_SHA

def main(ep, font):
    ep=ep.resolve(); font=font.resolve()
    if sha(font)!=FONT_SHA:
        raise ValueError("unverified font")
    title=ep.name.split("-",1)[1]
    filename=title+".pdf"
    old=ep/"tmp/build"
    tmp_root=ep/"tmp"
    tmp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="independent-qa-",dir=tmp_root) as tmp:
        work=Path(tmp)
        for directory in ("scripts","原画"):
            shutil.copytree(ep/directory, work/directory)
        shutil.copy2(ep/"分镜.txt",work/"分镜.txt")
        subprocess.run(["sh","scripts/render.sh","--font",str(font),"--font-index","2"],cwd=work,check=True)
        with fitz.open(old/"pdf"/filename) as a, fitz.open(work/"tmp/build/pdf"/filename) as b:
            if len(a)!=12 or len(b)!=12: raise ValueError("expected 12 pages")
            hashes=page_images(a)
            if hashes!=page_images(b): raise ValueError("raster mismatch")
        for i in range(1,13):
            path=Path("reading")/title/"pages"/f"{i:02}.jpg"
            if sha(old/path)!=sha(work/"tmp/build"/path):raise ValueError(f"reading drift: {i}")
    out=ep/"tmp/qa-approved-raster-sha256.json"
    out.write_text(json.dumps({ep.name:hashes},ensure_ascii=False,indent=2)+"\n")
    print(f"Verified 12 A4 300 DPI pages; independent raster and reading checksums match. {out}")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode",type=Path,required=True)
    p.add_argument("--font",type=Path,required=True)
    args=p.parse_args()
    main(args.episode,args.font)
