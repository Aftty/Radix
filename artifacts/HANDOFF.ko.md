# Radix v1.2.0 출시 인수인계

최종 커밋 [`17fa2af2fd92b73599b50b59a3520cc0406972c1`](https://github.com/Aftty/Radix/commit/17fa2af2fd92b73599b50b59a3520cc0406972c1)

검토 기준 dev.4 [`4f514b5632801700accdbbb7e6f678963d7f54ac`](https://github.com/Aftty/Radix/commit/4f514b5632801700accdbbb7e6f678963d7f54ac)

**[GitHub 최신 정식 릴리스](https://github.com/Aftty/Radix/releases/tag/v1.2.0)** · [드라이버 ZIP](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-Android.zip) · [전체 소스](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-source.tar.xz) · [체크섬](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-SHA256SUMS.txt) · [결함별 재현과 검사 범위](https://github.com/Aftty/Radix/blob/v1.2.0/docs/1.2-validation.md)

## 게시 확인

- 2026년 12월 28일 06:04:52 UTC에 게시했습니다. GitHub의 최신 릴리스 조회 결과는 ID `500423510`이며 draft와 prerelease가 모두 false였습니다.
- 태그 `v1.2.0`과 작업 브랜치 `radix/1.2.0`이 위 최종 커밋을 가리킵니다. `main`은 `7f6d655ff384263b28976ad63bf137b32cbbbaf0`이고 기존 태그와 브랜치의 SHA는 모두 작업 전과 같았습니다. `builds/v1.2.0`은 배포 파일 보관용입니다.
- 로컬 GitHub CLI의 첨부 요청이 HTTP 401로 실패했습니다. 기존 배포 절차를 따라 별도 보관 브랜치의 [일회성 GitHub Actions 작업](https://github.com/Aftty/Radix/actions/runs/52236397477)으로 지정한 초안에만 세 파일을 첨부했습니다. 대상 SHA와 업로드 해시를 확인하고 태그를 지정해 게시했습니다. 공개 파일 검증 후 해당 워크플로를 제거했습니다.
- 빌드 입력 커밋은 `c8abb52408e5746981f8cc7e3f9ba4455179e72a`입니다. 이후 호스트 검사와 문서만 추가했습니다. 최종 커밋에서 두 라이브러리를 각각 다시 패키징해 기존 두 ZIP과 일치함을 확인했습니다. 공개 릴리스에서 다시 받은 세 파일도 각각 원본과 바이트 단위로 같았습니다.

| 산출물 | SHA-256 |
| --- | --- |
| Radix-v1.2.0-Android.zip · 두 빌드 및 재다운로드 공통 | `db42c6e3dbfa594d094d4d3dfc1026beefb888ba19f0a0dc1b4ff671cd2d7cdb` |
| libvulkan_freedreno.so | `552e151079f6bd31ccb5eb1e9e33f493b6fa5479bd7d9b937e654f02e7c82f03` |
| Radix-v1.2.0-source.tar.xz | `66d9886e0610ec66bd73a3de307e36752923e322dd70cf384f65d6f0bc23d788` |
| Radix-v1.2.0-SHA256SUMS.txt | `8952b7459f6f465c22d3c57747423ef6a27b7cd8877790dc444ef0ea5479d9a3` |

## 수정과 검증

A840 단일 RGB 이미지에서 Vulkan과 HAL이 서로 다른 비트 폭을 지정하면 구형 핸들의 UBWC 표시를 채택할 수 있었습니다. 호스트에서 재현해 알려진 포맷 충돌을 거부하도록 수정했습니다. 정상 입력의 dev.3 버퍼 정책, dev.4 바인딩 최적화, 발열 보호를 유지했습니다. UBWC 요청과 Cyberpunk 실험은 기본 꺼짐이며 845·850은 미등록입니다. 패키지 고지의 구버전 표기와 ZIP 재검사에서 누락되던 HMI, 버전 및 패치 순서 검사도 바로잡았습니다.

고정 Mesa `378259423449d7b45f335ae4c6b4b7d10ba61549`, NDK r26d, API 30으로 독립 빌드 두 번을 마쳤습니다. 단위 12개, 패치 35개 적용·역적용, Android 가져오기 2,796건, AHB 수명 주기 22건, 명령 스트림 10종 및 변경된 ZIP 3종 거부를 확인했습니다. 공개 ZIP의 CRC, ARM64 라이브러리 1개, HMI, LOAD 4개의 16 KiB 정렬, 버전과 감사 문구 및 고지를 확인했습니다. 전체 소스 압축본을 풀고 원본 Mesa·Expat과 단위 검사도 확인했습니다.

## 남은 검증과 복구

- 별도 Claude Code의 dev.4 독립 검토 결과는 확보하지 못했습니다. 재현과 수정은 Codex가 수행했습니다. FDL 호스트 시험에 부호 비교 경고 3개와 bool 변환 경고 1개가 남았습니다.
- 실기기가 없어 v1.2.0의 HITMAN 화면, 장시간 안정성, 동시 KGSL 제출과 전력·스왑 원인은 미검증입니다. 이전 두 실행은 FPS 제한과 주사율, 측정 시간이 달랐습니다. 같은 온도와 저장 지점, 동일한 설정과 예열 후 구간으로 dev.3·dev.4·v1.2.0을 교차 비교하세요.
- 화면 손상이나 멈춤이 발생하면 [dev.3 ZIP](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.3/Radix-v1.1.0-dev.3-Android.zip)을 압축 그대로 가져와 선택하고 앱을 완전히 종료한 후 다시 여세요. driverInfo에서 `Radix 1.1.0-dev.3`을 확인하세요. 직접 대조한 복구 ZIP의 SHA-256은 `e8ce62a83c5100f2a2aa0177105ba2c5771adbc4a25f63837acfb31cda20aee2`입니다.
