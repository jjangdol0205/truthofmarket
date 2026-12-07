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
import sys
import time
from typing import Any, Dict, FrozenSet, List, Optional, Tuple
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
    # Prefer first headline or second block (body sentence) cleanly
    first = blocks[0]
    m = re.split(r"(?<=[.?!。？！])\s+", first)
    return (m[0] if m else first).strip()


def is_bsky_duplicate_within_14d(
    ledger: Dict[str, Any],
    div: str,
    headline: str,
    text: str,
    date_str: str,
    cooldown_days: int = BLUESKY_DUPLICATE_COOLDOWN_DAYS,
) -> Tuple[bool, str]:
    """Guard 2b: Returns (True, reason) if headline or core sentence was posted on `div` within 14 days."""
    div_u = str(div or "").upper().strip()
    try:
        cur_d = dt.date.fromisoformat(str(date_str)[:10])
    except Exception:
        cur_d = dt.datetime.now(KST).date()
    h_key = _norm_dedupe_key(headline)
    s_key = _norm_dedupe_key(_extract_first_core_sentence(text))
    for rec in (ledger.get("posts") or []):
        if not isinstance(rec, dict):
            continue
        if str(rec.get("division") or "").upper() != div_u or str(rec.get("platform") or "").lower() != "bsky":
            continue
        if str(rec.get("status") or "") != "published_live":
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
) -> str:
    """
    Guard 3 (2026-12-07 Chairman Mandate): Generates a natural, topic-matched 1-sentence follow-up
    add-on for delayed self-replies (ZERO repeated boilerplate copy-paste!).
    """
    blob = f"{headline} {lead}".lower()
    if div_u == "TOM":
        pool = [
            "If you want to test how a 24-month SGOV cash sleeve changes first-5-year drawdown math using 2000-2025 public ETF data, the free calculator is here:",
            "For anyone mapping SECURE 2.0 age-73 RMD timing alongside short-term Treasury liquidity, you can inspect the 25-year historical comparison here:",
            "We put the 2000-2025 SMH x XLV + SGOV recovery periods and a 2-page printable summary table together here (no login required):",
            "If you prefer checking sequence-of-returns math on one calm page before year-end rebalancing, the free 60-second stress-test is linked below:",
            "To compare 60/40, all-tech, and a balanced growth-plus-healthcare sleeve across past downturns, here is the public historical workbook:",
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
# Bluesky UTF-8 Byte-Offset Facet Engines (Tag + Link) & X Weighted Length/OAuth
# ==============================================================================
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
        "TOM": {"bg": (12, 26, 22), "panel": (22, 44, 37), "accent": (218, 179, 98), "ink": (248, 250, 252), "muted": (182, 204, 195)},
        "KFG": {"bg": (250, 247, 242), "panel": (255, 255, 255), "accent": (27, 94, 67), "ink": (24, 34, 30), "muted": (82, 102, 94)},
        "GBA": {"bg": (14, 24, 34), "panel": (24, 40, 56), "accent": (235, 192, 92), "ink": (248, 250, 252), "muted": (184, 200, 218)},
    }
    pal = palettes.get(div_u, palettes["TOM"])
    w, h = 1200, 675
    img = Image.new("RGB", (w, h), pal["bg"])
    draw = ImageDraw.Draw(img)

    # Top accent bar + eyebrow
    draw.rectangle([0, 0, w, 12], fill=pal["accent"])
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
    draw.text((64, 40), eyebrow, fill=pal["accent"], font=f_eye)

    y = 86
    for ln in _wrap_card_lines(draw, headline, f_title, w - 128, 2):
        draw.text((64, y), ln, fill=pal["ink"], font=f_title)
        y += 52

    # Structured 3-row high-contrast numeric comparison table
    y = max(y + 18, 215)
    for idx, row in enumerate((rows or [])[:3]):
        k_txt = str(row[0])[:36]
        v_txt = str(row[1])[:36]
        n_txt = str(row[2])[:34] if len(row) > 2 else ""
        box_y1 = y + idx * 116
        box_y2 = box_y1 + 98
        draw.rounded_rectangle([64, box_y1, w - 64, box_y2], radius=14, fill=pal["panel"], outline=pal["accent"], width=2)
        draw.rectangle([64, box_y1, 78, box_y2], fill=pal["accent"])
        draw.text((100, box_y1 + 16), k_txt, fill=pal["accent"], font=f_row_k)
        draw.text((100, box_y1 + 54), f"{v_txt}" + (f"  |  {n_txt}" if n_txt else ""), fill=pal["ink"], font=f_row_v)

    draw.line([(64, h - 76), (w - 64, h - 76)], fill=pal["accent"], width=1)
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


def build_social_post_spec(
    div: str,
    platform: str,
    date_str: str = "",
    week_seed: int = 0,
    matrix_db: Optional[Dict[str, Any]] = None,
    bsky_track: str = "card",
    card_out_dir: Path = SOCIAL_CARD_OUT_DIR,
    ledger: Optional[Dict[str, Any]] = None,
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
    if plat_l == "bsky" and track_l not in ("card", "card_midday", "reply", "reply_midday"):
        raise ValueError(f"Unsupported bsky_track '{bsky_track}' (allowed: card, card_midday, reply, reply_midday)")
    if div_u not in ALLOWED_GLOBAL_SOCIAL_DIVS:
        raise ValueError(
            f"Division '{div_u}' excluded from Bluesky/X per 2026-11-29 Intent SSOT (allowed: {ALLOWED_GLOBAL_SOCIAL_DIVS})"
        )

    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    wcfg = DIV_WEB_CONFIG[div_u]
    deep = DIVISION_DEEP_DATA[div_u]
    lang = wcfg["lang"]
    active_ledger = ledger if isinstance(ledger, dict) else load_social_ledger(LEDGER_PATH)

    is_card_track = (plat_l == "bsky" and track_l in ("card", "card_midday"))
    seed_offset = (
        2 if (plat_l == "bsky" and track_l in ("card_midday", "reply_midday"))
        else (1 if (plat_l == "bsky" and track_l == "reply") else 0)
    )
    seed_eff = int(week_seed) + seed_offset

    # Build combined candidate pool (December seasonal bank + evergreen matrix fallback) so 14-day dedupe NEVER repeats!
    candidates: List[Tuple[str, str, str]] = []
    if is_december_seasonal_window(today) and DECEMBER_SEASONAL_TOPICS.get(div_u):
        pool = DECEMBER_SEASONAL_TOPICS[div_u]
        for shift in range(len(pool)):
            it = pool[(seed_eff + shift) % len(pool)]
            candidates.append((str(it["id"]), str(it["headline"]).strip(), str(it["lead"]).strip()))
    db = matrix_db if matrix_db is not None else (json.loads(MATRIX_PATH.read_text(encoding="utf-8")) if MATRIX_PATH.exists() else None)
    if db is not None:
        for shift in range(8):
            try:
                arm_a, _ = select_article_ab_pair(db, div_u, week_seed=seed_eff + shift)
                candidates.append((str(arm_a["id"]), str(arm_a["hook_line"]).strip(), str(arm_a["slide_script_body"]).strip()))
            except Exception:
                break

    chosen = candidates[0]
    for cand_tid, cand_h, cand_l in candidates:
        if plat_l == "bsky":
            is_dup, _ = is_bsky_duplicate_within_14d(active_ledger, div_u, cand_h, cand_h, today)
            if is_dup:
                continue
            try:
                assert_bsky_current_law_facts(div_u, f"{cand_h} {cand_l}")
            except BlueskyFactGateBlockedError:
                continue
        chosen = (cand_tid, cand_h, cand_l)
        break
    topic_id, raw_head, raw_lead = chosen

    head, _ = scrub_ai_slop(raw_head, lang=lang, max_em_dashes=0, is_html=False)
    lead, _ = scrub_ai_slop(raw_lead, lang=lang, max_em_dashes=0, is_html=False)
    head = FORBIDDEN_LINK_RE.sub("", head.replace("—", " - ")).strip()
    lead = FORBIDDEN_LINK_RE.sub("", lead.replace("—", " - ")).strip()
    head = head.replace("…", "").replace("...", "").strip()
    lead = lead.replace("…", "").replace("...", "").strip()
    # Strip any stray hashtags from source headline/lead so our single-tag policy is 100% pure
    head = HASHTAG_RE.sub("", head).strip()
    lead = HASHTAG_RE.sub("", lead).strip()

    # Render 1200x675 high-contrast numeric chart card PNG (< 900KB guaranteed, dynamic KFG theme!)
    footer_by_div = {
        "TOM": "TruthOfMarket.com  |  Educational historical data only; not investment advice.",
        "KFG": "KISFIT Global  |  Educational US CDC reference only; not medical advice.",
        "GBA": "GetBreakAI  |  過去の公開データによる教育・統計情報であり投資助言ではありません。",
    }[div_u]
    card_eyebrow = ""
    card_rows = deep["table_rows"]
    if div_u == "KFG":
        card_eyebrow, card_rows = _resolve_dynamic_kfg_card_eyebrow_and_rows(head, lead, deep["table_rows"])

    card_fname = f"{today}_{div_u}_{plat_l}_{track_l if plat_l == 'bsky' else 'nolink'}.png"
    card_path, card_bytes = render_social_summary_card_1200x675(
        div=div_u,
        headline=head,
        rows=card_rows,
        footer_label=footer_by_div,
        out_path=card_out_dir / card_fname,
        eyebrow_override=card_eyebrow,
    )

    if plat_l == "bsky":
        go_slug = "bsky-card" if is_card_track else "bsky-reply"
        go_link = DIV_SOCIAL_GO_LINKS[div_u]["bsky_card" if is_card_track else "bsky_reply"]
        single_tag = _pick_single_bsky_tag(div_u, seed_eff)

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
            """Fits complete sentence(s) strictly <= lim chars with ZERO mid-sentence '…'/'...' truncation!"""
            s = re.sub(r"\s+", " ", str(txt or "")).replace("…", "").replace("...", "").strip()
            if lim <= 0 or not s:
                return ""
            if len(s) <= lim:
                return s
            # Extract complete sentences only
            sents = [x.strip() for x in re.split(r"(?<=[.?!。？！])\s*", s) if x.strip()]
            built = ""
            for sent in sents:
                cand = f"{built} {sent}".strip() if (built and lang != "ja") else f"{built}{sent}".strip()
                if len(cand) <= lim:
                    built = cand
                else:
                    break
            if built:
                return built
            # If even first sentence is longer than lim, try clean clause boundary (':' or ';') ONLY if complete phrase
            if ":" in s and len(s.split(":", 1)[0].strip()) <= lim and len(s.split(":", 1)[0].strip()) >= 18:
                return s.split(":", 1)[0].strip()
            return ""

        # Target <= 292 chars (strictly <= 300 Bluesky cap) with ZERO inline URLs, ZERO '…' truncation + 1 trailing tag!
        def _compose_bsky(h_lim: int, l_lim: int, q_lim: int = 95) -> str:
            h_p = _complete_sentence_fit(head, h_lim) or (head[:h_lim].rsplit(" ", 1)[0] if (lang != "ja" and " " in head[:h_lim]) else head[:h_lim]).rstrip(" ,.;:-:")
            l_p = _complete_sentence_fit(lead, l_lim) if l_lim > 0 else ""
            q_p = raw_q if (raw_q and len(raw_q) <= q_lim) else ""
            if q_p and not q_p.endswith(("?", "？")):
                q_p = f"{q_p}？" if lang == "ja" else f"{q_p}?"
            chunks = [c for c in (h_p, l_p, q_p) if c]
            body = "\n\n".join(chunks)
            return f"{body}\n\n{single_tag}".strip()

        text = _compose_bsky(95, 165, 95)
        for hl, ll, ql in ((95, 130, 95), (90, 110, 95), (90, 95, 95), (95, 0, 95), (85, 0, 80), (85, 0, 0)):
            if len(text) <= 292 and "…" not in text and "..." not in text:
                break
            text = _compose_bsky(hl, ll, ql)

        assert_bsky_clean_text_and_single_tag(div_u, text)
        facets = compute_utf8_tag_facets(text, tag=single_tag)
        weighted_len = len(text)

        card_title = f"{wcfg['brand']}: {head[:68]}"
        card_desc = (
            "No-password 60s 2000-2025 ETF stress-test + free 2-page crash-recovery sample PDF."
            if div_u == "TOM"
            else (
                "Before a $300 bone-age X-ray: Free 30s US CDC 2000 percentile check (3 fields, ft/in, no email) + free 2p PDF."
                if div_u == "KFG"
                else "暴落時に狼狽売りしない新NISA×個人向け国債比率を25年データ(-27.8% vs -50.9%)で30秒確認＋無料2p見本PDF（教育目的・非投資助言）。"
            )
        )
        reply_text = build_contextual_bsky_reply_text(div_u, head, lead, seed_eff, ledger=active_ledger)
        assert_bsky_current_law_facts(div_u, reply_text)
        assert_bsky_no_truncation(reply_text)
    else:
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
        "bsky_track": track_l if plat_l == "bsky" else "",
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
        "embed_title": card_title,
        "embed_description": card_desc,
        "reply_text": reply_text,
        "card_png_path": str(card_path),
        "card_png_bytes": card_bytes,
        "facets": facets,
        "char_len": len(text),
        "utf8_bytes": len(text.encode("utf-8")),
        "x_weighted_len": weighted_len if plat_l == "x" else None,
        "no_link_shield": True,
    }


# ==============================================================================
# Official Publishers (Bluesky uploadBlob Card/Reply A/B + X $0.015 No-Link)
# ==============================================================================
def _bsky_create_session_with_did_fallback(
    div_u: str,
    handle: str,
    app_pw: str,
) -> Tuple[Dict[str, Any], str]:
    """
    Authenticates with Bluesky `createSession` using an automatic immutable-DID safety net:
      - Tries configured `BLUESKY_HANDLE_<DIV>` first (when present), then immediately falls back
        to `BLUESKY_IMMUTABLE_DIDS[div_u]` on HTTP 401/400 so custom-domain handle migration NEVER
        breaks GitHub Actions when legacy `*.bsky.social` secrets have not been rotated yet!
      - If `handle` is empty, authenticates directly via `BLUESKY_IMMUTABLE_DIDS[div_u]`.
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
        req_s = urllib.request.Request(
            BLUESKY_CREATE_SESSION_URL,
            data=json.dumps({"identifier": ident, "password": app_pw}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOfficial/2.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req_s, timeout=20) as rs:
                sess = json.loads(rs.read().decode("utf-8", errors="replace"))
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


def _bsky_upload_blob(jwt: str, png_path: Path) -> Optional[Dict[str, Any]]:
    raw = png_path.read_bytes()
    if len(raw) >= BLUESKY_MAX_BLOB_BYTES:
        raise BlueskyPolicyBlockedError(f"Bluesky blob too large: {len(raw)} bytes >= {BLUESKY_MAX_BLOB_BYTES}")
    req = urllib.request.Request(
        BLUESKY_UPLOAD_BLOB_URL,
        data=raw,
        headers={
            "Authorization": f"Bearer {jwt}",
            "Content-Type": "image/png",
            "User-Agent": "DreamCompany-BskyOfficial/2.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        body = json.loads(r.read().decode("utf-8", errors="replace"))
    blob = body.get("blob")
    return blob if isinstance(blob, dict) else None


def publish_bluesky_post(
    spec: Dict[str, Any],
    dry_run: bool = False,
    ledger_path: Path = LEDGER_PATH,
    now_kst: Optional[dt.datetime] = None,
    reply_delay_override_sec: Optional[float] = None,
) -> Dict[str, Any]:
    div_u = spec["division"]
    date_str = spec["date"]
    track_l = str(spec.get("bsky_track") or "card").lower()
    assert_bsky_clean_text_and_single_tag(div_u, spec["text"])
    if spec.get("reply_text"):
        assert_bsky_current_law_facts(div_u, spec["reply_text"])
        assert_bsky_no_truncation(spec["reply_text"])
    ledger = load_social_ledger(ledger_path)

    is_dup_14d, dup_reason = is_bsky_duplicate_within_14d(
        ledger, div_u, str(spec.get("headline") or ""), spec["text"], date_str
    )
    if is_dup_14d:
        raise BlueskyDuplicateBlockedError(f"[BSKY_14D_DUPLICATE_BLOCKED] {div_u}: {dup_reason}")

    cd_until = get_active_cooldown_until(ledger, div_u, "bsky", now_kst=now_kst)
    if cd_until:
        return {"ok": True, "skipped": f"cooldown_active_until:{cd_until}", "division": div_u, "platform": "bsky", "bsky_track": track_l}

    if count_posts_today(ledger, div_u, "bsky", date_str, bsky_track=track_l) >= 1:
        return {"ok": True, "skipped": f"track_already_published_today({track_l})", "division": div_u, "platform": "bsky", "bsky_track": track_l}
    if count_posts_today(ledger, div_u, "bsky", date_str) >= MAX_BSKY_POSTS_PER_DIV_PER_DAY:
        return {"ok": True, "skipped": f"daily_cap_reached({MAX_BSKY_POSTS_PER_DIV_PER_DAY}/day)", "division": div_u, "platform": "bsky", "bsky_track": track_l}

    if dry_run:
        embed_preview = (
            {
                "$type": "app.bsky.embed.external",
                "external": {"uri": spec["link"], "title": spec["embed_title"], "description": spec["embed_description"]},
            }
            if track_l in ("card", "card_midday")
            else {
                "main_embed": {"$type": "app.bsky.embed.images", "alt": spec["embed_title"]},
                "self_reply_embed": {
                    "$type": "app.bsky.embed.external",
                    "external": {"uri": spec["link"], "title": spec["embed_title"], "description": spec["embed_description"]},
                },
            }
        )
        return {
            "ok": True,
            "status": f"dry_run_bsky_{track_l}_ready",
            "division": div_u,
            "platform": "bsky",
            "bsky_track": track_l,
            "go_slug": spec["go_slug"],
            "single_hashtag": spec["single_hashtag"],
            "char_len": spec["char_len"],
            "utf8_bytes": spec["utf8_bytes"],
            "card_png_bytes": spec["card_png_bytes"],
            "facets": spec["facets"],
            "embed_preview": embed_preview,
            "link": spec["link"],
            "endpoint": BLUESKY_CREATE_RECORD_URL,
        }

    handle = os.getenv(f"BLUESKY_HANDLE_{div_u}", "").strip()
    app_pw = os.getenv(f"BLUESKY_APP_PASSWORD_{div_u}", "").strip()
    immutable_did = BLUESKY_IMMUTABLE_DIDS.get(div_u, "").strip()
    if not app_pw or (not handle and not immutable_did):
        return {"ok": True, "skipped": "awaiting_official_bluesky_secrets", "division": div_u, "platform": "bsky", "bsky_track": track_l}

    try:
        # 1. createSession (with automatic immutable DID fallback on HTTP 401/400!)
        sess, login_identifier = _bsky_create_session_with_did_fallback(div_u, handle, app_pw)
        did = str(sess.get("did") or "")
        jwt = str(sess.get("accessJwt") or "")
        sess_handle = str(sess.get("handle") or handle)
        if not did or not jwt:
            return {"ok": False, "error": "bsky_session_missing_did_or_jwt", "division": div_u, "platform": "bsky", "bsky_track": track_l}

        # 1b. Idempotent 1-time custom-domain handle migration (non-fatal if DNS still propagating)
        handle_sync = _bsky_ensure_custom_domain_handle(div_u, jwt, sess_handle)
        active_handle = str(handle_sync.get("handle") or sess_handle)

        # 2. uploadBlob (1200x675 high-contrast PNG < 900KB)
        blob = _bsky_upload_blob(jwt, Path(spec["card_png_path"]))
        if not blob:
            return {"ok": False, "error": "bsky_upload_blob_failed", "division": div_u, "platform": "bsky", "bsky_track": track_l}

        created_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        if track_l in ("card", "card_midday"):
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

        record_payload: Dict[str, Any] = {
            "$type": "app.bsky.feed.post",
            "text": spec["text"],
            "langs": [spec["lang"]],
            "facets": spec["facets"],
            "embed": main_embed,
            "createdAt": created_iso,
        }

        # 3. createRecord (main post)
        req_r = urllib.request.Request(
            BLUESKY_CREATE_RECORD_URL,
            data=json.dumps({"repo": did, "collection": "app.bsky.feed.post", "record": record_payload}, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOfficial/2.0"},
            method="POST",
        )
        with urllib.request.urlopen(req_r, timeout=20) as rr:
            body = json.loads(rr.read().decode("utf-8", errors="replace"))
        uri = str(body.get("uri") or "")
        cid = str(body.get("cid") or "")

        # 4. If `reply` or `reply_midday` track: natural 30~90s random delay -> contextual self-reply external card (/go/bsky-reply)
        reply_uri = ""
        reply_delay_used = 0.0
        if track_l in ("reply", "reply_midday") and uri and cid:
            reply_delay_used = (
                max(0.0, float(reply_delay_override_sec))
                if reply_delay_override_sec is not None
                else round(random.uniform(BLUESKY_SELF_REPLY_DELAY_MIN_SEC, BLUESKY_SELF_REPLY_DELAY_MAX_SEC), 2)
            )
            if reply_delay_used > 0.0:
                time.sleep(reply_delay_used)
            reply_record = {
                "$type": "app.bsky.feed.post",
                "text": spec["reply_text"],
                "langs": [spec["lang"]],
                "reply": {
                    "root": {"uri": uri, "cid": cid},
                    "parent": {"uri": uri, "cid": cid},
                },
                "embed": {
                    "$type": "app.bsky.embed.external",
                    "external": {
                        "uri": spec["link"],
                        "title": spec["embed_title"][:120],
                        "description": spec["embed_description"][:240],
                        "thumb": blob,
                    },
                },
                "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            }
            req_rep = urllib.request.Request(
                BLUESKY_CREATE_RECORD_URL,
                data=json.dumps({"repo": did, "collection": "app.bsky.feed.post", "record": reply_record}, ensure_ascii=False).encode("utf-8"),
                headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOfficial/2.0"},
                method="POST",
            )
            with urllib.request.urlopen(req_rep, timeout=20) as rrep:
                rep_body = json.loads(rrep.read().decode("utf-8", errors="replace"))
            reply_uri = str(rep_body.get("uri") or "")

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
            "reply_text": spec.get("reply_text", "") if track_l in ("reply", "reply_midday") else "",
            "reply_delay_sec": reply_delay_used,
            "post_uri": uri,
            "reply_uri": reply_uri,
            "link": spec["link"],
            "status": "published_live",
            "published_at_kst": dt.datetime.now(KST).isoformat(),
        })
        ledger["posts"] = ledger["posts"][-300:]
        save_social_ledger(ledger, ledger_path)
        return {
            "ok": True,
            "status": "published_live",
            "division": div_u,
            "platform": "bsky",
            "bsky_track": track_l,
            "login_identifier": login_identifier,
            "active_handle": active_handle,
            "handle_sync": handle_sync,
            "go_slug": spec["go_slug"],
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
                    spec = build_social_post_spec(
                        div_u, "bsky", date_str=today, week_seed=day_seed, matrix_db=matrix_db, bsky_track=trk
                    )
                    pub = publish_bluesky_post(spec, dry_run=dry_run, ledger_path=ledger_path)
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
            else:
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

    return {
        "ok": all(bool((r.get("publish") or {}).get("ok")) for r in results),
        "date": today,
        "dry_run": dry_run,
        "allowed_divisions": list(ALLOWED_GLOBAL_SOCIAL_DIVS),
        "excluded_ko_divisions": sorted(EXCLUDED_KO_DIVS),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Dream Company Bluesky (3x/day: 2x Card Winner + 1x Reply A/B) & X ($0.015 No-Link Shield) Publisher"
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate specs, PNG cards, UTF-8 tag facets & OAuth without network calls")
    parser.add_argument("--date", type=str, default="", help="Override YYYY-MM-DD date")
    parser.add_argument("--divs", type=str, default="TOM,KFG,GBA", help="Comma-separated divisions (TOM,KFG,GBA)")
    parser.add_argument("--platform", choices=["all", "bsky", "x"], default="all")
    parser.add_argument(
        "--bsky-track",
        choices=["card", "card_midday", "reply", "reply_midday", "both", "all"],
        default="card",
        help="Bluesky track (morning=card, lunch=card_midday or reply_midday, evening=reply, both=card+reply, all=3x/day)",
    )
    args = parser.parse_args()

    divs = tuple(d.strip().upper() for d in args.divs.split(",") if d.strip())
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
