# PROMO-01 자동 QA 검증 리포트 — HERO 5화 15분 롱폼 패키지 & v2 시니어 쇼츠 4편 (2026-12-15)

- **최종 판정**: **`FINAL_VERDICT: ALL_PASS`** (육안 시각 검수 포함: `IG-02` 엔드카드 하단 컴팩트 구역 `y=[830..1210]` 재배치로 인물 얼굴 가림 `0%` 보정 완료)
- **비용·보호 잠금**: Flow 신규 크레딧 **`0cr`**(기존 미사용 Wave 2 볼트 12클립 + 16:9 2클립 재사용) · 유료 LLM **`$0`** · 라이브 웹 6도메인 **`0B`** · `12/14~16` A/B 큐 **`0B`** · FFmpeg `max_workers=1 -threads 2 BelowNormal`.

## 1. HERO 금요 심야라디오 5화 (`2026-12-25 18:00` 성탄·연말 특집) 15분 롱폼 패키지
- **총 예상 러닝타임**: `14:31` (`6`챕터 · 4화와 0곡 중복: 〈어머니의 봄날〉 · 〈백운호 연가〉 · 〈다시 피는 동백꽃〉)
- **실보컬 `.lrc` 3종**: `uniform_split_used=False`, 조사 띄어쓰기 오류 `0건`, 5-Gate 컴플라이언스 `PASS` (`실존 가수명 0건 · 18:00 정시 · 백운호의 사랑방 · AI 가상 트로트 가수 백운호 · FTC 수수료 고지`)
- **5070 큰글씨 썸네일 2종 (`1280×720` PNG)**: `94px` 헤드라인 · WCAG AAA (`16.22~21.00:1`) · Zero-Tofu `PASS`

## 2. HERO `12/18+` v2 시니어 가독성 쇼츠 4편 (`YT 2편 + IG 2편` 완전 분리)

| Short ID | 플랫폼 트랙 | 수록곡 (실보컬) | 볼트 클립 (0cr) | 길이 | 크기 | 초반 2초 MAD | 폰트(px) | Safe Zone | `is_ai_generated` |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `hero_w3_yt_01_mothers_spring_v2` | `yt_only` | 어머니의 봄날 | `W2_HERO_Q003,W2_HERO_Q001,W2_HERO_Q005` | `20.0s` | `18,728,532B` | `11.38` | `min 82px` | **`0px PASS`** | `True` |
| `hero_w3_yt_02_camellia_snow_v2` | `yt_only` | 다시 피는 동백꽃 | `W2_HERO_Q010,W2_HERO_Q006,W2_HERO_Q008` | `20.0s` | `21,190,303B` | `6.42` | `min 82px` | **`0px PASS`** | `True` |
| `hero_w3_ig_01_yeonga_evening_v2` | `ig_only` | 백운호 연가 | `W2_HERO_Q011,W2_HERO_Q013,W2_HERO_Q015` | `20.0s` | `23,163,523B` | `35.64` | `min 82px` | **`0px PASS`** | `True` |
| `hero_w3_ig_02_sunset_comfort_v2` | `ig_only` | 내 인생의 금빛 노을 | `W2_HERO_Q016,HERO_Q14,HERO_Q18` | `20.0s` | `24,301,212B` | `31.61` | `min 82px` | **`0px PASS`** | `True` |

- **시각 QA 시트**: `deliverables/_wave3_prep/promo01_hero_20261215/qa_sheet_wave3_hero_01.png` (`4행 × 3열`: `0.5s` / `5.0s` / `18.5s` 엔드카드)
- **YT vs IG 비겹침 검증**: 4편 MP4 SHA-256 4/4 고유 · 12개 Flow 볼트 클립 0건 중복 · 4곡 0건 중복.
