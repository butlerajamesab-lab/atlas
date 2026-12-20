#!/bin/sh
# Copies the two shared modules the builder imports (bundle_core.py, slice_parts.py) from the export lane's tools folder
# into this folder, and stops unless each copy is the exact version the slices were built with.
# Usage: sh copy_shared_modules.sh <export-format/tools folder>
set -e
SRC="${1:?give the export-format/tools folder}"
HERE="$(cd "$(dirname "$0")" && pwd)"
for pair in "bundle_core.py 88ff591d" "slice_parts.py dd6a4a63"; do
  f="${pair% *}"; want="${pair#* }"
  got="$(sha256sum "$SRC/$f" | cut -c1-8)"
  if [ "$got" != "$want" ]; then
    echo "$f in $SRC is $got, not $want: the builder was run with $want, so this copy would not repeat the build" >&2
    exit 1
  fi
  cp "$SRC/$f" "$HERE/$f"
  echo "copied $f ($got)"
done
