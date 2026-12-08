#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/pinterest_visual_anchor_pins.py
================================================================================
Dream Company — Module 3: Pinterest 2:3 Visual Anchor Pin Generator (1000x1500)
& Anti-Spam Staggered Schedule (3x/week x 2 pins = 6 pins/wk/account)

Scope & Hard Locks:
  - Global 3 Divisions ONLY: `TOM` (1사업부), `KFG` (2사업부), `GBA` (3사업부).
  - Korean Divisions `HERO` (4사업부) & `KFK` (5사업부) are CODE-LEVEL HARD BLOCKED!
  - Zero Website Repo Commits/Pushes during freeze: writes PNGs & schedule manifest
    strictly inside `D:\드림컴퍼니\data\pinterest_renders\anchors_20261208\`!
  - Canvas: 1000x1500 px, margins L/R 70, T/B 60 (active width = 860px),
    min text >= 26px, headline 96-120px (2 lines, 3-7 words), 35-55% visual anchor:
      * TOM (#F7F3EA cream / #14231C ink / #C9A227 gold):
          E1 Single Donut (55/35/10, diam 520, 44px bold %)
          E2 3-Model Comparison Donuts (diam 260 x 3, gap 40)
          L1 3-Bucket Visual Graphic (width 260 x 3, gap 40 = 860px)
          Title <= 60 chars, must include Strategy / Income / Withdrawal
      * KFG (#F8FAFC off-white / #142B3B deep navy):
          C1 US CDC 2000 5th/50th/95th Growth Curve Plot (860px wide, right axis ft/in)
          C2 Age-by-Age Height & Weight 3-Column Table (row height 96px, 34px)
          Title must include 'by Age' and 'Chart' or 'Calculator'
      * GBA (#F7F3EA cream / #14231C ink / #C9A227 gold, Zero-Hangul Japanese):
          G1 新NISA 24ヶ月クッション Donut (40/35/25, diam 520)
          G2 3モデル回復期間ドーナツ比較 (56ヶ月 / 89ヶ月 / 19ヶ月)
  - Schedule Cadence: Mon / Wed / Fri (`(0, 2, 4)`), max `2` pins per account per day
    (eliminates 10-pin batch spam throttling!).
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from caption_check import (  # noqa: E402
    DIRECTIVE70_PRICE_PREEXPOSURE_RE,
    FORBIDDEN_SANCTUARY_RE,
    HANGUL_RE,
    load_cross_platform_font,
    wrap_text_atomic_tokens,
)

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
ANCHOR_OUT_DIR = ROOT / "data" / "pinterest_renders" / "anchors_20261208"
SCHEDULE_MANIFEST_PATH = ROOT / "data" / "pinterest_3x2_schedule_manifest.json"

PIN_W, PIN_H = 1000, 1500
MARGIN_LR = 70
MARGIN_TB = 60
ACTIVE_W = PIN_W - 2 * MARGIN_LR  # 860 px strictly!
MIN_TEXT_PX = 26

ALLOWED_GLOBAL_PIN_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA")
BLOCKED_KR_PIN_DIVS: Tuple[str, ...] = ("HERO", "KFK")
PIN_SCHEDULE_WEEKDAYS_KST: Tuple[int, ...] = (0, 2, 4)  # Mon / Wed / Fri = 3x/week
PINS_PER_SCHEDULED_DAY = 2  # 3x/wk x 2 pins = 6 pins/week/account

# Module 3 Exact Palettes
TOM_BG = (247, 243, 234)      # #F7F3EA Cream
TOM_INK = (20, 35, 28)        # #14231C Deep Forest Ink
TOM_GOLD = (201, 162, 39)     # #C9A227 Gold
TOM_MID = (48, 92, 74)        # Muted Pine
TOM_SLATE = (108, 122, 114)   # Warm Slate
TOM_CARD = (255, 255, 255)
TOM_LINE = (222, 215, 198)

KFG_BG = (248, 250, 252)      # #F8FAFC Off-white
KFG_NAVY = (20, 43, 59)       # #142B3B Deep Navy
KFG_TEAL = (24, 114, 128)     # Calm Pediatric Teal
KFG_GOLD = (196, 148, 42)     # Warm Gold Accent
KFG_MUTED = (82, 102, 118)
KFG_GRID = (218, 226, 234)


class PinterestAnchorBlockedError(ValueError):
    """Fail-Closed error for blocked divisions, banned terms, Hangul, or title spec violations."""


def assert_global_pin_div(div: str) -> str:
    d = str(div or "").upper().strip()
    if d in BLOCKED_KR_PIN_DIVS or d not in ALLOWED_GLOBAL_PIN_DIVS:
        raise PinterestAnchorBlockedError(
            f"[PINTEREST_GLOBAL_ONLY] Division '{d}' is excluded; allowed={ALLOWED_GLOBAL_PIN_DIVS}"
        )
    return d


def validate_pin_metadata(div: str, title: str, description: str) -> None:
    d = assert_global_pin_div(div)
    blob = f"{title}\n{description}"
    if HANGUL_RE.search(blob):
        raise PinterestAnchorBlockedError(f"[PIN_ZERO_HANGUL_BLOCKED] Hangul detected in {d}")
    if DIRECTIVE70_PRICE_PREEXPOSURE_RE.search(blob):
        raise PinterestAnchorBlockedError(f"[PIN_PRICE_PREEXPOSURE_BLOCKED] Paid price detected in {d}")
    if FORBIDDEN_SANCTUARY_RE.search(blob) or "最適" in blob or "bucket list" in title.lower():
        raise PinterestAnchorBlockedError(f"[PIN_FORBIDDEN_TERM_BLOCKED] Forbidden word detected in {d}")
    if d == "TOM":
        if len(title) > 60:
            raise PinterestAnchorBlockedError(f"[TOM_PIN_TITLE_GT_60] len={len(title)}: {title}")
        if not any(w in title.lower() for w in ("strategy", "income", "withdrawal")):
            raise PinterestAnchorBlockedError(f"[TOM_PIN_MISSING_FINANCE_ANCHOR_WORD] {title}")
    elif d == "KFG":
        if "by age" not in title.lower() or not any(w in title.lower() for w in ("chart", "calculator")):
            raise PinterestAnchorBlockedError(f"[KFG_PIN_MISSING_BY_AGE_OR_CHART] {title}")


def _draw_donut(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    diameter: int,
    slices: List[Tuple[float, Tuple[int, int, int], str]],
    center_top: str,
    center_sub: str,
    bg_color: Tuple[int, int, int],
    ink_color: Tuple[int, int, int],
    lang: str = "en",
    label_font_sz: int = 44,
    ring_ratio: float = 0.34,
) -> None:
    r = diameter // 2
    bbox = [cx - r, cy - r, cx + r, cy + r]
    start = -90.0
    for pct, col, _ in slices:
        sweep = 360.0 * (pct / 100.0)
        draw.pieslice(bbox, start=start, end=start + sweep, fill=col, outline=bg_color, width=5)
        start += sweep
    ir = int(r * (1.0 - ring_ratio))
    draw.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=bg_color)

    f_ct = load_cross_platform_font(lang, max(28, int(label_font_sz * 0.92)), bold=True)
    f_cs = load_cross_platform_font(lang, max(26, int(label_font_sz * 0.62)), bold=False)
    tw1 = draw.textlength(center_top, font=f_ct)
    tw2 = draw.textlength(center_sub, font=f_cs)
    draw.text((cx - tw1 / 2, cy - int(label_font_sz * 0.85)), center_top, font=f_ct, fill=ink_color)
    draw.text((cx - tw2 / 2, cy + 8), center_sub, font=f_cs, fill=TOM_SLATE)


def _draw_header_and_footer(
    draw: ImageDraw.ImageDraw,
    bg_is_kfg: bool,
    eyebrow: str,
    headline: str,
    footer_left: str,
    footer_right: str,
    lang: str = "en",
) -> int:
    ink = KFG_NAVY if bg_is_kfg else TOM_INK
    accent = KFG_TEAL if bg_is_kfg else TOM_GOLD
    line_col = KFG_GRID if bg_is_kfg else TOM_LINE

    draw.rectangle([0, 0, PIN_W, 16], fill=accent)
    f_eye = load_cross_platform_font(lang, 28, bold=True)
    draw.text((MARGIN_LR, MARGIN_TB), eyebrow, font=f_eye, fill=accent)

    # Module 3: Headline 96~120px, strictly 2 lines inside 860px active width
    hl_start = 104 if lang == "en" else 88
    f_hl = load_cross_platform_font(lang, hl_start, bold=True, serif=(lang == "en"))
    lines, f_hl = wrap_text_atomic_tokens(
        draw, headline, f_hl, max_w=ACTIVE_W, max_lines=2, lang=lang,
        min_font_size=56, start_font_size=hl_start, bold=True, serif=(lang == "en"),
    )
    y = MARGIN_TB + 54
    step = int(getattr(f_hl, "size", 88) * 1.15)
    for ln in lines:
        draw.text((MARGIN_LR, y), ln, font=f_hl, fill=ink)
        y += step

    y += 18
    draw.line([(MARGIN_LR, y), (PIN_W - MARGIN_LR, y)], fill=line_col, width=3)

    # Footer bar strictly >= 26px inside bottom margin 60
    f_foot = load_cross_platform_font(lang, 28, bold=True)
    fy = PIN_H - MARGIN_TB - 42
    draw.line([(MARGIN_LR, fy - 20), (PIN_W - MARGIN_LR, fy - 20)], fill=line_col, width=2)
    draw.text((MARGIN_LR, fy), footer_left, font=f_foot, fill=ink)
    rw = draw.textlength(footer_right, font=f_foot)
    draw.text((PIN_W - MARGIN_LR - rw, fy), footer_right, font=f_foot, fill=accent)
    return y + 32


def render_tom_e1_donut(out_path: Path) -> Dict[str, Any]:
    """TOM E1: Single Donut (55/35/10, diameter 520, 44px bold %)."""
    title = "Retirement Income Strategy Chart: 55/35/10 Mix"
    desc = (
        "Retirees aged 55 to 70 can compare a 55/35/10 growth, healthcare, and SGOV cash withdrawal chart "
        "backed by 2000-2025 ETF data (-27.8% vs -50.9% max drawdown). "
        "Run the free 60-second stress-test and preview the 2-page crisis summary PDF at truthofmarket.com/go/pin. "
        "| Topics: retirement income strategy · 24 month SGOV buffer · 2000-2025 ETF drawdown chart"
    )
    validate_pin_metadata("TOM", title, desc)
    img = Image.new("RGB", (PIN_W, PIN_H), TOM_BG)
    draw = ImageDraw.Draw(img)
    y0 = _draw_header_and_footer(
        draw, False, "TRUTH OF MARKET  ·  2000–2025 ETF STUDY",
        "55 / 35 / 10\nIncome Strategy",
        "truthofmarket.com/go/pin", "FREE 60s CHECK", "en",
    )
    # 520px visual anchor donut (~35% height, centered cleanly)
    cx, cy = PIN_W // 2, y0 + 290
    slices = [
        (55.0, TOM_INK, "55%  XLV Healthcare Stability"),
        (35.0, TOM_GOLD, "35%  SMH Semiconductor Growth"),
        (10.0, TOM_MID, "10%  SGOV Short Treasury Buffer (3.32%)"),
    ]
    _draw_donut(draw, cx, cy, 520, slices, "17 Mo", "Recovery", TOM_BG, TOM_INK, "en", label_font_sz=44)

    # Large 44px bold % legend rows inside 860px active width
    f_pct = load_cross_platform_font("en", 44, bold=True)
    f_lbl = load_cross_platform_font("en", 30, bold=False)
    ly = cy + 310
    for pct, col, text in slices:
        draw.rounded_rectangle([MARGIN_LR, ly, PIN_W - MARGIN_LR, ly + 84], radius=10, fill=TOM_CARD, outline=TOM_LINE, width=2)
        draw.rectangle([MARGIN_LR, ly, MARGIN_LR + 18, ly + 84], fill=col)
        p_txt = f"{int(pct)}%"
        draw.text((MARGIN_LR + 38, ly + 16), p_txt, font=f_pct, fill=col)
        draw.text((MARGIN_LR + 170, ly + 24), text.split("  ", 1)[1], font=f_lbl, fill=TOM_INK)
        ly += 102

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return {"division": "TOM", "template": "E1_SINGLE_DONUT", "title": title, "description": desc, "link": "https://truthofmarket.com/go/pin", "png_path": str(out_path), "dimensions": f"{PIN_W}x{PIN_H}"}


def render_tom_e2_3donuts(out_path: Path) -> Dict[str, Any]:
    """TOM E2: 3-Model Comparison Donuts (diam 260 x 3, gap 40 = 860px)."""
    title = "Retirement Withdrawal Chart: 3 Portfolio Models"
    desc = (
        "Near-retirees can compare 3 portfolio withdrawal models side by side using 2000-2025 historical ETF recovery data "
        "(17 months balanced buffer vs 56 months 60/40 vs 89 months unbuffered tech). "
        "Test your own mix free in 60 seconds with zero login at truthofmarket.com/go/pin. "
        "| Topics: retirement withdrawal chart · sequence of returns risk · SMH XLV SGOV"
    )
    validate_pin_metadata("TOM", title, desc)
    img = Image.new("RGB", (PIN_W, PIN_H), TOM_BG)
    draw = ImageDraw.Draw(img)
    y0 = _draw_header_and_footer(
        draw, False, "TRUTH OF MARKET  ·  RECOVERY COMPARISON",
        "3 Withdrawal\nStrategy Models",
        "truthofmarket.com/go/pin", "2000–2025 DATA", "en",
    )
    models = [
        ("All-Tech", "89 Mo", "-50.9% DD", [(100.0, (148, 54, 42), "Tech")]),
        ("60/40 Mix", "56 Mo", "-35.4% DD", [(60.0, TOM_SLATE, "Eq"), (40.0, TOM_LINE, "Bd")]),
        ("SMH×XLV+SGOV", "17 Mo", "-27.8% DD", [(45.0, TOM_INK, "XLV"), (35.0, TOM_GOLD, "SMH"), (20.0, TOM_MID, "SGOV")]),
    ]
    diam = 260
    gap = 40  # 260*3 + 40*2 = 860px exact!
    cy = y0 + 210
    f_name = load_cross_platform_font("en", 30, bold=True)
    f_stat = load_cross_platform_font("en", 34, bold=True)
    for idx, (m_name, rec_mo, dd, sls) in enumerate(models):
        cx = MARGIN_LR + idx * (diam + gap) + diam // 2
        _draw_donut(draw, cx, cy, diam, sls, rec_mo, "Recov.", TOM_BG, TOM_INK, "en", label_font_sz=34, ring_ratio=0.30)
        nw = draw.textlength(m_name, font=f_name)
        draw.text((cx - nw / 2, cy + diam // 2 + 24), m_name, font=f_name, fill=TOM_INK)
        dw = draw.textlength(dd, font=f_stat)
        draw.text((cx - dw / 2, cy + diam // 2 + 68), dd, font=f_stat, fill=TOM_GOLD if idx == 2 else TOM_SLATE)

    # Bottom takeaway comparison strip
    by = cy + diam // 2 + 160
    draw.rounded_rectangle([MARGIN_LR, by, PIN_W - MARGIN_LR, by + 260], radius=12, fill=TOM_INK)
    f_big = load_cross_platform_font("en", 56, bold=True, serif=True)
    f_sub = load_cross_platform_font("en", 30, bold=False)
    draw.text((MARGIN_LR + 44, by + 40), "56 Mo -> 17 Mo Recovery", font=f_big, fill=TOM_GOLD)
    draw.text((MARGIN_LR + 44, by + 130), "24-Month SGOV Cash Sleeve (3.32% as of Dec 2026)", font=f_sub, fill=(255, 255, 255))
    draw.text((MARGIN_LR + 44, by + 184), "Educational ETF statistics only · Non-advisory", font=f_sub, fill=(210, 218, 214))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return {"division": "TOM", "template": "E2_THREE_DONUTS", "title": title, "description": desc, "link": "https://truthofmarket.com/go/pin", "png_path": str(out_path), "dimensions": f"{PIN_W}x{PIN_H}"}


def render_tom_l1_3bucket(out_path: Path) -> Dict[str, Any]:
    """TOM L1: 3-Bucket Retirement Income Graphic (width 260 x 3, gap 40 = 860px)."""
    title = "3-Bucket Retirement Income Strategy Printable"
    desc = (
        "Build a calm 3-bucket retirement income strategy printable separating 24 months of SGOV Treasury cash (3.32%), "
        "healthcare ballast (XLV), and semiconductor growth (SMH). "
        "Stress-test your own numbers free in 60 seconds at truthofmarket.com/go/pin. "
        "| Topics: retirement income strategy · 3 bucket withdrawal plan · SGOV cash cushion"
    )
    validate_pin_metadata("TOM", title, desc)
    img = Image.new("RGB", (PIN_W, PIN_H), TOM_BG)
    draw = ImageDraw.Draw(img)
    y0 = _draw_header_and_footer(
        draw, False, "TRUTH OF MARKET  ·  3-BUCKET PRINTABLE",
        "3-Bucket Income\nStrategy Map",
        "truthofmarket.com/go/pin", "NO LOGIN FREE", "en",
    )
    col_w = 260
    gap = 40  # 260*3 + 40*2 = 860px exact!
    buckets = [
        ("BUCKET 1", "24 Mo", "SGOV Cash", "3.32% yield\nZero forced\ncrash sales", TOM_MID),
        ("BUCKET 2", "35-55%", "XLV Core", "Healthcare\nballast in\n-25% years", TOM_INK),
        ("BUCKET 3", "35-45%", "SMH Growth", "Long-term\ncompounding\nrefill engine", TOM_GOLD),
    ]
    f_btag = load_cross_platform_font("en", 26, bold=True)
    f_bnum = load_cross_platform_font("en", 54, bold=True)
    f_bttl = load_cross_platform_font("en", 34, bold=True)
    f_btxt = load_cross_platform_font("en", 28, bold=False)

    top_y = y0 + 28
    box_h = 680
    for idx, (btag, bnum, bttl, btxt, col) in enumerate(buckets):
        x0 = MARGIN_LR + idx * (col_w + gap)
        x1 = x0 + col_w
        draw.rounded_rectangle([x0, top_y, x1, top_y + box_h], radius=14, fill=TOM_CARD, outline=col, width=4)
        draw.rounded_rectangle([x0, top_y, x1, top_y + 120], radius=14, fill=col)
        fg_hdr = TOM_INK if col == TOM_GOLD else (255, 255, 255)
        draw.text((x0 + 24, top_y + 18), btag, font=f_btag, fill=fg_hdr)
        draw.text((x0 + 24, top_y + 54), bnum, font=f_bnum, fill=fg_hdr)
        draw.text((x0 + 24, top_y + 158), bttl, font=f_bttl, fill=TOM_INK)
        draw.line([(x0 + 24, top_y + 214), (x1 - 24, top_y + 214)], fill=TOM_LINE, width=2)
        ty = top_y + 248
        for ln in btxt.splitlines():
            draw.text((x0 + 24, ty), ln, font=f_btxt, fill=TOM_SLATE)
            ty += 46

    f_note = load_cross_platform_font("en", 28, bold=True)
    draw.text((MARGIN_LR, top_y + box_h + 44), "2000–2025 Historical Max DD: -27.8% Balanced vs -50.9% All-Tech", font=f_note, fill=TOM_INK)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return {"division": "TOM", "template": "L1_THREE_BUCKETS", "title": title, "description": desc, "link": "https://truthofmarket.com/go/pin", "png_path": str(out_path), "dimensions": f"{PIN_W}x{PIN_H}"}


def render_kfg_c1_cdc_curve(out_path: Path) -> Dict[str, Any]:
    """KFG C1: Official US CDC 2000 5th/50th/95th Growth Curve Plot (right axis ft/in)."""
    title = "Boys Height Percentile Chart by Age (2 to 20 Years)"
    desc = (
        "Parents can check official US CDC 2000 5th, 50th, and 95th percentile height curves by age in feet and inches "
        "(pre-puberty pace 2.0 to 2.6 in/yr) before booking a $300 bone-age X-ray. "
        "Plot your child's exact percentile free in 30 seconds with zero email wall at kisfitglobal.com/go/pin. "
        "| Topics: boys height percentile chart by age · US CDC growth curve ft in · child height calculator"
    )
    validate_pin_metadata("KFG", title, desc)
    img = Image.new("RGB", (PIN_W, PIN_H), KFG_BG)
    draw = ImageDraw.Draw(img)
    y0 = _draw_header_and_footer(
        draw, True, "KISFIT STUDIO  ·  US CDC 2000 CURVES",
        "Boys Height Chart\nby Age (2–20 Yr)",
        "kisfitglobal.com/go/pin", "30s FREE FT/IN", "en",
    )
    # Plot box inside 860px active width (~720px tall = 48% canvas height visual anchor!)
    px0, py0 = MARGIN_LR + 68, y0 + 40
    px1, py1 = PIN_W - MARGIN_LR - 96, y0 + 760
    pw, ph = px1 - px0, py1 - py0
    draw.rounded_rectangle([MARGIN_LR, y0 + 12, PIN_W - MARGIN_LR, py1 + 110], radius=14, fill=(255, 255, 255), outline=KFG_GRID, width=3)

    # Real US CDC 2000 Boys Stature-for-Age reference points (cm) at ages 2..20
    ages = [2, 4, 6, 8, 10, 12, 14, 16, 18, 20]
    p05 = [81.6, 95.8, 107.6, 118.4, 128.0, 137.4, 149.4, 161.2, 165.4, 166.1]
    p50 = [86.8, 102.3, 115.5, 127.8, 138.4, 149.1, 163.8, 173.4, 176.1, 176.8]
    p95 = [92.6, 109.1, 123.5, 137.2, 149.2, 161.5, 177.2, 185.6, 187.8, 188.4]
    cm_min, cm_max = 75.0, 195.0

    def _xy(age: float, cm: float) -> Tuple[int, int]:
        nx = (age - 2.0) / 18.0
        ny = (cm - cm_min) / (cm_max - cm_min)
        return int(px0 + nx * pw), int(py1 - ny * ph)

    f_ax = load_cross_platform_font("en", 26, bold=True)
    # Horizontal gridlines with left cm & right ft/in axis labels!
    for cm_tick, ftin_lbl in [(91.4, "3'0\""), (121.9, "4'0\""), (152.4, "5'0\""), (182.9, "6'0\"")]:
        _, gy = _xy(2, cm_tick)
        draw.line([(px0, gy), (px1, gy)], fill=KFG_GRID, width=2)
        draw.text((MARGIN_LR + 12, gy - 14), f"{int(round(cm_tick))}", font=f_ax, fill=KFG_MUTED)
        draw.text((px1 + 12, gy - 14), ftin_lbl, font=f_ax, fill=KFG_NAVY)

    # Vertical age gridlines
    for a in (2, 6, 10, 14, 18):
        gx, _ = _xy(a, cm_min)
        draw.line([(gx, py0), (gx, py1)], fill=KFG_GRID, width=2)
        draw.text((gx - 14, py1 + 14), f"{a}y", font=f_ax, fill=KFG_NAVY)

    # Plot 95th, 50th, 5th curves cleanly
    for vals, col, width, tag in [
        (p95, KFG_GOLD, 6, "95th"),
        (p50, KFG_NAVY, 8, "50th"),
        (p05, KFG_TEAL, 6, "5th"),
    ]:
        pts = [_xy(a, v) for a, v in zip(ages, vals)]
        draw.line(pts, fill=col, width=width, joint="curve")
        lx, ly = pts[-1]
        draw.text((lx - 58, ly - 32), tag, font=f_ax, fill=col)

    f_cap = load_cross_platform_font("en", 28, bold=True)
    draw.text((MARGIN_LR + 24, py1 + 56), "Axes: Left cm | Right ft/in · Pre-puberty pace: 2.0–2.6 in/yr", font=f_cap, fill=KFG_TEAL)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return {"division": "KFG", "template": "C1_CDC_GROWTH_CURVE", "title": title, "description": desc, "link": "https://kisfitglobal.com/go/pin", "png_path": str(out_path), "dimensions": f"{PIN_W}x{PIN_H}"}


def render_kfg_c2_age_table(out_path: Path) -> Dict[str, Any]:
    """KFG C2: Age-by-Age Height & Weight 3-Column Table (row height 96px, 34px bold)."""
    title = "Child Height & Weight Chart by Age (US CDC Calculator)"
    desc = (
        "Check median US CDC 2000 height and weight benchmarks by age (ages 6 to 14 in ft/in and lb) "
        "to prepare 3 smart questions for your next well-child checkup. "
        "Zero supplement ads · Free 30-second US CDC calculator at kisfitglobal.com/go/pin. "
        "| Topics: child height chart by age · US CDC percentile calculator · pediatric growth table"
    )
    validate_pin_metadata("KFG", title, desc)
    img = Image.new("RGB", (PIN_W, PIN_H), KFG_BG)
    draw = ImageDraw.Draw(img)
    y0 = _draw_header_and_footer(
        draw, True, "KISFIT STUDIO  ·  US CDC 2000 TABLE",
        "Height & Weight\nChart by Age",
        "kisfitglobal.com/go/pin", "AD-FREE PARENT TOOL", "en",
    )
    rows = [
        ("Age 6", "3' 9.5\" (116 cm)", "45.5 lb"),
        ("Age 8", "4' 2.3\" (128 cm)", "56.5 lb"),
        ("Age 10", "4' 6.5\" (138 cm)", "70.5 lb"),
        ("Age 12", "4' 10.7\" (149 cm)", "89.5 lb"),
        ("Age 14", "5' 4.5\" (164 cm)", "112.0 lb"),
    ]
    col_xs = [MARGIN_LR, MARGIN_LR + 210, MARGIN_LR + 610, PIN_W - MARGIN_LR]
    f_hdr = load_cross_platform_font("en", 32, bold=True)
    f_row = load_cross_platform_font("en", 34, bold=True)
    row_h = 96

    ty = y0 + 40
    draw.rounded_rectangle([col_xs[0], ty, col_xs[3], ty + row_h], radius=10, fill=KFG_NAVY)
    for cx, htxt in zip(col_xs[:3], ["Age", "50th Height (Boys)", "50th Wt"]):
        draw.text((cx + 22, ty + 28), htxt, font=f_hdr, fill=(255, 255, 255))
    ty += row_h + 10

    for idx, (ag, ht, wt) in enumerate(rows):
        bg = (255, 255, 255) if idx % 2 == 0 else (238, 244, 248)
        draw.rounded_rectangle([col_xs[0], ty, col_xs[3], ty + row_h], radius=8, fill=bg, outline=KFG_GRID, width=2)
        draw.text((col_xs[0] + 22, ty + 28), ag, font=f_row, fill=KFG_TEAL)
        draw.text((col_xs[1] + 22, ty + 28), ht, font=f_row, fill=KFG_NAVY)
        draw.text((col_xs[2] + 22, ty + 28), wt, font=f_row, fill=KFG_NAVY)
        ty += row_h + 12

    f_note = load_cross_platform_font("en", 28, bold=True)
    draw.text((MARGIN_LR, ty + 32), "Source: US CDC 2000 50th Percentile · Educational reference only", font=f_note, fill=KFG_MUTED)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return {"division": "KFG", "template": "C2_AGE_TABLE_3COL", "title": title, "description": desc, "link": "https://kisfitglobal.com/go/pin", "png_path": str(out_path), "dimensions": f"{PIN_W}x{PIN_H}"}


def render_gba_g1_donut(out_path: Path) -> Dict[str, Any]:
    """GBA G1: 新NISA 24ヶ月安全クッション Donut Chart (Japanese Zero-Hangul)."""
    title = "新NISA 50代・60代の暴落クッション配分早見図（25年統計）"
    desc = (
        "50代・60代の新NISA取り崩し期に向けた、SMH・XLV・個人向け国債（生活費24ヶ月分）の25年統計早見図です。"
        "過去25年の最大下落幅は-27.8%（回復19ヶ月）対-50.9%（回復89ヶ月）。"
        "登録不要・30秒無料チェックと2p見本PDFは getbreakai.com/go/pin から確認できます（教育目的・投資助言ではありません）。"
    )
    validate_pin_metadata("GBA", title, desc)
    img = Image.new("RGB", (PIN_W, PIN_H), TOM_BG)
    draw = ImageDraw.Draw(img)
    y0 = _draw_header_and_footer(
        draw, False, "新NISA・老後資産の統計研究室  ·  2000–2025",
        "新NISA 24ヶ月\n防衛クッション図",
        "getbreakai.com/go/pin", "30秒無料統計", "ja",
    )
    cx, cy = PIN_W // 2, y0 + 290
    slices = [
        (40.0, TOM_GOLD, "40%  SMH 成長枠（米国半導体）"),
        (35.0, TOM_INK, "35%  XLV 防衛枠（米国ヘルスケア）"),
        (25.0, TOM_MID, "25%  円キャッシュ・個人向け国債（24ヶ月分）"),
    ]
    _draw_donut(draw, cx, cy, 520, slices, "19ヶ月", "回復目安", TOM_BG, TOM_INK, "ja", label_font_sz=42)

    f_pct = load_cross_platform_font("ja", 42, bold=True)
    f_lbl = load_cross_platform_font("ja", 28, bold=False)
    ly = cy + 310
    for pct, col, text in slices:
        draw.rounded_rectangle([MARGIN_LR, ly, PIN_W - MARGIN_LR, ly + 86], radius=10, fill=TOM_CARD, outline=TOM_LINE, width=2)
        draw.rectangle([MARGIN_LR, ly, MARGIN_LR + 18, ly + 86], fill=col)
        draw.text((MARGIN_LR + 34, ly + 18), f"{int(pct)}%", font=f_pct, fill=col)
        draw.text((MARGIN_LR + 162, ly + 26), text.split("  ", 1)[1], font=f_lbl, fill=TOM_INK)
        ly += 104

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return {"division": "GBA", "template": "G1_NISA_DONUT", "title": title, "description": desc, "link": "https://getbreakai.com/go/pin", "png_path": str(out_path), "dimensions": f"{PIN_W}x{PIN_H}"}


def build_3x2_weekly_schedule(start_date: str = "2026-12-09") -> Dict[str, Any]:
    """Builds the anti-spam staggered schedule: 3x/week (Mon/Wed/Fri) x 2 pins/account (TOM/KFG/GBA ONLY)."""
    d0 = dt.date.fromisoformat(start_date)
    slots: List[Dict[str, Any]] = []
    for offset in range(14):
        cur = d0 + dt.timedelta(days=offset)
        if cur.weekday() not in PIN_SCHEDULE_WEEKDAYS_KST:
            continue
        slots.append({
            "date_kst": cur.isoformat(),
            "weekday": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][cur.weekday()],
            "pins_per_div": PINS_PER_SCHEDULED_DAY,
            "stagger_times_kst": {"TOM": ["07:15", "19:15"], "KFG": ["08:05", "20:05"], "GBA": ["08:55", "20:55"]},
            "allowed_divisions": list(ALLOWED_GLOBAL_PIN_DIVS),
            "blocked_divisions": list(BLOCKED_KR_PIN_DIVS),
        })
    return {
        "schema_version": "module3-pinterest-3x2-v1",
        "cadence": "3x/week (Mon/Wed/Fri) x 2 pins/day/account = 6 pins/wk/account",
        "batch_burst_10pins_abolished": True,
        "web_repo_freeze_respected": "2026-12-08..2026-12-12 (local staging only, zero web repo git push)",
        "schedule_window": slots[:6],
    }


def generate_all_visual_anchor_pins(out_dir: Path = ANCHOR_OUT_DIR) -> Dict[str, Any]:
    pins = [
        render_tom_e1_donut(out_dir / "TOM_E1_donut_1000x1500.png"),
        render_tom_e2_3donuts(out_dir / "TOM_E2_3donuts_1000x1500.png"),
        render_tom_l1_3bucket(out_dir / "TOM_L1_3bucket_1000x1500.png"),
        render_kfg_c1_cdc_curve(out_dir / "KFG_C1_us_cdc_curve_1000x1500.png"),
        render_kfg_c2_age_table(out_dir / "KFG_C2_age_table_1000x1500.png"),
        render_gba_g1_donut(out_dir / "GBA_G1_nisa_donut_1000x1500.png"),
    ]
    schedule = build_3x2_weekly_schedule()
    SCHEDULE_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEDULE_MANIFEST_PATH.write_text(
        json.dumps({"generated_at_kst": dt.datetime.now(KST).isoformat(), "pins": pins, "schedule": schedule}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"ok": True, "pin_count": len(pins), "out_dir": str(out_dir), "manifest": str(SCHEDULE_MANIFEST_PATH), "pins": pins, "schedule": schedule}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Module 3 Pinterest 1000x1500 Visual Anchor Pin Generator (TOM/KFG/GBA ONLY)")
    parser.add_argument("--out-dir", type=str, default=str(ANCHOR_OUT_DIR))
    args = parser.parse_args()
    res = generate_all_visual_anchor_pins(Path(args.out_dir))
    print(json.dumps(res, ensure_ascii=False, indent=2))
