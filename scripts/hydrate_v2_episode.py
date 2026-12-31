#!/usr/bin/env python3
"""Hydrate a V2 episode from its immutable-by-checksum archive descriptor.
No archive creation; fails closed on URL, size, SHA and file path mismatch."""
import argparse,json,re,tempfile,urllib.request
from pathlib import Path
from source_pack import SERIES,TAG,REPO,file_sha,restore,HEX,checked_path
def hydrate(repo_root,ep):
 root=Path(repo_root).resolve();ep=Path(ep).resolve();p=ep/"source-pack.json"
 if not p.exists():return False
 req=json.loads(p.read_text(encoding="utf-8"));m=req["manifest"];series=m["series"];episode=m["episode"];volume=m["volume"];mode=m["mode"]
 assert req["schema"]==1 and req["archive_tag"]==TAG and series in SERIES
 assert ep==root/SERIES[series]/"修订"/episode
 expected=f"{series}-v2-{episode[:3]}-{mode}.zip"
 assert req["asset_name"]==expected and HEX.fullmatch(req["pack_sha256"]) and 0<req["pack_bytes"]<2*1024**3
 if all(checked_path(x["path"],series,episode,volume,mode) and (root/x["path"]).is_file() and file_sha(root/x["path"])==x["sha256"] for x in m["files"]):
  return True
 url=f"https://github.com/{REPO}/releases/download/{TAG}/{expected}"
 with tempfile.TemporaryDirectory(prefix="comic-hydrate-") as t:
  dest=Path(t)/expected
  with urllib.request.urlopen(url,timeout=90) as resp,dest.open("wb") as out:
   while True:
    b=resp.read(1024*1024)
    if not b:break
    out.write(b)
    if out.tell()>req["pack_bytes"]:raise ValueError("Archive larger than checksum-pinned request")
  assert dest.stat().st_size==req["pack_bytes"]
  restore(root,m,dest,req["pack_sha256"])
 return True
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("repo_root",type=Path);p.add_argument("episode",type=Path);a=p.parse_args();print("hydrated" if hydrate(a.repo_root,a.episode) else "ordinary source tree")
