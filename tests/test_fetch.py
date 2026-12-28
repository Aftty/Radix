# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the fetcher's WrapDB fallback offline with an unavailable primary."""
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class WrapFallback(unittest.TestCase):
    def test_expat_patch(self):
        script = (Path(__file__).resolve().parents[1] / 'scripts/fetch.sh').read_text()
        downloader = script.split("<<'PY'\n", 1)[1].split('\nPY\n', 1)[0]
        filename = 'expat_2.5.0-3_patch.zip'
        primary = 'https://wrapdb.mesonbuild.com/v2/expat_2.5.0-3/get_patch'
        fallback = 'https://github.com/mesonbuild/wrapdb/releases/download/expat_2.5.0-3/' + filename
        digest = hashlib.sha256(b'expected').hexdigest()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'wraps').mkdir()
            config = root / 'mesa/subprojects/expat.wrap'
            config.parent.mkdir(parents=True)
            config.write_text(f"""[wrap-file]
wrapdb_version = 2.5.0-3
source_filename = source.tar
source_url = https://example.org/source.tar
source_hash = {digest}
patch_filename = {filename}
patch_url = {primary}
patch_hash = {digest}
""")
            attempts = []

            def curl(args):
                out, url = args[-2:]
                if out.name == filename:
                    attempts.append(url)
                    if url != fallback:
                        return 22
                    out.write_bytes(payload)
                else:
                    out.write_bytes(b'expected')
                return 0

            with patch.object(sys, 'argv', ['-', tmp]), patch('subprocess.call', curl):
                payload = b'expected'
                exec(downloader, {})
                self.assertEqual(attempts, [primary, fallback])
                self.assertEqual((root / 'wraps' / filename).read_bytes(), payload)
                payload = b'wrong'
                with self.assertRaisesRegex(SystemExit, 'Could not obtain'):
                    exec(downloader, {})
