# 2026-12-13 (일) `staging-20261213` 병합 · 시세 롤백 방지 · 실서버 배포 런북

> **목적**: `2026-12-08~12/09`에 격리 구축한 `staging-20261213` 브랜치를 `2026-12-13(일)` 오전 `origin/main`에 안전하게 병합·배포하되, **`12/09~12/12` 사이에 자동 누적된 최신 시세 JSON(`smh_fg_latest.json`)과 `llms.txt`가 `12/08` 분기 시점 데이터로 롤백되는 사고를 원천 차단**합니다.

---

## 0. 사전 체크 (병합 전 필수 확인)
- 5개 격리 워크트리(`D:\드림컴퍼니\_staging_20261213\{TOM,KFG_GH,GBA,HERO,KFK}`)가 모두 최신 `staging-20261213` 로컬 커밋을 보유 중인지 확인.
- 2사업부(`KFG`) 스테이징 Functions 파일 확인:
  - `D:\드림컴퍼니\_staging_20261213\KFG_GH\_staged_kfg_functions\go\[slug].js` (`pdf-pass` -> `#kfg-proactive-growth-edge`)

---

## 1. 안전 병합 절차 (12/09~12/12 최신 시세 JSON 보호)
1. 각 본 저장소(`1사업부`, `2사업부/.gh-pages-kisfitglobal`, `3사업부`, `4사업부`, `5사업부`)에서 `git fetch origin main` 후 `origin/main` 최신 커밋으로 checkout/pull.
2. 각 저장소에서 `staging-20261213`을 병합(`git merge --no-ff staging-20261213`).
   - **시세 JSON 충돌 시 절대 규칙**: `data/smh_fg_latest.json`, `dist/data/smh_fg_latest.json`, `cf_dist/data/smh_fg_latest.json`, `frontend/dist/data/smh_fg_latest.json`, `data/live_market_snapshot.json`은 **무조건 `origin/main` (`--ours`) 최신 시세본을 유지**!
3. **KFG Pages Function 반영 & GBA `cf_dist` 완전 동기화**:
   - `_staging_20261213/KFG_GH/_staged_kfg_functions/go/[slug].js` → `D:\드림컴퍼니\2사업부\functions\go\[slug].js` 복사.
   - `3사업부`에서 `node scripts/build_dist.js` 실행 후 `dist/` → `cf_dist/` 완전 동기화(`hq_member_crm_client.js`, `jp/confirmation.html`, `jp/success.html`, `assets/dc-gba-prescription-funnel.js`, `assets/gba-success-report.js` 포함 확인).

---

## 2. 🚨 [필수] 병합 직후 시세 롤백 방지 원샷 스크립트 실행 (`daily_market_sync`)
병합 직후, **배포하기 전에 반드시** 아래 스크립트를 1회 실행해 `12/09~12/12` 최신 미국장 종가(`smh_fg_latest.json`)를 TOM·GBA 정적 `<body>` 및 `llms.txt`에 즉시 재동기화합니다 (`<head>`/`<title>`/`JSON-LD` 변경 `0줄` 보장):

```powershell
python -X utf8 "D:\드림컴퍼니\_staging_20261213\run_20261213_post_merge_sync.py"
```

- 검증 기준:
  1. `1사업부/data/smh_fg_latest.json`의 `as_of_date`가 **`>= 2026-12-11`**(최신 영업일 종가)인지 자동 어설션 (`2026-12-07`로 롤백 시 즉시 Fail-Closed 중단!)
  2. `TOM`·`GBA` `smh-fear-greed.html` `<body>`, `index.html` `<body>`, 및 `llms.txt`가 최신 `as_of_date`·`score`·`SMH/XLV/SGOV` 종가로 100% 동기화되었는지 검증.

---

## 3. 실서버 배포 (Cloudflare Pages + Functions 포함) & 출구 잠금 (`/live-audit`)
1. 5개 저장소 `git commit & push origin main`.
2. **Functions 번들 포함 안전 배포**:
   ```powershell
   python -X utf8 "D:\드림컴퍼니\cloudflare_hq\deploy_5div_pages_safe.py" --divs TOM,KFG,GBA,HERO,KFK
   ```
   *(주의: `Uploading Functions bundle` 및 5개 도메인 `/go/yt`·`/go/pdf`·`/go/pdf-pass` `HTTP 302` 자동 통과 필수)*
3. **90~120초 CDN 전파 대기 후 외부 실서버 감사 강제**:
   ```powershell
   python "C:\Users\jjang\.gemini\config\skills\live-audit\run_live_audit.py"
   ```
   - `FINAL_VERDICT: ALL PASS (10/10)` 확인 + 신규 13종 `/tools/*` `HTTP 200` + `robots.txt` `ClaudeBot`/`ChatGPT-User` + `HERO` 네이버 1순위 버튼 + `TOM/GBA` 최신 시세(`>= 2026-12-11`) 일치 최종 검증 후 완료 보고.

---

## 4. 지시서 B (`success_url` 복귀 리포트 · 무료/유료 경계) 실서버 검증 & PG 대시보드 체크리스트
- 배포 직후 4개 결제 복귀 페이지 `HTTP 200` 및 `noindex, nofollow` 확인:
  - **1사업부 TOM (Whop `success_url`)**: `https://truthofmarket.com/success`
  - **2사업부 KFG (Polar.sh `success_url`)**: `https://kisfitglobal.com/success`
  - **3사업부 GBA JP (Whop JP `success_url`)**: `https://getbreakai.com/jp/success` (및 기존 `/jp/confirmation` 상단 배너 연동)
  - **5사업부 KFK (Latpeed 결제 완료 / 알림톡 열람 링크)**: `https://kidsfit.co.kr/success`
- 확인 항목: 1번 실수치 선공개 + 2~5번 `🔒` 프로스트 잠금 · 타 기기 3초 폴백 폼 · KFK/KFG 상/하단 `spouse_share` · TOM/GBA `FG<10` 무료 경보(`TOM_fg_alert_10`/`GBA_fg_alert_10`) · 아동 생체정보 서버 전송 `0바이트`.
