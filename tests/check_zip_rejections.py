# SPDX-License-Identifier: GPL-3.0-only
"""Check that a valid ZIP checksum cannot hide a mismatched build or ELF."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
import zipfile

from check_zip import LIB, root, verify_zip


package = None


class ReleaseZip(unittest.TestCase):
    def test_reject_modified_payloads(self):
        version = (root / 'VERSION').read_text().strip()
        source = package or root / 'dist' / f'Radix-v{version}-Android.zip'
        with zipfile.ZipFile(source) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        info = (' / Radix ' + version + '\0').encode()
        build = json.loads(files['BUILD.txt'])
        missing = dict(build)
        missing.pop('glslang', None)
        wrong = dict(build, glslang='16.7.0')
        build['patches'] = dict(reversed(list(build['patches'].items())))
        changes = [
            ('BUILD.txt', json.dumps(missing).encode(), 'Missing glslang'),
            ('BUILD.txt', json.dumps(wrong).encode(), 'Wrong glslang'),
            ('BUILD.txt', json.dumps(build).encode(), 'patch order'),
            (LIB, files[LIB].replace(info, info[:-1] + b'X'), 'Driver version'),
            (LIB, files[LIB].replace(b'\0HMI\0', b'\0XXX\0'), 'HAL module'),
        ]
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / 'modified.zip'
            for key, replacement, message in changes:
                with self.subTest(case=message):
                    self.assertNotEqual(files[key], replacement)
                    with zipfile.ZipFile(copy, 'w') as archive:
                        for name, data in files.items():
                            archive.writestr(name, replacement if name == key else data)
                    with self.assertRaisesRegex(ValueError, message):
                        verify_zip(copy)


if __name__ == '__main__':
    package = Path(sys.argv.pop(1)) if len(sys.argv) > 1 else None
    unittest.main()
