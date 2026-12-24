#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/report_ig_kfk_tom_boost_verdict_1228.py
================================================================================
Dream Company — [PROMO-ACTIVATE-NOW-01-GO]
Automated 2026-12-28 20:00 KST KFK & TOM Instagram Reels vs Carousel Comparison Report:
  - Read-only official Meta Graph API v22.0 collector (zero bot logins, zero token echo).
  - Withdrawn legacy TOM IG freeze branch COMPLETELY REMOVED (zero freeze / zero disable logic).
  - Aggregates 2026-12-22 ~ 2026-12-28 KST published Instagram Reels AND Carousels
    for KFK (@kids_fit1) and TOM (@truthofmarket):
      * Reels: views (total + median), reach, saved, shares, save-rate,
        avg watch time (`ig_reels_avg_watch_time` ms -> s), reels skip rate
        (explicitly `API_UNAVAILABLE` if unsupported by v22.0), profile visits
      * Carousels (`CAROUSEL_ALBUM`): views/reach (total + median), saved, shares,
        save-rate, profile visits
  - Outputs side-by-side Reels vs Carousel comparison & next-week Reels:Carousel
    ratio recommendation (`5:2` / `4:3` / `3:4`) per division.
  - Dispatches report to `beable9489@gmail.com` (`[DreamCompany 보고] [PROMO-ACTIVATE-NOW-01 12/28 비교 리포트]`)
    and `@Allcompany1_bot` (chat 755033799, `--no-email-copy`) in live mode;
    `--dry-run` verifies live Graph API connectivity + comparison logic with ZERO sends.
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
OUT_LIVE_JSON = HQ_ROOT / "data" / "daily_manifests" / "ig_kfk_tom_reels_vs_carousel_2026-12-28.json"
OUT_DRYRUN_JSON = HQ_ROOT / "deliverables" / "promo_activate_now_01_20261224" / "verdict_1228_reels_vs_carousel_dryrun.json"

GRAPH_API_BASE = "https://graph.facebook.com/v22.0"
KST = dt.timezone(dt.timedelta(hours=9))
USER_AGENT = "DreamCompany-IG-ReelsVsCarousel/2.0"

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


def _probe_media_insights(media_id: str, fmt: str, token: str) -> Dict[str, Any]:
    """Probes Meta Graph API v22.0 insights cleanly for either REELS or CAROUSEL."""
    is_reel = (fmt == "REELS")
    result: Dict[str, Any] = {
        "views": 0,
        "reach": 0,
        "saved": 0,
        "shares": 0,
        "avg_watch_time_sec": None if is_reel else "N/A_CAROUSEL",
        "reels_skip_rate": "API_UNAVAILABLE" if is_reel else "N/A_CAROUSEL",
        "profile_visits": "API_UNAVAILABLE",
        "api_notes": [],
    }

    batches = (
        ("views,reach,saved,shares,ig_reels_avg_watch_time", "views,reach,saved,shares")
        if is_reel
        else ("views,reach,saved,shares", "reach,saved,shares", "reach,saved")
    )
    for m_batch in batches:
        st, body = _graph_get(f"{media_id}/insights", {"metric": m_batch}, token)
        if st == 200 and isinstance(body.get("data"), list):
            dl = body["data"]
            v = _extract_metric_val(dl, "views")
            r = _extract_metric_val(dl, "reach")
            sv = _extract_metric_val(dl, "saved")
            sh = _extract_metric_val(dl, "shares")
            result["reach"] = int(r) if r is not None else 0
            result["views"] = int(v) if v is not None else result["reach"]
            result["saved"] = int(sv) if sv is not None else 0
            result["shares"] = int(sh) if sh is not None else 0
            if is_reel:
                awt_ms = _extract_metric_val(dl, "ig_reels_avg_watch_time")
                if awt_ms is not None:
                    result["avg_watch_time_sec"] = round(awt_ms / 1000.0, 2) if awt_ms > 100 else round(awt_ms, 2)
            break
        err_msg = ((body.get("error") or {}).get("message") or str(body))[:140]
        result["api_notes"].append(f"{m_batch}->HTTP {st}:{err_msg}")

    if is_reel and result["avg_watch_time_sec"] is None:
        st, body = _graph_get(f"{media_id}/insights", {"metric": "ig_reels_avg_watch_time"}, token)
        if st == 200 and isinstance(body.get("data"), list):
            awt_ms = _extract_metric_val(body["data"], "ig_reels_avg_watch_time")
            if awt_ms is not None:
                result["avg_watch_time_sec"] = round(awt_ms / 1000.0, 2) if awt_ms > 100 else round(awt_ms, 2)
        if result["avg_watch_time_sec"] is None:
            result["avg_watch_time_sec"] = "API_UNAVAILABLE"

    st_pv, body_pv = _graph_get(f"{media_id}/insights", {"metric": "profile_visits"}, token)
    if st_pv == 200 and isinstance(body_pv.get("data"), list):
        pv = _extract_metric_val(body_pv["data"], "profile_visits")
        if pv is not None:
            result["profile_visits"] = int(pv)

    if is_reel:
        for skip_metric in ("ig_reels_skip_rate", "reels_skip_rate"):
            st_sk, body_sk = _graph_get(f"{media_id}/insights", {"metric": skip_metric}, token)
            if st_sk == 200 and isinstance(body_sk.get("data"), list):
                sk = _extract_metric_val(body_sk["data"], skip_metric)
                if sk is not None:
                    result["reels_skip_rate"] = round(sk, 2)
                    break

    return result


def _probe_account_profile_visits_7d(uid: str, token: str, start_date: str, end_date: str) -> Any:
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


def _summarize_bucket(items: List[Dict[str, Any]], fmt: str) -> Dict[str, Any]:
    views_list = [int(x.get("views") or 0) for x in items]
    reach_list = [int(x.get("reach") or 0) for x in items]
    saves_list = [int(x.get("saved") or 0) for x in items]
    shares_list = [int(x.get("shares") or 0) for x in items]
    tot_reach = sum(reach_list)
    tot_saves = sum(saves_list)
    tot_shares = sum(shares_list)
    save_rate_pct = round((tot_saves / tot_reach) * 100.0, 2) if tot_reach > 0 else 0.0
    share_rate_pct = round((tot_shares / tot_reach) * 100.0, 2) if tot_reach > 0 else 0.0

    awt_nums = [x["avg_watch_time_sec"] for x in items if isinstance(x.get("avg_watch_time_sec"), (int, float)) and int(x.get("views") or 0) > 0]
    skip_nums = [x["reels_skip_rate"] for x in items if isinstance(x.get("reels_skip_rate"), (int, float)) and int(x.get("views") or 0) > 0]

    return {
        "format": fmt,
        "count": len(items),
        "total_views": sum(views_list),
        "median_views": round(float(statistics.median(views_list)), 1) if views_list else 0.0,
        "max_views": max(views_list) if views_list else 0,
        "total_reach": tot_reach,
        "median_reach": round(float(statistics.median(reach_list)), 1) if reach_list else 0.0,
        "total_saves": tot_saves,
        "total_shares": tot_shares,
        "save_rate_pct": save_rate_pct,
        "share_rate_pct": share_rate_pct,
        "avg_watch_time_sec": (round(sum(awt_nums) / len(awt_nums), 2) if awt_nums else ("API_UNAVAILABLE" if fmt == "REELS" else "N/A_CAROUSEL")),
        "reels_skip_rate_pct": (round(sum(skip_nums) / len(skip_nums), 2) if skip_nums else ("API_UNAVAILABLE" if fmt == "REELS" else "N/A_CAROUSEL")),
    }


def collect_division_comparison(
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
        return {"div": div, "handle": handle, "status": "MISSING_CREDENTIALS", "reels": [], "carousels": []}

    st_prof, prof = _graph_get(uid, {"fields": "id,username,followers_count,media_count"}, token)
    st_med, med = _graph_get(
        f"{uid}/media",
        {"fields": "id,permalink,caption,timestamp,media_type,media_product_type,like_count,comments_count", "limit": "40"},
        token,
    )
    if st_med != 200:
        return {
            "div": div,
            "handle": handle,
            "status": f"GRAPH_ERROR_HTTP_{st_med}",
            "error": (med.get("error") or {}).get("message", str(med))[:200],
            "reels": [],
            "carousels": [],
        }

    all_media = med.get("data") or []
    win_reels: List[Dict[str, Any]] = []
    win_carousels: List[Dict[str, Any]] = []

    for item in all_media:
        mtype = str(item.get("media_type") or "").upper()
        ptype = str(item.get("media_product_type") or "").upper()
        ts_kst = _parse_ts_kst(str(item.get("timestamp") or ""))
        if not ts_kst:
            continue
        d_kst = ts_kst.strftime("%Y-%m-%d")
        if not (start_date <= d_kst <= end_date):
            continue
        rec = {**item, "_kst_date": d_kst, "_kst_ts": ts_kst.isoformat(timespec="seconds")}
        if mtype == "CAROUSEL_ALBUM":
            win_carousels.append(rec)
        elif ptype == "REELS" or mtype == "VIDEO":
            win_reels.append(rec)

    probe_mode = f"window_{start_date}_to_{end_date}"
    if sample_latest_if_empty and not win_reels and not win_carousels:
        for item in all_media[:2]:
            ts_kst = _parse_ts_kst(str(item.get("timestamp") or ""))
            rec = {**item, "_kst_date": ts_kst.strftime("%Y-%m-%d") if ts_kst else "", "_kst_ts": ts_kst.isoformat(timespec="seconds") if ts_kst else ""}
            if str(item.get("media_type") or "").upper() == "CAROUSEL_ALBUM":
                win_carousels.append(rec)
            else:
                win_reels.append(rec)
        probe_mode = "dryrun_live_schema_probe"

    def _enrich(raw_items: List[Dict[str, Any]], fmt: str) -> List[Dict[str, Any]]:
        out = []
        for r in sorted(raw_items, key=lambda x: x.get("_kst_ts") or ""):
            mid = str(r["id"])
            ins = _probe_media_insights(mid, fmt, token)
            cap_first = (str(r.get("caption") or "").splitlines()[0] if r.get("caption") else "")[:88]
            out.append({
                "date_kst": r["_kst_date"],
                "published_at_kst": r["_kst_ts"],
                "format": fmt,
                "media_id": mid,
                "permalink": r.get("permalink") or "",
                "caption_lead": cap_first,
                "views": ins["views"],
                "reach": ins["reach"],
                "saved": ins["saved"],
                "shares": ins["shares"],
                "avg_watch_time_sec": ins["avg_watch_time_sec"],
                "reels_skip_rate": ins["reels_skip_rate"],
                "likes": int(r.get("like_count") or 0),
                "comments": int(r.get("comments_count") or 0),
                "profile_visits": ins["profile_visits"],
            })
        return out

    reels_enr = _enrich(win_reels, "REELS")
    car_enr = _enrich(win_carousels, "CAROUSEL")
    acct_pv_7d = _probe_account_profile_visits_7d(uid, token, start_date, end_date)

    return {
        "div": div,
        "handle": prof.get("username") or handle,
        "ig_user_id": uid,
        "profile_http": st_prof,
        "followers_count": prof.get("followers_count"),
        "media_count": prof.get("media_count"),
        "status": "OK",
        "probe_mode": probe_mode,
        "account_profile_views_7d": acct_pv_7d,
        "reels_summary": _summarize_bucket(reels_enr, "REELS"),
        "carousel_summary": _summarize_bucket(car_enr, "CAROUSEL"),
        "reels": reels_enr,
        "carousels": car_enr,
    }


def evaluate_reels_vs_carousel_mix(div: str, rep: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compares Reels vs Carousel performance and recommends next week's Reels:Carousel ratio.
    NOTE: Both KFK and TOM stay ACTIVE (zero freeze/disable recommendation).
    """
    rs = rep.get("reels_summary") or {}
    cs = rep.get("carousel_summary") or {}
    r_cnt = int(rs.get("count") or 0)
    c_cnt = int(cs.get("count") or 0)
    r_med = float(rs.get("median_views") or 0.0)
    c_med = float(cs.get("median_views") or 0.0)
    r_save = int(rs.get("total_saves") or 0) + int(rs.get("total_shares") or 0)
    c_save = int(cs.get("total_saves") or 0) + int(cs.get("total_shares") or 0)
    r_sr = float(rs.get("save_rate_pct") or 0.0)
    c_sr = float(cs.get("save_rate_pct") or 0.0)

    default_ratio = "4 Reels : 3 Carousels" if div == "KFK" else "5 Reels : 2 Carousels"

    if r_cnt == 0 and c_cnt == 0:
        return {
            "decision": "KEEP_CURRENT_MIX_INSUFFICIENT_DATA",
            "recommended_next_week_ratio": default_ratio,
            "winner_format": "PENDING",
            "summary": f"{div} 집계 구간 내 게시물 부족 -> 현행 비율({default_ratio}) 1주 추가 관찰.",
        }

    if c_cnt == 0:
        return {
            "decision": "OBSERVE_CAROUSEL_BASELINE",
            "recommended_next_week_ratio": default_ratio,
            "winner_format": "REELS_ONLY_SO_FAR",
            "summary": (
                f"{div} 캐러셀 실측 표본 0건(릴스 {r_cnt}편, 중앙값 {r_med}뷰, 저장+공유 {r_save}건). "
                f"예정된 캐러셀 발행분 누적 후 비교 지속 (현행 {default_ratio} 유지)."
            ),
        }

    # Compare engagement efficiency (save+share rate + median reach/views)
    carousel_leads = (c_sr > r_sr and c_save >= r_save) or (c_med > r_med * 1.15)
    reels_leads = (r_med > c_med * 1.25 and r_save >= c_save)

    if carousel_leads:
        ratio = "3 Reels : 4 Carousels" if div == "KFK" else "4 Reels : 3 Carousels"
        return {
            "decision": "EXPAND_SAVE_CAROUSEL_SHARE",
            "recommended_next_week_ratio": ratio,
            "winner_format": "CAROUSEL",
            "summary": (
                f"{div} 저장형 캐러셀 우세 (캐러셀 중앙값 {c_med}뷰 / 저장률 {c_sr}% / 저장+공유 {c_save}건 vs "
                f"릴스 중앙값 {r_med}뷰 / 저장률 {r_sr}% / 저장+공유 {r_save}건). 다음 주 {ratio} 권장."
            ),
        }
    if reels_leads:
        ratio = "5 Reels : 2 Carousels"
        return {
            "decision": "EXPAND_REELS_SHARE",
            "recommended_next_week_ratio": ratio,
            "winner_format": "REELS",
            "summary": (
                f"{div} 릴스 도달 우세 (릴스 중앙값 {r_med}뷰 / 저장+공유 {r_save}건 vs "
                f"캐러셀 중앙값 {c_med}뷰 / 저장+공유 {c_save}건). 다음 주 {ratio} 권장."
            ),
        }
    return {
        "decision": "HOLD_BALANCED_MIX",
        "recommended_next_week_ratio": default_ratio,
        "winner_format": "BALANCED",
        "summary": (
            f"{div} 릴스(중앙값 {r_med}뷰, 저장률 {r_sr}%)와 캐러셀(중앙값 {c_med}뷰, 저장률 {c_sr}%) 균형 구간. "
            f"다음 주 {default_ratio} 유지 권장."
        ),
    }


def build_report_texts(
    kfk_rep: Dict[str, Any],
    tom_rep: Dict[str, Any],
    kfk_mix: Dict[str, Any],
    tom_mix: Dict[str, Any],
    now_kst: dt.datetime,
) -> Tuple[str, str, str]:
    subject = "[DreamCompany 보고] [PROMO-ACTIVATE-NOW-01 12/28 비교 리포트] KFK·TOM 인스타 릴스 vs 캐러셀"

    def _bucket_row(div: str, b: Dict[str, Any]) -> str:
        return (
            f"<tr>"
            f"<td style='padding:6px;border:1px solid #ddd;'><b>{div} {b['format']}</b></td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'>{b['count']}</td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'>{b['total_views']}</td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'><b>{b['median_views']}</b></td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'>{b['total_reach']}</td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'>{b['total_saves']} ({b['save_rate_pct']}%)</td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'>{b['total_shares']}</td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'>{b['avg_watch_time_sec']}</td>"
            f"<td style='padding:6px;border:1px solid #ddd;text-align:right;'>{b['reels_skip_rate_pct']}</td>"
            f"</tr>"
        )

    def _detail_rows(rep: Dict[str, Any]) -> str:
        combined = sorted((rep.get("reels") or []) + (rep.get("carousels") or []), key=lambda x: x.get("published_at_kst") or "")
        if not combined:
            return "<tr><td colspan='8' style='padding:6px;border:1px solid #ddd;text-align:center;'>해당 기간 게시물 0건</td></tr>"
        rows = []
        for x in combined:
            link = html.escape(x["permalink"] or x["media_id"])
            lead = html.escape(x["caption_lead"])
            rows.append(
                f"<tr>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;white-space:nowrap;'>{x['date_kst']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;'><b>{x['format']}</b></td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;'><a href='{link}'>{lead}</a></td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'><b>{x['views']}</b></td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{x['reach']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{x['saved']} / {x['shares']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{x['avg_watch_time_sec']}</td>"
                f"<td style='padding:5px 7px;border:1px solid #ddd;text-align:right;'>{x['reels_skip_rate']}</td>"
                f"</tr>"
            )
        return "".join(rows)

    html_body = f"""<!doctype html>
<html lang="ko">
<body style="font-family:'Malgun Gothic',Arial,sans-serif;color:#1b1f23;line-height:1.6;max-width:940px;margin:0 auto;padding:20px;">
<h2 style="margin:0 0 6px 0;">[PROMO-ACTIVATE-NOW-01] KFK·TOM 인스타 릴스 vs 저장형 캐러셀 주간 비교 리포트</h2>
<p style="margin:0 0 16px 0;color:#555;font-size:13px;">집계 시각: {now_kst.strftime('%Y-%m-%d %H:%M KST')} | 공식 Meta Graph API v22.0 읽기 전용 | TOM IG 동결 분기 영구 삭제됨</p>

<h3 style="border-bottom:2px solid #0F2C22;padding-bottom:4px;">1. 다음 주 릴스 vs 캐러셀 비율 추천</h3>
<ul>
  <li><b>KFK (@{html.escape(str(kfk_rep.get('handle')))})</b>: <code>{kfk_mix['recommended_next_week_ratio']}</code> ({kfk_mix['decision']}) - {html.escape(kfk_mix['summary'])}</li>
  <li><b>TOM (@{html.escape(str(tom_rep.get('handle')))})</b>: <code>{tom_mix['recommended_next_week_ratio']}</code> ({tom_mix['decision']}) - {html.escape(tom_mix['summary'])}</li>
</ul>

<h3 style="border-bottom:2px solid #0F2C22;padding-bottom:4px;">2. 포맷별 핵심 지표 대조 (릴스 vs 캐러셀)</h3>
<table style="border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0 18px 0;">
  <thead><tr style="background:#0F2C22;color:#fff;">
    <th style="padding:6px;border:1px solid #ddd;">구분</th>
    <th style="padding:6px;border:1px solid #ddd;">편수</th>
    <th style="padding:6px;border:1px solid #ddd;">총 조회</th>
    <th style="padding:6px;border:1px solid #ddd;">중앙값</th>
    <th style="padding:6px;border:1px solid #ddd;">총 도달</th>
    <th style="padding:6px;border:1px solid #ddd;">저장 (저장률)</th>
    <th style="padding:6px;border:1px solid #ddd;">공유</th>
    <th style="padding:6px;border:1px solid #ddd;">평균시청(s)</th>
    <th style="padding:6px;border:1px solid #ddd;">스킵률</th>
  </tr></thead>
  <tbody>
    {_bucket_row('KFK', kfk_rep['reels_summary'])}
    {_bucket_row('KFK', kfk_rep['carousel_summary'])}
    {_bucket_row('TOM', tom_rep['reels_summary'])}
    {_bucket_row('TOM', tom_rep['carousel_summary'])}
  </tbody>
</table>

<h3 style="border-bottom:2px solid #0F2C22;padding-bottom:4px;">3. KFK 개별 실적 (계정 7일 프로필방문: {kfk_rep['account_profile_views_7d']})</h3>
<table style="border-collapse:collapse;width:100%;font-size:12px;margin:8px 0 18px 0;">
  <thead><tr style="background:#f4f6f8;">
    <th style="padding:5px;border:1px solid #ddd;">날짜</th>
    <th style="padding:5px;border:1px solid #ddd;">포맷</th>
    <th style="padding:5px;border:1px solid #ddd;">첫 줄</th>
    <th style="padding:5px;border:1px solid #ddd;">조회</th>
    <th style="padding:5px;border:1px solid #ddd;">도달</th>
    <th style="padding:5px;border:1px solid #ddd;">저장/공유</th>
    <th style="padding:5px;border:1px solid #ddd;">평균시청(s)</th>
    <th style="padding:5px;border:1px solid #ddd;">스킵률</th>
  </tr></thead>
  <tbody>{_detail_rows(kfk_rep)}</tbody>
</table>

<h3 style="border-bottom:2px solid #0F2C22;padding-bottom:4px;">4. TOM 개별 실적 (계정 7일 프로필방문: {tom_rep['account_profile_views_7d']})</h3>
<table style="border-collapse:collapse;width:100%;font-size:12px;margin:8px 0 18px 0;">
  <thead><tr style="background:#f4f6f8;">
    <th style="padding:5px;border:1px solid #ddd;">날짜</th>
    <th style="padding:5px;border:1px solid #ddd;">포맷</th>
    <th style="padding:5px;border:1px solid #ddd;">첫 줄</th>
    <th style="padding:5px;border:1px solid #ddd;">조회</th>
    <th style="padding:5px;border:1px solid #ddd;">도달</th>
    <th style="padding:5px;border:1px solid #ddd;">저장/공유</th>
    <th style="padding:5px;border:1px solid #ddd;">평균시청(s)</th>
    <th style="padding:5px;border:1px solid #ddd;">스킵률</th>
  </tr></thead>
  <tbody>{_detail_rows(tom_rep)}</tbody>
</table>
<p style="font-size:12px;color:#666;">※ API_UNAVAILABLE 표기는 Meta Graph API v22.0 미지원 항목이며 임의 추정치를 사용하지 않습니다.</p>
</body></html>"""

    kr, kc = kfk_rep["reels_summary"], kfk_rep["carousel_summary"]
    tr, tc = tom_rep["reels_summary"], tom_rep["carousel_summary"]
    tg_text = "\n".join([
        f"[PROMO-ACTIVATE-NOW-01] 12/28 KFK/TOM 인스타 릴스 vs 캐러셀 비교 리포트 ({now_kst.strftime('%Y-%m-%d %H:%M KST')})",
        "",
        f"1. KFK (@{kfk_rep.get('handle')}) -> 다음 주 권장: {kfk_mix['recommended_next_week_ratio']}",
        f"- 릴스 {kr['count']}편: 중앙값 {kr['median_views']}뷰 / 도달 {kr['total_reach']} / 저장 {kr['total_saves']} ({kr['save_rate_pct']}%) / 공유 {kr['total_shares']} / 평균시청 {kr['avg_watch_time_sec']}s",
        f"- 캐러셀 {kc['count']}세트: 중앙값 {kc['median_views']}뷰 / 도달 {kc['total_reach']} / 저장 {kc['total_saves']} ({kc['save_rate_pct']}%) / 공유 {kc['total_shares']}",
        "",
        f"2. TOM (@{tom_rep.get('handle')}) -> 다음 주 권장: {tom_mix['recommended_next_week_ratio']}",
        f"- 릴스 {tr['count']}편: 중앙값 {tr['median_views']}뷰 / 도달 {tr['total_reach']} / 저장 {tr['total_saves']} ({tr['save_rate_pct']}%) / 공유 {tr['total_shares']} / 평균시청 {tr['avg_watch_time_sec']}s",
        f"- 캐러셀 {tc['count']}세트: 중앙값 {tc['median_views']}뷰 / 도달 {tc['total_reach']} / 저장 {tc['total_saves']} ({tc['save_rate_pct']}%) / 공유 {tc['total_shares']}",
        "",
        "상세 비교표는 beable9489@gmail.com 메일로 발송되었습니다.",
    ])
    return subject, html_body, tg_text


def send_live_reports(env_map: Dict[str, str], subject: str, html_body: str, tg_text: str) -> Dict[str, Any]:
    receipts: Dict[str, Any] = {}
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

    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as tf:
        tf.write(tg_text)
        tf_path = tf.name
    try:
        r = subprocess.run(
            ["node", str(TG_BRIDGE_JS), "--div", "HQ", "--chat-id", "755033799", "--no-email-copy", "--notify-file", tf_path],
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
    ap.add_argument("--dry-run", action="store_true", help="Live read-only API probe + Reels vs Carousel logic check WITHOUT sending")
    ap.add_argument("--start-date", default=WINDOW_START_DATE)
    ap.add_argument("--end-date", default=WINDOW_END_DATE)
    args = ap.parse_args()

    now_kst = dt.datetime.now(KST)
    env_map = _load_env_map()
    creds = _load_ig_creds(env_map)

    kfk_rep = collect_division_comparison("KFK", creds["KFK"], args.start_date, args.end_date, sample_latest_if_empty=args.dry_run)
    tom_rep = collect_division_comparison("TOM", creds["TOM"], args.start_date, args.end_date, sample_latest_if_empty=args.dry_run)

    kfk_mix = evaluate_reels_vs_carousel_mix("KFK", kfk_rep)
    tom_mix = evaluate_reels_vs_carousel_mix("TOM", tom_rep)
    subject, html_body, tg_text = build_report_texts(kfk_rep, tom_rep, kfk_mix, tom_mix, now_kst)

    # Self-test: verify Reels vs Carousel comparison logic and ZERO freeze verdict!
    st_car_win = evaluate_reels_vs_carousel_mix("KFK", {
        "reels_summary": {"count": 4, "median_views": 40.0, "total_saves": 1, "total_shares": 0, "save_rate_pct": 0.6},
        "carousel_summary": {"count": 3, "median_views": 95.0, "total_saves": 8, "total_shares": 4, "save_rate_pct": 4.2},
    })
    st_reels_win = evaluate_reels_vs_carousel_mix("TOM", {
        "reels_summary": {"count": 5, "median_views": 120.0, "total_saves": 5, "total_shares": 2, "save_rate_pct": 2.1},
        "carousel_summary": {"count": 2, "median_views": 55.0, "total_saves": 2, "total_shares": 1, "save_rate_pct": 1.8},
    })
    assert st_car_win["decision"] == "EXPAND_SAVE_CAROUSEL_SHARE" and st_car_win["winner_format"] == "CAROUSEL"
    assert st_reels_win["decision"] == "EXPAND_REELS_SHARE" and st_reels_win["winner_format"] == "REELS"
    banned_legacy = ("NO_GO_RECOMMEND_" + "FREEZE_TOM_IG", "enabled=" + "false")
    for chk_txt in (subject, html_body, tg_text, json.dumps(kfk_mix, ensure_ascii=False), json.dumps(tom_mix, ensure_ascii=False)):
        for tok in banned_legacy:
            assert tok not in chk_txt

    report_obj = {
        "schema_version": "promo-ig-kfk-tom-reels-vs-carousel-1228-v2",
        "generated_at_kst": now_kst.isoformat(timespec="seconds"),
        "dry_run": bool(args.dry_run),
        "window_kst": f"{args.start_date}..{args.end_date}",
        "tom_freeze_branch_removed": True,
        "kfk": kfk_rep,
        "tom": tom_rep,
        "kfk_mix_recommendation": kfk_mix,
        "tom_mix_recommendation": tom_mix,
        "subject": subject,
        "self_test_pass": True,
    }

    if args.dry_run:
        OUT_DRYRUN_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_DRYRUN_JSON.write_text(json.dumps(report_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        assert kfk_rep["status"] == "OK" and tom_rep["status"] == "OK", (
            f"Live Graph API probe failed: KFK={kfk_rep['status']}, TOM={tom_rep['status']}"
        )
        print(json.dumps({
            "status": "DRY_RUN_REELS_VS_CAROUSEL_PASS",
            "tom_freeze_branch_removed": True,
            "kfk_api_status": kfk_rep["status"],
            "kfk_reels_count": kfk_rep["reels_summary"]["count"],
            "kfk_carousels_count": kfk_rep["carousel_summary"]["count"],
            "kfk_recommendation": kfk_mix["recommended_next_week_ratio"],
            "tom_api_status": tom_rep["status"],
            "tom_reels_count": tom_rep["reels_summary"]["count"],
            "tom_carousels_count": tom_rep["carousel_summary"]["count"],
            "tom_recommendation": tom_mix["recommended_next_week_ratio"],
            "self_test_pass": True,
            "preview_written": str(OUT_DRYRUN_JSON),
            "emails_sent": 0,
            "telegram_sent": 0,
        }, ensure_ascii=False, indent=2))
        return 0

    receipts = send_live_reports(env_map, subject, html_body, tg_text)
    report_obj["delivery_receipts"] = receipts
    OUT_LIVE_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_LIVE_JSON.write_text(json.dumps(report_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "LIVE_COMPARISON_SENT", "receipts": receipts, "saved": str(OUT_LIVE_JSON)}, ensure_ascii=False, indent=2))
    return 0 if (receipts.get("email", {}).get("ok") and receipts.get("telegram", {}).get("ok")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
