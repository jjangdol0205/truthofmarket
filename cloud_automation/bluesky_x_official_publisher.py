#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/bluesky_x_official_publisher.py
================================================================================
Dream Company — Multichannel Expansion Publisher (`$0` Bsky + `$0.015` No-Link X)
Strictly Global EN/JA 3 Divisions ONLY (`TOM`, `KFG`, `GBA`; Korean `HERO`/`KFK` blocked):

1. Bluesky Official AT Protocol — 2x/Day/Div (42/wk) Card vs Reply 50:50 A/B:
   - Zero `https://` URL strings inside post body text (`220~250` chars numeric fact +
     1 core keyword + EXACTLY 1 trailing hashtag with exact UTF-8 byte-offset
     `app.bsky.richtext.facet#tag`).
   - Allowed single tags:
       * TOM: `#EconSky` or `#FinSky`
       * KFG: `#Parenting` (`#MedSky` CODE-LEVEL HARD BLOCKED!)
       * GBA: `#新NISA`
   - Renders crisp 1200x675 high-contrast numeric summary PNG (`< 900KB`), uploads via
     `com.atproto.repo.uploadBlob`:
       * Morning `card` track (`/go/bsky-card`): `$type: "app.bsky.embed.external"` on main post.
       * Evening `reply` track (`/go/bsky-reply`): `$type: "app.bsky.embed.images"` (no link!)
         on main post -> 1s later auto self-reply (`reply: {root, parent}`) with
         `$type: "app.bsky.embed.external"` (`https://{domain}/go/bsky-reply`).

2. X (Twitter) API v2 — No-Link `$0.015` Cost & Reach Shield:
   - `XLinkCostBombBlockedError`: Fail-Closed hard block if ANY `https://`, `http://`,
     `www.`, or `/go/` URL appears in tweet or reply text (eliminates `$0.20` 13.3x
     link surcharge + external-link reach throttling).
   - 200~240 char numeric snapshot + clean no-link Bio CTA + 1200x675 high-contrast chart PNG
     (optional media attach when `X_ENABLE_MEDIA_UPLOAD=true`, safe no-link text fallback).
   - Dual Auth: OAuth 1.0a (priority 1) + OAuth 2.0 with encrypted D1 rotation (priority 2,
     live connected on `GBA`!).
================================================================================
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import random
import re
import secrets
import socket
import sys
import time
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Tuple
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from promo_hard_gate import check_promo_hard_gate, pick_rotating_comment_question, scrub_ai_slop  # noqa: E402
from written_promo_engine import (  # noqa: E402
    DECEMBER_SEASONAL_TOPICS,
    DIV_WEB_CONFIG,
    DIVISION_DEEP_DATA,
    MATRIX_PATH,
    is_december_seasonal_window,
    select_article_ab_pair,
)

# Confirmed Intent SSOT: EN/JA 3 Divisions ONLY! Korean HERO/KFK strictly excluded.
ALLOWED_GLOBAL_SOCIAL_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA")
EXCLUDED_KO_DIVS: FrozenSet[str] = frozenset({"HERO", "KFK"})

BLUESKY_PDS_BASE = "https://bsky.social"
BLUESKY_CREATE_SESSION_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.server.createSession"
BLUESKY_UPLOAD_BLOB_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.repo.uploadBlob"
BLUESKY_CREATE_RECORD_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.repo.createRecord"
BLUESKY_UPDATE_HANDLE_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.identity.updateHandle"
BLUESKY_TRANSIENT_HTTP_CODES: FrozenSet[int] = frozenset({502, 503, 504})
BLUESKY_RETRY_BACKOFFS_SEC: Tuple[float, ...] = (4.0, 10.0)
BLUESKY_ORPHAN_RECOVERY_WINDOW_HOURS = 6.0
BLUESKY_SAFE_GRAPHEME_CAP = 295

# Immutable ATProto DIDs & official custom-domain handles (DNS `_atproto.*` TXT verified 2026-12-06)
BLUESKY_IMMUTABLE_DIDS: Dict[str, str] = {
    "TOM": "did:plc:qzzvybbcdhui4dvtafrb4ibe",
    "KFG": "did:plc:myf3zgmkoe4yxdzwi6sathb5",
    "GBA": "did:plc:hzcmv5sidoxqd6tyicfx5tzr",
}
BLUESKY_CUSTOM_DOMAIN_HANDLES: Dict[str, str] = {
    "TOM": "truthofmarket.com",
    "KFG": "kisfitglobal.com",
    "GBA": "getbreakai.com",
}

X_API_V2_TWEETS_URL = "https://api.x.com/2/tweets"
X_OAUTH2_TOKEN_URL = "https://api.x.com/2/oauth2/token"
X_MEDIA_UPLOAD_V1_URL = "https://upload.twitter.com/1.1/media/upload.json"
X_MEDIA_UPLOAD_V2_URL = "https://api.x.com/2/media/upload"
HQ_OAUTH_VAULT_URL = "https://api.truthofmarket.com/api/admin/oauth-tokens"

# Daily Caps: Standing Directive #52 (P1-4): Bluesky 3/div/day (2x Card winner: morning + midday, 1x Reply A/B), X 1/div/day ($0.015 no-link!)
MAX_BSKY_POSTS_PER_DIV_PER_DAY = 3
MAX_X_POSTS_PER_DIV_PER_DAY = 1
MAX_POSTS_PER_DIV_PER_PLATFORM_PER_DAY = 1  # backward-compatible constant for X
COOLDOWN_HOURS_ON_429_403 = 24

BLUESKY_MAX_CHARS = 300
BLUESKY_MAX_BLOB_BYTES = 900 * 1024  # Strictly < 900KB (ATProto hard limit ~1MB)
X_MAX_WEIGHTED_CHARS = 280
X_TCO_URL_WEIGHT = 23

LEDGER_PATH = ROOT / "data" / "social_bsky_x_publish_ledger.json"
SOCIAL_CARD_OUT_DIR = ROOT / "data" / "social_cards"

DIV_SOCIAL_GO_LINKS: Dict[str, Dict[str, str]] = {
    "TOM": {
        "bsky": "https://truthofmarket.com/go/bsky",
        "bsky_card": "https://truthofmarket.com/go/bsky-card",
        "bsky_reply": "https://truthofmarket.com/go/bsky-reply",
        "x": "https://truthofmarket.com/go/x",
    },
    "KFG": {
        "bsky": "https://kisfitglobal.com/go/bsky",
        "bsky_card": "https://kisfitglobal.com/go/bsky-card",
        "bsky_reply": "https://kisfitglobal.com/go/bsky-reply",
        "x": "https://kisfitglobal.com/go/x",
    },
    "GBA": {
        "bsky": "https://getbreakai.com/go/bsky",
        "bsky_card": "https://getbreakai.com/go/bsky-card",
        "bsky_reply": "https://getbreakai.com/go/bsky-reply",
        "x": "https://getbreakai.com/go/x",
    },
}

# Clean non-UTM additive /tools/ links for isolated `card_direct_tools` track (KZN-20261216-01 / PSC-04, 06, 08)
# Preserves `/go/bsky-card` denominator purity and keeps `functions/go/*` 0B frozen!
DIV_SOCIAL_DIRECT_TOOLS_LINKS: Dict[str, str] = {
    "TOM": "https://truthofmarket.com/tools/",
    "KFG": "https://kisfitglobal.com/tools/",
    "GBA": "https://getbreakai.com/jp/tools/",
}

BSKY_DIRECT_TOOLS_TRACKS: FrozenSet[str] = frozenset({"card_direct_tools", "card_direct_tools_midday"})
BSKY_CARD_TRACKS: FrozenSet[str] = frozenset({"card", "card_midday", "card_direct_tools", "card_direct_tools_midday"})
BSKY_REPLY_TRACKS: FrozenSet[str] = frozenset({"reply", "reply_midday"})

# Official single-hashtag policy per division (STRICTLY 1 tag per Bluesky post; #MedSky HARD BLOCKED!)
BSKY_ALLOWED_SINGLE_TAGS: Dict[str, Tuple[str, ...]] = {
    "TOM": ("#EconSky", "#FinSky"),
    "KFG": ("#Parenting",),
    "GBA": ("#新NISA",),
}
BSKY_FORBIDDEN_TAGS_BY_DIV: Dict[str, Tuple[str, ...]] = {
    "KFG": ("#medsky",),
}

# Pure no-link Bio pointer lines for X (zero URLs -> $0.015 minimum cost + zero external-link reach penalty!)
# Standing Directive #47: Hormozi frictionless + Harry Dry Value-Received deliverable CTA
X_NO_LINK_BIO_LINES: Dict[str, str] = {
    "TOM": "Free 60s 2000-2025 crash check + 2p sample PDF (no password) in bio",
    "KFG": "Before a $300 X-ray: Free 30s US CDC check (ft/in) + 2p PDF in bio",
    "GBA": "新NISA×国債比率を25年データで30秒無料確認＋2p見本PDFはプロフィールから",
}

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")
URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
FORBIDDEN_LINK_RE = re.compile(
    r"(?:https?://|www\.|/go/[a-z0-9_-]*|\b[a-z0-9-]+\.(?:com|net|org|io|co\.kr|jp|app|sh)(?:/|\b))",
    re.IGNORECASE,
)
HASHTAG_RE = re.compile(r"#[A-Za-z0-9_\u3040-\u30ff\u4e00-\u9fff]+")


# Permanent Spam-Prevention Lock: Third-party account auto-reply is strictly OFF!
BLUESKY_THIRD_PARTY_AUTO_REPLY_ENABLED = False

# Natural Self-Reply Delay Window (2026-12-07 Chairman Mandate: 30~90s random delay, NEVER 1s bot-spam!)
BLUESKY_SELF_REPLY_DELAY_MIN_SEC = 30.0
BLUESKY_SELF_REPLY_DELAY_MAX_SEC = 90.0
BLUESKY_DUPLICATE_COOLDOWN_DAYS = 14

# Current Law Fact Reference Constants (Generation & Fail-Closed Post-Validation Anchors)
BSKY_CURRENT_LAW_FACTS: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "statute": "SECURE 2.0 Act",
        "rmd_start_age_current": 73,
        "rmd_start_age_2033": 75,
        "forbidden_outdated_rmd_ages": ("70", "70.5", "70½", "72"),
    },
    "GBA": {
        "statute": "新NISA (2024~現行制度)",
        "lifetime_limit_man_yen": 1800,
        "growth_limit_man_yen": 1200,
        "tsumitate_limit_man_yen": 600,
        "annual_limit_man_yen": 360,
    },
}

_TOM_OUTDATED_RMD_RE = re.compile(
    r"(?:(?:rmd|required\s+minimum\s+distribution)[^.\n]{0,80}\b(?:over\s+70|age\s+70(?:\.5|½)?|70\.5|70½|age\s+72)\b|"
    r"\b(?:retirees?\s+over\s+70|over\s+70(?:\.5|½)?|age\s+70(?:\.5|½)?|age\s+72)\b[^.\n]{0,80}(?:rmd|required\s+minimum\s+distribution))",
    re.IGNORECASE,
)
_GBA_OUTDATED_NISA_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("nisa_wrong_lifetime_limit", re.compile(r"生涯(?:非課税)?(?:保有)?(?:投資)?(?:限度)?(?:額|枠|上限)?[^\d\n]{0,6}(?:1,?200|600|800|1,?400)\s*万円")),
    ("nisa_wrong_annual_limit", re.compile(r"年間(?:非課税)?(?:投資)?(?:枠|上限)[^\d\n]{0,6}(?:120|240|400|80)\s*万円(?!\s*[＋+])")),
    ("nisa_wrong_growth_limit", re.compile(r"成長投資枠[^\d\n]{0,8}(?:600|1,?800|400)\s*万円")),
    ("nisa_wrong_tsumitate_limit", re.compile(r"つみたて投資枠[^\d\n]{0,8}(?:400|1,?200|1,?800)\s*万円")),
)


class XLinkCostBombBlockedError(ValueError):
    """Fail-Closed Guard: Blocks any clickable URL in X text to prevent $0.20 (13.3x) cost & reach penalty."""


class BlueskyPolicyBlockedError(ValueError):
    """Fail-Closed Guard: Blocks forbidden Bluesky tags (#MedSky on KFG), multi-hashtags, or inline URLs."""


class BlueskyFactGateBlockedError(BlueskyPolicyBlockedError):
    """Fail-Closed Guard: Blocks outdated US SECURE 2.0 RMD ages (70/70.5/72) or wrong Japan New NISA caps."""


class BlueskyTruncationBlockedError(BlueskyPolicyBlockedError):
    """Fail-Closed Guard: Blocks mid-sentence ellipsis truncation ('…'/'...') or >300 grapheme Bluesky posts."""


class BlueskyStaleDataBlockedError(BlueskyPolicyBlockedError):
    """Fail-Closed Guard: Blocks quoting SMH/XLV/SGOV market figures stale by >2 trading days."""


SMH_FG_LIVE_JSON_URLS: Dict[str, str] = {
    "TOM": "https://truthofmarket.com/data/smh_fg_latest.json",
    "GBA": "https://getbreakai.com/data/smh_fg_latest.json",
}

BSKY_IMAGE_REPLY_POINTER_BY_DIV: Dict[str, str] = {
    "TOM": "Note & link in reply.",
    "KFG": "↓ Free 30s US CDC check link in reply",
    "GBA": "↓ 無料30秒・新NISA統計リンクは返信欄へ",
}

# Decimal-safe regexes (2026-12-08 Chairman External Audit Fix):
# 1) Repair/prevent spaces after decimal points (`3. 5` -> `3.5`, `2. 0` -> `2.0`); only space non-decimal periods `(?<!\d)\.(?!\d)`.
# 2) Split sentences ONLY on `(?<!\d)\.(?:\s+|$)` (plus `[?!。？！]`), NEVER cutting `0.01%`, `3.5`, or `2.0 to 2.6`!
_DECIMAL_BROKEN_SPACE_RE = re.compile(r"(?<=\d)\.\s+(?=\d)")
_DOMAIN_PROTECT_RE = re.compile(
    r"(?:https?://)?[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:com|co\.kr|kr|jp|net|org|io|ai|gov|edu|dev|app|sh|pdf|html|json)(?:/[^\s]*)?",
    re.IGNORECASE,
)
_NON_DECIMAL_PERIOD_NO_SPACE_RE = re.compile(
    r"(?<!\d)\.(?!\d)(?!(?:com|co\.kr|kr|jp|net|org|io|ai|gov|edu|dev|app|sh|pdf|html|json)\b)(?=[A-Za-z])",
    re.IGNORECASE,
)
_SENTENCE_END_DECIMAL_SAFE_RE = re.compile(r"(?:(?<!\d)|(?<=\d{4}))\.(?:\s+|$)|[?!。？！](?:\s+|$)")


def normalize_decimal_safe_text(text: str) -> str:
    """Preserves numeric decimals (`3.5 inch`, `12.0/100`, `9.5%`) and domains (`truthofmarket.com`) while fixing broken decimal spaces."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    s = _DECIMAL_BROKEN_SPACE_RE.sub(".", s)
    saved: List[str] = []

    def _stash(m: re.Match) -> str:
        idx = len(saved)
        saved.append(m.group(0))
        return f"\ue010{idx}\ue011"

    s = _DOMAIN_PROTECT_RE.sub(_stash, s)
    s = _NON_DECIMAL_PERIOD_NO_SPACE_RE.sub(". ", s)
    for idx, orig in enumerate(saved):
        s = s.replace(f"\ue010{idx}\ue011", orig)
    return s


def split_complete_sentences_decimal_safe(text: str) -> List[str]:
    r"""Splits text into complete sentences using `(?<!\d)\.(?:\s+|$)` while protecting domains (`truthofmarket.com`), times (`9:30 AM`), and decimals (`9.5%`, `12.0/100`, `±3.3 in`)."""
    s = normalize_decimal_safe_text(text)
    if not s:
        return []
    saved: List[str] = []

    def _stash(m: re.Match) -> str:
        idx = len(saved)
        saved.append(m.group(0))
        return f"\ue010{idx}\ue011"

    guarded = _DOMAIN_PROTECT_RE.sub(_stash, s)
    out: List[str] = []
    start = 0
    for m in _SENTENCE_END_DECIMAL_SAFE_RE.finditer(guarded):
        seg = guarded[start : m.end()].strip()
        if seg:
            for idx, orig in enumerate(saved):
                seg = seg.replace(f"\ue010{idx}\ue011", orig)
            out.append(seg)
        start = m.end()
    tail = guarded[start:].strip()
    if tail:
        for idx, orig in enumerate(saved):
            tail = tail.replace(f"\ue010{idx}\ue011", orig)
        out.append(tail)
    return out


def count_trading_days_between(as_of_date: str, today_date: str) -> int:
    """Counts Mon-Fri US trading days elapsed between `as_of_date` and `today_date`."""
    d0 = dt.date.fromisoformat(str(as_of_date)[:10])
    d1 = dt.date.fromisoformat(str(today_date)[:10])
    if d1 <= d0:
        return 0
    days = 0
    cur = d0 + dt.timedelta(days=1)
    while cur <= d1:
        if cur.weekday() < 5:
            days += 1
        cur += dt.timedelta(days=1)
    return days


def fetch_live_smh_fg_latest(
    div: str,
    today_date: str = "",
    max_trading_days: int = 2,
    strict: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Fetches live `/data/smh_fg_latest.json` from `truthofmarket.com` (TOM) or
    `getbreakai.com` (GBA) and verifies data freshness (<= 2 trading days lag).
    """
    div_u = str(div or "").upper().strip()
    url = SMH_FG_LIVE_JSON_URLS.get(div_u)
    if not url:
        return None
    today_s = today_date or dt.datetime.now(KST).strftime("%Y-%m-%d")
    data: Optional[Dict[str, Any]] = None
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "DreamCompany-BskyFreshness/1.0", "Cache-Control": "no-cache"},
        )
        with urllib.request.urlopen(req, timeout=12) as r:
            if r.status == 200:
                data = json.loads(r.read().decode("utf-8", errors="replace"))
    except Exception:
        data = None
    if not isinstance(data, dict):
        local_p = ROOT / ("1사업부" if div_u == "TOM" else "3사업부") / "data" / "smh_fg_latest.json"
        if local_p.exists():
            try:
                data = json.loads(local_p.read_text(encoding="utf-8"))
            except Exception:
                data = None
    if not isinstance(data, dict):
        if strict:
            raise BlueskyStaleDataBlockedError(f"[BSKY_SMH_FG_UNAVAILABLE] Failed to load {url}")
        return None
    as_of = str(data.get("date") or data.get("as_of_date") or "").strip()
    lag = count_trading_days_between(as_of, today_s) if as_of else 99
    if lag > max_trading_days:
        if strict:
            raise BlueskyStaleDataBlockedError(
                f"[BSKY_SMH_FG_STALE] {div_u} smh_fg_latest.json date={as_of} is {lag} trading days behind {today_s} (> {max_trading_days})"
            )
        return None
    prices = data.get("prices") if isinstance(data.get("prices"), dict) else {}
    return {
        "source_url": url,
        "as_of_date": as_of,
        "trading_day_lag": lag,
        "score": float(data.get("fg_score") if data.get("fg_score") is not None else data.get("score", 0.0)),
        "smh_price": float(prices.get("SMH") or data.get("smh_price") or 0.0),
        "xlv_price": float(prices.get("XLV") or data.get("xlv_price") or 0.0),
        "sgov_price": float(prices.get("SGOV") or data.get("sgov_price") or 0.0),
    }


class BlueskyDuplicateBlockedError(BlueskyPolicyBlockedError):
    """Fail-Closed Guard: Blocks duplicate Bluesky headline/core sentence within the 14-day cooldown window."""


# ==============================================================================
# Hard Compliance Assertions (Zero URL in Bsky/X Text, Single Tag, #MedSky Block)
# ==============================================================================
def assert_x_zero_links(text: str) -> str:
    """Strictly reject any https://, http://, www., or /go/ link inside X tweet or reply text."""
    raw = str(text or "")
    m = FORBIDDEN_LINK_RE.search(raw)
    if m:
        raise XLinkCostBombBlockedError(
            f"[X_LINK_COST_BOMB_BLOCKED] Forbidden URL token '{m.group(0)}' detected in X text "
            f"(enforcing $0.015 no-link cost & reach shield)!"
        )
    return raw


def assert_bsky_current_law_facts(div: str, text: str) -> str:
    """
    Guard 1 (2026-12-07 Chairman Mandate): Fail-Closed statutory fact gate.
      - TOM: US SECURE 2.0 RMD start age is 73 (rising to 75 in 2033). Rejects 70 / 70.5 / 72!
      - GBA: Japan New NISA limits are 生涯1,800万円 (成長投資枠1,200万円 · つみたて投資枠600万円) / 年間360万円.
    """
    div_u = str(div or "").upper().strip()
    raw = str(text or "")
    if div_u == "TOM":
        m = _TOM_OUTDATED_RMD_RE.search(raw)
        if m:
            raise BlueskyFactGateBlockedError(
                f"[BSKY_OUTDATED_RMD_AGE_BLOCKED] Outdated pre-SECURE 2.0 RMD age detected ({m.group(0)!r}); "
                "US RMD age is 73 (75 starting in 2033)!"
            )
    elif div_u == "GBA":
        for code, pat in _GBA_OUTDATED_NISA_PATTERNS:
            m = pat.search(raw)
            if m:
                raise BlueskyFactGateBlockedError(
                    f"[BSKY_OUTDATED_NISA_LIMIT_BLOCKED:{code}] Wrong New NISA figure detected ({m.group(0)!r}); "
                    "current limits are 生涯1,800万円 (成長1,200万円・つみたて600万円) / 年間360万円!"
                )
    return raw


def assert_bsky_no_truncation(text: str) -> str:
    """
    Guard 2a (2026-12-07 Chairman Mandate): Physically blocks mid-sentence ellipsis truncation
    ('…' / '...') and >300 grapheme/char overflow on Bluesky posts.
    """
    raw = str(text or "").strip()
    if len(raw) > BLUESKY_MAX_CHARS:
        raise BlueskyTruncationBlockedError(
            f"[BSKY_MAX_CHARS_EXCEEDED] len={len(raw)} > {BLUESKY_MAX_CHARS}"
        )
    if "…" in raw or "..." in raw:
        raise BlueskyTruncationBlockedError(
            f"[BSKY_ELLIPSIS_TRUNCATION_BLOCKED] Truncated ellipsis ('…'/'...') detected in Bluesky post!"
        )
    return raw


def _norm_dedupe_key(s: str) -> str:
    cleaned = HASHTAG_RE.sub("", str(s or ""))
    cleaned = re.sub(r"[\s\W_]+", "", cleaned.lower())
    return cleaned[:96]


def _extract_first_core_sentence(text: str) -> str:
    blocks = [b.strip() for b in str(text or "").split("\n\n") if b.strip()]
    if not blocks:
        return ""
    sents = split_complete_sentences_decimal_safe(blocks[0])
    return sents[0] if sents else blocks[0].strip()


def is_bsky_duplicate_within_14d(
    ledger: Dict[str, Any],
    div: str,
    headline: str,
    text: str,
    date_str: str,
    cooldown_days: int = BLUESKY_DUPLICATE_COOLDOWN_DAYS,
    allow_pending_parent_recovery: bool = False,
) -> Tuple[bool, str]:
    """Guard 2b: Returns (True, reason) if headline or core sentence was posted on `div` within 14 days."""
    div_u = str(div or "").upper().strip()
    try:
        cur_d = dt.date.fromisoformat(str(date_str)[:10])
    except Exception:
        cur_d = dt.datetime.now(KST).date()
    h_key = _norm_dedupe_key(headline)
    s_key = _norm_dedupe_key(_extract_first_core_sentence(text))
    blocking_statuses = {"published_live"} if allow_pending_parent_recovery else {"published_live", "published_parent_reply_pending"}
    for rec in (ledger.get("posts") or []):
        if not isinstance(rec, dict):
            continue
        if str(rec.get("division") or "").upper() != div_u or str(rec.get("platform") or "").lower() != "bsky":
            continue
        if str(rec.get("status") or "") not in blocking_statuses:
            continue
        try:
            rd = dt.date.fromisoformat(str(rec.get("date") or "")[:10])
        except Exception:
            continue
        if abs((cur_d - rd).days) > cooldown_days:
            continue
        rec_h = _norm_dedupe_key(str(rec.get("headline") or ""))
        rec_s = _norm_dedupe_key(str(rec.get("first_sentence") or ""))
        if h_key and rec_h and h_key == rec_h:
            return True, f"duplicate_headline_within_{cooldown_days}d({rec.get('date')})"
        if s_key and rec_s and s_key == rec_s:
            return True, f"duplicate_core_sentence_within_{cooldown_days}d({rec.get('date')})"
    return False, ""


def _resolve_dynamic_kfg_card_eyebrow_and_rows(headline: str, lead: str, default_rows: List[Tuple[str, str, str]]) -> Tuple[str, List[Tuple[str, str, str]]]:
    """Guard 2c: Dynamically matches KFG 1200x675 card eyebrow & rows to the episode topic (zero fixed title)."""
    blob = f"{headline} {lead}".lower()
    if "bone" in blob or "x-ray" in blob or "delta" in blob:
        return (
            "KISFIT GLOBAL  |  BONE-AGE DELTA-T & X-RAY PREP",
            [
                ("Elapsed-Time Shift", "Delta-t months matter", "Adjust old wrist scans before comparing"),
                ("Typical Clinic Cost", "$250 - $400 X-ray", "Check 6-mo home velocity first"),
                ("Reference Standard", "US CDC 2000 Curves", "Educational parent prep; not medical advice"),
            ],
        )
    if "bedtime" in blob or "sleep" in blob or "winter" in blob:
        return (
            "KISFIT GLOBAL  |  SLEEP RHYTHM & GROWTH VELOCITY",
            [
                ("School-Night Target", "Lights out <= 9:30 PM", "Aligns with early slow-wave sleep"),
                ("Pre-Puberty Pace", "2.0 - 2.6 in/yr", "Typical steady childhood velocity"),
                ("Screen Buffer", "45 min pre-bed", "Calmer melatonin onset on winter nights"),
            ],
        )
    if "morning" in blob or "barefoot" in blob or "half an inch" in blob:
        return (
            "KISFIT GLOBAL  |  ACCURATE HOME MEASUREMENT",
            [
                ("Best Measurement Time", "Within 30 min of waking", "Before daytime spinal compression"),
                ("Evening Drift Error", "Up to 0.5 in shorter", "Flat wall + barefoot heels together"),
                ("Tracking Cadence", "Every 30 - 90 days", "Steady curve trend beats single days"),
            ],
        )
    if "mid-parental" in blob or "sibling" in blob or "genetic" in blob:
        return (
            "KISFIT GLOBAL  |  FAMILY MID-PARENTAL RANGE",
            [
                ("Boys Formula", "(Dad + Mom + 5 in) / 2", "Natural genetic spread +/- 3.5 in"),
                ("Girls Formula", "(Dad + Mom - 5 in) / 2", "Natural genetic spread +/- 3.5 in"),
                ("Key Metric", "Personal Curve Stability", "Compare child to own curve, not peers"),
            ],
        )
    if "pediatric" in blob or "checkup" in blob or "questions" in blob:
        return (
            "KISFIT GLOBAL  |  WELL-CHILD CHECKUP PREP",
            [
                ("12-Month Velocity", "Bring in/yr pace", "Spot trends faster in 15-min visits"),
                ("Family Context", "Both parent heights", "Weigh genetics alongside CDC curves"),
                ("Free 2p Prep Sheet", "Zero email wall", "kisfitglobal.com/go/bsky-reply"),
            ],
        )
    if "protein" in blob or "calcium" in blob or "dinner" in blob:
        return (
            "KISFIT GLOBAL  |  WHOLE-FOOD GROWTH HABITS",
            [
                ("Bioavailable Protein", "Eggs, yogurt, fish", "Zero commercial supplement hype"),
                ("Mineral Pairing", "Calcium + Vitamin D3", "Whole foods + 15 min outdoor play"),
                ("Evening Timing", "Finish 2h pre-bed", "Protects deep overnight recovery"),
            ],
        )
    if "backpack" in blob or "posture" in blob:
        return (
            "KISFIT GLOBAL  |  POSTURE & VERTICAL PLAY",
            [
                ("Backpack Guideline", "<= 10% body weight", "Reduces shoulder & cervical strain"),
                ("Daily Bone Loading", "20 min vertical play", "Jump rope, basketball, outdoor run"),
                ("Quarterly Log", "US CDC Exact-Age", "Check ft/in percentile in 30 seconds"),
            ],
        )
    return ("KISFIT GLOBAL  |  US CDC 2000 GROWTH DATA SNAPSHOT", default_rows)


def build_contextual_bsky_reply_text(
    div_u: str,
    headline: str,
    lead: str,
    seed_eff: int,
    ledger: Optional[Dict[str, Any]] = None,
    topic_reply_note: str = "",
) -> str:
    """
    Guard 3 (2026-12-07 Chairman Mandate): Generates a natural, topic-matched 1-sentence follow-up
    add-on for delayed self-replies (ZERO repeated boilerplate copy-paste!).
    """
    if div_u == "TOM" and str(topic_reply_note or "").strip():
        return str(topic_reply_note).strip()
    blob = f"{headline} {lead}".lower()
    if div_u == "TOM":
        pool = [
            "If you want to run your own Year-1 drop math with a 24-month T-Bill cushion, I left the free page here: https://truthofmarket.com/go/t-crash Educational study only, not financial advice.",
            "I mapped our age-73 RMD Treasury sleeve using this short calculator: https://truthofmarket.com/go/t-rmd Educational historical math only, not financial advice.",
            "We logged the 2000 to 2025 growth, healthcare, and T-Bill recovery table here: https://truthofmarket.com/go/t-smhxlv Educational historical study only, not financial advice.",
            "Here is the 0.01% broker sweep vs short T-Bill drag worksheet I checked: https://truthofmarket.com/go/t-sweep Educational historical study only, not financial advice.",
            "All 20 free retirement worksheets we keep on one quiet page are here: https://truthofmarket.com/go/t-tools Educational historical study only, not financial advice.",
        ]
        if "rmd" in blob or "73" in blob:
            pool.insert(0, pool.pop(1))
        elif "irmaa" in blob or "fee" in blob or "sweep" in blob:
            pool.insert(0, pool.pop(3))
    elif div_u == "KFG":
        pool = [
            "If you want to plot exact age-in-days US CDC 2000 percentiles and your family mid-parental range in ft/in (no email wall), the free tool is here:",
            "Before booking an extra wrist X-ray, you can check elapsed-time bone-age adjustment and download our 2-page pediatrician question sheet here:",
            "To see how your child's 6-to-12 month inches-per-year pace lines up on official US CDC curves without supplement ads, check the free reference here:",
            "We put the morning barefoot measurement guide and 5 well-child checkup questions into a quick free 2-page printable reference here:",
            "If winter break sleep routines shifted this week, here is the calm 30-second US CDC pace check and habit checklist for parents:",
        ]
        if "bone" in blob or "x-ray" in blob:
            pool.insert(0, pool.pop(1))
        elif "sleep" in blob or "winter" in blob or "bedtime" in blob:
            pool.insert(0, pool.pop(4))
        elif "pediatric" in blob or "checkup" in blob or "morning" in blob:
            pool.insert(0, pool.pop(3))
    else:  # GBA
        pool = [
            "2000〜2025年の公開ETFデータをもとに、新NISA（生涯1,800万円）と安全資金の比率を30秒で確認できる無料ページと2p見本PDFはこちらです：",
            "暴落時に狼狽売りしないための24ヶ月分安全クッション比率（-27.8% vs -50.9%の過去統計）を静かに確認したい方はこちらからご覧いただけます：",
            "成長投資枠1,200万円・つみたて投資枠600万円の配分を、過去25年の回復期間データとあわせて整理した教育用ページはこちらです：",
            "50代・60代の取り崩し期に向けたSMH×XLV＋個人向け国債の過去統計シミュレーション（登録不要・無料）はこちらから確認できます：",
            "年末の駆け込み前に家計の安全資金ラインを紙1枚で確認できる無料2p見本PDFと統計ツールはこちらにまとめています：",
        ]
        if "1,800" in blob or "成長投資枠" in blob:
            pool.insert(0, pool.pop(2))
        elif "取り崩し" in blob or "退職金" in blob:
            pool.insert(0, pool.pop(3))

    recent_replies = set()
    if isinstance(ledger, dict):
        for rec in (ledger.get("posts") or [])[-12:]:
            if isinstance(rec, dict) and str(rec.get("division") or "").upper() == div_u:
                rt = str(rec.get("reply_text") or "").strip()
                if rt:
                    recent_replies.add(rt)
    for shift in range(len(pool)):
        cand = pool[(abs(int(seed_eff)) + shift) % len(pool)]
        if cand not in recent_replies:
            return cand
    return pool[abs(int(seed_eff)) % len(pool)]


_TOM_BSKY_HUMAN_VOICE_FORBIDDEN_RE = re.compile(
    r"(?:(?:^|\s)[1-9]\)|[①②③④⑤]|·|\u2014|\s--\s|\bISA\b|1:1|1-to-1|1대1|"
    r"\b(?:delve|leverage|unlock|game[- ]changing|revolutionary|guaranteed\s+return)\b)",
    re.IGNORECASE,
)


def assert_tom_bsky_human_voice(text: str, reply_text: str = "") -> None:
    """
    Fail-Closed [BSKY-PIN-HUMAN-CRAFT-01] guard for TOM Bluesky:
      - Zero 1)/2)/3) numbered lists, zero middle dots (·), zero em-dashes (—)
      - Zero Hangul, zero Korean ISA, zero 1:1 / 1-to-1, zero AI hype clichés
    """
    for label, blob in (("post", str(text or "")), ("reply", str(reply_text or ""))):
        if not blob.strip():
            continue
        if HANGUL_RE.search(blob):
            raise BlueskyPolicyBlockedError(f"[TOM_BSKY_ZERO_HANGUL] Hangul detected in {label}")
        m = _TOM_BSKY_HUMAN_VOICE_FORBIDDEN_RE.search(blob)
        if m:
            raise BlueskyPolicyBlockedError(
                f"[TOM_BSKY_HUMAN_VOICE_BLOCKED] Forbidden pattern {m.group(0)!r} detected in {label}"
            )


def assert_bsky_clean_text_and_single_tag(div: str, text: str) -> str:
    """
    Enforce Bluesky text policy:
      1. Zero `https://` / `http://` / `www.` / `/go/` URL strings inside post body.
      2. Exactly ONE trailing hashtag matching the division's allowlist.
      3. HARD BLOCK `#MedSky` on `KFG`.
      4. Current Law Fact Gate (`assert_bsky_current_law_facts`) + Zero Ellipsis Truncation Gate (`assert_bsky_no_truncation`).
    """
    div_u = str(div or "").upper().strip()
    raw = str(text or "").strip()
    m_url = FORBIDDEN_LINK_RE.search(raw)
    if m_url:
        raise BlueskyPolicyBlockedError(
            f"[BSKY_INLINE_URL_BLOCKED] Inline URL '{m_url.group(0)}' forbidden in Bluesky body text!"
        )
    for bad_tag in BSKY_FORBIDDEN_TAGS_BY_DIV.get(div_u, ()):
        if bad_tag in raw.lower():
            raise BlueskyPolicyBlockedError(
                f"[BSKY_FORBIDDEN_TAG_BLOCKED] Forbidden tag '{bad_tag}' detected on {div_u}!"
            )
    tags = HASHTAG_RE.findall(raw)
    if len(tags) != 1:
        raise BlueskyPolicyBlockedError(
            f"[BSKY_SINGLE_TAG_REQUIRED] Expected exactly 1 hashtag on {div_u}, found {len(tags)}: {tags}"
        )
    allowed = BSKY_ALLOWED_SINGLE_TAGS.get(div_u, ())
    if tags[0] not in allowed:
        raise BlueskyPolicyBlockedError(
            f"[BSKY_TAG_NOT_ALLOWLISTED] Tag '{tags[0]}' not in {div_u} allowlist {allowed}"
        )
    if not raw.endswith(tags[0]):
        raise BlueskyPolicyBlockedError(
            f"[BSKY_TAG_MUST_BE_TRAILING] Single tag '{tags[0]}' must appear at end of post text"
        )
    if div_u == "GBA":
        for bad_jp in ("最適", "おすすめ", "推奨", "t.me"):
            if bad_jp in raw.lower() or bad_jp in raw:
                raise BlueskyPolicyBlockedError(
                    f"[BSKY_GBA_FORBIDDEN_ADVICE_WORD] Forbidden GBA advice/telegram term {bad_jp!r} detected!"
                )
    assert_bsky_current_law_facts(div_u, raw)
    assert_bsky_no_truncation(raw)
    return raw


# ==============================================================================
# Ledger & 24h Cooldown Persistence
# ==============================================================================
def load_social_ledger(path: Path = LEDGER_PATH) -> Dict[str, Any]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("posts", [])
                data.setdefault("cooldowns", {})
                return data
        except Exception:
            pass
    return {"schema_version": "bsky-x-ledger-v2", "posts": [], "cooldowns": {}, "updated_at_kst": ""}


def save_social_ledger(ledger: Dict[str, Any], path: Path = LEDGER_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def count_posts_today(
    ledger: Dict[str, Any],
    div: str,
    platform: str,
    date_str: str,
    bsky_track: Optional[str] = None,
) -> int:
    div_u = div.upper()
    plat_l = platform.lower()
    trk_l = str(bsky_track or "").strip().lower()
    cnt = 0
    for rec in (ledger.get("posts") or []):
        if not isinstance(rec, dict):
            continue
        if (
            str(rec.get("division") or "").upper() == div_u
            and str(rec.get("platform") or "").lower() == plat_l
            and str(rec.get("date") or "") == date_str
            and str(rec.get("status") or "") == "published_live"
        ):
            if trk_l:
                rec_trk = str(rec.get("bsky_track") or "").strip().lower()
                if rec_trk == trk_l:
                    cnt += 1
            else:
                cnt += 1
    return cnt


def get_active_cooldown_until(
    ledger: Dict[str, Any],
    div: str,
    platform: str,
    now_kst: Optional[dt.datetime] = None,
) -> Optional[str]:
    key = f"{div.upper()}:{platform.lower()}"
    raw_until = str((ledger.get("cooldowns") or {}).get(key) or "").strip()
    if not raw_until:
        return None
    try:
        until_dt = dt.datetime.fromisoformat(raw_until)
        if until_dt.tzinfo is None:
            until_dt = until_dt.replace(tzinfo=KST)
        cur = now_kst or dt.datetime.now(KST)
        if cur < until_dt:
            return until_dt.isoformat()
    except Exception:
        return None
    return None


def set_cooldown_24h(
    ledger: Dict[str, Any],
    div: str,
    platform: str,
    reason: str,
    now_kst: Optional[dt.datetime] = None,
) -> str:
    cur = now_kst or dt.datetime.now(KST)
    until = (cur + dt.timedelta(hours=COOLDOWN_HOURS_ON_429_403)).isoformat()
    key = f"{div.upper()}:{platform.lower()}"
    ledger.setdefault("cooldowns", {})[key] = until
    ledger.setdefault("cooldown_reasons", {})[key] = str(reason)[:160]
    return until


# ==============================================================================
# Bluesky UTF-8 Byte-Offset Facet Engines (Tag + Link), Grapheme Cap & X Length
# ==============================================================================
def count_bsky_graphemes(text: str) -> int:
    """Counts ATProto-safe Unicode grapheme clusters (combining marks/VS/ZWJ attached to base)."""
    s = str(text or "")
    if not s:
        return 0
    count = 0
    prev_zwj = False
    for ch in s:
        cp = ord(ch)
        if cp == 0x200D:  # ZWJ joins next char to current grapheme cluster
            prev_zwj = True
            continue
        if unicodedata.combining(ch) != 0 or (0xFE00 <= cp <= 0xFE0F) or (0xE0100 <= cp <= 0xE01EF):
            continue
        if prev_zwj:
            prev_zwj = False
            continue
        count += 1
    return count


def fit_bsky_complete_sentences_grapheme_safe(
    text: str,
    lang: str = "en",
    max_graphemes: int = BLUESKY_SAFE_GRAPHEME_CAP,
) -> str:
    """
    Case A guard: converges any >300 grapheme text cleanly to <= max_graphemes (default 295)
    at complete sentence boundaries while preserving decimals (9.5%, ±3.3) and domains (.com),
    with ZERO '...' or '…' ellipsis truncation.
    """
    cleaned = normalize_decimal_safe_text(str(text or "").replace("…", "").replace("...", "")).strip()
    if not cleaned:
        return ""
    if count_bsky_graphemes(cleaned) <= max_graphemes and len(cleaned) <= BLUESKY_MAX_CHARS:
        return cleaned
    sents = split_complete_sentences_decimal_safe(cleaned)
    built = ""
    for sent in sents:
        cand = f"{built} {sent}".strip() if (built and lang != "ja") else f"{built}{sent}".strip()
        if count_bsky_graphemes(cand) <= max_graphemes and len(cand) <= BLUESKY_MAX_CHARS:
            built = cand
        else:
            break
    if built:
        return built
    # Fallback: prose colon clause (never splitting numeric times like 9:30 AM)
    clause_parts = re.split(r"(?<!\d):\s+", cleaned, maxsplit=1)
    if len(clause_parts) == 2 and 18 <= count_bsky_graphemes(clause_parts[0].strip()) <= max_graphemes:
        return clause_parts[0].strip()
    # Last-resort word/char boundary without breaking decimals or domains
    words = cleaned.split(" ") if lang != "ja" else list(cleaned)
    out = ""
    for w in words:
        cand = f"{out} {w}".strip() if (out and lang != "ja") else f"{out}{w}"
        if count_bsky_graphemes(cand) <= max_graphemes and len(cand) <= BLUESKY_MAX_CHARS:
            out = cand
        else:
            break
    return out.rstrip(" ,;:-")


def assert_utf8_facets_valid(text: str, facets: List[Dict[str, Any]]) -> None:
    """
    Case B guard: verifies every ATProto facet byteStart/byteEnd maps to exact UTF-8 byte
    boundaries even when multi-byte symbols (—, ±, ×, →, CJK) precede tags or links.
    """
    raw_bytes = str(text or "").encode("utf-8")
    for f in (facets or []):
        idx = f.get("index") or {}
        bs = int(idx.get("byteStart", -1))
        be = int(idx.get("byteEnd", -1))
        if not (0 <= bs < be <= len(raw_bytes)):
            raise BlueskyPolicyBlockedError(
                f"[BSKY_FACET_RANGE_INVALID] byteStart={bs} byteEnd={be} total_bytes={len(raw_bytes)}"
            )
        try:
            sliced = raw_bytes[bs:be].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BlueskyPolicyBlockedError(
                f"[BSKY_FACET_UTF8_BOUNDARY_INVALID] bs={bs} be={be}: {exc}"
            ) from exc
        for feat in (f.get("features") or []):
            ftype = str(feat.get("$type") or "")
            if ftype == "app.bsky.richtext.facet#tag":
                expected = "#" + str(feat.get("tag") or "")
                if sliced != expected:
                    raise BlueskyPolicyBlockedError(
                        f"[BSKY_FACET_TAG_MISMATCH] sliced={sliced!r} expected={expected!r}"
                    )
            elif ftype == "app.bsky.richtext.facet#link":
                expected = str(feat.get("uri") or "")
                if expected and sliced != expected:
                    raise BlueskyPolicyBlockedError(
                        f"[BSKY_FACET_LINK_MISMATCH] sliced={sliced!r} expected={expected!r}"
                    )


def compute_utf8_tag_facets(text: str, tag: str = "") -> List[Dict[str, Any]]:
    """
    Computes exact UTF-8 byte-offset `app.bsky.richtext.facet#tag` facets
    (critical for multibyte Japanese `#新NISA` so offsets never break!).
    """
    facets: List[Dict[str, Any]] = []
    targets = [tag] if tag else HASHTAG_RE.findall(text)
    seen_pos: set[int] = set()
    for t in targets:
        if not t or not t.startswith("#"):
            continue
        start = 0
        while True:
            idx = text.find(t, start)
            if idx == -1:
                break
            if idx not in seen_pos:
                seen_pos.add(idx)
                byte_start = len(text[:idx].encode("utf-8"))
                byte_end = byte_start + len(t.encode("utf-8"))
                facets.append({
                    "index": {"byteStart": byte_start, "byteEnd": byte_end},
                    "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": t.lstrip("#")}],
                })
            start = idx + len(t)
    return facets


def compute_utf8_link_facets(text: str, target_url: str = "") -> List[Dict[str, Any]]:
    """Backward-compatible UTF-8 byte-offset link facet helper."""
    facets: List[Dict[str, Any]] = []
    if target_url:
        start = 0
        while True:
            idx = text.find(target_url, start)
            if idx == -1:
                break
            byte_start = len(text[:idx].encode("utf-8"))
            byte_end = byte_start + len(target_url.encode("utf-8"))
            facets.append({
                "index": {"byteStart": byte_start, "byteEnd": byte_end},
                "features": [{"$type": "app.bsky.richtext.facet#link", "uri": target_url}],
            })
            start = idx + len(target_url)
        return facets
    for m in URL_RE.finditer(text):
        u = m.group(0).rstrip(".,)!?;:")
        byte_start = len(text[: m.start()].encode("utf-8"))
        byte_end = byte_start + len(u.encode("utf-8"))
        facets.append({
            "index": {"byteStart": byte_start, "byteEnd": byte_end},
            "features": [{"$type": "app.bsky.richtext.facet#link", "uri": u}],
        })
    return facets


def compute_x_weighted_len(text: str) -> int:
    """Computes X API v2 weighted tweet length (CJK/full-width=2, ASCII=1, t.co URL=23)."""
    urls = URL_RE.findall(text)
    stripped = URL_RE.sub("", text)
    weight = len(urls) * X_TCO_URL_WEIGHT
    for ch in stripped:
        weight += 2 if ord(ch) >= 0x1100 else 1
    return weight


def _rfc5849_encode(val: str) -> str:
    return urllib.parse.quote(str(val), safe="~")


def build_x_oauth1_header(
    method: str,
    url: str,
    api_key: str,
    api_secret: str,
    access_token: str,
    access_secret: str,
    extra_params: Optional[Dict[str, str]] = None,
    nonce: Optional[str] = None,
    timestamp: Optional[str] = None,
) -> str:
    """Pure Python stdlib RFC 5849 OAuth 1.0a HMAC-SHA1 Authorization header builder for X API v2."""
    oauth_params: Dict[str, str] = {
        "oauth_consumer_key": api_key,
        "oauth_nonce": nonce or secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": timestamp or str(int(time.time())),
        "oauth_token": access_token,
        "oauth_version": "1.0",
    }
    parsed = urllib.parse.urlsplit(url)
    base_url = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path}"
    all_params: List[Tuple[str, str]] = []
    for k, v in oauth_params.items():
        all_params.append((_rfc5849_encode(k), _rfc5849_encode(v)))
    for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
        all_params.append((_rfc5849_encode(k), _rfc5849_encode(v)))
    for k, v in (extra_params or {}).items():
        all_params.append((_rfc5849_encode(k), _rfc5849_encode(v)))
    all_params.sort(key=lambda pair: (pair[0], pair[1]))

    param_str = "&".join(f"{k}={v}" for k, v in all_params)
    sig_base = "&".join([method.upper(), _rfc5849_encode(base_url), _rfc5849_encode(param_str)])
    signing_key = f"{_rfc5849_encode(api_secret)}&{_rfc5849_encode(access_secret)}".encode("ascii")
    raw_sig = hmac.new(signing_key, sig_base.encode("ascii"), hashlib.sha1).digest()
    oauth_params["oauth_signature"] = base64.b64encode(raw_sig).decode("ascii")

    header_parts = [f'{_rfc5849_encode(k)}="{_rfc5849_encode(v)}"' for k, v in sorted(oauth_params.items())]
    return "OAuth " + ", ".join(header_parts)


def fetch_d1_oauth2_refresh_token(div: str, provider: str = "x_oauth2") -> Optional[str]:
    """Reads encrypted X OAuth 2.0 refresh token from HQ D1 vault (Fail-Open on missing admin token/error)."""
    div_u = str(div or "").upper().strip()
    admin_tok = os.getenv("WATCHDOG_ADMIN_TOKEN", "").strip()
    if not admin_tok or div_u not in ALLOWED_GLOBAL_SOCIAL_DIVS:
        return None
    qs = urllib.parse.urlencode({"provider": provider, "div": div_u})
    req = urllib.request.Request(
        f"{HQ_OAUTH_VAULT_URL}?{qs}",
        headers={
            "Authorization": f"Bearer {admin_tok}",
            "User-Agent": "DreamCompany-XOfficialV2/1.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        if data.get("ok") and data.get("has_token") and data.get("refresh_token"):
            tok = str(data["refresh_token"]).strip()
            return tok or None
    except Exception as exc:
        print(f"[X_OAUTH2_VAULT_GET_WARN] div={div_u} err={type(exc).__name__}", file=sys.stderr, flush=True)
    return None


def store_d1_oauth2_refresh_token(
    div: str,
    refresh_token: str,
    provider: str = "x_oauth2",
    note: str = "x_oauth2_post_rotation",
) -> Tuple[bool, str]:
    """Persists rotated one-time X OAuth 2.0 refresh token to encrypted HQ D1 vault (NEVER logs raw token)."""
    div_u = str(div or "").upper().strip()
    admin_tok = os.getenv("WATCHDOG_ADMIN_TOKEN", "").strip()
    rt_clean = str(refresh_token or "").strip()
    if not admin_tok or div_u not in ALLOWED_GLOBAL_SOCIAL_DIVS or not rt_clean:
        return False, "vault_store_skipped_missing_admin_or_div"
    payload = json.dumps({
        "provider": provider,
        "div_code": div_u,
        "refresh_token": rt_clean,
        "note": note,
    }).encode("utf-8")
    req = urllib.request.Request(
        HQ_OAUTH_VAULT_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {admin_tok}",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-XOfficialV2/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        if data.get("ok") and data.get("stored"):
            return True, f"stored_rotation_{data.get('rotation_count', '?')}"
        print(f"[X_OAUTH2_VAULT_STORE_WARN] div={div_u} status=not_stored", file=sys.stderr, flush=True)
        return False, "vault_response_not_stored"
    except Exception as exc:
        print(f"[X_OAUTH2_VAULT_STORE_WARN] div={div_u} err={type(exc).__name__}", file=sys.stderr, flush=True)
        return False, f"vault_store_err:{type(exc).__name__}"


def refresh_x_oauth2_access_token(client_id: str, client_secret: str, refresh_token: str) -> Dict[str, Any]:
    """Exchanges an X OAuth 2.0 refresh token for a fresh access_token + rotated refresh_token (stdlib only)."""
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("ascii")
    body = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
    }).encode("utf-8")
    req = urllib.request.Request(
        X_OAUTH2_TOKEN_URL,
        data=body,
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "DreamCompany-XOfficialV2/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


# ==============================================================================
# High-Contrast 1200x675 Summary Chart PNG Renderer (< 900KB Guaranteed, Pure Pillow)
# ==============================================================================
def _load_card_font(lang: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    if lang == "ja":
        cands = [
            r"C:\Windows\Fonts\YuGothB.ttc" if bold else r"C:\Windows\Fonts\YuGothM.ttc",
            r"C:\Windows\Fonts\meiryob.ttc" if bold else r"C:\Windows\Fonts\meiryo.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        ]
    else:
        cands = [
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ]
    for p in cands:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_card_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int, max_lines: int) -> List[str]:
    raw = re.sub(r"\s+", " ", str(text or "").strip())
    if not raw:
        return []
    # Character-level wrap for CJK, word-level for EN
    has_cjk = bool(re.search(r"[\u3040-\u9fff]", raw))
    tokens = list(raw) if has_cjk else raw.split(" ")
    sep = "" if has_cjk else " "
    lines: List[str] = []
    cur = ""
    for tok in tokens:
        cand = f"{cur}{sep}{tok}".strip() if cur else tok
        bbox = draw.textbbox((0, 0), cand, font=font)
        if (bbox[2] - bbox[0]) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = tok
            if len(lines) >= max_lines - 1:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines[:max_lines]


def render_social_summary_card_1200x675(
    div: str,
    headline: str,
    rows: List[Tuple[str, str, str]],
    footer_label: str,
    out_path: Path,
    eyebrow_override: str = "",
) -> Tuple[Path, int]:
    """
    Renders a clean, high-contrast 1200x675 numeric comparison card PNG strictly < 900KB
    for Bluesky `uploadBlob` (External Card thumb / Image Embed) and X Media Upload.
    """
    div_u = div.upper()
    lang = "ja" if div_u == "GBA" else "en"
    palettes = {
        "TOM": {"bg": (250, 248, 244), "panel": (255, 255, 255), "accent": (15, 44, 34), "ink": (15, 44, 34), "muted": (74, 86, 80), "border": (216, 210, 198), "eyebrow": (152, 114, 46)},
        "KFG": {"bg": (250, 247, 242), "panel": (255, 255, 255), "accent": (27, 94, 67), "ink": (24, 34, 30), "muted": (82, 102, 94)},
        "GBA": {"bg": (14, 24, 34), "panel": (24, 40, 56), "accent": (235, 192, 92), "ink": (248, 250, 252), "muted": (184, 200, 218)},
    }
    pal = palettes.get(div_u, palettes["TOM"])
    w, h = 1200, 675
    img = Image.new("RGB", (w, h), pal["bg"])
    draw = ImageDraw.Draw(img)

    # Top accent bar + eyebrow (editorial 4px forest rule on TOM; legacy 12px on frozen KFG/GBA)
    draw.rectangle([0, 0, w, 4 if div_u == "TOM" else 12], fill=pal["accent"])
    f_eye = _load_card_font(lang, 22, bold=True)
    f_title = _load_card_font(lang, 40, bold=True)
    f_row_k = _load_card_font(lang, 24, bold=True)
    f_row_v = _load_card_font(lang, 24, bold=False)
    f_foot = _load_card_font(lang, 20, bold=False)

    eyebrow = eyebrow_override.strip() or {
        "TOM": "TRUTH OF MARKET  |  HISTORICAL RETIREMENT DATA SNAPSHOT",
        "KFG": "KISFIT GLOBAL  |  US CDC PEDIATRIC GROWTH DATA SNAPSHOT",
        "GBA": "GETBREAKAI  |  新NISA・老後資産 過去データ比較",
    }[div_u]
    draw.text((64, 40), eyebrow, fill=pal.get("eyebrow", pal["accent"]), font=f_eye)

    y = 86
    for ln in _wrap_card_lines(draw, headline, f_title, w - 128, 2):
        draw.text((64, y), ln, fill=pal["ink"], font=f_title)
        y += 52

    # Structured 3-row high-contrast numeric comparison table
    y = max(y + 18, 215)
    for idx, row in enumerate((rows or [])[:3]):
        k_txt = str(row[0])[:36]
        v_txt = str(row[1])[:36]
        n_raw = str(row[2]) if len(row) > 2 else ""
        n_txt = n_raw[:44].rsplit(" ", 1)[0] if (div_u == "TOM" and len(n_raw) > 44 and " " in n_raw[:44]) else (n_raw[:44] if div_u == "TOM" else n_raw[:34])
        box_y1 = y + idx * 116
        box_y2 = box_y1 + 98
        if div_u == "TOM":
            draw.rectangle([64, box_y1, w - 64, box_y2], fill=pal["panel"], outline=pal["border"], width=1)
            draw.rectangle([64, box_y1, 70, box_y2], fill=pal["accent"])
            draw.text((92, box_y1 + 16), k_txt, fill=pal["eyebrow"], font=f_row_k)
            draw.text((92, box_y1 + 54), f"{v_txt}" + (f"  |  {n_txt}" if n_txt else ""), fill=pal["ink"], font=f_row_v)
        else:
            draw.rounded_rectangle([64, box_y1, w - 64, box_y2], radius=14, fill=pal["panel"], outline=pal["accent"], width=2)
            draw.rectangle([64, box_y1, 78, box_y2], fill=pal["accent"])
            draw.text((100, box_y1 + 16), k_txt, fill=pal["accent"], font=f_row_k)
            draw.text((100, box_y1 + 54), f"{v_txt}" + (f"  |  {n_txt}" if n_txt else ""), fill=pal["ink"], font=f_row_v)

    draw.line([(64, h - 76), (w - 64, h - 76)], fill=pal.get("border", pal["accent"]), width=1)
    draw.text((64, h - 58), footer_label[:92], fill=pal["muted"], font=f_foot)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    raw_bytes = buf.getvalue()
    if len(raw_bytes) >= BLUESKY_MAX_BLOB_BYTES:
        # Quantize palette to guarantee strictly < 900KB PNG
        buf = io.BytesIO()
        img.convert("P", palette=Image.ADAPTIVE, colors=128).save(buf, format="PNG", optimize=True)
        raw_bytes = buf.getvalue()
    out_path.write_bytes(raw_bytes)
    return out_path, len(raw_bytes)


# ==============================================================================
# Post Draft Composer (Bluesky 0-URL + 1-Tag | X 0-URL $0.015 Shield)
# ==============================================================================
def _pick_single_bsky_tag(div_u: str, week_seed: int) -> str:
    tags = BSKY_ALLOWED_SINGLE_TAGS[div_u]
    return tags[abs(int(week_seed)) % len(tags)]


BLUESKY_EVERGREEN_TOPIC_BANK: Dict[str, List[Dict[str, str]]] = {
    "TOM": [
        {
            "id": "tom_eg_01_sequence_first_5yrs",
            "headline": "I ran our numbers with a crash in Year 1 instead of Year 20.",
            "lead": "Same 7% average return. Very different math once bills pull cash while shares sit down 25%. Holding 24 months of T-Bills calmed me down. Checked your first five years?",
            "go_t_slug": "/go/t-crash",
            "reply_note": "If you want to run your own Year-1 drop math with a 24-month T-Bill cushion, I left the free page here: https://truthofmarket.com/go/t-crash Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_02_breakeven_drawdown_math",
            "headline": "A 40% stock drop needs a 67% gain just to get back to flat.",
            "lead": "That math stung once I pictured paying groceries out of the same account. I parked two years of bills in short Treasuries so red weeks stay quiet. How much runway lets you sleep?",
            "go_t_slug": "/go/t-4pct",
            "reply_note": "Here is the 4% rule bear-market calculator I used to check how early withdrawals widen the hole: https://truthofmarket.com/go/t-4pct Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_03_three_bucket_cash_rule",
            "headline": "My Sunday check now takes ten minutes on one sheet of paper.",
            "lead": "Two years of bills sit in T-Bills. Defensive healthcare anchors the middle, and long-term growth handles inflation. Simple beats clever every time. How do you group yours?",
            "go_t_slug": "/go/t-tools",
            "reply_note": "All 20 free retirement worksheets we keep on one quiet page are here: https://truthofmarket.com/go/t-tools Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_04_rmd_age_73_tax_drag",
            "headline": "An age 73 RMD can land right in the middle of a bear market.",
            "lead": "Under SECURE 2.0, required distributions start at 73 and shift to 75 in 2033. I keep two years of expected payouts in short Treasuries inside the IRA. Funding yours from cash?",
            "go_t_slug": "/go/t-rmd",
            "reply_note": "I mapped our age-73 RMD Treasury sleeve using this short calculator: https://truthofmarket.com/go/t-rmd Educational historical math only, not financial advice.",
        },
        {
            "id": "tom_eg_05_dividend_cut_buffer",
            "headline": "I used to think dividend stocks alone could pay every bill.",
            "lead": "Then I revisited 2008 and 2020 when payout cuts hit right as shares fell 30%. Groceries still come due on the first of the month. Do you pair dividends with T-Bills?",
            "go_t_slug": "/go/t-div",
            "reply_note": "You can compare dividend yield traps against a total-return T-Bill buffer here: https://truthofmarket.com/go/t-div Educational historical data only, not financial advice.",
        },
        {
            "id": "tom_eg_06_healthcare_inflation_gap",
            "headline": "We budgeted medical costs at 2.5% until we saw real quotes.",
            "lead": "At 6% medical inflation, $10,000 a year climbs past $32,000 in twenty years. Groceries do not compound like Part B and Medigap. What rate are you using after 60?",
            "go_t_slug": "/go/t-health",
            "reply_note": "Here is the post-60 healthcare inflation projection sheet we checked: https://truthofmarket.com/go/t-health Educational planning study only, not financial advice.",
        },
        {
            "id": "tom_eg_07_rebalance_band_discipline",
            "headline": "I stopped guessing tops the day I wrote a 5% rebalance rule.",
            "lead": "Good decisions happen on quiet weekends, never during red TV banners. When growth runs hot, I trim back into healthcare and short T-Bills. Do you keep written bands?",
            "go_t_slug": "/go/t-smhxlv",
            "reply_note": "We logged the 2000 to 2025 growth, healthcare, and T-Bill recovery table here: https://truthofmarket.com/go/t-smhxlv Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_08_cash_drag_vs_forced_sale",
            "headline": "I found $100K sitting in my brokerage's 0.01% default sweep.",
            "lead": "That pays ten dollars a year. Ten dollars! Moving our 24-month reserve into short T-Bills fixed the leak without adding stock risk. Checked your sweep rate lately?",
            "go_t_slug": "/go/t-sweep",
            "reply_note": "Here is the 0.01% broker sweep vs short T-Bill drag worksheet: https://truthofmarket.com/go/t-sweep Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_09_spousal_survivor_income_drop",
            "headline": "My wife and I ran the single-filer tax table this week.",
            "lead": "When one spouse passes, the smaller Social Security check stops while tax brackets shrink in half. Most couples plan for two checks forever. Have you tested solo cash flow?",
            "go_t_slug": "/go/t-couple",
            "reply_note": "We built this couple longevity and survivor tax-shift worksheet to test that exact gap: https://truthofmarket.com/go/t-couple Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_10_bond_duration_trap",
            "headline": "2022 taught me the hard way that long bonds are not safe cash.",
            "lead": "When rates jumped fast, 20-year bond funds fell right beside stocks. Short 0 to 3 month T-Bills barely budged. I keep bill cash ultra-short now. How long is your bond duration?",
            "go_t_slug": "/go/t-tladder",
            "reply_note": "Here is our short T-Bill ladder vs SGOV comparison worksheet: https://truthofmarket.com/go/t-tladder Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_11_tax_bracket_withdrawal_order",
            "headline": "Drawing taxable, 401(k), and Roth in the wrong order stings.",
            "lead": "Before age 73 RMDs begin, blending accounts calmly can cut lifetime taxes. I used to assume tapping taxable first was always automatic. Which bucket are you drawing first?",
            "go_t_slug": "/go/t-r62",
            "reply_note": "You can test age-62 taxable vs 401(k) withdrawal order on this free sheet: https://truthofmarket.com/go/t-r62 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_12_single_sector_concentration",
            "headline": "Riding one hot chip sector felt easy until I saw its 50% drops.",
            "lead": "In 2000 to 2025 data, unbuffered semis once took 89 months to break even. Pairing growth with healthcare and two years of T-Bills cut that wait way down. What balances your growth?",
            "go_t_slug": "/go/t-smhxlv",
            "reply_note": "Here is the 25-year SMH, XLV, and short Treasury drawdown recovery tool: https://truthofmarket.com/go/t-smhxlv Educational historical data only, not financial advice.",
        },
        {
            "id": "tom_eg_13_early_retirement_bridge",
            "headline": "Retiring at 58 means 84 months of healthcare before Medicare.",
            "lead": "That bridge surprised me more than the mortgage did. One extra pre-tax IRA draw can push ACA premiums up thousands for the year. How are you funding pre-65 care?",
            "go_t_slug": "/go/t-aca58",
            "reply_note": "We put the age-58 to 65 ACA subsidy bridge worksheet here: https://truthofmarket.com/go/t-aca58 Educational retirement study only, not financial advice.",
        },
        {
            "id": "tom_eg_14_reinvestment_dry_powder",
            "headline": "Red market headlines used to make me hover over sell.",
            "lead": "Now I check our 24-month Treasury sleeve first. Knowing two full years of bills are already parked in cash takes the panic out of bad Mondays. What keeps your hands steady?",
            "go_t_slug": "/go/t-crash",
            "reply_note": "Here is the 24-month cash cushion crash survival worksheet I keep bookmarked: https://truthofmarket.com/go/t-crash Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_15_lump_sum_vs_phased_entry",
            "headline": "A friend rolled his 401(k) to an IRA at 56 and lost Rule of 55.",
            "lead": "One form locked up penalty-free access until 59.5. If you leave work at 55 or older, keeping money in that employer plan matters. Did your HR confirm partial draws?",
            "go_t_slug": "/go/t-rule55",
            "reply_note": "You can check the Rule of 55 bridge math before rolling anything over here: https://truthofmarket.com/go/t-rule55 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_16_fixed_vs_flexible_withdrawal",
            "headline": "Trimming travel 10% in down years beats chasing risky yield.",
            "lead": "Rigid annual raises assume markets climb in straight lines. They never do. Pairing flexible guardrails with short Treasuries stretches savings fast. Do you flex spending in red years?",
            "go_t_slug": "/go/t-swr",
            "reply_note": "Here is our safe withdrawal rate crash stress tester: https://truthofmarket.com/go/t-swr Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_17_property_tax_annual_lumpy_bills",
            "headline": "Property tax and insurance bills ambushed my spring budget.",
            "lead": "Monthly sheets look neat until two $4,000 bills hit in April and October. I hold one year of lumpy bills in short T-Bills outside equities. How do you park annual bills?",
            "go_t_slug": "/go/t-tladder",
            "reply_note": "You can map a staggered short T-Bill cash ladder on this free worksheet: https://truthofmarket.com/go/t-tladder Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_18_one_page_crash_checklist",
            "headline": "Nobody opens a six-tab spreadsheet during a 25% crash.",
            "lead": "I trimmed our plan down to one printed sheet inside our desk binder. Target split, T-Bill floor, and green-quarter refills. Could your spouse run your setup in five minutes?",
            "go_t_slug": "/go/t-tools",
            "reply_note": "All 20 one-page retirement math tools live here with no login wall: https://truthofmarket.com/go/t-tools Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_19_roth_conversion_quiet_years",
            "headline": "Ages 62 to 72 are the quietest tax years most retirees get.",
            "lead": "Once age 73 RMDs start, the IRS sets the pace instead of you. Small November Roth conversions calm later brackets if paid from outside cash. Using your gap years?",
            "go_t_slug": "/go/t-roth62",
            "reply_note": "Here is our age-62 Roth conversion ladder planner before age-73 RMDs: https://truthofmarket.com/go/t-roth62 Educational tax math only, not financial advice.",
        },
        {
            "id": "tom_eg_20_cash_ladder_maturity_spacing",
            "headline": "Staggering 3-month and 6-month T-Bills made cash feel routine.",
            "lead": "Every quarter another rung lands in checking with zero stock sales. No guessing rates, no brokerage sweep pennies. Do you prefer a direct T-Bill ladder or SGOV?",
            "go_t_slug": "/go/t-tladder",
            "reply_note": "We put the direct T-Bill ladder vs SGOV ETF comparison right here: https://truthofmarket.com/go/t-tladder Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_21_volatility_drag_math",
            "headline": "Two funds averaging 8% can still finish decades apart.",
            "lead": "Wild drops hurt compounding once monthly withdrawals start. True story. Adding healthcare ballast and two years of T-Bills narrows the troughs fast. What drop feels ok?",
            "go_t_slug": "/go/t-smhxlv",
            "reply_note": "You can check 25-year drawdown depth and recovery months side by side here: https://truthofmarket.com/go/t-smhxlv Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_22_inflation_adjusted_bucket_refill",
            "headline": "My rule for refilling cash is simple: green quarters only.",
            "lead": "While stocks sit below prior highs, I spend down our T-Bill sleeve and leave shares alone. Refilling only after rebounds stops bottom-tick sales. When do you top up cash?",
            "go_t_slug": "/go/t-crash",
            "reply_note": "Test how a green-quarter refill buffer behaves in early bear markets here: https://truthofmarket.com/go/t-crash Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_23_emergency_home_repair_sleeve",
            "headline": "Replacing an $18,000 roof in a 25% slump hurts twice.",
            "lead": "Selling battered shares to pay a roofer locks in losses for good. I carved out a separate home-repair T-Bill reserve outside our income pool. Do you separate house cash?",
            "go_t_slug": "/go/t-swr",
            "reply_note": "Check how surprise lump sums affect 30-year withdrawal survival here: https://truthofmarket.com/go/t-swr Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_24_semi_annual_calm_review",
            "headline": "Deleting the ticker app off my phone saved me two bad trades.",
            "lead": "Checking balances twice a year keeps my head clear. Daily red arrows feel urgent even when a 25-year plan has not budged. How often do you actually log in?",
            "go_t_slug": "/go/t-tools",
            "reply_note": "If you prefer calm quarterly math over daily ticker noise, our 20 worksheets are here: https://truthofmarket.com/go/t-tools Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_25_azulwells_40k_cash_buffer",
            "headline": "On $40K/yr retired: is two years of cash enough, or five?",
            "lead": "Too little forces bottom-tick sales. Five years idle in low-yield cash quietly loses ground to inflation. I landed right near 24 months in T-Bills. Where did you settle?",
            "go_t_slug": "/go/t-sweep",
            "reply_note": "Here is the cash-buffer sizing and sweep-drag worksheet I used: https://truthofmarket.com/go/t-sweep Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_26_sweep_vs_sgov_cash_drag",
            "headline": "Most retirees miss the default cash sweep on page three.",
            "lead": "Leaving $100K at 0.01% earns ten bucks while short T-Bills track current yields. Five minutes of cleanup fixes a quiet leak every year. When did you last check yours?",
            "go_t_slug": "/go/t-sweep",
            "reply_note": "You can calculate your exact annual sweep drag in 60 seconds here: https://truthofmarket.com/go/t-sweep Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_27_irmaa_one_dollar_cliff",
            "headline": "Crossing a Medicare IRMAA line by $1 costs you all year.",
            "lead": "Unlike tax brackets, IRMAA works like a hard cliff with a two-year lookback. Your 2024 return sets what you pay in 2026. Checked your MAGI room before December 31?",
            "go_t_slug": "/go/t-irmaa",
            "reply_note": "Check the CMS 2026 Medicare IRMAA bracket cliffs with zero login here: https://truthofmarket.com/go/t-irmaa Educational tax math only, not financial advice.",
        },
        {
            "id": "tom_eg_28_property_sale_age_63_irmaa",
            "headline": "Selling a home or rental at 63 can spike Medicare at 65.",
            "lead": "That two-year lookback surprises downsizers every fall. Married primary sales get $500K exempt, singles $250K, rentals zero. Did you factor Medicare into your sale year?",
            "go_t_slug": "/go/t-irmaa63",
            "reply_note": "Model how an age-63 home or rental sale hits Medicare IRMAA at 65 here: https://truthofmarket.com/go/t-irmaa63 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_29_ss_62_vs_67_breakeven",
            "headline": "I ran our Social Security breakeven for 62 vs 67 last night.",
            "lead": "Waiting lifts the check roughly 43%, and breakeven landed near age 79. Still, claiming early can spare stocks during an age-63 slump. Which age feels right for you?",
            "go_t_slug": "/go/t-ss2",
            "reply_note": "Run your own age 62 vs 67 Social Security breakeven math here: https://truthofmarket.com/go/t-ss2 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_30_ss_62_vs_67_vs_70_survivor",
            "headline": "Waiting from 62 to 70 lifts the higher check by 76%.",
            "lead": "For married couples, that bigger check acts like longevity insurance for whoever lives longest. A T-Bill bridge made the wait feel realistic. Checked the survivor payout?",
            "go_t_slug": "/go/t-ss3",
            "reply_note": "Compare age 62, 67, and 70 checks alongside survivor income here: https://truthofmarket.com/go/t-ss3 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_31_roth_12_vs_22_headroom",
            "headline": "Converting $15K too much in December hits taxes and IRMAA.",
            "lead": "The step from 12% to 22% is ten full points. I leave at least $2,000 below the cliff for surprise year-end fund dividends. Do you check dividends before converting?",
            "go_t_slug": "/go/t-rothb",
            "reply_note": "Estimate your exact 12% vs 22% Roth conversion headroom and IRMAA buffer here: https://truthofmarket.com/go/t-rothb Educational tax math only, not financial advice.",
        },
        {
            "id": "tom_eg_32_retire_62_bridge_300k",
            "headline": "Spending $60K/yr from 62 to 67 takes $300K of bridge cash.",
            "lead": "Writing that figure down changed how we ordered our accounts. Blending taxable cash with 401(k) draws kept brackets flat while Social Security grew. How long is your bridge?",
            "go_t_slug": "/go/t-r62",
            "reply_note": "Model your age-62 to 67 401(k) and bridge cash withdrawal order here: https://truthofmarket.com/go/t-r62 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_33_pension_lump_sum_vs_annuity",
            "headline": "Pension lump sum vs monthly check gave me sleepless nights.",
            "lead": "The lump sum looks huge until you price what a 100% spousal survivor check replaces at age 85. Checking the implied rate settled our debate fast. Which way did you lean?",
            "go_t_slug": "/go/t-pension",
            "reply_note": "Compare a pension lump sum against monthly lifetime and survivor checks here: https://truthofmarket.com/go/t-pension Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_34_medicare_not_zero_10k",
            "headline": "Medicare starts at 65, not at zero dollars a year.",
            "lead": "Add Part B, Part D, Medigap, dental, and vision, and a couple easily spends $10K a year right away. Leaving healthcare blank creates a shock. What is your yearly estimate?",
            "go_t_slug": "/go/t-health",
            "reply_note": "Project your post-65 couple healthcare budget over 20 years here: https://truthofmarket.com/go/t-health Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_35_rmd_divisor_73_to_85",
            "headline": "IRS RMD rates nearly double between age 73 and age 85.",
            "lead": "At 73 the divisor sits at 26.5, roughly 3.77%. By 85 it drops to 16.0, pushing forced draws to 6.25%. Trimming a big IRA in your 60s softens that jump. Projected age 85 yet?",
            "go_t_slug": "/go/t-rmd",
            "reply_note": "Project age 73 to 85 RMD streams and Treasury buffers on this free page: https://truthofmarket.com/go/t-rmd Educational IRS math only, not financial advice.",
        },
        {
            "id": "tom_eg_36_aca_same_65k_different_magi",
            "headline": "Same $65K spending at 60. Totally different health bills.",
            "lead": "Pulling all $65K from a pre-tax IRA pushes MAGI sky-high. Mixing taxable cash basis and Roth principal protects ACA subsidies until 65. Built a taxable bridge yet?",
            "go_t_slug": "/go/t-aca58",
            "reply_note": "Compare how account draw order shifts ACA MAGI before age 65 here: https://truthofmarket.com/go/t-aca58 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_37_rule55_partial_check",
            "headline": "Before retiring at 56, I asked our 401(k) plan one question.",
            "lead": "Does it allow partial monthly Rule of 55 draws, or lump-sum only? Some plans force an all-or-nothing payout, wrecking the tax math. Always check in writing first. Have you asked?",
            "go_t_slug": "/go/t-rule55",
            "reply_note": "Run the Rule of 55 bridge checklist and withdrawal math here: https://truthofmarket.com/go/t-rule55 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_38_one_pct_fee_28pct_drag",
            "headline": "A 1% annual fee sounds tiny until you run it 25 years.",
            "lead": "Compounded out, that single percent can eat roughly a quarter of a retiree's ending nest egg. Knowing every basis point beats hoping returns cover it. Added up your fees lately?",
            "go_t_slug": "/go/t-swr",
            "reply_note": "Test how annual fees and bear-market withdrawals affect your 30-year runway here: https://truthofmarket.com/go/t-swr Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_39_limit_orders_930am",
            "headline": "I never place an ETF trade right after the 9:30 AM open.",
            "lead": "Overnight orders collide for fifteen minutes and sector bid-ask spreads widen fast. Waiting until 9:45 AM with a calm limit order costs nothing. Do you use limit orders?",
            "go_t_slug": "/go/t-smhxlv",
            "reply_note": "See the 25-year SMH, XLV, and T-Bill rebalance study we follow here: https://truthofmarket.com/go/t-smhxlv Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_40_downsizing_two_year_widow_window",
            "headline": "The $500K married home exclusion shrinks after two years.",
            "lead": "A surviving spouse keeps the full $500K only if the house sells within two years of the loss. Later it drops to $250K, and excess gains can hit IRMAA. Worth noting down early?",
            "go_t_slug": "/go/t-irmaa63",
            "reply_note": "Check the $500K vs $250K home sale exclusion and Medicare IRMAA timing here: https://truthofmarket.com/go/t-irmaa63 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_41_lost_decade_2000_2010",
            "headline": "US large stocks sat nearly flat for ten years after 2000.",
            "lead": "Anyone retiring in 2000 with zero cash cushion learned that long averages do not pay Tuesday's bills. Short T-Bills plus healthcare kept withdrawals alive. Tested a 2000 start?",
            "go_t_slug": "/go/t-4pct",
            "reply_note": "Stress-test a Year-1 bear market start like 2000 on this free 4% rule page: https://truthofmarket.com/go/t-4pct Educational historical study only, not financial advice.",
        },
        {
            "id": "tom_eg_42_widow_rmd_same_ira_half_bracket",
            "headline": "The quietest tax trap in retirement is the widow penalty.",
            "lead": "The IRA stays almost the same size after one spouse passes, so RMDs stay high while 12% and 22% brackets get cut in half. Joint Roth conversions in our 60s help. Planning for it?",
            "go_t_slug": "/go/t-couple",
            "reply_note": "Run the married vs single survivor tax bracket squeeze sheet here: https://truthofmarket.com/go/t-couple Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_43_pay_roth_tax_from_outside_cash",
            "headline": "Withholding tax from a Roth conversion shrinks compounding.",
            "lead": "I keep taxable cash ready each fall so 100% of converted IRA dollars land inside the Roth. Small habit, big difference twenty years later. Paying tax from outside cash?",
            "go_t_slug": "/go/t-rothb",
            "reply_note": "Check your annual Roth conversion headroom and outside-cash tax estimate here: https://truthofmarket.com/go/t-rothb Educational tax math only, not financial advice.",
        },
        {
            "id": "tom_eg_44_target_date_fund_single_bucket",
            "headline": "Target-date funds are handy at 45, tricky during withdrawals.",
            "lead": "Selling a blended fund during a crash automatically sells stocks and bonds together at the bottom. A separate 24-month T-Bill sleeve lets you pull cash cleanly. Still using one?",
            "go_t_slug": "/go/t-crash",
            "reply_note": "Compare blended forced sales against a dedicated 24-month T-Bill sleeve here: https://truthofmarket.com/go/t-crash Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_45_five_year_roth_clock_check",
            "headline": "Each Roth conversion has its own five-year clock under 59.5.",
            "lead": "Early retirees building a ladder need to log every annual rung so penalty rules never surprise them. One plain dated sheet in a folder works wonders. Tracking rungs by year?",
            "go_t_slug": "/go/t-roth62",
            "reply_note": "Map your Roth conversion ladder rungs and timing rules on this free page: https://truthofmarket.com/go/t-roth62 Educational study only, not financial advice.",
        },
        {
            "id": "tom_eg_46_yield_chasing_principal_loss",
            "headline": "A 10% yield means little when the share price drops 20%.",
            "lead": "I watched neighbors chase covered-call funds right into shrinking principal. Total return plus two years of boring short Treasuries treats us far better. Ever regret chasing yield?",
            "go_t_slug": "/go/t-div",
            "reply_note": "Test dividend yield traps vs a total-return cash cushion here: https://truthofmarket.com/go/t-div Educational historical data only, not financial advice.",
        },
        {
            "id": "tom_eg_47_year_end_mutual_fund_cap_gains",
            "headline": "December mutual fund payouts can quietly bust an IRMAA line.",
            "lead": "Even without selling a share, taxable capital-gain payouts count toward MAGI. Checking November estimates saved us from a surcharge last winter. Check yours before Thanksgiving?",
            "go_t_slug": "/go/t-irmaa",
            "reply_note": "Check your remaining 2026 Medicare IRMAA MAGI headroom here: https://truthofmarket.com/go/t-irmaa Educational tax math only, not financial advice.",
        },
        {
            "id": "tom_eg_48_couple_ten_year_solo_horizon",
            "headline": "One spouse in a retired couple often lives ten years alone.",
            "lead": "That fact convinced me to simplify our accounts while we are both sharp. Plain T-Bill buffer, few tickers, written steps in one binder. Could your partner run yours calmly?",
            "go_t_slug": "/go/t-couple",
            "reply_note": "Stress-test a 10-year surviving spouse cash-flow horizon here: https://truthofmarket.com/go/t-couple Educational study only, not financial advice.",
        },
    ],
    "KFG": [
        {
            "id": "kfg_eg_01_age_in_months_shift",
            "headline": "Two 8-year-olds born 11 months apart belong on completely different US CDC lines",
            "lead": "Comparing a child only by grade level hides nearly a full year of normal growth. Plotting exact age-in-months on public US CDC 2000 charts takes 30 seconds.",
        },
        {
            "id": "kfg_eg_02_velocity_vs_single_dot",
            "headline": "One height number is a snapshot; 6-month growth speed tells the real story",
            "lead": "Before adolescence, many children grow roughly 2 to 2.5 inches per year along a steady curve. Tracking two consecutive readings reveals curve shifts far earlier than one checkup.",
        },
        {
            "id": "kfg_eg_03_evening_vs_morning_height",
            "headline": "Measuring your child at night can look up to half an inch shorter than morning",
            "lead": "Spinal discs compress naturally across the day from standing and play. Always measure barefoot against a flat wall at the same morning hour every 6 months.",
        },
        {
            "id": "kfg_eg_04_midparental_wide_band",
            "headline": "The classic Mom and Dad height formula leaves a 6.6-inch total spread",
            "lead": "Because the standard mid-parental estimate swings roughly plus or minus 3.3 inches, tracking your child's own US CDC 2000 curve matters far more than one static number.",
        },
        {
            "id": "kfg_eg_05_bone_age_remaining_runway",
            "headline": "Why two 10-year-olds of the exact same height can finish 4 inches apart",
            "lead": "Skeletal maturity can run 1 to 2 years ahead of or behind calendar age, changing how many growing years remain. Check your child's free 30s US CDC 2000 baseline first.",
        },
        {
            "id": "kfg_eg_06_deep_sleep_hormone_window",
            "headline": "Consistent early bedtimes support the deepest nightly growth-hormone pulses",
            "lead": "Irregular weekend sleep schedules break slow-wave sleep timing more than parents realize. Keeping weekday and weekend lights-out within 45 minutes protects nightly recovery.",
        },
        {
            "id": "kfg_eg_07_morning_sunlight_circadian",
            "headline": "10 minutes of morning outdoor light helps kids fall asleep faster at 9 PM",
            "lead": "Daylight anchors the circadian clock so melatonin rises naturally before bedtime. Simple daily habits outperform pricey height gummies with zero proven benefit.",
        },
        {
            "id": "kfg_eg_08_protein_breakfast_habit",
            "headline": "A protein-rich breakfast supports steady energy and bone-building nutrition",
            "lead": "Eggs, yogurt, beans, or fish give growing kids amino acids without relying on sugary cereals or unproven supplement ads. Pair daily food basics with 6-month CDC tracking.",
        },
        {
            "id": "kfg_eg_09_jump_impact_bone_density",
            "headline": "20 minutes of jump rope or basketball gives growing bones healthy mechanical load",
            "lead": "Weight-bearing play stimulates bone strength far better than sitting through extra screen time. Track height trends every 6 months on US CDC 2000 charts in 30 seconds.",
        },
        {
            "id": "kfg_eg_10_growth_curve_crossing_lines",
            "headline": "When does a percentile line drop deserve a calm pediatric checkup question?",
            "lead": "Staying steadily at the 25th percentile is often completely normal, whereas crossing two major percentile lines downward is worth noting for your pediatrician.",
        },
        {
            "id": "kfg_eg_11_puberty_spurt_timing_gap",
            "headline": "Early bloomers look tallest in 4th grade; late bloomers often catch up in high school",
            "lead": "Peak height velocity arrives years earlier for some children than others. Recording exact age-in-months percentiles keeps parents calm during middle-school shifts.",
        },
        {
            "id": "kfg_eg_12_shoe_size_early_clue",
            "headline": "Sudden shoe-size jumps often arrive months before a visible height spurt",
            "lead": "Hands and feet typically accelerate slightly ahead of long leg bones. Logging semi-annual wall measurements alongside US CDC 2000 percentiles captures the full curve.",
        },
        {
            "id": "kfg_eg_13_posture_wall_alignment",
            "headline": "Slouched desk posture can hide nearly an inch of height on measurement day",
            "lead": "Heels, hips, and shoulder blades lightly touching the wall with eyes level gives a repeatable reading. Save our free 2-page US CDC 2000 Sample PDF for your next home check.",
        },
        {
            "id": "kfg_eg_14_seasonal_growth_rhythm",
            "headline": "Many children add slightly more height in spring and summer than in winter",
            "lead": "Longer daylight, outdoor movement, and sleep patterns can create natural seasonal waves. Reviewing 12-month annualized speed smooths out short-term noise.",
        },
        {
            "id": "kfg_eg_15_siblings_different_curves",
            "headline": "Same parents, same kitchen table, yet siblings follow totally different growth curves",
            "lead": "Genetics reshuffles across every child, making individual US CDC 2000 tracking far more useful than sibling comparisons. Run a free 30-second percentile check anytime.",
        },
        {
            "id": "kfg_eg_16_screen_blue_light_bedtime",
            "headline": "Turning off bright tablets 60 minutes before bed protects deep sleep timing",
            "lead": "Late-night blue light delays melatonin release in school-age kids. Calm reading lamps and consistent sleep times support natural overnight recovery.",
        },
        {
            "id": "kfg_eg_17_hydration_and_calcium_foods",
            "headline": "Whole foods rich in calcium and vitamin D beat expensive height powders",
            "lead": "Milk, fortified yogurt, leafy greens, and safe outdoor sunshine cover everyday bone-building nutrients with zero supplement hype.",
        },
        {
            "id": "kfg_eg_18_pediatric_visit_prep_sheet",
            "headline": "Bring 3 dated height measurements to your next pediatric checkup",
            "lead": "Walking in with exact age-in-months readings and annual growth speed turns a rushed 5-minute visit into a clear, calm conversation. Get your free 30s US CDC 2000 summary.",
        },
        {
            "id": "kfg_eg_19_backpack_weight_posture",
            "headline": "Heavy school backpacks over 10% of body weight strain kids' posture every afternoon",
            "lead": "Adjusting both straps snugly and clearing unused binders each Sunday keeps shoulders upright. Pair healthy daily posture with 6-month US CDC 2000 height tracking.",
        },
        {
            "id": "kfg_eg_20_barefoot_wall_ruler_book",
            "headline": "Use a flat hardcover book instead of a pencil tilt when marking wall height",
            "lead": "A slight upward angle on a pencil can skew a home measurement by half an inch and distort annual growth speed. Consistent technique makes every 6-month check reliable.",
        },
        {
            "id": "kfg_eg_21_desk_chair_foot_support",
            "headline": "Feet dangling off a tall homework chair pull a child's spine into a slump",
            "lead": "Adding a simple footrest and eye-level book stand protects alignment during long study hours. Track steady growth curves every 6 months on US CDC 2000 charts.",
        },
        {
            "id": "kfg_eg_22_sugar_drinks_evening_sleep",
            "headline": "Late afternoon soda or sweet snacks can fragment deep sleep hours later",
            "lead": "Swapping evening sugar for water and protein-rich dinners supports steadier overnight rest. Save the free 2-page US CDC 2000 Sample PDF to track habits alongside height.",
        },
        {
            "id": "kfg_eg_23_sports_recovery_rest_days",
            "headline": "Youth athletes need full rest days and 9 to 10 hours of sleep to recover well",
            "lead": "Back-to-back late tournaments without recovery wear down growing bodies. Balancing active play with sleep consistency supports healthy year-round growth velocity.",
        },
        {
            "id": "kfg_eg_24_percentile_not_school_grade",
            "headline": "A 30th percentile child is not failing a test; steady curve tracking is what counts",
            "lead": "Percentiles describe normal spread across 100 peers of the exact same age in months, not a pass-fail score. Run a calm 30-second US CDC 2000 baseline check anytime.",
        },
        {
            "id": "kfg_eg_25_before_300_xray_cdc2000",
            "headline": "Before a $300 X-Ray: Your Child's CDC 2000 Percentile?",
            "lead": "Plot exact age-in-months on public US CDC 2000 reference charts before scheduling extra clinic tests. Run a Free 30s check and save the 2-Page Sample PDF. Not medical advice.",
        },
        {
            "id": "kfg_eg_26_off_33in_parent_formula",
            "headline": "Off ±3.3 in? Where's Your Child on CDC 2000?",
            "lead": "The classic Mom and Dad height formula spans a 6.6-inch band, while exact-month US CDC 2000 curves plus 6-month velocity show real trend stability. Free 30s check + 2-Page Sample PDF. Not medical advice.",
        },
    ],
    "GBA": [
        {
            "id": "gba_eg_01_nisa_1800_lifetime_rule",
            "headline": "新NISA生涯1,800万円を活かす鍵は「暴落年に売らない順序」にあります",
            "lead": "成長投資枠1,200万円・つみたて投資枠600万円（年間360万円）の非課税メリットも、急落時の狼狽売りで大きく目減りします。25年データで30秒確認と無料2p PDFをチェック。",
        },
        {
            "id": "gba_eg_02_drawdown_40_recovery_67",
            "headline": "株価が40%下がると元値へ戻すには+67%の上昇が必要です",
            "lead": "老後の取り崩し期に底値で口数を減らすと回復力がさらに落ちます。生活費24ヶ月分の個人向け国債・安全資金を別枠で持つ設計が効きます。",
        },
        {
            "id": "gba_eg_03_sequence_risk_first_5yrs",
            "headline": "老後資産の寿命を決めるのは平均利回りより「退職直後5年の相場」です",
            "lead": "同じ平均リターンでも、取り崩し初期に暴落が来ると資産の減り方が大きく変わります。25年データ30秒確認で安全クッションの目安を点検できます。",
        },
        {
            "id": "gba_eg_04_gov_bond_vs_bank_idle",
            "headline": "生活防衛資金を個人向け国債と預金に分けるだけで暴落時の安心感が変わります",
            "lead": "値動きの大きい株式100%でもなく、インフレに弱い現金100%でもない中間設計が50代・60代の現実解です。",
        },
        {
            "id": "gba_eg_05_smh_xlv_defense_balance",
            "headline": "成長セクターとディフェンシブ資産を組み合わせると最大下落幅を抑えられます",
            "lead": "半導体のような高成長資産にヘルスケアや安全資金を組み合わせることで、急落局面でも持ち続けやすい比率を作れます。",
        },
        {
            "id": "gba_eg_06_taxable_first_nisa_last",
            "headline": "老後の取り崩しは「特定口座から先・新NISAは後」が非課税効果を伸ばします",
            "lead": "非課税で複利が働く新NISA（生涯1,800万円）をできるだけ長く残す順序を事前に決めておくと、相場変動時にも迷いません。",
        },
        {
            "id": "gba_eg_07_inflation_2pct_10yr_impact",
            "headline": "年2%の物価上昇が続くと現金1,000万円の実質価値は10年で約820万円になります",
            "lead": "元本割れを避けるために全額預金へ置くと、静かに購買力が削られます。24ヶ月分の安全資金と運用資産の役割分担が大切です。",
        },
        {
            "id": "gba_eg_08_pension_bridge_60_to_65",
            "headline": "60歳から65歳の年金開始までの5年間は取り崩しリスクが最も高い時期です",
            "lead": "収入が一時的に減るつなぎ期間に暴落が重なっても株を売らずに済むよう、先に生活費クッションを確保する設計が安心です。",
        },
        {
            "id": "gba_eg_09_fx_shock_yen_buffer",
            "headline": "米国株と円高が同時に起きても慌てないための「円建て24ヶ月クッション」",
            "lead": "外貨建て資産は株価と為替の二重変動を受けます。当面の生活費を円建ての安全資産で確保しておけば、円高局面での売却を避けられます。",
        },
        {
            "id": "gba_eg_10_fixed_rate_vs_fixed_yen",
            "headline": "定額取り崩しと定率取り崩しを組み合わせると資産枯渇リスクが下がります",
            "lead": "下落年だけ取り崩し額を1割抑えるルールを決めておけば、25年〜30年の長期運用での耐久力が大きく改善します。",
        },
        {
            "id": "gba_eg_11_rebalance_written_rule",
            "headline": "暴落ニュースを見る前に「年1回のリバランス基準」を紙1枚に決めておく",
            "lead": "相場が荒れてから判断すると感情に流されがちです。平常時に目標比率を30秒で確認し、無料2p PDFを手元に残しておきましょう。",
        },
        {
            "id": "gba_eg_12_medical_care_separate_reserve",
            "headline": "医療・介護の予備費は投資口座と完全に分けて管理するのが鉄則です",
            "lead": "急な出費で株式を売却せずに済む別口座の予備費があると、新NISAの長期運用を腰を据えて続けられます。",
        },
        {
            "id": "gba_eg_13_lump_sum_retirement_pacing",
            "headline": "退職金を一括投資する前にまず生活費24ヶ月分を安全枠へ隔離する理由",
            "lead": "まとまった資金ほど開始直後の下落が心理的負担になります。守りの資金を先に確定させると落ち着いて配分できます。",
        },
        {
            "id": "gba_eg_14_annual_360_cap_discipline",
            "headline": "新NISA年間360万円枠は無理に満額埋めず「続けられる比率」が最優先です",
            "lead": "生活防衛資金を削って満額を急ぐと、急落時に途中で手放す原因になります。家計の余力と24ヶ月クッションを先に確かめましょう。",
        },
        {
            "id": "gba_eg_15_two_stage_crash_rule",
            "headline": "急落時に「売らない」だけでなく「どこから生活費を出すか」まで決めていますか？",
            "lead": "安全資金24ヶ月分から先に引き出し、相場回復後に補充する2段階ルールなら、暴落中でも暮らしのリズムを守れます。",
        },
        {
            "id": "gba_eg_16_spouse_asset_handover_clarity",
            "headline": "家族が見ても30秒でわかるシンプルな配分設計が老後資産を守ります",
            "lead": "銘柄数を増やしすぎると管理や引き継ぎが難しくなります。成長・守り・安全資金の3区分なら家族とも方針を共有しやすくなります。",
        },
        {
            "id": "gba_eg_17_dividend_alone_drawdown_gap",
            "headline": "高配当株だけでも景気後退期の減配リスクには安全資金クッションが必要です",
            "lead": "配当収入に加えて24ヶ月分の安全資金を備えておけば、一時的な減配があっても生活費の不足を防げます。",
        },
        {
            "id": "gba_eg_18_25yr_data_calm_check",
            "headline": "25年分の過去データで見ると「暴落を耐えた後の回復期」が成果の大半を作ります",
            "lead": "市場から退場しない設計こそが最大の防御です。新NISAと個人向け国債の安全比率を25年データで30秒確認できます。",
        },
        {
            "id": "gba_eg_19_volatility_drag_compounding",
            "headline": "同じ平均リターンでも値動きが大きい資産ほど長期の複利効率は下がります",
            "lead": "大きな下落を小さく抑えるほど、その後の回復スピードは早くなります。成長資産と防御資産・安全資金の3区分で波を穏やかに整えましょう。",
        },
        {
            "id": "gba_eg_20_annual_lumpy_tax_buffer",
            "headline": "固定資産税や車検など年1回の大型出費は投資口座と分けて確保しておく",
            "lead": "毎月の生活費だけを計算すると、季節ごとのまとまった出費で相場下落中に取り崩す原因になります。12ヶ月〜24ヶ月の安全枠で備えましょう。",
        },
        {
            "id": "gba_eg_21_cash_refill_green_quarters",
            "headline": "安全資金24ヶ月分の補充は「相場が回復した年」だけに行うルールが有効です",
            "lead": "下落年に株式を売らず、好調な年に利益の一部を安全枠へ移すだけで、取り崩し期の精神的な余裕が大きく変わります。",
        },
        {
            "id": "gba_eg_22_tsumitate_600_steady_core",
            "headline": "新NISAつみたて投資枠600万円と成長投資枠1,200万円は役割を分けると迷いません",
            "lead": "生涯1,800万円の非課税枠を長期の土台にしつつ、生活防衛資金を別枠で保つことで、急落ニュースでも積立を続けやすくなります。",
        },
        {
            "id": "gba_eg_23_semi_annual_calm_review",
            "headline": "老後資産の点検は毎日の値動きではなく「年2回の比率確認」で十分です",
            "lead": "日々のニュースに反応すると高値買い・安値売りになりがちです。半年ごとに25年データ30秒確認と無料2p PDFで方針を見直しましょう。",
        },
        {
            "id": "gba_eg_24_retirement_house_repair_reserve",
            "headline": "60代以降の住宅修繕費を別枠で確保すると新NISAの長期運用が崩れません",
            "lead": "予定外の修繕費と相場下落が重なると資産寿命が一気に縮みます。個人向け国債などの安全資金と運用資金を明確に分けて管理しましょう。",
        },
        {
            "id": "gba_eg_25_fuyuko_3_35pct_rule",
            "headline": "65歳出口: 定額vs定率、差は?",
            "lead": "3〜3.5%ルールや65歳時点の4:6配分で暴落時に無リスク資産へ切り替える手順を事前に確認しておくと安心です。25年データ30秒確認＋無料2p要約PDF（投資助言ではありません）。",
        },
        {
            "id": "gba_eg_26_50s_nisa_crash_50pct",
            "headline": "50代新NISA、暴落-50%なら?",
            "lead": "急落局面で株を底値売却しないよう生活費24ヶ月分の安全資金と取り崩し順序を平常時に点検しましょう。25年データ30秒確認＋無料2p要約PDF（投資助言ではありません）。",
        },
        {
            "id": "gba_eg_27_fuyuko_65_40_60_crash_switch",
            "headline": "65歳4:6・5:5配分、暴落時の切替手順",
            "lead": "65歳時点で新NISAの株式と個人向け国債など無リスク資産を4:6・5:5に整え、暴落年は無リスク枠から取り崩す手順を平常時に確認しましょう。25年データ30秒確認（投資助言ではありません）。",
        },
        {
            "id": "gba_eg_28_fuyuko_5man_gap_fixed_vs_rate",
            "headline": "65歳で月5万円不足：定額vs定率",
            "lead": "年金と生活費の差・月5万円を新NISAから補うとき、定額と定率3〜3.5%で暴落後の資産寿命がどう変わるか25年データで30秒確認できます（投資助言ではありません）。",
        },
    ],
}


def _clean_bsky_source_text(raw: str, lang: str) -> str:
    txt, _ = scrub_ai_slop(str(raw or ""), lang=lang, max_em_dashes=0, is_html=False)
    txt = FORBIDDEN_LINK_RE.sub("", txt.replace("—", " - ")).strip()
    txt = txt.replace("…", "").replace("...", "").strip()
    txt = HASHTAG_RE.sub("", txt).strip()
    return txt


# [PROMO-SAMPLE-PILOT-03-REV] Exact 1:1 TOM Topic -> Wave 2 Editorial Paper Chart Mapping
# Eliminates generic copy-paste 3-row card ("100% Brokerage Sweep Cash / Classic 60/40 / Tech")
# across mismatched TOM posts (e.g., ages 62-72 Roth/tax). Only topics with an exact matched
# Wave 2 paper chart (`pins_20/tom_w2_*.png`) attach a 1200x675 editorial card; all other TOM
# Bluesky posts publish cleanly as text-only (no image attached, zero uploadBlob).
TOM_WAVE2_PIN_CARD_SPECS: Dict[str, Dict[str, Any]] = {
    "tom_w2_p01_couple-retirement-longevity-gap-planner.png": {
        "eyebrow": "COUPLE LONGEVITY MATH  |  AGE 65+",
        "headline": "One Spouse Often Lives Eight to Twelve Years Alone",
        "rows": [
            ("Solo Survivor Horizon", "8 to 12 years", "Typical surviving spouse span"),
            ("Standard Deduction", "Cut by 50%", "Filing shifts from joint to single"),
            ("Social Security", "One check stops", "Only the higher benefit continues"),
        ],
    },
    "tom_w2_p02_first-year-crash-survival.png": {
        "eyebrow": "SEQUENCE RISK  |  SAME 7% AVERAGE",
        "headline": "Same 7% Return. Two Very Different Outcomes.",
        "rows": [
            ("Late Crash (Yr 20)", "Starts positive", "Surplus intact across 25 years"),
            ("Early Crash (No Cash)", "-25% in Year 1", "Monthly draws deplete early"),
            ("Early + 24m T-Bills", "-25% in Year 1", "Zero forced equity sales"),
        ],
    },
    "tom_w2_p03_medicare-irmaa-property-sale-63.png": {
        "eyebrow": "AGE 63 DOWNSIZING  |  TWO-YEAR LOOKBACK",
        "headline": "Selling a Home at 63 Can Spike Medicare at 65",
        "rows": [
            ("Married Primary Home", "$500K exempt", "Excess gain enters IRMAA MAGI"),
            ("Single Primary Home", "$250K exempt", "Billed two years later at age 65"),
            ("Rental Property Sale", "$0 exclusion", "Check gain year before age 63"),
        ],
    },
    "tom_w2_p04_retire-at-58-aca-subsidy-bridge.png": {
        "eyebrow": "EARLY RETIREMENT  |  84-MONTH BRIDGE",
        "headline": "Retiring at 58 Means 84 Months Before Medicare",
        "rows": [
            ("01 Taxable Cash Basis", "0% MAGI added", "Spend short T-Bill principal first"),
            ("02 Pre-Tax IRA Cap", "Protects subsidies", "Extra draws lift ACA premiums"),
            ("03 December Check", "Before Dec 31", "Verify fund dividends early"),
        ],
    },
    "tom_w2_p05_retire-at-62-401k-withdrawal.png": {
        "eyebrow": "AGE 62 EXIT  |  BRIDGE CASH MATH",
        "headline": "Spending $60K a Year at 62 Needs a Clear 401(k) Order",
        "rows": [
            ("Age 62 to 67 Bridge", "60 months", "Covers bills while SS climbs ~30%"),
            ("5-Year Bridge Floor", "$300K planned", "Blends taxable + 401(k) brackets"),
            ("Cash Sleeve Rule", "24m T-Bills", "Pays bills without selling stocks"),
        ],
    },
    "tom_w2_p06_retirement-healthcare-inflation-after-60.png": {
        "eyebrow": "POST-60 MEDICAL COSTS  |  20-YEAR MATH",
        "headline": "Healthcare Compounds Faster Than Groceries",
        "rows": [
            ("At 2.5% General CPI", "$16,386 / yr", "20-yr trend from $10K base"),
            ("At 4.5% Blended Care", "$24,117 / yr", "Part B + Medigap mid-trend"),
            ("At 6.0% Medical Trend", "$32,071 / yr", "More than triples in 20 years"),
        ],
    },
    "tom_w2_p07_rmd-sgov-buffer.png": {
        "eyebrow": "AGE 73 RMD SAFETY  |  SHORT T-BILL SLEEVE",
        "headline": "Never Sell Equities in a Crash to Pay an RMD",
        "rows": [
            ("100% Equities IRA", "Forced sale at -25%", "Locks in bear-market losses"),
            ("0.01% Cash Sweep", "Idle cash drag", "Quietly trails inflation"),
            ("24m T-Bill Sleeve", "Draws cash only", "Equities stay intact to recover"),
        ],
    },
    "tom_w2_p08_roth-conversion-ladder-bracket-estimator.png": {
        "eyebrow": "NOVEMBER TAX MATH  |  BRACKET HEADROOM",
        "headline": "Convert Too Much in December, Pay Twice",
        "rows": [
            ("12% vs 22% Step", "10-point jump", "Measure exact remaining room"),
            ("IRMAA Lookback", "$2,000+ cushion", "Buffer for year-end dividends"),
            ("Outside Cash Tax", "100% into Roth", "Avoid withholding from conversion"),
        ],
    },
    "tom_w2_p09_rule-of-55-401k-bridge.png": {
        "eyebrow": "AGE 55 TO 59.5  |  401(K) ACCESS RULE",
        "headline": "One IRA Rollover at 55 Can Lock Up Your 401(k)",
        "rows": [
            ("Keep in Current 401(k)", "0% penalty", "Penalty-free draws start at 55"),
            ("Roll to IRA Early", "10% penalty", "Rule of 55 vanishes until 59.5"),
            ("Pre-Exit Step", "Ask HR in writing", "Confirm partial monthly draws"),
        ],
    },
    "tom_w2_p10_social-security-62-vs-67-vs-70-breakeven.png": {
        "eyebrow": "SOCIAL SECURITY  |  THREE-AGE MATH",
        "headline": "Age 62 vs 67 vs 70: The +76% Check Math",
        "rows": [
            ("Age 62 (Early)", "70% of FRA", "Permanent -30% reduction"),
            ("Age 67 (FRA)", "100% baseline", "Balanced middle start"),
            ("Age 70 (Max)", "124% (+76% vs 62)", "Highest lifetime survivor check"),
        ],
    },
    "tom_w2_p11_tools-hub-20-calculators.png": {
        "eyebrow": "TRUTH OF MARKET  |  FREE WORKSHEET SUITE",
        "headline": "20 Retirement Stress Tests. Zero Login Walls.",
        "rows": [
            ("01 Crash and Cash Math", "24m T-Bills", "4% bear starts and sweep drag"),
            ("02 Taxes and RMDs", "Ages 55 to 73+", "Roth ladders and Rule of 55"),
            ("03 Medicare and SS", "2026 cliffs", "IRMAA, ACA bridge, 62/67/70"),
        ],
    },
    "tom_w2_p12_smh-fear-greed-discipline-map.png": {
        "eyebrow": "MARKET TEMPERATURE  |  0 TO 100 SCALE",
        "headline": "Replace Headline Panic With a 0 to 100 Rule",
        "rows": [
            ("Above 75 Greed", "Trim drift calmly", "Top up 24m T-Bill bucket"),
            ("25 to 75 Neutral", "Hold written split", "Skip daily cable-news noise"),
            ("Below 25 Fear", "Zero forced sales", "Spend T-Bills while stocks heal"),
        ],
    },
    "tom_w2_p13_rmd-divisor-73-vs-85-jump.png": {
        "eyebrow": "IRS UNIFORM LIFETIME TABLE  |  RMD RATE",
        "headline": "Forced RMD Rates Nearly Double by Age 85",
        "rows": [
            ("Age 73 (Divisor 26.5)", "3.77% / yr", "SECURE 2.0 RMD starting rate"),
            ("Age 80 (Divisor 20.2)", "4.95% / yr", "Compresses pre-tax IRA draws"),
            ("Age 85 (Divisor 16.0)", "6.25% / yr", "Nearly double age-73 rate"),
        ],
    },
    "tom_w2_p14_tbills-24mo-vs-selling-minus25.png": {
        "eyebrow": "BEAR-MARKET BUFFER  |  ZERO FORCED SALES",
        "headline": "24 Months of T-Bills vs Selling Shares at -25%",
        "rows": [
            ("Sell Shares at -25%", "+33% gain needed", "Sold shares never rebound"),
            ("Sell Shares at -40%", "+67% gain needed", "Early draws widen the hole"),
            ("Spend 24m T-Bills", "0 shares sold", "Full equity base stays intact"),
        ],
    },
    "tom_w2_p15_rule-55-partial-withdrawal-checklist.png": {
        "eyebrow": "PRE-EXIT VERIFICATION  |  AGES 55 TO 58",
        "headline": "Three Calls to Make Before Leaving Work at 55",
        "rows": [
            ("01 Partial Draws", "Ask HR in writing", "Some plans force lump-sum only"),
            ("02 Skip IRA Rollover", "Keep in plan", "Rollover cancels Rule of 55"),
            ("03 Separate Old Plans", "Current job only", "Applies to plan left at 55+"),
        ],
    },
    "tom_w2_p16_aca-bridge-taxable-vs-ira-order.png": {
        "eyebrow": "PRE-MEDICARE MAGI  |  ACCOUNT ORDER",
        "headline": "Same $65K Spending. Totally Different MAGI.",
        "rows": [
            ("100% Pre-Tax IRA", "$65,000 MAGI", "Higher annual ACA premiums"),
            ("50% IRA / 50% Cash", "$32,500 MAGI", "Mid marketplace subsidy tier"),
            ("Taxable + Roth Basis", "Low MAGI band", "Lower pre-65 yearly cost"),
        ],
    },
    "tom_w2_p17_widow-tax-penalty-bracket-squeeze.png": {
        "eyebrow": "SURVIVOR TAX SHIFT  |  MARRIED VS SINGLE",
        "headline": "The Silent Widow Tax Bracket Squeeze",
        "rows": [
            ("Married Joint 22% Top", "~$206K ceiling", "Joint bracket headroom in 60s"),
            ("Single Filer 22% Top", "~$103K ceiling", "Brackets shrink ~50% solo"),
            ("Single Filer 12% Top", "~$48K ceiling", "Same IRA RMD taxed higher"),
        ],
    },
    "tom_w2_p18_medicare-not-zero-10k-annual-couple.png": {
        "eyebrow": "AGE 65 REALITY CHECK  |  COUPLE BUDGET",
        "headline": "Medicare Starts at 65, Not at $0",
        "rows": [
            ("Part B, D & Medigap", "$10K/yr floor", "Typical age-65 couple baseline"),
            ("Dental & Vision", "Not in Original", "Needs a dedicated reserve"),
            ("20-Year Inflation", "Faster than CPI", "Budget separate from groceries"),
        ],
    },
    "tom_w2_p19_downsizing-capital-gain-exclusion-table.png": {
        "eyebrow": "DOWNSIZING TIMING  |  SEC. 121 AND IRMAA",
        "headline": "Time a Home Sale Before Single-Filer Cuts In",
        "rows": [
            ("Married (Both Living)", "$500,000 exempt", "Check 2-yr IRMAA lookback"),
            ("Within 2 Yrs of Loss", "$500,000 window", "Surviving spouse clock"),
            ("Single Filer Later", "$250,000 cap", "Excess gain spikes MAGI"),
        ],
    },
    "tom_w2_p20_sunday-10min-3bucket-retirement-map.png": {
        "eyebrow": "THREE-BUCKET ARCHITECTURE  |  CALM RETIREMENT",
        "headline": "One Page. Three Buckets. Zero Daily Panic.",
        "rows": [
            ("Bucket 1: 24m T-Bills", "2 yrs spending", "Pays bills in red weeks"),
            ("Bucket 2: Defensive XLV", "Drawdown cushion", "Ballast in growth slumps"),
            ("Bucket 3: Growth SMH", "Inflation engine", "Compounds untouched long-term"),
        ],
    },
}

# Strict topic_id -> exact Wave 2 pin filename (unmapped TOM topics publish clean text-only!)
TOM_TOPIC_ID_TO_WAVE2_PIN: Dict[str, str] = {
    "tom_eg_01_sequence_first_5yrs": "tom_w2_p02_first-year-crash-survival.png",
    "tom_eg_02_breakeven_drawdown_math": "tom_w2_p14_tbills-24mo-vs-selling-minus25.png",
    "tom_eg_03_three_bucket_cash_rule": "tom_w2_p20_sunday-10min-3bucket-retirement-map.png",
    "tom_eg_04_rmd_age_73_tax_drag": "tom_w2_p07_rmd-sgov-buffer.png",
    "tom_eg_06_healthcare_inflation_gap": "tom_w2_p06_retirement-healthcare-inflation-after-60.png",
    "tom_eg_07_rebalance_band_discipline": "tom_w2_p12_smh-fear-greed-discipline-map.png",
    "tom_eg_09_spousal_survivor_income_drop": "tom_w2_p01_couple-retirement-longevity-gap-planner.png",
    "tom_eg_11_tax_bracket_withdrawal_order": "tom_w2_p05_retire-at-62-401k-withdrawal.png",
    "tom_eg_13_early_retirement_bridge": "tom_w2_p04_retire-at-58-aca-subsidy-bridge.png",
    "tom_eg_14_reinvestment_dry_powder": "tom_w2_p14_tbills-24mo-vs-selling-minus25.png",
    "tom_eg_15_lump_sum_vs_phased_entry": "tom_w2_p09_rule-of-55-401k-bridge.png",
    "tom_eg_18_one_page_crash_checklist": "tom_w2_p11_tools-hub-20-calculators.png",
    "tom_eg_22_inflation_adjusted_bucket_refill": "tom_w2_p02_first-year-crash-survival.png",
    "tom_eg_28_property_sale_age_63_irmaa": "tom_w2_p03_medicare-irmaa-property-sale-63.png",
    "tom_eg_30_ss_62_vs_67_vs_70_survivor": "tom_w2_p10_social-security-62-vs-67-vs-70-breakeven.png",
    "tom_eg_31_roth_12_vs_22_headroom": "tom_w2_p08_roth-conversion-ladder-bracket-estimator.png",
    "tom_eg_32_retire_62_bridge_300k": "tom_w2_p05_retire-at-62-401k-withdrawal.png",
    "tom_eg_34_medicare_not_zero_10k": "tom_w2_p18_medicare-not-zero-10k-annual-couple.png",
    "tom_eg_35_rmd_divisor_73_to_85": "tom_w2_p13_rmd-divisor-73-vs-85-jump.png",
    "tom_eg_36_aca_same_65k_different_magi": "tom_w2_p16_aca-bridge-taxable-vs-ira-order.png",
    "tom_eg_37_rule55_partial_check": "tom_w2_p15_rule-55-partial-withdrawal-checklist.png",
    "tom_eg_40_downsizing_two_year_widow_window": "tom_w2_p19_downsizing-capital-gain-exclusion-table.png",
    "tom_eg_42_widow_rmd_same_ira_half_bracket": "tom_w2_p17_widow-tax-penalty-bracket-squeeze.png",
    "tom_eg_48_couple_ten_year_solo_horizon": "tom_w2_p01_couple-retirement-longevity-gap-planner.png",
}


def resolve_tom_bsky_topic_card_spec(topic_id: str) -> Optional[Dict[str, Any]]:
    """
    Returns the exact Wave 2 paper chart spec ONLY when `topic_id` has a dedicated,
    semantically matched Wave 2 chart. Returns `None` for non-matching topics so TOM
    Bluesky publishes cleanly as text-only instead of slapping on a generic copy-paste card.
    """
    pin_name = TOM_TOPIC_ID_TO_WAVE2_PIN.get(str(topic_id or "").strip())
    if not pin_name:
        return None
    spec = TOM_WAVE2_PIN_CARD_SPECS.get(pin_name)
    if not spec:
        return None
    return {
        "wave2_pin": pin_name,
        "eyebrow": str(spec["eyebrow"]),
        "headline": str(spec["headline"]),
        "rows": list(spec["rows"]),
    }


MAX_BSKY_DUP_FALLBACK_ATTEMPTS: int = 3


def build_social_post_spec(
    div: str,
    platform: str,
    date_str: str = "",
    week_seed: int = 0,
    matrix_db: Optional[Dict[str, Any]] = None,
    bsky_track: str = "card",
    card_out_dir: Path = SOCIAL_CARD_OUT_DIR,
    ledger: Optional[Dict[str, Any]] = None,
    exclude_topic_ids: Optional[set] = None,
    exclude_norm_heads: Optional[set] = None,
) -> Dict[str, Any]:
    """
    Builds a Fail-Closed verified Bluesky (`card` or `reply` track, 0 inline URLs, 1 tag,
    current-law fact guard, zero ellipsis truncation, 14-day duplicate avoidance, dynamic KFG card)
    or X (0 URLs `$0.015` shield + Bio guidance) post spec strictly for TOM / KFG / GBA.
    """
    div_u = str(div or "").upper().strip()
    plat_l = str(platform or "bsky").lower().strip()
    track_l = str(bsky_track or "card").lower().strip()
    if plat_l not in ("bsky", "x"):
        raise ValueError(f"Unsupported platform '{platform}' (allowed: bsky, x)")
    if plat_l == "bsky" and track_l not in (BSKY_CARD_TRACKS | BSKY_REPLY_TRACKS):
        raise ValueError(
            f"Unsupported bsky_track '{bsky_track}' (allowed: card, card_midday, card_direct_tools, card_direct_tools_midday, reply, reply_midday)"
        )
    if div_u not in ALLOWED_GLOBAL_SOCIAL_DIVS:
        raise ValueError(
            f"Division '{div_u}' excluded from Bluesky/X per 2026-11-29 Intent SSOT (allowed: {ALLOWED_GLOBAL_SOCIAL_DIVS})"
        )

    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    wcfg = DIV_WEB_CONFIG[div_u]
    deep = DIVISION_DEEP_DATA[div_u]
    lang = wcfg["lang"]
    active_ledger = ledger if isinstance(ledger, dict) else load_social_ledger(LEDGER_PATH)

    is_direct_tools_track = (plat_l == "bsky" and track_l in BSKY_DIRECT_TOOLS_TRACKS)
    is_card_track = (plat_l == "bsky" and track_l in BSKY_CARD_TRACKS)
    is_reply_track = (plat_l == "bsky" and track_l in BSKY_REPLY_TRACKS)
    ledger_track_tag = "card_direct_tools" if is_direct_tools_track else track_l
    seed_offset = (
        4 if (plat_l == "bsky" and track_l == "card_direct_tools_midday")
        else (3 if (plat_l == "bsky" and track_l == "card_direct_tools")
        else (2 if (plat_l == "bsky" and track_l in ("card_midday", "reply_midday"))
        else (1 if (plat_l == "bsky" and track_l == "reply") else 0)))
    )
    seed_eff = int(week_seed) + seed_offset

    # Build wide candidate pool (>42 unique topics/div: Seasonal + AB pair + ALL active matrix cells + Evergreen bank)
    # so 3x/day x 14-day dedupe window (42 posts) NEVER exhausts!
    candidates: List[Tuple[str, str, str]] = []
    seen_norm_heads: set = set()

    excluded_tids = {str(x) for x in (exclude_topic_ids or ())}
    excluded_heads = {str(x) for x in (exclude_norm_heads or ())}

    def _add_candidate(tid: str, raw_h: str, raw_l: str) -> None:
        h_s = str(raw_h or "").strip()
        l_s = str(raw_l or "").strip()
        if not h_s or not l_s:
            return
        if str(tid) in excluded_tids:
            return
        k = _norm_dedupe_key(_clean_bsky_source_text(h_s, lang))
        if not k or k in seen_norm_heads or k in excluded_heads:
            return
        seen_norm_heads.add(k)
        candidates.append((str(tid), h_s, l_s))

    tom_human_meta_by_id: Dict[str, Dict[str, str]] = {
        str(it["id"]): it for it in (BLUESKY_EVERGREEN_TOPIC_BANK.get("TOM") or [])
    }

    if div_u == "TOM" and plat_l == "bsky":
        # Prioritize the 48-item human-voice first-person retirement notebook pool (48 > 42 14-day window!)
        tom_pool = BLUESKY_EVERGREEN_TOPIC_BANK.get("TOM") or []
        for shift in range(len(tom_pool)):
            it = tom_pool[(seed_eff + shift) % len(tom_pool)]
            _add_candidate(str(it["id"]), str(it["headline"]), str(it["lead"]))
    elif div_u == "GBA" and is_direct_tools_track:
        # Prioritize @fuyuko_money S-class retirement withdrawal topics on GBA `/jp/tools/` cards (still 14d dedupe-safe!)
        fuyuko_pool = [
            it for it in (BLUESKY_EVERGREEN_TOPIC_BANK.get("GBA") or [])
            if "fuyuko" in str(it.get("id") or "").lower()
        ]
        for shift in range(len(fuyuko_pool)):
            it = fuyuko_pool[(seed_eff + shift) % len(fuyuko_pool)]
            _add_candidate(str(it["id"]), str(it["headline"]), str(it["lead"]))

    if not (div_u == "TOM" and plat_l == "bsky"):
        if is_december_seasonal_window(today) and DECEMBER_SEASONAL_TOPICS.get(div_u):
            pool = DECEMBER_SEASONAL_TOPICS[div_u]
            for shift in range(len(pool)):
                it = pool[(seed_eff + shift) % len(pool)]
                _add_candidate(str(it["id"]), str(it["headline"]), str(it["lead"]))
        db = matrix_db if matrix_db is not None else (json.loads(MATRIX_PATH.read_text(encoding="utf-8")) if MATRIX_PATH.exists() else None)
        if db is not None:
            for shift in range(8):
                try:
                    arm_a, arm_b = select_article_ab_pair(db, div_u, week_seed=seed_eff + shift)
                    _add_candidate(str(arm_a["id"]), str(arm_a["hook_line"]), str(arm_a["slide_script_body"]))
                    if isinstance(arm_b, dict) and arm_b.get("hook_line"):
                        _add_candidate(str(arm_b["id"]), str(arm_b["hook_line"]), str(arm_b["slide_script_body"]))
                except Exception:
                    break
            # Include ALL active non-archived matrix cells for this division (not only Stage 3-4 subset)
            div_cells = [
                c for c in (((db.get("divisions") or {}).get(div_u) or {}).get("matrix") or [])
                if isinstance(c, dict) and str(c.get("status") or "").lower() != "archived"
            ]
            if div_cells:
                for shift in range(len(div_cells)):
                    cell = div_cells[(seed_eff + shift) % len(div_cells)]
                    _add_candidate(str(cell.get("id") or f"mat_{shift}"), str(cell.get("hook_line") or ""), str(cell.get("slide_script_body") or ""))

        eg_pool = BLUESKY_EVERGREEN_TOPIC_BANK.get(div_u) or []
        if eg_pool:
            for shift in range(len(eg_pool)):
                it = eg_pool[(seed_eff + shift) % len(eg_pool)]
                _add_candidate(str(it["id"]), str(it["headline"]), str(it["lead"]))

    if not candidates:
        raise BlueskyDuplicateBlockedError(
            f"[BSKY_14D_DUPLICATE_BLOCKED] {div_u}: no_remaining_non_duplicate_candidates"
        )

    chosen = candidates[0]
    for cand_tid, cand_h, cand_l in candidates:
        if plat_l == "bsky":
            clean_h = _clean_bsky_source_text(cand_h, lang)
            clean_l = _clean_bsky_source_text(cand_l, lang)
            is_dup, _ = is_bsky_duplicate_within_14d(
                active_ledger,
                div_u,
                clean_h,
                f"{clean_h}\n\n{clean_l}",
                today,
                allow_pending_parent_recovery=is_reply_track,
            )
            if is_dup:
                continue
            try:
                assert_bsky_current_law_facts(div_u, f"{clean_h} {clean_l}")
            except BlueskyFactGateBlockedError:
                continue
            ok_gate, _ = check_promo_hard_gate(div_u, f"{clean_h}\n\n{clean_l}", surface="youtube_desc")
            if not ok_gate:
                continue
        chosen = (cand_tid, cand_h, cand_l)
        break
    topic_id, raw_head, raw_lead = chosen

    head = _clean_bsky_source_text(raw_head, lang)
    lead = _clean_bsky_source_text(raw_lead, lang)

    # Render 1200x675 high-contrast numeric chart card PNG (< 900KB guaranteed):
    # - TOM on Bluesky: attach card ONLY when an exact topic-matched Wave 2 paper chart exists;
    #   otherwise publish clean text-only (`card_attached=False`, ZERO generic sweep/60-40/tech copy-paste!).
    # - Frozen KFG/GBA & X: preserve existing behavior 0B untouched.
    footer_by_div = {
        "TOM": "TruthOfMarket.com  |  Educational historical data only; not investment advice.",
        "KFG": "KISFIT Global  |  Educational US CDC reference only; not medical advice.",
        "GBA": "GetBreakAI  |  過去の公開データによる教育・統計情報であり投資助言ではありません。",
    }[div_u]
    card_eyebrow = ""
    card_rows = deep["table_rows"]
    card_headline = head
    card_attached = True
    card_mode = "legacy_div_card"
    card_wave2_pin = ""
    card_path: Optional[Path] = None
    card_bytes = 0

    if div_u == "TOM" and plat_l == "bsky":
        matched_w2 = resolve_tom_bsky_topic_card_spec(topic_id)
        if matched_w2 is not None:
            card_attached = True
            card_mode = "wave2_topic_matched_1200x675"
            card_wave2_pin = matched_w2["wave2_pin"]
            card_eyebrow = matched_w2["eyebrow"]
            card_headline = matched_w2["headline"]
            card_rows = matched_w2["rows"]
        else:
            card_attached = False
            card_mode = "text_only_no_matched_card"
            card_wave2_pin = ""
    elif div_u == "KFG":
        card_eyebrow, card_rows = _resolve_dynamic_kfg_card_eyebrow_and_rows(head, lead, deep["table_rows"])

    if card_attached:
        card_fname = f"{today}_{div_u}_{plat_l}_{track_l if plat_l == 'bsky' else 'nolink'}.png"
        card_path, card_bytes = render_social_summary_card_1200x675(
            div=div_u,
            headline=card_headline,
            rows=card_rows,
            footer_label=footer_by_div,
            out_path=card_out_dir / card_fname,
            eyebrow_override=card_eyebrow,
        )

    if plat_l == "bsky":
        tom_meta = tom_human_meta_by_id.get(topic_id, {}) if div_u == "TOM" else {}
        deep_link_url = (
            f"https://truthofmarket.com{tom_meta['go_t_slug']}"
            if (div_u == "TOM" and tom_meta.get("go_t_slug"))
            else ("https://truthofmarket.com/go/t-tools" if div_u == "TOM" else "")
        )
        if is_direct_tools_track:
            go_slug = "tools-direct"
            go_link = DIV_SOCIAL_DIRECT_TOOLS_LINKS[div_u]
        else:
            go_slug = "bsky-card" if is_card_track else "bsky-reply"
            go_link = DIV_SOCIAL_GO_LINKS[div_u]["bsky_card" if is_card_track else "bsky_reply"]
        single_tag = _pick_single_bsky_tag(div_u, seed_eff)

        if div_u == "TOM":
            # TOM human-voice entries carry their own natural conversational question (ZERO 1)/2) polls!)
            raw_q = ""
        else:
            raw_q = str(pick_rotating_comment_question(div_u, seed_eff) or "").strip()
            raw_q, _ = scrub_ai_slop(raw_q, lang=lang, max_em_dashes=0, is_html=False)
            raw_q = FORBIDDEN_LINK_RE.sub("", raw_q.replace("—", " - ")).strip()
            raw_q = HASHTAG_RE.sub("", raw_q).replace("…", "").replace("...", "").strip()
            raw_q = re.sub(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]", "", raw_q).strip()
            if len(raw_q) > 95:
                # Cut cleanly at word boundary without ellipsis
                q_cut = raw_q[:92].rsplit(" ", 1)[0] if (lang != "ja" and " " in raw_q[:92]) else raw_q[:92]
                raw_q = q_cut.rstrip(" ,.;:-?？") + ("？" if lang == "ja" else "?")

        def _complete_sentence_fit(txt: str, lim: int) -> str:
            """Fits complete sentence(s) strictly <= lim chars with ZERO decimal breaks (`0.01%`, `3.5`) & ZERO '…' truncation!"""
            s = normalize_decimal_safe_text(str(txt or "").replace("…", "").replace("...", ""))
            if lim <= 0 or not s:
                return ""
            if len(s) <= lim:
                return s
            # Decimal-safe sentence split using `(?<!\d)\.(?:\s+|$)` so `0.01%` / `3.5` / `2.0 to 2.6` NEVER split!
            sents = split_complete_sentences_decimal_safe(s)
            built = ""
            for sent in sents:
                cand = f"{built} {sent}".strip() if (built and lang != "ja") else f"{built}{sent}".strip()
                if len(cand) <= lim:
                    built = cand
                else:
                    break
            if built:
                return built
            # If even first sentence is longer than lim, try prose colon boundary (`(?<!\d):\s+`) ONLY — NEVER split times like `9:30 AM`!
            clause_parts = re.split(r"(?<!\d):\s+", s, maxsplit=1)
            if len(clause_parts) == 2 and 18 <= len(clause_parts[0].strip()) <= lim:
                return clause_parts[0].strip()
            return ""

        reply_ptr = "" if is_card_track else BSKY_IMAGE_REPLY_POINTER_BY_DIV.get(div_u, "")

        # Target <= 296 chars (strictly <= 300 Bluesky cap) with ZERO inline URLs, ZERO '…' truncation + 1 trailing tag!
        def _compose_bsky(h_lim: int, l_lim: int, q_lim: int = 95) -> str:
            h_p = _complete_sentence_fit(head, h_lim) or (normalize_decimal_safe_text(head)[:h_lim].rsplit(" ", 1)[0] if (lang != "ja" and " " in head[:h_lim]) else normalize_decimal_safe_text(head)[:h_lim]).rstrip(" ,.;:-:")
            l_p = _complete_sentence_fit(lead, l_lim) if l_lim > 0 else ""
            q_p = raw_q if (raw_q and len(raw_q) <= q_lim) else ""
            if q_p:
                has_q = ("?" in q_p) or ("？" in q_p)
                if not has_q:
                    q_p = q_p.rstrip(" ,.;:。・") + ("？" if lang == "ja" else "?")
                else:
                    q_p = re.sub(r"\.\?$", ".", q_p)
                    q_p = re.sub(r"([。）)])[?？]$", r"\1", q_p)
            chunks = [c for c in (h_p, l_p, q_p) if c]
            body = "\n\n".join(chunks)
            if reply_ptr:
                return f"{body}\n\n{reply_ptr}\n{single_tag}".strip()
            return f"{body}\n\n{single_tag}".strip()

        text = _compose_bsky(95, 220 if div_u == "TOM" else 165, 95)
        for hl, ll, ql in ((95, 195, 95), (95, 165, 95), (95, 130, 95), (90, 110, 95), (90, 95, 95), (95, 0, 95), (85, 0, 80), (85, 0, 0)):
            if count_bsky_graphemes(text) <= BLUESKY_SAFE_GRAPHEME_CAP and len(text) <= 296 and "…" not in text and "..." not in text:
                break
            text = _compose_bsky(hl, ll, ql)

        assert_bsky_clean_text_and_single_tag(div_u, text)
        facets = compute_utf8_tag_facets(text, tag=single_tag)
        assert_utf8_facets_valid(text, facets)
        weighted_len = count_bsky_graphemes(text)

        card_title = f"{wcfg['brand']}: {head[:68]}"
        card_desc = (
            "Independent 2000 to 2025 US retirement worksheets with zero login walls. Educational historical study only, not financial advice."
            if div_u == "TOM"
            else (
                "Before a $300 X-Ray: Free 30s US CDC 2000 percentile check + 2-Page Sample PDF (not medical advice)."
                if div_u == "KFG"
                else "暴落時に狼狽売りしない新NISA×個人向け国債比率を25年データ30秒確認＋無料2p要約PDF（投資助言ではありません）。"
            )
        )
        reply_text = build_contextual_bsky_reply_text(
            div_u,
            head,
            lead,
            seed_eff,
            ledger=active_ledger,
            topic_reply_note=str(tom_meta.get("reply_note") or ""),
        )
        reply_text = fit_bsky_complete_sentences_grapheme_safe(reply_text, lang=lang, max_graphemes=BLUESKY_SAFE_GRAPHEME_CAP)
        assert_bsky_current_law_facts(div_u, reply_text)
        assert_bsky_no_truncation(reply_text)
        reply_facets = compute_utf8_link_facets(reply_text) if div_u == "TOM" else []
        if reply_facets:
            assert_utf8_facets_valid(reply_text, reply_facets)
        if div_u == "TOM":
            assert_tom_bsky_human_voice(text, reply_text)
        if count_bsky_graphemes(reply_text) > BLUESKY_SAFE_GRAPHEME_CAP:
            raise RuntimeError(
                f"[BLUESKY REPLY LENGTH BLOCKED] {div_u}: graphemes={count_bsky_graphemes(reply_text)} > {BLUESKY_SAFE_GRAPHEME_CAP}"
            )
    else:
        deep_link_url = ""
        reply_facets = []
        go_slug = "x"
        go_link = DIV_SOCIAL_GO_LINKS[div_u]["x"]  # Bio profile link reference ONLY (NEVER inside tweet text!)
        single_tag = ""
        bio_line = X_NO_LINK_BIO_LINES[div_u]

        def _compose_x(h_lim: int, l_lim: int) -> str:
            h_p = head[:h_lim].rstrip(" ,.;:-")
            l_p = lead[:l_lim].rstrip(" ,.;:-") if l_lim > 0 else ""
            parts = [p for p in (h_p, l_p, bio_line) if p]
            return "\n\n".join(parts)

        text = _compose_x(105, 105) if lang == "en" else _compose_x(52, 55)
        for hl, ll in ((95, 90), (85, 70), (75, 45), (65, 25), (52, 0)):
            if compute_x_weighted_len(text) <= 240:
                break
            text = _compose_x(hl, ll)

        assert_x_zero_links(text)
        facets = []
        weighted_len = compute_x_weighted_len(text)
        card_title = ""
        card_desc = ""
        reply_text = ""

    if HANGUL_RE.search(text):
        raise RuntimeError(f"[SOCIAL ZERO-HANGUL BLOCKED] {div_u}/{plat_l}: Hangul detected")
    ok, errs = check_promo_hard_gate(div_u, text, surface="youtube_desc")
    if not ok:
        raise RuntimeError(f"[SOCIAL HARD GATE BLOCKED] {div_u}/{plat_l}: {errs}")
    if plat_l == "bsky" and len(text) > BLUESKY_MAX_CHARS:
        raise RuntimeError(f"[BLUESKY LENGTH BLOCKED] {div_u}: len={len(text)} > {BLUESKY_MAX_CHARS}")
    if plat_l == "x" and weighted_len > X_MAX_WEIGHTED_CHARS:
        raise RuntimeError(f"[X LENGTH BLOCKED] {div_u}: weighted_len={weighted_len} > {X_MAX_WEIGHTED_CHARS}")

    return {
        "division": div_u,
        "platform": plat_l,
        "bsky_track": ledger_track_tag if plat_l == "bsky" else "",
        "bsky_slot_track": track_l if plat_l == "bsky" else "",
        "go_slug": go_slug,
        "lang": lang,
        "date": today,
        "topic_id": topic_id,
        "headline": head,
        "first_sentence": _extract_first_core_sentence(text),
        "card_eyebrow": card_eyebrow,
        "text": text,
        "single_hashtag": single_tag,
        "link": go_link,
        "deep_link": deep_link_url,
        "embed_title": card_title,
        "embed_description": card_desc,
        "reply_text": reply_text,
        "reply_facets": reply_facets,
        "card_attached": card_attached,
        "card_mode": card_mode,
        "card_wave2_pin": card_wave2_pin,
        "card_png_path": str(card_path) if (card_attached and card_path is not None) else "",
        "card_png_bytes": card_bytes if card_attached else 0,
        "facets": facets,
        "char_len": len(text),
        "utf8_bytes": len(text.encode("utf-8")),
        "x_weighted_len": weighted_len if plat_l == "x" else None,
        "no_link_shield": True,
    }


# ==============================================================================
# Official Publishers (Bluesky uploadBlob Card/Reply A/B + X $0.015 No-Link)
# ==============================================================================
def _bsky_urlopen_with_5xx_retry(
    req_or_factory: Any,
    timeout: int = 20,
    op_name: str = "atproto",
    backoffs: Tuple[float, ...] = BLUESKY_RETRY_BACKOFFS_SEC,
) -> bytes:
    """
    Resilient ATProto transport with exponential backoff (max 3 attempts: 4s -> 10s)
    STRICTLY for transient 5xx (`502/503/504`) and network `URLError`/timeout.
    NEVER retries client/auth/rate-limit errors (`400/401/403/429`).
    """
    max_attempts = 1 + len(backoffs)
    for attempt in range(1, max_attempts + 1):
        req = req_or_factory() if callable(req_or_factory) else req_or_factory
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            code = int(e.code)
            if code in BLUESKY_TRANSIENT_HTTP_CODES and attempt < max_attempts:
                delay = float(backoffs[attempt - 1])
                print(
                    f"[BSKY_5XX_RETRY] op={op_name} HTTP {code} attempt={attempt}/{max_attempts}; sleeping {delay:.1f}s",
                    file=sys.stderr,
                    flush=True,
                )
                if delay > 0.0:
                    time.sleep(delay)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
            if attempt < max_attempts:
                delay = float(backoffs[attempt - 1])
                print(
                    f"[BSKY_NET_RETRY] op={op_name} err={type(e).__name__} attempt={attempt}/{max_attempts}; sleeping {delay:.1f}s",
                    file=sys.stderr,
                    flush=True,
                )
                if delay > 0.0:
                    time.sleep(delay)
                continue
            raise
    raise RuntimeError(f"Bluesky retry loop exhausted for {op_name}")


def _parse_iso_utc(raw: str) -> Optional[dt.datetime]:
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except Exception:
        return None


def _norm_prefix_40(s: str) -> str:
    first_line = str(s or "").strip().splitlines()[0] if str(s or "").strip() else ""
    compact = re.sub(r"\s+", " ", normalize_decimal_safe_text(first_line)).strip().lower()
    return compact[:40]


def _find_recent_unreplied_bsky_parent(
    actor_handle: str,
    expected_headline: str,
    expected_text: str = "",
    within_hours: float = BLUESKY_ORPHAN_RECOVERY_WINDOW_HOURS,
    now_utc: Optional[dt.datetime] = None,
    limit: int = 5,
    feed_posts: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Duplicate-parent shield + orphan self-reply auto-recovery:
    Checks the actor's recent live feed (`getAuthorFeed?actor=<handle>&limit=5`) for an
    existing top-level post within `within_hours` (default 6h) whose first 40 normalized
    headline characters match and `reply_count == 0`.
    """
    target_prefixes = {p for p in (_norm_prefix_40(expected_headline), _norm_prefix_40(expected_text)) if len(p) >= 20}
    if not target_prefixes:
        return None
    posts = feed_posts if feed_posts is not None else fetch_public_bsky_author_posts(actor_handle, limit=limit)
    cur_utc = now_utc or dt.datetime.now(dt.timezone.utc)
    max_age_sec = float(within_hours) * 3600.0
    for p in posts:
        if int(p.get("reply_count", -1)) != 0:
            continue
        uri = str(p.get("uri") or "").strip()
        cid = str(p.get("cid") or "").strip()
        if not (uri and cid):
            continue
        created_dt = _parse_iso_utc(str(p.get("created_at") or ""))
        if created_dt is None:
            continue
        age_sec = (cur_utc - created_dt).total_seconds()
        if age_sec < -300.0 or age_sec > max_age_sec:
            continue
        post_prefix = _norm_prefix_40(str(p.get("text") or ""))
        if post_prefix in target_prefixes:
            return p
    return None


def _find_pending_parent_in_ledger(
    ledger: Dict[str, Any],
    div_u: str,
    date_str: str,
    headline: str,
) -> Optional[Dict[str, Any]]:
    target_p = _norm_prefix_40(headline)
    for rec in reversed(ledger.get("posts") or []):
        if not isinstance(rec, dict):
            continue
        if (
            str(rec.get("division") or "").upper() == div_u
            and str(rec.get("platform") or "").lower() == "bsky"
            and str(rec.get("date") or "") == date_str
            and str(rec.get("status") or "") == "published_parent_reply_pending"
            and str(rec.get("post_uri") or "")
            and str(rec.get("post_cid") or "")
        ):
            rec_p = _norm_prefix_40(str(rec.get("headline") or rec.get("first_sentence") or ""))
            if not target_p or not rec_p or rec_p == target_p:
                return rec
    return None


def _bsky_create_session_with_did_fallback(
    div_u: str,
    handle: str,
    app_pw: str,
    backoffs: Tuple[float, ...] = BLUESKY_RETRY_BACKOFFS_SEC,
) -> Tuple[Dict[str, Any], str]:
    """
    Authenticates with Bluesky `createSession` using an automatic immutable-DID safety net:
      - Tries configured `BLUESKY_HANDLE_<DIV>` first (when present), then immediately falls back
        to `BLUESKY_IMMUTABLE_DIDS[div_u]` on HTTP 401/400 so custom-domain handle migration NEVER
        breaks GitHub Actions when legacy `*.bsky.social` secrets have not been rotated yet!
      - Retries transient 502/503/504 & URLError up to 3 attempts (4s -> 10s).
    """
    immutable_did = BLUESKY_IMMUTABLE_DIDS.get(div_u, "").strip()
    custom_dom = BLUESKY_CUSTOM_DOMAIN_HANDLES.get(div_u, "").strip()
    candidates: List[str] = []
    for cand in (handle.strip(), immutable_did, custom_dom):
        if cand and cand not in candidates:
            candidates.append(cand)
    if not candidates:
        raise ValueError(f"No Bluesky login identifier available for {div_u}")

    last_http_err: Optional[urllib.error.HTTPError] = None
    for idx, ident in enumerate(candidates):
        def _mk_req(cur_ident: str = ident) -> urllib.request.Request:
            return urllib.request.Request(
                BLUESKY_CREATE_SESSION_URL,
                data=json.dumps({"identifier": cur_ident, "password": app_pw}).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOfficial/2.0"},
                method="POST",
            )
        try:
            raw = _bsky_urlopen_with_5xx_retry(_mk_req, timeout=20, op_name=f"createSession:{div_u}", backoffs=backoffs)
            sess = json.loads(raw.decode("utf-8", errors="replace"))
            return sess, ident
        except urllib.error.HTTPError as e:
            last_http_err = e
            # Retry seamlessly with immutable DID when legacy handle returns 401/400!
            if int(e.code) in (400, 401) and idx < len(candidates) - 1:
                print(
                    f"[BSKY_DID_FALLBACK] div={div_u} identifier={ident!r} returned HTTP {e.code}; "
                    f"retrying with {candidates[idx + 1]!r}",
                    file=sys.stderr,
                    flush=True,
                )
                continue
            raise
    if last_http_err is not None:
        raise last_http_err
    raise RuntimeError(f"Bluesky createSession exhausted candidates for {div_u}")


def _bsky_ensure_custom_domain_handle(
    div_u: str,
    jwt: str,
    current_handle: str,
) -> Dict[str, Any]:
    """
    Idempotent 1-time auto-migration to the official custom-domain Bluesky handle
    (`truthofmarket.com`, `kisfitglobal.com`, `getbreakai.com`) backed by Cloudflare `_atproto` TXT.
    Non-fatal on failure: logs a warning and lets posting proceed uninterrupted!
    """
    target_handle = BLUESKY_CUSTOM_DOMAIN_HANDLES.get(div_u, "").strip()
    cur_clean = str(current_handle or "").strip()
    if not target_handle:
        return {"attempted": False, "updated": False, "status": "no_custom_handle_configured", "handle": cur_clean}
    if cur_clean.lower() == target_handle.lower():
        return {"attempted": False, "updated": False, "status": "already_custom_domain", "handle": target_handle}

    req_u = urllib.request.Request(
        BLUESKY_UPDATE_HANDLE_URL,
        data=json.dumps({"handle": target_handle}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {jwt}",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-BskyOfficial/2.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req_u, timeout=20) as ru:
            _ = ru.read()
        print(
            f"[BSKY_CUSTOM_HANDLE_UPDATED] div={div_u} {cur_clean!r} -> {target_handle!r}",
            flush=True,
        )
        return {
            "attempted": True,
            "updated": True,
            "status": "updated_to_custom_domain",
            "from_handle": cur_clean,
            "to_handle": target_handle,
            "handle": target_handle,
        }
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")[:160]
        except Exception:
            pass
        print(
            f"[BSKY_CUSTOM_HANDLE_WARN] div={div_u} non-fatal updateHandle HTTP {e.code} ({err_body}); continuing publish.",
            file=sys.stderr,
            flush=True,
        )
        return {
            "attempted": True,
            "updated": False,
            "status": f"nonfatal_http_{int(e.code)}",
            "detail": err_body,
            "handle": cur_clean,
        }
    except Exception as exc:
        print(
            f"[BSKY_CUSTOM_HANDLE_WARN] div={div_u} non-fatal updateHandle err={type(exc).__name__}; continuing publish.",
            file=sys.stderr,
            flush=True,
        )
        return {
            "attempted": True,
            "updated": False,
            "status": f"nonfatal_err:{type(exc).__name__}",
            "handle": cur_clean,
        }


def _bsky_upload_blob(
    jwt: str,
    png_path: Path,
    backoffs: Tuple[float, ...] = BLUESKY_RETRY_BACKOFFS_SEC,
) -> Optional[Dict[str, Any]]:
    raw = png_path.read_bytes()
    if len(raw) >= BLUESKY_MAX_BLOB_BYTES:
        raise BlueskyPolicyBlockedError(f"Bluesky blob too large: {len(raw)} bytes >= {BLUESKY_MAX_BLOB_BYTES}")

    def _mk_req() -> urllib.request.Request:
        return urllib.request.Request(
            BLUESKY_UPLOAD_BLOB_URL,
            data=raw,
            headers={
                "Authorization": f"Bearer {jwt}",
                "Content-Type": "image/png",
                "User-Agent": "DreamCompany-BskyOfficial/2.0",
            },
            method="POST",
        )

    raw_resp = _bsky_urlopen_with_5xx_retry(_mk_req, timeout=25, op_name="uploadBlob", backoffs=backoffs)
    body = json.loads(raw_resp.decode("utf-8", errors="replace"))
    blob = body.get("blob")
    return blob if isinstance(blob, dict) else None


def publish_bluesky_post(
    spec: Dict[str, Any],
    dry_run: bool = False,
    ledger_path: Path = LEDGER_PATH,
    now_kst: Optional[dt.datetime] = None,
    reply_delay_override_sec: Optional[float] = None,
    retry_backoffs: Tuple[float, ...] = BLUESKY_RETRY_BACKOFFS_SEC,
) -> Dict[str, Any]:
    div_u = spec["division"]
    date_str = spec["date"]
    raw_track_l = str(spec.get("bsky_slot_track") or spec.get("bsky_track") or "card").lower()
    track_l = "card_direct_tools" if raw_track_l in BSKY_DIRECT_TOOLS_TRACKS else raw_track_l
    is_card_embed = raw_track_l in BSKY_CARD_TRACKS
    is_reply_track = raw_track_l in BSKY_REPLY_TRACKS
    assert_bsky_clean_text_and_single_tag(div_u, spec["text"])
    assert_utf8_facets_valid(spec["text"], spec.get("facets") or [])
    if spec.get("reply_text"):
        assert_bsky_current_law_facts(div_u, spec["reply_text"])
        assert_bsky_no_truncation(spec["reply_text"])
    if div_u == "TOM":
        assert_tom_bsky_human_voice(spec["text"], spec.get("reply_text") or "")
    ledger = load_social_ledger(ledger_path)

    is_dup_14d, dup_reason = is_bsky_duplicate_within_14d(
        ledger,
        div_u,
        str(spec.get("headline") or ""),
        spec["text"],
        date_str,
        allow_pending_parent_recovery=is_reply_track,
    )
    if is_dup_14d:
        raise BlueskyDuplicateBlockedError(f"[BSKY_14D_DUPLICATE_BLOCKED] {div_u}: {dup_reason}")

    cd_until = get_active_cooldown_until(ledger, div_u, "bsky", now_kst=now_kst)
    if cd_until:
        return {"ok": True, "skipped": f"cooldown_active_until:{cd_until}", "division": div_u, "platform": "bsky", "bsky_track": track_l}

    per_track_cap = 2 if raw_track_l == "card_direct_tools_midday" else 1
    if count_posts_today(ledger, div_u, "bsky", date_str, bsky_track=track_l) >= per_track_cap:
        return {"ok": True, "skipped": f"track_already_published_today({track_l})", "division": div_u, "platform": "bsky", "bsky_track": track_l}
    if count_posts_today(ledger, div_u, "bsky", date_str) >= MAX_BSKY_POSTS_PER_DIV_PER_DAY:
        return {"ok": True, "skipped": f"daily_cap_reached({MAX_BSKY_POSTS_PER_DIV_PER_DAY}/day)", "division": div_u, "platform": "bsky", "bsky_track": track_l}

    has_card_media = bool(spec.get("card_attached", True) and str(spec.get("card_png_path") or "").strip())

    if dry_run:
        if has_card_media:
            embed_preview: Any = (
                {
                    "$type": "app.bsky.embed.external",
                    "external": {"uri": spec["link"], "title": spec["embed_title"], "description": spec["embed_description"]},
                }
                if is_card_embed
                else {
                    "main_embed": {"$type": "app.bsky.embed.images", "alt": spec["embed_title"]},
                    "self_reply_embed": {
                        "$type": "app.bsky.embed.external",
                        "external": {"uri": spec["link"], "title": spec["embed_title"], "description": spec["embed_description"]},
                    },
                }
            )
        else:
            embed_preview = (
                None
                if is_card_embed
                else {
                    "main_embed": None,
                    "self_reply_embed": None,
                }
            )
        return {
            "ok": True,
            "status": f"dry_run_bsky_{track_l}_ready",
            "division": div_u,
            "platform": "bsky",
            "bsky_track": track_l,
            "topic_id": spec.get("topic_id", ""),
            "go_slug": spec["go_slug"],
            "single_hashtag": spec["single_hashtag"],
            "char_len": spec["char_len"],
            "utf8_bytes": spec["utf8_bytes"],
            "card_attached": has_card_media,
            "card_mode": spec.get("card_mode", ""),
            "card_wave2_pin": spec.get("card_wave2_pin", ""),
            "card_png_bytes": spec["card_png_bytes"] if has_card_media else 0,
            "facets": spec["facets"],
            "embed_preview": embed_preview,
            "link": spec["link"],
            "deep_link": spec.get("deep_link", ""),
            "text": spec["text"],
            "reply_text": spec.get("reply_text", ""),
            "reply_facets": spec.get("reply_facets", []),
            "endpoint": BLUESKY_CREATE_RECORD_URL,
        }

    handle = os.getenv(f"BLUESKY_HANDLE_{div_u}", "").strip()
    app_pw = os.getenv(f"BLUESKY_APP_PASSWORD_{div_u}", "").strip()
    immutable_did = BLUESKY_IMMUTABLE_DIDS.get(div_u, "").strip()
    if not app_pw or (not handle and not immutable_did):
        return {"ok": True, "skipped": "awaiting_official_bluesky_secrets", "division": div_u, "platform": "bsky", "bsky_track": track_l}

    try:
        # 1. createSession (with automatic immutable DID fallback + 5xx exponential backoff retry!)
        sess, login_identifier = _bsky_create_session_with_did_fallback(div_u, handle, app_pw, backoffs=retry_backoffs)
        did = str(sess.get("did") or "")
        jwt = str(sess.get("accessJwt") or "")
        sess_handle = str(sess.get("handle") or handle)
        if not did or not jwt:
            return {"ok": False, "error": "bsky_session_missing_did_or_jwt", "division": div_u, "platform": "bsky", "bsky_track": track_l}

        # 1b. Idempotent 1-time custom-domain handle migration (non-fatal if DNS still propagating)
        handle_sync = _bsky_ensure_custom_domain_handle(div_u, jwt, sess_handle)
        active_handle = str(handle_sync.get("handle") or sess_handle)

        # 2. uploadBlob ONLY when a topic-matched card is attached (0 blob calls on TOM text-only posts!)
        blob: Optional[Dict[str, Any]] = None
        if has_card_media:
            blob = _bsky_upload_blob(jwt, Path(spec["card_png_path"]), backoffs=retry_backoffs)
            if not blob:
                return {"ok": False, "error": "bsky_upload_blob_failed", "division": div_u, "platform": "bsky", "bsky_track": track_l}

        # 2b. Duplicate-parent shield & orphan self-reply auto-recovery for `reply`/`reply_midday` track
        uri = ""
        cid = ""
        recovered_orphan_parent = False
        pending_ledger_rec: Optional[Dict[str, Any]] = None
        if is_reply_track:
            pending_ledger_rec = _find_pending_parent_in_ledger(
                ledger, div_u, date_str, str(spec.get("headline") or spec["text"])
            )
            if pending_ledger_rec is not None:
                uri = str(pending_ledger_rec.get("post_uri") or "")
                cid = str(pending_ledger_rec.get("post_cid") or "")
                recovered_orphan_parent = bool(uri and cid)
                if recovered_orphan_parent:
                    print(
                        f"[BSKY_ORPHAN_PARENT_RECOVERY] div={div_u} reusing pending ledger parent uri={uri} cid={cid}",
                        flush=True,
                    )
            if not recovered_orphan_parent:
                orphan_live = _find_recent_unreplied_bsky_parent(
                    active_handle or sess_handle or did,
                    str(spec.get("headline") or ""),
                    expected_text=str(spec.get("text") or ""),
                    within_hours=BLUESKY_ORPHAN_RECOVERY_WINDOW_HOURS,
                )
                if orphan_live is not None:
                    uri = str(orphan_live.get("uri") or "")
                    cid = str(orphan_live.get("cid") or "")
                    recovered_orphan_parent = bool(uri and cid)
                    if recovered_orphan_parent:
                        print(
                            f"[BSKY_ORPHAN_PARENT_RECOVERY] div={div_u} matched live unreplied parent (replyCount=0, <=6h) "
                            f"uri={uri} cid={cid}; skipping duplicate parent createRecord!",
                            flush=True,
                        )

        # 3. createRecord (main post) — SKIPPED when recovering an existing unreplied parent!
        if not recovered_orphan_parent:
            created_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            record_payload: Dict[str, Any] = {
                "$type": "app.bsky.feed.post",
                "text": spec["text"],
                "langs": [spec["lang"]],
                "facets": spec["facets"],
                "createdAt": created_iso,
            }
            if has_card_media and blob is not None:
                if is_card_embed:
                    main_embed: Dict[str, Any] = {
                        "$type": "app.bsky.embed.external",
                        "external": {
                            "uri": spec["link"],
                            "title": spec["embed_title"][:120],
                            "description": spec["embed_description"][:240],
                            "thumb": blob,
                        },
                    }
                else:
                    main_embed = {
                        "$type": "app.bsky.embed.images",
                        "images": [{"image": blob, "alt": spec["embed_title"][:240]}],
                    }
                record_payload["embed"] = main_embed
            parent_req_bytes = json.dumps(
                {"repo": did, "collection": "app.bsky.feed.post", "record": record_payload},
                ensure_ascii=False,
            ).encode("utf-8")

            def _mk_parent_req() -> urllib.request.Request:
                return urllib.request.Request(
                    BLUESKY_CREATE_RECORD_URL,
                    data=parent_req_bytes,
                    headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOfficial/2.0"},
                    method="POST",
                )

            raw_parent = _bsky_urlopen_with_5xx_retry(_mk_parent_req, timeout=20, op_name=f"createRecord_parent:{div_u}", backoffs=retry_backoffs)
            body = json.loads(raw_parent.decode("utf-8", errors="replace"))
            uri = str(body.get("uri") or "")
            cid = str(body.get("cid") or "")

        # 4. If `reply` or `reply_midday` track: natural 30~90s delay (0s on recovery) -> contextual self-reply card (/go/bsky-reply)
        reply_uri = ""
        reply_delay_used = 0.0
        if is_reply_track and uri and cid:
            if recovered_orphan_parent:
                reply_delay_used = 0.0
            else:
                reply_delay_used = (
                    max(0.0, float(reply_delay_override_sec))
                    if reply_delay_override_sec is not None
                    else round(random.uniform(BLUESKY_SELF_REPLY_DELAY_MIN_SEC, BLUESKY_SELF_REPLY_DELAY_MAX_SEC), 2)
                )
            if reply_delay_used > 0.0:
                time.sleep(reply_delay_used)
            reply_facets = spec.get("reply_facets") or compute_utf8_link_facets(spec["reply_text"])
            if reply_facets:
                assert_utf8_facets_valid(spec["reply_text"], reply_facets)
            reply_record: Dict[str, Any] = {
                "$type": "app.bsky.feed.post",
                "text": spec["reply_text"],
                "langs": [spec["lang"]],
                "reply": {
                    "root": {"uri": uri, "cid": cid},
                    "parent": {"uri": uri, "cid": cid},
                },
                "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            }
            if has_card_media and blob is not None:
                reply_record["embed"] = {
                    "$type": "app.bsky.embed.external",
                    "external": {
                        "uri": spec["link"],
                        "title": spec["embed_title"][:120],
                        "description": spec["embed_description"][:240],
                        "thumb": blob,
                    },
                }
            if reply_facets:
                reply_record["facets"] = reply_facets
            reply_req_bytes = json.dumps(
                {"repo": did, "collection": "app.bsky.feed.post", "record": reply_record},
                ensure_ascii=False,
            ).encode("utf-8")

            def _mk_reply_req() -> urllib.request.Request:
                return urllib.request.Request(
                    BLUESKY_CREATE_RECORD_URL,
                    data=reply_req_bytes,
                    headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOfficial/2.0"},
                    method="POST",
                )

            try:
                raw_rep = _bsky_urlopen_with_5xx_retry(_mk_reply_req, timeout=20, op_name=f"createRecord_reply:{div_u}", backoffs=retry_backoffs)
                rep_body = json.loads(raw_rep.decode("utf-8", errors="replace"))
                reply_uri = str(rep_body.get("uri") or "")
            except Exception:
                # Persist parent URI/CID to ledger even if reply still failed after 3 attempts -> ZERO duplicate parent on next run!
                if pending_ledger_rec is None:
                    ledger.setdefault("posts", []).append({
                        "division": div_u,
                        "platform": "bsky",
                        "bsky_track": track_l,
                        "active_handle": active_handle,
                        "go_slug": spec["go_slug"],
                        "single_hashtag": spec["single_hashtag"],
                        "date": date_str,
                        "topic_id": spec["topic_id"],
                        "headline": spec.get("headline", ""),
                        "first_sentence": spec.get("first_sentence", ""),
                        "reply_text": spec.get("reply_text", ""),
                        "reply_delay_sec": reply_delay_used,
                        "post_uri": uri,
                        "post_cid": cid,
                        "reply_uri": "",
                        "link": spec["link"],
                        "status": "published_parent_reply_pending",
                        "published_at_kst": dt.datetime.now(KST).isoformat(),
                    })
                    ledger["posts"] = ledger["posts"][-300:]
                    save_social_ledger(ledger, ledger_path)
                raise

        if pending_ledger_rec is not None:
            pending_ledger_rec["reply_uri"] = reply_uri
            pending_ledger_rec["reply_text"] = spec.get("reply_text", "")
            pending_ledger_rec["status"] = "published_live"
            pending_ledger_rec["recovered_orphan_parent"] = True
            pending_ledger_rec["published_at_kst"] = dt.datetime.now(KST).isoformat()
        else:
            ledger.setdefault("posts", []).append({
                "division": div_u,
                "platform": "bsky",
                "bsky_track": track_l,
                "active_handle": active_handle,
                "go_slug": spec["go_slug"],
                "single_hashtag": spec["single_hashtag"],
                "date": date_str,
                "topic_id": spec["topic_id"],
                "headline": spec.get("headline", ""),
                "first_sentence": spec.get("first_sentence", ""),
                "reply_text": spec.get("reply_text", "") if is_reply_track else "",
                "reply_delay_sec": reply_delay_used,
                "post_uri": uri,
                "post_cid": cid,
                "reply_uri": reply_uri,
                "recovered_orphan_parent": recovered_orphan_parent,
                "link": spec["link"],
                "status": "published_live",
                "published_at_kst": dt.datetime.now(KST).isoformat(),
            })
        ledger["posts"] = ledger["posts"][-300:]
        save_social_ledger(ledger, ledger_path)
        return {
            "ok": True,
            "status": "recovered_self_reply_live" if recovered_orphan_parent else "published_live",
            "recovered_orphan_parent": recovered_orphan_parent,
            "division": div_u,
            "platform": "bsky",
            "bsky_track": track_l,
            "login_identifier": login_identifier,
            "active_handle": active_handle,
            "handle_sync": handle_sync,
            "go_slug": spec["go_slug"],
            "card_attached": has_card_media,
            "card_mode": spec.get("card_mode", ""),
            "card_wave2_pin": spec.get("card_wave2_pin", ""),
            "uri": uri,
            "reply_uri": reply_uri,
            "link": spec["link"],
        }
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="replace")[:200]
        if int(e.code) in (403, 429):
            until = set_cooldown_24h(ledger, div_u, "bsky", f"HTTP_{e.code}:{err_txt}", now_kst=now_kst)
            save_social_ledger(ledger, ledger_path)
            return {"ok": True, "skipped": f"cooldown_triggered_http_{e.code}_until:{until}", "division": div_u, "platform": "bsky", "bsky_track": track_l}
        return {"ok": False, "http_error": int(e.code), "body": err_txt, "division": div_u, "platform": "bsky", "bsky_track": track_l}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}", "division": div_u, "platform": "bsky", "bsky_track": track_l}


def _try_upload_x_media_png(
    png_path: Path,
    auth_mode: str,
    oauth1_creds: Optional[Tuple[str, str, str, str]] = None,
    oauth2_bearer: str = "",
) -> Optional[str]:
    """Optional X chart PNG media upload (returns media_id or None gracefully on missing scope/error)."""
    if not png_path.exists():
        return None
    b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
    try:
        if auth_mode == "oauth1a" and oauth1_creds:
            ak, asec, at, ats = oauth1_creds
            params = {"media_data": b64}
            hdr = build_x_oauth1_header("POST", X_MEDIA_UPLOAD_V1_URL, ak, asec, at, ats, extra_params=params)
            req = urllib.request.Request(
                X_MEDIA_UPLOAD_V1_URL,
                data=urllib.parse.urlencode(params).encode("utf-8"),
                headers={"Authorization": hdr, "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "DreamCompany-XOfficialV2/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read().decode("utf-8", errors="replace"))
            return str(d.get("media_id_string") or d.get("media_id") or "") or None
        if auth_mode == "oauth2_bearer" and oauth2_bearer:
            req = urllib.request.Request(
                X_MEDIA_UPLOAD_V2_URL,
                data=json.dumps({"media": b64, "media_category": "tweet_image", "media_type": "image/png"}).encode("utf-8"),
                headers={"Authorization": f"Bearer {oauth2_bearer}", "Content-Type": "application/json", "User-Agent": "DreamCompany-XOfficialV2/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read().decode("utf-8", errors="replace"))
            return str((d.get("data") or {}).get("id") or d.get("media_id_string") or "") or None
    except Exception:
        return None
    return None


def is_x_paid_api_enabled() -> bool:
    """
    Chairman $0 Zero-Budget Hold Guard:
    Defaults to False (skips ALL live X API calls silently with ok=True) until revenue arrives
    and `X_PAID_API_ENABLED=true` is explicitly enabled.
    """
    return os.getenv("X_PAID_API_ENABLED", "false").strip().lower() == "true"


def publish_x_post(
    spec: Dict[str, Any],
    dry_run: bool = False,
    ledger_path: Path = LEDGER_PATH,
    now_kst: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    div_u = spec["division"]
    date_str = spec["date"]
    # Fail-Closed No-Link Cost Bomb Guard ($0.015 shield!)
    assert_x_zero_links(spec["text"])
    if spec.get("reply_text"):
        assert_x_zero_links(spec["reply_text"])

    ledger = load_social_ledger(ledger_path)

    cd_until = get_active_cooldown_until(ledger, div_u, "x", now_kst=now_kst)
    if cd_until:
        return {"ok": True, "skipped": f"cooldown_active_until:{cd_until}", "division": div_u, "platform": "x"}

    if count_posts_today(ledger, div_u, "x", date_str) >= MAX_X_POSTS_PER_DIV_PER_DAY:
        return {"ok": True, "skipped": f"daily_cap_reached({MAX_X_POSTS_PER_DIV_PER_DAY}/day)", "division": div_u, "platform": "x"}

    if dry_run:
        sample_auth = build_x_oauth1_header(
            "POST", X_API_V2_TWEETS_URL, "dry_key", "dry_secret", "dry_token", "dry_token_secret",
            nonce="drynonce12345678", timestamp="1764400000",
        )
        return {
            "ok": True,
            "status": "dry_run_x_v2_nolink_0015_ready",
            "division": div_u,
            "platform": "x",
            "no_link_shield": True,
            "x_paid_api_enabled": is_x_paid_api_enabled(),
            "estimated_cost_usd": 0.015,
            "char_len": spec["char_len"],
            "x_weighted_len": spec["x_weighted_len"],
            "card_png_bytes": spec["card_png_bytes"],
            "oauth_header_valid": sample_auth.startswith("OAuth ") and "oauth_signature=" in sample_auth,
            "bio_link_ref": spec["link"],
            "endpoint": X_API_V2_TWEETS_URL,
        }

    # Zero-Budget Hold Guard: 0 X API calls (avoids HTTP 402 credits depleted) until X_PAID_API_ENABLED=true
    if not is_x_paid_api_enabled():
        return {
            "ok": True,
            "status": "skipped_zero_budget_until_revenue",
            "skipped": "skipped_zero_budget_until_revenue",
            "division": div_u,
            "platform": "x",
            "estimated_cost_usd": 0.0,
        }

    api_key = (os.getenv(f"X_API_KEY_{div_u}", "") or os.getenv("X_API_KEY", "")).strip()
    api_secret = (os.getenv(f"X_API_SECRET_{div_u}", "") or os.getenv("X_API_SECRET", "")).strip()
    access_token = os.getenv(f"X_ACCESS_TOKEN_{div_u}", "").strip()
    access_secret = os.getenv(f"X_ACCESS_SECRET_{div_u}", "").strip()

    auth_mode = ""
    auth_header = ""
    rotation_status = ""
    bearer_tok = ""
    oauth1_tuple: Optional[Tuple[str, str, str, str]] = None

    # Priority 1: OAuth 1.0a
    if api_key and api_secret and access_token and access_secret:
        auth_mode = "oauth1a"
        oauth1_tuple = (api_key, api_secret, access_token, access_secret)
        auth_header = build_x_oauth1_header("POST", X_API_V2_TWEETS_URL, api_key, api_secret, access_token, access_secret)
    else:
        # Priority 2: OAuth 2.0 with encrypted D1 refresh-token rotation (GBA live connected!)
        oauth2_cid = os.getenv(f"X_OAUTH2_CLIENT_ID_{div_u}", "").strip()
        oauth2_csec = os.getenv(f"X_OAUTH2_CLIENT_SECRET_{div_u}", "").strip()
        if not (oauth2_cid and oauth2_csec):
            return {
                "ok": True,
                "skipped": "awaiting_official_x_oauth_secrets",
                "required_secrets": [
                    f"X_OAUTH2_CLIENT_ID_{div_u}",
                    f"X_OAUTH2_CLIENT_SECRET_{div_u}",
                    f"X_OAUTH2_REFRESH_TOKEN_{div_u}",
                ],
                "division": div_u,
                "platform": "x",
            }

        d1_rt = fetch_d1_oauth2_refresh_token(div_u)
        env_rt = os.getenv(f"X_OAUTH2_REFRESH_TOKEN_{div_u}", "").strip()
        use_rt = d1_rt or env_rt
        if not use_rt:
            return {"ok": True, "skipped": "awaiting_official_x_oauth2_refresh_token", "division": div_u, "platform": "x"}

        try:
            tok_resp = refresh_x_oauth2_access_token(oauth2_cid, oauth2_csec, use_rt)
        except urllib.error.HTTPError as e:
            err_txt = e.read().decode("utf-8", errors="replace")[:200]
            if int(e.code) in (403, 429):
                until = set_cooldown_24h(ledger, div_u, "x", f"OAUTH2_HTTP_{e.code}:{err_txt}", now_kst=now_kst)
                save_social_ledger(ledger, ledger_path)
                return {"ok": True, "skipped": f"cooldown_triggered_oauth2_http_{e.code}_until:{until}", "division": div_u, "platform": "x"}
            return {"ok": False, "auth_mode": "oauth2_bearer", "http_error": int(e.code), "body": err_txt, "division": div_u, "platform": "x"}
        except Exception as exc:
            return {"ok": False, "auth_mode": "oauth2_bearer", "error": f"{type(exc).__name__}: {str(exc)[:180]}", "division": div_u, "platform": "x"}

        # CRITICAL: Persist rotated one-time refresh_token to encrypted D1 BEFORE tweeting!
        new_rt = str(tok_resp.get("refresh_token") or "").strip()
        if new_rt:
            stored_ok, stored_msg = store_d1_oauth2_refresh_token(div_u, new_rt, note="x_oauth2_post_rotation")
            rotation_status = stored_msg if stored_ok else f"warn:{stored_msg}"

        bearer_tok = str(tok_resp.get("access_token") or "").strip()
        if not bearer_tok:
            return {"ok": False, "auth_mode": "oauth2_bearer", "error": "x_oauth2_missing_access_token", "rotation_status": rotation_status, "division": div_u, "platform": "x"}
        auth_mode = "oauth2_bearer"
        auth_header = f"Bearer {bearer_tok}"

    # Optional 1200x675 chart media attachment when X_ENABLE_MEDIA_UPLOAD=true (safe text fallback!)
    tweet_body: Dict[str, Any] = {"text": spec["text"]}
    media_id = None
    if os.getenv("X_ENABLE_MEDIA_UPLOAD", "").strip().lower() == "true" and spec.get("card_png_path"):
        media_id = _try_upload_x_media_png(
            Path(spec["card_png_path"]),
            auth_mode=auth_mode,
            oauth1_creds=oauth1_tuple,
            oauth2_bearer=bearer_tok,
        )
        if media_id:
            tweet_body["media"] = {"media_ids": [media_id]}

    req = urllib.request.Request(
        X_API_V2_TWEETS_URL,
        data=json.dumps(tweet_body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-XOfficialV2/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
        tweet_id = str((body.get("data") or {}).get("id") or "")
        ledger.setdefault("posts", []).append({
            "division": div_u,
            "platform": "x",
            "auth_mode": auth_mode,
            "go_slug": "x",
            "no_link_shield": True,
            "media_attached": bool(media_id),
            "date": date_str,
            "topic_id": spec["topic_id"],
            "tweet_id": tweet_id,
            "link": spec["link"],
            "status": "published_live",
            "published_at_kst": dt.datetime.now(KST).isoformat(),
        })
        ledger["posts"] = ledger["posts"][-300:]
        save_social_ledger(ledger, ledger_path)
        out_res: Dict[str, Any] = {
            "ok": True,
            "status": "published_live",
            "auth_mode": auth_mode,
            "no_link_shield": True,
            "media_attached": bool(media_id),
            "division": div_u,
            "platform": "x",
            "tweet_id": tweet_id,
            "link": spec["link"],
        }
        if rotation_status:
            out_res["rotation_status"] = rotation_status
        return out_res
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="replace")[:200]
        if int(e.code) in (402, 403, 429):
            until = set_cooldown_24h(ledger, div_u, "x", f"HTTP_{e.code}:{err_txt}", now_kst=now_kst)
            save_social_ledger(ledger, ledger_path)
            res_cd: Dict[str, Any] = {
                "ok": True,
                "skipped": f"cooldown_triggered_http_{e.code}_until:{until}",
                "auth_mode": auth_mode,
                "division": div_u,
                "platform": "x",
            }
            if rotation_status:
                res_cd["rotation_status"] = rotation_status
            return res_cd
        return {"ok": False, "auth_mode": auth_mode, "rotation_status": rotation_status, "http_error": int(e.code), "body": err_txt, "division": div_u, "platform": "x"}
    except Exception as exc:
        return {"ok": False, "auth_mode": auth_mode, "rotation_status": rotation_status, "error": f"{type(exc).__name__}: {str(exc)[:180]}", "division": div_u, "platform": "x"}


def run_global_3div_social_batch(
    date_str: str = "",
    divs: Tuple[str, ...] = ALLOWED_GLOBAL_SOCIAL_DIVS,
    platforms: Tuple[str, ...] = ("bsky", "x"),
    bsky_tracks: Tuple[str, ...] = ("card",),
    dry_run: bool = False,
    ledger_path: Path = LEDGER_PATH,
) -> Dict[str, Any]:
    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    day_seed = dt.datetime.now(KST).timetuple().tm_yday
    matrix_db = json.loads(MATRIX_PATH.read_text(encoding="utf-8")) if MATRIX_PATH.exists() else None
    results: List[Dict[str, Any]] = []

    for div_raw in divs:
        div_u = str(div_raw or "").upper().strip()
        if div_u not in ALLOWED_GLOBAL_SOCIAL_DIVS:
            results.append({
                "division": div_u,
                "platform": "all",
                "publish": {"ok": True, "skipped": "excluded_ko_div_per_intent_ssot", "division": div_u},
            })
            continue
        for plat in platforms:
            if plat == "bsky":
                for trk in bsky_tracks:
                    tried_topic_ids: set = set()
                    tried_norm_heads: set = set()
                    dup_errors: List[str] = []
                    last_spec: Optional[Dict[str, Any]] = None

                    for attempt_idx in range(MAX_BSKY_DUP_FALLBACK_ATTEMPTS + 1):
                        try:
                            active_ledger = load_social_ledger(ledger_path)
                            spec = build_social_post_spec(
                                div_u,
                                "bsky",
                                date_str=today,
                                week_seed=day_seed + attempt_idx,
                                matrix_db=matrix_db,
                                bsky_track=trk,
                                ledger=active_ledger,
                                exclude_topic_ids=tried_topic_ids if tried_topic_ids else None,
                                exclude_norm_heads=tried_norm_heads if tried_norm_heads else None,
                            )
                            last_spec = spec
                            pub = publish_bluesky_post(spec, dry_run=dry_run, ledger_path=ledger_path)
                            if attempt_idx > 0:
                                pub = dict(pub)
                                pub["dup_fallback_attempts"] = attempt_idx
                                pub["bypassed_duplicate_count"] = len(dup_errors)
                            results.append({
                                "division": div_u,
                                "platform": "bsky",
                                "bsky_track": trk,
                                "go_slug": spec["go_slug"],
                                "single_hashtag": spec["single_hashtag"],
                                "topic_id": spec["topic_id"],
                                "link": spec["link"],
                                "char_len": spec["char_len"],
                                "utf8_bytes": spec["utf8_bytes"],
                                "card_png_bytes": spec["card_png_bytes"],
                                "publish": pub,
                            })
                            break
                        except BlueskyDuplicateBlockedError as dup_exc:
                            dup_errors.append(str(dup_exc)[:180])
                            if last_spec is not None:
                                if last_spec.get("topic_id"):
                                    tried_topic_ids.add(str(last_spec["topic_id"]))
                                if last_spec.get("headline"):
                                    tried_norm_heads.add(_norm_dedupe_key(str(last_spec["headline"])))
                            if attempt_idx < MAX_BSKY_DUP_FALLBACK_ATTEMPTS:
                                print(
                                    f"[BSKY_14D_DUP_FALLBACK] div={div_u} plat=bsky track={trk} "
                                    f"retry={attempt_idx + 1}/{MAX_BSKY_DUP_FALLBACK_ATTEMPTS} "
                                    f"err={str(dup_exc)[:160]}",
                                    file=sys.stderr,
                                    flush=True,
                                )
                                continue
                            print(
                                f"[SKIP_DUPLICATE] div={div_u} plat=bsky track={trk} "
                                f"attempts={attempt_idx + 1} reason=all_candidates_blocked_within_14d",
                                flush=True,
                            )
                            results.append({
                                "division": div_u,
                                "platform": "bsky",
                                "bsky_track": trk,
                                "publish": {
                                    "ok": True,
                                    "skipped": True,
                                    "reason": "SKIP_DUPLICATE",
                                    "division": div_u,
                                    "platform": "bsky",
                                    "bsky_track": trk,
                                    "attempts": attempt_idx + 1,
                                    "blocked_reasons": dup_errors,
                                },
                            })
                            break
                        except Exception as exc:
                            print(
                                f"[SOCIAL_ACCOUNT_ISOLATED_ERROR] div={div_u} plat=bsky track={trk} "
                                f"err={type(exc).__name__}: {str(exc)[:180]}",
                                file=sys.stderr,
                                flush=True,
                            )
                            results.append({
                                "division": div_u,
                                "platform": "bsky",
                                "bsky_track": trk,
                                "publish": {
                                    "ok": False,
                                    "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                                    "division": div_u,
                                    "platform": "bsky",
                                    "bsky_track": trk,
                                },
                            })
                            break
            else:
                try:
                    spec = build_social_post_spec(div_u, "x", date_str=today, week_seed=day_seed, matrix_db=matrix_db)
                    pub = publish_x_post(spec, dry_run=dry_run, ledger_path=ledger_path)
                    results.append({
                        "division": div_u,
                        "platform": "x",
                        "go_slug": spec["go_slug"],
                        "no_link_shield": True,
                        "topic_id": spec["topic_id"],
                        "link": spec["link"],
                        "char_len": spec["char_len"],
                        "utf8_bytes": spec["utf8_bytes"],
                        "x_weighted_len": spec["x_weighted_len"],
                        "card_png_bytes": spec["card_png_bytes"],
                        "publish": pub,
                    })
                except Exception as exc:
                    print(
                        f"[SOCIAL_ACCOUNT_ISOLATED_ERROR] div={div_u} plat=x err={type(exc).__name__}: {str(exc)[:180]}",
                        file=sys.stderr,
                        flush=True,
                    )
                    results.append({
                        "division": div_u,
                        "platform": "x",
                        "publish": {
                            "ok": False,
                            "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                            "division": div_u,
                            "platform": "x",
                        },
                    })

    return {
        "ok": all(bool((r.get("publish") or {}).get("ok")) for r in results),
        "date": today,
        "dry_run": dry_run,
        "allowed_divisions": list(ALLOWED_GLOBAL_SOCIAL_DIVS),
        "excluded_ko_divisions": sorted(EXCLUDED_KO_DIVS),
        "results": results,
    }


# ==============================================================================
# Module 1 (2026-12-08 Chairman Directive): Bluesky 1·2사업부 Whitelist Engagement
# Engine + Mourning/Epidemic Hard Skip + 72h Author/Topic Cooldown + Zero-URL Reply
# ==============================================================================
BLUESKY_PUBLIC_API_BASE = "https://public.api.bsky.app"
BLUESKY_AUTHOR_TOPIC_COOLDOWN_HOURS = 72

BLUESKY_WHITELIST_ACCOUNTS: Dict[str, Dict[str, Tuple[str, ...]]] = {
    "TOM": {
        "tier1": (
            "bencarlson007.bsky.social",
            "fullcarry.net",
            "tker.co",
            "mikezaccardi.bsky.social",
            "ukarlewitz.bsky.social",
        ),
        "tier2": (
            "downtownjoshbrown.bsky.social",
            "michaelsantoli.bsky.social",
            "elerianm.bsky.social",
            "claudia-sahm.bsky.social",
            "thefinancenewsletter.com",
            "bobeunlimited.bsky.social",
            "librariancapital.bsky.social",
        ),
    },
    "KFG": {
        "tier1": (
            "jessicacalarco.com",
            "pedsaly.bsky.social",
            "drmaypole.bsky.social",
            "drdrmaya.bsky.social",
        ),
        "tier2": (
            "ylepidemiologist.bsky.social",
            "drscotthadland.bsky.social",
        ),
    },
}

# Permanently excluded accounts (vaccine/epidemic-dominant feeds — NEVER engage!)
BLUESKY_PERMANENTLY_EXCLUDED_HANDLES: FrozenSet[str] = frozenset({
    "peterhotezmdphd.bsky.social",
    "peterhotezmdphd",
    "tom.medsky",
    "tom.medsky.bsky.social",
})

# 100% Hard Skip Blacklist (mourning, obituary, death, epidemic, vaccine, tragedy, politics)
BLUESKY_MOURNING_EPIDEMIC_BLACKLIST: Tuple[str, ...] = (
    "passed away",
    "rip",
    "r.i.p",
    "death",
    "died",
    "fatal",
    "tribute",
    "legacy",
    "funeral",
    "mourning",
    "measles",
    "overdose",
    "fentanyl",
    "aids",
    "vaccine",
    "outbreak",
    "hospitalized",
    "shooting",
    "tragedy",
    "trump",
    "biden",
    "election",
    "tariff",
)

BLUESKY_KFG_REQUIRED_TOPICS: Tuple[str, ...] = (
    "growth",
    "height",
    "percentile",
    "well-child",
    "checkup",
    "sleep",
    "bedtime",
    "picky",
    "milk",
    "nutrition",
    "growth spurt",
    "growth chart",
)

BLUESKY_TOM_REQUIRED_TOPICS: Tuple[str, ...] = (
    "market",
    "stock",
    "stocks",
    "s&p",
    "etf",
    "retire",
    "retirement",
    "401k",
    "401(k)",
    "ira",
    "rmd",
    "bond",
    "bonds",
    "treasury",
    "treasuries",
    "t-bill",
    "yield",
    "yields",
    "cash",
    "inflation",
    "drawdown",
    "crash",
    "bear",
    "portfolio",
    "invest",
    "investing",
    "wealth",
    "fed",
    "rates",
    "dividend",
    "allocation",
    "rebalance",
    "semiconductor",
    "nasdaq",
    "tips",
    "sgov",
    "withdraw",
    "withdrawal",
    "volatility",
    "behavior gap",
)

BLUESKY_TOM_CRYPTO_SKIP_TOPICS: Tuple[str, ...] = (
    "bitcoin",
    "crypto",
    "ethereum",
    "solana",
    "memecoin",
    "altcoin",
)

_BSKY_BLACKLIST_RES: Tuple[Tuple[str, re.Pattern[str]], ...] = tuple(
    (kw, re.compile(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", flags=re.IGNORECASE))
    for kw in BLUESKY_MOURNING_EPIDEMIC_BLACKLIST
)
_BSKY_TOM_REQUIRED_RES: Tuple[re.Pattern[str], ...] = tuple(
    re.compile(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", flags=re.IGNORECASE)
    for kw in BLUESKY_TOM_REQUIRED_TOPICS
)
_BSKY_KFG_REQUIRED_RES: Tuple[Tuple[str, re.Pattern[str]], ...] = tuple(
    (kw, re.compile(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", flags=re.IGNORECASE))
    for kw in BLUESKY_KFG_REQUIRED_TOPICS
)
_BSKY_ENGAGEMENT_URL_RE = re.compile(r"(?:https?://|www\.|/go/[a-z0-9_-]+)", flags=re.IGNORECASE)
_BSKY_PRICE_PREEXPOSURE_RE = re.compile(
    r"(?:\$8\.99|\$19\.99|\$49\b|\$9\b|\$29\b|\$199\b|¥1,480|¥4,400|¥29,800|9,900원|19,900원|39,000원)",
    flags=re.IGNORECASE,
)


def _norm_handle(handle: str) -> str:
    return str(handle or "").strip().lstrip("@").lower()


def get_bsky_whitelist_handles(div: str) -> Tuple[str, ...]:
    div_u = str(div or "").upper().strip()
    cfg = BLUESKY_WHITELIST_ACCOUNTS.get(div_u) or {}
    return tuple(cfg.get("tier1", ())) + tuple(cfg.get("tier2", ()))


def detect_bsky_blacklist_hits(text: str) -> List[str]:
    raw = str(text or "")
    return [kw for kw, pat in _BSKY_BLACKLIST_RES if pat.search(raw)]


def _extract_topic_signature(div: str, text: str) -> str:
    low = str(text or "").lower()
    div_u = str(div or "").upper().strip()
    if div_u == "KFG":
        matched = [kw for kw in BLUESKY_KFG_REQUIRED_TOPICS if kw in low]
        if matched:
            return f"kfg:{matched[0]}"
    elif div_u == "TOM":
        for kw, tag in (
            ("sgov", "sgov"), ("treasury", "treasury"), ("t-bill", "treasury"), ("cash", "cash"),
            ("tips", "tips"), ("withdraw", "withdrawal"), ("rmd", "rmd"), ("drawdown", "drawdown"),
            ("crash", "drawdown"), ("semiconductor", "semiconductor"), ("smh", "semiconductor"),
            ("retire", "retirement"), ("401(k)", "retirement"), ("behavior", "behavior_gap"),
        ):
            if kw in low:
                return f"tom:{tag}"
    return f"{div_u.lower()}:{_norm_dedupe_key(text)[:36]}"


def check_bsky_72h_cooldown(
    ledger: Dict[str, Any],
    div: str,
    author_handle: str,
    topic_key: str,
    now_utc: Optional[dt.datetime] = None,
    cooldown_hours: int = BLUESKY_AUTHOR_TOPIC_COOLDOWN_HOURS,
) -> Tuple[bool, str]:
    """
    Module 1 Hard Guard: Blocks replying to the SAME author OR SAME normalized topic
    within 72 hours (3 days) per division.
    Returns (allowed: bool, reason: str).
    """
    now_t = now_utc or dt.datetime.now(dt.timezone.utc)
    div_u = str(div or "").upper().strip()
    auth_n = _norm_handle(author_handle)
    top_n = str(topic_key or "").strip().lower()
    entries = ledger.get("whitelist_replies") if isinstance(ledger, dict) else []
    if not isinstance(entries, list):
        return True, "ok"
    for rec in entries:
        if not isinstance(rec, dict):
            continue
        if str(rec.get("division") or "").upper() != div_u:
            continue
        if str(rec.get("status") or "") not in ("published_live", "simulated_pass"):
            continue
        ts_raw = str(rec.get("replied_at_utc") or "")
        if not ts_raw:
            continue
        try:
            rec_dt = dt.datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            if rec_dt.tzinfo is None:
                rec_dt = rec_dt.replace(tzinfo=dt.timezone.utc)
        except Exception:
            continue
        age_hours = (now_t - rec_dt).total_seconds() / 3600.0
        if age_hours < 0 or age_hours >= float(cooldown_hours):
            continue
        if auth_n and _norm_handle(str(rec.get("author_handle") or "")) == auth_n:
            return False, f"author_cooldown_72h_active(author={auth_n},elapsed={age_hours:.1f}h)"
        if top_n and str(rec.get("topic_key") or "").strip().lower() == top_n:
            return False, f"topic_cooldown_72h_active(topic={top_n},elapsed={age_hours:.1f}h)"
    return True, "ok"


def evaluate_bsky_engagement_candidate(
    div: str,
    author_handle: str,
    post_text: str,
    ledger: Optional[Dict[str, Any]] = None,
    now_utc: Optional[dt.datetime] = None,
    allow_public_parent_feed: bool = False,
) -> Dict[str, Any]:
    """
    Deterministic Module 1 Gate for Bluesky 1·2사업부 Engagement Replies:
      1. Only TOM (1사업부) and KFG (2사업부) supported; permanently blocks excluded handles.
      2. Whitelist check (or KFG public parent feed when `allow_public_parent_feed=True` + growth spurt/chart match).
      3. 100% Hard Skip on mourning / death / epidemic / vaccine / tragedy / politics blacklist.
      4. Mandatory topic relevance (KFG growth/sleep/checkup keywords; TOM skips crypto hype).
      5. 72-hour same-author & same-topic cooldown check.
    """
    div_u = str(div or "").upper().strip()
    auth_n = _norm_handle(author_handle)
    raw = str(post_text or "").strip()

    if div_u not in ("TOM", "KFG"):
        return {"eligible": False, "reason": f"unsupported_whitelist_div:{div_u}", "author": auth_n}

    if auth_n in BLUESKY_PERMANENTLY_EXCLUDED_HANDLES or any(
        auth_n.startswith(ex.split(".")[0]) and ex.split(".")[0] in ("peterhotezmdphd", "tom")
        and auth_n in BLUESKY_PERMANENTLY_EXCLUDED_HANDLES
        for ex in BLUESKY_PERMANENTLY_EXCLUDED_HANDLES
    ):
        return {"eligible": False, "reason": f"permanently_excluded_handle:{auth_n}", "author": auth_n}

    bl_hits = detect_bsky_blacklist_hits(raw)
    if bl_hits:
        return {
            "eligible": False,
            "reason": f"hard_skip_blacklist:{','.join(bl_hits[:4])}",
            "blacklist_hits": bl_hits,
            "author": auth_n,
        }

    wl = set(get_bsky_whitelist_handles(div_u))
    in_whitelist = auth_n in wl
    low = raw.lower()
    if not in_whitelist:
        if div_u == "KFG" and allow_public_parent_feed and any(k in low for k in ("growth spurt", "growth chart")):
            pass
        else:
            return {"eligible": False, "reason": f"not_in_whitelist:{auth_n}", "author": auth_n}

    if div_u == "KFG":
        matched_topics = [kw for kw, pat in _BSKY_KFG_REQUIRED_RES if pat.search(raw)]
        if not matched_topics:
            return {"eligible": False, "reason": "kfg_topic_mismatch_no_growth_keyword", "author": auth_n}
    elif div_u == "TOM":
        if any(kw in low for kw in BLUESKY_TOM_CRYPTO_SKIP_TOPICS):
            return {"eligible": False, "reason": "tom_crypto_hype_hard_skip", "author": auth_n}
        if not any(pat.search(raw) for pat in _BSKY_TOM_REQUIRED_RES):
            return {"eligible": False, "reason": "tom_topic_mismatch_off_finance", "author": auth_n}

    topic_key = _extract_topic_signature(div_u, raw)
    if ledger is not None:
        cd_ok, cd_reason = check_bsky_72h_cooldown(ledger, div_u, auth_n, topic_key, now_utc=now_utc)
        if not cd_ok:
            return {"eligible": False, "reason": cd_reason, "author": auth_n, "topic_key": topic_key}

    return {
        "eligible": True,
        "reason": "ok",
        "division": div_u,
        "author": auth_n,
        "in_whitelist": in_whitelist,
        "topic_key": topic_key,
    }


def build_bsky_whitelist_reply_text(div: str, author_handle: str, parent_text: str) -> str:
    """
    Builds a 2-line pure-statistics Bluesky engagement reply with ZERO raw URLs
    and ZERO paid price pre-exposure, surfacing only the verified custom-domain handle
    (`@truthofmarket.com` / `@kisfitglobal.com`) to earn organic profile visits.
    """
    div_u = str(div or "").upper().strip()
    low = str(parent_text or "").lower()
    if div_u == "TOM":
        if any(k in low for k in ("cash", "sweep", "sgov", "t-bill", "treasury", "tips", "yield")):
            reply = (
                "Checking 2000 to 2025 US ETF data changed how I treat cash. Holding 24 months of short T-Bills cut balanced recovery from 56 months down to 17.\n"
                "We keep the plain historical tables open at @truthofmarket.com. Educational data only, not financial advice."
            )
        elif any(k in low for k in ("semiconductor", "chip", "smh", "tech", "nasdaq", "drawdown", "crash")):
            reply = (
                "In 2000 to 2025 numbers, an unbuffered chip sleeve took an 89-month wait after a -50.9% drop. Adding healthcare ballast and two years of T-Bills trimmed that to 17 months.\n"
                "Full drawdown tables live on @truthofmarket.com. Educational statistics only, not financial advice."
            )
        else:
            reply = (
                "One early -25% bear year at age 60 stretches an unbuffered recovery out to 56 months, while 24 months of short Treasuries brought it down to 17 in past ETF data.\n"
                "We share those public retirement math tables at @truthofmarket.com. Educational study only, not financial advice."
            )
    elif div_u == "KFG":
        if any(k in low for k in ("sleep", "bedtime")):
            reply = (
                "Pre-puberty height velocity averages 2.0 to 2.6 in/yr, and earlier deep slow-wave sleep aligns with peak "
                "overnight growth hormone pulses (US CDC 2000 reference curves).\n"
                "Parents can check exact-age ft/in percentiles free with zero supplement ads at @kisfitglobal.com."
            )
        elif any(k in low for k in ("milk", "picky", "nutrition")):
            reply = (
                "Whole-food protein plus consistent 6-to-12 month growth velocity (2.0-2.6 in/yr pre-puberty) tracks far "
                "more reliably than any commercial height supplement.\n"
                "We keep an ad-free US CDC 2000 ft/in percentile chart for families at @kisfitglobal.com (educational only)."
            )
        else:
            reply = (
                "Two 10-year-olds both at 4 ft 6 in can project 3.1 inches apart once bone-age timing and annual velocity "
                "(2.0-2.6 in/yr pre-puberty) are plotted on US CDC 2000 curves.\n"
                "Free 30-second ft/in percentile reference (no email wall) is pinned at @kisfitglobal.com."
            )
    else:
        raise ValueError(f"Unsupported whitelist reply division: {div_u}")

    if _BSKY_ENGAGEMENT_URL_RE.search(reply):
        raise BlueskyPolicyBlockedError(f"[BSKY_ENGAGEMENT_RAW_URL_BLOCKED] Raw URL detected in reply: {reply}")
    if _BSKY_PRICE_PREEXPOSURE_RE.search(reply):
        raise BlueskyPolicyBlockedError(f"[BSKY_PRICE_PREEXPOSURE_BLOCKED] Paid price detected in reply: {reply}")
    assert_bsky_no_truncation(reply)
    assert_bsky_current_law_facts(div_u, reply)
    if HANGUL_RE.search(reply):
        raise BlueskyPolicyBlockedError(f"[BSKY_ZERO_HANGUL_BLOCKED] Hangul detected in {div_u} reply")
    return reply


def fetch_public_bsky_author_posts(handle: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Read-only public AppView fetch (`public.api.bsky.app`, $0, zero auth required)."""
    qs = urllib.parse.urlencode({"actor": _norm_handle(handle), "limit": max(1, min(20, int(limit)))})
    url = f"{BLUESKY_PUBLIC_API_BASE}/xrpc/app.bsky.feed.getAuthorFeed?{qs}"
    req = urllib.request.Request(url, headers={"User-Agent": "DreamCompany-BskyWhitelist/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        out: List[Dict[str, Any]] = []
        for item in (data.get("feed") or []):
            post = item.get("post") if isinstance(item, dict) else None
            if not isinstance(post, dict):
                continue
            rec = post.get("record") if isinstance(post.get("record"), dict) else {}
            if rec.get("reply"):
                continue  # Skip replies; target top-level original posts only
            text = str(rec.get("text") or "").strip()
            if not text:
                continue
            out.append({
                "uri": str(post.get("uri") or ""),
                "cid": str(post.get("cid") or ""),
                "author": _norm_handle((post.get("author") or {}).get("handle") or handle),
                "text": text,
                "created_at": str(rec.get("createdAt") or ""),
                "reply_count": int(post.get("replyCount") or 0),
            })
        return out
    except Exception:
        return []


def _publish_whitelist_reply_record(
    div_u: str,
    parent_uri: str,
    parent_cid: str,
    reply_text: str,
) -> Dict[str, Any]:
    """Posts a zero-URL statistical reply via official ATProto `createRecord` (fail-open if secrets absent)."""
    handle = os.getenv(f"BLUESKY_HANDLE_{div_u}", "").strip() or BLUESKY_CUSTOM_DOMAIN_HANDLES.get(div_u, "")
    app_pw = os.getenv(f"BLUESKY_APP_PASSWORD_{div_u}", "").strip()
    if not app_pw:
        return {"ok": True, "status": "awaiting_bluesky_app_password_secret"}
    sess, auth_ident = _bsky_create_session_with_did_fallback(div_u, handle, app_pw)
    jwt = str(sess.get("accessJwt") or "")
    did = str(sess.get("did") or "")
    if not (jwt and did):
        return {"ok": False, "error": "empty_bsky_session"}
    record = {
        "$type": "app.bsky.feed.post",
        "text": reply_text,
        "langs": ["en"],
        "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "reply": {
            "root": {"uri": parent_uri, "cid": parent_cid},
            "parent": {"uri": parent_uri, "cid": parent_cid},
        },
    }
    wl_bytes = json.dumps({"repo": did, "collection": "app.bsky.feed.post", "record": record}, ensure_ascii=False).encode("utf-8")

    def _mk_wl_req() -> urllib.request.Request:
        return urllib.request.Request(
            BLUESKY_CREATE_RECORD_URL,
            data=wl_bytes,
            headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json", "User-Agent": "DreamCompany-BskyWhitelist/1.0"},
            method="POST",
        )

    raw_wl = _bsky_urlopen_with_5xx_retry(_mk_wl_req, timeout=20, op_name=f"whitelist_reply:{div_u}")
    body = json.loads(raw_wl.decode("utf-8", errors="replace"))
    return {"ok": True, "status": "published_live", "uri": str(body.get("uri") or ""), "auth_ident": auth_ident}


def run_bsky_whitelist_engagement_batch(
    divs: Tuple[str, ...] = ("TOM", "KFG"),
    dry_run: bool = True,
    max_per_div: int = 1,
    ledger_path: Path = LEDGER_PATH,
    live_feed_probe: bool = True,
) -> Dict[str, Any]:
    """
    Screens 1·2사업부 whitelisted Bluesky feeds through the Module 1 safety filter
    (blacklist Hard Skip + TOM/KFG topic match + 72h author/topic cooldown + zero-URL reply).
    """
    ledger = load_social_ledger(ledger_path)
    now_utc = dt.datetime.now(dt.timezone.utc)
    summary: Dict[str, Any] = {"ok": True, "dry_run": dry_run, "cooldown_hours": BLUESKY_AUTHOR_TOPIC_COOLDOWN_HOURS, "divisions": {}}
    ledger_dirty = False

    for div_raw in divs:
        div_u = str(div_raw or "").upper().strip()
        if div_u not in ("TOM", "KFG"):
            summary["divisions"][div_u] = {"skipped": "whitelist_engagement_tom_kfg_only"}
            continue
        handles = get_bsky_whitelist_handles(div_u)
        screened: List[Dict[str, Any]] = []
        selected: List[Dict[str, Any]] = []
        for h in handles:
            if len(selected) >= max_per_div:
                break
            posts = fetch_public_bsky_author_posts(h, limit=5) if live_feed_probe else []
            for p in posts:
                ev = evaluate_bsky_engagement_candidate(div_u, h, p["text"], ledger=ledger, now_utc=now_utc)
                screened.append({"author": h, "uri": p["uri"], "eligible": ev["eligible"], "reason": ev["reason"]})
                if ev["eligible"]:
                    reply_txt = build_bsky_whitelist_reply_text(div_u, h, p["text"])
                    item_rec: Dict[str, Any] = {
                        "author": h,
                        "parent_uri": p["uri"],
                        "parent_cid": p["cid"],
                        "topic_key": ev["topic_key"],
                        "reply_text": reply_txt,
                        "reply_len": len(reply_txt),
                        "status": "dry_run_ready",
                    }
                    if not dry_run:
                        pub_r = _publish_whitelist_reply_record(div_u, p["uri"], p["cid"], reply_txt)
                        item_rec["publish"] = pub_r
                        item_rec["status"] = str(pub_r.get("status") or "publish_failed")
                        if pub_r.get("status") == "published_live":
                            ledger.setdefault("whitelist_replies", []).append({
                                "division": div_u,
                                "author_handle": h,
                                "topic_key": ev["topic_key"],
                                "parent_uri": p["uri"],
                                "reply_uri": pub_r.get("uri", ""),
                                "replied_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "status": "published_live",
                            })
                            ledger["whitelist_replies"] = ledger["whitelist_replies"][-400:]
                            ledger_dirty = True
                    selected.append(item_rec)
                    break
        summary["divisions"][div_u] = {
            "whitelist_count": len(handles),
            "screened_count": len(screened),
            "selected_count": len(selected),
            "selected": selected,
            "screened_sample": screened[:10],
        }
    if ledger_dirty and not dry_run:
        save_social_ledger(ledger, ledger_path)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Dream Company Bluesky (3x/day: 2x Card Winner + 1x Reply A/B + Module 1 Whitelist Engagement) & X ($0.015 No-Link Shield) Publisher"
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate specs, PNG cards, UTF-8 tag facets & OAuth without network calls")
    parser.add_argument("--date", type=str, default="", help="Override YYYY-MM-DD date")
    parser.add_argument("--divs", type=str, default="TOM,KFG,GBA", help="Comma-separated divisions (TOM,KFG,GBA)")
    parser.add_argument("--platform", choices=["all", "bsky", "x"], default="all")
    parser.add_argument(
        "--bsky-track",
        choices=["card", "card_midday", "card_direct_tools", "card_direct_tools_midday", "reply", "reply_midday", "both", "all", "whitelist_reply"],
        default="card",
        help="Bluesky track (card, card_midday, card_direct_tools, card_direct_tools_midday, reply, reply_midday, both, all, whitelist_reply)",
    )
    args = parser.parse_args()

    divs = tuple(d.strip().upper() for d in args.divs.split(",") if d.strip())
    if args.bsky_track == "whitelist_reply":
        res = run_bsky_whitelist_engagement_batch(divs=divs, dry_run=args.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    plats = ("bsky", "x") if args.platform == "all" else (args.platform,)
    if args.bsky_track == "all":
        tracks = ("card", "card_midday", "reply")
    elif args.bsky_track == "both":
        tracks = ("card", "reply")
    else:
        tracks = (args.bsky_track,)
    res = run_global_3div_social_batch(
        date_str=args.date, divs=divs, platforms=plats, bsky_tracks=tracks, dry_run=args.dry_run
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
