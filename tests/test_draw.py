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
    nir = (fd / 'ir3/ir3_compiler_nir.c').read_text()
    guard = nir[nir.index('so->radix_packet_safe = false;'):]
    guard = guard[:guard.index('\n   }')]
    for marker in ('MESA_SHADER_VERTEX', 'MESA_SHADER_FRAGMENT', 'uses_wide_subgroup_intrinsics',
                   'SYSTEM_VALUE_SUBGROUP_INVOCATION', 'writes_memory'):
        assert marker in guard
    assert ir3.index('#define VARIANT_CACHE_START') < ir3.index('bool radix_packet_safe;')
    assert 'radix-split-v2' in body(dev, 'tu_device_get_cache_uuid')
    kgsl = (fd / 'vulkan/tu_knl_kgsl.cc').read_text()
    assert 'radix_kgsl_gmem_bytes = info.gmem_sizebytes;' in kgsl
    init = body(dev, 'tu_physical_device_init')
    assert init.index('radix_gmem_policy(') < init.index('fd6_calc_gmem_cache_offsets(')
    mode = body(cmd, 'use_sysmem_rendering')
    start = mode.index('   if (TU_DEBUG(GMEM))')
    end = mode.index('   /* Wrong depth contents', start)
    assert start < mode.index('radix_short_gmem_sysmem') < end < mode.index('get_optimal_mode(')
    args = ir3[ir3.index('struct ir3_driver_params_vs {'):ir3.index('#define IR3_DP_VS')]
    args += 'static ir3_driver_params_vs' + body(cmd, 'tu6_build_driver_params_vs')
    code = 'static bool' + body(dev, 'radix_split_app')
    code += '\nstatic bool' + body(cmd, 'radix_can_split')
    code += '\ntemplate<chip CHIP> static uint32_t' + body(cmd, 'tu_indirect_draw_max_count')
    for name in ['tu_CmdDrawIndexed', 'tu_CmdDrawIndexedIndirect']:
        code += '\ntemplate<chip CHIP> static void' + body(cmd, name)
    return (Path(__file__).with_name('draw.cc.in').read_text()
            .replace('// MODE', mode[start:end]).replace('// PARAMS', args).replace('// DRAW', code))


if __name__ == '__main__':
    mesa = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'draw.cc'
        src.write_text(render(mesa))
        exe = src.with_suffix('')
        subprocess.run(['c++', '-std=c++17', '-O2', '-I', mesa / 'include', src, '-o', exe], check=True)
        subprocess.run([exe], check=True)
