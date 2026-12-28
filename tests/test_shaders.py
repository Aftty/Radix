# SPDX-License-Identifier: GPL-3.0-only
"""Validate small, reusable SPIR-V inputs. No A845/850 compiler is implied."""
from pathlib import Path
import shutil
import subprocess
import tempfile


def probe():
    shaders = Path(__file__).with_name('shaders')
    required = {
        'cat4.comp': ['InverseSqrt', 'Log2', 'FDiv'],
        'query.comp': ['ImageQuerySizeLod', 'ImageQueryLevels', 'TypeInt 32 1'],
        'subgroup.comp': ['GroupNonUniformElect', 'GroupNonUniformBallot'],
        'pixel.frag': ['NoPerspective', 'Location 0', 'Location 1'],
        'params.vert': ['BaseVertex', 'BaseInstance', 'DrawIndex', 'InstanceIndex'],
    }
    with tempfile.TemporaryDirectory() as tmp:
        for name, markers in required.items():
            out = Path(tmp) / (name + '.spv')
            ir = subprocess.check_output(['glslangValidator', '-V', '--target-env', 'vulkan1.2',
                                          '-H', '-o', out, shaders / name], text=True)
            for marker in markers:
                assert marker in ir, (name, marker)
            if name == 'subgroup.comp':
                ops = [word for line in ir.splitlines() if ':' in line
                       for word in line.split() if word in markers]
                assert ops == markers * 2, ops
            if name == 'pixel.frag':
                assert 'SampleRateShading' not in ir
            if shutil.which('spirv-val'):
                subprocess.run(['spirv-val', '--target-env', 'vulkan1.2', out], check=True)
            print('SPIR-V input checked:', name)


if __name__ == '__main__':
    probe()
