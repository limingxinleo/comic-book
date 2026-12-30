#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 scripts/comic.py --work-dir . --dpi 300 "$@"
python3 - <<'PY'
from pathlib import Path
import fitz
p=Path("tmp/build/pdf/街亭失守.pdf")
with fitz.open(p) as src, fitz.open() as out:
    assert len(src)==4
    out.insert_pdf(src, from_page=1,to_page=3)
    out.set_metadata({"title":"街亭失守重制三页样板（非全册）"})
    out.save(p.with_name("街亭失守-重制三页样板.pdf"),garbage=4,deflate=True)
PY

