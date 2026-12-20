#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/promo_precision_engine.py
================================================================================
Dream Company — [PROMO-PRECISION-ENGINE-01] Unified Precision Promo Engine
Scope: Strictly KFK (Div 5) & TOM (Div 1) ONLY (#82 FOCUS-2-BIZ-01).
       KFG / GBA / HERO: 0B untouched. Banked MP4s: 0 re-renders. Flow: 0 cr.

4 Integrated Pillars:
  (A) 3-Rule Content & Hook Standard:
      1) Conclusion-First 1.5s / Line-1 Hook (zero greeting/filler intros)
      2) Save-Inducing Criteria Table / 3-Point Checklist Structure
      3) Target-Authentic Seasonality:
         - KFK: "겨울방학 끝나기 전" / "새 학기 키 재기 전"
         - TOM: "Before Dec 31 RMD & Year-End 401(k)/IRA Rebalancing" (ZERO Korean ISA!)
      + Zero "1:1 / 1대1" across ALL new copy (honors promo_hard_gate kfk_1to1 & TOM one_to_one):
         - KFK: "우리 아이 전용 맞춤 성장 요약"
         - TOM: "scenario-matched stress-test summary"
  (B) Content-to-Landing Topic Deep-Link Whitelist Contract (100% synced with homepage /go/*):
      - TOM: 20 direct `/go/t-*` slugs covering all 21 `/tools/<slug>` + `/go/threads-tools` + `/go/threads`
      - KFK: 5 topic families x 3 channels (`/go/{th,yt,ig}-{sleep,nutri,posture,act,bone}`) + `/go/threads-rc`
  (C) RSI-LOOP-01 Weekly 70/30 Winner Cloning (`save_rate + /go/ clicks`, NOT raw views):
      - Top 70% (`CLONE_70`) cloned into next-week variants; Bottom 30% (`CULL_30`) retired.
      - Safe fallback weighting when a channel API does not expose `saves` (never fabricates saves).
  (D) Target Golden-Time Schedule Table + Gap-Fill CTA Builders + AI Reply Draft Generator:
      - KFK: 09:30 KST & 21:30 KST (12h Meta-safe gap)
      - TOM: 08:30 ET (22:30 KST EST) & 15:00 ET (05:00 KST EST), enforcing >=8h Meta same-account & >=45m cross-account rules
      - AI Reply Draft Generator: outputs JSON/Markdown drafts & feeds official YouTube comment loop ONLY;
        Instagram auto-reply API remains STRICTLY OFF per Meta 4 Safety Rules!
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

KST = dt.timezone(dt.timedelta(hours=9))

# ---------------------------------------------------------------------------
# Pillar (B): Exact Content-to-Landing Deep-Link Whitelist Contract
# ---------------------------------------------------------------------------
TOM_DOMAIN = "https://truthofmarket.com"
KFK_DOMAIN = "https://kidsfit.co.kr"

TOM_TOOL_SLUG_TO_GO_PATH: Dict[str, str] = {
    "4-percent-rule-bear-market-start": "/go/t-4pct",
    "first-year-crash-survival": "/go/t-crash",
    "safe-withdrawal-rate-crash-tester": "/go/t-swr",
    "rmd-sgov-buffer": "/go/t-rmd",
    "sgov-cash-sweep-drag-calculator": "/go/t-sweep",
    "smh-xlv-drawdown-recovery-calculator": "/go/t-smhxlv",
    "irmaa-2026-bracket-cliff": "/go/t-irmaa",
    "medicare-irmaa-property-sale-63": "/go/t-irmaa63",
    "retire-at-62-401k-withdrawal": "/go/t-r62",
    "rule-of-55-401k-bridge": "/go/t-rule55",
    "retire-at-58-aca-subsidy-bridge": "/go/t-aca58",
    "roth-conversion-ladder-62": "/go/t-roth62",
    "roth-conversion-ladder-bracket-estimator": "/go/t-rothb",
    "social-security-62-vs-67-breakeven": "/go/t-ss2",
    "social-security-62-vs-67-vs-70-breakeven": "/go/t-ss3",
    "retirement-healthcare-inflation-after-60": "/go/t-health",
    "dividend-trap-vs-total-return-buffer": "/go/t-div",
    "treasury-ladder-vs-sgov-yield": "/go/t-tladder",
    "pension-lump-sum-vs-annuity-calculator": "/go/t-pension",
    "couple-retirement-longevity-gap-planner": "/go/t-couple",
    "smh-fear-greed": "/go/t-smhxlv",
    "tools-hub": "/go/threads-tools",
}

TOM_TOPIC_ID_TO_GO_PATH: Dict[str, str] = {
    "tom_market_recovered_money_didnt": "/go/t-crash",
    "tom_cash_buffer_12_24_60mo": "/go/t-swr",
    "tom_social_security_62_67_70": "/go/t-ss3",
    "tom_401k_5yr_crash_math": "/go/t-4pct",
    "tom_medicare_irmaa_2400": "/go/t-irmaa",
    "tom_idle_cash_001_sweep": "/go/t-sweep",
    "tom_1pct_fee_eats_28pct": "/go/t-swr",
    "tom_lost_decade_2000_2010": "/go/t-crash",
    "tom_tdf_2030_hidden_bonds": "/go/t-tladder",
    "tom_56mo_vs_17mo_balance": "/go/t-smhxlv",
    "tom_rmd_age73_bracket_jump": "/go/t-rmd",
    "tom_10pct_yield_trap": "/go/t-div",
    "tom_24mo_treasury_shield": "/go/t-tladder",
    "tom_dec31_rmd_rebalance_3checks": "/go/t-rmd",
    "tom_sgov_cushion_by_portfolio_table": "/go/t-tladder",
}

TOM_ALLOWED_DEEP_GO_PATHS = frozenset(
    set(TOM_TOOL_SLUG_TO_GO_PATH.values()) | {"/go/threads", "/go/threads-tools", "/go/yt", "/go/yt-a", "/go/yt-b", "/go/yt-fg", "/go/ig", "/go/ig-b"}
)

KFK_FOCUS_TO_CHANNEL_GO_PATH: Dict[str, Dict[str, str]] = {
    "sleep": {"threads": "/go/th-sleep", "youtube": "/go/yt-sleep", "instagram": "/go/ig-sleep"},
    "nutri": {"threads": "/go/th-nutri", "youtube": "/go/yt-nutri", "instagram": "/go/ig-nutri"},
    "posture": {"threads": "/go/th-posture", "youtube": "/go/yt-posture", "instagram": "/go/ig-posture"},
    "act": {"threads": "/go/th-act", "youtube": "/go/yt-act", "instagram": "/go/ig-act"},
    "bone": {"threads": "/go/th-bone", "youtube": "/go/yt-bone", "instagram": "/go/ig-bone"},
    "reading_club": {"threads": "/go/threads-rc", "youtube": "/go/yt-b", "instagram": "/go/ig-b"},
    "general": {"threads": "/go/threads", "youtube": "/go/yt-b", "instagram": "/go/ig-b"},
}

KFK_TOPIC_ID_TO_FOCUS: Dict[str, str] = {
    "kfk_meta_parent_170_158_reversal": "bone",
    "kfk_meta_kdca_percentile_check": "bone",
    "kfk_meta_bone_age_2yr_gap": "bone",
    "kfk_rev_desk_elbow_angle": "posture",
    "kfk_rev_bedroom_temp_20c": "sleep",
    "kfk_rev_pillow_neck_4cm": "sleep",
    "kfk_rev_shoe_size_6mo": "bone",
    "kfk_rev_late_fruit_insulin": "nutri",
    "kfk_rev_fluorescent_9pm": "sleep",
    "kfk_rev_backpack_weight_10pct": "posture",
    "kfk_rev_weekend_sleepin_jetlag": "sleep",
    "kfk_rev_morning_sunlight_10m": "sleep",
    "kfk_rev_chair_footrest_posture": "posture",
    "kfk_rev_dinner_protein_order": "nutri",
    "kfk_rev_calf_stretch_3min": "act",
    "kfk_rev_bone_age_6mo_lag": "bone",
    "kfk_rev_morning_vs_night_2cm": "posture",
    "kfk_winter_break_3_loss_habits": "sleep",
    "kfk_age_height_cutline_table": "bone",
}

KFK_ALLOWED_THREADS_GO_PATHS = frozenset(
    {"/go/threads", "/go/threads-rc", "/go/th-sleep", "/go/th-nutri", "/go/th-posture", "/go/th-act", "/go/th-bone"}
)
KFK_ALLOWED_YT_GO_PATHS = frozenset(
    {"/go/yt", "/go/yt-a", "/go/yt-b", "/go/yt-sleep", "/go/yt-nutri", "/go/yt-posture", "/go/yt-act", "/go/yt-bone"}
)
KFK_ALLOWED_IG_GO_PATHS = frozenset(
    {"/go/ig", "/go/ig-b", "/go/ig-sleep", "/go/ig-nutri", "/go/ig-posture", "/go/ig-act", "/go/ig-bone"}
)


def detect_kfk_focus(text_or_id: str, category: str = "") -> str:
    """Deterministically classifies a KFK post/topic/comment into sleep|nutri|posture|act|bone|reading_club."""
    cat_l = str(category or "").strip().lower()
    if cat_l == "little_paws_reading_club":
        return "reading_club"
    raw = str(text_or_id or "").strip()
    low = raw.lower()
    if low in KFK_FOCUS_TO_CHANNEL_GO_PATH:
        return low
    if raw in KFK_TOPIC_ID_TO_FOCUS:
        return KFK_TOPIC_ID_TO_FOCUS[raw]

    # Reading club signals
    if any(k in low for k in ("reading_club", "little_paws", "momo", "모모", "리틀포즈", "그림책", "book 1", "영어 동화")):
        return "reading_club"
    # Activity / exercise signals (check before generic sleep/bone words!)
    if any(k in low for k in (
        "jump_rope", "calf_stretch", "stretch", "outdoor", "exercise", "줄넘기", "스트레칭",
        "종아리", "허벅지", "야외 활동", "활동 체크리스트", "일상 운동", "가벼운 운동", "농구", "수영", "달리기", "체육",
    )):
        return "act"
    # Posture / measurement mechanics signals
    if any(k in low for k in (
        "desk", "chair", "backpack", "elbow", "footrest", "90_degree", "posture", "morning_vs", "evening_15mm",
        "책상", "의자", "발받침", "책가방", "척추", "어깨", "거북목", "바른 자세", "측정 기준표", "자세 습관",
    )):
        return "posture"
    # Nutrition signals
    if any(k in low for k in (
        "breakfast", "egg", "protein", "snack", "dinner", "fruit", "milk", "water", "calcium", "nutri",
        "단백질", "달걀", "두부", "우유", "식단", "아침을 거르", "저녁밥", "국물", "과일", "간식", "과자", "야식", "식습관", "칼슘",
    )):
        return "nutri"
    # Sleep signals
    if any(k in low for k in (
        "sleep", "10pm", "tablet", "dark_room", "bedtime", "morning_sunlight", "winter_break", "weekend_sleep",
        "수면", "취침", "통잠", "늦잠", "소등", "형광등", "암막", "침실", "베개", "태블릿", "이불", "시차 수면", "겨울방학 끝나기 전 꼭 막아야",
    )):
        return "sleep"
    # Bone-age / percentile / velocity signals
    if any(k in low for k in (
        "bone", "뼈나이", "예상키", "부모 키", "중간키", "백분위", "성장속도", "개월 수",
        "1월생", "12월생", "135cm", "170", "158", "clinic", "소아과", "소아청소년과",
        "two_band", "checkup", "shoe", "신발", "annual", "spurt", "급성장", "커트라인",
        "평균키", "boy_girl", "sibling", "형제", "preschool", "유치원", "dad_170", "parent",
    )):
        return "bone"
    return "bone"


def detect_tom_tool_slug(text_or_id: str) -> str:
    """Deterministically maps a TOM topic ID, slug, or comment text to one of the 21 live tool slugs."""
    raw = str(text_or_id or "").strip()
    low = raw.lower()
    if raw in TOM_TOOL_SLUG_TO_GO_PATH:
        return raw
    if raw in TOM_TOPIC_ID_TO_GO_PATH:
        target_go = TOM_TOPIC_ID_TO_GO_PATH[raw]
        for sl, gp in TOM_TOOL_SLUG_TO_GO_PATH.items():
            if gp == target_go:
                return sl

    rules: Tuple[Tuple[Tuple[str, ...], str], ...] = (
        (("property sale", "home sale", "downsizing", "500k exclusion", "house sale", "irmaa63"), "medicare-irmaa-property-sale-63"),
        (("irmaa", "medicare surcharge", "2,400", "2400", "part b", "lookback"), "irmaa-2026-bracket-cliff"),
        (("rmd", "age 73", "73 required", "dec 31", "december 31", "year-end rebalance"), "rmd-sgov-buffer"),
        (("0.01%", "sweep", "idle cash", "idle $100", "bank sweep"), "sgov-cash-sweep-drag-calculator"),
        (("rule of 55", "rule55", "age 55", "55 and 59.5", "72(t)"), "rule-of-55-401k-bridge"),
        (("aca", "retire at 58", "age 58", "subsidy", "magi", "84 months"), "retire-at-58-aca-subsidy-bridge"),
        (("retire at 62", "age 62", "age-62", "62 401(k)"), "retire-at-62-401k-withdrawal"),
        (("roth", "bracket headroom", "bracket estimator"), "roth-conversion-ladder-bracket-estimator"),
        (("roth conversion", "5-year clock", "roth ladder"), "roth-conversion-ladder-62"),
        (("62 vs 67 vs 70", "62, 67, or 70", "age 70", "social security", "ss3"), "social-security-62-vs-67-vs-70-breakeven"),
        (("62 vs 67", "ss2"), "social-security-62-vs-67-breakeven"),
        (("healthcare inflation", "medical cost", "dental", "ltc", "after 60", "medigap"), "retirement-healthcare-inflation-after-60"),
        (("dividend", "10% yield", "8% dividend", "yield trap", "high-yield"), "dividend-trap-vs-total-return-buffer"),
        (("pension", "lump sum", "annuity", "cola"), "pension-lump-sum-vs-annuity-calculator"),
        (("couple", "widow", "spouse", "survivor", "longevity gap"), "couple-retirement-longevity-gap-planner"),
        (("smh", "xlv", "56 months", "17 months", "fear & greed", "fear and greed", "rebalance"), "smh-xlv-drawdown-recovery-calculator"),
        (("treasury ladder", "t-bill ladder", "sgov", "t-bill", "24 months", "cash cushion", "bond fund", "2022"), "treasury-ladder-vs-sgov-yield"),
        (("4% rule", "4 percent", "401(k) withdrawal", "first 5 years"), "4-percent-rule-bear-market-start"),
        (("first-year crash", "year 1", "sequence risk", "lost decade", "market recovered", "5-year"), "first-year-crash-survival"),
        (("guardrail", "safe withdrawal", "swr", "advisory fee", "1% fee", "12, 24, or 60"), "safe-withdrawal-rate-crash-tester"),
    )
    for keywords, slug in rules:
        if any(kw in low for kw in keywords):
            return slug
    return "tools-hub"


def resolve_topic_deep_link(
    div: str,
    topic_or_slug: str = "",
    *,
    channel: str = "threads",
    category: str = "",
    full_url: bool = True,
) -> Dict[str, str]:
    """
    Resolves exact topic-matched `/go/*` deep link for KFK or TOM.
    Returns `{division, channel, topic_key, go_path, url}`.
    """
    div_u = str(div or "").strip().upper()
    ch_l = str(channel or "threads").strip().lower()
    if ch_l in ("yt", "shorts", "youtube_shorts"):
        ch_l = "youtube"
    elif ch_l in ("ig", "reels", "instagram_reels"):
        ch_l = "instagram"
    elif ch_l not in ("threads", "youtube", "instagram"):
        ch_l = "threads"

    if div_u == "TOM":
        slug = detect_tom_tool_slug(topic_or_slug)
        go_path = TOM_TOOL_SLUG_TO_GO_PATH.get(slug, "/go/threads-tools")
        if slug == "tools-hub":
            if ch_l == "youtube":
                go_path = "/go/yt-b"
            elif ch_l == "instagram":
                go_path = "/go/ig-b"
            else:
                go_path = "/go/threads-tools"
        url = f"{TOM_DOMAIN}{go_path}" if full_url else go_path
        return {
            "division": "TOM",
            "channel": ch_l,
            "topic_key": slug,
            "go_path": go_path,
            "url": url,
        }

    if div_u == "KFK":
        focus = detect_kfk_focus(topic_or_slug, category=category)
        ch_map = KFK_FOCUS_TO_CHANNEL_GO_PATH.get(focus, KFK_FOCUS_TO_CHANNEL_GO_PATH["general"])
        go_path = ch_map.get(ch_l, ch_map["threads"])
        url = f"{KFK_DOMAIN}{go_path}" if full_url else go_path
        return {
            "division": "KFK",
            "channel": ch_l,
            "topic_key": focus,
            "go_path": go_path,
            "url": url,
        }

    raise ValueError(f"[FOCUS-2-BIZ-01] promo_precision_engine supports ONLY KFK and TOM (got {div_u!r})")


# ---------------------------------------------------------------------------
# Pillar (A) + (D): 3-Rule Content Validator & Gap-Fill CTA Builders
# ---------------------------------------------------------------------------
KFK_FILLER_OPENERS_RE = re.compile(
    r"^(?:안녕하세요|반갑습니다|여러분\s*안녕|오늘은\s*.{0,25}알아보|이번\s*영상에서는)",
    re.I,
)
TOM_FILLER_OPENERS_RE = re.compile(
    r"^(?:hi\s+everyone|hello\s+everyone|hey\s+guys|welcome\s+back|in\s+this\s+video|today\s+we(?:'re|\s+are)\s+going\s+to)",
    re.I,
)
ONE_TO_ONE_FORBIDDEN_RE = re.compile(r"\b1:1\b|1대1|\b1-to-1\b", re.I)
TOM_KOREAN_ISA_FORBIDDEN_RE = re.compile(r"(?<![A-Za-z])ISA(?![A-Za-z])")
HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")

KFK_SEASONAL_ANCHORS = ("겨울방학 끝나기 전", "새 학기 키 재기 전", "겨울방학", "새 학기")
TOM_SEASONAL_ANCHORS = (
    "Before Dec 31",
    "Dec 31",
    "Year-End",
    "RMD",
    "401(k)/IRA Rebalancing",
)

KFK_TABLE_CHECKLIST_RE = re.compile(r"(?:\b1\)|\b1\.|①|체크리스트|기준표|커트라인|점검표|3가지|비교표|cm\s*/\s*년|cm/년|±8\.5cm)")
TOM_TABLE_CHECKLIST_RE = re.compile(
    r"(?:\b1\)|\b1\.|checklist|table|benchmark|3\s+(?:numbers|checks|rules|items)|\$500K|\$1M|\$1\.5M|24-month|SGOV)",
    re.I,
)


def validate_precision_hook_rules(
    div: str,
    text: str,
    *,
    first_reply: str = "",
    require_table_or_checklist: bool = False,
    require_seasonality: bool = False,
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Deterministic validation of the [PROMO-PRECISION-ENGINE-01] 3 content rules + compliance locks:
      1) Conclusion-first opener (zero filler greeting, concrete number/conclusion)
      2) Save-inducing table/checklist signal
      3) Target-authentic seasonality (KFK winter break / new semester; TOM Before Dec 31 RMD & Rebalancing)
      4) Strict compliance: zero '1:1 / 1대1', zero Korean 'ISA' on TOM, Zero-Hangul on TOM, zero em-dash '—'.
    """
    div_u = str(div or "").strip().upper()
    if div_u not in ("KFK", "TOM"):
        return False, [f"unsupported_division:{div_u}"], {}

    body = str(text or "").strip()
    reply = str(first_reply or "").strip()
    combined = f"{body}\n{reply}".strip()
    first_line = body.splitlines()[0].strip() if body else ""
    errs: List[str] = []

    if "\u2014" in combined:
        errs.append("em_dash_forbidden")
    if ONE_TO_ONE_FORBIDDEN_RE.search(combined):
        errs.append("literal_1to1_forbidden_use_precision_summary")

    if div_u == "KFK":
        if KFK_FILLER_OPENERS_RE.search(first_line):
            errs.append("kfk_filler_greeting_opener")
        has_table = bool(KFK_TABLE_CHECKLIST_RE.search(body))
        has_season = any(tok in body for tok in KFK_SEASONAL_ANCHORS)
    else:
        if HANGUL_RE.search(combined):
            errs.append("tom_hangul_forbidden")
        if TOM_KOREAN_ISA_FORBIDDEN_RE.search(combined):
            errs.append("tom_korean_isa_forbidden")
        if TOM_FILLER_OPENERS_RE.search(first_line):
            errs.append("tom_filler_greeting_opener")
        has_table = bool(TOM_TABLE_CHECKLIST_RE.search(body))
        has_season = any(tok.lower() in body.lower() for tok in TOM_SEASONAL_ANCHORS)

    has_number_or_contrast = bool(re.search(r"\d|vs\.?|아니라|대신|비어|실수|손해|cliff|crash|gap|missing", first_line, re.I))
    if not first_line:
        errs.append("empty_opener")
    elif not has_number_or_contrast:
        errs.append("opener_lacks_conclusion_or_number")

    if require_table_or_checklist and not has_table:
        errs.append("missing_save_table_or_checklist")
    if require_seasonality and not has_season:
        errs.append("missing_target_seasonality")

    meta = {
        "division": div_u,
        "first_line_len": len(first_line),
        "conclusion_first": has_number_or_contrast and not any("filler" in e for e in errs),
        "has_table_or_checklist": has_table,
        "has_seasonality": has_season,
    }
    return (len(errs) == 0), errs, meta


# ---------------------------------------------------------------------------
# [THREADS-HUMAN-VOICE-01] Fail-Closed Human-Voice Gate (KFK & TOM Threads)
# ---------------------------------------------------------------------------
THREADS_NUM_LIST_RE = re.compile(r"(?:^|\n)\s*(?:\d+\s*\)|\d+\.\s+)|[①②③④⑤⑥⑦⑧⑨⑩]")
THREADS_MIDDLE_DOT_RE = re.compile(r"\u00b7")
THREADS_STIFF_REPORT_HEADER_RE = re.compile(
    r"(?:기준표예요|체크리스트예요|체크표\s*\d*가지예요|비교표예요|점검표예요|"
    r"save\s+this\s+[^.!?\n]{0,45}(?:benchmark\s+table|checklist)|skip\s+generic\s+checklists)",
    re.I,
)
THREADS_BODY_PAREN_DISCLAIMER_RE = re.compile(
    r"\([^)]*(?:질병관리청|비의료|리틀포즈|not\s+financial\s+advice|educational|historical|not\s+medical\s+advice)[^)]*\)",
    re.I,
)
THREADS_BODY_RAW_DISCLAIMER_RE = re.compile(
    r"(?:질병관리청\s*2017\s*(?:기준|공개\s*성장도표\s*기준?)\s*비의료|비의료\s*(?:참고|교육\s*메모)|not\s+financial\s+advice)",
    re.I,
)
THREADS_ROBOTIC_REPLY_RE = re.compile(
    r"(?:기준표에서\s*['\"]?우리\s*아이\s*수치['\"]?만\s*비어\s*있어요|독서표에서\s*['\"]?우리\s*아이|"
    r"missing\s+from\s+this\s+table|scenario-matched)",
    re.I,
)
THREADS_URL_RE = re.compile(r"https?://\S+", re.I)


def validate_threads_human_voice(
    div: str,
    body: str,
    first_reply: str = "",
    *,
    require_first_reply: bool = True,
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Fail-Closed [THREADS-HUMAN-VOICE-01] 4-Law Gate for KFK & TOM Threads:
      Law 1: Zero AI-formatted body (0 numbered/circled lists, 0 middle-dot '·',
             0 stiff report headers, 0 parenthetical/raw legal disclaimers in body).
      Law 2: Lived-scene opener + natural 1-2 sentence paragraph breaks (`\\n\\n`).
      Law 3: Natural spoken voice (zero '1:1/1대1/1-to-1', zero em-dash '—', zero URL in body).
      Law 4: Conversational closing question (`?`) on the final non-empty line of body,
             with short natural disclaimer moved EXCLUSIVELY to the end of `first_reply`.
    """
    div_u = str(div or "").strip().upper()
    if div_u not in ("KFK", "TOM"):
        return False, [f"unsupported_division:{div_u}"], {}

    clean_body = str(body or "").strip()
    clean_reply = str(first_reply or "").strip()
    combined = f"{clean_body}\n{clean_reply}".strip()
    lines = [ln.strip() for ln in clean_body.splitlines() if ln.strip()]
    first_line = lines[0] if lines else ""
    last_line = lines[-1] if lines else ""
    errs: List[str] = []

    if not clean_body:
        errs.append("empty_body")
    if "\u2014" in combined:
        errs.append("em_dash_forbidden")
    if ONE_TO_ONE_FORBIDDEN_RE.search(combined):
        errs.append("one_to_one_forbidden")
    if THREADS_URL_RE.search(clean_body):
        errs.append("url_in_main_body_forbidden")
    if THREADS_NUM_LIST_RE.search(clean_body):
        errs.append("body_numbered_or_circled_list_forbidden")
    if THREADS_MIDDLE_DOT_RE.search(clean_body):
        errs.append("body_middle_dot_forbidden")
    if THREADS_STIFF_REPORT_HEADER_RE.search(clean_body):
        errs.append("body_stiff_report_header_forbidden")
    if THREADS_BODY_PAREN_DISCLAIMER_RE.search(clean_body) or THREADS_BODY_RAW_DISCLAIMER_RE.search(clean_body):
        errs.append("body_disclaimer_must_move_to_first_reply")
    if "\n\n" not in clean_body:
        errs.append("body_missing_paragraph_breathing")
    if not last_line.endswith("?"):
        errs.append("body_final_line_must_end_with_question_mark")

    if div_u == "KFK":
        if KFK_FILLER_OPENERS_RE.search(first_line):
            errs.append("kfk_filler_greeting_opener")
        if require_first_reply:
            if not clean_reply:
                errs.append("kfk_missing_first_reply")
            else:
                if "질병관리청" not in clean_reply or "비의료" not in clean_reply:
                    errs.append("kfk_first_reply_missing_short_disclaimer")
                if "https://kidsfit.co.kr/go/" not in clean_reply:
                    errs.append("kfk_first_reply_missing_go_link")
                if THREADS_ROBOTIC_REPLY_RE.search(clean_reply):
                    errs.append("kfk_first_reply_robotic_template")
    else:
        if HANGUL_RE.search(combined):
            errs.append("tom_hangul_forbidden")
        if TOM_KOREAN_ISA_FORBIDDEN_RE.search(combined):
            errs.append("tom_korean_isa_forbidden")
        if TOM_FILLER_OPENERS_RE.search(first_line):
            errs.append("tom_filler_greeting_opener")
        if require_first_reply:
            if not clean_reply:
                errs.append("tom_missing_first_reply")
            else:
                if "not financial advice" not in clean_reply.lower():
                    errs.append("tom_first_reply_missing_short_disclaimer")
                if "https://truthofmarket.com/go/" not in clean_reply:
                    errs.append("tom_first_reply_missing_go_link")
                if THREADS_ROBOTIC_REPLY_RE.search(clean_reply):
                    errs.append("tom_first_reply_robotic_template")

    meta = {
        "division": div_u,
        "paragraph_count": len([p for p in clean_body.split("\n\n") if p.strip()]),
        "ends_with_question": last_line.endswith("?"),
        "body_chars": len(clean_body),
        "first_reply_chars": len(clean_reply),
    }
    return (len(errs) == 0), errs, meta


# ---------------------------------------------------------------------------
# [PROMO-ALL-CHANNELS-CRAFT-01] Unified Human-Craft Channel Copy & Video Specs
# Scope: KFK & TOM ONLY (Flow 0 cr, 0 banked MP4 re-renders, KFG/GBA/HERO 0B)
# ---------------------------------------------------------------------------
HUMAN_CRAFT_VIDEO_SPEC_V1: Dict[str, Any] = {
    "spec_version": "human-craft-video-v1.0",
    "mission_id": "PROMO-ALL-CHANNELS-CRAFT-01",
    "applies_to_divisions": ["KFK", "TOM"],
    "applies_to_new_renders_only": True,
    "rerender_banked_mp4_forbidden": True,
    "tts_enabled": False,
    "bgm_target_lufs": -24.0,
    "bgm_lufs_range": [-26.0, -22.5],
    "bgm_style_by_div": {
        "KFK": "warm_everyday_acoustic_guitar",
        "TOM": "calm_everyday_acoustic_piano",
    },
    "cut_cadence_sec_min": 1.2,
    "cut_cadence_sec_max": 2.8,
    "forbid_uniform_mechanical_2s_cuts": True,
    "min_cut_spread_sec": 0.45,
    "card_style": "minimalist_paper_memo",
    "card_palette": {
        "bg_ivory_hex": "#FBF9F5",
        "bg_white_hex": "#FFFFFF",
        "text_ink_hex": "#1D2430",
        "text_muted_hex": "#5A6577",
        "neon_box_forbidden": True,
        "glow_border_forbidden": True,
        "emoji_forbidden": True,
    },
    "default_cut_durations_sec_by_div": {
        "KFK": [1.65, 2.35, 1.45, 2.60, 1.55, 2.45, 2.72],
        "TOM": [1.70, 2.40, 1.40, 2.65, 1.50, 2.50, 2.75],
    },
}

CHANNEL_MID_BODY_PAREN_DISC_RE = re.compile(
    r"\([^)]*(?:질병관리청|비의료|not\s+financial\s+advice|not\s+investment\s+advice|educational\s+(?:data|study|research)|historical\s+(?:study|data))[^)]*\)",
    re.I,
)


def validate_human_craft_channel_copy(
    div: str,
    text: str,
    *,
    surface: str = "youtube_desc",
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Fail-Closed [PROMO-ALL-CHANNELS-CRAFT-01] Copy Gate across KFK & TOM channels
    (YouTube descriptions, pinned comments, IG captions, Pinterest pins, reply drafts):
      - 0 line-start numbered lists (`1) 2) 3)` / `1. 2. 3.`) & 0 circled numbers (`① ② ③`)
      - 0 middle dots (`·`) anywhere in KFK/TOM copy
      - 0 mid-body parenthetical legal disclaimers (short 1-line disclaimer lives ONLY on the final line / end)
      - 0 robotic ad templates (`기준표에서 '우리 아이 수치'만 비어 있어요`, `missing from this table`, `scenario-matched`)
      - 0 em-dash (`—`), 0 `1:1 / 1대1 / 1-to-1`, 0 Hangul & Korean `ISA` on TOM.
    """
    div_u = str(div or "").strip().upper()
    if div_u not in ("KFK", "TOM"):
        return False, [f"unsupported_division:{div_u}"], {}

    raw = str(text or "").strip()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    body_lines = lines[:-1] if len(lines) >= 2 else []
    body_only = "\n".join(body_lines)
    last_line = lines[-1] if lines else ""
    errs: List[str] = []

    if not raw:
        errs.append("empty_copy")
    if "\u2014" in raw:
        errs.append("em_dash_forbidden")
    if ONE_TO_ONE_FORBIDDEN_RE.search(raw):
        errs.append("one_to_one_forbidden")
    if THREADS_NUM_LIST_RE.search(raw):
        errs.append("numbered_or_circled_list_forbidden")
    if THREADS_MIDDLE_DOT_RE.search(raw):
        errs.append("middle_dot_forbidden")
    if THREADS_ROBOTIC_REPLY_RE.search(raw):
        errs.append("robotic_ad_template_forbidden")

    # Mid-body parenthetical legal disclaimer check (final line / trailing end is allowed)
    if body_only and CHANNEL_MID_BODY_PAREN_DISC_RE.search(body_only):
        errs.append("mid_body_parenthetical_disclaimer_move_to_final_line")
    elif len(lines) == 1 and last_line:
        # On a single-line comment/reply, parenthetical disclaimer may appear ONLY at the very end
        for m in CHANNEL_MID_BODY_PAREN_DISC_RE.finditer(last_line):
            tail = last_line[m.end():].strip()
            if tail and not tail.startswith("->") and not tail.startswith("http"):
                errs.append("inline_mid_sentence_disclaimer_move_to_end")
                break
            if tail.startswith("->") or tail.startswith("http"):
                errs.append("disclaimer_must_be_after_link_at_end")
                break

    if div_u == "TOM":
        if HANGUL_RE.search(raw):
            errs.append("tom_hangul_forbidden")
        if TOM_KOREAN_ISA_FORBIDDEN_RE.search(raw):
            errs.append("tom_korean_isa_forbidden")

    return (len(errs) == 0), errs, {
        "division": div_u,
        "surface": surface,
        "line_count": len(lines),
        "char_count": len(raw),
    }


def validate_human_craft_video_spec(
    cut_durations_sec: Sequence[float],
    *,
    tts_enabled: bool = False,
    bgm_lufs: float = -24.0,
    has_neon_box: bool = False,
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Fail-Closed [PROMO-ALL-CHANNELS-CRAFT-01] New-Render Video Spec Validator:
      - Zero TTS (`tts_enabled=False`)
      - Zero neon boxes (`has_neon_box=False`, minimalist ivory/white paper card)
      - Calm acoustic/piano BGM near `-24.0 LUFS` (`[-26.0, -22.5]`)
      - Natural sentence-breathing cut cadence in `1.2s..2.8s` (forbids uniform mechanical 2.0s cuts!).
    """
    errs: List[str] = []
    durs = [round(float(x), 3) for x in cut_durations_sec]
    if len(durs) < 3:
        errs.append("too_few_cuts_min_3")
    if tts_enabled:
        errs.append("tts_must_be_off_for_human_craft")
    if has_neon_box:
        errs.append("neon_box_forbidden_use_minimalist_paper_card")
    lo_lufs, hi_lufs = HUMAN_CRAFT_VIDEO_SPEC_V1["bgm_lufs_range"]
    if not (lo_lufs <= float(bgm_lufs) <= hi_lufs):
        errs.append(f"bgm_lufs_out_of_range:{bgm_lufs}")
    if durs:
        lo_c = float(HUMAN_CRAFT_VIDEO_SPEC_V1["cut_cadence_sec_min"])
        hi_c = float(HUMAN_CRAFT_VIDEO_SPEC_V1["cut_cadence_sec_max"])
        if any(d < lo_c or d > hi_c for d in durs):
            errs.append(f"cut_duration_out_of_1_2_to_2_8s:{durs}")
        spread = round(max(durs) - min(durs), 3)
        if spread < float(HUMAN_CRAFT_VIDEO_SPEC_V1["min_cut_spread_sec"]):
            errs.append(f"uniform_mechanical_cuts_forbidden:spread={spread}s")
    return (len(errs) == 0), errs, {
        "spec_version": HUMAN_CRAFT_VIDEO_SPEC_V1["spec_version"],
        "cut_count": len(durs),
        "total_dur_sec": round(sum(durs), 2) if durs else 0.0,
        "cut_spread_sec": round(max(durs) - min(durs), 3) if durs else 0.0,
        "bgm_lufs": round(float(bgm_lufs), 2),
        "tts_enabled": bool(tts_enabled),
    }


def build_gap_fill_cta(
    div: str,
    *,
    topic_or_slug: str = "",
    channel: str = "threads",
    category: str = "",
    custom_url: str = "",
) -> str:
    """
    Generates the canonical [PROMO-ALL-CHANNELS-CRAFT-01] Human-Voice CTA
    paired with the exact topic-matched `/go/*` deep link.
    Short disclaimer sits strictly at the very end; zero '1:1 / 1대1', zero '·', de_ai score=0.
    """
    div_u = str(div or "").strip().upper()
    ch_l = str(channel or "threads").strip().lower()
    dl = resolve_topic_deep_link(div_u, topic_or_slug, channel=ch_l, category=category)
    url = custom_url.strip() or dl["url"]
    short_url = url.replace("https://", "").replace("http://", "")

    if div_u == "KFK":
        if dl["topic_key"] == "reading_club" and ch_l == "threads":
            return (
                "잠자리 전에 아이랑 펼쳐보기 좋게 수달 모모 첫 권이랑 원어민 음성, 활동지를 한곳에 모아뒀어요. "
                f"편하실 때 받아서 같이 읽어보세요 -> {url} (질병관리청 2017 기준 참고용, 비의료)"
            )
        if ch_l in ("instagram", "ig", "reels"):
            return (
                "@kids_fit1 프로필 링크에 방금 적은 기준을 그대로 넣어 뒀어요. "
                f"우리 아이 나이랑 키만 넣어 편하게 확인해 보세요 ({short_url})\n"
                "(질병관리청 2017 기준 참고용, 비의료)"
            )
        if ch_l in ("youtube", "yt", "shorts"):
            return (
                "방금 영상에 나온 기준에 우리 아이 나이랑 키만 넣으면 바로 계산되게 정리해 뒀어요. "
                f"필요하실 때 편하게 확인해 보세요 -> {url} (질병관리청 2017 기준 참고용, 비의료)"
            )
        return (
            "방금 글에 적은 기준에 우리 아이 나이랑 키만 넣으면 바로 계산되게 정리해 뒀어요. "
            f"필요하실 때 편하게 확인해 보세요 -> {url} (질병관리청 2017 기준 참고용, 비의료)"
        )

    if div_u == "TOM":
        if ch_l in ("instagram", "ig", "reels"):
            return (
                "I put this exact math on one page via @truthofmarket profile link so you can test your own balance and monthly draw in a minute "
                f"({short_url})\n(educational study only, not financial advice)"
            )
        return (
            "I put the exact math from this note into a quick calculator so you can test your own balance and monthly draw in a minute "
            f"-> {url} (educational study only, not financial advice)"
        )

    raise ValueError(f"[FOCUS-2-BIZ-01] Unsupported division: {div_u}")


# ---------------------------------------------------------------------------
# Pillar (C): RSI-LOOP-01 Weekly 70/30 Winner Cloning (`save_rate + /go/ clicks`)
# ---------------------------------------------------------------------------
WEEKLY_CLONE_RATIO = 0.70
WEEKLY_CULL_RATIO = 0.30


def compute_save_click_weekly_score(
    *,
    views: int,
    go_clicks: int,
    saves: Optional[int] = None,
    saves_available: Optional[bool] = None,
    funnel_conversions: int = 0,
    likes: int = 0,
    comments: int = 0,
    shares: int = 0,
) -> Dict[str, Any]:
    """
    Computes weekly format score driven primarily by `save_rate + /go/ clicks`
    (NOT raw views). When `saves` is unavailable on a channel (e.g. YouTube Data API v3),
    automatically applies honest fallback click-rate + share/comment weighting without
    fabricating fake save counts.
    """
    v = max(0, int(views or 0))
    c = max(0, int(go_clicks or 0))
    f = max(0, int(funnel_conversions or 0))
    lk = max(0, int(likes or 0))
    cm = max(0, int(comments or 0))
    sh = max(0, int(shares or 0))

    has_saves = (saves is not None) if saves_available is None else bool(saves_available and saves is not None)
    sv = max(0, int(saves or 0)) if has_saves else 0

    denom = float(max(v, 1))
    click_rate_per_1k = (c / denom) * 1000.0
    save_rate_per_1k = (sv / denom) * 1000.0 if has_saves else 0.0
    share_comment_rate_per_1k = ((sh * 2.0 + cm) / denom) * 1000.0

    # Raw views carry minimal logarithmic tie-break only (strictly dominated by save_rate + /go/ clicks)
    view_tiebreak = math.log1p(v) * 0.5

    if has_saves:
        scoring_mode = "save_rate_plus_go_clicks"
        # Save rate (cap 150/1k) + absolute saves + /go/ clicks + click rate + funnel conversions
        score = (
            min(save_rate_per_1k, 150.0) * 1.20
            + sv * 6.0
            + c * 35.0
            + min(click_rate_per_1k, 150.0) * 1.10
            + f * 50.0
            + sh * 4.0
            + cm * 2.0
            + lk * 0.5
            + view_tiebreak
        )
    else:
        scoring_mode = "fallback_no_saves_click_weighted"
        # Safe fallback: redistribute save_rate weight onto /go/ click rate + /go/ clicks + shares/comments
        score = (
            c * 45.0
            + min(click_rate_per_1k, 150.0) * 1.80
            + f * 55.0
            + min(share_comment_rate_per_1k, 100.0) * 0.85
            + sh * 5.0
            + cm * 3.0
            + lk * 0.5
            + view_tiebreak
        )

    return {
        "weekly_score": round(score, 2),
        "scoring_mode": scoring_mode,
        "saves_available": has_saves,
        "save_rate_pct": round((sv / denom) * 100.0, 3) if has_saves else None,
        "go_click_rate_pct": round((c / denom) * 100.0, 3),
        "go_clicks": c,
        "saves": sv if has_saves else None,
        "views": v,
    }


def classify_weekly_70_30_winner_clone(
    items: Sequence[Dict[str, Any]],
    *,
    division: str = "KFK",
    min_items_for_split: int = 3,
) -> Dict[str, Any]:
    """
    Weekly RSI-LOOP-01 70/30 winner-clone classifier:
      - Scores each matured item/format via `compute_save_click_weekly_score`
        (strictly prioritizing `save_rate + /go/ clicks` over raw views).
      - Top 70% (`CLONE_70`): approved for next-week variant cloning (70% production share).
      - Bottom 30% (`CULL_30`): retired/culled from repeat rotation (replaced by 30% fresh exploration).
      - Below `min_items_for_split`: marks `OBSERVING_LOW_SAMPLE` honestly without false culls.
    """
    div_u = str(division or "KFK").strip().upper()
    scored: List[Dict[str, Any]] = []
    for raw in items:
        if not isinstance(raw, dict):
            continue
        platform = str(raw.get("platform") or "").strip().lower()
        saves_val = raw.get("saves")
        saves_avail_explicit = raw.get("saves_available")
        if saves_avail_explicit is None:
            # YouTube Data API v3 does not expose saves; IG Reels / Threads manual ingest may provide saves.
            saves_avail = (saves_val is not None) and (platform != "youtube" or int(saves_val or 0) > 0)
        else:
            saves_avail = bool(saves_avail_explicit)

        sc = compute_save_click_weekly_score(
            views=int(raw.get("views") or 0),
            go_clicks=int(raw.get("go_clicks") or raw.get("clicks") or 0),
            saves=None if not saves_avail else int(saves_val or 0),
            saves_available=saves_avail,
            funnel_conversions=int(raw.get("funnel_conversions") or 0),
            likes=int(raw.get("likes") or 0),
            comments=int(raw.get("comments") or raw.get("replies") or 0),
            shares=int(raw.get("shares") or raw.get("reposts") or 0),
        )
        entry = {
            "post_id": str(raw.get("post_id") or ""),
            "format_tag": str(raw.get("format_tag") or raw.get("category") or raw.get("tool_slug") or "general"),
            "platform": platform or "unknown",
            "title": str(raw.get("title") or raw.get("text") or "")[:90],
            **sc,
        }
        scored.append(entry)

    scored.sort(
        key=lambda x: (
            -float(x["weekly_score"]),
            -int(x["go_clicks"]),
            -float(x["save_rate_pct"] or 0.0),
            str(x["post_id"]),
        )
    )

    n = len(scored)
    if n < min_items_for_split:
        for idx, it in enumerate(scored, 1):
            it["rank"] = idx
            it["weekly_bucket"] = "OBSERVING"
            it["next_week_action"] = "HOLD_OBSERVING"
        return {
            "division": div_u,
            "status": "OBSERVING_LOW_SAMPLE",
            "total_scored": n,
            "min_items_for_split": min_items_for_split,
            "clone_70_count": 0,
            "cull_30_count": 0,
            "clone_budget_share": WEEKLY_CLONE_RATIO,
            "explore_replacement_share": WEEKLY_CULL_RATIO,
            "clone_70_items": [],
            "cull_30_items": [],
            "ranked_items": scored,
        }

    cull_count = max(1, int(math.floor(WEEKLY_CULL_RATIO * n)))
    clone_count = n - cull_count

    for idx, it in enumerate(scored):
        it["rank"] = idx + 1
        if idx < clone_count:
            it["weekly_bucket"] = "CLONE_70"
            it["next_week_action"] = "CLONE_VARIANT_70PCT"
        else:
            it["weekly_bucket"] = "CULL_30"
            it["next_week_action"] = "RETIRE_REPLACE_30PCT"

    clone_items = [x for x in scored if x["weekly_bucket"] == "CLONE_70"]
    cull_items = [x for x in scored if x["weekly_bucket"] == "CULL_30"]
    fallback_count = sum(1 for x in scored if not x["saves_available"])

    return {
        "division": div_u,
        "status": "ACTIVE_70_30_SPLIT",
        "total_scored": n,
        "clone_70_count": len(clone_items),
        "cull_30_count": len(cull_items),
        "clone_budget_share": WEEKLY_CLONE_RATIO,
        "explore_replacement_share": WEEKLY_CULL_RATIO,
        "saves_fallback_item_count": fallback_count,
        "clone_70_formats": sorted({x["format_tag"] for x in clone_items}),
        "cull_30_formats": sorted({x["format_tag"] for x in cull_items}),
        "clone_70_items": clone_items,
        "cull_30_items": cull_items,
        "ranked_items": scored,
    }


# ---------------------------------------------------------------------------
# Pillar (D): Target Golden-Time Alignment & AI Reply Draft Generator
# ---------------------------------------------------------------------------
TARGET_GOLDEN_TIMES: Dict[str, Dict[str, Any]] = {
    "KFK": {
        "audience": "KR Parents (post school drop-off & post-bedtime)",
        "primary_windows_kst": ["09:30", "21:30"],
        "threads_windows_kst": ["09:30", "21:30"],
        "same_account_gap_hours": 12.0,
        "meta_safety_compliant": True,
        "note": "Windows Task Scheduler DreamCompany_Threads_KFK_AutoPublish aligned to 09:30 & 21:30 KST (12h >= 8h Meta rule).",
    },
    "TOM": {
        "audience": "US 55-70 DIY Retirees (morning briefing & pre-close review)",
        "primary_windows_et": ["08:30 ET", "15:00 ET"],
        "primary_windows_kst_est": ["22:30", "05:00"],
        "gha_slot_b_kst_safe": "22:55",  # 08:55 ET (EST), keeps >=47m cross-account gap after KFK 22:08 KST!
        "meta_same_account_min_gap_hours": 8.0,
        "meta_cross_account_min_gap_minutes": 45,
        "meta_safety_compliant": True,
        "note": (
            "08:30 ET (22:30 KST) & 15:00 ET (05:00 KST) are 6.5h apart; for cross-channel scheduling "
            "pair Meta (08:30-08:55 ET) with YouTube Shorts (15:00 ET), or enforce >=8h spacing for 2x/day same-account Meta posts."
        ),
    },
}

SPAM_COMMENT_RE = re.compile(r"(https?://|www\.|t\.me/|whatsapp|telegram|crypto|airdrop|casino|porn|bit\.ly)", re.I)
SENSITIVE_COMMENT_RE = re.compile(r"(환불|사기|고소|신고|불법|저작권|refund|scam|lawsuit|fraud|copyright)", re.I)
QUESTION_HINT_RE = re.compile(r"(\?|？|어떻게|궁금|몇|언제|어디|인가요|할까요|될까요|\bhow\b|\bwhat\b|\bwhy\b|\bwhere\b|\bwhen\b|\bwhich\b|\bshould\b)", re.I)

KFK_FOCUS_REPLY_TEMPLATES: Dict[str, Tuple[str, str]] = {
    "sleep": (
        "밤 재우는 시간 잡는 게 집마다 제일 고민이죠. 우리 아이 나이랑 키, 평소 취침 습관만 넣어 보면 흐름을 편하게 정리해 보실 수 있게 만들어 뒀어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
        "따뜻하게 공감해 주셔서 고마워요. 우리 아이 취침 리듬이랑 최근 키 변화를 가볍게 정리해 보고 싶으실 때 여기 열어보시면 도움이 될 거예요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
    ),
    "nutri": (
        "매일 식탁 챙기는 게 진짜 쉽지 않죠. 우리 아이 나이랑 키, 식사 습관만 넣어 보시면 요즘 흐름을 한눈에 보실 수 있게 정리해 뒀어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
        "좋은 이야기 나눠 주셔서 고마워요. 식습관이랑 우리 아이 키 흐름을 한 번 가볍게 확인해 보고 싶으실 때 편하게 열어보세요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
    ),
    "posture": (
        "집에서 키 잴 때 자세랑 시간대 때문에 헷갈릴 때가 참 많죠. 우리 아이 개월 수 백분위랑 측정 기준을 같이 보실 수 있게 정리해 뒀어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
        "공감 남겨 주셔서 고마워요. 책상 높이나 가방 습관이랑 함께 우리 아이 키 위치를 편하게 확인해 보실 수 있어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
    ),
    "act": (
        "방과 후에 잠깐이라도 같이 몸 움직이는 시간이 참 소중하더라고요. 우리 아이 활동 리듬이랑 나이별 키 위치를 가볍게 확인해 보실 수 있게 정리해 뒀어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
        "같이 봐주셔서 고마워요. 아이 평소 활동량이랑 최근 키 흐름을 한 번 비교해 보고 싶으실 때 편하게 열어보세요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
    ),
    "bone": (
        "우리 아이 키가 또래 중 어느쯤인지 궁금할 때가 제일 많죠. 개월 수랑 현재 키, 부모 키만 넣으면 바로 계산되게 정리해 뒀어요. 의학적 판단은 소아과 전문의와 상의해 주세요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
        "소중한 댓글 고마워요. 부모 키랑 아이 개월 수, 최근 키 변화만 넣으면 흐름을 편하게 확인해 보실 수 있게 만들어 뒀어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
    ),
    "reading_club": (
        "모모와 빨간 모자 이야기 좋아해 주셔서 고마워요. 아이 나이에 맞춰 첫 권 그림책이랑 원어민 오디오를 바로 보실 수 있게 모아뒀어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
        "반가운 댓글 고마워요. 저녁에 화면 끄고 아이랑 같이 펼쳐보기 좋은 모모 그림책이랑 음성을 여기서 편하게 받아보실 수 있어요 -> {url} (질병관리청 2017 기준 참고용, 비의료)",
    ),
}

TOM_SLUG_REPLY_LABEL: Dict[str, str] = {
    "4-percent-rule-bear-market-start": "4% Rule bear-market stress-test",
    "first-year-crash-survival": "Year-1 crash survival",
    "safe-withdrawal-rate-crash-tester": "withdrawal guardrail",
    "rmd-sgov-buffer": "Dec 31 RMD and T-Bill cushion",
    "sgov-cash-sweep-drag-calculator": "broker sweep vs T-Bill yield gap",
    "smh-xlv-drawdown-recovery-calculator": "SMH x XLV drawdown recovery",
    "irmaa-2026-bracket-cliff": "2026 Medicare IRMAA cliff",
    "medicare-irmaa-property-sale-63": "age-63 property sale IRMAA",
    "retire-at-62-401k-withdrawal": "age-62 401(k) withdrawal runway",
    "rule-of-55-401k-bridge": "Rule of 55 bridge",
    "retire-at-58-aca-subsidy-bridge": "age-58 ACA subsidy bridge",
    "roth-conversion-ladder-62": "age-62 Roth conversion ladder",
    "roth-conversion-ladder-bracket-estimator": "Roth bracket headroom",
    "social-security-62-vs-67-breakeven": "Social Security 62 vs 67",
    "social-security-62-vs-67-vs-70-breakeven": "Social Security 62/67/70",
    "retirement-healthcare-inflation-after-60": "post-60 healthcare inflation",
    "dividend-trap-vs-total-return-buffer": "dividend trap vs T-Bill buffer",
    "treasury-ladder-vs-sgov-yield": "T-Bill ladder vs SGOV",
    "pension-lump-sum-vs-annuity-calculator": "pension lump sum vs annuity",
    "couple-retirement-longevity-gap-planner": "couple survivor cash-flow",
    "smh-fear-greed": "SMH x XLV rebalance discipline",
    "tools-hub": "retirement stress-test",
}


def generate_topic_reply_draft(
    div: str,
    comment_text: str,
    *,
    channel: str = "youtube",
    comment_id: str = "",
    video_title: str = "",
    intent: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Zero-cost deterministic AI Reply Draft Generator for KFK & TOM ONLY.
    - Maps viewer comment + video context to exact topic-matched `/go/*` deep link.
    - Enforces Meta 4 Safety Rules: `auto_publish_allowed` is True ONLY for `youtube`;
      for `instagram` / `threads`, output is strictly DRAFT-ONLY (JSON/Markdown review).
    - Strictly passes de_ai_writing_gate(ko/en) score=0, zero '1:1 / 1대1', zero Korean 'ISA' on TOM.
    """
    div_u = str(div or "").strip().upper()
    if div_u not in ("KFK", "TOM"):
        raise ValueError(f"[FOCUS-2-BIZ-01] Reply draft generator supports KFK and TOM only (got {div_u!r})")

    ch_l = str(channel or "youtube").strip().lower()
    if ch_l in ("yt", "shorts"):
        ch_l = "youtube"
    elif ch_l in ("ig", "reels"):
        ch_l = "instagram"
    elif ch_l not in ("youtube", "instagram", "threads"):
        ch_l = "youtube"

    clean = " ".join(str(comment_text or "").split())
    if intent is None:
        if len(clean) < 2:
            det_intent = "too_short"
        elif SPAM_COMMENT_RE.search(clean):
            det_intent = "spam"
        elif SENSITIVE_COMMENT_RE.search(clean):
            det_intent = "sensitive"
        elif QUESTION_HINT_RE.search(clean):
            det_intent = "question"
        else:
            det_intent = "appreciation"
    else:
        det_intent = str(intent).strip().lower()

    auto_publish_allowed = (ch_l == "youtube")
    ig_policy = "OFF_DRAFT_ONLY_META_4RULE" if ch_l == "instagram" else ("YT_OFFICIAL_API_ALLOWED" if ch_l == "youtube" else "THREADS_MANUAL_DRAFT_ONLY")

    if det_intent not in ("question", "appreciation"):
        return {
            "ok": True,
            "division": div_u,
            "channel": ch_l,
            "intent": det_intent,
            "skipped": True,
            "auto_publish_allowed": False,
            "policy_status": ig_policy,
            "topic_key": "",
            "go_path": "",
            "deep_link": "",
            "draft_reply": "",
        }

    context_blob = f"{video_title} {clean}".strip()
    dl = resolve_topic_deep_link(div_u, context_blob, channel=ch_l)
    seed_key = f"{div_u}:{ch_l}:{comment_id or clean}"
    h = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16)

    if div_u == "KFK":
        pair = KFK_FOCUS_REPLY_TEMPLATES.get(dl["topic_key"], KFK_FOCUS_REPLY_TEMPLATES["bone"])
        template = pair[0] if det_intent == "question" else pair[1]
        draft = template.format(url=dl["url"])
    else:
        lbl = TOM_SLUG_REPLY_LABEL.get(dl["topic_key"], "retirement stress-test")
        if det_intent == "question":
            opts = (
                f"Thanks for asking! I put this {lbl} math into a quick calculator so you can plug in your own balance and monthly draw whenever you want -> {dl['url']} (educational study only, not financial advice)",
                f"Glad you brought that up! You can plug your own numbers into the {lbl} calculator here and see how it plays out in a minute -> {dl['url']} (educational study only, not financial advice)",
            )
        else:
            opts = (
                f"Appreciate you watching and sharing your thoughts! If you ever want to test your own numbers on the {lbl} math, here is the quick calculator I use -> {dl['url']} (educational study only, not financial advice)",
                f"Thanks for stopping by! Whenever you want to run your own figures through the {lbl} check, you can open it right here -> {dl['url']} (educational study only, not financial advice)",
            )
        draft = opts[h % len(opts)]

    return {
        "ok": True,
        "division": div_u,
        "channel": ch_l,
        "intent": det_intent,
        "skipped": False,
        "auto_publish_allowed": auto_publish_allowed,
        "policy_status": ig_policy,
        "topic_key": dl["topic_key"],
        "go_path": dl["go_path"],
        "deep_link": dl["url"],
        "draft_reply": draft,
    }


def generate_reply_drafts_batch(
    comments: Sequence[Dict[str, Any]],
    *,
    output_json: Optional[Path] = None,
    output_md: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Batch-generates topic-matched reply drafts for KFK/TOM comments.
    Guarantees Instagram drafts are strictly saved to JSON/Markdown and NEVER auto-posted.
    """
    drafts: List[Dict[str, Any]] = []
    for idx, c in enumerate(comments):
        div = str(c.get("division") or c.get("div") or "").strip().upper()
        if div not in ("KFK", "TOM"):
            continue
        res = generate_topic_reply_draft(
            div,
            str(c.get("text") or c.get("comment_text") or ""),
            channel=str(c.get("channel") or "youtube"),
            comment_id=str(c.get("comment_id") or f"draft_{idx}"),
            video_title=str(c.get("video_title") or ""),
            intent=c.get("intent"),
        )
        res["comment_id"] = str(c.get("comment_id") or f"draft_{idx}")
        res["source_comment"] = str(c.get("text") or c.get("comment_text") or "")[:180]
        drafts.append(res)

    payload = {
        "schema_version": "promo-precision-reply-drafts-v1",
        "generated_at_kst": dt.datetime.now(KST).isoformat(),
        "meta_ig_auto_reply_policy": "STRICTLY_OFF_DRAFT_ONLY",
        "total_drafts": len(drafts),
        "drafts": drafts,
    }

    if output_json is not None:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if output_md is not None:
        lines = [
            f"# KFK/TOM AI Reply Drafts ({payload['generated_at_kst']})",
            "",
            "> **Meta 4-Rule Safety**: Instagram auto first-comment / auto-reply API is **OFF**. Instagram/Threads entries below are manual copy-paste drafts only.",
            "",
        ]
        for d in drafts:
            if d.get("skipped"):
                continue
            lines.append(
                f"- **[{d['division']} / {d['channel']} / {d['topic_key']}]** (`{d['policy_status']}`)\n"
                f"  - 원댓글: {d['source_comment']}\n"
                f"  - 딥링크: `{d['deep_link']}`\n"
                f"  - 답글 초안: {d['draft_reply']}"
            )
        output_md.parent.mkdir(parents=True, exist_ok=True)
        output_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return payload


def _cli() -> int:
    ap = argparse.ArgumentParser(description="Dream Company Precision Promo Engine CLI (KFK/TOM)")
    ap.add_argument("--div", choices=["KFK", "TOM"], required=True)
    ap.add_argument("--channel", choices=["youtube", "instagram", "threads"], default="youtube")
    ap.add_argument("--comment", default="", help="Viewer comment to draft a topic-matched reply for")
    ap.add_argument("--video-title", default="", help="Optional video/post title context")
    ap.add_argument("--out-json", default="", help="Optional path to save JSON draft report")
    args = ap.parse_args()

    out_p = Path(args.out_json) if args.out_json else None
    batch = generate_reply_drafts_batch(
        [{"division": args.div, "channel": args.channel, "text": args.comment, "video_title": args.video_title}],
        output_json=out_p,
    )
    print(json.dumps(batch, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
