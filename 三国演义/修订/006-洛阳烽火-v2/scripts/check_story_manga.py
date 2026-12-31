#!/usr/bin/env python3
"""Reject dialogue-free captions masquerading as story manga; visual review still required."""
from pathlib import Path
import argparse, json, re
def review(path):
    pages=[]
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        f=raw.strip().split(maxsplit=1)
        if not f or f[0].startswith("#"): continue
        op=f[0]
        if op in ("封面","页"):
            pages.append({"type":op,"title":f[1] if len(f)>1 else "", "line":number,"dialogue":0,"narration":0,"dialogue_chars":0,"narration_chars":0,"art":0})
        elif pages and op in ("话","叙","格"):
            p=pages[-1]
            if op=="格": p["art"]+=1
            elif op=="话":
                fields=raw.strip().split(maxsplit=6)
                if len(fields)!=7 or not fields[5] or not fields[6]: raise ValueError(f"invalid bubble at line {number}")
                p["dialogue"]+=1; p["dialogue_chars"]+=len(re.sub(r"[\s/，。！？、；：]", "",fields[6]))
            else:
                fields=raw.strip().split(maxsplit=3)
                if len(fields)!=4: raise ValueError(f"invalid narration at line {number}")
                p["narration"]+=1; p["narration_chars"]+=len(re.sub(r"[\s/，。！？、；：]", "",fields[3]))
    body=[p for p in pages if p["type"]=="页"]
    num=len(body);spoken=sum(p["dialogue"] for p in body);narr=sum(p["narration"] for p in body);with_dialogue=sum(p["dialogue"]>0 for p in body);dc=sum(p["dialogue_chars"] for p in body);nc=sum(p["narration_chars"] for p in body)
    fail=[]
    if num!=11: fail.append(f"expected 11 body pages, got {num}")
    if with_dialogue<8: fail.append(f"dialogue on only {with_dialogue}/11 body pages")
    if spoken<22:fail.append(f"only {spoken} dialogue bubbles (minimum 22)")
    if narr>11:fail.append(f"{narr} narration boxes (maximum 11)")
    if dc<2*nc:fail.append(f"spoken vs narration characters {dc}:{nc} (minimum 2:1)")
    return {"storyboard":path.name,"body_pages":num,"bubbles":spoken,"narrations":narr,"pages_with_dialogue":with_dialogue,"dialogue_chars":dc,"narration_chars":nc,"page_breakdown":body,"failures":fail,"mechanical_pass":not fail,"manual_visual_review_required":True}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("storyboard",type=Path);a=p.parse_args();r=review(a.storyboard);print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(0 if r["mechanical_pass"] else 1)

