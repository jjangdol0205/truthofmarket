#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dream Company — 365-Day Cloud Unattended Auto-Promo Runner (Stage 4-2 Persona + 3-Stage Single Template)
================================================================================
Aligned 100% with `hq_5div_promo_audit_20261123.md`:
1. 1 Account = 1 Fixed Voice ID + 1 Fixed Signature Space (`PERSONA_TEMPLATES`):
   - [TOM · KFG · GBA · KFK — 3-Stage Combined Single Template]:
     * [0~3s] Fixed Signature Space (Flow Vault 1080p evening study desk / warm ivory children's room) + 1-line evening empathy
     * [4~25s] Live Real-UI Screen Demo (`SMH Fear & Greed` gauge / 60s US CDC & KDCA calculator / 2p free sample PDF) + 1 core data/habit
     * [Last 5s] Either/Or Comment Question + Pinned Comment UTM link (HUD strictly placed in lower safe zone Y>=1420; ZERO distorted AI faces!)
   - [HERO `백운호` — 1st-Person Eye-Contact Pure Emotion Single Template]:
     * Fixed Google Flow Master Clip Pool (zero ongoing Flow video cost!)
     * Daily new warm greeting + 12~15s MANDATORY real `lyria-3.5` Baek Woon-ho vocal highlight (HARD GATE: 0-sec song bait IMPOSSIBLE!)
     * 2~3 Part Serialized Life Story Radio Theater (14m00s~14m40s Tue/Fri with next-episode cliffhanger!)
     * Transparent AI virtual singer disclosure (`"마음을 노래하는 AI 가상 트로트 가수 백운호"`)
2. Hard Auto-Gates BEFORE ANY Publish:
   - Official `.srt` caption NON-EMPTY gate (`check_srt_gate`)
   - `#5 Outbound Allowlist` (`outbound_allowlist.py`) — ONLY official 5 YT/IG accounts allowed!
   - Expanded division banned strings (`황영웅`, `Brain LQ`, `Clinical`, `Diagnosis`, `Prescription`, `1:1`, `クオンツ`, `#kfg-bone-age-interpreter`, `아이클타임`, `칼마디`, `락토바이오`, `trycloudflare.com`, `□`)
   - HERO vocal highlight >= 12.0s gate (`HERO_MIN_VOCAL_HIGHLIGHT_SEC = 12.0`)
3. Mandatory Pinned Comment UTM + Either/Or Comment Question on every YT/IG publish.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
from outbound_allowlist import (  # noqa: E402
    ALLOWED_IG_ACCOUNTS,
    OutboundAllowlistError,
    assert_allowed_ig_target,
    assert_allowed_yt_channel,
    sanitize_and_classify_ig_token,
)
from promo_hard_gate import (  # noqa: E402
    DUPLICATE_COOLDOWN_DAYS,
    DUPLICATE_SIMILARITY_MAX,
    ENDING_CTA_BY_DIV,
    FLAGSHIP_16X9_GUIDE_BY_DIV,
    HERO_COMMERCE_SAFE_HOOKS_3,
    HERO_CUT4_KAKAO_CARD_FULL,
    HERO_CUT4_KAKAO_CARD_LINE1,
    HERO_CUT4_KAKAO_CARD_LINE2,
    HERO_DJ_OUTRO_SPOKEN_KO,
    HERO_FTC_DISCLOSURE_LINE,
    HERO_SPOKEN_URL_FORBIDDEN_RE,
    IG_FLOW_BROLL_ONLY_DIVS,
    OFFICIAL_PLAYLIST_BY_DIV,
    append_ab_utm_suffix,
    assert_caption_matches_video_script,
    assert_yt_title_complete_70,
    build_ab_go_link,
    build_clean_go_link,
    build_clean_social_comment,
    build_hero_safe_commerce_post,
    build_ig_caption_with_line1_cta,
    build_seamless_loop_script,
    build_short_link_bridge_audit,
    check_21d_duplicate_cooldown_gate,
    check_hero_lyric_sync_catalog_gate,
    check_ig_reset_48h_cooldown,
    check_promo_hard_gate,
    check_script_audio_integrity_gate,
    check_textbook_opening_gate,
    check_youtube_release_3gates,
    clamp_flow_hook_duration_sec,
    compute_yt_publish_at_iso,
    dedupe_youtube_description_title,
    enforce_internal_check_probe,
    format_clean_complete_yt_title,
    is_tom_scheduled_publish_window,
    normalize_japanese_tts_text,
    normalize_korean_tts_text,
    pick_rotating_comment_question,
    scrub_ai_slop,
    strip_unsupported_yt_api_fields,
    validate_hero_commerce_promo_copy,
)
from flow_character_track import (  # noqa: E402
    FLOW_BROLL_SLOT_B_DIVS,
    SLOT_B_BROLL_INTRO_SEC,
    build_live_date_badge,
    check_flow_character_eligibility,
    compose_flow_character_short,
    compose_flow_short_drama_short,
    extract_reel_cover_frame,
    get_active_pilot_divs,
    select_slot_b_flow_broll_clip,
)
from taste_evaluator import (  # noqa: E402
    PASS_THRESHOLD as TASTE_PASS_THRESHOLD,
    evaluate_and_refine_for_taste,
)
from voice_of_8_loader import (  # noqa: E402
    build_voice_of_8_prompt_directive,
    ground_copy_with_voice_of_8,
    load_voice_of_8,
    pick_voice_of_8_hook,
    validate_voice_of_8_sanctuary,
)
from promo_champion_challenger import allocate_70_30_slot  # noqa: E402
try:
    from brand_signature import append_brand_signature, increment_episode  # noqa: E402
except Exception:  # fail-open if module absent
    def append_brand_signature(div: str, base_text: str, channel: str = "yt", episode: Any = None, path: Any = None, max_total_len: Any = None) -> str:  # type: ignore[misc]
        return str(base_text or "")

    def increment_episode(div: str, dry_run: bool = True, path: Any = None, mirror_div1: bool = True) -> int:  # type: ignore[misc]
        return 0
from real_ui_mobile_recorder import (  # noqa: E402
    RealUIAutoGateError,
    record_html_motion_chart_clip,
    record_kfk_expected_height_result_ui_clip,
    record_mobile_real_ui_clip,
    select_real_ui_rotation_target,
)
from zero_ai_video_composer import (  # noqa: E402
    _pick_font as _pick_lang_font,
    compose_directive72_hybrid_short,
    compose_directive73_notts_short,
    compose_zero_ai_short,
    draw_safezone_ending_cta_box,
    get_cached_faceless_stock_clip,
)
from flow_clip_normalizer import (  # noqa: E402
    OUTPUT_CLIPS_ROOT as D72_FLOW_CLIPS_ROOT,
    select_flow_clip_smart_lru,
)

ROOT = Path(__file__).resolve().parent.parent
HISTORY_PATH = ROOT / "data" / "promo_history.json"
FLOW_MANIFEST_CANDIDATES = [
    ROOT / "flow_vault" / "manifest.json",
    ROOT / "data" / "flow_vault_manifest.json",
]
HERO_VOCAL_POOL_DIR = ROOT / "4사업부" / "assets" / "audio"
CACHE_DIR = Path(__file__).resolve().parent / ".cache"
WORK_DIR = CACHE_DIR / "work"

KST = dt.timezone(dt.timedelta(hours=9))

MAX_DAILY_YT_UPLOADS = 5
MAX_WEEKLY_LYRIA_CALLS = 2
HERO_RADIO_MIN_SEC = 840.0  # 14m00s
HERO_RADIO_MAX_SEC = 880.0  # 14m40s
HERO_MIN_VOCAL_HIGHLIGHT_SEC = 12.0  # Hard gate: prevents 0-sec vocal bait permanently!

BANNED_STRINGS = [
    "황영웅",
    "임영웅",
    "나훈아",
    "Brain LQ",
    "KISFIT Bio Labs",
    "Bio Labs",
    "Clinical",
    "Diagnosis",
    "Prescription",
    "#kfg-bone-age-interpreter",
    "クオンツ",
    "아이클타임",
    "칼마디",
    "락토바이오",
    "lemonsqueezy.com",
    "trycloudflare.com",
    "□",
    "님님",
]

PERSONA_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "template_mode": "3stage_real_ui_combined",
        "voice_id": "en-US-AndrewMultilingualNeural",
        "signature_space": "Calm evening wood study desk with warm brass lamp",
        "real_ui_targets": [
            "https://truthofmarket.com/smh-fear-greed",
            "https://truthofmarket.com/assets/downloads/tom_sample_2p.pdf",
        ],
        "hud_safe_y_min": 1420,
        "either_or_questions": [
            "Retirement cash buffer outside stocks: 1) 12 months or 2) 24 months? Reply 1 or 2.",
            "Social Security timing (62 vs 67 vs 70): 1) claim at 62 or 2) wait to 67-70? Reply 1 or 2.",
            "In a -20% drop with withdrawals: 1) hold 24-month T-bills or 2) sell stocks? Reply 1 or 2.",
        ],
    },
    "KFG": {
        "template_mode": "3stage_real_ui_combined",
        "voice_id": "en-US-AvaMultilingualNeural",
        "signature_space": "Warm ivory sunlit child bedroom & wooden doorway ruler",
        "real_ui_targets": [
            "https://kisfitglobal.com/",
            "https://kisfitglobal.com/assets/downloads/kfg_sample_2p.pdf",
        ],
        "hud_safe_y_min": 1420,
        "either_or_questions": [
            "Parent height avg has ±3.3 in error: 1) use formula or 2) US CDC curve? Reply 1 or 2.",
            "Checking height today: 1) (Dad+Mom ± 5\")/2 guess or 2) US CDC percentile? Reply 1 or 2.",
            "Where do you log height: 1) doorframe wall or 2) phone notes? Reply 1 or 2.",
        ],
    },
    "GBA": {
        "template_mode": "3stage_real_ui_combined",
        "voice_id": "ja-JP-KeitaNeural",
        "signature_space": "Calm Japanese evening study desk with warm amber lamplight",
        "real_ui_targets": [
            "https://getbreakai.com/jp/smh-fear-greed",
            "https://getbreakai.com/jp/downloads/gba_jp_sample_2p.pdf",
        ],
        "hud_safe_y_min": 1420,  # Strictly below face/eye zone!
        "either_or_questions": [
            "新NISA 2,000万円の暴落対策、どちら派ですか？ ①株100% ②24ヶ月安全資金（①か②で教えてください）",
            "老後の取り崩し順序、決めていますか？ ①国債24ヶ月・特定・新NISA順 ②まだ未定（①か②で教えてください）",
            "50代からの新NISAの積み方、どちら派ですか？ ①一括投資 ②毎月コツコツ（①か②で教えてください）",
        ],
    },
    "HERO": {
        "template_mode": "hero_1st_person_eyecontact_master_pool",
        "voice_id": "ko-KR-InJoonNeural",
        "signature_space": "Baek Woon-ho 1st-person front-facing warm eye-contact Flow master pool ($0/day)",
        "ai_disclosure_line": "마음을 노래하는 AI 가상 트로트 가수 백운호 (白雲湖)",
        "min_vocal_highlight_sec": HERO_MIN_VOCAL_HIGHLIGHT_SEC,
        "serialized_story_format": "2~3부작 연속 인생 사연 극장 (1부 끝 다음 화 결말·신곡 예고 클리프행어 필수)",
        "hud_safe_y_min": 1380,
        "either_or_questions": [
            "어머님이 가장 그리운 계절은 봄날인가요, 가을녘인가요? 댓글로 한 줄 남겨주세요.",
            "오늘 밤 더 듣고 싶은 백운호 노래는 〈어머니의 봄날〉인가요, 〈백운호 연가〉인가요?",
            "아침 단톡방 안부 인사, 글자보다 꽃그림 카드가 더 반가우신가요?",
        ],
    },
    "KFK": {
        "template_mode": "3stage_real_ui_combined",
        "voice_id": "ko-KR-SunHiNeural",
        "signature_space": "Warm ivory evening child room & family dining table",
        "real_ui_targets": [
            "https://kidsfit.co.kr/",
            "https://kidsfit.co.kr/kfk_sample_2p.pdf",
        ],
        "hud_safe_y_min": 1420,
        "either_or_questions": [
            "우리 아이 질병관리청 키 백분위: 1번 50백분위 이상 vs 2번 뼈나이 ±2년 먼저 확인 (1번/2번으로 남겨주세요)",
            "부모 키 공식(±8.5cm 오차): 1번 유전 공식만 참고 vs 2번 질병관리청 백분위 확인 (1번/2번으로 남겨주세요)",
            "아이 키는 주로 어떻게 확인하세요? 1번 매달 집에서 기록 vs 2번 영유아·학교 검진만 (1번/2번으로 남겨주세요)",
        ],
    },
}

# Standing Directive #74 (2026-12-10): Meta-Measured 5-Division Winner Hooks Registry
META_WINNER_HOOKS_D74: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "primary_hooks": [
            "The Market Recovered. Their Money Didn't.",
            "12 Months vs 24 Months vs 5 Years: Your Retirement Cash Buffer Debate",
            "Social Security at 62 vs 67 vs 70: The Bridge Math Retirees Debate",
        ],
        "locked_first_comment": "Retirement cash buffer outside stocks: 1) 12 months or 2) 24 months? Reply 1 or 2.",
        "cash_buffer_label": "24-Month T-Bill Buffer",
    },
    "KFG": {
        "primary_hooks": [
            "Parent Height Formula (Dad + Mom ± 5\") ÷ 2 Can Miss by ±3.3 Inches",
            "Same Parent Height, 3.3 Inches Apart: Check Your Child's US CDC Percentile",
        ],
        "formula_label": "(Dad + Mom ± 5\") ÷ 2 (±3.3 in / ±8.5 cm)",
        "locked_first_comment": "Parent height avg has ±3.3 in error: 1) use formula or 2) US CDC curve? Reply 1 or 2.",
    },
    "GBA": {
        "primary_hooks": [
            "新NISA 2,000万円が暴落で半減する恐怖を防ぐ3段階の取り崩し順",
            "新NISA 2,000万円を株100%で持つか24ヶ月安全資金を分けるか",
        ],
        "withdrawal_order_3step": "①個人向け国債・預金24ヶ月 → ②特定口座 → ③新NISA温存",
        "first_frame_disclaimer": "※年利3%・5%試算／元本保証なし（投資助言ではありません）",
        "locked_first_comment": "新NISA 2,000万円の暴落対策、どちら派ですか？ ①株100% ②24ヶ月安全資金（①か②で教えてください）",
    },
    "HERO": {
        "commerce_safe_hooks_3": HERO_COMMERCE_SAFE_HOOKS_3,
        "ftc_disclosure_line": HERO_FTC_DISCLOSURE_LINE,
        "story_shorts_rules": "zero_mid_body_web_ui | containsSyntheticMedia=true | zero_real_singers",
    },
    "KFK": {
        "primary_hooks": [
            "아빠 170·엄마 158인데 예상키 180? 부모 키 공식 오차의 비밀",
            "우리 아이 몇 백분위? 질병관리청 성장도표 1분 무료 확인 기준",
            "같은 초등 3학년인데 뼈나이 ±2년 차이, 남은 성장 시간 달라집니다",
        ],
        "locked_first_comment": "우리 아이 질병관리청 키 백분위: 1번 50백분위 이상 vs 2번 뼈나이 ±2년 먼저 확인 (1번/2번으로 남겨주세요)",
        "non_medical_notice": "※ 본 안내는 질병관리청 공개 통계 기반 가정용 교육·성장 기록 참고 정보이며 의료 행위가 아닙니다.",
    },
}

DIV_CONFIGS: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "site": "https://truthofmarket.com/",
        "study_url": "https://truthofmarket.com/",
        "sample_pdf": "https://truthofmarket.com/assets/downloads/tom_sample_2p.pdf",
        "yt_handle": "@TruthOfMarketUS",
        "ig_handle": "@truthofmarket",
        "lang": "en",
        "forbidden_domains": ["kisfitglobal.com", "getbreakai.com", "paradise-hero.com", "kidsfit.co.kr"],
        "open_loop_cta": "Free 60-Second Retirement Crash Check & 2-Page Sample PDF:",
        "topics": [
            ("tom_market_recovered_money_didnt", "The Market Recovered. Their Money Didn't."),
            ("tom_cash_buffer_12_24_60mo", "12 Months vs 24 Months vs 5 Years: Your Retirement Cash Buffer Debate"),
            ("tom_social_security_62_67_70", "Social Security at 62 vs 67 vs 70: The Bridge Math Retirees Debate"),
            ("tom_401k_5yr_crash_math", "Why a Crash in Your First 5 Years of 401(k) Withdrawals Costs 9 Years"),
            ("tom_24mo_treasury_shield", "Do Not Sell Stocks in a Slump: How 24 Months of T-Bills Held Up"),
            ("tom_medicare_irmaa_2400", "The $2,400 Medicare IRMAA Tax Cliff That Hits Retirees Two Years Late"),
            ("tom_idle_cash_001_sweep", "0.01% Bank Sweep vs Short Treasuries: Illustrative ~$3,800-$4,000/yr Gap per $100K"),
            ("tom_lost_decade_2000_2010", "When US Stocks Paid 0% for 10 Years, Cash Buffers Saved Retirees"),
            ("tom_56mo_vs_17mo_balance", "Why 100% Tech Took 56 Months to Recover vs 17 Months Balanced"),
            ("tom_rmd_age73_bracket_jump", "How Age 73 Required Withdrawals Push Calm Retirees Into a Higher Tax Bracket"),
        ],
    },
    "KFG": {
        "site": "https://kisfitglobal.com/",
        "study_url": "https://kisfitglobal.com/",
        "sample_pdf": "https://kisfitglobal.com/assets/downloads/kfg_sample_2p.pdf",
        "yt_handle": "@kisfitglobal",
        "ig_handle": "@kisfitglobal",
        "lang": "en",
        "forbidden_domains": ["truthofmarket.com", "getbreakai.com", "paradise-hero.com", "kidsfit.co.kr", "iherb.com", "amazon.com"],
        "open_loop_cta": "Free 30-Second US CDC Height Percentile Check (No Email Wall, Zero Supplement Ads):",
        "topics": [
            ("kfg_meta_mid_parental_33in", "Parent Height Formula (Dad + Mom ± 5\") ÷ 2 Can Miss by ±3.3 Inches"),
            ("kfg_meta_cdc_age_percentile", "Same Parent Height, 3.3 Inches Apart: Check Your Child's US CDC Percentile"),
            ("kfg_myth_parent_avg_35in", "Don't Just Average Mom and Dad's Height — Tanner Range Spreads ~3.3-3.5 Inches"),
            ("kfg_myth_first_period_2yr", "Most Girls Finish Growing 2 Years After Their First Period — Check Pace Early"),
            ("kfg_myth_bone_age_6mo_drift", "A Wrist Bone-Age Note From 6 Months Ago Can Already Be Off by 2 Inches"),
            ("kfg_myth_tallest_3rd_grader", "Why the Tallest 3rd Grader Often Stops Growing First in Middle School"),
            ("kfg_myth_morning_vs_evening_cm", "Kids Measure Half an Inch Shorter by Bedtime — Track Height Fairly"),
            ("kfg_myth_shoe_size_spurt", "Two Shoe Sizes in 6 Months? The Growth Spurt Window Parents Often Miss"),
            ("kfg_myth_90sec_pediatric_chart", "Pediatricians Get 90 Seconds for the Chart — Watch This Yearly Pace Number"),
            ("kfg_myth_puberty_18mo_jump", "During Puberty, Bone Age Can Jump 18 Months Inside 12 Calendar Months"),
        ],
    },
    "GBA": {
        "site": "https://getbreakai.com/jp/",
        "study_url": "https://getbreakai.com/jp/",
        "sample_pdf": "https://getbreakai.com/jp/downloads/gba_jp_sample_2p.pdf",
        "yt_handle": "@GetBreakAI",
        "ig_handle": "@getbreakai",
        "lang": "ja",
        "forbidden_domains": ["truthofmarket.com", "kisfitglobal.com", "paradise-hero.com", "kidsfit.co.kr"],
        "open_loop_cta": "無料60秒・50代からの新NISA25年統計＆老後防衛チェック:",
        "topics": [
            ("gba_meta_nisa_2000m_halving_order", "新NISA 2,000万円が暴落で半減する恐怖を防ぐ3段階の取り崩し順"),
            ("gba_meta_stock100_vs_24mo_cushion", "新NISA 2,000万円を株100%で持つか24ヶ月安全資金を分けるか"),
            ("gba_warn_24mo_cash_bucket", "暴落の年に生活費を株から売ると資産寿命が5年縮む理由"),
            ("gba_warn_50s_yen_double_hit", "50代の新NISA、株安と円高が同時に来た年の取り崩し計算"),
            ("gba_warn_kokusai_vs_teiki", "1,000万円を普通預金に置く前に比べる個人向け国債との差"),
            ("gba_warn_9am_market_order", "朝9時の成行注文、50代の新NISAで損しやすい理由"),
            ("gba_warn_360m_lump_sum", "新NISA年間360万円、一括と分割で何が変わる？"),
            ("gba_warn_1200m_growth_cap", "新NISA1,800万円に米国ETFを入れると600万円余る仕組み"),
            ("gba_warn_bank_counter_set", "退職金が入った日、銀行の定期と投信セットを選ぶ前に知る数字"),
            ("gba_warn_10pct_yield_principal", "利回り10%の高配当ファンドで元本が減る老後の算数"),
        ],
    },
    "HERO": {
        "site": "https://paradise-hero.com/vip.html",
        "study_url": "https://paradise-hero.com/radio.html",
        "sample_pdf": "https://paradise-hero.com/vip.html",
        "yt_handle": "@김쌤의영웅라디오",
        "ig_handle": "@paradise_hero1",
        "lang": "ko",
        "forbidden_domains": ["truthofmarket.com", "kisfitglobal.com", "getbreakai.com", "kidsfit.co.kr"],
        "open_loop_cta": "자식·친구에게 카톡으로 보내는 오늘의 큰글씨 안부카드 무료 받기(paradise-hero.com):",
        "commerce_safe_hooks": HERO_COMMERCE_SAFE_HOOKS_3,
        "ftc_disclosure_line": HERO_FTC_DISCLOSURE_LINE,
        "topics": [
            ("hero_dawn_station_mother", "새벽 정거장 손 흔드시던 우리 엄마가 그리울 때 — 백운호 〈고향역 첫차〉"),
            ("hero_drawer_letter_10yr", "어머니 부엌 서랍 속 편지를 10년 만에 열어본 큰아들의 답장"),
            ("hero_40yr_lunchbox_father", "새벽 4시 반 첫차 타며 40년 가족을 지킨 아버님의 낡은 도시락 가방"),
            ("hero_10pm_livingroom", "어머님, 오늘 하루도 애쓰셨지요? 밤 10시 텅 빈 거실에 첫 소절만 틀어두세요"),
            ("hero_apron_spring_memory", "꽃무늬 앞치마에 남몰래 눈물 닦으시던 어머님 이름 석 자를 오늘 불러드립니다"),
            ("hero_hometown_persimmon_tree", "가을바람 불면 고향 마당 감나무 아래 서 계시던 할머니 생각이 납니다"),
            ("hero_daughter_fridge_note", "명절 끝나고 시집간 딸이 친정 냉장고 문에 몰래 붙이고 간 세 줄 쪽지"),
            ("hero_rainy_market_umbrella", "장날 비 쏟아지던 저녁, 막내 업고 비닐우산 씌워주시던 어머님의 등"),
            ("hero_husband_white_envelope", "결혼 40년 만에 무뚝뚝한 남편이 식탁 위에 놓고 간 하얀 봉투 한 장"),
            ("hero_son_first_paycheck", "첫 월급 타서 빨간 내복 사 오던 날 밤, 어머님이 등 돌려 우셨던 이유"),
            ("hero_morning_porridge_pot", "속 쓰리다던 날 새벽 5시에 몰래 끓여두셨던 어머님의 따뜻한 누룽지 냄비"),
            ("hero_old_sewing_machine", "밤늦도록 재봉틀 돌리며 자식 교복 다려주시던 우리 엄마의 굽은 어깨"),
        ],
    },
    "KFK": {
        "site": "https://kidsfit.co.kr/",
        "study_url": "https://kidsfit.co.kr/",
        "sample_pdf": "https://kidsfit.co.kr/assets/downloads/kfk_sample_2p.pdf",
        "yt_handle": "@kidsfit01",
        "ig_handle": "@kids_fit1",
        "lang": "ko",
        "forbidden_domains": ["truthofmarket.com", "kisfitglobal.com", "getbreakai.com", "paradise-hero.com", "coupang.com", "cshop.naver.com"],
        "open_loop_cta": "1분 무료 질병관리청 예상키·뼈나이 시차 확인 (이메일 없이 즉시 확인 · 광고 0건):",
        # Standing Directive #74 + #45: 14 distinct topics led by Meta-viral parent reversal, KDCA percentile & bone age ±2yr
        "topics": [
            ("kfk_meta_parent_170_158_reversal", "아빠 170·엄마 158인데 예상키 180? 부모 키 공식 오차의 비밀"),
            ("kfk_meta_kdca_percentile_check", "우리 아이 몇 백분위? 질병관리청 성장도표 1분 무료 확인 기준"),
            ("kfk_meta_bone_age_2yr_gap", "같은 초등 3학년인데 뼈나이 ±2년 차이, 남은 성장 시간 달라집니다"),
            ("kfk_rev_bone_age_6mo_lag", "6개월 전 소아과 뼈나이 수치, 오늘 그대로 넣으면 예상키가 4cm 틀어집니다"),
            ("kfk_rev_morning_vs_night_2cm", "아침에 잰 키와 저녁에 잰 키가 1.5cm 다른 이유, 매달 1일 이렇게 재세요"),
            ("kfk_rev_desk_elbow_angle", "초등학생 책상 높이 3cm만 낮춰도 척추 펴지며 키 크는 자세가 달라집니다"),
            ("kfk_rev_bedroom_temp_20c", "새벽마다 이불 차는 아이, 침실 온도 20도만 맞춰도 깊은 잠 길이가 달라집니다"),
            ("kfk_rev_pillow_neck_4cm", "어른 베개 베고 자는 아이, 밤사이 목 각도 꺾이면 성장 리듬이 뚝 끊깁니다"),
            ("kfk_rev_shoe_size_6mo", "신발 사이즈가 반년 만에 두 치수 커졌다면 지금이 키 급성장 골든타임 신호"),
            ("kfk_rev_late_fruit_insulin", "잠들기 1시간 전 달콤한 과일 한 접시가 밤사이 성장호르몬을 막는 이유"),
            ("kfk_rev_fluorescent_9pm", "밤 9시 거실 하얀 형광등 하나가 아이 뇌의 수면 시계를 1시간 늦춥니다"),
            ("kfk_rev_backpack_weight_10pct", "초등학생 책가방 무게가 몸무게 10% 넘으면 하루 종일 척추 연골이 눌립니다"),
            ("kfk_rev_chair_footrest_posture", "식탁 의자에 발이 붕 떠 있는 아이, 발받침 하나 놓았더니 달라진 자세"),
            ("kfk_rev_dinner_protein_order", "저녁밥 국물부터 먹는 아이와 달걀·두부 먼저 먹는 아이의 밤 성장 차이"),
        ],
    },
}

# Standing Directive #61 (2026-12-06 Chairman 10-Video Audit):
# Topic-matched 3-sentence spoken bodies (`Hook + Concrete Body + Direct Spoken CTA`) for ALL 44 topics!
# Eliminates 1-sentence body evaporation, duplicate YT descriptions, KFG missing first-2s hook/CTA,
# TOM >30s/>2-number bloat, and title-script topic mismatches (`dC9vmMYsqUU`, `D3sz-Edk55U`, `2Lpaq3EriVI`, `eyYuVshS-0Y`).
TOPIC_BODY_EXPLAINERS: Dict[str, str] = {
    # --- TOM (Compact 25-30s, <= 2 core numbers, complete direct CTA; Directive #74 Meta winners on top) ---
    "tom_market_recovered_money_didnt": (
        "The market recovered, yet their money didn't. "
        "Withdrawing living expenses during a -20% drop leaves permanent capital loss even after a +25% rebound because fewer shares stay invested. "
        "Holding a calm T-Bill reserve avoids forced selling. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_cash_buffer_12_24_60mo": (
        "Should your retirement cash buffer outside stocks cover 12 months, 24 months, or five years? "
        "Too little cushion forces share sales in a downturn, while parking five idle years drags long-term compounding. "
        "Holding 24 months in a T-Bill buffer bridges most historical bear markets calmly. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_social_security_62_67_70": (
        "Claiming Social Security at 62 locks in smaller checks for life, while waiting until sixty-seven or 70 lifts inflation-adjusted lifetime income. "
        "The bridge math depends on funding those gap years without selling equities during a slump. "
        "Stress-test your Treasury bridge plan calmly. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_401k_5yr_crash_math": (
        "A crash in your first 5 years of 401(k) withdrawals can cut retirement income by 9 years. "
        "Selling falling shares to pay monthly bills permanently shrinks what can recover when markets rebound. "
        "Keeping a calm Treasury cash cushion helps avoid forced selling. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_medicare_irmaa_2400": (
        "Crossing a Medicare income bracket by even a tiny margin can trigger over $2,400 a year in surprise surcharges 2 years later. "
        "Many retirees only spot the lookback cliff after taking a large lump-sum distribution. "
        "Mapping withdrawals early keeps more retirement cash in your pocket. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_idle_cash_001_sweep": (
        "Leaving $100,000 sitting in a 0.01% broker sweep pays ten dollars a year while short Treasuries offer a much wider illustrative gap. "
        "Yields fluctuate and this is educational public data, not investment advice. "
        "Reviewing where your emergency cash rests takes one quiet evening. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_1pct_fee_eats_28pct": (
        "A quiet 1% annual advisory fee compounds away roughly 28% of a long retirement nest egg. "
        "It feels invisible on a quarterly statement, yet quietly drains years of retirement income. "
        "Knowing your core sleeve costs puts control back in your hands. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_lost_decade_2000_2010": (
        "For 10 straight years after 2000, broad US stocks delivered near-flat returns while bills kept arriving. "
        "Retirees with dedicated short Treasury reserves paid living expenses calmly without selling depressed shares. "
        "History rewards a written buffer rule before storms arrive. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_tdf_2030_hidden_bonds": (
        "In 2022, traditional long-bond funds inside many target-date portfolios dropped right alongside stocks. "
        "Retirees who expected classic bonds to absorb the shock suddenly faced double declines. "
        "Separating short Treasury reserves from balanced equities changes how drawdowns feel. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_56mo_vs_17mo_balance": (
        "Waiting 56 months for an all-tech portfolio to break even feels endless after retiring. "
        "Across public ETF history, a balanced growth, defensive healthcare, and Treasury mix recovered in 17 months. "
        "Shorter recovery windows protect your monthly paycheck. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_rmd_age73_bracket_jump": (
        "Waiting until age 73 to touch a large pre-tax retirement account can force withdrawals that push you into a higher tax bracket. "
        "Those required distributions can also lift Medicare premiums unexpectedly. "
        "Stress-testing your withdrawal sequence early prevents silent tax cliffs. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_10pct_yield_trap": (
        "Chasing 10% income funds often looks comforting until principal quietly erodes during a market slump. "
        "Many high-payout funds simply return your own capital while total balance shrinks. "
        "Comparing total-return crash recovery protects long-term retirement stability. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_24mo_treasury_shield": (
        "Never sell stocks during a downturn when 24 months of Treasury bills can cover your household bills. "
        "That calm cash runway lets your core equities wait out market storms without panic. "
        "Write your simple two-year buffer plan before the next drop. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_dec31_rmd_rebalance_3checks": (
        "Before Dec 31 RMD and Year-End 401(k)/IRA Rebalancing, save 3 numbers on one page: age-73 RMD gap, age-63 Medicare IRMAA headroom, and months of short T-Bill cash. "
        "Missing one year-end line can trigger a 25% RMD shortfall penalty or surprise Medicare surcharges two years later. "
        "The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    "tom_sgov_cushion_by_portfolio_table": (
        "Save this 24-month SGOV cash cushion table at a 4% draw: $40,000 on $500K, $80,000 on $1M, and $120,000 on $1.5M. "
        "Keeping two calm years in short T-Bills stops forced stock sales during bear markets. "
        "The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now."
    ),
    # --- KFG (First-2s immediate loss hook + concrete US CDC explanation + direct spoken CTA; #74 Meta winners) ---
    "kfg_meta_mid_parental_33in": (
        "The classic parent height formula of Dad plus Mom plus or minus 5 inches divided by 2 can miss by ±3.3 inches (±8.5 cm). "
        "Because that genetic band is wide, checking your child's exact US CDC age-by-age percentile and yearly pace gives much clearer answers. "
        "Run the free 30-second US CDC height percentile check and 2-page pediatrician guide at the link below."
    ),
    "kfg_meta_cdc_age_percentile": (
        "Two kids with the exact same parent height average can still finish 3.3 inches apart as adults. "
        "Instead of relying only on a mid-parental formula, plotting exact age-in-months on the official US CDC percentile chart reveals real yearly pace. "
        "Check your child's free 30-second US CDC height percentile and 2-page pediatrician guide at the link below."
    ),
    "kfg_myth_parent_avg_35in": (
        "Averaging mom and dad's height alone can mislead parents by roughly 3.3 to 3.5 inches. "
        "The standard Tanner mid-parental estimate is a wide family range, while yearly growth velocity shows how your child is actually tracking today. "
        "Check your child's free 30-second US CDC height percentile and 2-page pediatrician guide at the link below."
    ),
    "kfg_myth_first_period_2yr": (
        "Most girls finish growing within 2 years after their first period, leaving a shorter window than parents expect. "
        "Tracking annual inches per year before puberty peaks helps families spot slowdowns while growth plates are still open. "
        "Run the free 30-second US CDC height check and grab the 2-page parent guide at the link below."
    ),
    "kfg_myth_bone_age_6mo_drift": (
        "Trusting a wrist bone-age X-ray note from 6 months ago can already skew adult height estimates by 2 inches. "
        "Children's skeletal pace shifts quickly, so an older report needs elapsed-time adjustment before your next checkup. "
        "Check your child's free 30-second US CDC height percentile and 2-page pediatrician guide at the link below."
    ),
    "kfg_myth_tallest_3rd_grader": (
        "The tallest 3rd grader in class often stops growing earlier in middle school than parents expect. "
        "An early growth spurt can close growth windows sooner, which is why tracking yearly velocity beats comparing one school photo. "
        "Run the free 30-second US CDC height check and download the 2-page checkup guide at the link below."
    ),
    "kfg_myth_weekend_sleep_debt": (
        "Sleeping in on weekends cannot undo a 10:30 PM school-night bedtime for a growing child. "
        "Deep nighttime sleep shifts later when weekday schedules slip, disrupting the steady overnight recovery rhythm kids rely on. "
        "Check your child's free 30-second US CDC height percentile and 2-page pediatrician guide at the link below."
    ),
    "kfg_myth_morning_vs_evening_cm": (
        "Kids measure up to half an inch shorter by bedtime than they do right after waking up. "
        "Gravity compresses spinal discs all day, so measuring barefoot within 30 minutes of waking keeps your monthly log accurate. "
        "Run the free 30-second US CDC height check and grab the 2-page parent guide at the link below."
    ),
    "kfg_myth_shoe_size_spurt": (
        "Jumping two shoe sizes in 6 months is one of the clearest early signs of a child's growth spurt window. "
        "Feet often grow right before a major height acceleration, making it the ideal moment to lock in sleep and nutrition routines. "
        "Check your child's free 30-second US CDC height percentile and 2-page pediatrician guide at the link below."
    ),
    "kfg_myth_90sec_pediatric_chart": (
        "Pediatricians often get only 90 seconds on the wall chart, which can miss a quiet yearly growth-pace drop. "
        "Before puberty, steady growth averages about 2.0 to 2.4 inches a year, so bringing your own velocity notes changes the visit. "
        "Run the free 30-second US CDC height check and download the 2-page pediatrician question guide at the link below."
    ),
    "kfg_myth_sweet_bedtime_snack": (
        "A sugary snack 45 minutes before bed can blunt a child's deepest overnight sleep rhythm. "
        "Spiking blood sugar right before lights out leaves kids restless during the first hours of sleep when recovery peaks. "
        "Check your child's free 30-second US CDC height percentile and 2-page parent guide at the link below."
    ),
    "kfg_myth_puberty_18mo_jump": (
        "During puberty, a child's bone age can jump 18 months inside just 12 calendar months. "
        "That faster bone maturation shrinks the remaining growth window quietly unless parents track height velocity every season. "
        "Run the free 30-second US CDC height check and grab the 2-page pediatrician guide at the link below."
    ),
    # --- GBA (Full Japanese 3-sentence Hook + Concrete Body + Direct CTA; #74 Meta winners on top) ---
    "gba_meta_nisa_2000m_halving_order": (
        "新NISAの2,000万円が退職直後の暴落で半減する不安は、取り崩しの3段階順で大きく変わります。"
        "まず個人向け国債・預金24ヶ月分、次に特定口座、最後に新NISAを温存する設計なら下落時の売却を避けやすくなります。"
        "下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_meta_stock100_vs_24mo_cushion": (
        "新NISAの2,000万円を株100%のまま老後へ入ると、暴落の年に生活費を株から売って資産寿命が縮みやすくなります。"
        "口座外に個人向け国債と円預金24ヶ月分を分ける設計なら、相場が戻るまで静かに待てます。"
        "下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_9am_market_order": (
        "朝9時の成行注文だけは避けてください。寄付き直後は売り買いの価格差が急に広がり、新NISAの買付単価が気づかないうちに高値掴みになりやすいのです。"
        "指値注文と生活費2年分の安全資金を組み合わせるだけで、余計な損失を抑えられます。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_360m_lump_sum": (
        "新NISAの年間360万円を一括投資して後悔する50代には共通点があります。投資直後に大きな下落が来ると、元本回復まで長い我慢を強いられ狼狽売りにつながりやすいのです。"
        "時間分散と個人向け国債の安全クッションを先に分ける設計が老後資産を守ります。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_1200m_growth_cap": (
        "新NISAの1,800万円枠に米国ETFを入れようとしても、成長投資枠の上限は1,200万円までという法律の壁があります。残り600万円は対象の投資信託専用のため、最初の配分を誤ると非課税枠を使い切れません。"
        "50代からは成長枠とつみたて枠の役割を最初に整理しておくことが大切です。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_10pct_us_dividend": (
        "新NISAは日本の税金がかかりませんが、米国ETFの配当には10%の米国課税が自動で差し引かれます。さらに非課税口座のため外国税額控除も使えず、手取り見込みがずれやすい見落としポイントです。"
        "配当だけに偏らず、長期の成長と防衛資産のバランスを過去データで確かめましょう。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_bank_counter_set": (
        "退職金が入った日に、銀行窓口の定期預金と投資信託のセット商品へそのまま署名しないでください。最初の高金利キャンペーンの裏で、手数料の高い投信が長期の老後資金を削るケースが多いのです。"
        "まずは個人向け国債と低コスト資産の差を落ち着いて比較してから決めましょう。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_50s_yen_double_hit": (
        "50代・60代の新NISAで株安と円高が同時に来た年、生活費を株から取り崩すと資産寿命が一気に縮みます。下落した口数を安く売り続けることで、相場が戻っても元本が回復しにくくなるからです。"
        "生活費2年分の円キャッシュを別枠で持つ設計が、暴落時の心の余裕を作ります。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_frequent_sell_quota": (
        "新NISAで年内に何度も売買を繰り返すと、その年の年間360万円の非課税枠はすぐ消えてしまいます。枠が復活するのは翌年以降のため、短期の乗り換えほど長期の複利チャンスを失う仕組みです。"
        "年に2回だけ比率を点検する静かな運用ルールが50代の資産を守ります。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_10pct_yield_principal": (
        "利回り10%の高配当ファンドは魅力的に見えますが、下落局面では自分の元本を取り崩して分配金が出ている場合があります。毎月の受取額に安心している間に、老後資金の土台そのものが目減りする算数です。"
        "分配利回りだけでなく、過去25年の暴落回復データで資産全体の耐性を確認しましょう。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_kokusai_vs_teiki": (
        "1,000万円を普通預金に置いたままにする前に、個人向け国債変動10年との違いを知っておくべきです。物価が上がる局面では預金の実質価値が静かに目減りしやすく、金利上昇に追随しにくい差が出ます。"
        "生活費2年分の安全な置き場所を整えるだけで、投資資産も落ち着いて持ち続けられます。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    "gba_warn_24mo_cash_bucket": (
        "暴落の年に生活費を株から売ると、老後資金は想定より5年早く尽きることがあります。下落相場で取り崩す順序リスクは、退職直後の数年ほど大きなダメージを残すからです。"
        "生活費24ヶ月分の安全資金と2本柱バランスを組み合わせた25年データを確かめてください。下のリンクから30秒で新NISAの25年統計と無料2ページ見本を確認できます。"
    ),
    # --- KFK (Full Korean 3-sentence Hook + Concrete Body + Direct CTA; #74 Meta winners + #83 pure 해요체) ---
    "kfk_meta_parent_170_158_reversal": (
        "아빠 170에 엄마 158인데 아이 예상키가 180 가까이 나오는 이유는 부모 키 평균 공식 자체가 ±8.5cm 오차 폭을 갖기 때문이에요. "
        "유전 공식만으로 단정 짓지 말고 현재 질병관리청 백분위와 연간 성장속도를 함께 살피는 가정용 교육 참고가 중요해요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_meta_kdca_percentile_check": (
        "반에서 키 순서만 보고 걱정하기 전에 우리 아이가 질병관리청 표준 성장도표에서 몇 백분위인지 정확히 확인해 보세요. "
        "단 한 번의 수치보다 6개월 간격 연간 성장속도 추이를 함께 보는 가정용 교육 참고 기준이 훨씬 객관적이에요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_meta_bone_age_2yr_gap": (
        "같은 초등 3학년이라도 뼈나이 시차가 ±2년 벌어지면 앞으로 자랄 수 있는 남은 성장 기간이 크게 달라져요. "
        "가정에서 교육 참고용으로 현재 질병관리청 백분위와 최근 1년 키 변화 속도를 미리 정리해 두면 훨씬 차분해져요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_desk_elbow_angle": (
        "초등학생 책상 높이 3cm만 낮춰도 아이 어깨가 내려가고 척추 정렬이 훨씬 편안해져요. "
        "책상이 너무 높으면 팔꿈치가 들리고 등이 굽어 오래 앉아 있기 힘들어지므로, 팔꿈치가 90도에 맞도록 높이를 점검해 보세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_bedroom_temp_20c": (
        "새벽마다 이불 차는 아이, 침실 온도를 20도 안팎으로만 맞춰도 깊은 잠 유지 시간이 확연히 안정돼요. "
        "방이 덥고 건조하면 잠든 뒤 땀이 차서 자주 뒤척이게 되므로 잠들기 30분 전 환기와 온도 조절부터 시작해 보세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_pillow_neck_4cm": (
        "어른 베개 베고 자는 아이, 밤사이 목 각도가 꺾이면 깊은 잠 리듬이 자주 끊기게 돼요. "
        "높은 베개는 턱을 가슴 쪽으로 밀어 호흡을 답답하게 만들기 쉬우므로, 아이 어깨높이에 맞는 낮은 베개로 바꿔 주시는 편이 좋아요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_shoe_size_6mo": (
        "신발 사이즈가 반년 만에 두 치수 커졌다면 지금이 아이 키 급성장 시기를 점검할 중요한 신호예요. "
        "발이 먼저 자란 뒤 키 성장 속도가 빨라지는 경우가 많아, 이 시기에 매달 키 기록과 밤 9시 30분 취침 습관을 함께 챙겨 보세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_late_fruit_insulin": (
        "잠들기 1시간 전 달콤한 과일 한 접시는 밤사이 깊은 수면 리듬을 방해할 수 있어요. "
        "취침 직전 당분 섭취는 잠든 초반 숙면 진입을 늦추기 쉬우므로, 간식은 잠들기 최소 2시간 전에 마무리하는 습관이 좋아요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_fluorescent_9pm": (
        "밤 9시 거실 하얀 형광등 하나가 아이 뇌의 수면 시계를 1시간 가까이 늦출 수 있어요. "
        "밝고 차가운 백색 불빛은 아직 낮이라는 신호를 보내므로, 잠들기 1시간 전에는 따뜻한 간접등으로 방 조도를 낮춰 주세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_backpack_weight_10pct": (
        "초등학생 책가방 무게가 몸무게 10%를 넘으면 등하굣길 내내 어깨와 허리에 부담이 쌓여요. "
        "가방이 무거우면 자연스레 목이 앞으로 빠지는 자세가 굳어지므로, 오늘 저녁 불필요한 책과 준비물부터 함께 비워 보세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_weekend_sleepin_jetlag": (
        "주말에 2시간씩 늦잠을 재우면 월요일 밤 아이 수면 리듬이 시차처럼 어긋나게 돼요. "
        "일요일 밤 늦게 잠드는 패턴이 반복되면 평일 내내 피로가 쌓이므로, 주말 기상 시간도 평일과 1시간 이내로 맞춰 주세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_morning_sunlight_10m": (
        "등교 전 창가 햇빛 10분이 그날 밤 9시 30분 통잠을 부르는 가장 쉬운 생활 습관이에요. "
        "아침에 자연광을 쬐면 생체 시계가 제시간에 맞춰져 저녁에 자연스럽게 졸음이 찾아오게 돼요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_chair_footrest_posture": (
        "식탁 의자에 발이 붕 떠 있는 아이, 발받침 하나만 놓아 주어도 앉는 자세가 눈에 띄게 안정돼요. "
        "발이 바닥에 닿지 않으면 허리가 앞으로 구부러지고 집중 시간도 짧아지므로, 발바닥이 편히 닿도록 받침대를 챙겨 보세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_dinner_protein_order": (
        "저녁밥 국물부터 먹는 아이와 달걀, 두부 같은 단백질 반찬부터 먹는 아이는 식사 균형이 크게 달라져요. "
        "국물로 배를 먼저 채우면 정작 필요한 단백질 섭취량이 줄어들기 쉬우므로, 첫 숟가락에 단백질 반찬을 먼저 권해 보세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_calf_stretch_3min": (
        "무리한 야간 운동보다 자기 전 종아리와 허벅지 3분 스트레칭이 아이 숙면 준비에 훨씬 유리해요. "
        "하루 종일 뭉친 다리 근육을 부드럽게 풀어 주면 다리 불편감이 줄고 밤에 더 편안하게 잠들 수 있어요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_bone_age_6mo_lag": (
        "6개월 전 소아과에서 받은 뼈나이 수치를 오늘 그대로 입력하면 예상키가 4cm 가까이 틀어질 수 있어요. "
        "촬영 시점과 오늘 사이의 경과 기간을 반영해야 현재 기준에 맞는 질병관리청 성장 속도를 정확히 살필 수 있어요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_rev_morning_vs_night_2cm": (
        "아침에 잰 키와 저녁에 잰 키가 1.5cm 가까이 차이 나는 이유는 하루 동안 척추 간격이 눌리기 때문이에요. "
        "매달 정확한 연간 성장 속도를 비교하려면, 기상 후 30분 안에 맨발로 같은 벽면에서 측정해 기록해 보세요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_winter_break_3_loss_habits": (
        "겨울방학 끝나기 전 꼭 막아야 할 키 성장 손해 습관 3가지는 밤 10시 이후 화면 노출, 주말 2시간 늦잠, 오후 4시 단 간식이에요. "
        "방학 두 달 동안 생활 리듬이 무너지면 새 학기 연간 성장속도 흐름까지 흔들리기 쉬워요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
    "kfk_age_height_cutline_table": (
        "새 학기 키 재기 전 질병관리청 2017 중앙값 커트라인은 만 7세 남아 122cm, 만 9세 133cm, 만 11세 145cm 수준이에요. "
        "한 번의 반 키 순서보다 6개월 간격 연간 5~6cm 성장속도 추세를 보는 쪽이 훨씬 객관적이에요. "
        "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 아래 링크에서 1분 입력하고 우리 아이 전용 맞춤 성장 요약을 받아 보세요."
    ),
}

HERO_EMOTIONAL_ONE_LINE_OPENERS: List[str] = [
    "새벽 부엌 어머니 사연과 백운호 2분 45초 무료 완곡 라디오",
    "새벽 정거장에서 손 흔드시던 우리 엄마가 그리운 저녁",
    "부엌 서랍 속 낡은 쪽지를 10년 만에 꺼내 본 밤",
    "새벽 4시 첫차로 40년 가족을 지켜낸 아버님의 뒷모습",
    "명절 끝 딸이 냉장고 문에 몰래 붙이고 간 세 줄 인사",
    "장날 비 쏟아지던 길목, 막내 업고 걸으시던 어머님 등",
    "밤 10시 텅 빈 거실, 오늘 하루도 애쓰신 어머님께",
    "가을바람 불어오면 고향 마당 감나무 아래가 떠오릅니다",
    "첫 월급 빨간 내복 받아 들고 등 돌려 우셨던 우리 엄마",
    "결혼 40년 무뚝뚝한 남편이 식탁에 둔 하얀 봉투 한 장",
    "밤늦도록 재봉틀 돌리며 교복 다려주시던 엄마의 어깨",
    "속 쓰린 날 새벽 5시 몰래 끓여두신 따뜻한 누룽지 냄비",
    "꽃무늬 앞치마에 남몰래 눈물 닦으시던 어머님 이름 석 자",
]


def select_non_duplicate_candidate_or_skip(
    div: str,
    candidates: List[Dict[str, Any]],
    recent_records: List[Dict[str, Any]],
    today_date: Optional[dt.date] = None,
    cooldown_days: int = DUPLICATE_COOLDOWN_DAYS,
    similarity_threshold: float = DUPLICATE_SIMILARITY_MAX,
) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    HQ Directive #45 Surgery A (Fail-Closed 21-Day Cooldown & >0.50 Similarity Selector):
      - Tests each candidate in priority order against `check_21d_duplicate_cooldown_gate()`.
      - Automatically advances to the next unused unique candidate when blocked.
      - NEVER slaps a mechanical prefix to bypass! Returns `(None, rejections)` if all candidates
        are exhausted so caller safely skips upload instead of spamming duplicates.
    """
    rejections: List[Dict[str, Any]] = []
    for cand in candidates:
        ok, reasons, meta = check_21d_duplicate_cooldown_gate(
            div=div,
            topic_id=str(cand.get("topic_id") or ""),
            title=str(cand.get("title") or ""),
            script=str(cand.get("script") or ""),
            recent_records=recent_records,
            today_date=today_date,
            cooldown_days=cooldown_days,
            similarity_threshold=similarity_threshold,
            matrix_id=str(cand.get("matrix_id") or ""),
            hero_song_id=str(cand.get("hero_song_id") or ""),
            hero_slice_id=str(cand.get("hero_slice_id") or ""),
        )
        if ok:
            chosen = dict(cand)
            chosen["_dup_gate_meta"] = meta
            return chosen, rejections
        rejections.append({
            "topic_id": cand.get("topic_id"),
            "title": str(cand.get("title") or "")[:64],
            "reasons": reasons,
            **meta,
        })
    return None, rejections


def load_history() -> Dict[str, Any]:
    if HISTORY_PATH.exists():
        try:
            return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "schema_version": "stage4-v2",
        "last_run_kst": "",
        "uploads": [],
        "lyria_weekly_calls": [],
        "stage2_yt_reset_completed": False,
        "ig_tokens_last_refreshed": {},
    }


def should_promote_slot_a_to_btrack(div: str, slot_id: str, doy: int) -> bool:
    """
    Standing Directive #75 (2026-12-11 Chairman Confirmed): Option C B-Track Promoted.
    - SLOT_B (50% of daily slots): 100% Option C B-Track (`slot_b_flow_broll`, Zero-TTS + Flow real-motion + real UI)
    - SLOT_A (50% of daily slots): 60% promoted to Option C B-Track & 40% retained as `slot_a_realui`
      -> Exact 80% B-Track / 20% A-Track across every 5-day cycle per division (`yt-fg` retired).
    """
    if str(slot_id or "").upper() != "SLOT_A":
        return False
    if str(div or "").upper() not in FLOW_BROLL_SLOT_B_DIVS:
        return False
    div_offset = {"TOM": 0, "KFG": 1, "GBA": 2, "HERO": 3, "KFK": 4}.get(str(div or "").upper(), 0)
    return ((int(doy) + div_offset) % 5) in (0, 1, 2)


def collect_episode_vault_attribution(
    vault_clip: Optional[Dict[str, Any]] = None,
    flow_elig: Optional[Dict[str, Any]] = None,
    ab_track: str = "slot_a_realui",
) -> Dict[str, Any]:
    """
    Collects Flow Vault attribution fields (`vault_clip_ids`, `vault_theme_tags`, `vault_wave_id`)
    used by an episode across BOTH Flow B-roll vault clips and `SLOT_B` character clips.
    Returns `{}` when no Flow Vault clip was used so `SLOT_A` & legacy records stay 100% backward-compatible.
    """
    clip_ids: List[str] = []
    theme_tags: List[str] = []
    wave_id = ""

    def _add_clip(cid: Any) -> None:
        s = str(cid or "").strip()
        if s and s not in clip_ids:
            clip_ids.append(s)

    def _add_theme(tag: Any) -> None:
        s = str(tag or "").strip()
        if s and s not in theme_tags:
            theme_tags.append(s)

    if isinstance(vault_clip, dict):
        _add_clip(vault_clip.get("clip_id"))
        _add_theme(vault_clip.get("theme_tag"))
        _add_theme(vault_clip.get("theme"))
        if isinstance(vault_clip.get("theme_tags"), list):
            for t in vault_clip["theme_tags"]:
                _add_theme(t)
        if not wave_id:
            wave_id = str(vault_clip.get("wave_id") or "").strip()

    if ab_track in ("slot_b_flowchar", "slot_b_flow_broll") and isinstance(flow_elig, dict):
        for cid in (flow_elig.get("vault_clip_ids") or []):
            _add_clip(cid)
        sel = flow_elig.get("selected_clip") if isinstance(flow_elig.get("selected_clip"), dict) else {}
        _add_clip(sel.get("clip_id"))
        for t in (flow_elig.get("vault_theme_tags") or []):
            _add_theme(t)
        _add_theme(flow_elig.get("theme_tag"))
        _add_theme(sel.get("theme_tag"))
        _add_theme(sel.get("theme"))
        if not wave_id:
            wave_id = str(flow_elig.get("wave_id") or sel.get("wave_id") or "").strip()

    if not (clip_ids or theme_tags or wave_id):
        return {}
    out: Dict[str, Any] = {
        "vault_clip_ids": clip_ids,
        "vault_theme_tags": theme_tags,
    }
    if wave_id:
        out["vault_wave_id"] = wave_id
    return out


def save_history(hist: Dict[str, Any]) -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(hist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_utm_url(base_url: str, source: str, medium: str, campaign: str, content: str = "") -> str:
    parsed = urllib.parse.urlsplit(base_url)
    qs = urllib.parse.parse_qs(parsed.query)
    qs["utm_source"] = [source]
    qs["utm_medium"] = [medium]
    qs["utm_campaign"] = [campaign]
    if content:
        qs["utm_content"] = [content]
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urllib.parse.urlencode(qs, doseq=True), parsed.fragment))


def _extract_last_tom_upload_kst(hist: Dict[str, Any]) -> Optional[dt.datetime]:
    """Finds the most recent successful TOM YouTube upload timestamp in KST for #73 48h catch-up."""
    latest_dt: Optional[dt.datetime] = None
    for u in (hist.get("uploads") or []):
        if str(u.get("div") or "").upper() != "TOM":
            continue
        yt_block = u.get("yt") if isinstance(u.get("yt"), dict) else {}
        if not (yt_block.get("ok") or yt_block.get("video_id") or u.get("video_id")):
            continue
        ts_raw = str(u.get("ts_kst") or u.get("timestamp_kst") or u.get("date") or "").strip()
        parsed: Optional[dt.datetime] = None
        for fmt in ("%Y-%m-%d %H:%M:%S KST", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                parsed = dt.datetime.strptime(ts_raw[:19], fmt).replace(tzinfo=KST)
                break
            except Exception:
                continue
        if parsed is None and ts_raw:
            try:
                parsed = dt.datetime.fromisoformat(ts_raw.replace("Z", "+00:00")).astimezone(KST)
            except Exception:
                parsed = None
        if parsed is not None and (latest_dt is None or parsed > latest_dt):
            latest_dt = parsed
    return latest_dt


def prioritize_200view_sequel_candidates(
    div: str,
    candidate_pool: List[Dict[str, Any]],
    metrics_db: Optional[Dict[str, Any]] = None,
    recent_uploads: Optional[Sequence[Dict[str, Any]]] = None,
    min_views_24h: int = 200,
) -> List[Dict[str, Any]]:
    """
    Standing Directive #73 — 200-View Breakthrough Sequel (Part-2) Priority Rule:
      - NEVER clones the same body with a 3-second hook tweak (enforces distinct `topic_id` &
        title/script similarity < 0.50 against the parent winner!).
      - Promotes fresh opposite-case / deep-dive Part-2 candidates in the SAME `topic_family`
        as any video in `div` that achieved >= `min_views_24h` (200 views) within 24h!
    """
    from difflib import SequenceMatcher
    from topic_bundle_guard import classify_topic_family

    div_u = str(div or "").upper().strip()
    if not candidate_pool:
        return []

    mdb = metrics_db
    if mdb is None:
        mp = ROOT / "data" / "promo_post_metrics.json"
        if mp.is_file():
            try:
                mdb = json.loads(mp.read_text(encoding="utf-8"))
            except Exception:
                mdb = {}
        else:
            mdb = {}

    winner_families: Dict[str, Dict[str, Any]] = {}
    records: List[Dict[str, Any]] = []
    if isinstance(mdb, dict):
        for key in ("posts", "videos", "items", "records"):
            if isinstance(mdb.get(key), list):
                records.extend(mdb[key])
        if isinstance(mdb.get("by_div"), dict) and isinstance(mdb["by_div"].get(div_u), list):
            records.extend(mdb["by_div"][div_u])
    elif isinstance(mdb, list):
        records.extend(mdb)

    for rec in records:
        if not isinstance(rec, dict):
            continue
        r_div = str(rec.get("div") or rec.get("division") or "").upper().strip()
        if r_div and r_div != div_u:
            continue
        v24 = int(rec.get("views_24h") or rec.get("views") or 0)
        if v24 < min_views_24h:
            continue
        p_tid = str(rec.get("topic_id") or "").strip()
        p_title = str(rec.get("title") or "").strip()
        p_body = str(rec.get("script") or rec.get("body") or "").strip()
        fam = classify_topic_family(div_u, p_tid, p_title, p_body)
        if fam and (fam not in winner_families or v24 > int(winner_families[fam].get("views_24h", 0))):
            winner_families[fam] = {
                "topic_id": p_tid,
                "title": p_title,
                "body": p_body,
                "views_24h": v24,
            }

    if not winner_families:
        return list(candidate_pool)

    sequels: List[Dict[str, Any]] = []
    others: List[Dict[str, Any]] = []
    for cand in candidate_pool:
        c_tid = str(cand.get("topic_id") or "").strip()
        c_title = str(cand.get("title") or "").strip()
        c_body = str(cand.get("script") or cand.get("slide_body") or "").strip()
        c_fam = classify_topic_family(div_u, c_tid, c_title, c_body)
        parent = winner_families.get(c_fam)
        if parent:
            # Strict anti-duplicate guard: NEVER promote identical topic_id or >0.50 body/title tweak clone!
            same_id = bool(parent["topic_id"] and c_tid == parent["topic_id"])
            title_sim = SequenceMatcher(None, parent["title"].lower(), c_title.lower()).ratio() if (parent["title"] and c_title) else 0.0
            body_sim = SequenceMatcher(None, parent["body"].lower(), c_body.lower()).ratio() if (parent["body"] and c_body) else 0.0
            if (not same_id) and title_sim < 0.50 and body_sim < 0.50:
                promoted = dict(cand)
                promoted["sequel_priority"] = True
                promoted["sequel_parent_topic_id"] = parent["topic_id"]
                promoted["sequel_parent_views_24h"] = parent["views_24h"]
                sequels.append(promoted)
                continue
        others.append(cand)
    return sequels + others


def _load_recent_live_yt_titles_21d(div: str, days: int = 21) -> List[str]:
    """Loads recent live YouTube titles from local `data/promo_post_metrics.json` to prevent 21d duplicate renders."""
    div_u = str(div or "").upper()
    out: List[str] = []
    cutoff_utc = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    for cand in (
        ROOT / "data" / "promo_post_metrics.json",
        ROOT.parent / "data" / "promo_post_metrics.json",
        Path(r"D:\드림컴퍼니\data\promo_post_metrics.json"),
    ):
        if not cand.exists():
            continue
        try:
            ppm = json.loads(cand.read_text(encoding="utf-8"))
            for it in (ppm.get("items") or []):
                if str(it.get("div_code") or "").upper() != div_u:
                    continue
                if str(it.get("platform") or "").lower() != "youtube":
                    continue
                pub_s = str(it.get("published_at") or "").strip()
                if pub_s:
                    try:
                        pub_dt = dt.datetime.fromisoformat(pub_s.replace("Z", "+00:00"))
                        if pub_dt < cutoff_utc:
                            continue
                    except Exception:
                        pass
                t_s = str(it.get("title") or "").strip()
                if t_s:
                    out.append(t_s)
        except Exception:
            pass
        if out:
            break
    return out


def pick_next_topic(div: str, hist: Dict[str, Any], today_str: str) -> Tuple[str, str]:
    recent_ids = {u.get("topic_id") for u in hist.get("uploads", [])[-60:] if u.get("div") == div}
    live_yt_titles = _load_recent_live_yt_titles_21d(div, days=DUPLICATE_COOLDOWN_DAYS)
    live_records = [{"div": div, "title": rt} for rt in live_yt_titles]
    topics = DIV_CONFIGS[div]["topics"]
    for tid, title in topics:
        if tid in recent_ids:
            continue
        if live_records:
            ok_dup, _, _ = check_21d_duplicate_cooldown_gate(
                div=div,
                topic_id=tid,
                title=title,
                script="",
                recent_records=live_records,
                cooldown_days=DUPLICATE_COOLDOWN_DAYS,
                similarity_threshold=DUPLICATE_SIMILARITY_MAX,
            )
            if not ok_dup:
                continue
        return tid, title
    # Fallback: skip recent_ids even if all topics overlap lightly
    for tid, title in topics:
        if tid not in recent_ids:
            return tid, title
    doy = dt.datetime.now(KST).timetuple().tm_yday
    return topics[doy % len(topics)]


def check_srt_gate(srt_text: str) -> Tuple[bool, str]:
    """Hard Auto-Gate: blocks publish if official .srt subtitle content is missing or malformed."""
    s = str(srt_text or "").strip()
    if not s or "-->" not in s or len(s) < 30:
        return False, "missing_or_malformed_srt"
    if "□" in s:
        return False, "tofu_char_in_srt"
    return True, "ok"


def select_hero_vocal_track(day_index: int) -> Optional[Path]:
    """Selects a verified Baek Woon-ho real `lyria-3.5` vocal master track (12~15s highlight guaranteed)."""
    if not HERO_VOCAL_POOL_DIR.exists():
        return None
    tracks = sorted(HERO_VOCAL_POOL_DIR.glob("baek_woonho_0*.mp3"))
    if not tracks:
        return None
    return tracks[day_index % len(tracks)]


def check_text_gate(div: str, title: str, desc: str, srt_text: str, vocal_highlight_sec: float = 0.0) -> Tuple[bool, List[str]]:
    errors = []
    combined = f"{title}\n{desc}\n{srt_text}"
    if len(title.strip()) < 12 or title.strip() == "0":
        errors.append("invalid_or_zero_title")
    # P1-1 Textbook-Definition Opening Regex Auto-Gate (blocks encyclopedia-style 2-view hooks!)
    ok_tb, tb_errs = check_textbook_opening_gate(title)
    if not ok_tb:
        errors.extend(tb_errs)
    # 2026-11-25 Shared Fail-Closed Hard Gate (KO/EN/JA clichés + Polar/Whop + bot UTM leak + SRT check)
    ok_hg, hg_errs = check_promo_hard_gate(div, f"{title}\n{desc}", surface="youtube_desc", srt_text=srt_text)
    if not ok_hg:
        errors.extend(hg_errs)
    ok_srt, srt_err = check_srt_gate(srt_text)
    if not ok_srt:
        errors.append(srt_err)
    if div == "HERO" and vocal_highlight_sec < HERO_MIN_VOCAL_HIGHLIGHT_SEC:
        errors.append(f"hero_vocal_highlight_too_short:{vocal_highlight_sec:.1f}s(<{HERO_MIN_VOCAL_HIGHLIGHT_SEC}s)")
    if div == "GBA" and any(bad in combined for bad in ("オルカン", "1489", "VYM", "t.me", "Telegram", "クオンツ")):
        errors.append("gba_prohibited_term")
    if div in ("KFG", "KFK") and "1:1" in combined:
        errors.append("prohibited_1to1_claim")
    for b in BANNED_STRINGS:
        if b.lower() in combined.lower():
            errors.append(f"banned_string:{b}")
    for fd in DIV_CONFIGS[div]["forbidden_domains"]:
        if fd.lower() in combined.lower():
            errors.append(f"wrong_div_domain:{fd}")
    return len(errors) == 0, list(dict.fromkeys(errors))


def build_pinned_comment_with_question(div: str, utm_yt: str, day_index: int) -> str:
    """2026-11-25 Hard Gate: Clean `/go/yt` short link + 20-pattern rotating human question (ZERO long UTM!)."""
    return build_clean_social_comment(div, index_seed=day_index)


def check_media_gate(media_path: Path, min_sec: float, max_sec: float) -> Tuple[bool, Dict[str, Any]]:
    """Auto-Gate Checks 1 & 2: ffprobe duration + audio non-silence & 5kHz+ energy >= 3.0%."""
    if not media_path.exists():
        return False, {"error": "file_missing"}
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(media_path)],
        capture_output=True, text=True, timeout=20
    )
    if pr.returncode != 0:
        return False, {"error": "ffprobe_failed"}
    dur = float(json.loads(pr.stdout).get("format", {}).get("duration", 0.0))
    if not (min_sec <= dur <= max_sec):
        return False, {"error": f"duration_out_of_range:{dur:.1f}s (expected {min_sec}-{max_sec}s)", "duration": dur}

    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(max(0.0, dur * 0.2)), "-t", "15", "-i", str(media_path), "-ac", "1", "-ar", "44100", "-f", "s16le", "-"],
        capture_output=True, timeout=25
    ).stdout
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float64)
    if len(samples) < 2048:
        return False, {"error": "audio_too_short", "duration": dur}
    rms = float(np.sqrt(np.mean(samples ** 2)))
    if rms < 120.0:
        return False, {"error": f"audio_silent_rms:{rms:.1f}", "duration": dur}
    fft = np.abs(np.fft.rfft(samples)) ** 2
    freqs = np.fft.rfftfreq(len(samples), d=1.0 / 44100.0)
    hi_pct = round((float(np.sum(fft[freqs >= 5000.0])) / (float(np.sum(fft)) + 1e-12)) * 100.0, 2)
    passed = hi_pct >= 3.0
    return passed, {"duration": round(dur, 2), "rms": round(rms, 1), "pct_5khz": hi_pct, "passed": passed}


def can_call_lyria_this_week(hist: Dict[str, Any]) -> bool:
    cutoff = (dt.datetime.now(KST) - dt.timedelta(days=7)).isoformat()
    recent = [c for c in hist.get("lyria_weekly_calls", []) if c >= cutoff]
    hist["lyria_weekly_calls"] = recent
    return len(recent) < MAX_WEEKLY_LYRIA_CALLS


def load_flow_vault_manifest() -> Tuple[Optional[Path], Dict[str, Any]]:
    for p in FLOW_MANIFEST_CANDIDATES:
        if p.exists():
            try:
                return p, json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    return None, {"clips": []}


def fetch_flow_vault_clip_from_r2(r2_key: str, dest_path: Path, bucket: str = "") -> Optional[Path]:
    acct = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    tok = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    bkt = (bucket or os.getenv("R2_VAULT_BUCKET", "dreamcompany-flow-vault")).strip()
    if not (acct and tok and r2_key):
        return None
    if dest_path.exists() and dest_path.stat().st_size > 100_000:
        return dest_path
    safe_key = re.sub(r"[^A-Za-z0-9._/-]", "_", r2_key)
    api_url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/r2/buckets/{bkt}/objects/{safe_key}"
    req = urllib.request.Request(
        api_url,
        method="GET",
        headers={"Authorization": f"Bearer {tok}", "User-Agent": "DreamCompany-CloudPromo/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            if r.status == 200:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_bytes(r.read())
                return dest_path
    except Exception as e:
        print(f"[R2 VAULT FETCH ERR] {safe_key}: {e}", flush=True)
    return None


def select_flow_vault_clip(
    manifest: Dict[str, Any],
    div: str,
    stage: int,
    hook_type: str,
    aspect_ratio: str = "9:16",
    ab_arm: Optional[str] = None,
    increment: bool = False,
    story_text: str = "",
) -> Optional[Dict[str, Any]]:
    div_u = div.upper()
    ht_l = str(hook_type or "loss").lower()
    pool = [c for c in (manifest.get("clips") or []) if c.get("division") == div_u and c.get("aspect_ratio") == aspect_ratio]
    if not pool:
        pool = [c for c in (manifest.get("clips") or []) if c.get("division") == div_u]
    if not pool:
        return None

    semantic_tags: List[str] = []
    if story_text and div_u == "HERO":
        from topic_bundle_guard import extract_hero_semantic_asset_tags, score_clip_semantic_match
        semantic_tags = extract_hero_semantic_asset_tags(story_text)
    else:
        score_clip_semantic_match = None  # type: ignore

    def _rank(c: Dict[str, Any]) -> Tuple[int, int, int, int, int, str]:
        sem_penalty = -score_clip_semantic_match(c, semantic_tags) if (semantic_tags and score_clip_semantic_match) else 0
        arm_miss = 0 if (ab_arm and c.get("ab_arm") == ab_arm) else (1 if ab_arm else 0)
        ht_miss = 0 if str(c.get("hook_type", "")).lower() == ht_l else 1
        st_miss = 0 if int(c.get("stage", 0)) == int(stage) else (1 if int(c.get("stage", 0)) in (1, 2) else 2)
        return (sem_penalty, int(c.get("used_count", 0)), arm_miss, ht_miss, st_miss, str(c.get("clip_id", "")))

    pool.sort(key=_rank)
    chosen = pool[0]
    if increment:
        chosen["used_count"] = int(chosen.get("used_count", 0)) + 1
        chosen["last_used_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    return chosen


def stage_asset_to_cloudflare_r2(
    local_path: Path,
    ascii_key: str,
    content_type: str = "application/octet-stream",
) -> Optional[str]:
    acct = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    tok = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    bucket = os.getenv("R2_BUCKET_NAME", "dreamcompany-reels-staging").strip()
    pub_base = os.getenv("R2_PUBLIC_BASE", "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev").rstrip("/")
    if not (acct and tok and local_path.exists()):
        return None
    safe_key = re.sub(r"[^A-Za-z0-9._/-]", "_", ascii_key)
    api_url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/r2/buckets/{bucket}/objects/{safe_key}"
    req = urllib.request.Request(
        api_url,
        data=local_path.read_bytes(),
        method="PUT",
        headers={
            "Authorization": f"Bearer {tok}",
            "Content-Type": content_type,
            "User-Agent": "DreamCompany-CloudPromo/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            if r.status in (200, 201):
                return f"{pub_base}/{safe_key}"
    except Exception as e:
        print(f"[R2 UPLOAD ERR] {safe_key}: {e}", flush=True)
    return None


def stage_reel_to_cloudflare_r2(mp4_path: Path, ascii_key: str) -> Optional[str]:
    return stage_asset_to_cloudflare_r2(mp4_path, ascii_key, content_type="video/mp4")


HERO_R2_VOCAL_KEYS: List[str] = [
    "brand_kits_20261123/hero_vocals/baek_woonho_01_mothers_spring.mp3",
    "brand_kits_20261123/hero_vocals/baek_woonho_02_yeonga.mp3",
    "brand_kits_20261123/hero_vocals/baek_woonho_03_harbor_light.mp3",
    "brand_kits_20261123/hero_vocals/baek_woonho_04_camellia.mp3",
    "brand_kits_20261123/hero_vocals/baek_woonho_05_hometown_train.mp3",
    "brand_kits_20261123/hero_vocals/baek_woonho_06_golden_sunset.mp3",
]

DIV_LANG_MAP: Dict[str, str] = {"TOM": "en", "KFG": "en", "GBA": "ja", "HERO": "ko", "KFK": "ko"}


def _pick_cjk_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        r"C:\Windows\Fonts\malgunbd.ttf",
        r"C:\Windows\Fonts\meiryob.ttc",
        r"C:\Windows\Fonts\arialbd.ttf",
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text_pixels(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> List[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    lines: List[str] = []
    cur = ""
    tokens = clean.split(" ") if " " in clean and len(clean.split(" ")) > 2 else list(clean)
    sep = " " if " " in clean and len(clean.split(" ")) > 2 else ""
    for tok in tokens:
        cand = f"{cur}{sep}{tok}".strip() if cur else tok
        bbox = draw.textbbox((0, 0), cand, font=font, stroke_width=6)
        if (bbox[2] - bbox[0]) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = tok
    if cur:
        lines.append(cur)
    return lines[:4]


def _render_safezone_subtitle_png(div: str, headline: str, body: str, cta: str, out_png: Path) -> Path:
    """Renders 1080x1920 transparent overlay with crisp safe-zone subtitles (Y=1360..1680, ZERO eye-blocking top HUD!)."""
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Soft bottom readability gradient ONLY below Y=1180 so faces/eyes in upper 2/3 stay 100% clear
    for y in range(1180, 1920):
        alpha = int(min(205, ((y - 1180) / 740.0) * 205))
        draw.line([(0, y), (1080, y)], fill=(12, 16, 22, alpha))

    f_head = _pick_cjk_font(54 if div == "HERO" else 48)
    f_body = _pick_cjk_font(44 if div == "HERO" else 38)
    f_cta = _pick_cjk_font(36)

    y_cur = 1310
    for line in _wrap_text_pixels(draw, headline, f_head, 940)[:2]:
        bb = draw.textbbox((0, 0), line, font=f_head, stroke_width=8)
        x = (1080 - (bb[2] - bb[0])) // 2
        draw.text((x, y_cur), line, font=f_head, fill=(255, 245, 200, 255), stroke_width=8, stroke_fill=(10, 14, 20, 255))
        y_cur += (bb[3] - bb[1]) + 16

    y_cur = max(y_cur + 10, 1455)
    for line in _wrap_text_pixels(draw, body, f_body, 940)[:2]:
        bb = draw.textbbox((0, 0), line, font=f_body, stroke_width=7)
        x = (1080 - (bb[2] - bb[0])) // 2
        draw.text((x, y_cur), line, font=f_body, fill=(255, 255, 255, 255), stroke_width=7, stroke_fill=(10, 14, 20, 255))
        y_cur += (bb[3] - bb[1]) + 14

    if cta:
        draw_safezone_ending_cta_box(
            draw,
            div,
            DIV_LANG_MAP.get(div.upper(), "en"),
            width=1080,
            height=1920,
            cta_text_override=ENDING_CTA_BY_DIV.get(div.upper(), cta),
        )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def _probe_media_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if ffprobe and path.exists():
        try:
            out = subprocess.check_output(
                [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=15,
            ).strip()
            return max(0.0, float(out))
        except Exception:
            pass
    return 0.0


def synthesize_edge_tts_mp3(text: str, voice_id: str, out_mp3: Path, rate: str = "+0%") -> Optional[Path]:
    try:
        import edge_tts  # type: ignore
    except Exception as e:
        print(f"[TTS SKIP] edge_tts unavailable: {e}", flush=True)
        return None
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    clean_text = re.sub(r"https?://\S+|#\S+", "", text or "").strip()
    if str(voice_id or "").startswith("ja-"):
        clean_text = normalize_japanese_tts_text(clean_text)
    elif str(voice_id or "").startswith("ko-"):
        clean_text = normalize_korean_tts_text(clean_text)
    if not clean_text:
        return None

    async def _gen() -> None:
        comm = edge_tts.Communicate(clean_text, voice=voice_id, rate=rate)
        await comm.save(str(out_mp3))

    for attempt in range(2):
        try:
            asyncio.run(_gen())
            if out_mp3.exists() and out_mp3.stat().st_size > 2000:
                return out_mp3
        except Exception as e:
            print(f"[TTS RETRY {attempt+1}] {voice_id}: {e}", flush=True)
            time.sleep(1.5)
    return None


HERO_R2_CATALOG_KEY = "brand_kits_20261123/hero_vocals/baek_woonho_6songs_mv_catalog.json"

# Standing Directive #49 (STEP 4): Baek Woon-ho 3-Step Flywheel Constants
# (Chorus 15~30s Giant-Lyric Short -> 3-Min Full MV -> Friday 18:00 15-Min Radio & Official Radio Room `/go/yt`, `/go/ig`)
# Confirmed #46/#49 Rule: Regular 15-min longform radio is FRIDAY 18:00 KST 1x/week ONLY (ZERO Tuesday longform expansion!)
HERO_CHORUS_MIN_SEC = 15.0
HERO_CHORUS_MAX_SEC = 30.0
HERO_LYRIC_FONT_MAIN_PX = 76
HERO_LYRIC_FONT_SUB_PX = 70
HERO_LONGFORM_RADIO_SCHEDULE_LABEL = "매주 금요일 저녁 6시(18:00) 정규 15분 사연 라디오"
HERO_LONGFORM_MV_BY_SONG: Dict[str, str] = {
    "mothers_spring": "https://www.youtube.com/watch?v=pWAPQDb-KRE",
    "01_mothers_spring": "https://www.youtube.com/watch?v=pWAPQDb-KRE",
    "baek_woon_ho_yeonga": "https://www.youtube.com/watch?v=pWAPQDb-KRE",
    "blooming_camellia": "https://www.youtube.com/watch?v=pWAPQDb-KRE",
    "harbor_light": "https://www.youtube.com/watch?v=DI1YG_yeWYs",
    "03_harbor_light": "https://www.youtube.com/watch?v=DI1YG_yeWYs",
    "hometown_first_train": "https://www.youtube.com/watch?v=DI1YG_yeWYs",
    "golden_sunset_of_life": "https://www.youtube.com/watch?v=DI1YG_yeWYs",
}
HERO_RADIO_EP_BY_SONG: Dict[str, Tuple[str, str]] = {
    "mothers_spring": ("1화", "https://www.youtube.com/watch?v=QRMLZZzhtnE"),
    "01_mothers_spring": ("1화", "https://www.youtube.com/watch?v=QRMLZZzhtnE"),
    "baek_woon_ho_yeonga": ("1화", "https://www.youtube.com/watch?v=QRMLZZzhtnE"),
    "blooming_camellia": ("1화", "https://www.youtube.com/watch?v=QRMLZZzhtnE"),
    "harbor_light": ("2화", "https://www.youtube.com/watch?v=ST1k-nKO2L4"),
    "03_harbor_light": ("2화", "https://www.youtube.com/watch?v=ST1k-nKO2L4"),
    "hometown_first_train": ("2화", "https://www.youtube.com/watch?v=ST1k-nKO2L4"),
    "golden_sunset_of_life": ("2화", "https://www.youtube.com/watch?v=ST1k-nKO2L4"),
}


def order_hero_song_slices_chorus_first(songs_list: List[Dict[str, Any]], rot_idx: int) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """
    Standing Directive #49 (STEP 4): Always front-load emotional CHORUS slices (`chorus1`, `chorus2`,
    highest vocal ratio) BEFORE `verse1` across all 6 Baek Woon-ho songs so weekday Shorts stay focused
    on proven 15~30s chorus hooks (falling back to `verse1` only if all 12 chorus pairs are in 21d cooldown).
    """
    chorus_pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    fallback_pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    n_songs = max(1, len(songs_list))
    for s_i in range(len(songs_list)):
        s_obj = songs_list[(rot_idx + s_i) % n_songs]
        s_slices = list(s_obj.get("slices") or [])
        choruses = [
            sl for sl in s_slices
            if str(sl.get("slice_id") or "").lower().startswith("chorus")
            or any(k in str(sl.get("label") or "") for k in ("후렴", "클라이맥스"))
        ]
        others = [sl for sl in s_slices if sl not in choruses]
        # Sort choruses by highest Demucs vocal clarity first, then rotate stably by rot_idx
        choruses.sort(key=lambda x: float(x.get("min_cue_vocal_ratio") or 0.0), reverse=True)
        if choruses:
            shift = (rot_idx // n_songs) % len(choruses)
            choruses = choruses[shift:] + choruses[:shift]
        for sl_obj in choruses:
            chorus_pairs.append((s_obj, sl_obj))
        for sl_obj in others:
            fallback_pairs.append((s_obj, sl_obj))
    return chorus_pairs + fallback_pairs


def build_hero_3step_flywheel_copy(
    song: Dict[str, Any],
    sl: Dict[str, Any],
    opener_chosen: str,
    either_or_q: str,
    utm_yt: str,
    utm_ig: str,
    disclosure_footer: str = "",
) -> Dict[str, str]:
    """
    Standing Directive #49 (STEP 4) 3-Step Baek Woon-ho Flywheel Metadata Builder:
      1) Emotional 15~30s Chorus Short with giant karaoke lyrics (weekday feeder)
      2) 3-Minute Full MV (`matched_mv_url`)
      3) Friday 18:00 15-Minute Regular Story Radio (`matched_radio_url`, ZERO Tuesday expansion)
         + Official Free Radio Room (`/go/yt`, `/go/ig`) & Kakao Big-Font Greeting Card.
    """
    s_id = str(song.get("song_id") or "").strip()
    s_title = str(song.get("title") or "어머니의 봄날").strip()
    sl_label = str(sl.get("label") or "하이라이트 후렴 무대").strip()
    matched_mv_url = HERO_LONGFORM_MV_BY_SONG.get(s_id, "https://www.youtube.com/watch?v=pWAPQDb-KRE")
    ep_label, matched_radio_url = HERO_RADIO_EP_BY_SONG.get(
        s_id, ("1화", FLAGSHIP_16X9_GUIDE_BY_DIV["HERO"]["url"])
    )
    ep1_url = FLAGSHIP_16X9_GUIDE_BY_DIV["HERO"]["url"]
    radio_line = (
        f"{HERO_LONGFORM_RADIO_SCHEDULE_LABEL} ({ep_label}): {matched_radio_url}"
        if matched_radio_url == ep1_url
        else f"{HERO_LONGFORM_RADIO_SCHEDULE_LABEL} ({ep_label}): {matched_radio_url} | 1화: {ep1_url}"
    )
    from hero_vocal_sync import (
        assert_hero_no_legacy_copy,
        assert_korean_particle_spacing_clean,
        lint_and_fix_korean_particle_spacing,
    )
    lyric_lines: List[str] = []
    _cue_sym_re = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
    for cue in (sl.get("cues") or [])[:4]:
        if isinstance(cue, (list, tuple)) and len(cue) >= 4:
            seg = f"{str(cue[2] or '').strip()} {str(cue[3] or '').strip()}".strip()
            seg = _cue_sym_re.sub("", re.sub(r"https?://\S+", "", seg)).strip()
            seg, _ = lint_and_fix_korean_particle_spacing(seg)
            assert_korean_particle_spacing_clean(seg, context="hero_flywheel_lyric")
            if seg:
                lyric_lines.append(seg)
    lyric_excerpt = " / ".join(lyric_lines)[:150]
    if lyric_excerpt:
        slide_body = (
            f"{opener_chosen}. 백운호 〈{s_title}〉 ({sl_label}) 가사: {lyric_excerpt}. "
            f"금요일 저녁 6시(18:00) 백운호의 사랑방 정규 사연 라디오와 무료 완곡 무대에서 이어 들으세요."
        )
    else:
        slide_body = (
            f"{opener_chosen}. AI 가상 트로트 가수 백운호 〈{s_title}〉 ({sl_label} · 왕글씨 가사). "
            f"금요일 저녁 6시(18:00) 백운호의 사랑방 정규 사연 라디오와 무료 완곡 무대에서 이어 들으세요."
        )
    # 2026-12-08 Chairman 20:00 KST Repair #3: Dynamic `{s_title}` binding (ZERO hardcoded 〈어머니의 봄날〉!)
    # + Senior-friendly 2-link compression (① free song/card lounge `/go/yt-a` 1x, ② Friday 18:00 15m radio 1x ONLY!)
    from topic_bundle_guard import build_atomic_topic_bundle
    hero_bundle = build_atomic_topic_bundle("HERO", f"hero_mv_{s_id}", f"{opener_chosen} 〈{s_title}〉", body=slide_body, song_title=s_title)
    hero_q = hero_bundle["comment_question"]
    pinned_comment = (
        f"{hero_q}\n"
        f"① 광고 0초·로그인 없음 · 백운호 〈{s_title}〉 무료 완곡·큰글씨 꽃카드 백운호의 사랑방: {utm_yt}\n"
        f"② 매주 금요일 저녁 6시(18:00) 정규 15분 사연 라디오 ({ep_label} 바로 듣기): {matched_radio_url}"
    )
    desc = (
        f"① 광고 0초·로그인 없음 · 백운호 〈{s_title}〉 무료 완곡·큰글씨 꽃카드 백운호의 사랑방: {utm_yt}\n"
        f"② 매주 금요일 저녁 6시(18:00) 정규 15분 사연 라디오 ({ep_label} 바로 듣기): {matched_radio_url}\n\n"
        f"{opener_chosen} — 백운호 〈{s_title}〉\n\n{slide_body}\n\n{hero_q}{disclosure_footer}"
    )
    assert_hero_no_legacy_copy(slide_body, context="hero_slide_body")
    assert_hero_no_legacy_copy(pinned_comment, context="hero_pinned_comment")
    assert_hero_no_legacy_copy(desc, context="hero_desc")
    return {
        "song_title": s_title,
        "matched_mv_url": matched_mv_url,
        "matched_radio_url": matched_radio_url,
        "radio_ep_label": ep_label,
        "slide_body": slide_body,
        "pinned_comment": pinned_comment,
        "comment_question": hero_q,
        "desc": desc,
    }


def _build_hero_cues_srt(sl: Dict[str, Any]) -> str:
    from hero_vocal_sync import assert_korean_particle_spacing_clean, lint_and_fix_korean_particle_spacing
    cues_srt: List[str] = []
    _srt_sym_re = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
    for ci, (a, b, l1, l2) in enumerate(sl.get("cues") or [], start=1):
        c1 = _srt_sym_re.sub("", re.sub(r"https?://\S+", "", str(l1 or ""))).strip()
        c2 = _srt_sym_re.sub("", re.sub(r"https?://\S+", "", str(l2 or ""))).strip()
        c1, _ = lint_and_fix_korean_particle_spacing(c1)
        c2, _ = lint_and_fix_korean_particle_spacing(c2)
        assert_korean_particle_spacing_clean(c1, context="hero_srt_l1")
        assert_korean_particle_spacing_clean(c2, context="hero_srt_l2")
        cues_srt.append(f"{ci}\n{_fmt_srt_ts(float(a))} --> {_fmt_srt_ts(float(b))}\n{c1}\n{c2}\n")
    return "\n".join(cues_srt)


def select_hero_mv_candidate_with_fallback(
    songs_list: List[Dict[str, Any]],
    rot_idx: int,
    recent_records: List[Dict[str, Any]],
    today_date: dt.date,
    utm_yt: str,
    utm_ig: str,
    disclosure_footer: str = "",
    cooldown_days: int = DUPLICATE_COOLDOWN_DAYS,
    similarity_threshold: float = DUPLICATE_SIMILARITY_MAX,
    max_opener_retries_per_pair: int = 5,
) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    2026-12-08 P0 Fallback Selector for HERO 21-day / >0.50 similarity gate:
      - Evaluates every chorus-first `(song, slice)` pair using the ACTUAL rendered
        `build_hero_3step_flywheel_copy()` `slide_body` & `title` (ZERO stub/final mismatch).
      - When a fresh `(song, slice)` collides on `script_similarity_over_*` or
        `title_similarity_over_*`, automatically cycles up to `max_opener_retries_per_pair`
        unused story openers from `HERO_EMOTIONAL_ONE_LINE_OPENERS` AND falls through to
        all remaining unused `(song, slice)` pairs across the past 21 days.
      - Remains 100% Fail-Closed (ZERO mechanical prefix-swap bypass) if all combinations fail.
    """
    total_pairs = order_hero_song_slices_chorus_first(songs_list, rot_idx)
    n_openers = max(1, len(HERO_EMOTIONAL_ONE_LINE_OPENERS))
    opener_retry_cap = max(1, min(int(max_opener_retries_per_pair), n_openers))
    either_or_q = pick_rotating_comment_question("HERO", rot_idx)
    rejections: List[Dict[str, Any]] = []

    for p_idx, (s_obj, sl_obj) in enumerate(total_pairs):
        s_id = str(s_obj.get("song_id") or "")
        sl_id = str(sl_obj.get("slice_id") or "")
        cand_tid = f"hero_mv_{s_id}_{sl_id}"
        cues_srt = _build_hero_cues_srt(sl_obj)
        vocal_sec = float(sl_obj.get("duration_sec", 34.0))

        for op_shift in range(opener_retry_cap):
            opener_line = HERO_EMOTIONAL_ONE_LINE_OPENERS[(rot_idx + p_idx + op_shift * 3) % n_openers]
            cand_title = f"{opener_line} — 백운호 〈{s_obj['title']}〉 #백운호 #트로트"[:95]
            hero_copy = build_hero_3step_flywheel_copy(
                song=s_obj,
                sl=sl_obj,
                opener_chosen=opener_line,
                either_or_q=either_or_q,
                utm_yt=utm_yt,
                utm_ig=utm_ig,
                disclosure_footer=disclosure_footer,
            )
            cand_slide_body = hero_copy["slide_body"]
            cand_desc = hero_copy["desc"]
            cand_srt = cues_srt or f"1\n00:00:00,000 --> 00:00:04,500\n{cand_title}\n"
            # Apply the exact same em-dash scrub as the main pipeline before similarity & text gates
            if (cand_title.count("—") + cand_desc.count("—") + cand_srt.count("—")) > 2:
                cand_title, _ = scrub_ai_slop(cand_title, lang="ko", max_em_dashes=0, is_html=False)
                cand_desc, _ = scrub_ai_slop(cand_desc, lang="ko", max_em_dashes=1, is_html=False)
                cand_srt, _ = scrub_ai_slop(cand_srt, lang="ko", max_em_dashes=0, is_html=False)
                if (cand_title.count("—") + cand_desc.count("—") + cand_srt.count("—")) > 2:
                    cand_title = cand_title.replace("—", ", ")
                    cand_desc = cand_desc.replace("—", ", ")
                    cand_srt = cand_srt.replace("—", ", ")

            ok_dup, dup_reasons, dup_meta = check_21d_duplicate_cooldown_gate(
                div="HERO",
                topic_id=cand_tid,
                title=cand_title,
                script=cand_slide_body,
                recent_records=recent_records,
                today_date=today_date,
                cooldown_days=cooldown_days,
                similarity_threshold=similarity_threshold,
                hero_song_id=s_id,
                hero_slice_id=sl_id,
            )
            if not ok_dup:
                rejections.append({
                    "topic_id": cand_tid,
                    "title": cand_title[:64],
                    "opener_shift": op_shift,
                    "reasons": dup_reasons,
                    **dup_meta,
                })
                # If the (song, slice) or song itself is in 21d/3d cooldown, move directly to the next song/slice
                pair_cooldown_blocked = any(
                    r.startswith((
                        "duplicate_topic_21d_cooldown:",
                        "hero_song_slice_21d_cooldown:",
                        "hero_same_song_3d_cooldown:",
                    ))
                    for r in dup_reasons
                )
                if pair_cooldown_blocked:
                    break
                continue

            ok_txt, txt_errs = check_text_gate(
                "HERO",
                cand_title,
                cand_desc,
                cand_srt,
                vocal_highlight_sec=vocal_sec,
            )
            if not ok_txt:
                rejections.append({
                    "topic_id": cand_tid,
                    "title": cand_title[:64],
                    "opener_shift": op_shift,
                    "reasons": [f"text_gate:{e}" for e in txt_errs],
                    **dup_meta,
                })
                continue

            hero_copy_final = dict(hero_copy)
            hero_copy_final["desc"] = cand_desc
            return (
                {
                    "topic_id": cand_tid,
                    "title": cand_title,
                    "script": cand_slide_body,
                    "hero_song_id": s_id,
                    "hero_slice_id": sl_id,
                    "_song": s_obj,
                    "_slice": sl_obj,
                    "_opener": opener_line,
                    "_either_or_q": either_or_q,
                    "_hero_copy": hero_copy_final,
                    "_srt_stub": cand_srt,
                    "_dup_gate_meta": dup_meta,
                    "_fallback_attempts": len(rejections),
                },
                rejections,
            )

    return None, rejections


def load_hero_trot_mv_catalog() -> Optional[Dict[str, Any]]:
    cat: Optional[Dict[str, Any]] = None
    for cand in [
        ROOT / "4사업부" / "data" / "baek_woonho_6songs_mv_catalog.json",
        ROOT / "data" / "baek_woonho_6songs_mv_catalog.json",
        WORK_DIR / "hero_vocals_cache" / "baek_woonho_6songs_mv_catalog.json",
    ]:
        if cand.exists():
            try:
                cat = json.loads(cand.read_text(encoding="utf-8"))
                break
            except Exception:
                pass
    if cat is None:
        fetched = fetch_flow_vault_clip_from_r2(HERO_R2_CATALOG_KEY, WORK_DIR / "hero_vocals_cache" / "baek_woonho_6songs_mv_catalog.json")
        if fetched and fetched.exists():
            try:
                cat = json.loads(fetched.read_text(encoding="utf-8"))
            except Exception:
                pass
    if cat is not None:
        ok_sync, sync_errs = check_hero_lyric_sync_catalog_gate(cat)
        if not ok_sync:
            raise RuntimeError(f"HERO_LYRIC_SYNC_HARD_GATE_BLOCKED: {sync_errs}")
    return cat


def _fmt_srt_ts(sec: float) -> str:
    s = max(0.0, float(sec))
    h, m, r = int(s // 3600), int((s % 3600) // 60), int(s % 60)
    ms = int(round((s - int(s)) * 1000)) % 1000
    return f"{h:02d}:{m:02d}:{r:02d},{ms:03d}"


def render_hero_trot_music_short_mp4(
    song: Dict[str, Any],
    sl: Dict[str, Any],
    bg_clips: List[Path],
    song_mp3: Path,
    out_mp4: Path,
    srt_cues_out: Optional[List[Tuple[float, float, str, str]]] = None,
    opener_story: str = "",
    out_ig_mp4: Optional[Path] = None,
) -> Tuple[Optional[Path], float]:
    """
    Renders 1080x1920 Baek Woon-ho Story-Synced Trot Singing Short MV (Standing Directive #61):
      - `0 ~ intro_dur` (`~3.2~4.2s`, first 4 seconds): Warm DJ Kim-ssaem narrates the EXACT title story
        (`opener_story`, e.g. 명절 끝 딸의 냉장고 세 줄 인사) with giant golden story caption over softly
        ducked (`0.26`) song accompaniment — ZERO English URLs!
      - `intro_dur ~ intro_dur + sing_dur` (~20~24s): Full-volume Baek Woon-ho singing + Demucs-synced
        gold/white karaoke lyrics shifted cleanly by `+intro_dur`.
      - Final `outro_dur` (`~5.0~5.8s`): Accompaniment smoothly ducks to `volume=0.22` while DJ Kim-ssaem
        speaks the fixed Directive #61 outro ("화면 아래 동그란 백운호 사진 누르시고 첫 줄 파란 글씨 터치하세요.",
        ZERO English URL/domain readout!) paired with safe-zone golden CTA box.
    """
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        try:
            import imageio_ffmpeg  # type: ignore
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return None, 0.0

    # Standing Directive #61 (C-3): Fail-Closed zero English URL readout check on HERO TTS!
    if HERO_SPOKEN_URL_FORBIDDEN_RE.search(HERO_DJ_OUTRO_SPOKEN_KO):
        raise ValueError(f"[DIRECTIVE #61 HERO SPOKEN URL BLOCKED] outro={HERO_DJ_OUTRO_SPOKEN_KO!r}")

    raw_dur = float(sl.get("duration_sec", 30.0))
    start_s = float(sl.get("start_sec", 41.0))
    from hero_vocal_sync import assert_korean_particle_spacing_clean, lint_and_fix_korean_particle_spacing
    raw_cues: List[Tuple[float, float, str, str]] = []
    for a, b, c, d in (sl.get("cues") or []):
        l1_c, _ = lint_and_fix_korean_particle_spacing(str(c))
        l2_c, _ = lint_and_fix_korean_particle_spacing(str(d))
        assert_korean_particle_spacing_clean(l1_c, context="hero_trot_short_l1")
        assert_korean_particle_spacing_clean(l2_c, context="hero_trot_short_l2")
        raw_cues.append((float(a), float(b), l1_c, l2_c))
    voc_end_raw = float(sl.get("vocal_end_rel_sec") or 26.0)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    aud_m4a = out_mp4.with_suffix(".trot.m4a")
    intro_mp3 = out_mp4.with_suffix(".dj_intro.mp3")
    intro_wav = out_mp4.with_suffix(".dj_intro.wav")
    dj_mp3 = out_mp4.with_suffix(".dj_outro.mp3")
    dj_wav = out_mp4.with_suffix(".dj_outro.wav")

    # 1. First-4-second Story Intro Narration matching the title (`opener_story`)
    clean_story = re.sub(r"https?://\S+|#\S+", "", str(opener_story or "")).strip(" —-·.,")
    clean_story = HERO_SPOKEN_URL_FORBIDDEN_RE.sub("", clean_story).strip()
    intro_spoken = f"{clean_story}. 백운호의 노래로 위로해 드립니다." if clean_story else ""
    if intro_spoken and HERO_SPOKEN_URL_FORBIDDEN_RE.search(intro_spoken):
        raise ValueError(f"[DIRECTIVE #61 HERO SPOKEN URL BLOCKED] intro={intro_spoken!r}")

    intro_dur = 0.0
    intro_voice_ready = False
    if intro_spoken:
        got_intro = synthesize_edge_tts_mp3(intro_spoken, "ko-KR-InJoonNeural", intro_mp3, rate="+6%")
        if got_intro and got_intro.exists():
            ri = subprocess.run(
                [ffmpeg, "-y", "-threads", "2", "-i", str(got_intro), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(intro_wav)],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=60,
            )
            if ri.returncode == 0 and intro_wav.exists():
                with wave.open(str(intro_wav), "rb") as wf:
                    raw_intro_sec = wf.getnframes() / float(wf.getframerate())
                intro_dur = round(max(3.0, raw_intro_sec + 0.30), 2)
                intro_voice_ready = True

    # Standing Directive #49 STEP 4 + #61: Keep singing cleanly inside 15~24s so total stays crisp ~28~34s!
    sing_cap = 22.5 if intro_voice_ready else 26.5
    sing_dur = round(min(sing_cap, max(HERO_CHORUS_MIN_SEC, min(raw_dur - 5.5, voc_end_raw, HERO_CHORUS_MAX_SEC))), 2)
    cues: List[Tuple[float, float, str, str]] = []
    if intro_voice_ready and clean_story:
        cues.append((0.0, max(2.8, intro_dur - 0.05), clean_story[:26], f"♪ 백운호 〈{song.get('title', '어머니의 봄날')}〉"))
    for t0, t1, l1, l2 in raw_cues:
        if t0 >= sing_dur - 0.4:
            continue
        cues.append((round(intro_dur + t0, 2), round(intro_dur + min(t1, sing_dur - 0.05), 2), l1, l2))

    # 2. Outro DJ Kim-ssaem Guidance (Directive #61 exact text, ZERO English URL!)
    outro_dur = 5.2
    dj_voice_ready = False
    got_dj = synthesize_edge_tts_mp3(HERO_DJ_OUTRO_SPOKEN_KO, "ko-KR-InJoonNeural", dj_mp3, rate="+4%")
    if got_dj and got_dj.exists():
        rd = subprocess.run(
            [ffmpeg, "-y", "-threads", "2", "-i", str(got_dj), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(dj_wav)],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=60,
        )
        if rd.returncode == 0 and dj_wav.exists():
            with wave.open(str(dj_wav), "rb") as wf:
                raw_dj_sec = wf.getnframes() / float(wf.getframerate())
            # Guarantee seg_dur >= tts_dur + 0.22s (0.45s breath cushion so outro NEVER truncates!)
            outro_dur = round(max(4.8, raw_dj_sec + 0.45), 2)
            dj_voice_ready = True

    sing_end = round(intro_dur + sing_dur, 2)
    dur = round(sing_end + outro_dur, 2)
    fade_duck_s = 0.40
    # Start song earlier by `intro_dur` (clamped >= 0) so chorus vocals enter right as intro narration finishes!
    audio_start_s = max(0.0, start_s - intro_dur)
    if intro_voice_ready:
        vol_expr = (
            f"if(lt(t,{intro_dur:.2f}),0.26,"
            f"if(lt(t,{intro_dur + fade_duck_s:.2f}),0.26+0.74*(t-{intro_dur:.2f})/{fade_duck_s:.2f},"
            f"if(lt(t,{sing_end:.2f}),1.0,"
            f"if(lt(t,{sing_end + fade_duck_s:.2f}),1.0-0.78*(t-{sing_end:.2f})/{fade_duck_s:.2f},0.22))))"
        )
    else:
        vol_expr = (
            f"if(lt(t,{sing_end:.2f}),1.0,"
            f"if(lt(t,{sing_end + fade_duck_s:.2f}),1.0-0.78*(t-{sing_end:.2f})/{fade_duck_s:.2f},0.22))"
        )

    a_inputs = ["-ss", f"{audio_start_s:.2f}", "-t", f"{dur:.2f}", "-i", str(song_mp3)]
    a_filters = [
        f"[0:a]aresample=44100,aformat=channel_layouts=stereo,"
        f"afade=t=in:st=0:d=0.4,volume='{vol_expr}':eval=frame,"
        f"afade=t=out:st={max(1.0, dur - 1.0):.2f}:d=1.0[songduck]"
    ]
    mix_labels = ["[songduck]"]
    next_a_idx = 1
    if intro_voice_ready:
        a_inputs.extend(["-i", str(intro_wav)])
        a_filters.append(f"[{next_a_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.18,adelay=120|120[djintro]")
        mix_labels.append("[djintro]")
        next_a_idx += 1
    if dj_voice_ready:
        delay_ms = int(round((sing_end + 0.15) * 1000))
        a_inputs.extend(["-i", str(dj_wav)])
        a_filters.append(f"[{next_a_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.18,adelay={delay_ms}|{delay_ms}[djoutro]")
        mix_labels.append("[djoutro]")
        next_a_idx += 1

    if len(mix_labels) > 1:
        a_filters.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,alimiter=limit=0.944[aout]")
        cmd_a = [
            ffmpeg, "-y", "-threads", "2",
            *a_inputs,
            "-filter_complex", ";".join(a_filters),
            "-map", "[aout]", "-t", f"{dur:.2f}",
            "-c:a", "aac", "-b:a", "192k", str(aud_m4a),
        ]
    else:
        cmd_a = [
            ffmpeg, "-y", "-threads", "2",
            "-ss", f"{start_s:.2f}", "-t", f"{dur:.2f}", "-i", str(song_mp3),
            "-af", f"aresample=44100,afade=t=in:st=0:d=0.6,afade=t=out:st={max(1.0, dur-1.6):.2f}:d=1.6,alimiter=limit=0.944",
            "-c:a", "aac", "-b:a", "192k", str(aud_m4a),
        ]
    ra = subprocess.run(cmd_a, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=90)
    if ra.returncode != 0 or not aud_m4a.exists():
        print(f"[HERO TROT AUDIO ERR] {ra.stderr[-220:]}", flush=True)
        return None, 0.0

    # Append final Cut 4 DJ Kim-ssaem safe-zone CTA (`sing_end .. dur`)
    cues.append((
        sing_end,
        dur - 0.05,
        "화면 아래 동그란 백운호 사진 터치",
        "첫 줄 파란 글씨 눌러 무료로 받으세요",
    ))
    if srt_cues_out is not None:
        srt_cues_out.clear()
        srt_cues_out.extend(cues[:-1])
        srt_cues_out.append((sing_end + 0.15, dur - 0.10, HERO_DJ_OUTRO_SPOKEN_KO, ""))

    # Build looped multi-clip or single-clip background
    valid_bgs = [p for p in bg_clips if p and p.exists() and p.stat().st_size > 50_000]
    tmp_pngs: List[Path] = []
    bg_arg: List[str] = []
    if valid_bgs:
        bg_arg = ["-stream_loop", "-1", "-i", str(valid_bgs[0])]
        bg_scale = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p[bg0]"
    else:
        bg_arg = ["-f", "lavfi", "-i", "color=c=0x11251E:s=1080x1920:r=30"]
        bg_scale = "[0:v]format=yuv420p[bg0]"

    inputs = [*bg_arg, "-i", str(aud_m4a)]
    filter_parts = [bg_scale]
    last_v = "bg0"
    ig_last_v = "bg0"
    ig_inputs: List[str] = list(inputs)
    ig_filter_parts: List[str] = list(filter_parts)
    f_pill = _pick_cjk_font(34)
    f_l1 = _pick_cjk_font(HERO_LYRIC_FONT_MAIN_PX)
    f_l2 = _pick_cjk_font(HERO_LYRIC_FONT_SUB_PX)

    for idx, (t0, t1, l1, l2) in enumerate(cues):
        is_last = idx == (len(cues) - 1)
        im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        for y in range(1190, 1920):
            a = int(min(215, ((y - 1190) / 730.0) * 215))
            dr.line([(0, y), (1080, y)], fill=(8, 22, 18, a))
        pill = f"♪ 백운호 〈{song['title']}〉 · {song['badge']} (AI 가상 트로트 가수)"
        pbb = dr.textbbox((0, 0), pill, font=f_pill)
        pw, ph = pbb[2] - pbb[0] + 40, pbb[3] - pbb[1] + 20
        px = max(20, (1080 - pw) // 2)
        dr.rounded_rectangle([px, 72, px + pw, 72 + ph], radius=ph // 2, fill=(10, 38, 30, 205), outline=(212, 175, 55, 240), width=3)
        dr.text((px + 20, 81), pill, font=f_pill, fill=(255, 242, 195, 255))

        for line_txt, base_sz, yy, col in [
            (l1, HERO_LYRIC_FONT_MAIN_PX, 1310, (255, 226, 118, 255)),
            (l2, HERO_LYRIC_FONT_SUB_PX, 1412, (255, 255, 255, 255)),
        ]:
            if line_txt:
                fnt = f_l1 if base_sz == HERO_LYRIC_FONT_MAIN_PX else f_l2
                bb = dr.textbbox((0, 0), line_txt, font=fnt, stroke_width=8)
                if (bb[2] - bb[0]) > 1020:
                    fnt = _pick_cjk_font(max(52, int(base_sz * 980 / max(1, bb[2] - bb[0]))))
                    bb = dr.textbbox((0, 0), line_txt, font=fnt, stroke_width=8)
                xx = max(24, (1080 - (bb[2] - bb[0])) // 2)
                dr.text((xx, yy), line_txt, font=fnt, fill=col, stroke_width=8, stroke_fill=(8, 16, 14, 255))

        # Standing Directive #65 (P0-1): Save IG-clean final cue BEFORE drawing YouTube yellow CTA box!
        ig_png_p: Optional[Path] = None
        if out_ig_mp4 is not None and is_last:
            from promo_hard_gate import assert_ig_overlay_text_clean  # noqa: E402
            assert_ig_overlay_text_clean(f"{pill} {l1} {l2}", context="hero_ig_cue")
            ig_png_p = out_mp4.with_name(f"{out_mp4.stem}_ig_cue{idx}.png")
            im.save(ig_png_p)
            tmp_pngs.append(ig_png_p)

        if is_last:
            draw_safezone_ending_cta_box(
                dr,
                "HERO",
                "ko",
                width=1080,
                height=1920,
                cta_text_override=ENDING_CTA_BY_DIV["HERO"],
            )
        png_p = out_mp4.with_name(f"{out_mp4.stem}_cue{idx}.png")
        im.save(png_p)
        tmp_pngs.append(png_p)
        inp_idx = idx + 2
        inputs.extend(["-i", str(png_p)])
        out_v = f"hv{idx}"
        filter_parts.append(f"[{last_v}][{inp_idx}:v]overlay=0:0:enable='between(t,{t0:.2f},{t1:.2f})'[{out_v}]")
        last_v = out_v

        if out_ig_mp4 is not None:
            ig_inputs.extend(["-i", str(ig_png_p if ig_png_p is not None else png_p)])
            ig_out_v = f"ig_hv{idx}"
            ig_filter_parts.append(f"[{ig_last_v}][{inp_idx}:v]overlay=0:0:enable='between(t,{t0:.2f},{t1:.2f})'[{ig_out_v}]")
            ig_last_v = ig_out_v

    rv = subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            *inputs,
            "-filter_complex", ";".join(filter_parts) + f";[{last_v}]format=yuv420p[vout]",
            "-map", "[vout]", "-map", "1:a",
            "-t", f"{dur:.2f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-movflags", "+faststart",
            "-c:a", "copy", str(out_mp4),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240,
    )
    if out_ig_mp4 is not None and rv.returncode == 0:
        out_ig_mp4.parent.mkdir(parents=True, exist_ok=True)
        rig = subprocess.run(
            [
                ffmpeg, "-y", "-threads", "2",
                *ig_inputs,
                "-filter_complex", ";".join(ig_filter_parts) + f";[{ig_last_v}]format=yuv420p[vout]",
                "-map", "[vout]", "-map", "1:a",
                "-t", f"{dur:.2f}",
                "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-movflags", "+faststart",
                "-c:a", "copy", str(out_ig_mp4),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240,
        )
        if rig.returncode != 0 or not out_ig_mp4.exists():
            print(f"[HERO IG VIDEO ERR] {rig.stderr[-240:]}", flush=True)
    try:
        aud_m4a.unlink(missing_ok=True)
        dj_mp3.unlink(missing_ok=True)
        dj_wav.unlink(missing_ok=True)
        for tp in tmp_pngs:
            tp.unlink(missing_ok=True)
    except Exception:
        pass
    if rv.returncode != 0 or not out_mp4.exists():
        print(f"[HERO TROT VIDEO ERR] {rv.stderr[-240:]}", flush=True)
        return None, 0.0
    return out_mp4, dur


def ensure_hero_vocal_track(doy: int, r2_key_override: Optional[str] = None, filename_override: Optional[str] = None) -> Optional[Path]:
    if filename_override:
        cand = HERO_VOCAL_POOL_DIR / filename_override
        if cand.exists():
            return cand
    if r2_key_override:
        dest = WORK_DIR / "hero_vocals_cache" / Path(r2_key_override).name
        fetched = fetch_flow_vault_clip_from_r2(r2_key_override, dest)
        if fetched and fetched.exists():
            return fetched
    local = select_hero_vocal_track(doy)
    if local and local.exists():
        return local
    idx = doy % len(HERO_R2_VOCAL_KEYS)
    r2_key = HERO_R2_VOCAL_KEYS[idx]
    dest = WORK_DIR / "hero_vocals_cache" / Path(r2_key).name
    fetched = fetch_flow_vault_clip_from_r2(r2_key, dest)
    if fetched and fetched.exists():
        return fetched
    return fetch_flow_vault_clip_from_r2(HERO_R2_VOCAL_KEYS[0], WORK_DIR / "hero_vocals_cache" / "baek_woonho_01_mothers_spring.mp3")


def render_cloud_short_mp4(
    div: str,
    bg_mp4: Optional[Path],
    tts_mp3: Optional[Path],
    vocal_mp3: Optional[Path],
    title: str,
    slide_body: str,
    cta_line: str,
    out_mp4: Path,
) -> Tuple[Optional[Path], float]:
    """Renders 1080x1920 clean vertical Short MP4 with -threads 2, -0.5 dBFS limiter, and mandatory HERO 14s vocal highlight."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        try:
            import imageio_ffmpeg  # type: ignore
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            print("[RENDER SKIP] ffmpeg not found", flush=True)
            return None, 0.0

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    overlay_png = out_mp4.with_suffix(".overlay.png")
    _render_safezone_subtitle_png(div, title, slide_body, cta_line, overlay_png)

    tts_dur = _probe_media_duration(tts_mp3) if (tts_mp3 and tts_mp3.exists()) else 12.0
    if tts_dur < 3.0:
        tts_dur = 12.0

    # Build master audio track (HERO: narration + 14.0s real Baek Woon-ho vocal highlight!)
    audio_wav = out_mp4.with_suffix(".master.m4a")
    total_dur = tts_dur + 0.6
    if div == "HERO" and vocal_mp3 and vocal_mp3.exists():
        vocal_slice_sec = 14.0
        total_dur = tts_dur + vocal_slice_sec + 0.5
        if tts_mp3 and tts_mp3.exists():
            cmd_a = [
                ffmpeg, "-y", "-threads", "2",
                "-i", str(tts_mp3),
                "-ss", "18", "-t", f"{vocal_slice_sec:.2f}", "-i", str(vocal_mp3),
                "-filter_complex",
                "[0:a]aresample=44100,aformat=channel_layouts=stereo[a0];"
                "[1:a]aresample=44100,aformat=channel_layouts=stereo,afade=t=in:st=0:d=0.6,afade=t=out:st=12.8:d=1.2[a1];"
                "[a0][a1]concat=n=2:v=0:a=1,alimiter=limit=0.944[aout]",
                "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", str(audio_wav),
            ]
        else:
            cmd_a = [
                ffmpeg, "-y", "-threads", "2",
                "-ss", "18", "-t", f"{vocal_slice_sec:.2f}", "-i", str(vocal_mp3),
                "-af", "aresample=44100,afade=t=in:st=0:d=0.5,afade=t=out:st=12.8:d=1.2,alimiter=limit=0.944",
                "-c:a", "aac", "-b:a", "192k", str(audio_wav),
            ]
            total_dur = vocal_slice_sec + 0.4
    elif tts_mp3 and tts_mp3.exists():
        cmd_a = [
            ffmpeg, "-y", "-threads", "2",
            "-i", str(tts_mp3),
            "-af", "aresample=44100,apad=pad_dur=0.6,alimiter=limit=0.944",
            "-t", f"{total_dur:.2f}", "-c:a", "aac", "-b:a", "160k", str(audio_wav),
        ]
    else:
        cmd_a = [
            ffmpeg, "-y", "-threads", "2",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", f"{total_dur:.2f}", "-c:a", "aac", "-b:a", "128k", str(audio_wav),
        ]

    ra = subprocess.run(cmd_a, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=120)
    if ra.returncode != 0 or not audio_wav.exists():
        print(f"[AUDIO RENDER ERR] {div}: {ra.stderr[-260:]}", flush=True)
        return None, 0.0

    # Composite video (loop Flow Vault 1080p MP4 smoothly, fallback to clean dark navy/ivory matte)
    bg_color = "0x101826" if div in ("TOM", "GBA") else ("0x1B2B24" if div == "HERO" else "0xF4EFE6")
    if bg_mp4 and bg_mp4.exists() and bg_mp4.stat().st_size > 50_000:
        cmd_v = [
            ffmpeg, "-y", "-threads", "2",
            "-stream_loop", "-1", "-i", str(bg_mp4),
            "-i", str(overlay_png),
            "-i", str(audio_wav),
            "-filter_complex",
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p[bg];"
            "[bg][1:v]overlay=0:0:shortest=0,format=yuv420p[vout]",
            "-map", "[vout]", "-map", "2:a",
            "-t", f"{min(total_dur, 58.0):.2f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-movflags", "+faststart",
            "-c:a", "copy", str(out_mp4),
        ]
    else:
        cmd_v = [
            ffmpeg, "-y", "-threads", "2",
            "-f", "lavfi", "-i", f"color=c={bg_color}:s=1080x1920:r=30",
            "-i", str(overlay_png),
            "-i", str(audio_wav),
            "-filter_complex", "[0:v][1:v]overlay=0:0,format=yuv420p[vout]",
            "-map", "[vout]", "-map", "2:a",
            "-t", f"{min(total_dur, 58.0):.2f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-movflags", "+faststart",
            "-c:a", "copy", str(out_mp4),
        ]

    rv = subprocess.run(cmd_v, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240)
    try:
        overlay_png.unlink(missing_ok=True)
        audio_wav.unlink(missing_ok=True)
    except Exception:
        pass
    if rv.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 20_000:
        print(f"[VIDEO RENDER ERR] {div}: {rv.stderr[-260:]}", flush=True)
        return None, 0.0
    return out_mp4, min(total_dur, 58.0)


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
    data = urllib.parse.urlencode({
        "client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8")).get("access_token")
    except Exception as e:
        print(f"[YT OAUTH ERR {div}] {e}", flush=True)
        return None


_DEDUP_KNOWN_PREFIXES = (
    "Live Check: ",
    "Data View: ",
    "2026 Brief: ",
    "401(k) Stress Check: ",
    "2000-2025 Chip Math: ",
    "Retiree Cushion View: ",
    "Calm Market Check: ",
    "Treasury Buffer Math: ",
    "Drawdown History: ",
    "Morning Bell Data: ",
    "25-Year ETF Study: ",
    "Sequence Risk Check: ",
    "Retirement Shield: ",
    "CDC Check: ",
    "Parent View: ",
    "Growth Brief: ",
    "US CDC Pace Check: ",
    "Parent Growth View: ",
    "Height Velocity Note: ",
    "Family Chart Brief: ",
    "Pediatric Prep Guide: ",
    "6-Month Growth Check: ",
    "【最新統計】",
    "【新NISA確認】",
    "【データ検証】",
    "新NISA25年統計：",
    "米国半導体データ確認：",
    "老後防衛クッション比較：",
    "50代資産守り記録：",
    "下落耐性チェック：",
    "米国半導体センチメント(Fear & Greed)メモ：",
    "[무료 확인] ",
    "[성장 체크] ",
    "[핵심 비교] ",
    "질병청 성장 체크 · ",
    "우리 아이 키 점검 · ",
    "뼈나이 시차 확인 · ",
    "성장속도 핵심 비교 · ",
    "부모 필수 성장 기록 · ",
    "무료 예상키 체크 · ",
    "Update: ",
    "Check: ",
    "Brief: ",
)

_DEDUP_ANGLE_PREFIXES: Dict[str, List[str]] = {
    "TOM": [
        "Age 60+ Math: ",
        "Nest Egg Alert: ",
        "Retirement Math: ",
        "Cash Trap Check: ",
        "Crash Survival: ",
        "5-Year Delay: ",
        "24-Month Rule: ",
        "Silent Cost: ",
    ],
    "KFG": [
        "Parent Mistake: ",
        "Tonight's Check: ",
        "Height Myth: ",
        "Bedroom Habit: ",
        "Growth Window: ",
        "Before Checkup: ",
    ],
    "GBA": [
        "知らないと損する：",
        "50代からの防衛：",
        "老後資金の盲点：",
        "暴落時の手取り差：",
        "10年後の目減り：",
        "新NISAの落とし穴：",
    ],
    "KFK": [
        "부모 착각 1위 · ",
        "오늘 밤 확인 · ",
        "바른 자세 90도 · ",
        "초등 성장 함정 · ",
        "뼈나이 오차 주의 · ",
        "소아과 전 필수 · ",
    ],
}


def _title_norm_prefix28(s: str) -> str:
    return re.sub(r"#\S+|\s+", "", str(s or "")).lower()[:28]


def _title_raw_prefix28(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()[:28]


def _title_template_prefix22(s: str) -> str:
    no_tags = re.sub(r"#\S+", "", str(s or ""))
    no_nums = re.sub(r"[\d.,%$+\-–—:/()\[\]{}|!?·'\"`~@#^*_=\s]+", "", no_tags).lower()
    return no_nums[:22]


def ensure_unique_yt_title(
    div: str,
    title: str,
    recent_titles: List[str],
    seed_key: str = "",
    date_str: str = "",
) -> str:
    """
    Prevents exact AND first-28-char prefix (plus score-jitter template prefix) collisions
    against recent channel uploads & promo history. Preserves #Shorts / HERO hashtags and <= 95 chars.
    """
    div_u = str(div or "").upper()
    orig = str(title or "").strip()
    if not orig or not recent_titles:
        return orig

    recent_norm28 = {_title_norm_prefix28(rt) for rt in recent_titles if _title_norm_prefix28(rt)}
    recent_raw28 = {_title_raw_prefix28(rt) for rt in recent_titles if _title_raw_prefix28(rt)}
    recent_tpl22 = {
        _title_template_prefix22(rt)
        for rt in recent_titles
        if len(_title_template_prefix22(rt)) >= 14
    }

    def _collides(cand: str) -> bool:
        n28 = _title_norm_prefix28(cand)
        r28 = _title_raw_prefix28(cand)
        if n28 in recent_norm28 or r28 in recent_raw28:
            return True
        if div_u != "HERO":
            t22 = _title_template_prefix22(cand)
            if len(t22) >= 14 and t22 in recent_tpl22:
                return True
        return False

    if not _collides(orig):
        return orig

    has_shorts_tag = "#shorts" in orig.lower()
    base_no_tags = re.sub(r"\s*#\S+", "", orig).strip()
    for kp in _DEDUP_KNOWN_PREFIXES:
        if base_no_tags.startswith(kp):
            base_no_tags = base_no_tags[len(kp):].strip()
            break

    seed_int = int(hashlib.md5(f"{div_u}:{seed_key}:{orig[:24]}".encode("utf-8")).hexdigest()[:8], 16)

    if div_u == "HERO":
        hero_variants = [
            "하이라이트 무대",
            "오늘의 헌정 클립",
            "실황 감동 구간",
            "바리톤 절정 무대",
            "저녁 사랑방 무대",
            "큰글씨 가사 무대",
        ]
        rotated = hero_variants[seed_int % len(hero_variants):] + hero_variants[:seed_int % len(hero_variants)]
        if "〉" in base_no_tags:
            head, tail = base_no_tags.split("〉", 1)
            for hv in rotated:
                cand = f"{head}〉 {hv} · {tail.strip()}"[:80].strip()
                full = f"{cand} #백운호 #트로트"[:94]
                if not _collides(full):
                    return full
        else:
            for hv in rotated:
                cand = f"{hv} · {base_no_tags}"[:80].strip()
                full = f"{cand} #백운호 #트로트"[:94]
                if not _collides(full):
                    return full
        mmdd = date_str[5:].replace("-", "/") if len(date_str) >= 10 else dt.datetime.now(KST).strftime("%m/%d")
        return f"♪ {mmdd} 백운호 헌정 무대 · {base_no_tags}"[:80].strip() + " #백운호 #트로트"

    alt_prefixes = list(_DEDUP_ANGLE_PREFIXES.get(div_u, ["Data View: ", "Quick Check: ", "History Brief: "]))
    rot_idx = seed_int % len(alt_prefixes)
    rotated_prefixes = alt_prefixes[rot_idx:] + alt_prefixes[:rot_idx]

    def _finalize(body: str) -> str:
        clean_b = re.sub(r"\s+", " ", body).strip()
        if has_shorts_tag:
            return f"{clean_b[:86].rstrip()} #Shorts"
        return clean_b[:94].rstrip()

    for pref in rotated_prefixes:
        cand = _finalize(f"{pref}{base_no_tags}")
        if not _collides(cand):
            return cand

    # Emergency deterministic date + index fallback (guarantees 0 prefix collision even if all angle prefixes used)
    try:
        d_obj = dt.date.fromisoformat(date_str[:10]) if date_str else dt.datetime.now(KST).date()
    except Exception:
        d_obj = dt.datetime.now(KST).date()
    short_en = d_obj.strftime("%b %d").replace(" 0", " ")
    short_num = d_obj.strftime("%m/%d")
    fallback_nouns = {
        "TOM": [f"{short_en} Data: ", f"{short_en} Note: ", f"{short_en} Math: ", f"{short_en} View: "],
        "KFG": [f"{short_en} CDC: ", f"{short_en} Note: ", f"{short_en} Pace: ", f"{short_en} Chart: "],
        "GBA": [f"{short_num}統計：", f"{short_num}確認：", f"{short_num}比較：", f"{short_num}記録："],
        "KFK": [f"{short_num} 성장 체크 · ", f"{short_num} 키 점검 · ", f"{short_num} 핵심 기록 · "],
    }.get(div_u, [f"{short_en} Note: ", f"{short_en} Check: "])
    for fn in fallback_nouns:
        cand = _finalize(f"{fn}{base_no_tags}")
        if not _collides(cand):
            return cand
    return _finalize(f"{short_en} #{(seed_int % 89) + 11} {base_no_tags}")


def upload_youtube_short_v3(
    div: str,
    mp4_path: Path,
    title: str,
    desc: str,
    srt_text: str,
    pinned_comment: str,
    upload_srt: bool = False,
    has_burnin_subtitles: bool = True,
    immediate_public: bool = False,
) -> Dict[str, Any]:
    """Official YouTube Data API v3 Resumable Short Upload (ZERO duplicate external CC over Burn-in subtitles!)."""
    if has_burnin_subtitles and upload_srt:
        return {
            "ok": False,
            "blocked_by_duplicate_cc_gate": "external_cc_upload_forbidden_over_burnin_subtitles",
        }
    atok = _refresh_yt_token(div)
    if not atok:
        return {"ok": False, "skipped": "missing_yt_oauth_secrets"}

    # 1. Verify official channel against #5 Outbound Allowlist BEFORE uploading + check recent 25 titles for dedup!
    recent_live_titles: List[str] = []
    try:
        creq = urllib.request.Request(
            "https://www.googleapis.com/youtube/v3/channels?part=id,contentDetails&mine=true",
            headers={"Authorization": f"Bearer {atok}"},
        )
        with urllib.request.urlopen(creq, timeout=20) as cr:
            citems = json.loads(cr.read().decode("utf-8")).get("items") or []
        ch_id = str(citems[0]["id"]) if citems else ""
        assert_allowed_yt_channel(div, ch_id)
        up_pl = ((citems[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads", "") if citems else ""
        if up_pl:
            preq = urllib.request.Request(
                f"https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults=25&playlistId={up_pl}",
                headers={"Authorization": f"Bearer {atok}"},
            )
            with urllib.request.urlopen(preq, timeout=15) as pr:
                for pit in (json.loads(pr.read().decode("utf-8")).get("items") or []):
                    raw_rt = str((pit.get("snippet") or {}).get("title") or "").strip()
                    if raw_rt:
                        recent_live_titles.append(raw_rt)
    except OutboundAllowlistError as oe:
        return {"ok": False, "blocked_by_allowlist": str(oe)}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:260]
        if e.code == 403 and "quotaExceeded" in body:
            return {"ok": False, "quota_exceeded": True}
        return {"ok": False, "http_error": e.code, "body": body}
    except Exception as e:
        return {"ok": False, "error": str(e)}

    # HQ Directive #45 Surgery A (Fail-Closed 21d/0.50 Gate — ZERO prefix-swap bypass on duplicate videos!)
    live_records = [{"div": div, "title": rt} for rt in recent_live_titles]
    ok_dup_live, dup_live_errs, dup_live_meta = check_21d_duplicate_cooldown_gate(
        div=div,
        topic_id="",
        title=title,
        script=srt_text[:280],
        recent_records=live_records,
        cooldown_days=DUPLICATE_COOLDOWN_DAYS,
        similarity_threshold=DUPLICATE_SIMILARITY_MAX,
    )
    if not ok_dup_live:
        print(f"  [YT 21D DUPLICATE HARD BLOCK {div}] {dup_live_errs}", flush=True)
        return {
            "ok": False,
            "blocked_by_21d_duplicate_gate": dup_live_errs,
            "dup_meta": dup_live_meta,
        }

    # 2. Initiate Resumable Video Upload (Zero GHA sleep! Uses `status.publishAt` golden-time ±17~43m jitter; ZERO unsupported API fields!)
    lang = DIV_LANG_MAP.get(div, "en")
    publish_at_iso = compute_yt_publish_at_iso(div, seed_key=title[:40])
    # P1-1 + 2026-12-08 Repair #2 Fail-Closed 3-Gate Release Enforcement:
    # (a) Valid synced `.srt` timing text for Burn-in subtitles + HARD BAN on duplicate external CC upload!
    # (b) First comment clean Hard-Gate validated
    # (c) `status.publishAt` random staggered future UTC (`sleep 0s`)
    ok_3g, g3_errs = check_youtube_release_3gates(
        div=div,
        srt_text=srt_text,
        pinned_comment=pinned_comment,
        publish_at_iso=publish_at_iso,
        require_publish_at=(not immediate_public),
        upload_srt=bool(upload_srt),
        has_burnin_subtitles=bool(has_burnin_subtitles),
    )
    if not ok_3g:
        return {"ok": False, "blocked_by_p1_3gates": g3_errs}
    final_yt_title = format_clean_complete_yt_title(title, max_chars=70, ensure_shorts_tag=True)
    ok_t70, t70_errs = assert_yt_title_complete_70(final_yt_title, max_chars=70)
    if not ok_t70:
        return {"ok": False, "blocked_by_yt_title_70_gate": t70_errs, "final_title": final_yt_title}
    status_block: Dict[str, Any] = {
        "privacyStatus": "public" if immediate_public else "private",
        "selfDeclaredMadeForKids": False,
    }
    if not immediate_public:
        status_block["publishAt"] = publish_at_iso
    meta = strip_unsupported_yt_api_fields({
        "snippet": {
            "title": final_yt_title,
            "description": desc[:4900],
            "categoryId": "10" if div == "HERO" else "27",
            "defaultLanguage": lang,
            "defaultAudioLanguage": lang,
        },
        "status": status_block,
    })
    raw_bytes = mp4_path.read_bytes()
    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {atok}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(len(raw_bytes)),
            "X-Upload-Content-Type": "video/mp4",
        },
    )
    try:
        with urllib.request.urlopen(init_req, timeout=30) as ir:
            upload_url = ir.headers.get("Location")
        if not upload_url:
            return {"ok": False, "error": "missing_resumable_location"}
        put_req = urllib.request.Request(
            upload_url,
            data=raw_bytes,
            method="PUT",
            headers={"Content-Type": "video/mp4", "Content-Length": str(len(raw_bytes))},
        )
        with urllib.request.urlopen(put_req, timeout=180) as pr:
            vid = json.loads(pr.read().decode("utf-8")).get("id", "")
        if not vid:
            return {"ok": False, "error": "empty_video_id"}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:260]
        if e.code == 403 and "quotaExceeded" in body:
            return {"ok": False, "quota_exceeded": True}
        return {"ok": False, "http_error": e.code, "body": body}
    except Exception as e:
        return {"ok": False, "error": str(e)}

    # 3. Repair #2 Hard Lock: NEVER upload external CC (`captions.insert`) when Burn-in subtitles exist!
    srt_ok = False
    if upload_srt and (not has_burnin_subtitles):
        try:
            boundary = "----DreamCompanyCloudSRT2026"
            cmeta = json.dumps({"snippet": {"videoId": vid, "language": lang, "name": f"Official {lang.upper()}", "isDraft": False}})
            cbody = (
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{cmeta}\r\n"
                f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n{srt_text}\r\n"
                f"--{boundary}--\r\n"
            ).encode("utf-8")
            sreq = urllib.request.Request(
                "https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart",
                data=cbody,
                method="POST",
                headers={"Authorization": f"Bearer {atok}", "Content-Type": f"multipart/related; boundary={boundary}"},
            )
            with urllib.request.urlopen(sreq, timeout=30) as sr:
                srt_ok = sr.status in (200, 201)
        except Exception as se:
            print(f"  [YT SRT WARN {div} {vid}] {se}", flush=True)

    # 4. HQ Directive #45 Surgery D: Auto-link new Short into channel's Official Topic Playlist (connects to 16:9 guide!)
    pl_id = OFFICIAL_PLAYLIST_BY_DIV.get(div.upper(), "")
    playlist_linked_ok = False
    if pl_id and vid:
        try:
            pl_payload = {
                "snippet": {
                    "playlistId": pl_id,
                    "resourceId": {"kind": "youtube#video", "videoId": vid},
                }
            }
            pl_req = urllib.request.Request(
                "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet",
                data=json.dumps(pl_payload, ensure_ascii=False).encode("utf-8"),
                method="POST",
                headers={"Authorization": f"Bearer {atok}", "Content-Type": "application/json; charset=UTF-8"},
            )
            with urllib.request.urlopen(pl_req, timeout=20) as plr:
                playlist_linked_ok = plr.status in (200, 201)
        except Exception as ple:
            print(f"  [YT PLAYLIST LINK WARN {div} {vid}->{pl_id}] {ple}", flush=True)

    # 5. Immediate public releases post the official topic-matched first comment right away via `commentThreads.insert`!
    #    Scheduled private videos (`privacyStatus='private'` + `publishAt`) defer cleanly to `backfill_missing_yt_first_comments()`.
    cmt_ok = False
    comment_id = ""
    comment_deferred = not immediate_public
    if immediate_public and vid and pinned_comment and pinned_comment.strip():
        try:
            time.sleep(2.0)
            cmt_payload = {
                "snippet": {
                    "videoId": vid,
                    "topLevelComment": {"snippet": {"textOriginal": pinned_comment.strip()[:1200]}},
                }
            }
            cmt_req = urllib.request.Request(
                "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
                data=json.dumps(cmt_payload, ensure_ascii=False).encode("utf-8"),
                method="POST",
                headers={"Authorization": f"Bearer {atok}", "Content-Type": "application/json; charset=UTF-8"},
            )
            with urllib.request.urlopen(cmt_req, timeout=20) as cmr:
                cm_json = json.loads(cmr.read().decode("utf-8"))
                comment_id = str(cm_json.get("id") or "")
                cmt_ok = bool(comment_id)
        except Exception as cme:
            print(f"  [YT IMMEDIATE FIRST COMMENT WARN {div} {vid}] {cme}", flush=True)

    return {
        "ok": True,
        "video_id": vid,
        "url": f"https://youtube.com/shorts/{vid}",
        "final_title": final_yt_title,
        "privacy_status": "public" if immediate_public else "private",
        "srt_ok": srt_ok,
        "playlist_linked_ok": playlist_linked_ok,
        "official_playlist_id": pl_id,
        "comment_ok": cmt_ok,
        "comment_id": comment_id,
        "comment_deferred_until_public": comment_deferred,
    }


# 2026-12-08 Chairman 20:00 KST Repair #1 (Post-Publish Comment Sweep):
# - Shorts (`<= 61s`): Do NOT spam non-clickable raw URLs, DO post topic_id-matched 1/2 interactive question
#   + free calculator/lounge pointer right after `publishAt` transitions `private -> public`!
# - Long-Form (`> 61s`): Post clickable `/go/yt` bridge comment.
# - Always emit YouTube Studio 1-tap pin URL (`https://studio.youtube.com/video/{vid}/comments`).
YT_SHORTS_LINK_COMMENT_ENABLED = False
YT_SHORTS_ENGAGEMENT_COMMENT_ENABLED = True


def _iso_dur_to_seconds(iso_dur: str) -> int:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", str(iso_dur or "").strip())
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def backfill_missing_yt_first_comments(
    divs: List[str],
    hist: Dict[str, Any],
    dry_run: bool = False,
    max_per_div: int = 35,
) -> Dict[str, Any]:
    """
    Post-Publish Comment Sweep (2026-12-08 Repair #1):
      - Scans latest `max_per_div` uploads + ledger `uploads` where `privacyStatus == 'public'`
        and own-channel top-level comments == 0 (resolves `publishAt` private upload 403!).
      - Shorts (`<= 61s`): posts topic_id-matched 1/2 interactive question + free tool/lounge pointer
        (zero non-clickable raw URL spam!) via `topic_bundle_guard.build_post_publish_short_first_comment`.
      - Long-Form (`> 61s`): posts clickable `/go/yt` bridge comment.
      - Returns `studio_pin_urls` (`https://studio.youtube.com/video/{vid}/comments`) for daily briefing / Telegram!
    """
    from topic_bundle_guard import build_post_publish_short_first_comment

    commented_map: Dict[str, str] = hist.setdefault("yt_commented_vids", {})
    upload_meta_by_vid: Dict[str, Dict[str, Any]] = {
        str(u.get("yt_video_id") or "").strip(): u
        for u in (hist.get("uploads") or [])
        if isinstance(u, dict) and str(u.get("yt_video_id") or "").strip()
    }
    posted: List[Dict[str, Any]] = []
    studio_pin_urls: List[str] = []
    errors: List[str] = []
    doy = dt.datetime.now(KST).timetuple().tm_yday

    for div in divs:
        div_u = div.upper().strip()
        atok = _refresh_yt_token(div_u)
        if not atok:
            continue
        try:
            with urllib.request.urlopen(
                urllib.request.Request(
                    "https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true",
                    headers={"Authorization": f"Bearer {atok}"},
                ),
                timeout=20,
            ) as cr:
                ch_items = json.loads(cr.read().decode("utf-8")).get("items") or []
            if not ch_items:
                continue
            ch_id = assert_allowed_yt_channel(div_u, str(ch_items[0].get("id") or ""))
            upl_pl = str((ch_items[0].get("contentDetails") or {}).get("relatedPlaylists", {}).get("uploads") or "")
            if not upl_pl:
                continue
            with urllib.request.urlopen(
                urllib.request.Request(
                    f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults={min(50, int(max_per_div))}&playlistId={upl_pl}",
                    headers={"Authorization": f"Bearer {atok}"},
                ),
                timeout=20,
            ) as pr:
                vids = [it["contentDetails"]["videoId"] for it in (json.loads(pr.read().decode("utf-8")).get("items") or []) if it.get("contentDetails", {}).get("videoId")]
            seen_v = set(vids)
            for u in reversed(hist.get("uploads", [])):
                if str(u.get("div") or "").upper() != div_u:
                    continue
                uvid = str(u.get("yt_video_id") or "").strip()
                if uvid and uvid not in seen_v and uvid not in commented_map and not u.get("yt_comment_ok"):
                    vids.append(uvid)
                    seen_v.add(uvid)
                    if len(vids) >= 50:
                        break
            if not vids:
                continue
            with urllib.request.urlopen(
                urllib.request.Request(
                    f"https://www.googleapis.com/youtube/v3/videos?part=snippet,contentDetails,status,statistics&id={','.join(vids[:50])}",
                    headers={"Authorization": f"Bearer {atok}"},
                ),
                timeout=20,
            ) as vr:
                v_items = json.loads(vr.read().decode("utf-8")).get("items") or []

            _go_hosts = {
                "TOM": "truthofmarket.com",
                "KFG": "kisfitglobal.com",
                "GBA": "getbreakai.com",
                "HERO": "paradise-hero.com",
                "KFK": "kidsfit.co.kr",
            }
            for idx, it in enumerate(v_items):
                vid = str(it.get("id") or "")
                priv = str((it.get("status") or {}).get("privacyStatus") or "")
                cmt_cnt = int((it.get("statistics") or {}).get("commentCount") or 0)
                dur_sec = _iso_dur_to_seconds(str((it.get("contentDetails") or {}).get("duration") or ""))
                if not vid or priv != "public":
                    continue
                prev_mark = str(commented_map.get(vid) or "")
                if prev_mark and prev_mark != "skipped_shorts_nonclickable_link_comment_off":
                    continue
                is_short = (0 < dur_sec <= 61)
                if is_short and (not YT_SHORTS_ENGAGEMENT_COMMENT_ENABLED):
                    continue
                if cmt_cnt > 0:
                    owner_already_commented = False
                    try:
                        with urllib.request.urlopen(
                            urllib.request.Request(
                                f"https://www.googleapis.com/youtube/v3/commentThreads?part=snippet&videoId={vid}&maxResults=20",
                                headers={"Authorization": f"Bearer {atok}"},
                            ),
                            timeout=15,
                        ) as thr:
                            th_items = json.loads(thr.read().decode("utf-8")).get("items") or []
                        for th in th_items:
                            tlc = ((th.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
                            author_ch = str((tlc.get("authorChannelId") or {}).get("value") or "")
                            txt_orig = str(tlc.get("textOriginal") or "")
                            if author_ch == ch_id or f"{_go_hosts[div_u]}/go/" in txt_orig:
                                owner_already_commented = True
                                break
                    except Exception:
                        owner_already_commented = True
                    if owner_already_commented:
                        commented_map[vid] = "existing_owner_comment"
                        for u in hist.get("uploads", []):
                            if u.get("yt_video_id") == vid:
                                u["yt_comment_ok"] = True
                        continue

                sn_v = it.get("snippet") or {}
                v_title = str(sn_v.get("title") or "")
                v_desc = str(sn_v.get("description") or "")
                u_meta = upload_meta_by_vid.get(vid) or {}
                v_tid = str(u_meta.get("topic_id") or "")
                if is_short:
                    cmt_text = build_post_publish_short_first_comment(
                        div_u, v_tid, v_title, body=v_desc
                    )
                else:
                    go_url = f"https://{_go_hosts[div_u]}/go/yt"
                    cmt_text = build_clean_social_comment(div_u, index_seed=doy + idx, go_url_override=go_url)
                ok_c, c_errs = check_promo_hard_gate(div_u, cmt_text, surface="youtube_comment")
                if not ok_c:
                    errors.append(f"{div_u}:{vid}:hard_gate:{c_errs}")
                    continue
                pin_url = f"https://studio.youtube.com/video/{vid}/comments"
                if dry_run:
                    posted.append({"div": div_u, "video_id": vid, "is_short": is_short, "studio_pin_url": pin_url, "comment_preview": cmt_text[:120], "dry_run": True})
                    studio_pin_urls.append(f"{div_u} {vid}: {pin_url}")
                    continue
                payload = json.dumps(
                    {"snippet": {"channelId": ch_id, "videoId": vid, "topLevelComment": {"snippet": {"textOriginal": cmt_text}}}},
                    ensure_ascii=False,
                ).encode("utf-8")
                treq = urllib.request.Request(
                    "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
                    data=payload,
                    method="POST",
                    headers={"Authorization": f"Bearer {atok}", "Content-Type": "application/json"},
                )
                try:
                    with urllib.request.urlopen(treq, timeout=25) as tr:
                        if tr.status in (200, 201):
                            tbody = json.loads(tr.read().decode("utf-8", errors="replace"))
                            commented_map[vid] = dt.datetime.now(KST).isoformat()
                            for u in hist.get("uploads", []):
                                if u.get("yt_video_id") == vid:
                                    u["yt_comment_ok"] = True
                            posted.append({"div": div_u, "video_id": vid, "comment_id": tbody.get("id"), "is_short": is_short, "studio_pin_url": pin_url, "ok": True})
                            studio_pin_urls.append(f"{div_u} {vid}: {pin_url}")
                except urllib.error.HTTPError as he:
                    errors.append(f"{div_u}:{vid}:HTTP_{he.code}")
                    if he.code == 403:
                        try:
                            ebody = he.read().decode("utf-8", errors="ignore")
                            if "commentsDisabled" in ebody:
                                commented_map[vid] = "comments_disabled_skip"
                        except Exception:
                            pass
                    continue
                except Exception as ve:
                    errors.append(f"{div_u}:{vid}:{type(ve).__name__}:{str(ve)[:80]}")
                    continue
        except Exception as exc:
            errors.append(f"{div_u}:{type(exc).__name__}:{str(exc)[:120]}")

    if len(commented_map) > 500:
        for old_k in list(commented_map.keys())[:-500]:
            commented_map.pop(old_k, None)
    if (not dry_run) and studio_pin_urls:
        send_hq_telegram_alert(
            "[Post-Publish Comment Sweep · YouTube Studio 원탭 고정]\n"
            + "\n".join(f"📌 {ln}" for ln in studio_pin_urls[:10])
        )
    return {
        "ok": len(errors) == 0,
        "posted_count": len(posted),
        "posted": posted,
        "studio_pin_urls": studio_pin_urls,
        "errors": errors,
    }


def send_hq_telegram_alert(text: str) -> None:
    btok = os.getenv("HQ_TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.getenv("HQ_TELEGRAM_CHAT_ID", "").strip()
    if not (btok and cid):
        return
    try:
        data = urllib.parse.urlencode({"chat_id": cid, "text": text[:3900]}).encode("utf-8")
        req = urllib.request.Request(f"https://api.telegram.org/bot{btok}/sendMessage", data=data, method="POST")
        urllib.request.urlopen(req, timeout=12).read()
    except Exception:
        pass


# ==============================================================================
# Pillar 1 (2026-12-04 Plan B): Dynamic 1080x1920 High-Contrast IG Reels Cover
# Eliminates 5-day identical thumbnail repetition via per-episode palette/layout
# variation, verified live/historical metric pill, concise 4-6 word hook, and
# zero-tofu CJK/Latin typography strictly framed inside the 1080x1080 grid zone!
# ==============================================================================
_COVER_EMOJI_STRIP_RE = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\uFE0F□]")
_COVER_HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")

_COVER_PALETTES: Dict[str, List[Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]]] = {
    # (bg_top, bg_bot, card_bg, ink_rgb, accent_rgb)
    "TOM": [
        ((10, 26, 20), (16, 40, 31), (18, 36, 29), (248, 246, 238), (212, 175, 85)),
        ((12, 20, 36), (20, 33, 56), (20, 31, 50), (246, 248, 252), (226, 188, 98)),
        ((24, 19, 16), (40, 31, 24), (34, 27, 22), (250, 245, 236), (216, 169, 78)),
        ((10, 30, 34), (16, 46, 52), (16, 39, 44), (244, 250, 250), (232, 196, 108)),
        ((16, 22, 19), (28, 38, 33), (24, 34, 29), (248, 247, 240), (204, 168, 84)),
        ((18, 20, 28), (30, 34, 48), (26, 30, 42), (247, 248, 252), (222, 182, 92)),
    ],
    "GBA": [
        ((11, 25, 21), (18, 41, 34), (19, 36, 30), (250, 247, 240), (218, 180, 88)),
        ((14, 22, 38), (24, 37, 60), (21, 33, 52), (246, 248, 252), (230, 190, 96)),
        ((26, 20, 18), (44, 33, 28), (36, 28, 24), (252, 246, 238), (222, 175, 82)),
        ((12, 30, 32), (19, 47, 50), (18, 40, 43), (245, 250, 250), (235, 198, 110)),
        ((17, 23, 20), (30, 40, 35), (25, 35, 30), (249, 248, 241), (208, 172, 86)),
        ((20, 18, 28), (35, 31, 48), (29, 26, 40), (248, 247, 252), (226, 184, 94)),
    ],
    "KFG": [
        ((250, 247, 242), (241, 235, 224), (255, 254, 251), (24, 38, 32), (27, 67, 50)),
        ((241, 247, 243), (228, 239, 232), (255, 255, 253), (20, 38, 30), (32, 92, 66)),
        ((248, 243, 234), (239, 229, 214), (255, 253, 249), (32, 34, 28), (140, 74, 39)),
        ((243, 246, 240), (231, 238, 226), (254, 255, 252), (22, 37, 29), (45, 106, 79)),
        ((251, 244, 238), (243, 232, 222), (255, 253, 250), (34, 30, 28), (27, 67, 50)),
        ((245, 243, 238), (234, 230, 221), (255, 254, 252), (24, 34, 32), (38, 86, 66)),
    ],
    "KFK": [
        ((250, 247, 242), (241, 235, 224), (255, 254, 251), (24, 38, 32), (27, 67, 50)),
        ((241, 247, 243), (228, 239, 232), (255, 255, 253), (20, 38, 30), (32, 92, 66)),
        ((248, 243, 234), (239, 229, 214), (255, 253, 249), (32, 34, 28), (140, 74, 39)),
        ((243, 246, 240), (231, 238, 226), (254, 255, 252), (22, 37, 29), (45, 106, 79)),
        ((251, 244, 238), (243, 232, 222), (255, 253, 250), (34, 30, 28), (27, 67, 50)),
        ((245, 243, 238), (234, 230, 221), (255, 254, 252), (24, 34, 32), (38, 86, 66)),
    ],
    "HERO": [
        ((13, 36, 28), (22, 56, 43), (18, 46, 36), (255, 250, 238), (236, 194, 88)),
        ((29, 22, 16), (48, 36, 24), (40, 30, 21), (255, 249, 236), (242, 200, 96)),
        ((38, 18, 24), (60, 28, 36), (48, 23, 30), (255, 248, 238), (238, 196, 98)),
        ((19, 26, 44), (30, 41, 68), (25, 34, 56), (252, 250, 244), (240, 202, 104)),
        ((16, 38, 32), (26, 58, 49), (22, 49, 41), (255, 250, 240), (232, 190, 84)),
        ((31, 25, 18), (50, 40, 28), (42, 33, 24), (255, 248, 234), (244, 204, 102)),
    ],
}

_COVER_BRAND_HEADER: Dict[str, str] = {
    "TOM": "Truth of Market",
    "KFG": "KISFIT Growth Studio",
    "GBA": "GetBreakAI · 新NISA統計",
    "HERO": "백운호 영웅라디오",
    "KFK": "키즈핏 성장 스튜디오",
}

_COVER_SAFE_FALLBACK_HOOK: Dict[str, str] = {
    "TOM": "25-Year SMH x XLV Math",
    "KFG": "30-Second US CDC Pace Check",
    "GBA": "新NISA 25年バランス統計",
    "HERO": "백운호 무료 트로트 라디오",
    "KFK": "1분 무료 질병관리청 예상키 확인",
}


def _pick_cover_metric_badge(
    div_u: str,
    episode_seed: int,
    slot_id: str,
    smh_fg_meta: Optional[Dict[str, Any]] = None,
) -> str:
    idx = abs(int(episode_seed)) + (1 if str(slot_id).upper() == "SLOT_B" else 0)
    sc = (smh_fg_meta or {}).get("smh_fg_score")
    dd = str((smh_fg_meta or {}).get("smh_fg_dd52w") or "").strip()
    sc_txt = f"{float(sc):.1f}".rstrip("0").rstrip(".") if sc is not None else ""

    if div_u == "TOM":
        pool = [
            "401(k) 5-Yr Crash Math",
            "17mo vs 56mo Recovery",
            "$2,400 IRMAA Tax Cliff",
            "24-Month SGOV Buffer",
            "0.01% Cash Sweep Drag",
        ]
        return pool[idx % len(pool)]
    if div_u == "GBA":
        pool = [
            "新NISA 25年統計",
            "17ヶ月 vs 56ヶ月回復",
            "新NISA 1,800万円統計",
            "国債24ヶ月クッション",
            "2000-2025 公開データ",
        ]
        return pool[idx % len(pool)]
    if div_u == "KFG":
        pool = [
            "±3.3 in Parent Gap",
            "US CDC Age Percentile",
            "(Dad+Mom ± 5\") ÷ 2",
            "2.2 in/yr US CDC",
            "30-Sec Free Studio",
        ]
        return pool[idx % len(pool)]
    if div_u == "KFK":
        pool = [
            "연 5~6cm 질병관리청 기준",
            "연 4cm 미만 점검 신호",
            "뼈나이 시차 보정 확인",
            "1분 무료 성장 시계",
            "초등 골든타임 체크",
        ]
        return pool[idx % len(pool)]
    pool = [
        "백운호 6곡 무료 라디오",
        "금요일 저녁 6시 사연 라디오",
        "아침 안부 꽃카드 무료",
        "AI 가상가수 백운호",
    ]
    return pool[idx % len(pool)]


def _extract_cover_hook_text(div_u: str, lang: str, raw_title: str) -> str:
    txt = _COVER_EMOJI_STRIP_RE.sub("", str(raw_title or ""))
    txt = re.sub(r"https?://\S+|#\S+", "", txt)
    txt = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", txt)
    txt = txt.replace("—", " ").replace("–", "-").replace("➔", "→")
    # Take the most punchy clause before a pipe if present
    if "｜" in txt:
        parts = [p.strip() for p in txt.split("｜") if p.strip()]
        txt = parts[0] if (parts and len(parts[0]) >= 6) else " ".join(parts[:2])
    elif "|" in txt:
        parts = [p.strip() for p in txt.split("|") if p.strip()]
        txt = parts[0] if (parts and len(parts[0]) >= 8) else " ".join(parts[:2])
    txt = re.sub(r"\s+", " ", txt).strip(" -:|·•")
    if lang == "en":
        words = txt.split(" ")
        if len(words) > 6:
            txt = " ".join(words[:6]).rstrip(",;:-")
        if len(txt) > 46:
            txt = " ".join(txt[:46].split(" ")[:-1]).strip() or txt[:44]
        _en_dangling = {
            "by", "to", "of", "in", "on", "for", "with", "from", "at",
            "the", "a", "an", "vs", "or", "and", "can", "is", "are", "that", "as",
        }
        w_parts = txt.split(" ")
        while len(w_parts) > 3 and w_parts[-1].lower().rstrip(",;:-") in _en_dangling:
            w_parts.pop()
        txt = " ".join(w_parts).rstrip(",;:-")
    else:
        if len(txt) > 26:
            txt = txt[:26].strip(" ,·|")
    if not txt or len(txt) < 4:
        return _COVER_SAFE_FALLBACK_HOOK.get(div_u, "Free Data Check")
    if div_u in ("TOM", "KFG", "GBA") and _COVER_HANGUL_RE.search(txt):
        return _COVER_SAFE_FALLBACK_HOOK[div_u]
    return txt


def _wrap_cover_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_w: int,
    max_lines: int = 3,
) -> List[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    if (draw.textbbox((0, 0), clean, font=font)[2] - draw.textbbox((0, 0), clean, font=font)[0]) <= max_w:
        return [clean]
    if " " in clean and len(clean.split(" ")) >= 2:
        words = clean.split(" ")
        lines: List[str] = []
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip() if cur else w
            bb = draw.textbbox((0, 0), cand, font=font)
            if (bb[2] - bb[0]) <= max_w:
                cur = cand
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines[:max_lines]
    # Natural CJK punctuation break (e.g. `米国半導体・恐怖指数6.7` -> `米国半導体` / `恐怖指数6.7`)
    for sep in ("・", "、", "：", "？", "！"):
        if sep in clean:
            chunks = [c.strip() for c in clean.split(sep) if c.strip()]
            if 2 <= len(chunks) <= max_lines and all(
                (draw.textbbox((0, 0), c, font=font)[2] - draw.textbbox((0, 0), c, font=font)[0]) <= max_w
                for c in chunks
            ):
                return chunks
    # Continuous CJK wrapping by pixel width
    lines = []
    cur = ""
    for ch in clean:
        cand = cur + ch
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def _extract_cover_broll_bg_image(bg_video_path: Optional[Path], width: int = 1080, height: int = 1920) -> Optional[Image.Image]:
    """Extracts a raw full-bleed natural-light frame at 0.3s from `bg_video_path` via FFmpeg (-threads 2)."""
    if not bg_video_path:
        return None
    vp = Path(bg_video_path)
    if not vp.exists() or vp.stat().st_size < 2048:
        return None
    try:
        import tempfile as _tf
        from zero_ai_video_composer import _get_ffmpeg as _zvc_get_ffmpeg  # noqa: E402
        ffmpeg = _zvc_get_ffmpeg()
        with _tf.TemporaryDirectory(prefix="dc_cov_") as td:
            frame_png = Path(td) / "frame_03s.png"
            cmd = [
                ffmpeg, "-y", "-threads", "2",
                "-ss", "0.30", "-i", str(vp),
                "-frames:v", "1",
                "-vf", f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}",
                str(frame_png),
            ]
            r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            if r.returncode == 0 and frame_png.exists() and frame_png.stat().st_size > 1000:
                with Image.open(frame_png) as im:
                    return im.convert("RGB").copy()
    except Exception:
        return None
    return None


def _build_cover_1line_title(div_u: str, lang: str, raw_title: str) -> str:
    """
    Standing Directive #68 Option 2 (Chairman 2026-12-07 07:59 KST):
    Builds ONE crisp Instagram-native title line:
      - KO / JA: 10~15 characters (<= 15 chars, zero clickbait-warning-prefix/URLs/hashtags).
      - EN: 4~6 words (<= 6 words, Zero-Hangul, zero URLs/hashtags).
    """
    txt = _COVER_EMOJI_STRIP_RE.sub("", str(raw_title or ""))
    txt = re.sub(r"https?://\S+|#\S+", "", txt)
    txt = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", txt)
    txt = txt.replace("—", " ").replace("–", "-").replace("➔", "→").replace("｜", " ").replace("|", " ")
    txt = re.sub(r"\s+", " ", txt).strip(" -:|·•,、。")
    if (not txt or len(txt) < 4) or (div_u in ("TOM", "KFG", "GBA") and _COVER_HANGUL_RE.search(txt)):
        txt = _COVER_SAFE_FALLBACK_HOOK.get(div_u, "Free Data Check")

    if lang == "en":
        words = [w for w in txt.split(" ") if w][:6]
        _en_dangling = {"by", "to", "of", "in", "on", "for", "with", "from", "at", "the", "a", "an", "or", "and", "is", "are", "that"}
        while len(words) > 4 and words[-1].lower().rstrip(",;:-") in _en_dangling:
            words.pop()
        line = " ".join(words).rstrip(",;:-")
        return line[:42].strip() or _COVER_SAFE_FALLBACK_HOOK.get(div_u, "Free Data Check")

    # Korean / Japanese: keep one natural 10~15 char phrase
    if "、" in txt or "," in txt:
        first_clause = re.split(r"[、,]", txt)[0].strip()
        if 7 <= len(first_clause) <= 15:
            return first_clause
    if lang == "ko" and " " in txt:
        out = ""
        for w in txt.split(" "):
            cand = f"{out} {w}".strip() if out else w
            if len(cand) <= 15:
                out = cand
            else:
                break
        if len(out) >= 6:
            return out.rstrip(",;:-")
    compact = (txt.replace(" ", "") if lang == "ja" else txt).strip()
    return compact[:15].rstrip(" ,、·-:")


def render_dynamic_reel_cover_png(
    div: str,
    title: str,
    out_png: Path,
    episode_seed: int = 0,
    slot_id: str = "SLOT_A",
    date_str: str = "",
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    hook_override: str = "",
    bg_video_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Standing Directive #68 Option 2 (Chairman 2026-12-07 07:59 KST Final Lock):
    『자연 실사 원본 + 어두운 막 0% + 가벼운 흰 글씨 1줄(부드러운 그림자만)』
      - Background: Untouched full-bleed natural-light B-roll frame extracted at `0.3s` from
        `bg_video_path` (0% dark full-frame scrim, 0% card borders, 0% pill badges, 0% domain box).
      - Typography: ONE crisp white bold Gothic line centered cleanly inside the `1080x1080`
        profile grid safe zone (`Y=880..1020`, KO/JA <=15 chars, EN <=6 words) with soft
        multi-pass drop shadow ONLY (ZERO background box, ZERO scrim, ZERO `□`, Zero-Hangul EN/JA).
    """
    from PIL import ImageFilter  # noqa: E402

    div_u = div.upper()
    lang = DIV_LANG_MAP.get(div_u, "en")
    palettes = _COVER_PALETTES.get(div_u, _COVER_PALETTES["TOM"])
    seed_eff = abs(int(episode_seed)) + (3 if str(slot_id).upper() == "SLOT_B" else 0)
    palette_idx = seed_eff % len(palettes)
    bg_top, bg_bot, _, _, _ = palettes[palette_idx]

    hook_line = _build_cover_1line_title(div_u, lang, hook_override or title)
    ok_gate, _ = check_promo_hard_gate(div_u, hook_line, surface="youtube_title")
    if (not ok_gate) or (div_u in ("TOM", "KFG", "GBA") and _COVER_HANGUL_RE.search(hook_line)):
        hook_line = _build_cover_1line_title(div_u, lang, _COVER_SAFE_FALLBACK_HOOK.get(div_u, "Free Data Check"))
    hook_line = hook_line.replace("□", "").strip()

    W, H = 1080, 1920
    bg_img = _extract_cover_broll_bg_image(bg_video_path, width=W, height=H)
    if bg_img is not None:
        base_rgba = bg_img.convert("RGBA")
        bg_mode = "live_broll_frame"
    else:
        bg_mode = "editorial_gradient"
        base_rgb = Image.new("RGB", (W, H), bg_top)
        bdraw = ImageDraw.Draw(base_rgb)
        for y in range(0, H, 4):
            t = y / float(H - 1)
            col = (
                int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t),
                int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t),
                int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t),
            )
            bdraw.rectangle([0, y, W, min(H, y + 4)], fill=col)
        base_rgba = base_rgb.convert("RGBA")

    # ZERO full-frame dark scrim (Option 2: preserve 100% raw natural photo light & texture!)
    # Fit 1 crisp white line cleanly within 900px inside center safe zone (`Y=880..1020`, center Y=950)
    # Standing Directive #70: Zero horizontal text clipping on IG 9:16 & 1:1 profile crop.
    text_max_w = 900
    h_sz = 72 if lang != "en" else 66
    probe_draw = ImageDraw.Draw(base_rgba)
    f_hook = _pick_lang_font(lang, h_sz)
    while h_sz > 34:
        f_hook = _pick_lang_font(lang, h_sz)
        lbb = probe_draw.textbbox((0, 0), hook_line, font=f_hook)
        if (lbb[2] - lbb[0]) <= text_max_w:
            break
        h_sz -= 2

    lbb = probe_draw.textbbox((0, 0), hook_line, font=f_hook)
    lw = lbb[2] - lbb[0]
    lh = lbb[3] - lbb[1]
    lx = max(60, (W - lw) // 2)
    y_center = 950  # Strictly inside center `Y=880..1020` of `1080x1080` grid safe zone!
    ty = max(880, min(1020 - lh, y_center - lh // 2)) - lbb[1]

    # Soft multi-pass drop shadow ONLY (no box, no full-frame scrim!)
    shadow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    for dx, dy, alpha in ((0, 6, 175), (0, 2, 145), (-2, 4, 115), (2, 4, 115)):
        sdraw.text((lx + dx, ty + dy), hook_line, font=f_hook, fill=(0, 0, 0, alpha))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=6))

    text_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(text_layer)
    tdraw.text((lx, ty + 2), hook_line, font=f_hook, fill=(0, 0, 0, 120))
    tdraw.text((lx, ty), hook_line, font=f_hook, fill=(255, 255, 255, 255))

    composed = Image.alpha_composite(Image.alpha_composite(base_rgba, shadow_layer), text_layer)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    composed.convert("RGB").save(out_png, format="PNG", optimize=True)
    return {
        "png_path": str(out_png),
        "width": W,
        "height": H,
        "div": div_u,
        "lang": lang,
        "hook_text": hook_line,
        "hook_lines": [hook_line],
        "font_size": h_sz,
        "text_width": lw,
        "horizontal_clip": bool(lx < 60 or (lx + lw) > (W - 60)),
        "text_y": y_center,
        "bg_mode": bg_mode,
        "cover_style": "option2_raw_photo_1line_shadow_only",
        "scrim_alpha": 0,
        "metric_badge": "",
        "palette_idx": palette_idx,
        "layout_variant": 0,
        "cover_text_all": hook_line,
    }


def publish_instagram_reel_via_r2(
    div: str,
    mp4_path: Path,
    caption: str,
    ascii_key: str,
    hist: Optional[Dict[str, Any]] = None,
    cover_png_path: Optional[Path] = None,
    cover_ascii_key: str = "",
    ab_track: str = "",
    now_kst_override: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    div_u = str(div or "").upper().strip()
    # HQ Directive #45 Surgery C: 48-hour IG reset cooldown on TOM / KFG / GBA until 2026-12-06 19:00 KST
    ok_48h, reason_48h = check_ig_reset_48h_cooldown(div_u, now_kst=now_kst_override)
    if not ok_48h:
        return {"ok": False, "skipped": reason_48h}
    # HQ Directive #45 Surgery C: Flow Cinematic B-roll ONLY on IG for TOM / KFG / GBA (no raw UI-recording Reels!)
    if div_u in IG_FLOW_BROLL_ONLY_DIVS and str(ab_track or "").strip().lower() == "slot_a_realui":
        return {"ok": False, "skipped": f"directive45_ig_flow_broll_only_for_{div_u}"}

    raw_tok = os.getenv(f"IG_ACCESS_TOKEN_{div_u}", "")
    ig_uid = (os.getenv(f"IG_USER_ID_{div_u}", "") or ALLOWED_IG_ACCOUNTS.get(div_u, {}).get("ig_user_id", "")).strip()
    try:
        ig_uid = assert_allowed_ig_target(div, ig_uid)
    except OutboundAllowlistError as oe:
        return {"ok": False, "blocked_by_allowlist": str(oe)}
    tinfo = sanitize_and_classify_ig_token(raw_tok)
    if not tinfo["ok"]:
        return {"ok": False, "skipped": f"invalid_ig_token:{tinfo['reason']}"}
    ig_tok = str(tinfo["token"])

    # Meta 4-Rule Safety: respect 12h automatic OAuthException cooldown & 8h same-account minimum gap!
    now_ts = time.time()
    if hist is not None:
        cool_until = float((hist.get("ig_cooldown_until") or {}).get(div, 0) or 0)
        if cool_until > now_ts:
            return {"ok": False, "skipped": f"meta_12h_cooldown_active(rem={int((cool_until - now_ts)/60)}m)"}
        last_pub = float((hist.get("ig_last_publish_ts") or {}).get(div, 0) or 0)
        if last_pub and (now_ts - last_pub) < 8 * 3600:
            return {"ok": False, "skipped": f"meta_8h_gap_guard(elapsed={int((now_ts - last_pub)/60)}m)"}

    # Live cross-system Meta cap guard (prevents local PC daemon + GHA from ever exceeding 2/day or <8h gap!)
    try:
        mreq = urllib.request.Request(
            f"https://graph.facebook.com/v21.0/{ig_uid}/media?fields=id,timestamp&limit=5&access_token={urllib.parse.quote(ig_tok)}"
        )
        with urllib.request.urlopen(mreq, timeout=15) as mr:
            recent = json.loads(mr.read().decode("utf-8")).get("data") or []
        now_utc = dt.datetime.now(dt.timezone.utc)
        last24 = 0
        min_age_sec: Optional[float] = None
        recent_media_id: Optional[str] = None
        for item in recent:
            ts_str = str(item.get("timestamp") or "")
            if not ts_str:
                continue
            pub_dt = dt.datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            age_sec = (now_utc - pub_dt).total_seconds()
            if recent_media_id is None and item.get("id"):
                recent_media_id = str(item.get("id"))
            if min_age_sec is None or age_sec < min_age_sec:
                min_age_sec = age_sec
            if age_sec < 24 * 3600:
                last24 += 1
        if min_age_sec is not None and min_age_sec < 7.5 * 3600:
            return {
                "ok": False,
                "skipped": f"meta_live_8h_gap_guard(age={int(min_age_sec/60)}m)",
                "live_recent_media_id": recent_media_id,
                "live_count_24h": last24,
            }
        if last24 >= 2:
            return {
                "ok": False,
                "skipped": f"meta_live_2per24h_cap(count={last24})",
                "live_recent_media_id": recent_media_id,
                "live_count_24h": last24,
            }
    except Exception:
        pass

    video_url = stage_reel_to_cloudflare_r2(mp4_path, ascii_key)
    if not video_url:
        return {"ok": False, "error": "r2_staging_failed"}

    # Pillar 1: Stage dynamic 1080x1920 PNG cover to R2 -> pass `cover_url` (safe fallback to `thumb_offset=500`)
    cover_url: Optional[str] = None
    used_cover_key: Optional[str] = None
    if cover_png_path is not None and Path(cover_png_path).exists() and cover_ascii_key:
        try:
            cover_url = stage_asset_to_cloudflare_r2(Path(cover_png_path), cover_ascii_key, content_type="image/png")
            if cover_url:
                used_cover_key = re.sub(r"[^A-Za-z0-9._/-]", "_", cover_ascii_key)
        except Exception:
            cover_url = None

    create_params: Dict[str, str] = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption[:2100],
        "is_ai_generated": "true",
        "access_token": ig_tok,
    }
    if cover_url:
        create_params["cover_url"] = cover_url
    else:
        create_params["thumb_offset"] = "500"

    try:
        try:
            req = urllib.request.Request(
                f"https://graph.facebook.com/v22.0/{ig_uid}/media",
                data=urllib.parse.urlencode(create_params).encode("utf-8"),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                cid = json.loads(r.read().decode("utf-8")).get("id")
        except urllib.error.HTTPError as e_cov:
            cov_body = e_cov.read().decode("utf-8", errors="replace")[:260]
            # Fail-Safe: if Meta rejects ONLY `is_ai_generated` with #100, log and retry once without it (avoid 12h cooldown)
            if e_cov.code == 400 and "100" in cov_body and "is_ai_generated" in cov_body.lower():
                print(f"[{div}] [IG_AI_LABEL_PARAM_REJECTED] reels retrying without is_ai_generated: {cov_body}", flush=True)
                no_ai_params = {k: v for k, v in create_params.items() if k != "is_ai_generated"}
                req_no_ai = urllib.request.Request(
                    f"https://graph.facebook.com/v22.0/{ig_uid}/media",
                    data=urllib.parse.urlencode(no_ai_params).encode("utf-8"),
                    method="POST",
                )
                with urllib.request.urlopen(req_no_ai, timeout=30) as r_na:
                    cid = json.loads(r_na.read().decode("utf-8")).get("id")
            # If Graph API specifically rejected cover_url (transient fetch/format issue), retry cleanly once with thumb_offset=500!
            elif cover_url and e_cov.code == 400 and ("cover" in cov_body.lower() or "image" in cov_body.lower() or "url" in cov_body.lower()):
                cover_url = None
                used_cover_key = None
                fb_params = {
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": caption[:2100],
                    "thumb_offset": "500",
                    "is_ai_generated": "true",
                    "access_token": ig_tok,
                }
                req_fb = urllib.request.Request(
                    f"https://graph.facebook.com/v22.0/{ig_uid}/media",
                    data=urllib.parse.urlencode(fb_params).encode("utf-8"),
                    method="POST",
                )
                with urllib.request.urlopen(req_fb, timeout=30) as r_fb:
                    cid = json.loads(r_fb.read().decode("utf-8")).get("id")
            else:
                if hist is not None and ("OAuthException" in cov_body or e_cov.code in (400, 401, 403)):
                    hist.setdefault("ig_cooldown_until", {})[div] = time.time() + 12 * 3600
                return {"ok": False, "http_error": e_cov.code, "body": cov_body}
        if not cid:
            return {"ok": False, "error": "no_container_id"}
        # Poll container processing cleanly up to 90s instead of blind sleep
        status_code = "IN_PROGRESS"
        for _ in range(18):
            time.sleep(5)
            sreq = urllib.request.Request(
                f"https://graph.facebook.com/v22.0/{cid}?fields=status_code&access_token={urllib.parse.quote(ig_tok)}"
            )
            with urllib.request.urlopen(sreq, timeout=20) as sr:
                status_code = str(json.loads(sr.read().decode("utf-8")).get("status_code", ""))
            if status_code == "FINISHED":
                break
            if status_code in ("ERROR", "EXPIRED"):
                return {"ok": False, "error": f"ig_container_{status_code}"}
        if status_code != "FINISHED":
            return {"ok": False, "error": f"ig_container_timeout({status_code})"}
        pub_qs = urllib.parse.urlencode({"creation_id": cid, "access_token": ig_tok}).encode("utf-8")
        preq = urllib.request.Request(f"https://graph.facebook.com/v22.0/{ig_uid}/media_publish", data=pub_qs, method="POST")
        with urllib.request.urlopen(preq, timeout=30) as pr:
            mid = json.loads(pr.read().decode("utf-8")).get("id")
        if hist is not None:
            hist.setdefault("ig_last_publish_ts", {})[div] = time.time()
        from caption_check import verify_ig_post_readback_graph_api
        readback_res = verify_ig_post_readback_graph_api(div, str(mid or ""), ig_tok)
        return {
            "ok": True,
            "media_id": mid,
            "r2_url": video_url,
            "cover_url": cover_url,
            "ig_cover_key": used_cover_key,
            "ig_thumb_mode": "dynamic_cover_url" if cover_url else "thumb_offset_500",
            "is_ai_generated": readback_res.get("is_ai_generated") if isinstance(readback_res, dict) else None,
            "graph_readback": readback_res,
        }
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:260]
        if hist is not None and ("OAuthException" in body or e.code in (400, 401, 403)):
            hist.setdefault("ig_cooldown_until", {})[div] = time.time() + 12 * 3600
        return {"ok": False, "http_error": e.code, "body": body}
    except Exception as e:
        return {"ok": False, "error": str(e)}


_SMH_FG_CACHE: Optional[Dict[str, Any]] = None


def _normalize_semi_overview_to_smh_fg(obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Normalizes `truthofmarket.com/data/semi_overview.json` into canonical `smh_fg` schema."""
    if not isinstance(obj, dict):
        return None
    raw_score = obj.get("fg_score") if obj.get("fg_score") is not None else obj.get("score")
    raw_date = str(obj.get("date") or obj.get("as_of_date") or "").strip()
    if raw_score is None or not raw_date:
        return None
    prices = dict(obj.get("prices") or {})
    if obj.get("smh_close") is not None:
        prices["SMH"] = obj.get("smh_close")
    if obj.get("xlv_close") is not None:
        prices["XLV"] = obj.get("xlv_close")
    if obj.get("qqq_close") is not None:
        prices["QQQ"] = obj.get("qqq_close")
    return {
        "as_of_date": raw_date,
        "score": float(raw_score),
        "zone_key": str(obj.get("regime_code") or obj.get("zone_key") or "neutral"),
        "label_en": str(obj.get("regime_en") or obj.get("label_en") or "Neutral"),
        "label_ja": str(obj.get("regime_jp") or obj.get("label_ja") or "中立"),
        "factors": obj.get("factors") or [],
        "prices": prices,
        "comparisons": obj.get("comparisons") or {},
        "smh_dd_pct": obj.get("smh_dd_pct"),
        "smh_rsi": obj.get("smh_rsi"),
        "vol_ann_pct": obj.get("vol_ann_pct"),
        "source": "truthofmarket_semi_overview",
    }


def fetch_live_smh_fg_snapshot(force_refresh: bool = False) -> Optional[Dict[str, Any]]:
    """
    Single SSOT Reader (Standing Directive #68):
      - Reads `https://truthofmarket.com/data/semi_overview.json?nocache=<ts>` FIRST as the
        unified canonical trading-day ledger for BOTH `TOM` and `GBA`, and compares against
        `smh_fg_latest.json` (live & local) — ALWAYS selecting the strictly newest `as_of_date`!
    """
    global _SMH_FG_CACHE
    if (not force_refresh) and _SMH_FG_CACHE is not None:
        return _SMH_FG_CACHE or None

    hdrs_base = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }
    candidates: List[Dict[str, Any]] = []
    ts_now = int(time.time())

    # 1. Primary canonical SSOT: truthofmarket.com/data/semi_overview.json (latest EOD for TOM & GBA)
    try:
        semi_url, semi_hdrs = enforce_internal_check_probe(
            f"https://truthofmarket.com/data/semi_overview.json?nocache={ts_now}",
            dict(hdrs_base),
        )
        with urllib.request.urlopen(urllib.request.Request(semi_url, headers=semi_hdrs), timeout=12) as r:
            norm = _normalize_semi_overview_to_smh_fg(json.loads(r.read().decode("utf-8")))
            if norm:
                candidates.append(norm)
    except Exception:
        pass

    # 2. Secondary live check: truthofmarket.com/data/smh_fg_latest.json
    try:
        smh_url, smh_hdrs = enforce_internal_check_probe(
            f"https://truthofmarket.com/data/smh_fg_latest.json?nocache={ts_now}",
            dict(hdrs_base),
        )
        with urllib.request.urlopen(urllib.request.Request(smh_url, headers=smh_hdrs), timeout=12) as r:
            live_obj = json.loads(r.read().decode("utf-8"))
            if isinstance(live_obj, dict) and live_obj.get("score") is not None:
                candidates.append(live_obj)
    except Exception:
        pass

    # 3. Local canonical files (semi_overview.json & smh_fg_latest.json) — NEVER regress to stale date!
    for cand in (
        ROOT / "data" / "semi_overview.json",
        ROOT / "dist" / "data" / "semi_overview.json",
        Path(r"D:\드림컴퍼니\1사업부\data\semi_overview.json"),
        ROOT / "data" / "smh_fg_latest.json",
        ROOT / "dist" / "data" / "smh_fg_latest.json",
        Path(r"D:\드림컴퍼니\1사업부\data\smh_fg_latest.json"),
        Path(r"D:\드림컴퍼니\1사업부\dist\data\smh_fg_latest.json"),
    ):
        if cand.exists():
            try:
                obj = json.loads(cand.read_text(encoding="utf-8"))
                if cand.name == "semi_overview.json":
                    norm = _normalize_semi_overview_to_smh_fg(obj)
                    if norm:
                        candidates.append(norm)
                elif isinstance(obj, dict) and obj.get("score") is not None:
                    candidates.append(obj)
            except Exception:
                pass

    raw: Optional[Dict[str, Any]] = None
    semi_aux: Optional[Dict[str, Any]] = None
    for c in candidates:
        c_date = str(c.get("as_of_date") or c.get("date") or "")
        if c.get("source") == "truthofmarket_semi_overview":
            if semi_aux is None or c_date > str(semi_aux.get("as_of_date") or ""):
                semi_aux = c
        r_date = str((raw or {}).get("as_of_date") or (raw or {}).get("date") or "")
        # 2026-12-07 Chairman Mandate (TOM 19:23 Gauge-Text Parity):
        # Strictly prefer newest `as_of_date`; on equal date prefer canonical `smh_fg_latest.json`
        # (matching live truthofmarket.com/smh-fear-greed SVG gauge, e.g. 2026-12-04 score=20.2!)
        # and merge missing XLV / smh_dd_pct fields from `semi_overview.json` so zero split ever occurs!
        c_is_semi = (c.get("source") == "truthofmarket_semi_overview")
        r_is_semi = ((raw or {}).get("source") == "truthofmarket_semi_overview")
        if raw is None or c_date > r_date or (c_date == r_date and (not c_is_semi) and r_is_semi):
            raw = c

    if raw and semi_aux and str(raw.get("as_of_date") or "") == str(semi_aux.get("as_of_date") or ""):
        raw = dict(raw)
        rp = dict(raw.get("prices") or {})
        sp = dict(semi_aux.get("prices") or {})
        for tk in ("SMH", "XLV", "QQQ", "VIX"):
            if rp.get(tk) is None and sp.get(tk) is not None:
                rp[tk] = sp[tk]
        raw["prices"] = rp
        if raw.get("smh_dd_pct") is None and semi_aux.get("smh_dd_pct") is not None:
            raw["smh_dd_pct"] = semi_aux.get("smh_dd_pct")

    if not raw or raw.get("score") is None:
        _SMH_FG_CACHE = {}
        return None

    factors = raw.get("factors") or []
    dd_pct = ""
    rot_pct = ""
    vol_raw = ""
    rsi_raw = ""
    qqq_gap = ""
    for f in factors:
        if not isinstance(f, dict):
            continue
        k = str(f.get("key") or f.get("id") or "")
        rd = str(f.get("raw_display") or "")
        m = re.search(r"([+-]?\d+(?:\.\d+)?%)", rd)
        if k == "drawdown_52w" and m:
            dd_pct = m.group(1)
        elif k == "safe_haven_rotation" and m:
            rot_pct = m.group(1)
        elif k == "volatility":
            vol_raw = rd
        elif k == "rsi_14":
            rsi_raw = rd
        elif k == "qqq_leadership" and m:
            qqq_gap = m.group(1)

    if not dd_pct and raw.get("smh_dd_pct") is not None:
        raw_dd = raw.get("smh_dd_pct")
        try:
            dd_pct = f"{float(raw_dd):.1f}%"
        except (TypeError, ValueError):
            dd_s_clean = str(raw_dd).strip()
            if dd_s_clean:
                dd_pct = dd_s_clean if dd_s_clean.endswith("%") else f"{dd_s_clean}%"
    if not vol_raw and raw.get("vol_ann_pct") is not None:
        try:
            vol_raw = f"{float(raw['vol_ann_pct']):.1f}%"
        except (TypeError, ValueError):
            vol_raw = str(raw.get("vol_ann_pct") or "")
    if not rsi_raw and raw.get("smh_rsi") is not None:
        try:
            rsi_raw = f"{float(raw['smh_rsi']):.1f}"
        except (TypeError, ValueError):
            rsi_raw = str(raw.get("smh_rsi") or "")

    prices = raw.get("prices") if isinstance(raw.get("prices"), dict) else {}
    raw_comps = raw.get("comparisons")
    comp_map: Dict[str, Any] = {}
    if isinstance(raw_comps, dict):
        comp_map = dict(raw_comps)
    elif isinstance(raw_comps, list):
        _comp_key_alias = {
            "prev_close": "prev_1d",
            "prev_1d": "prev_1d",
            "one_week": "prev_1w",
            "week_ago": "prev_1w",
            "prev_1w": "prev_1w",
            "one_month": "prev_1m",
            "month_ago": "prev_1m",
            "prev_1m": "prev_1m",
            "one_year": "prev_1y",
            "year_ago": "prev_1y",
        }
        for item in raw_comps:
            if not isinstance(item, dict):
                continue
            ck = _comp_key_alias.get(str(item.get("key") or "").strip().lower())
            if not ck:
                continue
            val = item.get("score") if item.get("score") is not None else item.get("value")
            comp_map[ck] = val

    prev_1d = comp_map.get("prev_1d", comp_map.get("prev_close"))
    prev_1w = comp_map.get("prev_1w", comp_map.get("one_week", comp_map.get("week_ago")))
    prev_1m = comp_map.get("prev_1m", comp_map.get("one_month", comp_map.get("month_ago")))

    sc_f = float(raw["score"])
    dd_final = dd_pct or "-35%"
    smh_px = prices.get("SMH")
    xlv_px = prices.get("XLV")
    parsed = {
        "as_of_date": str(raw.get("as_of_date") or ""),
        "score": sc_f,
        "smh_fg_score": sc_f,
        "score_str": f"{sc_f:.1f}".rstrip("0").rstrip("."),
        "zone_key": str(raw.get("zone_key") or "neutral"),
        "label_en": str(raw.get("label_en") or "Neutral"),
        "label_ja": str(raw.get("label_ja") or "中立"),
        "drawdown_52w_pct": dd_final,
        "smh_fg_dd52w": dd_final,
        "rot_20d_pct": rot_pct,
        "qqq_20d_pct": qqq_gap,
        "vol_display": vol_raw,
        "rsi_display": rsi_raw,
        "smh_price": smh_px,
        "xlv_price": xlv_px,
        "prices": {
            "SMH": smh_px,
            "XLV": xlv_px,
            "QQQ": prices.get("QQQ"),
            "VIX": prices.get("VIX"),
        },
        "prev_1d": prev_1d,
        "prev_1w": prev_1w,
        "prev_1m": prev_1m,
    }
    _SMH_FG_CACHE = parsed
    return parsed


# Standing Directive #72 Permanent Description Link Order Lock (Zero 50:50 / 67% Line-1 Inversion · Zero Legacy Club Tails!)
#   Line 1 = Main Web Calculator / Gauge / Lounge (`/go/yt-a` or `/go/yt-b`)
#   Line 2 = 2p Free Sample PDF (`/go/yt-sample`) OR Friday 15-min Radio (`HERO`)
D72_DESC_LINE1_LABEL: Dict[str, str] = {
    "TOM": "The only number missing from this table is your own portfolio. Enter yours in 60s for a scenario-matched summary",
    "KFG": "Free 30-Sec US CDC Height Check (3 Fields, ft/in, No Email)",
    "GBA": "新NISA 25年暴落統計＆口座外の個人向け国債・円キャッシュ比率確認（無料30秒）",
    "HERO": "백운호 무료 완곡 라디오 & 사연 사랑방 (광고 0초)",
    "KFK": "영상 속 기준표에서 우리 아이 수치만 비어 있어요. 1분 입력하고 우리 아이 전용 맞춤 성장 요약 받기 (질병관리청 2017 비의료)",
}
D72_DESC_LINE2_LABEL: Dict[str, str] = {
    "TOM": "Preview the 2-page 2000-2025 report layout (educational data, no login)",
    "KFG": "Free 2-Page US CDC Sample Report PDF (No Login)",
    "GBA": "無料2ページ要約PDF（登録不要・投資助言ではありません）",
    "HERO": "매주 금요일 15분 정규 사연 라디오 (광고 0초)",
    "KFK": "입력 전 미리 보는 2페이지 맞춤 성장 요약 구성 예시",
}
D72_DOMAIN_BY_DIV: Dict[str, str] = {
    "TOM": "https://truthofmarket.com",
    "KFG": "https://kisfitglobal.com",
    "GBA": "https://getbreakai.com",
    "HERO": "https://paradise-hero.com",
    "KFK": "https://kidsfit.co.kr",
}


def build_directive72_youtube_description(
    div: str,
    slot_id: str,
    title: str,
    slide_body: str,
    pinned_comment: str = "",
    disclosure_footer: str = "",
    topic_id: str = "",
) -> str:
    """
    Standing Directive #72 Permanent Description Top-Link Order + [PROMO-PRECISION-ENGINE-01] Topic Deep Links:
      - Line 1: Topic-matched `/go/yt-{sleep,nutri,posture,act,bone}` (KFK) or `/go/t-*` (TOM) when `topic_id`
        is given, else Main Web Calculator (`/go/yt-a` on SLOT_A, `/go/yt-b` on SLOT_B)
      - Line 2: 2p Free Sample PDF (`/go/yt-sample`) or Regular 15-min Radio (`/go/yt-radio` for HERO)
      - Removes legacy 50:50 / 67% `/go/yt-sample` Line-1 inversion and legacy club tails.
    """
    div_u = str(div or "TOM").upper().strip()
    dom = D72_DOMAIN_BY_DIV.get(div_u, "https://truthofmarket.com")
    slot_slug = "yt-b" if str(slot_id or "").upper() == "SLOT_B" else "yt-a"
    line1_url = f"{dom}/go/{slot_slug}"
    if topic_id and div_u in ("KFK", "TOM"):
        try:
            from promo_precision_engine import resolve_topic_deep_link
            line1_url = resolve_topic_deep_link(div_u, topic_id, channel="youtube")["url"]
        except Exception:
            pass
    line2_url = f"{dom}/go/yt-radio" if div_u == "HERO" else f"{dom}/go/yt-sample"
    line1_lbl = D72_DESC_LINE1_LABEL.get(div_u, "Free Check")
    line2_lbl = D72_DESC_LINE2_LABEL.get(div_u, "Free 2-Page Sample PDF")

    body_clean = str(slide_body or "").strip()
    if div_u == "TOM":
        from topic_bundle_guard import sanitize_tom_real_cash
        body_clean = sanitize_tom_real_cash(body_clean)
    cmt_clean = str(pinned_comment or "").strip()
    if div_u == "HERO":
        # HERO strict 2-link cap: strip any extra URLs from comment so top 2 links remain the ONLY 2 URLs!
        cmt_clean = re.sub(r"\s*\(?https?://\S+\)?", "", cmt_clean).strip()

    raw_desc = (
        f"{line1_lbl}: {line1_url}\n"
        f"{line2_lbl}: {line2_url}\n\n"
        f"{title}\n\n"
        f"{body_clean}"
        + (f"\n\n{cmt_clean}" if cmt_clean else "")
        + f"{disclosure_footer}"
    )
    return dedupe_youtube_description_title(title, raw_desc)


def build_tom_daily_smh_fg_briefing_package(
    smh_fg: Optional[Dict[str, Any]],
    slot_id: str = "SLOT_B",
    rot_q_seed: int = 0,
) -> Dict[str, Any]:
    """
    HQ Directive #45 Surgery C (TOM Full Reset — Mon/Wed/Fri 3x/wk Flow Cinematic):
      - Retired failed daily SMH Fear & Greed bulletin + raw UI-recording reels 100%!
      - Focuses strictly on concrete US retirement loss/story hooks (<=15 words, plain English):
        * First-5-year 401(k) crash sequence-of-returns math
        * Medicare IRMAA $2,400 two-year lookback tax cliff
        * 0.01% idle broker cash sweep ($4,000/yr silent drag on $100K)
        * 1% advisory fee 28% nest-egg erosion / 2000-2010 lost decade / 62 vs 17 mo recovery
      - Includes clean `/go/yt-b` blue link + 16:9 flagship guide bridge (`lNVzQu_K-eA`).
    """
    snap = smh_fg or {}
    sc_val = float(snap.get("score") or 0.0) if snap.get("score") is not None else 0.0
    dd = str(snap.get("drawdown_52w_pct") or "-35%")
    as_of = str(snap.get("as_of_date") or dt.datetime.now(KST).strftime("%Y-%m-%d"))
    is_b = (str(slot_id).upper() == "SLOT_B")
    angle_idx = abs(int(rot_q_seed or 0))

    # Top live market bulletin strip intentionally disabled (HQ Directive #45: no daily SMH bulletin framing!)
    top_live_banner = ""

    # Standing Directive #61 (C-4): Compress EVERY TOM Short to 25-30s (~55-68 words) with <= 2 core numbers!
    # Eliminates 56s / 10-number overload (`CEq2OkEkceQ`) & dangling truncated closers.
    story_pairs_a = [
        (
            "Before Dec 31 RMD & Year-End 401(k)/IRA Rebalancing: 3 Numbers to Save #Shorts",
            "Before Dec 31 RMD and Year-End 401(k)/IRA Rebalancing, check 3 numbers: age-73 RMD gap, age-63 Medicare IRMAA headroom, and months of cash in short T-Bills. Missing one deadline can trigger a 25% IRS shortfall penalty or surprise Medicare surcharges. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "Why a Crash in Your First 5 Years of 401(k) Withdrawals Costs 9 Years #Shorts",
            "A crash in your first 5 years of 401(k) withdrawals can cut retirement income by 9 years. Selling falling shares to pay monthly bills permanently shrinks what can bounce back later. Keeping a short Treasury reserve lets retirees wait out storms calmly. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "The $2,400 Medicare IRMAA Tax Cliff That Hits Retirees Two Years Late #Shorts",
            "Crossing a Medicare income bracket by a tiny margin can add over $2,400 a year in surprise surcharges 2 years later. Most retirees only spot the lookback cliff after taking a lump-sum distribution. Mapping withdrawal order early protects household cash flow. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "0.01% Bank Sweep vs Short Treasuries: Illustrative ~$3,800-$4,000/yr Gap per $100K #Shorts",
            "Leaving $100,000 idle in a 0.01% broker sweep earns almost nothing while short-term Treasuries have historically offered a wider illustrative yield gap. Yields fluctuate and this is educational public data, not investment advice. Reviewing where your cash buffer sits takes one calm minute. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "How a Quiet 1% Advisory Fee Eats 28% of a 25-Year Nest Egg #Shorts",
            "A quiet 1% annual advisory fee compounds away roughly 28% of a long retirement nest egg. It looks tiny on a statement, yet drains years of future household income. Knowing what your simple core sleeves cost keeps more retirement money working for you. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "When US Stocks Paid 0% for 10 Years, Cash Buffers Saved Retirees #Shorts",
            "For 10 straight years after 2000, broad US stocks delivered flat returns while monthly bills kept arriving. Retirees holding short Treasury reserves paid living expenses calmly without selling shares at the bottom. History favors a written cash cushion before downturns hit. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "Why Target-Date 2030 Bond Funds Dropped Right Beside Stocks in 2022 #Shorts",
            "In 2022, traditional long-bond funds inside many target-date retirement portfolios fell right beside stocks. Retirees expecting classic bonds to cushion the drop suddenly saw both sides decline together. Pairing balanced equities with short Treasury reserves changes how storms feel. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "Why 100% Tech Took 56 Months to Recover vs 17 Months Balanced #Shorts",
            "Waiting 56 months for concentrated tech stocks to break even feels endless during retirement. Across public ETF history, a balanced growth, defensive healthcare, and Treasury mix recovered in 17 months. Shorter recovery windows protect your monthly paycheck. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
    ]
    story_pairs_b = [
        (
            "24-Month SGOV Cash Cushion Table: $500K vs $1M vs $1.5M Retirees #Shorts",
            "At a 4% draw, a 24-month SGOV cash cushion scales from $40,000 on $500K to $80,000 on $1M and $120,000 on $1.5M. Keeping two calm years in short T-Bills prevents forced stock sales during bear markets. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "Why Retirees Lose 5 Years of Income Selling Stocks During a Crash #Shorts",
            "Selling stocks during a deep bear market can cost retirees 5 years of future income. Staging 24 months of living expenses in short Treasuries lets your core investments wait out storms without forced sales. Calm math beats daily headlines. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "How Age 73 Required Withdrawals Push Calm Retirees Into a Higher Bracket #Shorts",
            "Waiting until age 73 to touch a large pre-tax retirement account can force withdrawals into a higher tax bracket all at once. Those required payouts can also lift Medicare premiums unexpectedly. Stress-testing your withdrawal plan early prevents quiet tax cliffs. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "Leaving $100K Idle at 0.01% Pays $10 a Year While Inflation Eats Cash #Shorts",
            "Leaving $100,000 idle in a default 0.01% brokerage sweep leaves cash losing ground to everyday living costs. Moving emergency reserves into liquid short-term Treasuries keeps safety accessible without giving up flexibility. Review your cash buffer calmly today. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "One -50% Crash Turns $1M Into $510K Unless 24 Months of Cash Sit Ready #Shorts",
            "One -50% bear market can shrink a retiree's account sharply right while monthly bills keep arriving. Holding 24 months of baseline living expenses in short Treasuries prevents selling shares at the bottom. Compare the calm historical cushion today. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
        (
            "Why Chasing 10% Yield Funds Often Leaves Retirees With Less Principal #Shorts",
            "Chasing 10% high-yield income funds often looks comforting until principal quietly erodes during a slump. Many payouts simply hand back your own capital while total balance shrinks. Reviewing total-return crash history protects retirement longevity. The only number missing from this table is your own portfolio. Enter yours at the link below for a scenario-matched stress-test summary. Run it now.",
        ),
    ]
    yt_title, compact_spoken = (
        story_pairs_b[angle_idx % len(story_pairs_b)]
        if is_b else
        story_pairs_a[angle_idx % len(story_pairs_a)]
    )

    history_sentence = (
        "Public 2000-2025 ETF data shows why pairing a balanced SMH x XLV core with 24 months of short Treasury SGOV reserves "
        "helps retirees avoid forced bear-market selling (17 months vs 56 months historical recovery)."
    )
    spoken_script = build_seamless_loop_script("TOM", compact_spoken, lang="en")
    track_key = "slot_b_flow_broll" if is_b else "slot_a_realui"
    fg_url = build_ab_go_link("TOM", "yt_fg", track_key)
    yt_url = build_ab_go_link("TOM", "yt", track_key)
    sample_url = build_clean_go_link("TOM", "yt_sample")
    ig_url = build_ab_go_link("TOM", "ig", track_key)
    guide_url = FLAGSHIP_16X9_GUIDE_BY_DIV["TOM"]["url"]
    q_line = pick_rotating_comment_question("TOM", rot_q_seed)

    try:
        from promo_precision_engine import resolve_topic_deep_link
        tom_deep_yt = resolve_topic_deep_link("TOM", yt_title, channel="youtube")["url"]
        tom_deep_ig = resolve_topic_deep_link("TOM", yt_title, channel="instagram")["url"]
    except Exception:
        tom_deep_yt = fg_url
        tom_deep_ig = ig_url

    desc = build_directive72_youtube_description(
        div="TOM",
        slot_id=slot_id,
        title=yt_title,
        slide_body=(
            f"{history_sentence}\n"
            f"Independent historical market statistics only (2000-2025 public ETF data, As of {as_of}) - not personalized investment advice."
        ),
        pinned_comment=q_line,
        topic_id=yt_title,
    )
    pinned_comment = (
        f"1) The only number missing from this table is your own portfolio. Enter yours in 60 seconds for a scenario-matched summary (not financial advice): {tom_deep_yt}\n"
        f"2) Run 2000-2025 retirement crash math on your own numbers: {yt_url}\n"
        f"Preview the 2-page report layout: {sample_url}\n"
        f"Full 16:9 Guide: {guide_url}\n\n"
        f"{q_line}"
    )
    ig_caption = build_ig_caption_with_line1_cta(
        div="TOM",
        title=yt_title,
        slide_body=compact_spoken,
        either_or_q=q_line,
        go_ig_url=tom_deep_ig,
        topic_or_slug=yt_title,
    )
    return {
        "yt_title": yt_title[:98],
        "spoken_script": spoken_script,
        "slide_body": compact_spoken,
        "description": desc,
        "pinned_comment": pinned_comment,
        "ig_caption": ig_caption,
        "top_live_banner": top_live_banner,
        "smh_fg_score": sc_val,
        "smh_fg_as_of": as_of,
        "smh_fg_dd52w": dd,
    }


IG_REELS_SAVE_BIO_NUDGE: Dict[str, str] = {
    "TOM": "Save this table & tap @truthofmarket profile link. The only number missing is your own portfolio, enter yours in 60 seconds for a scenario-matched summary.",
    "KFG": "Save for your next pediatric visit & tap @kisfitglobal profile link for the free 30-second US CDC check.",
    "GBA": "見直し用に保存し、@getbreakai プロフィール欄のリンクから無料60秒・新NISA診断をお試しください。",
    "HERO": "저장해 두시고 @paradise_hero1 상단 프로필 링크에서 자식·친구에게 보낼 큰글씨 카톡 안부카드를 무료로 받아보세요.",
    "KFK": "겨울방학 끝나기 전 저장해 두세요. @kids_fit1 프로필 링크에서 기준표 속 우리 아이 수치 빈칸을 채우고 1분 만에 우리 아이 전용 맞춤 성장 요약을 받아 보세요.",
}


def append_ig_save_bio_nudge(div: str, ig_caption: str) -> str:
    """Append native localized Save + Profile-Link CTA to IG Reels captions without duplicating existing prompts."""
    div_u = str(div or "").upper().strip()
    nudge = IG_REELS_SAVE_BIO_NUDGE.get(div_u, "")
    base = str(ig_caption or "").strip()
    if not nudge or not base:
        return base
    low = base.lower()
    if (
        nudge[:18].lower() in low
        or "save for retirement planning" in low
        or "save for market drops" in low
        or ("프로필 링크 →" in base)
        or ("profile link →" in low)
        or ("プロフィールリンク →" in base)
    ):
        return base
    return f"{base}\n\n{nudge}"


def apply_live_smh_fg_timeliness_hook(
    div: str,
    title: str,
    slide_body: str,
    desc: str,
    hook_type: str,
    slot_id: str,
    smh_fg: Optional[Dict[str, Any]],
) -> Tuple[str, str, str, Optional[Dict[str, Any]]]:
    """
    HQ Directive #45 Surgery C:
    100% RETIRED daily SMH Fear & Greed numeric bulletin framing (`3.7/4.7/5.9`) on BOTH TOM & GBA!
      - GBA returns ONLY proven `clickbait-warning-prefix新NISA 함정·노후자금 실수 7선` hooks (ZERO 恐怖指数 / SMH bulletin!).
      - TOM returns ONLY proven US retirement loss/story hooks (401k 5yr crash, Medicare IRMAA, 0.01% sweep).
    """
    if div not in ("TOM", "GBA"):
        return title, slide_body, desc, None

    ht = str(hook_type or "proof").lower()
    is_b = (slot_id == "SLOT_B")
    guide_url = FLAGSHIP_16X9_GUIDE_BY_DIV[div]["url"]

    if div == "TOM":
        en_titles = {
            "loss": (
                "0.01% Bank Sweep vs Short Treasuries: Illustrative ~$3,800-$4,000/yr Gap per $100K"
                if not is_b else
                "Why a Crash in Your First 5 Years of 401(k) Withdrawals Costs 9 Years"
            ),
            "curiosity": (
                "The $2,400 Medicare IRMAA Tax Cliff That Hits Retirees Two Years Late"
                if not is_b else
                "Why 100% Tech Took 56 Months to Recover vs 17 Months Balanced"
            ),
            "self": (
                "How Age 73 Required Withdrawals Push Retirees Into a Higher Tax Bracket"
                if not is_b else
                "One -50% Crash Turns $1M Into $510K Unless 24 Months of Cash Sit Ready"
            ),
            "pattern": (
                "Why Target-Date 2030 Bond Funds Dropped Right Beside Stocks in 2022"
                if not is_b else
                "Do Not Sell Stocks in a Slump: How 24 Months of T-Bills Held Up"
            ),
            "proof": (
                "How a Quiet 1% Advisory Fee Eats 28% of a 25-Year Nest Egg"
                if not is_b else
                "When US Stocks Paid 0% for 10 Years, Cash Buffers Saved Retirees"
            ),
        }
        new_title = en_titles.get(ht, en_titles["loss"])[:95]
        lead_line = "First-5-year retirement sequence risk, Medicare IRMAA cliffs, and 0.01 percent cash sweeps quietly drain nest eggs."
        new_body = f"{lead_line} {slide_body}"
        go_link = build_clean_go_link("TOM", "yt")
        live_block = (
            f"Free 60-second 2000-2025 retirement crash check: {go_link}\n"
            f"Full 16:9 guide: {guide_url}\n"
            f"(Independent historical market statistics only - not personalized investment advice.)"
        )
        new_desc = f"{new_title}\n\n{live_block}\n\n{slide_body}\n\n" + "\n\n".join(desc.split("\n\n")[2:])
    else:
        # GBA: Calm question & concrete-number New NISA lineup (Standing Directive #68: ZERO clickbait-warning-prefix clickbait!)
        ja_titles = {
            "loss": (
                "朝9時の成行注文、50代の新NISAで損しやすい理由"
                if not is_b else
                "暴落の年に生活費を株から売ると資産寿命が5年縮む理由"
            ),
            "curiosity": (
                "新NISA1,800万円に米国ETFを入れると600万円余る仕組み"
                if not is_b else
                "新NISAを年内に何度も売ると360万円枠はどう動く？"
            ),
            "self": (
                "新NISA年間360万円、一括と分割で何が変わる？"
                if not is_b else
                "50代の新NISA、株安と円高が同時に来た年の取り崩し計算"
            ),
            "pattern": (
                "退職金が入った日、銀行の定期と投信セットを選ぶ前に知る数字"
                if not is_b else
                "1,000万円を普通預金に置く前に比べる個人向け国債との差"
            ),
            "proof": (
                "新NISAでも米国ETF配当に10%米国課税がかかる仕組み"
                if not is_b else
                "利回り10%の高配当ファンドで元本が減る老後の算数"
            ),
        }
        new_title = ja_titles.get(ht, ja_titles["loss"])[:95]
        lead_line = "50代・60代の新NISAでは、注文方法や枠のルールを1つ見落とすだけで手取りが大きく変わります。"
        new_body = f"{lead_line} {slide_body}"
        go_link = build_clean_go_link("GBA", "yt")
        live_block = (
            f"無料60秒・新NISA25年統計＆老後防衛チェック：{go_link}\n"
            f"16:9解説ガイド：{guide_url}\n"
            f"（※過去の公開市場データに基づく教育・統計情報であり、特定銘柄の投資助言ではありません）"
        )
        new_desc = f"{new_title}\n\n{live_block}\n\n{slide_body}\n\n" + "\n\n".join(desc.split("\n\n")[2:])

    ok_t, _ = check_promo_hard_gate(div, new_title, surface="youtube_title")
    ok_d, _ = check_promo_hard_gate(div, new_desc, surface="youtube_desc")
    if ok_t and ok_d:
        return new_title, new_body, new_desc, None
    return title, slide_body, desc, None


# 2026-12-09 Chairman Mandate: Japanese (GBA) Shorts target duration lowered to 32~45s (kanji/number mora expansion guard)
GBA_SHORTS_TARGET_DUR_MIN_SEC = 32
GBA_SHORTS_TARGET_DUR_MAX_SEC = 45
GBA_SHORTS_MAX_JA_CHARS = 235


def enforce_gba_shorts_duration_budget(script: str, max_chars: int = GBA_SHORTS_MAX_JA_CHARS) -> str:
    """
    Keeps Japanese (GBA) Shorts scripts cleanly inside the 32~45s target (~160~235 JA chars)
    by pruning redundant middle/question filler sentences WITHOUT EVER chopping a sentence mid-thought!
    Always preserves >= 3 complete sentences (Hook #1 + Core Body + Final CTA) with terminal punctuation.
    """
    s = re.sub(r"\s+", "", (script or "").strip())
    if len(s) <= max_chars:
        return s
    sents = [x.strip() for x in re.split(r"(?<=[。？！?!])\s*", s) if len(x.strip()) >= 6]
    if len(sents) <= 3:
        return s
    # Keep Hook (first) + Final CTA (last) + highest-signal middle sentence(s) within budget
    kept = [sents[0]]
    tail = sents[-1]
    middle = sents[1:-1]
    cur_len = len(kept[0]) + len(tail)
    for m_idx, ms in enumerate(middle):
        if m_idx == 0 or (cur_len + len(ms) <= max_chars):
            kept.append(ms)
            cur_len += len(ms)
    kept.append(tail)
    return "".join(kept)


def build_natural_spoken_hook(
    div: str,
    title: str,
    slide_body: str,
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    either_or_q: str = "",
) -> str:
    """
    2026-11-27 12:00 KST Patch: NEVER feeds raw YouTube SEO titles containing pipes/brackets
    (`｜`, `|`, `・`, `【...】`, `（...）`) directly into Edge-TTS!
    Builds a natural, conversational spoken script from `slide_body` + a clean 1-sentence
    conversational hook (when not already embedded) + `either_or_q`.
    Note: preserves clean visual decimals (`3.7`, `-36.8%`) for on-screen PNG/`.srt` while
    `zero_ai_video_composer` converts them phonetically (`3点7`, `マイナス36点8%`) right before TTS!
    """
    div_u = div.upper()
    body = re.sub(r"\s+", " ", (slide_body or "").strip())
    q = re.sub(r"\s+", " ", (either_or_q or "").strip())

    # Clean any raw title metadata tokens just in case a fallback hook is needed
    clean_t = re.sub(r"#\S+", "", title or "")
    clean_t = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", clean_t)
    clean_t = re.sub(r"\s*[｜|]\s*", "、" if div_u == "GBA" else ", ", clean_t)
    clean_t = re.sub(r"\s+", " ", clean_t).strip(" 、,.-")

    # Standing Directive #61 (C-1): If `body` ALREADY contains a complete multi-sentence Hook + Body + CTA
    # (from `TOPIC_BODY_EXPLAINERS`), preserve it cleanly WITHOUT jumping straight to a disconnected comment question!
    body_sents = [x.strip() for x in re.split(r"(?<=[.?!。？！])\s*", body) if len(x.strip()) >= 6]
    has_full_body = len(body_sents) >= 3

    if div_u == "GBA":
        # 2026-12-09 GBA 32~45s budget guard: if body is already substantial (>= 110 JA chars or >= 3 sents),
        # NEVER stack extra 60-char macro hook + extra question on top (which inflated GBA TTS to 60.52s!).
        if has_full_body or len(body) >= 110:
            parts = [body]
        elif body.startswith(("銀行に2,000万円", "知らないと", "最新の米国半導体")):
            parts = [body, q]
        elif smh_fg_meta and smh_fg_meta.get("smh_fg_score") is not None:
            sc_s = f"{float(smh_fg_meta['smh_fg_score']):.1f}".rstrip("0").rstrip(".")
            dd_s = str(smh_fg_meta.get("smh_fg_dd52w") or "-35%")
            hook = f"今、米国半導体は高値から{dd_s}（指数{sc_s}点）です。"
            parts = [hook, body]
        else:
            hook = f"{clean_t}。" if clean_t and clean_t[:12] not in body else ""
            parts = [hook, body]
        looped = build_seamless_loop_script("GBA", "".join(p for p in parts if p).strip(), lang="ja")
        return enforce_gba_shorts_duration_budget(looped, max_chars=GBA_SHORTS_MAX_JA_CHARS)

    if div_u == "KFK":
        if has_full_body:
            parts = [body]
        else:
            norm_t = normalize_korean_tts_text(clean_t)
            if body and (not norm_t or norm_t[:10] in body or len(body) >= 45):
                parts = [body, q]
            else:
                parts = [f"{norm_t}." if norm_t and not re.search(r"[.?!]$", norm_t) else norm_t, body, q]
        return build_seamless_loop_script("KFK", " ".join(p for p in parts if p).strip(), lang="ko")

    # KFG (English) & TOM fallback: ALWAYS preserve first-2s hook + body + direct spoken CTA!
    if has_full_body:
        parts = [body]
    elif body and (not clean_t or clean_t[:14].lower() in body.lower() or len(body) >= 55):
        parts = [body, q]
    else:
        hook_en = f"{clean_t}." if clean_t and not re.search(r"[.?!]$", clean_t) else clean_t
        parts = [hook_en, body, q]
    return build_seamless_loop_script(div_u, " ".join(p for p in parts if p).strip(), lang="en")


def load_topic_hook_weights() -> Dict[str, Any]:
    """Loads Device 2 Weekly Hill-Climber weights (`data/topic_hook_weights.json`) if available."""
    for cand in (
        ROOT / "data" / "topic_hook_weights.json",
        ROOT.parent / "data" / "topic_hook_weights.json",
        Path(r"D:\드림컴퍼니\data\topic_hook_weights.json"),
    ):
        if cand.exists():
            try:
                return json.loads(cand.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def load_swarm_promo_overlay() -> Dict[str, Any]:
    """Loads non-destructive Promo Swarm experiment overlay (`data/swarm_promo_experiments.json`) if present."""
    for cand in (
        ROOT / "data" / "swarm_promo_experiments.json",
        ROOT.parent / "data" / "swarm_promo_experiments.json",
        Path(r"D:\드림컴퍼니\data\swarm_promo_experiments.json"),
    ):
        if cand.exists():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("schema_version") == "swarm-promo-overlay-v1":
                    return data
            except Exception:
                pass
    return {}


def select_hill_climbed_cell_80_20(
    matrix_db: Optional[Dict[str, Any]],
    div: str,
    date_str: str,
    arm_idx: int,
    weights_db: Dict[str, Any],
    fallback_selector: Any,
    swarm_overlay: Optional[Dict[str, Any]] = None,
    recent_matrix_ids: Optional[List[str]] = None,
) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    Device 2 80/20 Diversity Quota Cell Selector + Non-Destructive Promo Swarm Overlay:
      - 80% Exploitation (`exploit_80`): ALWAYS uses immutable baseline matrix cells ranked by
        Weekly Hill-Climber hook weights (plus tiny bounded Swarm delta `[-0.25, +0.25]` if present).
      - 20% Exploration (`explore_20` / `swarm_explore_20`): inside the <=20% Explore slice ONLY,
        safely tests active, non-expired, Hard-Gate + Taste>=85 verified Swarm experiments
        (`data/swarm_promo_experiments.json`, max 2/div).
      - Falls back 100% cleanly to `topic_hook_weights.json` / `select_stage12_ab_cell` if absent.
    """
    div_u = div.upper()
    d_weights = (weights_db.get("divisions") or {}).get(div_u) or {}
    hook_w = dict(d_weights.get("hook_weights") or {})
    d_obj = ((matrix_db or {}).get("divisions") or {}).get(div_u) if matrix_db else None
    cells = [c for c in ((d_obj or {}).get("matrix") or []) if c.get("stage") in (1, 2) and c.get("status", "active") != "paused"]

    ov_div = ((swarm_overlay or {}).get("divisions") or {}).get(div_u) or {}
    ov_policy = (swarm_overlay or {}).get("safety_policy") or {}
    ov_deltas = ov_div.get("hook_weight_deltas") or {}
    for ht_k, dv_raw in ov_deltas.items():
        if ht_k in ("loss", "curiosity", "self", "pattern", "proof"):
            try:
                bounded_dv = max(-0.25, min(0.25, float(dv_raw)))
                hook_w[ht_k] = round(max(0.10, float(hook_w.get(ht_k, 1.0)) + bounded_dv), 3)
            except (TypeError, ValueError):
                pass

    # Active, non-expired, Hard-Gate & Taste>=85 verified Swarm experiments (strictly <= 2/div)
    valid_swarm_exps: List[Dict[str, Any]] = []
    for exp in (ov_div.get("experiments") or []):
        if not isinstance(exp, dict):
            continue
        if exp.get("status") != "active":
            continue
        if exp.get("hard_gate_passed") is not True or int(exp.get("taste_score") or 0) < TASTE_PASS_THRESHOLD:
            continue
        exp_until = str(exp.get("expires_at") or "").strip()
        if exp_until and exp_until < date_str:
            continue
        if str(exp.get("hook_line") or "").strip() and str(exp.get("slide_script_body") or "").strip():
            valid_swarm_exps.append(exp)
        if len(valid_swarm_exps) >= 2:
            break

    if not (cells and hook_w) and not valid_swarm_exps:
        cell = fallback_selector(matrix_db, div_u, date_str, arm_idx=arm_idx) if (matrix_db and fallback_selector) else None
        return cell, "matrix_default"

    quotas = weights_db.get("quotas") or {}
    explore_pct = int(round(float(quotas.get("exploration_quota", 0.20)) * 100))
    swarm_cap_pct = min(explore_pct, int(round(min(0.20, float(ov_policy.get("max_traffic_allocation_ratio", 0.20))) * 100)))
    h_int = int(hashlib.md5(f"hc:{div_u}:{date_str}:{arm_idx}".encode("utf-8")).hexdigest()[:8], 16)
    bucket = h_int % 100
    is_explore = bucket < explore_pct

    if is_explore and valid_swarm_exps and bucket < swarm_cap_pct:
        chosen = valid_swarm_exps[(h_int // 100) % len(valid_swarm_exps)]
        exp_id = str(chosen.get("exp_id") or f"{div_u}_SWARM_EXP")
        return {
            "id": exp_id,
            "division": div_u,
            "stage": 1,
            "hook_type": str(chosen.get("hook_type") or "proof"),
            "hook_line": str(chosen["hook_line"]).strip(),
            "slide_script_body": str(chosen["slide_script_body"]).strip(),
            "cta": str(chosen.get("cta") or DIV_CONFIGS[div_u]["open_loop_cta"]).strip(),
            "utm_content": f"{exp_id}_v1",
            "weight": 1.0,
            "swarm_exp_id": exp_id,
            "swarm_speech_bubble": str(chosen.get("speech_bubble") or "").strip(),
            "swarm_pinned_comment_bridge": str(chosen.get("pinned_comment_bridge") or "").strip(),
            "swarm_ending_cta_bridge": str(chosen.get("ending_cta_bridge") or "").strip(),
        }, "swarm_explore_20"

    if not (cells and hook_w):
        cell = fallback_selector(matrix_db, div_u, date_str, arm_idx=arm_idx) if (matrix_db and fallback_selector) else None
        return cell, "matrix_default"

    # Anti-repetition rotation: avoid repeating the division's last 4-5 uploaded matrix cells back-to-back!
    recent_ids = [str(x).strip() for x in (recent_matrix_ids or []) if str(x).strip()]
    recent_window = set(recent_ids[-min(5, max(1, len(cells) - 1)):]) if len(cells) > 1 else set()
    fresh_cells = [c for c in cells if str(c.get("id") or "") not in recent_window] or cells

    if is_explore:
        # 20% Exploration: prefer non-boosted/baseline hook types (still skipping completely zeroed hooks)
        exp_pool = [c for c in fresh_cells if 0.0 < float(hook_w.get(str(c.get("hook_type") or ""), 1.0)) <= 1.2] or fresh_cells
        exp_pool.sort(key=lambda c: hashlib.md5(f"hcexp:{date_str}:{arm_idx}:{c['id']}".encode("utf-8")).hexdigest())
        return dict(exp_pool[0]), "explore_20"

    # 80% Exploitation: rank fresh baseline cells by Weekly Hill Climber hook weight (2.0x winners first!)
    ranked = sorted(
        fresh_cells,
        key=lambda c: (
            float(hook_w.get(str(c.get("hook_type") or ""), 1.0)),
            float(c.get("weight", 1.0)),
            int(hashlib.md5(f"hcwin:{date_str}:{arm_idx}:{c['id']}".encode("utf-8")).hexdigest()[:4], 16) / 65536.0,
        ),
        reverse=True,
    )
    return dict(ranked[0]), "exploit_80"


def resolve_logical_slot_date(now_kst: dt.datetime, slot_id: str) -> Tuple[dt.datetime, str]:
    """Resolve logical KST slot date for idempotency & uploads attribution.
    When evening `SLOT_B` (19:23~22:08 KST) is delayed past midnight by GitHub Actions
    cron backlog and runs during `00:00 <= hour < 7` KST, attribute it to yesterday
    (`now_kst - 1 day`) so the new day's morning `SLOT_A` and evening `SLOT_B` are
    never falsely skipped (`yt_daily_1per_div_already_done`). `SLOT_A` always uses `now_kst`.
    """
    if str(slot_id or "").upper() == "SLOT_B" and 0 <= now_kst.hour < 7:
        logical_dt = now_kst - dt.timedelta(days=1)
        return logical_dt, logical_dt.strftime("%Y-%m-%d")
    return now_kst, now_kst.strftime("%Y-%m-%d")


def compute_slot_idempotency(
    hist: Dict[str, Any],
    logical_date_str: str,
    slot_id: str,
    div: str,
    *,
    has_proj2: bool = False,
    active_pilot_divs: Any = (),
) -> Tuple[bool, bool]:
    """Return `(yt_already, ig_already)` for `(logical_date_str, slot_id, div)`."""
    div_u = str(div or "").upper()
    yt_count_day = 0
    yt_done_slot = set()
    ig_done_slot = set()
    for u in hist.get("uploads", []):
        u_div = str(u.get("div") or "").upper()
        u_date = u.get("date")
        u_slot = u.get("slot", "SLOT_A")
        if u_date == logical_date_str and u.get("yt_video_id"):
            if u_div == div_u:
                yt_count_day += 1
            yt_done_slot.add((u_date, u_slot, u_div))
        if u.get("ig_media_id"):
            ig_done_slot.add((u_date, u_slot, u_div))
    div_max_yt = 1 if div_u == "TOM" else (2 if (has_proj2 or div_u in active_pilot_divs) else 1)
    yt_already = (yt_count_day >= div_max_yt) or ((logical_date_str, slot_id, div_u) in yt_done_slot)
    ig_already = (logical_date_str, slot_id, div_u) in ig_done_slot
    return yt_already, ig_already


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--slot", choices=["AUTO", "SLOT_A", "SLOT_B"], default="AUTO")
    parser.add_argument("--divs", type=str, default="TOM,KFG,GBA,HERO,KFK", help="Comma-separated divisions for staggered execution")
    parser.add_argument("--date", type=str, default="", help="Optional YYYY-MM-DD KST simulation date (dry-run preflight)")
    parser.add_argument("--backfill-comments", action="store_true", help="Only backfill missing /go/yt first comments on newly public Shorts")
    args = parser.parse_args()
    dry_run = args.dry_run or (os.getenv("RUN_MODE", "daily").lower() == "dry_run")
    target_divs = [d.strip().upper() for d in args.divs.split(",") if d.strip().upper() in ("TOM", "KFG", "GBA", "HERO", "KFK")]
    if not target_divs:
        target_divs = ["TOM", "KFG", "GBA", "HERO", "KFK"]

    now_kst = dt.datetime.now(KST)
    if args.date:
        sim_d = dt.date.fromisoformat(args.date.strip()[:10])
        sim_h = 19 if args.slot == "SLOT_B" else (8 if args.slot == "SLOT_A" else now_kst.hour)
        now_kst = dt.datetime(sim_d.year, sim_d.month, sim_d.day, sim_h, 23, 0, tzinfo=KST)
    slot_id = ("SLOT_A" if now_kst.hour < 14 else "SLOT_B") if args.slot == "AUTO" else args.slot
    logical_dt, today_str = resolve_logical_slot_date(now_kst, slot_id)
    doy = logical_dt.timetuple().tm_yday
    weekday = logical_dt.weekday()
    hist = load_history()

    if args.backfill_comments:
        bf = backfill_missing_yt_first_comments(target_divs, hist, dry_run=dry_run)
        if not dry_run:
            save_history(hist)
        print(json.dumps({"mode": "backfill_comments", **bf}, ensure_ascii=False, indent=2), flush=True)
        return 0

    rollover_note = f", rollover_from={now_kst.strftime('%Y-%m-%d %H:%M KST')}" if logical_dt.date() != now_kst.date() else ""
    print(f"=== Dream Company 365-Day Cloud Promo Runner v3 ({today_str} {slot_id} KST{rollover_note}, dry_run={dry_run}) ===", flush=True)
    print(f"Guardrails: max_daily_yt={MAX_DAILY_YT_UPLOADS} | lyria_weekly_cap={MAX_WEEKLY_LYRIA_CALLS} (can_call={can_call_lyria_this_week(hist)}) | hero_vocal_min={HERO_MIN_VOCAL_HIGHLIGHT_SEC}s | srt_gate=STRICT", flush=True)

    try:
        from ab_evolution_engine import load_matrix, select_stage12_ab_cell
        matrix_db = load_matrix(ROOT / "data" / "message_matrix_5div.json")
    except Exception:
        matrix_db = None
        select_stage12_ab_cell = None  # type: ignore

    flow_manifest_path, flow_manifest = load_flow_vault_manifest()
    flow_manifest_dirty = False
    topic_weights_db = load_topic_hook_weights()
    swarm_overlay_db = load_swarm_promo_overlay()

    # Build quota-safe idempotency sets:
    # - Single GCP project (10k/day): max 1 Short/div/day for non-pilot divs + 2/day (SLOT_A + SLOT_B) for
    #   active WIP=1 Flow pilot div (`KFK` -> 6 * 1,652 = 9,912 <= 10,000 units/day when SLOT_B omits SRT!).
    # - Dual GCP project (`YT_CLIENT_ID_2` set for HERO/KFK -> 20k/day): unlocks 2 Shorts/div/day across all 5 divs!
    has_proj2 = bool(os.getenv("YT_CLIENT_ID_2", "").strip() and os.getenv("YT_CLIENT_SECRET_2", "").strip())
    active_pilot_divs = get_active_pilot_divs(today_kst=logical_dt.date())
    # Rotate captions.insert (400 units each): on dual project HERO + 1 partner; on single project skip SRT on SLOT_B so KFK SLOT_A+SLOT_B stays < 10k!
    non_hero_divs = ["TOM", "KFG", "GBA", "KFK"]
    srt_partner_today = non_hero_divs[doy % len(non_hero_divs)]

    # Always run P0-1/P0-2 comment backfill across ALL 5 divisions (35 recent + missed ledger uploads)
    if not dry_run:
        bf_res = backfill_missing_yt_first_comments(["TOM", "KFG", "GBA", "HERO", "KFK"], hist, dry_run=False, max_per_div=35)
        if bf_res.get("posted_count"):
            print(f"  [YT COMMENT BACKFILL] posted={bf_res['posted_count']} ({bf_res['posted']})", flush=True)

    day_arm = (doy + (1 if slot_id == "SLOT_B" else 0)) % 2
    planned = []
    alerts: List[str] = []
    for div in target_divs:
        if len(planned) >= MAX_DAILY_YT_UPLOADS:
            break
        # HQ Directive #45 Surgery C + Standing Directive #73 (TOM 48h KST Catch-Up against GHA cron drops!)
        if div == "TOM":
            last_tom_kst = _extract_last_tom_upload_kst(hist)
            tom_sched_ok, tom_sched_reason = is_tom_scheduled_publish_window(
                logical_dt,
                slot_id=slot_id,
                last_tom_upload_kst=last_tom_kst,
                allow_48h_catchup=True,
            )
            if not tom_sched_ok:
                print(f"  [TOM MWF SCHEDULE SKIP] {tom_sched_reason}", flush=True)
                continue
            if "catchup" in tom_sched_reason:
                print(f"  [TOM #73 48H KST CATCHUP ACTIVATED] {tom_sched_reason}", flush=True)
        yt_already, ig_already = compute_slot_idempotency(
            hist,
            today_str,
            slot_id,
            div,
            has_proj2=has_proj2,
            active_pilot_divs=active_pilot_divs,
        )
        if (not dry_run) and yt_already and ig_already:
            print(f"  [IDEMPOTENT SKIP] {div:4s} already published YT (today) & IG ({slot_id})", flush=True)
            continue
        pt = PERSONA_TEMPLATES[div]
        recent_div_uploads = [
            u for u in hist.get("uploads", [])
            if str(u.get("div") or "").upper() == div
        ]
        recent_div_mids = [
            str(u.get("matrix_id") or "").strip()
            for u in recent_div_uploads[-40:]
            if str(u.get("matrix_id") or "").strip()
        ]
        cell, hill_climb_quota_mode = select_hill_climbed_cell_80_20(
            matrix_db,
            div,
            today_str,
            arm_idx=day_arm,
            weights_db=topic_weights_db,
            fallback_selector=select_stage12_ab_cell,
            swarm_overlay=swarm_overlay_db,
            recent_matrix_ids=recent_div_mids,
        )
        swarm_exp_id = str(cell.get("swarm_exp_id") or "").strip() if cell else ""
        swarm_speech_bubble = str(cell.get("swarm_speech_bubble") or "").strip() if cell else ""
        swarm_pinned_bridge = str(cell.get("swarm_pinned_comment_bridge") or "").strip() if cell else ""

        # HQ Directive #45 Surgery A + C: Build prioritized winner candidates & screen through 21-day + >0.50 similarity gate!
        # NEVER bypass duplicates via prefix-swapping; auto-swap to next unused unique topic or safely skip if pool exhausted!
        div_topics = list(DIV_CONFIGS[div]["topics"])
        rot_offset = (doy + (1 if slot_id == "SLOT_B" else 0)) % max(1, len(div_topics))
        rotated_topics = div_topics[rot_offset:] + div_topics[:rot_offset]
        candidate_pool: List[Dict[str, Any]] = []
        for t_id, t_title in rotated_topics:
            t_body = TOPIC_BODY_EXPLAINERS.get(t_id, t_title)
            candidate_pool.append({
                "topic_id": t_id,
                "title": t_title[:95],
                "script": t_body,
                "slide_body": t_body,
                "cta": DIV_CONFIGS[div]["open_loop_cta"],
                # Distinct winner-topic candidate: gate strictly by topic_id + title/script similarity + 21d seals
                # (never false-blocked by an unrelated historical matrix_id!)
                "matrix_id": "",
                "telemetry_matrix_id": (cell["id"] if cell else f"{div}_S1_LOSS"),
                "stage": (cell["stage"] if cell else 1),
                "hook_type": (cell["hook_type"] if cell else "loss"),
                "utm_content": (cell["utm_content"] if cell else f"{div}_S1_LOSS_v1"),
            })
        if cell and div != "HERO":
            candidate_pool.append({
                "topic_id": f"mat_{str(cell['id']).lower()}",
                "title": str(cell["hook_line"]).strip()[:95],
                "script": str(cell["slide_script_body"]).strip(),
                "slide_body": str(cell["slide_script_body"]).strip(),
                "cta": str(cell["cta"]).strip(),
                "matrix_id": cell["id"],
                "telemetry_matrix_id": cell["id"],
                "stage": cell["stage"],
                "hook_type": cell["hook_type"],
                "utm_content": str(cell["utm_content"]).strip(),
            })

        chosen_cand: Optional[Dict[str, Any]] = None
        dup_rejections: List[Dict[str, Any]] = []
        if div != "HERO":
            candidate_pool = prioritize_200view_sequel_candidates(
                div=div,
                candidate_pool=candidate_pool,
                recent_uploads=recent_div_uploads,
            )
            _live_yt_21d = _load_recent_live_yt_titles_21d(div, days=DUPLICATE_COOLDOWN_DAYS)
            if _live_yt_21d:
                recent_div_uploads = list(recent_div_uploads) + [
                    {"div": div, "title": rt, "date": today_str} for rt in _live_yt_21d
                ]
            chosen_cand, dup_rejections = select_non_duplicate_candidate_or_skip(
                div=div,
                candidates=candidate_pool,
                recent_records=recent_div_uploads,
                today_date=now_kst.date(),
                cooldown_days=DUPLICATE_COOLDOWN_DAYS,
                similarity_threshold=DUPLICATE_SIMILARITY_MAX,
            )
            if chosen_cand is None:
                print(
                    f"  [DUPLICATE 21D GATE SKIP] {div:4s} all {len(candidate_pool)} candidates blocked by 21d/>0.50 gate "
                    f"(sample={dup_rejections[0]['reasons'][:2] if dup_rejections else []}) -> safe skip (ZERO duplicate upload!)",
                    flush=True,
                )
                continue
            tid = str(chosen_cand["topic_id"])
            title = str(chosen_cand["title"]).strip()[:95]
            utm_content = str(chosen_cand["utm_content"]).strip()
            slide_body = str(chosen_cand["slide_body"]).strip()
            cta_line = str(chosen_cand["cta"]).strip()
            matrix_meta = {
                "matrix_id": chosen_cand.get("telemetry_matrix_id") or chosen_cand["matrix_id"] or f"{div}_S1_LOSS",
                "stage": chosen_cand["stage"],
                "hook_type": chosen_cand["hook_type"],
                "utm_content": utm_content,
                "ab_arm": "A" if day_arm == 0 else "B",
                "dup_swaps_avoided": len(dup_rejections),
            }
        else:
            tid, fallback_title = pick_next_topic(div, hist, today_str)
            title = fallback_title[:95]
            utm_content = str(cell["utm_content"]).strip() if cell else "HERO_S1_CURIOSITY_v1"
            slide_body = str(cell["slide_script_body"]).strip() if cell else DIV_CONFIGS[div]["open_loop_cta"]
            cta_line = DIV_CONFIGS[div]["open_loop_cta"]
            matrix_meta = {
                "matrix_id": (cell["id"] if cell else "HERO_S1_CURIOSITY"),
                "stage": (cell["stage"] if cell else 1),
                "hook_type": (cell["hook_type"] if cell else "curiosity"),
                "utm_content": utm_content,
                "ab_arm": "A" if day_arm == 0 else "B",
                "dup_swaps_avoided": 0,
            }

        # STEP 3.3 Forced Voice of 8 Grounding (Priority #1 D1 voice_of_customer -> Priority #2 docs/voice_of_8_ledger.md)
        voc_ground = ground_copy_with_voice_of_8(
            div=div,
            title=title,
            body=slide_body,
            seed=doy + (1 if slot_id == "SLOT_B" else 0),
            surface="shorts",
            prefer_live_d1=(not dry_run),
            offline=dry_run,
        )
        matrix_meta["voice_of_8_source"] = voc_ground["voc_source"]
        matrix_meta["voice_of_8_id"] = voc_ground["voc_id"]
        matrix_meta["voice_of_8_niche"] = voc_ground["voc_priority_niche"]
        matrix_meta["voice_of_8_hook_phrase"] = voc_ground["voc_hook_phrase"]
        matrix_meta["voice_of_8_prompt_directive"] = voc_ground["prompt_directive"]

        # STEP 3 (70% Champion : 30% Challenger Compounding Loop — preserves KFK 12/11 Slot B lock!)
        cc_slot = allocate_70_30_slot(
            div=div,
            date_str=today_str,
            slot_id=slot_id,
            surface="shorts",
            offline=dry_run,
        )
        matrix_meta["slot_role"] = cc_slot["slot_role"]
        matrix_meta["experiment_tag"] = cc_slot["experiment_tag"]
        matrix_meta["cc_quota_policy"] = cc_slot["quota_policy"]
        is_kfk_pilot_slot_b = (div == "KFK" and slot_id == "SLOT_B")
        if (
            cc_slot["slot_role"] == "challenger"
            and (not is_kfk_pilot_slot_b)
            and div not in ("TOM", "GBA")
            and cc_slot.get("challenger_title")
            and cc_slot.get("challenger_hook_3s")
        ):
            cand_t = str(cc_slot["challenger_title"]).strip()[:95]
            cand_b = str(cc_slot["challenger_hook_3s"]).strip()
            ok_ct, _ = validate_voice_of_8_sanctuary(div, f"{cand_t}\n{cand_b}")
            ok_cdup, _, _ = check_21d_duplicate_cooldown_gate(
                div, tid, cand_t, cand_b, recent_records=recent_div_uploads, today_date=now_kst.date()
            )
            if ok_ct and ok_cdup:
                title = cand_t
                slide_body = cand_b
        print(
            f"  [VOICE OF 8 | 70:30] {div:4s} role={cc_slot['slot_role']} exp={cc_slot['experiment_tag']} "
            f"voc={voc_ground['voc_source']}:{voc_ground['voc_id']} "
            f"D1={voc_ground['d1_external_count']}/{voc_ground['d1_cap']} sanctuary_ok={voc_ground['sanctuary_ok']}",
            flush=True,
        )

        # Standing Directive #75 (2026-12-11 Chairman Confirmed): Option C B-Track Promoted!
        # - SLOT_B (50% of daily slots): 100% Option C B-Track (`slot_b_flow_broll`, Zero-TTS + Flow real-motion + real UI)
        # - SLOT_A (50% of daily slots): 60% promoted to Option C B-Track (`slot_b_flow_broll`) & 40% retained as `slot_a_realui`
        #   (`yt-a` / `yt-list` upgraded to #73 Zero-TTS) -> Total daily mix = 80% B-Track / 20% A-Track (`yt-fg` retired!).
        episode_key = f"{div}_{today_str}_{slot_id}_{matrix_meta['matrix_id']}"
        _promote_slot_a_btrack = should_promote_slot_a_to_btrack(div, slot_id, doy)
        if div in FLOW_BROLL_SLOT_B_DIVS and (slot_id == "SLOT_B" or _promote_slot_a_btrack):
            flow_elig = select_slot_b_flow_broll_clip(
                div=div,
                slot_id="SLOT_B",
                episode_key=episode_key,
                flow_manifest=flow_manifest,
                hook_type=str(matrix_meta.get("hook_type") or ""),
                stage=int(matrix_meta.get("stage") or 1),
                persist_lru=(not dry_run),
                allow_r2_fetch=(not dry_run),
            )
        else:
            flow_elig = check_flow_character_eligibility(
                div=div,
                slot_id=slot_id,
                episode_key=episode_key,
                today_kst=now_kst.date(),
                persist_lru=(not dry_run),
            )
        ab_track = str(flow_elig["ab_track"])
        flow_fallback_reason = str(flow_elig["flow_fallback_reason"])
        utm_content_ab = append_ab_utm_suffix(utm_content, ab_track)
        matrix_meta["ab_track"] = ab_track
        matrix_meta["utm_content_ab"] = utm_content_ab

        # 2026-11-27 Shield 7 + 2026-12-08 Single `topic_id` Atomic Lock (ZERO cross-topic mismatch!)
        utm_yt = build_ab_go_link(div, "yt", ab_track)
        utm_ig = build_ab_go_link(div, "ig", ab_track)
        rot_q_seed = doy * 2 + (1 if slot_id == "SLOT_B" else 0)
        from topic_bundle_guard import build_atomic_topic_bundle, validate_atomic_topic_bundle
        atomic_bundle = build_atomic_topic_bundle(div, tid, title, body=slide_body)
        either_or_q = atomic_bundle["comment_question"]
        pinned_comment = f"{either_or_q}\n{atomic_bundle['free_cta_pointer']} ({utm_yt})"

        disclosure_footer = (
            f"\n※ {pt['ai_disclosure_line']}\n"
            f"※ 홈페이지 내 추천 준비물관은 제휴 활동의 일환으로 일정 수수료를 제공받을 수 있습니다.\n"
            if div == "HERO" else ""
        )
        # Standing Directive #72 Permanent Description Link Order Lock:
        #   Line 1 = Main Web Calculator / Gauge / Lounge (`/go/yt-a` or `/go/yt-b`)
        #   Line 2 = 2p Free Sample PDF (`/go/yt-sample`) or Regular 15-min Radio (`HERO`)
        # Legacy 50:50 / 67% `/go/yt-sample` Line-1 inversion and legacy club tails are permanently removed!
        desc = build_directive72_youtube_description(
            div=div,
            slot_id=slot_id,
            title=title,
            slide_body=slide_body,
            pinned_comment=pinned_comment,
            disclosure_footer=disclosure_footer,
        )

        # Standing Directive #68: Fetch canonical latest trading-day `smh_fg_meta` from
        # `truthofmarket.com/data/semi_overview.json` for BOTH TOM and GBA so live UI date/score
        # verification ALWAYS catches stale GBA/TOM web captures without editing web code!
        smh_fg_meta: Optional[Dict[str, Any]] = fetch_live_smh_fg_snapshot() if div in ("TOM", "GBA") else None
        tom_brief_pkg: Optional[Dict[str, Any]] = None
        if div == "TOM":
            tom_brief_pkg = build_tom_daily_smh_fg_briefing_package(smh_fg_meta, slot_id=slot_id, rot_q_seed=rot_q_seed)
            # Keep the duplicate-gate-verified winner title unless the story package is also unique within 21d
            ok_pkg_dup, _, _ = check_21d_duplicate_cooldown_gate(
                "TOM", tid, tom_brief_pkg["yt_title"], tom_brief_pkg["spoken_script"],
                recent_records=recent_div_uploads, today_date=now_kst.date(),
            )
            if ok_pkg_dup:
                title = tom_brief_pkg["yt_title"]
                slide_body = tom_brief_pkg["slide_body"]
                desc = tom_brief_pkg["description"]
                pinned_comment = tom_brief_pkg["pinned_comment"]
            else:
                # Re-sync spoken script & IG caption strictly to the already 21d-verified `title` + `slide_body` (Standing Directive #61!)
                tom_brief_pkg["yt_title"] = title if "#shorts" in title.lower() else f"{title[:88]} #Shorts"
                tom_brief_pkg["spoken_script"] = build_seamless_loop_script("TOM", slide_body, lang="en")
                tom_brief_pkg["slide_body"] = slide_body
                tom_brief_pkg["ig_caption"] = build_ig_caption_with_line1_cta(
                    div="TOM",
                    title=title,
                    slide_body=slide_body,
                    either_or_q=either_or_q,
                    go_ig_url=utm_ig,
                )

        srt_stub = (
            f"1\n00:00:00,000 --> 00:00:04,500\n{title}\n\n"
            f"2\n00:00:04,600 --> 00:00:18,000\n{slide_body[:130]}\n\n"
            f"3\n00:00:18,200 --> 00:00:28,000\n{either_or_q}\n"
        )

        # HERO Music-First Trot MV Mode (HQ Directive #45 Surgery C):
        # 1-line mother/hometown emotional story + fresh song×slice climax (21-day song×slice cooldown + 3-day same-song cooldown!)
        hero_mv_song: Optional[Dict[str, Any]] = None
        hero_mv_slice: Optional[Dict[str, Any]] = None
        hero_song_slice_key = ""
        vocal_track: Optional[Path] = None
        vocal_highlight_sec = 0.0
        if div == "HERO":
            try:
                hero_cat = load_hero_trot_mv_catalog()
            except RuntimeError as sync_err:
                print(f"[AUTO-GATE BLOCKED] HERO lyric sync gate: {sync_err}", flush=True)
                alerts.append(f"HERO sync gate blocked: {sync_err}")
                continue
            if hero_cat and hero_cat.get("songs"):
                songs_list = hero_cat["songs"]
                rot_idx = doy * 2 + (1 if slot_id == "SLOT_B" else 0)
                utm_yt = build_ab_go_link("HERO", "yt", ab_track)
                utm_ig = build_ab_go_link("HERO", "ig", ab_track)
                chosen_hero, hero_rejs = select_hero_mv_candidate_with_fallback(
                    songs_list=songs_list,
                    rot_idx=rot_idx,
                    recent_records=recent_div_uploads,
                    today_date=now_kst.date(),
                    utm_yt=utm_yt,
                    utm_ig=utm_ig,
                    disclosure_footer=disclosure_footer,
                    cooldown_days=DUPLICATE_COOLDOWN_DAYS,
                    similarity_threshold=DUPLICATE_SIMILARITY_MAX,
                    max_opener_retries_per_pair=5,
                )
                if chosen_hero is None:
                    print(
                        f"  [DUPLICATE 21D GATE SKIP] HERO all fallback candidates ({len(hero_rejs)} tried) blocked "
                        f"(sample={hero_rejs[0]['reasons'][:2] if hero_rejs else []}) -> safe skip!",
                        flush=True,
                    )
                    continue
                if hero_rejs:
                    print(
                        f"  [HERO FALLBACK RECOVERED] skipped {len(hero_rejs)} blocked candidate(s) "
                        f"(first={hero_rejs[0].get('topic_id')}:{hero_rejs[0]['reasons'][:1]}) -> selected {chosen_hero['topic_id']}",
                        flush=True,
                    )
                hero_mv_song = chosen_hero["_song"]
                hero_mv_slice = chosen_hero["_slice"]
                hero_song_slice_key = f"{chosen_hero['hero_song_id']}:{chosen_hero['hero_slice_id']}"
                tid = str(chosen_hero["topic_id"])
                title = str(chosen_hero["title"])
                opener_chosen = str(chosen_hero["_opener"])
                either_or_q = str(chosen_hero["_either_or_q"])
                hero_copy = chosen_hero["_hero_copy"]
                slide_body = hero_copy["slide_body"]
                pinned_comment = hero_copy["pinned_comment"]
                desc = hero_copy["desc"]
                srt_stub = str(chosen_hero.get("_srt_stub") or "") or srt_stub
                vocal_track = (
                    (HERO_VOCAL_POOL_DIR / hero_mv_song["filename"])
                    if (dry_run and (HERO_VOCAL_POOL_DIR / hero_mv_song["filename"]).exists())
                    else ensure_hero_vocal_track(doy, r2_key_override=hero_mv_song.get("r2_key"), filename_override=hero_mv_song.get("filename"))
                )
                vocal_highlight_sec = float(hero_mv_slice.get("duration_sec", 34.0)) if (vocal_track is not None or dry_run) else 0.0
            if vocal_track is None and not dry_run:
                vocal_track = ensure_hero_vocal_track(doy)
                vocal_highlight_sec = 14.0 if vocal_track is not None else 0.0
            elif vocal_highlight_sec == 0.0 and dry_run:
                vocal_track = select_hero_vocal_track(doy)
                vocal_highlight_sec = 34.0

        # Standing Directive #70 (2026-12-07 Chairman Mandate):
        # ZERO paid tier price pre-exposure ($9/$29/$199) in SNS descriptions — lead ONLY with 100% free tools!
        if div == "TOM" and "truthofmarket.com/go/yt" not in desc:
            desc = (
                f"{desc}\n\n"
                "Free 60-Second Retirement Stress-Test: https://truthofmarket.com/go/yt\n"
                "Free 2-Page 2000-2025 Historical Sample PDF: https://truthofmarket.com/go/yt-sample"
            )

        # Optional 1-line fixed Brand Series Signature on YT description (fail-open, em-dash & length guarded)
        desc = append_brand_signature(div, desc, channel="yt", max_total_len=4900)
        desc = dedupe_youtube_description_title(title, desc)

        # Optional non-destructive Swarm Explore 20% pinned-comment bridge (Hard-Gate verified, preserves URL & disclosures!)
        if swarm_pinned_bridge and hill_climb_quota_mode == "swarm_explore_20":
            ok_sb, _ = check_promo_hard_gate(div, swarm_pinned_bridge, surface="youtube_comment")
            if ok_sb and swarm_pinned_bridge not in pinned_comment:
                pinned_comment = f"{swarm_pinned_bridge}\n{pinned_comment}"

        # Device 1 (2026-11-28): `$0` Deterministic Taste Gate (100-pt Rubric, 85-pt Threshold, Max 3 Rewrites)
        # Standing Directive #61: NEVER accept a taste rewrite that breaks title-script coherence or loses body sentences!
        pre_taste_spoken = (
            tom_brief_pkg["spoken_script"]
            if (div == "TOM" and tom_brief_pkg)
            else (slide_body if div == "HERO" else build_natural_spoken_hook(div, title, slide_body, smh_fg_meta, either_or_q))
        )
        taste_res = evaluate_and_refine_for_taste(
            div=div,
            title=title,
            spoken_script=pre_taste_spoken,
            speech_bubble=swarm_speech_bubble,
            cta=cta_line,
        )
        refined_spoken_override: Optional[str] = None
        taste_speech_bubble = str(taste_res["candidate"].get("speech_bubble") or "").strip() or title[:15]
        if taste_res["attempts_used"] > 0 and taste_res["evaluation"]["compliance_ok"]:
            if div in ("KFG", "GBA", "KFK", "TOM"):
                cand_ref_script = str(taste_res["candidate"]["spoken_script"]).strip()
                cand_ref_title = title
                init_b1 = (taste_res["history"][0].get("feedback") or [""])[0] if taste_res.get("history") else ""
                if "[항목1:0/25]" in init_b1 and len(taste_res["candidate"]["title"]) >= 12:
                    cand_ref_title = taste_res["candidate"]["title"][:95]
                ok_coh, _ = check_script_audio_integrity_gate(
                    div=div,
                    title=cand_ref_title,
                    spoken_script=cand_ref_script,
                    desc=desc,
                    enforce_tom_compact=(div == "TOM"),
                )
                if ok_coh:
                    refined_spoken_override = cand_ref_script
                    title = cand_ref_title
            elif div == "HERO":
                cand_ref_script = str(taste_res["candidate"]["spoken_script"]).strip()
                if len(cand_ref_script) >= 24:
                    refined_spoken_override = cand_ref_script
                    slide_body = cand_ref_script

        # Module 2 Fail-Closed 85-Point Taste Cutoff + 900x1250 / 0.13s Frame Spec Gate (ZERO <85 leakage!)
        if int(taste_res.get("final_score") or 0) < TASTE_PASS_THRESHOLD:
            print(
                f"[TASTE_85_FAIL_CLOSED_BLOCKED] {div} {tid}: final_score={taste_res.get('final_score')}/100 < {TASTE_PASS_THRESHOLD} "
                f"(retries={taste_res.get('attempts_used')})",
                flush=True,
            )
            alerts.append(f"{div} taste<85 blocked: {taste_res.get('final_score')}/100")
            continue
        from reels_frame_spec import SAFE_X0 as _RSX0, SAFE_X1 as _RSX1, SAFE_Y0 as _RSY0, SAFE_Y1 as _RSY1, validate_reels_frame_spec
        frame_spec_chk = validate_reels_frame_spec(
            div=div,
            overlay_boxes=[(_RSX0, _RSY0, _RSX1, _RSY1)],
            first_numeric_sec=0.10,
            opening_text=refined_spoken_override or pre_taste_spoken or title,
            taste_score=int(taste_res.get("final_score") or 0),
            cover_has_subtitle_bar=False,
            cover_dark_scrim_alpha=0.0,
            has_zero_sec_motion=True,
        )
        if not frame_spec_chk["ok"]:
            print(f"[MODULE2_FRAME_SPEC_BLOCKED] {div} {tid}: {frame_spec_chk['errors']}", flush=True)
            alerts.append(f"{div} frame_spec blocked: {frame_spec_chk['errors']}")
            continue

        # 2026-12-08 Repair #3 Fail-Closed Single `topic_id` Lock + HERO Dynamic `{song_title}` & 2-Link Gate
        from real_ui_mobile_recorder import extract_topic_focus_metric as _extract_focus_metric
        _cur_focus_metric = _extract_focus_metric(div, title, slide_body, smh_fg_meta=smh_fg_meta)
        _cur_song_title = str((hero_mv_song or {}).get("title") or "") if div == "HERO" else ""
        ok_tb, tb_errs = validate_atomic_topic_bundle(
            div=div,
            topic_id=tid,
            title=title,
            focus_metric=_cur_focus_metric,
            desc=desc,
            comment_question=either_or_q,
            song_title=_cur_song_title,
        )
        if not ok_tb:
            print(f"[ATOMIC_TOPIC_BUNDLE_BLOCKED] {div} {tid}: {tb_errs}", flush=True)
            alerts.append(f"{div} topic_bundle blocked: {tb_errs}")
            continue

        # Standing Directive #61 Pre-Upload Fail-Closed Audio/Script Integrity Gate (0 body evaporation, 0 truncated endings, 0 topic mismatch)
        if div != "HERO":
            final_check_spoken = refined_spoken_override or pre_taste_spoken
            ok_int61, int61_errs = check_script_audio_integrity_gate(
                div=div,
                title=title,
                spoken_script=final_check_spoken,
                desc=desc,
                enforce_tom_compact=(div == "TOM"),
            )
            if not ok_int61:
                print(f"[DIRECTIVE #61 INTEGRITY GATE BLOCKED] {div} {tid}: {int61_errs}", flush=True)
                alerts.append(f"{div} directive61 blocked: {int61_errs}")
                continue

        # Scrub any stacked em-dashes across title+desc+srt_stub (Standing Directive #35: max 2 em-dashes combined) before Hard Gate!
        if (title.count("—") + desc.count("—") + srt_stub.count("—")) > 2:
            _lg = DIV_LANG_MAP.get(div, "en")
            title, _ = scrub_ai_slop(title, lang=_lg, max_em_dashes=0, is_html=False)
            desc, _ = scrub_ai_slop(desc, lang=_lg, max_em_dashes=1, is_html=False)
            srt_stub, _ = scrub_ai_slop(srt_stub, lang=_lg, max_em_dashes=0, is_html=False)
            if (title.count("—") + desc.count("—") + srt_stub.count("—")) > 2:
                _sep = "、" if _lg == "ja" else (", " if _lg == "ko" else " - ")
                title = title.replace("—", _sep)
                desc = desc.replace("—", _sep)
                srt_stub = srt_stub.replace("—", _sep)

        # HQ Directive #45 Surgery A: Final Fail-Closed 21-day & >0.50 title/script similarity check (ZERO prefix-swap bypass!)
        ok_dup_final, dup_final_errs, dup_final_meta = check_21d_duplicate_cooldown_gate(
            div=div,
            topic_id=tid,
            title=title,
            script=refined_spoken_override or pre_taste_spoken,
            recent_records=recent_div_uploads,
            today_date=now_kst.date(),
            cooldown_days=DUPLICATE_COOLDOWN_DAYS,
            similarity_threshold=DUPLICATE_SIMILARITY_MAX,
            hero_song_id=(str(hero_mv_song.get("song_id") or "") if hero_mv_song else ""),
            hero_slice_id=(str(hero_mv_slice.get("slice_id") or "") if hero_mv_slice else ""),
        )
        if not ok_dup_final:
            print(f"  [DUPLICATE 21D FINAL GATE SKIP] {div} {tid}: {dup_final_errs}", flush=True)
            continue

        ok_txt, errs = check_text_gate(div, title, desc, srt_stub, vocal_highlight_sec=vocal_highlight_sec)
        if not ok_txt:
            print(f"[AUTO-GATE BLOCKED] {div} {tid}: {errs}", flush=True)
            alerts.append(f"{div} gate blocked: {errs}")
            continue

        # HQ Directive #45 Surgery C: HERO 15-min longform reduced to <= 1x/week (Friday ONLY!)
        hero_radio_day = (div == "HERO" and weekday == 4)
        target_aspect = "9:16"
        vault_clip: Optional[Dict[str, Any]] = None
        bg_local_path: Optional[Path] = None
        d72_hero_bg_clips: List[Path] = []
        flow_bg_meta: Dict[str, Any] = {"flow_clip_id": None, "flow_r2_key": None, "flow_resolution": None, "flow_source": "static_fallback"}

        if div == "HERO":
            # Standing Directive #72: Prefer cloud-repo normalized Flow clips (`cloud_automation/assets/flow_clips/hero/`)
            # via Smart LRU + story keyword matching (`재봉틀`/`강변노을`/`눈내리는정류장`/`새벽라디오`) so GitHub Actions
            # Linux runners render crisp 1080x1920 real-action backdrops with ZERO web UI captures and ZERO missing paths!
            d72_hero_sel = select_flow_clip_smart_lru(
                div="HERO",
                topic_id=tid,
                title=title,
                script=f"{opener_chosen} {slide_body}",
                clips_root=D72_FLOW_CLIPS_ROOT,
                persist_lru=(not dry_run),
            )
            if d72_hero_sel.get("clip_path") and Path(str(d72_hero_sel["clip_path"])).exists():
                bg_local_path = Path(str(d72_hero_sel["clip_path"]))
                d72_hero_bg_clips.append(bg_local_path)
                d72_hero_sel2 = select_flow_clip_smart_lru(
                    div="HERO",
                    topic_id=tid,
                    title=title,
                    script=f"{opener_chosen} {slide_body}",
                    clips_root=D72_FLOW_CLIPS_ROOT,
                    persist_lru=False,
                    exclude_clip_ids=[str(d72_hero_sel.get("clip_id") or "")],
                )
                if d72_hero_sel2.get("clip_path") and Path(str(d72_hero_sel2["clip_path"])).exists():
                    d72_hero_bg_clips.append(Path(str(d72_hero_sel2["clip_path"])))
                flow_bg_meta = {
                    "flow_clip_id": d72_hero_sel.get("clip_id"),
                    "flow_r2_key": None,
                    "flow_resolution": "1080x1920",
                    "flow_aspect_ratio": "9:16",
                    "flow_source": f"d72_cloud_flow_clips_lru:{d72_hero_sel.get('selection_mode', 'smart_lru')}",
                }
            else:
                vault_clip = select_flow_vault_clip(
                    flow_manifest,
                    div=div,
                    stage=int(matrix_meta["stage"]),
                    hook_type=str(matrix_meta["hook_type"]),
                    aspect_ratio=target_aspect,
                    ab_arm=str(matrix_meta["ab_arm"]),
                    increment=(not dry_run),
                    story_text=f"{title} {opener_chosen} {slide_body}",
                )
                if vault_clip:
                    if not dry_run:
                        flow_manifest_dirty = True
                        local_p = Path(str(vault_clip.get("local_path", "")))
                        if local_p.exists():
                            bg_local_path = local_p
                        elif vault_clip.get("r2_key"):
                            bg_local_path = fetch_flow_vault_clip_from_r2(
                                str(vault_clip["r2_key"]),
                                WORK_DIR / "flow_vault_cache" / f"{vault_clip['clip_id']}.mp4",
                                bucket=str(vault_clip.get("r2_bucket", "")),
                            )
                    flow_bg_meta = {
                        "flow_clip_id": vault_clip.get("clip_id"),
                        "flow_r2_key": vault_clip.get("r2_key"),
                        "flow_resolution": vault_clip.get("resolution"),
                        "flow_aspect_ratio": vault_clip.get("aspect_ratio"),
                        "flow_source": "flow_vault_r2_master",
                    }
        elif ab_track == "slot_b_flow_broll" and flow_elig.get("eligible") and flow_elig.get("selected_clip"):
            vault_clip = dict(flow_elig["selected_clip"])
            bg_local_path = Path(flow_elig["clip_path"]) if flow_elig.get("clip_path") else None
            if not dry_run:
                # Sync used_count back to flow_manifest entry for full vault observability
                sel_cid = str(vault_clip.get("clip_id") or "")
                for mc in (flow_manifest.get("clips") or []):
                    if str(mc.get("clip_id") or "") == sel_cid:
                        mc["used_count"] = int(mc.get("used_count", 0)) + 1
                        mc["last_used_kst"] = now_kst.strftime("%Y-%m-%d %H:%M:%S KST")
                        flow_manifest_dirty = True
                        break
            flow_bg_meta = {
                "flow_clip_id": vault_clip.get("clip_id"),
                "flow_r2_key": vault_clip.get("r2_key"),
                "flow_resolution": vault_clip.get("resolution"),
                "flow_aspect_ratio": vault_clip.get("aspect_ratio"),
                "flow_source": f"flow_vault_slot_b_broll:{flow_elig.get('asset_source', 'r2')}",
            }

        planned_ui_target = select_real_ui_rotation_target(div, rotation_seed=rot_q_seed) if div != "HERO" else None
        ui_gate_info: Dict[str, Any] = {
            "target_id": planned_ui_target.get("target_id") if planned_ui_target else None,
            "target_url": planned_ui_target.get("url") if planned_ui_target else None,
            "fallback_to_primary": False,
        }
        cover_meta: Dict[str, Any] = {}
        yt_res: Dict[str, Any] = {}
        ig_res: Dict[str, Any] = {}
        status = "dry_run_validated"
        rendered_dur = 0.0

        if not dry_run:
            out_mp4 = WORK_DIR / f"{div}_{today_str}_{slot_id}.mp4"
            ig_out_mp4 = WORK_DIR / f"{div}_{today_str}_{slot_id}.ig.mp4"
            tts_mp3: Optional[Path] = None
            rendered_mp4: Optional[Path] = None
            ig_rendered_mp4: Optional[Path] = None
            spoken_script_actual: str = ""
            broll_intro_p: Optional[Path] = None
            if div == "HERO" and hero_mv_song and hero_mv_slice and vocal_track and vocal_track.exists():
                hero_srt_cues: List[Tuple[float, float, str, str]] = []
                spoken_script_actual = f"{title} {opener_chosen} {slide_body}".strip()
                hero_d73_dir = D72_FLOW_CLIPS_ROOT / "hero"
                if hero_d73_dir.is_dir() and any(hero_d73_dir.glob("*.mp4")):
                    from hero_vocal_sync import lint_and_fix_korean_particle_spacing
                    _hero_timed_cues: List[Tuple[float, float, str]] = []
                    _hero_cues: List[str] = []
                    for c in (hero_mv_slice.get("cues") or []):
                        if len(c) >= 4 and "♪" not in str(c[2]):
                            _ltxt, _ = lint_and_fix_korean_particle_spacing(
                                f"{str(c[2]).strip()} {str(c[3]).strip()}".strip()
                            )
                            if _ltxt:
                                _hero_timed_cues.append((float(c[0]), float(c[1]), _ltxt))
                                _hero_cues.append(_ltxt)
                    if not _hero_cues:
                        _hero_cues = [opener_chosen or title, slide_body[:36]]
                    d73_hero_res = compose_directive73_notts_short(
                        div="HERO",
                        lang="ko",
                        spoken_script=spoken_script_actual,
                        hook_copy=(opener_chosen or re.sub(r"#\S+", "", str(title or "")).strip()),
                        out_mp4=out_mp4,
                        punchline_cues=_hero_cues,
                        hero_timed_cues=(_hero_timed_cues or None),
                        hero_song_id=str(hero_mv_song.get("song_id") or ""),
                        real_ui_mp4=None,  # HERO emotional exception: ZERO web UI!
                        flow_clip_paths=(d72_hero_bg_clips or None),
                        hero_vocal_mp3=vocal_track,
                        hero_start_sec=max(10.0, float(hero_mv_slice.get("start_sec") or 41.77)),
                        topic_id=tid,
                        title=title,
                        out_ig_mp4=ig_out_mp4,
                        clips_root=D72_FLOW_CLIPS_ROOT,
                        persist_lru=(not dry_run),
                    )
                    rendered_mp4 = Path(d73_hero_res["out_mp4"])
                    rendered_dur = float(d73_hero_res["duration_sec"])
                    srt_stub = str(d73_hero_res["srt_text"])
                    ig_rendered_mp4 = ig_out_mp4 if ig_out_mp4.exists() else None
                else:
                    rendered_mp4, rendered_dur = render_hero_trot_music_short_mp4(
                        song=hero_mv_song,
                        sl=hero_mv_slice,
                        bg_clips=(d72_hero_bg_clips or ([bg_local_path] if bg_local_path else [])),
                        song_mp3=vocal_track,
                        out_mp4=out_mp4,
                        srt_cues_out=hero_srt_cues,
                        opener_story=opener_chosen,
                        out_ig_mp4=ig_out_mp4,
                    )
                    ig_rendered_mp4 = ig_out_mp4 if ig_out_mp4.exists() else None
                    if hero_srt_cues:
                        _srt_sym_re2 = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
                        srt_stub = "\n".join(
                            f"{ci}\n{_fmt_srt_ts(a)} --> {_fmt_srt_ts(b)}\n"
                            + (f"{_srt_sym_re2.sub('', l1).strip()}\n{_srt_sym_re2.sub('', l2).strip()}".strip())
                            + "\n"
                            for ci, (a, b, l1, l2) in enumerate(hero_srt_cues, start=1)
                        )
            else:
                # Standing Directive #65 (P0-1 / P0-2 / P0-3):
                # - Separate YouTube MP4 (`out_mp4`) vs Clean Instagram Reels MP4 (`ig_out_mp4`, ZERO yellow CTA / /go/yt!)
                # - ZERO `record_html_motion_chart_clip` (`PUBLIC DATA BENCHMARK`) and ZERO 3-line summary table in Shorts/Reels!
                # - Topic-matched & `smh_fg_meta` data-verified `record_mobile_real_ui_clip`!
                try:
                    ui_mp4 = WORK_DIR / f"{div}_{today_str}_{slot_id}.real_ui.mp4"
                    spoken_script = (
                        refined_spoken_override
                        if refined_spoken_override
                        else (
                            tom_brief_pkg["spoken_script"]
                            if (div == "TOM" and tom_brief_pkg)
                            else build_natural_spoken_hook(div, title, slide_body, smh_fg_meta, either_or_q)
                        )
                    )
                    _sp_lang = DIV_LANG_MAP.get(div, "en")
                    spoken_script, _ = scrub_ai_slop(spoken_script or "", lang=_sp_lang, max_em_dashes=0, is_html=False)
                    if "—" in spoken_script:
                        _sp_sep = "、" if _sp_lang == "ja" else (", " if _sp_lang == "ko" else " - ")
                        spoken_script = re.sub(r"\s*—\s*", _sp_sep, spoken_script).strip()
                    spoken_script_actual = spoken_script
                    # Standing Directive #68: 3D character drama (`slot_b_flowchar` / `compose_flow_short_drama_short`)
                    # is PERMANENTLY RETIRED across ALL divisions! Unified faceless B-roll (1.5~2.2s) + real-UI/single metric.
                    _, ui_gate_info = record_mobile_real_ui_clip(
                        div, ui_mp4,
                        duration_sec=12.0 if div == "TOM" else 11.0,
                        rotation_seed=rot_q_seed,
                        smh_fg_meta=smh_fg_meta,
                        episode_title=title,
                        episode_body=slide_body,
                    )
                    # Standing Directive #69 (Task 3): Record live mobile `kidsfit.co.kr` 1-min free
                    # expected-height calculation/result screen for ALL KFK Shorts/Reels (SLOT_A & SLOT_B)
                    # so the final 3.5s (`real_ui` tail) bridges directly to the actual site UX while
                    # mid-video `focus_body` stays on `#65` P0-3 topic-matched single-metric focus!
                    kfk_tail_ui_mp4: Optional[Path] = None
                    if div == "KFK":
                        cand_tail_mp4 = WORK_DIR / f"{div}_{today_str}_{slot_id}.kfk_live_tail.mp4"
                        try:
                            kfk_tail_ui_mp4, kfk_tail_meta = record_kfk_expected_height_result_ui_clip(
                                cand_tail_mp4,
                                duration_sec=4.0,
                            )
                            ui_gate_info["kfk_tail_real_ui"] = {
                                "ok": True,
                                "target_id": kfk_tail_meta.get("target_id"),
                                "reached_result_screen": bool(kfk_tail_meta.get("reached_result_screen")),
                            }
                        except Exception as tail_err:
                            kfk_tail_ui_mp4 = None
                            ui_gate_info["kfk_tail_real_ui"] = {
                                "ok": False,
                                "fallback": "topic_focus_mp4",
                                "error": f"{type(tail_err).__name__}:{str(tail_err)[:120]}",
                            }
                    # Standing Directive #73 Zero-TTS Age-Segmented 3-Preset Composer:
                    # - KFK/KFG (3040 Parents): 13.5~15.0s, 72px, UI tap SFX + acoustic BGM (-14 LUFS)
                    # - GBA/TOM (5070 Finance): 20.0~23.0s, 4 cuts x 4.5~5.5s, 92px, calm paper/piano SFX + minimal piano BGM (-14 LUFS)
                    # - ZERO AI TTS (`edge-tts` removed!), soft gradient scrim subtitles, 0 orphan chunks!
                    d72_div_dir = D72_FLOW_CLIPS_ROOT / div.lower()
                    d72_has_clips = d72_div_dir.is_dir() and any(d72_div_dir.glob("*.mp4"))
                    if d72_has_clips:
                        d73_hook_txt = re.sub(r"#\S+", "", str(title or "")).strip()
                        d73_res = compose_directive73_notts_short(
                            div=div,
                            lang=DIV_LANG_MAP.get(div, "en"),
                            spoken_script=spoken_script,
                            hook_copy=d73_hook_txt,
                            out_mp4=out_mp4,
                            real_ui_mp4=(kfk_tail_ui_mp4 if (div == "KFK" and kfk_tail_ui_mp4 and kfk_tail_ui_mp4.exists()) else ui_mp4),
                            smh_fg_meta=smh_fg_meta,
                            topic_id=tid,
                            title=title,
                            out_ig_mp4=ig_out_mp4,
                            clips_root=D72_FLOW_CLIPS_ROOT,
                            persist_lru=(not dry_run),
                        )
                        rendered_mp4 = Path(d73_res["out_mp4"])
                        rendered_dur = float(d73_res["duration_sec"])
                        srt_stub = str(d73_res["srt_text"])
                        lru_sel = d73_res.get("lru_selection") or {}
                        if lru_sel.get("clip_path") and Path(str(lru_sel["clip_path"])).exists():
                            broll_intro_p = Path(str(lru_sel["clip_path"]))
                        flow_bg_meta = {
                            "flow_clip_id": lru_sel.get("clip_id"),
                            "flow_r2_key": None,
                            "flow_resolution": "1080x1920",
                            "flow_aspect_ratio": "9:16",
                            "flow_source": f"d73_notts_cloud_flow_clips_lru:{lru_sel.get('selection_mode', 'smart_lru')}",
                        }
                    else:
                        broll_intro_p = (
                            Path(flow_elig["clip_path"])
                            if (ab_track == "slot_b_flow_broll" and flow_elig.get("eligible") and flow_elig.get("clip_path"))
                            else None
                        )
                        rendered_mp4, rendered_dur, srt_stub = compose_zero_ai_short(
                            div=div,
                            lang=DIV_LANG_MAP.get(div, "en"),
                            voice_id=pt["voice_id"],
                            spoken_script=spoken_script,
                            faceless_stock_mp4=None,
                            real_ui_mp4=ui_mp4,
                            motion_chart_mp4=None,
                            out_mp4=out_mp4,
                            top_live_banner=(tom_brief_pkg["top_live_banner"] if (div == "TOM" and tom_brief_pkg) else ""),
                            slot_b_flow_broll_mp4=broll_intro_p,
                            slot_b_broll_sec=clamp_flow_hook_duration_sec(
                                flow_elig.get("intro_sec"),
                                clip_meta=flow_elig.get("selected_clip"),
                            ),
                            slot_b_zoom_factor=float(flow_elig.get("zoom_factor") or 1.04),
                            out_ig_mp4=ig_out_mp4,
                            kfk_tail_real_ui_mp4=kfk_tail_ui_mp4,
                        )
                    ig_rendered_mp4 = ig_out_mp4 if ig_out_mp4.exists() else None
                    ui_mp4.unlink(missing_ok=True)
                    if kfk_tail_ui_mp4 is not None:
                        kfk_tail_ui_mp4.unlink(missing_ok=True)
                except RealUIAutoGateError as gate_err:
                    print(f"[REAL-UI AUTO-GATE ABORT] {div}: {gate_err}", flush=True)
                    alerts.append(f"REAL_UI_GATE_BLOCKED {div}: {gate_err}")
                    rendered_mp4 = None
                except Exception as comp_err:
                    print(f"[ZERO-AI COMPOSER ERR] {div}: {comp_err}", flush=True)
                    alerts.append(f"COMPOSE_ERR {div}: {comp_err}")
                    rendered_mp4 = None
            if rendered_mp4 and rendered_mp4.exists():
                if yt_already:
                    yt_res = {"ok": False, "skipped": "yt_daily_1per_div_already_done"}
                else:
                    # 2026-12-08 Repair #2 Hard Gate: NEVER upload external CC (`captions.insert`) over Burn-in Shorts!
                    do_srt = False
                    yt_res = upload_youtube_short_v3(
                        div, rendered_mp4, title, desc, srt_stub, pinned_comment,
                        upload_srt=do_srt, has_burnin_subtitles=True,
                    )
                if ig_already:
                    ig_res = {"ok": False, "skipped": "ig_slot_already_done"}
                else:
                    from caption_check import build_canonical_5line_ig_caption, check_ig_caption_5rules
                    ig_caption = build_canonical_5line_ig_caption(
                        div=div,
                        hook_l1=title.replace("#Shorts", "").strip(),
                        body_l2=slide_body,
                        save_l3=either_or_q or "",
                        meta_l4=disclosure_footer or "",
                    )
                    ig_5r = check_ig_caption_5rules(div, ig_caption)
                    ok_ig_c, ig_c_errs = check_promo_hard_gate(div, ig_caption, surface="ig_caption")
                    ok_match, match_errs = assert_caption_matches_video_script(
                        div, spoken_script_actual or slide_body, ig_caption, title=title
                    )
                    if not ig_5r["ok"]:
                        ig_res = {"ok": False, "error": f"ig_caption_5rules_blocked:{ig_5r['errors']}"}
                    elif not ok_ig_c:
                        ig_res = {"ok": False, "error": f"ig_caption_hard_gate_blocked:{ig_c_errs}"}
                    elif not ok_match:
                        ig_res = {"ok": False, "error": f"ig_caption_script_mismatch_blocked:{match_errs}"}
                    else:
                        ts_now = int(time.time())
                        cover_png = WORK_DIR / f"{div}_{today_str}_{slot_id}_{ts_now}_cover.png"
                        cover_key = f"covers/{today_str}/{div}_{slot_id}_{ts_now}.png"
                        cover_bg_src = (
                            broll_intro_p
                            if (broll_intro_p and Path(broll_intro_p).exists())
                            else (ig_rendered_mp4 if (ig_rendered_mp4 and ig_rendered_mp4.exists()) else rendered_mp4)
                        )
                        try:
                            cover_meta = render_dynamic_reel_cover_png(
                                div=div,
                                title=title,
                                out_png=cover_png,
                                episode_seed=rot_q_seed,
                                slot_id=slot_id,
                                date_str=today_str,
                                smh_fg_meta=smh_fg_meta,
                                bg_video_path=cover_bg_src,
                            )
                        except Exception as cov_err:
                            print(f"  [IG COVER FALLBACK -> thumb_offset=500] {div}: {cov_err}", flush=True)
                            cover_png = None  # type: ignore[assignment]
                        try:
                            if not (ig_rendered_mp4 and ig_rendered_mp4.exists()):
                                ig_res = {"ok": False, "error": "ig_clean_mp4_missing_refusing_youtube_mp4"}
                            else:
                                ig_res = publish_instagram_reel_via_r2(
                                    div,
                                    ig_rendered_mp4,
                                    ig_caption,
                                    f"reels/{today_str}/{div}_{slot_id}_{ts_now}.mp4",
                                    hist=hist,
                                    cover_png_path=cover_png,
                                    cover_ascii_key=cover_key if cover_png else "",
                                    ab_track=ab_track,
                                    now_kst_override=now_kst,
                                )
                        finally:
                            try:
                                if cover_png and Path(cover_png).exists():
                                    Path(cover_png).unlink(missing_ok=True)
                            except Exception:
                                pass
                try:
                    rendered_mp4.unlink(missing_ok=True)
                    if ig_rendered_mp4:
                        ig_rendered_mp4.unlink(missing_ok=True)
                    if tts_mp3:
                        tts_mp3.unlink(missing_ok=True)
                except Exception:
                    pass
                yt_ok = bool(yt_res.get("ok"))
                ig_ok = bool(ig_res.get("ok"))
                if yt_ok and ig_ok:
                    status = "published_live_yt_ig"
                elif yt_ok or ig_ok:
                    status = "published_partial"
                elif yt_res.get("quota_exceeded"):
                    status = "yt_quota_deferred"
                else:
                    status = "queued_or_awaiting_secrets"
                if (not dry_run) and (yt_ok or ig_ok):
                    increment_episode(div, dry_run=False)
                if (not yt_ok) and (not yt_res.get("skipped")) and (not yt_res.get("quota_exceeded")):
                    alerts.append(f"YT {div}: {yt_res}")
                if (not ig_ok) and (not ig_res.get("skipped")):
                    alerts.append(f"IG {div}: {ig_res}")
            else:
                status = "render_failed"
                alerts.append(f"RENDER {div}: failed to compose mp4")

        vault_attr = collect_episode_vault_attribution(
            vault_clip=vault_clip,
            flow_elig=flow_elig,
            ab_track=ab_track,
        )
        # HQ Directive #45 Surgery D: Related Video (16:9 Guide) + Blue Clickable Link Bridge Audit Log
        link_bridge_audit = build_short_link_bridge_audit(
            div=div,
            desc=desc,
            pinned_comment=pinned_comment,
            yt_video_id=yt_res.get("video_id"),
            playlist_linked_ok=bool(yt_res.get("playlist_linked_ok")),
        )
        print(
            f"  [LINK BRIDGE AUDIT] {div:4s} | bridge_ok={link_bridge_audit['bridge_ok']} "
            f"| related_16x9={link_bridge_audit['related_video_id']} "
            f"| playlist={link_bridge_audit['official_playlist_id']}(linked={link_bridge_audit['playlist_linked_ok']}) "
            f"| blue_desc={link_bridge_audit['desc_blue_link_ok']} blue_cmt={link_bridge_audit['comment_blue_link_ok']}"
            + (f" | missing={link_bridge_audit['missing_items']}" if link_bridge_audit["missing_items"] else ""),
            flush=True,
        )
        planned.append({
            "div": div,
            "slot": slot_id,
            "topic_id": tid,
            "title": yt_res.get("final_title") or title,
            "spoken_script_excerpt": (refined_spoken_override or pre_taste_spoken)[:240],
            "hero_song_slice_key": hero_song_slice_key or None,
            "link_bridge_audit": link_bridge_audit,
            "yt_playlist_linked_ok": bool(yt_res.get("playlist_linked_ok")),
            "official_playlist_id": link_bridge_audit["official_playlist_id"],
            "template_mode": pt["template_mode"],
            "voice_id": pt["voice_id"],
            "signature_space": pt["signature_space"],
            "hud_safe_y_min": pt["hud_safe_y_min"],
            "pinned_comment": pinned_comment,
            "srt_gate_passed": True,
            "hero_vocal_track": vocal_track.name if vocal_track else None,
            "hero_vocal_highlight_sec": vocal_highlight_sec if div == "HERO" else None,
            "rendered_duration_sec": round(rendered_dur, 2),
            "yt_video_id": yt_res.get("video_id"),
            "yt_srt_ok": yt_res.get("srt_ok"),
            "yt_comment_ok": yt_res.get("comment_ok"),
            "yt_status": "ok" if yt_res.get("ok") else (yt_res.get("skipped") or ("quota" if yt_res.get("quota_exceeded") else yt_res.get("error") or yt_res.get("http_error"))),
            "ig_media_id": ig_res.get("media_id"),
            "ig_live_recent_media_id": ig_res.get("live_recent_media_id"),
            "ig_live_count_24h": ig_res.get("live_count_24h"),
            "ig_status": "ok" if ig_res.get("ok") else (ig_res.get("skipped") or ig_res.get("error") or ig_res.get("http_error")),
            **matrix_meta,
            **flow_bg_meta,
            **vault_attr,
            **(smh_fg_meta or {}),
            "utm_yt": utm_yt,
            "utm_ig": utm_ig,
            "ab_track": ab_track,
            "utm_content_ab": matrix_meta["utm_content_ab"],
            "flow_fallback_reason": flow_fallback_reason,
            "flow_character_clip_id": (flow_elig.get("selected_clip") or {}).get("clip_id") if ab_track == "slot_b_flowchar" else None,
            "flow_broll_clip_id": (flow_elig.get("selected_clip") or {}).get("clip_id") if ab_track == "slot_b_flow_broll" else None,
            "flow_zoom_factor": flow_elig.get("zoom_factor") if ab_track in ("slot_b_flowchar", "slot_b_flow_broll") else None,
            "real_ui_target_id": ui_gate_info.get("target_id"),
            "real_ui_fallback_to_primary": bool(ui_gate_info.get("fallback_to_primary", False)),
            "cover_url": ig_res.get("cover_url"),
            "ig_cover_key": ig_res.get("ig_cover_key"),
            "ig_thumb_mode": ig_res.get("ig_thumb_mode") or ("dynamic_cover_url" if cover_meta else "thumb_offset_500"),
            "ig_thumb_offset_ms": 500,
            "taste_score": taste_res["final_score"],
            "taste_initial_score": taste_res["initial_score"],
            "taste_passed": taste_res["passed"],
            "taste_retries": taste_res["attempts_used"],
            "taste_low_score_warn": taste_res["low_score_warn"],
            "speech_bubble": taste_speech_bubble,
            "hill_climb_quota_mode": hill_climb_quota_mode,
            "swarm_exp_id": swarm_exp_id or None,
            "hero_radio_day": hero_radio_day,
            "date": today_str,
            "status": status,
        })
        print(
            f"  [GATE PASS] {div:4s} | status={status} | track={ab_track}"
            + (f" (fallback={flow_fallback_reason})" if flow_fallback_reason else "")
            + f" | taste={taste_res['final_score']}/100(r={taste_res['attempts_used']}{',WARN' if taste_res['low_score_warn'] else ''}) | quota={hill_climb_quota_mode}"
            + (f" | swarm={swarm_exp_id}" if swarm_exp_id else "")
            + f" | flow_bg={flow_bg_meta['flow_clip_id']} "
            f"| yt={yt_res.get('video_id') or yt_res.get('skipped') or yt_res.get('http_error') or 'dry'} "
            f"| ig={ig_res.get('media_id') or ig_res.get('skipped') or ig_res.get('http_error') or 'dry'}"
            + (f" | smh_fg={smh_fg_meta['smh_fg_score']}/100({smh_fg_meta['smh_fg_dd52w']})" if smh_fg_meta else "")
            + (f" | vocal={vocal_highlight_sec:.0f}s({vocal_track.name if vocal_track else 'pool'})" if div == "HERO" else "")
            + (f" | title={title[:52]}" if dry_run else ""),
            flush=True,
        )

    hist["last_run_kst"] = now_kst.isoformat()
    if not dry_run:
        existing_keys = {(u.get("date"), u.get("slot", "SLOT_A"), u.get("div"), u.get("topic_id")) for u in hist.get("uploads", [])}
        for item in planned:
            k = (item["date"], item["slot"], item["div"], item["topic_id"])
            if k not in existing_keys:
                hist.setdefault("uploads", []).append(item)
        hist["uploads"] = hist["uploads"][-240:]
        # 2026-12-08 Repair #1: Automatic Post-Publish Comment Sweep on EVERY normal runner cycle!
        try:
            sweep_res = backfill_missing_yt_first_comments(target_divs, hist, dry_run=False, max_per_div=15)
            print(f"  [POST-PUBLISH COMMENT SWEEP] posted={sweep_res.get('posted_count', 0)} pins={sweep_res.get('studio_pin_urls', [])}", flush=True)
        except Exception as sw_err:
            print(f"  [POST-PUBLISH COMMENT SWEEP WARN] {sw_err}", flush=True)
        save_history(hist)
        if flow_manifest_dirty and flow_manifest_path:
            flow_manifest["updated_at_kst"] = now_kst.strftime("%Y-%m-%d %H:%M:%S KST")
            flow_manifest_path.write_text(json.dumps(flow_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if alerts:
            send_hq_telegram_alert(f"[Cloud Promo Watchdog {today_str} {slot_id}]\n" + "\n".join(alerts[:6]))
    print(f"=== Completed Cloud Promo Runner ({len(planned)} processed slots, alerts={len(alerts)}) ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
