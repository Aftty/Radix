# SPDX-License-Identifier: GPL-3.0-only
"""Validate Radix build inputs and apply the complete local series to pristine Mesa."""
from pathlib import Path
import configparser
import hashlib
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def read_series(directory):
    series = json.loads((directory / 'series.json').read_text())
    files = []
    for spec in series:
        name = spec['file']
        if (not re.fullmatch('[a-z0-9][a-z0-9.-]*[.]patch', name)
                or spec['targets'] != ['android'] or name in files
                or (directory / name).is_symlink()):
            raise ValueError('Unexpected Radix patch entry ' + str(name))
        files.append(name)
    actual = {f.name for f in directory.iterdir() if f.name != 'series.json'}
    if not files or set(files) != actual:
        raise ValueError('Patch folder must contain exactly the listed files and series.json')
    return files


def tree_id(path):
    # Content, relative path, link target and executable bit. Independent of
    # timestamps, archive ownership and local umask. Mesa's source is untouched.
    digest = hashlib.sha256()
    for f in sorted(path.rglob('*')):
        if f.is_symlink():
            payload, kind = str(f.readlink()).encode(), b'L'
        elif f.is_file():
            payload = f.read_bytes()
            kind = b'X' if f.stat().st_mode & 0o111 else b'F'
        elif f.is_dir():
            continue
        else:
            raise ValueError(str(f))
        digest.update(kind + f.relative_to(path).as_posix().encode() + b'\0')
        digest.update(hashlib.sha256(payload).digest())
    return digest.hexdigest()


def inputs():
    mesa = ROOT / 'sources/mesa'
    pins = json.loads((ROOT / 'upstream.json').read_text())
    if set(pins) != {'mesa', 'version', 'tree_sha256', 'ndk', 'api'}:
        raise ValueError('Unexpected upstream metadata')
    if not (mesa / 'VERSION').is_file():
        raise ValueError("Use the full source archive or run bash scripts/fetch.sh")
    if (mesa / 'VERSION').read_text().strip() != pins['version'] or tree_id(mesa) != pins['tree_sha256']:
        raise ValueError('Mesa source mismatch. Start with pristine pinned Mesa.')
    wrap = configparser.ConfigParser()
    wrap.read(mesa / 'subprojects/expat.wrap')
    for item in ('source', 'patch'):
        spec = wrap['wrap-file']
        path = ROOT / 'sources/wraps' / spec[item + '_filename']
        if hashlib.sha256(path.read_bytes()).hexdigest() != spec[item + '_hash']:
            raise ValueError('Expat input mismatch: ' + path.name)
    return mesa


def prepare(work):
    files = read_series(ROOT / 'patches')
    target = work / 'mesa'
    shutil.copytree(inputs(), target, symlinks=True)
    # The private repository boundary prevents git from applying anything
    # to an enclosing checkout, even with a build directory inside it.
    subprocess.run(['git', 'init', '-q', target], check=True)
    applied = []
    for name in files:
        subprocess.run(['git', 'apply', '--whitespace=error', ROOT / 'patches' / name],
                       cwd=target, check=True)
        applied.append(name)
    (work / 'applied.json').write_text(json.dumps(applied))
    print('Prepared upstream Mesa with', len(files), 'Radix patches', flush=True)


def verify_patches(work):
    """Undo overlapping patches in reverse order on copies and check origin."""
    from tempfile import TemporaryDirectory
    names = read_series(ROOT / 'patches')
    if json.loads((work / 'applied.json').read_text()) != names:
        raise ValueError('The build used an unexpected patch order')
    touched = set()
    for name in names:
        data = (ROOT / 'patches' / name).read_text()
        for match in re.findall(r'^--- a/(.+)$', data, re.MULTILINE):
            path = Path(match)
            if '..' in path.parts or path.parts[:2] != ('src', 'freedreno'):
                raise ValueError('Unexpected target in ' + name)
            touched.add(path)

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(['git', 'init', '-q', root], check=True)
        for path in touched:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(work / 'mesa' / path, root / path)
        for name in reversed(names):
            subprocess.run(['git', 'apply', '--reverse', '--whitespace=nowarn',
                            ROOT / 'patches' / name], cwd=root, check=True)
        for path in touched:
            if (root / path).read_bytes() != (ROOT / 'sources/mesa' / path).read_bytes():
                raise ValueError(f'Patch reversal mismatch for {path}')
    return names


if __name__ == '__main__':
    prepare(Path(sys.argv[1]).resolve())
