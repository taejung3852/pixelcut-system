---
name: herdr
description: herdr(hc·herdr-app)로 지금 탭의 옆 패널에 다른 에이전트 세션(agy, claude, codex 등)을 띄우고, 지시를 보내고, 화면을 읽고, 끝날 때까지 기다린다.
---

# herdr로 멀티 패널 에이전트 오케스트레이션

## 전제
- `$HC_TERMINAL_ID`가 있어야 한다 (= herdr 안에서 실행 중).
- 도구: `HC=~/.local/bin/hc`, `APP=~/.local/bin/herdr-app`
- 샌드박스 환경에서 소켓 접근(`Operation not permitted`)이 막히면 `herdr-app`·`hc` 호출만 샌드박스 밖에서 실행한다.

## 1. 지시를 파일로 쓴다
긴 프롬프트를 `argv`나 `send`로 넣으면 따옴표·줄바꿈이 깨진다. 작업 폴더에 `작업지시.md`를 쓰고 **절대경로**로 가리킨다.
- 지시 안의 모든 경로는 절대경로로 쓴다.
- 결과를 저장할 파일 경로와 완료 시 매니저 호출(`hc send <manager_id>`) 또는 완료 표식 파일 지시를 포함한다.

## 2. 옆 패널에 띄운다
- **에이전트별 `argv`** (첫 지시는 항상 `argv`로 넘긴다 — 부팅 중 `send`하면 유실될 수 있다):
  - `agy`: `["agy", "-i", "Read /abs/path/작업지시.md and follow it exactly."]`
  - `claude`: `["claude", "Read /abs/path/작업지시.md and follow it exactly."]`
  - `codex`: `["codex", "--no-daemon", "-C", "/abs/folder", "Read /abs/path/작업지시.md and follow it exactly."]`
- **패널 분할**:
  1. `herdr-app ls`로 `$HC_TERMINAL_ID`가 속한 내 `pane` ID를 확인한다.
  2. 확인한 `pane` ID를 지정해 분할한다:
     ```bash
     herdr-app do pane.split --direction right --pane <paneId> --argv '["agy","-i","Read /abs/path/작업지시.md and follow it exactly."]'
     ```
- 다른 폴더에서 바로 열어야 하면 `terminal.open --folder /abs/folder --place right`를 쓴다.

## 3. 보고, 보내고, 기다린다
```bash
hc read <terminalId> --lines 30     # 화면·히스토리 보기 (--lines 0은 현재 화면만)
hc send <terminalId> "추가 지시"     # 붙여넣고 Enter (--wait로 해당 턴 종료까지 대기 가능)
hc keys <terminalId> enter          # 대화상자 넘기기 (esc, up, down, ctrl+c 등)
hc interrupt <terminalId>           # 현재 턴 멈추기 (프로세스는 유지)
hc wait <terminalId>                # 작업 종료 대기
```
- **`send` 주의**: 보내기 전 `hc read`로 상대 입력창(프롬프트 줄)에 사용자가 치고 있는 글이 없는지 확인한다.
- **완료 대기**: 직접 `sleep` 루프로 폴링하지 않고 백그라운드로 `hc wait <t>`를 걸거나 상대 작업 끝에 `hc send <manager_id>` 자동 콜백을 넣어 알림을 받는다.

## 4. 마무리
- 옆 세션의 결과는 파일로 남기게 하고, 메인 세션에는 결과 파일 경로와 핵심 요약만 가져온다.
