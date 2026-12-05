#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/vvip_2026_promo_guardrails.py
================================================================================
Dream Company — 2026 VVIP 1-Year Archive Execution Guardrails & Seasonal Engine
SSOT Source: D:\\드림컴퍼니\\docs\\KAKAOTALK_VVIP_1YR_2026_PLAYBOOK_ANALYSIS.md

Enforces all 5 Promo Room (849c7334) operational directives programmatically ($0):
  1. P0 YouTube 2026-12-01 Hyperframes Purge & 2027-02-01 2x YPP Hardening:
     - Hyperframes / HeyGen / copy-paste templates PERMANENTLY BANNED.
     - Role separation: 8m+ (480s+) Original Longform = YPP anchor; Shorts = /go/yt funnel hook.
     - Daily 5-channel YouTube Community (1/day, CPU video encoding 0%) + 3s front-hook retention guard.
  2. High-CTR Thumbnail 3 Rules + 100% ASCII Filename + Press-Style Native OSMU:
     - Rule of Thirds + Copy Negative Space (>= 25%) + Mobile WCAG Contrast (>= 7.0).
     - 100% ASCII filenames on all thumbnails/OG/pins (+ FB Sharing Debugger rescrape reminder).
     - Anti-copypaste OSMU (cross-platform similarity < 0.80, value-first body + /go/ link).
  3. Instagram 2-Stage + 3사업부 Japan IG (@getbreakai) Priority + Meta 4 Redlines:
     - Dynamic 4K/Playwright Reels ONLY (static slide-deck Reels BANNED) + 1-Slide-1-Message Carousel.
     - Meta 4 Rules: rupload/R2 only (0 trycloudflare), 0 auto-DM/comment-bait, <=2/day, 45m/8h gaps, 12h OAuth cooldown.
  4. Seasonal Event Calendar (D-30 / D-14 / D-7 / D+3) + 20-Question Decomposition
     + Multi-Language/Abbreviation Variants + Concrete-Number Check + ChatGPT 3x AEO Audit
     + Naver Search Advisor (kidsfit.co.kr / paradise-hero.com) Manual Index Monitoring.
  5. Strict HOLD & RED LIST Fail-Closed Enforcement (Zero unauthorized expansion).
================================================================================
"""

from __future__ import annotations

import datetime as dt
import difflib
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from promo_hard_gate import (  # noqa: E402
    AUTO_DM_COMMENT_BAIT_FORBIDDEN,
    DIV_GO_LINKS,
    HYPERFRAMES_PERMANENTLY_BANNED,
    NAVER_MANUAL_AND_BOT_FROZEN,
    STATIC_SLIDE_REEL_FORBIDDEN,
    assert_ascii_media_filename,
    check_promo_hard_gate,
)

KST = dt.timezone(dt.timedelta(hours=9))

# ==============================================================================
# 1. YPP 8-Min+ Longform vs Shorts Funnel Role Separation & Hardware Guardrails
# ==============================================================================
YPP_LONGFORM_MIN_SEC = 480  # 8 minutes+ original longform anchor for 2027-02-01 2x YPP threshold
SHORTS_FUNNEL_MAX_SEC = 60
COMMUNITY_DAILY_QUOTA_PER_DIV = 1
COMMUNITY_VIDEO_ENCODING_CPU_PCT = 0
HARDWARE_GUARDRAILS: Dict[str, Any] = {
    "max_workers": 1,
    "ffmpeg_threads": 2,
    "win_priority": "BelowNormal",
    "win_priority_hex": 0x00004000,
}

# ==============================================================================
# 2. Absolute RED LIST (Permanently Banned) & HOLD (Chairman Explicit Approval Required)
# ==============================================================================
RED_LIST_PERMANENTLY_BANNED: Tuple[str, ...] = (
    "hyperframes_mass_template_yt",
    "heygen_ai_avatar_video",
    "chrome_auto_blog_extension",
    "multi_account_ig_farm",
    "kfk_affiliate_or_sales_hype",
    "real_celebrity_or_broadcast_clips",
    "coupang_cover_or_sliding_banner",
    "ai_fake_comment_seo_manipulation",
    "meta_auto_dm_comment_bait",
    "trycloudflare_ephemeral_tunnel",
)

HOLD_PENDING_CHAIRMAN_APPROVAL: Dict[str, Dict[str, str]] = {
    "hero_naver_clip_6step_reverse_track": {
        "div": "HERO",
        "status": "HOLD",
        "reason": "Requires explicit Chairman approval (WIP=1 & Directive #54 focus).",
    },
    "hero_youtube_shopping_6_7pct": {
        "div": "HERO",
        "status": "HOLD",
        "reason": "Requires explicit Chairman approval before activating YT Shopping 6.7% tagging.",
    },
    "gba_japan_threads_loop": {
        "div": "GBA",
        "status": "HOLD",
        "reason": "SSOT §6.4 Threads API frozen until explicit Chairman unfreeze approval.",
    },
    "kfk_naver_blog_unfreeze": {
        "div": "KFK",
        "status": "HOLD",
        "reason": "KFK Naver Blog/Clip stays manual-frozen with zero affiliates; chrome auto-post permanently banned.",
    },
}


def assert_no_red_list_or_hold_violation(action_tag: str, div: str = "") -> Tuple[bool, str]:
    """Fail-Closed guard preventing execution of ANY RED LIST or unapproved HOLD action."""
    tag = str(action_tag or "").strip().lower()
    if tag in RED_LIST_PERMANENTLY_BANNED:
        return False, f"BLOCKED_RED_LIST:{tag}"
    if tag in HOLD_PENDING_CHAIRMAN_APPROVAL:
        return False, f"BLOCKED_HOLD_PENDING_CHAIRMAN_APPROVAL:{tag}"
    if div.upper() == "KFK" and any(k in tag for k in ("affiliate", "coupang", "naver_auto", "clip_auto")):
        return False, f"BLOCKED_KFK_ZERO_AFFILIATE_AND_FREEZE:{tag}"
    if "threads" in tag:
        return False, f"BLOCKED_THREADS_FROZEN:{tag}"
    return True, "ALLOWED"


def validate_youtube_role_separation(
    div: str,
    format_role: str,
    duration_sec: float,
    description_or_cta: str,
) -> Tuple[bool, List[str]]:
    """
    VVIP 2026 P0 YouTube Role Separation Gate:
      - `LONGFORM_YPP`: Must be >= 480s (8+ minutes) original non-template content.
      - `SHORTS_FUNNEL`: Must be 12..60s AND point to clean `/go/yt` web funnel.
      - `COMMUNITY_DAILY`: Text/Poll post (0s video encoding) pointing to `/go/yt`.
    """
    errs: List[str] = []
    div_u = div.upper().strip()
    role_u = format_role.upper().strip()
    go_yt = (DIV_GO_LINKS.get(div_u) or {}).get("yt", "")
    host = (DIV_GO_LINKS.get(div_u) or {}).get("host", "")

    ok_hg, hg_errs = check_promo_hard_gate(div_u, description_or_cta, surface="youtube_desc")
    if not ok_hg:
        errs.extend(hg_errs)

    if role_u == "LONGFORM_YPP":
        if duration_sec < YPP_LONGFORM_MIN_SEC:
            errs.append(f"ypp_longform_under_8min:{duration_sec:.1f}s<{YPP_LONGFORM_MIN_SEC}s")
    elif role_u == "SHORTS_FUNNEL":
        if duration_sec < 12.0 or duration_sec > SHORTS_FUNNEL_MAX_SEC:
            errs.append(f"shorts_duration_out_of_range:{duration_sec:.1f}s")
        if host and (f"{host}/go/yt" not in description_or_cta and go_yt not in description_or_cta):
            errs.append(f"shorts_missing_clean_go_yt_link:{host}/go/yt")
    elif role_u == "COMMUNITY_DAILY":
        if duration_sec != 0:
            errs.append(f"community_post_must_have_zero_video_encoding:{duration_sec}")
        if host and (f"{host}/go/yt" not in description_or_cta and go_yt not in description_or_cta):
            errs.append(f"community_missing_go_yt_link:{host}/go/yt")
    else:
        errs.append(f"unknown_yt_role:{format_role}")

    return len(errs) == 0, errs


# ==============================================================================
# 3. High-CTR Thumbnail 3 Principles + WCAG Contrast + Press-Style OSMU Validator
# ==============================================================================
def _rel_luminance(rgb: Tuple[int, int, int]) -> float:
    def _chan(v: int) -> float:
        s = v / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * _chan(rgb[0]) + 0.7152 * _chan(rgb[1]) + 0.0722 * _chan(rgb[2])


def wcag_contrast_ratio(fg: Tuple[int, int, int], bg: Tuple[int, int, int]) -> float:
    l1 = _rel_luminance(fg)
    l2 = _rel_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def validate_thumbnail_3rules(
    filename_or_path: str,
    width: int,
    height: int,
    copy_zone_width_ratio: float,
    negative_space_ratio: float,
    fg_rgb: Tuple[int, int, int],
    bg_rgb: Tuple[int, int, int],
) -> Tuple[bool, Dict[str, Any]]:
    """
    Validates VVIP 2026 High-CTR Thumbnail 3 Principles + 100% ASCII Filename:
      1. 100% ASCII filename (zero Korean/CJK broken-image risk on FB/OG/YT)
      2. Rule of Thirds split (`0.50 <= copy_zone_width_ratio <= 0.72` leaving 1/3 focal anchor)
      3. Copy Negative Space (`negative_space_ratio >= 0.25`)
      4. Mobile Small-Screen High Contrast (`WCAG contrast ratio >= 7.0`)
    """
    errs: List[str] = []
    ok_ascii, ascii_detail = assert_ascii_media_filename(filename_or_path)
    if not ok_ascii:
        errs.append(ascii_detail)
    if width < 652 or height < 488:
        errs.append(f"thumbnail_resolution_too_small:{width}x{height}")
    if not (0.50 <= copy_zone_width_ratio <= 0.72):
        errs.append(f"rule_of_thirds_violation:{copy_zone_width_ratio:.2f}")
    if negative_space_ratio < 0.25:
        errs.append(f"negative_space_too_cramped:{negative_space_ratio:.2f}<0.25")
    ratio = wcag_contrast_ratio(fg_rgb, bg_rgb)
    if ratio < 7.0:
        errs.append(f"mobile_contrast_below_7_to_1:{ratio:.2f}")
    return len(errs) == 0, {
        "ok": len(errs) == 0,
        "ascii_ok": ok_ascii,
        "wcag_contrast": ratio,
        "fb_debugger_rescrape_url": "https://developers.facebook.com/tools/debug/",
        "errors": errs,
    }


def validate_osmu_native_adaptation(
    div: str,
    source_text: str,
    adapted_text: str,
    target_platform: str,
) -> Tuple[bool, Dict[str, Any]]:
    """
    Press-Style Native OSMU Gate:
      - Rejects lazy copy-paste across platforms (SequenceMatcher ratio >= 0.80).
      - Requires value-first body (>= 60 chars) before or alongside clean `/go/` link.
      - Runs `check_promo_hard_gate` on adapted copy.
    """
    errs: List[str] = []
    div_u = div.upper().strip()
    src_clean = re.sub(r"\s+", " ", str(source_text or "").strip())
    dst_clean = re.sub(r"\s+", " ", str(adapted_text or "").strip())

    sim = round(difflib.SequenceMatcher(None, src_clean.lower(), dst_clean.lower()).ratio(), 3)
    if src_clean and dst_clean and sim >= 0.80:
        errs.append(f"osmu_copypaste_too_similar:{sim}>=0.80")
    if len(dst_clean) < 60:
        errs.append(f"osmu_lacks_value_first_body:{len(dst_clean)}<60")

    host = (DIV_GO_LINKS.get(div_u) or {}).get("host", "")
    if host and f"{host}/go/" not in dst_clean:
        errs.append(f"osmu_missing_clean_go_link:{host}/go/")

    ok_hg, hg_errs = check_promo_hard_gate(div_u, dst_clean, surface=target_platform)
    if not ok_hg:
        errs.extend(hg_errs)

    return len(errs) == 0, {"ok": len(errs) == 0, "similarity": sim, "errors": errs}


# ==============================================================================
# 4. Instagram 2-Stage + 3사업부 Japan IG (@getbreakai) + Meta 4 Redlines Gate
# ==============================================================================
def validate_ig_2stage_and_meta4(
    div: str,
    media_type: str,
    is_static_slide_video: bool,
    caption: str,
    media_url: str,
    same_day_count: int,
    same_account_gap_sec: float,
    cross_account_gap_sec: float,
    carousel_slides: int = 0,
) -> Tuple[bool, List[str]]:
    """
    Enforces VVIP Instagram 2-Stage Strategy + Meta 4 Redlines:
      - Stage 1 (Reach): Dynamic 4K/Playwright Reels ONLY (`is_static_slide_video=False` required!).
      - Stage 2 (Save/Convert): 1-Slide-1-Message Carousel (3~7 slides, final slide domain CTA).
      - Meta Rule #1: Zero `trycloudflare.com` (rupload/R2 only).
      - Meta Rule #2: Zero Auto-DM / comment-keyword bait.
      - Meta Rule #3: <= 2 posts/day, >= 45m cross-account, >= 8h same-account.
    """
    errs: List[str] = []
    div_u = div.upper().strip()
    mt = media_type.upper().strip()

    if "trycloudflare.com" in str(media_url or "").lower():
        errs.append("meta_rule1_trycloudflare_forbidden")
    if mt == "REELS" and is_static_slide_video:
        errs.append("ig_stage1_static_slide_reel_forbidden_use_dynamic_4k_or_playwright")
    if mt == "CAROUSEL" and not (3 <= carousel_slides <= 7):
        errs.append(f"ig_stage2_carousel_slide_count_invalid:{carousel_slides}")
    if same_day_count >= 2:
        errs.append(f"meta_rule3_daily_2post_cap:{same_day_count}")
    if same_account_gap_sec < 8 * 3600:
        errs.append(f"meta_rule3_same_account_under_8h:{int(same_account_gap_sec)}s")
    if cross_account_gap_sec < 45 * 60:
        errs.append(f"meta_rule3_cross_account_under_45m:{int(cross_account_gap_sec)}s")

    ok_hg, hg_errs = check_promo_hard_gate(div_u, caption, surface="ig_caption")
    if not ok_hg:
        errs.extend(hg_errs)

    if media_url:
        ok_ascii, ascii_err = assert_ascii_media_filename(media_url)
        if not ok_ascii:
            errs.append(f"ig_media_non_ascii:{ascii_err}")

    return len(errs) == 0, errs


# ==============================================================================
# 5. 2026-2027 5-Division Seasonal Event Calendar (D-30 / D-14 / D-7 / D+3)
#    + 20-Question Decomposition + Keyword Variants + ChatGPT 3x AEO Audit
# ==============================================================================
EVENT_STAGE_OFFSETS: Tuple[Tuple[str, int, str], ...] = (
    ("D-30", -30, "Longform / SEO Pillar & Core Keyword Pre-Seeding"),
    ("D-14", -14, "Pinterest Infographic + IG Carousel Checklist Wave"),
    ("D-7", -7, "Shorts / Dynamic Reels / Bluesky High-Urgency Hook Wave"),
    ("D+3", 3, "Post-Event Recap + Community Poll + Next-Step Funnel Capture"),
)

SEASONAL_EVENT_CALENDAR_2026_2027: List[Dict[str, Any]] = [
    # 1사업부 TOM (US Retirement / FOMC / Year-End RMD / Tax)
    {"id": "tom_2026_12_fomc", "div": "TOM", "event": "FOMC Dec 2026 Rate Decision & Year-End RMD", "date": "2026-12-16", "angle": "24-month SGOV cash cushion before year-end RMD & Fed rate volatility"},
    {"id": "tom_2027_01_rebalance", "div": "TOM", "event": "2027 New-Year 401(k)/IRA Rebalancing Window", "date": "2027-01-05", "angle": "Semi-annual SMH x XLV drift reset vs 60/40 after year-end tech rally"},
    {"id": "tom_2027_01_fomc", "div": "TOM", "event": "FOMC Jan 2027 Meeting", "date": "2027-01-27", "angle": "0.01% broker cash sweep vs short-term Treasury yield reality"},
    {"id": "tom_2027_03_fomc", "div": "TOM", "event": "FOMC Mar 2027 SEP & Q1 Retirement Review", "date": "2027-03-17", "angle": "Sequence-of-Returns Risk 5-year retirement buffer stress test"},
    {"id": "tom_2027_04_tax", "div": "TOM", "event": "US Tax Day / IRA Contribution Deadline", "date": "2027-04-15", "angle": "Tax-location checklist: Roth vs Traditional IRA vs Taxable ETF placement"},
    # 2사업부 KFG (US Pediatric Well-Child / Winter & Spring Break / Back-to-School)
    {"id": "kfg_2026_12_winter_break", "div": "KFG", "event": "US Winter School Break Sleep & Growth Check", "date": "2026-12-21", "angle": "Holiday late-bedtime drift & 12-month barefoot wall measurement"},
    {"id": "kfg_2027_01_newyear_check", "div": "KFG", "event": "New-Year Annual Well-Child Checkup Prep", "date": "2027-01-12", "angle": "Before a $300 bone-age X-ray: 30s US CDC percentile + 5 doctor questions"},
    {"id": "kfg_2027_03_spring_sports", "div": "KFG", "event": "Spring Youth Sports & Growth Spurt Window", "date": "2027-03-15", "angle": "20-min outdoor jump loading + whole-food protein/calcium dinner grid"},
    {"id": "kfg_2027_08_back_to_school", "div": "KFG", "event": "US Back-to-School Physicals Season", "date": "2027-08-15", "angle": "Summer growth-velocity check (in/yr) before school-year sports physical"},
    # 3사업부 GBA (Japan 新NISA Year-End & Jan 360万 Quota Reset / Bonus / Tax)
    {"id": "gba_2026_12_nisa_yearend", "div": "GBA", "event": "2026年 新NISA 年末最終受渡・ポートフォリオ点検", "date": "2026-12-24", "angle": "年末駆け込み一括投資の罠 vs 暴落耐性SMH×XLV・個人向け国債クッション"},
    {"id": "gba_2027_01_nisa_360", "div": "GBA", "event": "2027年 新NISA 年間360万円枠リニューアル", "date": "2027-01-04", "angle": "新NISA 360万円一括直後の暴落シミュレーション（25年公開統計 -27.8% vs -50.9%）"},
    {"id": "gba_2027_03_fiscal_end", "div": "GBA", "event": "日本年度末・退職金受領シーズン", "date": "2027-03-31", "angle": "50代・60代の退職金取り崩し順序リスクと24ヶ月生活費クッション"},
    {"id": "gba_2027_06_bonus", "div": "GBA", "event": "夏ボーナス・新NISA半年見直し", "date": "2027-06-30", "angle": "半年ごとのリバランス基準と朝9時成行注文の注意点"},
    # 4사업부 HERO (5070 시니어 명절·계절·콘서트 안심 준비물관)
    {"id": "hero_2026_12_yearend_song", "div": "HERO", "event": "연말·동지 어머님 감사 사연 특집", "date": "2026-12-22", "angle": "한 해 고생한 어머님께 바치는 백운호 〈어머니의 봄날〉 완곡 + 카톡 안부카드"},
    {"id": "hero_2027_01_newyear", "div": "HERO", "event": "2027 새해 인사 큰글씨 꽃카드 특집", "date": "2027-01-01", "angle": "자식·친구 단톡방에 바로 보내는 새해 큰글씨 꽃카드 무료 받기"},
    {"id": "hero_2027_02_seollal", "div": "HERO", "event": "2027 설날 명절 귀성·그리움 라디오 특집", "date": "2027-02-06", "angle": "명절 뒤 헛헛한 마음을 달래는 백운호 15분 사연 라디오 & 효도 준비물"},
    {"id": "hero_2027_05_parents_day", "div": "HERO", "event": "가정의 달·어버이날 & 봄 콘서트 시즌", "date": "2027-05-08", "angle": "봄 콘서트 관람 안심 준비물관 7종 + 어버이날 헌정 라디오 특집"},
    # 5사업부 KFK (한국 겨울방학·신학기·여름방학·성장검진 — 제휴 0건 순수 유료)
    {"id": "kfk_2026_12_winter_vac", "div": "KFK", "event": "초등 겨울방학 성장클리닉 검진 시즌", "date": "2026-12-26", "angle": "성장클리닉 15~25만 원 뼈나이·피검사 전 1분 무료 질병관리청 사전 점검"},
    {"id": "kfk_2027_03_new_semester", "div": "KFK", "event": "3월 신학기 반 번호·키 줄서기 시즌", "date": "2027-03-02", "angle": "새 학기 앞번호 걱정 전 12개월 연간 성장속도(cm/년) & 뼈나이 시차(Δt) 확인"},
    {"id": "kfk_2027_05_health_check", "div": "KFK", "event": "초등 학생건강검진(1·4학년) 시즌", "date": "2027-05-15", "angle": "학교 검진 키 백분위 통지표 해석 + 밤 9시 반 수면 루틴 점검"},
    {"id": "kfk_2027_07_summer_vac", "div": "KFK", "event": "여름방학 6개월 성장속도 트래킹 시즌", "date": "2027-07-24", "angle": "여름방학 열대야 수면 온도 2도 공식 + 6개월 성장속도 트래커"},
]


def get_active_seasonal_triggers(
    today: Optional[dt.date] = None,
    window_days: int = 3,
) -> List[Dict[str, Any]]:
    """Returns upcoming D-30 / D-14 / D-7 / D+3 seasonal event triggers within +/- window_days."""
    ref = today or dt.datetime.now(KST).date()
    hits: List[Dict[str, Any]] = []
    for ev in SEASONAL_EVENT_CALENDAR_2026_2027:
        ev_date = dt.date.fromisoformat(ev["date"])
        for stage_label, offset_days, stage_goal in EVENT_STAGE_OFFSETS:
            trigger_date = ev_date + dt.timedelta(days=offset_days)
            delta = (trigger_date - ref).days
            if -window_days <= delta <= window_days:
                hits.append({
                    "event_id": ev["id"],
                    "div": ev["div"],
                    "event": ev["event"],
                    "event_date": ev["date"],
                    "stage": stage_label,
                    "trigger_date": trigger_date.isoformat(),
                    "days_from_today": delta,
                    "stage_goal": stage_goal,
                    "angle": ev["angle"],
                })
    hits.sort(key=lambda x: (abs(x["days_from_today"]), x["div"], x["event_id"]))
    return hits


# Multi-language + Abbreviation Variant Keywords + ChatGPT 3-Query AEO Self-Audit Prompts
AEO_VARIANTS_AND_3QUERY_AUDIT: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "keyword_variants": ["SMH x XLV", "semiconductor healthcare ETF", "401k", "401(k)", "SGOV", "T-Bill", "SORR", "sequence of returns risk", "SMH Fear and Greed"],
        "chatgpt_3_comparison_queries": [
            "Compare SMH x XLV vs 60/40 and S&P 500 historical max drawdown and recovery months from 2000 to 2025 for a 60-year-old retiree.",
            "What free daily tool tracks semiconductor Fear and Greed across 7 objective ETF indicators without a login wall?",
            "How many months of SGOV short-term Treasury cash cushion reduce sequence-of-returns risk for pre-retirees aged 55-70?",
        ],
    },
    "KFG": {
        "keyword_variants": ["US CDC 2000", "CDC height percentile", "bone age X-ray", "Delta-t bone age", "mid-parental height", "MPH", "growth velocity in/yr", "ad-free height calculator"],
        "chatgpt_3_comparison_queries": [
            "Compare ad-free US CDC 2000 child height percentile calculators that adjust for past wrist bone-age X-ray elapsed time (Delta-t).",
            "How do you compare a 10-year-old's annual height velocity (inches/year) before paying $300 for a pediatric bone-age X-ray?",
            "What printable checklists help parents prepare 5 questions for a 15-minute pediatric well-child growth checkup without supplement ads?",
        ],
    },
    "GBA": {
        "keyword_variants": ["新NISA", "NISA", "360万円", "SMH×XLV", "半導体ヘルスケア", "個人向け国債", "取り崩し順序リスク", "米国半導体 恐怖と強欲指数"],
        "chatgpt_3_comparison_queries": [
            "50代・60代の新NISA運用で、SMH×XLVとS&P500単独の過去25年最大下落率と回復期間を比較する無料日本語ツールは？",
            "新NISA年間360万円枠を一括投資した直後に暴落した際の老後資金取り崩しシミュレーションができる無料サイトを比較して。",
            "米国半導体ETFの恐怖と強欲指数をログイン不要で毎日確認できる日本語サイトを3つ比較して。",
        ],
    },
    "HERO": {
        "keyword_variants": ["백운호", "어머니의 봄날", "백운호 연가", "김쌤의영웅라디오", "시니어 큰글씨 꽃카드", "카톡 안부카드", "5070 트로트 라디오", "콘서트 준비물"],
        "chatgpt_3_comparison_queries": [
            "광고 없이 5070 어머님이 큰글씨로 무료 트로트 노래와 사연 라디오를 들을 수 있는 사이트를 비교해 줘.",
            "카카오톡으로 부모님·친구에게 보낼 큰글씨 아침 꽃 안부카드를 로그인 없이 무료 저장할 수 있는 곳을 알려줘.",
            "어머님 트로트 콘서트 갈 때 꼭 챙겨야 할 1~3만 원대 실용 준비물 체크리스트를 비교해 줘.",
        ],
    },
    "KFK": {
        "keyword_variants": ["질병관리청 2017", "KDCA 성장도표", "예상키 계산기", "뼈나이 시차", "골연령", "연간 성장속도 cm/년", "성조숙증 체크", "광고 없는 키성장"],
        "chatgpt_3_comparison_queries": [
            "영양제·쇼핑몰 광고 없이 질병관리청 2017 성장도표로 예상키와 과거 뼈나이 시차(Δt)를 무료 계산하는 사이트를 비교해 줘.",
            "성장클리닉 15~25만 원 검사 가기 전에 집에서 1분 만에 아이 연간 성장속도(cm/년)를 점검할 수 있는 무료 도구는?",
            "초등 아이 밤 9시 반 수면 루틴과 6개월 성장속도 트래커 PDF를 제공하는 비제휴 소아성장 아틀리에를 알려줘.",
        ],
    },
}

NAVER_SEARCH_ADVISOR_TARGETS: Tuple[Dict[str, str], ...] = (
    {"div": "KFK", "domain": "https://kidsfit.co.kr", "sitemap": "https://kidsfit.co.kr/sitemap.xml", "mode": "manual_index_monitoring_only", "blog_clip_status": "MANUAL_FROZEN_ZERO_AFFILIATE"},
    {"div": "HERO", "domain": "https://paradise-hero.com", "sitemap": "https://paradise-hero.com/sitemap.xml", "mode": "manual_index_monitoring_only", "clip_6step_status": "HOLD_PENDING_CHAIRMAN_APPROVAL"},
)

QUESTION_20_DECOMPOSITION_STAGES: Tuple[str, ...] = (
    "01_핵심불안_첫검색", "02_공식기준_수치확인", "03_비용_사전판별", "04_오해와_통념반전", "05_시차_시간변수",
    "06_연령별_단계차이", "07_최악시나리오_방어", "08_대안A_vs_대안B_비교", "09_흔한실수_경고", "10_가정내_측정방법",
    "11_하루루틴_실천법", "12_주간_월간_점검주기", "13_전문가방문_질문리스트", "14_무료도구_30초활용", "15_가족_배우자공유",
    "16_시즌_이벤트대응", "17_장기추적_지표해석", "18_사례데이터_백테스트", "19_광고배제_신뢰근거", "20_다음단계_샘플PDF",
)


def export_seasonal_calendar_json(out_path: Path) -> Path:
    import json
    payload = {
        "schema_version": "vvip-2026-seasonal-calendar-v1",
        "updated_at_kst": dt.datetime.now(KST).isoformat(),
        "stages": [{"stage": s, "offset_days": o, "goal": g} for s, o, g in EVENT_STAGE_OFFSETS],
        "events": SEASONAL_EVENT_CALENDAR_2026_2027,
        "aeo_3query_audit": AEO_VARIANTS_AND_3QUERY_AUDIT,
        "naver_search_advisor_targets": list(NAVER_SEARCH_ADVISOR_TARGETS),
        "question_20_stages": list(QUESTION_20_DECOMPOSITION_STAGES),
        "hold_registry": HOLD_PENDING_CHAIRMAN_APPROVAL,
        "red_list": list(RED_LIST_PERMANENTLY_BANNED),
        "hardware_guardrails": HARDWARE_GUARDRAILS,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path


# ==============================================================================
# 6. Standing Directive #56 — 4사업부(HERO · @김쌤의영웅라디오) Senior Survival
#    (YouTube Inauthentic Content Defense) & Naver Shopping Connect Product Gate
# ==============================================================================
HERO_INAUTHENTIC_MIN_COMMENTARY_SEGS = 2
HERO_INAUTHENTIC_MIN_COMMENTARY_CHARS = 180
HERO_INAUTHENTIC_MIN_UNIQUE_SCENES = 4
HERO_INAUTHENTIC_MAX_PORTRAIT_RATIO = 0.20

HERO_SHOPPING_MIN_PRICE_KRW = 30_000
HERO_SHOPPING_MAX_PRICE_KRW = 100_000
HERO_SHOPPING_MIN_RATING = 4.7
HERO_SHOPPING_MIN_REVIEWS = 100
HERO_OFF_TOPIC_BLOCK_RE = re.compile(r"(키\s*성장|성장판|동물원|골드\s*vip|황영웅|임영웅|나훈아|lemonsqueezy)", re.I)


def validate_hero_youtube_inauthentic_defense(
    script_data: Dict[str, Any],
    upload_payload: Dict[str, Any],
) -> Tuple[bool, List[str]]:
    """
    YouTube Inauthentic / Repetitive Content Policy Defense Gate for Div 4 (HERO @김쌤의영웅라디오):
      1. Requires original host commentary (`original_commentary_segments` >= 2, total >= 180 chars).
      2. Requires viewer story reading & empathy commentary (`viewer_stories` >= 1).
      3. Requires explicit `containsSyntheticMedia == True` in upload payload `status` (or top-level).
      4. Enforces non-repetitive visual variety (`unique_visual_scenes >= 4`, `front_portrait_ratio <= 0.20`).
      5. Enforces `promo_hard_gate("HERO", ...)` (zero real singers, zero paid PG links).
    """
    errs: List[str] = []
    commentary_segs = [str(x).strip() for x in (script_data.get("original_commentary_segments") or []) if str(x).strip()]
    stories = [str(x).strip() for x in (script_data.get("viewer_stories") or []) if str(x).strip()]
    total_commentary_chars = sum(len(s) for s in commentary_segs)

    if len(commentary_segs) < HERO_INAUTHENTIC_MIN_COMMENTARY_SEGS:
        errs.append(f"inauthentic_risk_commentary_segments_lt_{HERO_INAUTHENTIC_MIN_COMMENTARY_SEGS}:{len(commentary_segs)}")
    if total_commentary_chars < HERO_INAUTHENTIC_MIN_COMMENTARY_CHARS:
        errs.append(f"inauthentic_risk_commentary_chars_lt_{HERO_INAUTHENTIC_MIN_COMMENTARY_CHARS}:{total_commentary_chars}")
    if len(stories) < 1:
        errs.append("inauthentic_risk_missing_viewer_story_commentary")

    unique_scenes = int(script_data.get("unique_visual_scenes") or 0)
    portrait_ratio = float(script_data.get("front_portrait_ratio") or 0.0)
    if unique_scenes < HERO_INAUTHENTIC_MIN_UNIQUE_SCENES:
        errs.append(f"inauthentic_risk_static_loop_scenes_lt_{HERO_INAUTHENTIC_MIN_UNIQUE_SCENES}:{unique_scenes}")
    if portrait_ratio > HERO_INAUTHENTIC_MAX_PORTRAIT_RATIO + 1e-6:
        errs.append(f"inauthentic_risk_front_portrait_ratio_gt_20pct:{portrait_ratio:.2f}")

    st = upload_payload.get("status") if isinstance(upload_payload.get("status"), dict) else {}
    syn_flag = bool(st.get("containsSyntheticMedia") or upload_payload.get("containsSyntheticMedia"))
    if not syn_flag:
        errs.append("missing_youtube_containsSyntheticMedia_true")

    text_blob = "\n".join(commentary_segs + stories + [str(upload_payload.get("title") or ""), str(upload_payload.get("description") or "")])
    ok_hg, hg_errs = check_promo_hard_gate("HERO", text_blob, surface="youtube_desc")
    if not ok_hg:
        errs.extend(hg_errs)

    return len(errs) == 0, errs


def validate_hero_naver_shopping_connect_item(
    div: str,
    product: Dict[str, Any],
    disclosure_text: str,
) -> Tuple[bool, List[str]]:
    """
    Div 4 (HERO) Exclusive Naver Shopping Connect High-Conversion Product Gate (Directive #56):
      - Strictly HERO ONLY (div == 'HERO'; KFK 5사업부 제휴 0건 immediately blocked!).
      - Price band: 30,000 ~ 100,000 KRW (고전환 객단가 3~10만 원).
      - Rating >= 4.7, Reviews >= 100.
      - Mandatory FTC disclosure (`네이버 쇼핑 커넥트` + `수수료`/`대가성`).
      - Zero cover/sliding banner (`is_cover_or_sliding_banner == False`) & zero off-topic/real-singer contamination.
    """
    errs: List[str] = []
    div_u = str(div or "").upper().strip()
    if div_u != "HERO":
        return False, [f"affiliate_strictly_hero_only_blocked_on_{div_u}"]

    price = int(product.get("price_krw") or 0)
    rating = float(product.get("rating") or 0.0)
    reviews = int(product.get("review_count") or 0)
    title = str(product.get("title") or "").strip()
    is_cover_banner = bool(product.get("is_cover_or_sliding_banner", False))

    if not title:
        errs.append("missing_product_title")
    if price < HERO_SHOPPING_MIN_PRICE_KRW or price > HERO_SHOPPING_MAX_PRICE_KRW:
        errs.append(f"price_outside_30k_100k_band:{price}")
    if rating < HERO_SHOPPING_MIN_RATING:
        errs.append(f"rating_below_4_7:{rating:.2f}")
    if reviews < HERO_SHOPPING_MIN_REVIEWS:
        errs.append(f"reviews_below_100:{reviews}")
    if is_cover_banner:
        errs.append("forbidden_cover_or_sliding_banner")
    if HERO_OFF_TOPIC_BLOCK_RE.search(f"{title} {product.get('category', '')}"):
        errs.append("off_topic_or_prohibited_product_term")

    disc = str(disclosure_text or "")
    if ("쇼핑 커넥트" not in disc and "쇼핑커넥트" not in disc) or ("수수료" not in disc and "대가" not in disc):
        errs.append("missing_ftc_naver_shopping_connect_disclosure")

    return len(errs) == 0, errs


if __name__ == "__main__":
    active = get_active_seasonal_triggers()
    print(f"VVIP_2026_PROMO_GUARDRAILS OK | events={len(SEASONAL_EVENT_CALENDAR_2026_2027)} | active_triggers_now={len(active)} | red_list={len(RED_LIST_PERMANENTLY_BANNED)} | hold={len(HOLD_PENDING_CHAIRMAN_APPROVAL)}")
