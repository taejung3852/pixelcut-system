---
name: pixelcut
description: Produce end-to-end 9:16 3D glossy-clay pixel-chopping ASMR quiz Shorts and matching spoiler-free thumbnails as one set using Blender 5.3.1 Cycles Metal GPU, strict 14-pass H/V 222-cut subdivision (12,288 pixels), crisp-chewy -14.0 LUFS ASMR foley + lo-fi BGM, vector SVG HUD v3, and 10-language YouTube upload packages.
---

# PixelCut 에피소드 제작 스킬 (`영상 + 무스포 썸네일` 원세트 표준)

Every episode MUST deliver **one complete set**:
1. Final Shorts video: `exports/<NN-slug>-short.mp4` (`1080×1920`, `30fps`, **`19.25s` Turbo Loop**, `CRF 14`, `-14.0 LUFS / TP <= -1.2 dBTP`)
2. Spoiler-free thumbnail: `exports/<NN-slug>-thumb.jpg` + `episodes/<NN-slug>/thumb.jpg` (captured directly from the finished video at an early mystery slice moment — NEVER separately AI-generated and NEVER spoiling the answer!)
3. 10-language upload package: `episodes/<NN-slug>/upload.md` + 5-language `.srt` tracks (`EN / KO / JA / ES / ID`)

---

## Step 1 — Multi-Candidate Photo Gate, 3:4 Portrait Crop & Config

1. **Global Tier-1 Subject & High-Contrast Gate**:
   - Prefer universally recognizable global icons & high-engagement fandom subjects with **close-up faces (60–75% frame share)** + **1 vivid primary color accent/prop** + high figure-ground contrast so `0~3s` Viewed % clears `70%+`.
   - **Mandatory Multi-Candidate User Photo Review Gate**: NEVER unilaterally pick 1 photo and start rendering. Collect **3–4 distinct high-resolution candidate portraits**, crop each to `3:4` (`768×1024`), generate labeled `A/B/C/D` comparison sheets, and wait for user approval before rendering.
2. Crop the approved source cleanly to exact `3:4` portrait **`768×1024`** (`episodes/NN-slug/subject.png`) with zero watermarks or poster text (`lanczos` + light `unsharp`), then visually verify via `read_file`.
3. Write `episodes/NN-slug/config.json` (**HUD v3**: Japanese removed — K-Pop uses `EN + KO` only; Marvel/Global uses `EN` only by setting `questionSub: ""` and `answerSub: ""`; `easterEgg` 100% mandatory on all new episodes):
   ```json
   {
     "slug": "NN-slug",
     "image": "subject.png",
     "fps": 30,
     "durationMode": "turbo",
     "questionEn": "DO YOU KNOW WHO THIS IS?",
     "questionSub": "누구인지 아시나요?",
     "answerEn": "UPPERCASE ENGLISH NAME",
     "answerKo": "한국어 이름",
     "subtitle": "Short English Role or Tagline",
     "difficulty": 7,
     "easterEgg": { "type": "cat", "side": "left", "y": 1.45, "tStart": 11.3, "duration": 1.54, "scale": 1.15 },
     "watermark": "@Pixel-Cut-one"
   }
   ```

---

## Step 2 — Cut Plan, 8-Frame Preview Gate & Audio Check

1. Generate the strict 14-pass `H ↔ V` 222-cut timeline (`episodes/NN-slug/build/plan.json`, `revealTime = 17.25s`, `totalDuration = 19.25s`):
   ```bash
   node scripts/plan_cuts.mjs --episode episodes/NN-slug
   ```
2. Render 8 Blender Cycles diagnostic preview frames (`--preview --samples 12`, ~35s on Apple M4 GPU):
   ```bash
   blender -b --python scripts/blender_render.py -- --episode episodes/NN-slug --preview --samples 12
   ```
3. Visually inspect `episodes/NN-slug/build/blender_preview/` via `read_file` to verify continuous polymer-clay gloss from 1 block through 12,288 cubes and crisp reveal contrast.
4. Generate synchronized `.srt` tracks (`17.25→18.10s` answer, `18.12→19.20s` rewatch hook):
   ```bash
   node scripts/generate_subs.mjs --episode episodes/NN-slug
   ```

---

## Step 3 — Full Render (`19.25s MP4 + Spoiler-Free Thumbnail` One-Set Build)

Verify GPU is idle (`pgrep -fl blender`), then run the one-click builder:
```bash
./scripts/make_short.sh episodes/NN-slug 12
```
Pipeline stages:
1. `plan_cuts.mjs` — 14-pass strict `H ↔ V` 222-cut plan (`96×128 = 12,288` pixels, `19.25s` Turbo Loop).
2. `generate_audio.mjs` + FFmpeg mastering — 222-cut synced crisp-chewy ASMR (`1.5~4.5kHz` tactile band) + subtle royalty-free lo-fi BGM + punchy reveal SFX (`-14.0 LUFS / TP <= -1.2 dBTP`).
3. `render_hud.mjs` + `blender_render.py` (`12 samples`, Metal GPU Cycles, `AgX`, `OIDN`, single continuous 4-ring rounded-bevel linear `FLOAT_COLOR` geometry with flat `(0,0,1)` top custom normals; `eggHookStart = revealTime + 0.35s` = `17.60s`).
4. FFmpeg Grade C Vivid Punch (`[0:v]` only, HUD untouched) + H.264 High (`CRF 14`, `preset slow`, `yuv420p`, `+faststart`) + AAC `192kbps` -> `exports/NN-slug-short.mp4`.
5. `extract_thumb.mjs` — captures a crisp `1080×1920` JPG on an active mystery knife-slice moment -> `exports/NN-slug-thumb.jpg`.

*(For fast HUD-only updates on already-rendered frames without re-running Blender Cycles, use `./scripts/recomp_hud.sh episodes/NN-slug`, taking care not to overwrite manually adjusted spoiler-free thumbnails.)*

---

## Step 4 — End-to-End QA & Zero-Spoiler 10-Language Packaging

1. **Video & Audio QA**:
   - Verify `ebur128` (`True Peak <= -1.2 dBFS`, zero clipping) and exact duration (`~19.25s`).
   - Visually inspect 3 keyframes via `read_file`: `12.0s` 3D easter egg, `17.6s` reveal + purple hidden-object hook + Grade C color, `19.1s` clean ending before loop.
2. **Thumbnail QA**:
   - Inspect `exports/NN-slug-thumb.jpg` via `read_file` to confirm 100% spoiler-free mystery pixels, active glossy blade reflection, and sharp HUD legibility. If identity leaks early, recapture at `3.0~4.0s`.
3. **Zero-Spoiler 10-Language Upload Package (`episodes/NN-slug/upload.md`)**:
   - **Title**: Zero spoilers (never hint group/franchise/rank), `<= 60` chars, `<= 2` ALL-CAPS words, concrete figure, no copy-paste duplicates across consecutive uploads.
   - **Altered Content (`변형된 콘텐츠`)**: ALWAYS **`아니요` (No)**.
   - **Multi-Language**: EN default + 9 translations (`DE / FR / ES / JA / KO / ID / VI / PT(BR) / AR`) + 5 `.srt` CC (`EN / KO / JA / ES / ID`) + 10–15 tags + Playlist + Related Video.
   - **Post-Publish Community Loop**: Zero-spoiler pinned comment + 5-stage zero-leakage comment audit + 6-style human multilingual replies + safe creator hearts.

---

## Non-Negotiable Quality Invariants

- **Single unified block geometry**: Keep all `1..12,288` blocks in the vectorized 4-ring linear `FLOAT_COLOR` builder — never mix legacy sRGB geometry mid-video.
- **Goldilocks ASMR spectrum**: Preserve `1.5–4.5 kHz` tactile chop definition; avoid metallic clanks and heavy lowpass mud.
- **Short Post-Reveal Loop Tail**: Keep post-reveal hold at `2.00s` (`19.25s` total) and trigger the hidden-object rewatch hook at `revealTime + 0.35s` (`17.60s`) before viewers swipe away.
- **No AI-generated Shorts thumbnails**: Always capture directly from the rendered video.
