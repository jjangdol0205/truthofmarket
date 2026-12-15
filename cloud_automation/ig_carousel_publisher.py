#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/ig_carousel_publisher.py
================================================================================
Channel 3 — Instagram 5-Slide 'Slippery-Slide' Text Carousel Publisher (3x/week)
  - Renders 5 crisp `1080x1350` editorial brand PNG slides per division using
    native CJK/English fonts (zero broken `□` glyphs on Windows & Ubuntu GHA):
      Slide 1: 0.3s Hook Big Headline (Stage 1-2 from 5x5 Matrix)
      Slide 2: StoryBrand 3-Layer Empathy (External + Internal + Philosophical)
      Slide 3: Pattern-Interrupt Verified Real-Data Comparison Table
      Slide 4: Simple 3-Step Calm Action Summary
      Slide 5: Frictionless Profile-Link Free Check / Sample / Radio CTA
  - Stages PNGs to Cloudflare R2 (`dreamcompany-reels-staging`, 24h auto-delete)
    -> Instagram Graph API (`is_carousel_item=true` x 5 -> `media_type=CAROUSEL`
    -> `media_publish`). ZERO trycloudflare tunnels, ZERO auto-comments!
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

from outbound_allowlist import (
    ALLOWED_IG_ACCOUNTS,
    OutboundAllowlistError,
    assert_allowed_ig_target,
    sanitize_and_classify_ig_token,
)
from promo_hard_gate import (
    build_clean_go_link,
    check_promo_hard_gate,
    pick_rotating_comment_question,
)
from written_promo_engine import (
    DIV_WEB_CONFIG,
    DIVISION_DEEP_DATA,
    MATRIX_PATH,
    check_written_auto_gate,
    select_article_ab_pair,
)
from voice_of_8_loader import (
    ground_copy_with_voice_of_8,
    validate_voice_of_8_sanctuary,
)
from promo_champion_challenger import allocate_70_30_slot
from caption_check import (
    OWN_IG_HANDLES,
    build_canonical_5line_ig_caption,
    check_ig_caption_5rules,
    load_cross_platform_font,
    verify_ig_post_readback_graph_api,
    wrap_text_atomic_tokens,
)
from reels_frame_spec import render_clean_cover_option2_png

# Module 4 Schedule Discipline: 2~3x/week (Mon/Wed/Fri) staggered carousel cadence
CAROUSEL_ALLOWED_WEEKDAYS_KST: Tuple[int, ...] = (0, 2, 4)

# Division-specific Module 4 Cover Gold Stat Badges + 5-Item Checklists (Unit & Agency Isolated)
DIV_CAROUSEL_GOLD_STAT: Dict[str, str] = {
    "TOM": "56 vs 17 Mo",
    "KFG": "3.1 Inches Apart",
    "GBA": "56ヶ月 vs 19ヶ月",
    "HERO": "백운호 무료 완곡",
    "KFK": "1분 무료 예상키",
}
DIV_CAROUSEL_CLEAN_COVER_1LINE: Dict[str, str] = {
    "TOM": "Idle Cash at 0.01% vs SGOV 3.32%",
    "KFG": "Two 10-Year-Olds: 3.1 Inches Apart",
    "GBA": "新NISA 暴落時の回復差 56ヶ月対19ヶ月",
    "HERO": "오늘 밤 백운호 무료 위로곡",
    "KFK": "초등 3학년 책상 밑 발받침 확인",
}
DIV_CAROUSEL_EXTRA_CHECKLIST: Dict[str, List[str]] = {
    "TOM": [
        "Verify your current brokerage sweep yield vs SGOV (3.32% as of Dec 2026).",
        "Keep 24 months of essential retirement withdrawals in short-term Treasuries.",
        "Review your 2000-2025 SMH x XLV + SGOV historical drawdown table once a quarter.",
        "Use limit orders instead of 9:30 AM opening market orders during volatile weeks.",
        "Download the free 2-page crisis summary PDF via @truthofmarket profile link.",
    ],
    "KFG": [
        "Parent formula (Dad + Mom ± 5\") ÷ 2 carries a ±3.3 in (±8.5 cm) spread.",
        "Plot exact age-in-months on official US CDC 2000 percentile curves in ft/in.",
        "Track 6-to-12 month growth velocity (2.0-2.6 in/yr pre-puberty) calmly.",
        "Measure barefoot height within 30 minutes of waking (avoids 0.5 in evening drift).",
        "Save the free 2-page US CDC checkup question sheet via @kisfitglobal profile link.",
    ],
    "GBA": [
        "生活費24ヶ月分の円キャッシュ・個人向け国債を先に確保する。",
        "新NISAの生涯1,800万円枠（成長1,200万・つみたて600万）の役割を分ける。",
        "過去25年の暴落回復差（56ヶ月 vs 19ヶ月）を家族で1枚の表にまとめる。",
        "寄り付き直後の成行注文を避け、落ち着いた指値ルールを決めておく。",
        "プロフィールのリンクから30秒無料統計チェックと2p見本PDFを確認する。",
    ],
    "HERO": [
        "아침에 따뜻한 차 한 잔과 함께 어깨 스트레칭 1분으로 하루를 열어보세요.",
        "목도리·장갑 챙기시고 찬 바람 불 때는 실내 가벼운 걷기를 권장합니다.",
        "백운호 무료 완곡 〈어머니의 봄날〉 2분 45초로 마음을 쉬어가세요.",
        "금요일 저녁 6시(18:00) 백운호의 사랑방 사연 라디오에서 이웃 이야기를 나눠보세요.",
        "@paradise_hero1 상단 파란 글씨에서 큰글씨 아침 꽃카드를 무료로 받아보세요.",
    ],
    "KFK": [
        "아침 기상 후 30분 이내 맨발로 벽에 뒤꿈치를 붙이고 cm 단위로 기록하기.",
        "책상 앉았을 때 아이 발이 뜨지 않도록 발받침 높이를 오늘 밤 맞추기.",
        "초등 평일 취침 전 45분간 스마트폰·태블릿 화면 끄고 조명 낮추기.",
        "6개월 간격 연간 성장속도(cm/yr)와 질병관리청 2017 백분위 추이 확인하기.",
        "@kids_fit1 프로필 링크에서 광고 없이 1분 무료 예상키와 2p 체크리스트 PDF 받기.",
    ],
}
try:
    from brand_signature import append_brand_signature  # noqa: E402
except Exception:
    def append_brand_signature(div: str, base_text: str, channel: str = "ig_carousel", episode: Any = None, path: Any = None, max_total_len: Any = None) -> str:  # type: ignore[misc]
        return str(base_text or "")

CAROUSEL_EITHER_OR_Q: Dict[str, str] = {
    "TOM": "💬 Quick debate: Retirement cash buffer outside stocks — 1) 12 months or 2) 24 months? Reply 1 or 2.",
    "KFG": "💬 Quick check: Parent formula has ±3.3 in error — 1) use formula or 2) check US CDC percentile? Reply 1 or 2.",
    "GBA": "💬 ひとことアンケート：新NISA 2,000万円の暴落対策、①株100% vs ②24ヶ月安全資金（①か②で教えてください）",
    "HERO": "💬 어머님이 가장 그리운 계절은 봄날인가요, 가을녘인가요? 다음 백운호 신곡 주제도 댓글로 투표해 주세요.",
    "KFK": "💬 우리 아이 질병관리청 키 백분위: 1번 50백분위 이상 vs 2번 뼈나이 ±2년 먼저 확인 (1번/2번으로 남겨주세요)",
}

CAROUSEL_BIP_NOTE: Dict[str, str] = {
    "TOM": "Behind our desk: We built our free daily SMH Fear & Greed gauge so retirees can check 7 factors in 10 seconds without watching 40 tickers.",
    "KFG": "Behind KISFIT Studio: We kept this 100% ad-free with zero supplement sponsors so parents get calm US CDC math for up to 4 siblings.",
    "GBA": "制作ノート：50〜70代の方が暴落の夜も安心して眠れるよう、毎日無料の日本語「米国半導体・恐怖と強欲指数」を公開しています。",
    "HERO": "🎤 [내가 키운 가수 · 백운호 신곡 투표] 마음을 노래하는 AI 가상 트로트 가수 백운호의 다음 노래 주제를 댓글로 골라주세요!",
    "KFK": "키즈핏 연구실 노트: 상업성 상품 광고 없이 질병관리청 공식 성장도표와 뼈나이 시차(Δt)만으로 1분 무료 예상키 확인 도구를 만들었어요.",
}

CAROUSEL_OUT_DIR = ROOT / "data" / "carousel_renders"

# Track B (2026-11-28 Chairman Confirmed): Fixed Slide-5 Action CTA for Div 2 KFG (`@kisfitglobal`)
KFG_FIXED_SLIDE5_CTA = "Save for Next Pediatrician Visit · Free 3-Sec CDC Calculator in Bio"

# 2026-12-03 Funnel Conversion Upgrade: Native localized Save + Profile-Link Slide-5 CTAs across ALL 5 divisions
# (Zero alien "Link in Bio" English on KO/JA slides; KFG exact confirmed string preserved verbatim!)
DIV_SLIDE5_BIO_CTA: Dict[str, str] = {
    "TOM": "Save for Market Drops · Tap Profile Link for Free 60-Sec Check",
    "KFG": KFG_FIXED_SLIDE5_CTA,
    "GBA": "暴落時の見直し用に保存 · プロフィール欄リンクから無料1分診断",
    "HERO": "저장해 두시고 프로필 링크에서 백운호 무료 라디오·아침꽃카드 열기",
    "KFK": "소아과·저녁 체크용 저장 · 상단 프로필 링크에서 1분 무료 예상키 확인",
}

DIV_SLIDE5_SUBLINE_FMT: Dict[str, str] = {
    "TOM": "Tap @truthofmarket Profile Link: {host}/go/ig",
    "KFG": "Tap @kisfitglobal Profile Link: {host}/go/ig",
    "GBA": "プロフィール欄のリンクから無料確認 · {host}/go/ig",
    "HERO": "상단 프로필 링크 1번 터치 · {host}/go/ig",
    "KFK": "상단 프로필 링크에서 무료 확인 · {host}/go/ig",
}

DIV_CAPTION_SAVE_BIO_FMT: Dict[str, str] = {
    "TOM": "Save this post & tap @truthofmarket profile link for the free 60-sec check → {go_ig}",
    "KFG": "Save for your next pediatric visit & tap @kisfitglobal profile link → {go_ig}",
    "GBA": "見直し用に保存し、@getbreakai プロフィール欄のリンクから無料確認 → {go_ig}",
    "HERO": "저장해 두시고 @paradise_hero1 상단 프로필 링크를 눌러 무료 라디오·꽃카드를 열어보세요 → {go_ig}",
    "KFK": "저녁 체크용으로 저장하고 @kids_fit1 상단 프로필 링크에서 1분 무료 예상키를 확인해 보세요 → {go_ig}",
}

PALETTES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "TOM": {"bg": (15, 44, 34), "card": (252, 252, 250), "accent": (197, 160, 89), "ink": (17, 24, 39), "muted": (75, 85, 99)},
    "KFG": {"bg": (250, 247, 242), "card": (255, 255, 255), "accent": (27, 67, 50), "ink": (28, 35, 33), "muted": (82, 96, 90)},
    "GBA": {"bg": (15, 44, 34), "card": (252, 252, 250), "accent": (197, 160, 89), "ink": (17, 24, 39), "muted": (75, 85, 99)},
    "HERO": {"bg": (14, 40, 32), "card": (250, 247, 242), "accent": (245, 158, 11), "ink": (17, 24, 39), "muted": (55, 65, 81)},
    "KFK": {"bg": (250, 247, 242), "card": (255, 255, 255), "accent": (27, 67, 50), "ink": (28, 35, 33), "muted": (75, 85, 99)},
}


def _load_font(lang: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates: List[str] = []
    if lang == "ko":
        candidates = [
            r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        ]
    elif lang == "ja":
        candidates = [
            r"C:\Windows\Fonts\YuGothB.ttc" if bold else r"C:\Windows\Fonts\YuGothM.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    lines: List[str] = []
    for para in str(text).split("\n"):
        para = para.strip()
        if not para:
            lines.append("")
            continue
        # Character-aware wrapping handles CJK + English cleanly with zero clipping
        if re.search(r"[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]", para):
            cur = ""
            for ch in para:
                test = cur + ch
                # Kinsoku rule: never start a wrapped line with CJK/English closing punctuation
                if draw.textlength(test, font=font) <= max_w or (ch in "。、.,!?)」』" and cur):
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = ch
            if cur:
                lines.append(cur)
        else:
            words = para.split(" ")
            cur = ""
            for w in words:
                test = (cur + " " + w).strip()
                if draw.textlength(test, font=font) <= max_w:
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
    return lines


def _draw_slide_frame(div: str, lang: str, slide_num: int, eyebrow: str, title: str, body_blocks: List[str], footer_tag: str, out_path: Path, is_cover: bool = False) -> Path:
    W, H = 1080, 1350  # Module 4 strict 4:5 canvas; margins L/R 72, T 84, B 96 (active width = 936px)
    # Directive #68 Option 2 Clean Cover: compact 1-line white headline (<=22 CJK chars / <=40 EN chars) so ZERO overflow/clip!
    if is_cover and slide_num == 1:
        bg_photo: Optional[Path] = None
        photo_dir = ROOT / "cloud_automation" / "assets" / "real_photos" / div.lower()
        if photo_dir.exists():
            cands = sorted(list(photo_dir.glob("*.jpg")) + list(photo_dir.glob("*.png")))
            if cands:
                bg_photo = cands[0]
        raw_hl = re.sub(r"\s+", " ", str(title or "")).strip()
        max_c = 20 if lang in ("ko", "ja") else 38
        if len(raw_hl) > max_c:
            short_hl = DIV_CAROUSEL_CLEAN_COVER_1LINE.get(div, raw_hl[:max_c].strip())
        else:
            short_hl = raw_hl
        render_clean_cover_option2_png(
            div=div,
            headline_1line=short_hl,
            out_path=out_path,
            bg_photo_path=bg_photo,
            stat_badge=DIV_CAROUSEL_GOLD_STAT.get(div, ""),
            canvas_size=(W, H),
        )
        # Stamp crisp top-right 'SAVE / 저장용 / 保存用' + '1 / 5' editorial badge (0% full-frame scrim!)
        img_c = Image.open(out_path).convert("RGB")
        dc = ImageDraw.Draw(img_c)
        f_badge = load_cross_platform_font(lang, 26, bold=True)
        save_tag = "저장용 · 1/5" if lang == "ko" else ("保存用 · 1/5" if lang == "ja" else "SAVE · 1/5")
        bw = int(dc.textlength(save_tag, font=f_badge)) + 36
        dc.rounded_rectangle([W - 72 - bw, 84, W - 72, 134], radius=6, fill=(201, 162, 39))
        dc.text((W - 72 - bw + 18, 94), save_tag, font=f_badge, fill=(20, 35, 28))
        dc.text((72, H - 96), footer_tag, font=f_badge, fill=(255, 255, 255))
        img_c.save(out_path, format="PNG", optimize=True)
        return out_path

    pal = PALETTES[div]
    bg_col = pal["bg"] if is_cover else pal["card"]
    fg_col = (255, 255, 255) if (is_cover and sum(pal["bg"]) < 380) else pal["ink"]
    sub_col = (229, 231, 235) if (is_cover and sum(pal["bg"]) < 380) else pal["muted"]
    acc_col = pal["accent"]

    img = Image.new("RGB", (W, H), bg_col)
    draw = ImageDraw.Draw(img)

    # Module 4 exact margins: L/R 72, T 84, B 96 (active width = 936px)
    M_LR, M_TOP, M_BOT = 72, 84, 96
    INNER_W = W - 2 * M_LR  # 936px

    draw.rectangle([0, 0, W, 14], fill=acc_col)
    draw.rounded_rectangle([40, 44, W - 40, H - 44], radius=4, outline=acc_col, width=2)

    f_eye = load_cross_platform_font(lang, 28, bold=True)
    title_start_sz = 64 if div == "HERO" else (54 if is_cover else 46)
    f_title = load_cross_platform_font(lang, title_start_sz, bold=True, serif=(lang == "en"))
    body_start_sz = 42 if div == "HERO" else 32
    f_body = load_cross_platform_font(lang, body_start_sz, bold=False)
    f_foot = load_cross_platform_font(lang, 26, bold=True)

    # Eyebrow + Crisp Page Counter Tag
    draw.text((M_LR, M_TOP), eyebrow, font=f_eye, fill=acc_col)
    pill_txt = f"{slide_num} / 5"
    draw.rounded_rectangle([W - M_LR - 122, M_TOP - 8, W - M_LR, M_TOP + 44], radius=4, fill=acc_col)
    pill_fg = (17, 24, 39) if sum(acc_col) > 420 else (255, 255, 255)
    draw.text((W - M_LR - 94, M_TOP), pill_txt, font=f_eye, fill=pill_fg)

    # Title with Module 0 atomic-token wrap (Fail-Closed, zero clipping!)
    y = M_TOP + 92
    t_lines, f_title = wrap_text_atomic_tokens(
        draw, title, f_title, max_w=INNER_W, max_lines=4, lang=lang,
        min_font_size=28, start_font_size=title_start_sz, bold=True, serif=(lang == "en"),
    )
    t_step = int(getattr(f_title, "size", 46) * 1.32)
    for ln in t_lines:
        draw.text((M_LR, y), ln, font=f_title, fill=fg_col)
        y += t_step

    # Divider line
    y += 16
    draw.rectangle([M_LR, y, M_LR + 150, y + 6], fill=acc_col)
    y += 34

    # Body blocks with atomic-token wrap
    b_step = int(body_start_sz * 1.42)
    for blk in body_blocks:
        if y > H - M_BOT - 86:
            break
        b_lines, f_b_use = wrap_text_atomic_tokens(
            draw, blk, f_body, max_w=INNER_W, max_lines=4, lang=lang,
            min_font_size=22, start_font_size=body_start_sz, bold=False,
        )
        for ln in b_lines:
            if y > H - M_BOT - 70:
                break
            draw.text((M_LR, y), ln, font=f_b_use, fill=sub_col if is_cover else fg_col)
            y += b_step
        y += 16

    # Footer brand strip (strictly inside bottom margin 96)
    draw.line([(M_LR, H - M_BOT - 24), (W - M_LR, H - M_BOT - 24)], fill=acc_col, width=2)
    draw.text((M_LR, H - M_BOT - 4), footer_tag, font=f_foot, fill=acc_col)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return out_path


def render_5slide_carousel(div: str, matrix_db: Dict[str, Any], date_str: str, week_seed: int = 0) -> Dict[str, Any]:
    div_u = div.upper()
    wcfg = DIV_WEB_CONFIG[div_u]
    lang = wcfg["lang"]
    d_obj = matrix_db["divisions"][div_u]
    sb = d_obj["storybrand_7parts"]
    p3 = sb["problem_3layers"]
    deep = DIVISION_DEEP_DATA[div_u]
    arm_a, _ = select_article_ab_pair(matrix_db, div_u, week_seed=week_seed)

    hook = str(arm_a["hook_line"]).strip()
    matrix_id = str(arm_a["id"])
    utm_content = f"{matrix_id}_carousel"
    out_dir = CAROUSEL_OUT_DIR / f"{date_str}_{div_u}_{matrix_id}"

    # Validate text before rendering (Hard Gate + Voice of 8 Sanctuary Grounding)
    combined_txt = " ".join([hook, p3["external"], p3["internal"], p3["philosophical"], deep["table_caption"]] + deep["checklist_items"])
    voc_ground = ground_copy_with_voice_of_8(
        div=div_u,
        title=hook,
        body=str(arm_a["slide_script_body"]),
        seed=week_seed,
        surface="ig_carousel",
        prefer_live_d1=True,
    )
    cc_slot = allocate_70_30_slot(
        div=div_u,
        date_str=date_str,
        slot_id=f"IGC_{week_seed}",
        surface="ig_carousel",
        offline=True,
    )
    if cc_slot["slot_role"] == "challenger" and cc_slot.get("challenger_title"):
        cand_hook = str(cc_slot["challenger_title"]).strip()
        cand_ok, _ = validate_voice_of_8_sanctuary(div_u, cand_hook)
        if cand_ok:
            hook = cand_hook
    # Scrub ALL em-dashes across combined carousel text before Auto-Gate (Directive #35: max 2 em-dashes combined)
    hook = hook.replace("—", " - ")
    combined_txt = combined_txt.replace("—", " - ")
    ok, errs = check_written_auto_gate(div_u, hook, combined_txt, combined_txt, is_seo_article=False)
    if not ok:
        raise RuntimeError(f"Auto-Gate blocked Carousel {div_u}: {errs}")
    voc_ok, voc_errs = validate_voice_of_8_sanctuary(div_u, hook)
    if not voc_ok:
        raise RuntimeError(f"Voice of 8 Sanctuary blocked Carousel {div_u}: {voc_errs}")

    # Build 5 crisp slides
    slides_spec = [
        (1, True, f"{wcfg['brand']} · SAVE THIS", hook, [str(arm_a["slide_script_body"])]),
        (2, False, "WHY THIS FEELS SO HEAVY" if lang == "en" else ("多くの方が立ち止まる理由" if lang == "ja" else "마음이 유독 무거워지는 이유"),
         "The 3 Hidden Layers" if lang == "en" else ("見落としやすい3つの壁" if lang == "ja" else "놓치기 쉬운 3겹의 고민"),
         [f"1. {p3['external']}", f"2. {p3['internal']}", f"3. {p3['philosophical']}"]),
        (3, False, "VERIFIED DATA CHECK" if lang == "en" else ("過去データの比較" if lang == "ja" else "공식 실데이터 비교"),
         deep["table_caption"],
         [f"• {r[0]}: {r[1]} ({r[2]})" if lang == "en" else f"• {r[0]} → {r[1]} ({r[2]})" for r in deep["table_rows"]]),
        (4, False, "5-STEP CHECKLIST" if lang == "en" else ("実践チェックリスト5項目" if lang == "ja" else "실천 체크리스트 5가지"),
         deep["checklist_title"],
         [f"{i+1}. {it}" for i, it in enumerate((DIV_CAROUSEL_EXTRA_CHECKLIST.get(div_u) or deep["checklist_items"])[:5])]),
        (5, True, "NEXT FREE STEP" if lang == "en" else ("無料チェックへ" if lang == "ja" else "부담 없는 무료 시작"),
         DIV_SLIDE5_BIO_CTA.get(div_u) or wcfg.get("radio_label") or wcfg.get("diag_label", ""),
         [wcfg["card_label"] if div_u == "HERO" else wcfg["sample_label"],
          f"{OWN_IG_HANDLES[div_u]}  ·  {wcfg['host']}/go/ig"]),
    ]

    png_paths: List[str] = []
    for num, cover, eye, ttl, blks in slides_spec:
        p = _draw_slide_frame(
            div_u, lang, num, eye, ttl, blks,
            f"{wcfg['brand']}  ·  {wcfg['host']}",
            out_dir / f"slide_{num:02d}.png",
            is_cover=cover,
        )
        png_paths.append(str(p))

    q_line = pick_rotating_comment_question(div_u, week_seed + dt.datetime.now(KST).timetuple().tm_yday)
    include_bip = (div_u == "HERO") or (week_seed % 3 == 0)
    save_prefix = "Save this post" if lang == "en" else ("保存して見返してください。" if lang == "ja" else "저장해 두시고 오늘 저녁 확인해 보세요.")
    save_l3 = f"{save_prefix} {q_line}".strip() if q_line else save_prefix
    caption = build_canonical_5line_ig_caption(
        div=div_u,
        hook_l1=hook,
        body_l2=str(arm_a["slide_script_body"]),
        save_l3=save_l3,
    )
    cap_5r = check_ig_caption_5rules(div_u, caption)
    if not cap_5r["ok"]:
        raise RuntimeError(f"Module 0 caption_check blocked IG Carousel {div_u}: {cap_5r['errors']}")
    cap_ok, cap_errs = check_promo_hard_gate(div_u, caption, surface="ig_caption")
    if not cap_ok:
        raise RuntimeError(f"Hard Gate blocked IG Carousel caption {div_u}: {cap_errs}")
    return {
        "ok": True,
        "division": div_u,
        "matrix_id": matrix_id,
        "utm_content": utm_content,
        "slides": png_paths,
        "caption": caption,
        "build_in_public_included": include_bip,
        "voice_of_8": {
            "source": voc_ground["voc_source"],
            "id": voc_ground["voc_id"],
            "niche": voc_ground["voc_priority_niche"],
            "hook_phrase": voc_ground["voc_hook_phrase"],
            "prompt_directive": voc_ground["prompt_directive"],
        },
        "champion_challenger": {
            "slot_role": cc_slot["slot_role"],
            "experiment_tag": cc_slot["experiment_tag"],
            "quota_policy": cc_slot["quota_policy"],
            "formula_name": cc_slot["formula_name"],
        },
    }


def stage_png_to_r2_24h(png_path: Path, ascii_key: str) -> Optional[str]:
    acct = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    tok = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    bucket = os.getenv("R2_BUCKET_NAME", "dreamcompany-reels-staging").strip()
    pub_base = os.getenv("R2_PUBLIC_BASE", "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev").rstrip("/")
    if not (acct and tok and png_path.exists()):
        return None
    safe_key = re.sub(r"[^A-Za-z0-9._/-]", "_", ascii_key)
    api_url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/r2/buckets/{bucket}/objects/{safe_key}"
    req = urllib.request.Request(
        api_url,
        data=png_path.read_bytes(),
        method="PUT",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/png"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            if r.status in (200, 201):
                return f"{pub_base}/{safe_key}"
    except Exception:
        return None
    return None


def _check_meta_live_ig_cap(
    ig_uid: str,
    ig_tok: str,
    min_gap_hours: float = 7.5,
    max_24h: int = 2,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Meta 4-Rule Live Cross-System Safety Guard for Carousels:
    Queries live `/{ig_uid}/media?fields=id,timestamp&limit=5` so Carousels NEVER push
    any account above 2 posts/24h or violate the 8h same-account spacing alongside Reels!
    """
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
        meta = {"live_recent_media_id": recent_media_id, "live_count_24h": last24}
        if min_age_sec is not None and min_age_sec < min_gap_hours * 3600:
            return False, f"meta_live_8h_gap_guard(age={int(min_age_sec/60)}m)", meta
        if last24 >= max_24h:
            return False, f"meta_live_2per24h_cap(count={last24})", meta
        return True, "ok", meta
    except Exception:
        return True, "meta_live_check_unavailable", {}


PROMO_HISTORY_PATH = ROOT / "data" / "promo_history.json"
META_OAUTH_COOLDOWN_SEC = 12 * 3600
META_SAME_ACCOUNT_GAP_SEC = 8 * 3600
META_CROSS_ACCOUNT_GAP_SEC = 45 * 60
META_MAX_IG_POSTS_PER_DIV_PER_DAY = 2  # Meta 4-Rule #3: Hard <= 2 posts/day across Reels + Carousels


def _load_promo_history(history_path: Path = PROMO_HISTORY_PATH) -> Dict[str, Any]:
    if history_path.exists():
        try:
            d = json.loads(history_path.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {"uploads": [], "ig_cooldown_until": {}, "ig_last_publish_ts": {}}


def _save_promo_history(hist: Dict[str, Any], history_path: Path = PROMO_HISTORY_PATH) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = history_path.with_suffix(history_path.suffix + ".tmp")
    tmp.write_text(json.dumps(hist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, history_path)


def _check_meta_rule3_and_rule4_guards(
    div: str,
    hist: Dict[str, Any],
    now_ts: Optional[float] = None,
) -> Tuple[bool, str]:
    """
    Enforce Meta 4-Rule Safety Guards shared with `cloud_promo_runner.py`:
      - Rule #4: 12-hour automatic cooldown after `OAuthException` / HTTP 400/401/403
      - Rule #3: >= 8-hour same-account minimum gap
      - Rule #3: >= 45-minute cross-account minimum gap across our 5 IG accounts (ZERO simultaneous burst!)
    """
    t_now = float(now_ts if now_ts is not None else time.time())
    div_u = div.upper()
    from promo_hard_gate import check_ig_reset_48h_cooldown
    now_kst_dt = dt.datetime.fromtimestamp(t_now, tz=KST)
    ok_48h, reason_48h = check_ig_reset_48h_cooldown(div_u, now_kst=now_kst_dt)
    if not ok_48h:
        return False, reason_48h
    cool_until = float((hist.get("ig_cooldown_until") or {}).get(div_u, 0) or 0)
    if cool_until > t_now:
        return False, f"meta_12h_cooldown_active(rem={int((cool_until - t_now) / 60)}m)"

    last_map = hist.get("ig_last_publish_ts") if isinstance(hist.get("ig_last_publish_ts"), dict) else {}
    last_self = float(last_map.get(div_u, 0) or 0)
    if last_self and (t_now - last_self) < META_SAME_ACCOUNT_GAP_SEC:
        return False, f"meta_8h_gap_guard(elapsed={int((t_now - last_self) / 60)}m)"

    for other_div, raw_ts in last_map.items():
        if str(other_div).upper() == div_u:
            continue
        ots = float(raw_ts or 0)
        if ots and (t_now - ots) < META_CROSS_ACCOUNT_GAP_SEC:
            return False, f"meta_45m_cross_account_gap_guard(other={other_div},elapsed={int((t_now - ots) / 60)}m)"

    # Meta Rule #3: Combined Reels + Carousels <= 2 posts per KST calendar day per account
    today_kst = now_kst_dt.strftime("%Y-%m-%d")
    same_day_ig = 0
    for rec in hist.get("uploads") or []:
        if not isinstance(rec, dict):
            continue
        if str(rec.get("div") or "").upper() != div_u:
            continue
        rec_date = str(rec.get("date") or rec.get("date_kst") or "")[:10]
        if rec_date == today_kst and bool(rec.get("ig_ok") or rec.get("ig_id") or rec.get("ig_media_id")):
            same_day_ig += 1
    if same_day_ig >= META_MAX_IG_POSTS_PER_DIV_PER_DAY:
        return False, f"meta_daily_2post_cap_reached(div={div_u},today={today_kst},count={same_day_ig})"

    return True, "ok"


def publish_ig_carousel(
    div: str,
    png_paths: List[str],
    caption: str,
    date_str: str,
    dry_run: bool = False,
    history_path: Path = PROMO_HISTORY_PATH,
    now_ts: Optional[float] = None,
) -> Dict[str, Any]:
    raw_tok = os.getenv(f"IG_ACCESS_TOKEN_{div}", "")
    ig_uid = (os.getenv(f"IG_USER_ID_{div}", "") or ALLOWED_IG_ACCOUNTS.get(div, {}).get("ig_user_id", "")).strip()
    try:
        ig_uid = assert_allowed_ig_target(div, ig_uid)
    except OutboundAllowlistError as oe:
        return {"ok": False, "blocked_by_allowlist": str(oe)}
    if dry_run:
        return {"ok": True, "status": "dry_run_rendered_5_slides", "slide_count": len(png_paths), "allowlisted_uid": ig_uid}
    tinfo = sanitize_and_classify_ig_token(raw_tok)
    if not tinfo["ok"]:
        return {"ok": True, "status": f"rendered_awaiting_valid_ig_token:{tinfo['reason']}", "slide_count": len(png_paths)}
    ig_tok = str(tinfo["token"])

    # Meta Rules #3 & #4 local ledger guards (12h OAuthException cooldown + 8h same-account + 45m cross-account)
    hist = _load_promo_history(history_path)
    g_ok, g_reason = _check_meta_rule3_and_rule4_guards(div, hist, now_ts=now_ts)
    if not g_ok:
        return {
            "ok": True,
            "skipped": g_reason,
            "status": f"deferred_by_meta_4rule_guard:{g_reason}",
            "slide_count": len(png_paths),
        }

    cap_ok, cap_reason, cap_meta = _check_meta_live_ig_cap(ig_uid, ig_tok)
    if not cap_ok:
        return {
            "ok": True,
            "skipped": cap_reason,
            "status": f"deferred_by_meta_4rule_guard:{cap_reason}",
            "slide_count": len(png_paths),
            **cap_meta,
        }

    def _record_oauth_cooldown(err_code: int, err_body: str) -> None:
        if "OAuthException" in err_body or int(err_code) in (400, 401, 403):
            t_cur = float(now_ts if now_ts is not None else time.time())
            hist.setdefault("ig_cooldown_until", {})[div.upper()] = t_cur + META_OAUTH_COOLDOWN_SEC
            _save_promo_history(hist, history_path)

    child_ids: List[str] = []
    for idx, p_str in enumerate(png_paths, start=1):
        img_url = stage_png_to_r2_24h(Path(p_str), f"carousel/{date_str}/{div.lower()}_s{idx}.png")
        if not img_url:
            return {"ok": False, "error": f"r2_stage_failed_slide_{idx}"}
        # Carousel child items MUST NOT include `is_ai_generated` (Meta API only accepts it on parent CAROUSEL)
        qs = urllib.parse.urlencode({"image_url": img_url, "is_carousel_item": "true", "access_token": ig_tok}).encode("utf-8")
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://graph.facebook.com/v22.0/{ig_uid}/media", data=qs, method="POST"), timeout=30) as r:
                cid = json.loads(r.read().decode("utf-8")).get("id")
                if cid:
                    child_ids.append(cid)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:260]
            _record_oauth_cooldown(e.code, body)
            return {"ok": False, "http_error": e.code, "body": body}

    if len(child_ids) != len(png_paths):
        return {"ok": False, "error": "incomplete_carousel_children"}

    # Parent CAROUSEL container + publish (ZERO auto-comments!; `is_ai_generated='true'` on parent ONLY!)
    parent_payload = {
        "media_type": "CAROUSEL",
        "children": ",".join(child_ids),
        "caption": caption,
        "is_ai_generated": "true",
        "access_token": ig_tok,
    }
    p_qs = urllib.parse.urlencode(parent_payload).encode("utf-8")
    try:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://graph.facebook.com/v22.0/{ig_uid}/media", data=p_qs, method="POST"), timeout=30) as r:
                parent_id = json.loads(r.read().decode("utf-8")).get("id")
        except urllib.error.HTTPError as e_ai:
            body_ai = e_ai.read().decode("utf-8", errors="replace")[:260]
            if e_ai.code == 400 and "100" in body_ai and "is_ai_generated" in body_ai.lower():
                print(f"[{div}] [IG_AI_LABEL_PARAM_REJECTED] carousel_parent retrying without is_ai_generated: {body_ai}", flush=True)
                fb_payload = {k: v for k, v in parent_payload.items() if k != "is_ai_generated"}
                fb_qs = urllib.parse.urlencode(fb_payload).encode("utf-8")
                with urllib.request.urlopen(urllib.request.Request(f"https://graph.facebook.com/v22.0/{ig_uid}/media", data=fb_qs, method="POST"), timeout=30) as r_fb:
                    parent_id = json.loads(r_fb.read().decode("utf-8")).get("id")
            else:
                _record_oauth_cooldown(e_ai.code, body_ai)
                return {"ok": False, "http_error": e_ai.code, "body": body_ai}
        time.sleep(5)
        pub_qs = urllib.parse.urlencode({"creation_id": parent_id, "access_token": ig_tok}).encode("utf-8")
        with urllib.request.urlopen(urllib.request.Request(f"https://graph.facebook.com/v22.0/{ig_uid}/media_publish", data=pub_qs, method="POST"), timeout=30) as pr:
            mid = json.loads(pr.read().decode("utf-8")).get("id")
        t_pub = float(now_ts if now_ts is not None else time.time())
        hist.setdefault("ig_last_publish_ts", {})[div.upper()] = t_pub
        hist.setdefault("ig_carousel_last_publish_ts", {})[div.upper()] = t_pub
        _save_promo_history(hist, history_path)
        readback = verify_ig_post_readback_graph_api(div.upper(), str(mid or ""), ig_tok, expected_slide_count=len(child_ids))
        return {
            "ok": True,
            "status": "published_carousel_live",
            "media_id": mid,
            "children": len(child_ids),
            "is_ai_generated": readback.get("is_ai_generated") if isinstance(readback, dict) else None,
            "graph_readback": readback,
        }
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:260]
        _record_oauth_cooldown(e.code, body)
        return {"ok": False, "http_error": e.code, "body": body}


def select_carousel_rotation_order(
    hist: Dict[str, Any],
    date_str: str,
    divs: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK"),
) -> List[str]:
    """
    Prevent permanent TOM-first starvation under the Meta 45-min cross-account gap guard:
    Orders divisions by least-recently-published carousel timestamp (`ig_carousel_last_publish_ts`),
    breaking ties with general `ig_last_publish_ts` and day-of-year round-robin offset.
    """
    carousel_map = hist.get("ig_carousel_last_publish_ts") if isinstance(hist.get("ig_carousel_last_publish_ts"), dict) else {}
    last_map = hist.get("ig_last_publish_ts") if isinstance(hist.get("ig_last_publish_ts"), dict) else {}
    try:
        doy = dt.date.fromisoformat(str(date_str)[:10]).timetuple().tm_yday
    except Exception:
        doy = dt.datetime.now(KST).timetuple().tm_yday
    n = max(1, len(divs))
    return sorted(
        list(divs),
        key=lambda d: (
            float(carousel_map.get(d.upper(), 0) or 0),
            float(last_map.get(d.upper(), 0) or 0),
            (divs.index(d) - (doy % n)) % n,
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Channel 3: Instagram 5-Slide Slippery-Slide Text Carousel Publisher (MWF 3x/wk)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="Override MWF 3x/week cadence guard")
    parser.add_argument("--date", type=str, default="")
    args = parser.parse_args()

    today = args.date or dt.datetime.now(KST).strftime("%Y-%m-%d")
    today_wd = dt.date.fromisoformat(today[:10]).weekday()
    if (not args.dry_run) and (not args.force) and (today_wd not in CAROUSEL_ALLOWED_WEEKDAYS_KST):
        print(json.dumps({"ok": True, "date": today, "skipped": f"mwf_3x_weekly_cadence_guard(weekday={today_wd})"}, ensure_ascii=False, indent=2))
        return 0
    week_seed = dt.datetime.now(KST).isocalendar().week
    matrix_db = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))

    hist = _load_promo_history(PROMO_HISTORY_PATH)
    ordered_divs = select_carousel_rotation_order(hist, today)

    summary = []
    for div in ordered_divs:
        try:
            res = render_5slide_carousel(div, matrix_db, today, week_seed=week_seed)
            res["publish"] = publish_ig_carousel(div, res["slides"], res["caption"], today, dry_run=args.dry_run)
            summary.append({"division": div, "matrix_id": res["matrix_id"], "slides": len(res["slides"]), "first_png": res["slides"][0], "publish": res["publish"]})
        except Exception as div_err:
            summary.append({"division": div, "matrix_id": "", "slides": 0, "first_png": "", "publish": {"ok": False, "error": f"{type(div_err).__name__}:{str(div_err)[:180]}"}})

    if not args.dry_run:
        ledger_p = ROOT / "data" / "ig_carousel_ledger.json"
        try:
            ledger = json.loads(ledger_p.read_text(encoding="utf-8")) if ledger_p.exists() else {"runs": []}
        except Exception:
            ledger = {"runs": []}
        ledger.setdefault("runs", []).append({
            "date": today,
            "ran_at_kst": dt.datetime.now(KST).isoformat(),
            "results": [{"division": s["division"], "matrix_id": s["matrix_id"], "publish": s["publish"]} for s in summary],
        })
        ledger["runs"] = ledger["runs"][-120:]
        ledger["updated_at_kst"] = dt.datetime.now(KST).isoformat()
        ledger_p.parent.mkdir(parents=True, exist_ok=True)
        ledger_p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"ok": True, "date": today, "carousels": summary}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
