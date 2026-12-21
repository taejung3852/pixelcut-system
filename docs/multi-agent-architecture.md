# 5-Pane Multi-Agent Operations Architecture

단일 머신(Apple Silicon Mac)에서 **기획 · 업로드 · 댓글 · GPU 본렌더 · 신포맷 R&D**를 충돌 `0%`로 동시 가동하기 위한 `herdr` 기반 5-패널 멀티에이전트 아키텍처입니다.

---

## 1. 역할 분리 토폴로지 (5 Panes)

| 패널 역할 | 전담 리소스 (단독 소유) | 핵심 책임 | 금지 영역 |
|---|---|---|---|
| **1. 매니저 (Coordinator)** | 전략·기획·코드·QA 총괄 | 데이터 진단, 사진 검수, 작업 지시서(`ops/task_*.md`) 작성 및 패널 배차, 최종 품질 게이트 | 브라우저 직접 조작, 장시간 GPU 직접 점유 |
| **2. 채널 관리 좌 (Studio Upload)** | 무화면 Chrome `studio-2` (`127.0.0.1:9223`) | 업로드, 예약, 삭제, 10개국어 번역, 5종 `.srt`, 재생목록, 관련 동영상, 독립 탭 검증 | `:9224` 접속, 댓글/커뮤니티 조작, 개인 Chrome 접근 |
| **3. 채널 관리 우 (Studio Comments)** | 무화면 Chrome `studio-3` (`127.0.0.1:9224`) | 5단계 전수 댓글 검수, 15분 자동 순찰, 고정 댓글, 커뮤니티 투표, 읽기 전용 스튜디오 분석 수집 | `:9223` 접속, 영상 업로드/삭제/예약 변경 |
| **4. 영상 공장 (Render Factory)** | Apple M4 Metal GPU (정규 큐) | 정규 222컷 Blender Cycles 순차 렌더, `ebur128` 음압 및 키프레임 육안 QA | 브라우저 조작, 실험실과 GPU 동시 실행 |
| **5. 실험실 (R&D Lab)** | Apple M4 Metal GPU (유휴 시 전용) | 차세대 신규 포맷 프로토타입 설계, JS/EEVEE 고속 검증, 셰이더·물리·오디오 R&D | 브라우저 조작, 영상 공장과 GPU 동시 실행 |

---

## 2. 핵심 충돌 방지 설계 (Hard Resource Guards)

### A. 브라우저 3중 격리 (Zero Collision · Zero Personal-Chrome Disruption)
- 사용자 개인 Chrome(`:9222`) 및 GUI 자동화 도구(`cua-driver`, 기본 browser 서브에이전트)를 **영구 금지**한다.
- 전용 프로필 디렉터리 2개(`studio-2`, `studio-3`)를 각각 `--headless=new` + 별도 CDP 포트(`:9223`, `:9224`)로 백그라운드 상시 실행하고 `playwright-core` `connectOverCDP`로 제어한다.
- 모든 스크립트는 실행 직전 **Channel ID 가드**를 검증해 잘못된 계정/채널 조작을 원천 차단한다.

### B. 단일 GPU 배타 점유 프로토콜 (Zero Metal Contention)
- Apple Silicon Metal GPU는 **동시에 1개의 Blender 프로세스만** 허용한다.
- `영상 공장`과 `실험실` 모두 Blender 실행 직전 `pgrep -fl blender` 및 최근 2분 내 `frame_*.png` 갱신 여부를 확인한다.
- 정규 렌더 진행 중에는 `실험실`은 CPU 작업(코드 작성, 오디오 합성, 청음 QA, JS/HUD 검증)만 수행하고, GPU 해제 신호(`hc send`)를 받은 뒤에만 본 렌더를 착수한다.

### C. 파일 기반 비동기 지시 & 자동 콜백 (`hc`)
- 긴 지시는 터미널 인자 대신 절대경로 마크다운 지시서(`ops/task_*.md`)로 저장한 뒤 한 줄 명령(`Read /abs/path/task.md and follow it exactly.`)으로 전달해 따옴표/줄바꿈 깨짐을 방지한다.
- 각 작업 지시서 말미에 완료 시 매니저 터미널로 `hc send <manager_id>` 자동 깨우기 콜백을 포함해 폴링 비용 없이 즉시 다음 단계로 이어진다.
- 업로드/교체 같은 장시간 배치 작업은 **1건 완료할 때마다 진행 상태 JSON을 증분 저장**하고, **신규 업로드 독립 탭 검증 통과 직후에만 구버전을 삭제**해 중단·재개 시 중복·유실 `0건`을 보장한다.

---

## 3. 예시 패널 설정 템플릿 (`tabs.example.json`)

```json
{
  "tabs": {
    "main": {
      "name": "Manager",
      "role": "Strategy, photo gate, QA, orchestration"
    },
    "studioUpload": {
      "name": "Studio Upload (Left)",
      "browserProfile": "studio-2",
      "cdpPort": 9223,
      "role": "Uploads, scheduling, 10-language metadata, .srt, verification"
    },
    "studioComments": {
      "name": "Studio Comments (Right)",
      "browserProfile": "studio-3",
      "cdpPort": 9224,
      "role": "5-stage comment audit, 15m patrol, pinned comments, polls, read-only analytics"
    },
    "render": {
      "name": "Render Factory",
      "role": "Exclusive M4 Metal GPU sequential production queue + audio/frame QA"
    },
    "lab": {
      "name": "R&D Lab",
      "role": "Next-gen formats (JS concept -> EEVEE draft -> Cycles final when GPU idle)"
    }
  }
}
```
