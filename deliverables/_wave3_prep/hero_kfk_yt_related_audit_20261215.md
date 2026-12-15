# HERO · KFK 유튜브 쇼츠 '관련 동영상 -> 롱폼' 우회 동선 점검 및 HERO 5070 프리셋 감사 보고서 (2026-12-15)

- **작성 일시**: `2026-12-15 11:15 KST` (`marketing_promo 849c7334`)
- **지시 근거**: 총 회장님 `2026-12-15 11:03 KST` 지시 (본방 `9522c1b0` 경유)
- **비간섭 잠금**: 현행 `12/15~16` A/B 쇼츠/릴스 큐·매니페스트 **`0B` 무변경** · 실서버 웹 6도메인 **`0B`** · 유료 LLM **`\$0`** · 신규 Flow **`0cr`** · YouTube Studio 브라우저 봇 자동화 **`0건`** (계정 제재 원천 차단).

---

## 1. YouTube Data API v3 '관련 동영상(Related Video)' 공식 지원 여부 & 쇼츠 점검 결과

1. **공식 YouTube Data API v3 지원 여부**: **미지원 (Not Supported)**
   - `videos.insert` / `videos.update` 리소스 스펙(`developers.google.com/youtube/v3/docs/videos`)에 쇼츠 하단 `Related Video` 연결 필드가 존재하지 않음 (`YouTube Studio 웹 / 모바일 앱 수동 UI 전용`).
   - 댓글 상단 고정(`Pin Comment`) 및 채널 프로필 배너 외부 링크 편집 역시 공식 API 미지원(`Studio UI 전용`).
2. **HERO (`@김쌤의영웅라디오` · `UCVsUonyLFpyWHfLi0tqJzPg`) 최근 쇼츠 8편 점검**:
   - 공개 HTML 프로브(`reelMultiFormatLinkViewModel` / `multiFormatLink`) 기준 최근 8편(`NrGbUrfhV4Q`, `XT1JHeR-MYI`, `GGoXqzl0dKU`, `0_HP9O85Y0E`, `ngKhCi1Tzh0`, `Ps0xGQEalU8`, `022qRf7gLyk`, `evuoKmVnuYI`) 모두 `linked=False`로 관측됨 *(※ 비로그인 공개 HTML 기준이며 YouTube 클라이언트 측 동적 렌더링 가능성이 있으므로, Studio 화면에서 최종 확인 필요)*.
   - **오늘 쇼츠(`NrGbUrfhV4Q`, 12/15, `〈어머니의 봄날〉`) 최우선 연결 대상 롱폼**:
     - **1순위 (15분 완곡 정규 1화 — 곡 일치)**: `[1화·연속극장 1부] 어머님 감동 사연 2편 & 백운호 대표곡 3곡 완곡 연속 듣기 | 어머니의 봄날 · 백운호 연가 · 다시 피는 동백꽃` (`15:02`)
       - URL: `https://www.youtube.com/watch?v=QRMLZZzhtnE`
     - **대안 (최신 정규 3화 — 12/11, 곡 일치)**: `[심야라디오 3화] "어머니, 고운 봄날이 다시 옵니다" 백운호 [어머니의 봄날] 사연 3편 & 주요 소식 #백운호 #김쌤의영웅라디오` (`10:10`)
       - URL: `https://www.youtube.com/watch?v=T7Z2_aKhMqo`
   - **고조회수 HERO 최근 쇼츠 추가 연결 추천 (1분 동시 작업 고효율)**:
     - `GGoXqzl0dKU` (`12/13`, **1,126회**, `〈고향역 첫차〉`) -> **`ST1k-nKO2L4`** (`15:09`, `[2화·연속극장 2부] ... 항구의 등불 · 고향역 첫차 · 금빛 노을`, `https://www.youtube.com/watch?v=ST1k-nKO2L4`)
     - `0_HP9O85Y0E` (`12/12`, **572회**, `〈다시 피는 동백꽃〉`) -> **`QRMLZZzhtnE`** (`15:02`, `https://www.youtube.com/watch?v=QRMLZZzhtnE`)
     - `ngKhCi1Tzh0` (`12/11`, **234회**, `〈어머니의 봄날〉` 본방 예고) -> **`T7Z2_aKhMqo`** (`10:10`, `https://www.youtube.com/watch?v=T7Z2_aKhMqo`)
     - `XT1JHeR-MYI` (`12/14`, **31회**, `〈어머니의 봄날〉`) -> **`QRMLZZzhtnE`** (`15:02`)
3. **KFK (`@kidsfit01` · `UCZb2uBYNLfld4CkQl0CvWLQ`) 최근 쇼츠 8편 점검**:
   - 최근 8편(`S-_LC99GRmg`, `m3ehlY4Lj_g`, `957kxcMS4n0`, `eERMb9qfNAg` 64회, `OVMU6zb2IUg`, `rEk6uh52olw` 47회, `UegiYgAmuWo` 209회, `s6M_-UbgePY` 389회) 모두 공개 HTML 기준 `linked=False`.
   - **연결 대상 대표 롱폼 (`3:45`)**: `같은 엄마 아빠 밑에서 형제 최종 키가 10cm 벌어지는 이유｜초등 밤 10시·책상·뼈나이 시차 3가지 시간표`
     - URL: `https://www.youtube.com/watch?v=hqPLcYKikPk`

---

## 2. HERO · KFK 롱폼 설명란 · 댓글 · 채널 프로필 1번 링크 실전 점검 및 공식 API 정비

### A. 라이브 HTTP 응답 실측 (11/11 ALL PASS · `404` 0건)
| 구분 | URL | 1차 응답 | 최종 응답 |
| :--- | :--- | :---: | :---: |
| HERO 대표 단축 | `https://paradise-hero.com/go/yt` | `302` | `200 OK` |
| HERO 라디오 단축 | `https://paradise-hero.com/go/yt-radio` | `302` | `200 OK` |
| HERO 아침카드 단축 | `https://paradise-hero.com/go/yt-card` | `302` | `200 OK` |
| HERO 라디오 직접 | `https://paradise-hero.com/radio` | `200` | `200 OK` |
| HERO 네이버 공식관 | `https://cshop.naver.com/paradiseshop` | `200` | `200 OK` |
| HERO 쿠팡 공식관 | `https://influencers.coupang.com/s/paradisehero` | `200` | `200 OK` |
| HERO 사연/카드 구경로 | `https://paradise-hero.com/story.html` · `/vip.html` | `308` | `200 OK` |
| KFK 대표 단축 | `https://kidsfit.co.kr/go/yt` | `302` | `200 OK` |
| KFK B안 단축 | `https://kidsfit.co.kr/go/yt-b` | `302` | `200 OK` |
| KFK 2p 샘플 PDF | `https://kidsfit.co.kr/go/yt-sample` | `302` | `200 OK` |

### B. 채널 프로필 1번 링크 실측
- **HERO (`@김쌤의영웅라디오`)**: 헤더 1번 링크 `paradise-hero.com` (`HTTP 200`), 실존 가수(`황영웅`/`임영웅`) **`0건`**. *(참고: 채널 소개 텍스트의 `매주 화·금 저녁 6시`는 필요 시 Studio에서 `매주 금요일 저녁 6시`로 정리 가능)*
- **KFK (`@kidsfit01`)**: 헤더 1번 링크 `kidsfit.co.kr` (`HTTP 200`), 제휴 **`0건`**. *(참고: Studio UI 전용인 채널 프로필 1번 링크를 `https://kidsfit.co.kr/go/yt`로 바꾸면 유튜브 유입 추적이 정밀해지며, 채널 소개 텍스트의 `"진단"` 2건도 `"확인"`으로 교체 권장)*

### C. 공식 YouTube Data API v3 정비 완료 내역 (Readback 100% 검증)
1. **HERO `T7Z2_aKhMqo` (심야라디오 3화)**:
   - 설명란 최상단에 `https://paradise-hero.com/go/yt` 및 `https://paradise-hero.com/go/yt-card` 추가 (`videos.update`).
   - 자체 댓글(`UgxSD8pzugofy4VcmbZ4AaABAg`)에서 구 금지 시간표 `(화·금 18:15 방송)` 제거 -> `매주 금요일 저녁 6시(18:00)` + `/go/yt` + 네이버·쿠팡 공식관 + `AI 가상 트로트 가수 백운호` + FTC 수수료 고지 반영 (`comments.update`).
2. **HERO `QRMLZZzhtnE` (15분 연속극장 1화) & `ST1k-nKO2L4` (15분 연속극장 2화)**:
   - 설명란은 이미 3대 링크(`/go/yt`·네이버·쿠팡) + FTC + AI 고지 + 실존 가수 `0건` 정상 확인.
   - 자체 댓글(`UgxqKP3Qkb-v1BS-J6B4AaABAg`, `UgzpcXwQ9u7bNOTAZvx4AaABAg`)에 공식 네이버(`cshop.naver.com/paradiseshop`)·쿠팡(`influencers.coupang.com/s/paradisehero`)·`/go/yt`·`/go/yt-card`·AI·FTC 고지를 일괄 표준화(구 `link.coupang.com/re/AFFSRP` 원시 검색 링크 제거).
3. **KFK `hqPLcYKikPk` (`3:45`) · `1E83G6oazUo` (`2:14`) · `xSn43NIFEPU` (`2:14`)**:
   - 설명란·댓글의 `https://kidsfit.co.kr/go/yt` · `https://kidsfit.co.kr/go/yt-sample` 및 제휴 `0건` 유지.
   - KFK 금지 의료어 **`"진단"` -> `"확인"`** 전량 정화 (`videos.update` + `comments.update`), Readback 결과 `banned_hits_all = []` (`0건`), `affiliate_hits = []` (`0건`) 확인.

---

## 3. HERO 5070 시니어 가독성 프리셋 (`12/18+` 신규 제작분 전용)
- **산출물 경로**:
  - `deliverables/_wave3_prep/hero_senior_readability_preset_v1.json`
  - `deliverables/_benchmark_v2_preview/V2_1_WAVE3_SPEC.md` (HERO 5070 섹션 추가)
- **결정론적 검증 (`FINAL_VERDICT: ALL_PASS`)**:
  - 폰트 하한 `80px` (`훅 88px / 가사 96px / 엔드카드 82px`, `malgunbd.ttf` 37글자 Zero-Tofu PASS).
  - WCAG AAA 대비비: `#FFF0B4` **`18.38:1`**(합성 `17.22:1`), `#FFFFFF` **`21.00:1`**(합성 `19.68:1`), `#FFE07E` **`16.22:1`**(합성 `15.20:1`) — 회색 글씨 `0건`.
  - `1080×1920` RGBA 3프레임(`hook`, `lyric`, `endcard_related_bridge`) Safe Zone 침범 **`0px` PASS** (하단 `672px` 완전 비움으로 YouTube Shorts 관련 동영상 버튼 시인성 100% 확보).
  - 컷 유지 `3.0~3.5초` + 크로스페이드 `0.6~0.8초` + `HERO 5-Gate compliance PASS`.

---

## 4. 회장님 YouTube Studio 1분 직접 클릭 체크리스트 (공식 API 미지원 UI 전용 항목)
1. **HERO (`@김쌤의영웅라디오`) Studio -> 콘텐츠 -> 쇼츠 -> 세부정보 -> `관련 동영상` 연결**:
   - 오늘 `12/15` 쇼츠 `NrGbUrfhV4Q` (`〈어머니의 봄날〉`) -> **`[1화·연속극장 1부] ... (QRMLZZzhtnE, 15:02)`** (또는 최신 3화 `T7Z2_aKhMqo`) 연결
   - 고조회수 `GGoXqzl0dKU` (`1,126회`, `〈고향역 첫차〉`) -> **`[2화·연속극장 2부] ... (ST1k-nKO2L4, 15:09)`** 연결
   - 고조회수 `0_HP9O85Y0E` (`572회`, `〈다시 피는 동백꽃〉`) -> **`QRMLZZzhtnE` (`15:02`)** 연결
   - `ngKhCi1Tzh0` (`234회`) -> **`T7Z2_aKhMqo` (`10:10`)** · `XT1JHeR-MYI` (`31회`) -> **`QRMLZZzhtnE` (`15:02`)** 연결
2. **HERO 롱폼 댓글 상단 고정 (선택 10초)**:
   - `QRMLZZzhtnE`, `ST1k-nKO2L4`, `T7Z2_aKhMqo`에서 방금 API로 정비된 채널 공식 댓글을 **상단 고정(Pin)** 확인.
3. **KFK (`@kidsfit01`) Studio -> 쇼츠 `관련 동영상` & 채널 프로필 정리 (선택 20초)**:
   - 오늘 `12/15` 쇼츠 `S-_LC99GRmg` 및 고조회수 쇼츠(`s6M_-UbgePY` 389회, `UegiYgAmuWo` 209회, `eERMb9qfNAg` 64회) -> **`같은 엄마 아빠 밑에서 형제 최종 키가 10cm 벌어지는 이유... (hqPLcYKikPk, 3:45)`** 연결
   - 채널 맞춤설정 -> 기본 정보에서 1번 링크를 `https://kidsfit.co.kr/go/yt`로 변경 + 채널 설명의 `"진단"` 2건을 `"확인"`으로 교체.
