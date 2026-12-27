#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME to Android NDK r26d}"
if [[ ! -d sources/mesa || ! -d sources/wraps ]]; then
    echo 'Use the complete Radix source archive, or run bash scripts/fetch.sh first.' >&2
    exit 1
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export PYTHONDONTWRITEBYTECODE=1
bash scripts/compile.sh "$work" "$work/out"
for suite in lto memory pass_key; do
    python3 "tests/test_$suite.py" "$work/mesa"
done
python3 scripts/package.py "$work" "$work/out" dist
