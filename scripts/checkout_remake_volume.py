#!/usr/bin/env python3
"""Expand sparse checkout to precisely the ten selected V2 episodes and one reading volume."""
import argparse,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
SERIES={"sanguo":"三国演义","shuihu":"水浒传"}
def expand(series,volume):
    n=int(volume)
    if not 1 <= n <= 12: raise ValueError("Invalid volume")
    prefix=SERIES[series]+"/修订"
    sys.path.insert(0,str(ROOT/prefix/"scripts"))
    from prepare_volume_release import VOLUMES
    raw=subprocess.check_output(["git","ls-tree","-d","--name-only","-z","HEAD",prefix+"/"],cwd=ROOT)
    dirs=raw.decode().split("\0")
    accepted=sorted(x for x in dirs if re.fullmatch(r"[0-9]{3}-.+-v2",x.rsplit("/",1)[-1]) and (n-1)*10+1<=int(x.rsplit("/",1)[-1][:3])<=n*10)
    if [int(x.rsplit("/",1)[-1][:3]) for x in accepted]!=list(range((n-1)*10+1,n*10+1)):
      raise ValueError("Missing or duplicate V2 episodes in accepted commit")
    output=prefix+"/output/"+f"{n:02d}-{VOLUMES[n-1]}"
    subprocess.run(["git","sparse-checkout","add",*accepted,output],cwd=ROOT,check=True)
    print("Expanded precisely selected V2 source and reading volume:",prefix,n)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--series",choices=SERIES,required=True);p.add_argument("--volume",type=int,required=True);a=p.parse_args();expand(a.series,a.volume)
