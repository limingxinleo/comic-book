#!/usr/bin/env python3
"""Build a verified 10-episode 300 DPI volume and 11 release PDFs.

No release mutations. Pinned source archives are restored when required. Run only on an accepted volume source commit; the checksums are recorded at each episode's independent print QA.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import fitz
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent.parent / "scripts"))
from check_v2_story_acceptance import validate as validate_story
from hydrate_v2_episode import hydrate
FONT_SHA = "b76b0433203017ca80401b2ee0dd69350349871c4b19d504c34dbdd80541690a"
VOLUMES = ["星落江湖", "智取生辰纲", "武松行侠", "江州聚义", "三打祝家庄", "群雄归泊", "义聚梁山", "忠义堂前", "受诏征辽", "北征田虎", "平定王庆", "江南终章"]

def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def page_images(doc):
    result = []
    for page in doc:
        if abs(page.rect.width - 595.276) > .02 or abs(page.rect.height - 841.89) > .02:
            raise ValueError(f"page {page.number + 1} is not A4")
        refs = page.get_images(full=True)
        if len(refs) != 1 or refs[0][2:4] != (2480, 3508):
            raise ValueError(f"page {page.number + 1} is not a single 300 DPI raster")
        result.append(hashlib.sha256(doc.extract_image(refs[0][0])["image"]).hexdigest())
    return result

def archive_reading_check(ep, volume):
    title = ep.name.split("-", 1)[1].removesuffix("-v2")
    source = ep / "tmp/build/reading" / title / "pages"
    target = ROOT / "output" / volume / ep.name / "pages"
    for i in range(1, 13):
        name = f"{i:02}.jpg"
        with Image.open(source / name) as im:
            out = io.BytesIO()
            im.convert("RGB").save(out, format="JPEG", quality=88, subsampling=0, optimize=True)
        if out.getvalue() != (target / name).read_bytes():
            raise ValueError(f"Reading page drift: {ep.name}/{name}")

def volume_spec(number):
    if not 1 <= number <= 12:
        raise ValueError("volume must be 1–12")
    n = f"{number:02}"
    volume = f"{n}-{VOLUMES[number-1]}"
    start = (number - 1) * 10 + 1
    end = number * 10
    checkfile = ROOT / "scripts" / f"volume{n}-print-checksums.json"
    expected = json.loads(checkfile.read_text())
    episodes = sorted(p for p in ROOT.iterdir() if p.is_dir() and
                      re.fullmatch(r"[0-9]{3}-.+-v2", p.name) and start <= int(p.name[:3]) <= end)
    if [int(p.name[:3]) for p in episodes] != list(range(start, end + 1)):
        raise ValueError(f"Missing or duplicate episodes in {volume}: {start:03d}–{end:03d}")
    if set(expected) != {p.name for p in episodes}:
        raise ValueError("Print checksum manifest does not describe exactly the ten episodes")
    for ep in episodes:
        checksums = expected[ep.name]
        if len(checksums) != 12 or not all(isinstance(s, str) and re.fullmatch(r"[0-9a-f]{64}", s) for s in checksums):
            raise ValueError(f"Invalid print checksums: {ep.name}")
        hydrate(ROOT.parent.parent, ep)
        validate_story(ep, checksums)
        reading = ROOT / "output" / volume / (ep.name + ".md")
        if not reading.is_file() or reading.stat().st_size >= 10_000_000:
            raise ValueError(f"Missing or oversized archived reading file: {ep.name}")
        archive = ROOT / "output" / volume / ep.name / "pages"
        if sorted(p.name for p in archive.glob("*.jpg")) != [f"{i:02}.jpg" for i in range(1, 13)]:
            raise ValueError(f"Incomplete archived pages: {ep.name}")
    slugfile = ROOT / "scripts" / f"volume{n}-release-slugs.json"
    mapping = json.loads(slugfile.read_text())
    if set(mapping) != {p.name for p in episodes}:
        raise ValueError("Release slugs must describe exactly the ten episodes")
    slugs = [mapping[p.name] for p in episodes]
    if len(set(slugs)) != 10 or not all(isinstance(s, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", s) for s in slugs):
        raise ValueError("Release slugs must be distinct ASCII lowercase names")
    return n, volume, episodes, expected, slugs

def main(number, font, destination):
    n, volume, episodes, expected, slugs = volume_spec(number)
    font = font.resolve()
    if sha(font) != FONT_SHA:
        raise ValueError("Unexpected Noto Sans CJK 2.004 font bytes")
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    masters = destination.parent / f"print-masters-{n}"
    masters.mkdir(parents=True, exist_ok=False)
    raster_sequence = []
    items = []
    for ep, slug in zip(episodes, slugs):
        subprocess.run(["sh", "scripts/render.sh", "--font", str(font), "--font-index", "2"], cwd=ep, check=True)
        source = ep / "tmp/build/pdf" / (ep.name.split("-", 1)[1].removesuffix("-v2") + ".pdf")
        with fitz.open(source) as doc:
            if len(doc) != 12:
                raise ValueError(f"Page count mismatch: {ep.name}")
            rasters = page_images(doc)
        if rasters != expected[ep.name]:
            raise ValueError(f"300 DPI raster drift: {ep.name}")
        validate_story(ep, rasters)
        archive_reading_check(ep, volume)
        raster_sequence.extend(rasters)
        dest = destination / f"shuihu-{int(ep.name[:3]):03d}-{slug}-a4-300dpi.pdf"
        shutil.copy2(source, dest)
        shutil.copy2(source, masters / (ep.name + ".pdf"))
        items.append({"name": dest.name, "title": ep.name, "pages": 12, "bytes": dest.stat().st_size, "sha256": sha(dest)})
        print(f"Validated {ep.name}: 12 A4 pages and exact raster/reading hashes", flush=True)
    combined = destination / f"shuihu-vol-{n}-a4-300dpi.pdf"
    subprocess.run(["python3", str(ROOT / "scripts/combine_volume.py"), "--root", str(ROOT),
                    "--volume", volume, "--masters", str(masters), "--output", str(combined)], check=True)
    with fitz.open(combined) as doc:
        if len(doc) != 120 or [x[2] for x in doc.get_toc()] != list(range(1, 121, 12)):
            raise ValueError("Combined book page count or bookmarks mismatch")
        if page_images(doc) != raster_sequence:
            raise ValueError("Combined book differs from episode masters")
    title = f"第{number:02}卷 {VOLUMES[number-1]}"
    items.insert(0, {"name": combined.name, "title": title, "pages": 120, "bytes": combined.stat().st_size, "sha256": sha(combined)})
    (destination / "manifest.json").write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n")
    notes = [f"# 水浒传漫画V2 · {title}", "",
             "重制版全10集，共120页。日漫叙事及实际逐页300 DPI栅格均通过V2门槛；本卷以原Tag同名替换；未重制卷保留旧版。A4竖版彩色，300 DPI（2480×3508像素），合订本含10处书签。分集每份12页。",
             "", "打印：A4、实际大小（100%）、双面长边翻转；每集6张纸，整卷60张纸。",
             "", "| 内容 | 文件名 | 页数 |", "| --- | --- | --- |"]
    for item in items:
        notes.append(f"| {item['title']} | `{item['name']}` | {item['pages']} |")
    notes.extend(["", "合订版与十份分集母版逐页栅格哈希一致，并与已验收源文件一致。"])
    (destination / "release-notes.md").write_text("\n".join(notes) + "\n", encoding="utf-8")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--volume", type=int, required=True)
    p.add_argument("--font", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--check-only", action="store_true", help="Validate exact episode range, checksums and archived pages without rendering.")
    a = p.parse_args()
    if a.check_only:
        n, volume, episodes, _, _ = volume_spec(a.volume)
        print(f"Verified {volume}: {episodes[0].name} – {episodes[-1].name}")
    else:
        if not a.font or not a.output:
            p.error("--font and --output are required for rendering")
        main(a.volume, a.font, a.output)
