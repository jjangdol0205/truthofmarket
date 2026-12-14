# Wave 3 소재함 — 주간 GitHub 벤치마킹 5개 패턴 Dry-Run 검증 보고서 (2026-12-14)

- **생성 시각**: 2026-12-14 10:32:01 KST
- **가드레일 실측**: 라이브 웹 6곳 **`0B`** · 운영 큐/매니페스트/원장 **`0B`** · `shorts_v2_hook_scorer.py` **`0B`** · 유료 LLM **`$0`** · 신규 Flow **`0cr`**

## 1. 5개 패턴 종합 Dry-Run 판정표
| # | 패턴 (출처) | 반영 파일 | Dry-Run 검증 결과 |
| :---: | :--- | :--- | :--- |
| 1 | 훅 오버레이 규칙 (`openshorts`) | `V2_1_WAVE3_SPEC.md` · `wave3_github_5patterns_spec.json` | **PASS (5/5)** — Safe Zone `0px` · 솔리드 AAA(`17.87~18.72:1`) · 밝은배경 합성 AAA(`7.82~17.22:1`) |
| 2 | 3프레임 QA + 모션 규칙 (`remotion-skill`) | `V2_1_WAVE3_SPEC.md` · `wave3_github_patterns_dryrun.py` | **PASS (5/5)** — 2초 MAD `4.2>=1.5` · 컷템포 `<=2.5s/3.5s` · 정체 `0.4s<1.2s` · 팝인 `180ms` `0px` |
| 3 | 무Whisper 단어 싱크 · Safe Zone (`claude-shorts-skills`) | `wave3_github_patterns_dryrun.py` · `test_wave3_github_patterns_dryrun_20261214.py` | **PASS (5/5)** — `whisper=False`/`tts=False` · RGBA 픽셀 실측 4변 침범 **`0px`** |
| 4 | ASS 타임스탬프 단일 규격 (`template-tiktok`) | `V2_1_WAVE3_SPEC.md` · `wave3_github_patterns_dryrun.py` | **PASS (5/5)** — `H:MM:SS.cc` 1/100초 `31건` 100% 일치 · 역전 `0건` · 겹침 `0건` |
| 5 | 훅 채점 최약점 가중 (`youtube-agent-skill`) | `wave3_github_patterns_dryrun.py` (Dry-Run 전용) | **PASS (5/5)** — 실운영 채점기 `0B` 무변경 · 숫자 편향 훅 `-17.00~-14.90점` 감점 및 순위 역전(`83.0->66.0` vs `80.7->76.78`) 입증 |

## 2. 패턴 1 (`openshorts`) 사업부별 WCAG 2.1 대비비 실측표
| 사업부 | 훅 좌표 (Safe Zone 내) | 숫자 / 질문 / 최소 px | 백플레이트 alpha | 솔리드 대비비 (AAA>=7.0) | 밝은배경 합성 대비비 (AA>=4.5) | 판정 |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **TOM** | `[116, 360, 868, 760]` | `88` / `64` / `56px` | `160` | **18.72:1** | **7.84:1** (AAA) | PASS |
| **KFG** | `[116, 360, 868, 760]` | `84` / `64` / `52px` | `165` | **17.87:1** | **7.82:1** (AAA) | PASS |
| **GBA** | `[116, 360, 868, 760]` | `78` / `62` / `56px` | `165` | **18.72:1** | **8.32:1** (AAA) | PASS |
| **HERO** | `[112, 350, 872, 820]` | `88` / `88` / `80px` | `240` | **18.38:1** | **17.22:1** (AAA) | PASS |
| **KFK** | `[116, 360, 868, 760]` | `82` / `64` / `56px` | `165` | **17.87:1** | **7.82:1** (AAA) | PASS |

## 3. 패턴 5 (`youtube-agent-skill`) 기존 5축 점수 vs 최약점(Min-Axis) 가중 보정 비교표 (Dry-Run 전용)
- **보정식**: `adjusted = round(0.75 * raw_score + 0.25 * (100 * min_axis_ratio), 2)` (실운영 `shorts_v2_hook_scorer.py` 무변경)
- **순위 역전 실측 (KFG 숫자 편향 vs 균형 훅)**: `KFG_NUM_BIAS_FLIP` (`83.00` #1 ➜ **`66.00`** #2, `-17.00`) vs `KFG_BALANCED_FLIP` (`80.70` #2 ➜ **`76.78`** #1, `-3.92`)

| 사업부 | 후보 ID | 후보 훅 텍스트 | 기존 점수 (순위) | 최약 축 (`min_axis`) | 최약점 가중 점수 (순위) | 증감 (`Δ`) |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| **TOM** | `TOM_BALANCED` | $40k/Yr Retired: 2-Yr Cash Buffer or 5? | `95.00` (#1) | `shock_or_contrast_signal` (`0.75`) | **`90.00`** (#1) | `-5.00` |
| **TOM** | `TOM_NUM_BIAS` | 24 months, 3.64%, $100k, 10 years, 60/40? | `83.00` (#2) | `shock_or_contrast_signal` (`0.15`) | **`66.00`** (#2) | `-17.00` |
| **TOM** | `TOM_CLICHE` | Shocking secret: 30% crash in 5 years? | `80.00` (#3) | `anti_cliche_authenticity` (`0.00`) | **`60.00`** (#3) | `-20.00` |
| **KFG** | `KFG_BALANCED` | Before a $300 X-Ray: Your Child's CDC 2000 Percentile? | `100.00` (#1) | `anti_cliche_authenticity` (`1.00`) | **`100.00`** (#1) | `+0.00` |
| **KFG** | `KFG_NUM_BIAS` | ±3.3 inches, 6.6 in band, 2000 chart, 30s? | `83.00` (#2) | `parent_self_substitution` (`0.15`) | **`66.00`** (#2) | `-17.00` |
| **KFG** | `KFG_NO_Q` | Your child height formula swings ±3.3 inches | `66.00` (#3) | `has_direct_question` (`0.20`) | **`54.50`** (#3) | `-11.50` |
| **GBA** | `GBA_BALANCED` | 50代新NISA、暴落-50%なら? | `100.00` (#1) | `anti_cliche_authenticity` (`1.00`) | **`100.00`** (#1) | `+0.00` |
| **GBA** | `GBA_NUM_BIAS` | 新NISA1800万円月5万円25年? | `74.60` (#3) | `shock_or_contrast_signal` (`0.15`) | **`59.70`** (#3) | `-14.90` |
| **GBA** | `GBA_NO_Q` | 暴落-40%で元値戻すには+67% | `80.80` (#2) | `has_direct_question` (`0.20`) | **`65.60`** (#2) | `-15.20` |
| **HERO** | `HERO_BALANCED` | 찬 바람 부는 저녁, 그리운 어머니 사연 있으신가요? | `87.60` (#1) | `senior_readability_brevity` (`0.65`) | **`81.95`** (#1) | `-5.65` |
| **HERO** | `HERO_DRY_INFO` | 금요일 저녁 6시 라디오 방송 사연 안내입니다 | `76.92` (#2) | `warm_question_invitation` (`0.35`) | **`66.44`** (#2) | `-10.48` |
| **HERO** | `HERO_CLICHE` | 충격적인 대박 어머니 사연 100% 보장 들려드려요? | `70.02` (#3) | `anti_cliche_authenticity` (`0.00`) | **`52.52`** (#3) | `-17.50` |
| **KFK** | `KFK_BALANCED` | 1년 4cm 미만, 우리 아이 몇%? | `95.00` (#1) | `parent_self_substitution` (`0.75`) | **`90.00`** (#1) | `-5.00` |
| **KFK** | `KFK_NUM_BIAS` | 1년 4cm, 2년 8cm, 2017 기준? | `75.30` (#2) | `parent_self_substitution` (`0.15`) | **`60.22`** (#2) | `-15.08` |
| **KFK** | `KFK_NO_Q` | 우리 아이 뼈나이 2년 차이 성장 기록 | `71.00` (#3) | `has_direct_question` (`0.20`) | **`58.25`** (#3) | `-12.75` |
