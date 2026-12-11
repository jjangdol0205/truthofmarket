#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/multichannel_metrics_tracker.py (mirrored at 1사업부/cloud_automation/multichannel_metrics_tracker.py)
================================================================================
Dream Company — 2x/Day (07:00 & 19:00 KST) Multichannel Post-Level Metrics Tracker
& 48h Auto-Promote / Auto-Demote Verdict Engine (`$0`, Meta 4-Rule Safe)

1. YouTube (5 Channels: @TruthOfMarketUS, @kisfitglobal, @GetBreakAI, @김쌤의영웅라디오, @kidsfit01):
   - Collects ALL recent public uploads (including `yt-list`, `yt-fg`, `yt-fg-a`, `yt-a`, `yt-b`)
     with real `viewCount`, `views_delta` vs prior snapshot, `likeCount`, `commentCount`,
     `24h`/`48h`/`7d`/`older` age buckets, and channel 14-day median.
   - Probes YouTube Analytics v2 (`engagedViews`, `averageViewPercentage`); gracefully records
     `null` + explicit scope status when `yt-analytics.readonly` scope is not granted.
2. Instagram (Official Meta Graph API ONLY — ZERO password/scraping bots!):
   - Fetches recent media + `/{media_id}/insights` (`views`/`plays`, `reach`, `saved`, `shares`)
     for connected accounts; safely skips missing/expired tokens with transparent status.
3. Bluesky (Free Public API `public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed`):
   - Fetches our global accounts (TOM/KFG/GBA DIDs/handles; HERO/KFK explicitly marked Korean-excluded)
     for `likeCount`, `repostCount`, `replyCount`, `quoteCount`.
4. Cloudflare D1 `/api/admin/go-summary?days=14`:
   - Matches `/go/yt*`, `/go/ig*`, `/go/bsky*` real click counts per division/slug.
5. 48-Hour Auto-Promote & 3-Strike Auto-Demote Rules:
   - Challenger >= 48h achieving >= 1.5x channel 14d median views (or >= 1.5x engagement/click rate)
     -> `PROMOTED_CHAMPION` (added to 70% Champion pool + horizontal cross-division rollout queue).
   - 3 consecutive >= 48h posts < 0.5x channel 14d median on a format/experiment -> `DEMOTED_035X`.
6. Outputs:
   - `POST https://api.truthofmarket.com/api/admin/promo-post-metrics-ingest` (Bearer `WATCHDOG_ADMIN_TOKEN`)
   - `data/promo_post_metrics.json` (+ `1사업부/data/promo_post_metrics.json` mirror)
   - Syncs `promoted_champions` & `demoted_tags` into `data/promo_viral_playbook.json`.
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc

_THIS_FILE = Path(__file__).resolve()
_PARENT_DIR = _THIS_FILE.parent
if _PARENT_DIR.name == "cloud_automation":
    _cand_root = _PARENT_DIR.parent
    if _cand_root.name == "1사업부" and (_cand_root.parent / "data").exists():
        DIV1_ROOT = _cand_root
        HQ_ROOT = _cand_root.parent
    elif (_cand_root / "1사업부" / "data").exists():
        HQ_ROOT = _cand_root
        DIV1_ROOT = _cand_root / "1사업부"
    else:
        DIV1_ROOT = _cand_root
        HQ_ROOT = _cand_root
    CLOUD_DIR = _PARENT_DIR
else:
    HQ_ROOT = _PARENT_DIR.parent
    DIV1_ROOT = HQ_ROOT / "1사업부" if (HQ_ROOT / "1사업부").exists() else HQ_ROOT
    # Prefer HQ root `cloud_automation` mirror first so git operations inside `1사업부` never break scheduled tasks
    CLOUD_DIR = HQ_ROOT / "cloud_automation" if (HQ_ROOT / "cloud_automation").exists() else DIV1_ROOT / "cloud_automation"

DIVISIONS: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK")
GLOBAL_BSKY_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA")
GLOBAL_SOCIAL_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA")
USER_AGENT = "DreamCompany-MultichannelMetricsTracker/2.0 (+https://truthofmarket.com)"

D1_INGEST_URL = "https://api.truthofmarket.com/api/admin/promo-post-metrics-ingest"
D1_SUMMARY_URL = "https://api.truthofmarket.com/api/admin/promo-post-metrics-summary"
D1_GO_SUMMARY_URL = "https://api.truthofmarket.com/api/admin/go-summary?days=14"
D1_TOKEN_VAULT_BASE = "https://api.truthofmarket.com/api/admin/oauth-tokens"
X_API_V2_TWEETS_URL = "https://api.x.com/2/tweets"
X_API_V2_OAUTH2_TOKEN_URL = "https://api.x.com/2/oauth2/token"

PINTEREST_RSS_FEEDS: Dict[str, str] = {
    "KFG": "https://kisfitglobal.com/pinterest-rss.xml",
    "TOM": "https://truthofmarket.com/pinterest-rss.xml",
    "GBA": "https://getbreakai.com/jp/pinterest-rss.xml",
}

DEFAULT_BSKY_ACTORS: Dict[str, str] = {
    "TOM": "did:plc:qzzvybbcdhui4dvtafrb4ibe",
    "KFG": "did:plc:myf3zgmkoe4yxdzwi6sathb5",
    "GBA": "did:plc:hzcmv5sidoxqd6tyicfx5tzr",
}


DEFAULT_X_READ_MAX_TWEETS = 7  # 86% read-cost reduction vs 50 tweets (~$2.10/mo max when enabled)


def is_x_paid_read_enabled(env_map: Optional[Dict[str, str]] = None) -> bool:
    """
    Chairman $0 Zero-Budget Hold Guard for X Paid Reads ($0.005/tweet):
    Defaults to False until revenue arrives & X_PAID_READ_ENABLED=true is explicitly set.
    """
    raw = (env_map or {}).get("X_PAID_READ_ENABLED") if env_map is not None else None
    if raw is None:
        raw = os.getenv("X_PAID_READ_ENABLED", "false")
    return str(raw or "false").strip().lower() == "true"


def get_x_read_max_tweets(env_map: Optional[Dict[str, str]] = None) -> int:
    """Hard cap on tweets fetched per division per morning X batch read (default: 7)."""
    raw = (env_map or {}).get("X_READ_MAX_TWEETS") if env_map is not None else None
    if raw is None:
        raw = os.getenv("X_READ_MAX_TWEETS", str(DEFAULT_X_READ_MAX_TWEETS))
    try:
        return max(1, min(100, int(str(raw).strip())))
    except Exception:
        return DEFAULT_X_READ_MAX_TWEETS


def is_x_morning_batch_window(now_kst: dt.datetime, force_x_read: bool = False) -> bool:
    """
    STEP 2.3 X Read Credit Guard ($0.005/read protection):
    Allow X API v2 batched read ONLY once/day in the 07:00 KST morning window (06:00~09:59 KST)
    unless explicitly overridden with `--force-x-read`. Evening 19:00 KST runs make ZERO X API calls.
    """
    if force_x_read:
        return True
    kst_dt = now_kst.astimezone(KST) if now_kst.tzinfo is not None else now_kst.replace(tzinfo=KST)
    return 6 <= kst_dt.hour <= 9


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _safe_read_json(path: Path, default: Any = None) -> Any:
    if default is None:
        default = {}
    if not path.exists():
        return default
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if data is not None else default
    except Exception:
        return default


def _load_env_map(hq_root: Path = HQ_ROOT) -> Dict[str, str]:
    merged: Dict[str, str] = {}
    for base in (hq_root, DIV1_ROOT, Path(r"D:\드림컴퍼니")):
        env_p = base / ".env"
        if env_p.exists():
            try:
                for raw in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = raw.strip()
                    if s and not s.startswith("#") and "=" in s:
                        k, v = s.split("=", 1)
                        val = v.strip().strip('"').strip("'")
                        if val:
                            merged.setdefault(k.strip(), val)
            except Exception:
                pass
    for k, v in os.environ.items():
        if v is not None and str(v).strip():
            merged[k] = str(v).strip()
    return merged


def _parse_iso8601_duration_sec(dur: str) -> int:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", str(dur or "").strip().upper())
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def compute_age_hours_and_bucket(published_at: str, now_utc: dt.datetime) -> Tuple[float, str]:
    raw = str(published_at or "").strip()
    if not raw:
        return 9999.0, "older"
    try:
        pdt = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if pdt.tzinfo is None:
            pdt = pdt.replace(tzinfo=UTC)
        age_h = max(0.0, (now_utc - pdt.astimezone(UTC)).total_seconds() / 3600.0)
    except Exception:
        return 9999.0, "older"
    if age_h <= 24.0:
        return round(age_h, 2), "24h"
    if age_h <= 48.0:
        return round(age_h, 2), "48h"
    if age_h <= 168.0:
        return round(age_h, 2), "7d"
    return round(age_h, 2), "older"


def _distribute_go_clicks_proportionally(
    rows: List[Dict[str, Any]],
    total_clicks: int,
) -> None:
    """
    TICKET-PROMO-01 (2026-12-11 Supreme Kaizen Council):
    Distributes slug-level D1 `/go/` clicks proportionally by views (Hamilton / Largest-Remainder)
    so exact integer sums are preserved (`sum(go_clicks) == total_clicks`, ZERO inflation) while
    ending winner-take-all blindness that zeroed out Flow Vault themes.
    """
    tot = int(total_clicks or 0)
    if tot <= 0 or not rows:
        return
    weights = [max(0, int(r.get("views") or 0)) for r in rows]
    sum_w = sum(weights)
    n = len(rows)
    if sum_w <= 0:
        base_share = tot // n
        rem = tot - base_share * n
        order = sorted(range(n), key=lambda i: str(rows[i].get("published_at") or ""), reverse=True)
        for i in range(n):
            rows[i]["go_clicks"] = int(rows[i].get("go_clicks") or 0) + base_share
        for idx in order[:rem]:
            rows[idx]["go_clicks"] = int(rows[idx].get("go_clicks") or 0) + 1
        return

    exact_shares = [tot * (w / float(sum_w)) for w in weights]
    floors = [int(math.floor(q)) for q in exact_shares]
    rem = tot - sum(floors)
    order = sorted(
        range(n),
        key=lambda i: (exact_shares[i] - floors[i], weights[i], str(rows[i].get("published_at") or "")),
        reverse=True,
    )
    for i in range(n):
        rows[i]["go_clicks"] = int(rows[i].get("go_clicks") or 0) + floors[i]
    for idx in order[:rem]:
        rows[idx]["go_clicks"] = int(rows[idx].get("go_clicks") or 0) + 1


def classify_yt_format_and_go_slug(
    description: str,
    length_sec: int,
    promo_entry: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str]:
    tags = [t.lower() for t in re.findall(r"/go/[a-zA-Z0-9_-]+", str(description or ""))]
    tset = set(tags)
    if "/go/yt-b" in tset:
        return "yt-b", "/go/yt-b"
    if "/go/yt-list" in tset:
        return "yt-list", "/go/yt-list"
    if "/go/yt-radio" in tset:
        return "yt-radio", "/go/yt-radio"
    if "/go/yt-card" in tset:
        return "yt-card", "/go/yt-card"
    if "/go/yt-fg-a" in tset:
        return "yt-fg-a", "/go/yt-fg-a"
    if "/go/yt-fg" in tset:
        return "yt-fg", "/go/yt-fg"
    if "/go/yt-a" in tset:
        return "yt-a", "/go/yt-a"
    if "/go/yt-sample" in tset:
        return "yt-sample", "/go/yt-sample"
    if "/go/yt" in tset:
        return ("yt-longform" if length_sec > 185 else "yt-short"), "/go/yt"
    if isinstance(promo_entry, dict):
        ab_trk = str(promo_entry.get("ab_track") or "").lower()
        if ab_trk in ("slot_b_flowchar", "slot_b_flow_broll"):
            return "yt-b", "/go/yt-b"
        if ab_trk == "slot_a_realui":
            return "yt-a", "/go/yt-a"
    return ("yt-longform" if length_sec > 185 else "yt-short"), "/go/yt"


def _refresh_yt_token(
    div: str,
    env_map: Dict[str, str],
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> str:
    rtok = env_map.get(f"YT_REFRESH_TOKEN_{div.upper()}", "").strip()
    if not rtok:
        return ""
    for cid, csec in (
        (env_map.get("YT_CLIENT_ID", "").strip(), env_map.get("YT_CLIENT_SECRET", "").strip()),
        (env_map.get("YT_CLIENT_ID_2", "").strip(), env_map.get("YT_CLIENT_SECRET_2", "").strip()),
    ):
        if not cid or not csec:
            continue
        tdata = urllib.parse.urlencode(
            {"client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token"}
        ).encode("utf-8")
        try:
            req = urllib.request.Request(
                "https://oauth2.googleapis.com/token",
                data=tdata,
                headers={"User-Agent": USER_AGENT},
                method="POST",
            )
            with urlopen_fn(req, timeout=10) as r:
                atok = str(json.loads(r.read().decode("utf-8", errors="replace")).get("access_token") or "").strip()
                if atok:
                    return atok
        except Exception:
            continue
    return ""


def _try_fetch_yt_analytics_14d(
    atok: str,
    now_utc: dt.datetime,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[Dict[str, Tuple[Optional[int], Optional[float]]], str]:
    """
    Attempt read-only YouTube Analytics v2 (`engagedViews`, `averageViewPercentage`).
    Gracefully returns `({}, "scope_not_granted_graceful_null")` when token lacks analytics scope.
    """
    end_d = now_utc.strftime("%Y-%m-%d")
    start_d = (now_utc - dt.timedelta(days=14)).strftime("%Y-%m-%d")
    url = (
        "https://youtubeanalytics.googleapis.com/v2/reports"
        f"?ids=channel==MINE&startDate={start_d}&endDate={end_d}"
        "&metrics=engagedViews,averageViewPercentage&dimensions=video&maxResults=50&sort=-engagedViews"
    )
    try:
        req = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {atok}", "Accept": "application/json", "User-Agent": USER_AGENT},
        )
        with urlopen_fn(req, timeout=8) as r:
            body = json.loads(r.read().decode("utf-8", errors="replace"))
        out: Dict[str, Tuple[Optional[int], Optional[float]]] = {}
        for row in body.get("rows") or []:
            if isinstance(row, list) and len(row) >= 3:
                vid = str(row[0])
                ev = int(row[1]) if row[1] is not None else None
                avp = round(float(row[2]), 2) if row[2] is not None else None
                out[vid] = (ev, avp)
        return out, "ok"
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return {}, f"scope_not_granted_http_{e.code}_graceful_null"
        return {}, f"http_{e.code}_graceful_null"
    except Exception as e:
        return {}, f"error_{type(e).__name__}_graceful_null"


def _load_promo_history_map(hq_root: Path = HQ_ROOT) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for p in (hq_root / "1사업부" / "data" / "promo_history.json", hq_root / "data" / "promo_history.json"):
        data = _safe_read_json(p, {})
        for u in data.get("uploads") or []:
            if isinstance(u, dict) and u.get("yt_video_id"):
                out[str(u["yt_video_id"]).strip()] = u
    return out


def collect_youtube_post_metrics(
    env_map: Dict[str, str],
    promo_hist_map: Dict[str, Dict[str, Any]],
    prev_views_map: Dict[Tuple[str, str, str], int],
    go_clicks_by_div_slug: Dict[Tuple[str, str], int],
    now_utc: dt.datetime,
    max_videos_per_div: int = 40,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    status_by_div: Dict[str, Any] = {}
    if offline:
        return items, {d: {"status": "offline_skipped"} for d in DIVISIONS}

    for div in DIVISIONS:
        atok = _refresh_yt_token(div, env_map, urlopen_fn=urlopen_fn)
        if not atok:
            status_by_div[div] = {"status": "skipped_no_token"}
            continue
        hdr = {"Authorization": f"Bearer {atok}", "Accept": "application/json", "User-Agent": USER_AGENT}
        try:
            with urlopen_fn(
                urllib.request.Request(
                    "https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics,contentDetails&mine=true",
                    headers=hdr,
                ),
                timeout=10,
            ) as r:
                ch_items = json.loads(r.read().decode("utf-8", errors="replace")).get("items") or []
            if not ch_items:
                status_by_div[div] = {"status": "no_channel_item"}
                continue
            uploads_pl = (((ch_items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads") or "")
            if not uploads_pl:
                status_by_div[div] = {"status": "no_uploads_playlist"}
                continue

            with urlopen_fn(
                urllib.request.Request(
                    f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&playlistId={urllib.parse.quote(uploads_pl)}&maxResults={min(50, max_videos_per_div)}",
                    headers=hdr,
                ),
                timeout=10,
            ) as r:
                pl_items = json.loads(r.read().decode("utf-8", errors="replace")).get("items") or []
            vids = [str((it.get("contentDetails") or {}).get("videoId") or "") for it in pl_items]
            vids = [v for v in vids if v]
            if not vids:
                status_by_div[div] = {"status": "no_videos"}
                continue

            with urlopen_fn(
                urllib.request.Request(
                    f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics,status,contentDetails&id={','.join(vids[:50])}",
                    headers=hdr,
                ),
                timeout=12,
            ) as r:
                v_items = json.loads(r.read().decode("utf-8", errors="replace")).get("items") or []

            yt_analytics_map, yt_analytics_status = _try_fetch_yt_analytics_14d(atok, now_utc, urlopen_fn=urlopen_fn)

            pub_rows: List[Dict[str, Any]] = []
            for vit in v_items:
                if str((vit.get("status") or {}).get("privacyStatus") or "").lower() != "public":
                    continue
                vid = str(vit.get("id") or "")
                sn = vit.get("snippet") or {}
                st = vit.get("statistics") or {}
                cd = vit.get("contentDetails") or {}
                pub_at = str(sn.get("publishedAt") or "")
                age_h, age_bucket = compute_age_hours_and_bucket(pub_at, now_utc)
                length_sec = _parse_iso8601_duration_sec(str(cd.get("duration") or ""))
                desc = str(sn.get("description") or "")
                p_ent = promo_hist_map.get(vid)
                fmt_tag, go_slug = classify_yt_format_and_go_slug(desc, length_sec, p_ent)

                slot_role = "champion"
                exp_tag = ""
                if isinstance(p_ent, dict):
                    sr = str(p_ent.get("slot_role") or "").strip().lower()
                    if sr in ("champion", "challenger"):
                        slot_role = sr
                    exp_tag = str(p_ent.get("experiment_tag") or "").strip()
                    if not exp_tag and p_ent.get("ab_track") == "slot_b_flowchar":
                        slot_role = "challenger"
                        exp_tag = "slot_b_flowchar"
                elif fmt_tag == "yt-list":
                    slot_role = "challenger"
                    exp_tag = f"hamster_v4_{div.lower()}_yt_list"

                views = int(st.get("viewCount", 0) or 0)
                prev_v = prev_views_map.get((div, "youtube", vid))
                delta = max(0, views - prev_v) if prev_v is not None else 0
                ev, avp = yt_analytics_map.get(vid, (None, None))

                pub_rows.append(
                    {
                        "div_code": div,
                        "platform": "youtube",
                        "post_id": vid,
                        "title": str(sn.get("title") or "")[:200],
                        "format_tag": fmt_tag,
                        "slot_role": slot_role,
                        "experiment_tag": exp_tag,
                        "published_at": pub_at,
                        "age_hours": age_h,
                        "age_bucket": age_bucket,
                        "views": views,
                        "views_delta": delta,
                        "likes": int(st.get("likeCount", 0) or 0),
                        "comments": int(st.get("commentCount", 0) or 0),
                        "saves": 0,
                        "shares": 0,
                        "reach": 0,
                        "engaged_views": ev,
                        "avg_view_pct": avp,
                        "go_slug": go_slug,
                        "go_clicks": 0,
                        "channel_median_14d": 0.0,
                        "status_verdict": "OBSERVING",
                    }
                )

            # Compute 14-day channel median (fallback to recent uploads if <3 in 14d)
            v14 = [r["views"] for r in pub_rows if float(r["age_hours"]) <= 336.0]
            if len(v14) < 3:
                v14 = [r["views"] for r in pub_rows]
            med14 = round(float(statistics.median(v14)), 2) if v14 else 0.0

            # Distribute slug-level D1 /go/ clicks cleanly across matching recent posts (14d) so sums don't inflate
            slug_buckets: Dict[str, List[Dict[str, Any]]] = {}
            for r in pub_rows:
                r["channel_median_14d"] = med14
                if float(r["age_hours"]) <= 336.0:
                    slug_buckets.setdefault(r["go_slug"], []).append(r)
            for gs, rows_in_slug in slug_buckets.items():
                slug_bare = gs.lstrip("/").replace("go/", "", 1)
                tot_clk = int(go_clicks_by_div_slug.get((div, slug_bare), 0) or 0)
                if tot_clk > 0 and rows_in_slug:
                    # Views-weighted proportional allocation (exact total preserved, zero inflation!)
                    _distribute_go_clicks_proportionally(rows_in_slug, tot_clk)

            items.extend(pub_rows)
            status_by_div[div] = {
                "status": "ok",
                "public_videos": len(pub_rows),
                "total_views": sum(r["views"] for r in pub_rows),
                "views_delta_total": sum(r["views_delta"] for r in pub_rows),
                "channel_median_14d": med14,
                "analytics_scope": yt_analytics_status,
            }
        except Exception as e:
            status_by_div[div] = {"status": f"error:{type(e).__name__}"}

    return items, status_by_div


def _load_ig_credentials_map(hq_root: Path, env_map: Dict[str, str]) -> Dict[str, Tuple[str, str]]:
    out: Dict[str, Tuple[str, str]] = {}
    vault = _safe_read_json(hq_root / "shorts_automation_hq" / "data" / "instagram_api_vault.json", {})
    v_divs = vault.get("divisions") if isinstance(vault.get("divisions"), dict) else {}
    for div in DIVISIONS:
        tok = env_map.get(f"IG_ACCESS_TOKEN_{div}", "").strip()
        uid = env_map.get(f"IG_USER_ID_{div}", "").strip()
        if not tok and isinstance(v_divs.get(div), dict):
            tok = str(v_divs[div].get("access_token") or "").strip()
            uid = uid or str(v_divs[div].get("ig_user_id") or "").strip()
        if tok and uid:
            out[div] = (uid, tok)
    return out


def collect_instagram_graph_metrics(
    hq_root: Path,
    env_map: Dict[str, str],
    prev_views_map: Dict[Tuple[str, str, str], int],
    go_clicks_by_div_slug: Dict[Tuple[str, str], int],
    now_utc: dt.datetime,
    max_media_per_div: int = 10,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Official Meta Graph API ONLY (zero login bots, Meta 4-rule safe read-only insights)."""
    items: List[Dict[str, Any]] = []
    status_by_div: Dict[str, Any] = {}
    if offline:
        return items, {d: {"status": "offline_skipped"} for d in DIVISIONS}

    creds = _load_ig_credentials_map(hq_root, env_map)
    for div in DIVISIONS:
        if div not in creds:
            status_by_div[div] = {"status": "skipped_unconfigured_token"}
            continue
        uid, tok = creds[div]
        try:
            m_url = (
                f"https://graph.facebook.com/v21.0/{urllib.parse.quote(uid)}/media"
                f"?fields=id,caption,media_type,media_product_type,timestamp,like_count,comments_count"
                f"&limit={int(max_media_per_div)}&access_token={urllib.parse.quote(tok)}"
            )
            with urlopen_fn(urllib.request.Request(m_url, headers={"User-Agent": USER_AGENT}), timeout=10) as r:
                media_list = json.loads(r.read().decode("utf-8", errors="replace")).get("data") or []
            div_rows: List[Dict[str, Any]] = []
            for m in media_list:
                mid = str(m.get("id") or "")
                if not mid:
                    continue
                cap = str(m.get("caption") or "").strip()
                title = (cap.splitlines()[0] if cap else f"IG {m.get('media_product_type') or 'MEDIA'}")[:180]
                ts = str(m.get("timestamp") or "")
                age_h, age_bucket = compute_age_hours_and_bucket(ts, now_utc)
                mtype = str(m.get("media_product_type") or m.get("media_type") or "REELS").upper()
                fmt_tag = "ig-carousel" if mtype == "CAROUSEL_ALBUM" else "ig-reel"

                # Read-only official insights (views/plays, reach, saved, shares)
                views_v, reach_v, saved_v, shares_v = 0, 0, 0, 0
                for metric_set in ("views,reach,saved,shares", "plays,reach,saved,shares", "reach,saved,shares"):
                    ins_url = (
                        f"https://graph.facebook.com/v21.0/{urllib.parse.quote(mid)}/insights"
                        f"?metric={metric_set}&access_token={urllib.parse.quote(tok)}"
                    )
                    try:
                        with urlopen_fn(urllib.request.Request(ins_url, headers={"User-Agent": USER_AGENT}), timeout=8) as ir:
                            ins_data = json.loads(ir.read().decode("utf-8", errors="replace")).get("data") or []
                        for metric_obj in ins_data:
                            mname = str(metric_obj.get("name") or "")
                            vals = metric_obj.get("values") or []
                            mval = int((vals[0].get("value") if vals and isinstance(vals[0], dict) else 0) or 0)
                            if mname in ("views", "plays"):
                                views_v = max(views_v, mval)
                            elif mname == "reach":
                                reach_v = max(reach_v, mval)
                            elif mname == "saved":
                                saved_v = max(saved_v, mval)
                            elif mname == "shares":
                                shares_v = max(shares_v, mval)
                        break
                    except Exception:
                        continue

                effective_views = views_v if views_v > 0 else reach_v
                prev_v = prev_views_map.get((div, "instagram", mid))
                delta = max(0, effective_views - prev_v) if prev_v is not None else 0
                div_rows.append(
                    {
                        "div_code": div,
                        "platform": "instagram",
                        "post_id": mid,
                        "title": title,
                        "format_tag": fmt_tag,
                        "slot_role": "champion",
                        "experiment_tag": "",
                        "published_at": ts,
                        "age_hours": age_h,
                        "age_bucket": age_bucket,
                        "views": effective_views,
                        "views_delta": delta,
                        "likes": int(m.get("like_count", 0) or 0),
                        "comments": int(m.get("comments_count", 0) or 0),
                        "saves": saved_v,
                        "shares": shares_v,
                        "reach": reach_v,
                        "engaged_views": None,
                        "avg_view_pct": None,
                        "go_slug": "/go/ig",
                        "go_clicks": 0,
                        "channel_median_14d": 0.0,
                        "status_verdict": "OBSERVING",
                    }
                )

            v_med = [r["views"] for r in div_rows if r["views"] > 0]
            med14 = round(float(statistics.median(v_med)), 2) if v_med else 0.0
            for r in div_rows:
                r["channel_median_14d"] = med14
            ig_clk = sum(
                int(v or 0)
                for (d_c, sl), v in go_clicks_by_div_slug.items()
                if d_c == div and (sl == "ig" or sl.startswith("ig-"))
            )
            if ig_clk > 0 and div_rows:
                recent_ig = [r for r in div_rows if float(r["age_hours"]) <= 336.0] or div_rows
                _distribute_go_clicks_proportionally(recent_ig, ig_clk)

            items.extend(div_rows)
            status_by_div[div] = {
                "status": "ok",
                "media_sampled": len(div_rows),
                "total_views": sum(r["views"] for r in div_rows),
                "total_reach": sum(r["reach"] for r in div_rows),
                "total_saves": sum(r["saves"] for r in div_rows),
                "total_shares": sum(r["shares"] for r in div_rows),
                "go_ig_clicks_14d": ig_clk,
            }
        except urllib.error.HTTPError as e:
            status_by_div[div] = {"status": f"skipped_graph_http_{e.code}"}
        except Exception as e:
            status_by_div[div] = {"status": f"skipped_error:{type(e).__name__}"}

    return items, status_by_div


def _resolve_our_bsky_actors(hq_root: Path, env_map: Dict[str, str]) -> Dict[str, str]:
    actors: Dict[str, str] = {}
    # 1. Ledger DIDs (authoritative from actual published posts)
    for p in (
        hq_root / "1사업부" / "data" / "social_bsky_x_publish_ledger.json",
        hq_root / "data" / "social_bsky_x_publish_ledger.json",
    ):
        led = _safe_read_json(p, {})
        for post in led.get("posts") or []:
            if not isinstance(post, dict) or post.get("platform") != "bsky":
                continue
            d = str(post.get("division") or "").upper()
            uri = str(post.get("post_uri") or "")
            m = re.match(r"^at://(did:[^/]+)/", uri)
            if d in GLOBAL_BSKY_DIVS and m:
                actors[d] = m.group(1)
    # 2. Explicit env handle overrides + built-in fallback DIDs
    for d in GLOBAL_BSKY_DIVS:
        env_h = env_map.get(f"BLUESKY_HANDLE_{d}", "").strip()
        if env_h:
            actors[d] = env_h
        elif d not in actors and d in DEFAULT_BSKY_ACTORS:
            actors[d] = DEFAULT_BSKY_ACTORS[d]
    return actors


def _load_social_publish_ledger_maps(hq_root: Path) -> Tuple[Dict[str, Dict[str, Any]], set[str], Dict[str, List[Dict[str, Any]]]]:
    """
    Loads `social_bsky_x_publish_ledger.json` into:
      1. `bsky_by_key`: lookup by `post_uri` or `rkey` for Card vs Reply track attribution
      2. `bsky_self_reply_uris`: URIs of Track B self-replies so they aren't double-counted as main posts
      3. `x_tweets_by_div`: recent published X tweet records per global division (TOM/KFG/GBA)
    """
    bsky_by_key: Dict[str, Dict[str, Any]] = {}
    bsky_self_reply_uris: set[str] = set()
    x_tweets_by_div: Dict[str, List[Dict[str, Any]]] = {d: [] for d in GLOBAL_SOCIAL_DIVS}
    seen_x_ids: set[str] = set()
    for p in (
        hq_root / "1사업부" / "data" / "social_bsky_x_publish_ledger.json",
        hq_root / "data" / "social_bsky_x_publish_ledger.json",
    ):
        led = _safe_read_json(p, {})
        for rec in led.get("posts") or []:
            if not isinstance(rec, dict):
                continue
            plat = str(rec.get("platform") or "").lower()
            div = str(rec.get("division") or "").upper()
            if plat == "bsky":
                uri = str(rec.get("post_uri") or "").strip()
                if uri:
                    bsky_by_key[uri] = rec
                    bsky_by_key[uri.rsplit("/", 1)[-1]] = rec
                rep_uri = str(rec.get("reply_post_uri") or "").strip()
                if rep_uri:
                    bsky_self_reply_uris.add(rep_uri)
                    bsky_self_reply_uris.add(rep_uri.rsplit("/", 1)[-1])
            elif plat == "x" and div in GLOBAL_SOCIAL_DIVS:
                tid = str(rec.get("tweet_id") or "").strip()
                if tid and re.fullmatch(r"\d+", tid) and tid not in seen_x_ids:
                    seen_x_ids.add(tid)
                    x_tweets_by_div[div].append(rec)
    return bsky_by_key, bsky_self_reply_uris, x_tweets_by_div


def _classify_bsky_post_track(
    uri: str,
    rkey: str,
    post: Dict[str, Any],
    rec: Dict[str, Any],
    ledger_entry: Optional[Dict[str, Any]],
) -> Tuple[str, str, str, str, str]:
    """Returns `(track, format_tag, go_slug, slot_role, experiment_tag)` for Card vs Reply A/B."""
    if isinstance(ledger_entry, dict):
        tr = str(ledger_entry.get("bsky_track") or "").strip().lower()
        if tr == "reply":
            return "reply", "bsky-reply", "/go/bsky-reply", "challenger", "bsky_ab_reply"
        if tr == "card":
            return "card", "bsky-card", "/go/bsky-card", "champion", "bsky_ab_card"
    embed_type = str(((post.get("embed") or {}).get("$type") or (rec.get("embed") or {}).get("$type") or "")).lower()
    if "embed.external" in embed_type:
        return "card", "bsky-card", "/go/bsky-card", "champion", "bsky_ab_card"
    if "embed.images" in embed_type:
        return "reply", "bsky-reply", "/go/bsky-reply", "challenger", "bsky_ab_reply"
    return "legacy", "bsky-post", "/go/bsky", "champion", ""


def collect_bluesky_public_metrics(
    hq_root: Path,
    env_map: Dict[str, str],
    go_clicks_by_div_slug: Dict[Tuple[str, str], int],
    now_utc: dt.datetime,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Free Public Bluesky API (`public.api.bsky.app`, `$0`, zero auth required) with Card vs Reply A/B split."""
    items: List[Dict[str, Any]] = []
    status_by_div: Dict[str, Any] = {}
    if offline:
        return items, {d: {"status": "offline_skipped"} for d in DIVISIONS}

    actors = _resolve_our_bsky_actors(hq_root, env_map)
    bsky_ledger_map, self_reply_uris, _ = _load_social_publish_ledger_maps(hq_root)
    for div in DIVISIONS:
        if div not in GLOBAL_BSKY_DIVS:
            status_by_div[div] = {"status": "skipped_korean_div_out_of_scope"}
            continue
        actor = actors.get(div, "")
        if not actor:
            status_by_div[div] = {"status": "skipped_unconfigured_handle"}
            continue
        url = f"https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor={urllib.parse.quote(actor)}&limit=25"
        try:
            with urlopen_fn(urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}), timeout=10) as r:
                feed = json.loads(r.read().decode("utf-8", errors="replace")).get("feed") or []
            div_rows: List[Dict[str, Any]] = []
            by_track_rows: Dict[str, List[Dict[str, Any]]] = {"card": [], "reply": [], "legacy": []}
            for entry in feed:
                if entry.get("reason"):
                    continue  # Skip reposts of external authors
                post = entry.get("post") or {}
                uri = str(post.get("uri") or "")
                rec = post.get("record") or {}
                if not uri:
                    continue
                rkey = uri.rsplit("/", 1)[-1]
                # Skip Track B self-replies so Card vs Reply tracks compare 1:1 top-level posts cleanly
                if uri in self_reply_uris or rkey in self_reply_uris or rec.get("reply"):
                    continue
                txt = str(rec.get("text") or "").strip()
                pub_at = str(rec.get("createdAt") or post.get("indexedAt") or "")
                age_h, age_bucket = compute_age_hours_and_bucket(pub_at, now_utc)
                likes = int(post.get("likeCount", 0) or 0)
                reposts = int(post.get("repostCount", 0) or 0)
                replies = int(post.get("replyCount", 0) or 0)
                quotes = int(post.get("quoteCount", 0) or 0)
                led_ent = bsky_ledger_map.get(uri) or bsky_ledger_map.get(rkey)
                track, fmt_tag, go_slug, slot_role, exp_tag = _classify_bsky_post_track(uri, rkey, post, rec, led_ent)
                row_obj = {
                    "div_code": div,
                    "platform": "bluesky",
                    "post_id": rkey,
                    "title": (txt.splitlines()[0] if txt else "Bluesky post")[:180],
                    "format_tag": fmt_tag,
                    "slot_role": slot_role,
                    "experiment_tag": exp_tag,
                    "published_at": pub_at,
                    "age_hours": age_h,
                    "age_bucket": age_bucket,
                    "views": 0,  # Bluesky public API does not expose impression counts
                    "views_delta": 0,
                    "likes": likes,
                    "comments": replies,
                    "saves": 0,
                    "shares": reposts + quotes,
                    "reach": 0,
                    "engaged_views": None,
                    "avg_view_pct": None,
                    "go_slug": go_slug,
                    "go_clicks": 0,
                    "channel_median_14d": 0.0,
                    "status_verdict": "OBSERVING",
                }
                div_rows.append(row_obj)
                by_track_rows[track].append(row_obj)

            # Attribute D1 /go/bsky-card, /go/bsky-reply, and /go/bsky clicks cleanly (zero double-counting!)
            card_clk = int(go_clicks_by_div_slug.get((div, "bsky-card"), 0) or 0)
            reply_clk = int(go_clicks_by_div_slug.get((div, "bsky-reply"), 0) or 0)
            legacy_clk = int(go_clicks_by_div_slug.get((div, "bsky"), 0) or 0)
            if card_clk > 0 and by_track_rows["card"]:
                by_track_rows["card"][0]["go_clicks"] = card_clk
            if reply_clk > 0 and by_track_rows["reply"]:
                by_track_rows["reply"][0]["go_clicks"] = reply_clk
            if legacy_clk > 0:
                if by_track_rows["legacy"]:
                    by_track_rows["legacy"][0]["go_clicks"] = legacy_clk
                elif div_rows:
                    div_rows[0]["go_clicks"] = int(div_rows[0]["go_clicks"]) + legacy_clk

            items.extend(div_rows)
            status_by_div[div] = {
                "status": "ok",
                "actor": actor,
                "posts_sampled": len(div_rows),
                "card_posts": len(by_track_rows["card"]),
                "reply_posts": len(by_track_rows["reply"]),
                "legacy_posts": len(by_track_rows["legacy"]),
                "total_likes": sum(r["likes"] for r in div_rows),
                "total_shares": sum(r["shares"] for r in div_rows),
                "total_comments": sum(r["comments"] for r in div_rows),
                "go_bsky_card_clicks_14d": card_clk,
                "go_bsky_reply_clicks_14d": reply_clk,
                "go_bsky_clicks_14d": legacy_clk,
            }
        except Exception as e:
            status_by_div[div] = {"status": f"skipped_error:{type(e).__name__}", "actor": actor}

    return items, status_by_div


def _resolve_x_read_bearer(
    div: str,
    env_map: Dict[str, str],
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> str:
    """Resolve X API v2 Bearer token (app-only bearer OR OAuth2 refresh token for `div`)."""
    app_bearer = env_map.get("X_BEARER_TOKEN", "").strip() or env_map.get(f"X_BEARER_TOKEN_{div}", "").strip()
    if app_bearer:
        return app_bearer
    cid = env_map.get(f"X_OAUTH2_CLIENT_ID_{div}", "").strip()
    csec = env_map.get(f"X_OAUTH2_CLIENT_SECRET_{div}", "").strip()
    rtok = env_map.get(f"X_OAUTH2_REFRESH_TOKEN_{div}", "").strip()
    if not (cid and rtok):
        return ""
    try:
        import base64
        form = urllib.parse.urlencode(
            {"refresh_token": rtok, "grant_type": "refresh_token", "client_id": cid}
        ).encode("utf-8")
        headers = {"Content-Type": "application/x-www-form-urlencoded", "User-Agent": USER_AGENT}
        if csec:
            b64 = base64.b64encode(f"{cid}:{csec}".encode("utf-8")).decode("ascii")
            headers["Authorization"] = f"Basic {b64}"
        req = urllib.request.Request(X_API_V2_OAUTH2_TOKEN_URL, data=form, headers=headers, method="POST")
        with urlopen_fn(req, timeout=12) as resp:
            tok_json = json.loads(resp.read().decode("utf-8", errors="replace"))
        return str(tok_json.get("access_token") or "").strip()
    except Exception:
        return ""


def collect_x_metrics_guarded(
    hq_root: Path,
    env_map: Dict[str, str],
    prev_views_map: Dict[Tuple[str, str, str], int],
    go_clicks_by_div_slug: Dict[Tuple[str, str], int],
    now_kst: dt.datetime,
    now_utc: dt.datetime,
    offline: bool = False,
    force_x_read: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    STEP 2.3 X (Twitter) Metrics Collector with Strict 07:00 KST 1x/Day Credit Guard:
      - At 19:00 KST (outside 06:00~09:59 KST): makes ZERO X API calls (`$0` read cost),
        records `x_read_skipped_credit_guard_1900`, and still reports free D1 `/go/x` clicks.
      - At 07:00 KST (or `--force-x-read`): batches all recent ledger `tweet_id`s per global div
        into a SINGLE `GET /2/tweets?ids=...&tweet.fields=public_metrics,created_at` call.
    """
    items: List[Dict[str, Any]] = []
    status_by_div: Dict[str, Any] = {}
    if offline:
        return items, {d: {"status": "offline_skipped"} for d in DIVISIONS}

    _, _, x_tweets_by_div = _load_social_publish_ledger_maps(hq_root)
    paid_read_enabled = is_x_paid_read_enabled(env_map)
    max_tweets = get_x_read_max_tweets(env_map)
    allow_read = is_x_morning_batch_window(now_kst, force_x_read=force_x_read)
    skip_tag = "x_read_skipped_credit_guard_1900" if now_kst.astimezone(KST).hour >= 17 else "x_read_skipped_outside_0700_window"

    for div in DIVISIONS:
        if div not in GLOBAL_SOCIAL_DIVS:
            status_by_div[div] = {"status": "skipped_korean_div_out_of_scope"}
            continue
        x_clk = sum(
            int(v or 0)
            for (d_c, sl), v in go_clicks_by_div_slug.items()
            if d_c == div and (sl == "x" or sl.startswith("x-"))
        )
        t_recs = x_tweets_by_div.get(div) or []
        t_ids = [str(r.get("tweet_id")) for r in t_recs[-max_tweets:] if r.get("tweet_id")]

        # Zero-Budget Hold Guard: skip ALL X paid read API calls when X_PAID_READ_ENABLED=false,
        # while STILL collecting and reporting free Cloudflare D1 `/go/x` clicks ($0)!
        if not paid_read_enabled:
            if x_clk > 0 or t_ids:
                items.append(
                    {
                        "div_code": div,
                        "platform": "x",
                        "post_id": f"x_go_summary_{div.lower()}",
                        "title": f"{div} X Bio /go/x summary ($0 hold · {len(t_ids)} recent tweets)",
                        "format_tag": "x-nolink",
                        "slot_role": "champion",
                        "experiment_tag": "x_nolink_0015",
                        "published_at": now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                        "age_hours": 0.0,
                        "age_bucket": "24h",
                        "views": prev_views_map.get((div, "x", f"x_go_summary_{div.lower()}"), 0),
                        "views_delta": 0,
                        "likes": 0,
                        "comments": 0,
                        "saves": 0,
                        "shares": 0,
                        "reach": 0,
                        "engaged_views": None,
                        "avg_view_pct": None,
                        "go_slug": "/go/x",
                        "go_clicks": x_clk,
                        "channel_median_14d": 0.0,
                        "status_verdict": "OBSERVING",
                    }
                )
            status_by_div[div] = {
                "status": "x_read_paused_zero_budget",
                "tracked_tweets": len(t_ids),
                "max_tweets_cap": max_tweets,
                "api_calls_made": 0,
                "go_x_clicks_14d": x_clk,
            }
            continue

        if not allow_read:
            if x_clk > 0 or t_ids:
                items.append(
                    {
                        "div_code": div,
                        "platform": "x",
                        "post_id": f"x_go_summary_{div.lower()}",
                        "title": f"{div} X Bio /go/x summary ({len(t_ids)} tracked tweets)",
                        "format_tag": "x-nolink",
                        "slot_role": "champion",
                        "experiment_tag": "x_nolink_0015",
                        "published_at": now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                        "age_hours": 0.0,
                        "age_bucket": "24h",
                        "views": prev_views_map.get((div, "x", f"x_go_summary_{div.lower()}"), 0),
                        "views_delta": 0,
                        "likes": 0,
                        "comments": 0,
                        "saves": 0,
                        "shares": 0,
                        "reach": 0,
                        "engaged_views": None,
                        "avg_view_pct": None,
                        "go_slug": "/go/x",
                        "go_clicks": x_clk,
                        "channel_median_14d": 0.0,
                        "status_verdict": "OBSERVING",
                    }
                )
            status_by_div[div] = {
                "status": skip_tag,
                "tracked_tweets": len(t_ids),
                "api_calls_made": 0,
                "go_x_clicks_14d": x_clk,
            }
            continue

        if not t_ids:
            if x_clk > 0:
                items.append(
                    {
                        "div_code": div,
                        "platform": "x",
                        "post_id": f"x_go_summary_{div.lower()}",
                        "title": f"{div} X Bio /go/x summary (awaiting first published tweet_id)",
                        "format_tag": "x-nolink",
                        "slot_role": "champion",
                        "experiment_tag": "x_nolink_0015",
                        "published_at": now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                        "age_hours": 0.0,
                        "age_bucket": "24h",
                        "views": 0,
                        "views_delta": 0,
                        "likes": 0,
                        "comments": 0,
                        "saves": 0,
                        "shares": 0,
                        "reach": 0,
                        "engaged_views": None,
                        "avg_view_pct": None,
                        "go_slug": "/go/x",
                        "go_clicks": x_clk,
                        "channel_median_14d": 0.0,
                        "status_verdict": "OBSERVING",
                    }
                )
            status_by_div[div] = {
                "status": "ok_no_published_tweet_ids_yet",
                "tracked_tweets": 0,
                "api_calls_made": 0,
                "go_x_clicks_14d": x_clk,
            }
            continue

        bearer = _resolve_x_read_bearer(div, env_map, urlopen_fn=urlopen_fn)
        if not bearer:
            if x_clk > 0:
                items.append(
                    {
                        "div_code": div,
                        "platform": "x",
                        "post_id": f"x_go_summary_{div.lower()}",
                        "title": f"{div} X Bio /go/x summary (awaiting read token)",
                        "format_tag": "x-nolink",
                        "slot_role": "champion",
                        "experiment_tag": "x_nolink_0015",
                        "published_at": now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                        "age_hours": 0.0,
                        "age_bucket": "24h",
                        "views": 0,
                        "views_delta": 0,
                        "likes": 0,
                        "comments": 0,
                        "saves": 0,
                        "shares": 0,
                        "reach": 0,
                        "engaged_views": None,
                        "avg_view_pct": None,
                        "go_slug": "/go/x",
                        "go_clicks": x_clk,
                        "channel_median_14d": 0.0,
                        "status_verdict": "OBSERVING",
                    }
                )
            status_by_div[div] = {
                "status": "awaiting_x_read_token",
                "tracked_tweets": len(t_ids),
                "api_calls_made": 0,
                "go_x_clicks_14d": x_clk,
            }
            continue

        # Single batched lookup for up to 100 tweet IDs (`$0.005`/read credit discipline)
        q_url = f"{X_API_V2_TWEETS_URL}?ids={','.join(t_ids[:100])}&tweet.fields=public_metrics,created_at"
        try:
            req = urllib.request.Request(
                q_url,
                headers={"Authorization": f"Bearer {bearer}", "Accept": "application/json", "User-Agent": USER_AGENT},
            )
            with urlopen_fn(req, timeout=12) as resp:
                body = json.loads(resp.read().decode("utf-8", errors="replace"))
            data_rows = body.get("data") or []
            div_rows: List[Dict[str, Any]] = []
            for tw in data_rows:
                tid = str(tw.get("id") or "")
                if not tid:
                    continue
                pm = tw.get("public_metrics") or {}
                pub_at = str(tw.get("created_at") or "")
                age_h, age_bucket = compute_age_hours_and_bucket(pub_at, now_utc)
                impr = int(pm.get("impression_count", 0) or 0)
                prev_v = prev_views_map.get((div, "x", tid))
                delta = max(0, impr - prev_v) if prev_v is not None else 0
                div_rows.append(
                    {
                        "div_code": div,
                        "platform": "x",
                        "post_id": tid,
                        "title": str(tw.get("text") or "X no-link post").splitlines()[0][:180],
                        "format_tag": "x-nolink",
                        "slot_role": "champion",
                        "experiment_tag": "x_nolink_0015",
                        "published_at": pub_at,
                        "age_hours": age_h,
                        "age_bucket": age_bucket,
                        "views": impr,
                        "views_delta": delta,
                        "likes": int(pm.get("like_count", 0) or 0),
                        "comments": int(pm.get("reply_count", 0) or 0),
                        "saves": int(pm.get("bookmark_count", 0) or 0),
                        "shares": int(pm.get("retweet_count", 0) or 0) + int(pm.get("quote_count", 0) or 0),
                        "reach": impr,
                        "engaged_views": None,
                        "avg_view_pct": None,
                        "go_slug": "/go/x",
                        "go_clicks": 0,
                        "channel_median_14d": 0.0,
                        "status_verdict": "OBSERVING",
                    }
                )
            if x_clk > 0 and div_rows:
                max(div_rows, key=lambda x: (x["views"], x["published_at"]))["go_clicks"] = x_clk
            items.extend(div_rows)
            status_by_div[div] = {
                "status": "ok",
                "tracked_tweets": len(div_rows),
                "api_calls_made": 1,
                "total_impressions": sum(r["views"] for r in div_rows),
                "total_likes": sum(r["likes"] for r in div_rows),
                "total_bookmarks": sum(r["saves"] for r in div_rows),
                "go_x_clicks_14d": x_clk,
            }
        except urllib.error.HTTPError as e:
            status_by_div[div] = {"status": f"skipped_x_http_{e.code}", "api_calls_made": 1, "go_x_clicks_14d": x_clk}
        except Exception as e:
            status_by_div[div] = {"status": f"skipped_x_error:{type(e).__name__}", "api_calls_made": 1, "go_x_clicks_14d": x_clk}

    return items, status_by_div


def collect_pinterest_rss_metrics(
    go_clicks_by_div_slug: Dict[Tuple[str, str], int],
    now_utc: dt.datetime,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    STEP 3/4 Pinterest Tracker ($0 Public RSS Item Audit + Free D1 `/go/pin*` Clicks).
    Never calls Pinterest Trial API v5 endpoints.
    """
    items: List[Dict[str, Any]] = []
    status_by_div: Dict[str, Any] = {}
    if offline:
        return items, {d: {"status": "offline_skipped"} for d in DIVISIONS}

    now_iso = now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for div in DIVISIONS:
        if div not in GLOBAL_SOCIAL_DIVS:
            status_by_div[div] = {"status": "skipped_korean_div_out_of_scope"}
            continue
        rss_url = PINTEREST_RSS_FEEDS[div]
        pin_clk = sum(
            int(v or 0)
            for (d_c, sl), v in go_clicks_by_div_slug.items()
            if d_c == div and (sl == "pin" or sl.startswith("pin-"))
        )
        rss_items = 0
        rss_status = "pending_web_rss_deploy"
        http_code = 0
        try:
            req = urllib.request.Request(
                rss_url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml;q=0.9"},
            )
            with urlopen_fn(req, timeout=8) as resp:
                http_code = int(getattr(resp, "status", 200) or 200)
                xml_txt = resp.read().decode("utf-8", errors="replace")
            if "<rss" in xml_txt.lower() or "<item" in xml_txt.lower():
                rss_items = len(re.findall(r"<item\b", xml_txt, re.I))
                rss_status = "ok"
            else:
                rss_status = "non_xml_response_pending_rss"
        except urllib.error.HTTPError as e:
            http_code = int(e.code)
            rss_status = f"http_{e.code}_pending_web_rss_deploy"
        except Exception as e:
            rss_status = f"rss_fetch_error:{type(e).__name__}"

        items.append(
            {
                "div_code": div,
                "platform": "pinterest",
                "post_id": f"pin_rss_{div.lower()}",
                "title": f"{div} Pinterest RSS Auto-Publish ({rss_items} RSS items)",
                "format_tag": "pin-rss",
                "slot_role": "champion",
                "experiment_tag": "pinterest_rss_autopublish",
                "published_at": now_iso,
                "age_hours": 0.0,
                "age_bucket": "24h",
                "views": 0,
                "views_delta": 0,
                "likes": 0,
                "comments": 0,
                "saves": 0,
                "shares": 0,
                "reach": 0,
                "engaged_views": None,
                "avg_view_pct": None,
                "go_slug": "/go/pin",
                "go_clicks": pin_clk,
                "channel_median_14d": 0.0,
                "status_verdict": "OBSERVING",
            }
        )
        status_by_div[div] = {
            "status": rss_status,
            "rss_url": rss_url,
            "rss_http_status": http_code,
            "rss_items": rss_items,
            "go_pin_clicks_14d": pin_clk,
        }

    return items, status_by_div


def fetch_d1_go_clicks_map(
    env_map: Dict[str, str],
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[Dict[Tuple[str, str], int], Dict[str, Any]]:
    if offline:
        return {}, {}
    tok = (env_map.get("WATCHDOG_ADMIN_TOKEN") or env_map.get("AARRR_ADMIN_TOKEN") or "").strip()
    if not tok:
        return {}, {}
    try:
        req = urllib.request.Request(
            D1_GO_SUMMARY_URL,
            headers={"Authorization": f"Bearer {tok}", "User-Agent": USER_AGENT, "Accept": "application/json"},
        )
        with urlopen_fn(req, timeout=10) as r:
            body = json.loads(r.read().decode("utf-8", errors="replace"))
        if not (isinstance(body, dict) and body.get("ok")):
            return {}, {}
        mp: Dict[Tuple[str, str], int] = {}
        for row in body.get("top_slugs") or []:
            d = str(row.get("div_code") or "").upper()
            sl = str(row.get("slug") or "").strip().lower().lstrip("/")
            if sl.startswith("go/"):
                sl = sl[3:]
            if d and sl:
                mp[(d, sl)] = int(row.get("clicks", 0) or 0)
        return mp, body
    except Exception:
        return {}, {}


def apply_48h_promotion_and_demotion_rules(
    items: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Apply strict 48-hour auto-promotion & 3-consecutive-underperformer auto-demotion rules:
      1. Challenger aged >= 48h with views >= 1.5x channel_median_14d (views >= 15)
         OR engagement/clicks >= 1.5x median engagement (eng >= 3) -> `PROMOTED_CHAMPION`
         + queued for cross-division horizontal rollout.
      2. 3 consecutive aged >= 48h YouTube posts on a `(div_code, format_tag)` with
         views < 0.5x channel_median_14d (channel_median_14d >= 10) -> `DEMOTED_035X`.
      3. Matured non-demoted champions -> `CHAMPION_HOLD`; immature (< 48h) -> `OBSERVING`.
    """
    promoted: List[Dict[str, Any]] = []
    demoted: List[Dict[str, Any]] = []
    horizontal_queue: List[Dict[str, Any]] = []

    # Group YouTube items by (div_code, format_tag) sorted newest first for 3-consecutive check
    yt_by_div_fmt: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for it in items:
        age_h = float(it.get("age_hours", 9999.0))
        med = float(it.get("channel_median_14d", 0.0) or 0.0)
        views = int(it.get("views", 0) or 0)
        eng_sig = int(it.get("saves", 0) or 0) + int(it.get("shares", 0) or 0) + int(it.get("go_clicks", 0) or 0)
        slot_role = str(it.get("slot_role") or "champion").lower()

        if it.get("platform") == "youtube":
            yt_by_div_fmt.setdefault((it["div_code"], it["format_tag"]), []).append(it)

        if age_h < 48.0:
            it["status_verdict"] = "OBSERVING"
            continue

        if slot_role == "challenger":
            views_win = (med > 0 and views >= max(15, 1.5 * med))
            eng_win = (eng_sig >= 3 and med > 0 and (eng_sig / max(1, views)) >= 0.05)
            if views_win or eng_win:
                it["status_verdict"] = "PROMOTED_CHAMPION"
                promo_rec = {
                    "div_code": it["div_code"],
                    "platform": it["platform"],
                    "post_id": it["post_id"],
                    "format_tag": it["format_tag"],
                    "experiment_tag": it.get("experiment_tag", ""),
                    "views": views,
                    "channel_median_14d": med,
                    "ratio_vs_median": round(views / med, 2) if med > 0 else 0.0,
                    "reason": "views>=1.5x_median_48h" if views_win else "engagement_ctr>=1.5x_48h",
                }
                promoted.append(promo_rec)
                horizontal_queue.append(
                    {
                        "source_div": it["div_code"],
                        "target_divs": [d for d in DIVISIONS if d != it["div_code"]],
                        "format_tag": it["format_tag"],
                        "experiment_tag": it.get("experiment_tag", ""),
                        "ratio_vs_median": promo_rec["ratio_vs_median"],
                    }
                )
            else:
                it["status_verdict"] = "OBSERVING"
        else:
            it["status_verdict"] = "CHAMPION_HOLD"

    # Rule 2: 3 consecutive matured YT posts < 0.5x channel median -> DEMOTED_035X
    for (div_c, fmt_t), rows in yt_by_div_fmt.items():
        matured = [r for r in rows if float(r.get("age_hours", 9999.0)) >= 48.0]
        matured.sort(key=lambda x: str(x.get("published_at") or ""), reverse=True)
        if len(matured) >= 3:
            last3 = matured[:3]
            med = float(last3[0].get("channel_median_14d", 0.0) or 0.0)
            if med >= 10.0 and all(int(r.get("views", 0) or 0) < (0.5 * med) for r in last3):
                last3[0]["status_verdict"] = "DEMOTED_035X"
                demoted.append(
                    {
                        "div_code": div_c,
                        "format_tag": fmt_t,
                        "experiment_tag": last3[0].get("experiment_tag", ""),
                        "weight_multiplier": 0.35,
                        "last3_views": [int(r.get("views", 0) or 0) for r in last3],
                        "channel_median_14d": med,
                        "reason": "3_consecutive_below_50pct_median",
                    }
                )

    return promoted, demoted, horizontal_queue


def ingest_metrics_to_d1(
    items: List[Dict[str, Any]],
    checked_at_iso: str,
    env_map: Dict[str, str],
    is_test: bool = False,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Dict[str, Any]:
    if offline:
        return {"ok": False, "skipped": "offline"}
    tok = (env_map.get("WATCHDOG_ADMIN_TOKEN") or env_map.get("AARRR_ADMIN_TOKEN") or "").strip()
    if not tok:
        return {"ok": False, "skipped": "missing_watchdog_admin_token"}

    total_upserted = 0
    total_views = 0
    total_delta = 0
    batches = 0
    errors: List[str] = []

    # Chunk at 40 items/batch (~4-5s per D1 transaction loop) with 35s timeout + 1 retry so ZERO timeouts occur!
    for idx in range(0, len(items), 40):
        chunk = items[idx : idx + 40]
        # Strip internal helper key `age_hours` before sending clean contract payload
        clean_chunk = [{k: v for k, v in it.items() if k != "age_hours"} for it in chunk]
        payload = {"is_test": bool(is_test), "checked_at": checked_at_iso, "items": clean_chunk}
        req = urllib.request.Request(
            D1_INGEST_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {tok}",
                "Content-Type": "application/json; charset=utf-8",
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        last_err = ""
        for _attempt in range(2):
            try:
                with urlopen_fn(req, timeout=35) as r:
                    res = json.loads(r.read().decode("utf-8", errors="replace"))
                if res.get("ok"):
                    total_upserted += int(res.get("upserted", 0) or 0)
                    total_views += int(res.get("total_views", 0) or 0)
                    total_delta += int(res.get("total_delta", 0) or 0)
                    batches += 1
                    last_err = ""
                    break
                last_err = str(res.get("error") or "unknown_error")
            except Exception as e:
                last_err = f"{type(e).__name__}:{str(e)[:120]}"
        if last_err:
            errors.append(last_err)

    return {
        "ok": len(errors) == 0 and batches > 0,
        "batches": batches,
        "upserted": total_upserted,
        "total_views": total_views,
        "total_delta": total_delta,
        "errors": errors,
    }


def _load_promo_history_uploads(hq_root: Path = HQ_ROOT) -> List[Dict[str, Any]]:
    """Loads & deduplicates upload records from `1사업부/data/promo_history.json` and `data/promo_history.json`."""
    uploads: List[Dict[str, Any]] = []
    seen: set[Tuple[str, str, str, str, str]] = set()
    for p in (hq_root / "1사업부" / "data" / "promo_history.json", hq_root / "data" / "promo_history.json"):
        data = _safe_read_json(p, {})
        for u in data.get("uploads") or []:
            if not isinstance(u, dict):
                continue
            key = (
                str(u.get("yt_video_id") or ""),
                str(u.get("ig_media_id") or ""),
                str(u.get("date") or ""),
                str(u.get("div") or u.get("division") or "").upper(),
                str(u.get("slot") or u.get("slot_id") or ""),
            )
            if key not in seen:
                seen.add(key)
                uploads.append(u)
    return uploads


_CANONICAL_DIV_DEFAULT_THEME: Dict[str, str] = {
    "HERO": "hero_stage_spotlight_baritone",
    "KFK": "kfk_desk_posture_sunlit_study",
    "KFG": "kfg_family_growth_ruler_sunlight",
    "TOM": "tom_calm_architecture_golden_light",
    "GBA": "gba_kyoto_quiet_cedar_garden_dawn",
}

_TOPIC_KEYWORD_TO_FLOW_THEME: Tuple[Tuple[str, Tuple[str, ...], str], ...] = (
    ("KFK", ("desk", "책상", "자세", "posture", "발 받침"), "kfk_desk_posture_sunlit_study"),
    ("KFK", ("sleep", "bedtime", "통잠", "침실", "베개", "pillow", "밤", "잠"), "kfk_bedtime_930_cozy_lamp"),
    ("KFK", ("jump", "운동", "신발", "줄넘기", "공원", "햇빛"), "kfk_morning_jump_rope_park"),
    ("KFK", ("breakfast", "식탁", "두부", "아침", "단백질", "우유"), "kfk_balanced_breakfast_table"),
    ("KFK", ("bone", "뼈나이", "벽", "뒤꿈치", "wall", "heel", "예상키", "역전"), "kfk_sunlit_birch_study_corner"),
    ("KFG", ("bedtime", "sleep", "melatonin", "screen", "lights"), "kfg_calm_bedtime_reading_nook"),
    ("KFG", ("lunch", "protein", "desk", "posture", "milk"), "kfg_wholesome_protein_lunchbox"),
    ("KFG", ("play", "basketball", "outdoor", "sport", "jump"), "kfg_outdoor_backyard_active_play"),
    ("KFG", ("height", "bone", "cdc", "average", "predict", "puberty", "inch", "shorter"), "kfg_family_growth_ruler_sunlight"),
    ("TOM", ("sweep", "cash", "treasury", "sgov", "yield", "buffer", "idle"), "tom_serene_coastal_horizon_dawn"),
    ("TOM", ("56", "53", "17", "recover", "crash", "drawdown", "401", "rmd", "smh", "fg"), "tom_calm_architecture_golden_light"),
    ("GBA", ("配当", "yield", "利回り", "元本", "取り崩し", "nisa", "新nisa"), "gba_kyoto_quiet_cedar_garden_dawn"),
    ("GBA", ("円高", "暴落", "半導体", "50代", "60代", "国債"), "gba_tokyo_calm_skyline_golden_hour"),
    ("HERO", ("고향역", "정거장", "엄마", "어머니", "재봉틀", "부엌"), "hero_mother_warm_kitchen_steam"),
    ("HERO", ("항구", "아버", "등불", "가을"), "hero_hometown_autumn_persimmon"),
    ("HERO", ("백운호", "연가", "무대", "라디오", "트로트"), "hero_stage_spotlight_baritone"),
)


def _infer_canonical_flow_theme(div_u: str, hint_text: str) -> str:
    """Deterministic fallback mapper from clip/topic/title hints to canonical Flow THEME_LIBRARY tag (HARNESS-04)."""
    low = (hint_text or "").lower()
    if not div_u:
        return ""
    for d, kws, tag in _TOPIC_KEYWORD_TO_FLOW_THEME:
        if d == div_u and any(k in low for k in kws):
            return tag
    return _CANONICAL_DIV_DEFAULT_THEME.get(div_u, "")


def _load_vault_clip_theme_lookup(hq_root: Path = HQ_ROOT) -> Dict[str, Tuple[str, str]]:
    """clip_id -> (theme_tag, wave_id) lookup from flow_wave_queue(s) & flow_vault_manifest.json (HARNESS-04)."""
    out: Dict[str, Tuple[str, str]] = {}
    # 1. Primary wave queues (`data/flow_wave_queue.json`, `data/flow_wave2_queue.json`) always hold exact theme_tag
    for qp in (
        hq_root / "data" / "flow_wave_queue.json",
        hq_root / "data" / "flow_wave2_queue.json",
    ):
        qdata = _safe_read_json(qp, {})
        if not isinstance(qdata, dict):
            continue
        q_wid = f"wave_{qdata.get('wave_id')}" if qdata.get("wave_id") else ""
        for j in (qdata.get("jobs") or []):
            if not isinstance(j, dict):
                continue
            jid = str(j.get("job_id") or "").strip()
            ttag = str(j.get("theme_tag") or "").strip()
            wid = f"wave_{j.get('wave_id')}" if j.get("wave_id") else q_wid
            if jid and ttag:
                out[jid] = (ttag, wid)

    # 2. Local manifests (explicit theme_tag first, then deterministic canonical fallback for legacy clips)
    for p in (
        hq_root / "data" / "flow_vault_manifest.json",
        hq_root / "1사업부" / "data" / "flow_vault_manifest.json",
    ):
        man = _safe_read_json(p, {})
        if not isinstance(man, dict):
            continue
        man_wave = str(man.get("wave_id") or "").strip()
        clips = man.get("clips") if isinstance(man.get("clips"), list) else []
        if not clips and isinstance(man.get("divisions"), dict):
            for d_obj in man["divisions"].values():
                if isinstance(d_obj, dict) and isinstance(d_obj.get("clips"), list):
                    clips.extend(d_obj["clips"])
        for c in clips:
            if not isinstance(c, dict):
                continue
            cid = str(c.get("clip_id") or "").strip()
            ttag = str(c.get("theme_tag") or c.get("theme") or "").strip()
            wid = str(c.get("wave_id") or man_wave or ("wave_1" if cid.startswith("W1_") else "")).strip()
            if cid and not ttag:
                div_u = str(c.get("division") or c.get("div") or cid.split("_")[0]).upper()
                hint = f"{cid} {c.get('matrix_id') or ''} {c.get('hook_type') or ''}"
                ttag = _infer_canonical_flow_theme(div_u, hint)
            if cid and (ttag or wid) and cid not in out:
                out[cid] = (ttag, wid)
    return out


def compute_flow_vault_theme_scores(
    uploads: List[Dict[str, Any]],
    all_items: List[Dict[str, Any]],
    now_utc: dt.datetime,
    updated_at_kst: str,
    clip_theme_lookup: Optional[Dict[str, Tuple[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Component 3 (Flow 24,990 Credit Vault Closed-Loop Attribution):
    Matches `promo_history.json` episodes carrying `vault_clip_ids` / `vault_theme_tags`
    with live YouTube, Instagram, and D1 `/go/` metrics to score each `<theme_tag>` over 48h/7d.

    Verdict & Weight Rules:
      - Requires 48h+ matured episodes (`age_hours >= 48.0`); immature (< 48h) -> `OBSERVING` (`weight: 1.0`).
      - `DEMOTED_035X` (`weight: 0.35`, excluded from next wave):
        >= 3 consecutive most-recent 48h+ matured episodes ALL have `views < 0.5 * channel_median_14d`
        (when `channel_median_14d >= 10.0`).
      - `PROMOTED_CHAMPION` (`weight: 2.0`):
        48h+ matured `median_ratio >= 1.5` (`avg_views >= 15`) OR
        Anti-Goodhart composite (`0.40 views + 0.25 engagement + 0.35 /go/`) `>= 1.5`
        (with `go_clicks >= 2` or `engagement >= 3`).
      - Otherwise -> `OBSERVING` (`weight: 1.0`).
    """
    lookup = clip_theme_lookup or {}
    yt_by_id: Dict[str, Dict[str, Any]] = {}
    ig_by_id: Dict[str, Dict[str, Any]] = {}
    div_yt_medians: Dict[str, float] = {}
    for it in all_items:
        plat = str(it.get("platform") or "").lower()
        pid = str(it.get("post_id") or "").strip()
        div_c = str(it.get("div_code") or "").upper()
        if plat == "youtube" and pid:
            yt_by_id[pid] = it
            med = float(it.get("channel_median_14d", 0.0) or 0.0)
            if med > 0 and div_c:
                div_yt_medians[div_c] = med
        elif plat == "instagram" and pid:
            ig_by_id[pid] = it

    # Group matched episodes by theme_tag
    theme_buckets: Dict[str, Dict[str, Any]] = {}
    for u in uploads:
        if not isinstance(u, dict):
            continue
        raw_cids = u.get("vault_clip_ids") if isinstance(u.get("vault_clip_ids"), list) else []
        clip_ids: List[str] = [str(c).strip() for c in raw_cids if str(c or "").strip()]
        for legacy_k in ("flow_clip_id", "flow_character_clip_id"):
            lv = str(u.get(legacy_k) or "").strip()
            if lv and lv not in clip_ids:
                clip_ids.append(lv)

        raw_tags = u.get("vault_theme_tags") if isinstance(u.get("vault_theme_tags"), list) else []
        theme_tags: List[str] = [str(t).strip() for t in raw_tags if str(t or "").strip()]
        wave_id = str(u.get("vault_wave_id") or "").strip()

        # Enrich theme_tags / wave_id from manifest/queue lookup when clip_ids exist
        for cid in clip_ids:
            if cid in lookup:
                lt, lw = lookup[cid]
                if lt and lt not in theme_tags:
                    theme_tags.append(lt)
                if lw and not wave_id:
                    wave_id = lw

        # HARNESS-04 fallback: when an upload carried vault_clip_ids or topic_id without explicit vault_theme_tags,
        # map deterministically onto canonical Flow THEME_LIBRARY tag so theme_scores never stalls at 0!
        if not theme_tags and (clip_ids or u.get("topic_id")):
            div_hint = str(u.get("div") or u.get("division") or "").upper()
            hint_str = f"{u.get('topic_id') or ''} {u.get('title') or ''} {' '.join(clip_ids)}"
            inferred = _infer_canonical_flow_theme(div_hint, hint_str)
            if inferred:
                theme_tags.append(inferred)

        if not theme_tags:
            continue

        yt_id = str(u.get("yt_video_id") or "").strip()
        ig_id = str(u.get("ig_media_id") or "").strip()
        yt_row = yt_by_id.get(yt_id) if yt_id else None
        ig_row = ig_by_id.get(ig_id) if ig_id else None
        if yt_row is None and ig_row is None:
            continue

        div_u = str(
            u.get("div")
            or u.get("division")
            or (yt_row or ig_row or {}).get("div_code")
            or ""
        ).upper()

        views = int((yt_row or {}).get("views", 0) or 0) + int((ig_row or {}).get("views", 0) or 0)
        engagement = (
            int((yt_row or {}).get("likes", 0) or 0)
            + int((yt_row or {}).get("comments", 0) or 0)
            + int((ig_row or {}).get("likes", 0) or 0)
            + int((ig_row or {}).get("comments", 0) or 0)
            + int((ig_row or {}).get("saves", 0) or 0)
            + int((ig_row or {}).get("shares", 0) or 0)
        )
        go_clicks = int((yt_row or {}).get("go_clicks", 0) or 0) + int((ig_row or {}).get("go_clicks", 0) or 0)

        ch_med = float((yt_row or {}).get("channel_median_14d", 0.0) or 0.0)
        if ch_med <= 0.0:
            ch_med = float((ig_row or {}).get("channel_median_14d", 0.0) or div_yt_medians.get(div_u, 0.0) or 0.0)

        pub_at = str((yt_row or {}).get("published_at") or (ig_row or {}).get("published_at") or "")
        if yt_row is not None and "age_hours" in yt_row:
            age_h = float(yt_row["age_hours"])
        elif ig_row is not None and "age_hours" in ig_row:
            age_h = float(ig_row["age_hours"])
        elif pub_at:
            age_h, _ = compute_age_hours_and_bucket(pub_at, now_utc)
        else:
            d_str = str(u.get("date") or "").strip()
            age_h, _ = compute_age_hours_and_bucket(f"{d_str}T00:00:00Z" if d_str else "", now_utc)

        ep_rec = {
            "division": div_u,
            "published_at": pub_at or str(u.get("date") or ""),
            "age_hours": round(age_h, 2),
            "matured_48h": age_h >= 48.0,
            "within_7d": age_h <= 168.0,
            "views": views,
            "engagement": engagement,
            "go_clicks": go_clicks,
            "channel_median": ch_med,
            "ratio": (views / ch_med) if ch_med > 0.0 else 0.0,
            "clip_ids": clip_ids,
            "wave_id": wave_id,
        }

        for ttag in theme_tags:
            b = theme_buckets.setdefault(ttag, {"division": div_u, "episodes": [], "clip_ids": [], "wave_ids": []})
            if div_u and not b["division"]:
                b["division"] = div_u
            b["episodes"].append(ep_rec)
            for cid in clip_ids:
                if cid not in b["clip_ids"]:
                    b["clip_ids"].append(cid)
            if wave_id and wave_id not in b["wave_ids"]:
                b["wave_ids"].append(wave_id)

    themes_out: Dict[str, Dict[str, Any]] = {}
    for ttag in sorted(theme_buckets.keys()):
        b = theme_buckets[ttag]
        eps: List[Dict[str, Any]] = b["episodes"]
        eps.sort(key=lambda x: str(x.get("published_at") or ""), reverse=True)
        matured = [e for e in eps if e["matured_48h"]]
        eval_pool = matured if matured else eps

        avg_views = round(sum(e["views"] for e in eval_pool) / max(1, len(eval_pool)), 2)
        ratios = [e["ratio"] for e in eval_pool if e["channel_median"] > 0.0]
        median_ratio = round(sum(ratios) / len(ratios), 3) if ratios else 0.0
        tot_go = sum(e["go_clicks"] for e in eps)
        tot_eng = sum(e["engagement"] for e in eps)
        tot_views_eval = sum(e["views"] for e in eval_pool)
        eng_rate = (sum(e["engagement"] for e in eval_pool) / max(1, tot_views_eval)) if tot_views_eval > 0 else 0.0

        # Anti-Goodhart 40/25/35 Composite Score (`0.40 views + 0.25 engagement + 0.35 /go/`)
        views_norm = min(3.0, median_ratio)
        eng_norm = min(3.0, eng_rate / 0.03)
        go_per_ep = sum(e["go_clicks"] for e in eval_pool) / max(1, len(eval_pool))
        go_norm = min(3.0, go_per_ep / 1.0)
        composite = round(0.40 * views_norm + 0.25 * eng_norm + 0.35 * go_norm, 3)

        verdict = "OBSERVING"
        weight = 1.0
        vanity_ctr_penalized = False
        vanity_ctr_mult = 1.0
        if matured:
            if len(matured) >= 3 and all(
                e["channel_median"] >= 10.0 and e["views"] < (0.5 * e["channel_median"]) for e in matured[:3]
            ):
                verdict = "DEMOTED_035X"
                weight = 0.35
            elif len(matured) >= 3 and (
                (median_ratio >= 1.5 and avg_views >= 15.0)
                or (composite >= 1.5 and (tot_go >= 2 or tot_eng >= 3))
            ):
                verdict = "PROMOTED_CHAMPION"
                weight = 2.0

            # HARNESS-04 (PSC-20261209-02): Vanity CTR 0.5x auto-demotion when views>=200 & /go/==0
            if b["division"] in ("KFK", "KFG", "TOM", "GBA") and avg_views >= 200.0 and tot_go == 0:
                vanity_ctr_penalized = True
                vanity_ctr_mult = 0.5
                composite = round(composite * 0.5, 3)
                weight = round(max(0.35, weight * 0.5), 2)
                if verdict == "PROMOTED_CHAMPION":
                    verdict = "VANITY_CTR_05X"

        themes_out[ttag] = {
            "division": b["division"],
            "episodes": len(eps),
            "matured_48h_episodes": len(matured),
            "avg_views": avg_views,
            "median_ratio": median_ratio,
            "go_clicks": tot_go,
            "engagement_total": tot_eng,
            "composite_score": composite,
            "verdict": verdict,
            "weight": weight,
            "vanity_ctr_penalized": vanity_ctr_penalized,
            "vanity_ctr_mult": vanity_ctr_mult,
            "clip_ids": b["clip_ids"],
            "wave_ids": b["wave_ids"],
        }

    return {
        "schema_version": "flow-vault-theme-scores-v1",
        "updated_at_kst": updated_at_kst,
        "scoring_formula": "0.40*views_ratio + 0.25*engagement_norm + 0.35*go_clicks_norm (48h+ matured)",
        "themes": themes_out,
    }


def _write_flow_vault_theme_scores(hq_root: Path, div1_root: Path, payload: Dict[str, Any]) -> None:
    targets = [hq_root / "data" / "flow_vault_theme_scores.json"]
    if div1_root.exists() and div1_root != hq_root:
        targets.append(div1_root / "data" / "flow_vault_theme_scores.json")
    for tp in targets:
        try:
            _atomic_write_json(tp, payload)
        except Exception:
            pass


def _sync_verdicts_to_playbook(
    hq_root: Path,
    div1_root: Path,
    promoted: List[Dict[str, Any]],
    demoted: List[Dict[str, Any]],
    horizontal_queue: List[Dict[str, Any]],
    checked_at_kst: str,
) -> None:
    paths = [hq_root / "data" / "promo_viral_playbook.json"]
    if div1_root.exists() and div1_root != hq_root:
        paths.append(div1_root / "data" / "promo_viral_playbook.json")
    for p in paths:
        if not p.exists():
            continue
        pb = _safe_read_json(p, {})
        if not isinstance(pb, dict):
            continue
        pb["promoted_champions"] = promoted
        pb["demoted_tags"] = demoted
        pb["horizontal_rollout_queue"] = horizontal_queue
        pb["verdicts_updated_at_kst"] = checked_at_kst
        try:
            _atomic_write_json(p, pb)
        except Exception:
            pass


DOMESTIC_KO_DIVS: Tuple[str, ...] = ("HERO", "KFK")
DOMESTIC_EXTRA_GO_SLUGS: Tuple[Tuple[str, str, str, str], ...] = (
    ("clip", "naver_clip", "naver-clip", "domestic_go_clip"),
    ("blog", "other", "naver-blog", "domestic_go_blog"),
    ("kakao", "other", "kakao-share", "domestic_go_kakao"),
)


def collect_domestic_go_slug_metrics(
    go_clicks_by_div_slug: Dict[Tuple[str, str], int],
    now_utc: dt.datetime,
    existing_items: Optional[List[Dict[str, Any]]] = None,
    offline: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Standing Directive #49 (STEP 1 Domestic 4/5 Attribution Parity):
    Ensures domestic HERO (4사업부) & KFK (5사업부) `/go/yt`, `/go/ig`, `/go/clip`,
    `/go/blog`, `/go/kakao` slugs are separated and ingested into Cloudflare D1
    `promo_post_metrics` with ZERO dropped clicks and ZERO double-counting,
    using ONLY existing Worker ALLOWED_PLATFORMS (`youtube`, `instagram`, `naver_clip`, `other`).
    Note: KFK manual Naver blog/clip publishing remains FROZEN; this tracks organic/existing clicks only.
    """
    items: List[Dict[str, Any]] = []
    status_by_div: Dict[str, Any] = {}
    if offline:
        return items, {d: {"status": "offline_skipped"} for d in DOMESTIC_KO_DIVS}

    now_iso = now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    existing = existing_items or []

    # Track YT/IG clicks already attached to existing video/reel rows per domestic div so we NEVER double-count
    attributed_yt_by_div: Dict[str, int] = {d: 0 for d in DOMESTIC_KO_DIVS}
    attributed_ig_by_div: Dict[str, int] = {d: 0 for d in DOMESTIC_KO_DIVS}
    for row in existing:
        dc = str(row.get("div_code") or "").upper()
        if dc not in DOMESTIC_KO_DIVS:
            continue
        pl = str(row.get("platform") or "").lower()
        clk = int(row.get("go_clicks", 0) or 0)
        if pl == "youtube":
            attributed_yt_by_div[dc] += clk
        elif pl == "instagram":
            attributed_ig_by_div[dc] += clk

    for div in DOMESTIC_KO_DIVS:
        yt_total = sum(
            int(v or 0)
            for (d_c, sl), v in go_clicks_by_div_slug.items()
            if d_c == div and (sl == "yt" or sl.startswith("yt-"))
        )
        ig_total = sum(
            int(v or 0)
            for (d_c, sl), v in go_clicks_by_div_slug.items()
            if d_c == div and (sl == "ig" or sl.startswith("ig-"))
        )
        clip_total = sum(
            int(v or 0)
            for (d_c, sl), v in go_clicks_by_div_slug.items()
            if d_c == div and (sl == "clip" or sl.startswith("clip-"))
        )
        blog_total = sum(
            int(v or 0)
            for (d_c, sl), v in go_clicks_by_div_slug.items()
            if d_c == div and (sl == "blog" or sl.startswith("blog-"))
        )
        kakao_total = sum(
            int(v or 0)
            for (d_c, sl), v in go_clicks_by_div_slug.items()
            if d_c == div and (sl == "kakao" or sl.startswith("kakao-"))
        )

        # Always emit separated `/go/clip`, `/go/blog`, `/go/kakao` attribution rows for D1 `promo_post_metrics`
        slug_totals = {"clip": clip_total, "blog": blog_total, "kakao": kakao_total}
        for slug_key, plat_name, fmt_tag, exp_tag in DOMESTIC_EXTRA_GO_SLUGS:
            items.append(
                {
                    "div_code": div,
                    "platform": plat_name,
                    "post_id": f"go_{slug_key}_{div.lower()}",
                    "title": f"{div} Domestic /go/{slug_key} 14d Attribution",
                    "format_tag": fmt_tag,
                    "slot_role": "champion",
                    "experiment_tag": exp_tag,
                    "published_at": now_iso,
                    "age_hours": 0.0,
                    "age_bucket": "14d",
                    "views": 0,
                    "views_delta": 0,
                    "likes": 0,
                    "comments": 0,
                    "saves": 0,
                    "shares": 0,
                    "reach": 0,
                    "engaged_views": None,
                    "avg_view_pct": None,
                    "go_slug": f"/go/{slug_key}",
                    "go_clicks": slug_totals[slug_key],
                    "channel_median_14d": 0.0,
                    "status_verdict": "OBSERVING",
                }
            )

        # Capture any unattributed `/go/yt*` or `/go/ig*` clicks (e.g., `/go/yt-radio`, `/go/yt-card`, `/go/yt-sample`, or empty IG feed)
        yt_rem = max(0, yt_total - attributed_yt_by_div[div])
        if yt_rem > 0:
            items.append(
                {
                    "div_code": div,
                    "platform": "youtube",
                    "post_id": f"go_yt_unmatched_{div.lower()}",
                    "title": f"{div} Domestic /go/yt* Unmatched Slug Remainder",
                    "format_tag": "yt-go-remainder",
                    "slot_role": "champion",
                    "experiment_tag": "domestic_go_yt",
                    "published_at": now_iso,
                    "age_hours": 0.0,
                    "age_bucket": "14d",
                    "views": 0,
                    "views_delta": 0,
                    "likes": 0,
                    "comments": 0,
                    "saves": 0,
                    "shares": 0,
                    "reach": 0,
                    "engaged_views": None,
                    "avg_view_pct": None,
                    "go_slug": "/go/yt",
                    "go_clicks": yt_rem,
                    "channel_median_14d": 0.0,
                    "status_verdict": "OBSERVING",
                }
            )
        ig_rem = max(0, ig_total - attributed_ig_by_div[div])
        if ig_rem > 0:
            items.append(
                {
                    "div_code": div,
                    "platform": "instagram",
                    "post_id": f"go_ig_unmatched_{div.lower()}",
                    "title": f"{div} Domestic /go/ig* Unmatched Slug Remainder",
                    "format_tag": "ig-go-remainder",
                    "slot_role": "champion",
                    "experiment_tag": "domestic_go_ig",
                    "published_at": now_iso,
                    "age_hours": 0.0,
                    "age_bucket": "14d",
                    "views": 0,
                    "views_delta": 0,
                    "likes": 0,
                    "comments": 0,
                    "saves": 0,
                    "shares": 0,
                    "reach": 0,
                    "engaged_views": None,
                    "avg_view_pct": None,
                    "go_slug": "/go/ig",
                    "go_clicks": ig_rem,
                    "channel_median_14d": 0.0,
                    "status_verdict": "OBSERVING",
                }
            )

        status_by_div[div] = {
            "status": "ok",
            "go_yt_clicks_14d": yt_total,
            "go_ig_clicks_14d": ig_total,
            "go_clip_clicks_14d": clip_total,
            "go_blog_clicks_14d": blog_total,
            "go_kakao_clicks_14d": kakao_total,
            "kfk_manual_naver_publish_frozen": True if div == "KFK" else False,
        }

    return items, status_by_div


def _aggregate_go_clicks_by_channel(go_clicks_map: Dict[Tuple[str, str], int]) -> Dict[str, int]:
    out = {
        "yt": 0,
        "ig": 0,
        "bsky": 0,
        "bsky_card": 0,
        "bsky_reply": 0,
        "x": 0,
        "pin": 0,
        "clip": 0,
        "blog": 0,
        "kakao": 0,
    }
    for (_, sl), cnt in go_clicks_map.items():
        v = int(cnt or 0)
        if sl == "yt" or sl.startswith("yt-"):
            out["yt"] += v
        elif sl == "ig" or sl.startswith("ig-"):
            out["ig"] += v
        elif sl == "bsky-card":
            out["bsky_card"] += v
            out["bsky"] += v
        elif sl == "bsky-reply":
            out["bsky_reply"] += v
            out["bsky"] += v
        elif sl == "bsky" or sl.startswith("bsky-"):
            out["bsky"] += v
        elif sl == "x" or sl.startswith("x-"):
            out["x"] += v
        elif sl == "pin" or sl.startswith("pin-"):
            out["pin"] += v
        elif sl == "clip" or sl.startswith("clip-"):
            out["clip"] += v
        elif sl == "blog" or sl.startswith("blog-"):
            out["blog"] += v
        elif sl == "kakao" or sl.startswith("kakao-"):
            out["kakao"] += v
    return out


def run_multichannel_metrics_tracker(
    hq_root: Path = HQ_ROOT,
    div1_root: Path = DIV1_ROOT,
    offline: bool = False,
    dry_run: bool = False,
    force_x_read: bool = False,
    now: Optional[dt.datetime] = None,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Dict[str, Any]:
    now_kst = (now or dt.datetime.now(KST)).astimezone(KST)
    now_utc = now_kst.astimezone(UTC)
    checked_at_iso = now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    checked_at_kst = now_kst.strftime("%Y-%m-%d %H:%M:%S KST")

    env_map = _load_env_map(hq_root)
    promo_hist_map = _load_promo_history_map(hq_root)

    # Load prior local snapshot to compute real views_delta cleanly
    local_out_path = hq_root / "data" / "promo_post_metrics.json"
    prev_snapshot = _safe_read_json(local_out_path, {})
    prev_views_map: Dict[Tuple[str, str, str], int] = {}
    for prev_it in prev_snapshot.get("items") or []:
        if isinstance(prev_it, dict) and prev_it.get("post_id"):
            prev_views_map[(str(prev_it.get("div_code") or ""), str(prev_it.get("platform") or ""), str(prev_it["post_id"]))] = int(
                prev_it.get("views", 0) or 0
            )

    go_clicks_map, go_raw = fetch_d1_go_clicks_map(env_map, offline=offline, urlopen_fn=urlopen_fn)
    go_clicks_by_ch = _aggregate_go_clicks_by_channel(go_clicks_map)

    yt_items, yt_status = collect_youtube_post_metrics(
        env_map, promo_hist_map, prev_views_map, go_clicks_map, now_utc, offline=offline, urlopen_fn=urlopen_fn
    )
    ig_items, ig_status = collect_instagram_graph_metrics(
        hq_root, env_map, prev_views_map, go_clicks_map, now_utc, offline=offline, urlopen_fn=urlopen_fn
    )
    bsky_items, bsky_status = collect_bluesky_public_metrics(
        hq_root, env_map, go_clicks_map, now_utc, offline=offline, urlopen_fn=urlopen_fn
    )
    x_items, x_status = collect_x_metrics_guarded(
        hq_root,
        env_map,
        prev_views_map,
        go_clicks_map,
        now_kst,
        now_utc,
        offline=offline,
        force_x_read=force_x_read,
        urlopen_fn=urlopen_fn,
    )
    pin_items, pin_status = collect_pinterest_rss_metrics(
        go_clicks_map, now_utc, offline=offline, urlopen_fn=urlopen_fn
    )
    dom_items, dom_status = collect_domestic_go_slug_metrics(
        go_clicks_map,
        now_utc,
        existing_items=(yt_items + ig_items),
        offline=offline,
    )

    all_items = yt_items + ig_items + bsky_items + x_items + pin_items + dom_items
    promoted, demoted, horizontal_queue = apply_48h_promotion_and_demotion_rules(all_items)

    # Component 3: 48h/7d Flow Vault Theme Attribution (`vault_clip_ids` -> `data/flow_vault_theme_scores.json`)
    promo_uploads = _load_promo_history_uploads(hq_root)
    clip_theme_lookup = _load_vault_clip_theme_lookup(hq_root)
    vault_theme_scores = compute_flow_vault_theme_scores(
        promo_uploads,
        all_items,
        now_utc=now_utc,
        updated_at_kst=checked_at_kst,
        clip_theme_lookup=clip_theme_lookup,
    )

    d1_ingest_res = (
        {"ok": False, "skipped": "dry_run"}
        if dry_run
        else ingest_metrics_to_d1(all_items, checked_at_iso, env_map, is_test=False, offline=offline, urlopen_fn=urlopen_fn)
    )

    bsky_card_rows = [r for r in bsky_items if r.get("format_tag") == "bsky-card"]
    bsky_reply_rows = [r for r in bsky_items if r.get("format_tag") == "bsky-reply"]
    bsky_legacy_rows = [r for r in bsky_items if r.get("format_tag") not in ("bsky-card", "bsky-reply")]

    x_live_posts = [r for r in x_items if not str(r.get("post_id") or "").startswith("x_go_summary_")]
    pin_rss_total = sum(int((v or {}).get("rss_items", 0) or 0) for v in pin_status.values() if isinstance(v, dict))

    summary_by_platform = {
        "youtube": {
            "posts": len(yt_items),
            "views": sum(r["views"] for r in yt_items),
            "views_delta": sum(r["views_delta"] for r in yt_items),
            "likes": sum(r["likes"] for r in yt_items),
            "comments": sum(r["comments"] for r in yt_items),
            "go_clicks_14d": go_clicks_by_ch["yt"],
        },
        "instagram": {
            "posts": len(ig_items),
            "views": sum(r["views"] for r in ig_items),
            "views_delta": sum(r["views_delta"] for r in ig_items),
            "reach": sum(r["reach"] for r in ig_items),
            "saves": sum(r["saves"] for r in ig_items),
            "shares": sum(r["shares"] for r in ig_items),
            "go_clicks_14d": go_clicks_by_ch["ig"],
        },
        "bluesky": {
            "posts": len(bsky_items),
            "likes": sum(r["likes"] for r in bsky_items),
            "shares": sum(r["shares"] for r in bsky_items),
            "comments": sum(r["comments"] for r in bsky_items),
            "go_clicks_14d": go_clicks_by_ch["bsky"],
            "ab_tracks": {
                "card": {
                    "posts": len(bsky_card_rows),
                    "likes": sum(r["likes"] for r in bsky_card_rows),
                    "shares": sum(r["shares"] for r in bsky_card_rows),
                    "comments": sum(r["comments"] for r in bsky_card_rows),
                    "go_clicks_14d": go_clicks_by_ch["bsky_card"],
                },
                "reply": {
                    "posts": len(bsky_reply_rows),
                    "likes": sum(r["likes"] for r in bsky_reply_rows),
                    "shares": sum(r["shares"] for r in bsky_reply_rows),
                    "comments": sum(r["comments"] for r in bsky_reply_rows),
                    "go_clicks_14d": go_clicks_by_ch["bsky_reply"],
                },
                "legacy": {
                    "posts": len(bsky_legacy_rows),
                    "likes": sum(r["likes"] for r in bsky_legacy_rows),
                    "shares": sum(r["shares"] for r in bsky_legacy_rows),
                    "comments": sum(r["comments"] for r in bsky_legacy_rows),
                    "go_clicks_14d": max(0, go_clicks_by_ch["bsky"] - go_clicks_by_ch["bsky_card"] - go_clicks_by_ch["bsky_reply"]),
                },
            },
        },
        "x": {
            "posts": len(x_live_posts),
            "views": sum(r["views"] for r in x_live_posts),
            "views_delta": sum(r["views_delta"] for r in x_live_posts),
            "likes": sum(r["likes"] for r in x_live_posts),
            "shares": sum(r["shares"] for r in x_live_posts),
            "saves": sum(r["saves"] for r in x_live_posts),
            "go_clicks_14d": go_clicks_by_ch["x"],
            "paid_read_enabled": is_x_paid_read_enabled(env_map),
            "max_tweets_cap": get_x_read_max_tweets(env_map),
            "read_window_active": is_x_morning_batch_window(now_kst, force_x_read=force_x_read),
        },
        "pinterest": {
            "posts": len(pin_items),
            "rss_items": pin_rss_total,
            "go_clicks_14d": go_clicks_by_ch["pin"],
        },
        "domestic_go_slugs": {
            "posts": len(dom_items),
            "go_clip_clicks_14d": go_clicks_by_ch["clip"],
            "go_blog_clicks_14d": go_clicks_by_ch["blog"],
            "go_kakao_clicks_14d": go_clicks_by_ch["kakao"],
            "by_div": dom_status,
        },
    }

    report: Dict[str, Any] = {
        "schema_version": "promo-post-metrics-v2",
        "checked_at_utc": checked_at_iso,
        "checked_at_kst": checked_at_kst,
        "offline_mode": bool(offline),
        "total_items": len(all_items),
        "summary_by_platform": summary_by_platform,
        "go_clicks_14d_by_channel": go_clicks_by_ch,
        "slot_verdicts": {
            "champions": sum(1 for it in all_items if it.get("slot_role") == "champion"),
            "challengers": sum(1 for it in all_items if it.get("slot_role") == "challenger"),
            "promoted_to_champion": len(promoted),
            "demoted_035x": len(demoted),
        },
        "channel_status": {
            "youtube": yt_status,
            "instagram": ig_status,
            "bluesky": bsky_status,
            "x": x_status,
            "pinterest": pin_status,
            "domestic_go_slugs": dom_status,
        },
        "go_clicks_14d_summary": go_raw.get("by_division") or [],
        "promoted_champions": promoted,
        "demoted_tags": demoted,
        "horizontal_rollout_queue": horizontal_queue,
        "flow_vault_theme_scores_summary": {
            "themes_count": len(vault_theme_scores.get("themes") or {}),
            "promoted": [k for k, v in (vault_theme_scores.get("themes") or {}).items() if v.get("verdict") == "PROMOTED_CHAMPION"],
            "demoted": [k for k, v in (vault_theme_scores.get("themes") or {}).items() if v.get("verdict") == "DEMOTED_035X"],
        },
        "d1_ingest": d1_ingest_res,
        "items": [{k: v for k, v in it.items() if k != "age_hours"} for it in all_items],
    }
    # Standing Directive #64: Preserve external_voc_alerts written by daily_promo_crawler.py (06:30 KST)
    if isinstance(prev_snapshot.get("external_voc_alerts"), dict):
        report["external_voc_alerts"] = prev_snapshot["external_voc_alerts"]

    if not dry_run:
        _atomic_write_json(local_out_path, report)
        if div1_root.exists() and div1_root != hq_root:
            try:
                _atomic_write_json(div1_root / "data" / "promo_post_metrics.json", report)
            except Exception:
                pass
        _write_flow_vault_theme_scores(hq_root, div1_root, vault_theme_scores)
        _sync_verdicts_to_playbook(hq_root, div1_root, promoted, demoted, horizontal_queue, checked_at_kst)

    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Dream Company 2x/Day 5-Channel Post Metrics Tracker ($0 + X 07:00 Guard)")
    parser.add_argument("--offline", action="store_true", help="Skip external APIs")
    parser.add_argument("--dry-run", action="store_true", help="Collect metrics without writing JSON or ingesting D1")
    parser.add_argument("--force-x-read", action="store_true", help="Override 07:00 KST window guard to allow 1 batched X API read")
    parser.add_argument("--json", action="store_true", help="Output compact JSON summary")
    args = parser.parse_args(argv)

    rep = run_multichannel_metrics_tracker(offline=args.offline, dry_run=args.dry_run, force_x_read=args.force_x_read)
    if args.json:
        compact = {k: v for k, v in rep.items() if k != "items"}
        print(json.dumps(compact, ensure_ascii=False, indent=2))
    else:
        sp = rep["summary_by_platform"]
        sv = rep["slot_verdicts"]
        bs_ab = (sp["bluesky"].get("ab_tracks") or {})
        c_tr = bs_ab.get("card") or {}
        r_tr = bs_ab.get("reply") or {}
        print(f"=== Dream Company 5-Channel Metrics Tracker ({rep['checked_at_kst']}) ===")
        print(
            f"YT: {sp['youtube']['posts']} posts · {sp['youtube']['views']:,} views (+{sp['youtube']['views_delta']:,}) | "
            f"IG: {sp['instagram']['posts']} posts · {sp['instagram']['views']:,} views (saves={sp['instagram']['saves']}) | "
            f"BSKY: Card {c_tr.get('posts', 0)}/{c_tr.get('go_clicks_14d', 0)}clk vs Reply {r_tr.get('posts', 0)}/{r_tr.get('go_clicks_14d', 0)}clk | "
            f"X: {sp['x']['posts']} tweets · /go/x={sp['x']['go_clicks_14d']} | "
            f"PIN: RSS {sp['pinterest']['rss_items']} items · /go/pin={sp['pinterest']['go_clicks_14d']}"
        )
        print(
            f"Slots: Champions={sv['champions']} | Challengers={sv['challengers']} | "
            f"PROMOTED={sv['promoted_to_champion']} | DEMOTED_035X={sv['demoted_035x']} | D1_INGEST={rep['d1_ingest']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
