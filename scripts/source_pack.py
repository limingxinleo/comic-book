#!/usr/bin/env python3
"""Checksum-pinned lossless original/reading asset transport. Local prototype.
It writes no refs and does not publish an archive."""
import argparse, hashlib, json, re, shutil, tempfile, urllib.request, zipfile
from pathlib import Path, PurePosixPath
REPO="limingxinleo/comic-book"
TAG="comic-source-v2"
SERIES={"sanguo":"三国演义","shuihu":"水浒传"}
HEX=re.compile(r"^[0-9a-f]{64}$")
def sha(data):return hashlib.sha256(data).hexdigest()
def file_sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
def git_sha(b):return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def canonical_json(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
def checked_path(path,series,episode,volume,mode):
 book=SERIES[series];ep=f"{book}/修订/{episode}/原画/"
 output=f"{book}/修订/output/{volume}/"
 if re.fullmatch(re.escape(ep)+r"[A-Za-z0-9_-]+\.jpg",path):return True
 if mode=="art-and-reading" and (re.fullmatch(re.escape(output+episode+"/pages/")+r"(?:0[1-9]|1[0-2])\.jpg",path) or path==output+"pdf/"+episode+"-a4-reading.pdf"):return True
 return False
def manifest_for(root,series,episode,volume,mode):
 assert series in SERIES and mode in ("art","art-and-reading")
 assert re.fullmatch(r"[0-9]{3}[^/]+-v2",episode)
 assert re.fullmatch(r"[0-9]{2}[^/]+",volume)
 book=SERIES[series];ep=root/book/"修订"/episode;out=root/book/"修订"/"output"/volume
 files=list(sorted((ep/"原画").glob("*.jpg")))
 assert 35<=len(files)<=60
 if mode=="art-and-reading":
  files+=list(sorted((out/episode/"pages").glob("*.jpg")));files+=[out/"pdf"/(episode+"-a4-reading.pdf")]
  assert len(list((out/episode/"pages").glob("*.jpg")))==12
 rows=[]
 for p in files:
  key=p.relative_to(root).as_posix();assert checked_path(key,series,episode,volume,mode)
  data=p.read_bytes();rows.append({"path":key,"bytes":len(data),"sha256":sha(data),"git_blob_sha":git_sha(data)})
 rows.sort(key=lambda x:x["path"])
 return {"schema":1,"series":series,"episode":episode,"volume":volume,"mode":mode,"files":rows}
def deterministic_zip(manifest,destination,fetch):
 with zipfile.ZipFile(destination,"w",compression=zipfile.ZIP_STORED) as z:
  for row in manifest["files"]:
   p=row["path"];assert checked_path(p,manifest["series"],manifest["episode"],manifest["volume"],manifest["mode"])
   data=fetch(row);assert len(data)==row["bytes"] and sha(data)==row["sha256"] and git_sha(data)==row["git_blob_sha"]
   info=zipfile.ZipInfo(p,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.external_attr=0o100644<<16;z.writestr(info,data)
  info=zipfile.ZipInfo("source-pack-manifest.json",(2020,1,1,0,0,0));info.external_attr=0o100644<<16;z.writestr(info,canonical_json(manifest))
 return file_sha(destination)
def restore(root,manifest,archive,pin):
 assert file_sha(archive)==pin
 with zipfile.ZipFile(archive) as z:
  assert z.testzip() is None
  assert json.loads(z.read("source-pack-manifest.json"))==manifest
  files=manifest["files"];assert len(z.namelist())==len(files)+1 and set(z.namelist())=={x["path"] for x in files}|{"source-pack-manifest.json"}
  for row in files:
   p=row["path"];assert checked_path(p,manifest["series"],manifest["episode"],manifest["volume"],manifest["mode"])
   data=z.read(p);assert len(data)==row["bytes"] and sha(data)==row["sha256"] and git_sha(data)==row["git_blob_sha"]
   dest=root/p;assert dest.resolve().is_relative_to(root.resolve());dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert file_sha(dest)==row["sha256"],"Conflicting source file: "+p
   else:
    tmp=dest.with_suffix(dest.suffix+".restoring");tmp.write_bytes(data);tmp.rename(dest)
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("series",choices=SERIES);p.add_argument("episode");p.add_argument("volume");p.add_argument("mode",choices=("art","art-and-reading"));p.add_argument("out",type=Path);a=p.parse_args()
 a.out.mkdir(parents=True,exist_ok=True);m=manifest_for(a.root,a.series,a.episode,a.volume,a.mode)
 name=f"{a.series}-v2-{a.episode[:3]}-{a.mode}.zip";archive=a.out/name;digest=deterministic_zip(m,archive,lambda r:(a.root/r["path"]).read_bytes());req={"schema":1,"archive_tag":TAG,"asset_name":name,"pack_sha256":digest,"pack_bytes":archive.stat().st_size,"manifest":m}
 if a.mode=="art-and-reading":
  req["reading_asset_name"]=f"{a.series}-v2-{a.episode[:3]}-a4-reading.pdf"
  req["reading_file"]=next(x for x in m["files"] if x["path"].endswith(".pdf"))
 (a.out/"source-pack.json").write_text(json.dumps(req,ensure_ascii=False,indent=2)+"\n")
 with tempfile.TemporaryDirectory(dir=a.out) as x:
  restore(Path(x),m,archive,digest);assert all(file_sha(Path(x)/r["path"])==r["sha256"] for r in m["files"])
 print(name,archive.stat().st_size,digest,len(m["files"]),"exact restore verified")
