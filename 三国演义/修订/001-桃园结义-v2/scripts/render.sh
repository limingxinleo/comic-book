#!/usr/bin/env sh
# Run from the work's root directory, or pass --work-dir.
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${PYTHON:-python3}" "$SCRIPT_DIR/comic.py" "$@"

