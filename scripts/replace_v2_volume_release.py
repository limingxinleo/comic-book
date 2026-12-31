#!/usr/bin/env python3
"""Replace one authorized legacy volume only after all V2 staged assets are verified.

The user's 2026-12-31 07:55 +08 instruction authorizes deletion and same-name
replacement of each old volume tag/release only after its complete V2 volume QA.
No other ref, release, or V1 source file is modified.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO="limingxinleo/comic-book"
ROOT=Path(__file__).resolve().parent.parent
SERIES={"sanguo":"三国演义","shuihu":"水浒传"}
SHA=re.compile(r"[a-f0-9]{40}")
DIGEST=re.compile(r"sha256:[a-f0-9]{64}")

def command(*args, check=True):
    r=subprocess.run(args,text=True,capture_output=True,check=False)
    if check and r.returncode:
        raise RuntimeError(f"Action failed: {args[0]} {args[1:3]} ({r.returncode}): {r.stderr[:500]}")
    return r

def api(path, method="GET", *fields, allow404=False):
    r=command("gh","api","--method",method,f"repos/{REPO}/{path}",*fields,check=False)
    if r.returncode:
        if allow404 and "HTTP 404" in r.stderr:
            return None
        raise RuntimeError(f"GitHub API {method} {path} failed: {r.stderr[:500]}")
    return json.loads(r.stdout) if r.stdout.strip() else True

def git(*args):
    return command("git",*args).stdout.strip()

def tag_sha(tag):
    data=api(f"git/ref/tags/{tag}",allow404=True)
    return None if data is None else data["object"]["sha"]

def create_tag(tag,sha):
    if tag_sha(tag)==sha:return
    if tag_sha(tag) is not None:raise ValueError("Unexpected existing tag; refusing replacement")
    api("git/refs","POST","-f",f"ref=refs/tags/{tag}","-f",f"sha={sha}")
    if tag_sha(tag)!=sha:raise ValueError("New tag not verified")

def leased_delete_tag(tag,oldsha):
    actual=tag_sha(tag)
    if actual is None:return
    if actual!=oldsha:raise ValueError("Unexpected tag head; refusing deletion")
    if git("remote","get-url","origin").rstrip("/") not in {f"https://github.com/{REPO}",f"https://github.com/{REPO}.git"}:
        raise ValueError("Wrong origin")
    command("gh","auth","setup-git")
    # Exact lease protects against a concurrent tag move.
    command("git","push",f"--force-with-lease=refs/tags/{tag}:{oldsha}","origin",f":refs/tags/{tag}")
    if tag_sha(tag) is not None:raise ValueError("Deleted tag still present")

def preflight_delete_tag(tag,oldsha):
    if tag_sha(tag)!=oldsha:raise ValueError("Tag changed before replacement preflight")
    if git("remote","get-url","origin").rstrip("/") not in {f"https://github.com/{REPO}",f"https://github.com/{REPO}.git"}:
        raise ValueError("Wrong origin")
    command("gh","auth","setup-git")
    command("git","push","--dry-run",f"--force-with-lease=refs/tags/{tag}:{oldsha}","origin",f":refs/tags/{tag}")

def old_assets(rows):
    vals=[]
    for a in rows:
        digest=a.get("digest")
        if not isinstance(digest,str) or not DIGEST.fullmatch(digest) or a.get("state")!="uploaded":
            raise ValueError("Unexpected or incomplete legacy asset metadata")
        vals.append({"name":a["name"],"size":int(a["size"]),"digest":digest})
    return sorted(vals,key=lambda a:a["name"])

def validate_legacy_record(record,expected_names):
    if set(record)!={"tag_sha","release_id","assets"} or not SHA.fullmatch(record.get("tag_sha","")):
        raise ValueError("Missing exact original tag/release snapshot")
    if type(record.get("release_id")) is not int or record["release_id"]<=0:raise ValueError("Invalid legacy release numeric ID")
    assets=record["assets"]
    if len(assets)!=11 or {a["name"] for a in assets}!=set(expected_names):
        raise ValueError("Canonical legacy names do not match the verified new 11 PDFs")
    if any(set(a)!={"name","size","digest"} or type(a["size"]) is not int or a["size"]<=0 or not DIGEST.fullmatch(a["digest"]) for a in assets):
        raise ValueError("Invalid legacy asset snapshot")
    return sorted(assets,key=lambda a:a["name"])

def run(series,volume,folder):
    if os.environ.get("GITHUB_REPOSITORY")!=REPO or os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise ValueError("Only explicit V2 release-request commits on authorized main can replace a tag")
    n=f"{volume:02d}"
    if not 1<=volume<=12:raise ValueError("Out of scope")
    tag=f"{series}-vol-{n}"
    stage=f"{series}-v2-stage-vol-{n}"
    request_path=f"{SERIES[series]}/修订/scripts/release-requests/volume{n}.json"
    msg=f"Replace verified V2 volume {n} ({tag})"
    if git("log","-1","--format=%B")!=msg or git("-c","core.quotepath=false","diff","--name-status","HEAD^","HEAD")!=f"A\t{request_path}":
        raise ValueError("Expected one exact authorized replacement-request commit")
    request=json.loads(Path(request_path).read_text())
    if set(request)!={"volume","verified_source_commit","legacy"} or request["volume"]!=volume or request["verified_source_commit"]!=git("rev-parse","HEAD^"):
        raise ValueError("Wrong request or accepted-parent commit")
    commit=git("rev-parse","HEAD")
    sys.path.insert(0,str(ROOT/SERIES[series]/"修订/scripts"))
    from publish_volume_assets import verify_local,fetch_release,verify_remote_assets,run_gh
    from prepare_volume_release import VOLUMES
    expected,manifest=verify_local(volume,folder) # Repeats V2 gate and validates local exact rasters.
    legacy=request["legacy"]
    snapshot=validate_legacy_record(legacy,expected)
    live_tag=tag_sha(tag)
    if live_tag not in {None,legacy["tag_sha"],commit}:
        raise ValueError("Original tag moved since snapshot; not authorized to delete unexpected ref")
    current=fetch_release(tag)
    # A completed replacement, or its retagged draft, can resume idempotently.
    if live_tag==commit and current:
        verify_remote_assets(tag,current,expected,require_all=True)
        if current["isDraft"]:
            run_gh("release","edit",tag,"--draft=false","--verify-tag")
        final=fetch_release(tag)
        if final is None or final["isDraft"]:raise ValueError("Canonical V2 release not verified")
        verify_remote_assets(tag,final,expected,require_all=True)
        if tag_sha(stage)==commit and fetch_release(stage) is None:leased_delete_tag(stage,commit)
        print("Verified same-name V2 replacement:",final["url"])
        return
    # An immutable GitHub release tag cannot be recreated after deleting the release.
    # Fail closed on an unknown flag before staging, and recheck just before deletion.
    early=api(f"releases/{legacy['release_id']}",allow404=True)
    if early is not None and early.get("immutable") is not False:
        raise ValueError("Legacy release is immutable or immutability unknown; canonical tag cannot safely be reused")
    # Create a temporary exact commit tag and private draft; OLD release remains untouched.
    create_tag(stage,commit)
    new=fetch_release(stage)
    if new is None:
        run_gh("release","create",stage,"--draft","--verify-tag","--title",f"{SERIES[series]} V2 · 第{n}卷 {VOLUMES[volume-1]}","--notes-file",str(folder/"release-notes.md"))
        new=fetch_release(stage)
    if new is None or not new["isDraft"] or tag_sha(stage)!=commit:
        raise ValueError("Missing or unexpected draft staging release")
    existing=verify_remote_assets(stage,new,expected,require_all=False)
    missing=[str(folder/k) for k in expected if k not in existing]
    if missing:run_gh("release","upload",stage,*missing)
    new=fetch_release(stage)
    if new is None or not new["isDraft"]:raise ValueError("Staging draft verification failed")
    verified=verify_remote_assets(stage,new,expected,require_all=True)
    for k in set(verified)-set(existing):
        if verified[k]["size"]!=manifest[k]["bytes"] or verified[k]["digest"]!="sha256:"+manifest[k]["sha256"]:
            raise ValueError("Fresh staging asset differs from local manifest")
    # ONLY after all 11 new PDFs have actually been downloaded and raster-checked.
    # Inspect the known exact legacy release by immutable numeric ID.
    old=api(f"releases/{legacy['release_id']}",allow404=True)
    actual=api(f"releases/tags/{tag}",allow404=True)
    if old is not None:
        if old.get("immutable") is not False or (actual is not None and actual.get("immutable") is not False):
            raise ValueError("Legacy release is immutable or immutability unknown; refusing deletion")
        if old["id"]!=legacy["release_id"] or old["tag_name"]!=tag or old["draft"] or old_assets(old["assets"])!=snapshot:
            raise ValueError("Legacy release changed since snapshot. Refusing deletion.")
        if actual is None or actual["id"]!=old["id"] or tag_sha(tag) not in {legacy["tag_sha"],None}:
            raise ValueError("Legacy release/tag identity mismatch. Refusing deletion.")
        if tag_sha(tag)==legacy["tag_sha"]:preflight_delete_tag(tag,legacy["tag_sha"])
        api(f"releases/{old['id']}","DELETE")
        if api(f"releases/{old['id']}",allow404=True) is not None:
            raise ValueError("Legacy release deletion not verified")
    elif actual is not None:
        raise ValueError("Original release missing but another release occupies canonical name")
    if tag_sha(tag)==legacy["tag_sha"]:leased_delete_tag(tag,legacy["tag_sha"])
    create_tag(tag,commit)
    # Retarget exactly the already-verified draft; do not re-upload or replace files.
    run_gh("release","edit",stage,"--tag",tag,"--verify-tag","--draft")
    final=fetch_release(tag)
    if final is None or not final["isDraft"] or tag_sha(tag)!=commit:raise ValueError("Retargeted draft not verified")
    uploaded=verify_remote_assets(tag,final,expected,require_all=True)
    for k in verified:
        if uploaded[k]["size"]!=verified[k]["size"] or uploaded[k]["digest"]!=verified[k]["digest"]:
            raise ValueError("Retargeted asset differs from verified staging PDF")
    run_gh("release","edit",tag,"--draft=false","--verify-tag")
    final=fetch_release(tag)
    if final is None or final["isDraft"] or tag_sha(tag)!=commit:
        raise ValueError("Published replacement unverified")
    verify_remote_assets(tag,final,expected,require_all=True)
    if tag_sha(stage)==commit and fetch_release(stage) is None:leased_delete_tag(stage,commit)
    print("Verified same-name V2 replacement:",final["url"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--series",choices=sorted(SERIES),required=True)
    p.add_argument("--volume",type=int,required=True)
    p.add_argument("--folder",type=Path,required=True)
    a=p.parse_args();run(a.series,a.volume,a.folder.resolve())
