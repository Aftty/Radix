#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_NDK_HOME:?Point ANDROID_NDK_HOME at Android NDK r26d}"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'from scripts.android import glslang_version; print("glslang", glslang_version("glslangValidator"))'
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
python3 scripts/prepare.py "$work"
python3 -m unittest discover -s tests
for suite in lto memory pass_key records draw shaders display; do
    python3 "tests/test_$suite.py" "$work/mesa"
done
python3 tests/test_android_probe.py "$work/mesa" "$work/radix-probe"
# Host build of the patched driver. Needs a C++ compiler, libdrm, libarchive, libxml2, Lua,
# flex, bison and glslangValidator.
python3 tests/test_driver.py "$work/mesa"
python3 scripts/android.py "$work"
python3 scripts/package.py "$work" "$work/out" "$work/dist"
python3 tests/check_zip.py "$work"/dist/*.zip
python3 tests/check_zip_rejections.py "$work"/dist/*.zip
mkdir -p dist
cp "$work"/dist/*.zip dist/
