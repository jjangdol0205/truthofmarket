#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dream Company — Bottleneck-Targeted Autonomous Insight Crawler (STEP 1 & STEP 2)
================================================================================
Zero-owner-input, $0 paid-API autonomous CRO/Copywriting/Checkout/Monetization
insight crawler for all 5 divisions (TOM, KFG, GBA, HERO, KFK).

1. Reads live Cloudflare D1 AARRR/VOC metrics (+ local hq_5div_kpi_scorecard.json)
   to auto-select the sharpest active bottleneck mode:
     - MODE_CHECKOUT : checkout_click > 0 & paid_success == 0 (e.g. KFK 6 clicks -> 0 paid)
     - MODE_SIGNUP   : web_uv > 0 & signups == 0 (e.g. 5-div 103+ UV -> 0 signups)
     - MODE_TRAFFIC  : low /go/ clicks or low SEO indexed pages / UV (e.g. GBA 7 UV, 33p)
2. Absorbs optional Priority-0 Owner VIP drops from `inbox/insta_drops/` if present.
3. Crawls 4 zero-auth, legal, $0 public sources (NO unauthorized IG login scraping,
   NO card-news generation, NO paid LLM APIs):
     - Source A: marketingexamples.com (/landing-page, /copywriting, /sales, /retention)
     - Source B: baymard.com/blog (checkout abandonment, mobile UX, trust & form research)
     - Source C: hn.algolia.com JSON API (show_hn points>30 & ask_hn conversion/pricing)
     - Source D: lennysnewsletter.com/feed RSS + Y Combinator & Silicon Valley Girl
                 official YouTube XML feeds + docs/voice_of_8_ledger.md anchoring
4. Deduplicates URLs via `data/crawled_urls_seen.json`, strips external industry shells
   into sanctuary-safe Dream Company conversion mechanisms, and appends to
   `docs/insight_inbox.md` with status `PENDING` for the 08:15 KST Daily Kaizen Council.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_THIS_INSIGHT_DIR = Path(__file__).resolve().parent
# Prefer HQ root `cloud_automation` mirror first so git operations inside `1사업부` never break scheduled tasks
for _cand_cloud in (
    _THIS_INSIGHT_DIR.parent / "1사업부" / "cloud_automation",
    _THIS_INSIGHT_DIR.parent / "cloud_automation",
    _THIS_INSIGHT_DIR,
):
    if _cand_cloud.exists() and str(_cand_cloud) not in sys.path:
        sys.path.insert(0, str(_cand_cloud))

try:
    from promo_hard_gate import classify_voc_intent_grade as _phg_classify_voc_intent_grade  # noqa: E402
except Exception:
    _phg_classify_voc_intent_grade = None  # type: ignore[assignment]

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

DIV_ORDER = ("KFK", "TOM", "KFG", "GBA", "HERO")
DIV_LABELS = {
    "TOM": "1사업부(TOM)",
    "KFG": "2사업부(KFG)",
    "GBA": "3사업부(GBA)",
    "HERO": "4사업부(HERO)",
    "KFK": "5사업부(KFK)",
}

# Sanctuary forbidden terms that MUST NEVER appear in proposed insights
FORBIDDEN_SANCTUARY_PATTERNS = [
    r"최저가",
    r"특가",
    r"할인율",
    r"폭탄세일",
    r"lemonsqueezy",
    r"황영웅",
    r"guaranteed\s+return",
    r"buy/sell\s+signal",
    r"clinical\s+diagnosis",
    r"price\s+cut|할인\s*쿠폰\s*발행",
    r"(?:7|14)일\s*(?:미열람\s*)?환불|환불\s*고지|refund\s*policy",
]

# Source D verified public RSS / YouTube XML feeds ($0, zero-auth)
# Directive #56 Safety Pin #5: 7 S-Tier Whitelist YouTube channels + Lenny/YC/SVG
SOURCE_D_FEEDS = [
    ("lenny_rss", "https://www.lennysnewsletter.com/feed"),
    ("yc_youtube", "https://www.youtube.com/feeds/videos.xml?channel_id=UCcefcZRL2oaA_uBNeo5UOWg"),
    ("svg_youtube", "https://www.youtube.com/feeds/videos.xml?channel_id=UCiq1FIgtEK7LRAOB1JXTPig"),
    ("starter_story_yt", "https://www.youtube.com/feeds/videos.xml?channel_id=UChhw6DlKKTQ9mYSpTfXUYqA"),
    ("greg_isenberg_yt", "https://www.youtube.com/feeds/videos.xml?channel_id=UCPjNBjflYl0-HQtUvOx0Ibw"),
    ("alex_hormozi_yt", "https://www.youtube.com/feeds/videos.xml?channel_id=UCUyDOdBWhC1MCxEjC46d-zw"),
    ("niche_pursuits_yt", "https://www.youtube.com/feeds/videos.xml?channel_id=UCLZ6-13n1-IzVGCSNYP_CSw"),
    ("yunjadong_yt", "https://www.youtube.com/feeds/videos.xml?channel_id=UCYg51KBo-UcA4QILcYl5LEw"),
    ("jangpm_yt", "https://www.youtube.com/feeds/videos.xml?channel_id=UCSkpTOEl_zW6b4Y7M_Prefg"),
    ("builder_josh_yt", "https://www.youtube.com/feeds/videos.xml?channel_id=UCxj3eVTAv9KLdrowXcuCFDQ"),
]

# Directive #56 Anti-BS Blacklist (guru hype / untested no-code wrapper bait / spam auto-blogging)
YOUTUBE_BLACKLIST_CHANNEL_IDS = {
    "UCde0vB0fTwC8AT3sJofFV0w",  # Mikey No Code (95% BS bait-and-switch audited 2026-12-05)
}
YOUTUBE_BS_TITLE_PATTERNS = [
    r"base\s*44",
    r"without\s+testing",
    r"5분\s*만에\s*월\s*[0-9]+억",
    r"하루\s*10분\s*월\s*천만",
    r"무조건\s*대박",
    r"auto[\s-]*publish\s+ai\s+blog",
]

# Mode keyword scoring weights
MODE_KEYWORDS: Dict[str, Dict[str, int]] = {
    "MODE_CHECKOUT": {
        "checkout": 8,
        "cart abandonment": 10,
        "abandonment": 8,
        "abandoned cart": 9,
        "payment": 6,
        "conversion": 5,
        "pricing": 6,
        "price": 4,
        "objection": 7,
        "trust": 6,
        "friction": 7,
        "preview": 5,
        "sample": 5,
        "guarantee": 4,
        "form": 5,
        "mobile": 4,
        "buy": 4,
        "sales": 4,
        "credit card": 4,
        "first customer": 6,
        "revenue": 5,
    },
    "MODE_SIGNUP": {
        "email": 9,
        "subscriber": 9,
        "subscribers": 9,
        "newsletter": 8,
        "signup": 9,
        "sign up": 9,
        "landing page": 8,
        "landing-page": 8,
        "cta": 8,
        "warmth": 6,
        "social proof": 7,
        "headline": 6,
        "copywriting": 6,
        "promise": 6,
        "opt-in": 8,
        "lead": 5,
        "conversion": 5,
        "above the fold": 7,
        "first time": 5,
        "retention": 5,
    },
    "MODE_TRAFFIC": {
        "seo": 9,
        "youtube": 8,
        "hook": 8,
        "organic": 7,
        "traffic": 7,
        "distribution": 7,
        "growth": 6,
        "viral": 5,
        "click": 6,
        "headline": 6,
        "title": 5,
        "retention": 6,
        "share": 5,
        "search": 6,
    },
}

# Business/CRO relevance filter so off-topic HN/YT tech items are ignored (EN + KR)
CRO_BUSINESS_SIGNAL_WORDS = (
    "checkout", "cart", "abandon", "conversion", "landing", "email", "subscriber",
    "newsletter", "signup", "sign-up", "cta", "copywriting", "pricing", "price",
    "customer", "sales", "retention", "onboarding", "funnel", "ux", "form",
    "trust", "revenue", "monetiz", "growth", "seo", "product", "objection",
    "social proof", "first 100", "first 50", "first customer", "headline", "hook",
    "calculator", "free tool", "claude code", "agent", "autoresearch",
    "전환", "래피드", "크몽", "상세페이지", "랜딩", "수익", "매출", "자동화",
    "에이전트", "클로드", "항해일지", "오토리서치", "하네스", "쇼핑커넥트",
    "수익정지", "계산기", "트래픽", "마케팅", "구독", "이메일", "모객",
)

# Voice of 8 anchoring map (ensures compatibility with @devil-critic Voice-of-8 gate)
VOICE_ANCHORS = {
    "KFK": {
        "MODE_CHECKOUT": "voice_of_8_ledger #KFK-1(뼈나이·피검사 15~25만 원 부담 전 사전 판별) · #KFK-6(과잉진료 경계·객관 수치 선확인)",
        "MODE_SIGNUP": "voice_of_8_ledger #KFK-2(뼈나이 2살 빠름 충격) · #KFK-5(1년 성장속도 정상 여부 판별)",
        "MODE_TRAFFIC": "voice_of_8_ledger #KFK-3(초등 딸 가슴 멍울·성조숙증 불안) · #KFK-4(형제 키 차이)",
    },
    "TOM": {
        "MODE_CHECKOUT": "voice_of_8_ledger #TOM-3(하락장 >15% 매도중단 규칙) · #TOM-8(패닉 방지 1장 매뉴얼)",
        "MODE_SIGNUP": "voice_of_8_ledger #TOM-1(은퇴 직후 5년 폭락장 SORR 공포) · #TOM-2(SGOV 현금 쿠션 몇 년치)",
        "MODE_TRAFFIC": "voice_of_8_ledger #TOM-6(반도체 비중 리밸런싱) · #TOM-7(3.5~4% SWR 생활비 가드레일)",
    },
    "KFG": {
        "MODE_CHECKOUT": "voice_of_8_ledger #KFG-3(소아과 15분 진료 질문 체크리스트) · #KFG-7(뼈나이 X-ray 해석)",
        "MODE_SIGNUP": "voice_of_8_ledger #KFG-1(검진 키 백분위 급락 혼란) · #KFG-4(집에서 12개월 성장속도 추적)",
        "MODE_TRAFFIC": "voice_of_8_ledger #KFG-5(편식·단백질) · #KFG-6(취침시간·수면 루틴)",
    },
    "GBA": {
        "MODE_CHECKOUT": "voice_of_8_ledger #GBA-4(2할 폭락 시 매도정지·국채 쿠션 룰) · #GBA-6(SBI/라쿠텐 매도순서)",
        "MODE_SIGNUP": "voice_of_8_ledger #GBA-1(50·60대 폭락 시 狼狽売り 공포) · #GBA-2(新NISA vs 개인향국채 비율)",
        "MODE_TRAFFIC": "voice_of_8_ledger #GBA-3(65세 출구전략 정액 vs 정률) · #GBA-8(50·60대 新NISA 10년 착지)",
    },
    "HERO": {
        "MODE_CHECKOUT": "voice_of_8_ledger #HERO-8(꽃고무신·손밥 추억 공유·준비물관 안심)",
        "MODE_SIGNUP": "voice_of_8_ledger #HERO-1(어머니 주름살 그리움) · #HERO-6(밤잠 설칠 때 15분 라디오 말벗)",
        "MODE_TRAFFIC": "voice_of_8_ledger #HERO-2(어머니께 못한 말) · #HERO-4(고향 초가집 향수)",
    },
}


def resolve_repo_root() -> Path:
    """Resolve root cleanly whether run from D:\\드림컴퍼니\\scripts or 1사업부\\cloud_automation."""
    here = Path(__file__).resolve()
    # Case 1: D:\드림컴퍼니\scripts\insight_crawler.py
    if here.parent.name == "scripts" and (here.parent.parent / "docs").exists():
        return here.parent.parent
    # Case 2: D:\드림컴퍼니\1사업부\cloud_automation\insight_crawler.py (or GHA checkout root)
    if here.parent.name == "cloud_automation":
        cand_parent = here.parent.parent
        # If running on Windows inside D:\드림컴퍼니\1사업부\cloud_automation, prefer 1사업부 in GHA or root when --root passed
        return cand_parent
    return Path.cwd()


def load_secret_value(key: str) -> str:
    val = os.environ.get(key, "").strip()
    if val:
        return val
    # Try local hq_env_loader if available
    for scripts_dir in (Path(r"D:\드림컴퍼니\scripts"), resolve_repo_root() / "scripts"):
        loader = scripts_dir / "hq_env_loader.py"
        if loader.exists():
            try:
                if str(scripts_dir) not in sys.path:
                    sys.path.insert(0, str(scripts_dir))
                from hq_env_loader import get_secret  # type: ignore
                got = get_secret(key)
                if got:
                    return str(got).strip()
            except Exception:
                pass
    return ""


def normalize_url(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return ""
    parsed = urllib.parse.urlsplit(u)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path.rstrip("/") or "/"
    # Drop noisy utm params while keeping meaningful id/query params (e.g., HN ?id=...)
    q_pairs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
        if not k.lower().startswith("utm_") and k.lower() not in ("ref", "source")
    ]
    query = urllib.parse.urlencode(sorted(q_pairs))
    return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))


def http_get_text(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 15) -> Tuple[int, str]:
    req_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read().decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as e:
        return int(e.code), ""
    except Exception:
        return 0, ""


def strip_html_tags(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def extract_article_metadata(page_html: str) -> Dict[str, Any]:
    """Extract clean title, meta description, and top substantive paragraphs from HTML."""
    title_m = re.search(r"<title[^>]*>(.*?)</title>", page_html, flags=re.S | re.I)
    title = strip_html_tags(title_m.group(1)) if title_m else ""
    title = re.sub(r"\s*[|–—-]\s*(Marketing Examples|Baymard.*|Baymard Institute)$", "", title, flags=re.I).strip()

    desc = ""
    for pat in (
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
    ):
        dm = re.search(pat, page_html, flags=re.I)
        if dm and dm.group(1).strip():
            desc = html.unescape(dm.group(1)).strip()
            break

    # Extract meaningful body paragraphs (> 55 chars, skip nav/cookie boilerplate)
    raw_paras = re.findall(r"<p[^>]*>(.*?)</p>", page_html, flags=re.S | re.I)
    paras: List[str] = []
    skip_words = ("cookie", "privacy policy", "subscribe to", "all rights reserved", "javascript", "accept all")
    for rp in raw_paras:
        t = strip_html_tags(rp)
        tl = t.lower()
        if len(t) >= 55 and not any(sw in tl for sw in skip_words):
            paras.append(t)
        if len(paras) >= 5:
            break

    # Extract notable statistics / concrete numbers for mechanism extraction
    corpus = " ".join([title, desc] + paras)
    stats = re.findall(r"\b\d{1,3}(?:\.\d+)?%|\b\d+x\b|\b\d+\s*(?:seconds|steps|fields|reasons|percent)\b", corpus, flags=re.I)
    return {
        "title": title,
        "description": desc,
        "paragraphs": paras,
        "stats": list(dict.fromkeys(stats))[:5],
    }


def check_sanctuary_safe(text: str) -> Tuple[bool, List[str]]:
    hits: List[str] = []
    for pat in FORBIDDEN_SANCTUARY_PATTERNS:
        if re.search(pat, text, flags=re.I):
            hits.append(pat)
    return (len(hits) == 0), hits


# ---------------------------------------------------------------------------
# STEP 1A: Bottleneck Auto-Targeting from Live D1 + Local Scorecard
# ---------------------------------------------------------------------------
def load_live_kpi_state(root: Path) -> Dict[str, Dict[str, Any]]:
    """Combine live D1 AARRR + VOC metrics with local hq_5div_kpi_scorecard.json."""
    state: Dict[str, Dict[str, Any]] = {
        div: {
            "web_uv": 0,
            "signups": 0,
            "checkout_clicks": 0,
            "paid_orders": 0,
            "go_clicks": 0,
            "yt_views": 0,
            "seo_pages": 0,
            "voc_external": 0,
            "source": "default",
        }
        for div in DIV_ORDER
    }

    # 1. Local scorecard baseline (strictly scoped to caller-supplied root; zero silent prod fallback)
    scorecard_paths = [
        root / "data" / "hq_5div_kpi_scorecard.json",
    ]
    for sp in scorecard_paths:
        if sp.exists():
            try:
                sc = json.loads(sp.read_text(encoding="utf-8"))
                divs = sc.get("divisions") or {}
                for div in DIV_ORDER:
                    d = divs.get(div) or {}
                    snap = d.get("live_snapshot") or {}
                    lead = snap.get("leading") or {}
                    mid = snap.get("mid_funnel") or {}
                    lag = snap.get("lagging") or {}
                    state[div]["web_uv"] = int(lead.get("web_uv_total", 0) or 0)
                    state[div]["yt_views"] = int(lead.get("youtube_total_views", 0) or 0)
                    state[div]["seo_pages"] = int(lead.get("seo_discovered_pages", 0) or 0)
                    state[div]["signups"] = int(
                        mid.get("effective_club_members", mid.get("club_members_total", 0)) or 0
                    )
                    state[div]["voc_external"] = int(mid.get("voc_external_total", 0) or 0)
                    state[div]["checkout_clicks"] = int(
                        lag.get("latpeed_ebook_paid_clicks_total")
                        or lag.get("checkout_or_affiliate_clicks_total")
                        or lag.get("paid_click_total")
                        or lag.get("checkout_click_total")
                        or 0
                    )
                    state[div]["paid_orders"] = int(lag.get("paid_orders_total", 0) or 0)
                    state[div]["source"] = "local_scorecard"
                break
            except Exception:
                pass

    # 2. Live Cloudflare D1 overlay (authoritative pure-external numbers)
    tok = load_secret_value("WATCHDOG_ADMIN_TOKEN")
    if tok:
        st, body = http_get_text(
            "https://api.truthofmarket.com/api/admin/aarrr-summary?days=30",
            headers={"Authorization": f"Bearer {tok}", "User-Agent": "DreamCompany-InsightCrawler/1.0"},
            timeout=15,
        )
        if st == 200 and body:
            try:
                j = json.loads(body)
                divs_d1 = j.get("divisions") or j.get("by_div") or {}
                for div in DIV_ORDER:
                    row = divs_d1.get(div) or {}
                    if not row:
                        continue
                    acq = row.get("acquisition") or {}
                    act = row.get("activation") or {}
                    rev = row.get("revenue") or {}
                    ref = row.get("referral") or {}
                    uv = int(acq.get("unique_visitors") or row.get("uv") or row.get("unique_visitors") or 0)
                    su = int(act.get("signups_window") or act.get("crm_active_total") or row.get("signup") or 0)
                    cc = int(rev.get("checkout_clicks") or row.get("checkout_click") or row.get("paid_click") or 0)
                    po = int(rev.get("paid_buyers_active") or row.get("paid_success") or row.get("paid_orders") or 0)
                    gc = int(ref.get("referred_visitors") or row.get("go_clicks") or 0)
                    if uv > 0:
                        state[div]["web_uv"] = max(state[div]["web_uv"], uv)
                    state[div]["signups"] = max(state[div]["signups"], su)
                    state[div]["checkout_clicks"] = max(state[div]["checkout_clicks"], cc)
                    state[div]["paid_orders"] = max(state[div]["paid_orders"], po)
                    state[div]["go_clicks"] = max(state[div]["go_clicks"], gc)
                    state[div]["source"] = "d1_live+scorecard"
            except Exception:
                pass

        st_v, body_v = http_get_text(
            "https://api.truthofmarket.com/api/admin/voc-summary?days=30",
            headers={"Authorization": f"Bearer {tok}", "User-Agent": "DreamCompany-InsightCrawler/1.0"},
            timeout=12,
        )
        if st_v == 200 and body_v:
            try:
                jv = json.loads(body_v)
                vdivs = jv.get("divisions") or {}
                for div in DIV_ORDER:
                    if div in vdivs:
                        state[div]["voc_external"] = int(vdivs[div].get("external_total", 0) or 0)
            except Exception:
                pass

    return state


def detect_bottleneck_modes(kpi_state: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Classify active bottleneck modes across the 5 divisions in priority order."""
    checkout_divs: List[str] = []
    signup_divs: List[str] = []
    traffic_divs: List[str] = []
    total_uv = 0
    total_signups = 0
    total_cc = 0
    total_paid = 0

    for div in DIV_ORDER:
        m = kpi_state.get(div) or {}
        uv = int(m.get("web_uv", 0))
        su = int(m.get("signups", 0))
        cc = int(m.get("checkout_clicks", 0))
        po = int(m.get("paid_orders", 0))
        seo = int(m.get("seo_pages", 0))
        yt = int(m.get("yt_views", 0))
        gc = int(m.get("go_clicks", 0))

        total_uv += uv
        total_signups += su
        total_cc += cc
        total_paid += po

        if cc > 0 and po == 0:
            checkout_divs.append(div)
        if uv > 0 and su == 0:
            signup_divs.append(div)
        if (uv <= 10 and (seo <= 50 or (yt >= 200 and gc < 5))) or uv == 0:
            traffic_divs.append(div)

    ordered_modes: List[str] = []
    if checkout_divs:
        ordered_modes.append("MODE_CHECKOUT")
    if signup_divs or (total_uv > 0 and total_signups == 0):
        ordered_modes.append("MODE_SIGNUP")
    if traffic_divs:
        ordered_modes.append("MODE_TRAFFIC")
    if not ordered_modes:
        ordered_modes = ["MODE_CHECKOUT", "MODE_SIGNUP", "MODE_TRAFFIC"]

    return {
        "primary_mode": ordered_modes[0],
        "active_modes": ordered_modes,
        "mode_targets": {
            "MODE_CHECKOUT": checkout_divs or ["KFK"],
            "MODE_SIGNUP": signup_divs or list(DIV_ORDER),
            "MODE_TRAFFIC": traffic_divs or ["GBA"],
        },
        "totals": {
            "web_uv": total_uv,
            "signups": total_signups,
            "checkout_clicks": total_cc,
            "paid_orders": total_paid,
        },
    }


# ---------------------------------------------------------------------------
# Priority 0 Auxiliary VIP Track (Owner Drops in inbox/insta_drops/)
# ---------------------------------------------------------------------------
def scan_owner_vip_drops(root: Path, seen_urls: Dict[str, Any]) -> List[Dict[str, Any]]:
    drops: List[Dict[str, Any]] = []
    inbox_dirs = [root / "inbox" / "insta_drops", root / "inbox" / "gmail_insights"]
    for d in inbox_dirs:
        if not d.exists() or not d.is_dir():
            continue
        for fp in sorted(d.iterdir()):
            if not fp.is_file() or fp.name.lower() in ("readme.md", ".gitkeep"):
                continue
            key = f"owner-drop://{d.name}/{fp.name}"
            if key in seen_urls:
                continue
            snippet = ""
            if fp.suffix.lower() in (".txt", ".md", ".json"):
                snippet = fp.read_text(encoding="utf-8", errors="ignore").strip()[:400]
            else:
                snippet = f"오너 드롭 미디어({fp.name}, {fp.stat().st_size:,}B) — 08:15 카이젠 위원회 0순위 검토"
            drops.append(
                {
                    "source": "VIP_OWNER_DROP",
                    "url": key,
                    "norm_url": key,
                    "title": f"[오너 0순위 특급 드롭] {fp.stem}",
                    "description": snippet,
                    "paragraphs": [snippet] if snippet else [],
                    "stats": [],
                    "priority_bonus": 100,
                }
            )
    return drops


# ---------------------------------------------------------------------------
# 4 Public $0 Crawlers (Source A / B / C / D)
# ---------------------------------------------------------------------------
def crawl_source_a_marketing_examples(seen_urls: Dict[str, Any], max_fetch: int = 8) -> List[Dict[str, Any]]:
    """Source A: marketingexamples.com (/landing-page, /copywriting, /sales, /retention)."""
    categories = ("landing-page", "sales", "copywriting", "retention")
    candidate_paths: List[str] = []
    for cat in categories:
        st, body = http_get_text(f"https://marketingexamples.com/{cat}")
        if st != 200 or not body:
            continue
        found = re.findall(r'href="(/(?:landing-page|copywriting|sales|retention|conversion)/[a-z0-9\-]+)"', body)
        for p in found:
            if p not in candidate_paths:
                candidate_paths.append(p)

    # Prioritize high-signal CRO URL slugs before fetching full HTML (keeps bandwidth ultra-light)
    high_signal_slugs = (
        "email-subscribers", "abandoned-cart", "cta-warmth", "cta", "ahrefs-social-proof",
        "newsletter-signup-flow", "guide", "conversion", "promise", "customers", "labels",
        "advice-email", "convert-kit", "blinkist", "email-segmentation",
    )
    candidate_paths.sort(
        key=lambda p: next((i for i, hs in enumerate(high_signal_slugs) if hs in p), 999)
    )

    items: List[Dict[str, Any]] = []
    fetched = 0
    for path in candidate_paths:
        if fetched >= max_fetch:
            break
        full_url = f"https://marketingexamples.com{path}"
        nurl = normalize_url(full_url)
        if nurl in seen_urls:
            continue
        st, page_html = http_get_text(full_url)
        if st != 200 or not page_html:
            continue
        fetched += 1
        meta = extract_article_metadata(page_html)
        if not meta["title"]:
            continue
        items.append(
            {
                "source": "source_a_marketingexamples",
                "url": full_url,
                "norm_url": nurl,
                "title": meta["title"],
                "description": meta["description"],
                "paragraphs": meta["paragraphs"],
                "stats": meta["stats"],
                "priority_bonus": 12,
            }
        )
    return items


def crawl_source_b_baymard(seen_urls: Dict[str, Any], max_fetch: int = 8) -> List[Dict[str, Any]]:
    """Source B: baymard.com/blog — empirical checkout abandonment & mobile UX research."""
    st, body = http_get_text("https://baymard.com/blog")
    if st != 200 or not body:
        return []
    raw_hrefs = re.findall(r'href="(/blog/[a-z0-9\-]+)"', body)
    # Deduplicate preserving order; drop non-article hubs
    skip_slugs = {"/blog/knowledge-hub", "/blog/page", "/blog/category"}
    paths: List[str] = []
    for h in raw_hrefs:
        if h in skip_slugs or h in paths:
            continue
        paths.append(h)

    checkout_slug_hints = (
        "cart-abandonment", "checkout", "conversion", "form", "mobile",
        "payment", "credit-card", "trust", "digital-services", "pricing", "summary",
    )
    paths.sort(
        key=lambda p: next((i for i, k in enumerate(checkout_slug_hints) if k in p), 999)
    )

    items: List[Dict[str, Any]] = []
    fetched = 0
    for path in paths:
        if fetched >= max_fetch:
            break
        full_url = f"https://baymard.com{path}"
        nurl = normalize_url(full_url)
        if nurl in seen_urls:
            continue
        st2, page_html = http_get_text(full_url)
        if st2 != 200 or not page_html:
            continue
        fetched += 1
        meta = extract_article_metadata(page_html)
        if not meta["title"]:
            continue
        items.append(
            {
                "source": "source_b_baymard",
                "url": full_url,
                "norm_url": nurl,
                "title": meta["title"],
                "description": meta["description"],
                "paragraphs": meta["paragraphs"],
                "stats": meta["stats"],
                "priority_bonus": 15,
            }
        )
    return items


def crawl_source_c_hacker_news(seen_urls: Dict[str, Any], max_items: int = 8) -> List[Dict[str, Any]]:
    """Source C: Hacker News free Algolia JSON API (show_hn points>30 + ask_hn CRO/pricing)."""
    endpoints = [
        "https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&numericFilters=points>30&hitsPerPage=15",
        "https://hn.algolia.com/api/v1/search?query=landing%20page%20conversion&tags=ask_hn&numericFilters=points>20&hitsPerPage=8",
        "https://hn.algolia.com/api/v1/search?query=first%20customers&tags=ask_hn&numericFilters=points>25&hitsPerPage=8",
        "https://hn.algolia.com/api/v1/search?query=SaaS%20pricing&tags=ask_hn&numericFilters=points>25&hitsPerPage=8",
    ]
    items: List[Dict[str, Any]] = []
    for ep in endpoints:
        st, body = http_get_text(ep)
        if st != 200 or not body:
            continue
        try:
            data = json.loads(body)
        except Exception:
            continue
        for hit in data.get("hits") or []:
            title = (hit.get("title") or "").strip()
            story_text = strip_html_tags(hit.get("story_text") or "")
            oid = str(hit.get("objectID") or "").strip()
            hn_url = f"https://news.ycombinator.com/item?id={oid}" if oid else (hit.get("url") or "")
            if not title or not hn_url:
                continue
            combined_l = f"{title} {story_text}".lower()
            if not any(sig in combined_l for sig in CRO_BUSINESS_SIGNAL_WORDS):
                continue
            nurl = normalize_url(hn_url)
            if nurl in seen_urls or any(it["norm_url"] == nurl for it in items):
                continue
            pts = int(hit.get("points") or 0)
            cmts = int(hit.get("num_comments") or 0)
            items.append(
                {
                    "source": "source_c_hn_algolia",
                    "url": hn_url,
                    "norm_url": nurl,
                    "title": title,
                    "description": f"HN {pts}pts/{cmts} comments — {story_text[:220] or title}",
                    "paragraphs": [story_text[:320]] if story_text else [title],
                    "stats": [f"{pts}pts", f"{cmts}comments"],
                    "priority_bonus": 6 if pts >= 80 else 3,
                }
            )
            if len(items) >= max_items:
                return items
    return items


def is_youtube_bs_blacklisted(title: str, desc: str = "", channel_id: str = "") -> bool:
    """Reject known guru-hype channels or BS spam title patterns (Directive #56)."""
    if channel_id and channel_id in YOUTUBE_BLACKLIST_CHANNEL_IDS:
        return True
    blob = f"{title} {desc}".lower()
    return any(re.search(pat, blob, flags=re.I) for pat in YOUTUBE_BS_TITLE_PATTERNS)


def fetch_youtube_transcript_throttled(video_url: str, max_chars: int = 1500) -> str:
    """Safely fetch YouTube KO/EN transcript excerpt ($0, zero bypass, graceful fallback on rate-limit)."""
    m = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", video_url or "")
    if not m:
        return ""
    vid = m.group(1)
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore
        api = YouTubeTranscriptApi()
        fetched = api.fetch(vid, languages=["ko", "en"])
        joined = " ".join((getattr(s, "text", "") or "").strip() for s in fetched)
        joined = re.sub(r"\s+", " ", joined).strip()
        return joined[:max_chars]
    except Exception:
        return ""


def crawl_source_d_feeds(
    seen_urls: Dict[str, Any],
    max_per_feed: int = 4,
    max_transcripts_per_run: int = 2,
) -> List[Dict[str, Any]]:
    """Source D: Lenny's Newsletter RSS + 7 S-Tier Whitelist + YC/SVG YouTube XML (with throttled transcript v2)."""
    items: List[Dict[str, Any]] = []
    transcripts_fetched = 0
    for feed_name, feed_url in SOURCE_D_FEEDS:
        st, xml_body = http_get_text(feed_url)
        if st != 200 or not xml_body:
            continue
        count = 0
        ch_m = re.search(r"channel_id=([A-Za-z0-9_-]+)", feed_url)
        feed_channel_id = ch_m.group(1) if ch_m else ""
        try:
            root_el = ET.fromstring(xml_body)
        except Exception:
            continue

        # Handle RSS <item> and Atom <entry>
        entries = root_el.findall(".//item")
        is_atom = False
        if not entries:
            entries = root_el.findall(".//{http://www.w3.org/2005/Atom}entry")
            is_atom = True

        for ent in entries:
            if count >= max_per_feed:
                break
            if is_atom:
                t_el = ent.find("{http://www.w3.org/2005/Atom}title")
                l_el = ent.find("{http://www.w3.org/2005/Atom}link")
                d_el = ent.find("{http://search.yahoo.com/mrss/}group/{http://search.yahoo.com/mrss/}description")
                title = (t_el.text or "").strip() if t_el is not None else ""
                link = (l_el.attrib.get("href") or "").strip() if l_el is not None else ""
                desc = strip_html_tags(d_el.text or "")[:360] if d_el is not None else ""
            else:
                t_el = ent.find("title")
                l_el = ent.find("link")
                d_el = ent.find("description")
                title = strip_html_tags(t_el.text or "") if t_el is not None else ""
                link = (l_el.text or "").strip() if l_el is not None else ""
                desc = strip_html_tags(d_el.text or "")[:360] if d_el is not None else ""

            if not title or not link:
                continue
            if is_youtube_bs_blacklisted(title, desc, feed_channel_id):
                continue
            combined_l = f"{title} {desc}".lower()
            if not any(sig in combined_l for sig in CRO_BUSINESS_SIGNAL_WORDS):
                continue
            nurl = normalize_url(link)
            if nurl in seen_urls or any(it["norm_url"] == nurl for it in items):
                continue

            paras = [desc] if desc else []
            stats: List[str] = []
            # Throttled YouTube full-transcript enrichment (max 2/run to never trigger burst 429)
            if "youtube.com/watch" in link and transcripts_fetched < max_transcripts_per_run:
                tr_excerpt = fetch_youtube_transcript_throttled(link, max_chars=1500)
                if tr_excerpt:
                    transcripts_fetched += 1
                    paras.append(tr_excerpt)
                    stats = list(
                        dict.fromkeys(
                            re.findall(
                                r"\b\d{1,3}(?:\.\d+)?%|\$\d[\d,\.]*[kKmM]?|\d[\d,]*만\s*원",
                                f"{title} {desc} {tr_excerpt}",
                            )
                        )
                    )[:5]

            items.append(
                {
                    "source": f"source_d_{feed_name}",
                    "url": link,
                    "norm_url": nurl,
                    "title": title,
                    "description": desc or title,
                    "paragraphs": paras,
                    "stats": stats,
                    "priority_bonus": 6 if feed_name.endswith("_yt") else 5,
                }
            )
            count += 1
    return items


# ---------------------------------------------------------------------------
# STEP 2: Bottleneck Classification & Mechanism Translation (Dream Company Fit)
# ---------------------------------------------------------------------------
def score_and_classify_item(item: Dict[str, Any], bottleneck_info: Dict[str, Any]) -> Dict[str, Any]:
    """Score candidate against active bottleneck modes and pick best matching mode."""
    corpus = " ".join(
        [item.get("title", ""), item.get("description", ""), item.get("url", "")]
        + list(item.get("paragraphs") or [])[:2]
    ).lower()

    mode_scores: Dict[str, int] = {}
    for mode, kw_map in MODE_KEYWORDS.items():
        s = 0
        for kw, wt in kw_map.items():
            if kw in corpus:
                s += wt
        mode_scores[mode] = s

    # Boost active primary & secondary bottleneck modes
    active_modes: List[str] = bottleneck_info.get("active_modes") or ["MODE_CHECKOUT", "MODE_SIGNUP"]
    for idx, m in enumerate(active_modes):
        mode_scores[m] = mode_scores.get(m, 0) + (8 if idx == 0 else 4)

    # Strong domain-source affinity (Baymard -> checkout, MarketingExamples email/LP -> signup)
    src = item.get("source", "")
    url_l = item.get("url", "").lower()
    if src == "source_b_baymard" or "abandoned-cart" in url_l or "checkout" in url_l or "pricing" in url_l:
        mode_scores["MODE_CHECKOUT"] += 10
    if "email-subscribers" in url_l or "newsletter-signup" in url_l or "cta-warmth" in url_l or "social-proof" in url_l:
        mode_scores["MODE_SIGNUP"] += 10

    best_mode = max(mode_scores, key=lambda k: mode_scores[k])
    total_score = mode_scores[best_mode] + int(item.get("priority_bonus", 0))
    return {
        **item,
        "bottleneck_mode": best_mode,
        "score": total_score,
        "mode_scores": mode_scores,
    }


def translate_to_dream_company_mechanism(scored_item: Dict[str, Any], bottleneck_info: Dict[str, Any]) -> Dict[str, str]:
    """Strip external industry shell and synthesize concrete, sanctuary-safe Dream Company mechanism."""
    mode = scored_item["bottleneck_mode"]
    url = scored_item["url"]
    url_l = url.lower()
    title = scored_item["title"]
    desc = scored_item.get("description", "")
    paras = scored_item.get("paragraphs") or []
    stats = scored_item.get("stats") or []
    stats_str = f" (원문 근거: {', '.join(stats[:3])})" if stats else ""
    targets = bottleneck_info.get("mode_targets") or {}

    # Identify exact mechanism pattern from the real crawled content
    if "cart-abandonment" in url_l or "abandon" in f"{title} {desc}".lower():
        target_div = (targets.get("MODE_CHECKOUT") or ["KFK"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div]["MODE_CHECKOUT"]
        mechanism = (
            f"결제 직전 이탈 원인의 다수는 '예상치 못한 추가 조건·복잡한 절차·신뢰 미확보'{stats_str}. "
            f"가격·결제창·약관/환불 성역은 그대로 두고 버튼 직상에 ① 결제 즉시 열람 가능 안내, "
            f"② 결제 전 2페이지 무료 샘플 PDF 선확인 동선으로만 안심 문구를 제한 배치해 결제 망설임을 제거 (근거: {anchor})"
        )
        apply_target = (
            f"{target_label} 웹 퍼널 결제 CTA 직상단 안심 문구('결제 즉시 열람 가능 + 결제 전 2페이지 무료 샘플 PDF 선확인' 한정 · 약관/환불 문구 변경 0건)"
        )
    elif "doubles-checkout" in url_l or ("checkout" in url_l and "baymard" in url_l):
        target_div = (targets.get("MODE_CHECKOUT") or ["KFK"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div]["MODE_CHECKOUT"]
        mechanism = (
            f"모바일 결제 퍼널에서 '폼 입력 마찰 축소·시각적 다음 단계 안내·명확한 오류/신뢰 피드백'을 동시에 적용하면 "
            f"결제 완료율이 크게 상승{stats_str}. 결제 링크 클릭 직전 '이메일 1칸·30초 열람 흐름'을 "
            f"3단계 번호 배지로 시각화해 이탈 마찰 제거 (근거: {anchor})"
        )
        apply_target = f"{target_label} 결제 CTA 직전 안내 박스 (WIP=1 단일 사업부 한정)"
    elif "abandoned-cart" in url_l:
        target_div = (targets.get("MODE_CHECKOUT") or ["KFK"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div]["MODE_CHECKOUT"]
        mechanism = (
            f"결제 이탈자는 할인 압박보다 '남아 있는 의문 1개 해소 + 따뜻한 1:1 톤의 후속 요약'에 반응{stats_str}. "
            f"할인어 0건·가격 불변 상태에서 Track A 이탈 복귀 시트 및 Day 0/2 무료 드립 첫 문단에 "
            f"'병원 15~25만 원 검사 전 집에서 확인할 3가지 체크항목'을 선제시 (근거: {anchor})"
        )
        apply_target = f"{target_label} Track A 복귀 카피·가치제안 카피 및 무료 드립 Day 0/2 첫 문단"
    elif "email-subscribers" in url_l or "newsletter-signup" in url_l:
        target_div = (targets.get("MODE_SIGNUP") or ["TOM"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div]["MODE_SIGNUP"]
        mechanism = (
            f"첫 방문자의 이메일 전환율(원문 12.9% 실증)은 '구독하세요' 대신 ① 무료 결과 직후 즉시 가치 증명, "
            f"② 사회적 증거(실제 데이터 근거) + 받는 내용 1줄 미리보기, ③ 1칸 원클릭 입력 배치에서 발생{stats_str}. "
            f"{target_label} 3초 정회원 박스 헤드라인을 '뉴스레터 가입'에서 '방금 계산한 내 결과 + 요약 PDF 무료 수령'으로 전환 "
            f"(근거: {anchor})"
        )
        apply_target = f"{target_label} 웹 퍼널 결과 직하단 3초 무비밀번호 이메일 박스 헤드라인·CTA 카피 (WIP=1 단일 사업부)"
    elif "cta-warmth" in url_l or "/landing-page/cta" in url_l:
        target_div = (targets.get("MODE_SIGNUP") or ["TOM"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div]["MODE_SIGNUP"]
        mechanism = (
            f"차가운 명령형 CTA('구독하기'/'제출')보다 '얻게 될 구체적 결과 + 마찰 제거(비밀번호 없음·3초 완료)'를 함께 적은 "
            f"따뜻한 CTA가 클릭률을 끌어올림{stats_str}. 버튼 라벨을 '무료 2p 요약표 지금 받기 (비밀번호 없음)' 형태로 개편 "
            f"(근거: {anchor})"
        )
        apply_target = f"{target_label} 웹 퍼널 결과 화면 이메일 등록 버튼 카피 (WIP=1 단일 사업부)"
    elif "social-proof" in url_l:
        target_div = (targets.get("MODE_SIGNUP") or ["TOM"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div]["MODE_SIGNUP"]
        mechanism = (
            f"추상적 칭찬 대신 '구체적 수치·공신력 출처(질병관리청 2017 / US CDC / 20년 SMH×XLV 백테스트)'를 "
            f"입력창 바로 옆에 배치하면 첫 방문자 신뢰 장벽이 즉각 하락{stats_str} (근거: {anchor})"
        )
        apply_target = f"{target_label} 웹 퍼널 3초 가입창 인접 신뢰 배지·가치제안 카피 (WIP=1 단일 사업부)"
    elif "pricing" in f"{title} {url_l}".lower() or "first customer" in f"{title} {desc}".lower():
        target_div = (targets.get("MODE_CHECKOUT") or ["KFK"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div]["MODE_CHECKOUT"]
        mechanism = (
            f"초기 첫 유료 고객은 '기능 목록'이 아니라 '비싼 대안(성장클리닉 15~25만 원 초진) 대비 즉각적인 사전 판별 가치'를 "
            f"명확히 비교받을 때 결제 결심을 내림{stats_str}. 가격 불변 원칙 하에 가치 대비 기준점(Anchor) 1줄을 "
            f"결제 CTA 상단에 추가 (근거: {anchor})"
        )
        apply_target = f"{target_label} 유료 리포트 가치제안 카피 (WIP=1 단일 사업부 한정)"
    else:
        target_div = (targets.get(mode) or ["KFK"])[0]
        target_label = DIV_LABELS.get(target_div, target_div)
        anchor = VOICE_ANCHORS[target_div][mode]
        raw_excerpt = (desc or (paras[0] if paras else title))[:130].replace("|", "/")
        if mode == "MODE_CHECKOUT":
            mechanism = (
                f"'{title[:60]}' 핵심 원리({raw_excerpt}){stats_str} -> 가격·결제벽 무변경 상태에서 결제 직전 불안·모호성을 "
                f"1줄 구체 구성표와 무료 2p 선확인 동선으로 제거 (근거: {anchor})"
            )
            apply_target = f"{target_label} 결제 전환 웹 퍼널 & 가치제안 카피"
        elif mode == "MODE_SIGNUP":
            mechanism = (
                f"'{title[:60]}' 핵심 원리({raw_excerpt}){stats_str} -> 첫 방문자가 이메일을 남길 즉각적 효익(내 결과 저장·2p 요약)을 "
                f"3초 가입창 상단 1문장으로 압축 제시 (근거: {anchor})"
            )
            apply_target = f"{target_label} 결과 화면 3초 정회원 웹 퍼널 & 가치제안 카피 (WIP=1 단일 사업부)"
        else:
            mechanism = (
                f"'{title[:60]}' 핵심 원리({raw_excerpt}){stats_str} -> 추상 개론 대신 첫 3초 실전 고민·숫자 대비 훅으로 "
                f"완독률 및 /go/ 웹 클릭 전환 강화 (근거: {anchor})"
            )
            apply_target = f"{target_label} 유튜브 쇼츠 3초 훅 & pSEO 헤드라인 (WIP=1 단일 사업부)"

    # Double-check sanctuary compliance on translated text
    safe, hits = check_sanctuary_safe(f"{mechanism} {apply_target}")
    if not safe:
        for pat in hits:
            mechanism = re.sub(pat, "[성역정제]", mechanism, flags=re.I)
            apply_target = re.sub(pat, "[성역정제]", apply_target, flags=re.I)

    return {
        "mechanism": mechanism.replace("|", "/").replace("\n", " ").strip(),
        "apply_target": apply_target.replace("|", "/").replace("\n", " ").strip(),
    }


def select_diverse_top_insights(
    scored_candidates: List[Dict[str, Any]],
    bottleneck_info: Dict[str, Any],
    max_items: int = 3,
) -> List[Dict[str, Any]]:
    """Select top N unseen insights ensuring coverage of active bottleneck modes & source diversity."""
    if not scored_candidates:
        return []
    ranked = sorted(scored_candidates, key=lambda x: (-x["score"], x["url"]))
    selected: List[Dict[str, Any]] = []
    used_urls: set[str] = set()
    used_sources: Dict[str, int] = {}

    # 1. Always take any Priority 0 VIP owner drops first
    for c in ranked:
        if len(selected) >= max_items:
            break
        if c["source"] == "VIP_OWNER_DROP" and c["norm_url"] not in used_urls:
            selected.append(c)
            used_urls.add(c["norm_url"])

    # 2. Ensure top active modes (e.g., MODE_CHECKOUT + MODE_SIGNUP) each get best distinct-source match
    active_modes = bottleneck_info.get("active_modes") or ["MODE_CHECKOUT", "MODE_SIGNUP"]
    for m in active_modes[:2]:
        if len(selected) >= max_items:
            break
        for c in ranked:
            if c["norm_url"] in used_urls:
                continue
            if c["bottleneck_mode"] == m and used_sources.get(c["source"], 0) < 1:
                selected.append(c)
                used_urls.add(c["norm_url"])
                used_sources[c["source"]] = used_sources.get(c["source"], 0) + 1
                break

    # 3. Fill remaining slots by highest score with soft source cap (<= 2 per source)
    for c in ranked:
        if len(selected) >= max_items:
            break
        if c["norm_url"] in used_urls:
            continue
        if used_sources.get(c["source"], 0) >= 2:
            continue
        selected.append(c)
        used_urls.add(c["norm_url"])
        used_sources[c["source"]] = used_sources.get(c["source"], 0) + 1

    # 4. Fallback if still < max_items
    for c in ranked:
        if len(selected) >= max_items:
            break
        if c["norm_url"] not in used_urls:
            selected.append(c)
            used_urls.add(c["norm_url"])

    return selected


# ---------------------------------------------------------------------------
# Ledger & Deduplication Persistence
# ---------------------------------------------------------------------------
INBOX_HEADER = """# Dream Company — 병목 연동형 무인 인사이트 번역 원장 (`docs/insight_inbox.md`)

> **운영 원칙**: `scripts/insight_crawler.py`가 매주 월·수·금 `07:30 KST`에 최신 D1·KPI 병목(`MODE_CHECKOUT` / `MODE_SIGNUP` / `MODE_TRAFFIC`)을 자동 판별한 뒤 4대 무인증 공개 수원지(`marketingexamples.com`, `baymard.com/blog`, `hn.algolia.com`, `lennysnewsletter.com/feed` + YC/Silicon Valley Girl YouTube XML)에서 검증된 전환 원리만 추출해 적재합니다 (`$0` 유료 API · 비인가 SNS 로그인 크롤링 `0건` · 성역 100% 보존).
> 매일 `08:15 KST` 일일 카이젠 위원회(`@growth-proposer` ➜ `@devil-critic` ➜ `@browser-verifier`)는 아래 `PENDING` 항목 및 `inbox/market_insights/` 주간 브리프를 바탕으로 **전권 자율 · 원자적 커밋 단위**로 승인·반영하고, `docs/kaizen_ledger.md`에서 **7일 실측 생존 판정(`KEEP` / 자동 `REVERTED`)**을 수행합니다.

| ID | 수집일 | 병목모드 | 원문 출처 URL | 핵심 전환 원리 요약 | 적용 대상 사업부 및 부위(웹 퍼널 / 가치제안 카피 / 유튜브 훅) | 상태(PENDING/APPLIED/REJECTED) |
| :---: | :---: | :---: | :--- | :--- | :--- | :---: |
"""


def load_seen_urls(seen_path: Path) -> Dict[str, Any]:
    if not seen_path.exists():
        return {"updated_at_kst": "", "urls": {}}
    try:
        data = json.loads(seen_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("urls"), dict):
            return data
    except Exception:
        pass
    return {"updated_at_kst": "", "urls": {}}


def next_insight_id(inbox_path: Path, today_ymd: str) -> int:
    if not inbox_path.exists():
        return 1
    txt = inbox_path.read_text(encoding="utf-8", errors="ignore")
    nums = [int(m) for m in re.findall(rf"\|\s*INS-{today_ymd}-(\d+)\s*\|", txt)]
    return (max(nums) + 1) if nums else 1


def _extract_inbox_norm_urls(inbox_path: Path) -> set[str]:
    if not inbox_path.exists():
        return set()
    urls: set[str] = set()
    for line in inbox_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s.startswith("|") or not s.endswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) >= 4 and cells[3].startswith("http"):
            nurl = normalize_url(cells[3])
            if nurl:
                urls.add(nurl)
    return urls


def append_to_insight_inbox(
    inbox_path: Path,
    seen_path: Path,
    seen_store: Dict[str, Any],
    selected: List[Dict[str, Any]],
    bottleneck_info: Dict[str, Any],
    dry_run: bool = False,
) -> List[Dict[str, str]]:
    now_kst = dt.datetime.now(KST)
    today_iso = now_kst.strftime("%Y-%m-%d")
    today_ymd = now_kst.strftime("%Y%m%d")

    seq = next_insight_id(inbox_path, today_ymd)
    existing_inbox_urls = _extract_inbox_norm_urls(inbox_path)
    seen_urls_map = seen_store.setdefault("urls", {})
    written_rows: List[Dict[str, str]] = []
    md_lines: List[str] = []

    for item in selected:
        nurl = item.get("norm_url") or normalize_url(item.get("url", ""))
        if not nurl or nurl in existing_inbox_urls or nurl in seen_urls_map:
            continue
        existing_inbox_urls.add(nurl)
        ins_id = f"INS-{today_ymd}-{seq:02d}"
        seq += 1
        tr = translate_to_dream_company_mechanism(item, bottleneck_info)
        row_obj = {
            "id": ins_id,
            "date": today_iso,
            "mode": item["bottleneck_mode"],
            "url": item["url"],
            "title": item["title"],
            "source": item["source"],
            "mechanism": tr["mechanism"],
            "apply_target": tr["apply_target"],
            "status": "PENDING",
        }
        written_rows.append(row_obj)
        md_lines.append(
            f"| {ins_id} | {today_iso} | `{item['bottleneck_mode']}` | {item['url']} | "
            f"{tr['mechanism']} | {tr['apply_target']} | `PENDING` |"
        )
        seen_store["urls"][item["norm_url"]] = {
            "id": ins_id,
            "first_seen_kst": now_kst.isoformat(timespec="seconds"),
            "source": item["source"],
            "bottleneck_mode": item["bottleneck_mode"],
            "title": item["title"],
            "original_url": item["url"],
            "status": "PENDING",
        }

    if not dry_run and md_lines:
        inbox_path.parent.mkdir(parents=True, exist_ok=True)
        seen_path.parent.mkdir(parents=True, exist_ok=True)
        if not inbox_path.exists() or "| ID |" not in inbox_path.read_text(encoding="utf-8", errors="ignore"):
            inbox_path.write_text(INBOX_HEADER + "\n".join(md_lines) + "\n", encoding="utf-8")
        else:
            existing = inbox_path.read_text(encoding="utf-8")
            marker = DIRECTIVE64_VOC_SECTION_START
            if marker in existing:
                before, after = existing.split(marker, 1)
                before_trimmed = before.rstrip("\n")
                new_text = before_trimmed + "\n" + "\n".join(md_lines) + "\n\n" + marker + after
                inbox_path.write_text(new_text, encoding="utf-8")
            else:
                sep = "" if existing.endswith("\n") else "\n"
                inbox_path.write_text(existing + sep + "\n".join(md_lines) + "\n", encoding="utf-8")

        seen_store["updated_at_kst"] = now_kst.isoformat(timespec="seconds")
        seen_path.write_text(json.dumps(seen_store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return written_rows


OUTSTANDING_PUBLIC_RSS_URL = "https://outstanding.kr/feed"


def _extract_outstanding_3fields(title: str, excerpt: str) -> Dict[str, str]:
    """Synthesize public Outstanding RSS title/intro into 3 Kaizen structural fields without touching paywalls."""
    clean_t = str(title or "").strip()
    clean_e = str(excerpt or "").strip()[:220]
    low = f"{clean_t} {clean_e}".lower()

    if any(k in low for k in ("투자", "유니콘", "적자", "비용", "파산", "폐업", "실패", "구조조정")):
        anti = f"고정비·외형 확장 과다 경계: '{clean_t[:60]}' 사례처럼 검증 전 고정비/유료 광고 확대는 금지하고 $0 무료 인프라·흑자 우선 원칙 유지."
    else:
        anti = f"단일 채널·추상 카피 의존 경계: '{clean_t[:60]}' 맥락에서 근거 없는 기능 증설 대신 머스크 2단계(군더더기 삭제) 우선 적용."

    if any(k in low for k in ("ai", "게임", "유튜브", "쇼츠", "바이럴", "굿즈", "커뮤니티", "콘텐츠")):
        acq = f"무원가 다채널 집객 응용: '{clean_t[:60]}'의 구체 숫자·비포/애프터 스토리 구조를 15~30초 쇼츠·Bluesky·X·Pinterest(/go/{{channel}}) 원소스 다채널 훅으로 전환."
    else:
        acq = f"비로그인 공개 유입 훅 응용: '{clean_t[:60]}'의 핵심 수치 도입부처럼 앞단 무료 도구·브리핑을 로그인 없이 3초 안에 개방해 검색·SNS 유입 확보."

    mon = (
        f"무료 저수지 → 고마진 티어 전환: 결과 직하단 3초 무비밀번호 이메일 저수지 + 2p 무료 샘플 선확인으로 신뢰 확보 후 "
        f"기존 주력 티어(가장 많이 선택/Most Popular 앵커링 · 가격표 불변)로 자연 연결."
    )
    return {
        "anti_pattern": anti,
        "acquisition_hook": acq,
        "monetization_ladder": mon,
    }


def crawl_source_e_outstanding_public_rss(
    seen_urls: Dict[str, Any],
    max_items: int = 3,
) -> List[Dict[str, Any]]:
    """
    Polite, zero-login, paywall-free public RSS 2.0 study of outstanding.kr/feed
    (robots.txt explicitly allows `/`; strictly skips `/login`, `/payment/`, `/user/`).
    Gracefully skips and returns [] on any network/HTTP/XML error.
    """
    items: List[Dict[str, Any]] = []
    try:
        st, xml_body = http_get_text(
            OUTSTANDING_PUBLIC_RSS_URL,
            headers={"Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"},
            timeout=12,
        )
        if st != 200 or not xml_body or "<rss" not in xml_body.lower():
            return []
        root_xml = ET.fromstring(xml_body)
        for el in root_xml.findall(".//item"):
            if len(items) >= max_items:
                break
            title = strip_html_tags(el.findtext("title") or "")
            link = (el.findtext("link") or "").strip()
            pub_date = (el.findtext("pubDate") or "").strip()
            desc_clean = strip_html_tags(el.findtext("description") or "")
            if not title or not link:
                continue
            if any(dis in link.lower() for dis in ("/login", "/payment/", "/user/", "/checkout/")):
                continue
            norm = normalize_url(link)
            fields = _extract_outstanding_3fields(title, desc_clean)
            items.append(
                {
                    "title": title[:160],
                    "url": link,
                    "norm_url": norm,
                    "pub_date": pub_date,
                    "excerpt": desc_clean[:240],
                    "already_seen": norm in seen_urls,
                    **fields,
                }
            )
    except Exception:
        return []
    return items


def write_outstanding_market_insights_brief(
    root: Path,
    items: List[Dict[str, Any]],
    dry_run: bool = False,
) -> Optional[Path]:
    """Write 3-field weekly study brief to `<root>/inbox/market_insights/YYYYMMDD_outstanding_brief.md`."""
    if not items:
        return None
    now_kst = dt.datetime.now(KST)
    ymd = now_kst.strftime("%Y%m%d")
    out_dir = root / "inbox" / "market_insights"
    out_path = out_dir / f"{ymd}_outstanding_brief.md"

    lines: List[str] = [
        f"# 아웃스탠딩 공개 아카이브 주간 스터디 브리프 ({now_kst.strftime('%Y-%m-%d %H:%M KST')})",
        "",
        "> 수집 원칙: `https://outstanding.kr/feed` 비로그인 공개 RSS 2.0 메타데이터·도입부 발췌문만 정중 수집 (`robots.txt` 준수 · 로그인/페이월 비침해 · `$0`). `@growth-proposer` 및 `@devil-critic` 카이젠 참고 원장.",
        "",
    ]
    for idx, it in enumerate(items, start=1):
        lines.extend(
            [
                f"## {idx}. {it['title']}",
                f"- **출처 URL**: {it['url']} ({it.get('pub_date', '')})",
                f"- **공개 도입부 요약**: {it.get('excerpt') or '(제목 메타데이터 기반)'}",
                f"- **`anti_pattern` (실패·고정비 함정 반면교사)**: {it['anti_pattern']}",
                f"- **`acquisition_hook` (무원가 다채널 집객 메커니즘)**: {it['acquisition_hook']}",
                f"- **`monetization_ladder` (무료 저수지 → 고마진 티어 전환 장치)**: {it['monetization_ladder']}",
                "",
            ]
        )
    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


# ---------------------------------------------------------------------------
# Standing Directive #64: Ultra-Lightweight Read-Only Niche YouTube VoC Radar
# ($0, commentThreads.list ONLY — 1 unit/call, <=25-30 units/run, ZERO search.list,
#  ZERO external write/comment/DM, ZERO 08:00 morning Telegram spam)
# ---------------------------------------------------------------------------
MAX_YT_VOC_QUOTA_UNITS_PER_RUN = 25
HARD_YT_VOC_QUOTA_CEILING = 30
YT_VOC_MAX_RESULTS_PER_VIDEO = 20
YT_VOC_VIDEOS_PER_DIV = 4
DIRECTIVE64_VOC_SECTION_START = "<!-- DIRECTIVE64_VOC_RADAR_START -->"
DIRECTIVE64_VOC_SECTION_END = "<!-- DIRECTIVE64_VOC_RADAR_END -->"

# Verified human-crafted niche channels & curated benchmark videos per division (0-quota discovery)
NICHE_VOC_BENCHMARK_SOURCES: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "channel_ids": [
            ("UC6Dp3WgLrd27mvb6ehpbsLw", "@RobBerger"),
            ("UCE-VsPf_vj8E-eXV9vU5GmA", "@AzulWells"),
            ("UCsvIZLbGmbpCMuobt-eXNYg", "@humphreytalks"),
            ("UCbta0n8i6Rljh0obO7HzG9A", "@JosephCarlsonShow"),
        ],
        "sample_video_ids": [],
    },
    "KFG": {
        "channel_ids": [
            ("UCJN4Kd8VoWUvuFaCmzIQnTg", "@Beachgem10"),
            ("UCx2hGbeaOvy8P5m357V3gBw", "@PedsDocTalk"),
            ("UC0QHWhjbe5fGJEPz3sVb6nw", "@DoctorMike"),
        ],
        "sample_video_ids": ["HDGWIGjlWhM", "mLqG9piSnJc", "fxxEO0qprik"],
    },
    "GBA": {
        "channel_ids": [
            ("UCGXU4lVXc9msfUkjNykA7TA", "@bankacademy"),
            ("UC7Uc7ZmNOt_sPLFl7ZM83iQ", "@fuyuko_money"),
            ("UC67Wr_9pA4I0glIxDt_Cpyw", "@ryogakucho"),
        ],
        "sample_video_ids": ["gkwk0DE5LoA", "IhT5nmHhUps", "XKc2VAHzkB4"],
    },
    "HERO": {
        "channel_ids": [
            ("UCFCtZJTuJhE18k8IXwmXTYQ", "@EBSDocumentary"),
        ],
        "sample_video_ids": [],
    },
    "KFK": {
        "channel_ids": [
            ("UCFCtZJTuJhE18k8IXwmXTYQ", "@EBSDocumentary"),
            ("UChlgI3UHCOnwUGzWzbJ3H5w", "@ytnnews24"),
        ],
        "sample_video_ids": ["09AKmOICM1w", "2eIKO5Ltiz4", "yaqoYs63FfQ", "sSMO0iQze_U"],
    },
}


def is_voc_radar_run_day(now_kst: Optional[dt.datetime] = None, force: bool = False) -> bool:
    """Run on existing Mon/Wed/Fri schedule (plus Thu for Mon/Thu cadence) with ZERO new cron workflows."""
    if force:
        return True
    cur = (now_kst or dt.datetime.now(KST)).astimezone(KST)
    return cur.weekday() in (0, 2, 3, 4)


def _classify_voc_comment(text: str, div: str = "") -> Dict[str, Any]:
    if _phg_classify_voc_intent_grade is not None:
        return _phg_classify_voc_intent_grade(text, div=div)
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(clean) < 10:
        return {"grade": "C", "reason": "fallback_short", "clean_text": clean[:240], "is_question": False, "has_numbers": False, "div": div}
    has_q = ("?" in clean) or ("？" in clean)
    has_n = bool(re.search(r"\d", clean))
    grade = "S" if (has_q and has_n) else ("A" if has_q else "C")
    return {"grade": grade, "reason": "fallback", "clean_text": clean[:240], "is_question": has_q, "has_numbers": has_n, "div": div}


def _resolve_yt_voc_auth(
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[str, str]:
    """Return `(bearer_token, api_key)` using existing free GCP OAuth / YOUTUBE_API_KEY (read-only)."""
    api_key = load_secret_value("YOUTUBE_API_KEY")
    client_pairs = [
        (load_secret_value("YT_CLIENT_ID"), load_secret_value("YT_CLIENT_SECRET")),
        (load_secret_value("YT_CLIENT_ID_2"), load_secret_value("YT_CLIENT_SECRET_2")),
    ]
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        rtok = load_secret_value(f"YT_REFRESH_TOKEN_{div}")
        if not rtok:
            continue
        for cid, csec in client_pairs:
            if not cid or not csec:
                continue
            data = urllib.parse.urlencode(
                {"client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token"}
            ).encode("utf-8")
            try:
                req = urllib.request.Request(
                    "https://oauth2.googleapis.com/token",
                    data=data,
                    headers={"User-Agent": USER_AGENT},
                    method="POST",
                )
                with urlopen_fn(req, timeout=8) as r:
                    tok = str(json.loads(r.read().decode("utf-8", errors="replace")).get("access_token") or "").strip()
                    if tok:
                        return tok, api_key
            except Exception:
                continue
    return "", api_key


def _discover_niche_video_ids_zero_quota(
    div: str,
    root: Path,
    max_videos: int = YT_VOC_VIDEOS_PER_DIV,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> List[Tuple[str, str]]:
    """
    Discover up to `max_videos` recent/curated niche `(video_id, source_label)` pairs at 0 YouTube API quota
    via public YouTube Atom RSS + curated benchmark video IDs (ZERO `search.list` calls!).
    """
    div_u = div.upper()
    cfg = NICHE_VOC_BENCHMARK_SOURCES.get(div_u) or {}
    found: List[Tuple[str, str]] = []
    seen_vids: set[str] = set()

    # Load optional cached benchmark channel IDs for HERO/KFK
    extra_channels: List[Tuple[str, str]] = list(cfg.get("channel_ids") or [])
    cache_path = root / "data" / "benchmark_channel_id_cache.json"
    if cache_path.exists():
        try:
            cache_map = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(cache_map, dict):
                if div_u == "HERO":
                    for h in ("@KBS_Human", "@MBCdocumentary"):
                        cid = str(cache_map.get(h) or "")
                        if cid.startswith("UC"):
                            extra_channels.append((cid, h))
                elif div_u == "KFK":
                    cid = str(cache_map.get("@우리동네어린이병원") or "")
                    if cid.startswith("UC"):
                        extra_channels.insert(0, (cid, "@우리동네어린이병원"))
        except Exception:
            pass

    # 1. Public Atom RSS (0 quota)
    yt_ns = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    if not offline:
        for cid, handle in extra_channels:
            if len(found) >= max_videos:
                break
            if cid in YOUTUBE_BLACKLIST_CHANNEL_IDS:
                continue
            rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={urllib.parse.quote(cid)}"
            try:
                req = urllib.request.Request(rss_url, headers={"User-Agent": USER_AGENT})
                with urlopen_fn(req, timeout=8) as r:
                    xml_body = r.read().decode("utf-8", errors="replace")
                root_el = ET.fromstring(xml_body)
                per_ch = 0
                for ent in root_el.findall("atom:entry", yt_ns):
                    vid = (ent.findtext("yt:videoId", default="", namespaces=yt_ns) or "").strip()
                    title = (ent.findtext("atom:title", default="", namespaces=yt_ns) or "").strip()
                    if not vid or vid in seen_vids:
                        continue
                    if any(re.search(pat, title, re.IGNORECASE) for pat in YOUTUBE_BS_TITLE_PATTERNS):
                        continue
                    seen_vids.add(vid)
                    found.append((vid, handle))
                    per_ch += 1
                    if len(found) >= max_videos or per_ch >= 2:
                        break
            except Exception:
                continue

    # 2. Curated verified benchmark video IDs (0 quota fallback / KFK pediatric core)
    for svid in cfg.get("sample_video_ids") or []:
        if len(found) >= max_videos:
            break
        sv = str(svid or "").strip()
        if sv and sv not in seen_vids:
            seen_vids.add(sv)
            found.append((sv, f"{div_u}_curated_niche"))

    return found[:max_videos]


def collect_niche_youtube_voc_comments(
    root: Path,
    now_kst: Optional[dt.datetime] = None,
    max_videos_per_div: int = YT_VOC_VIDEOS_PER_DIV,
    max_quota_units: int = MAX_YT_VOC_QUOTA_UNITS_PER_RUN,
    force: bool = False,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Dict[str, Any]:
    """
    Standing Directive #64 Read-Only Niche YouTube Question-Comment VoC Radar:
      - Uses ONLY `youtube/v3/commentThreads` (1 quota unit/call, `maxResults=20`, read-only GET).
      - Hard quota ceiling strictly <= 30 units/run (default 25). ZERO `search.list` calls!
      - Classifies comments via shared SSOT `classify_voc_intent_grade` (S / A / C), discards C,
        scrubs sanctuary terms, and retains Top-3 S/A questions per division.
    """
    cur_kst = (now_kst or dt.datetime.now(KST)).astimezone(KST)
    effective_cap = max(1, min(int(max_quota_units), HARD_YT_VOC_QUOTA_CEILING))
    per_div_cap = max(1, min(int(max_videos_per_div), 5))
    empty_by_div: Dict[str, List[Dict[str, Any]]] = {d: [] for d in ("TOM", "KFG", "GBA", "HERO", "KFK")}

    if not is_voc_radar_run_day(cur_kst, force=force):
        return {
            "ok": True,
            "ran": False,
            "skip_reason": "non_voc_run_day",
            "run_date_kst": cur_kst.strftime("%Y-%m-%d"),
            "quota_units_used": 0,
            "quota_hard_cap": effective_cap,
            "total_comments_scanned": 0,
            "s_grade_total": 0,
            "a_grade_total": 0,
            "c_grade_discarded": 0,
            "by_div": empty_by_div,
        }

    if offline:
        return {
            "ok": True,
            "ran": False,
            "skip_reason": "offline_mode",
            "run_date_kst": cur_kst.strftime("%Y-%m-%d"),
            "quota_units_used": 0,
            "quota_hard_cap": effective_cap,
            "total_comments_scanned": 0,
            "s_grade_total": 0,
            "a_grade_total": 0,
            "c_grade_discarded": 0,
            "by_div": empty_by_div,
        }

    bearer_tok, api_key = _resolve_yt_voc_auth(urlopen_fn=urlopen_fn)
    if not bearer_tok and not api_key:
        return {
            "ok": True,
            "ran": False,
            "skip_reason": "no_youtube_credentials",
            "run_date_kst": cur_kst.strftime("%Y-%m-%d"),
            "quota_units_used": 0,
            "quota_hard_cap": effective_cap,
            "total_comments_scanned": 0,
            "s_grade_total": 0,
            "a_grade_total": 0,
            "c_grade_discarded": 0,
            "by_div": empty_by_div,
        }

    quota_units_used = 0
    total_scanned = 0
    s_total = 0
    a_total = 0
    c_discarded = 0
    by_div_top: Dict[str, List[Dict[str, Any]]] = {d: [] for d in ("TOM", "KFG", "GBA", "HERO", "KFK")}

    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        if quota_units_used >= effective_cap:
            break
        vids = _discover_niche_video_ids_zero_quota(
            div=div,
            root=root,
            max_videos=per_div_cap,
            offline=offline,
            urlopen_fn=urlopen_fn,
        )
        div_candidates: List[Dict[str, Any]] = []
        seen_norm: set[str] = set()

        for vid, src_label in vids:
            if quota_units_used >= effective_cap:
                break
            url = (
                "https://www.googleapis.com/youtube/v3/commentThreads"
                f"?part=snippet&videoId={urllib.parse.quote(vid)}"
                f"&maxResults={YT_VOC_MAX_RESULTS_PER_VIDEO}&order=relevance&textFormat=plainText"
            )
            hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
            if bearer_tok:
                hdrs["Authorization"] = f"Bearer {bearer_tok}"
            else:
                url += f"&key={urllib.parse.quote(api_key)}"

            quota_units_used += 1  # 1 unit per commentThreads.list call (hard-capped!)
            try:
                req = urllib.request.Request(url, headers=hdrs, method="GET")
                with urlopen_fn(req, timeout=10) as r:
                    payload = json.loads(r.read().decode("utf-8", errors="replace"))
            except Exception:
                continue

            for th in payload.get("items") or []:
                top = ((th.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
                txt = str(top.get("textOriginal") or top.get("textDisplay") or "").strip()
                if not txt:
                    continue
                total_scanned += 1
                cls = _classify_voc_comment(txt, div=div)
                grade = cls["grade"]
                if grade == "C":
                    c_discarded += 1
                    continue
                clean_txt = cls["clean_text"].replace("|", "/").replace("\n", " ").strip()
                safe, hits = check_sanctuary_safe(clean_txt)
                if not safe:
                    for pat in hits:
                        clean_txt = re.sub(pat, "[성역정제]", clean_txt, flags=re.IGNORECASE)
                norm_k = re.sub(r"\W+", "", clean_txt.lower())[:48]
                if not norm_k or norm_k in seen_norm:
                    continue
                seen_norm.add(norm_k)
                likes = int(top.get("likeCount", 0) or 0)
                if grade == "S":
                    s_total += 1
                else:
                    a_total += 1
                div_candidates.append(
                    {
                        "div": div,
                        "grade": grade,
                        "video_id": vid,
                        "source_handle": src_label,
                        "like_count": likes,
                        "text": clean_txt[:180],
                        "published_at": str(top.get("publishedAt") or ""),
                    }
                )

        div_candidates.sort(key=lambda x: (x["grade"] == "S", x["like_count"], len(x["text"])), reverse=True)
        by_div_top[div] = div_candidates[:3]

    return {
        "ok": True,
        "ran": True,
        "run_date_kst": cur_kst.strftime("%Y-%m-%d"),
        "quota_units_used": quota_units_used,
        "quota_hard_cap": effective_cap,
        "total_comments_scanned": total_scanned,
        "s_grade_total": s_total,
        "a_grade_total": a_total,
        "c_grade_discarded": c_discarded,
        "by_div": by_div_top,
    }


def upsert_niche_voc_section_to_inbox(
    inbox_path: Path,
    root: Path,
    voc_result: Dict[str, Any],
    dry_run: bool = False,
) -> bool:
    """
    Append/refresh the dedicated Directive #64 Niche VoC section inside `docs/insight_inbox.md`
    (preserving the main `| ID |` table above intact) and persist `data/niche_voc_radar_latest.json`.
    ZERO Telegram notifications!
    """
    if not voc_result or not voc_result.get("ran"):
        return False

    by_div: Dict[str, List[Dict[str, Any]]] = voc_result.get("by_div") or {}
    rows: List[str] = []
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        for item in by_div.get(div) or []:
            safe_txt = str(item.get("text") or "").replace("|", "/").replace("\n", " ").strip()
            rows.append(
                f"| **{div}** | `{item['grade']}` | `{item.get('source_handle', '')}` (`{item.get('video_id', '')}`) | "
                f"{safe_txt} | 👍 `{int(item.get('like_count', 0))}` |"
            )

    block_lines = [
        DIRECTIVE64_VOC_SECTION_START,
        f"## [Directive #64] 동종 니치 유튜브 S/A급 시청자 질문 VoC 레이더 ({voc_result.get('run_date_kst', '')} · Read-Only · Quota `{voc_result.get('quota_units_used', 0)}/{voc_result.get('quota_hard_cap', 25)}` units)",
        "",
        "> 수집 원칙: `commentThreads.list` 전용(1유닛/호출 · `search.list` `0건` · 상한 `<=30`유닛 · C급 단순칭찬/이모지/스팸 폐기 · **08:00 텔레그램 알람 0건**). 다음 쇼츠 대본·홍보 소위원회 소재 원장.",
        "",
        "| 사업부 | 등급 | 출처 니치 영상 | 정제된 S/A급 질문·고민 원문 | 반응 |",
        "| :---: | :---: | :--- | :--- | :---: |",
    ]
    if rows:
        block_lines.extend(rows)
    else:
        block_lines.append("| - | `-` | `-` | 신규 S/A급 질문 0건 (C급 노이즈 자동 폐기 완료) | `0` |")
    block_lines.append(DIRECTIVE64_VOC_SECTION_END)
    block_md = "\n".join(block_lines) + "\n"

    if not dry_run:
        inbox_path.parent.mkdir(parents=True, exist_ok=True)
        existing = inbox_path.read_text(encoding="utf-8") if inbox_path.exists() else INBOX_HEADER
        if DIRECTIVE64_VOC_SECTION_START in existing and DIRECTIVE64_VOC_SECTION_END in existing:
            pre, rest = existing.split(DIRECTIVE64_VOC_SECTION_START, 1)
            _, post = rest.split(DIRECTIVE64_VOC_SECTION_END, 1)
            updated = pre.rstrip("\n") + "\n\n" + block_md + post.lstrip("\n")
        else:
            sep = "\n\n" if existing.endswith("\n") else "\n\n"
            updated = existing.rstrip("\n") + sep + block_md
        inbox_path.write_text(updated, encoding="utf-8")

        voc_json_path = root / "data" / "niche_voc_radar_latest.json"
        voc_json_path.parent.mkdir(parents=True, exist_ok=True)
        voc_json_path.write_text(json.dumps(voc_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return True


def run_crawl(
    root: Path,
    max_items: int = 3,
    dry_run: bool = False,
    quiet: bool = False,
    json_out: bool = False,
    force_voc: bool = False,
    skip_voc: bool = False,
    offline: bool = False,
) -> Dict[str, Any]:
    seen_path = root / "data" / "crawled_urls_seen.json"
    inbox_path = root / "docs" / "insight_inbox.md"
    seen_store = load_seen_urls(seen_path)
    seen_urls: Dict[str, Any] = seen_store.get("urls") or {}

    kpi_state = load_live_kpi_state(root)
    bottleneck_info = detect_bottleneck_modes(kpi_state)

    candidates: List[Dict[str, Any]] = []
    source_counts: Dict[str, int] = {}

    vip_drops = scan_owner_vip_drops(root, seen_urls)
    candidates.extend(vip_drops)
    source_counts["vip_owner_drop"] = len(vip_drops)

    if not offline:
        src_a = crawl_source_a_marketing_examples(seen_urls, max_fetch=4)
        candidates.extend(src_a)
        source_counts["source_a_marketingexamples"] = len(src_a)

        src_b = crawl_source_b_baymard(seen_urls, max_fetch=4)
        candidates.extend(src_b)
        source_counts["source_b_baymard"] = len(src_b)

        src_c = crawl_source_c_hacker_news(seen_urls, max_items=6)
        candidates.extend(src_c)
        source_counts["source_c_hn_algolia"] = len(src_c)

        src_d = crawl_source_d_feeds(seen_urls, max_per_feed=4)
        candidates.extend(src_d)
        source_counts["source_d_feeds"] = len(src_d)

        src_e_outstanding = crawl_source_e_outstanding_public_rss(seen_urls, max_items=3)
        source_counts["source_e_outstanding_rss"] = len(src_e_outstanding)
        outstanding_brief_path = write_outstanding_market_insights_brief(
            root, src_e_outstanding, dry_run=dry_run
        )
    else:
        outstanding_brief_path = None

    scored = [score_and_classify_item(c, bottleneck_info) for c in candidates]
    selected = select_diverse_top_insights(scored, bottleneck_info, max_items=max_items)
    written = append_to_insight_inbox(
        inbox_path=inbox_path,
        seen_path=seen_path,
        seen_store=seen_store,
        selected=selected,
        bottleneck_info=bottleneck_info,
        dry_run=dry_run,
    )

    # Standing Directive #64: Read-only niche YouTube question-comment VoC radar (0 Telegram noise!)
    if skip_voc:
        niche_voc_res: Dict[str, Any] = {"ok": True, "ran": False, "skip_reason": "skip_voc_flag", "quota_units_used": 0, "by_div": {}}
    else:
        niche_voc_res = collect_niche_youtube_voc_comments(
            root=root,
            force=force_voc,
            offline=offline,
        )
        upsert_niche_voc_section_to_inbox(
            inbox_path=inbox_path,
            root=root,
            voc_result=niche_voc_res,
            dry_run=dry_run,
        )
    source_counts["directive64_niche_voc_sa"] = int(niche_voc_res.get("s_grade_total", 0)) + int(niche_voc_res.get("a_grade_total", 0))

    result = {
        "ok": True,
        "timestamp_kst": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "dry_run": dry_run,
        "root": str(root),
        "bottleneck": bottleneck_info,
        "source_counts": source_counts,
        "candidates_total": len(candidates),
        "written_count": len(written),
        "written": written,
        "niche_voc_radar": niche_voc_res,
        "inbox_path": str(inbox_path),
        "seen_path": str(seen_path),
        "outstanding_brief_path": str(outstanding_brief_path) if outstanding_brief_path else "",
    }

    if json_out:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif not quiet:
        print(f"=== Dream Company Bottleneck Insight Crawler ({result['timestamp_kst']}) ===")
        print(
            f"Primary Mode: {bottleneck_info['primary_mode']} | Active: {bottleneck_info['active_modes']} | "
            f"Targets: {bottleneck_info['mode_targets']}"
        )
        print(f"Sources Fetched: {source_counts} -> Selected & Written: {len(written)}")
        for r in written:
            print(f"  [{r['id']}] ({r['mode']}) {r['url']}")
            print(f"      원리: {r['mechanism'][:140]}...")
            print(f"      적용: {r['apply_target']}")

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Dream Company Bottleneck-Targeted Insight Crawler ($0 public sources)")
    parser.add_argument("--root", type=str, default="", help="Override workspace root directory")
    parser.add_argument("--max-items", type=int, default=3, help="Max new insights to add per run (default: 3)")
    parser.add_argument("--dry-run", action="store_true", help="Do not write docs/insight_inbox.md or seen JSON")
    parser.add_argument("--quiet", action="store_true", help="Suppress stdout summary")
    parser.add_argument("--json", action="store_true", help="Print full JSON result")
    parser.add_argument("--force-voc", action="store_true", help="Force Directive #64 niche YouTube VoC radar regardless of weekday")
    parser.add_argument("--skip-voc", action="store_true", help="Skip Directive #64 niche YouTube VoC radar")
    parser.add_argument("--offline", action="store_true", help="Offline dry smoke mode (skip external HTTP)")
    args = parser.parse_args()

    root = Path(args.root).resolve() if args.root else resolve_repo_root()
    res = run_crawl(
        root=root,
        max_items=max(1, min(args.max_items, 10)),
        dry_run=args.dry_run,
        quiet=args.quiet,
        json_out=args.json,
        force_voc=args.force_voc,
        skip_voc=args.skip_voc,
        offline=args.offline,
    )
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
