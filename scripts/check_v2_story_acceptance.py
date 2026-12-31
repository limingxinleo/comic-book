#!/usr/bin/env python3
"""Hard gate for V2 plot manga; verifies the committed human visual record is tied to exact rasters.

The gate cannot perform aesthetic/visual human judgment; it refuses absent, stale,
or incomplete records, and rejects deficient storyboards using the approved checker.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).resolve().parent.parent / ".agents/skills/a4-story-comic/assets/check_story_manga.py"
APPROVED_SAMPLE = "a0884a96f133cc6a396589a05d8c874c5c7b4c88"
HASH_RE = re.compile(r"[0-9a-f]{64}")

def validate(ep, expected=None):
    ep = Path(ep).resolve()
    if not re.fullmatch(r"[0-9]{3}-.+-v2", ep.name):
        raise ValueError("V2 episode directory required")
    storyboard = ep / "分镜.txt"
    result = subprocess.run([sys.executable, str(CHECKER), str(storyboard)],
                            text=True, capture_output=True, check=False)
    if result.returncode:
        raise ValueError(f"{ep.name}: mechanical story gate failed: {result.stdout[-2000:]} {result.stderr[-500:]}")
    mechanical = json.loads(result.stdout)
    if not mechanical.get("mechanical_pass"):
        raise ValueError("Mechanical report is not a pass")
    acceptance = json.loads((ep / "日漫分镜验收.json").read_text(encoding="utf-8"))
    if acceptance.get("schema_version") != 2 or acceptance.get("episode") != ep.name:
        raise ValueError("Wrong V2 visual-review identity")
    if acceptance.get("approved_sample_commit") != APPROVED_SAMPLE:
        raise ValueError("Wrong approved V2 sample")
    if acceptance.get("storyboard_sha256") != hashlib.sha256(storyboard.read_bytes()).hexdigest():
        raise ValueError("Stale storyboard visual-review record")
    if acceptance.get("independent_rebuild_matches") is not True or acceptance.get("root_reviewed") is not True:
        raise ValueError("Independent print QA or root actual-page review has not been accepted")
    if not isinstance(acceptance.get("reviewer"), str) or not acceptance["reviewer"].strip():
        raise ValueError("Missing visual reviewer description")
    pages = acceptance.get("pages")
    if not isinstance(pages, list) or len(pages) != 12 or [x.get("page") for x in pages] != list(range(1, 13)):
        raise ValueError("Visual review must cover all 12 pages in order")
    # V2 paints individual panels, rather than reusing a single flattened story page.
    # Verify that the visible panel count claimed in the human record matches
    # independent panel directives and that each referenced art file is unique.
    panel_ids=[]
    panel_counts=[]
    for raw in storyboard.read_text(encoding="utf-8-sig").splitlines():
        f=raw.split()
        if not f:continue
        if f[0]=="封面":
            panel_counts.append(1)
            panel_ids.append(f[3])
        elif f[0]=="页":
            panel_counts.append(0)
        elif f[0]=="格":
            panel_counts[-1]+=1
            panel_ids.append(f[1])
    if len(panel_counts)!=12 or len(set(panel_ids))!=len(panel_ids):
        raise ValueError("Missing pages or repeated art identifier in V2 independent panel source")
    source_hashes=[]
    for art_id in panel_ids:
        if not re.fullmatch(r"[A-Za-z0-9_-]+",art_id):
            raise ValueError("Invalid panel art identifier")
        art=ep/"原画"/(art_id+".jpg")
        if not art.is_file():raise ValueError("Missing independent panel art: "+art_id)
        source_hashes.append(hashlib.sha256(art.read_bytes()).hexdigest())
    if len(set(source_hashes))!=len(source_hashes):
        raise ValueError("Duplicated independent panel artwork")
    rasters, layouts = [], set()
    multi = 0
    checks = ("dialogue_tail_checked", "text_checked", "character_continuity_checked", "visual_pass")
    for row in pages:
        i, count, layout = row["page"], row.get("panel_count"), row.get("layout")
        if type(count) is not int or count != panel_counts[i-1] or count < 1 or not isinstance(layout, str) or not layout.strip():
            raise ValueError(f"Missing visual panel count/layout on page {i}")
        if not isinstance(row.get("action_reaction"), str) or len(row["action_reaction"].strip()) < 8:
            raise ValueError(f"Missing page-specific action/reading-order observations on page {i}")
        if any(row.get(key) is not True for key in checks):
            raise ValueError(f"Actual page visual QA did not pass on page {i}")
        digest = row.get("print_sha256")
        if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
            raise ValueError(f"Missing actual 300 DPI raster SHA-256 on page {i}")
        rasters.append(digest)
        if i > 1:
            layouts.add(layout.strip())
            multi += count > 1
    if len(layouts) < 4 or multi < 8:
        raise ValueError("Inadequate actual layout variety/multi-panel narrative")
    if expected is not None and rasters != list(expected):
        raise ValueError("Visual review raster hashes differ from accepted print manifest/rebuild")
    return rasters

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    expected = None if not args.manifest else json.loads(args.manifest.read_text())[args.episode.name]
    print(json.dumps({"episode": args.episode.name, "accepted_rasters": validate(args.episode, expected)}, ensure_ascii=False))
