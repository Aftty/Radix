**[Radix v1.2.0 Android ZIP 다운로드](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-Android.zip)** · [검증 보고서](https://github.com/Aftty/Radix/blob/v1.2.0/docs/1.2-validation.md) · [전체 소스](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-source.tar.xz) · [SHA-256 목록](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-SHA256SUMS.txt)

Adreno 840을 우선 대상으로 하는 Mesa Turnip 기반 Android ARM64/KGSL 드라이버입니다. Android 11(API 30) 이상과 사용자 드라이버를 지원하는 앱이 필요합니다.

### 변경점

- A840에서 Vulkan과 Android가 서로 다른 RGB 비트 폭이나 채널 순서를 지정했을 때 구형 핸들의 플래그만으로 UBWC가 선택되던 문제를 수정했습니다. 정상 조합의 화면 버퍼 처리는 dev.3과 같습니다.
- dev.4의 A840 정점 버퍼·동적 디스크립터 바인딩 최적화와 dev.3의 블렌드 복원, 슬롯 매핑·셰이더 캐시 및 할당 실패 처리를 포함합니다.
- 최종 ZIP 안의 HMI, 정확한 driverInfo와 패치 순서를 다시 검사합니다. 패키지 리비전은 9입니다.

### 설치와 복구

앱에서 Android ZIP을 압축 그대로 가져와 선택한 뒤 완전히 종료하고 다시 시작하세요. driverInfo에 **Radix 1.2.0**이 표시되는지 확인하세요. 첫 화면, 미션 진입, 백그라운드 복귀, 화면 재생성 중 검은 화면이나 색 타일, 멈춤이 나타나면 [dev.3 ZIP](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.3/Radix-v1.1.0-dev.3-Android.zip)을 다시 선택하고 앱을 재시작하세요.

### 검증 범위

두 독립 빌드의 ZIP이 바이트 단위로 일치했습니다. 호스트에서 Android 가져오기 2,796건과 명령 스트림 검사 10종을 통과했습니다. Galaxy S26 Ultra에서 HITMAN 정상 출력이 확인된 버전은 dev.3입니다. **v1.2.0의 실기기 화면과 장시간 안정성, 전력·발열·스왑·FPS 변화는 미검증입니다.** Adreno 810·812·825·829·830·831은 호스트 기기 생성까지 확인했습니다. 845·850은 등록하지 않았습니다.

발열 보호와 FPS 제한, 프레임 생성 설정을 변경하지 않습니다. UBWC 할당 요청과 Cyberpunk 2077 실험 옵션은 기본 꺼짐입니다.

- [최종 커밋](https://github.com/Aftty/Radix/commit/17fa2af2fd92b73599b50b59a3520cc0406972c1) `17fa2af2fd92b73599b50b59a3520cc0406972c1`
- Android ZIP SHA-256 `db42c6e3dbfa594d094d4d3dfc1026beefb888ba19f0a0dc1b4ff671cd2d7cdb`
- Mesa 27.0.0-devel `378259423449d7b45f335ae4c6b4b7d10ba61549` · NDK r26d · [빌드 방법](https://github.com/Aftty/Radix/tree/v1.2.0#빌드와-검증) · [고지](https://github.com/Aftty/Radix/blob/v1.2.0/NOTICE)

### Credits

DD-Turnip을 만든 Droid-Deck 팀과 모든 기여자분들께 감사드립니다. Mesa와 Freedreno 개발자분들께도 감사드립니다.

Special thanks to the Droid-Deck team, DD-Turnip contributors and the Mesa and Freedreno developers.
