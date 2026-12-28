# SPDX-License-Identifier: GPL-3.0-only
"""Use Mesa's blob codec to exercise Radix cache records and library lifetimes."""
from pathlib import Path
import subprocess
import sys
import tempfile


def run(mesa):
    source = (mesa / 'src/freedreno/vulkan/tu_pipeline.cc').read_text()

    def extract(a, b):
        i = source.index(a)
        return source[i:source.index(b, i)]

    template = Path(__file__).with_name('records.cc.in').read_text()
    code = (template.replace('// RECORDS', extract('static bool\ntu_serialize_nir(',
                                                 'static struct tu_nir_shaders *\ntu_nir_cache_lookup('))
            .replace('// SHARE', extract('   if (!pipeline_contains_all_shader_state(pipeline)) {\n      struct tu_graphics_lib_pipeline',
                                        '   for (mesa_shader_stage stage = MESA_SHADER_VERTEX;\n        stage < ARRAY_SIZE(shaders);'))
            .replace('// RELEASE', extract('      for (const auto &stage : library->shaders)',
                                           '      for (unsigned i = 0; i < library->num_sets; i++)')))
    with tempfile.TemporaryDirectory() as directory:
        home = Path(directory)
        src = home / 'records.cc'
        src.write_text(code)
        obj = home / 'blob.o'
        exe = home / 'records'
        includes = ['-I', mesa / 'include', '-I', mesa / 'src', '-I', mesa / 'src/util']
        subprocess.run(['cc', '-std=gnu11', '-DHAVE_ENDIAN_H', *includes, '-c',
                        mesa / 'src/util/blob.c', '-o', obj], check=True)
        subprocess.run(['c++', '-std=c++17', *includes, src, obj, '-o', exe], check=True)
        subprocess.run([exe], check=True)


if __name__ == '__main__':
    for root in sys.argv[1:]:
        run(Path(root).resolve())
