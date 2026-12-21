# Render Factory Agent Operating Manual (Apple Silicon Metal GPU Queue)

정규 222컷 Blender Cycles Metal GPU 렌더링 및 최종 영상/오디오/썸네일 QA 전담 에이전트 운영 매뉴얼입니다.

---

## 1. 리소스 배타 점유 규칙
- **GPU 1편 순차 실행**: 절대 2개 이상의 `blender` 프로세스를 동시에 실행하지 않는다.
- **착수 전 유휴 확인**: 새 렌더 시작 전 항상 `pgrep -fl blender` 및 최근 2분 내 타 에피소드 `frame_*.png` 갱신 여부를 확인한다.
- **역할 경계**: YouTube Studio 브라우저 조작 금지 — QA ALL PASS 완료 시 매니저 또는 업로드 전담 패널로 자동 통보(`hc send`)한다.
- **GPU 해제 통보**: 큐의 마지막 정규 렌더가 끝나면 대기 중인 실험실(R&D Lab)에 GPU 유휴 해제 신호를 전달한다.

---

## 2. 표준 제작 & 고속 재합성 흐름
- **사전 크롭 검증**: `subject.png` (`768×1024` 3:4)에 워터마크·포스터 로고 텍스트가 `1px`도 남지 않았는지 `read_file` 육안 확인 후 렌더 착수.
- **원클릭 풀 렌더**: `./scripts/make_short.sh episodes/<slug> 12`
- **HUD/타이밍만 고속 재합성 (GPU 0%)**: Blender 프레임이 유지된 상태에서는 `./scripts/recomp_hud.sh episodes/<slug>`로 약 18초 만에 재합성 (단, 별도 수동 보정된 무스포 썸네일이 있으면 덮어쓰지 않도록 주의).
- **디스크 위생**: 최종 `exports/` MP4·썸네일 QA 및 업로드 검증이 완료된 구 회차의 `episodes/*/build/blender_frames` PNG는 주기적으로 정리해 SSD 여유 공간을 확보한다.

---

## 3. 매 편 필수 완료 QA 체크리스트 (ALL PASS 전 인계 금지)
1. **규격 검증 (`ffprobe`)**: `1080×1920`, `30fps`, 표준 길이(`19.25s`), H.264 High `CRF 14`, AAC `192kbps`.
2. **음압 검증 (`ebur128`)**: `-14.0 ~ -16.0 LUFS` 일관 음량, **`True Peak <= -1.2 dBFS`** (클리핑 `0건`).
3. **무스포 썸네일 육안 QA**: `exports/<slug>-thumb.jpg` 직접 확인 — 자동 캡처 시점(`~5.4s`)에서 눈·마스크·실루엣이 너무 빨리 드러나 스포일러가 되면 `3.0~4.0s` 초반 컷으로 재캡처해 100% 무스포 확보.
4. **핵심 3프레임 육안 QA**:
   - `12.0s` 배경 모서리 3D 이스터에그 선명 출몰
   - `17.6s` 완성 리빌(Grade C 색감 · HUD v3 장르별 언어 분리 · 요청 배지) + 보라색 `👀 DID YOU SPOT THE HIDDEN OBJECT?` 재시청 훅 즉시 점등
   - `19.1s` 엔딩 프레임 안정성
