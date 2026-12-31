#!/usr/bin/env python3
"""Local draft of a fail-closed GitHub Actions archive-publishing helper.
It requires a verified owner-approved archive tag and exact request in git.
Never uses --clobber; verifies downloaded assets against pinned bytes and SHA."""
import argparse, json, os, re, subprocess, tempfile, urllib.request, urllib.error
from pathlib import Path
from source_pack import REPO,TAG,SERIES,HEX,canonical_json,file_sha,deterministic_zip,restore,checked_path
def gh(*args,stdout=True):
 return subprocess.run(["gh",*args],check=True,stdout=subprocess.PIPE if stdout else None).stdout
def fetch_release():
 r=subprocess.run(["gh","release","view",TAG,"--repo",REPO,"--json","tagName,isDraft,title,assets,url"],check=False,text=True,stdout=subprocess.PIPE)
 if r.returncode:raise RuntimeError("Archive tag not present or inaccessible. Owner-approved setup required.")
 j=json.loads(r.stdout)
 if j["tagName"]!=TAG or j["isDraft"] or j["title"]!="漫画V2源图与阅读归档（非打印）":raise RuntimeError("Unexpected archive release identity")
 return j
def api_lookup(path):
 token=os.environ.get("GH_TOKEN"); assert token
 req=urllib.request.Request("https://api.github.com/repos/"+REPO+path,headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
 try:
  with urllib.request.urlopen(req,timeout=30) as resp:return json.load(resp)
 except urllib.error.HTTPError as ex:
  if ex.code==404:return None
  raise
def ensure_release():
 # The owner authorized one dedicated, non-latest archive Release; never mutate
 # a canonical volume tag, an unexpected existing tag, or other releases.
 current=api_lookup("/releases/tags/"+TAG)
 if current is None:
  commit=os.environ.get("GITHUB_SHA","");assert re.fullmatch(r"[a-f0-9]{40}",commit)
  tag=api_lookup("/git/ref/tags/"+TAG)
  if tag is None:
   gh("release","create",TAG,"--repo",REPO,"--target",commit,"--latest=false","--title","漫画V2源图与阅读归档（非打印）","--notes","此Release仅保存原画和180 DPI阅读PDF的无损归档及直接下载；正式每卷原Tag仍仅提供一卷合订和十份300 DPI分集。旧版历史不改。",stdout=False)
  elif tag.get("object",{}).get("sha")==commit:
   gh("release","create",TAG,"--repo",REPO,"--verify-tag","--latest=false","--title","漫画V2源图与阅读归档（非打印）","--notes","此Release仅保存原画和180 DPI阅读PDF的无损归档及直接下载；正式每卷原Tag仍仅提供一卷合订和十份300 DPI分集。",stdout=False)
  else:raise RuntimeError("Archive tag exists at an unexpected commit; no mutation")
 return fetch_release()
def verify_asset(name,pin,expected_bytes,folder):
 r=fetch_release();assets=[x for x in r["assets"] if x["name"]==name]
 if not assets:return False
 if len(assets)!=1 or assets[0]["size"]!=expected_bytes:raise RuntimeError("Existing archive asset conflict: "+name)
 # Verify actual download, not only metadata.
 gh("release","download",TAG,"--repo",REPO,"--pattern",name,"--dir",str(folder),stdout=False)
 p=folder/name
 if p.stat().st_size!=expected_bytes or file_sha(p)!=pin:raise RuntimeError("Downloaded archive asset hash mismatch: "+name)
 return True
def publish(req):
 if req.get("schema")!=1 or req.get("archive_tag")!=TAG:raise ValueError("Wrong request schema/tag")
 m=req["manifest"];s=m["series"];ep=m["episode"];v=m["volume"];mode=m["mode"]
 assert s in SERIES and mode in ("art","art-and-reading") and re.fullmatch(r"[0-9]{3}[^/]+-v2",ep) and re.fullmatch(r"[0-9]{2}[^/]+",v)
 assert req["asset_name"]==f"{s}-v2-{ep[:3]}-{mode}.zip" and HEX.fullmatch(req["pack_sha256"]) and req["pack_bytes"]<2*1024**3
 assert len(set(x["path"] for x in m["files"]))==len(m["files"])
 for x in m["files"]:
  assert checked_path(x["path"],s,ep,v,mode) and re.fullmatch(r"[a-f0-9]{40}",x["git_blob_sha"]) and HEX.fullmatch(x["sha256"]) and 0<x["bytes"]<100*1024**2
 with tempfile.TemporaryDirectory() as t:
  root=Path(t)
  def get(row):
   return gh("api",f"repos/{REPO}/git/blobs/{row['git_blob_sha']}","-H","Accept: application/vnd.github.raw+json")
  pack=root/req["asset_name"]
  pin=deterministic_zip(m,pack,get)
  if pack.stat().st_size!=req["pack_bytes"] or pin!=req["pack_sha256"]:raise RuntimeError("Source pack does not match pinned checksum")
  check=root/"restored";check.mkdir();restore(check,m,pack,pin)
  local=[(pack,pin,pack.stat().st_size)]
  if mode=="art-and-reading":
   reading=req["reading_file"];assert reading in m["files"] and reading["path"].endswith(".pdf")
   assert req["reading_asset_name"]==f"{s}-v2-{ep[:3]}-a4-reading.pdf"
   pf=root/req["reading_asset_name"];pf.write_bytes((check/reading["path"]).read_bytes());local.append((pf,reading["sha256"],reading["bytes"]))
  import shutil
  shutil.rmtree(check)
  ensure_release()
  for p,pin,n in local:
   dest=root/"verify";dest.mkdir(exist_ok=True)
   if not verify_asset(p.name,pin,n,dest):
    gh("release","upload",TAG,str(p),"--repo",REPO,stdout=False)
    if not verify_asset(p.name,pin,n,dest):raise RuntimeError("Upload was not verified")
   (dest/p.name).unlink()
  print("Source pack and reading asset verified",req["asset_name"],req["pack_bytes"],req["pack_sha256"],flush=True)
  if mode=="art-and-reading":print("Verified reading PDF",req["reading_asset_name"],req["reading_file"]["sha256"],flush=True)
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("request",type=Path);a=p.parse_args();assert os.getenv("GITHUB_REPOSITORY")==REPO,"Not authorized Actions repository";publish(json.loads(a.request.read_text()))
