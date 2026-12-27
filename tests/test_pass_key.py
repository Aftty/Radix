"""Compile the patched Turnip render-pass hash against small recording fixtures."""
from pathlib import Path
import subprocess
import sys
import tempfile


def run(mesa):
    source = (mesa / "src/freedreno/vulkan/tu_autotune.cc").read_text()
    start = source.index("tu_autotune::rp_key::rp_key(const struct tu_render_pass")
    constructor = source[start:source.index("\n}", start) + 2]
    template = Path(__file__).with_name("pass_key.cc.in").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "keys"
        subprocess.run(["c++", "-std=c++17", "-I", mesa / "src", "-x", "c++", "-", "-o", exe],
                       input=template.replace("// CONSTRUCTOR", constructor), text=True, check=True)
        subprocess.run([exe], check=True)
        print(mesa, "autotuner pass keys passed")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 tests/test_pass_key.py MESA_DIR ...")
    for directory in sys.argv[1:]:
        run(Path(directory))
