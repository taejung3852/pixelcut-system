# PixelCut System — 3D ASMR Quiz Shorts Production & Multi-Agent Operations Playbook

순수 **시스템 설계 · 제작 노하우 · 멀티에이전트 운영 매뉴얼 · 커스텀 스킬**만 모아 둔 공개 아카이브입니다.  
*(실제 에피소드 미디어, 인물 이미지, 업로드 일정표, 회차 기획 목록, 브라우저 로그인 세션/쿠키는 일절 포함하지 않습니다.)*

---

## Repository Structure

```text
pixelcut-system/
├── README.md
├── docs/
│   ├── channel-playbook.md            # 채널 포맷 · 3D/오디오/HUD v3 스펙 · 사진 선정 공식 · 2+1+1 편성 · 무스포 패키징 · 10개국어/5 SRT
│   ├── multi-agent-architecture.md    # 5-패널 멀티에이전트 역할 분리 · GPU/브라우저 리소스 충돌 방지 설계
│   └── retention-audit-playbook.md    # 실측 기반 쇼츠 리텐션 진단 · 데드테일 절단 · R&D 2단계 게이트(JS→Cycles) 노하우
├── agents/
│   ├── studio-upload.md               # 업로드 · 예약 · 10개국어 번역 · 5개국어 .srt · 독립 탭 검증 매뉴얼
│   ├── studio-comments.md             # 5단계 누락 제로 댓글 검수 · 6종 변주 정성 답글 · 안전 하트 · 요청 알림 루틴
│   ├── render-factory.md              # Apple M4 Metal GPU 순차 렌더 큐 · 음압/프레임 QA 매뉴얼
│   └── rd-lab.md                      # 차세대 신규 포맷 R&D · 물리/셰이더/오디오 설계 · 고속 드래프트 원칙
├── skills/
│   ├── pixelcut/SKILL.md              # 9:16 3D 유광 클레이 픽셀 칼질 ASMR 원세트 제작 스킬 (아래 scripts/ 사용법)
│   ├── using-youtube-skills/SKILL.md  # 라이브 YouTube Studio 실측 진단 및 스킬 라우팅 매뉴얼
│   └── herdr/SKILL.md                 # herdr(hc·herdr-app) 기반 멀티 패널 에이전트 오케스트레이션 스킬
├── scripts/                           # 정규 222컷 제작 엔진 (실험실 R&D 스크립트 제외)
│   ├── make_short.sh                  # 원클릭 222컷 풀렌더 + 썸네일 생성 CLI
│   ├── recomp_hud.sh                  # HUD 오버레이만 ~18초 고속 재합성
│   ├── remux_audio.sh                 # 오디오만 고속 재합성·라우니즈 마스터링
│   ├── plan_cuts.mjs                  # 14패스 H↔V 222컷 19.25s 타임라인 플래너
│   ├── blender_render.py              # Blender 5.3.1 Cycles Metal GPU 3D 렌더러
│   ├── easter_eggs.py                 # 3D 배경 이스터에그 오브젝트 모듈
│   ├── generate_audio.mjs             # 222컷 1:1 동기화 ASMR + BGM + 리빌 SFX 빌더
│   ├── hud.html / render_hud.mjs      # 벡터 SVG HUD v3 투명 오버레이 렌더러
│   ├── generate_subs.mjs              # 12개국어 무스포 .srt CC 자막 생성기
│   ├── extract_thumb.mjs              # 무스포 칼질 순간 썸네일 캡처
│   └── monitor.mjs                    # 로컬 렌더 진행률 실시간 모니터
└── package.json                       # Node 의존성 (playwright-core 등)
```

> **Quick Start**: `skills/pixelcut/SKILL.md`가 아래 제작 스크립트를 에이전트가 호출하는 실행 매뉴얼입니다.  
> 로컬에서 실행하려면 `npm install` 후 로열티프리 사운드 에셋(`assets/sfx/`, `assets/bgm/`)과 에피소드 폴더(`episodes/01-example/subject.png`, `config.json`)를 배치하고 `./scripts/make_short.sh episodes/01-example 12`를 실행하면 됩니다.

## Prerequisites & Optional Dependencies

- **222-Cut Production Engine (`scripts/` + `skills/pixelcut`)**:
  - Blender 5.3+ (Cycles GPU), FFmpeg, Node.js 20+, Google Chrome, `npm install` (`playwright-core`)
  - 로컬 로열티프리 사운드 파일(`assets/sfx/`, `assets/bgm/` — 저작권/용량상 미포함)
- **`skills/using-youtube-skills` (선택 의존성)**:
  - 라이브 YouTube Studio 7대 실측 수집과 2지표 3단 진단은 **단독 사용 가능**합니다.
  - 4절의 `yt-audit` · `yt-retention` · `yt-viral` · `yt-package` (`title.py`, `retention.py`, `swipe.py`) 연동까지 사용하려면 오픈소스 [**Jakeschincariol/youtube-agent-skill** (MIT)](https://github.com/Jakeschincariol/youtube-agent-skill)을 함께 설치하세요:
    ```bash
    git clone https://github.com/Jakeschincariol/youtube-agent-skill.git
    cp -r youtube-agent-skill/skills/yt-* ~/.claude/skills/
    ```
- **`skills/herdr` (선택 의존성)**:
  - 멀티 패널 에이전트 오케스트레이션용 `herdr` CLI (`hc`, `herdr-app`) 환경에서 동작합니다.

## Core System Pillars

1. **Production Quality Invariants** — Blender Cycles Metal GPU 단일 연속 4링 라운드 베벨 + 선형 `FLOAT_COLOR` + `1.5~4.5kHz` 크런치 ASMR (`-14.0 LUFS / TP <= -1.2 dBTP`) + 벡터 SVG `HUD v3` + Grade C 색보정.
2. **Retention-Engineered Packaging** — `0~3s` 고대비 초근접 사진 공식(`계속 시청함 70%+`), `19.25s` 터보 루프(포스트-리빌 `2.00s` + `17.60s` 이스터에그 재시청 훅), 완전 무스포 제목/썸네일, 10개국어 번역 + 5 `.srt` CC.
3. **5-Pane Resource-Isolated Multi-Agent Ops** — 매니저(기획/검수) · 스튜디오 좌(업로드 `:9223`) · 스튜디오 우(댓글/커뮤니티 `:9224`) · 영상 공장(정규 GPU) · 실험실(신포맷 R&D)을 완전 분리해 충돌 `0%`로 병렬 운영.
4. **Zero-Leakage Community Loop** — 5단계 전수 댓글 검수 + 6종 변주 국적·언어 맞춤 1~2문장 정성 답글 + 안전 하트 + 요청자 무스포 공개 알림 루프.
