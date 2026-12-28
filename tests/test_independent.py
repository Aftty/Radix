# SPDX-License-Identifier: GPL-3.0-only
"""Guard against accidentally restoring v1.0.0's vendor patch loader."""
from pathlib import Path
import json
import unittest
import tempfile
from scripts.prepare import ROOT, read_series


class IndependentBuild(unittest.TestCase):
    def test_series(self):
        files = read_series(ROOT / 'patches')
        self.assertTrue({'a840-lto.patch','a840-budget.patch','a840.patch',
                         'tu-heap-lifetime.patch','radix-info.patch',
                         'a840-android-layout.patch'}.issubset(files))
        self.assertNotIn('a840-ir3-rules.patch', files)
        for name in files:
            raw = (ROOT / 'patches' / name).read_text()
            self.assertIn('diff --git a/src/freedreno/', raw)
            self.assertNotIn('TU_A840_IR3_RULES', raw)

    def test_no_downstream_build_inputs(self):
        pins = json.loads((ROOT / 'upstream.json').read_text())
        self.assertEqual(set(pins), {'mesa', 'version', 'tree_sha256', 'ndk', 'api'})
        self.assertRegex(pins['mesa'], '^[a-f0-9]{40}$')
        for f in [ROOT / 'build.sh', *(ROOT / 'scripts').glob('*.py'),
                  *(ROOT / 'scripts').glob('*.sh'), ROOT / 'patches/series.json']:
            source = f.read_text().lower()
            for marker in ('dd-turnip', 'droid-deck', 'droiddeck', 'dd_version'):
                self.assertNotIn(marker, source, f.name)

    def test_project_credits(self):
        for name in ('README.md', 'NOTICE', 'CREDITS.txt'):
            body = (ROOT / name).read_text(encoding='utf-8')
            for project in ('Droid-Deck', 'DD-Turnip'):
                self.assertIn(project, body, name)
        line = (ROOT / 'CREDITS.txt').read_text(encoding='utf-8').splitlines()[0]
        self.assertIn('DD-Turnip', line)
        self.assertIn('Droid-Deck', line)

    def test_bad_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'a.patch').touch()
            for names in ([], ['../a.patch'], ['a.patch', 'a.patch'], ['a.py'], ['b.patch']):
                entries = [{'file': n, 'targets': ['android']} for n in names]
                (folder / 'series.json').write_text(json.dumps(entries))
                with self.assertRaises(ValueError):
                    read_series(folder)
