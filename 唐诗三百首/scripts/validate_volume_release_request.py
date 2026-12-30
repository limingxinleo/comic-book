#!/usr/bin/env python3
"""Read only the exact authorized volume request commit; emit constrained values."""
import json
import os
import re
import subprocess
from pathlib import Path

REPO = "limingxinleo/comic-book"
def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

def validate():
    if os.environ.get("GITHUB_REPOSITORY") != REPO:
        raise ValueError("Wrong repository")
    msg = git("log", "-1", "--format=%B")
    m = re.fullmatch(r"Publish verified volume (0[1-9]|[12][0-9]|3[01]) \(tang-vol-\1\)", msg)
    if not m:
        raise ValueError("Release request commit message does not name one authorized volume")
    n = m.group(1)
    tag = f"tang-vol-{n}"
    if os.environ.get("GITHUB_REF") not in {"refs/heads/main", f"refs/tags/{tag}"}:
        raise ValueError("Wrong branch or tag")
    path = f"唐诗三百首/scripts/release-requests/volume{n}.json"
    # This commit can add only the release request. All accepted chapter source,
    # checksum and publisher files must already exist in its verified parent.
    changed = git("-c", "core.quotepath=false", "diff", "--name-status", "HEAD^", "HEAD")
    if changed != f"A\t{path}":
        raise ValueError("Release request commit must add exactly its one request file")
    request = json.loads(Path(path).read_text())
    if request != {"volume": int(n), "verified_source_commit": git("rev-parse", "HEAD^")}:
        raise ValueError("Release request must pin its fully accepted parent commit")
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        out.write(f"volume={int(n)}\ntag={tag}\n")
    print(f"Validated {tag} at {git('rev-parse', 'HEAD')}; accepted source {request['verified_source_commit']}")

if __name__ == "__main__":
    validate()

