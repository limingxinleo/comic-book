#!/usr/bin/env sh
# Run from the work's root directory, or pass --work-dir.
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
EP_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
if [ -f "$EP_DIR/source-pack.json" ]; then
  REPO_ROOT=$(CDPATH= cd -- "$EP_DIR/../../.." && pwd)
  "${PYTHON:-python3}" "$REPO_ROOT/scripts/hydrate_v2_episode.py" "$REPO_ROOT" "$EP_DIR"
fi
exec "${PYTHON:-python3}" "$SCRIPT_DIR/comic.py" "$@"

