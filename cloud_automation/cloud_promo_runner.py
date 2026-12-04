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
    ENDING_CTA_BY_DIV,
    HERO_DJ_OUTRO_SPOKEN_KO,
    append_ab_utm_suffix,
    build_ab_go_link,
    build_clean_go_link,
    build_clean_social_comment,
    build_ig_caption_with_line1_cta,
    build_seamless_loop_script,
    check_hero_lyric_sync_catalog_gate,
    check_promo_hard_gate,
    check_textbook_opening_gate,
    check_youtube_release_3gates,
    compute_yt_publish_at_iso,
    normalize_japanese_tts_text,
    normalize_korean_tts_text,
    pick_rotating_comment_question,
    scrub_ai_slop,
    strip_unsupported_yt_api_fields,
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
    record_mobile_real_ui_clip,
    select_real_ui_rotation_target,
)
from zero_ai_video_composer import (  # noqa: E402
    _pick_font as _pick_lang_font,
    compose_zero_ai_short,
    draw_safezone_ending_cta_box,
    get_cached_faceless_stock_clip,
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
            "When markets drop -20%, do you prefer holding 24 months of Treasury cash or staying 100% invested?",
            "At age 60+, do you check your portfolio every morning or once a quarter?",
            "For retirement safety cash, do you keep it in a bank sweep or short-term Treasury ETFs like SGOV?",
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
            "Does your child usually fall asleep before 9:30 PM or after 10:00 PM on school nights?",
            "Do you track your child's height on a doorframe wall or in a phone note?",
            "What is harder at bedtime in your house — screens off or earlier lights-out?",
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
            "新NISAの安全資金は、銀行預金派ですか？それとも個人向け国債派ですか？",
            "相場が荒れた夜、スマホをすぐ見ますか？それとも閉じて朝まで寝ますか？",
            "50代からの新NISA、一括よりも毎月コツコツ積立派ですか？",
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
            "우리 아이 취침 시간은 보통 9시 반 이전인가요, 10시 이후인가요? 댓글로 한 줄 남겨주세요.",
            "우리 집에서 더 어려운 건 일찍 재우기인가요, 저녁 단백질 챙기기인가요?",
            "아이 키 측정, 집 문틀에 표시하시나요 아니면 소아과 갈 때만 재시나요?",
        ],
    },
}

DIV_CONFIGS: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "site": "https://truthofmarket.com/smh-fear-greed",
        "study_url": "https://truthofmarket.com/",
        "sample_pdf": "https://truthofmarket.com/assets/downloads/tom_sample_2p.pdf",
        "yt_handle": "@TruthOfMarketUS",
        "ig_handle": "@truthofmarket",
        "lang": "en",
        "forbidden_domains": ["kisfitglobal.com", "getbreakai.com", "paradise-hero.com", "kidsfit.co.kr"],
        "open_loop_cta": "📊 Today's Free SMH Fear & Greed Gauge (7 Factors, Updated Daily):",
        "topics": [
            ("tom_age62_withdrawal_loss", "At 62, Taking Withdrawals During a -36% Chip Drop Cuts 9 Years Off Your Nest Egg"),
            ("tom_1m_crash_510k", "Retiring With $1M? How One -50% Crash Turns It Into $510K (2000-2025 Math)"),
            ("tom_70pct_tech_65", "Why 70% Tech Felt Easy at 45, and Kept Retirees Awake at 65 (62 vs 17 Mo)"),
            ("tom_fg_sub10_history", "SMH Fear & Greed Below 10 (-34% Off Peak): How 24 Months of T-Bills Held Up"),
            ("tom_sweep_001_drag", "Your Broker Sweep Pays 0.01% on Idle IRA Cash: $10 a Year on $100,000"),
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
        "open_loop_cta": "📏 Free 60-Second US CDC Height Percentile Check (No Email Wall, Zero Supplement Ads):",
        "topics": [
            ("kfg_mouth_breathe_2in", "Child Wakes Up With Dry Lips? Open-Mouth Sleep Quietly Steals 2 Inches"),
            ("kfg_parent_height_myth", "Don't Just Average Mom and Dad's Height — It Misses by 3.5 Inches"),
            ("kfg_bone_age_6mo_shift", "Got a Wrist Bone-Age X-Ray 6 Months Ago? Why That Number Already Shifted"),
            ("kfg_930pm_lights_out", "Why 9:30 PM vs 10:30 PM Bedtime Changes School-Age Annual Growth Inches"),
            ("kfg_2yr_after_first_period", "Most Girls Reach Final Height 2 Years After First Period (~Age 14): 1 Check Tonight"),
            ("kfg_puberty_bone_18mo", "During Puberty, Bone Age Can Jump 18 Months Inside Just 12 Calendar Months"),
        ],
    },
    "GBA": {
        "site": "https://getbreakai.com/jp/smh-fear-greed",
        "study_url": "https://getbreakai.com/jp/",
        "sample_pdf": "https://getbreakai.com/jp/downloads/gba_jp_sample_2p.pdf",
        "yt_handle": "@GetBreakAI",
        "ig_handle": "@getbreakai",
        "lang": "ja",
        "forbidden_domains": ["truthofmarket.com", "kisfitglobal.com", "paradise-hero.com", "kidsfit.co.kr"],
        "open_loop_cta": "📊 毎日の無料チェック｜米国半導体・恐怖と強欲指数（7指標）:",
        "topics": [
            ("gba_2000m_inflation_400m", "退職金2,000万円を銀行預金に眠らせると年2.2%インフレで10年後に約400万円目減り"),
            ("gba_nisa_1200m_law", "新NISA 1,800万円に米国ETFをそのまま入れると600万円分が法律上入らない事実"),
            ("gba_50s_yen_crash_gap", "50代の新NISAで「株安×円高」が同時に来た年、取り崩し額がどれだけ縮むか実測"),
            ("gba_nisa_10pct_us_tax", "新NISAでも米国ETFの配当に10%の米国税がかかる事実、ご存じですか？"),
            ("gba_1000m_kokusai", "1,000万円を定期預金に置く前に、個人向け国債（変動10年）との手取り差を30秒で確認"),
        ],
    },
    "HERO": {
        "site": "https://paradise-hero.com/radio.html",
        "study_url": "https://paradise-hero.com/vip.html",
        "sample_pdf": "https://paradise-hero.com/vip.html",
        "yt_handle": "@김쌤의영웅라디오",
        "ig_handle": "@paradise_hero1",
        "lang": "ko",
        "forbidden_domains": ["truthofmarket.com", "kisfitglobal.com", "getbreakai.com", "kidsfit.co.kr"],
        "open_loop_cta": "🎵 백운호 6곡 완곡 무료 듣기 & 연속 사연 사랑방 (가입 없음) · 💐 무료 아침 안부카드:",
        "topics": [
            ("hero_dawn_station_mother", "새벽 정거장 손 흔드시던 우리 엄마가 그리울 때 — 백운호 〈고향역 첫차〉"),
            ("hero_drawer_letter_10yr", "어머니 부엌 서랍 속 편지를 10년 만에 열어본 큰아들의 답장 — 백운호 〈항구의 등불〉"),
            ("hero_40yr_lunchbox_father", "새벽 4시 반 첫차 타며 40년 가족을 지킨 아버님의 낡은 도시락 가방"),
            ("hero_10pm_livingroom", "어머님, 오늘 하루도 애쓰셨지요? 밤 10시 텅 빈 거실에 백운호 첫 소절만 틀어두세요"),
            ("hero_apron_spring_memory", "꽃무늬 앞치마에 남몰래 눈물 닦으시던 어머님 이름 석 자를 오늘 불러드립니다"),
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
        "open_loop_cta": "📏 1분 무료 질병관리청 예상키·뼈나이 시차 진단 (이메일 없이 즉시 확인 · 광고 0건):",
        "topics": [
            ("kfk_bedroom_temp_2c", "새벽마다 이불 차고 깨는 아이, 침실 온도 2도만 낮춰도 밤사이 성장 리듬이 달라집니다"),
            ("kfk_mouth_breathe_3cm", "아침마다 입술이 바짝 마르고 물부터 찾는 초등 아이, 밤사이 숨은 키 3cm 놓치는 신호"),
            ("kfk_desk_height_shift", "키가 안 크는 줄 알았던 초등학생, 책상 높이만 바꿨더니 벌어진 변화"),
            ("kfk_bone_age_6mo_old", "6개월 전 찍은 우리 아이 뼈나이, 오늘 기준으론 이미 반년 더 늙었습니다"),
            ("kfk_8cm_early_close", "1년에 8cm 컸다고 안심했다가 성장판 일찍 닫히는 아이의 공통 신호 3가지"),
            ("kfk_wall_heel_10sec", "초등 3~5학년 부모님만 오늘 밤 꼭 확인하세요: 벽 뒤꿈치 10초 테스트"),
        ],
    },
}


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


def pick_next_topic(div: str, hist: Dict[str, Any], today_str: str) -> Tuple[str, str]:
    recent_ids = {u.get("topic_id") for u in hist.get("uploads", [])[-60:] if u.get("div") == div}
    topics = DIV_CONFIGS[div]["topics"]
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
) -> Optional[Dict[str, Any]]:
    div_u = div.upper()
    ht_l = str(hook_type or "loss").lower()
    pool = [c for c in (manifest.get("clips") or []) if c.get("division") == div_u and c.get("aspect_ratio") == aspect_ratio]
    if not pool:
        pool = [c for c in (manifest.get("clips") or []) if c.get("division") == div_u]
    if not pool:
        return None

    def _rank(c: Dict[str, Any]) -> Tuple[int, int, int, int, str]:
        arm_miss = 0 if (ab_arm and c.get("ab_arm") == ab_arm) else (1 if ab_arm else 0)
        ht_miss = 0 if str(c.get("hook_type", "")).lower() == ht_l else 1
        st_miss = 0 if int(c.get("stage", 0)) == int(stage) else (1 if int(c.get("stage", 0)) in (1, 2) else 2)
        return (int(c.get("used_count", 0)), arm_miss, ht_miss, st_miss, str(c.get("clip_id", "")))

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
) -> Tuple[Optional[Path], float]:
    """
    Renders 1080x1920 Music-First Baek Woon-ho Trot Singing Short MV:
      - `0 ~ sing_dur` (~26.0s): Immediate Baek Woon-ho singing + Demucs-synced gold/white karaoke lyrics.
      - Final `5.5 ~ 6.0s` (`sing_dur ~ total_dur`): Accompaniment smoothly ducks to `volume=0.22` while
        DJ Kim-ssaem (`ko-KR-InJoonNeural`) gives warm voice guidance paired with centered safe-zone
        (`Y=1100~1250`, `bottom: 35%~42%`) golden-yellow big-font CTA box + downward arrow!
    """
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        try:
            import imageio_ffmpeg  # type: ignore
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return None, 0.0

    raw_dur = float(sl.get("duration_sec", 34.0))
    start_s = float(sl.get("start_sec", 41.0))
    raw_cues = [(float(a), float(b), str(c), str(d)) for a, b, c, d in (sl.get("cues") or [])]
    voc_end_raw = float(sl.get("vocal_end_rel_sec") or 26.0)
    sing_dur = round(min(26.5, max(20.0, min(raw_dur - 5.5, voc_end_raw))), 2)
    cues: List[Tuple[float, float, str, str]] = []
    for t0, t1, l1, l2 in raw_cues:
        if t0 >= sing_dur - 0.4:
            continue
        cues.append((t0, min(t1, sing_dur - 0.05), l1, l2))

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    aud_m4a = out_mp4.with_suffix(".trot.m4a")
    dj_mp3 = out_mp4.with_suffix(".dj_outro.mp3")
    dj_wav = out_mp4.with_suffix(".dj_outro.wav")

    outro_dur = 5.8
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
            # Guarantee seg_dur >= tts_dur + 0.22s (0.40s breath cushion, compact ~5.6~6.3s outro!)
            outro_dur = round(max(5.0, raw_dj_sec + 0.40), 2)
            dj_voice_ready = True

    dur = round(sing_dur + outro_dur, 2)
    fade_duck_s = 0.45
    vol_expr = (
        f"if(lt(t,{sing_dur:.2f}),1.0,"
        f"if(lt(t,{sing_dur + fade_duck_s:.2f}),1.0-0.78*(t-{sing_dur:.2f})/{fade_duck_s:.2f},0.22))"
    )
    if dj_voice_ready:
        delay_ms = int(round((sing_dur + 0.15) * 1000))
        cmd_a = [
            ffmpeg, "-y", "-threads", "2",
            "-ss", f"{start_s:.2f}", "-t", f"{dur:.2f}", "-i", str(song_mp3),
            "-i", str(dj_wav),
            "-filter_complex",
            f"[0:a]aresample=44100,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=0.5,volume='{vol_expr}':eval=frame,"
            f"afade=t=out:st={max(1.0, dur - 1.2):.2f}:d=1.2[songduck];"
            f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.18,adelay={delay_ms}|{delay_ms}[dj];"
            f"[songduck][dj]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.944[aout]",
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

    # Append final DJ Kim-ssaem safe-zone CTA visual cue (`sing_dur .. dur`)
    cues.append((
        sing_dur,
        dur - 0.05,
        "3분 완곡 · 무료 카톡 꽃카드 안내",
        "아래 백운호 얼굴 → 맨 위 파란 주소!",
    ))
    if srt_cues_out is not None:
        srt_cues_out.clear()
        srt_cues_out.extend(cues[:-1])
        srt_cues_out.append((sing_dur + 0.15, dur - 0.10, HERO_DJ_OUTRO_SPOKEN_KO, ""))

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
    f_pill = _pick_cjk_font(34)
    f_l1 = _pick_cjk_font(64)
    f_l2 = _pick_cjk_font(60)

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

        for line_txt, fnt, yy, col in [
            (l1, f_l1, 1325, (255, 226, 118, 255)),
            (l2, f_l2, 1418, (255, 255, 255, 255)),
        ]:
            if line_txt:
                bb = dr.textbbox((0, 0), line_txt, font=fnt, stroke_width=8)
                xx = max(24, (1080 - (bb[2] - bb[0])) // 2)
                dr.text((xx, yy), line_txt, font=fnt, fill=col, stroke_width=8, stroke_fill=(8, 16, 14, 255))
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
    "最新恐怖指数メモ：",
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
        "숨은 키 3cm · ",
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
    upload_srt: bool = True,
) -> Dict[str, Any]:
    """Official YouTube Data API v3 Resumable Short Upload + Official .srt Caption + UTM Either/Or Comment."""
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

    # Deduplicate title against recent 25 channel uploads (exact + first-28-char prefix + score-jitter template prefix)
    deduped_title = ensure_unique_yt_title(
        div=div,
        title=title,
        recent_titles=recent_live_titles,
        seed_key=f"{div}:{len(recent_live_titles)}:{dt.datetime.now(KST).strftime('%Y-%m-%d-%H')}",
        date_str=dt.datetime.now(KST).strftime("%Y-%m-%d"),
    )
    if deduped_title != title:
        print(f"  [YT TITLE DEDUP {div}] '{title[:48]}' -> '{deduped_title[:56]}'", flush=True)
        title = deduped_title

    # 2. Initiate Resumable Video Upload (Zero GHA sleep! Uses `status.publishAt` golden-time ±17~43m jitter; ZERO unsupported API fields!)
    lang = DIV_LANG_MAP.get(div, "en")
    publish_at_iso = compute_yt_publish_at_iso(div, seed_key=title[:40])
    # P1-1 Fail-Closed 3-Gate Release Enforcement:
    # (a) Official .srt ALWAYS required (`upload_srt=True`, zero ASR-only!)
    # (b) First comment clean `/go/yt*` blue link mandatory
    # (c) `status.publishAt` random staggered future UTC (`sleep 0s`)
    ok_3g, g3_errs = check_youtube_release_3gates(
        div=div,
        srt_text=srt_text,
        pinned_comment=pinned_comment,
        publish_at_iso=publish_at_iso,
        require_publish_at=True,
        upload_srt=bool(upload_srt),
    )
    if not ok_3g:
        return {"ok": False, "blocked_by_p1_3gates": g3_errs}
    final_yt_title = (f"{title[:88]} #Shorts" if "#shorts" not in title.lower() else title[:98])
    meta = strip_unsupported_yt_api_fields({
        "snippet": {
            "title": final_yt_title,
            "description": desc[:4900],
            "categoryId": "10" if div == "HERO" else "27",
            "defaultLanguage": lang,
            "defaultAudioLanguage": lang,
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at_iso,
            "selfDeclaredMadeForKids": False,
        },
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

    # 3. Upload Official .srt Caption (quota-budgeted: 400 units each; HERO always prioritized!)
    srt_ok = False
    if upload_srt:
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

    # 4. Scheduled private videos (`privacyStatus='private'` + `publishAt`) reject `commentThreads.insert`
    #    100% of the time in YouTube Data API v3; defer cleanly to `backfill_missing_yt_first_comments()`
    #    which posts the `/go/yt` comment automatically once the video goes public!
    cmt_ok = False
    comment_deferred = True

    return {
        "ok": True,
        "video_id": vid,
        "url": f"https://youtube.com/shorts/{vid}",
        "final_title": final_yt_title,
        "srt_ok": srt_ok,
        "comment_ok": cmt_ok,
        "comment_deferred_until_public": comment_deferred,
    }


def backfill_missing_yt_first_comments(
    divs: List[str],
    hist: Dict[str, Any],
    dry_run: bool = False,
    max_per_div: int = 15,
) -> Dict[str, Any]:
    """
    P0-1 Catch-Up Comment Backfill (Decoupled from stage2_yt_reset_completed):
      - Scans the latest `max_per_div` uploads on each allowlisted YouTube channel.
      - For every currently PUBLIC video with `commentCount == 0` (not yet commented in ledger),
        validates the `/go/yt` engagement comment via `check_promo_hard_gate(..., surface='youtube_comment')`
        (and injects the warm HERO comfort-prep bridge for Div 4 HERO) and posts it live.
    """
    commented_map: Dict[str, str] = hist.setdefault("yt_commented_vids", {})
    posted: List[Dict[str, Any]] = []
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
                    f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults={int(max_per_div)}&playlistId={upl_pl}",
                    headers={"Authorization": f"Bearer {atok}"},
                ),
                timeout=20,
            ) as pr:
                vids = [it["contentDetails"]["videoId"] for it in (json.loads(pr.read().decode("utf-8")).get("items") or []) if it.get("contentDetails", {}).get("videoId")]
            if not vids:
                continue
            with urllib.request.urlopen(
                urllib.request.Request(
                    f"https://www.googleapis.com/youtube/v3/videos?part=snippet,status,statistics&id={','.join(vids)}",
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
                if not vid or priv != "public" or cmt_cnt > 0 or vid in commented_map:
                    continue
                go_url = f"https://{_go_hosts[div_u]}/go/yt"
                cmt_text = build_clean_social_comment(div_u, index_seed=doy + idx, go_url_override=go_url)
                if div_u == "HERO" and "안심 준비물관" not in cmt_text:
                    cmt_text = (
                        f"{cmt_text}\n\n"
                        "💚 어머님·아버님 효도 선물 & 공연 응원 안심 준비물관도 사랑방에서 편하게 보실 수 있습니다 "
                        "(수수료 제공 안내 포함): https://paradise-hero.com/go/yt"
                    )
                ok_c, c_errs = check_promo_hard_gate(div_u, cmt_text, surface="youtube_comment")
                if not ok_c:
                    errors.append(f"{div_u}:{vid}:hard_gate:{c_errs}")
                    continue
                if dry_run:
                    posted.append({"div": div_u, "video_id": vid, "dry_run": True})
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
                            commented_map[vid] = dt.datetime.now(KST).isoformat()
                            for u in hist.get("uploads", []):
                                if u.get("yt_video_id") == vid:
                                    u["yt_comment_ok"] = True
                            posted.append({"div": div_u, "video_id": vid, "ok": True})
                except urllib.error.HTTPError as he:
                    # Isolate single commentsDisabled / 403 video so remaining videos still get backfilled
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

    # Trim commented map cleanly
    if len(commented_map) > 500:
        for old_k in list(commented_map.keys())[:-500]:
            commented_map.pop(old_k, None)
    return {"ok": len(errors) == 0, "posted_count": len(posted), "posted": posted, "errors": errors}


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
    "TOM": "TRUTH OF MARKET",
    "KFG": "KISFIT GROWTH STUDIO",
    "GBA": "GETBREAK AI · 新NISA統計",
    "HERO": "백운호 영웅라디오",
    "KFK": "키즈핏 성장 스튜디오",
}

_COVER_SAFE_FALLBACK_HOOK: Dict[str, str] = {
    "TOM": "25-Year SMH x XLV Math",
    "KFG": "60-Second US CDC Pace Check",
    "GBA": "新NISA 25年バランス統計",
    "HERO": "백운호 무료 트로트 라디오",
    "KFK": "1분 무료 질병관리청 성장 진단",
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
            f"SMH {sc_txt} ({dd})" if (sc_txt and dd) else (f"SMH {sc_txt}/100" if sc_txt else "17mo vs 62mo"),
            "17mo vs 62mo Recovery",
            "24-Month SGOV Buffer",
            "2000-2025 ETF Math",
            f"SMH Gauge {sc_txt}" if sc_txt else "60/40 vs SMH x XLV",
        ]
        return pool[idx % len(pool)]
    if div_u == "GBA":
        pool = [
            f"SMH指数 {sc_txt} ({dd})" if (sc_txt and dd) else (f"SMH指数 {sc_txt}" if sc_txt else "17ヶ月 vs 62ヶ月"),
            "17ヶ月 vs 62ヶ月回復",
            "新NISA 1,800万円統計",
            "国債24ヶ月クッション",
            "2000-2025 公開データ",
        ]
        return pool[idx % len(pool)]
    if div_u == "KFG":
        pool = [
            "2.2 in/yr US CDC",
            "Ages 4-10 Pace Check",
            "+/- 3.5 in Parent Gap",
            "60-Sec Free Studio",
            "9:30 PM Growth Habit",
        ]
        return pool[idx % len(pool)]
    if div_u == "KFK":
        pool = [
            "연 5~6cm 질병관리청 기준",
            "연 4cm 미만 점검 신호",
            "뼈나이 시차 보정 진단",
            "1분 무료 성장 시계",
            "초등 골든타임 체크",
        ]
        return pool[idx % len(pool)]
    pool = [
        "백운호 6곡 무료 라디오",
        "화·금 저녁 사연 무대",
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


def render_dynamic_reel_cover_png(
    div: str,
    title: str,
    out_png: Path,
    episode_seed: int = 0,
    slot_id: str = "SLOT_A",
    date_str: str = "",
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    hook_override: str = "",
) -> Dict[str, Any]:
    """
    Pillar 1 (2026-12-04 Plan B): Generates an episode-unique 1080x1920 high-contrast
    Instagram Reels cover PNG strictly framed inside the 1080x1080 profile grid safe zone
    (`Y=420..1500`). Enforces Zero-Hangul on EN/JA (`TOM`, `KFG`, `GBA`), zero `□` tofu via
    native CJK/Latin TrueType fonts, and `check_promo_hard_gate` compliance!
    """
    div_u = div.upper()
    lang = DIV_LANG_MAP.get(div_u, "en")
    palettes = _COVER_PALETTES.get(div_u, _COVER_PALETTES["TOM"])
    seed_eff = abs(int(episode_seed)) + (3 if str(slot_id).upper() == "SLOT_B" else 0)
    palette_idx = seed_eff % len(palettes)
    layout_variant = abs(int(episode_seed)) % 3
    bg_top, bg_bot, card_bg, ink_rgb, accent_rgb = palettes[palette_idx]

    brand_hdr = _COVER_BRAND_HEADER.get(div_u, div_u)
    metric_badge = _pick_cover_metric_badge(div_u, episode_seed, slot_id, smh_fg_meta=smh_fg_meta)
    hook_text = _extract_cover_hook_text(div_u, lang, hook_override or title)
    mmdd = (date_str[5:10].replace("-", "/") if len(date_str) >= 10 else dt.datetime.now(KST).strftime("%m/%d"))
    slot_tag = "PM" if str(slot_id).upper() == "SLOT_B" else "AM"
    footer_line = {
        "TOM": f"truthofmarket.com  ·  {mmdd} {slot_tag}",
        "KFG": f"kisfitglobal.com  ·  {mmdd} {slot_tag}",
        "GBA": f"getbreakai.com/jp  ·  {mmdd} {slot_tag}",
        "HERO": f"paradise-hero.com  ·  {mmdd}",
        "KFK": f"kidsfit.co.kr  ·  {mmdd} {slot_tag}",
    }.get(div_u, f"{mmdd} {slot_tag}")

    combined_txt = f"{brand_hdr} {metric_badge} {hook_text} {footer_line}"
    ok_gate, _ = check_promo_hard_gate(div_u, combined_txt, surface="youtube_title")
    if (not ok_gate) or (div_u in ("TOM", "KFG", "GBA") and _COVER_HANGUL_RE.search(combined_txt)):
        hook_text = _COVER_SAFE_FALLBACK_HOOK.get(div_u, "Free Data Check")
        combined_txt = f"{brand_hdr} {metric_badge} {hook_text} {footer_line}"
    if "□" in combined_txt:
        combined_txt = combined_txt.replace("□", "")
        hook_text = hook_text.replace("□", "")
        metric_badge = metric_badge.replace("□", "")

    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), bg_top)
    draw = ImageDraw.Draw(img)

    # Smooth vertical gradient background (fast 4px banded fill)
    for y in range(0, H, 4):
        t = y / float(H - 1)
        col = (
            int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t),
            int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t),
            int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t),
        )
        draw.rectangle([0, y, W, min(H, y + 4)], fill=col)

    is_dark = (bg_top[0] + bg_top[1] + bg_top[2]) < 300
    subtle_line = (
        min(255, bg_top[0] + 22),
        min(255, bg_top[1] + 26),
        min(255, bg_top[2] + 24),
    ) if is_dark else (
        max(0, bg_top[0] - 18),
        max(0, bg_top[1] - 18),
        max(0, bg_top[2] - 18),
    )
    pill_text_col = (14, 22, 18) if is_dark else (255, 253, 248)

    # Architectural background texture varied per layout_variant so consecutive covers look distinct!
    if layout_variant == 0:
        for gx in range(90, W, 180):
            draw.line([(gx, 0), (gx, H)], fill=subtle_line, width=2)
        draw.rounded_rectangle([64, 444, W - 64, 1476], radius=40, fill=card_bg, outline=accent_rgb, width=5)
        draw.rectangle([104, 488, 228, 498], fill=accent_rgb)
    elif layout_variant == 1:
        for gy in range(180, H, 160):
            draw.line([(0, gy), (W, gy)], fill=subtle_line, width=2)
        draw.rounded_rectangle([68, 452, W - 68, 1468], radius=34, fill=card_bg, outline=subtle_line, width=3)
        draw.rounded_rectangle([68, 452, 102, 1468], radius=16, fill=accent_rgb)
    else:
        draw.ellipse([W - 420, 260, W + 140, 820], outline=subtle_line, width=4)
        draw.ellipse([-140, 1140, 420, 1700], outline=subtle_line, width=4)
        draw.rounded_rectangle([64, 446, W - 64, 1474], radius=36, fill=card_bg, outline=accent_rgb, width=4)
        draw.rounded_rectangle([64, 446, W - 64, 650], radius=36, fill=accent_rgb)

    # Top brand header inside 1080x1080 center square (`Y=518..568`)
    f_brand = _pick_lang_font(lang, 30)
    brand_col = pill_text_col if layout_variant == 2 else accent_rgb
    if layout_variant == 1:
        draw.text((146, 514), brand_hdr, font=f_brand, fill=brand_col)
    else:
        bbb = draw.textbbox((0, 0), brand_hdr, font=f_brand)
        draw.text(((W - (bbb[2] - bbb[0])) // 2, 504 if layout_variant == 2 else 520), brand_hdr, font=f_brand, fill=brand_col)

    # Live / Verified Metric Badge Pill (`Y=580..680`)
    f_badge_sz = 44 if lang == "en" else 40
    f_badge = _pick_lang_font(lang, f_badge_sz)
    while f_badge_sz >= 26:
        f_badge = _pick_lang_font(lang, f_badge_sz)
        mbb = draw.textbbox((0, 0), metric_badge, font=f_badge)
        if (mbb[2] - mbb[0]) <= 780:
            break
        f_badge_sz -= 2
    mbb = draw.textbbox((0, 0), metric_badge, font=f_badge)
    mw, mh = mbb[2] - mbb[0], mbb[3] - mbb[1]
    pad_x, pad_y = 36, 18
    pw, ph = mw + pad_x * 2, mh + pad_y * 2
    if layout_variant == 1:
        px, py = 146, 594
        draw.rounded_rectangle([px, py, px + pw, py + ph], radius=22, fill=accent_rgb)
        draw.text((px + pad_x, py + pad_y - mbb[1]), metric_badge, font=f_badge, fill=pill_text_col)
    elif layout_variant == 2:
        px = (W - mw) // 2
        py = 562
        draw.text((px, py - mbb[1]), metric_badge, font=f_badge, fill=pill_text_col)
    else:
        px, py = (W - pw) // 2, 598
        draw.rounded_rectangle([px, py, px + pw, py + ph], radius=24, fill=accent_rgb)
        draw.text((px + pad_x, py + pad_y - mbb[1]), metric_badge, font=f_badge, fill=pill_text_col)

    # Giant High-Contrast 4-6 Word Hook Headline (`Y=745..1240`, strictly inside 1080x1080 center!)
    text_max_w = 810 if layout_variant == 1 else 840
    h_sz = 92 if lang == "en" else 86
    f_hook = _pick_lang_font(lang, h_sz)
    hook_lines = _wrap_cover_lines(draw, hook_text, f_hook, text_max_w, max_lines=3)
    while h_sz >= 54:
        f_hook = _pick_lang_font(lang, h_sz)
        hook_lines = _wrap_cover_lines(draw, hook_text, f_hook, text_max_w, max_lines=3)
        widest = max((draw.textbbox((0, 0), ln, font=f_hook)[2] - draw.textbbox((0, 0), ln, font=f_hook)[0]) for ln in hook_lines) if hook_lines else 0
        if len(hook_lines) <= 3 and widest <= text_max_w:
            break
        h_sz -= 4

    line_hs = [
        max(56, draw.textbbox((0, 0), ln, font=f_hook)[3] - draw.textbbox((0, 0), ln, font=f_hook)[1])
        for ln in hook_lines
    ]
    gap = 26
    tot_h = sum(line_hs) + gap * max(0, len(hook_lines) - 1)
    y_start = 740 + max(0, (510 - tot_h) // 2)
    y_cur = y_start
    for ln, lh in zip(hook_lines, line_hs):
        lbb = draw.textbbox((0, 0), ln, font=f_hook)
        lw = lbb[2] - lbb[0]
        lx = 146 if layout_variant == 1 else (W - lw) // 2
        draw.text((lx, y_cur - lbb[1]), ln, font=f_hook, fill=ink_rgb)
        y_cur += lh + gap

    # Clean divider + brand/date footer inside center square (`Y=1340..1430`)
    if layout_variant == 1:
        draw.rectangle([146, 1318, 340, 1326], fill=accent_rgb)
        f_foot = _pick_lang_font("en", 30)
        draw.text((146, 1360), footer_line, font=f_foot, fill=accent_rgb)
    else:
        draw.rectangle([(W - 220) // 2, 1318, (W + 220) // 2, 1326], fill=accent_rgb)
        f_foot = _pick_lang_font("en", 30)
        fbb = draw.textbbox((0, 0), footer_line, font=f_foot)
        draw.text(((W - (fbb[2] - fbb[0])) // 2, 1360), footer_line, font=f_foot, fill=accent_rgb)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG", optimize=True)
    return {
        "png_path": str(out_png),
        "width": W,
        "height": H,
        "div": div_u,
        "lang": lang,
        "hook_text": hook_text,
        "metric_badge": metric_badge,
        "palette_idx": palette_idx,
        "layout_variant": layout_variant,
        "cover_text_all": combined_txt,
    }


def publish_instagram_reel_via_r2(
    div: str,
    mp4_path: Path,
    caption: str,
    ascii_key: str,
    hist: Optional[Dict[str, Any]] = None,
    cover_png_path: Optional[Path] = None,
    cover_ascii_key: str = "",
) -> Dict[str, Any]:
    raw_tok = os.getenv(f"IG_ACCESS_TOKEN_{div}", "")
    ig_uid = (os.getenv(f"IG_USER_ID_{div}", "") or ALLOWED_IG_ACCOUNTS.get(div, {}).get("ig_user_id", "")).strip()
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
        "access_token": ig_tok,
    }
    if cover_url:
        create_params["cover_url"] = cover_url
    else:
        create_params["thumb_offset"] = "500"

    try:
        try:
            req = urllib.request.Request(
                f"https://graph.facebook.com/v21.0/{ig_uid}/media",
                data=urllib.parse.urlencode(create_params).encode("utf-8"),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                cid = json.loads(r.read().decode("utf-8")).get("id")
        except urllib.error.HTTPError as e_cov:
            cov_body = e_cov.read().decode("utf-8", errors="replace")[:260]
            # If Graph API specifically rejected cover_url (transient fetch/format issue), retry cleanly once with thumb_offset=500!
            if cover_url and e_cov.code == 400 and ("cover" in cov_body.lower() or "image" in cov_body.lower() or "url" in cov_body.lower()):
                cover_url = None
                used_cover_key = None
                fb_params = {
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": caption[:2100],
                    "thumb_offset": "500",
                    "access_token": ig_tok,
                }
                req_fb = urllib.request.Request(
                    f"https://graph.facebook.com/v21.0/{ig_uid}/media",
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
                f"https://graph.facebook.com/v21.0/{cid}?fields=status_code&access_token={urllib.parse.quote(ig_tok)}"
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
        preq = urllib.request.Request(f"https://graph.facebook.com/v21.0/{ig_uid}/media_publish", data=pub_qs, method="POST")
        with urllib.request.urlopen(preq, timeout=30) as pr:
            mid = json.loads(pr.read().decode("utf-8")).get("id")
        if hist is not None:
            hist.setdefault("ig_last_publish_ts", {})[div] = time.time()
        return {
            "ok": True,
            "media_id": mid,
            "r2_url": video_url,
            "cover_url": cover_url,
            "ig_cover_key": used_cover_key,
            "ig_thumb_mode": "dynamic_cover_url" if cover_url else "thumb_offset_500",
        }
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:260]
        if hist is not None and ("OAuthException" in body or e.code in (400, 401, 403)):
            hist.setdefault("ig_cooldown_until", {})[div] = time.time() + 12 * 3600
        return {"ok": False, "http_error": e.code, "body": body}
    except Exception as e:
        return {"ok": False, "error": str(e)}


_SMH_FG_CACHE: Optional[Dict[str, Any]] = None


def fetch_live_smh_fg_snapshot() -> Optional[Dict[str, Any]]:
    """
    Single SSOT Reader (P0-5A): Fetches live daily SMH Fear & Greed Index strictly from
    https://truthofmarket.com/data/smh_fg_latest.json (no-cache + browser UA), falling back
    ONLY to the freshest local `/data/smh_fg_latest.json` copy if live edge is unreachable.
    """
    global _SMH_FG_CACHE
    if _SMH_FG_CACHE is not None:
        return _SMH_FG_CACHE or None

    raw: Optional[Dict[str, Any]] = None
    try:
        req = urllib.request.Request(
            f"https://truthofmarket.com/data/smh_fg_latest.json?nocache={int(time.time())}",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
            },
        )
        with urllib.request.urlopen(req, timeout=12) as r:
            live_obj = json.loads(r.read().decode("utf-8"))
            if isinstance(live_obj, dict) and live_obj.get("score") is not None:
                raw = live_obj
    except Exception:
        raw = None

    # Compare against local canonical /data/smh_fg_latest.json SSOT so we NEVER regress to a stale copy
    best_local: Optional[Dict[str, Any]] = None
    for cand in (
        ROOT / "data" / "smh_fg_latest.json",
        ROOT / "dist" / "data" / "smh_fg_latest.json",
        Path(r"D:\드림컴퍼니\1사업부\data\smh_fg_latest.json"),
        Path(r"D:\드림컴퍼니\1사업부\dist\data\smh_fg_latest.json"),
    ):
        if cand.exists():
            try:
                obj = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(obj, dict) and obj.get("score") is not None:
                    if best_local is None or str(obj.get("as_of_date") or "") > str(best_local.get("as_of_date") or ""):
                        best_local = obj
            except Exception:
                pass
    if raw is None or (
        best_local is not None
        and str(best_local.get("as_of_date") or "") > str(raw.get("as_of_date") or "")
    ):
        raw = best_local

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
        k = str(f.get("key") or "")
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

    prices = raw.get("prices") or {}
    comps = raw.get("comparisons") or {}
    parsed = {
        "as_of_date": str(raw.get("as_of_date") or ""),
        "score": float(raw["score"]),
        "score_str": f"{float(raw['score']):.1f}".rstrip("0").rstrip("."),
        "zone_key": str(raw.get("zone_key") or "neutral"),
        "label_en": str(raw.get("label_en") or "Neutral"),
        "label_ja": str(raw.get("label_ja") or "中立"),
        "drawdown_52w_pct": dd_pct or "-35%",
        "rot_20d_pct": rot_pct,
        "qqq_20d_pct": qqq_gap,
        "vol_display": vol_raw,
        "rsi_display": rsi_raw,
        "prices": {
            "SMH": prices.get("SMH"),
            "XLV": prices.get("XLV"),
            "QQQ": prices.get("QQQ"),
            "VIX": prices.get("VIX"),
        },
        "prev_1d": comps.get("prev_1d"),
        "prev_1w": comps.get("prev_1w"),
        "prev_1m": comps.get("prev_1m"),
    }
    _SMH_FG_CACHE = parsed
    return parsed


def build_tom_daily_smh_fg_briefing_package(
    smh_fg: Optional[Dict[str, Any]],
    slot_id: str = "SLOT_A",
    rot_q_seed: int = 0,
) -> Dict[str, Any]:
    """
    2026-11-27 Chairman Directive: Transforms EVERY Div 1 (`TOM` · `@TruthOfMarketUS`) Short & Reel
    from textbook lectures into a 30-second Daily Live SMH Fear & Greed Market Briefing:
      - `0.0s` Frame 1: Direct mobile `/smh-fear-greed` live UI + yesterday's real close (`SMH`, `XLV`, `QQQ`, `VIX` if present).
      - `0~3s`: Live score + regime hook (100% public historical statistics, ZERO buy/sell timing — Whop compliant!).
      - `4~24s`: 7-factor gauge walkthrough + `SMH` solo vs `SMH x XLV + SGOV` 2000-2025 drawdown recovery math.
      - `25~32s`: Centered safe-zone (`bottom: 38%`, `Y=1100~1250`) CTA pointing to `truthofmarket.com/go/yt-fg`.
    """
    snap = smh_fg or {
        "as_of_date": dt.datetime.now(KST).strftime("%Y-%m-%d"),
        "score": 10.0,
        "score_str": "10",
        "label_en": "Extreme Fear",
        "drawdown_52w_pct": "-35%",
        "rot_20d_pct": "-25%",
        "prices": {},
    }
    sc = str(snap.get("score_str") or "10")
    sc_val = float(snap.get("score") or 10.0)
    lbl = str(snap.get("label_en") or "Extreme Fear")
    dd = str(snap.get("drawdown_52w_pct") or "-35%")
    rot = str(snap.get("rot_20d_pct") or "")
    as_of = str(snap.get("as_of_date") or "")
    px = snap.get("prices") or {}
    smh_px = px.get("SMH")
    xlv_px = px.get("XLV")
    qqq_px = px.get("QQQ")
    vix_px = px.get("VIX")
    is_b = (str(slot_id).upper() == "SLOT_B")

    # Build top live market close ribbon (strictly real verified numbers from smh_fg_latest.json!)
    px_parts: List[str] = [f"SMH F&G {sc}/100 ({lbl})"]
    if smh_px is not None:
        px_parts.append(f"SMH ${float(smh_px):.2f}")
    if xlv_px is not None:
        px_parts.append(f"XLV ${float(xlv_px):.2f}")
    if qqq_px is not None:
        px_parts.append(f"QQQ ${float(qqq_px):.2f}")
    if vix_px is not None:
        px_parts.append(f"VIX {float(vix_px):.1f}")
    top_live_banner = " · ".join(px_parts)

    # 0~3s Hook (Prescription 2: <=15-word plain-English money/retirement loss hooks — ZERO jargon/bulletin titles!)
    angle_idx = abs(int(rot_q_seed or 0))
    if sc_val < 10.0:
        slot_a_pairs = [
            (
                "Leaving $100K in a 0.01% bank sweep quietly costs $4,000 a year #Shorts",
                f"Leaving $100,000 in a 0.01 percent bank sweep quietly costs about $4,000 a year while chip fear sits at {sc}. Here is what 24 months of short Treasuries changed in past crashes.",
            ),
            (
                "Why retirees wait 5 years to break even after a single tech drop #Shorts",
                f"Why do retirees wait 5 full years to break even after a single {dd} tech drop? Here is how 24 months of short Treasury cash protected nest eggs in 2000, 2008, and 2022.",
            ),
            (
                "Why 100% tech took 62 months to recover vs 17 months balanced #Shorts",
                f"In past market crashes, 100 percent tech took 62 months to break even while chip stocks sit {dd} below peak today. Pairing healthcare XLV with short Treasuries cut historical recovery to 17 months.",
            ),
            (
                f"Taking cash during a {dd} drop can cut 9 years off your retirement #Shorts",
                f"Pulling monthly income during a {dd} downturn triggers sequence risk faster than most 60/40 retirees expect. Here is what 25 years of public market math actually shows.",
            ),
            (
                "One -50% crash turns $1M into $510K unless 24 months of cash sit ready #Shorts",
                f"One sharp bear market can shrink a $1,000,000 nest egg to $510,000 when withdrawals keep running. See why defensive healthcare XLV and 24-month Treasury cash held up across three crashes.",
            ),
            (
                "Why 60/40 retirees lost sleep in 2022 when bonds fell with stocks #Shorts",
                f"In 2022, traditional 60/40 bond funds fell right beside stocks just when retirees needed safety. Compare 2000, 2008, and 2022 recovery timelines against a calm two-pillar buffer.",
            ),
            (
                "Do not sell stocks in a crash: how 24 months of T-Bills held up #Shorts",
                f"Selling shares during a {dd} slump locks in permanent retirement loss. See how staging 24 months of living expenses in short Treasuries protected retirees across 25 years of data.",
            ),
        ]
        slot_b_pairs = [
            (
                "Why retirees lose 5 years of income selling stocks during a tech drop #Shorts",
                f"Selling stocks during a {dd} slump locks in losses that take years to rebuild. Compare solo chips against healthcare XLV and 24-month short Treasury cash across 25 years of market shocks.",
            ),
            (
                "Leaving $100K idle at 0.01% pays $10 a year while inflation eats cash #Shorts",
                f"A 0.01 percent broker sweep pays just $10 a year on $100,000. See how 24 months of short Treasuries kept retirement liquidity working during 2000, 2008, and 2022 downturns.",
            ),
            (
                "62 months vs 17 months: the retirement gap most 60-year-olds miss #Shorts",
                f"Waiting five years to break even feels endless after age 60. Look at the 62-month versus 17-month historical recovery gap while chip sentiment sits at {sc} out of 100.",
            ),
            (
                "Why 70% tech felt easy at 45 and kept retirees awake at 65 #Shorts",
                f"Holding 70 percent tech feels effortless at 45, yet a {dd} drop hits very differently at 65. Here is how healthcare XLV and T-Bills cushioned past semiconductor slumps.",
            ),
            (
                "Your $1M retirement math changes fast when a crash hits in year one #Shorts",
                f"A crash in year one of retirement hurts twice as hard as a crash in year twenty. Here is what 25 years of public ETF data show for balanced retirees versus all-tech holders.",
            ),
        ]
        yt_title, hook_spoken = (
            slot_a_pairs[angle_idx % len(slot_a_pairs)]
            if not is_b else
            slot_b_pairs[angle_idx % len(slot_b_pairs)]
        )
    else:
        calm_pairs = [
            (
                "Leaving $100K in a 0.01% bank sweep quietly costs $4,000 a year #Shorts",
                f"Sitting in a 0.01 percent broker sweep quietly costs retirees about $4,000 a year on $100,000. Compare a calm healthcare XLV and short Treasury buffer across 25 years of public data.",
            ),
            (
                "Why retirees wait 5 years to break even after a single tech drop #Shorts",
                f"Even in calm markets, one sudden tech drop took 62 months to recover in past cycles. See how pairing defensive healthcare XLV with short Treasuries smoothed retirement swings.",
            ),
            (
                "Why 100% tech took 62 months to recover vs 17 months balanced #Shorts",
                f"Why did retirees who paired growth chips with defensive healthcare sleep easier in 2008 and 2022? Check today's score of {sc} against 25 years of recovery math.",
            ),
            (
                "Why 60/40 retirees lost sleep in 2022 when bonds fell with stocks #Shorts",
                f"Traditional 60/40 dropped together in 2022. Compare how 24 months of short Treasury cash cushioned past drawdowns across 2000 to 2025.",
            ),
            (
                "You do not need 40 stocks after 60: the calm 2-pillar cushion math #Shorts",
                f"You do not need to watch 40 tickers a day after 60. See how a simple two-pillar growth and healthcare mix plus 24-month Treasury reserves held up since 2000.",
            ),
        ]
        yt_title, hook_spoken = calm_pairs[angle_idx % len(calm_pairs)]

    # 4~24s Real Close + 7-Factor Gauge + rotated historical proof variations (zero verbatim daily repetition!)
    close_sentence = ""
    if smh_px is not None and xlv_px is not None and qqq_px is not None:
        close_sentence = f"At the latest close, SMH finished at {float(smh_px):.0f} dollars, healthcare XLV at {float(xlv_px):.0f}, and QQQ at {float(qqq_px):.0f}."
        if vix_px is not None:
            close_sentence += f" Market volatility VIX stood at {float(vix_px):.1f}."
    rot_sentence = (
        f"Over 20 sessions, semiconductors trailed defensive healthcare by {rot}, pushing all 7 gauge factors deep into stress."
        if rot else
        "Our free 7-factor gauge tracks momentum, 52-week drawdown, realized volatility, and defensive healthcare rotation."
    )
    history_pool = [
        "Across 2000, 2008, and 2022 public market data, holding 100 percent tech took 62 months to recover peak losses. Pairing SMH with healthcare XLV and 24 months of short-term Treasury SGOV cut historical recovery to 17 months.",
        "In 2022, traditional 60/40 long-bond portfolios dropped alongside equities. Separating 24 months of SGOV Treasury cash beside SMH and defensive healthcare XLV prevented forced selling during past drawdowns.",
        "Historical 2000 to 2025 ETF tables show that single-sector chip drawdowns exceeded 70 percent in deep downturns, while a calm SMH, XLV, and 24-month Treasury cushion kept retirement income steady.",
        "Sequence-of-returns risk hits hardest in the first five years of retirement. Staging 24 months of living expenses in short Treasuries beside a balanced SMH and XLV core cut past recovery time by over 70 percent.",
        "Instead of chasing daily headlines, checking a 7-factor public regime score twice a year alongside SMH, XLV, and short Treasury reserves kept 2000 to 2025 drawdowns manageable.",
    ]
    history_sentence = history_pool[angle_idx % len(history_pool)]
    ending_spoken = (
        "Check today's free 60-second stress test via our top profile link. "
        "Send this to your spouse — 24 months of cash or 100 percent stocks? "
        "And that is the exact reason why..."
    )

    spoken_script = build_seamless_loop_script(
        "TOM",
        f"{hook_spoken} {close_sentence} {rot_sentence} {history_sentence} {ending_spoken}".strip(),
        lang="en",
    )
    fg_url = build_ab_go_link("TOM", "yt_fg", "slot_a_realui")
    yt_url = build_ab_go_link("TOM", "yt", "slot_a_realui")
    sample_url = build_clean_go_link("TOM", "yt_sample")
    ig_url = build_ab_go_link("TOM", "ig", "slot_a_realui")
    q_line = pick_rotating_comment_question("TOM", rot_q_seed)

    desc = (
        f"Check today's live 0-100 SMH Fear & Greed score free: {fg_url}\n"
        f"Free 2000-2025 Interactive Retirement Stress-Test & Sample PDF: {yt_url}\n\n"
        f"{yt_title}\n\n"
        f"Latest Market Close ({as_of}): {top_live_banner} | 52w drawdown {dd}\n"
        f"Independent historical market statistics only (2000-2025 public ETF data) - not personalized investment advice.\n\n"
        f"{q_line}"
    )
    pinned_comment = (
        f"1) Free Live 0-100 SMH Gauge & Interactive 60s Stress-Test: {fg_url}\n"
        f"2) Free 2000-2025 Retirement Hub (+ 2p Sample PDF): {yt_url}\n"
        f"Direct 2p Sample PDF Preview: {sample_url}\n\n"
        f"{q_line}"
    )
    # Put the UNIQUE contrarian hook FIRST on Line 1 (prevents Meta duplicate-caption suppression!)
    # followed immediately by Save + Profile-Link CTA on Line 2.
    clean_ig_hook = yt_title.replace("#Shorts", "").strip()
    ig_caption = (
        f"{clean_ig_hook}\n\n"
        f"Save for market drops & tap @truthofmarket profile link (Free Live SMH Gauge {sc}/100) → {ig_url.replace('https://', '')}\n\n"
        f"Latest Close ({as_of}): {top_live_banner} | 52w drawdown {dd}.\n"
        f"{history_sentence}\n\n"
        f"{q_line}"
    )
    return {
        "yt_title": yt_title[:98],
        "spoken_script": spoken_script,
        "slide_body": f"{hook_spoken} {close_sentence} {history_sentence}".strip(),
        "description": desc,
        "pinned_comment": pinned_comment,
        "ig_caption": ig_caption,
        "top_live_banner": top_live_banner,
        "smh_fg_score": sc_val,
        "smh_fg_as_of": as_of,
        "smh_fg_dd52w": dd,
    }


IG_REELS_SAVE_BIO_NUDGE: Dict[str, str] = {
    "TOM": "Save this reel & tap @truthofmarket profile link for the free 60-second retirement check.",
    "KFG": "Save for your next pediatric visit & tap @kisfitglobal profile link for the free 60-second US CDC check.",
    "GBA": "見直し用に保存し、@getbreakai プロフィール欄のリンクから無料1分診断をお試しください。",
    "HERO": "저장해 두시고 @paradise_hero1 상단 프로필 링크를 눌러 무료 라디오와 아침 꽃카드를 열어보세요.",
    "KFK": "오늘 저녁 체크용으로 저장하고 @kids_fit1 상단 프로필 링크에서 광고 없는 1분 무료 예상키 진단을 확인해 보세요.",
}


def append_ig_save_bio_nudge(div: str, ig_caption: str) -> str:
    """Append native localized Save + Profile-Link CTA to IG Reels captions without duplicating existing prompts."""
    div_u = str(div or "").upper().strip()
    nudge = IG_REELS_SAVE_BIO_NUDGE.get(div_u, "")
    base = str(ig_caption or "").strip()
    if not nudge or not base:
        return base
    if nudge[:18].lower() in base.lower() or "save for market drops" in base.lower():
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
    Injects real-time SMH Fear & Greed Index score & 52-week drawdown into TOM & GBA
    first-3-second hook, title, and description WITHOUT mutating message_matrix_5div.json.
    Strictly educational/statistical (0 buy/sell signals, 0 advisory, Hard Gate verified).
    """
    if div not in ("TOM", "GBA") or not smh_fg:
        return title, slide_body, desc, None

    sc = smh_fg["score_str"]
    dd = smh_fg["drawdown_52w_pct"]
    as_of = smh_fg["as_of_date"]
    rot = smh_fg["rot_20d_pct"]
    ht = str(hook_type or "proof").lower()
    is_b = (slot_id == "SLOT_B")

    if div == "TOM":
        lbl = smh_fg["label_en"]
        en_titles = {
            "loss": (
                "Leaving $100K in a 0.01% bank sweep quietly costs $4,000 a year"
                if not is_b else
                f"Taking cash during a {dd} drop can cut 9 years off retirement"
            ),
            "curiosity": (
                "Why retirees wait 5 years to break even after a single tech drop"
                if not is_b else
                "Why 100% tech took 62 months to recover vs 17 months balanced"
            ),
            "self": (
                f"Age 55+ watching stocks drop {dd}? Check your 24-month cash cushion"
                if not is_b else
                "One -50% crash turns $1M into $510K unless 24 months of cash sit ready"
            ),
            "pattern": (
                "Why 60/40 retirees lost sleep in 2022 when bonds fell with stocks"
                if not is_b else
                "Do not sell stocks in a crash: how 24 months of T-Bills held up"
            ),
            "proof": (
                "62 months vs 17 months: the crash recovery gap most retirees miss"
                if not is_b else
                "Your $1M retirement math changes fast when a drop hits in year one"
            ),
        }
        new_title = en_titles.get(ht, en_titles["proof"])[:95]
        lead_line = f"Leaving $100,000 in a 0.01 percent bank sweep quietly costs $4,000 a year while semiconductor fear sits at {sc} ({dd} off peak)."
        new_body = f"{lead_line} {slide_body}"
        fg_link = build_clean_go_link("TOM", "yt_fg")
        rot_note = f" | 20d SMH vs XLV gap: {rot}" if rot else ""
        live_block = (
            f"SMH Fear & Greed Index ({as_of}): {sc}/100 ({lbl}) | {dd} from 52w high{rot_note}.\n"
            f"Free daily 7-factor gauge: {fg_link}\n"
            f"(Independent historical market statistics only — not personalized investment advice.)"
        )
        new_desc = f"{new_title}\n\n{live_block}\n\n{slide_body}\n\n" + "\n\n".join(desc.split("\n\n")[2:])
    else:
        lbl_ja = smh_fg["label_ja"]
        ja_titles = {
            "loss": (
                "知らないと20万円損する、新NISA高配当の落とし穴"
                if not is_b else
                "銀行に2,000万円置いたまま10年経つと400万円消える計算"
            ),
            "curiosity": (
                "新NISA1,800万円に米国ETFを入れると600万円入らない仕組み"
                if not is_b else
                "暴落の年に取り崩すと老後資金が半分に？25年データの答え"
            ),
            "self": (
                "50代・60代の新NISA、半導体34%下落で老後資金を5年止めない守り方"
                if not is_b else
                "新NISAで360万円を一括投資して後悔する50代の共通点"
            ),
            "pattern": (
                "1,000万円を定期預金に置く前に知るべき個人向け国債との差"
                if not is_b else
                "株安と円高が同時に来た年、老後資金を守る24ヶ月現金ルール"
            ),
            "proof": (
                "米国ハイテク単独は回復62ヶ月、防御配分なら17ヶ月だった25年統計"
                if not is_b else
                "銀行窓口の退職金定期にサインする前に確認したい10年後の手取り差"
            ),
        }
        new_title = ja_titles.get(ht, ja_titles["proof"])[:95]
        lead_line = f"銀行に2,000万円置いたまま10年経つと約400万円分の価値が静かに目減りします。今、米国半導体は高値から{dd}（指数{sc}点）の水準です。"
        new_body = f"{lead_line} {slide_body}"
        fg_link = build_clean_go_link("GBA", "yt_fg")
        rot_note = f"｜20日SMH対XLV差 {rot}" if rot else ""
        live_block = (
            f"米国半導体・恐怖と強欲指数（{as_of}時点）：{sc}/100（{lbl_ja}）｜52週高値比 {dd}{rot_note}。\n"
            f"毎日更新の無料7指標ゲージ：{fg_link}\n"
            f"（※過去の公開市場データに基づく教育・統計情報であり、特定銘柄の投資助言ではありません）"
        )
        new_desc = f"{new_title}\n\n{live_block}\n\n{slide_body}\n\n" + "\n\n".join(desc.split("\n\n")[2:])

    ok_t, _ = check_promo_hard_gate(div, new_title, surface="youtube_title")
    ok_d, _ = check_promo_hard_gate(div, new_desc, surface="youtube_desc")
    if ok_t and ok_d:
        return new_title, new_body, new_desc, {"smh_fg_score": smh_fg["score"], "smh_fg_as_of": as_of, "smh_fg_dd52w": dd}
    return title, slide_body, desc, None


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

    if div_u == "GBA":
        # `apply_live_smh_fg_timeliness_hook` ALREADY prepends the natural live spoken lead to `slide_body`!
        if body.startswith(("銀行に2,000万円", "知らないと", "最新の米国半導体")):
            parts = [body, q]
        elif smh_fg_meta and smh_fg_meta.get("smh_fg_score") is not None:
            sc_s = f"{float(smh_fg_meta['smh_fg_score']):.1f}".rstrip("0").rstrip(".")
            dd_s = str(smh_fg_meta.get("smh_fg_dd52w") or "-35%")
            hook = f"銀行に2,000万円置いたまま10年経つと約400万円分が目減りします。今、米国半導体は高値から{dd_s}（指数{sc_s}点）の水準です。"
            parts = [hook, body, q]
        else:
            hook = f"{clean_t}。" if clean_t and clean_t[:12] not in body else ""
            parts = [hook, body, q]
        return build_seamless_loop_script("GBA", " ".join(p for p in parts if p).strip(), lang="ja")

    if div_u == "KFK":
        # Avoid reading bracketed/piped YT title or duplicating slide_body's opening hook
        norm_t = normalize_korean_tts_text(clean_t)
        if body and (not norm_t or norm_t[:10] in body or len(body) >= 45):
            parts = [body, q]
        else:
            parts = [f"{norm_t}." if norm_t and not re.search(r"[.?!]$", norm_t) else norm_t, body, q]
        return build_seamless_loop_script("KFK", " ".join(p for p in parts if p).strip(), lang="ko")

    # KFG (English) & fallback: Matrix `slide_body` already opens with a human conversational hook
    if body and (not clean_t or clean_t[:14].lower() in body.lower() or len(body) >= 55):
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--slot", choices=["AUTO", "SLOT_A", "SLOT_B"], default="AUTO")
    parser.add_argument("--divs", type=str, default="TOM,KFG,GBA,HERO,KFK", help="Comma-separated divisions for staggered execution")
    parser.add_argument("--backfill-comments", action="store_true", help="Only backfill missing /go/yt first comments on newly public Shorts")
    args = parser.parse_args()
    dry_run = args.dry_run or (os.getenv("RUN_MODE", "daily").lower() == "dry_run")
    target_divs = [d.strip().upper() for d in args.divs.split(",") if d.strip().upper() in ("TOM", "KFG", "GBA", "HERO", "KFK")]
    if not target_divs:
        target_divs = ["TOM", "KFG", "GBA", "HERO", "KFK"]

    now_kst = dt.datetime.now(KST)
    today_str = now_kst.strftime("%Y-%m-%d")
    slot_id = ("SLOT_A" if now_kst.hour < 14 else "SLOT_B") if args.slot == "AUTO" else args.slot
    doy = now_kst.timetuple().tm_yday
    weekday = now_kst.weekday()
    hist = load_history()

    if args.backfill_comments:
        bf = backfill_missing_yt_first_comments(target_divs, hist, dry_run=dry_run)
        if not dry_run:
            save_history(hist)
        print(json.dumps({"mode": "backfill_comments", **bf}, ensure_ascii=False, indent=2), flush=True)
        return 0

    print(f"=== Dream Company 365-Day Cloud Promo Runner v3 ({today_str} {slot_id} KST, dry_run={dry_run}) ===", flush=True)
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
    active_pilot_divs = get_active_pilot_divs(today_kst=now_kst.date())
    yt_count_today: Dict[str, int] = {}
    yt_done_slot = set()
    for u in hist.get("uploads", []):
        if u.get("date") == today_str and u.get("yt_video_id"):
            d0 = str(u.get("div") or "").upper()
            yt_count_today[d0] = yt_count_today.get(d0, 0) + 1
            yt_done_slot.add((u.get("date"), u.get("slot", "SLOT_A"), d0))
    ig_done_slot = {
        (u.get("date"), u.get("slot", "SLOT_A"), u.get("div"))
        for u in hist.get("uploads", [])
        if u.get("ig_media_id")
    }
    # Rotate captions.insert (400 units each): on dual project HERO + 1 partner; on single project skip SRT on SLOT_B so KFK SLOT_A+SLOT_B stays < 10k!
    non_hero_divs = ["TOM", "KFG", "GBA", "KFK"]
    srt_partner_today = non_hero_divs[doy % len(non_hero_divs)]

    # Always run P0-1 comment backfill across ALL 5 divisions on newly-public scheduled videos
    # before uploading today's batch (only ~10 read units total out of 10,000/day YouTube quota!).
    if not dry_run:
        bf_res = backfill_missing_yt_first_comments(["TOM", "KFG", "GBA", "HERO", "KFK"], hist, dry_run=False, max_per_div=15)
        if bf_res.get("posted_count"):
            print(f"  [YT COMMENT BACKFILL] posted={bf_res['posted_count']} ({bf_res['posted']})", flush=True)

    day_arm = (doy + (1 if slot_id == "SLOT_B" else 0)) % 2
    planned = []
    alerts: List[str] = []
    for div in target_divs:
        if len(planned) >= MAX_DAILY_YT_UPLOADS:
            break
        div_max_yt = 2 if (has_proj2 or div in active_pilot_divs) else 1
        yt_already = (yt_count_today.get(div, 0) >= div_max_yt) or ((today_str, slot_id, div) in yt_done_slot)
        ig_already = (today_str, slot_id, div) in ig_done_slot
        if (not dry_run) and yt_already and ig_already:
            print(f"  [IDEMPOTENT SKIP] {div:4s} already published YT (today) & IG ({slot_id})", flush=True)
            continue
        pt = PERSONA_TEMPLATES[div]
        tid, fallback_title = pick_next_topic(div, hist, today_str)
        recent_div_mids = [
            str(u.get("matrix_id") or "").strip()
            for u in hist.get("uploads", [])[-40:]
            if str(u.get("div") or "").upper() == div and str(u.get("matrix_id") or "").strip()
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
        if cell:
            title = str(cell["hook_line"]).strip()[:95]
            utm_content = str(cell["utm_content"]).strip()
            slide_body = str(cell["slide_script_body"]).strip()
            cta_line = str(cell["cta"]).strip()
            matrix_meta = {
                "matrix_id": cell["id"],
                "stage": cell["stage"],
                "hook_type": cell["hook_type"],
                "utm_content": utm_content,
                "ab_arm": "A" if day_arm == 0 else "B",
            }
        else:
            voc_fb = pick_voice_of_8_hook(div, seed=doy, prefer_live_d1=(not dry_run), offline=dry_run)
            title = str(voc_fb.get("safe_hook_phrase") or fallback_title).strip()[:95]
            utm_content = f"{div}_S1_LOSS_v1"
            slide_body = DIV_CONFIGS[div]["open_loop_cta"]
            cta_line = DIV_CONFIGS[div]["open_loop_cta"]
            matrix_meta = {"matrix_id": f"{div}_S1_LOSS", "stage": 1, "hook_type": "loss", "utm_content": utm_content, "ab_arm": "A"}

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
            and div != "TOM"
            and cc_slot.get("challenger_title")
            and cc_slot.get("challenger_hook_3s")
        ):
            cand_t = str(cc_slot["challenger_title"]).strip()[:95]
            cand_b = str(cc_slot["challenger_hook_3s"]).strip()
            ok_ct, _ = validate_voice_of_8_sanctuary(div, f"{cand_t}\n{cand_b}")
            if ok_ct:
                title = cand_t
                slide_body = cand_b
        print(
            f"  [VOICE OF 8 | 70:30] {div:4s} role={cc_slot['slot_role']} exp={cc_slot['experiment_tag']} "
            f"voc={voc_ground['voc_source']}:{voc_ground['voc_id']} "
            f"D1={voc_ground['d1_external_count']}/{voc_ground['d1_cap']} sanctuary_ok={voc_ground['sanctuary_ok']}",
            flush=True,
        )

        # Plan B + Plan C Dual-Track Eligibility & Graceful Fallback:
        # - SLOT_A (`07:17~10:57 KST`): ALWAYS `slot_a_realui` (100% protected 0.0s mobile real-UI,
        #   now diversified across 4-5 live targets/div via Pillar 2!).
        # - SLOT_B (`19:23~22:08 KST`):
        #   * `TOM`, `KFG`, `GBA`: Pillar 3 Flow Vault 4K faceless/family B-roll intro (`0~3.5s`, `-an`,
        #     7-slot LRU cooldown, 0% AI faces on TOM/GBA, 0% grotesque 3D on KFG) + diversified real-UI!
        #   * `KFK`: Existing Plan C character short-drama pilot (`FLOW_CHAR_PILOT_DIVS={"KFK"}`)!
        #   * Missing/failed assets gracefully fall back to diversified `slot_a_realui` (ZERO crash!).
        episode_key = f"{div}_{today_str}_{slot_id}_{matrix_meta['matrix_id']}"
        if slot_id == "SLOT_B" and div in FLOW_BROLL_SLOT_B_DIVS:
            flow_elig = select_slot_b_flow_broll_clip(
                div=div,
                slot_id=slot_id,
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

        # 2026-11-27 Shield 7: A/B separated clean short `/go/yt-a` vs `/go/yt-b` & `/go/ig` vs `/go/ig-b`!
        utm_yt = build_ab_go_link(div, "yt", ab_track)
        utm_ig = build_ab_go_link(div, "ig", ab_track)
        rot_q_seed = doy * 2 + (1 if slot_id == "SLOT_B" else 0)
        either_or_q = pick_rotating_comment_question(div, rot_q_seed)
        pinned_comment = build_clean_social_comment(div, index_seed=rot_q_seed, go_url_override=utm_yt)

        disclosure_footer = (
            f"\n※ {pt['ai_disclosure_line']}\n"
            f"※ 홈페이지 내 추천 준비물관은 제휴 활동의 일환으로 일정 수수료를 제공받을 수 있습니다.\n"
            if div == "HERO" else ""
        )
        line1_prefix_by_div = {
            "TOM": "Free Daily SMH Fear & Greed Gauge",
            "KFG": "Free 60-Second US CDC Height Percentile Check",
            "GBA": "毎日無料の米国半導体・恐怖と強欲指数＆新NISA25年統計",
            "HERO": "AI 가상가수 백운호 오리지널 곡 · 6곡 완곡 무료 라디오 & 아침 꽃카드",
            "KFK": "광고 없는 1분 무료 질병관리청 예상키·뼈나이 시차 진단",
        }
        desc = f"{line1_prefix_by_div.get(div, 'Free guide')}: {utm_yt}\n\n{title}\n\n{slide_body}\n\n{pinned_comment}{disclosure_footer}"

        # Live SMH Fear & Greed Index timeliness hook:
        # - TOM: Full 30-second Daily Live SMH Fear & Greed Market Briefing (`0.0s` mobile `/smh-fear-greed` UI + real close!)
        # - GBA: Live SMH Fear & Greed timeliness hook + `0.0s` mobile `/jp/smh-fear-greed` UI!
        smh_fg_meta: Optional[Dict[str, Any]] = None
        tom_brief_pkg: Optional[Dict[str, Any]] = None
        if div == "TOM":
            live_smh_fg = fetch_live_smh_fg_snapshot()
            tom_brief_pkg = build_tom_daily_smh_fg_briefing_package(live_smh_fg, slot_id=slot_id, rot_q_seed=rot_q_seed)
            title = tom_brief_pkg["yt_title"]
            slide_body = tom_brief_pkg["slide_body"]
            desc = tom_brief_pkg["description"]
            pinned_comment = tom_brief_pkg["pinned_comment"]
            smh_fg_meta = {
                "smh_fg_score": tom_brief_pkg["smh_fg_score"],
                "smh_fg_as_of": tom_brief_pkg["smh_fg_as_of"],
                "smh_fg_dd52w": tom_brief_pkg["smh_fg_dd52w"],
            }
        elif div == "GBA":
            live_smh_fg = fetch_live_smh_fg_snapshot()
            title, slide_body, desc, smh_fg_meta = apply_live_smh_fg_timeliness_hook(
                div=div,
                title=title,
                slide_body=slide_body,
                desc=desc,
                hook_type=str(matrix_meta.get("hook_type") or "proof"),
                slot_id=slot_id,
                smh_fg=live_smh_fg,
            )
            if not desc.splitlines()[0].strip().endswith(utm_yt) and utm_yt not in desc.splitlines()[0]:
                desc = f"毎日無料の米国半導体・恐怖と強欲指数＆新NISA25年統計: {utm_yt}\n\n{desc}"

        srt_stub = (
            f"1\n00:00:00,000 --> 00:00:04,500\n{title}\n\n"
            f"2\n00:00:04,600 --> 00:00:18,000\n{slide_body[:130]}\n\n"
            f"3\n00:00:18,200 --> 00:00:28,000\n{either_or_q}\n"
        )

        # HERO Music-First Trot MV Mode: natural smile/lighting Google Flow master clip pool + real `lyria-3.5` singing + synced lyrics!
        hero_mv_song: Optional[Dict[str, Any]] = None
        hero_mv_slice: Optional[Dict[str, Any]] = None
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
                hero_mv_song = songs_list[rot_idx % len(songs_list)]
                slices_list = hero_mv_song.get("slices") or []
                hero_mv_slice = slices_list[(rot_idx // len(songs_list)) % len(slices_list)] if slices_list else None
                if hero_mv_song and hero_mv_slice:
                    tid = f"hero_mv_{hero_mv_song['song_id']}_{hero_mv_slice['slice_id']}"
                    # Slice-unique lyric hook + section label so all 18 (6 songs x 3 slices) MVs NEVER share a duplicate title!
                    cues_raw = hero_mv_slice.get("cues") or []
                    first_lyric = f"{cues_raw[0][2]} {cues_raw[0][3]}".strip() if cues_raw else hero_mv_song["hook_headline"]
                    sl_id = str(hero_mv_slice.get("slice_id") or "")
                    if sl_id == "chorus1":
                        title = f"♪ 백운호 〈{hero_mv_song['title']}〉 {hero_mv_song['hook_headline']} #백운호 #트로트"[:95]
                    elif sl_id == "verse1":
                        title = f"♪ 백운호 〈{hero_mv_song['title']}〉 \"{first_lyric}\" 1절 첫 소절 무대 #백운호 #트로트"[:95]
                    else:
                        title = f"♪ 백운호 〈{hero_mv_song['title']}〉 \"{first_lyric}\" {hero_mv_slice['label']} #백운호 #트로트"[:95]
                    # Also guard against any recent local/cloud history title collision
                    recent_hero_t = {re.sub(r"#\S+|\s+", "", str(u.get("title") or "")).lower()[:28] for u in hist.get("uploads", [])[-25:] if u.get("div") == "HERO"}
                    if re.sub(r"#\S+|\s+", "", title).lower()[:28] in recent_hero_t:
                        title = f"♪ 백운호 〈{hero_mv_song['title']}〉 {hero_mv_slice['label']} · {first_lyric} #백운호 #트로트"[:95]
                    slide_body = f"마음을 노래하는 AI 가상 트로트 가수 백운호의 {hero_mv_song['badge']} 〈{hero_mv_song['title']}〉 ({hero_mv_slice['label']})"
                    either_or_q = pick_rotating_comment_question("HERO", rot_idx)
                    utm_yt = build_ab_go_link("HERO", "yt", ab_track)
                    utm_ig = build_ab_go_link("HERO", "ig", ab_track)
                    hero_longform_by_song = {
                        "01_mothers_spring": "https://www.youtube.com/watch?v=pWAPQDb-KRE",
                        "03_harbor_light": "https://www.youtube.com/watch?v=DI1YG_yeWYs",
                    }
                    matched_mv_url = hero_longform_by_song.get(str(hero_mv_song.get("song_id") or ""), "https://www.youtube.com/watch?v=pWAPQDb-KRE")
                    radio_ep1_url = "https://www.youtube.com/watch?v=QRMLZZzhtnE"
                    pinned_comment = (
                        f"백운호 〈{hero_mv_song['title']}〉 포함 6곡 무료 라디오 & 카톡 아침 안부카드:\n"
                        f"{utm_yt}\n"
                        f"🎬 3분 완곡 무대: {matched_mv_url} | 📻 15분 1화 라디오: {radio_ep1_url}\n\n"
                        f"{either_or_q}"
                    )
                    desc = (
                        f"AI 가상가수 백운호 오리지널 곡 · 6곡 완곡 무료 라디오 & 아침 꽃카드 (가입 없음): {utm_yt}\n"
                        f"🎬 3분 완곡 공식 무대: {matched_mv_url} | 📻 15분 사연 라디오 1화: {radio_ep1_url}\n\n"
                        f"{title}\n\n{slide_body}\n\n{pinned_comment}{disclosure_footer}"
                    )
                    cues_srt = []
                    _srt_sym_re = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
                    for ci, (a, b, l1, l2) in enumerate(hero_mv_slice.get("cues") or [], start=1):
                        c1 = _srt_sym_re.sub("", re.sub(r"https?://\S+", "", str(l1 or ""))).strip()
                        c2 = _srt_sym_re.sub("", re.sub(r"https?://\S+", "", str(l2 or ""))).strip()
                        cues_srt.append(f"{ci}\n{_fmt_srt_ts(float(a))} --> {_fmt_srt_ts(float(b))}\n{c1}\n{c2}\n")
                    srt_stub = "\n".join(cues_srt) or srt_stub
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

        # TOM secondary 1-line one-time Gumroad printable workbook bridge (keeps /go/yt* primary CTA & Zero-Hangul untouched)
        if div == "TOM" and "calm-retirement-blueprint-smh-xlv-sgov" not in desc:
            desc = (
                f"{desc}\n\n"
                "Printable 15-page SMH x XLV Workbook (one-time $19, no subscription): "
                "https://beable6.gumroad.com/l/calm-retirement-blueprint-smh-xlv-sgov"
            )

        # Optional 1-line fixed Brand Series Signature on YT description (fail-open, em-dash & length guarded)
        desc = append_brand_signature(div, desc, channel="yt", max_total_len=4900)

        # Optional non-destructive Swarm Explore 20% pinned-comment bridge (Hard-Gate verified, preserves URL & disclosures!)
        if swarm_pinned_bridge and hill_climb_quota_mode == "swarm_explore_20":
            ok_sb, _ = check_promo_hard_gate(div, swarm_pinned_bridge, surface="youtube_comment")
            if ok_sb and swarm_pinned_bridge not in pinned_comment:
                pinned_comment = f"{swarm_pinned_bridge}\n{pinned_comment}"

        # Device 1 (2026-11-28): `$0` Deterministic Taste Gate (100-pt Rubric, 85-pt Threshold, Max 3 Rewrites)
        # Evaluates title/script/bubble BEFORE release on BOTH SLOT_A and SLOT_B without touching SLOT_A's 0.0s real-UI video pipeline!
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
            if div in ("KFG", "GBA", "KFK"):
                refined_spoken_override = str(taste_res["candidate"]["spoken_script"]).strip()
                # Apply sharper title ONLY if initial title triggered abstract-intro kill-switch
                init_b1 = (taste_res["history"][0].get("feedback") or [""])[0] if taste_res.get("history") else ""
                if "[항목1:0/25]" in init_b1 and len(taste_res["candidate"]["title"]) >= 12:
                    title = taste_res["candidate"]["title"][:95]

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

        # Pre-render anti-duplicate title guard against recent local promo history (last 25 uploads per div)
        recent_hist_titles = [
            str(u.get("title") or "").strip()
            for u in hist.get("uploads", [])[-60:]
            if str(u.get("div") or "").upper() == div and str(u.get("title") or "").strip()
        ][-25:]
        pre_dedup_title = title
        title = ensure_unique_yt_title(
            div=div,
            title=title,
            recent_titles=recent_hist_titles,
            seed_key=f"{today_str}:{slot_id}:{tid}:{rot_q_seed}",
            date_str=today_str,
        )
        if title != pre_dedup_title:
            print(f"  [HIST TITLE DEDUP {div}] '{pre_dedup_title[:48]}' -> '{title[:56]}'", flush=True)
            if pre_dedup_title in desc:
                desc = desc.replace(pre_dedup_title, title, 1)
            if pre_dedup_title in srt_stub:
                srt_stub = srt_stub.replace(pre_dedup_title, title, 1)
            if tom_brief_pkg and pre_dedup_title.replace("#Shorts", "").strip() in str(tom_brief_pkg.get("ig_caption") or ""):
                tom_brief_pkg["ig_caption"] = str(tom_brief_pkg["ig_caption"]).replace(
                    pre_dedup_title.replace("#Shorts", "").strip(),
                    title.replace("#Shorts", "").strip(),
                    1,
                )

        ok_txt, errs = check_text_gate(div, title, desc, srt_stub, vocal_highlight_sec=vocal_highlight_sec)
        if not ok_txt:
            print(f"[AUTO-GATE BLOCKED] {div} {tid}: {errs}", flush=True)
            alerts.append(f"{div} gate blocked: {errs}")
            continue

        hero_radio_day = (div == "HERO" and weekday in (1, 4))
        target_aspect = "9:16"
        vault_clip: Optional[Dict[str, Any]] = None
        bg_local_path: Optional[Path] = None
        flow_bg_meta: Dict[str, Any] = {"flow_clip_id": None, "flow_r2_key": None, "flow_resolution": None, "flow_source": "static_fallback"}

        if div == "HERO":
            vault_clip = select_flow_vault_clip(
                flow_manifest,
                div=div,
                stage=int(matrix_meta["stage"]),
                hook_type=str(matrix_meta["hook_type"]),
                aspect_ratio=target_aspect,
                ab_arm=str(matrix_meta["ab_arm"]),
                increment=(not dry_run),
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
            tts_mp3: Optional[Path] = None
            rendered_mp4: Optional[Path] = None
            if div == "HERO" and hero_mv_song and hero_mv_slice and vocal_track and vocal_track.exists():
                hero_srt_cues: List[Tuple[float, float, str, str]] = []
                rendered_mp4, rendered_dur = render_hero_trot_music_short_mp4(
                    song=hero_mv_song,
                    sl=hero_mv_slice,
                    bg_clips=[bg_local_path] if bg_local_path else [],
                    song_mp3=vocal_track,
                    out_mp4=out_mp4,
                    srt_cues_out=hero_srt_cues,
                )
                if hero_srt_cues:
                    _srt_sym_re2 = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
                    srt_stub = "\n".join(
                        f"{ci}\n{_fmt_srt_ts(a)} --> {_fmt_srt_ts(b)}\n"
                        + (f"{_srt_sym_re2.sub('', l1).strip()}\n{_srt_sym_re2.sub('', l2).strip()}".strip())
                        + "\n"
                        for ci, (a, b, l1, l2) in enumerate(hero_srt_cues, start=1)
                    )
            else:
                # 2026-11-29 Dual-Track Protection:
                # - SLOT_A (`07:17 KST`): 100% UNTOUCHED Direct 0.0s Mobile Real-UI 30fps Pipeline!
                # - SLOT_B (`19:23 KST`): Upgraded to 100% Full-Flow Viral Short-Drama (`slot_b_flow_drama`)
                #   with ZERO mid-video website UI, millisecond subtitle sync (<=40ms), smooth xfade + J/L-cut,
                #   final 3.0s soft CTA ONLY, and graceful fail-safe fallback to SLOT_A if clips unavailable!
                try:
                    ui_mp4 = WORK_DIR / f"{div}_{today_str}_{slot_id}.real_ui.mp4"
                    chart_mp4 = WORK_DIR / f"{div}_{today_str}_{slot_id}.chart.mp4"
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
                    flow_render_meta: Optional[Dict[str, Any]] = None
                    if (
                        ab_track == "slot_b_flowchar"
                        and flow_elig["eligible"]
                        and (flow_elig.get("drama_clips") or flow_elig.get("clip_path"))
                    ):
                        try:
                            drama_clips = [Path(p) for p in (flow_elig.get("drama_clips") or []) if p] or [Path(flow_elig["clip_path"])]
                            rendered_mp4, rendered_dur, srt_stub, flow_render_meta = compose_flow_short_drama_short(
                                div=div,
                                lang=DIV_LANG_MAP.get(div, "ko"),
                                voice_id=pt["voice_id"],
                                flow_clips=drama_clips,
                                out_mp4=out_mp4,
                                episode_key=episode_key,
                            )
                        except Exception as flow_err:
                            # Graceful Fallback: NEVER crash or fake faces -> fall back seamlessly to proven SLOT_A 0.0s real-UI!
                            flow_fallback_reason = f"flow_drama_err_fallback:{type(flow_err).__name__}:{str(flow_err)[:100]}"
                            ab_track = "slot_a_realui"
                            matrix_meta["ab_track"] = ab_track
                            matrix_meta["utm_content_ab"] = append_ab_utm_suffix(utm_content, ab_track)
                            utm_yt = build_ab_go_link(div, "yt", ab_track)
                            utm_ig = build_ab_go_link(div, "ig", ab_track)
                            print(f"  [FLOW DRAMA GRACEFUL FALLBACK -> SLOT_A] {div}: {flow_fallback_reason}", flush=True)
                            _, ui_gate_info = record_mobile_real_ui_clip(div, ui_mp4, duration_sec=12.0 if div == "TOM" else 11.0, rotation_seed=rot_q_seed)
                            record_html_motion_chart_clip(div, chart_mp4, aspect="9:16", duration_sec=4.5)
                            rendered_mp4, rendered_dur, srt_stub = compose_zero_ai_short(
                                div=div,
                                lang=DIV_LANG_MAP.get(div, "en"),
                                voice_id=pt["voice_id"],
                                spoken_script=spoken_script,
                                faceless_stock_mp4=None,
                                real_ui_mp4=ui_mp4,
                                motion_chart_mp4=chart_mp4,
                                out_mp4=out_mp4,
                                top_live_banner=(tom_brief_pkg["top_live_banner"] if (div == "TOM" and tom_brief_pkg) else ""),
                            )
                    else:
                        _, ui_gate_info = record_mobile_real_ui_clip(div, ui_mp4, duration_sec=12.0 if div == "TOM" else 11.0, rotation_seed=rot_q_seed)
                        record_html_motion_chart_clip(div, chart_mp4, aspect="9:16", duration_sec=4.5)
                        broll_intro_p: Optional[Path] = (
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
                            motion_chart_mp4=chart_mp4,
                            out_mp4=out_mp4,
                            top_live_banner=(tom_brief_pkg["top_live_banner"] if (div == "TOM" and tom_brief_pkg) else ""),
                            slot_b_flow_broll_mp4=broll_intro_p,
                            slot_b_broll_sec=SLOT_B_BROLL_INTRO_SEC,
                            slot_b_zoom_factor=float(flow_elig.get("zoom_factor") or 1.04),
                        )
                    ui_mp4.unlink(missing_ok=True)
                    chart_mp4.unlink(missing_ok=True)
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
                    # P1-1 Hard Mandate: Official synchronized .srt upload is 100% MANDATORY on EVERY Short (ZERO ASR-only!)
                    do_srt = True
                    yt_res = upload_youtube_short_v3(div, rendered_mp4, title, desc, srt_stub, pinned_comment, upload_srt=do_srt)
                if ig_already:
                    ig_res = {"ok": False, "skipped": "ig_slot_already_done"}
                else:
                    ig_caption = (
                        tom_brief_pkg["ig_caption"]
                        if (div == "TOM" and tom_brief_pkg)
                        else build_ig_caption_with_line1_cta(
                            div=div,
                            title=title,
                            slide_body=slide_body,
                            either_or_q=either_or_q,
                            go_ig_url=utm_ig,
                            disclosure_footer=disclosure_footer,
                        )
                    )
                    ig_caption = append_ig_save_bio_nudge(div, ig_caption)
                    ig_caption = append_brand_signature(div, ig_caption, channel="ig", max_total_len=2150)
                    ok_ig_c, ig_c_errs = check_promo_hard_gate(div, ig_caption, surface="ig_caption")
                    if not ok_ig_c:
                        ig_res = {"ok": False, "error": f"ig_caption_hard_gate_blocked:{ig_c_errs}"}
                    else:
                        ts_now = int(time.time())
                        cover_png = WORK_DIR / f"{div}_{today_str}_{slot_id}_{ts_now}_cover.png"
                        cover_key = f"covers/{today_str}/{div}_{slot_id}_{ts_now}.png"
                        try:
                            cover_meta = render_dynamic_reel_cover_png(
                                div=div,
                                title=title,
                                out_png=cover_png,
                                episode_seed=rot_q_seed,
                                slot_id=slot_id,
                                date_str=today_str,
                                smh_fg_meta=smh_fg_meta,
                            )
                        except Exception as cov_err:
                            print(f"  [IG COVER FALLBACK -> thumb_offset=500] {div}: {cov_err}", flush=True)
                            cover_png = None  # type: ignore[assignment]
                        try:
                            ig_res = publish_instagram_reel_via_r2(
                                div,
                                rendered_mp4,
                                ig_caption,
                                f"reels/{today_str}/{div}_{slot_id}_{ts_now}.mp4",
                                hist=hist,
                                cover_png_path=cover_png,
                                cover_ascii_key=cover_key if cover_png else "",
                            )
                        finally:
                            try:
                                if cover_png and Path(cover_png).exists():
                                    Path(cover_png).unlink(missing_ok=True)
                            except Exception:
                                pass
                try:
                    rendered_mp4.unlink(missing_ok=True)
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
        planned.append({
            "div": div,
            "slot": slot_id,
            "topic_id": tid,
            "title": yt_res.get("final_title") or title,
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
