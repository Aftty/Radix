# SPDX-License-Identifier: GPL-3.0-only
"""Read back the final artifact using the versions and notices in this checkout."""
from pathlib import Path
import hashlib
import json
import sys
import zipfile
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from scripts.package import LIB, check, verify_library
from scripts.prepare import read_series


def verify_zip(target=None):
    version = (root / 'VERSION').read_text().strip()
    pins = json.loads((root / 'upstream.json').read_text())
    target = target or root / 'dist' / f'Radix-v{version}-Android.zip'
    with zipfile.ZipFile(target) as archive:
        names = archive.namelist()
        check(len(names) == len(set(names)) and archive.testzip() is None, 'Damaged ZIP')
        check([n for n in names if n.endswith('.so')] == [LIB], 'Expected one driver')
        for member in names:
            content = archive.read(member)
            for extension in (b'VK_EXT_descriptor_heap', b'VK_KHR_shader_untyped_pointers'):
                check(extension not in content, f'Unexpected extension string in {member}: {extension!r}')
        with TemporaryDirectory() as tmp:
            library = Path(tmp) / LIB
            library.write_bytes(archive.read(LIB))
            verify_library(library)
        meta = json.loads(archive.read('meta.json'))
        build = json.loads(archive.read('BUILD.txt'))
        check('glslang' in build, 'Missing glslang version')
        check(build['glslang'] == '15.1.0', 'Wrong glslang version')
        check(build['version'] == meta['driverVersion'] == version and
              meta['name'] == 'Radix v' + version,
              'Inconsistent driverInfo, build or loader version')
        check(meta['packageVersion'] == '10', 'Unexpected loader package revision')
        check(meta['libraryName'] == LIB and meta['minApi'] == pins['api'] == 30 and
              build['upstream'] == pins, 'Unexpected build or ABI')
        check(list(build['patches']) == read_series(root / 'patches'), 'Wrong patch order')
        check(build['patches'] == {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in (root / 'patches').glob('*.patch')}, 'Wrong patches')
        for name in ['NOTICE', 'CREDITS.txt']:
            check(archive.read(name) == (root / name).read_bytes(), name)
        check(archive.read('LICENSE-GPL-3.0.txt') == (root / 'LICENSE').read_bytes(), 'GPL text')
        for name in ['NOTICE-mesa.txt', 'NDK-NOTICE', 'NDK-NOTICE.toolchain',
                     'LICENSE-mesa-license.rst', 'LICENSE-expat-COPYING', 'LICENSE-expat-LICENSE.build']:
            check(archive.read(name), name)
        for name in ['DD-Turnip', 'Droid-Deck']:
            check(name in meta['description'], name)
    print('Verified loader, provenance, licenses and driver for', version)


if __name__ == '__main__':
    verify_zip(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
