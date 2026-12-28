# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import patch

from scripts import android


class ShaderCompiler(unittest.TestCase):
    def test_version(self):
        with patch('subprocess.check_output', return_value='Glslang Version: 11:15.1.0\nESSL Version: 3.20\n') as run:
            self.assertEqual(android.glslang_version('validator'), '15.1.0')
            run.assert_called_once_with(['validator', '--version'], text=True)

    def test_wrong_or_unreadable_version(self):
        for line in ['Glslang Version: 11:16.7.0', 'Glslang Version: 11:15.2.0',
                     'Glslang Version: 11:15.1.01', 'Unknown 15.1.0', '']:
            with self.subTest(line=line), patch('subprocess.check_output', return_value=line):
                with self.assertRaisesRegex(ValueError, 'glslang'):
                    android.glslang_version('validator')
