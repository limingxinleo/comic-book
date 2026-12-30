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
        assets[f"tang-{int(ep.name[:3]):03d}-{slug}-a4-300dpi.pdf"] = hashes
        concatenated.extend(hashes)
    assets[f"tang-vol-{n}-a4-300dpi.pdf"] = concatenated
    return assets

def volume_starts(expected):
    ordered = [v for k,v in expected.items() if not k.startswith("tang-vol-")]
    return [1+sum(len(v) for v in ordered[:i]) for i in range(10)]

def verify_pdf(path, hashes, starts=None):
    with fitz.open(path) as doc:
        if len(doc) != len(hashes) or page_images(doc) != hashes:
            raise ValueError(f"PDF page raster mismatch: {path.name}")
        if starts is not None and [v[2] for v in doc.get_toc()] != starts:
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
        verify_pdf(p, hashes, volume_starts(expected) if name.startswith("tang-vol-") else None)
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
    with tempfile.TemporaryDirectory(prefix="tang-asset-qa-") as directory:
        for name, asset in names.items():
            digest = asset.get("digest")
            if asset.get("state") != "uploaded" or not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                raise ValueError(f"Existing asset not completely uploaded or missing digest: {name}")
            run_gh("release", "download", tag, "--pattern", name, "--dir", directory)
            p = Path(directory) / name
            if p.stat().st_size != asset["size"] or sha(p) != digest[7:]:
                raise ValueError(f"Remote download digest mismatch: {name}")
            verify_pdf(p, expected[name], volume_starts(expected) if name.startswith("tang-vol-") else None)
            print(f"Verified remote {name}: {asset['size']} bytes", flush=True)
            p.unlink()
    return names

def publish(number, folder):
    if not 1 <= number <= 31 or os.environ.get("GITHUB_REPOSITORY") != REPO:
        raise ValueError("Publishing allowed only for volumes 01–31 in the authorized repository")
    tag = f"tang-vol-{number:02}"
    expected, manifest = verify_local(number, folder)
    data = fetch_release(tag)
    if data is None:
        run_gh("release", "create", tag, "--draft", "--verify-tag",
               "--title", f"唐诗三百首 · {VOLUMES[number-1]}",
               "--notes-file", str(folder / "release-notes.md"))
        data = fetch_release(tag)
        if data is None:
            raise RuntimeError("Release was not verified after draft creation")
    existing = verify_remote_assets(tag, data, expected, require_all=not data["isDraft"])
    if not data["isDraft"]:
        print(f"Already published and verified: {data['url']}")
        return
    missing = [str(folder / name) for name in expected if name not in existing]
    if missing:
        run_gh("release", "upload", tag, *missing)  # Deliberately never use --clobber.
    final_draft = fetch_release(tag)
    if final_draft is None or not final_draft["isDraft"]:
        raise RuntimeError("Expected an existing draft before publishing")
    uploaded = verify_remote_assets(tag, final_draft, expected, require_all=True)
    for name in set(uploaded) - set(existing):
        a = uploaded[name]
        if a["size"] != manifest[name]["bytes"] or a["digest"] != "sha256:" + manifest[name]["sha256"]:
            raise ValueError(f"Newly uploaded asset does not match local source: {name}")
    run_gh("release", "edit", tag, "--draft=false")
    published = fetch_release(tag)
    if published is None or published["isDraft"] or {a["name"] for a in published["assets"]} != set(expected):
        raise RuntimeError("Published release could not be verified")
    print(f"Published {published['url']} with exactly 11 verified PDFs")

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
        publish(a.volume, a.folder.resolve())

