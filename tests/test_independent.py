# SPDX-License-Identifier: GPL-3.0-only
"""Guard against accidentally restoring v1.0.0's vendor patch loader."""
from pathlib import Path
import json
import unittest
import tempfile
import subprocess
from scripts.prepare import (ROOT, read_series, patch_paths, ANDROID_FILES, MESA_FILES, check_regular,
                             check_untouched, patch_targets, reverse)


class IndependentBuild(unittest.TestCase):
    def test_series(self):
        files = read_series(ROOT / 'patches')
        self.assertTrue({'tu-lto-nir.patch', 'tu-budget.patch', 'tu-pipeline-pool.patch',
                         'tu-heap-lifetime.patch','radix-info.patch',
                         'a840-android-layout.patch'}.issubset(files))
        self.assertNotIn('a840-ir3-rules.patch', files)
        for name in files:
            raw = (ROOT / 'patches' / name).read_text()
            if name in MESA_FILES:
                self.assertEqual(patch_targets(name, raw), {Path(MESA_FILES[name]): False})
            elif name == 'android-gralloc.patch':
                paths = {line[6:] for line in raw.splitlines() if line.startswith('--- a/')}
                self.assertEqual(paths, {f for f in ANDROID_FILES if f.endswith(('.c', '.h'))})
            else:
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

    def test_notice_version(self):
        version = (ROOT / 'VERSION').read_text().strip()
        notice = (ROOT / 'NOTICE').read_text(encoding='utf-8')
        self.assertEqual(notice.splitlines()[0], 'Radix v' + version)
        self.assertIn('https://github.com/Aftty/Radix/tree/v' + version + '\n', notice)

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

    def test_file_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            diff = root / 'a.patch'
            name = 'src/freedreno/test.c'
            target = root / name
            target.parent.mkdir(parents=True)
            target.write_text('old\n')
            valid = (f'diff --git a/{name} b/{name}\n--- a/{name}\n+++ b/{name}\n'
                     '@@ -1 +1 @@\n-old\n+new\n')
            diff.write_text(valid)
            self.assertEqual(patch_paths(diff, root), [Path(name)])
            for bad in ('src/freedreno/../test.c', '../test.c', '/etc/passwd',
                        'src/freedreno//test.c', 'src/vulkan/runtime/vk_device.c'):
                for data in (valid.replace(name, bad), valid.replace('b/'+name, 'b/'+bad),
                             valid.replace('--- a/'+name, '--- a/'+bad),
                             valid.replace('+++ b/'+name, '+++ b/'+bad)):
                    diff.write_text(data)
                    with self.assertRaises(ValueError):
                        patch_paths(diff, root)
            diff.write_text(valid)
            target.rename(root / 'original')
            target.symlink_to(root / 'original')
            with self.assertRaises(ValueError):
                patch_paths(diff, root)
            target.unlink()
            target.parent.rename(root / 'real')
            target.parent.symlink_to(root / 'real')
            (root / 'real/test.c').touch()
            with self.assertRaises(ValueError):
                patch_paths(diff, root)

    def test_mesa_boundaries(self):
        """A patch outside of Freedreno changes the one file it is listed with."""
        self.assertEqual(MESA_FILES, {
            'android-extension-names.patch': 'src/vulkan/util/vk_extensions_gen.py',
            'android-shader-cache.patch': 'src/util/disk_cache_os.c',
            'mesa-logic-op.patch': 'src/vulkan/runtime/vk_graphics_state.c',
            'mesa-timeline-export.patch': 'src/vulkan/runtime/vk_semaphore.c'})
        for name, key in MESA_FILES.items():
            with self.subTest(name):
                self.check_boundary(name, key)
                text = (ROOT / 'patches' / name).read_text()
                more = '--- a/{0}\n+++ b/{0}\n@@ -1 +1 @@\n-a\n+b\n'
                for other in ('src/freedreno/a.c', 'src/vulkan/runtime/vk_android.c'):
                    with self.assertRaises(ValueError, msg=other):
                        patch_targets(name, text + f'diff --git a/{other} b/{other}\n' + more.format(other))

    def check_boundary(self, name, key):
        text = (ROOT / 'patches' / name).read_text()
        folder, file = key.rsplit('/', 1)
        for data in (text.replace(key, folder + '/other.py'),
                     text.replace(key, folder + '/../' + folder.rsplit('/', 1)[1] + '/' + file),
                     text.replace('a/' + key, 'a/src/freedreno/a.c', 1),
                     text.replace('+++ b/' + key, '+++ b/src/freedreno/b.c')):
            with self.assertRaises(ValueError):
                patch_targets(name, data)
        with self.assertRaises(ValueError):
            patch_targets('other.patch', text)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / key).parent.mkdir(parents=True)
            (root / key).symlink_to(root / 'missing')
            with self.assertRaises(ValueError):
                patch_paths(ROOT / 'patches' / name, root)

    def test_patch_targets(self):
        def patch(old='src/freedreno/a.c', new=None, extended='', header=None):
            new = new or old
            return (f'diff --git a/{old} b/{new}\n{extended}' +
                    (header or f'--- a/{old}\n+++ b/{new}\n') + '@@ -1 +1 @@\n-a\n+b\n')

        good = Path('src/freedreno/a.c')
        self.assertEqual(patch_targets('x', patch()), {good: False})
        create = patch(extended='new file mode 100644\n', header='--- /dev/null\n+++ b/src/freedreno/a.c\n')
        self.assertEqual(patch_targets('x', create), {good: True})
        for name in read_series(ROOT / 'patches'):
            self.assertTrue(patch_targets(name, (ROOT / 'patches' / name).read_text()))
        for bad in (
                '', 'text\n' + patch(), patch('src/vulkan/a.c'), patch('src/freedreno'),
                patch('src/freedreno/../vulkan/a.c'), patch('src/freedreno//a.c'),
                patch('/src/freedreno/a.c'), patch(new='src/freedreno/b.c'), patch() + patch(),
                patch(header='--- a/src/freedreno/a.c\n+++ b/src/vulkan/a.c\n'),
                patch(header='--- a/src/vulkan/a.c\n+++ b/src/freedreno/a.c\n'),
                patch(header='--- /dev/null\n+++ b/src/freedreno/a.c\n'),
                patch(extended='new file mode 120000\n', header='--- /dev/null\n+++ b/src/freedreno/a.c\n'),
                patch(extended='new file mode 100755\n', header='--- /dev/null\n+++ b/src/freedreno/a.c\n'),
                patch(extended='index 12345..67890 120000\n'),
                patch(extended='old mode 100644\nnew mode 120000\n'),
                patch(extended='deleted file mode 100644\n'),
                patch(extended='rename from src/freedreno/a.c\nrename to src/freedreno/a.c\n'),
                patch(extended='GIT binary patch\n'),
                patch() + '--- a/src/vulkan/a.c\n+++ b/src/vulkan/a.c\n@@ -1 +1 @@\n-a\n+b\n'):
            with self.assertRaises(ValueError, msg=bad):
                patch_targets('x', bad)

    def test_untouched_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            pristine, patched = Path(tmp) / 'pristine', Path(tmp) / 'patched'
            for tree in (pristine, patched):
                (tree / 'src').mkdir(parents=True)
                (tree / 'src/a.c').write_text('a\n')
                (tree / 'src/b.c').write_text('b\n')
            (patched / 'src/b.c').write_text('patched\n')
            (patched / 'src/c.h').write_text('created\n')
            touched = {Path('src/b.c'), Path('src/c.h')}
            # What Git, Python and Meson leave in the tree during a build.
            for name in ('.git/config', 'src/__pycache__/x.pyc', 'subprojects/expat-2.5.0/a.c',
                         'subprojects/packagecache/expat.zip', 'subprojects/.wraplock'):
                (patched / name).parent.mkdir(parents=True, exist_ok=True)
                (patched / name).write_text('')
            check_untouched(patched, pristine, touched)
            for name, text in (('src/a.c', 'changed\n'), ('src/a.c', None), ('src/evil.h', 'new\n'),
                               ('subprojects/evil.wrap', 'new\n')):
                path = patched / name
                before = path.read_text() if path.exists() else None
                path.unlink(missing_ok=True)
                if text is not None:
                    path.write_text(text)
                with self.assertRaises(ValueError, msg=name):
                    check_untouched(patched, pristine, touched)
                path.unlink(missing_ok=True)
                if before is not None:
                    path.write_text(before)
            (patched / 'src/a.c').unlink()
            (patched / 'src/a.c').symlink_to(pristine / 'src/a.c')
            with self.assertRaises(ValueError):
                check_untouched(patched, pristine, touched)

    def test_reverse(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pristine, patched = tmp / 'pristine', tmp / 'patched'
            old, new = Path('src/freedreno/old.c'), Path('src/freedreno/sub/new.c')
            for tree in (pristine, patched):
                (tree / old).parent.mkdir(parents=True)
                (tree / old).write_text('a\n')
            subprocess.run(['git', 'init', '-q', patched], check=True)
            subprocess.run(['git', 'add', '-A'], cwd=patched, check=True)
            (patched / old).write_text('b\n')
            (patched / new).parent.mkdir()
            (patched / new).write_text('new\n')
            subprocess.run(['git', 'add', '-AN'], cwd=patched, check=True)
            patch = tmp / 'x.patch'
            patch.write_bytes(subprocess.check_output(
                ['git', '-c', 'core.abbrev=10', 'diff', '--no-ext-diff', '--src-prefix=a/', '--dst-prefix=b/'],
                cwd=patched))
            targets = patch_targets('x', patch.read_text())
            self.assertEqual(targets, {old: False, new: True})
            reverse(patched, pristine, [patch], targets)
            # A file that upstream already has does not count as created.
            (pristine / new).parent.mkdir()
            (pristine / new).write_text('upstream\n')
            with self.assertRaises(ValueError):
                reverse(patched, pristine, [patch], targets)
            (pristine / old).write_text('c\n')
            with self.assertRaises(ValueError):
                reverse(patched, pristine, [patch], [old, new])
            # Neither the file nor one of its folders may be a symlink.
            (patched / new).unlink()
            (patched / new).symlink_to('/etc/hostname')
            with self.assertRaises(ValueError):
                check_regular(patched, new)
            (patched / 'src/freedreno/link').symlink_to(tmp)
            with self.assertRaises(ValueError):
                check_regular(patched, Path('src/freedreno/link/a.c'))
