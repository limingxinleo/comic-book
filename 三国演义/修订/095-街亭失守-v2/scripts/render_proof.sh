#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p tmp/proof-rebuild/scripts
cp 分镜-样板.txt tmp/proof-rebuild/分镜.txt
cp scripts/comic_sample.py tmp/proof-rebuild/scripts/comic.py
cp -a 原画 tmp/proof-rebuild/
python3 tmp/proof-rebuild/scripts/comic.py --work-dir tmp/proof-rebuild --dpi 300 "$@"
python3 - <<'PY'
from pathlib import Path
import fitz
p=Path("tmp/proof-rebuild/tmp/build/pdf/街亭失守.pdf")
with fitz.open(p) as src, fitz.open() as out:
    assert len(src)==4
    out.insert_pdf(src,from_page=1,to_page=3)
    out.save(Path("tmp/街亭失守-重制三页样板.pdf"),garbage=4,deflate=True)
PY
