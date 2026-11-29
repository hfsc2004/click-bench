#!/bin/sh
set -eu
base=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
if [ ! -x "$base/.venv/bin/python" ]; then
    echo "Set up the local Python environment using README.md." >&2
    exit 1
fi
exec "$base/.venv/bin/python" "$base/click_native.py" "$@"
