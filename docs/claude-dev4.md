# Claude Code 작업 지시서 · Radix 1.1.0-dev.4

Aftty/Radix의 Android ARM64·KGSL 시험판을 독립 검토해 주세요. 첫 번째 목표는 Galaxy S26 Ultra(Adreno 840)에서 dev.3으로 정상 표시된 게임 화면을 유지하는 것입니다. 두 번째 목표는 연속 바인딩의 중복 기록을 줄인 변경이 긴 프레임과 에너지 소모에 실제로 도움이 되는지 판별하는 것입니다. 결과는 한국어로 작성하세요.

## 1. 기준 고정

| 구분 | 기준 |
| --- | --- |
| 화면 비교판 | [v1.1.0-dev.3](https://github.com/Aftty/Radix/releases/tag/v1.1.0-dev.3) · `924b41fba46c3c5db201e1232c996c9846cf0911` |
| 검토판 | [v1.1.0-dev.4](https://github.com/Aftty/Radix/releases/tag/v1.1.0-dev.4) · 브랜치 `radix/1.1-dev4` |
| 드라이버 변경 | `dfe918b3ff507e8fbd155171fc3c26ce23dae4b8` · [패치](https://github.com/Aftty/Radix/blob/v1.1.0-dev.4/patches/a840-batch-bindings.patch) |
| 패키지 변경 | `d7f684d944f9e8826d8c4faaa24ab05556615dd3` · 로더 리비전 8 |
| 고정 입력 | Mesa `378259423449d7b45f335ae4c6b4b7d10ba61549` · NDK r26d `26.3.11579264` · 최소 API 30 |

[dev.4 검증 기록](1.1-dev4-validation.md)과 [dev.3 기록](1.1-validation.md)을 먼저 읽으세요. dev.3의 화면 정상 보고는 당시 문서 작성 이후에 받았습니다. r1의 검은 배경과 규칙적인 색 타일이 UBWC 오판 때문이었는지는 확정되지 않았습니다.

```sh
set -euo pipefail
git status --short
git fetch origin tag v1.1.0-dev.3 tag v1.1.0-dev.4
test "$(git rev-parse 'v1.1.0-dev.3^{commit}')" = 924b41fba46c3c5db201e1232c996c9846cf0911
git merge-base --is-ancestor v1.1.0-dev.3 v1.1.0-dev.4
git diff --stat v1.1.0-dev.3..v1.1.0-dev.4
git worktree add --detach ../Radix-dev4-review v1.1.0-dev.4
cd ../Radix-dev4-review
```

경로가 이미 있으면 비어 있는 다른 경로를 사용하세요. 원래 작업을 그대로 보존하고 수정이 필요할 때만 검토용 로컬 브랜치를 만드세요. 원격 변경, PR, 태그 변경, 배포는 검토 범위에서 제외합니다.

## 2. 드라이버 검토 순서

1. 두 A840 ID `0xffff44050A31`, `0xffff44050A21`에만 기본 적용되는지 먼저 확인하세요. 옵션 `TU_A840_BATCH_BINDINGS=0`은 물리 기기 생성 전에 설정합니다. 830·740·630에서 1로 강제해도 원래 경로여야 합니다.
2. `tu_CmdBindVertexBuffers2`의 부분 갱신, 빈 슬롯, NULL, 크기 지정, 같은 주소에서 stride만 바꾼 경우를 추적하세요. 앱의 입력 배열은 호출 중 읽어야 합니다. 첫 draw에 사용된 메모리가 다음 draw에서 덮어써지면 결함입니다.
3. `tu_bind_descriptor_sets`의 UBO·SSBO 오프셋을 바인딩 시점에 적용하는지 확인하세요. 그래픽과 컴퓨트가 같은 레이아웃을 사용해도 각각의 예약 슬롯 주소가 셰이더 상수와 디스크립터 명령 양쪽에서 유효해야 합니다. draw 사이의 부분 갱신, dispatch 교차, 0그룹 dispatch, 간접·인덱스 draw, 보조 명령 버퍼 실행 및 재기록을 점검하세요.
4. 할당 실패 시 `vkEndCommandBuffer`에서 오류가 반환되는지, reset과 명령 풀 재사용 뒤 이전 표가 남지 않는지 확인하세요. 동시 제출을 검사할 때는 독립된 풀과 올바르게 동기화된 큐를 사용하세요. 제출이 끝나기 전에 BO를 재사용하지 마세요.
5. `tu_image.cc`, Android ANB·AHB 가져오기, UBWC 요청 기본값, 캐시 정책, GMEM 선택, 셰이더 생성, 동기화의 dev.3 동작을 유지하세요. 데이터가 없을 때 강제 압축, 전역 SYSMEM, 프레임 제한 변경, 발열 보호 해제, 미확인 레지스터 조정을 추가하지 마세요.

## 3. 빌드 및 회귀 검사

Linux x86-64에서 [빌드 안내](../README.md)의 의존성을 준비하세요. 검증된 원본의 `sources/`만 복사하거나 아래 스크립트를 사용하세요. NDK 환경변수는 설치한 r26d 디렉터리를 가리켜야 합니다.

```sh
set -euo pipefail
test -d sources/mesa || bash scripts/fetch.sh
test -f "${ANDROID_NDK_HOME:?}/source.properties"
python3 -m unittest discover -s tests
BUILD_JOBS=4 bash build.sh
zip="dist/Radix-v$(cat VERSION)-Android.zip"
unzip -t "$zip"
sha256sum "$zip"
python3 tests/check_zip.py
```

[드라이버 시험](../tests/test_driver.py)의 `bindings`는 실제 호스트 Turnip과 Mesa no-op DRM shim을 사용합니다. 명령 기록의 차이와 BO 추가 할당량을 비교하세요. 분할 바인딩이 없는 대조군도 확인하세요. 8,192회 디스크립터 사례처럼 BO 크기가 같을 수 있습니다. 이 수치로 휴대전화의 전력이나 FPS 개선율을 계산하지 마세요.

## 4. 기기 시험표

- 먼저 앱에서 dev.3과 dev.4의 ZIP을 각각 불러오고, 전환할 때마다 완전히 종료 후 재실행하세요. 표시되는 driverInfo를 확인하세요. 첫 프레임, 메뉴에서 미션 진입, 백그라운드 왕복, 화면 재생성을 확인하세요. 색 타일, 검은 화면, 오브젝트 누락, 멈춤이 있으면 그 시점과 버전만 기록하고 dev.3으로 복구하세요.
- 같은 저장 지점과 이동 경로, 해상도, 밝기, 화면 주사율, FPS 제한, 업스케일링, 프레임 생성, 발열 보호, 충전 상태를 유지하세요. 시작 발열 등급을 맞추고 양쪽 셰이더 캐시를 같은 방식으로 예열하세요. 첫 실행은 별도로 기록하세요.
- 우선 기존 설정으로 A(dev.3) → B(dev.4) → B → A 순서로 회당 510초씩 측정하세요. 각 회차 사이에는 시작 상태로 식히세요. 정상 화면과 안전을 우선하고 시스템 발열 경고가 뜨면 중단하세요. 옵션을 지원하면 B에서 `TU_A840_BATCH_BINDINGS=0`을 추가 대조군으로 실행하세요.
- 120 Hz 화면에서 렌더링 120 FPS와 프레임 생성 ×2의 명목 목표는 240 FPS입니다. 설정과 실제 생성 수를 나누어 적으세요. 생성이 없었던 구간과 활성 구간을 구분하세요. 별도 비교로 두 버전 모두 렌더링 30 FPS, 프레임 생성 끄기를 적용하면 비슷한 출력에서 에너지를 비교할 수 있습니다. 기존 설정의 결과와 섞지 마세요.

| 버전·회차 | 유효 구간/전체 | 렌더·출력 FPS / 생성 수 | 하위 1% FPS | 프레임 P95 ms / 100 ms 이상 횟수 | 제한 구간/유효 구간 | W / mJ·렌더 프레임 | 화면·복귀 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | | | | | | | |
| B1 | | | | | | | |
| B2 | | | | | | | |
| A2 | | | | | | | |

같은 길이와 같은 정의의 구간만 비교하세요. 최근 세 구간 요약과 전체 실행 통계를 구분하고, 100 ms 이상 횟수는 측정 시간이 다르면 분당으로 환산하세요. 출력 간격 균일도, GPU 큐 추정, 가용 RAM과 스왑은 보조 지표입니다. 기기 소비 전력에는 화면과 CPU 등도 포함됩니다. FPS가 내려가면서 W만 낮아진 결과는 전력 효율 개선으로 판정하지 마세요. 같은 설정의 반복 편차가 버전 차이보다 크면 결과를 보류하세요.

## 5. 반환할 내용

- 코드 근거, 재현 명령, 실패 전후 차이, 빌드 해시, 기기 표, 미검증 사유를 구분하세요. 기기가 없으면 기기 표를 미검증으로 두세요. 원본 플레이 로그, 게임 파일, 기기 식별자와 인증 정보는 공유하지 마세요.
- 결함이 재현되면 실패 시험을 먼저 만들고 최소 수정은 별도 커밋으로 남기세요. `sources/mesa` 원본을 보존하고 `patches/`와 `patches/series.json`으로만 Mesa에 적용하세요. 경로·역적용·ZIP 검사를 유지하세요. DD-Turnip 코드를 가져오지 말고 한영 감사 문구와 제3자 고지를 유지하세요. AI 작성 커밋의 마지막 줄은 `Generated-by: LLM`입니다.
