#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# For a Git checkout. The full release source archive already has these files.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -e sources ]]; then
    echo 'sources already exists. Use a clean checkout to fetch.' >&2
    exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
commit=$(python3 -c 'import json; print(json.load(open("upstream.json"))["mesa"])')
git init -q "$tmp/repo"
if ! git -C "$tmp/repo" fetch --depth=1 https://gitlab.freedesktop.org/mesa/mesa.git "$commit"; then
    git -C "$tmp/repo" fetch --depth=1 https://github.com/chaotic-cx/mesa-mirror.git "$commit"
fi
test "$(git -C "$tmp/repo" rev-parse FETCH_HEAD)" = "$commit"
mkdir -p "$tmp/sources/"{mesa,wraps}
git -C "$tmp/repo" archive "$commit" | tar -x -C "$tmp/sources/mesa"
python3 - "$tmp/sources" <<'PY'
import configparser, hashlib, subprocess, sys
from pathlib import Path
root = Path(sys.argv[1])
config = configparser.ConfigParser()
config.read(root / 'mesa/subprojects/expat.wrap')
wrap = config['wrap-file']
for kind in ('source', 'patch'):
    out = root / 'wraps' / wrap[kind + '_filename']
    urls = [wrap[kind + '_url'], wrap.get(kind + '_fallback_url'),
            'https://github.com/mesonbuild/wrapdb/releases/download/expat_' + wrap['wrapdb_version'] + '/' + out.name]
    for url in dict.fromkeys(filter(None, urls)):
        if not subprocess.call(['curl', '-fsSL', '--retry', '2', '--output', out, url]):
            if hashlib.sha256(out.read_bytes()).hexdigest() == wrap[kind + '_hash']:
                break
    else:
        sys.exit(f'Could not obtain the pinned {out.name}. Use the release source archive.')
PY
mv "$tmp/sources" sources
