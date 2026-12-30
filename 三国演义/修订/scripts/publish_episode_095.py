#!/usr/bin/env python3
"""Build and publish the user-prioritized 095 V2 standalone; never alter V1."""
import argparse, json, os, re, shutil, subprocess, tempfile
from pathlib import Path
import fitz
from prepare_volume_release import ROOT, FONT_SHA, page_images, sha, archive_reading_check, validate_story
from publish_volume_assets import run_gh, fetch_release, verify_remote_assets

REPO="limingxinleo/comic-book"
TAG="sanguo-v2-ep-095"
ASSET="sanguo-v2-095-jieting-shishou-a4-300dpi.pdf"
EP=ROOT/"095-街亭失守-v2"
REQUEST="三国演义/修订/scripts/release-requests/episode095.json"
MESSAGE="Publish verified V2 episode 095 (sanguo-v2-ep-095)"
def git(*a):
    return subprocess.check_output(["git", *a], text=True).strip()

def validate_request():
    if os.environ.get("GITHUB_REPOSITORY")!=REPO:
        raise ValueError("Wrong repository")
    if os.environ.get("GITHUB_REF") not in {"refs/heads/main",f"refs/tags/{TAG}"}:
        raise ValueError("Wrong ref")
    if git("log","-1","--format=%B")!=MESSAGE:
        raise ValueError("Wrong explicit V2 episode release request")
    if git("-c","core.quotepath=false","diff","--name-status","HEAD^","HEAD")!=f"A\t{REQUEST}":
        raise ValueError("Release request must add only the exact file")
    if json.loads(Path(REQUEST).read_text())!={"episode":95,"verified_source_commit":git("rev-parse","HEAD^")}:
        raise ValueError("Release request must pin accepted parent")

def build(font,folder):
    if sha(font)!=FONT_SHA: raise ValueError("Wrong font")
    expected=validate_story(EP)
    subprocess.run(["sh","scripts/render.sh","--font",str(font),"--font-index","2"],cwd=EP,check=True)
    src=EP/"tmp/build/pdf/街亭失守.pdf"
    with fitz.open(src) as doc:
        if len(doc)!=12 or page_images(doc)!=expected:
            raise ValueError("Standalone print raster drift")
    validate_story(EP,expected)
    archive_reading_check(EP,"10-北伐中原")
    folder.mkdir(parents=True,exist_ok=False)
    p=folder/ASSET
    shutil.copy2(src,p)
    manifest={"name":ASSET,"bytes":p.stat().st_size,"sha256":sha(p),"pages":12}
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2))
    (folder/"release-notes.md").write_text("# 三国演义第095集《街亭失守》V2重制版\n\n12页A4竖版全彩，300 DPI。真实日漫分镜、气泡对白、全页视觉验收及独立栅格重建均已通过。旧版Release与文件未改动；新版第十卷完成后按卷发布。\n")
    return {ASSET:expected},manifest

def publish(folder):
    expected={ASSET:validate_story(EP)}
    p=folder/ASSET
    m=json.loads((folder/"manifest.json").read_text())
    with fitz.open(p) as d:
        if len(d)!=12 or page_images(d)!=expected[ASSET]: raise ValueError("Wrong image rasters")
    if m!={"name":ASSET,"bytes":p.stat().st_size,"sha256":sha(p),"pages":12}:raise ValueError("Wrong manifest")
    if os.environ.get("GITHUB_REPOSITORY")!=REPO: raise ValueError("Wrong repository")
    data=fetch_release(TAG)
    if data is None:
        run_gh("release","create",TAG,"--draft","--verify-tag","--title","三国演义 V2 · 第095集 街亭失守","--notes-file",str(folder/"release-notes.md"))
        data=fetch_release(TAG)
        if data is None:raise RuntimeError("Draft unverified")
    existing=verify_remote_assets(TAG,data,expected,require_all=not data["isDraft"])
    if not data["isDraft"]:
        print("Already published and verified",data["url"]);return
    if ASSET not in existing:
        run_gh("release","upload",TAG,str(p))
    after=fetch_release(TAG)
    if after is None or not after["isDraft"]:raise ValueError("Draft not verified")
    uploaded=verify_remote_assets(TAG,after,expected,require_all=True)
    if ASSET not in existing and (uploaded[ASSET]["size"]!=m["bytes"] or uploaded[ASSET]["digest"]!="sha256:"+m["sha256"]):raise ValueError("New remote PDF differs")
    run_gh("release","edit",TAG,"--draft=false")
    final=fetch_release(TAG)
    if not final or final["isDraft"] or {a["name"] for a in final["assets"]}!={ASSET}:raise ValueError("Published asset set unverified")
    print("Published",final["url"])

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--validate-request",action="store_true");p.add_argument("--font",type=Path);p.add_argument("--folder",type=Path);p.add_argument("--publish",action="store_true");a=p.parse_args()
    if a.validate_request:validate_request()
    elif a.publish:
        if not a.folder: p.error("--folder required")
        publish(a.folder.resolve())
    else:
        if not a.font or not a.folder:p.error("--font and --folder required")
        build(a.font.resolve(),a.folder.resolve())
