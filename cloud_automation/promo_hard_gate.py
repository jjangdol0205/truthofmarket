#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/promo_hard_gate.py
================================================================================
Dream Company — 2026-11-25 Zero-Manual Promo Breakthrough Shared Hard Gate
Enforces Fail-Closed (`AI 티 0%` & `자동화 티 0%`) across ALL video, SEO,
YouTube, and Instagram pipelines:

1. KO / EN / JA AI-Cliché + Polar/Whop/Legal Banned Regex Auto-Gate (0 hits required)
2. Bot-Tag / Long-UTM Leak Ban (`_SLOT_A`, `_v1`, `utm_source=` forbidden in social copy & SRT)
3. Clean Short `/go/yt` & `/go/ig` Redirect URL Generator (zero bot query strings)
4. YouTube Data API v3 `status.publishAt` Golden-Time Random Jitter (±17~43m, sleep 0s!)
5. 20-Pattern Rotating Conversational Comment Questions per Division (5 x 20 = 100)
6. 1-Line 10~14 Char Subtitle Cue Splitter + Brand Accent Highlight Selector + True SRT Builder
7. Explicit Out-of-Scope Enforcement (No Pinterest API, No Naver bots, No unsupported YT API fields)
================================================================================
"""

from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import html as _html_lib
import json
import random
import re
import urllib.parse
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc

# Explicit Out-of-Scope & P1-5C Global Pinterest Guardrail Flags
PINTEREST_API_ENABLED = True  # Strictly Global 1/2/3 ONLY (KR 4/5 hard-blocked!)
PINTEREST_GLOBAL_ALLOWED_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA")
PINTEREST_FORBIDDEN_KR_DIVS: Tuple[str, ...] = ("HERO", "KFK")
NAVER_MANUAL_AND_BOT_FROZEN = True
X_PAID_API_FORBIDDEN = True
GHA_SLEEP_JITTER_FORBIDDEN = True
HYPERFRAMES_PERMANENTLY_BANNED = True  # 2026-12-01 YouTube Hyperframes mass-purge (VVIP SSOT RED LIST)
AUTO_DM_COMMENT_BAIT_FORBIDDEN = True  # Meta 4-Rule Safety + 2026-05 Meta auto-DM purge
STATIC_SLIDE_REEL_FORBIDDEN = True     # IG 2-Stage: Dynamic 4K/Playwright Reels ONLY (static cards -> Carousel)
YT_UNSUPPORTED_API_FIELDS = ("relatedVideo", "related_video")

# Clean Short Redirect Endpoints (/go/yt, /go/yt-a, /go/yt-b, /go/yt-fg, /go/yt-fg-a, /go/ig, /go/ig-b)
# Live probe verified (2026-11-27 18:21 KST post-2ee4e4b):
#   - TOM /go/yt-fg-a -> HTTP 302 https://truthofmarket.com/smh-fear-greed?utm_source=youtube&utm_medium=video&utm_campaign=go_yt_fg&utm_content=slot_a_realui
#   - All 5 divs /go/yt-a, /go/yt-b, /go/ig-b -> HTTP 302 with utm_content=slot_a_realui / slot_b_flowchar!
TOM_YT_FG_A_ROUTE_LIVE = True

DIV_GO_LINKS: Dict[str, Dict[str, str]] = {
    "TOM": {
        "host": "truthofmarket.com",
        "yt": "https://truthofmarket.com/go/yt",
        "yt_a": "https://truthofmarket.com/go/yt-a",
        "yt_b": "https://truthofmarket.com/go/yt-b",
        "yt_fg": "https://truthofmarket.com/go/yt-fg",
        "yt_fg_a": "https://truthofmarket.com/go/yt-fg-a",
        "yt_sample": "https://truthofmarket.com/go/yt-sample",
        "ig": "https://truthofmarket.com/go/ig",
        "ig_b": "https://truthofmarket.com/go/ig-b",
    },
    "KFG": {
        "host": "kisfitglobal.com",
        "yt": "https://kisfitglobal.com/go/yt",
        "yt_a": "https://kisfitglobal.com/go/yt-a",
        "yt_b": "https://kisfitglobal.com/go/yt-b",
        "yt_sample": "https://kisfitglobal.com/go/yt-sample",
        "ig": "https://kisfitglobal.com/go/ig",
        "ig_b": "https://kisfitglobal.com/go/ig-b",
    },
    "GBA": {
        "host": "getbreakai.com",
        "yt": "https://getbreakai.com/go/yt",
        "yt_a": "https://getbreakai.com/go/yt-a",
        "yt_b": "https://getbreakai.com/go/yt-b",
        "yt_fg": "https://getbreakai.com/go/yt-fg",
        "yt_sample": "https://getbreakai.com/go/yt-sample",
        "ig": "https://getbreakai.com/go/ig",
        "ig_b": "https://getbreakai.com/go/ig-b",
    },
    "HERO": {
        "host": "paradise-hero.com",
        "yt": "https://paradise-hero.com/go/yt",
        "yt_a": "https://paradise-hero.com/go/yt-a",
        "yt_b": "https://paradise-hero.com/go/yt-b",
        "yt_card": "https://paradise-hero.com/go/yt-card",
        "yt_radio": "https://paradise-hero.com/go/yt-radio",
        "ig": "https://paradise-hero.com/go/ig",
        "ig_b": "https://paradise-hero.com/go/ig-b",
        "clip": "https://paradise-hero.com/go/clip",
        "blog": "https://paradise-hero.com/go/blog",
        "kakao": "https://paradise-hero.com/go/kakao",
    },
    "KFK": {
        "host": "kidsfit.co.kr",
        "yt": "https://kidsfit.co.kr/go/yt",
        "yt_a": "https://kidsfit.co.kr/go/yt-a",
        "yt_b": "https://kidsfit.co.kr/go/yt-b",
        "yt_sample": "https://kidsfit.co.kr/go/yt-sample",
        "ig": "https://kidsfit.co.kr/go/ig",
        "ig_b": "https://kidsfit.co.kr/go/ig-b",
        "clip": "https://kidsfit.co.kr/go/clip",
        "blog": "https://kidsfit.co.kr/go/blog",
        "kakao": "https://kidsfit.co.kr/go/kakao",
    },
}

DIV_FORBIDDEN_DOMAINS: Dict[str, Tuple[str, ...]] = {
    "TOM": ("kisfitglobal.com", "getbreakai.com", "paradise-hero.com", "kidsfit.co.kr"),
    "KFG": ("truthofmarket.com", "getbreakai.com", "paradise-hero.com", "kidsfit.co.kr", "iherb.com", "amazon.com"),
    "GBA": ("truthofmarket.com", "kisfitglobal.com", "paradise-hero.com", "kidsfit.co.kr"),
    "HERO": ("truthofmarket.com", "kisfitglobal.com", "getbreakai.com", "kidsfit.co.kr"),
    "KFK": ("truthofmarket.com", "kisfitglobal.com", "getbreakai.com", "paradise-hero.com", "coupang.com", "cshop.naver.com"),
}

# Brand accent RGB colors for 1~2 highlighted keywords inside 1-line subtitles
DIV_ACCENT_RGB: Dict[str, Tuple[int, int, int]] = {
    "TOM": (245, 208, 110),   # Private-wealth champagne gold
    "KFG": (110, 231, 183),   # Calm sage emerald
    "GBA": (245, 208, 110),   # NISA warm gold
    "HERO": (255, 226, 118),  # Warm senior gold
    "KFK": (110, 231, 183),   # Warm studio mint-emerald
}

# Unified Ending CTA (HQ Directive #46 P0-2: 1-Tap Related Video Arrow CTA when linked to verified 16:9 guide;
# fallback 3-tap profile path ONLY when unlinked! Safe-zone Y=1100~1250, U+2192 `→` verified present in ALL 5 fonts!)
ENDING_CTA_SINGLE_PATH_BY_LANG: Dict[str, str] = {
    "ko": "아래 동그란 채널 프로필 터치 → 맨 위 파란 링크 1번 클릭!",
    "en": "Tap the round channel profile below → Tap the top blue link!",
    "ja": "下の丸いチャンネルアイコンをタップ → 一番上の青いリンクをタップ！",
}

# 2026-12-07 Chairman Mandate + 2026-12-20 [PROMO-ALL-CHANNELS-CRAFT-01] (Human voice, zero 1:1 / 1대1, zero ·):
KFK_ENDCARD_CTA_YT = "방금 보신 기준에 우리 아이 나이랑 키만 넣어 보세요. 설명란 첫 줄 링크에서 바로 확인하실 수 있어요 (kidsfit.co.kr)"
KFK_ENDCARD_CTA_IG = "@kids_fit1 프로필 링크 터치하시면 우리 아이 나이랑 키로 바로 확인해 보실 수 있어요"
KFK_IG_LINE1_CTA = "@kids_fit1 프로필 링크에서 우리 아이 나이랑 키만 넣어 바로 확인해 보세요"

# Fail-Closed Regex blocking vague "search Kidsfit on Naver" prompts (competitors own generic '키즈핏' SERP!)
KFK_VAGUE_BRAND_SEARCH_RE = re.compile(
    r"(?:네이버(?:에|에서)?\s*['\"‘’“”]?키즈핏['\"‘’“”]?\s*(?:을|를)?\s*검색|"
    r"검색창(?:에|에서)\s*['\"‘’“”]?키즈핏['\"‘’“”]?|"
    r"['\"‘’“”]?키즈핏['\"‘’“”]?\s*(?:을|를)?\s*검색해|"
    r"키즈핏\s*검색\s*(?:해|하|로))",
    re.IGNORECASE,
)

ENDING_CTA_RELATED_1TAP_BY_DIV: Dict[str, str] = {
    "TOM": "Tap @TruthOfMarketUS → Tap first link in profile",
    "KFG": "Tap Related Video below → Before a $300 X-ray: Free 30s US CDC height check + 2p PDF (kisfitglobal.com/go/yt)",
    "GBA": "下の関連動画を1回タップ → 暴落時に狼狽売りしない新NISA×国債比率を25年データで30秒確認＋無料2p見本PDF (getbreakai.com/go/yt)",
    "HERO": "아래 관련 동영상 1번 터치 → 광고 0초·백운호 2분 45초 무료 완곡 & 카톡 큰글씨 안부카드 무료 받기 (paradise-hero.com)",
    "KFK": KFK_ENDCARD_CTA_YT,
}

ENDING_CTA_BY_DIV: Dict[str, str] = dict(ENDING_CTA_RELATED_1TAP_BY_DIV)


def resolve_ending_cta_for_div(div: str, has_related_video: bool = True) -> str:
    """Return 1-tap Related Video arrow CTA when linked to 16:9 bridge; fall back to profile path otherwise."""
    div_u = str(div or "").upper().strip()
    if has_related_video and div_u in ENDING_CTA_RELATED_1TAP_BY_DIV:
        return ENDING_CTA_RELATED_1TAP_BY_DIV[div_u]
    if div_u == "HERO":
        return "자식·친구에게 카톡으로 보내는 오늘의 큰글씨 안부카드 무료 받기 → paradise-hero.com"
    lang = "ja" if div_u == "GBA" else ("ko" if div_u in ("HERO", "KFK") else "en")
    return ENDING_CTA_SINGLE_PATH_BY_LANG.get(lang, ENDING_CTA_SINGLE_PATH_BY_LANG["en"])

# HQ Directive #45 (2026-12-04): Fixed Cut 4 Kakao Big-Font Greeting Card Direct CTA for HERO
HERO_CUT4_KAKAO_CARD_LINE1 = "자식·친구에게 카톡으로 보내는"
HERO_CUT4_KAKAO_CARD_LINE2 = "오늘의 큰글씨 안부카드 무료 받기 (paradise-hero.com)"
HERO_CUT4_KAKAO_CARD_FULL = (
    "자식·친구에게 카톡으로 보내는 오늘의 큰글씨 안부카드 무료 받기(paradise-hero.com)"
)

# Prescription 4 (2026-12-04): Final 2.5s In-Video DM Share + 2-Choice Vote Trigger
# Rendered strictly inside safe zone Y=1100..1250 (bottom 35%~42%, zero right-rail overlap, zero auto-comments!)
ENDING_SHARE_VOTE_BY_DIV: Dict[str, str] = {
    "TOM": "Send to your spouse → 12 months or 24 months cash buffer?",
    "KFG": "Save for checkup → Parent avg (±3.3 in) or US CDC curve?",
    "GBA": "ご家族にシェア保存 → ①株100% vs ②24ヶ月安全資金？",
    "HERO": "가족 단톡방 공유 → 봄날과 가을 중 어느 계절이 좋으세요?",
    "KFK": "소아과 전 저장·가족 공유 → 우리 아이 질병관리청 백분위 vs 뼈나이 ±2년?",
}

SEAMLESS_LOOP_CLOSER_BY_DIV: Dict[str, str] = {
    "TOM": "Check your 25-year stress test at the link below.",
    "KFG": "Run the free 30-second US CDC check at the link below.",
    "GBA": "下のリンクから30秒で新NISAの25年統計を確認できます。",
    "HERO": "화면 아래 동그란 백운호 사진 누르시고 첫 줄 파란 글씨 터치하세요.",
    "KFK": "아래 링크에서 광고 없이 1분 무료 예상키를 바로 확인해 보세요.",
}

# Standing Directive #61 (2026-12-06 Chairman 10-Video Full Audit Hard Lock):
#   - ZERO dangling mid-clause closers ("그래서 방금 보신 것처럼—", "だからこそ、最初に話した通り、", "reason why...")
#   - ZERO English URL / domain readout in HERO TTS ("paradise-hero.com" / "패러다이스 대시 히어로 점 컴")
#   - B-roll raw clip hook hard cap: 1.5s ~ 2.2s (`<= 2.2s`)
FLOW_HOOK_MIN_SEC = 1.50
FLOW_HOOK_MAX_SEC = 2.20

VEO_REQUIRED_FULL_BLEED_9X16_CLAUSE = (
    "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers"
)
VEO_REQUIRED_FULL_BLEED_16X9_CLAUSE = (
    "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers"
)

VEO_BANNED_FILM_BORDER_RE = re.compile(
    r"\b(?:35\s*mm|film\s*stock|film\s*strip|vintage\s*frame|kodak\s+portra|sprocket|letterbox|pillarbox)\b",
    re.I,
)

VEO_BANNED_SUBJECT_RE = re.compile(
    r"(?:^|[^a-zA-Z0-9])(?:front[- ]?facing\s+face|human\s+face|smiling\s+face|smiling\s+child|smiling\s+person|"
    r"person\s+smiling|direct\s+eye\s+contact|eye\s+contact|spoon|fork|eating\s+hand|hand\s+feeding|"
    r"utensil|ruler\s+marks?|height\s+tick\s*marks?|height\s+notches|growth\s+ruler|tape\s+measure|"
    r"measuring\s+tape|wall\s+clock|desk\s+clock|analog\s+clock|digital\s+clock|clock\s+face|"
    r"compass\s+dial|directional\s+compass|label\s+close[- ]?up|dial\s+close[- ]?up|ledger\s+numbers?|"
    r"birch\s+log\s+legs?|hybrid\s+wood\s+legs?|tablet\s+on\s+(?:the\s+)?floor|floor\s+tablet|door\s+gap\s+tablet|"
    r"text\s+close[- ]?up|letters\s+close[- ]?up|giant\s+object|oversized\s+object|colossal|gigantic|"
    r"black\s+silhouette|singer\s+silhouette|human\s+silhouette|figure\s+silhouette|"
    r"clay|claymation|pixar|cartoon|anime|doyun|3d\s+(?:character|animation|render|model|style|cartoon|boy|girl|child|mother|family))(?:$|[^a-zA-Z0-9])",
    re.I,
)

VEO_BANNED_NON_HERO_PERSON_RE = re.compile(
    r"(?:^|[^a-zA-Z0-9])(?:3d|character|face|portrait|mother|child|boy|girl)(?:$|[^a-zA-Z0-9])",
    re.I,
)

HERO_SPOKEN_URL_FORBIDDEN_RE = re.compile(
    r"(?:paradise[- ]?hero|https?://|www\.|\.[a-z]{2,4}\b|패러다이스|대시\s*히어로|점\s*컴|닷컴)",
    re.I,
)

DANGLING_TRUNCATED_ENDING_RE = re.compile(
    r"(?:처럼\s*[,—–\-]?|방금\s*보신\s*것처럼\s*[,—–\-]?|들으면\s*[,—–\-]?|"
    r"話した通り\s*[、,—–\-]?|話した通はい|最初に話した通|"
    r"reason\s+why\s*(?:\.\.\.|…|—|,)?|see\s+why\s*(?:\.\.\.|…|—|,)?|[,、—–\-])$",
    re.I,
)


def clamp_flow_hook_duration_sec(
    raw_sec: Optional[float] = None,
    clip_meta: Optional[Dict[str, Any]] = None,
) -> float:
    """Enforces Standing Directive #61: every raw Flow B-roll opening hook is capped strictly inside 1.50~2.20s."""
    cap = FLOW_HOOK_MAX_SEC
    if isinstance(clip_meta, dict) and clip_meta.get("max_hook_duration_sec") is not None:
        try:
            cap = min(cap, float(clip_meta["max_hook_duration_sec"]))
        except Exception:
            pass
    val = float(raw_sec) if (raw_sec is not None and float(raw_sec) > 0) else 2.00
    return round(max(FLOW_HOOK_MIN_SEC, min(cap, val)), 2)


def check_veo31_prompt_hard_gate(
    prompt: str,
    aspect_ratio: str = "9:16",
    div: str = "",
) -> Tuple[bool, List[str]]:
    """
    Standing Directive #61 Fail-Closed Veo 3.1 Prompt Hard Gate (runs BEFORE spending 1 Flow credit):
      1. Zero banned film-border/burn-in tokens: `35mm`, `film stock`, `film strip`, `vintage frame`, `Kodak Portra`.
      2. Mandatory full-bleed edge-to-edge clause:
         - 9:16: `"full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers"`
         - 16:9: `"edge-to-edge frame, no black bars, zero text, zero numbers"` + `"full-bleed 16:9"`
      3. Zero banned subjects: front-facing human faces/smiles, spoon/fork eating hands,
         rulers/height tick marks/clocks/text close-ups, giant oversized objects, black/human silhouettes.
    """
    p = str(prompt or "").strip()
    ar = str(aspect_ratio or "9:16").strip()
    errs: List[str] = []
    if len(p) < 40:
        errs.append("veo_prompt_too_short")
    m_film = VEO_BANNED_FILM_BORDER_RE.search(p)
    if m_film:
        errs.append(f"veo_banned_film_border_keyword:{m_film.group(0)}")
    # Strip explicit negative clauses ("no cartoon", "zero 3D", "no face", "no child") before positive banned-subject checks
    p_pos = re.sub(
        r"\b(?:no|zero|without|never|forbid(?:s|den)?)\s+(?:[a-z0-9-]+\s+){0,2}"
        r"(?:3d|clay|claymation|pixar|cartoon|anime|character|doyun|face|faces|portrait|mother|child|boy|girl|human|people|person)\b",
        " ",
        p,
        flags=re.I,
    )
    m_subj = VEO_BANNED_SUBJECT_RE.search(p_pos)
    if m_subj:
        errs.append(f"veo_banned_subject:{m_subj.group(0).strip()}")
    div_u = str(div or "").upper().strip()
    if div_u != "HERO":
        # Allow unmanned interior possessive phrasing (e.g. "child's bedroom door" / "child's desk")
        p_pos_room = re.sub(
            r"\bchild(?:ren)?['’]s\s+(?:bedroom|room|desk|chair|shoes|sneakers|backpack|study|bed|pillow|closet)\b",
            " ",
            p_pos,
            flags=re.I,
        )
        m_pers = VEO_BANNED_NON_HERO_PERSON_RE.search(p_pos_room)
        if m_pers:
            errs.append(f"veo_banned_3d_or_person:{m_pers.group(0).strip()}")
    p_low = p.lower()
    if ar == "9:16":
        if VEO_REQUIRED_FULL_BLEED_9X16_CLAUSE not in p_low:
            errs.append("veo_missing_full_bleed_9x16_clause")
    elif ar == "16:9":
        if "edge-to-edge frame, no black bars, zero text, zero numbers" not in p_low or "full-bleed" not in p_low:
            errs.append("veo_missing_full_bleed_16x9_clause")
    return len(errs) == 0, errs


def build_seamless_loop_script(
    div: str,
    spoken_script: str,
    lang: Optional[str] = None,
) -> str:
    """
    Standing Directive #61 Complete-Ending Closer (replaces truncated dangling fragments):
      - Strips dead sign-offs (`Thanks for watching`, `이상입니다`, `ご視聴ありがとうございました`)
        AND legacy cut-off fragments (`그래서 방금 보신 것처럼,`, `だからこそ、最初に話した通り、`, `reason why...`).
      - Ensures every spoken script finishes on a COMPLETE grammatical sentence with proper
        terminal punctuation (`.` / `。` / `!` / `?`) and direct CTA — ZERO half-cut endings!
      - Strict Zero-Hangul on EN/JA and idempotent (never double-appends).
    """
    div_u = str(div or "TOM").upper().strip()
    lg = lang or ("ja" if div_u == "GBA" else ("ko" if div_u in ("HERO", "KFK") else "en"))
    base = re.sub(r"\s+", " ", str(spoken_script or "").strip())
    if not base:
        return base
    # Strip dead abrupt sign-offs AND legacy dangling mid-clause fragments
    abrupt_pats = (
        r"\s*(?:thanks?\s+for\s+watching[!.]*|see\s+you\s+next\s+time[!.]*|subscribe\s+for\s+more[!.]*)$",
        r"\s*(?:ご視聴ありがとうございました[。！]?|チャンネル登録お願いします[。！]?)$",
        r"\s*(?:시청해\s*주셔서\s*감사합니다[.!]?|이상입니다[.!]?|구독과\s*좋아요\s*부탁드립니다[.!]?)$",
        r"\s*(?:and\s+that\s+is\s+the\s+exact\s+reason\s+why(?:\.\.\.|…|—|,|\.)?|"
        r"and\s+tonight\s+is\s+the\s+easiest\s+moment\s+to\s+(?:see|check)\s+why(?:\.\.\.|…|—|,|\.)?|"
        r"だからこそ[、,]?最初に話した通り[、,]?|"
        r"그래서\s*방금\s*보신\s*것처럼\s*[,—.]?|"
        r"그래서\s*오늘도\s*첫\s*소절을\s*들으면\s*[,—.]?)$",
    )
    for pat in abrupt_pats:
        base = re.sub(pat, "", base, flags=re.IGNORECASE).strip()

    closer = SEAMLESS_LOOP_CLOSER_BY_DIV.get(
        div_u,
        "Check the free tool at the link below." if lg == "en"
        else ("下のリンクから無料で確認できます。" if lg == "ja" else "아래 링크에서 무료로 확인해 보세요."),
    )
    # Idempotency & CTA deduplication: if closer or an equivalent direct link CTA already closes cleanly, just ensure terminal punctuation
    low_tail = base.lower()[-120:]
    has_direct_cta_already = (
        closer.lower() in low_tail
        or (lg == "en" and any(k in low_tail for k in ("link below", "top profile link", "top link", "profile link")))
        or (lg == "ja" and any(k in low_tail for k in ("プロフィールリンク", "下のリンク", "見本を確認", "25年統計を確認")))
        or (lg == "ko" and any(k in low_tail for k in ("프로필 링크", "아래 링크", "파란 글씨 터치")))
    )
    if has_direct_cta_already:
        if not re.search(r"[.?!。？！]$", base):
            base = base.rstrip(",、—–- ") + ("。" if lg == "ja" else ".")
        return base
    if lg == "ja":
        sep = "" if base.endswith(("。", "！", "？")) else "。"
        return f"{base}{sep}{closer}"
    sep = " " if base.endswith((".", "!", "?")) else ". "
    return f"{base}{sep}{closer}"


HERO_DJ_OUTRO_SPOKEN_KO = (
    "화면 아래 동그란 백운호 사진 누르시고 첫 줄 파란 글씨 터치하세요."
)


# Standing Directive #61 (C-2): High-risk Japanese financial Kanji/mixed TTS pronunciation map
# Applied ONLY to TTS input — on-screen PNG subtitles & .srt keep clean standard Kanji (`新NISA`, `成行注文`).
JA_TTS_PRONUNCIATION_MAP: Tuple[Tuple[str, str], ...] = (
    ("新NISA", "しんニーサ"),
    ("NISA", "ニーサ"),
    ("成行注文", "なりゆきちゅうもん"),
    ("成行買い", "なりゆきがい"),
    ("成行", "なりゆき"),
    ("指値注文", "さしねちゅうもん"),
    ("指値", "さしね"),
    ("狼狽売り", "ろうばいうり"),
    ("高値掴み", "たかねづかみ"),
    ("一括投資", "いっかつとうし"),
    ("個人向け国債", "こじんむけこくさい"),
    ("変動10年", "へんどうじゅうねん"),
    ("取り崩し", "とりくずし"),
    ("目減り", "めべり"),
    ("寄付き", "よりつき"),
    ("米国ETF", "べいこくイーティーエフ"),
    ("ETF", "イーティーエフ"),
    ("SMH", "エスエムエイチ"),
    ("XLV", "エックスエルブイ"),
    ("SGOV", "エスジーオーブイ"),
    ("非課税枠", "ひかぜいわく"),
    ("成長投資枠", "せいちょうとうしわく"),
    ("つみたて投資枠", "つみたてとうしわく"),
    ("老後資金", "ろうごしきん"),
    ("退職金", "たいしょくきん"),
    ("元本", "がんぽん"),
    ("利回り", "りまわり"),
    ("円高", "えんだか"),
    ("株安", "かぶやす"),
)


def normalize_japanese_tts_text(text: str) -> str:
    """
    Preprocesses Japanese text BEFORE Edge-TTS (`ja-JP-KeitaNeural` / `ja-JP-NanamiNeural`):
      1. Strips URLs, hashtags, emojis, and thousands-separator commas inside numbers
         (`2,000万円` -> `2000万円`, `1,200,000` -> `1200000`) so Edge-TTS never says "ニ、レレレ".
      2. Applies Standing Directive #61 pronunciation dictionary (`新NISA` -> `しんニーサ`,
         `成行注文` -> `なりゆきちゅうもん`, etc.) strictly for TTS input (Kanji stays on-screen).
      3. Replaces vertical pipes `｜`, `|` with natural Japanese pause `、` (zero "pipe" pronunciation).
      4. Replaces `・`/`·` between numeric/age/year ranges (`50代・60代`, `30代・40代`) with `と`,
         and all remaining `・`/`·`/`•` with `、`.
      5. Replaces brackets `【...】`, `（...）`, `(...)` with smooth pause punctuation `、`.
      6. Converts negative numbers (`-36.8%`, `−36.8%`) to `マイナス36点8%` and ALL decimal numbers
         `(\\d+)\\.(\\d+)` to `\\1点\\2` (`36.8` -> `36点8`, `3.7` -> `3点7`, `1.5%` -> `1点5%`)
         so Edge-TTS NEVER treats `.` as a sentence break! (On-screen PNG/.srt keep visual `36.8%`/`3.7`.)
    """
    s = str(text or "")
    if not s:
        return ""
    s = re.sub(r"https?://\S+|#\S+", "", s)
    s = _EMOJI_RE.sub("", s)
    s = s.replace("力が消えます", "目減りします")
    # 1. Remove thousands commas inside digits repeatedly (1,200,000 -> 1200000, 2,000万円 -> 2000万円)
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    s = re.sub(r"(?<=\d),(?=\d)", "", s)
    # 2. Apply Japanese financial Kanji/mixed TTS pronunciation map (longest terms first)
    for src_term, kana_reading in JA_TTS_PRONUNCIATION_MAP:
        if src_term in s:
            s = s.replace(src_term, kana_reading)
    # 3. Pipes -> Japanese pause
    s = re.sub(r"\s*[｜|]\s*", "、", s)
    # 4. Age / year / numeric middle-dot -> と (`50代・60代` -> `50代と60代`), remaining middle-dots -> 、
    s = re.sub(r"(\d+(?:代|年|歳|ヶ月|か月|％|%|万円|円))\s*[・·]\s*(\d+)", r"\1と\2", s)
    s = re.sub(r"\s*[・·•]\s*", "、", s)
    # 5. Brackets -> natural pauses
    s = re.sub(r"【\s*([^】]+?)\s*】", r"\1、", s)
    s = re.sub(r"（\s*([^）]+?)\s*）", r"、\1、", s)
    s = re.sub(r"\(\s*([^)]+?)\s*\)", r"、\1、", s)
    # 6. Negative sign before digit -> マイナス
    s = re.sub(r"(?<![A-Za-z0-9])[-−－](\d)", r"マイナス\1", s)
    # 7. Decimal point between digits -> 点 (`36.8` -> `36点8`, `3.7` -> `3点7`, `1.5%` -> `1点5%`)
    s = re.sub(r"(\d+)\.(\d+)", r"\1点\2", s)
    # 8. Strip any stray ASCII periods inside JA text so Edge-TTS never pauses unnaturally
    s = s.replace(".", "。")
    # 9. Collapse duplicate pauses & clean spacing
    s = re.sub(r"[、,]{2,}", "、", s)
    s = re.sub(r"、+([。！？])", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip("、, ")


def normalize_korean_tts_text(text: str) -> str:
    """
    Preprocesses Korean text BEFORE Edge-TTS (`ko-KR-SunHiNeural` / `ko-KR-InJoonNeural`):
      - Strips URLs, hashtags, emojis.
      - Replaces middle-dots & pipes (`·`, `・`, `•`, `｜`, `|`) with `, ` so Edge-TTS inserts
        a clean natural micro-pause instead of slurring words together (e.g. `습도 50%·온도 20도` -> `습도 50%, 온도 20도`).
    """
    s = str(text or "")
    if not s:
        return ""
    s = re.sub(r"https?://\S+|#\S+", "", s)
    s = _EMOJI_RE.sub("", s)
    s = s.replace("力が消えます", "目減りします")
    s = re.sub(r"\s*[·・•｜|]\s*", ", ", s)
    s = re.sub(r",\s*,+", ", ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip(", ")

# 1. AI Clichés (KO / EN / JA) — Fail-Closed Regex Patterns (Directive #57 Zero-AI v2 Parity)
AI_CLICHE_REGEXES: Tuple[Tuple[str, str], ...] = (
    # Korean (Directive #35 + #57 Zero-AI Editorial Book Gate v2)
    ("ko_about_to_explore", r"에\s*대해\s*알아보겠습니다|알아보겠습니다|살펴보겠습니다"),
    ("ko_in_conclusion", r"결론적으로"),
    ("ko_very_important", r"매우\s*중요합니다"),
    ("ko_key_points_are", r"핵심은\s*다음과\s*같습니다|하는\s*것이\s*핵심입니다"),
    ("ko_stiff_honorific", r"하십니다"),
    ("ko_summary_cliche", r"총정리|란\s*무엇인가|달성!"),
    ("ko_protocol", r"프로토콜"),
    ("ko_5commandments", r"5계명"),
    ("ko_formula_jargon", r"배합\s*공식"),
    ("ko_cliche_diff", r"실질적\s*차이를\s*만들어냅니다"),
    ("ko_cliche_perfect", r"완벽히\s*활용하실\s*수"),
    ("ko_adj_hype", r"체계적인|혁신적인|압도적인|극대화하|치트키"),
    # English (Directive #35 + #57 Zero-AI Editorial Book Gate v2)
    ("en_fast_paced_world", r"(?:in\s+today['’]?s\s+)?fast[- ]paced\b"),
    ("en_delve", r"\bdelve(?:s|d|ing)?\b"),
    ("en_nuanced", r"\bnuanced\b"),
    ("en_unlock", r"\bunlock(?:ing|ed|s)?\b"),
    ("en_game_changer", r"\bgame[\s-]changer\b"),
    ("en_tapestry", r"\btapestry\b"),
    ("en_embark", r"\bembark(?:s|ed|ing)?\b"),
    ("en_navigating", r"\bnavigating\b"),
    ("en_crucial", r"\bcrucial\b"),
    ("en_comprehensive_guide", r"\bcomprehensive\s+guide\b"),
    ("en_hype_v2", r"\b(?:supercharge|skyrocket|revolutionary|unleash|effortlessly|seamlessly)\b"),
    # Japanese (Directive #35 + #57 Zero-AI Editorial Book Gate v2)
    ("ja_very_important", r"することが非常に重要です"),
    ("ja_in_conclusion", r"結論として|まとめると"),
    ("ja_how_was_it", r"いかがでしたでしょうか"),
    ("ja_thorough_explain", r"徹底解説|完全攻略"),
    ("ja_adj_hype", r"革新的|圧倒的"),
    ("ja_us_stock_quant", r"米国株クオンツ|クオンツ"),
)

# 1b. AI Slop Structural Tells (Standing Directive #35 + #57 Arrow-Chain Ban)
AI_SLOP_STRUCTURE_REGEXES: Tuple[Tuple[str, str, int], ...] = (
    ("ko_not_just_but", r"(?:단지|단순히|단순한)\s+[^.!?\n]{1,45}?(?:이|가|을|를|은|는|만)?\s*아니라", 0),
    ("en_not_just_but", r"\b(?:not\s+just|more\s+than\s+just)\s+[^.!?\n]{1,45}?,?\s+but\b", re.IGNORECASE),
    ("ja_not_just_but", r"単なる[^。！？\n]{1,35}?ではなく", 0),
    ("ko_mechanical_triad", r"첫째[\s,:].{1,250}둘째[\s,:].{1,250}셋째[\s,:]", re.DOTALL),
    ("arrow_chain", r"➔|→[^\n]{1,40}→", 0),
)

# 1c. P1-1 Textbook-Definition Opening Sentence Ban (Fail-Closed Regex Auto-Gate)
# Eliminates low-CTR encyclopedia openings (e.g., 2-view "질병관리청 표준 성장도표 기준..." / "What is ...? By definition...")
TEXTBOOK_DEFINITION_OPENING_REGEXES: Tuple[Tuple[str, str, int], ...] = (
    ("ko_textbook_standard_opening", r"^(?:질병관리청\s*표준\s*성장도표\s*기준|표준\s*성장도표에\s*따르면|의학적으로\s*[가-힣A-Za-z0-9\s]{1,18}(?:은|는|이란))", 0),
    ("ko_textbook_what_is_def", r"^[가-힣A-Za-z0-9\s]{1,22}(?:이란|란)\s*(?:무엇인가|무엇일까요|무엇인지|의학적으로|일반적으로|정의됩니다|말합니다)", 0),
    ("ko_textbook_concept_def", r"^[가-힣A-Za-z0-9\s]{1,20}의\s*(?:정의|개념|원리|의미)(?:는|란)\b", 0),
    ("ko_textbook_today_lecture", r"^오늘은\s+[가-힣A-Za-z0-9\s]{1,28}(?:에\s*대해|을|를)\s*(?:알아보|정리해|설명해|공부해)", 0),
    ("en_textbook_what_is_def", r"^(?:what\s+is\s+[a-z0-9\s\-]{2,52}\?|[a-z0-9\s\-]{2,32}\s+is\s+defined\s+as\b|the\s+definition\s+of\b|by\s+definition,|in\s+general,|medically\s+speaking,)", re.IGNORECASE),
    ("en_textbook_cdc_standard", r"^(?:according\s+to\s+(?:standard|official)\s+(?:us\s+)?(?:cdc|reference|growth)\s+(?:tables|charts|guidelines)\s*,?\s*(?:normal|healthy|typical)|us\s+cdc\s+reference\s+tables\s+show\s+healthy\s+kids)", re.IGNORECASE),
    ("en_textbook_today_lecture", r"^(?:today\s+we(?:'ll|\s+will)\s+(?:discuss|explain|explore|learn\s+about)|in\s+this\s+video\s+we\s+will\s+(?:define|explain))", re.IGNORECASE),
    ("ja_textbook_what_is_def", r"^(?:[ぁ-んァ-ヶ一-龯A-Za-z0-9]{1,18}(?:とは|というのは)(?:何か|何でしょうか|一般的に|定義され|意味します)|一般的な定義として)", 0),
    ("ja_textbook_today_lecture", r"^(?:本日は|今回は)[ぁ-んァ-ヶ一-龯A-Za-z0-9]{1,24}(?:について|の基本を)(?:ご紹介|解説|紹介|説明)します", 0),
)

_SRT_TS_LINE_RE = re.compile(r"\d{2}:\d{2}:\d{2},\d{3}\s*-->\s*\d{2}:\d{2}:\d{2},\d{3}")
_RFC3339_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


# 1d. Prescription 2 + HQ Directive #45 (2026-12-04): Bulletin / Manual / Institutional-Report Opening Ban
# Blocks 0-10 view manual/report phrasing AND 100% bans GBA/TOM SMH Fear & Greed daily bulletin spam.
BULLETIN_MANUAL_OPENING_REGEXES: Tuple[Tuple[str, str, int], ...] = (
    ("ja_bulletin_memo", r"最新恐怖指数メモ|新NISA25年統計[：:]|【最新統計】|最新データ[：:]", 0),
    ("ja_gba_smh_fg_daily_bulletin", r"米国半導体[・·\s]*恐怖(?:と強欲)?指数\s*\d|恐怖指数\s*\d+(?:\.\d+)?|SMH\s*(?:恐怖|指数|Gauge|Fear)\s*\d", re.IGNORECASE),
    ("ja_manual_guide", r"【実画面ガイド】|実画面ガイド|実画面の使い方|の使い方$", 0),
    ("en_bulletin_gauge", r"^SMH\s+Gauge\s+\d+(?:\.\d+)?/100\b|^SMH\s+Fear\s*&\s*Greed\s+(?:Just\s+)?Hit\s+\d|^Drawdown\s+History\s*:|^Live\s+Data\s*:\s*SMH\s+Index|^CDC\s+Check\s*:|Sub-10\s+Chip\s+Fear\s*\(\d", re.IGNORECASE),
    ("en_manual_walkthrough", r"^How\s+to\s+Check\b.{0,55}\bin\s+60\s+Seconds\b|\bWalkthrough\)$|\b60/40\s+Long\s+Bonds\b", re.IGNORECASE),
    ("ko_manual_guide", r"실화면\s*안내|실화면\s*가이드|^질병청\s*성장\s*체크\s*[·:]", 0),
)


# ==============================================================================
# HQ Directive #45 (2026-12-04):
#   - Surgery A: 21-Day Duplicate Cooldown & >0.50 Jaccard/SequenceMatcher Hard Gate (Fail-Closed)
#   - Surgery C: IG 48h Reset Cooldown (TOM/KFG/GBA -> 2026-12-06 19:00 KST) & TOM Mon/Wed/Fri 3x/wk
#   - Surgery D: Internal /go/ Probe Guard (?internal_check=1 + X-Internal-Test: 1) & Link Bridge Audit
# ==============================================================================
DUPLICATE_COOLDOWN_DAYS = 21
DUPLICATE_SIMILARITY_MAX = 0.50
HERO_SONG_REPEAT_COOLDOWN_DAYS = 3
HERO_SONG_SLICE_COOLDOWN_DAYS = 21
TOPIC_21D_SEAL_UNTIL = "2026-12-25"  # 21 days from 2026-12-04

# Explicitly sealed overused topics that caused spam demotion in late Nov / early Dec 2026
SEALED_OVERUSED_TOPICS_21D: Dict[str, Tuple[Tuple[str, str, int], ...]] = {
    "KFG": (
        ("kfg_milk_4cups_21d_seal", r"4\s*cups\s+of\s+(?:plain\s+)?milk|pouring\s+4\s+cups|plain\s+milk\s+a\s+day", re.IGNORECASE),
    ),
    "KFK": (
        ("kfk_dry_lips_21d_seal", r"입술이?\s*바짝\s*마르|아침마다\s*입술|입술\s*마름", 0),
        ("kfk_heel_10sec_21d_seal", r"벽\s*뒤꿈치\s*10초|뒤꿈치\s*10초", 0),
        ("kfk_siblings_10cm_21d_seal", r"형제\s*키가?\s*(?:최종\s*)?10cm|형제\s*10cm|같은\s*엄마\s*아빠\s*밑에서\s*자랐는데", 0),
    ),
    "GBA": (
        ("gba_smh_fg_bulletin_banned", r"米国半導体[・·\s]*恐怖(?:と強欲)?指数|恐怖指数\s*\d+(?:\.\d+)?|SMH\s*(?:恐怖|指数|Gauge|Fear\s*&?\s*Greed)", re.IGNORECASE),
        ("gba_2000m_bank_21d_seal", r"退職金\s*2,?000万円.{0,18}銀行預金", 0),
    ),
    "TOM": (
        ("tom_smh_fg_bulletin_banned", r"SMH\s+Fear\s*&\s*Greed\s+(?:Just\s+)?Hit\s+\d|SMH\s+Gauge\s+\d|Sub-10\s+Chip\s+Fear\s*\(\d|Today['’]?s\s+SMH\s+Fear\s*&\s*Greed", re.IGNORECASE),
    ),
}

# Known prefixes stripped BEFORE similarity computation so prefix-swapping can NEVER bypass dedup!
_SIMILARITY_PREFIX_STRIP_RE = re.compile(
    r"^(?:"
    r"【[^】]{1,22}】\s*|\[[^\]]{1,22}\]\s*|♪\s*|"
    r"(?:Live Check|2000-2025 Math|Crash Recovery|Retiree Watch|Historical Proof|Market Stress|"
    r"Cycle History|25-Year Check|Drawdown History|Age 60\+ Math|Nest Egg Alert|Retirement Math|"
    r"Cash Trap Check|Crash Survival|5-Year Delay|24-Month Rule|Silent Cost|Parent Mistake|"
    r"Tonight['’]s Check|Height Myth|Bedroom Habit|Growth Window|Before Checkup|"
    r"Parent Guide|US CDC Pace Check|Growth Window Alert|Height Pace Check|Family Chart Brief|"
    r"Pediatric Prep Guide|6-Month Growth Check|Update|Check|Brief|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2}\s+(?:Data|Note|Math|View|CDC|Pace|Chart))\s*[:：·\-]\s*|"
    r"(?:新NISA25年統計|米国半導体データ確認|老後防衛クッション比較|50代資産守り記録|下落耐性チェック|最新恐怖指数メモ|"
    r"知らないと損する|50代からの防衛|老後資金の盲点|暴落時の手取り差|10年後の目減り|新NISAの落とし穴|"
    r"\d{2}/\d{2}(?:統計|確認|比較|記録))\s*[：:]\s*|"
    r"(?:질병청 성장 체크|우리 아이 키 점검|뼈나이 시차 확인|성장속도 핵심 비교|부모 필수 성장 기록|무료 예상키 체크|"
    r"부모 착각 1위|오늘 밤 확인|숨은 키 3cm|초등 성장 함정|뼈나이 오차 주의|소아과 전 필수|"
    r"\d{2}/\d{2}\s*(?:성장 체크|키 점검|핵심 기록))\s*[·:]\s*"
    r")+",
    flags=re.IGNORECASE,
)


def normalize_text_for_similarity(text: str) -> str:
    """Strips hashtags, URLs, emojis, and mechanical prefixes so prefix-swaps never evade duplicate detection."""
    s = str(text or "").strip()
    if not s:
        return ""
    s = re.sub(r"https?://\S+|#\S+", " ", s)
    s = _EMOJI_RE.sub(" ", s)
    s = _SIMILARITY_PREFIX_STRIP_RE.sub("", s).strip()
    s = re.sub(r"[\"'`“”‘’()\[\]{}【】<>《》〈〉|｜·•—–\-:,.;!?？！。、/\\~^*_+=]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _tokenize_for_jaccard(norm_text: str) -> Set[str]:
    """Builds language-aware tokens (Latin/digit words + CJK character bigrams) for accurate KO/JA/EN Jaccard."""
    tokens: Set[str] = set()
    if not norm_text:
        return tokens
    for w in re.findall(r"[a-z0-9]{2,}", norm_text):
        tokens.add(w)
    for run in re.findall(r"[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]+", norm_text):
        if len(run) <= 2:
            tokens.add(run)
        else:
            for i in range(len(run) - 1):
                tokens.add(run[i : i + 2])
    return tokens


def compute_text_similarity(text_a: str, text_b: str) -> Dict[str, float]:
    """Computes both token Jaccard and difflib SequenceMatcher ratio on prefix-stripped core text."""
    na = normalize_text_for_similarity(text_a)
    nb = normalize_text_for_similarity(text_b)
    if not na or not nb:
        return {"jaccard": 0.0, "sequence_ratio": 0.0, "max_similarity": 0.0}
    if na == nb:
        return {"jaccard": 1.0, "sequence_ratio": 1.0, "max_similarity": 1.0}

    ta = _tokenize_for_jaccard(na)
    tb = _tokenize_for_jaccard(nb)
    union = ta | tb
    jac = (len(ta & tb) / float(len(union))) if union else 0.0
    seq = difflib.SequenceMatcher(None, na, nb).ratio()
    return {
        "jaccard": round(jac, 4),
        "sequence_ratio": round(seq, 4),
        "max_similarity": round(max(jac, seq), 4),
    }


def _parse_record_date(raw_date: Any) -> Optional[dt.date]:
    s = str(raw_date or "").strip()
    if len(s) >= 10:
        try:
            return dt.date.fromisoformat(s[:10])
        except ValueError:
            return None
    return None


def check_21d_duplicate_cooldown_gate(
    div: str,
    topic_id: str,
    title: str,
    script: str = "",
    recent_records: Optional[List[Dict[str, Any]]] = None,
    today_date: Optional[dt.date] = None,
    cooldown_days: int = DUPLICATE_COOLDOWN_DAYS,
    similarity_threshold: float = DUPLICATE_SIMILARITY_MAX,
    matrix_id: str = "",
    hero_song_id: str = "",
    hero_slice_id: str = "",
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Fail-Closed HQ Directive #45 Surgery A Gate:
      1. Enforces 21-day seal on known overused spam topics (`KFG milk 4 cups`, `KFK lips/heel/siblings`,
         `GBA SMH Fear & Greed bulletin & 2000man bank repeat`, `TOM SMH bulletin`).
      2. Blocks exact `topic_id` / `matrix_id` repeat within `cooldown_days` (21d).
      3. For HERO: blocks exact `song_id:slice_id` within `21d` AND same `song_id` within `3d`.
      4. Blocks title OR script if `max(Jaccard, SequenceMatcher) > similarity_threshold` (`0.50`)
         against ANY upload in the last 21 days (or undated live recent channel titles).
    """
    div_u = str(div or "").upper().strip()
    today_d = today_date or dt.datetime.now(KST).date()
    reasons: List[str] = []
    max_title_sim = 0.0
    max_script_sim = 0.0
    worst_match_title = ""

    # 1. Explicit 21-day seal on overused topics & permanent GBA/TOM SMH bulletin ban
    seal_until_d = dt.date.fromisoformat(TOPIC_21D_SEAL_UNTIL)
    combined_cand = f"{title}\n{script}".strip()
    for code, pat, flags in SEALED_OVERUSED_TOPICS_21D.get(div_u, ()):
        is_permanent = code.endswith("_banned")
        if (is_permanent or today_d <= seal_until_d) and re.search(pat, combined_cand, flags=flags):
            reasons.append(f"sealed_overused_topic_21d:{code}")

    tid_clean = str(topic_id or "").strip().lower()
    mid_clean = str(matrix_id or "").strip().lower()
    cand_song_slice = f"{hero_song_id}:{hero_slice_id}".lower() if (hero_song_id and hero_slice_id) else ""
    cand_song_only = str(hero_song_id or "").strip().lower()

    for rec in (recent_records or []):
        if not isinstance(rec, dict):
            continue
        r_div = str(rec.get("div") or rec.get("div_code") or div_u).upper().strip()
        if r_div != div_u:
            continue
        rec_d = _parse_record_date(rec.get("date") or rec.get("published_at"))
        age_days: Optional[int] = (today_d - rec_d).days if rec_d is not None else 0
        if age_days is not None and age_days >= cooldown_days:
            continue
        if age_days is not None and age_days < 0:
            # Future scheduled entry is still an active collision
            age_days = 0

        r_tid = str(rec.get("topic_id") or "").strip().lower()
        r_mid = str(rec.get("matrix_id") or "").strip().lower()
        r_title = str(rec.get("title") or "").strip()
        r_script = str(rec.get("spoken_script_excerpt") or rec.get("script") or rec.get("slide_body") or "").strip()

        if tid_clean and r_tid and tid_clean == r_tid:
            reasons.append(f"duplicate_topic_21d_cooldown:{tid_clean}(age={age_days}d)")
        if mid_clean and r_mid and mid_clean == r_mid and not mid_clean.endswith("_general"):
            reasons.append(f"duplicate_matrix_21d_cooldown:{mid_clean}(age={age_days}d)")

        if div_u == "HERO":
            r_ss = str(rec.get("hero_song_slice_key") or "").strip().lower()
            if not r_ss and r_tid.startswith("hero_mv_"):
                # Parse legacy hero_mv_{song_id}_{slice_id}
                for sl_tok in ("chorus1", "chorus2", "verse1", "bridge", "ending", "outro"):
                    if r_tid.endswith(f"_{sl_tok}"):
                        r_ss = f"{r_tid[len('hero_mv_'):-(len(sl_tok)+1)]}:{sl_tok}"
                        break
            r_song = r_ss.split(":", 1)[0] if ":" in r_ss else ""
            if cand_song_slice and r_ss and cand_song_slice == r_ss:
                reasons.append(f"hero_song_slice_21d_cooldown:{cand_song_slice}(age={age_days}d)")
            if cand_song_only and r_song and cand_song_only == r_song and (age_days is not None and age_days < HERO_SONG_REPEAT_COOLDOWN_DAYS):
                reasons.append(f"hero_same_song_3d_cooldown:{cand_song_only}(age={age_days}d)")

        if title and r_title:
            tsim = compute_text_similarity(title, r_title)
            if tsim["max_similarity"] > max_title_sim:
                max_title_sim = tsim["max_similarity"]
                worst_match_title = r_title[:64]
            if tsim["max_similarity"] > similarity_threshold:
                reasons.append(
                    f"title_similarity_over_{similarity_threshold:.2f}:"
                    f"jac={tsim['jaccard']:.2f},seq={tsim['sequence_ratio']:.2f}(vs={r_title[:36]!r})"
                )

        if script and r_script and len(script.strip()) >= 24 and len(r_script.strip()) >= 24:
            ssim = compute_text_similarity(script, r_script)
            if ssim["max_similarity"] > max_script_sim:
                max_script_sim = ssim["max_similarity"]
            if ssim["max_similarity"] > similarity_threshold:
                reasons.append(
                    f"script_similarity_over_{similarity_threshold:.2f}:"
                    f"jac={ssim['jaccard']:.2f},seq={ssim['sequence_ratio']:.2f}"
                )

    dedup_reasons = list(dict.fromkeys(reasons))
    return (
        len(dedup_reasons) == 0,
        dedup_reasons,
        {
            "cooldown_days": cooldown_days,
            "similarity_threshold": similarity_threshold,
            "max_title_similarity": max_title_sim,
            "max_script_similarity": max_script_sim,
            "worst_match_title": worst_match_title,
        },
    )


# HQ Directive #45 Surgery C: 48-Hour Instagram Reset Cooldown (TOM / KFG / GBA: 2026-12-04 00:00 ~ 2026-12-06 19:00 KST)
IG_48H_RESET_COOLDOWN_START_KST = "2026-12-04T00:00:00+09:00"
IG_48H_RESET_COOLDOWN_UNTIL_KST = "2026-12-06T19:00:00+09:00"
IG_48H_RESET_COOLDOWN_DIVS: FrozenSet[str] = frozenset({"TOM", "KFG", "GBA"})
IG_FLOW_BROLL_ONLY_DIVS: FrozenSet[str] = frozenset({"TOM", "KFG", "GBA"})
TOM_ALLOWED_WEEKDAYS_KST: Tuple[int, ...] = (0, 2, 4)  # Mon=0, Wed=2, Fri=4 (3x/week high-quality experiment)


def check_ig_reset_48h_cooldown(
    div: str,
    now_kst: Optional[dt.datetime] = None,
) -> Tuple[bool, str]:
    """Returns `(allowed, reason)`. Blocks IG publish on TOM/KFG/GBA from 2026-12-04 until 2026-12-06 19:00 KST."""
    div_u = str(div or "").upper().strip()
    if div_u not in IG_48H_RESET_COOLDOWN_DIVS:
        return True, "ok"
    now_dt = now_kst or dt.datetime.now(KST)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=KST)
    start_dt = dt.datetime.fromisoformat(IG_48H_RESET_COOLDOWN_START_KST)
    until_dt = dt.datetime.fromisoformat(IG_48H_RESET_COOLDOWN_UNTIL_KST)
    if start_dt <= now_dt < until_dt:
        rem_h = round((until_dt - now_dt).total_seconds() / 3600.0, 1)
        return False, f"directive45_ig_48h_reset_cooldown_until_2026-12-06_1900KST(rem={rem_h}h)"
    return True, "ok"


def is_tom_scheduled_publish_window(
    now_kst: Optional[dt.datetime] = None,
    slot_id: str = "SLOT_B",
    last_tom_upload_kst: Optional[dt.datetime] = None,
    allow_48h_catchup: bool = True,
) -> Tuple[bool, str]:
    """
    HQ Directive #45 Surgery C + Standing Directive #73 (2026-12-09 TOM 48h KST Catch-Up):
      - Always evaluates weekday strictly in KST (`UTC+9`) to prevent UTC/EST weekday drift!
      - Standard cadence: Mon/Wed/Fri (`weekday in (0, 2, 4)` KST), `SLOT_B` (Zero-TTS 22s Trust Format).
      - Auto Catch-Up (`allow_48h_catchup=True`): If `last_tom_upload_kst` is known and >= 48h has elapsed
        (e.g., when a GitHub Actions queue delay dropped a Mon/Wed/Fri cron), automatically permits a catch-up
        publish on Tue/Thu/Sat (`weekday in (1, 3, 5)` KST) so TOM NEVER goes dark for 5+ days!
    """
    raw_now = now_kst or dt.datetime.now(KST)
    now_dt = raw_now.astimezone(KST) if raw_now.tzinfo is not None else raw_now.replace(tzinfo=KST)
    wd = now_dt.weekday()
    if str(slot_id or "").upper() == "SLOT_A":
        return False, "directive45_tom_slot_a_ui_reel_retired_use_slot_b_flow"
    if wd in TOM_ALLOWED_WEEKDAYS_KST:
        return True, "ok"
    if allow_48h_catchup and last_tom_upload_kst is not None and wd in (1, 3, 5):
        last_dt = (
            last_tom_upload_kst.astimezone(KST)
            if last_tom_upload_kst.tzinfo is not None
            else last_tom_upload_kst.replace(tzinfo=KST)
        )
        gap_h = (now_dt - last_dt).total_seconds() / 3600.0
        if gap_h >= 48.0:
            return True, f"directive73_tom_48h_kst_catchup(gap={gap_h:.1f}h)"
    day_names = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    return False, f"directive45_tom_mwf_only_skip(today={day_names[wd]})"


# HQ Directive #45 Surgery D: Internal `/go/` & Owned Domain Probe Hardening + Link Bridge Registry
OWNED_PRODUCTION_HOSTS: Tuple[str, ...] = (
    "truthofmarket.com",
    "kisfitglobal.com",
    "getbreakai.com",
    "paradise-hero.com",
    "kidsfit.co.kr",
)

FLAGSHIP_16X9_GUIDE_BY_DIV: Dict[str, Dict[str, str]] = {
    "TOM": {"video_id": "lNVzQu_K-eA", "url": "https://www.youtube.com/watch?v=lNVzQu_K-eA"},
    "KFG": {"video_id": "gnik5sB7Qmw", "url": "https://www.youtube.com/watch?v=gnik5sB7Qmw"},
    "GBA": {"video_id": "8mN0b93eoVI", "url": "https://www.youtube.com/watch?v=8mN0b93eoVI"},
    "HERO": {"video_id": "QRMLZZzhtnE", "url": "https://www.youtube.com/watch?v=QRMLZZzhtnE"},
    "KFK": {"video_id": "1E83G6oazUo", "url": "https://www.youtube.com/watch?v=1E83G6oazUo"},
}

OFFICIAL_PLAYLIST_BY_DIV: Dict[str, str] = {
    "TOM": "PLRvqUzuHE5UA",
    "KFG": "PLattmg1yLNxo",
    "GBA": "PLSA8E5dXeOu0",
    "HERO": "PLTUIAgoq3niY",
    "KFK": "PLCoeSUXhmidE",
}


def enforce_internal_check_probe(
    url: str,
    headers: Optional[Dict[str, str]] = None,
) -> Tuple[str, Dict[str, str]]:
    """
    HQ Directive #45 Surgery D:
    Forces `?internal_check=1` (or `&internal_check=1`) AND `X-Internal-Test: 1` header on any
    internal probe/test HTTP request hitting `/go/` or our 5 owned production domains so D1
    analytics (`go_clicks`, `funnel_events`) NEVER get polluted by automated scripts.
    """
    raw_u = str(url or "").strip()
    out_hdrs = dict(headers or {})
    parsed = urllib.parse.urlsplit(raw_u)
    host = (parsed.netloc or "").lower().split(":")[0]
    is_owned_or_go = ("/go/" in parsed.path.lower()) or any(
        host == h or host.endswith(f".{h}") for h in OWNED_PRODUCTION_HOSTS
    )
    if not is_owned_or_go:
        return raw_u, out_hdrs

    out_hdrs["X-Internal-Test"] = "1"
    q_pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    if not any(k == "internal_check" for k, _ in q_pairs):
        q_pairs.append(("internal_check", "1"))
    new_query = urllib.parse.urlencode(q_pairs)
    safe_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, new_query, parsed.fragment))
    return safe_url, out_hdrs


def build_short_link_bridge_audit(
    div: str,
    desc: str,
    pinned_comment: str,
    yt_video_id: Optional[str] = None,
    playlist_linked_ok: bool = False,
) -> Dict[str, Any]:
    """
    HQ Directive #45 Surgery D:
    Audits that every Short carries:
      1. Canonical 16:9 Flagship Related Video bridge URL (`FLAGSHIP_16X9_GUIDE_BY_DIV`)
      2. Clean `/go/yt*` blue clickable link in BOTH description and first comment
      3. Official topic playlist attachment status (`OFFICIAL_PLAYLIST_BY_DIV`)
      4. Studio manual `relatedVideo` reminder flag (since YouTube Data API v3 rejects `relatedVideo`)
    """
    div_u = str(div or "").upper().strip()
    guide = FLAGSHIP_16X9_GUIDE_BY_DIV.get(div_u) or {}
    host = (DIV_GO_LINKS.get(div_u) or {}).get("host", "")
    go_prefix = f"https://{host}/go/yt" if host else "/go/yt"
    guide_url = guide.get("url", "")
    guide_vid = guide.get("video_id", "")

    desc_s = str(desc or "")
    cmt_s = str(pinned_comment or "")
    desc_blue_ok = go_prefix in desc_s
    comment_blue_ok = go_prefix in cmt_s
    desc_guide_ok = bool(guide_vid and (guide_vid in desc_s or guide_url in desc_s))
    comment_guide_ok = bool(guide_vid and (guide_vid in cmt_s or guide_url in cmt_s))

    missing: List[str] = []
    if not desc_blue_ok:
        missing.append("desc_missing_go_yt_blue_link")
    if not comment_blue_ok:
        missing.append("comment_missing_go_yt_blue_link")
    if not (desc_guide_ok or comment_guide_ok):
        missing.append("missing_16x9_guide_bridge_url")

    return {
        "div": div_u,
        "yt_video_id": yt_video_id,
        "related_video_id": guide_vid,
        "related_video_url": guide_url,
        "related_video_studio_pending": True,
        "official_playlist_id": OFFICIAL_PLAYLIST_BY_DIV.get(div_u, ""),
        "playlist_linked_ok": bool(playlist_linked_ok),
        "blue_link_prefix": go_prefix,
        "desc_blue_link_ok": desc_blue_ok,
        "comment_blue_link_ok": comment_blue_ok,
        "guide_bridge_present": bool(desc_guide_ok or comment_guide_ok),
        "bridge_ok": len(missing) == 0,
        "missing_items": missing,
    }


def check_bulletin_manual_opening_gate(text: str) -> Tuple[bool, List[str]]:
    """
    Fail-Closed Prescription 2 Auto-Gate: Blocks bulletin / manual / institutional-report
    titles and opening hooks that stall at 0-10 views on Shorts/Reels feeds.
    """
    raw = str(text or "").strip()
    if not raw:
        return True, []
    first_line = raw.splitlines()[0].strip()
    errs: List[str] = []
    for code, pat, flags in BULLETIN_MANUAL_OPENING_REGEXES:
        if re.search(pat, first_line, flags=flags):
            errs.append(f"bulletin_manual_opening:{code}")
    return len(errs) == 0, errs


def check_textbook_opening_gate(text: str) -> Tuple[bool, List[str]]:
    """
    Fail-Closed P1-1 + Prescription 2 Auto-Gate: Blocks textbook-definition / encyclopedia
    AND bulletin/manual/institutional-report first sentences in titles, hooks, and spoken scripts.
    """
    raw = str(text or "").strip()
    if not raw:
        return True, []
    first_line = raw.splitlines()[0].strip()
    # Strip leading decorative emojis / brackets / quotes
    lead = re.sub(r'^[\s"\'「『【\[\(·•\-—♪📏📊🎵]+', "", first_line).strip()
    errs: List[str] = []
    for code, pat, flags in TEXTBOOK_DEFINITION_OPENING_REGEXES:
        if re.search(pat, lead, flags=flags):
            errs.append(f"textbook_definition_opening:{code}")
    ok_bm, bm_errs = check_bulletin_manual_opening_gate(first_line)
    if not ok_bm:
        errs.extend(bm_errs)
    return len(errs) == 0, errs


# 2026-12-08 Chairman 20:00 KST Mandate (Repair #2):
# Burn-in large subtitles are ALREADY rendered inside every Short MP4; uploading a separate
# external CC track (`captions.insert`) causes double overlapping subtitles -> HARD BLOCKED!
YT_SHORTS_EXTERNAL_CC_UPLOAD_ENABLED = False


def check_youtube_release_3gates(
    div: str,
    srt_text: str,
    pinned_comment: str,
    publish_at_iso: str = "",
    require_publish_at: bool = True,
    upload_srt: bool = False,
    has_burnin_subtitles: bool = True,
    now_utc: Optional[dt.datetime] = None,
) -> Tuple[bool, List[str]]:
    """
    P1-1 + 2026-12-08 Repair #2 Fail-Closed YouTube Release Validator:
      (a) Synchronized `.srt` timing text MUST remain valid for internal Burn-in subtitles,
          AND external CC track upload (`upload_srt=True`) MUST be False whenever
          `has_burnin_subtitles=True` (prevents double overlapping subtitles!).
      (b) First comment MUST pass `youtube_comment` Hard Gate (and carry `/go/yt*` on Long-Form).
      (c) `status.publishAt` random staggered future RFC3339 UTC timestamp (`sleep 0s`) when `require_publish_at=True`.
    """
    div_u = str(div or "").upper()
    errors: List[str] = []

    # Gate (a): Valid synced `.srt` for burn-in subtitles + HARD BAN on duplicate external CC upload over burn-in!
    if has_burnin_subtitles and upload_srt:
        errors.append("gate_a_duplicate_external_cc_over_burnin_forbidden")
    elif (not has_burnin_subtitles) and (not upload_srt):
        errors.append("gate_a_official_srt_upload_disabled_asr_only_forbidden")
    s_clean = str(srt_text or "").strip()
    if not s_clean or not _SRT_TS_LINE_RE.search(s_clean):
        errors.append("gate_a_missing_or_unsynced_official_srt")
    else:
        ok_srt, srt_errs = check_promo_hard_gate(div_u, "", surface="srt", srt_text=s_clean)
        if not ok_srt:
            errors.extend(f"gate_a_{e}" for e in srt_errs)

    # Gate (b): First comment clean /go/yt* link mandatory
    cmt = str(pinned_comment or "").strip()
    expected_host = (DIV_GO_LINKS.get(div_u) or {}).get("host", "")
    expected_prefix = f"https://{expected_host}/go/yt" if expected_host else "/go/yt"
    if not cmt or expected_prefix not in cmt:
        errors.append(f"gate_b_missing_clean_go_yt_comment_link({expected_prefix})")
    else:
        ok_cmt, cmt_errs = check_promo_hard_gate(div_u, cmt, surface="youtube_comment")
        if not ok_cmt:
            errors.extend(f"gate_b_{e}" for e in cmt_errs)

    # Gate (c): status.publishAt staggered future UTC (sleep 0s)
    if require_publish_at:
        p_iso = str(publish_at_iso or "").strip()
        if not _RFC3339_UTC_RE.match(p_iso):
            errors.append("gate_c_invalid_or_missing_publish_at_iso")
        else:
            try:
                pub_dt = dt.datetime.strptime(p_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
                ref_now = now_utc or dt.datetime.now(UTC)
                if pub_dt < (ref_now + dt.timedelta(minutes=5)):
                    errors.append("gate_c_publish_at_not_staggered_in_future")
            except Exception:
                errors.append("gate_c_unparseable_publish_at_iso")

    return len(errors) == 0, errors


# 2. Global + Division Banned Terms (Polar / Whop / Legal / Brand / 2026-12 VVIP RED LIST Guardrails)
GLOBAL_BANNED_REGEXES: Tuple[Tuple[str, str], ...] = (
    ("lemonsqueezy", r"lemonsqueezy"),
    ("gumroad_legacy_pg", r"gumroad\.com|\bgumroad\b"),
    ("trycloudflare", r"trycloudflare\.com"),
    ("tofu_char", r"□"),
    ("double_nim", r"님님"),
    ("red_list_hyperframes", r"\bhyperframes\b"),
    ("red_list_heygen", r"\bheygen\b"),
    ("red_list_chrome_autoblog", r"ㅇㄹㅋ|크롬\s*자동\s*발행"),
    (
        "meta_auto_dm_comment_bait",
        r"(?:comment\s+[\"'“”]?[a-z0-9가-힣]{1,20}[\"'“”]?\s+(?:below\s+)?(?:and|to)\s+(?:we'?ll|i'?ll)\s+dm|"
        r"댓글[로에]?\s*[\"'“”]?[가-힣a-z0-9]{1,12}[\"'“”]?\s*(?:남기면|달면|쓰면)\s*(?:dm|디엠|링크)|"
        r"(?:dm|디엠)으로\s*(?:링크|자료)\s*보내드|"
        r"コメント.{0,12}(?:DM|リンク)(?:を)?送)",
    ),
)


def assert_ascii_media_filename(path_or_url: str) -> Tuple[bool, str]:
    """
    VVIP 2026 P0 Guardrail: Enforce 100% ASCII filenames on all thumbnails, OG images,
    pins, and carousel assets (prevents Korean/CJK broken-image '엑박' on FB/IG/Threads/OG).
    """
    raw = str(path_or_url or "").strip()
    if not raw:
        return False, "empty_media_path"
    parsed = urllib.parse.urlparse(raw)
    tail = (parsed.path if parsed.scheme in ("http", "https") else raw).replace("\\", "/").rstrip("/")
    fname = tail.rsplit("/", 1)[-1]
    if not fname:
        return False, "missing_filename"
    if not fname.isascii():
        return False, f"non_ascii_media_filename:{fname}"
    if re.search(r"[^A-Za-z0-9._\-]", fname):
        return False, f"unsafe_media_filename_chars:{fname}"
    return True, fname

DIV_BANNED_REGEXES: Dict[str, Tuple[Tuple[str, str], ...]] = {
    "TOM": (
        ("buy_sell_signal", r"\b(buy|sell)\s+(signal|now|today|alert)\b|best\s+etf\s+to\s+buy\s+now"),
        ("usdkrw", r"\busdkrw\b"),
        ("guaranteed_return", r"guaranteed\s+return"),
        ("legacy_tickers", r"\b(SOXL|TQQQ|SQQQ|NVDA|SCHD|JEPI|VOO)\b"),
        ("one_to_one", r"\b1:1\b"),
        ("tom_korean_isa_forbidden", r"\bISA\b"),
    ),
    "KFG": (
        ("polar_medical", r"\b(clinical|diagnosis|diagnose|prescription|prescribe|disease|disorder|cure)\b"),
        ("polar_1to1", r"\b1:1\b"),
        ("legacy_brand", r"brain\s*lq|bio\s*labs|#kfg-bone-age-interpreter"),
        ("growth_hormone_claim", r"\bgrowth\s+hormone\b"),
        ("affiliates", r"\b(iherb|amazon)\b"),
    ),
    "GBA": (
        ("jp_trade_timing", r"買い時|売り時|おすすめ銘柄|買いシグナル|売りシグナル|売買タイミング|最適配分"),
        ("jp_telegram", r"t\.me|telegram"),
        ("jp_legacy_assets", r"オルカン|1489|\bVYM\b|\bSOXL\b|\bTQQQ\b"),
        ("one_to_one", r"\b1:1\b|1対1|１対１"),
        ("jp_efficacy_guarantee", r"元本保証(?!なし|はありません)|確実にもうかる|必ず儲かる|絶対に儲かる"),
        ("jp_clickbait_warning_prefix", r"【警告】"),
        ("gba_vix_kyofu_shisu_forbidden", r"(?<!米国半導体)恐怖指数"),
        ("gba_korean_translationese", r"力が消えます"),
    ),
    "HERO": (
        ("real_singers", r"황영웅|임영웅|나훈아|영탁|이찬원|김호중|장민호|정동원|박서진"),
        ("paid_pg_on_hero", r"whop\.com|buy\.polar\.sh|latpeed\.com|골드\s*VIP"),
        ("hero_health_supplement_pitch_forbidden", r"어머님필수|무릎과\s*눈이|관절[^\n]{0,10}홍삼|홍삼[^\n]{0,10}루테인|루테인\s*쇼핑"),
        # Standing Directive #74 (2026-12-10): MFDS & Fair Labeling/Advertising Act Hard Filter
        ("hero_mfds_cough_claim", r"기침"),
        ("hero_mfds_throat_pain_claim", r"목\s*통증\s*(?:개선|완화|해소)|인후통\s*(?:개선|완화|치료)"),
        ("hero_ad_absolute_solve_claim", r"확실하게\s*해결|모두\s*해결|완벽(?:히|하게)\s*해결|100%\s*해결"),
        ("hero_mfds_pain_relief_claim", r"통증\s*완화|관절\s*통증\s*(?:완화|개선)|무릎\s*통증\s*(?:완화|개선)"),
        ("hero_mfds_vision_relief_claim", r"시력\s*완화|시력\s*개선|시력\s*회복|눈\s*피로\s*완화"),
        ("hero_ad_false_urgency_claim", r"한정\s*수량|마감\s*임박|오늘\s*마감|품절\s*임박|선착순\s*마감"),
        ("hero_mfds_disease_prevention_claim", r"질병\s*예방|질환\s*개선|면역력\s*(?:증진|향상|강화)|혈압\s*(?:강하|개선)|당뇨\s*(?:개선|완화)"),
    ),
    "KFK": (
        ("kfk_legacy_banned", r"두뇌발달|K-DST|하브루타|숨은\s*키\s*\+?\s*7cm"),
        ("kfk_medical_forbidden", r"진단|처방|치료"),
        ("kfk_1to1", r"\b1:1\b|1대1"),
        ("kfk_efficacy_guarantee", r"키\s*성장\s*보장|100%\s*성장|무조건\s*크는|효능\s*보장"),
        ("kfk_sales_hype", r"최저가|할인율|특가|폭탄세일"),
        ("kfk_affiliates", r"쿠팡|네이버페이|쇼핑커넥트|링크프라이스|아이클타임|칼마디|락토바이오"),
        ("kfk_excessive_medical_fear_forbidden", r"성장판\s*잠김|성장판이\s*닫혀버|영구적으로\s*멈"),
    ),
}

# 2b. Standing Directive #74 (2026-12-10): HERO Creator Shop / Affiliate Safe Commerce Guardrails
# MFDS (식약처) + Fair Labeling & Advertising Act (표시광고법) Hard Filter + Approved 3 Safe Hooks + Mandatory 1-line FTC Disclosure
HERO_MFDS_AD_FORBIDDEN_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("hero_mfds_cough_claim", r"기침"),
    ("hero_mfds_throat_pain_claim", r"목\s*통증\s*(?:개선|완화|해소)|인후통\s*(?:개선|완화|치료)"),
    ("hero_ad_absolute_solve_claim", r"확실하게\s*해결|모두\s*해결|완벽(?:히|하게)\s*해결|100%\s*해결"),
    ("hero_mfds_pain_relief_claim", r"통증\s*완화|관절\s*통증\s*(?:완화|개선)|무릎\s*통증\s*(?:완화|개선)"),
    ("hero_mfds_vision_relief_claim", r"시력\s*완화|시력\s*개선|시력\s*회복|눈\s*피로\s*완화"),
    ("hero_ad_false_urgency_claim", r"한정\s*수량|마감\s*임박|오늘\s*마감|품절\s*임박|선착순\s*마감"),
    ("hero_mfds_disease_prevention_claim", r"질병\s*예방|질환\s*개선|면역력\s*(?:증진|향상|강화)|혈압\s*(?:강하|개선)|당뇨\s*(?:개선|완화)"),
)
HERO_MFDS_AD_FORBIDDEN_RE = re.compile(
    "|".join(f"(?:{pat})" for _, pat in HERO_MFDS_AD_FORBIDDEN_PATTERNS),
    re.IGNORECASE,
)

HERO_COMMERCE_SAFE_HOOKS_3: Dict[str, str] = {
    "gift_compare": "또 냉장고에 쌓이는 홍삼 보내실 건가요? 매일 실제로 타 드시는 따뜻한 차",
    "drawer_reversal": "부모님이 비싼 효도 가전 안 쓰시는 진짜 이유 — 무겁고 복잡하면 손이 안 갑니다",
    "radio_tpo": "찬 바람 부는 저녁 6시, 백운호 사연 라디오 틀어놓고 곁들이는 겨울 다과",
}

HERO_FTC_DISCLOSURE_LINE: str = (
    "※ 이 게시물은 네이버 쇼핑 커넥트·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다."
)
HERO_FTC_DISCLOSURE_RE = re.compile(
    r"(?:네이버\s*쇼핑\s*커넥트|쿠팡\s*파트너스|크리에이터샵)[^\n]{0,45}(?:수수료|대가성|소정의\s*수수료|일정액의\s*수수료)",
    re.IGNORECASE,
)

# 3. Bot-Tag & Long-UTM Leak Patterns (Forbidden on social copy & SRT)
BOT_TAG_LEAK_REGEXES: Tuple[Tuple[str, str], ...] = (
    ("slot_bot_tag", r"_SLOT_[ABC]\b"),
    ("variant_bot_tag", r"_[vV][12AB]\b"),
    ("date_slot_title_tag", r"[\(\【]\s*\d{1,2}[./]\d{1,2}\s*[#・]?\s*[ABC]\s*[\)\】]"),
    ("exposed_utm_query", r"utm_(?:source|medium|campaign|content)="),
)

# 3b. Standing Directive #70 (2026-12-07 Chairman Mandate):
# ZERO paid tier price pre-exposure in SNS descriptions, captions, subtitles, or Shorts!
# Always pitch 100% free simulator / free 2p sample benefit first before website visit.
SNS_PAID_PRICE_PREEXPOSURE_RE = re.compile(
    r"(?:(?:유료\s*)?(?:9,900|19,900|25,000|39,000)\s*원|"
    r"래피드\s*\d+단계|"
    r"\$(?:8\.99|19\.99|49(?:\.00)?|29(?:/mo)?|199(?:/yr)?)\b|"
    r"\$9\b(?!\s*(?:am|pm|yr|years?|k\b))|"
    r"(?:¥|￥)(?:1,480|4,400|29,800)|"
    r"(?:1,480|4,400|29,800)\s*円)",
    re.IGNORECASE,
)

# 3c. Standing Directive #70 / KFG Word-Complete <=70-char YouTube Shorts Title Formatter & Gate
YT_SHORTS_TITLE_MAX_CHARS = 70


def format_clean_complete_yt_title(
    raw_title: str,
    max_chars: int = YT_SHORTS_TITLE_MAX_CHARS,
    ensure_shorts_tag: bool = True,
) -> str:
    """
    Formats a YouTube Shorts title strictly <= `max_chars` (default 70) on clean word/clause
    boundaries so mid-word truncations like `'growth wave is c #Shorts'` can NEVER happen!
    """
    t = re.sub(r"\s+", " ", str(raw_title or "")).strip()
    t = re.sub(r"\s*#Shorts\b", "", t, flags=re.IGNORECASE).strip()
    t = t.replace("力が消えます", "目減りします")
    t = re.sub(r"【警告】\s*", "", t).strip()
    suffix = " #Shorts" if ensure_shorts_tag else ""
    budget = max(20, int(max_chars) - len(suffix))
    if len(t) <= budget:
        return f"{t.rstrip(' ,.;:-·—')}{suffix}".strip()

    is_cjk = bool(re.search(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7a3]", t))
    cut = t[:budget]
    # Try natural clause break first
    for sep in (" — ", " - ", ": ", "：", "｜", "|", "。", ". ", "? ", "？", "! "):
        idx = cut.rfind(sep)
        if idx >= max(20, int(budget * 0.55)):
            cand = cut[: idx + (1 if sep in ("。", "？") else 0)].strip(" ,.;:-·—:")
            if cand:
                return f"{cand}{suffix}".strip()
    if not is_cjk:
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        # Strip dangling English stop/preposition/article words at end
        cut = re.sub(
            r"\b(?:a|an|the|in|on|at|to|for|of|by|with|from|and|or|is|are|was|were|be|your|my|every|this|that)\s*$",
            "",
            cut,
            flags=re.IGNORECASE,
        ).strip(" ,.;:-·—:")
    else:
        cut = cut.rstrip(" ,.;:-·—、をのにがはでと")
    return f"{cut}{suffix}".strip()


def assert_yt_title_complete_70(title: str, max_chars: int = YT_SHORTS_TITLE_MAX_CHARS) -> Tuple[bool, List[str]]:
    """Fail-Closed verifier rejecting >70-char or mid-word truncated YouTube Shorts titles."""
    errs: List[str] = []
    t = str(title or "").strip()
    if not t:
        return False, ["yt_title_empty"]
    if len(t) > max_chars:
        errs.append(f"yt_title_exceeds_{max_chars}_chars(len={len(t)})")
    body = re.sub(r"\s*#Shorts\b", "", t, flags=re.IGNORECASE).strip()
    if re.search(r"\b(?:is\s+[a-z]{1,2}|inche|inch|every|hoping\s+for\s+extra\s+height\s+in)$", body, flags=re.I):
        errs.append("yt_title_truncated_mid_word")
    if body.endswith(("…", "...")):
        errs.append("yt_title_ellipsis_truncated")
    return len(errs) == 0, errs

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "]",
    flags=re.UNICODE,
)


_HTML_BLOCK_DETECT_RE = re.compile(
    r"</(?:p|div|html|body|td|th|li|span|h[1-6]|section|article|main|aside|footer|header)>",
    re.IGNORECASE,
)
_HTML_TOKEN_SPLIT_RE = re.compile(
    r"(<(?:script|style|noscript|svg)[^>]*>.*?</(?:script|style|noscript|svg)>|<[^>]+>)",
    re.IGNORECASE | re.DOTALL,
)


def _strip_html_for_slop_check(raw: str, is_html: Optional[bool] = None) -> str:
    txt = str(raw or "")
    treat_as_html = bool(is_html) if is_html is not None else bool(_HTML_BLOCK_DETECT_RE.search(txt))
    if treat_as_html:
        txt = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", txt, flags=re.IGNORECASE | re.DOTALL)
        txt = re.sub(r"<[^>]+>", " ", txt)
        txt = _html_lib.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def check_ai_slop_gate(
    text: str,
    max_em_dashes: int = 2,
    is_html: Optional[bool] = None,
    max_exclamations: int = 3,
) -> Tuple[bool, List[str]]:
    """
    Fail-Closed AI Slop Gate (Standing Directive #35 + #57 Zero-AI Editorial Book Gate v2):
      - Em-dash (`—`) count > `max_em_dashes` (default 2) -> FAIL
      - Exclamation marks (`!` + `！`) count > `max_exclamations` (default 3) -> FAIL
      - Arrow chains (`➔` or `→...→`) -> FAIL
      - Pretentious contrast (`단지/단순히/단순한 ... 아니라`, `not just ... but`, `単なる...ではなく`) -> FAIL
      - Mechanical Korean 3-part triad (`첫째... 둘째... 셋째...`) -> FAIL
      - KO / EN / JA AI buzzwords & clichés (`verify_ebook_zero_ai_gate.py` v2 parity) -> FAIL
    """
    plain = _strip_html_for_slop_check(text, is_html=is_html)
    errors: List[str] = []
    if not plain:
        return True, []

    em_count = plain.count("—")
    if em_count > max_em_dashes:
        errors.append(f"ai_slop:em_dash_overuse({em_count}>{max_em_dashes})")

    exclam_count = plain.count("!") + plain.count("！")
    if exclam_count > max_exclamations:
        errors.append(f"ai_slop:exclamation_overuse({exclam_count}>{max_exclamations})")

    for code, pat, flags in AI_SLOP_STRUCTURE_REGEXES:
        if re.search(pat, plain, flags=flags):
            errors.append(f"ai_slop:{code}")

    for code, pat in AI_CLICHE_REGEXES:
        if re.search(pat, plain, flags=re.IGNORECASE):
            errors.append(f"ai_cliche:{code}")

    return len(errors) == 0, errors


def _preserve_case_replace(match_text: str, replacement: str) -> str:
    if not match_text:
        return replacement
    if match_text.isupper():
        return replacement.upper()
    if match_text[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _scrub_plain_slop_phrases(segment: str, lang: str, applied: List[str]) -> str:
    s = segment
    if not s:
        return s

    # Normalize HTML em-dash entities inside text nodes so counts match rendered DOM
    if "&mdash;" in s or "&#8212;" in s:
        s = s.replace("&mdash;", "—").replace("&#8212;", "—")

    # 1. Pretentious contrast patterns (KO / EN / JA)
    def _ko_contrast(m: re.Match[str]) -> str:
        applied.append("ko_not_just_but")
        core = re.sub(r"(?:뿐만|이|가|을|를|은|는|만)+$", "", m.group(1).strip()).strip()
        return f"{core}을 넘어 " if core else ""

    s = re.sub(
        r"(?:단지|단순히|단순한)\s+([^.!?\n]{1,45}?)(?:이|가|을|를|은|는|만)?\s*아니라\s*,?\s*",
        _ko_contrast,
        s,
    )

    def _en_contrast(m: re.Match[str]) -> str:
        applied.append("en_not_just_but")
        core = m.group(1).strip().rstrip(",")
        lead = _preserve_case_replace(m.group(0), "both")
        return f"{lead} {core} and "

    s = re.sub(
        r"\b(?:not\s+just|more\s+than\s+just)\s+([^.!?\n]{1,45}?),?\s+but\s+(?:also\s+)?",
        _en_contrast,
        s,
        flags=re.IGNORECASE,
    )

    def _ja_contrast(m: re.Match[str]) -> str:
        applied.append("ja_not_just_but")
        return f"{m.group(1).strip()}にとどまらず、"

    s = re.sub(r"単なる([^。！？\n]{1,35}?)ではなく(?:、)?", _ja_contrast, s)

    # 2. English AI buzzwords & clichés (Directive #35 + #57 v2)
    en_word_swaps: Tuple[Tuple[str, str, str], ...] = (
        ("en_fast_paced_world", r"\bin\s+today['’]?s\s+fast[- ]paced\s+world\b", "today"),
        ("en_fast_paced", r"\bfast[- ]paced\b", "busy"),
        ("en_delve_into", r"\bdelve(?:s|d|ing)?\s+into\b", "examine"),
        ("en_delve", r"\bdelve(?:s|d|ing)?\b", "look closely"),
        ("en_nuanced", r"\bnuanced\b", "detailed"),
        ("en_unlock_ing", r"\bunlocking\b", "opening"),
        ("en_unlock_ed", r"\bunlocked\b", "opened"),
        ("en_unlock_s", r"\bunlocks\b", "opens"),
        ("en_unlock", r"\bunlock\b", "open"),
        ("en_game_changer", r"\bgame[\s-]changer\b", "turning point"),
        ("en_tapestry", r"\btapestry\b", "blend"),
        ("en_embark_on", r"\bembark(?:s|ed|ing)?\s+(?:on|upon)\b", "start"),
        ("en_embark", r"\bembark(?:s|ed|ing)?\b", "begin"),
        ("en_navigating", r"\bnavigating\b", "handling"),
        ("en_crucial", r"\bcrucial\b", "essential"),
        ("en_comprehensive_guide", r"\bcomprehensive\s+guide\b", "practical guide"),
        ("en_supercharge", r"\bsupercharge\b", "strengthen"),
        ("en_skyrocket", r"\bskyrocket\b", "rise sharply"),
        ("en_revolutionary", r"\brevolutionary\b", "new"),
        ("en_unleash", r"\bunleash\b", "use"),
        ("en_effortlessly", r"\beffortlessly\b", "smoothly"),
        ("en_seamlessly", r"\bseamlessly\b", "cleanly"),
    )
    for tag, pat, repl in en_word_swaps:
        def _en_repl(m: re.Match[str], _tag: str = tag, _repl: str = repl) -> str:
            applied.append(_tag)
            return _preserve_case_replace(m.group(0), _repl)
        s = re.sub(pat, _en_repl, s, flags=re.IGNORECASE)

    # 3. Korean & Japanese AI clichés (Directive #35 + #57 v2)
    cjk_swaps: Tuple[Tuple[str, str, str], ...] = (
        ("ko_about_to_explore", r"에\s*대해\s*알아보겠습니다", "을 차분히 살펴봅니다"),
        ("ko_explore", r"알아보겠습니다|살펴보겠습니다", "살펴봅니다"),
        ("ko_in_conclusion", r"결론적으로\s*,?\s*", "정리하면 "),
        ("ko_very_important", r"매우\s*중요합니다", "중요한 기준입니다"),
        ("ko_key_points_are", r"핵심은\s*다음과\s*같습니다", "핵심 기준은 이렇습니다"),
        ("ko_cliche_core", r"하는\s*것이\s*핵심입니다", "하는 편이 안전합니다"),
        ("ko_cliche_diff", r"실질적\s*차이를\s*만들어냅니다", "눈에 띄는 차이를 만듭니다"),
        ("ko_cliche_perfect", r"완벽히\s*활용하실\s*수", "바로 쓰실 수"),
        ("ko_protocol", r"프로토콜", "점검 순서"),
        ("ko_5commandments", r"5계명", "5가지 습관"),
        ("ko_formula_jargon", r"배합\s*공식", "균형 식단"),
        ("ko_adj_hype", r"체계적인|혁신적인|압도적인", "실용적인"),
        ("ko_maximize", r"극대화하", "높이"),
        ("ko_cheatkey", r"치트키", "핵심 방법"),
        ("ko_summary_cliche", r"총정리", "핵심 정리"),
        ("ko_what_is", r"란\s*무엇인가", "의 핵심 기준"),
        ("ja_how_was_it", r"いかがでしたでしょうか[。？?]?", "お役に立てば幸いです。"),
        ("ja_thorough_explain", r"徹底解説|完全攻略", "実務整理"),
        ("ja_in_conclusion", r"結論として[、,]?|まとめると[、,]?", "要点を整理すると、"),
        ("ja_adj_hype", r"革新的|圧倒的", "実用的な"),
        ("ja_very_important", r"することが非常に重要です", "することが大切です"),
        ("arrow_heavy", r"➔", "→"),
    )
    for tag, pat, repl in cjk_swaps:
        if re.search(pat, s):
            applied.append(tag)
            s = re.sub(pat, repl, s)

    return s


def _soften_em_dashes_in_segments(
    segments: List[Tuple[bool, str]],
    lang: str,
    max_em_dashes: int,
    applied: List[str],
) -> List[Tuple[bool, str]]:
    """Reduces visible em-dashes (`—`) across text segments to <= `max_em_dashes` naturally."""
    total_em = sum(seg.count("—") for is_tag, seg in segments if not is_tag)
    if total_em <= max_em_dashes:
        return segments

    out = list(segments)

    # Pass A: Convert paired parenthetical em-dashes (` — ... — ` or `—...—`) into parentheses
    if total_em > max_em_dashes:
        open_p, close_p = ("（", "）") if lang == "ja" else (" (", ")")
        new_out: List[Tuple[bool, str]] = []
        for is_tag, seg in out:
            if not is_tag and "—" in seg and total_em > max_em_dashes:
                def _pair_repl(m: re.Match[str]) -> str:
                    nonlocal total_em
                    if total_em <= max_em_dashes:
                        return m.group(0)
                    inner = m.group(1).strip()
                    total_em -= 2
                    applied.append("em_dash_pair_to_parens")
                    lead = "" if lang == "ja" else " "
                    trail = "" if lang == "ja" else " "
                    return f"{lead}{open_p.strip()}{inner}{close_p}{trail}"
                seg = re.sub(r"\s*—\s*([^—\n]{4,110}?)\s*—\s*", _pair_repl, seg)
                seg = re.sub(r"[ \t]{2,}", " ", seg)
                seg = re.sub(r"\s+([,.;:!?])", r"\1", seg)
            new_out.append((is_tag, seg))
        out = new_out

    # Pass B: Convert short label prefixes (`Low — ...`, `GREEN — ...`, `낮음 — ...`) to colons
    if total_em > max_em_dashes:
        label_pat = re.compile(
            r"\b(Low|High|None|No|Yes|GREEN|AMBER(?:-DEFENSIVE)?|RED|Caution|Defensive|Balanced|낮음|높음)\s*—\s*"
        )
        new_out = []
        for is_tag, seg in out:
            if not is_tag and "—" in seg and total_em > max_em_dashes:
                def _lbl_repl(m: re.Match[str]) -> str:
                    nonlocal total_em
                    if total_em <= max_em_dashes:
                        return m.group(0)
                    total_em -= 1
                    applied.append("em_dash_label_to_colon")
                    return f"{m.group(1)}: "
                seg = label_pat.sub(_lbl_repl, seg)
            new_out.append((is_tag, seg))
        out = new_out

    # Pass C: Soften remaining excess em-dashes to natural commas or periods
    if total_em > max_em_dashes:
        kept = 0
        new_out = []
        for is_tag, seg in out:
            if not is_tag and "—" in seg:
                def _rem_repl(m: re.Match[str]) -> str:
                    nonlocal kept
                    if kept < max_em_dashes:
                        kept += 1
                        return m.group(0)
                    applied.append("em_dash_to_comma_or_period")
                    after = m.group(1) or ""
                    if lang == "ja":
                        return f"、{after}"
                    if after and after[0].isupper():
                        return f". {after}"
                    return f", {after}" if after else ","
                seg = re.sub(r"\s*—\s*(\S?)", _rem_repl, seg)
                seg = re.sub(r",\s*,", ",", seg)
                seg = re.sub(r"[ \t]{2,}", " ", seg)
            new_out.append((is_tag, seg))
        out = new_out

    return out


def scrub_ai_slop(
    text: str,
    lang: str = "auto",
    max_em_dashes: int = 2,
    is_html: Optional[bool] = None,
) -> Tuple[str, Dict[str, Any]]:
    """
    Pass 3 AI Slop Dedicated Wash Function (Standing Directive #35):
      - HTML-safe: never mutates `<script>`, `<style>`, tags, or URLs.
      - Removes pretentious contrasts (`단지/단순히/단순한 ... 아니라`, `not just ... but`, `単なる...ではなく`),
        mechanical Korean 3-part triads (`첫째... 둘째... 셋째...`), EN/KO/JA AI buzzwords,
        and excess em-dashes (`—` strictly reduced to <= `max_em_dashes`).
      - Returns `(scrubbed_text, audit_report)`.
    """
    raw = str(text or "")
    treat_as_html = bool(is_html) if is_html is not None else bool(_HTML_BLOCK_DETECT_RE.search(raw))
    plain_before = _strip_html_for_slop_check(raw, is_html=treat_as_html)
    em_before = plain_before.count("—")
    applied: List[str] = []

    if treat_as_html:
        tokens = _HTML_TOKEN_SPLIT_RE.split(raw)
        segments: List[Tuple[bool, str]] = [
            (bool(tok.startswith("<") and tok.endswith(">")), tok)
            for tok in tokens
            if tok != ""
        ]
    else:
        segments = [(False, raw)]

    # 1. Phrase-level scrub on text nodes
    segments = [
        (is_tag, seg if is_tag else _scrub_plain_slop_phrases(seg, lang, applied))
        for is_tag, seg in segments
    ]

    # 2. Cross-paragraph mechanical Korean 3-part triad check (`첫째... 둘째... 셋째...`)
    joined_plain_mid = _strip_html_for_slop_check("".join(s for _, s in segments), is_html=treat_as_html)
    if re.search(r"첫째[\s,:].{1,250}둘째[\s,:].{1,250}셋째[\s,:]", joined_plain_mid, flags=re.DOTALL):
        triad_swaps = ((r"첫째[\s,:]+", "우선 "), (r"둘째[\s,:]+", "여기에 더해 "), (r"셋째[\s,:]+", "마지막으로 "))
        new_segs: List[Tuple[bool, str]] = []
        for is_tag, seg in segments:
            if not is_tag:
                for pat, repl in triad_swaps:
                    if re.search(pat, seg):
                        seg = re.sub(pat, repl, seg)
                        applied.append("ko_mechanical_triad")
            new_segs.append((is_tag, seg))
        segments = new_segs

    # 3. Em-dash softener (strictly <= max_em_dashes)
    segments = _soften_em_dashes_in_segments(segments, lang, max_em_dashes, applied)

    scrubbed = "".join(seg for _, seg in segments)
    plain_after = _strip_html_for_slop_check(scrubbed, is_html=treat_as_html)
    ok_after, remaining = check_ai_slop_gate(scrubbed, max_em_dashes=max_em_dashes, is_html=treat_as_html)
    return scrubbed, {
        "em_dashes_before": em_before,
        "em_dashes_after": plain_after.count("—"),
        "replacements_count": len(applied),
        "replacements_applied": sorted(set(applied)),
        "passed_after_scrub": ok_after,
        "remaining_issues": remaining,
    }


def build_clean_go_link(div: str, kind: str = "yt") -> str:
    cfg = DIV_GO_LINKS[div.upper()]
    return cfg.get(kind) or cfg["yt"]


def append_ab_utm_suffix(base_utm_content: str, ab_track: str) -> str:
    """
    Shield 7 Non-Destructive A/B UTM Instrumentation:
    Preserves the base `utm_content` prefix (`TOM_S1_SELF_v1`, `KFK_S1_LOSS_v1`, etc.)
    so `ab_evolution_engine.py` parsing NEVER breaks, while cleanly appending the track
    suffix (`_slot_a_realui`, `_slot_b_flowchar`, or `_slot_b_flow_broll`).
    """
    base = str(base_utm_content or "").strip()
    ab_l = str(ab_track or "").strip().lower()
    if ab_l == "slot_b_flowchar":
        track = "slot_b_flowchar"
    elif ab_l == "slot_b_flow_broll":
        track = "slot_b_flow_broll"
    else:
        track = "slot_a_realui"
    if not base:
        return track
    for old_suf in ("_slot_a_realui", "_slot_b_flowchar", "_slot_b_flow_broll"):
        if base.endswith(old_suf):
            base = base[: -len(old_suf)]
    return f"{base}_{track}"


def build_ab_go_link(
    div: str,
    channel: str = "yt",
    ab_track: str = "slot_a_realui",
    tom_yt_fg_a_live: Optional[bool] = None,
) -> str:
    """
    Shield 7 A/B Short-Link Selector (100% live HTTP 302 verified across all 5 domains):
      - `slot_b_flowchar` / `slot_b_flow_broll`: YouTube -> `/go/yt-b`, Instagram -> `/go/ig-b`
      - `slot_a_realui`:   YouTube -> `/go/yt-a` (or TOM `yt_fg` -> `/go/yt-fg-a` once
        `homepage` deploys dedicated `/smh-fear-greed` mapping; safely `/go/yt-fg` until then!),
        Instagram -> `/go/ig`
    """
    div_u = div.upper()
    ch = str(channel or "yt").lower()
    is_b = str(ab_track or "").strip().lower() in ("slot_b_flowchar", "slot_b_flow_broll")
    cfg = DIV_GO_LINKS[div_u]
    if ch == "yt_fg":
        use_fg_a = TOM_YT_FG_A_ROUTE_LIVE if tom_yt_fg_a_live is None else bool(tom_yt_fg_a_live)
        if (not is_b) and use_fg_a and cfg.get("yt_fg_a"):
            return cfg["yt_fg_a"]
        return cfg.get("yt_fg") or cfg["yt"]
    if ch == "ig":
        return cfg["ig_b"] if is_b else cfg["ig"]
    return cfg["yt_b"] if is_b else cfg["yt_a"]


# Standing Directive #65 (2026-12-06):
# - Permanently retired fixed 1·2·3 boilerplate IG checklists across all 5 divisions (`IG_SAVE_CHECKLIST_3ITEM_BY_DIV` emptied).
# - Fail-Closed IG overlay & IG caption guards block `/go/yt`, `관련 동영상`, `Related Video`, `関連動画`, and legacy 1·2·3 copy-paste.
IG_SAVE_CHECKLIST_3ITEM_BY_DIV: Dict[str, Tuple[str, ...]] = {}

IG_FORBIDDEN_VIDEO_OVERLAY_RE = re.compile(
    r"(?:관련\s*동영상|related\s*video|関連動画|/go/yt(?:-[a-z0-9_-]+)?\b)",
    re.IGNORECASE,
)

IG_LEGACY_BOILERPLATE_123_REGEXES: Tuple[Tuple[str, str], ...] = (
    ("kfk_legacy_123_barefoot", r"기상\s*직후\s*30분\s*이내\s*맨발로\s*매달\s*같은\s*날"),
    ("kfk_legacy_123_lightsout", r"밤\s*9시\s*30분\s*전\s*소등으로\s*깊은\s*서파수면"),
    ("kfk_legacy_123_boneage", r"6개월\s*지난\s*뼈나이\s*결과는\s*경과\s*시차"),
    ("hero_legacy_123_call", r"오늘\s*밤\s*어머님[·\s]*아버님께\s*안부\s*전화\s*한\s*통\s*먼저\s*드리기"),
    ("hero_legacy_123_card", r"자식[·\s]*친구\s*카톡방에\s*보낼\s*큰글씨\s*꽃\s*안부카드\s*무료로\s*챙기기"),
    ("hero_legacy_123_radio", r"매주\s*금요일\s*저녁\s*6시\s*백운호\s*라디오\s*사연\s*방송\s*저장해\s*두기"),
    ("tom_legacy_123_sgov", r"Keep\s+24\s+months\s+of\s+bills\s+in\s+SGOV\s*/\s*T-Bills\s+so\s+you\s+never\s+sell"),
    ("kfg_legacy_123_barefoot", r"Measure\s+barefoot\s+within\s+30\s+minutes\s+of\s+waking\s+on\s+hard\s+flat\s+floor"),
    ("gba_legacy_123_nisa", r"生活費24ヶ月分の円預金・個人向け国債を株式と完全に分けて守る"),
)


def assert_ig_overlay_text_clean(text: str, context: str = "ig_overlay") -> None:
    """
    Standing Directive #65 (P0-1) Fail-Closed Guard:
    Raises `ValueError` immediately if ANY YouTube-only phrase (`관련 동영상`, `Related Video`,
    `関連動画`, `/go/yt`) ever appears inside an Instagram Reels video overlay!
    """
    s = str(text or "")
    m = IG_FORBIDDEN_VIDEO_OVERLAY_RE.search(s)
    if m:
        raise ValueError(
            f"[DIRECTIVE #65 IG OVERLAY BLOCKED] {context} contains YouTube-only token {m.group(0)!r}: {s[:120]!r}"
        )


IG_VO8_DEFAULT_HOOK_BY_DIV: Dict[str, str] = {
    "TOM": "Before Dec 31 RMD & Year-End 401(k)/IRA Rebalancing: save this SGOV cash cushion table and fill in your portfolio.",
    "KFG": "Before a $300 bone-age X-ray, save this 30s US CDC height percentile check (3 fields, ft/in).",
    "GBA": "暴落時に狼狽売りしない新NISAと個人向け国債の比率（-27.8% vs -50.9%）、25年データで保存。",
    "HERO": "광고 0초·로그인 없음 — 새벽 부엌 어머니 사연과 백운호 2분 45초 무료 완곡 라디오 먼저 저장하세요.",
    "KFK": "겨울방학 끝나기 전 우리 아이 키 흐름 한 번 확인해 두세요.",
}


def build_ig_caption_with_line1_cta(
    div: str,
    title: str,
    slide_body: str,
    either_or_q: str,
    go_ig_url: str,
    disclosure_footer: str = "",
    voice_of_8_hook: str = "",
    topic_or_slug: str = "",
) -> str:
    """
    Standing Directive #65 (P1-4) Topic-Matched Clean IG Reels Caption Standard:
      - ZERO fixed 1·2·3 boilerplate checklists (`IG_SAVE_CHECKLIST_3ITEM_BY_DIV` permanently retired!).
      - ZERO `/go/yt` or YouTube-only `관련 동영상` / `Related Video` / `関連動画` text.
      - Line 1 (<110 chars, ZERO URLs): Episode-specific title / core hook.
      - Body: 2-3 topic-matched sentences (`slide_body`) 100% aligned to this video's subject.
      - Question: 1-tap binary choice (`1번 vs 2번` / `1 or 2` / `①か②`, Directive #64).
      - Final line: Native localized `@handle` profile link (`/go/ig`) + minimal disclosure.
    """
    div_u = div.upper()
    raw_go = str(go_ig_url or "").strip()
    if topic_or_slug and div_u in ("KFK", "TOM"):
        try:
            from promo_precision_engine import resolve_topic_deep_link
            raw_go = resolve_topic_deep_link(div_u, topic_or_slug, channel="instagram")["url"]
        except Exception:
            pass
    if (not raw_go) or ("/go/yt" in raw_go.lower()):
        raw_go = build_clean_go_link(div_u, "ig")
    short_link = raw_go.replace("https://", "").replace("http://", "")

    clean_title = re.sub(r"\s*#Shorts\b", "", str(title or ""), flags=re.I).strip()
    clean_title = re.sub(r"【警告】\s*", "", clean_title).strip()
    clean_title = re.sub(r"https?://\S+|\b[a-z0-9.-]+\.(?:com|co\.kr|net|org)/\S*", "", clean_title, flags=re.I).strip()
    clean_title = re.sub(r"\s{2,}", " ", clean_title).strip(" -|·:")

    raw_hook = (str(voice_of_8_hook or "").strip() or clean_title or IG_VO8_DEFAULT_HOOK_BY_DIV.get(div_u, ""))
    raw_hook = re.sub(r"【警告】\s*", "", raw_hook).strip()
    raw_hook = re.sub(r"https?://\S+|\b[a-z0-9.-]+\.(?:com|co\.kr|net|org)(?:/\S*)?", "", raw_hook, flags=re.I).strip()
    raw_hook = re.sub(r"^(?:tap\s+@\S+|프로필\s*링크|プロフィールの?リンク)[^:\n→-]*[→:\-]\s*", "", raw_hook, flags=re.I).strip()
    if not raw_hook:
        raw_hook = IG_VO8_DEFAULT_HOOK_BY_DIV.get(div_u, IG_VO8_DEFAULT_HOOK_BY_DIV["TOM"])
    if len(raw_hook) >= 108:
        line1 = raw_hook[:105].rstrip(" ,.;:-·") + "…"
    else:
        line1 = raw_hook

    if div_u == "KFK":
        # 2026-12-20 [PROMO-ALL-CHANNELS-CRAFT-01]: Human voice + topic deep link (/go/ig-sleep..bone),
        # zero URLs on Line 1, zero '1:1 / 1대1', zero '·', short disclaimer strictly on final line.
        line1 = KFK_IG_LINE1_CTA
        final_cta = (
            f"@kids_fit1 프로필 링크에 방금 적은 기준을 그대로 정리해 뒀어요. "
            f"필요하실 때 우리 아이 나이랑 키만 넣어 편하게 확인해 보세요 ({short_link})\n"
            f"(질병관리청 2017 기준 참고용, 비의료)"
        )
    elif div_u == "HERO":
        final_cta = f"@paradise_hero1 프로필 링크 → 광고 0초·백운호 2분 45초 무료 완곡 & 큰글씨 꽃카드 ({short_link})"
    elif div_u == "GBA":
        final_cta = f"@getbreakai プロフィールリンク → 25年データ(-27.8% vs -50.9%)で新NISA×国債比率を30秒無料確認＋2p見本PDF（{short_link}）"
    elif div_u == "TOM":
        final_cta = (
            f"I put this exact math on one page via @truthofmarket profile link so you can test your own balance and monthly draw in a minute ({short_link})\n"
            f"(educational study only, not financial advice)"
        )
    else:  # KFG
        final_cta = f"@kisfitglobal profile link → Show my child's US CDC percentile (Free · 30s, ft/in, no email) + 2p PDF ({short_link})"

    parts: List[str] = [line1]
    if div_u == "KFK" and clean_title and clean_title not in line1:
        parts.append(clean_title)
    body_s = str(slide_body or "").strip()
    # Standing Directive #65 + #68: Strip YouTube-only phrases, 【警告】, raw /go/yt, and convert "link below" to native IG profile link
    if body_s:
        body_s = re.sub(r"【警告】\s*", "", body_s).strip()
        body_s = re.sub(r"https?://[^\s]+/go/yt[^\s]*", "", body_s, flags=re.I).strip()
        body_s = re.sub(r"(?:아래\s*)?(?:관련\s*동영상|Related\s*Video|関連動画)[^\n.]*[.]?", "", body_s, flags=re.I).strip()
        if div_u == "KFK":
            body_s = re.sub(r"아래\s*링크(?:에서|로)?", "@kids_fit1 프로필 링크에서", body_s)
        elif div_u == "HERO":
            body_s = re.sub(r"아래\s*링크(?:에서|로)?", "@paradise_hero1 프로필 링크에서", body_s)
        elif div_u == "GBA":
            body_s = re.sub(r"下のリンク(?:から|で)?", "@getbreakai プロフィールリンクから", body_s)
        elif div_u == "TOM":
            body_s = re.sub(r"\b(?:at|in)\s+the\s+link\s+below\b|\bthe\s+link\s+below\b|\blink\s+below\b", "via @truthofmarket profile link", body_s, flags=re.I)
        else:  # KFG
            body_s = re.sub(r"\b(?:at|in)\s+the\s+link\s+below\b|\bthe\s+link\s+below\b|\blink\s+below\b", "via @kisfitglobal profile link", body_s, flags=re.I)
        body_s = re.sub(r"\s{2,}", " ", body_s).strip()
    if body_s:
        parts.append(body_s)

    q_s = str(either_or_q or "").strip() or pick_rotating_comment_question(div_u, 0)
    if q_s:
        parts.append(q_s)

    parts.append(f"{final_cta}{disclosure_footer}")
    return "\n\n".join(parts)


_TOPIC_MATCH_STOPWORDS = frozenset({
    # English generic words
    "this", "that", "with", "from", "your", "have", "what", "when", "where", "which", "about",
    "they", "them", "their", "there", "these", "those", "into", "over", "under", "after", "before",
    "just", "more", "most", "very", "than", "then", "also", "only", "even", "much", "many", "some",
    "free", "check", "link", "profile", "guide", "video", "shorts", "reply", "comment", "below",
    "truthofmarket", "kisfitglobal", "getbreakai", "kidsfit", "paradise", "hero", "data", "public",
    "reference", "sample", "click", "open", "start", "here", "today", "every", "never", "always",
    # Korean generic words
    "무료", "확인", "프로필", "링크", "아래", "바로", "질문", "소아과", "광고", "비밀번호", "없이",
    "질병관리청", "기준", "예상키", "성장", "아이", "우리", "지금", "오늘", "하루", "있는", "하는",
    "에서", "으로", "입니다", "합니다", "보세요", "남겨주세요", "어느", "쪽이", "가장", "먼저", "받기",
    "1번", "2번", "백운호", "사랑방", "라디오", "꽃카드", "어머님",
    "리듬", "습관", "이유", "시간", "방법", "변화", "초등학생", "초등", "함께", "계속", "반복",
    # Japanese generic words
    "無料", "確認", "プロフィール", "リンク", "以下", "データ", "公開", "参考", "見本", "投資",
    "新NISA", "50代", "60代", "老後", "理由", "方法", "仕組み", "注意",
})


def _extract_topic_signature_tokens(text: str) -> set[str]:
    raw = str(text or "")
    # Drop URLs, @handles, hashtags, and standalone disclaimer/CTA lines
    cleaned = re.sub(r"https?://\S+|\b[a-z0-9.-]+/go/[a-z0-9_-]+|@[a-z0-9_]+|#\S+", " ", raw, flags=re.I)
    tokens: set[str] = set()
    # Numbers with units (strongest topic anchors: 10%, 2시간, 3cm, 20도, 360万円, 9:30, 1800万円)
    for m in re.findall(r"\d+(?:[.,:]\d+)?\s*(?:%|cm|mm|in|ft|kg|시간|분|개월|년|살|도|만\s*원|万円|ヶ月|年|歳|時|k|m)?", cleaned, flags=re.I):
        t = re.sub(r"\s+", "", m.lower())
        if len(t) >= 2 and t not in ("1번", "2번", "2p", "30s", "60s", "1분", "30秒", "60秒", "16:9", "9:16"):
            tokens.add(t)
    # Korean 2+ Hangul sequences (emit clean particle-stripped stem ONLY so stopword+particle never leaks!)
    for m in re.findall(r"[가-힣]{2,}", cleaned):
        stem = re.sub(r"(?:에서|으로|까지|부터|보다|처럼|하는|되는|하면|되면|이나|에는|에도|은|는|이|가|을|를|에|로|도|만|의|와|과)$", "", m)
        tok = stem if len(stem) >= 2 else m
        if len(tok) >= 2 and tok not in _TOPIC_MATCH_STOPWORDS:
            tokens.add(tok)
    # Japanese 2+ Kanji / Katakana runs
    for m in re.findall(r"[\u4E00-\u9FFF\u30A0-\u30FF]{2,}", cleaned):
        if m not in _TOPIC_MATCH_STOPWORDS:
            tokens.add(m)
    # English 4+ letter words
    for m in re.findall(r"[a-zA-Z]{4,}", cleaned):
        w = m.lower()
        if w not in _TOPIC_MATCH_STOPWORDS:
            tokens.add(w)
    return tokens


def assert_caption_matches_video_script(
    div: str,
    spoken_script: str,
    ig_caption: str,
    title: str = "",
) -> Tuple[bool, List[str]]:
    """
    Standing Directive #68 Fail-Closed Caption-vs-Video-Script Consistency Gate:
    Verifies the Instagram caption shares core topic keywords with the actual spoken
    script synthesized into the MP4 (blocks mismatches like protein drama video paired
    with weekend-sleep-in caption!).
    """
    div_u = str(div or "").upper().strip()
    sc = str(spoken_script or "").strip()
    cap = str(ig_caption or "").strip()
    if not sc or not cap:
        return False, ["caption_script_empty_input"]

    # Exclude final CTA/signature paragraphs from caption when comparing topic body
    cap_paras = [p.strip() for p in re.split(r"\n\s*\n", cap) if p.strip()]
    cap_topic_parts = [
        p for p in cap_paras
        if not re.match(r"^(?:@\w+\s+(?:프로필|プロフィール|profile)|\[.+Ep\.\d+\]|※)", p, flags=re.I)
    ]
    cap_topic_text = "\n".join(cap_topic_parts[:2]) if cap_topic_parts else cap_paras[0]

    sc_toks = _extract_topic_signature_tokens(sc)
    cap_toks = _extract_topic_signature_tokens(cap_topic_text)
    if not sc_toks or not cap_toks:
        return True, []

    # Exact token overlap OR 2-char Korean/Japanese root containment overlap
    direct_overlap = sc_toks.intersection(cap_toks)
    fuzzy_overlap: set[str] = set(direct_overlap)
    if not fuzzy_overlap:
        for st in sc_toks:
            if len(st) < 2:
                continue
            for ct in cap_toks:
                if len(ct) < 2:
                    continue
                if (len(st) >= 3 and st in ct) or (len(ct) >= 3 and ct in st):
                    fuzzy_overlap.add(st if len(st) <= len(ct) else ct)

    if len(fuzzy_overlap) >= 1:
        return True, []

    return False, [
        f"caption_script_topic_mismatch({div_u}:script_tokens={sorted(sc_toks)[:5]},caption_tokens={sorted(cap_toks)[:5]})"
    ]


def check_promo_hard_gate(
    div: str,
    text: str,
    surface: str = "youtube_desc",
    srt_text: str = "",
    max_em_dashes: int = 2,
) -> Tuple[bool, List[str]]:
    """
    Fail-Closed Hard Gate (`AI 티 0%` & `자동화 티 0%`).
    surface:
      - 'youtube_title' | 'youtube_desc' | 'youtube_comment' | 'ig_caption' -> blocks bot tags & long UTMs + emoji spam
      - 'seo_article' | 'pseo_page' | 'newsletter' -> allows internal site href UTMs, enforces AI Slop gate + banned terms
      - 'srt' -> additionally blocks URLs and emojis so CC tracks never show links or icons
    """
    div_u = div.upper()
    errors: List[str] = []
    t_s = (text or "").strip()
    s_s = (srt_text or "").strip()
    combined = t_s if (t_s and t_s == s_s) else f"{t_s}\n{s_s}".strip()

    if not combined:
        return False, ["empty_content"]

    # 1. AI Clichés & AI Slop Structural Gate (em-dash <= 2, contrast clichés, mechanical triad, EN buzzwords)
    slop_ok, slop_errs = check_ai_slop_gate(combined, max_em_dashes=max_em_dashes)
    if not slop_ok:
        for e in slop_errs:
            if e not in errors:
                errors.append(e)

    # 1b. P1-1 Textbook-Definition Opening Ban on titles, hooks, and spoken scripts
    if surface in ("youtube_title", "youtube_script", "youtube_hook", "short_script"):
        tb_ok, tb_errs = check_textbook_opening_gate(t_s)
        if not tb_ok:
            for e in tb_errs:
                if e not in errors:
                    errors.append(e)

    # 2. Global + Division Banned Terms
    for code, pat in GLOBAL_BANNED_REGEXES:
        if re.search(pat, combined, flags=re.I):
            errors.append(f"global_banned:{code}")

    for code, pat in DIV_BANNED_REGEXES.get(div_u, ()):
        if re.search(pat, combined, flags=re.I):
            errors.append(f"div_{div_u}_banned:{code}")

    # 3. Cross-division domain leaks
    for fd in DIV_FORBIDDEN_DOMAINS.get(div_u, ()):
        if fd.lower() in combined.lower():
            errors.append(f"wrong_div_domain:{fd}")

    # 4. Zero-Hangul on EN/JA divisions
    if div_u in ("TOM", "KFG", "GBA") and re.search(r"[\uac00-\ud7a3]", combined):
        errors.append(f"hangul_leak_in_{div_u}")

    # 5. Bot-tag & Long-UTM ban on public social surfaces + #70 Paid Price Pre-Exposure + KFK vague brand search
    if surface in ("youtube_title", "youtube_desc", "youtube_comment", "ig_caption", "srt"):
        for code, pat in BOT_TAG_LEAK_REGEXES:
            if re.search(pat, combined):
                errors.append(f"automation_tell:{code}")
    if surface in (
        "youtube_title",
        "youtube_desc",
        "youtube_comment",
        "ig_caption",
        "srt",
        "youtube_script",
        "short_script",
        "bsky",
        "pinterest",
        "cover",
    ):
        if SNS_PAID_PRICE_PREEXPOSURE_RE.search(combined):
            errors.append("directive70_sns_paid_price_preexposure_forbidden")
        if div_u == "KFK" and KFK_VAGUE_BRAND_SEARCH_RE.search(combined):
            errors.append("kfk_vague_naver_brand_search_forbidden")

    # 6. Emoji spam check (max 2 emojis per paragraph)
    if surface in ("youtube_desc", "youtube_comment", "ig_caption", "seo_article", "pseo_page"):
        for idx, para in enumerate((text or "").split("\n")):
            if len(_EMOJI_RE.findall(para)) > 2:
                errors.append(f"emoji_spam_line_{idx + 1}")
                break

    # 6b. Standing Directive #65 (P1-4) + #68: IG Caption hard locks
    #     (ZERO /go/yt, ZERO YouTube Related Video, ZERO "link below", ZERO 【警告】, ZERO legacy 1·2·3, <=1 /go/ig*)
    if surface == "ig_caption":
        if re.search(r"/go/yt(?:-[a-z0-9_-]+)?\b", combined, flags=re.I):
            errors.append("ig_caption_contains_yt_link")
        if re.search(r"(?:관련\s*동영상|related\s*video|関連動画)", combined, flags=re.I):
            errors.append("ig_caption_contains_yt_related_video")
        if re.search(r"아래\s*링크", combined):
            errors.append("ig_caption_contains_youtube_below_link_ko")
        if re.search(r"下のリンク", combined):
            errors.append("ig_caption_contains_youtube_below_link_ja")
        if re.search(r"\b(?:at|in)\s+the\s+link\s+below\b|\blink\s+below\b", combined, flags=re.I):
            errors.append("ig_caption_contains_youtube_below_link_en")
        if "【警告】" in combined:
            errors.append("ig_caption_contains_banned_warning_prefix")
        if len(re.findall(r"/go/ig[a-z0-9_-]*", combined, flags=re.I)) > 1:
            errors.append("ig_caption_duplicate_go_ig_url")
        for bp_code, bp_pat in IG_LEGACY_BOILERPLATE_123_REGEXES:
            if re.search(bp_pat, combined, flags=re.I):
                errors.append(f"ig_caption_legacy_boilerplate_123:{bp_code}")

    # 7. Strict SRT quality gate (no URLs, no emails, no emojis, must contain -->)
    if srt_text or surface == "srt":
        s = (srt_text or text).strip()
        if "-->" not in s or len(s) < 25:
            errors.append("srt_missing_or_malformed")
        if re.search(r"https?://|www\.|@[a-z0-9_]+\.[a-z]{2,}", s, flags=re.I):
            errors.append("srt_contains_url_or_email")
        if _EMOJI_RE.search(s):
            errors.append("srt_contains_emoji")

    # 7b. HERO legacy schedule/lounge guard (2026-12-12 Chairman Mandate)
    if div_u == "HERO" and surface in ("youtube_desc", "youtube_comment", "ig_caption", "ig_carousel", "srt"):
        for legacy_tok in (
            "6시 15분",
            "18시 15분",
            "18:15",
            "김쌤의 사랑방",
            "김쌤 & 가수 백운호의 오늘의 사랑방",
            "김쌤 & 가수 백운호",
            "오늘의 사랑방",
        ):
            if legacy_tok in combined:
                errors.append(f"hero_legacy_copy_forbidden:{legacy_tok}")

    return len(errors) == 0, errors


def validate_hero_commerce_promo_copy(
    text: str,
    hook_key: Optional[str] = None,
) -> Tuple[bool, List[str]]:
    """
    Standing Directive #74 Fail-Closed Validator for Div 4 (HERO) 12/13+ Creator Shop & Affiliate Copy:
      1. Passes `check_promo_hard_gate("HERO", ...)` (blocks MFDS medical claims, Fair Labeling/Advertising
         absolute claims & false urgency, real singers, overseas PG, and AI slop).
      2. Contains one of the 3 Chairman-approved safe commerce hooks (`HERO_COMMERCE_SAFE_HOOKS_3`).
      3. Includes the mandatory 1-line FTC sponsorship/commission disclosure (`HERO_FTC_DISCLOSURE_RE`).
    """
    s = str(text or "").strip()
    errs: List[str] = []
    if not s:
        return False, ["empty_hero_commerce_copy"]

    for code, pat in HERO_MFDS_AD_FORBIDDEN_PATTERNS:
        if re.search(pat, s, flags=re.I):
            errs.append(f"hero_mfds_ad_blocked:{code}")

    ok_hg, hg_errs = check_promo_hard_gate("HERO", s, surface="youtube_desc")
    if not ok_hg:
        for e in hg_errs:
            if e not in errs:
                errs.append(e)

    if hook_key is not None:
        expected_hook = HERO_COMMERCE_SAFE_HOOKS_3.get(str(hook_key).strip())
        if not expected_hook:
            errs.append(f"hero_commerce_unknown_hook_key:{hook_key}")
        elif expected_hook not in s:
            errs.append("hero_commerce_unapproved_hook_forbidden")
    else:
        if not any(h in s for h in HERO_COMMERCE_SAFE_HOOKS_3.values()):
            errs.append("hero_commerce_unapproved_hook_forbidden")

    if not HERO_FTC_DISCLOSURE_RE.search(s):
        errs.append("hero_commerce_missing_ftc_disclosure")

    return len(errs) == 0, errs


def build_hero_safe_commerce_post(
    hook_key: str,
    body: str = "",
    shop_url: str = "https://cshop.naver.com/paradiseshop",
) -> str:
    """Composes and Fail-Closed validates a compliant HERO Creator Shop / affiliate promo post."""
    key = str(hook_key or "").strip()
    if key not in HERO_COMMERCE_SAFE_HOOKS_3:
        raise ValueError(f"Unapproved HERO commerce hook_key={key!r}; allowed={list(HERO_COMMERCE_SAFE_HOOKS_3)}")
    hook = HERO_COMMERCE_SAFE_HOOKS_3[key]
    parts = [hook]
    if str(body or "").strip():
        parts.append(str(body).strip())
    if str(shop_url or "").strip():
        parts.append(f"안심 준비물관 구경하기: {str(shop_url).strip()}")
    parts.append(HERO_FTC_DISCLOSURE_LINE)
    post = "\n\n".join(parts)
    ok, errs = validate_hero_commerce_promo_copy(post, hook_key=key)
    if not ok:
        raise ValueError(f"HERO commerce post blocked by Directive #74 Hard Gate: {errs}")
    return post


def strip_unsupported_yt_api_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Guarantees no YouTube Data API v3 unsupported fields (`containsSyntheticMedia`, `relatedVideo`) are sent."""
    clean = dict(payload)
    for k in YT_UNSUPPORTED_API_FIELDS:
        clean.pop(k, None)
    if isinstance(clean.get("status"), dict):
        st = dict(clean["status"])
        for k in YT_UNSUPPORTED_API_FIELDS:
            st.pop(k, None)
        clean["status"] = st
    return clean


# 4. Golden-Time Target Windows (KST hour, minute) for `status.publishAt`
# Random jitter: ±17 to ±43 minutes (zero GHA `sleep`!)
DIV_GOLDEN_WINDOWS_KST: Dict[str, List[Tuple[int, int]]] = {
    "TOM": [(10, 0), (22, 30)],   # US ET evening 8 PM / morning 8:30 AM
    "KFG": [(10, 30), (22, 0)],   # US parents evening / morning
    "GBA": [(8, 15), (19, 30)],   # Japan morning / evening commute & relax
    "HERO": [(8, 0), (18, 30)],   # Korea senior morning tea / 6:30 PM radio
    "KFK": [(9, 30), (21, 0)],    # Korea parents morning / kids bedtime
}


def compute_yt_publish_at_iso(
    div: str,
    now_utc: Optional[dt.datetime] = None,
    seed_key: str = "",
) -> str:
    """
    Computes an RFC3339 UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`) for YouTube API v3
    `status.publishAt` at the division's next golden-time window with ±17~43 min
    natural random jitter (strictly >= now + 20 minutes). ZERO `sleep` required!
    """
    now_u = now_utc or dt.datetime.now(UTC)
    now_kst = now_u.astimezone(KST)
    min_future_kst = now_kst + dt.timedelta(minutes=20)

    rng = random.Random(
        int(hashlib.sha256(f"{div}:{seed_key}:{now_kst.strftime('%Y-%m-%d-%H')}".encode()).hexdigest()[:12], 16)
    ) if seed_key else random.SystemRandom()

    sign = rng.choice((-1, 1))
    jitter_min = sign * rng.randint(17, 43)
    jitter_sec = rng.randint(4, 54)

    windows = DIV_GOLDEN_WINDOWS_KST.get(div.upper(), [(9, 0), (20, 0)])
    candidates: List[dt.datetime] = []
    for day_off in (0, 1):
        d = (now_kst + dt.timedelta(days=day_off)).date()
        for hh, mm in windows:
            base = dt.datetime(d.year, d.month, d.day, hh, mm, 0, tzinfo=KST)
            cand = base + dt.timedelta(minutes=jitter_min, seconds=jitter_sec)
            if cand >= min_future_kst:
                candidates.append(cand)

    chosen_kst = min(candidates) if candidates else (now_kst + dt.timedelta(minutes=rng.randint(22, 43), seconds=jitter_sec))
    return chosen_kst.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# 5. 20-Pattern Rotating Conversational Comment Questions (5 divs x 20 = 100)
COMMENT_QUESTION_BANK_20: Dict[str, List[str]] = {
    "TOM": [
        "Retirement cash buffer outside stocks: 1) 12 months or 2) 24 months? Reply 1 or 2.",
        "Social Security timing (62 vs 67 vs 70): 1) claim at 62 or 2) wait to 67-70? Reply 1 or 2.",
        "In a -20% drop with withdrawals: 1) hold 24-month T-bills or 2) sell stocks? Reply 1 or 2.",
        "How often do you check 401(k): 1) every week or 2) twice a year? Reply 1 or 2.",
        "Rebalance rule: 1) fixed calendar dates or 2) when weights drift? Reply 1 or 2.",
        "After 55, what feels harder: 1) saving more or 2) protecting gains? Reply 1 or 2.",
        "When headlines turn loud: 1) mute market TV or 2) check raw data? Reply 1 or 2.",
        "Your living-cash buffer: 1) under 12 months or 2) 24+ months? Reply 1 or 2.",
        "Target-date funds: 1) keep one fund or 2) split 3 clear sleeves? Reply 1 or 2.",
        "After 2022 bonds, you prefer: 1) 60/40 bonds or 2) T-bill cushion? Reply 1 or 2.",
        "Your brokerage sweep pays: 1) under 1% cash or 2) short-term T-bills (SGOV)? Reply 1 or 2.",
        "Your crash rule: 1) written on 1 page or 2) decided in the moment? Reply 1 or 2.",
        "Living cash vs growth: 1) separate buckets or 2) mixed in one account? Reply 1 or 2.",
        "Before age-60 withdrawals: 1) stress-tested 2008 or 2) not yet? Reply 1 or 2.",
        "Total holdings in IRA/401(k): 1) under 5 ETFs or 2) 10+ tickers? Reply 1 or 2.",
        "IRA tax location: 1) growth in Roth or 2) same mix in all accounts? Reply 1 or 2.",
        "When chip stocks swing 25%: 1) check 25-yr data or 2) watch daily? Reply 1 or 2.",
        "24-month household bills: 1) tracked on 1 sheet or 2) rough guess? Reply 1 or 2.",
        "First RMD plan: 1) tap cash sleeve first or 2) sell stock shares? Reply 1 or 2.",
        "For retirement sleep: 1) higher peak gain or 2) shallower drawdown? Reply 1 or 2.",
    ],
    "KFG": [
        "Parent height avg has ±3.3 in error: 1) use formula or 2) US CDC curve? Reply 1 or 2.",
        "Checking height today: 1) (Dad+Mom ± 5\")/2 guess or 2) US CDC percentile? Reply 1 or 2.",
        "Where do you log height: 1) doorframe wall or 2) phone notes? Reply 1 or 2.",
        "Two siblings, same parents: 1) similar CDC curve or 2) over 3 in apart? Reply 1 or 2.",
        "How often do you measure height: 1) monthly or 2) once a year? Reply 1 or 2.",
        "Morning check: 1) closed-mouth sleep or 2) dry lips/mouth open? Reply 1 or 2.",
        "Trickier weekday dinner: 1) steady protein or 2) skipping late sweets? Reply 1 or 2.",
        "When do you measure barefoot height: 1) morning or 2) evening? Reply 1 or 2.",
        "Last pediatric visit: 1) full curve walk-through or 2) rushed 5 mins? Reply 1 or 2.",
        "Before guessing final height: 1) parent avg only or 2) US CDC yearly pace? Reply 1 or 2.",
        "Before a $300 bone-age X-ray: 1) check home pace or 2) book now? Reply 1 or 2.",
        "After-school routine: 1) outdoor jump play or 2) mostly homework? Reply 1 or 2.",
        "Which metric matters more: 1) percentile rank or 2) inches per year? Reply 1 or 2.",
        "Before annual checkups: 1) bring a height log or 2) rely on memory? Reply 1 or 2.",
        "First growth clue this year: 1) shoe-size jump or 2) shorter pants? Reply 1 or 2.",
        "Siblings at home: 1) similar growth pace or 2) very different curves? Reply 1 or 2.",
        "Height search annoyance: 1) gummy ads or 2) confusing growth charts? Reply 1 or 2.",
        "Tracking pace you prefer: 1) calm monthly log or 2) weekly checks? Reply 1 or 2.",
        "Fast 20-min protein dinner: 1) eggs & chicken or 2) dairy & beans? Reply 1 or 2.",
        "Wrist bone-age X-ray: 1) checked once already or 2) never done yet? Reply 1 or 2.",
    ],
    "GBA": [
        "新NISA 2,000万円の暴落対策、どちら派ですか？ ①株100% ②24ヶ月安全資金（①か②で教えてください）",
        "老後の取り崩し順序、決めていますか？ ①国債24ヶ月・特定・新NISA順 ②まだ未定（①か②で教えてください）",
        "50代からの新NISAの積み方、どちら派ですか？ ①一括投資 ②毎月コツコツ（①か②で教えてください）",
        "老後資金の点検頻度はどちらに近いですか？ ①月に一度 ②年に二回（①か②で教えてください）",
        "老後設計でより気がかりなのは？ ①暴落時の揺れ幅 ②物価上昇（①か②で教えてください）",
        "証券口座の注文方法はどちら派ですか？ ①成行注文 ②指値注文（①か②で教えてください）",
        "定年後の取り崩し、どちらが合いそうですか？ ①定額取り崩し ②定率取り崩し（①か②で教えてください）",
        "保有銘柄の数はどちらに近いですか？ ①少数に絞る ②幅広く持つ（①か②で教えてください）",
        "向こう2年分の生活費の置き場所は？ ①普通預金 ②個人向け国債（①か②で教えてください）",
        "投資ルールの管理はどうしていますか？ ①頭の中だけ ②紙1枚に明記（①か②で教えてください）",
        "成長投資枠1,200万円の上限ルール、口座開設前に？ ①知っていた ②後で知った（①か②で教えてください）",
        "株安と円高が同時に来た想定、事前に？ ①試算済み ②まだ未確認（①か②で教えてください）",
        "定期預金と個人向け国債（変動10年）の比較は？ ①確認済み ②これから比較（①か②で教えてください）",
        "米国ETF配当の10%米国課税、計画に？ ①織り込み済み ②見落としていた（①か②で教えてください）",
        "2022年の株と債券の同時下落で債券観は？ ①変わった ②変わらない（①か②で教えてください）",
        "ご家族と老後資金の取り崩し順序は？ ①話したことがある ②まだ話していない（①か②で教えてください）",
        "朝の市場ニュースの向き合い方は？ ①毎日チェック ②週1回だけ確認（①か②で教えてください）",
        "半導体セクターが大きく動いた日は？ ①25年データ確認 ②そのまま静観（①か②で教えてください）",
        "まとまった退職金を動かす前に25年下落幅を？ ①確認してから ②これから確認（①か②で教えてください）",
        "50代・60代の守りで優先したいのは？ ①最大リターン ②下落時の安心感（①か②で教えてください）",
    ],
    "HERO": [
        "오늘 마음에 남은 백운호 노래는? 1번 어머니의 봄날 vs 2번 백운호 연가 (숫자만 남겨주세요)",
        "어머님이 가장 그리운 계절은? 1번 따뜻한 봄날 vs 2번 선선한 가을녘 (숫자만 남겨주세요)",
        "아침 가족 단톡방 인사로 더 반가운 쪽은? 1번 짧은 글자 vs 2번 꽃그림 안부카드 (숫자만 남겨주세요)",
        "산책길에 더 자주 틀어두시는 노래는? 1번 잔잔한 연가 vs 2번 힘찬 응원곡 (숫자만 남겨주세요)",
        "저녁 설거지 끝내고 먼저 생각나는 건? 1번 따뜻한 차 vs 2번 구수한 트로트 (숫자만 남겨주세요)",
        "비 오는 저녁에 더 끌리는 시간은? 1번 잔잔한 라디오 사연 vs 2번 정통 트로트 (숫자만 남겨주세요)",
        "주말 아침에 일어나시면 먼저 찾으시는 건? 1번 따뜻한 보리차 vs 2번 향긋한 커피 (숫자만 남겨주세요)",
        "백운호 다음 신곡으로 듣고 싶은 주제는? 1번 고향 그리움 vs 2번 부부의 정 (숫자만 남겨주세요)",
        "라디오 듣기 가장 편한 시간대는? 1번 저녁 6시 vs 2번 밤 9시 잠들기 전 (숫자만 남겨주세요)",
        "동네 산책은 주로 언제 다녀오세요? 1번 상쾌한 아침 vs 2번 노을 지는 저녁 (숫자만 남겨주세요)",
        "가슴 뭉클한 사연을 들으시면 먼저 나오는 건? 1번 잔잔한 눈물 vs 2번 따뜻한 미소 (숫자만 남겨주세요)",
        "큰글씨 가사 보실 때 더 편한 화면은? 1번 큼직한 한 줄 vs 2번 두 줄 가사 (숫자만 남겨주세요)",
        "환절기 목 관리로 즐겨 드시는 차는? 1번 따뜻한 도라지차 vs 2번 알싸한 생강차 (숫자만 남겨주세요)",
        "명절 뒤 자식들 배웅하고 생각나는 노래는? 1번 고향역 첫차 vs 2번 어머니의 봄날 (숫자만 남겨주세요)",
        "주말 오후에 더 반가운 연락은? 1번 자식 전화 한 통 vs 2번 옛 친구 안부 문자 (숫자만 남겨주세요)",
        "15분 금요일 사연 라디오, 더 좋은 구성은? 1번 사연 듬뿍 vs 2번 노래 듬뿍 (숫자만 남겨주세요)",
        "마음이 허전한 밤에 먼저 찾으시는 건? 1번 옛 사진첩 vs 2번 잔잔한 라디오 (숫자만 남겨주세요)",
        "어머님 손맛 중 가장 그리운 반찬은? 1번 구수한 된장찌개 vs 2번 김장 김치 (숫자만 남겨주세요)",
        "오늘 하루 고생한 나에게 건네고 싶은 건? 1번 푹 쉬어 한마디 vs 2번 참 잘했어 칭찬 (숫자만 남겨주세요)",
        "가족 단톡방에 먼저 나누고 싶은 선물은? 1번 오늘 백운호 노래 vs 2번 아침 꽃 안부카드 (숫자만 남겨주세요)",
    ],
    "KFK": [
        "우리 아이 키 백분위: 1번 50백분위 이상 vs 2번 뼈나이 ±2년 먼저 확인 (1번/2번으로 남겨주세요)",
        "부모 키 공식(±8.5cm 오차): 1번 유전 공식만 참고 vs 2번 개월 수 백분위 확인 (1번/2번으로 남겨주세요)",
        "집에서 더 챙기기 어려운 습관은? 1번 일찍 재우기 vs 2번 저녁 단백질 반찬 (1번/2번으로 남겨주세요)",
        "아이 키는 주로 어떻게 확인하세요? 1번 매달 집에서 기록 vs 2번 영유아나 학교 검진만 (1번/2번으로 남겨주세요)",
        "아이 잘 때 호흡 모습은? 1번 입 닫고 편안히 vs 2번 입 벌림이나 코골이 있음 (1번/2번으로 남겨주세요)",
        "소아과 뼈나이 검사 경험은? 1번 받아본 적 있음 vs 2번 아직 받아본 적 없음 (1번/2번으로 남겨주세요)",
        "주말 취침 시간이 평일보다? 1번 30분 이내 비슷 vs 2번 1시간 이상 늦어짐 (1번/2번으로 남겨주세요)",
        "최근 1년 아이 키 자란 폭은? 1번 5cm 이상 기록 vs 2번 아직 안 재봄 (1번/2번으로 남겨주세요)",
        "잠들기 전 스마트폰이나 영상 끄는 시간은? 1번 1시간 전 끔 vs 2번 잠들기 직전까지 (1번/2번으로 남겨주세요)",
        "집에서 아이 키를 주로 재는 시간은? 1번 아침 기상 직후 vs 2번 저녁 씻기 전 (1번/2번으로 남겨주세요)",
        "성장클리닉 15~25만 원 검사 전 먼저 하고 싶은 건? 1번 집에서 속도 체크 vs 2번 바로 예약 (1번/2번으로 남겨주세요)",
        "우리 아이 저녁 단백질로 더 잘 먹는 건? 1번 계란이나 고기 vs 2번 두부나 생선 (1번/2번으로 남겨주세요)",
        "밤 9시 넘어 거실 조명은? 1번 은은하게 낮춤 vs 2번 환한 형광등 유지 (1번/2번으로 남겨주세요)",
        "방과 후 아이 바깥 신체 활동은? 1번 30분 이상 뛰어놀기 vs 2번 학원이나 실내 위주 (1번/2번으로 남겨주세요)",
        "형제나 자매 성장 속도를 보면? 1번 비슷하게 자람 vs 2번 둘 차이가 크게 남 (1번/2번으로 남겨주세요)",
        "아이 키 검색할 때 더 피곤한 쪽은? 1번 영양제 광고글 vs 2번 어려운 성장표 해석 (1번/2번으로 남겨주세요)",
        "올해 아이 성장 신호로 먼저 느낀 건? 1번 신발 사이즈 급증 vs 2번 바지 기장 짧아짐 (1번/2번으로 남겨주세요)",
        "매달 1일 아침 맨발 키 기록, 어떻게 생각하세요? 1번 이번 달 시작 vs 2번 가끔만 확인 (1번/2번으로 남겨주세요)",
        "우유를 잘 마시는데도 키 속도가? 1번 꾸준히 자라는 편 vs 2번 정체된 느낌 (1번/2번으로 남겨주세요)",
        "소아과 검진 가기 전 준비물은? 1번 성장 기록 메모 지참 vs 2번 기억으로만 상담 (1번/2번으로 남겨주세요)",
    ],
}


def is_valid_1vs2_question(div: str, text: str) -> Tuple[bool, List[str]]:
    """
    Standing Directive #64 Hard Validator:
    Ensures every comment question prompt uses 1-tap binary numbered-choice format
    (`1) ... or 2) ...? Reply 1 or 2.` / `①... ②...（①か②で教えてください）` /
     `1번 ... vs 2번 ... (숫자만/1번/2번)`), with zero exclamation spam and full Hard Gate pass.
    """
    div_u = str(div or "").upper().strip()
    s = str(text or "").strip()
    errs: List[str] = []
    if not s:
        return False, ["empty_question"]
    if "!" in s or "！" in s:
        errs.append("exclamation_mark_forbidden")
    if div_u in ("TOM", "KFG"):
        if "1)" not in s or "2)" not in s:
            errs.append("missing_en_1_2_options")
        if not re.search(r"1\s+or\s+2", s, re.IGNORECASE):
            errs.append("missing_en_reply_1_or_2")
        if len(s) > 105:
            errs.append(f"en_question_too_long:{len(s)}")
    elif div_u == "GBA":
        if "①" not in s or "②" not in s:
            errs.append("missing_ja_circled_1_2_options")
        if "①か②" not in s:
            errs.append("missing_ja_1_or_2_cta")
        if "最適" in s:
            errs.append("forbidden_gba_saiteki")
        if len(s) > 75:
            errs.append(f"ja_question_too_long:{len(s)}")
    elif div_u in ("HERO", "KFK"):
        if "1번" not in s or "2번" not in s or "vs" not in s.lower():
            errs.append("missing_ko_1vs2_options")
        if not ("숫자만" in s or "1번/2번" in s):
            errs.append("missing_ko_reply_cta")
        if len(s) > 85:
            errs.append(f"ko_question_too_long:{len(s)}")
    else:
        errs.append(f"unknown_div:{div_u}")

    ok_hg, hg_errs = check_promo_hard_gate(div_u, s, surface="youtube_comment")
    if not ok_hg:
        errs.extend(hg_errs)
    return len(errs) == 0, errs


# ---------------------------------------------------------------------------
# Standing Directive #64: Shared SSOT S / A / C Rule-Based VoC Intent Classifier ($0)
# Used by BOTH `insight_crawler.py` (niche YouTube comments) and `daily_promo_crawler.py`
# (own-channel pure external viewer comments).
# ---------------------------------------------------------------------------
_VOC_SPAM_URL_RE = re.compile(
    r"(?:https?://|www\.|t\.me/|bit\.ly|wa\.me|whatsapp|telegram|dm\s+me|subscribe\s+to\s+my|"
    r"check\s+out\s+my\s+channel|crypto\s+profit|구독하고\s*가요|맞구독|카톡\s*문의|오픈채팅|링크\s*클릭)",
    re.IGNORECASE,
)
_VOC_PRAISE_ONLY_RE = re.compile(
    r"^(?:감사합니다|고맙습니다|잘\s*보고\s*갑니다|잘\s*봤습니다|좋은\s*(?:영상|정보|노래)\s*(?:감사합니다|고맙습니다)?|"
    r"응원합니다|멋져요|최고예요|최고입니다|좋아요|힐링됩니다|화이팅|파이팅|"
    r"thanks?(?:\s+a\s+lot|\s+so\s+much)?|thank\s+you(?:\s+so\s+much)?|great\s+(?:video|info|tips?|content|job)|"
    r"nice\s*(?:video)?|awesome|love\s+(?:this|it)|amazing|helpful|good\s+video|first|nice|"
    r"ありがとうございます|ありがとう|勉強になりました|参考になりました|素敵です|素晴らしい|最高です|応援してます|"
    r"いいね|助かります)[.!~\s♡♥❤👍👏🔥💚✨🎵🎶😊🙏]*$",
    re.IGNORECASE,
)
_VOC_CONCRETE_NUM_RE = re.compile(
    r"(?:\$\s*\d[\d,]*(?:\.\d+)?[kKmM]?|¥\s*\d[\d,]*|₩\s*\d[\d,]*|"
    r"\d[\d,]*(?:\.\d+)?\s*(?:만\s*원|만원|억|천원|万円|千円|円|달러|dollars?|usd|yen|%|퍼센트|프로|"
    r"cm|mm|인치|inches?|ft|feet|kg|세|살|학년|개월|년|주|歳|代|ヶ月|か月|年|yo\b|y/o\b|years?\s*old|months?|yrs?))",
    re.IGNORECASE,
)
_VOC_S_INTENT_RE = re.compile(
    r"(?:비용|가격|얼마|어디서|구매|결제|유료|무료|샘플|비교|vs\b|차이|검사|병원|소아과|성장클리닉|뼈나이|"
    r"예상키|백분위|성장속도|성조숙증|호르몬|리포트|가이드|체크리스트|노래\s*다운|CD|라디오\s*시간|카톡\s*카드|"
    r"cost|price|how\s+much|worth\s+(?:paying|it)|compare|comparison|versus|\bvs\b|difference|where\s+can\s+i|"
    r"workbook|pdf|guide|checklist|x-?ray|bone\s*age|percentile|pediatrician|endocrinologist|"
    r"401\s*\(?k\)?|ira\b|roth|rmd|sgov|t-?bills?|treasury|rebalance|withdrawal|drawdown|smh|xlv|etf|"
    r"いくら|費用|価格|比較|違い|どこで|無料|有料|新\s*nisa|個人向け国債|取り崩し|定額|定率|退職金|利回り|比率|証券)",
    re.IGNORECASE,
)
_VOC_QUESTION_OR_PAIN_RE = re.compile(
    r"(?:[?？]|인가요|할까요|되나요|맞나요|좋을까요|어떻게|어디서|무엇|궁금|질문|알려\s*주|고민|걱정|불안|헷갈|"
    r"안\s*커|작은\s*편|정체|늦게\s*자|폭락|손절|무서|어렵|"
    r"\b(?:how|why|what|when|which|should|could|would|does|do\s+you|is\s+it|can\s+i|wondering|confused|worried|scared|afraid|myth|mistake)\b|"
    r"ですか|でしょうか|ますか|なぜ|どうすれば|どうやって|どちら|教えて|迷って|不安|心配|怖い|わからない|分からない|本当)",
    re.IGNORECASE,
)
_VOC_MEANINGFUL_CHAR_RE = re.compile(r"[0-9A-Za-z가-힣ぁ-んァ-ヶ一-龥]")


def classify_voc_intent_grade(text: str, div: str = "") -> Dict[str, Any]:
    """
    Standing Directive #64 Rule-Based 3-Tier VoC Classifier ($0, KO/EN/JA):
      - `S`: Concrete personal numbers/age/assets/height/cost OR explicit pricing/comparison/tool intent
      - `A`: Concrete misconception, pain point, or `?` curiosity question usable for next Shorts scripts
      - `C`: Simple praise, emoji-only, ultra-short `<6` meaningful chars, or spam/URL promo -> DISCARD
    """
    raw = str(text or "")
    clean = re.sub(r"\s+", " ", raw).strip()
    meaningful_chars = _VOC_MEANINGFUL_CHAR_RE.findall(clean)
    meaningful_len = len(meaningful_chars)

    if not clean or meaningful_len < 6:
        return {
            "grade": "C",
            "reason": "too_short_or_emoji_only",
            "clean_text": clean[:240],
            "is_question": False,
            "has_numbers": False,
            "div": str(div or "").upper().strip(),
        }

    if _VOC_SPAM_URL_RE.search(clean):
        return {
            "grade": "C",
            "reason": "spam_or_promo_url",
            "clean_text": clean[:240],
            "is_question": False,
            "has_numbers": False,
            "div": str(div or "").upper().strip(),
        }

    has_q = ("?" in clean) or ("？" in clean) or bool(_VOC_QUESTION_OR_PAIN_RE.search(clean))
    has_num = bool(_VOC_CONCRETE_NUM_RE.search(clean))
    has_s_kw = bool(_VOC_S_INTENT_RE.search(clean))

    if _VOC_PRAISE_ONLY_RE.match(clean) and not has_num and not has_q:
        return {
            "grade": "C",
            "reason": "generic_praise_only",
            "clean_text": clean[:240],
            "is_question": False,
            "has_numbers": False,
            "div": str(div or "").upper().strip(),
        }

    # S-grade: concrete numbers + (question or domain decision/cost/comparison keyword),
    # OR explicit cost/pricing/purchase/comparison question ("얼마", "비용", "구매", "how much", "vs", "비교", "いくら")
    explicit_commercial_q = bool(
        re.search(
            r"(?:얼마|비용|가격|구매|결제|비교|how\s+much|cost|price|worth\s+paying|compare|\bvs\b|いくら|費用|価格|比較)",
            clean,
            re.IGNORECASE,
        )
    )
    if (has_num and (has_q or has_s_kw)) or (explicit_commercial_q and (has_q or has_s_kw)):
        return {
            "grade": "S",
            "reason": "concrete_numbers_or_decision_cost_intent",
            "clean_text": clean[:240],
            "is_question": has_q,
            "has_numbers": has_num,
            "div": str(div or "").upper().strip(),
        }

    # A-grade: genuine question, misconception, or pain point with substance (>= 10 meaningful chars)
    if (has_q or has_s_kw) and meaningful_len >= 10:
        return {
            "grade": "A",
            "reason": "question_or_pain_point_for_shorts",
            "clean_text": clean[:240],
            "is_question": has_q,
            "has_numbers": has_num,
            "div": str(div or "").upper().strip(),
        }

    return {
        "grade": "C",
        "reason": "low_signal_general_comment",
        "clean_text": clean[:240],
        "is_question": has_q,
        "has_numbers": has_num,
        "div": str(div or "").upper().strip(),
    }


def pick_rotating_comment_question(div: str, index_seed: int) -> str:
    bank = COMMENT_QUESTION_BANK_20[div.upper()]
    return bank[index_seed % len(bank)]


def build_clean_social_comment(
    div: str,
    index_seed: int,
    is_longform: bool = False,
    go_url_override: str = "",
    song_title: str = "어머니의 봄날",
    topic_or_slug: str = "",
) -> str:
    """Builds a clean human-tone comment using ONLY short `/go/*` topic deep links and 20-pattern questions."""
    div_u = div.upper()
    go_url = go_url_override
    if not go_url and topic_or_slug and div_u in ("KFK", "TOM"):
        try:
            from promo_precision_engine import resolve_topic_deep_link
            go_url = resolve_topic_deep_link(div_u, topic_or_slug, channel="youtube")["url"]
        except Exception:
            go_url = ""
    go_url = go_url or build_clean_go_link(div_u, "yt")
    q = pick_rotating_comment_question(div_u, index_seed)
    guide_url = (FLAGSHIP_16X9_GUIDE_BY_DIV.get(div_u) or {}).get("url", "")
    if div_u == "TOM":
        sample_go = build_clean_go_link("TOM", "yt_sample")
        lead = (
            f"I put the exact math from this video into a quick calculator so you can test your own balance and monthly draw in a minute: {go_url}\n"
            f"Preview the 2-page report layout first if you like: {sample_go}\n"
            f"Full 16:9 walkthrough: {guide_url}\n\n"
            f"{q}\n"
            f"(Educational study only, not financial advice.)"
        )
    elif div_u == "KFG":
        sample_go = build_clean_go_link("KFG", "yt_sample")
        lead = (
            f"Before a $300 Bone-Age X-Ray — Show My Child's US CDC Percentile (Free · 30s, 3 fields, ft/in, no email wall): {go_url}\n"
            f"Free 2-page printable sample PDF: {sample_go}\n"
            f"Full 16:9 guide: {guide_url}\n\n"
            f"{q}"
        )
    elif div_u == "GBA":
        sample_go = build_clean_go_link("GBA", "yt_sample")
        lead = (
            f"暴落時に狼狽売りしない新NISAと個人向け国債の比率を25年データ(-27.8% vs -50.9%)で30秒無料確認（教育目的・非投資助言）: {go_url}\n"
            f"無料2ページ・サンプルPDF: {sample_go}\n"
            f"16:9ガイド動画: {guide_url}\n\n"
            f"{q}"
        )
    elif div_u == "HERO":
        clean_song = str(song_title or "어머니의 봄날").strip()
        lead = (
            f"광고 0초·로그인 없음 — 백운호 〈{clean_song}〉 2분 45초 무료 완곡 듣기 & 카톡 큰글씨 안부카드:\n"
            f"{go_url}\n"
            f"매주 금요일 저녁 6시(18:00) 백운호의 사랑방 정규 15분 사연 라디오: {guide_url}\n\n"
            f"{q}"
        )
    else:  # KFK
        sample_go = build_clean_go_link("KFK", "yt_sample")
        lead = (
            f"방금 영상에 나온 기준에 우리 아이 나이랑 키만 넣으면 바로 계산되게 정리해 뒀어요. 필요하실 때 편하게 확인해 보세요: {go_url}\n"
            f"입력 전 미리 보는 2페이지 요약 구성 예시: {sample_go}\n"
            f"16:9 전체 가이드: {guide_url}\n\n"
            f"{q}\n"
            f"(질병관리청 2017 기준 참고용, 비의료)"
        )
    ok, errs = check_promo_hard_gate(div_u, lead, surface="youtube_comment")
    if not ok:
        raise ValueError(f"Hard Gate rejected comment for {div_u}: {errs}")
    return lead


def select_youtube_go_bridge(
    div: str,
    episode_seed: int,
    slot_id: str = "SLOT_B",
    topic_or_slug: str = "",
) -> Dict[str, str]:
    """
    2026-12-06 Supreme Kaizen Council Ruling (PSC-02/04/06/08):
      - `SLOT_A` stays 100% locked to baseline `/go/yt` through `2026-12-11` A/B review.
      - `SLOT_B` on `TOM`/`KFG`/`KFK`: deterministic 50:50 split between `/go/yt` (interactive tool)
        and `/go/yt-sample` (2p sample PDF) with 1:1 destination-matched Line-1 CTA label!
      - `SLOT_B` on `GBA`: 67% `/go/yt-sample` share (bypasses frozen mobile CTA fold through `12/12`).
      - `HERO`: always `/go/yt-card` (6곡 무료 라디오 & 아침 큰글씨 꽃카드).
    """
    div_u = str(div or "TOM").upper().strip()
    slot_u = str(slot_id or "SLOT_A").upper().strip()
    seed = abs(int(episode_seed or 0))

    if div_u == "HERO":
        return {
            "route_kind": "yt_card",
            "go_url": build_clean_go_link("HERO", "yt_card"),
            "label": "가입 없는 백운호 6곡 무료 라디오 & 아침 큰글씨 카톡 꽃카드",
        }

    use_sample = False
    if slot_u == "SLOT_B":
        if div_u == "GBA":
            use_sample = (seed % 3 != 0)  # 67% /go/yt-sample bypasses 12/12 mobile fold freeze
        elif div_u in ("TOM", "KFG", "KFK"):
            use_sample = (seed % 2 == 1)  # 50:50 split (/go/yt vs /go/yt-sample)

    if use_sample:
        sample_labels = {
            "TOM": "Preview the 2-page 2000-2025 stress-test report layout (educational data, no login)",
            "KFG": "Free 2-Page US CDC Growth Velocity & Pediatric Checklist Sample PDF (Zero Supplements)",
            "GBA": "無料2ページ・新NISA 25年暴落回復サンプルPDF（登録不要・教育データ）",
            "KFK": "입력 전 미리 보는 2페이지 우리 아이 전용 맞춤 성장 요약 구성 예시 (연간 성장속도 기준표, 소아과 질문 3선)",
        }
        return {
            "route_kind": "yt_sample",
            "go_url": build_clean_go_link(div_u, "yt_sample"),
            "label": sample_labels.get(div_u, "Free 2-Page Sample PDF"),
        }

    tool_labels = {
        "TOM": "The only number missing from this table is your own portfolio. Enter yours in 60 seconds for a scenario-matched stress-test summary",
        "KFG": "Free 30-Second US CDC Height Percentile Check (Zero Supplements, No Email Wall)",
        "GBA": "無料30秒・50代からの新NISA 25年暴落統計＆安全クッション確認（教育目的）",
        "KFK": "영상 속 기준표에서 '우리 아이 수치'만 비어 있어요. 1분 입력하고 우리 아이 전용 맞춤 성장 요약 받아 보세요",
    }
    if topic_or_slug and div_u in ("KFK", "TOM"):
        try:
            from promo_precision_engine import resolve_topic_deep_link
            dl = resolve_topic_deep_link(div_u, topic_or_slug, channel="youtube")
            return {
                "route_kind": dl["go_path"].lstrip("/").replace("/", "_"),
                "go_url": dl["url"],
                "label": tool_labels.get(div_u, "Free Interactive Check"),
            }
        except Exception:
            pass
    return {
        "route_kind": "yt",
        "go_url": build_clean_go_link(div_u, "yt"),
        "label": tool_labels.get(div_u, "Free Interactive Check"),
    }


# 6. 1-Line 10~14 Char Subtitle Cue Splitter + Highlight Word Picker + True SRT Formatter
def _fmt_srt_ts(sec: float) -> str:
    s = max(0.0, float(sec))
    h, m, r = int(s // 3600), int((s % 3600) // 60), int(s % 60)
    ms = int(round((s - int(s)) * 1000)) % 1000
    return f"{h:02d}:{m:02d}:{r:02d},{ms:03d}"


def split_to_short_subtitle_lines(text: str, lang: str = "ko") -> List[str]:
    """
    Splits spoken script into crisp 1-line subtitle phrases:
      - KO / JA: 10~14 chars target (max 15 chars, zero 3-paragraph walls!)
      - EN: 3~5 words target (max ~24 chars)
    Strictly protects numeric thousands commas (`2,000万円`, `1,200,000`) and decimal points
    (`1.5%`, `3.7`, `0.01%`) from ever being split across cues!
    Strips URLs & emojis strictly.
    """
    cleaned = re.sub(r"https?://\S+|#\S+", "", text or "")
    cleaned = _EMOJI_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []

    # Protect numeric commas (`2,000`, `1,200,000`) and decimal points (`1.5%`, `3.7`) using Private Use Area sentinels
    _COMMA_GUARD = "\uE001"
    _DOT_GUARD = "\uE002"
    guarded = cleaned
    prev = None
    while prev != guarded:
        prev = guarded
        guarded = re.sub(r"(\d),(\d{3}(?!\d))", rf"\1{_COMMA_GUARD}\2", guarded)
    guarded = re.sub(r"(\d)\.(\d)", rf"\1{_DOT_GUARD}\2", guarded)

    def _restore(s: str) -> str:
        return s.replace(_COMMA_GUARD, ",").replace(_DOT_GUARD, ".")

    lines: List[str] = []
    if lang in ("ko", "ja"):
        # Split first on natural clause punctuation (protected decimals & numeric commas stay intact!)
        clauses = [c.strip() for c in re.split(r"(?<=[.?!。？！,、—–])\s*|\n+", guarded) if c.strip()]
        for cl in clauses:
            if len(cl) <= 14:
                lines.append(_restore(cl))
                continue
            if " " in cl:
                words = cl.split(" ")
                cur = ""
                for w in words:
                    cand = f"{cur} {w}".strip() if cur else w
                    if len(cand) <= 14:
                        cur = cand
                    else:
                        if cur:
                            lines.append(_restore(cur))
                        cur = w
                if cur:
                    lines.append(_restore(cur))
            else:
                # Japanese continuous text without spaces: slice cleanly at 12-14 chars
                # WITHOUT ever splitting inside a numeric/decimal/unit token (e.g. `2,000万円`, `1.5%`, `3.7`)!
                num_spans = [(m.start(), m.end()) for m in re.finditer(r"[+-]?\d[\d\uE001\uE002]*(?:%|万円|円|歳|点|年|ヶ月|倍)?", cl)]
                pos = 0
                while pos < len(cl):
                    end = min(len(cl), pos + 13)
                    # If `end` lands inside a numeric span, pull back before the span (if pos < span_start) or extend to span_end
                    for ns, ne in num_spans:
                        if ns < end < ne:
                            if ns > pos + 3:
                                end = ns
                            else:
                                end = ne
                            break
                    if end < len(cl) and cl[end] in "。、！？）」』":
                        end += 1
                    if end <= pos:
                        end = min(len(cl), pos + 14)
                    lines.append(_restore(cl[pos:end]))
                    pos = end
    else:
        clauses = [c.strip() for c in re.split(r"(?<=[.?!,;—–])\s+|\n+", guarded) if c.strip()]
        for cl in clauses:
            words = cl.split(" ")
            cur = ""
            for w in words:
                cand = f"{cur} {w}".strip() if cur else w
                if len(cand) <= 24 and len(cand.split()) <= 5:
                    cur = cand
                else:
                    if cur:
                        lines.append(_restore(cur))
                    cur = w
            if cur:
                lines.append(_restore(cur))

    return [ln.strip() for ln in lines if ln.strip()]


def pick_highlight_token(line: str, lang: str = "ko") -> str:
    """Selects 1~2 key words (numbers, percentages, or strongest content noun) for brand accent color."""
    m_num = re.search(r"[\$¥]?\d[\d.,]*(?:%|만|억|cm|in|년|개월|세|점|歳|万円|K|M)?", line)
    if m_num:
        return m_num.group(0)
    tokens = line.split(" ") if " " in line else [line[:4]]
    stop = {"the", "and", "for", "with", "that", "this", "your", "from", "into", "what", "when", "does", "are", "you"}
    cands = [t for t in tokens if len(t.strip(".,?!")) >= 3 and t.lower().strip(".,?!") not in stop]
    if cands:
        return max(cands, key=len)
    return tokens[0] if tokens else ""


def build_synced_srt(timed_cues: List[Tuple[float, float, str]]) -> str:
    """Formats verified millisecond-synced .srt (strictly zero URLs / zero emojis / zero excess em-dashes)."""
    blocks: List[str] = []
    idx = 1
    for t0, t1, txt in timed_cues:
        clean = _EMOJI_RE.sub("", re.sub(r"https?://\S+|#\S+", "", txt or "")).strip()
        if "—" in clean:
            _sep = "、" if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", clean) else ", "
            clean = re.sub(r"\s*—\s*", _sep, clean).strip()
        if not clean:
            continue
        blocks.append(f"{idx}\n{_fmt_srt_ts(t0)} --> {_fmt_srt_ts(max(t0 + 0.3, t1))}\n{clean}\n")
        idx += 1
    return "\n".join(blocks)


def count_distinct_spoken_numbers(text: str) -> int:
    """Counts distinct numeric figures in spoken copy (for Standing Directive #61 TOM <= 2 numbers rule)."""
    s = re.sub(r"https?://\S+|#\S+", " ", str(text or ""))
    # Normalize 401(k) so it reads as an account name rather than an extra numeric stat
    s = re.sub(r"\b401\s*\(k\)", "four-oh-one-k", s, flags=re.I)
    nums = re.findall(r"(?:\$|¥)?\d[\d.,]*(?:\s*(?:%|percent|mo|months?|yr|yrs|years?|k|m|in|cm))?", s, flags=re.I)
    normed = {re.sub(r"\s+", "", n.lower().strip(".,")) for n in nums if n.strip()}
    return len(normed)


def dedupe_youtube_description_title(title: str, desc: str) -> str:
    """
    Standing Directive #61 (C-2): Guarantees a YouTube description NEVER prints the title twice.
    Strips hashtags (`#Shorts`) before comparing lines so both exact and `#Shorts`-stripped duplicates are removed.
    """
    raw_desc = str(desc or "")
    clean_t = re.sub(r"#\S+", "", str(title or "")).strip()
    if not clean_t or not raw_desc:
        return raw_desc
    norm_t = re.sub(r"\s+", " ", clean_t).lower()
    seen_title = False
    out_lines: List[str] = []
    for ln in raw_desc.splitlines():
        ln_norm = re.sub(r"\s+", " ", re.sub(r"#\S+", "", ln)).strip().lower()
        if ln_norm and ln_norm == norm_t:
            if seen_title:
                continue
            seen_title = True
        out_lines.append(ln)
    res = "\n".join(out_lines)
    res = re.sub(r"\n{3,}", "\n\n", res).strip()
    return res


def check_script_audio_integrity_gate(
    div: str,
    title: str,
    spoken_script: str,
    desc: str = "",
    seg_count: Optional[int] = None,
    expected_seg_count: Optional[int] = None,
    actual_audio_dur: Optional[float] = None,
    rendered_video_dur: Optional[float] = None,
    lang: Optional[str] = None,
    enforce_tom_compact: bool = True,
) -> Tuple[bool, List[str]]:
    """
    Standing Directive #61 Pre-Upload Fail-Closed Integrity Gate:
      1. Zero Segment Loss: spoken script MUST have >= 3 complete sentences (Hook + Body + CTA)
         on TOM/KFG/GBA/KFK (or >= 2 on HERO DJ intro+outro) AND `seg_count == expected_seg_count`.
      2. Zero Half-Cut Final Sentence: final spoken sentence MUST close with terminal punctuation
         and NEVER end with dangling fragments (`처럼,`, `通り、`, `reason why...`, etc.);
         rendered video duration MUST cover full audio (`rendered_video_dur >= actual_audio_dur - 0.05`).
      3. Title-Script Core Keyword Alignment: blocks topic mismatch (e.g. '어른 베개' title with '침실 온도' audio).
      4. HERO Zero-URL Spoken Rule: blocks any English URL / domain readout in HERO TTS.
      5. TOM Compactness (C-4): <= 85 spoken words (~25-30s) and <= 2 distinct core numeric figures.
      6. KFG First-2s Loss Hook & Spoken CTA (C-4): opening sentence carries title topic + spoken script includes CTA.
      7. Zero Duplicate Title in YouTube Description (C-2).
    """
    div_u = str(div or "TOM").upper().strip()
    lg = lang or ("ja" if div_u == "GBA" else ("ko" if div_u in ("HERO", "KFK") else "en"))
    errs: List[str] = []

    script = re.sub(r"\s+", " ", str(spoken_script or "").strip())
    if not script:
        return False, ["empty_spoken_script"]

    # Split sentences cleanly for EN, KO, and space-less Japanese (`。？！`)
    sents = [x.strip() for x in re.split(r"(?:(?<!\d)\.(?:\s+|$)|(?<=[?!。？！])\s*)", script) if len(x.strip()) >= 4]
    min_sents = 2 if div_u == "HERO" else 3
    if len(sents) < min_sents:
        errs.append(f"body_evaporation_too_few_sentences:{len(sents)}<{min_sents}")

    if seg_count is not None and expected_seg_count is not None and int(seg_count) != int(expected_seg_count):
        errs.append(f"tts_segment_loss:{seg_count}!={expected_seg_count}")

    # 2. Final sentence must NOT be truncated or dangling
    if not re.search(r"[.?!。？！]$", script) or DANGLING_TRUNCATED_ENDING_RE.search(script):
        errs.append("truncated_or_dangling_final_sentence")

    if actual_audio_dur is not None and rendered_video_dur is not None:
        if float(rendered_video_dur) < float(actual_audio_dur) - 0.05:
            errs.append(f"video_truncates_audio:{rendered_video_dur:.2f}<{actual_audio_dur:.2f}")

    # 3. Title <-> Script core subject-keyword alignment (filters generic div filler words so
    #    '어른 베개' title + '침실 온도' script CANNOT sneak through on shared '아이/밤사이/성장/리듬'!)
    clean_t = normalize_text_for_similarity(title)
    clean_s = normalize_text_for_similarity(script)
    generic_stop = {
        "why", "how", "the", "your", "that", "this", "with", "from", "into", "what", "when",
        "they", "their", "just", "most", "dont", "after", "before", "about", "first", "more",
        "years", "year", "months", "month", "shorts", "free", "check", "data", "guide", "math",
        "kids", "child", "retirees", "retiree", "retirement", "growth", "height", "can", "will",
        # Generic Korean / Japanese division filler bigrams
        "아이", "우리", "부모", "초등", "성장", "리듬", "밤사", "사이", "밤사이", "이유", "방법", "확인",
        "달라", "라집", "집니", "니다", "합니", "습니", "됩니", "하는", "되는", "있는", "없는",
        "신호", "체크", "무료", "오늘", "지금", "백운", "운호", "트로", "로트", "노래", "사연",
        "50", "60", "50代", "60代", "新n", "ni", "is", "sa", "老後", "後資", "資金", "資産",
        "警告", "隠れ", "れ損", "損失", "共通", "通点", "見落", "落と", "とし", "理由", "ルー", "ール",
    }
    raw_t_toks = _tokenize_for_jaccard(clean_t)
    t_tokens = {tok for tok in raw_t_toks if tok not in generic_stop and len(tok) >= 2}
    if not t_tokens:
        t_tokens = {tok for tok in raw_t_toks if len(tok) >= 2}
    s_tokens = _tokenize_for_jaccard(clean_s)
    if t_tokens:
        overlap = t_tokens & s_tokens
        ratio = len(overlap) / float(len(t_tokens))
        min_req = 1 if len(t_tokens) <= 2 else 2
        if len(overlap) < min_req or ratio < 0.20:
            errs.append(f"title_script_keyword_mismatch:overlap={len(overlap)}/{len(t_tokens)}({ratio:.2f})")

    # 4. HERO zero English URL readout in spoken audio
    if div_u == "HERO" and HERO_SPOKEN_URL_FORBIDDEN_RE.search(script):
        errs.append("hero_spoken_english_url_forbidden")

    # 5. TOM 25-30s compactness & <= 2 core numbers
    if div_u == "TOM" and enforce_tom_compact:
        words_n = len(re.findall(r"[A-Za-z0-9$%'-]+", script))
        nums_n = count_distinct_spoken_numbers(script)
        if words_n > 85:
            errs.append(f"tom_script_too_long_words:{words_n}>85")
        if nums_n > 2:
            errs.append(f"tom_too_many_numbers:{nums_n}>2")

    # 5b. GBA 32-45s Japanese Shorts budget guard (2026-12-09 Chairman Mandate: blocks >260 JA char bloat before TTS)
    if div_u == "GBA":
        ja_chars = len(re.sub(r"\s+", "", script))
        if ja_chars > 260:
            errs.append(f"gba_script_too_long_ja_chars:{ja_chars}>260")

    # 6. KFG first-2s loss hook + direct spoken CTA
    if div_u == "KFG":
        first_sent = sents[0] if sents else script
        first_toks = _tokenize_for_jaccard(normalize_text_for_similarity(first_sent))
        if t_tokens and not (t_tokens & first_toks):
            errs.append("kfg_missing_first_2s_title_hook")
        if not re.search(r"\b(link|profile|check|guide|pdf|below|tap)\b", script, flags=re.I):
            errs.append("kfg_missing_spoken_cta")

    # 7. YouTube description duplicate title guard
    if desc and title:
        norm_t_line = re.sub(r"\s+", " ", re.sub(r"#\S+", "", str(title))).strip().lower()
        if len(norm_t_line) >= 12:
            exact_hits = sum(
                1 for ln in str(desc).splitlines()
                if re.sub(r"\s+", " ", re.sub(r"#\S+", "", ln)).strip().lower() == norm_t_line
            )
            if exact_hits >= 2:
                errs.append(f"yt_desc_duplicate_title:x{exact_hits}")

    return len(errs) == 0, errs


def check_hero_lyric_sync_catalog_gate(catalog: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Fail-Closed Lyric-Audio Sync Hard Gate for Div 4 (HERO) Baek Woon-ho MV Catalog:
      1. Requires `sync_verified == True` at catalog & song level.
      2. Blocks copy-pasted uniform templates (>= 3 songs sharing identical start_sec + cue timings).
      3. Blocks lyric cues placed on vocal-free instrumental tail (beyond `vocal_end_rel_sec + 0.8s`)
         or with `min_cue_vocal_ratio < 0.35` or out-of-bounds / overlapping cue times.
    """
    errs: List[str] = []
    if not isinstance(catalog, dict) or not catalog.get("songs"):
        return False, ["hero_catalog_empty"]

    if catalog.get("sync_verified") is not True:
        errs.append("hero_catalog_sync_unverified")

    songs = catalog.get("songs") or []
    sig_counts: Dict[Tuple[Any, ...], int] = {}

    for s in songs:
        sid_name = str(s.get("song_id") or s.get("track_no") or "unknown")
        if s.get("sync_verified") is not True:
            errs.append(f"song_sync_unverified:{sid_name}")

        for sl in s.get("slices") or []:
            sl_id = str(sl.get("slice_id") or "unknown")
            dur = float(sl.get("duration_sec") or 0.0)
            st = float(sl.get("start_sec") or 0.0)
            cues = sl.get("cues") or []
            if dur < 12.0 or len(cues) < 2:
                errs.append(f"invalid_slice_bounds:{sid_name}:{sl_id}")
                continue

            # Anti-copy-paste fingerprint across songs
            c0 = cues[0]
            fp = (sl_id, round(st, 1), round(float(c0[0]), 1), round(float(c0[1]), 1))
            sig_counts[fp] = sig_counts.get(fp, 0) + 1

            # Min vocal active ratio check
            min_vr = sl.get("min_cue_vocal_ratio")
            if min_vr is not None and float(min_vr) < 0.35:
                errs.append(f"low_vocal_ratio:{sid_name}:{sl_id}:{min_vr}")

            voc_end = sl.get("vocal_end_rel_sec")
            prev_t1 = -0.01
            for ci, cue in enumerate(cues):
                t0, t1 = float(cue[0]), float(cue[1])
                l1 = str(cue[2] or "").strip()
                if t0 < 0.0 or t1 <= t0 or t1 > dur + 0.15:
                    errs.append(f"cue_out_of_bounds:{sid_name}:{sl_id}:c{ci}")
                if t0 < prev_t1 - 0.05:
                    errs.append(f"cue_overlap:{sid_name}:{sl_id}:c{ci}")
                prev_t1 = t1
                # Non-lyric outro/title cards begin with '♪'; sung lyric cues must NOT sit on vocal-free tail
                is_non_lyric_card = l1.startswith("♪")
                if (voc_end is not None) and (not is_non_lyric_card) and (t1 > float(voc_end) + 0.8):
                    errs.append(f"lyric_on_nonvocal_outro:{sid_name}:{sl_id}:c{ci}({t1:.1f}>{float(voc_end):.1f})")

    if len(songs) >= 3:
        for fp, cnt in sig_counts.items():
            if cnt >= 3:
                errs.append(f"copypaste_template_detected:{fp[0]}:x{cnt}")

    return len(errs) == 0, errs


# ==============================================================================
# [PROMO-V3-2-FINAL-GO-01 & PROMO-FLOW-QA-VISUAL-LOCK-01]
# Permanent v3.2 / v3.2.1 Video & Copy Production Hard Gate Lock
# ==============================================================================
V3_2_STANDARD_VERSION = "v3.2"
V3_2_1_STANDARD_VERSION = "v3.2.1"
V3_2_ALLOWED_STANDARD_VERSIONS: Tuple[str, ...] = (V3_2_STANDARD_VERSION, V3_2_1_STANDARD_VERSION)
V3_2_ACTIVE_FOCUS_DIVISIONS: Tuple[str, ...] = ("KFK", "TOM")
V3_2_FROZEN_DIVISIONS: Tuple[str, ...] = ("KFG", "GBA", "HERO")
V3_2_LOCKED_BODY_FONT_PX: Dict[str, int] = {"KFK": 46, "TOM": 42}
V3_2_LOCKED_DOMAIN_FONT_PX: Dict[str, int] = {"KFK": 38, "TOM": 34}
V3_2_SAFE_MAX_WIDTH_PX = 880
V3_2_MAX_CENTER_DRIFT_PX = 2
V3_2_TOM_CUT4_DURATION_SEC = 2.7
V3_2_TOM_CUT4_PAPER_BG_HEX = "#FAF8F4"
V3_2_TOM_CUT4_X_BOUNDS: Tuple[int, int] = (110, 970)
V3_2_MAX_SINGLE_MP4_BYTES = 3_200_000
V3_2_ENFORCE_FROM_DATE = "2026-12-21"

# [PROMO-FLOW-QA-VISUAL-LOCK-01] v3.2.1 Visual Readability & QA Hard Lock Parameters
V3_2_1_BODY_TEXT_HEX = "#FFFFFF"
V3_2_1_CUT6_ALLOWED_BRIGHT_HEX: FrozenSet[str] = frozenset({"#FFFFFF", "#F3F4F6"})
V3_2_1_STROKE_WIDTH_RANGE_PX: Tuple[int, int] = (1, 2)
V3_2_1_SCRIM_OPACITY_RANGE: Tuple[float, float] = (0.25, 0.35)
V3_2_1_VISUAL_QA_HARD_RULES: Tuple[str, ...] = (
    "NO_PROP_NUMBER_TICK_CLOCK_LABEL_BLUR",
    "NO_UNREALISTIC_OBJECT_PLACEMENT_OR_HYBRID_MATERIAL",
    "CUT6_URL_AND_DISCLAIMER_HIGH_CONTRAST",
    "ALL_CUTS_CRISP_WHITE_OUTLINE_SHADOW_SOFT_SCRIM_25_35PCT",
)

V3_2_PERMANENTLY_EXCLUDED_CLIPS_BUILTIN: FrozenSet[str] = frozenset({
    "w3_kfk_q002",
    "w3_kfk_q002.mp4",
    "flow_vault/div_5/w3_kfk_q002.mp4",
    "w3_kfk_v101",
    "w3_kfk_v101.mp4",
    "flow_vault/div_5/w3_kfk_v101.mp4",
})

V3_2_1_NEW_BUILD_EXCLUDED_CLIPS_BUILTIN: FrozenSet[str] = frozenset({
    "kfk_06_kfk_ab02_loss_b",
    "kfk_06_kfk_ab02_loss_b.mp4",
    "cloud_automation/assets/flow_clips/kfk/kfk_06_kfk_ab02_loss_b.mp4",
    "w3_kfk_q003",
    "w3_kfk_q003.mp4",
    "flow_vault/div_5/w3_kfk_q003.mp4",
    "w3_kfk_q007",
    "w3_kfk_q007.mp4",
    "flow_vault/div_5/w3_kfk_q007.mp4",
})
V3_2_1_NEW_EXCLUSIONS_EFFECTIVE_FROM_DATE = "2026-12-31"

V3_2_FORBIDDEN_EDITORIAL_RE = re.compile(
    r"(?:·|\u2014|\s--\s|(?:^|\s)[1-9]\)|[①②③④⑤]|\bISA\b|1:1|1-to-1|1대1)",
    re.IGNORECASE,
)


def get_permanently_excluded_flow_clips(
    exclusion_json_path: Optional[Path] = None,
    *,
    manifest_date: Optional[str] = None,
) -> FrozenSet[str]:
    """
    Returns lowercase permanent exclusion identifiers (clip_id, filename, relative_path)
    combining built-in SSOT fallbacks and `data/flow_clip_permanent_exclusions.json`.
    When `manifest_date` is None (all new builds/renders/selectors) or >= an entry's
    `effective_from_date`, that entry is strictly enforced Fail-Closed. Pre-existing
    frozen manifests strictly earlier than `effective_from_date` remain 0B compatible.
    """
    m_date = str(manifest_date or "").strip()
    banned: Set[str] = set(V3_2_PERMANENTLY_EXCLUDED_CLIPS_BUILTIN)
    if not m_date or m_date >= V3_2_1_NEW_EXCLUSIONS_EFFECTIVE_FROM_DATE:
        banned.update(V3_2_1_NEW_BUILD_EXCLUDED_CLIPS_BUILTIN)
    p = exclusion_json_path or (Path(__file__).resolve().parent.parent / "data" / "flow_clip_permanent_exclusions.json")
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            for row in data.get("excluded_clips") or []:
                if not isinstance(row, dict):
                    continue
                eff_from = str(row.get("effective_from_date") or "").strip()
                if m_date and eff_from and m_date < eff_from:
                    continue
                for k in ("clip_id", "filename", "relative_path"):
                    v = str(row.get(k) or "").strip().replace("\\", "/").lower()
                    if v:
                        banned.add(v)
        except Exception:
            pass
    return frozenset(banned)


def is_flow_clip_permanently_excluded(
    clip_ref: str,
    exclusion_json_path: Optional[Path] = None,
    *,
    manifest_date: Optional[str] = None,
) -> bool:
    """Fail-Closed clip check against permanent Flow exclusion SSOT (`W3_KFK_Q002.mp4`, etc.)."""
    raw = str(clip_ref or "").strip().replace("\\", "/").lower()
    if not raw:
        return False
    banned = get_permanently_excluded_flow_clips(
        exclusion_json_path=exclusion_json_path,
        manifest_date=manifest_date,
    )
    base = raw.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0] if "." in base else base
    return raw in banned or base in banned or stem in banned


def check_v3_2_copy_hard_gate(div: str, text: str, surface: str = "youtube_desc") -> Tuple[bool, List[str]]:
    """
    v3.2 Editorial Copy Hard Gate:
      - Inherits full `check_promo_hard_gate(div, text, surface=surface)`
      - Strictly bans middle dots (`·`), em-dashes (`—`), double hyphens (` -- `),
        numbered list markers (`1)`, `①`), `1:1`/`1대1`, and Hangul leaks on TOM.
    """
    div_u = str(div or "").upper().strip()
    s = str(text or "")
    ok_base, errs = check_promo_hard_gate(div_u, s, surface=surface)
    out_errs = list(errs)
    m_forb = V3_2_FORBIDDEN_EDITORIAL_RE.search(s)
    if m_forb:
        out_errs.append(f"v3_2_forbidden_editorial_token:{m_forb.group(0)!r}")
    if div_u == "TOM" and re.search(r"[가-힣ㄱ-ㅎㅏ-ㅣ]", s):
        out_errs.append("v3_2_tom_hangul_leak")
    return (len(out_errs) == 0), out_errs


def validate_v3_2_video_spec(
    div: str,
    spec_meta: Dict[str, Any],
    *,
    exclusion_json_path: Optional[Path] = None,
    manifest_date: Optional[str] = None,
) -> Tuple[bool, List[str]]:
    """
    Fail-Closed v3.2 / v3.2.1 Production Video Standard Validator
    ([PROMO-V3-2-FINAL-GO-01] + [PROMO-FLOW-QA-VISUAL-LOCK-01]):
      (1) Zero opaque card boxes, zero fake pill CTA buttons, zero middle dots (`·`).
      (2) Single locked body font size across ALL cuts (KFK=46px, TOM=42px), ZERO auto-shrinking,
          and every line width <= 880px.
      (3) Individual-line true horizontal centering (`|left - right| <= 2px`).
      (4) Zero disclaimers on Cuts 1-5; single quiet centered disclaimer on Cut 6 ONLY (`[6]`).
      (5) TOM Cut 4 Wave 2 `#FAF8F4` editorial paper chart (`x0=110, x1=970`,
          `|L-R| <= 2px`, `|T-B| <= 2px`, `2.7s`).
      (6) Permanent Flow clip exclusion SSOT (`W3_KFK_Q002.mp4`, `W3_KFK_V101.mp4`, and for
          all new builds / >= 2026-12-31 `kfk_06_KFK_AB02_LOSS_B.mp4`, `W3_KFK_Q003.mp4`,
          `W3_KFK_Q007.mp4`) strictly blocked.
      (7) `de_ai_score == 0`, Zero-Hangul on TOM, clean subtitle copy.
      (8) When `standard_version == "v3.2.1"`, enforces visual_lock readability gates:
          pure #FFFFFF body text, Bold weight, stroke_width 1..2px, localized edge-free
          scrim opacity 0.25..0.35, and bright high-contrast Cut 6 URL & disclaimer (#FFFFFF/#F3F4F6).
    """
    div_u = str(div or "").upper().strip()
    errs: List[str] = []
    if not isinstance(spec_meta, dict):
        return False, ["v3_2_spec_missing_or_invalid"]

    std_ver = str(spec_meta.get("standard_version") or "").strip()
    if std_ver not in V3_2_ALLOWED_STANDARD_VERSIONS:
        errs.append(f"v3_2_wrong_standard_version:{std_ver!r}")

    if int(spec_meta.get("opaque_card_boxes", -1)) != 0:
        errs.append(f"v3_2_opaque_card_boxes_nonzero:{spec_meta.get('opaque_card_boxes')}")
    if int(spec_meta.get("fake_pill_ctas", -1)) != 0:
        errs.append(f"v3_2_fake_pill_ctas_nonzero:{spec_meta.get('fake_pill_ctas')}")
    if int(spec_meta.get("middle_dots", -1)) != 0:
        errs.append(f"v3_2_middle_dots_nonzero:{spec_meta.get('middle_dots')}")

    expected_body_px = V3_2_LOCKED_BODY_FONT_PX.get(div_u)
    if expected_body_px is None:
        errs.append(f"v3_2_non_active_focus_division:{div_u}")
    else:
        locked_px = spec_meta.get("locked_body_font_px")
        obs_sizes = spec_meta.get("observed_all_cuts_body_font_sizes")
        if locked_px != expected_body_px:
            errs.append(f"v3_2_locked_font_mismatch:expected={expected_body_px},got={locked_px}")
        if not isinstance(obs_sizes, list) or sorted(set(int(x) for x in obs_sizes)) != [expected_body_px]:
            errs.append(f"v3_2_variable_or_wrong_cut_font_sizes:expected={[expected_body_px]},got={obs_sizes}")

    max_w = spec_meta.get("max_line_width_px")
    if max_w is None or int(max_w) > V3_2_SAFE_MAX_WIDTH_PX:
        errs.append(f"v3_2_line_width_exceeded:max={V3_2_SAFE_MAX_WIDTH_PX},got={max_w}")

    max_lr = spec_meta.get("max_lr_diff_px")
    if max_lr is None or int(max_lr) > V3_2_MAX_CENTER_DRIFT_PX:
        errs.append(f"v3_2_horizontal_center_drift:max={V3_2_MAX_CENTER_DRIFT_PX},got={max_lr}")

    disc_cuts = spec_meta.get("disclaimer_cuts")
    if disc_cuts != [6]:
        errs.append(f"v3_2_disclaimer_must_be_cut6_only:got={disc_cuts}")

    if spec_meta.get("de_ai_score") is None or int(spec_meta.get("de_ai_score")) != 0:
        errs.append(f"v3_2_de_ai_score_nonzero:{spec_meta.get('de_ai_score')}")

    clips_used = spec_meta.get("clips_used")
    if not isinstance(clips_used, list) or not clips_used:
        errs.append("v3_2_clips_used_missing")
    else:
        for clip_ref in clips_used:
            if is_flow_clip_permanently_excluded(
                str(clip_ref),
                exclusion_json_path=exclusion_json_path,
                manifest_date=manifest_date,
            ):
                errs.append(f"v3_2_permanently_excluded_clip_blocked:{clip_ref}")

    if std_ver == V3_2_1_STANDARD_VERSION:
        vl = spec_meta.get("visual_lock")
        if not isinstance(vl, dict):
            errs.append("v3_2_1_visual_lock_missing")
        else:
            if str(vl.get("body_text_hex") or "").upper() != V3_2_1_BODY_TEXT_HEX:
                errs.append(f"v3_2_1_body_text_hex_not_white:{vl.get('body_text_hex')!r}")
            sw = int(vl.get("stroke_width_px", -1))
            if not (V3_2_1_STROKE_WIDTH_RANGE_PX[0] <= sw <= V3_2_1_STROKE_WIDTH_RANGE_PX[1]):
                errs.append(f"v3_2_1_stroke_width_out_of_range:{sw}")
            sc_op = float(vl.get("scrim_max_opacity", -1.0))
            if not (V3_2_1_SCRIM_OPACITY_RANGE[0] <= sc_op <= V3_2_1_SCRIM_OPACITY_RANGE[1]):
                errs.append(f"v3_2_1_scrim_opacity_out_of_range:{sc_op}")
            if str(vl.get("cut6_url_hex") or "").upper() not in V3_2_1_CUT6_ALLOWED_BRIGHT_HEX:
                errs.append(f"v3_2_1_cut6_url_low_contrast:{vl.get('cut6_url_hex')!r}")
            if str(vl.get("cut6_disclaimer_hex") or "").upper() not in V3_2_1_CUT6_ALLOWED_BRIGHT_HEX:
                errs.append(f"v3_2_1_cut6_disclaimer_low_contrast:{vl.get('cut6_disclaimer_hex')!r}")
            if not str(vl.get("font_weight") or "").strip():
                errs.append("v3_2_1_font_weight_missing")

    if div_u == "TOM":
        c4 = spec_meta.get("tom_cut4_chart")
        if not isinstance(c4, dict):
            errs.append("v3_2_tom_cut4_chart_missing")
        else:
            if abs(float(c4.get("duration_sec", 0.0)) - V3_2_TOM_CUT4_DURATION_SEC) > 1e-6:
                errs.append(f"v3_2_tom_cut4_duration_mismatch:{c4.get('duration_sec')}")
            if str(c4.get("paper_bg") or "").upper() != V3_2_TOM_CUT4_PAPER_BG_HEX:
                errs.append(f"v3_2_tom_cut4_paper_bg_mismatch:{c4.get('paper_bg')}")
            if list(c4.get("x_bounds") or []) != list(V3_2_TOM_CUT4_X_BOUNDS):
                errs.append(f"v3_2_tom_cut4_x_bounds_mismatch:{c4.get('x_bounds')}")
            if int(c4.get("lr_diff_px", 99)) > V3_2_MAX_CENTER_DRIFT_PX:
                errs.append(f"v3_2_tom_cut4_lr_drift:{c4.get('lr_diff_px')}")
            if int(c4.get("tb_diff_px", 99)) > V3_2_MAX_CENTER_DRIFT_PX:
                errs.append(f"v3_2_tom_cut4_tb_drift:{c4.get('tb_diff_px')}")

    sub_lines = spec_meta.get("subtitle_lines")
    if isinstance(sub_lines, list) and sub_lines:
        joined = "\n".join(str(x) for x in sub_lines)
        ok_cp, cp_errs = check_v3_2_copy_hard_gate(div_u, joined, surface="youtube_desc")
        if not ok_cp:
            errs.extend(cp_errs)

    return (len(errs) == 0), errs


if __name__ == "__main__":
    # Self-test all 100 comment questions & Hard Gate fail-closed checks
    passed_q = 0
    for d in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        for idx in range(20):
            q = pick_rotating_comment_question(d, idx)
            ok_q, q_errs = is_valid_1vs2_question(d, q)
            assert ok_q, f"Failed 1vs2 question {d}[{idx}]: {q_errs} :: {q}"
            c = build_clean_social_comment(d, idx)
            ok, errs = check_promo_hard_gate(d, c, surface="youtube_comment")
            assert ok, f"Failed {d}[{idx}]: {errs}"
            passed_q += 1
        pub = compute_yt_publish_at_iso(d, seed_key="smoke")
        assert pub.endswith("Z") and "T" in pub, f"Bad publishAt: {pub}"

    # Directive #64 S / A / C VoC Classifier self-checks
    assert classify_voc_intent_grade("초3 딸이 1년 동안 4cm만 자랐는데 뼈나이 검사 비용 20만원 내기 전에 확인해야 할까요?", "KFK")["grade"] == "S"
    assert classify_voc_intent_grade("At age 62 with $800k in a 401(k), how much SGOV cash buffer vs bonds?", "TOM")["grade"] == "S"
    assert classify_voc_intent_grade("58歳で退職金1500万円、新NISAと個人向け国債の比率はどう考えればいいですか？", "GBA")["grade"] == "S"
    assert classify_voc_intent_grade("아이 잠들기 전 스마트폰 끄는 시간이 키 성장에 정말 영향이 있나요?", "KFK")["grade"] == "A"
    assert classify_voc_intent_grade("감사합니다 최고예요 🔥👏", "HERO")["grade"] == "C"
    assert classify_voc_intent_grade("Great video! Thanks!", "TOM")["grade"] == "C"
    assert classify_voc_intent_grade("Check out https://spam.example/promo", "TOM")["grade"] == "C"

    # Negative fail-closed tests
    bad_cases = [
        ("KFK", "오늘은 키 성장에 대해 알아보겠습니다.", "youtube_desc"),
        ("TOM", "Delve into this game-changer ETF!", "youtube_desc"),
        ("TOM", "This nuanced tapestry helps you embark on retirement.", "seo_article"),
        ("TOM", "It is not just cash, but calm peace of mind.", "seo_article"),
        ("TOM", "One — two — three — four em-dashes in one note.", "seo_article"),
        ("KFK", "이건 단순히 키가 아니라 자신감의 문제입니다.", "seo_article"),
        ("KFK", "첫째: 수면. 둘째: 단백질. 셋째: 운동.", "seo_article"),
        ("GBA", "単なる預金ではなく老後の防衛です。", "seo_article"),
        ("GBA", "結論として、米国株クオンツの買い時です。", "youtube_desc"),
        ("KFG", "Clinical diagnosis for Brain LQ 1:1 coaching.", "youtube_desc"),
        ("TOM", "Check https://truthofmarket.com/?utm_source=youtube&utm_campaign=x_SLOT_A", "youtube_comment"),
        ("HERO", "1\n00:00:00,000 --> 00:00:04,000\nhttps://paradise-hero.com 💚\n", "srt"),
    ]
    for d, bad, surf in bad_cases:
        ok, errs = check_promo_hard_gate(d, bad, surface=surf)
        assert not ok, f"Hard Gate FAILED to block bad case ({d}/{surf}): {bad}"

    # Pass-3 scrub_ai_slop() positive self-test (HTML-safe + zero residual slop)
    slop_html = (
        '<article><p>In today\'s fast-paced world, we delve into a nuanced tapestry — not just numbers, but calm — '
        'to unlock a game-changer plan — and embark on steady habits — every year.</p>'
        '<script>var keep = "delve — — —";</script></article>'
    )
    cleaned_en, rep_en = scrub_ai_slop(slop_html, lang="en", max_em_dashes=2, is_html=True)
    assert rep_en["passed_after_scrub"], f"EN scrub failed: {rep_en}"
    assert 'var keep = "delve — — —";' in cleaned_en, "HTML <script> was mutated!"

    slop_ko = "<p>이건 단순히 숫자가 아니라 습관입니다. 첫째, 일찍 자고 둘째, 잘 먹고 셋째, 기록하세요. 결론적으로 매우 중요합니다.</p>"
    cleaned_ko, rep_ko = scrub_ai_slop(slop_ko, lang="ko", max_em_dashes=2, is_html=True)
    assert rep_ko["passed_after_scrub"], f"KO scrub failed: {rep_ko}"

    slop_ja = "<p>単なる預金ではなく安心の設計です。徹底解説しました。いかがでしたでしょうか？</p>"
    cleaned_ja, rep_ja = scrub_ai_slop(slop_ja, lang="ja", max_em_dashes=2, is_html=True)
    assert rep_ja["passed_after_scrub"], f"JA scrub failed: {rep_ja}"

    # Negative Fail-Closed Lyric-Sync Hard Gate tests (unverified + copy-paste + vocal-free outro)
    bad_cat_copypaste = {
        "sync_verified": True,
        "songs": [
            {
                "song_id": f"s{i}",
                "sync_verified": True,
                "slices": [{
                    "slice_id": "chorus2", "start_sec": 119.0, "duration_sec": 34.0,
                    "vocal_end_rel_sec": 24.0, "min_cue_vocal_ratio": 0.8,
                    "cues": [[0.5, 8.2, "가사1", "가사2"], [8.3, 33.5, "무보컬후주가사", "차단대상"]],
                }],
            }
            for i in range(3)
        ],
    }
    ok_sync, sync_errs = check_hero_lyric_sync_catalog_gate(bad_cat_copypaste)
    assert not ok_sync, "Sync Hard Gate failed to block copy-paste + non-vocal outro catalog!"
    assert any("copypaste_template_detected" in e for e in sync_errs), f"Missing copypaste error: {sync_errs}"
    assert any("lyric_on_nonvocal_outro" in e for e in sync_errs), f"Missing nonvocal outro error: {sync_errs}"

    # Japanese & Korean TTS Preprocessor & Decimal Non-Split Unit Tests (2026-11-27 + Directive #61 JA Pronunciation Map)
    assert normalize_japanese_tts_text("2,000万円") == "2000万円"
    assert normalize_japanese_tts_text("1,200,000") == "1200000"
    assert normalize_japanese_tts_text("新NISAの1,800万円枠、利回り1.5%と指数3.7点。") == "しんニーサの1800万円枠、りまわり1点5%と指数3点7点。"
    assert "なりゆきちゅうもん" in normalize_japanese_tts_text("朝9時の成行注文は避けてください。")
    assert "しんニーサ" in normalize_japanese_tts_text("50代からの新NISA設計")
    ja_pipe_test = normalize_japanese_tts_text("50代・60代の新NISA｜半導体-36.8%（指数3.7）")
    for bad_ch in ("｜", "|", "・", "."):
        assert bad_ch not in ja_pipe_test, f"Banned TTS char {bad_ch!r} leaked in: {ja_pipe_test}"
    assert "50代と60代" in ja_pipe_test and "マイナス36点8%" in ja_pipe_test and "3点7" in ja_pipe_test, f"Unexpected JA TTS: {ja_pipe_test}"
    assert normalize_korean_tts_text("습도 50%·온도 20도｜수면체크") == "습도 50%, 온도 20도, 수면체크"
    # Directive #61 Fail-Closed Self-Checks (Gumroad 0건, Veo 3.1 35mm block, HERO zero-URL outro)
    assert not check_promo_hard_gate("TOM", "Grab our $19 guide on gumroad.com/l/test", surface="youtube_desc")[0]
    assert not check_veo31_prompt_hard_gate("Shot on 35mm Kodak Portra film stock", aspect_ratio="9:16")[0]
    assert check_veo31_prompt_hard_gate(
        "Quiet hallway door ajar with soft blue light on dark oak floor, full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers.",
        aspect_ratio="9:16",
    )[0]
    assert not HERO_SPOKEN_URL_FORBIDDEN_RE.search(HERO_DJ_OUTRO_SPOKEN_KO)
    assert clamp_flow_hook_duration_sec(3.5, {"max_hook_duration_sec": 2.2}) == 2.2
    ja_split = split_to_short_subtitle_lines("老後2,000万円問題、利回り1.5%と指数3.7点の現実。", lang="ja")
    assert any("2,000万円" in x for x in ja_split), f"2,000万円 was split! {ja_split}"
    assert any("1.5%" in x for x in ja_split), f"1.5% was split! {ja_split}"
    assert any("3.7" in x for x in ja_split), f"3.7 was split! {ja_split}"
    for d_cta, txt_cta in ENDING_CTA_BY_DIV.items():
        if d_cta == "TOM":
            # Standing Directive #70: TOM directs to clickable profile handle & first link
            assert "→" in txt_cta and "@TruthOfMarketUS" in txt_cta and "first link in profile" in txt_cta.lower(), (
                f"Expected Directive #70 profile-link CTA for TOM: {txt_cta}"
            )
        elif d_cta == "KFK":
            # 2026-12-07 Chairman Mandate: KFK uses explicit description/pinned-comment CTA (zero vague Naver search)
            assert txt_cta == KFK_ENDCARD_CTA_YT and "kidsfit.co.kr" in txt_cta, (
                f"Expected Chairman Mandate KFK end-card CTA: {txt_cta}"
            )
        else:
            assert "→" in txt_cta, f"Missing arrow CTA in {d_cta}: {txt_cta}"
            assert re.search(r"related\s*video|관련\s*동영상|関連動画", txt_cta, re.I), (
                f"Expected 1-tap Related Video arrow CTA for {d_cta}: {txt_cta}"
            )
    assert "관련 동영상" not in resolve_ending_cta_for_div("HERO", has_related_video=False)
    assert "관련 동영상" in resolve_ending_cta_for_div("HERO", has_related_video=True)
    assert resolve_ending_cta_for_div("KFK", has_related_video=True) == KFK_ENDCARD_CTA_YT

    # Standing Directive #74: HERO MFDS/표시광고법 Hard Filter + 3 Safe Hooks + 1-line FTC Disclosure
    for bad_hero in ("기침에 좋은 차", "목통증 개선 특효", "확실하게 해결합니다", "모두 해결!", "통증 완화", "시력 완화", "한정수량 마감임박"):
        assert not check_promo_hard_gate("HERO", bad_hero, surface="youtube_desc")[0], f"HERO MFDS filter missed: {bad_hero}"
    for hk in HERO_COMMERCE_SAFE_HOOKS_3:
        post_ok = build_hero_safe_commerce_post(hk, "따뜻한 겨울 준비물관에서 천천히 구경해 보세요.")
        assert validate_hero_commerce_promo_copy(post_ok, hook_key=hk)[0]
    assert not validate_hero_commerce_promo_copy(HERO_COMMERCE_SAFE_HOOKS_3["gift_compare"])[0], "Missing FTC disclosure must fail"

    # [PROMO-V3-2-FINAL-GO-01] Permanent v3.2 Hard Gate positive + negative self-tests
    assert is_flow_clip_permanently_excluded("W3_KFK_Q002.mp4")
    assert is_flow_clip_permanently_excluded("flow_vault/div_5/W3_KFK_Q002.mp4")
    assert not is_flow_clip_permanently_excluded("W3_KFK_Q007.mp4")
    good_kfk_v32 = {
        "standard_version": "v3.2",
        "opaque_card_boxes": 0,
        "fake_pill_ctas": 0,
        "middle_dots": 0,
        "locked_body_font_px": 46,
        "observed_all_cuts_body_font_sizes": [46],
        "max_line_width_px": 768,
        "max_lr_diff_px": 1,
        "disclaimer_cuts": [6],
        "de_ai_score": 0,
        "clips_used": ["W3_KFK_Q003.mp4", "W3_KFK_Q007.mp4"],
        "subtitle_lines": ["밤 10시 넘은 아이 방 문틈으로", "우리 아이 6개월 성장 속도 무료 확인"],
    }
    assert validate_v3_2_video_spec("KFK", good_kfk_v32)[0], "Valid KFK v3.2 spec must pass"
    bad_kfk_var_font = {**good_kfk_v32, "observed_all_cuts_body_font_sizes": [43, 46, 50]}
    assert not validate_v3_2_video_spec("KFK", bad_kfk_var_font)[0], "Variable font sizes must fail v3.2"
    bad_kfk_q002 = {**good_kfk_v32, "clips_used": ["W3_KFK_Q002.mp4"]}
    assert not validate_v3_2_video_spec("KFK", bad_kfk_q002)[0], "Banned W3_KFK_Q002.mp4 must fail v3.2"
    bad_kfk_box = {**good_kfk_v32, "opaque_card_boxes": 1}
    assert not validate_v3_2_video_spec("KFK", bad_kfk_box)[0], "Opaque card box must fail v3.2"
    bad_kfk_disc = {**good_kfk_v32, "disclaimer_cuts": [1, 2, 3, 4, 5, 6]}
    assert not validate_v3_2_video_spec("KFK", bad_kfk_disc)[0], "Cuts 1-5 disclaimer must fail v3.2"
    good_tom_v32 = {
        "standard_version": "v3.2",
        "opaque_card_boxes": 0,
        "fake_pill_ctas": 0,
        "middle_dots": 0,
        "locked_body_font_px": 42,
        "observed_all_cuts_body_font_sizes": [42],
        "max_line_width_px": 790,
        "max_lr_diff_px": 1,
        "disclaimer_cuts": [6],
        "de_ai_score": 0,
        "clips_used": ["W3_TOM_Q001.mp4", "W3_TOM_Q002.mp4"],
        "tom_cut4_chart": {"duration_sec": 2.7, "paper_bg": "#FAF8F4", "x_bounds": [110, 970], "lr_diff_px": 0, "tb_diff_px": 1},
        "subtitle_lines": ["Your 401(k) assumes 7% every year.", "Real bear markets don't."],
    }
    assert validate_v3_2_video_spec("TOM", good_tom_v32)[0], "Valid TOM v3.2 spec must pass"
    assert not check_v3_2_copy_hard_gate("KFK", "부모 키 평균 · 뼈나이")[0], "Middle dot must fail v3.2 copy gate"

    print(f"PROMO_HARD_GATE SELF-TEST PASS: {passed_q}/100 comments verified, {len(bad_cases)}/{len(bad_cases)} text + sync bad cases + JA/KO TTS & decimal + Directive #74 HERO MFDS + v3.2 hard lock tests PASS.")
