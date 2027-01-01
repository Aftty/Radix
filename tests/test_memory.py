"""Run the patched heap and budget functions against a host-side fake BO backend."""
from pathlib import Path
import subprocess
import sys
import tempfile


def generate(mesa):
    device = (mesa / "src/freedreno/vulkan/tu_device.cc").read_text()
    vk = (mesa / "src/vulkan/runtime/vk_physical_device.h").read_text()

    def function(name, source=device):
        start = source.index("\n" + name + "(") + 1
        return source[start:source.index("\n}", start) + 2]

    cs = (mesa / 'src/freedreno/vulkan/tu_cs.cc').read_text()
    reset = cs[cs.index('#define TU_CS_RECLAIM_RESETS'):cs.index('\n}', cs.index('\ntu_cs_reset_bos(')) + 2]
    code = Path(__file__).with_name("memory.cc.in").read_text()
    return (code.replace("// RESET_BOS", reset)
            .replace("// RESERVE", function("radix_init_budget"))
            .replace("// BUDGET", function("vk_physical_device_heap_budget", vk))
            .replace("// AVAILABLE", function("radix_available_bytes"))
            .replace("// QUERY", function("tu_get_budget_memory"))
            .replace("// TRY_ADD", function("tu_heap_try_add"))
            .replace("// ALLOCATE", function("tu_alloc_heap_bo"))
            .replace("// CHARGE", function("tu_add_to_heap"))
            .replace("// LAZY", function("tu_allocate_lazy_memory"))
            .replace("// DESTROY", function("_tu_destroy_memory"))
            .replace("// COMMITTED", function("tu_GetDeviceMemoryCommitment")))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 tests/test_memory.py MESA_DIR ...")
    for directory in sys.argv[1:]:
        mesa = Path(directory)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "memory.cc"
            src.write_text(generate(mesa))
            exe = src.with_suffix(".test")
            subprocess.run(["c++", "-std=c++17", "-O2", "-pthread", "-I", mesa / "include",
                            src, "-o", exe], check=True)
            subprocess.run([exe], check=True)
            print(directory, "heap, lazy allocation and memory budget checks passed")
