# Benchmark v2.1 (Wave 3 Pre-Launch Visual Polish & Weekly GitHub 5-Pattern Spec)

- **Status**: Wave 3 Prep Vault Spec & Isolated Dry-Run Verified (`2026-12-14 10:25 KST` Chairman Directive)
- **Apply Before**: Wave 3 production launch (`2026-12-18+`, Gate 1 `2026-12-18 08:15 KST` unlock, max 2 new Flow clips/div/week per `config/niche_profiles.json`)
- **Non-Interference Lock**: Live web 6 domains **`0B`** · `12/14~28` queue/manifests/ledgers/R2 **`0B`** · Production `shorts_v2_hook_scorer.py` **`0B`** · Paid LLM **`$0`** · New Flow **`0cr`**.
- **Machine-Readable Spec**: `deliverables/_wave3_prep/wave3_github_5patterns_spec.json`
- **Isolated Dry-Run Verifier & Report**: `cloud_automation/wave3_github_patterns_dryrun.py` · `deliverables/_wave3_prep/wave3_dryrun_report_20261214.md`

---

## Baseline Mandatory v2.1 Visual Improvements (2026-12-13 Chairman QA Review — Preserved)
1. **TOM · GBA `5.0s` Body Cut — Single-Line Giant Metric (`56px+`)**:
   - Compress the 3-row compact comparison box (`info_rows`) into a **single-line key number/metric at `56px+`** (e.g., `SMH $427.03 · 恐怖 9.1/100`) to eliminate dense small Kanji/text crowding on mobile screens.
2. **Reduced Center Scrim Area & Lower Opacity for Flow Real-Shot Openness**:
   - Shrink the center semi-transparent dark card footprint and lower panel alpha (`224 -> 145~165` or compact floating bands) so Flow live-action footage breathes clearly while maintaining strict `1080×1920` Safe Zone `0px` intrusion (`x=[96..888)`, `y=[288..1248)`).
3. **Atomic Multi-Word `highlight_kw` Wrapping**:
   - Keep `highlight_kw` phrases grouped atomically during line wrapping so multi-word Accent Pills never split across line breaks.

---

## Weekly GitHub Benchmarking 5 Patterns (Wave 3 Prep Vault Standard — 2026-12-14)

### 1. 훅 오버레이 규칙 (`openshorts` 패턴 — 첫 2초 큰 숫자·질문 오버레이 5개 사업부 표준)
- **공통 Safe Zone (`1080×1920`)**: `x=[96..888)` (`792px`), `y=[288..1248)` (`960px`) — Top `288px` / Bottom `672px` / Left `96px` / Right `192px` 침범 **`0px`** 강제.
- **타이밍**: `0.00~0.50s` 고대비 표지(Cover) ➜ `0.50~2.00s` 순수 훅(큰 숫자·질문 전용, 산문·인사말 0건).
- **고대비 규격 (WCAG 2.1)**: 솔리드 백플레이트 대비비 **`>= 7.0:1` (AAA)** · 반투명 스크림(`alpha 155~165`)이 밝은 실사 배경(`RGB(190,190,190)`) 위에 합성된 최악 조건에서도 **`>= 4.5:1` (AA)** 이상 보장 + 외곽선 `3~4px` (`#080C12` / `#000000`).

| 사업부 | 타깃 / 언어 | 첫 2초 훅 좌표 (`x0..x1, y0..y1`) | 숫자 / 질문 폰트 크기 (최소) | 전경색 / 백플레이트 (alpha) / 외곽선 | 악센트 필 & 가드레일 |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **TOM** | 50~70대 은퇴 (`en`) | `x=[116..868], y=[360..760]` | 숫자 `88px` · 질문 `64px` (최소 `56px`) | `#FFFDF6` / `#0A101A` (`a=160`) / `4px #080C12` | `#D4443A` / `#F4CC66` · Zero-Hangul · 동적 시세 |
| **KFG** | 30~40대 글로벌 부모 (`en`) | `x=[116..868], y=[360..760]` | 숫자 `84px` · 질문 `64px` (최소 `52px`) | `#FFFFFF` / `#0C1A16` (`a=165`) / `3px #080C12` | `#248666` / `#F4D06C` · US CDC 2000 · Zero-Hangul |
| **GBA** | 50~70대 新NISA (`ja`) | `x=[116..868], y=[360..760]` | 숫자 `78px` · 질문 `62px` (최소 `56px`) | `#FFFDF6` / `#0A101A` (`a=165`) / `4px #080C12` | `#C6423A` / `#F4CC66` · 금칙어/금칙행두 0건 · `56px+` 1줄 |
| **HERO** | 50~70대 시니어 (`ko`) | `x=[112..872], y=[350..820]` | 사연훅 `88px` · 가사 `96px` (최소 `80px`) | `#FFF0B4` / `#000000` (`a=240`) / `4px #000000` | `#AE7622` / `#FFE07E` · 회색 글씨 0건 · 실보컬 `.lrc` |
| **KFK** | 30~40대 한국 부모 (`ko`) | `x=[116..868], y=[360..760]` | 숫자 `82px` · 질문 `64px` (최소 `56px`) | `#FFFFFF` / `#0C1A16` (`a=165`) / `3px #080C12` | `#228462` / `#F4D06C` · 1줄 `<=12자` · 비의료/금지어 0건 |

---

### 2. 3개 대표 프레임 QA + 모션 규칙 (`remotion-skill` 패턴)
기존 3대표 프레임(`0.5s` 표지 · `5.0s` 본문 · `endcard`) QA 체크리스트에 아래 **4대 모션 규칙**을 영구 추가한다:
1. **초반 2초 훅 모션 변화 (`first_2s_motion_delta`)**: `0.0s -> 0.5s -> 1.5s` 구간 정적 컷 금지 — 연속 프레임 평균 절대 휘도차 `MAD >= 1.5` (0.0초 미세 카메라/패닝/텍스트 진입 모션 필수).
2. **컷 전환 템포 (`cut_tempo_guard`)**: 금융·성장 4사(`TOM/KFG/GBA/KFK`) 최대 단일 정적 컷 유지 `<= 2.5s`, 시니어 라디오(`HERO`) `<= 3.5s` (시각 정체 방지).
3. **정적 프레임 정체 방지 (`stagnant_plateau_guard`)**: 영상 전 구간에서 연속 `>= 1.2s` 동안 프레임 간 변화량 `MAD < 0.35`인 정체 구간 `0건`.
4. **텍스트 팝인 & 안전여백 클램프 (`text_popin_envelope`)**: 훅·자막 텍스트 팝인 `120~260ms` (`4~8프레임 @ 30fps`), 스케일 오버슈트 `<= 1.06` 이내에서도 바운딩 박스가 Safe Zone `[96..888) × [288..1248)` 밖으로 **`0px`** 이탈 금지.
- **3프레임 체크포인트 매트릭스**:
  - **`0.5s` 표지**: 0% 전면 암막 · 첫 2초 훅 모션 시작 · 0px Safe Zone · 유료가격/인사말 0건.
  - **`5.0s` 본문**: TOM/GBA `56px+` 단일행 지표 · Flow 배경 개방감(`alpha <= 165`) · 무TTS 단어 싱크 활성 · 정체 구간 0건.
  - **`endcard` (`End-2.5s..End`)**: 2.5초 고정 가독성 · 단일 CTA + 2지선다 투표 · 하단 `672px` 침범 `0px` · 법적 고지 포함.

---

### 3. 무Whisper · 컷/비트 기준 단어 싱크 자막 & Safe Zone `0px` Assert (`claude-shorts-skills` 패턴)
- **Zero-Whisper & Zero-TTS Lock**: `whisper_used == False` · `tts_used == False` 강제 (`HERO`는 실보컬 `.lrc` 타임코드 전용, `uniform_split_used == False`).
- **컷·비트 기반 단어 강조 알고리즘**:
  - 토큰 분절: EN 공백 단어 / KO 어절(조사 고아 줄바꿈 방지) / JA 금칙행두(`JA_KINSOKU_NO_START`) 안전 분절.
  - 타이밍 배분: 각 컷 윈도우 `[cut_start, cut_end]` 내에서 BGM 비트 격자(`60 / bpm`) 또는 음절·문자 가중치 비례로 단어별 활성 구간 `[w_start, w_end]`를 할당(`sum(word_dur) == cut_dur`, 최소 단어 유지 `>= 0.18s`, 단어 간 겹침 `0건` · 빈틈 `0건`).
- **픽셀 단위 Safe Zone `0px` Assert**: dry-run 렌더링된 `1080×1920` RGBA 자막 프레임 전량을 `shorts_v2_compliance_gate.assert_overlay_safe_zone_zero_intrusion()`로 검사해 4변 침범 `0px`을 입증.

---

### 4. ASS 자막 타임스탬프 단일 표준 규격 (`template-tiktok` 패턴)
- **단일 표준 포맷**: **`H:MM:SS.cc`** (고정 1/100초 센티초, 정규식 `^\d:\d{2}:\d{2}\.\d{2}$`, `0<=H<=9`, `0<=MM<=59`, `0<=SS<=59`, `0<=cc<=99`).
- **반올림 이월 방지**: `total_cs = int(round(sec * 100))` 정수 센티초 변환 후 `divmod` 분해하여 `SS=60` / `cc=100` 오류 원천 차단.
- **Fail-Closed 검증 불변식 (`validate_ass_dialogue_events`)**:
  - SRT 쉼표(`00:00:01,500`)·2자리 시(`00:00:01.50`)·밀리초 3자리(`0:00:01.500`) 전면 거부.
  - **역전 `0건`**: 모든 `Dialogue` 이벤트에서 `start_cs < end_cs` 엄수.
  - **겹침 `0건`**: 동일 레이어 연속 이벤트에서 `prev.end_cs <= cur.start_cs` 엄수.

---

### 5. 훅 채점 최약점 가중 보정 (`youtube-agent-skill` 패턴 — Dry-Run 전용)
- **실운영 무변경 원칙**: 현행 `cloud_automation/shorts_v2_hook_scorer.py` 및 `12/14~28` 큐 파일은 **`0B` 무변경** 유지.
- **5축 정규화 & 최약점(min-axis) 가중 공식 (Dry-Run 비교 검증 전용)**:
  - 기존 `shorts_v2_hook_scorer.score_single_hook_candidate()`의 4개 사업부 축(`axis_i / weight_i ∈ [0,1]`) + 5번째 진정성/비클리셰 축(`anti_cliche_authenticity = 1.0 if penalty == 0 else 0.0`)으로 5축 벡터 산출.
  - `min_axis_ratio = min(5 normalized axes)`를 추출하고 보정 점수 산출:
    $$\text{adjusted\_score} = \text{round}\big(0.75 \times \text{raw\_score} + 0.25 \times (100.0 \times \text{min\_axis\_ratio}),\; 2\big)$$
  - **효과**: 숫자만 나열하고 질문·대비·부모대입 중 1축이 붕괴(`0.15~0.20`)한 '숫자 편향 훅'에는 최대 `-17~-21점` 보정이 적용되어, 전 축이 고르게 탄탄한 균형 훅이 상위로 역전 승격됨을 dry-run 비교표(`deliverables/_wave3_prep/wave3_dryrun_report_20261214.md`)로 입증.

---

## HERO 5070 시니어 가독성 표준 프리셋 (`12/18+` 신규 제작분 전용 · 2026-12-15)
- **기계 판독 프리셋 파일**: `deliverables/_wave3_prep/hero_senior_readability_preset_v1.json`
- **적용 시점**: `2026-12-18 14:00 KST` 이후 신규 제작분 전용 (현행 `12/15~16` A/B 큐 `0B` 무간섭).
- **시니어 큰글씨·고대비 규격 (`WCAG AAA` 실측 검증)**:
  - **최소 폰트 하한**: **`80px`** (`malgunbd.ttf`, Zero-Tofu 검증) — 사연 훅 `88px`(1줄 `<= 9자`, 최대 2줄), 실보컬 가사 `96px`(1줄 `<= 8자`, 최대 2줄), 엔드카드 롱폼 유도 `82px`(1줄 `<= 9자`, 최대 2줄).
  - **회색 글씨 `0건` · WCAG AAA 대비비 (`#000000` `alpha=240` + `4px #000000` 외곽선)**:
    - 훅 크림옐로우 `#FFF0B4`: 솔리드 **`18.38:1`** · 밝은 배경(`RGB 190`) 합성 **`17.22:1`** (**AAA**)
    - 가사 순백색 `#FFFFFF`: 솔리드 **`21.00:1`** · 밝은 배경 합성 **`19.68:1`** (**AAA**)
    - 활성 가사 골드 `#FFE07E`: 솔리드 **`16.22:1`** · 밝은 배경 합성 **`15.20:1`** (**AAA**)
- **차분한 컷 템포 & 관련 동영상 버튼 보호**:
  - 컷 유지 **`3.0~3.5초`** + 부드러운 크로스페이드 **`0.6~0.8초`** + 텍스트 페이드인 `220~260ms` (`scale <= 1.03`, 급점프컷·깜빡임 `0건`).
  - `1080×1920` RGBA 3프레임(`hook`, `lyric`, `endcard_related_bridge`) 전량 `shorts_v2_compliance_gate.assert_overlay_safe_zone_zero_intrusion()` **`0px` 침범 PASS** — 하단 `672px`(`y>=1248`) 완전 공백 보장으로 YouTube Shorts 하단 **관련 동영상 버튼**을 시니어가 가림 없이 터치 가능.
  - 오디오·컴플라이언스: 무TTS(`tts_used=false`), 실보컬 `.lrc` 싱크(`uniform_split_used=false`), `containsSyntheticMedia=true`, `백운호의 사랑방`·`매주 금요일 저녁 6시(18:00)`·`AI 가상 트로트 가수 백운호`·FTC `수수료` 고지 필수, 실존 가수(`황영웅`/`임영웅`)·`18:15`·질병 효능어 **`0건`**.
