Galaxy S26 Ultra의 Adreno 840에서 게임 화면 출력을 확인하기 위한 **Android ARM64 / KGSL 시험판**입니다. Android 11(API 30) 이상과 사용자 GPU 드라이버를 지원하는 앱이 필요합니다.

**설치**  
[Android 드라이버 ZIP 다운로드](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.3/Radix-v1.1.0-dev.3-Android.zip) 후 압축을 풀지 않고 앱의 사용자 GPU 드라이버 메뉴에서 선택하세요. 앱을 완전히 종료한 뒤 다시 시작하세요.

### 변경 사항과 확인 범위
- A840에서 LINEAR와 UBWC 판별, 메타데이터와 버퍼 크기 검사를 보강했습니다. RGBA와 BGRA가 서로 맞지 않는 버퍼를 잘못 인식하는 경우를 수정했습니다.
- 블렌드 상수 복원, 디스크립터 슬롯 및 캐시 처리, 파이프라인 할당 실패 시 정리 절차를 개선했습니다.
- 두 번의 ARM64 빌드 결과가 일치했고 호스트 검사를 통과했습니다. **실기기 화면 출력, 게임 실행과 성능은 아직 미검증입니다.**

### 테스트 방법
추가 옵션을 켜지 않은 상태에서 FieldKit H3 / HITMAN의 첫 프레임, 메뉴에서 미션 진입, 백그라운드 복귀와 화면 재생성을 확인해 주세요. 검은 배경이나 반복되는 색 타일이 나타나면 기본 드라이버 또는 기존에 정상 작동하던 버전으로 복원하고 앱을 다시 시작하세요.

**Android ZIP SHA-256**
```
e8ce62a83c5100f2a2aa0177105ba2c5771adbc4a25f63837acfb31cda20aee2
```

[검증 보고서](https://github.com/Aftty/Radix/blob/v1.1.0-dev.3/docs/1.1-validation.md) · [소스 및 빌드 방법](https://github.com/Aftty/Radix/tree/v1.1.0-dev.3) · [원본 입력 준비](https://github.com/Aftty/Radix/blob/v1.1.0-dev.3/scripts/fetch.sh) · [크레딧과 고지](https://github.com/Aftty/Radix/blob/v1.1.0-dev.3/NOTICE)

### Credits
DD-Turnip을 만든 Droid-Deck 팀과 모든 기여자분들께 감사드립니다. Mesa와 Freedreno 개발자분들께도 감사드립니다.

Special thanks to the Droid-Deck team, DD-Turnip contributors and the Mesa and Freedreno developers.

오프라인 빌드에는 이 태그의 소스에 [기준 소스 압축본](https://github.com/Aftty/Radix/releases/download/v1.0.0-r2-credits/Radix-v1.0.0-r2-credits-source.tar.xz)의 `sources/` 폴더만 복사하세요.
