# SPDX-License-Identifier: GPL-3.0-only
"""Run native packet capture without KGSL."""
from pathlib import Path
import subprocess
import sys
import tempfile


def render(mesa):
    fd = mesa / 'src/freedreno'
    cmd = (fd / 'vulkan/tu_cmd_buffer.cc').read_text()
    dev = (fd / 'vulkan/tu_device.cc').read_text()
    query = (fd / 'vulkan/tu_query_pool.cc').read_text()
    ir3 = (fd / 'ir3/ir3_shader.h').read_text()

    def body(text, name):
        start = text.index('\n' + name + '(')
        return text[start:text.index('\n}', start) + 2]

    for action, op in [('Begin', '++'), ('End', '--')]:
        assert 'radix_active_queries' + op in body(query, 'tu_Cmd' + action + 'QueryIndexedEXT')
    assert 'radix-split-v1' in body(dev, 'tu_device_get_cache_uuid')
    args = ir3[ir3.index('struct ir3_driver_params_vs {'):ir3.index('#define IR3_DP_VS')]
    args += 'static ir3_driver_params_vs' + body(cmd, 'tu6_build_driver_params_vs')
    code = 'static bool' + body(dev, 'radix_split_app')
    code += '\nstatic bool' + body(cmd, 'radix_can_split')
    code += '\ntemplate<chip CHIP> static uint32_t' + body(cmd, 'tu_indirect_draw_max_count')
    for name in ['tu_CmdDrawIndexed', 'tu_CmdDrawIndexedIndirect']:
        code += '\ntemplate<chip CHIP> static void' + body(cmd, name)
    return (Path(__file__).with_name('draw.cc.in').read_text()
            .replace('// PARAMS', args).replace('// DRAW', code))


if __name__ == '__main__':
    mesa = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'draw.cc'
        src.write_text(render(mesa))
        exe = src.with_suffix('')
        subprocess.run(['c++', '-std=c++17', '-O2', '-I', mesa / 'include', src, '-o', exe], check=True)
        subprocess.run([exe], check=True)
