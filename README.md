# Radix 1.1.0-dev.4

Galaxy S26 Ultra의 Adreno 840용 Android ARM64/KGSL 시험판입니다. dev.3에서 정상 표시됐다는 사용자 보고를 바탕으로 화면 버퍼 처리와 압축 요청 기본값을 유지했습니다. dev.4의 실기기 화면, 발열, 프레임 드롭은 검증 전입니다.

**[dev.4 Android ZIP](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.4/Radix-v1.1.0-dev.4-Android.zip)** · [검증 결과](docs/1.1-dev4-validation.md) · [Claude Code 검토 지시서](docs/claude-dev4.md) · [dev.3으로 복구](https://github.com/Aftty/Radix/releases/tag/v1.1.0-dev.3)

ZIP을 압축 해제하지 않고 앱의 사용자 GPU 드라이버 메뉴에서 가져오세요. 앱을 완전히 종료하고 다시 열어 driverInfo의 **Radix 1.1.0-dev.4**를 확인하세요. 화면이 손상되거나 멈추면 dev.3을 다시 선택하고 앱을 재시작하세요.

## 주요 옵션

- A840에서는 드로우나 디스패치 전까지 연속으로 바뀐 정점 버퍼와 동적 디스크립터의 GPU용 표를 한 번만 만듭니다. 기본 켜짐입니다. 환경변수를 지원하는 앱에서 시작 전 `TU_A840_BATCH_BINDINGS=0`을 설정하면 dev.3과 같이 바인딩할 때마다 기록합니다.
- A840 버퍼 가져오기 판별은 기본 동작입니다. 별도 할당 훅을 쓰는 로더에서만 `TU_A840_UBWC_REQUEST=1`로 압축 할당을 시도합니다. 기본값은 꺼짐입니다.
- 색상 첨부가 없는 패스 뒤의 블렌드 복원과 빈 세트를 건너뛰는 슬롯 매핑은 기본 동작입니다. 공개 Vulkan 한도는 그대로입니다.
- 큰 명령 스트림 버퍼의 회수는 기본 켜짐입니다. `TU_CS_RECLAIM=0`으로 끕니다. SSBO의 32비트 바이트 오프셋 순환은 `TU_SSBO_OFFSET_WRAP=1`로 켭니다. 기본값은 꺼짐이며 셰이더 캐시 키가 달라집니다.
- `TU_A810_SHORT_GMEM_SYSMEM=1`, `TU_A829_SHORT_GMEM_SYSMEM=1`은 해당 칩의 GMEM 용량이 부족할 때만 적용됩니다. `TU_A83X_CP2077_SPLIT=1`은 830·831에서 조건에 맞는 Cyberpunk2077.exe 직접 드로우만 분할합니다. 세 옵션 모두 기본 꺼짐입니다. 845·850은 드라이버에 등록하지 않았습니다.

## dev.4 빌드

Linux x86-64에서 아래 r2 도구 목록에 libdrm, libarchive, libxml2, Lua 5.4 개발 패키지를 추가합니다. Mesa no-op DRM shim으로 호스트 명령을 검사하며 실제 GPU 실행이나 화면 출력은 확인할 수 없습니다. 깨끗한 기준 소스 압축본의 `sources/`만 복사하거나 아래 첫 명령으로 원본을 준비합니다.

```sh
set -euo pipefail
test -d sources/mesa || bash scripts/fetch.sh
export ANDROID_NDK_HOME=/path/to/android-ndk-r26d
python3 -m unittest discover -s tests
BUILD_JOBS=4 bash build.sh
unzip -t dist/Radix-v1.1.0-dev.4-Android.zip
sha256sum dist/Radix-v1.1.0-dev.4-Android.zip
```

[dev.3 통합 기록](docs/1.1-validation.md) · [dev.1과 dev.2 인계](docs/1.1-handoff.md)

아래 내용과 링크는 이전 정식판 r2에 해당합니다.

# Radix v1.0.0-r2 (Credits)

Radix is a Mesa Turnip Vulkan driver for Android ARM64 apps with custom GPU driver support. This version targets Adreno 840 and builds directly from Mesa with the Android NDK.

**[Download the Android driver](https://github.com/Aftty/Radix/releases/download/v1.0.0-r2-credits/Radix-v1.0.0-r2-credits-Android.zip)** · [Release notes](https://github.com/Aftty/Radix/releases/tag/v1.0.0-r2-credits) · [Full source](https://github.com/Aftty/Radix/releases/download/v1.0.0-r2-credits/Radix-v1.0.0-r2-credits-source.tar.xz) · [SHA-256 checksums](https://github.com/Aftty/Radix/releases/download/v1.0.0-r2-credits/Radix-v1.0.0-r2-credits-SHA256SUMS.txt)

The Android driver binary is identical to r2. The Credits package adds acknowledgments to the driver description and documentation. The Adreno 840 display change still needs confirmation on hardware. Keep [v1.0.0](https://github.com/Aftty/Radix/releases/tag/v1.0.0) available for rollback.

## Credits

Special thanks to the [Droid-Deck team](https://github.com/Droid-Deck/Drivers) and everyone who contributed to [DD-Turnip](https://github.com/Droid-Deck/Drivers/releases/tag/DD-Turnip-v1.9.0). Your Android patches and build scripts made the first release of Radix possible.

DD-Turnip을 만든 Droid-Deck 팀과 모든 기여자분들께 감사드립니다. 여러분이 공개한 Android 패치와 빌드 스크립트 덕분에 Radix의 첫 버전을 출시할 수 있었습니다.

Thank you to the Mesa and Freedreno developers for continuing to build and maintain Turnip. See [the credits](CREDITS.txt) and [project history](NOTICE).

## 설치와 확인

이번 패키지는 기존 r2에 감사 문구를 추가한 버전입니다. 드라이버 바이너리와 설정은 동일하므로 기존 r2 사용자는 다시 설치할 필요가 없습니다.

1. 앱에서 사용하던 정상 드라이버를 보관하세요. 문제가 생기면 [v1.0.0](https://github.com/Aftty/Radix/releases/tag/v1.0.0)으로 돌아갈 수 있습니다.
2. Android 11 이상 ARM64 환경에서 사용자 Vulkan 드라이버를 지원하는 앱의 드라이버 가져오기 메뉴를 여세요.
3. **Radix-v1.0.0-r2-credits-Android.zip**을 압축 그대로 선택하세요. 소스 압축 파일은 개발용입니다.
4. **Radix v1.0.0-r2**를 선택하고 앱을 완전히 종료한 뒤 다시 시작하세요. 첫 실행은 별도 옵션 없이 진행하세요.
5. 앱에서 Vulkan 정보를 표시한다면 driverInfo에 표시된 **Radix 1.0.0-r2**를 확인하세요. GPU 이름에는 Turnip이 남아 있습니다. 검은 화면, 색상 깨짐, 강제 종료가 생기면 기존 드라이버로 돌아가세요.

드라이버가 적용되는 범위는 앱 내부입니다. 이 빌드는 Adreno 840과 호환되는 KGSL 커널을 우선 대상으로 합니다. Adreno 845·850은 이 버전의 GPU 목록에 없습니다. 810·812·825·829·830·831의 일부 칩 ID는 Mesa에 등록되어 있지만 실제 기기별 호환성은 확인되지 않았습니다.

## r1에서 달라진 점

r1에서 조작 버튼은 정상적으로 보이지만 게임 화면에 일정한 무늬가 반복된다는 보고가 있었습니다. r2에서는 Adreno 840의 화면 버퍼 처리 방식을 바꿨습니다. 실기기에서 이 문제가 해결됐는지는 아직 확인되지 않았습니다.

- Android에서 가져온 단일 평면 RGB 화면 버퍼에 메모리 배치 정보가 없으면, 일부 Qualcomm 핸들의 포맷과 압축 표시를 대조합니다. Mesa의 레이아웃 계산 함수로 일반 배치와 UBWC 압축 배치가 각각 필요로 하는 공간을 구합니다.
- 압축 표시를 읽지 못해도 일반 배치만 들어갈 수 있는 경우에는 일반 배치를 선택합니다. 두 배치 모두 가능하고 근거가 부족하면 기존 경로를 유지합니다. 명시된 배치 정보와 전달받은 행 간격, 오프셋은 보존합니다.
- 기존 r1 패치 17개와 GPU 등록 목록은 그대로입니다. DD-Turnip을 다시 가져오지 않았습니다. 다른 GPU 지원은 이번 변경 범위에 포함되지 않습니다.

## 화면 확인

v1.0.0으로 정상 출력된 장면을 r2로 같은 해상도와 설정에서 열어 보세요. 게임 데이터나 세이브를 지우지 마세요. 메뉴와 실제 플레이 화면이 모두 보이는지, 앱 재시작이나 화면 전환 뒤에도 유지되는지 확인하세요. 깨짐이 남으면 v1.0.0으로 돌아가세요.

ADB가 연결된 환경에서는 문제가 나타난 직후 아래에서 환경에 맞는 명령으로 레이아웃 판정 로그만 확인할 수 있습니다. 이 명령은 로그를 삭제하지 않습니다.

```sh
# Windows
adb logcat -d | findstr /C:"Radix/A840"

# Linux or macOS
adb logcat -d | grep -F 'Radix/A840'
```

관련 로그는 라이브러리를 불러온 뒤 최대 12줄입니다. 로그가 없으면 어떤 경로가 실행됐는지 확정할 수 없습니다.

## Changes from v1.0.0

- All 34 downstream inputs, imported helpers and the earlier DD-Turnip build recipe have been removed. See [NOTICE](NOTICE) for credits and provenance. The Android build starts from Mesa commit `378259423449d7b45f335ae4c6b4b7d10ba61549` (27.0.0-devel).
- The [18 local patches](patches/series.json) include A840 pipeline allocations of 256 KiB, direct Mesa cache integration, reference-counted retained shader data for nested libraries, allocation failure handling, opt-in rendering diagnostics and a revision marker in Vulkan driverInfo.
- The A840 budget path samples available RAM in 100 ms intervals and computes its advisory allowance for the system once at device initialization. The allowance defaults to one eighth of physical memory. Other GPUs follow upstream Mesa's budget calculation.
- Shader records use a versioned format. First-run shader compilation can affect frame pacing. A complete linked shader cache hit on A840 skips materializing the retained IR.
- The A850-inspired IR3 experiment and the seqresolve diagnostic were retired. Leave all optional tuning unset for baseline runs.

## Compatibility changes

The former downstream chip aliases, mapper and compressed-buffer changes, descriptor heap experiment, A830/A831 indexed draw workaround and A845/A850 rules are absent. This can affect game startup, textures or presentation even on an Adreno 840 device. The separate Radix r2 patch covers immediate, deferred and dedicated Android RGB imports. It leaves explicit modifiers alone. The zero, HAL format and flags prefix used by the heuristic is allocator-private and may differ on other firmware. It is an unverified hypothesis for the affected device. Actual game testing of r2 is pending. No claim is made for performance, thermals or full 8xx coverage.

Use Android 11+ (API 30), an ARM64 process, a compatible KGSL kernel and an app that loads custom Android drivers via AdrenoTools or equivalent loader integration. Import the Android ZIP intact, select Radix v1.0.0-r2 and restart the app. Use the previous working driver if rendering fails.

## Build offline

The source tarball includes clean Mesa sources and both Expat wrap inputs. On Linux x86-64 use Android NDK r26d, Python 3.10+, Meson (tested with 1.13.1), Ninja, Mako, PyYAML, packaging, Git, pkg-config, binutils, flex, bison, m4, glslangValidator, host C and C++17 compilers, and host zlib headers. The extra native layout test uses Mesa's Freedreno tools build with no Vulkan driver enabled. lxml enables extra XML checks. Install these tools before going offline.

```sh
tar -xf Radix-v1.0.0-r2-credits-source.tar.xz
cd Radix-v1.0.0-r2-credits
export ANDROID_NDK_HOME=/path/to/android-ndk-r26d
BUILD_JOBS=4 bash build.sh
```

For a checkout without the sources directory, run `bash scripts/fetch.sh` once with Git and curl available. The fetch script downloads the pinned Mesa revision and Expat inputs. A source archive already has these files. `upstream.json` records the source tree digest, Mesa revision, NDK revision and target API. Preserve symlinks and executable bits when extracting on Linux.

The output is `dist/Radix-v1.0.0-r2-Android.zip`. The download uses the filename `Radix-v1.0.0-r2-credits-Android.zip` to distinguish the new credits from the earlier package. The Vulkan library and driver version are identical. The build checks the input tree, wrap files, patch order and reversal, host-side tests, Android HAL symbol, imported library versions, 16 KiB ELF segment alignment and ZIP integrity. The ZIP contains a single ARM64 library, meta.json, BUILD.txt with patch digests, license texts and notices. To check a download place the ZIP and the source archive next to the supplied checksum file and run `sha256sum -c Radix-v1.0.0-r2-credits-SHA256SUMS.txt`.

## Validation and limits

`tests/test_display.py` compiles the import function and the original Mesa RGB fallback check on Linux. The test links Mesa's native FDL layout library and device tables. It exercises both 840 records using synthetic handles and sized temporary files. It checks pitch and offsets, small and ambiguous allocations, valid modifiers, invalid headers and unsupported formats. The test uses a model of an Android import. It cannot validate a phone's allocator, GPU execution or presentation.

The log values `format-flags` and `footprint` identify the chosen heuristic. `platform` means an explicit modifier was preserved. `unknown` or `conflict` preserves Mesa's behavior. A size of zero in the log means that size was unavailable or the probe was unnecessary.

## License

Radix changes use GPL-3.0-only. Third-party components retain their original licenses. Keep [LICENSE](LICENSE), [NOTICE](NOTICE) and the matching source archive with this release.
