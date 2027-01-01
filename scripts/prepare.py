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
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def read_series(directory):
    if directory.is_symlink() or (directory / 'series.json').is_symlink():
        raise ValueError('Symlink in patch series')
    series = json.loads((directory / 'series.json').read_text())
    files = []
    for spec in series:
        name = spec['file']
        if (not re.fullmatch('[a-z0-9][a-z0-9.-]*[.]patch', name)
                or spec['targets'] != ['android'] or name in files
                or not (directory / name).is_file() or (directory / name).is_symlink()):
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


ANDROID_FILES = {
    'src/vulkan/vulkan-android.sym',
    'src/vulkan/vulkan-icd-android-symbols.txt',
    'src/vulkan/runtime/vk_android.c',
    'src/vulkan/runtime/vk_android.h',
    'src/util/u_gralloc/u_gralloc.h',
    'src/util/u_gralloc/u_gralloc_fallback.c',
    'src/util/u_gralloc/u_gralloc.c',
    'src/util/u_gralloc/u_gralloc_cros_api.c',
    'src/util/u_gralloc/u_gralloc_libdrm.c',
    'src/util/u_gralloc/u_gralloc_qcom.c',
}


# The only patches outside of Freedreno and ANDROID_FILES, with the one file of each.
MESA_FILES = {
    'android-extension-names.patch': 'src/vulkan/util/vk_extensions_gen.py',
    'android-shader-cache.patch': 'src/util/disk_cache_os.c',
    'mesa-logic-op.patch': 'src/vulkan/runtime/vk_graphics_state.c',
    'mesa-timeline-export.patch': 'src/vulkan/runtime/vk_semaphore.c',
}


def patch_targets(name, data):
    """Accept regular text patches. New files are confined to Freedreno."""
    def refuse(why):
        raise ValueError(f'{name}: {why}')

    sections = re.split(r'^diff --git ', data, flags=re.MULTILINE)
    if sections[0] or len(sections) < 2:
        refuse('Expected Git diff')
    targets = {}
    for section in sections[1:]:
        header, _, body = section.partition('\n')
        match = re.fullmatch(r'a/([a-zA-Z0-9_./-]+) b/\1', header)
        if not match:
            refuse('Inconsistent paths ' + header)
        key = match[1]
        path = Path(key)
        freedreno = len(path.parts) > 2 and path.parts[:2] == ('src', 'freedreno')
        if (path in targets or path.as_posix() != key or path.is_absolute() or
                any(part.startswith('.') for part in path.parts) or
                not (key == MESA_FILES[name] if name in MESA_FILES else freedreno or key in ANDROID_FILES)):
            refuse('Unexpected or duplicate path ' + key)

        extended, marker, hunks = body.partition('\n@@ ')
        lines = extended.splitlines()
        new = lines[:1] == ['new file mode 100644']
        if new:
            if not freedreno:
                refuse('Cannot create Android platform file')
            lines.pop(0)
        if lines and re.fullmatch(r'index [0-9a-f]+\.\.[0-9a-f]+(?: 100644)?', lines[0]):
            lines.pop(0)
        old = '--- /dev/null' if new else '--- a/' + key
        if not marker or lines != [old, '+++ b/' + key]:
            refuse('Unexpected unified headers or file mode')
        if re.search(r'^(--- |\+\+\+ |[^ +@\n-])', '@@ ' + hunks, flags=re.MULTILINE):
            refuse('Unexpected hunk or nested file header')
        targets[path] = new
    return targets


def check_regular(root, path):
    for part in (path, *path.parents):
        if (root / part).is_symlink():
            raise ValueError(f'{path} leads through a symlink')
    if (root / path).exists() and not (root / path).is_file():
        raise ValueError(f'Expected regular file {path}')


def patch_paths(patch, tree):
    if patch.is_symlink() or tree.is_symlink():
        raise ValueError('Unexpected symlink')
    targets = patch_targets(patch.name, patch.read_text())
    for path, new in targets.items():
        check_regular(tree, path)
        if (tree / path).exists() == new:
            raise ValueError(f'{patch.name}: unexpected target existence {path}')
    return list(targets)


def prepare(work):
    files = read_series(ROOT / 'patches')
    target = work / 'mesa'
    shutil.copytree(inputs(), target, symlinks=True)
    # The private repository boundary prevents git from applying anything
    # to an enclosing checkout, even with a build directory inside it.
    subprocess.run(['git', 'init', '-q', target], check=True)
    applied = []
    for name in files:
        patch_paths(ROOT / 'patches' / name, target)
        subprocess.run(['git', 'apply', '--whitespace=error', ROOT / 'patches' / name],
                       cwd=target, check=True)
        applied.append(name)
    (work / 'applied.json').write_text(json.dumps(applied))
    print('Prepared upstream Mesa with', len(files), 'Radix patches', flush=True)


def reverse(patched, pristine, patches, touched):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(['git', 'init', '-q', root], check=True)
        for path in touched:
            check_regular(pristine, path)
            check_regular(patched, path)
            if not (patched / path).is_file():
                raise ValueError(f'Missing patched file {path}')
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(patched / path, root / path)
        for patch in reversed(patches):
            if patch.is_symlink():
                raise ValueError('Symlink in reverse check')
            for path in patch_targets(patch.name, patch.read_text()):
                check_regular(root, path)
                if path not in touched:
                    raise ValueError(f'Untracked patch target {path}')
            subprocess.run(['git', 'apply', '--reverse', '--whitespace=nowarn', patch], cwd=root, check=True)
        for path in touched:
            # Files which a patch created must be gone again.
            result, original = root / path, pristine / path
            if (result.exists() != original.exists()
                    or result.exists() and result.read_bytes() != original.read_bytes()):
                raise ValueError(f'Patch reversal mismatch for {path}')


def check_untouched(patched, pristine, touched):
    """Compare every file that no patch names with upstream."""
    def files(root):
        # Git, Python and Meson add these while the driver is prepared and built.
        names = {f.relative_to(root) for f in root.rglob('*') if f.is_symlink() or not f.is_dir()}
        return {n for n in names if n not in touched and n.parts[0] != '.git' and '__pycache__' not in n.parts
                and not (n.parts[0] == 'subprojects' and len(n.parts) > 1
                         and (n.parts[1] in ('packagecache', '.wraplock') or n.parts[1].startswith('expat-')))}

    names = files(pristine)
    if difference := names ^ files(patched):
        raise ValueError(f'Unexpected or missing file {min(difference)}')
    for name in sorted(names):
        a, b = patched / name, pristine / name
        if (a.is_symlink() != b.is_symlink() or
                (a.readlink() != b.readlink() if a.is_symlink() else a.read_bytes() != b.read_bytes())):
            raise ValueError(f'Changed file {name} is not part of a patch')


def verify_patches(work):
    """Undo overlapping patches in reverse order on copies and check origin."""
    names = read_series(ROOT / 'patches')
    if json.loads((work / 'applied.json').read_text()) != names:
        raise ValueError('The build used an unexpected patch order')
    touched = {path for name in names
               for path in patch_targets(name, (ROOT / 'patches' / name).read_text())}
    check_untouched(work / 'mesa', ROOT / 'sources/mesa', touched)
    reverse(work / 'mesa', ROOT / 'sources/mesa', [ROOT / 'patches' / n for n in names], touched)
    return names


if __name__ == '__main__':
    prepare(Path(sys.argv[1]).resolve())
