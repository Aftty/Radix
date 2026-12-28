# Radix v1.0.0-r1

Android ARM64 Vulkan test driver for Adreno 840. Radix applies its own patch set directly to a pinned Mesa Turnip tree and builds the KGSL driver with the Android NDK. This revision is a private test candidate. The published v1.0.0 is a separate build.

## 설치와 확인

1. 앱에서 사용하던 정상 드라이버를 보관하세요. 기존 공개본 v1.0.0과 이번 시험판은 구분됩니다.
2. Android 11 이상 ARM64 환경에서 사용자 Vulkan 드라이버를 지원하는 앱의 드라이버 가져오기 메뉴를 여세요.
3. **Radix-v1.0.0-r1-Android.zip**을 압축 그대로 선택하세요. 소스 압축 파일은 개발용입니다.
4. **Radix v1.0.0-r1**을 선택하고 앱을 완전히 종료한 뒤 다시 시작하세요. 첫 실행은 별도 옵션 없이 진행하세요.
5. 앱에서 Vulkan 정보를 표시한다면 driverInfo에 표시된 **Radix 1.0.0-r1**을 확인하세요. GPU 이름에는 Turnip이 남아 있습니다. 검은 화면, 색상 깨짐, 강제 종료가 생기면 기존 드라이버로 돌아가세요.

드라이버가 적용되는 범위는 앱 내부입니다. 이 빌드는 Adreno 840과 호환되는 KGSL 커널을 우선 대상으로 합니다. Adreno 845·850은 이 버전의 GPU 목록에 없습니다. 810·812·825·829·830·831의 일부 칩 ID는 Mesa에 등록되어 있지만 실제 기기별 호환성은 확인되지 않았습니다.

## What changed from the public v1.0.0

- All 34 downstream inputs, imported helpers and the earlier DD-Turnip build recipe have been removed. See [NOTICE](NOTICE) for credits and provenance. The Android build starts from Mesa commit `378259423449d7b45f335ae4c6b4b7d10ba61549` (27.0.0-devel).
- The [17 local patches](patches/series.json) include A840 pipeline allocations of 256 KiB, direct Mesa cache integration, reference-counted retained shader data for nested libraries, allocation failure handling, opt-in rendering diagnostics and a revision marker in Vulkan driverInfo.
- The A840 budget path samples available RAM in 100 ms intervals and computes its advisory allowance for the system once at device initialization. The allowance defaults to one eighth of physical memory. Other GPUs follow upstream Mesa's budget calculation.
- Shader records use a versioned format. First-run shader compilation can affect frame pacing. A complete linked shader cache hit on A840 skips materializing the retained IR.
- The A850-inspired IR3 experiment and the seqresolve diagnostic were retired. Leave all optional tuning unset for baseline runs.

## Compatibility changes

The former downstream chip aliases, mapper and compressed-buffer changes, descriptor heap experiment, A830/A831 indexed draw workaround and A845/A850 rules are absent. This can affect game startup, textures or presentation even on an Adreno 840 device. The original v1.0.0 and the r1 build may behave differently. Testing on physical devices is pending. No claim is made for performance, thermals or full 8xx coverage.

Use Android 11+ (API 30), an ARM64 process, a compatible KGSL kernel and an app that loads custom Android drivers via AdrenoTools or equivalent loader integration. Import the Android ZIP intact, select Radix v1.0.0-r1 and restart the app. Use the previous working driver if rendering fails.

## Build offline

The source tarball includes clean Mesa sources and both Expat wrap inputs. On Linux x86-64 use Android NDK r26d, Python 3.10+, Meson (tested with 1.13.1), Ninja, Mako, PyYAML, packaging, Git, pkg-config, binutils, flex, bison, m4, glslangValidator, host C and C++17 compilers. lxml enables extra XML checks. Install these tools before going offline.

```sh
tar -xf Radix-v1.0.0-r1-source.tar.xz
cd Radix-v1.0.0-r1
export ANDROID_NDK_HOME=/path/to/android-ndk-r26d
BUILD_JOBS=4 bash build.sh
```

For a checkout without the sources directory, run `bash scripts/fetch.sh` once with Git and curl available. The fetch script downloads the pinned Mesa revision and Expat inputs. A source archive already has these files. `upstream.json` records the source tree digest, Mesa revision, NDK revision and target API. Preserve symlinks and executable bits when extracting on Linux.

The output is `dist/Radix-v1.0.0-r1-Android.zip`. The build checks the input tree, wrap files, patch order and reversal, host-side tests, Android HAL symbol, imported library versions, 16 KiB ELF segment alignment and ZIP integrity. The ZIP contains a single ARM64 library, meta.json, BUILD.txt with patch digests, license texts and notices. To check a download place the ZIP and the source archive next to the supplied checksum file and run `sha256sum -c Radix-v1.0.0-r1-SHA256SUMS.txt`.

## 실기기 비교 방법

같은 게임과 저장 지점에서 해상도와 30 FPS 제한, 화면 밝기, 충전 여부와 냉각 조건을 고정하세요. 각 드라이버를 먼저 한 번 실행해 셰이더를 준비한 뒤 같은 시작 온도에서 30분씩 측정하세요. 시작 직후와 마지막 5분의 프레임 시간, 온도 측정 위치, Android 발열 상태, 그래픽 이상 여부를 기록하세요. 진단 로그는 비교 측정과 분리해서 수집하세요.

## License

Radix changes use GPL-3.0-only. Third-party components retain their original licenses. Keep [LICENSE](LICENSE), [NOTICE](NOTICE) and the matching source archive with this test build.
