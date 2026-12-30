#!/usr/bin/env python3
"""Publish one verified volume to its exact GitHub tag, resuming drafts safely."""
import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import fitz
from prepare_volume_release import page_images, sha, volume_spec, VOLUMES

REPO = "limingxinleo/comic-book"

def run_gh(*args, check=True):
    result = subprocess.run(["gh", *args, "--repo", REPO], check=False, text=True, capture_output=True)
    if check and result.returncode:
        raise RuntimeError(f"GitHub CLI failed ({result.returncode}): {result.stderr.strip()[:2000]}")
    return result

def expected_assets(number):
    n, volume, episodes, expected, slugs = volume_spec(number)
    assets = {}
    concatenated = []
    for ep, slug in zip(episodes, slugs):
        hashes = expected[ep.name]
        assets[f"sanguo-{int(ep.name[:3]):03d}-{slug}-a4-300dpi.pdf"] = hashes
        concatenated.extend(hashes)
    assets[f"sanguo-vol-{n}-a4-300dpi.pdf"] = concatenated
    return assets

def verify_pdf(path, hashes):
    with fitz.open(path) as doc:
        if len(doc) != len(hashes) or page_images(doc) != hashes:
            raise ValueError(f"PDF page raster mismatch: {path.name}")
        if len(hashes) == 120 and [v[2] for v in doc.get_toc()] != list(range(1, 121, 12)):
            raise ValueError(f"Combined PDF bookmark mismatch: {path.name}")

def verify_local(number, folder):
    expected = expected_assets(number)
    manifest_rows = json.loads((folder / "manifest.json").read_text())
    manifest = {row["name"]: row for row in manifest_rows}
    if len(manifest_rows) != 11 or set(manifest) != set(expected):
        raise ValueError("Manifest must list exactly 11 authorized PDFs")
    if set(p.name for p in folder.glob("*.pdf")) != set(expected):
        raise ValueError("Unexpected or missing local PDFs")
    for name, hashes in expected.items():
        p = folder / name
        row = manifest[name]
        if row["bytes"] != p.stat().st_size or row["sha256"] != sha(p) or row["pages"] != len(hashes):
            raise ValueError(f"Local file manifest mismatch: {name}")
        verify_pdf(p, hashes)
    return expected, manifest

def fetch_release(tag):
    result = run_gh("release", "view", tag, "--json", "tagName,isDraft,assets,url", check=False)
    if result.returncode:
        # A create attempt is safe even if a non-not-found error occurred:
        # GitHub refuses a duplicate, and we never replace an existing release.
        return None
    data = json.loads(result.stdout)
    if data["tagName"] != tag:
        raise ValueError("Unexpected release tag")
    return data

def verify_remote_assets(tag, data, expected, require_all):
    rows = data["assets"]
    names = {a["name"]: a for a in rows}
    if len(names) != len(rows) or not set(names) <= set(expected):
        raise ValueError("Refusing unexpected or duplicate existing assets")
    if require_all and set(names) != set(expected):
        raise ValueError("Release asset set is incomplete")
    with tempfile.TemporaryDirectory(prefix="sanguo-asset-qa-") as directory:
        for name, asset in names.items():
            digest = asset.get("digest")
            if asset.get("state") != "uploaded" or not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                raise ValueError(f"Existing asset not completely uploaded or missing digest: {name}")
            run_gh("release", "download", tag, "--pattern", name, "--dir", directory)
            p = Path(directory) / name
            if p.stat().st_size != asset["size"] or sha(p) != digest[7:]:
                raise ValueError(f"Remote download digest mismatch: {name}")
            verify_pdf(p, expected[name])
            print(f"Verified remote {name}: {asset['size']} bytes", flush=True)
            p.unlink()
    return names

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--volume", type=int, required=True)
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--verify-local", action="store_true")
    a = p.parse_args()
    if a.verify_local:
        verify_local(a.volume, a.folder.resolve())
        print("All 11 local PDFs match exact raster source and manifest.")
    else:
        p.error("Direct publication disabled; use root scripts/replace_v2_volume_release.py with verified staging.")
