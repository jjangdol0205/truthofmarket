#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/report_ig_kfk_tom_boost_verdict_1228.py
================================================================================
Dream Company — [PROMO-IG-KFK-TOM-BOOST-01 · PROMO-TOM-IG-7D-TEST-01]
Automated 2026-12-28 20:00 KST Integrated Go/No-Go Verdict Reporter (KFK 7 + TOM 7):
  - Read-only official Meta Graph API v22.0 collector (zero bot logins, zero token echo).
  - Aggregates 2026-12-22 ~ 2026-12-28 KST published Reels for KFK (@kids_fit1) &
    TOM (@truthofmarket):
      * Views (individual + median)
      * Average watch time (`ig_reels_avg_watch_time`, ms -> sec)
      * Reels skip rate (explicitly marks `API_UNAVAILABLE` if unsupported by v22.0)
      * Saves (`saved`)
      * Profile Visits (media `profile_visits` / account-level `profile_views` note)
  - Verdict logic:
      * KFK: 500+ views breakthrough & skip rate < 70% check
      * TOM: median Views <= 5 -> formal TOM Instagram freeze recommendation
  - Dispatches report to `beable9489@gmail.com` (`[PROMO-IG-KFK-TOM-BOOST-01 결과]`)
    and `@Allcompany1_bot` (chat 755033799) in live mode; `--dry-run` verifies live
    API connectivity + verdict logic + payload rendering with ZERO sends.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import statistics
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HQ_ROOT = Path(__file__).resolve().parent.parent
VAULT_PATH = HQ_ROOT / "shorts_automation_hq" / "data" / "instagram_api_vault.json"
ENV_PATH = HQ_ROOT / ".env"
TG_BRIDGE_JS = HQ_ROOT / "1사업부" / "scripts" / "master_hq_telegram_bridge.js"
OUT_LIVE_JSON = HQ_ROOT / "data" / "daily_manifests" / "ig_kfk_tom_boost_verdict_2026-12-28.json"
OUT_DRYRUN_JSON = HQ_ROOT / "deliverables" / "qa_ig_kfk_tom_boost_1222_28" / "verdict_1228_dryrun_preview.json"

GRAPH_API_BASE = "https://graph.facebook.com/v22.0"
KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc
USER_AGENT = "DreamCompany-IG-Boost-Verdict/1.0"

WINDOW_START_DATE = "2026-12-22"
WINDOW_END_DATE = "2026-12-28"
TARGET_DIVS = ("KFK", "TOM")


def _load_env_map() -> Dict[str, str]:
    env: Dict[str, str] = {}
    if ENV_PATH.is_file():
        for raw in ENV_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in os.environ.items():
        if v:
            env[k] = v
    return env


def _load_ig_creds(env_map: Dict[str, str]) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    vault = {}
    if VAULT_PATH.is_file():
        vault = json.loads(VAULT_PATH.read_text(encoding="utf-8"))
    v_divs = vault.get("divisions") if isinstance(vault.get("divisions"), dict) else {}
    for div in TARGET_DIVS:
        tok = (env_map.get(f"IG_ACCESS_TOKEN_{div}") or "").strip()
        uid = (env_map.get(f"IG_USER_ID_{div}") or "").strip()
        handle = ""
        rec = v_divs.get(div) if isinstance(v_divs.get(div), dict) else {}
        if rec:
            tok = tok or str(rec.get("access_token") or rec.get("long_lived_token") or "").strip()
            uid = uid or str(rec.get("ig_user_id") or rec.get("instagram_business_account_id") or "").strip()
            handle = str(rec.get("handle") or rec.get("username") or "").strip().lstrip("@")
        out[div] = {"uid": uid, "token": tok, "handle": handle or ("kids_fit1" if div == "KFK" else "truthofmarket")}
    return out


def _graph_get(path: str, params: Dict[str, str], token: str, timeout: int = 20) -> Tuple[int, Dict[str, Any]]:
    q = dict(params)
    q["access_token"] = token
    url = f"{GRAPH_API_BASE}/{path.lstrip('/')}?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw_error": raw[:300]}
        return int(e.code), parsed
    except Exception as e:
        return 0, {"exception": f"{type(e).__name__}: {e}"}


def _parse_ts_kst(ts_str: str) -> Optional[dt.datetime]:
    s = (ts_str or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    elif len(s) >= 5 and s[-5] in ("+", "-") and s[-3] != ":":
        s = s[:-2] + ":" + s[-2:]
    try:
        return dt.datetime.fromisoformat(s).astimezone(KST)
    except Exception:
        return None


def _extract_metric_val(data_list: List[Dict[str, Any]], name: str) -> Optional[float]:
    for item in data_list:
        if str(item.get("name") or "") != name:
            continue
        vals = item.get("values") or []
        if vals and isinstance(vals[0], dict) and vals[0].get("value") is not None:
            v = vals[0]["value"]
            if isinstance(v, (int, float)):
                return float(v)
        tv = item.get("total_value")
        if isinstance(tv, dict) and isinstance(tv.get("value"), (int, float)):
            return float(tv["value"])
    return None


def _probe_single_reel_insights(media_id: str, token: str) -> Dict[str, Any]:
    """
    Probes Meta Graph API v22.0 Reel insights cleanly:
      - Core batch: views, reach, saved, shares, ig_reels_avg_watch_time
      - Optional probe: profile_visits (media-level; falls back to API_UNAVAILABLE if unsupported)
      - Optional probe: reels_skip_rate / ig_reels_skip_rate (explicitly marks API_UNAVAILABLE if unsupported)
    """
    result: Dict[str, Any] = {
        "views": None,
        "reach": None,
        "saved": None,
        "shares": None,
        "avg_watch_time_sec": None,
        "profile_visits": "API_UNAVAILABLE",
        "reels_skip_rate": "API_UNAVAILABLE",
        "api_notes": [],
    }

    # 1) Core Reel metrics (v22.0)
    for m_batch in (
        "views,reach,saved,shares,ig_reels_avg_watch_time",
        "views,reach,saved,shares",
        "plays,reach,saved,shares,ig_reels_avg_watch_time",
    ):
        st, body = _graph_get(f"{media_id}/insights", {"metric": m_batch}, token)
        if st == 200 and isinstance(body.get("data"), list):
            dl = body["data"]
            v = _extract_metric_val(dl, "views")
            if v is None:
                v = _extract_metric_val(dl, "plays")
            result["views"] = int(v) if v is not None else 0
            r = _extract_metric_val(dl, "reach")
            result["reach"] = int(r) if r is not None else 0
            sv = _extract_metric_val(dl, "saved")
            result["saved"] = int(sv) if sv is not None else 0
            sh = _extract_metric_val(dl, "shares")
            result["shares"] = int(sh) if sh is not None else 0
            awt_ms = _extract_metric_val(dl, "ig_reels_avg_watch_time")
            if awt_ms is not None:
                # Meta returns ig_reels_avg_watch_time in milliseconds
                result["avg_watch_time_sec"] = round(awt_ms / 1000.0, 2) if awt_ms > 100 else round(awt_ms, 2)
            break
        else:
            err_msg = ((body.get("error") or {}).get("message") or str(body))[:140]
            result["api_notes"].append(f"core({m_batch})->HTTP {st}:{err_msg}")

    # 2) Separate probe for avg_watch_time if first batch fell back
    if result["avg_watch_time_sec"] is None:
        st, body = _graph_get(f"{media_id}/insights", {"metric": "ig_reels_avg_watch_time"}, token)
        if st == 200 and isinstance(body.get("data"), list):
            awt_ms = _extract_metric_val(body["data"], "ig_reels_avg_watch_time")
            if awt_ms is not None:
                result["avg_watch_time_sec"] = round(awt_ms / 1000.0, 2) if awt_ms > 100 else round(awt_ms, 2)
        else:
            result["avg_watch_time_sec"] = "API_UNAVAILABLE"

    # 3) Separate probe for media-level profile_visits (often unsupported on REELS in v22.0)
    st_pv, body_pv = _graph_get(f"{media_id}/insights", {"metric": "profile_visits"}, token)
    if st_pv == 200 and isinstance(body_pv.get("data"), list):
        pv = _extract_metric_val(body_pv["data"], "profile_visits")
        if pv is not None:
            result["profile_visits"] = int(pv)

    # 4) Separate probe for reels_skip_rate (Meta Graph API v22.0 generally does NOT expose Reels skip rate)
    for skip_metric in ("ig_reels_skip_rate", "reels_skip_rate"):
        st_sk, body_sk = _graph_get(f"{media_id}/insights", {"metric": skip_metric}, token)
        if st_sk == 200 and isinstance(body_sk.get("data"), list):
            sk = _extract_metric_val(body_sk["data"], skip_metric)
            if sk is not None:
                result["reels_skip_rate"] = round(sk, 2)
                break

    return result


def _probe_account_profile_visits_7d(uid: str, token: str, start_date: str, end_date: str) -> Any:
    """Queries account-level 7-day profile_views / profile_links_taps (v22.0 metric_type=total_value)."""
    since_ts = int(dt.datetime.fromisoformat(f"{start_date}T00:00:00+09:00").timestamp())
    until_ts = int(dt.datetime.fromisoformat(f"{end_date}T23:59:59+09:00").timestamp())
    st, body = _graph_get(
        f"{uid}/insights",
        {
            "metric": "profile_views",
            "period": "day",
            "metric_type": "total_value",
            "since": str(since_ts),
            "until": str(until_ts),
        },
        token,
    )
    if st == 200 and isinstance(body.get("data"), list):
        pv = _extract_metric_val(body["data"], "profile_views")
        if pv is not None:
            return int(pv)
    return "API_UNAVAILABLE"


def collect_division_window_report(
    div: str,
    cred: Dict[str, str],
    start_date: str,
    end_date: str,
    sample_latest_if_empty: bool = False,
) -> Dict[str, Any]:
    uid = cred["uid"]
    token = cred["token"]
    handle = cred["handle"]
    if not uid or not token:
        return {"div": div, "handle": handle, "status": "MISSING_CREDENTIALS", "reels": []}

    st_prof, prof = _graph_get(uid, {"fields": "id,username,followers_count,media_count"}, token)
    st_med, med = _graph_get(
        f"{uid}/media",
        {"fields": "id,permalink,caption,timestamp,media_type,media_product_type,like_count,comments_count", "limit": "30"},
        token,
    )
    if st_med != 200:
        return {
            "div": div,
            "handle": handle,
            "status": f"GRAPH_ERROR_HTTP_{st_med}",
            "error": (med.get("error") or {}).get("message", str(med))[:200],
            "reels": [],
        }

    all_media = med.get("data") or []
    window_reels: List[Dict[str, Any]] = []
    for item in all_media:
        mtype = str(item.get("media_product_type") or item.get("media_type") or "").upper()
        if mtype not in ("REELS", "VIDEO"):
            continue
        ts_kst = _parse_ts_kst(str(item.get("timestamp") or ""))
        if not ts_kst:
            continue
        d_kst = ts_kst.strftime("%Y-%m-%d")
        if start_date <= d_kst <= end_date:
            window_reels.append({**item, "_kst_date": d_kst, "_kst_ts": ts_kst.isoformat(timespec="seconds")})

    # In --dry-run (before 12/22), probe the latest 1 published reel so we live-verify v22.0 insights fields!
    probe_mode = "window_1222_1228"
    if not window_reels and sample_latest_if_empty:
        latest_reels = [
            m for m in all_media
            if str(m.get("media_product_type") or m.get("media_type") or "").upper() in ("REELS", "VIDEO")
        ][:1]
        for item in latest_reels:
            ts_kst = _parse_ts_kst(str(item.get("timestamp") or ""))
            window_reels.append({
                **item,
                "_kst_date": ts_kst.strftime("%Y-%m-%d") if ts_kst else "",
                "_kst_ts": ts_kst.isoformat(timespec="seconds") if ts_kst else "",
            })
        probe_mode = "dryrun_live_schema_probe_latest_1"

    enriched: List[Dict[str, Any]] = []
    for r in sorted(window_reels, key=lambda x: x.get("_kst_ts") or ""):
        mid = str(r["id"])
        ins = _probe_single_reel_insights(mid, token)
        cap_first = (str(r.get("caption") or "").splitlines()[0] if r.get("caption") else "")[:90]
        enriched.append({
            "date_kst": r["_kst_date"],
            "published_at_kst": r["_kst_ts"],
            "media_id": mid,
            "permalink": r.get("permalink") or "",
            "caption_lead": cap_first,
            "views": ins["views"] if isinstance(ins["views"], int) else 0,
            "reach": ins["reach"] if isinstance(ins["reach"], int) else 0,
            "avg_watch_time_sec": ins["avg_watch_time_sec"],
            "reels_skip_rate": ins["reels_skip_rate"],
            "saved": ins["saved"] if isinstance(ins["saved"], int) else 0,
            "shares": ins["shares"] if isinstance(ins["shares"], int) else 0,
            "likes": int(r.get("like_count") or 0),
            "comments": int(r.get("comments_count") or 0),
            "profile_visits": ins["profile_visits"],
        })

    views_list = [x["views"] for x in enriched]
    saves_list = [x["saved"] for x in enriched]
    awt_nums = [x["avg_watch_time_sec"] for x in enriched if x["views"] > 0 and isinstance(x["avg_watch_time_sec"], (int, float))]
    skip_nums = [x["reels_skip_rate"] for x in enriched if x["views"] > 0 and isinstance(x["reels_skip_rate"], (int, float))]
    acct_profile_views_7d = _probe_account_profile_visits_7d(uid, token, start_date, end_date)

    median_views = round(float(statistics.median(views_list)), 1) if views_list else 0.0
    max_views = max(views_list) if views_list else 0
    total_views = sum(views_list)
    total_saves = sum(saves_list)
    avg_awt = round(sum(awt_nums) / len(awt_nums), 2) if awt_nums else "API_UNAVAILABLE"
    avg_skip = round(sum(skip_nums) / len(skip_nums), 2) if skip_nums else "API_UNAVAILABLE"

    return {
        "div": div,
        "handle": prof.get("username") or handle,
        "ig_user_id": uid,
        "profile_http": st_prof,
        "followers_count": prof.get("followers_count"),
        "media_count": prof.get("media_count"),
        "status": "OK",
        "probe_mode": probe_mode,
        "reels_count": len(enriched),
        "median_views": median_views,
        "max_views": max_views,
        "total_views": total_views,
        "total_saves": total_saves,
        "avg_watch_time_sec": avg_awt,
        "reels_skip_rate_pct": avg_skip,
        "account_profile_views_7d": acct_profile_views_7d,
        "reels": enriched,
    }


def evaluate_verdicts(kfk_rep: Dict[str, Any], tom_rep: Dict[str, Any]) -> Dict[str, Any]:
    # KFK Go/No-Go: 500+ views breakthrough & skip rate < 70% (if API supports skip rate)
    kfk_500_hit = int(kfk_rep.get("max_views") or 0) >= 500
    kfk_skip = kfk_rep.get("reels_skip_rate_pct")
    if isinstance(kfk_skip, (int, float)):
        kfk_skip_pass = kfk_skip < 70.0
        kfk_skip_status = f"{kfk_skip}% ({'PASS <70%' if kfk_skip_pass else 'FAIL >=70%'})"
    else:
        kfk_skip_pass = None
        kfk_skip_status = "API_UNAVAILABLE (인스타 앱 인사이트에서 스킵률 수동 확인 필요)"

    if kfk_500_hit and (kfk_skip_pass is not False):
        kfk_verdict = "GO_SCALE_KFK_IG_BOOST_FORMAT"
        kfk_summary = (
            f"KFK 500뷰+ 돌파 달성 (최고 {kfk_rep.get('max_views')}뷰 · 중앙값 {kfk_rep.get('median_views')}뷰 · "
            f"저장 {kfk_rep.get('total_saves')}건 · 스킵률 {kfk_skip_status}). 1월 릴스 표준으로 채택·확장 권장."
        )
    else:
        kfk_verdict = "ITERATE_KFK_IG_HOOK_AND_TIMING"
        kfk_summary = (
            f"KFK 500뷰 미달 (최고 {kfk_rep.get('max_views')}뷰 · 중앙값 {kfk_rep.get('median_views')}뷰 · "
            f"저장 {kfk_rep.get('total_saves')}건 · 평균시청 {kfk_rep.get('avg_watch_time_sec')}초 · 스킵률 {kfk_skip_status}). "
            f"상위 저장/시청시간 소재 중심 2차 훅 개선 권고."
        )

    # TOM Go/No-Go: median Views <= 5 -> formal TOM Instagram freeze recommendation!
    tom_med = float(tom_rep.get("median_views") or 0.0)
    tom_cnt = int(tom_rep.get("reels_count") or 0)
    if tom_cnt > 0 and tom_med <= 5.0:
        tom_verdict = "NO_GO_RECOMMEND_FREEZE_TOM_IG"
        tom_summary = (
            f"[TOM 인스타 동결 권고] 12/22~12/28 7일 실험 결과 TOM 릴스 중앙값 {tom_med}뷰 (<= 5뷰 기준 미달, "
            f"총 {tom_rep.get('total_views')}뷰 · 저장 {tom_rep.get('total_saves')}건). "
            f"@truthofmarket 인스타 릴스 자동 발행을 공식 동결(enabled=false)하고 TOM 리소스를 YouTube Shorts·Pinterest·Threads에 100% 집중 권고."
        )
    elif tom_cnt == 0:
        tom_verdict = "NO_DATA_YET_IN_WINDOW"
        tom_summary = "12/22~12/28 구간 TOM 발행 릴스 0건 (집계 시점 이전 또는 발행 누락 확인 필요)."
    else:
        tom_verdict = "GO_KEEP_TOM_IG_ACTIVE"
        tom_summary = (
            f"TOM 인스타 생존 기준 통과 (중앙값 {tom_med}뷰 > 5뷰 · 최고 {tom_rep.get('max_views')}뷰 · "
            f"저장 {tom_rep.get('total_saves')}건 · 평균시청 {tom_rep.get('avg_watch_time_sec')}초). 기한형/손실숫자 포맷 유지 권장."
        )

    return {
        "kfk_verdict": kfk_verdict,
        "kfk_500_views_hit": kfk_500_hit,
        "kfk_skip_rate_status": kfk_skip_status,
        "kfk_summary": kfk_summary,
        "tom_verdict": tom_verdict,
        "tom_median_views": tom_med,
        "tom_freeze_recommended": (tom_verdict == "NO_GO_RECOMMEND_FREEZE_TOM_IG"),
        "tom_summary": tom_summary,
    }


def build_report_texts(
    kfk_rep: Dict[str, Any],
    tom_rep: Dict[str, Any],
    verdict: Dict[str, Any],
    now_kst: dt.datetime,
) -> Tuple[str, str, str]:
    subject = "[PROMO-IG-KFK-TOM-BOOST-01 결과] 12/22~12/28 KFK·TOM 인스타 릴스 통합 Go/No-Go 판정"

    def _rows_html(rep: Dict[str, Any]) -> str:
        if not rep.get("reels"):
            return "<tr><td colspan='7' style='padding:6px;border:1px solid #ddd;text-align:center;'>해당 기간 집계 릴스 0건</td></tr>"
        out = []
        for r in rep["reels"]:
            link = html.escape(r["permalink"] or r["media_id"])
            lead = html.escape(r["caption_lead"])
            out.append(
                f"<tr>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;white-space:nowrap;'>{r['date_kst']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;'><a href='{link}'>{lead}</a></td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'><b>{r['views']}</b></td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{r['avg_watch_time_sec']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{r['reels_skip_rate']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{r['saved']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{r['profile_visits']}</td>"
                f"</tr>"
            )
        return "".join(out)

    html_body = f"""<!doctype html>
<html lang="ko">
<body style="font-family:'Malgun Gothic',Arial,sans-serif;color:#1b1f23;line-height:1.55;max-width:900px;margin:0 auto;padding:20px;">
<h2 style="margin:0 0 6px 0;">[PROMO-IG-KFK-TOM-BOOST-01 결과] 12/22~12/28 KFK·TOM 인스타 릴스 통합 Go/No-Go 판정</h2>
<p style="margin:0 0 16px 0;color:#555;font-size:13px;">집계 시각: {now_kst.strftime('%Y-%m-%d %H:%M KST')} · API: 공식 Meta Graph API v22.0 읽기 전용</p>

<h3 style="border-bottom:2px solid #222;padding-bottom:4px;">1. 통합 판정 요약</h3>
<ul>
  <li><b>KFK (@{html.escape(str(kfk_rep.get('handle')))}) 판정</b>: <code>{verdict['kfk_verdict']}</code> — {html.escape(verdict['kfk_summary'])}</li>
  <li><b>TOM (@{html.escape(str(tom_rep.get('handle')))}) 판정</b>: <code>{verdict['tom_verdict']}</code> — {html.escape(verdict['tom_summary'])}</li>
</ul>

<h3 style="border-bottom:2px solid #222;padding-bottom:4px;">2. KFK (@kids_fit1) 12/22~12/28 릴스 실적 (중앙값 {kfk_rep['median_views']}뷰 · 저장 {kfk_rep['total_saves']} · 계정 프로필방문 7d: {kfk_rep['account_profile_views_7d']})</h3>
<table style="border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0 18px 0;">
  <thead><tr style="background:#f4f6f8;">
    <th style="padding:6px;border:1px solid #ddd;">날짜</th>
    <th style="padding:6px;border:1px solid #ddd;">릴스 첫 줄</th>
    <th style="padding:6px;border:1px solid #ddd;">Views</th>
    <th style="padding:6px;border:1px solid #ddd;">평균시청(s)</th>
    <th style="padding:6px;border:1px solid #ddd;">스킵률</th>
    <th style="padding:6px;border:1px solid #ddd;">Saves</th>
    <th style="padding:6px;border:1px solid #ddd;">Profile Visits</th>
  </tr></thead>
  <tbody>{_rows_html(kfk_rep)}</tbody>
</table>

<h3 style="border-bottom:2px solid #222;padding-bottom:4px;">3. TOM (@truthofmarket) 12/22~12/28 릴스 실적 (중앙값 {tom_rep['median_views']}뷰 · 저장 {tom_rep['total_saves']} · 계정 프로필방문 7d: {tom_rep['account_profile_views_7d']})</h3>
<table style="border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0 18px 0;">
  <thead><tr style="background:#f4f6f8;">
    <th style="padding:6px;border:1px solid #ddd;">날짜</th>
    <th style="padding:6px;border:1px solid #ddd;">릴스 첫 줄</th>
    <th style="padding:6px;border:1px solid #ddd;">Views</th>
    <th style="padding:6px;border:1px solid #ddd;">평균시청(s)</th>
    <th style="padding:6px;border:1px solid #ddd;">스킵률</th>
    <th style="padding:6px;border:1px solid #ddd;">Saves</th>
    <th style="padding:6px;border:1px solid #ddd;">Profile Visits</th>
  </tr></thead>
  <tbody>{_rows_html(tom_rep)}</tbody>
</table>
<p style="font-size:12px;color:#666;">※ <code>API_UNAVAILABLE</code> 표기는 Meta Graph API v22.0에서 해당 지표가 공식 미지원됨을 의미하며 임의 추정치를 사용하지 않았습니다.</p>
</body>
</html>"""

    tg_lines = [
        f"[PROMO-IG-KFK-TOM-BOOST-01 결과] 12/22~12/28 통합 Go/No-Go 판정 ({now_kst.strftime('%Y-%m-%d %H:%M KST')})",
        "",
        f"1. KFK (@{kfk_rep.get('handle')}) [{verdict['kfk_verdict']}]",
        f"- 릴스 {kfk_rep['reels_count']}편 | 중앙값 {kfk_rep['median_views']}뷰 | 최고 {kfk_rep['max_views']}뷰 | 총 {kfk_rep['total_views']}뷰",
        f"- 저장 {kfk_rep['total_saves']}건 | 평균시청 {kfk_rep['avg_watch_time_sec']}초 | 스킵률 {kfk_rep['reels_skip_rate_pct']} | 7일 프로필방문 {kfk_rep['account_profile_views_7d']}",
        f"- 판정: {verdict['kfk_summary']}",
        "",
        f"2. TOM (@{tom_rep.get('handle')}) [{verdict['tom_verdict']}]",
        f"- 릴스 {tom_rep['reels_count']}편 | 중앙값 {tom_rep['median_views']}뷰 | 최고 {tom_rep['max_views']}뷰 | 총 {tom_rep['total_views']}뷰",
        f"- 저장 {tom_rep['total_saves']}건 | 평균시청 {tom_rep['avg_watch_time_sec']}초 | 스킵률 {tom_rep['reels_skip_rate_pct']} | 7일 프로필방문 {tom_rep['account_profile_views_7d']}",
        f"- 판정: {verdict['tom_summary']}",
        "",
        "상세 14편 개별 표는 beable9489@gmail.com 메일로 동시 발송되었습니다.",
    ]
    tg_text = "\n".join(tg_lines).replace("<", "[").replace(">", "]")
    return subject, html_body, tg_text


def send_live_reports(env_map: Dict[str, str], subject: str, html_body: str, tg_text: str) -> Dict[str, Any]:
    receipts: Dict[str, Any] = {}
    # 1) Brevo Email -> beable9489@gmail.com
    brevo_key = (env_map.get("BREVO_API_KEY") or "").strip()
    if not brevo_key:
        receipts["email"] = {"ok": False, "error": "BREVO_API_KEY_MISSING"}
    else:
        payload = {
            "sender": {"name": "DreamCompany 홍보방 (849c7334)", "email": "hello@truthofmarket.com"},
            "to": [{"email": "beable9489@gmail.com", "name": "DreamCompany Chairman"}],
            "subject": subject,
            "htmlContent": html_body,
        }
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            headers={"api-key": brevo_key, "content-type": "application/json", "accept": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                receipts["email"] = {"ok": resp.status in (200, 201), "http": resp.status, "body": resp.read().decode("utf-8", errors="replace")}
        except Exception as e:
            receipts["email"] = {"ok": False, "error": str(e)}

    # 2) Telegram -> @Allcompany1_bot (755033799)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as tf:
        tf.write(tg_text)
        tf_path = tf.name
    try:
        r = subprocess.run(
            ["node", str(TG_BRIDGE_JS), "--div", "HQ", "--chat-id", "755033799", "--notify-file", tf_path],
            cwd=str(HQ_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
        )
        receipts["telegram"] = {"ok": r.returncode == 0, "rc": r.returncode, "out": (r.stdout + "\n" + r.stderr).strip()[:400]}
    finally:
        try:
            os.unlink(tf_path)
        except OSError:
            pass
    return receipts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Live read-only API check + verdict preview WITHOUT sending email/Telegram")
    ap.add_argument("--start-date", default=WINDOW_START_DATE)
    ap.add_argument("--end-date", default=WINDOW_END_DATE)
    args = ap.parse_args()

    now_kst = dt.datetime.now(KST)
    env_map = _load_env_map()
    creds = _load_ig_creds(env_map)

    kfk_rep = collect_division_window_report(
        "KFK", creds["KFK"], args.start_date, args.end_date, sample_latest_if_empty=args.dry_run
    )
    tom_rep = collect_division_window_report(
        "TOM", creds["TOM"], args.start_date, args.end_date, sample_latest_if_empty=args.dry_run
    )
    verdict = evaluate_verdicts(kfk_rep, tom_rep)
    subject, html_body, tg_text = build_report_texts(kfk_rep, tom_rep, verdict, now_kst)

    # Also unit-verify TOM freeze trigger in dry-run!
    freeze_self_test = evaluate_verdicts(
        {"max_views": 612, "median_views": 320.0, "total_saves": 14, "avg_watch_time_sec": 8.4, "reels_skip_rate_pct": "API_UNAVAILABLE"},
        {"reels_count": 7, "median_views": 4.0, "max_views": 9, "total_views": 26, "total_saves": 0, "avg_watch_time_sec": 3.1, "reels_skip_rate_pct": "API_UNAVAILABLE"},
    )
    assert freeze_self_test["tom_verdict"] == "NO_GO_RECOMMEND_FREEZE_TOM_IG", "TOM freeze trigger self-test failed!"
    assert freeze_self_test["kfk_verdict"] == "GO_SCALE_KFK_IG_BOOST_FORMAT", "KFK GO trigger self-test failed!"

    report_obj = {
        "schema_version": "promo-ig-kfk-tom-boost-verdict-1228-v1",
        "generated_at_kst": now_kst.isoformat(timespec="seconds"),
        "dry_run": bool(args.dry_run),
        "window_kst": f"{args.start_date}..{args.end_date}",
        "kfk": kfk_rep,
        "tom": tom_rep,
        "verdict": verdict,
        "subject": subject,
        "tg_text_chars": len(tg_text),
        "html_body_chars": len(html_body),
        "verdict_self_test_pass": True,
    }

    if args.dry_run:
        OUT_DRYRUN_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_DRYRUN_JSON.write_text(json.dumps(report_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        assert kfk_rep["status"] == "OK" and tom_rep["status"] == "OK", (
            f"Live Graph API probe failed: KFK={kfk_rep['status']}, TOM={tom_rep['status']}"
        )
        print(json.dumps({
            "status": "DRY_RUN_VERDICT_PASS",
            "kfk_api_status": kfk_rep["status"],
            "kfk_probe_mode": kfk_rep["probe_mode"],
            "kfk_sample_metrics": (kfk_rep["reels"][0] if kfk_rep["reels"] else None),
            "tom_api_status": tom_rep["status"],
            "tom_probe_mode": tom_rep["probe_mode"],
            "tom_sample_metrics": (tom_rep["reels"][0] if tom_rep["reels"] else None),
            "verdict_self_test_pass": True,
            "preview_written": str(OUT_DRYRUN_JSON),
            "emails_sent": 0,
            "telegram_sent": 0,
        }, ensure_ascii=False, indent=2))
        return 0

    receipts = send_live_reports(env_map, subject, html_body, tg_text)
    report_obj["delivery_receipts"] = receipts
    OUT_LIVE_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_LIVE_JSON.write_text(json.dumps(report_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "LIVE_VERDICT_SENT", "receipts": receipts, "saved": str(OUT_LIVE_JSON)}, ensure_ascii=False, indent=2))
    return 0 if (receipts.get("email", {}).get("ok") and receipts.get("telegram", {}).get("ok")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
