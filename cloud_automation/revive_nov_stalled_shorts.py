#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/revive_nov_stalled_shorts.py
================================================================================
Dream Company — Prescription 1 (2026-12-04 Chairman-Approved):
Safe One-Time November 0~10 View Stalled Video Revival & Official Topic Playlist
Bridge Tool (`--dry-run` default / `--execute` live).

Hard Safety Invariants (NEVER violated):
  1. ZERO video deletion (`ALLOW_VIDEO_DELETE = False` — never calls `videos.delete`).
  2. ZERO duplicate file re-upload (`ALLOW_REUPLOAD = False` — never calls `videos.insert`).
  3. Quota-capped `videos.update` (`MAX_TITLE_UPDATES_PER_RUN = 15`, 50 units each => <= 750 units).
  4. Only updates public November 2026 videos with `viewCount <= 10` carrying
     bulletin/manual/institutional-report phrasing, preserving existing description,
     tags, categoryId, and language fields verbatim!
  5. Every new title passes `check_promo_hard_gate` + `check_textbook_opening_gate`
     (including `check_bulletin_manual_opening_gate`) + `Zero-Hangul` (EN/JA) +
     `assert_allowed_yt_channel` (#5 Outbound Allowlist).
  6. Creates 1 official topic playlist per channel (reusing if already present) and
     interleaves proven high-view channel winners with stalled November flagship
     16:9 guides & Shorts to build an internal viewer recommendation bridge!
  7. Idempotent ledger persisted at `data/nov_revival_ledger.json`.
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
from outbound_allowlist import assert_allowed_yt_channel  # noqa: E402
from promo_hard_gate import (  # noqa: E402
    check_bulletin_manual_opening_gate,
    check_promo_hard_gate,
    check_textbook_opening_gate,
)

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER_PATH = ROOT / "data" / "nov_revival_ledger.json"

# Permanent Safety Locks
ALLOW_VIDEO_DELETE = False
ALLOW_REUPLOAD = False
MAX_TITLE_UPDATES_PER_RUN = 15
MAX_STALLED_VIEWS = 10

_HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")

# Verified November 2026 0~10 view bulletin/manual videos (13 surgical targets = 650 units)
# Each replacement title is <= 15 words, plain-language search & loss-aversion framed,
# strictly non-advisory (TOM/GBA), zero affiliate/banned words (KFK), Zero-Hangul (TOM/KFG/GBA).
NOV_STALLED_TITLE_PATCHES: Dict[str, List[Dict[str, str]]] = {
    "TOM": [
        {
            "video_id": "oO7u8Rp7wVc",
            "new_title": "Why Retirees Wait 5 Years to Break Even After a Single Tech Drop #Shorts",
            "reason": "Replace bulletin 'SMH Gauge 4.7/100 Historical Stress Math' (1v)",
        },
        {
            "video_id": "BVuKcUeC-nA",
            "new_title": "One -34% Tech Drop Can Shrink a 60-Year-Old's Nest Egg for 5 Years #Shorts",
            "reason": "Replace truncated bulletin 'Drawdown History: ... Historical Stres' (9v)",
        },
        {
            "video_id": "zLUL56XXSgE",
            "new_title": "100% Tech Took 62 Months to Recover — Here's What Cut It to 17 #Shorts",
            "reason": "Replace jargon bulletin 'SMH Gauge 3.7/100 (-36.8%): SMH Solo vs...' (4v)",
        },
        {
            "video_id": "lNVzQu_K-eA",
            "new_title": "Can Your Retirement Survive a 2008-Style Crash? Free 60-Second Stress Test",
            "reason": "Replace manual 'Walkthrough' title on 16:9 flagship guide (8v)",
        },
    ],
    "KFG": [
        {
            "video_id": "gnik5sB7Qmw",
            "new_title": "Why Most Parents Misread Their Child's Height Percentile (60-Sec Free Check)",
            "reason": "Replace manual 'How to Check ... in 60 Seconds (Walkthrough)' on 16:9 guide (2v)",
        },
        {
            "video_id": "xebfeQsN7yc",
            "new_title": "Stop Buying $80 Growth Gummies Before Fixing Tonight's 9:30 PM Bedtime #Shorts",
            "reason": "Remove bulletin 'CDC Check:' prefix (6v)",
        },
    ],
    "GBA": [
        {
            "video_id": "5v51FbgS3CY",
            "new_title": "50代・60代の新NISA、半導体34%下落で老後資金を5年止めない守り方 #Shorts",
            "reason": "Replace 0-view bulletin '最新恐怖指数メモ：...' (0v)",
        },
        {
            "video_id": "yrL3qUxTbag",
            "new_title": "暴落の年に取り崩すと老後資金が半分に？新NISA25年データの答え #Shorts",
            "reason": "Replace bulletin '新NISA25年統計：...' (2v)",
        },
        {
            "video_id": "8mN0b93eoVI",
            "new_title": "新NISAの老後資金、リーマン級暴落で何%減る？60秒で無料チェック",
            "reason": "Replace 0-view manual '【実画面ガイド】...の使い方' on 16:9 guide (0v)",
        },
        {
            "video_id": "5EAUsKYXH7U",
            "new_title": "半導体が36%急落した年、新NISAを慌てて売らない人の24ヶ月現金ルール #Shorts",
            "reason": "Replace bulletin '50代・60代の新NISA｜半導体-36.8%局面（指数3.7）...' (1v)",
        },
    ],
    "KFK": [
        {
            "video_id": "1E83G6oazUo",
            "new_title": "우리 아이 예상키, 영양제 전에 꼭 봐야 할 뼈나이 시차 1분 점검",
            "reason": "Replace 0-view manual '...실화면 안내' on 16:9 guide (0v)",
        },
        {
            "video_id": "RdhzzaA05xw",
            "new_title": "아침마다 입술 마르고 물 찾는 초등 아이, 밤사이 키 3cm 놓치는 신호 #Shorts",
            "reason": "Remove bulletin '질병청 성장 체크 ·' prefix (2v)",
        },
        {
            "video_id": "x3peCcicRCk",
            "new_title": "부모 키 평균으로 계산했다가 4cm 빗나가는 초등 예상키, 1분 무료 확인 #Shorts",
            "reason": "Replace textbook '질병관리청 성장도표 기준...' opening (3v)",
        },
    ],
}

# 5-Channel Official Topic Playlists: interleave live winners with stalled Nov guides & Shorts
OFFICIAL_TOPIC_PLAYLISTS: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "title": "Retirement Crash Protection & 2000-2025 ETF Math",
        "description": (
            "Independent 2000-2025 historical ETF statistics comparing idle bank sweeps, "
            "all-tech drawdowns, and 24-month Treasury cushions. Free 60-second check: https://truthofmarket.com/go/yt"
        ),
        "video_ids": [
            "3b3uAJ8zXkc",  # Winner #1 (74v)
            "lNVzQu_K-eA",  # Nov 16:9 Flagship Guide (8v)
            "KrcrQ2Cjim8",  # Winner #2 (35v)
            "oO7u8Rp7wVc",  # Revived Nov Short (1v)
            "ud_B-5LLo1c",  # Winner #3 (23v)
            "zLUL56XXSgE",  # Revived Nov Short (4v)
        ],
    },
    "KFG": {
        "title": "Child Height Growth Pace & Evening Habits (US CDC)",
        "description": (
            "Calm, ad-free US CDC height velocity checks, bone-age lag notes, and practical "
            "evening habits for ages 4-12. Free 60-second check: https://kisfitglobal.com/go/yt"
        ),
        "video_ids": [
            "Qwz9iTelhR4",  # Winner #3 (183v, pure height topic!)
            "gnik5sB7Qmw",  # Nov 16:9 Flagship Guide (2v)
            "o7p1_wy9p1Y",  # Winner #2 (388v)
            "xebfeQsN7yc",  # Revived Nov Short (6v)
            "8zCqlxuSnx0",  # Winner #1 (811v)
            "uG2mDyxc_4o",  # Nov Short (9v)
        ],
    },
    "GBA": {
        "title": "新NISA・老後資金を守る25年データ集",
        "description": (
            "50代・60代からの新NISA取り崩し、銀行預金との目減り差、暴落回復の過去25年公開データを"
            "わかりやすくまとめた公式再生リストです。無料チェック: https://getbreakai.com/go/yt"
        ),
        "video_ids": [
            "JHqoSV3O9_Y",  # Winner #1 (435v)
            "8mN0b93eoVI",  # Nov 16:9 Flagship Guide (0v)
            "bnUp2H0PNuo",  # Winner #2 (378v)
            "5v51FbgS3CY",  # Revived Nov Short (0v)
            "3_FuMC9EATc",  # Winner #3 (293v)
            "zQRb_vWDNUg",  # Nov 16:9 Guide (7v)
        ],
    },
    "HERO": {
        "title": "백운호 감동 트로트 명곡 모음 · 김쌤의 영웅 라디오",
        "description": (
            "마음을 노래하는 AI 가상 트로트 가수 백운호의 대표 무대와 사연 사랑방 모음입니다. "
            "무료 6곡 연속듣기 & 아침 꽃카드: https://paradise-hero.com/go/yt"
        ),
        "video_ids": [
            "C-MImWnwmmE",  # Winner #1 (1,367v)
            "0234NXcIyvw",  # Winner #2 (1,267v)
            "pKn0fk7XpHY",  # Nov Stalled Short (5v)
            "226zqS1G-J0",  # Winner #3 (466v)
            "Y3RjvyCLk9I",  # Winner #4 (465v)
        ],
    },
    "KFK": {
        "title": "초등 키 성장 실전 루틴 · 수면·자세·뼈나이 핵심 가이드",
        "description": (
            "상업성 광고 없이 침실 온도, 책상 높이, 구강호흡, 뼈나이 시차 점검까지 정리한 "
            "키즈핏 공식 재생목록입니다. 1분 무료 예상키 확인: https://kidsfit.co.kr/go/yt"
        ),
        "video_ids": [
            "3Rwc3K0B_PE",  # Winner #1 (783v)
            "1E83G6oazUo",  # Nov 16:9 Flagship Guide (0v)
            "-CPDYGtoR30",  # Winner #2 (518v)
            "hqPLcYKikPk",  # Nov Long-Form (4v)
            "BORcXdeAKBk",  # Winner #3 (450v)
            "RdhzzaA05xw",  # Revived Nov Short (2v)
        ],
    },
}


def load_hq_env() -> None:
    for cand in (ROOT.parent / ".env", Path(r"D:\드림컴퍼니\.env"), ROOT / ".env"):
        if cand.exists():
            for raw in cand.read_text(encoding="utf-8", errors="ignore").splitlines():
                t = raw.strip()
                if not t or t.startswith("#") or "=" not in t:
                    continue
                k, v = t.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def validate_replacement_title(div: str, title: str) -> Tuple[bool, List[str]]:
    div_u = div.upper()
    t = str(title or "").strip()
    errs: List[str] = []
    if not t or len(t) > 98:
        errs.append(f"invalid_title_length:{len(t)}")
    if div_u in ("TOM", "KFG", "GBA") and _HANGUL_RE.search(t):
        errs.append("zero_hangul_violation")
    if "□" in t:
        errs.append("tofu_char_detected")
    ok_hg, hg_errs = check_promo_hard_gate(div_u, t, surface="youtube_title")
    if not ok_hg:
        errs.extend(hg_errs)
    ok_tb, tb_errs = check_textbook_opening_gate(t)
    if not ok_tb:
        errs.extend(tb_errs)
    ok_bm, bm_errs = check_bulletin_manual_opening_gate(t)
    if not ok_bm:
        errs.extend(bm_errs)
    # Plain-language <= 15 words check for EN titles (excluding #Shorts tag)
    if div_u in ("TOM", "KFG"):
        words = [w for w in re.sub(r"#\S+", "", t).split() if w.strip("-—–")]
        if len(words) > 15:
            errs.append(f"en_title_too_many_words:{len(words)}>15")
    return len(errs) == 0, errs


def load_ledger(path: Path = DEFAULT_LEDGER_PATH) -> Dict[str, Any]:
    if path.exists():
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {"schema_version": "nov-revival-v1", "updated_videos": {}, "playlists": {}}


def save_ledger(ledger: Dict[str, Any], path: Path = DEFAULT_LEDGER_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _refresh_yt_token(div: str) -> Optional[str]:
    div_u = div.upper()
    use_proj2 = div_u in ("HERO", "KFK")
    cid = (
        os.getenv(f"YT_CLIENT_ID_{div_u}", "").strip()
        or (os.getenv("YT_CLIENT_ID_2", "").strip() if use_proj2 else "")
        or os.getenv("YT_CLIENT_ID", "").strip()
    )
    csec = (
        os.getenv(f"YT_CLIENT_SECRET_{div_u}", "").strip()
        or (os.getenv("YT_CLIENT_SECRET_2", "").strip() if use_proj2 else "")
        or os.getenv("YT_CLIENT_SECRET", "").strip()
    )
    rtok = os.getenv(f"YT_REFRESH_TOKEN_{div_u}", "").strip()
    if not (cid and csec and rtok):
        return None
    data = urllib.parse.urlencode(
        {"client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token"}
    ).encode("utf-8")
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8")).get("access_token")


def _yt_json_request(url: str, token: str, method: str = "GET", body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    raw = None
    if body is not None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=raw, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def run_revival(
    target_divs: List[str],
    dry_run: bool = True,
    max_updates: int = 13,
    ledger_path: Path = DEFAULT_LEDGER_PATH,
    skip_playlists: bool = False,
) -> Dict[str, Any]:
    if ALLOW_VIDEO_DELETE or ALLOW_REUPLOAD:
        raise RuntimeError("Safety invariant violated: delete/reupload must remain permanently False!")
    cap = max(1, min(MAX_TITLE_UPDATES_PER_RUN, int(max_updates)))
    load_hq_env()
    ledger = load_ledger(ledger_path)
    updated_map: Dict[str, Any] = ledger.setdefault("updated_videos", {})
    pl_map: Dict[str, Any] = ledger.setdefault("playlists", {})

    summary: Dict[str, Any] = {
        "dry_run": dry_run,
        "max_updates": cap,
        "titles_planned": [],
        "titles_updated": [],
        "titles_skipped": [],
        "playlists": [],
        "errors": [],
        "estimated_quota_units": 0,
    }
    updates_used = 0

    for div in [d.upper().strip() for d in target_divs if d.strip()]:
        patches = NOV_STALLED_TITLE_PATCHES.get(div, [])
        pl_spec = OFFICIAL_TOPIC_PLAYLISTS.get(div)

        # Pre-validate every configured title locally first (even on offline dry-run!)
        for patch in patches:
            ok_v, v_errs = validate_replacement_title(div, patch["new_title"])
            if not ok_v:
                summary["errors"].append(f"{div}:{patch['video_id']}:invalid_new_title:{v_errs}")
                continue
            if patch["video_id"] in updated_map:
                summary["titles_skipped"].append({"div": div, "video_id": patch["video_id"], "reason": "already_revived_in_ledger"})
                continue
            if len(summary["titles_planned"]) < cap:
                summary["titles_planned"].append({"div": div, **patch})

        if dry_run:
            if pl_spec and not skip_playlists:
                summary["playlists"].append({
                    "div": div,
                    "title": pl_spec["title"],
                    "video_count": len(pl_spec["video_ids"]),
                    "video_ids": pl_spec["video_ids"],
                    "dry_run": True,
                })
            continue

        # Live execution via YouTube Data API v3
        try:
            tok = _refresh_yt_token(div)
            if not tok:
                summary["errors"].append(f"{div}:oauth_token_unavailable")
                continue
            ch_resp = _yt_json_request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", tok)
            ch_items = ch_resp.get("items") or []
            if not ch_items:
                summary["errors"].append(f"{div}:no_channel")
                continue
            ch_id = assert_allowed_yt_channel(div, str(ch_items[0]["id"]))

            # 1. Safe 1-time Title Updates (`videos.update`, strictly <= cap, zero deletes!)
            div_vids = [p["video_id"] for p in patches if p["video_id"] not in updated_map]
            if div_vids and updates_used < cap:
                v_resp = _yt_json_request(
                    f"https://www.googleapis.com/youtube/v3/videos?part=snippet,status,statistics&id={','.join(div_vids)}",
                    tok,
                )
                live_by_id = {str(it["id"]): it for it in (v_resp.get("items") or [])}
                for patch in patches:
                    if updates_used >= cap:
                        break
                    vid = patch["video_id"]
                    if vid in updated_map:
                        continue
                    ok_v, v_errs = validate_replacement_title(div, patch["new_title"])
                    if not ok_v:
                        summary["errors"].append(f"{div}:{vid}:gate_blocked:{v_errs}")
                        continue
                    item = live_by_id.get(vid)
                    if not item:
                        summary["titles_skipped"].append({"div": div, "video_id": vid, "reason": "not_found_live"})
                        continue
                    sn = dict(item.get("snippet") or {})
                    st = item.get("status") or {}
                    stat = item.get("statistics") or {}
                    views_now = int(stat.get("viewCount") or 0)
                    pub_at = str(sn.get("publishedAt") or "")
                    old_title = str(sn.get("title") or "")
                    if st.get("privacyStatus") != "public":
                        summary["titles_skipped"].append({"div": div, "video_id": vid, "reason": f"not_public:{st.get('privacyStatus')}"})
                        continue
                    if not pub_at.startswith("2026-11"):
                        summary["titles_skipped"].append({"div": div, "video_id": vid, "reason": f"not_nov_2026:{pub_at[:10]}"})
                        continue
                    if views_now > MAX_STALLED_VIEWS:
                        summary["titles_skipped"].append({"div": div, "video_id": vid, "reason": f"views_above_10:{views_now}"})
                        continue
                    if old_title.strip() == patch["new_title"].strip():
                        updated_map[vid] = {
                            "div": div, "old_title": old_title, "new_title": patch["new_title"],
                            "views_before": views_now, "status": "already_matched",
                            "updated_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
                        }
                        continue

                    update_snippet: Dict[str, Any] = {
                        "title": patch["new_title"],
                        "description": sn.get("description", ""),
                        "categoryId": sn.get("categoryId", "22"),
                    }
                    for opt_k in ("tags", "defaultLanguage", "defaultAudioLanguage"):
                        if sn.get(opt_k):
                            update_snippet[opt_k] = sn[opt_k]

                    _yt_json_request(
                        "https://www.googleapis.com/youtube/v3/videos?part=snippet",
                        tok,
                        method="PUT",
                        body={"id": vid, "snippet": update_snippet},
                    )
                    updates_used += 1
                    summary["estimated_quota_units"] += 50
                    rec = {
                        "div": div,
                        "channel_id": ch_id,
                        "video_id": vid,
                        "old_title": old_title,
                        "new_title": patch["new_title"],
                        "views_before": views_now,
                        "updated_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
                    }
                    updated_map[vid] = rec
                    summary["titles_updated"].append(rec)

            # 2. Official Topic Playlist Bridge (Winner + Revived Nov Videos)
            if pl_spec and not skip_playlists:
                existing_pls = _yt_json_request(
                    "https://www.googleapis.com/youtube/v3/playlists?part=snippet&mine=true&maxResults=25",
                    tok,
                ).get("items") or []
                pl_id = None
                for ep in existing_pls:
                    if str((ep.get("snippet") or {}).get("title") or "").strip() == pl_spec["title"].strip():
                        pl_id = str(ep["id"])
                        break
                created_new = False
                if not pl_id:
                    pl_created = _yt_json_request(
                        "https://www.googleapis.com/youtube/v3/playlists?part=snippet,status",
                        tok,
                        method="POST",
                        body={
                            "snippet": {
                                "title": pl_spec["title"],
                                "description": pl_spec["description"],
                            },
                            "status": {"privacyStatus": "public"},
                        },
                    )
                    pl_id = str(pl_created["id"])
                    created_new = True
                    summary["estimated_quota_units"] += 50

                # Fetch existing items in playlist (newly-created playlists have 0 items & need ~2s YouTube replication)
                existing_vids: set = set()
                if created_new:
                    import time as _time
                    _time.sleep(2.5)
                else:
                    try:
                        cur_items = _yt_json_request(
                            f"https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&playlistId={pl_id}&maxResults=50",
                            tok,
                        ).get("items") or []
                        existing_vids = {
                            str(((it.get("snippet") or {}).get("resourceId") or {}).get("videoId") or "")
                            for it in cur_items
                        }
                    except urllib.error.HTTPError as le:
                        if le.code != 404:
                            raise
                added_vids: List[str] = []
                for vid in pl_spec["video_ids"]:
                    if vid in existing_vids:
                        continue
                    try:
                        _yt_json_request(
                            "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet",
                            tok,
                            method="POST",
                            body={
                                "snippet": {
                                    "playlistId": pl_id,
                                    "resourceId": {"kind": "youtube#video", "videoId": vid},
                                }
                            },
                        )
                        added_vids.append(vid)
                        existing_vids.add(vid)
                        summary["estimated_quota_units"] += 50
                    except urllib.error.HTTPError as pe:
                        pbody = pe.read().decode("utf-8", errors="ignore")[:180]
                        summary["errors"].append(f"{div}:playlistItem:{vid}:HTTP_{pe.code}:{pbody}")

                pl_rec = {
                    "div": div,
                    "channel_id": ch_id,
                    "playlist_id": pl_id,
                    "title": pl_spec["title"],
                    "created_new": created_new,
                    "added_vids": added_vids,
                    "total_vids_in_playlist": len(existing_vids),
                }
                pl_map[div] = pl_rec
                summary["playlists"].append(pl_rec)
        except urllib.error.HTTPError as he:
            body_err = he.read().decode("utf-8", errors="ignore")[:220]
            summary["errors"].append(f"{div}:HTTP_{he.code}:{body_err}")
        except Exception as exc:
            summary["errors"].append(f"{div}:{type(exc).__name__}:{str(exc)[:180]}")

    if not dry_run:
        save_ledger(ledger, ledger_path)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="Safe one-time November stalled YouTube video title revival & playlist bridge")
    ap.add_argument("--execute", action="store_true", help="Execute live YouTube Data API v3 updates (default is --dry-run)")
    ap.add_argument("--dry-run", action="store_true", help="Preview validated updates without touching YouTube")
    ap.add_argument("--max-updates", type=int, default=13, help="Max videos.update calls (strictly <= 15)")
    ap.add_argument("--divs", type=str, default="TOM,KFG,GBA,HERO,KFK")
    ap.add_argument("--skip-playlists", action="store_true")
    args = ap.parse_args()
    dry = not args.execute
    divs = [d.strip().upper() for d in args.divs.split(",") if d.strip()]
    res = run_revival(target_divs=divs, dry_run=dry, max_updates=args.max_updates, skip_playlists=args.skip_playlists)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if not res["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
