#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR=$(dirname "$(realpath "$0")")
pushd "$SCRIPT_DIR" >/dev/null
if [ -f ".venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi
export PYTHONPATH="$(pwd)"
python scripts/ensure_must_change_column.py
popd >/dev/null
echo "Migration helper complete."
