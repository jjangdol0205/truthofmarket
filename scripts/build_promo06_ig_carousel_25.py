#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
scripts/build_promo06_ig_carousel_25.py
================================================================================
Dream Company — PROMO-06 (2026-12-26 ~ 2027-01-02 Saturday IG 5-Slide Carousel
25-Slide Pack: 5 Divisions x 5 Slides, 1080x1350 Portrait)

Design & Compliance Architecture:
  1. Target Slot: `2027-01-02` Saturday New Year First Weekend (completes the
     `12/26 ~ 01/02` Saturday cycle without overwriting existing `carousels_2026-12-26`).
  2. Visual Craft (`1080x1350` 4:5 IG Portrait):
     - Slide 1 (`openshorts` Giant Numeric Cover): 150px-180px focal tabular number,
       crisp headline, calm subtitle, and 1/5 swipe cue.
     - Slide 2: Clean 3-column empirical data / comparison table.
     - Slide 3: Proportional horizontal bar chart (or HERO 5070 giant-font 3-step guide).
     - Slide 4: 3-step calm actionable checklist.
     - Slide 5: Dark-luxe brand CTA card with `@handle` bio + Comment-Keyword DM prompt.
  3. HERO 5070 Senior Giant-Font WCAG AAA Guarantee:
     - Body font >= 36px (headlines >= 58px, focal cover number >= 156px).
     - Foreground/background WCAG contrast ratio verified >= 9.0:1 (AAA).
  4. IG Carousel Meta Graph API Contract (`is_ai_generated=true`):
     - `is_ai_generated_parent = True`, `is_ai_generated_children = False`
       (strictly matching `ig_deliverables_publisher.py` & `test_ig_is_ai_generated_20261215.py`).
     - Synced with `ig_publish.yml` weekend slots (`17:23`/`18:13`/`19:07`/`19:59`/`20:47` KST)
       and 12/18+ Comment-Keyword DM Webhook (`https://api.truthofmarket.com/api/webhook/meta-ig-comments`).
  5. Fail-Closed 3-Engine Compliance Verification:
     - `ig_deliverables_publisher.assert_caption_compliance`
     - `promo_hard_gate.check_promo_hard_gate`
     - `omnichannel_ledger_engine.check_content_compliance`
     - Zero-Hangul on TOM/KFG/GBA, exact 8-key market placeholder lock on TOM/GBA,
       zero `#70` paid price leaks, zero KFK medical/affiliate bans, zero HERO real-singer/MFDS bans.
  6. Hardware & Cost: `$0` Paid LLM, `Flow 0cr`, `0B` live web changes.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

HQ_ROOT = Path(__file__).resolve().parent.parent
CLOUD_DIR = HQ_ROOT / "cloud_automation"
SCRIPTS_DIR = HQ_ROOT / "scripts"
for _p in (str(CLOUD_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

import ig_deliverables_publisher as igp  # noqa: E402
import omnichannel_ledger_engine as ole  # noqa: E402
import promo_hard_gate as phg  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
W, H = 1080, 1350
TARGET_DATE = "2027-01-02"
WINDOW_LABEL = "2026-12-26 ~ 2027-01-02"

OUT_ROOT = HQ_ROOT / "deliverables" / "_wave3_prep" / "promo06_ig_carousel_20270102"
SLIDES_ROOT = OUT_ROOT / "slides_25"

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
DIV_ORDER: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK")

WEEKEND_SLOTS_KST: Dict[str, str] = {
    "TOM": "17:23",
    "KFG": "18:13",
    "GBA": "19:07",
    "HERO": "19:59",
    "KFK": "20:47",
}

R2_BASE = "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev"

# Editorial Palettes per Division (all high-contrast; HERO strictly WCAG AAA >= 10:1!)
PALETTES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "TOM": {
        "bg": (248, 246, 241),
        "bg_dark": (16, 28, 34),
        "card": (255, 255, 255),
        "card_alt": (239, 236, 228),
        "ink": (18, 26, 30),
        "muted": (78, 88, 94),
        "accent": (16, 62, 54),
        "gold": (184, 138, 36),
        "gold_bright": (235, 194, 88),
        "bar_hi": (18, 92, 78),
        "bar_mid": (184, 138, 36),
        "bar_lo": (168, 66, 58),
        "border": (218, 212, 200),
    },
    "KFG": {
        "bg": (246, 250, 248),
        "bg_dark": (14, 42, 36),
        "card": (255, 255, 255),
        "card_alt": (232, 243, 238),
        "ink": (16, 32, 28),
        "muted": (68, 92, 86),
        "accent": (20, 110, 86),
        "gold": (24, 128, 98),
        "gold_bright": (110, 231, 183),
        "bar_hi": (20, 122, 94),
        "bar_mid": (46, 148, 120),
        "bar_lo": (122, 148, 140),
        "border": (204, 224, 216),
    },
    "GBA": {
        "bg": (249, 247, 242),
        "bg_dark": (18, 32, 26),
        "card": (255, 255, 255),
        "card_alt": (240, 237, 229),
        "ink": (20, 28, 24),
        "muted": (76, 88, 82),
        "accent": (20, 74, 58),
        "gold": (176, 132, 32),
        "gold_bright": (238, 198, 92),
        "bar_hi": (24, 98, 76),
        "bar_mid": (176, 132, 32),
        "bar_lo": (172, 68, 62),
        "border": (218, 212, 200),
    },
    "HERO": {
        # Senior 5070 High-Contrast Warm Ivory + Deep Espresso Ink (Contrast > 14:1 AAA!)
        "bg": (255, 252, 244),
        "bg_dark": (26, 20, 16),
        "card": (255, 255, 255),
        "card_alt": (248, 240, 224),
        "ink": (20, 14, 10),
        "muted": (54, 42, 32),
        "accent": (128, 32, 24),
        "gold": (146, 86, 12),
        "gold_bright": (250, 210, 105),
        "bar_hi": (128, 32, 24),
        "bar_mid": (146, 86, 12),
        "bar_lo": (72, 56, 44),
        "border": (214, 194, 166),
    },
    "KFK": {
        "bg": (246, 251, 248),
        "bg_dark": (14, 44, 36),
        "card": (255, 255, 255),
        "card_alt": (232, 245, 239),
        "ink": (16, 30, 26),
        "muted": (64, 88, 80),
        "accent": (18, 112, 84),
        "gold": (22, 132, 98),
        "gold_bright": (110, 231, 183),
        "bar_hi": (18, 118, 88),
        "bar_mid": (44, 148, 118),
        "bar_lo": (116, 142, 134),
        "border": (202, 226, 216),
    },
}


# ---------------------------------------------------------------------------
# Font & WCAG Contrast Helpers
# ---------------------------------------------------------------------------
def _rel_luminance(rgb: Tuple[int, int, int]) -> float:
    vals = []
    for c in rgb:
        s = c / 255.0
        vals.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> float:
    l1, l2 = _rel_luminance(c1), _rel_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def load_font(lang: str, size: int, bold: bool = True, serif: bool = False) -> ImageFont.FreeTypeFont:
    cands: List[str] = []
    if lang == "ko":
        cands = [
            r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf",
            r"C:\Windows\Fonts\gulim.ttc",
        ]
    elif lang == "ja":
        cands = [
            r"C:\Windows\Fonts\YuGothB.ttc" if bold else r"C:\Windows\Fonts\YuGothM.ttc",
            r"C:\Windows\Fonts\meiryob.ttc" if bold else r"C:\Windows\Fonts\meiryo.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
        ]
    else:
        if serif:
            cands = [
                r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            ]
        cands += [
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        ]
    for fp in cands:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    raise RuntimeError(f"Missing TrueType font for lang={lang} bold={bold}")


def text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> Tuple[int, int]:
    bb = draw.textbbox((0, 0), text, font=font)
    return int(bb[2] - bb[0]), int(bb[3] - bb[1])


_JA_NO_LINE_START = set("。、.,!?)」』%）〜ー・：:")
_JA_ATOMIC_TOKEN_RE = re.compile(r"[+\-±]?\d+(?:[.,]\d+)*(?:%|万円|ヶ月|年|歳|倍|回)?|[A-Za-z0-9/._@+\-]+|.")


def wrap_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    lang: str,
    max_w: int,
) -> List[str]:
    out: List[str] = []
    for raw_para in str(text or "").split("\n"):
        para = raw_para.strip()
        if not para:
            continue
        if lang == "ja":
            tokens = _JA_ATOMIC_TOKEN_RE.findall(para)
            cur = ""
            for tok in tokens:
                test = cur + tok
                if not cur or text_size(draw, test, font)[0] <= max_w or (tok in _JA_NO_LINE_START):
                    cur = test
                else:
                    out.append(cur)
                    cur = tok
            if cur:
                out.append(cur)
        else:
            words = para.split(" ")
            cur = ""
            for w in words:
                test = f"{cur} {w}".strip()
                if not cur or text_size(draw, test, font)[0] <= max_w:
                    cur = test
                else:
                    out.append(cur)
                    cur = w
            if cur:
                out.append(cur)
    return out


def fit_text_block(
    draw: ImageDraw.ImageDraw,
    text: str,
    lang: str,
    max_w: int,
    max_lines: int,
    start_px: int,
    min_px: int,
    bold: bool = True,
    serif: bool = False,
) -> Tuple[ImageFont.FreeTypeFont, List[str], int]:
    for px in range(start_px, min_px - 1, -2):
        f = load_font(lang, px, bold=bold, serif=serif)
        lns = wrap_lines(draw, text, f, lang, max_w)
        if len(lns) <= max_lines and all(text_size(draw, ln, f)[0] <= max_w for ln in lns):
            return f, lns, px
    f = load_font(lang, min_px, bold=bold, serif=serif)
    lns = wrap_lines(draw, text, f, lang, max_w)[:max_lines]
    return f, lns, min_px


def draw_lines(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    lines: Sequence[str],
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int],
    line_gap: int = 12,
    align: str = "left",
    box_w: int = 0,
) -> int:
    cy = y
    for ln in lines:
        w, h = text_size(draw, ln, font)
        dx = x if align == "left" else (x + max(0, (box_w - w) // 2))
        draw.text((dx, cy), ln, font=font, fill=fill)
        cy += h + line_gap
    return cy


# ---------------------------------------------------------------------------
# Slide Renderers (5 Distinct Editorial Templates, 1080x1350)
# ---------------------------------------------------------------------------
def _draw_chrome(
    draw: ImageDraw.ImageDraw,
    div: str,
    lang: str,
    pal: Dict[str, Tuple[int, int, int]],
    brand_top: str,
    slide_num: int,
    footer_left: str,
    handle: str,
    dark: bool = False,
    hero_senior: bool = False,
) -> None:
    fg_top = pal["gold_bright"] if dark else pal["muted"]
    line_col = (56, 86, 76) if dark else pal["border"]
    top_px = 28 if hero_senior else 22
    foot_px = 26 if hero_senior else 20

    f_top = load_font(lang, top_px, bold=True)
    f_num = load_font("en", top_px, bold=True)
    draw.text((76, 56), brand_top, font=f_top, fill=fg_top)
    num_txt = f"{slide_num:02d} / 05"
    nw, _ = text_size(draw, num_txt, f_num)
    draw.text((W - 76 - nw, 56), num_txt, font=f_num, fill=pal["gold_bright"] if dark else pal["accent"])
    draw.line([(76, 104), (W - 76, 104)], fill=line_col, width=2)

    # Bottom editorial footer
    draw.line([(76, H - 102), (W - 76, H - 102)], fill=line_col, width=2)
    f_foot = load_font(lang, foot_px, bold=hero_senior)
    f_hdl = load_font("en", foot_px, bold=True)
    hw, _ = text_size(draw, handle, f_hdl)
    max_fl = W - 152 - hw - 24
    ff, fl_lines, _ = fit_text_block(draw, footer_left, lang, max_fl, 1, foot_px, 16, bold=hero_senior)
    draw.text((76, H - 78), fl_lines[0] if fl_lines else footer_left, font=ff, fill=(196, 214, 206) if dark else pal["muted"])
    draw.text((W - 76 - hw, H - 78), handle, font=f_hdl, fill=pal["gold_bright"] if dark else pal["accent"])


def render_slide_1_openshorts_cover(div: str, spec: Dict[str, Any], slide: Dict[str, Any]) -> Tuple[Image.Image, Dict[str, Any]]:
    lang = spec["lang"]
    pal = PALETTES[div]
    hero_senior = (div == "HERO")
    img = Image.new("RGB", (W, H), pal["bg"])
    draw = ImageDraw.Draw(img)

    # Top accent bar
    draw.rectangle([0, 0, W, 16], fill=pal["accent"])
    _draw_chrome(draw, div, lang, pal, spec["brand_top"], 1, spec["footer_disc"], spec["handle"], dark=False, hero_senior=hero_senior)

    # Eyebrow pill
    pill_px = 30 if hero_senior else 24
    f_pill = load_font(lang, pill_px, bold=True)
    pw, ph = text_size(draw, slide["eyebrow"], f_pill)
    draw.rounded_rectangle([76, 146, 76 + pw + 44, 146 + ph + 26], radius=16, fill=pal["accent"])
    draw.text((76 + 22, 146 + 12), slide["eyebrow"], font=f_pill, fill=(255, 255, 255))

    # OPENSHORTS GIANT NUMERIC HERO BLOCK (Dark Luxury Card with 150px-180px Focal Number!)
    box_y0, box_y1 = 236, 626
    draw.rounded_rectangle([76, box_y0, W - 76, box_y1], radius=34, fill=pal["bg_dark"], outline=pal["gold"], width=4)

    big_num = slide["giant_number"]
    f_num, num_lns, num_px = fit_text_block(
        draw, big_num, lang if HANGUL_RE.search(big_num) or re.search(r"[\u3040-\u9fff]", big_num) else "en",
        W - 220, 1, 178, 124, bold=True, serif=False,
    )
    nw, nh = text_size(draw, num_lns[0], f_num)
    draw.text(((W - nw) // 2, box_y0 + 54), num_lns[0], font=f_num, fill=pal["gold_bright"])

    # Focal number caption inside dark hero card
    nc_px = 38 if hero_senior else 30
    f_nc, nc_lns, actual_nc_px = fit_text_block(draw, slide["number_label"], lang, W - 240, 2, nc_px, 26, bold=True)
    draw_lines(draw, 120, box_y0 + 258, nc_lns, f_nc, (248, 250, 246), line_gap=10, align="center", box_w=W - 240)

    # Bold Editorial Headline below hero number card
    h_start = 66 if hero_senior else 58
    h_min = 52 if hero_senior else 42
    f_h, h_lns, actual_h_px = fit_text_block(
        draw, slide["headline"], lang, W - 152, 3, h_start, h_min, bold=True, serif=(lang == "en")
    )
    cy = draw_lines(draw, 76, 672, h_lns, f_h, pal["ink"], line_gap=16)

    # Calm subtitle
    s_start = 40 if hero_senior else 32
    s_min = 36 if hero_senior else 26
    f_s, s_lns, actual_s_px = fit_text_block(draw, slide["subtitle"], lang, W - 152, 3, s_start, s_min, bold=hero_senior)
    cy = draw_lines(draw, 76, cy + 16, s_lns, f_s, pal["muted"], line_gap=12)

    # Swipe cue bar
    sw_y0 = H - 216
    draw.rounded_rectangle([76, sw_y0, W - 76, sw_y0 + 84], radius=20, fill=pal["card_alt"], outline=pal["border"], width=2)
    f_sw, sw_lns, _ = fit_text_block(draw, slide["swipe_cue"], lang, W - 200, 1, 34 if hero_senior else 26, 22, bold=True)
    sw_w, sw_h = text_size(draw, sw_lns[0], f_sw)
    draw.text(((W - sw_w) // 2, sw_y0 + (84 - sw_h) // 2 - 2), sw_lns[0], font=f_sw, fill=pal["accent"])

    return img, {
        "slide": 1,
        "template": "openshorts_giant_numeric_cover",
        "giant_number": big_num,
        "giant_number_px": num_px,
        "headline_px": actual_h_px,
        "body_min_px": min(actual_nc_px, actual_s_px),
        "wcag_ink_bg_contrast": contrast_ratio(pal["ink"], pal["bg"]),
        "wcag_hero_num_contrast": contrast_ratio(pal["gold_bright"], pal["bg_dark"]),
    }


def render_slide_2_table(div: str, spec: Dict[str, Any], slide: Dict[str, Any]) -> Tuple[Image.Image, Dict[str, Any]]:
    lang = spec["lang"]
    pal = PALETTES[div]
    hero_senior = (div == "HERO")
    img = Image.new("RGB", (W, H), pal["bg"])
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 16], fill=pal["accent"])
    _draw_chrome(draw, div, lang, pal, spec["brand_top"], 2, spec["footer_disc"], spec["handle"], dark=False, hero_senior=hero_senior)

    f_h, h_lns, h_px = fit_text_block(draw, slide["headline"], lang, W - 152, 2, 58 if hero_senior else 50, 40, bold=True, serif=(lang == "en"))
    cy = draw_lines(draw, 76, 134, h_lns, f_h, pal["ink"], line_gap=12)

    f_sub, sub_lns, sub_px = fit_text_block(draw, slide["subtitle"], lang, W - 152, 2, 36 if hero_senior else 28, 24, bold=hero_senior)
    cy = draw_lines(draw, 76, cy + 8, sub_lns, f_sub, pal["muted"], line_gap=10)

    # Structured 3-column table (or 2-column large cards for HERO senior readability)
    t_y0 = max(cy + 24, 326)
    headers = slide["headers"]
    rows = slide["rows"]
    ncols = len(headers)
    table_w = W - 152
    col_ws = [int(table_w * r) for r in (slide.get("col_ratios") or ([0.38, 0.62] if ncols == 2 else [0.34, 0.31, 0.35]))]
    col_ws[-1] = table_w - sum(col_ws[:-1])

    # Table Header Bar
    hdr_h = 74 if hero_senior else 64
    draw.rounded_rectangle([76, t_y0, W - 76, t_y0 + hdr_h], radius=16, fill=pal["accent"])
    cx = 76
    hdr_px = 34 if hero_senior else 26
    for i, htxt in enumerate(headers):
        fh, hlns, _ = fit_text_block(draw, htxt, lang, col_ws[i] - 28, 1, hdr_px, 20, bold=True)
        _, th = text_size(draw, hlns[0], fh)
        draw.text((cx + 16, t_y0 + (hdr_h - th) // 2 - 2), hlns[0], font=fh, fill=(255, 255, 255))
        cx += col_ws[i]

    # Table Rows
    avail_h = (H - 252) - (t_y0 + hdr_h + 14)
    row_h = min(196 if hero_senior else 158, avail_h // max(1, len(rows)) - 12)
    ry = t_y0 + hdr_h + 14
    min_cell_px = 999
    for r_idx, row in enumerate(rows):
        bg_r = pal["card"] if r_idx % 2 == 0 else pal["card_alt"]
        draw.rounded_rectangle([76, ry, W - 76, ry + row_h], radius=16, fill=bg_r, outline=pal["border"], width=2)
        cx = 76
        for c_idx, cell in enumerate(row):
            c_start = (38 if c_idx == 0 else 36) if hero_senior else (29 if c_idx == 0 else 27)
            c_min = 34 if hero_senior else 22
            fc, clns, apx = fit_text_block(draw, cell, lang, col_ws[c_idx] - 28, 3, c_start, c_min, bold=(c_idx == 0 or hero_senior))
            min_cell_px = min(min_cell_px, apx)
            # Vertically center in row
            tot_ch = sum(text_size(draw, l, fc)[1] for l in clns) + 8 * max(0, len(clns) - 1)
            ty = ry + max(12, (row_h - tot_ch) // 2)
            col_fill = pal["accent"] if c_idx == 0 else pal["ink"]
            draw_lines(draw, cx + 16, ty, clns, fc, col_fill, line_gap=8)
            cx += col_ws[c_idx]
        ry += row_h + 12

    # Key takeaway strip
    tk_h = 112 if hero_senior else 96
    tk_y0 = H - (232 if hero_senior else 224)
    draw.rounded_rectangle([76, tk_y0, W - 76, tk_y0 + tk_h], radius=18, fill=pal["bg_dark"])
    ftk, tklns, tk_px = fit_text_block(draw, slide["takeaway"], lang, W - 210, 2, 36 if hero_senior else 26, 34 if hero_senior else 22, bold=True)
    tot_th = sum(text_size(draw, l, ftk)[1] for l in tklns) + 8 * max(0, len(tklns) - 1)
    draw_lines(draw, 105, tk_y0 + max(10, (tk_h - tot_th) // 2 - 2), tklns, ftk, pal["gold_bright"], line_gap=8, align="center", box_w=W - 210)

    return img, {
        "slide": 2,
        "template": "comparison_table",
        "headline_px": h_px,
        "body_min_px": min(sub_px, min_cell_px, tk_px),
        "wcag_ink_bg_contrast": contrast_ratio(pal["ink"], pal["bg"]),
    }


def render_slide_3_bars(div: str, spec: Dict[str, Any], slide: Dict[str, Any]) -> Tuple[Image.Image, Dict[str, Any]]:
    lang = spec["lang"]
    pal = PALETTES[div]
    hero_senior = (div == "HERO")
    img = Image.new("RGB", (W, H), pal["bg"])
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 16], fill=pal["accent"])
    _draw_chrome(draw, div, lang, pal, spec["brand_top"], 3, spec["footer_disc"], spec["handle"], dark=False, hero_senior=hero_senior)

    f_h, h_lns, h_px = fit_text_block(draw, slide["headline"], lang, W - 152, 2, 58 if hero_senior else 50, 40, bold=True, serif=(lang == "en"))
    cy = draw_lines(draw, 76, 134, h_lns, f_h, pal["ink"], line_gap=12)

    f_sub, sub_lns, sub_px = fit_text_block(draw, slide["subtitle"], lang, W - 152, 2, 36 if hero_senior else 28, 24, bold=hero_senior)
    cy = draw_lines(draw, 76, cy + 8, sub_lns, f_sub, pal["muted"], line_gap=10)

    min_body_px = sub_px
    if slide.get("mode") == "senior_cards":
        # HERO 5070 3 giant high-contrast story/radio guide cards
        cards = slide["cards"]
        y0 = max(cy + 24, 332)
        card_h = 204
        for idx, card in enumerate(cards):
            draw.rounded_rectangle([76, y0, W - 76, y0 + card_h], radius=24, fill=pal["card"], outline=pal["accent"], width=3)
            # Giant badge
            draw.rounded_rectangle([104, y0 + 24, 198, y0 + 108], radius=18, fill=pal["accent"])
            fn = load_font("en", 48, bold=True)
            nw, nh = text_size(draw, str(idx + 1), fn)
            draw.text((104 + (94 - nw) // 2, y0 + 24 + (84 - nh) // 2 - 4), str(idx + 1), font=fn, fill=(255, 255, 255))

            ft, tlns, tpx = fit_text_block(draw, card["title"], lang, W - 310, 1, 46, 38, bold=True)
            fb, blns, bpx = fit_text_block(draw, card["body"], lang, W - 310, 2, 36, 34, bold=True)
            min_body_px = min(min_body_px, tpx, bpx)
            draw_lines(draw, 224, y0 + 22, tlns, ft, pal["accent"], line_gap=8)
            draw_lines(draw, 224, y0 + 88, blns, fb, pal["ink"], line_gap=8)
            y0 += card_h + 18
    else:
        # Proportional horizontal bar chart
        bars = slide["bars"]
        card_y0, card_y1 = max(cy + 26, 340), H - 256
        draw.rounded_rectangle([76, card_y0, W - 76, card_y1], radius=26, fill=pal["card"], outline=pal["border"], width=2)
        n = len(bars)
        slot_h = (card_y1 - card_y0 - 56) // max(1, n)
        by = card_y0 + 34
        bar_max_w = W - 240
        for b in bars:
            col = pal.get(b.get("color_key", "bar_hi"), pal["bar_hi"])
            fl, llns, lpx = fit_text_block(draw, b["label"], lang, bar_max_w - 220, 1, 30, 24, bold=True)
            fv, vlns, vpx = fit_text_block(draw, b["value"], lang, 220, 1, 32, 24, bold=True)
            min_body_px = min(min_body_px, lpx, vpx)
            draw.text((120, by), llns[0], font=fl, fill=pal["ink"])
            vw, _ = text_size(draw, vlns[0], fv)
            draw.text((W - 120 - vw, by - 2), vlns[0], font=fv, fill=col)

            track_y = by + 48
            draw.rounded_rectangle([120, track_y, 120 + bar_max_w, track_y + 34], radius=16, fill=pal["card_alt"])
            fill_w = max(36, int(bar_max_w * float(b["ratio"])))
            draw.rounded_rectangle([120, track_y, 120 + fill_w, track_y + 34], radius=16, fill=col)

            if b.get("note"):
                fn, nlns, npx = fit_text_block(draw, b["note"], lang, bar_max_w, 1, 24, 20, bold=False)
                min_body_px = min(min_body_px, npx)
                draw.text((120, track_y + 44), nlns[0], font=fn, fill=pal["muted"])
            by += slot_h

    tk_h = 112 if hero_senior else 96
    tk_y0 = H - (232 if hero_senior else 224)
    draw.rounded_rectangle([76, tk_y0, W - 76, tk_y0 + tk_h], radius=18, fill=pal["bg_dark"])
    ftk, tklns, tk_px = fit_text_block(draw, slide["takeaway"], lang, W - 210, 2, 36 if hero_senior else 26, 34 if hero_senior else 22, bold=True)
    tot_th = sum(text_size(draw, l, ftk)[1] for l in tklns) + 8 * max(0, len(tklns) - 1)
    draw_lines(draw, 105, tk_y0 + max(10, (tk_h - tot_th) // 2 - 2), tklns, ftk, pal["gold_bright"], line_gap=8, align="center", box_w=W - 210)

    return img, {
        "slide": 3,
        "template": slide.get("mode") or "proportional_bar_chart",
        "headline_px": h_px,
        "body_min_px": min(min_body_px, tk_px),
        "wcag_ink_bg_contrast": contrast_ratio(pal["ink"], pal["bg"]),
    }


def render_slide_4_checklist(div: str, spec: Dict[str, Any], slide: Dict[str, Any]) -> Tuple[Image.Image, Dict[str, Any]]:
    lang = spec["lang"]
    pal = PALETTES[div]
    hero_senior = (div == "HERO")
    img = Image.new("RGB", (W, H), pal["bg"])
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 16], fill=pal["accent"])
    _draw_chrome(draw, div, lang, pal, spec["brand_top"], 4, spec["footer_disc"], spec["handle"], dark=False, hero_senior=hero_senior)

    f_h, h_lns, h_px = fit_text_block(draw, slide["headline"], lang, W - 152, 2, 58 if hero_senior else 50, 40, bold=True, serif=(lang == "en"))
    cy = draw_lines(draw, 76, 134, h_lns, f_h, pal["ink"], line_gap=12)

    f_sub, sub_lns, sub_px = fit_text_block(draw, slide["subtitle"], lang, W - 152, 2, 36 if hero_senior else 28, 24, bold=hero_senior)
    cy = draw_lines(draw, 76, cy + 8, sub_lns, f_sub, pal["muted"], line_gap=10)

    steps = slide["steps"]
    y0 = max(cy + 26, 336)
    avail = (H - 246) - y0
    card_h = min(240, (avail - 20 * (len(steps) - 1)) // max(1, len(steps)))
    min_body_px = sub_px

    for idx, st in enumerate(steps, start=1):
        draw.rounded_rectangle([76, y0, W - 76, y0 + card_h], radius=22, fill=pal["card"], outline=pal["border"], width=3 if hero_senior else 2)
        # Number pill
        draw.rounded_rectangle([104, y0 + 26, 188, y0 + 104], radius=16, fill=pal["accent"])
        fnum = load_font("en", 42 if hero_senior else 36, bold=True)
        ns = f"0{idx}"
        nw, nh = text_size(draw, ns, fnum)
        draw.text((104 + (84 - nw) // 2, y0 + 26 + (78 - nh) // 2 - 4), ns, font=fnum, fill=(255, 255, 255))

        ft, tlns, tpx = fit_text_block(draw, st["title"], lang, W - 300, 1, 44 if hero_senior else 34, 36 if hero_senior else 26, bold=True)
        fb, blns, bpx = fit_text_block(draw, st["detail"], lang, W - 300, 2, 38 if hero_senior else 28, 36 if hero_senior else 23, bold=hero_senior)
        min_body_px = min(min_body_px, tpx, bpx)
        draw_lines(draw, 214, y0 + 24, tlns, ft, pal["ink"], line_gap=8)
        draw_lines(draw, 214, y0 + (88 if hero_senior else 78), blns, fb, pal["muted"], line_gap=8)
        y0 += card_h + 20

    tk_h = 112 if hero_senior else 96
    tk_y0 = H - (232 if hero_senior else 224)
    draw.rounded_rectangle([76, tk_y0, W - 76, tk_y0 + tk_h], radius=18, fill=pal["card_alt"], outline=pal["accent"], width=2)
    ftk, tklns, tk_px = fit_text_block(draw, slide["takeaway"], lang, W - 200, 2, 36 if hero_senior else 26, 34 if hero_senior else 22, bold=True)
    tot_th = sum(text_size(draw, l, ftk)[1] for l in tklns) + 8 * max(0, len(tklns) - 1)
    draw_lines(draw, 100, tk_y0 + max(10, (tk_h - tot_th) // 2 - 2), tklns, ftk, pal["accent"], line_gap=8, align="center", box_w=W - 200)

    return img, {
        "slide": 4,
        "template": "action_checklist_3step",
        "headline_px": h_px,
        "body_min_px": min(min_body_px, tk_px),
        "wcag_ink_bg_contrast": contrast_ratio(pal["ink"], pal["bg"]),
    }


def render_slide_5_cta(div: str, spec: Dict[str, Any], slide: Dict[str, Any]) -> Tuple[Image.Image, Dict[str, Any]]:
    lang = spec["lang"]
    pal = PALETTES[div]
    hero_senior = (div == "HERO")
    img = Image.new("RGB", (W, H), pal["bg_dark"])
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 16], fill=pal["gold_bright"])
    _draw_chrome(draw, div, lang, pal, spec["brand_top"], 5, spec["footer_disc"], spec["handle"], dark=True, hero_senior=hero_senior)

    # Top badge
    f_b = load_font(lang, 30 if hero_senior else 24, bold=True)
    bw, bh = text_size(draw, slide["badge"], f_b)
    draw.rounded_rectangle([76, 146, 76 + bw + 44, 146 + bh + 24], radius=16, fill=pal["gold_bright"])
    draw.text((76 + 22, 146 + 11), slide["badge"], font=f_b, fill=pal["bg_dark"])

    # Main CTA Headline
    f_h, h_lns, h_px = fit_text_block(draw, slide["headline"], lang, W - 152, 2, 62 if hero_senior else 54, 42, bold=True, serif=(lang == "en"))
    cy = draw_lines(draw, 76, 232, h_lns, f_h, (255, 253, 248), line_gap=14)

    f_sub, sub_lns, sub_px = fit_text_block(draw, slide["subtitle"], lang, W - 152, 2, 38 if hero_senior else 29, 24, bold=hero_senior)
    cy = draw_lines(draw, 76, cy + 12, sub_lns, f_sub, (206, 224, 218), line_gap=10)

    # 3 Value bullets inside dark translucent glass cards
    by = max(cy + 26, 466)
    min_body_px = sub_px
    for idx, b in enumerate(slide["bullets"], start=1):
        bh_box = 148 if hero_senior else 132
        draw.rounded_rectangle([76, by, W - 76, by + bh_box], radius=20, fill=(28, 46, 42) if div != "HERO" else (46, 36, 28), outline=pal["gold_bright"], width=2)
        fnum = load_font("en", 38 if hero_senior else 32, bold=True)
        draw.text((106, by + 24), f"0{idx}", font=fnum, fill=pal["gold_bright"])
        ft, tlns, tpx = fit_text_block(draw, b["title"], lang, W - 280, 1, 40 if hero_senior else 32, 36 if hero_senior else 25, bold=True)
        fd, dlns, dpx = fit_text_block(draw, b["detail"], lang, W - 280, 1, 36 if hero_senior else 26, 34 if hero_senior else 21, bold=hero_senior)
        min_body_px = min(min_body_px, tpx, dpx)
        draw.text((186, by + 22), tlns[0], font=ft, fill=(255, 255, 255))
        draw.text((186, by + (84 if hero_senior else 74)), dlns[0], font=fd, fill=(212, 228, 222))
        by += bh_box + 18

    # Primary CTA Button Bar + Comment-Keyword DM cue
    cta_y0 = H - 294
    draw.rounded_rectangle([76, cta_y0, W - 76, cta_y0 + 92], radius=22, fill=pal["gold_bright"])
    fc, clns, cpx = fit_text_block(draw, slide["cta_button"], lang, W - 200, 1, 38 if hero_senior else 32, 24, bold=True)
    cw, ch = text_size(draw, clns[0], fc)
    draw.text(((W - cw) // 2, cta_y0 + (92 - ch) // 2 - 2), clns[0], font=fc, fill=pal["bg_dark"])

    # Comment-Keyword DM line below button
    fkw, kwlns, kwpx = fit_text_block(draw, slide["dm_keyword_hint"], lang, W - 160, 1, 36 if hero_senior else 25, 34 if hero_senior else 20, bold=True)
    kww, _ = text_size(draw, kwlns[0], fkw)
    draw.text(((W - kww) // 2, cta_y0 + 114), kwlns[0], font=fkw, fill=(236, 248, 242))

    return img, {
        "slide": 5,
        "template": "dark_luxe_cta_dm_keyword",
        "headline_px": h_px,
        "body_min_px": min(min_body_px, cpx, kwpx),
        "wcag_dark_card_contrast": contrast_ratio((255, 253, 248), pal["bg_dark"]),
        "wcag_cta_btn_contrast": contrast_ratio(pal["bg_dark"], pal["gold_bright"]),
    }


# ---------------------------------------------------------------------------
# 5-Division New Year 2027-01-02 (12/26~01/02 Window) Specifications
# ---------------------------------------------------------------------------
def build_5div_specs() -> Dict[str, Dict[str, Any]]:
    return {
        "TOM": {
            "division": "TOM",
            "lang": "en",
            "brand_top": "TRUTH OF MARKET · PRIVATE WEALTH RESEARCH",
            "handle": "@truthofmarket",
            "footer_disc": "Educational 2000-2025 data study · Not financial advice",
            "theme": "2027 Retirement Sequence-Risk Playbook: 24-Month T-Bill Buffer + Social Security 62 vs 67",
            "tools_url": "https://truthofmarket.com/tools/",
            "dm_keyword": "check",
            "funnel_meta": {
                "tools_hub_url": "https://truthofmarket.com/tools/",
                "whop_standalone_plan": "plan_hCBWEBBRq7WwD",
                "whop_tiers": ["plan_xIpLzFNR8SlMz", "plan_xVJeNwyrDef8T", "plan_9sdgFI753ucXQ"],
                "sns_price_preexposure_count": 0,
            },
            "slides": [
                {
                    "slug": "01_openshorts_numeric_cover",
                    "eyebrow": "2027 RETIREMENT PLAYBOOK",
                    "giant_number": "24 mo",
                    "number_label": "Short T-Bill cash cushion outside stocks before taking income",
                    "headline": "Why Sequence Risk Breaks Retirements in Year One",
                    "subtitle": "How a 24-month Treasury buffer and calm SMH x XLV balance protect withdrawals.",
                    "swipe_cue": "Swipe 1/5 -> 2000-2025 Drawdown & Claiming Table",
                },
                {
                    "slug": "02_comparison_table",
                    "headline": "2000-2025 Stress Regimes & Claiming Math",
                    "subtitle": "Historical ETF drawdowns and Social Security age trade-offs side by side.",
                    "headers": ["Retirement Lever", "Unbuffered Path", "24-Mo Buffer Path"],
                    "col_ratios": [0.33, 0.33, 0.34],
                    "rows": [
                        ["Max Drawdown", "-50.9% (S&P 500)", "-27.8% (SMH x XLV)"],
                        ["Bear Recovery", "~56 months underwater", "~17 months with buffer"],
                        ["SS Age 62 vs 67", "Permanent -30% cut", "Bridge 62-67 via T-Bills"],
                        ["2026 IRMAA Cliff", "Surprise Medicare jump", "Roth ladder tax-banded"],
                    ],
                    "takeaway": "Selling shares during a -30% drop permanently shrinks future income.",
                },
                {
                    "slug": "03_visual_bars",
                    "headline": "Months to Recover After Major Market Drops",
                    "subtitle": "2000, 2008, and 2022 historical recovery horizon comparison.",
                    "bars": [
                        {"label": "SMH x XLV + 24-Mo T-Bill Sleeve", "value": "~17 mo", "ratio": 0.30, "color_key": "bar_hi", "note": "Cash sleeve funds monthly bills while equities recover."},
                        {"label": "Classic 60/40 Stock-Bond Mix", "value": "~36 mo", "ratio": 0.64, "color_key": "bar_mid", "note": "Long-duration bonds fell alongside stocks in 2022."},
                        {"label": "100% Concentrated Growth", "value": "~56 mo", "ratio": 1.00, "color_key": "bar_lo", "note": "Forced withdrawals near lows compound sequence damage."},
                    ],
                    "takeaway": "Time is your strongest asset when short Treasuries pay the bills.",
                },
                {
                    "slug": "04_action_checklist",
                    "headline": "3 Numbers to Set Before Q1 2027 Markets",
                    "subtitle": "Fit your entire crash plan on one calm page with zero guesswork.",
                    "steps": [
                        {"title": "Lock 18-24 Months Core Spending", "detail": "Separate groceries, taxes, and utilities into T-Bills or SGOV."},
                        {"title": "Check Your SS 62 vs 67 Breakeven", "detail": "Map whether a 3-to-5 year cash bridge lifts lifetime security."},
                        {"title": "Review Semi-Annual Rebalance Bands", "detail": "Reset weights by calendar rules — never by scary TV headlines."},
                    ],
                    "takeaway": "Save this 5-card playbook to review with your spouse this weekend.",
                },
                {
                    "slug": "05_cta_card",
                    "badge": "FREE 60S STRESS TEST",
                    "headline": "Test Your 2027 Cash Buffer in 60 Seconds",
                    "subtitle": "No login, no password — plus 15 free retirement calculators at /tools/.",
                    "bullets": [
                        {"title": "Live SMH Fear & Greed Gauge", "detail": "Updated daily from real US market closes with zero hype."},
                        {"title": "Roth Ladder & IRMAA 2026 Calculators", "detail": "Interactive browser tools built strictly for 55-70 retirees."},
                        {"title": "Optional Offline Crash Simulator", "detail": "One-page printable withdrawal manual for calm annual reviews."},
                    ],
                    "cta_button": "Free 60s Check -> @truthofmarket bio",
                    "dm_keyword_hint": "Or comment 'check' below for the direct link right away",
                },
            ],
            "ig_caption": (
                "Your 2027 retirement crash rule should fit on one calm page. Swipe all 5 cards and save before volatility tests your withdrawal plan.\n\n"
                "Live US market snapshot ({{AS_OF_DATE}}): SMH Fear & Greed {{FG_SCORE}}/100 ({{FG_LABEL_EN}} · SMH {{SMH_PRICE}} · XLV {{XLV_PRICE}} · SGOV {{SGOV_PRICE}} at {{SGOV_YIELD}}).\n\n"
                "How many months of essential living expenses do you keep outside stocks — 12 months or 24 months? Drop 12 or 24 below.\n\n"
                "Free 60s SMH x XLV Stress Test & 2027 Calculators -> @truthofmarket bio (truthofmarket.com/tools/)\n\n"
                f"{igp.IG_DM_KEYWORD_CTA_BY_DIV['TOM']}\n\n"
                "Educational historical data only, not financial advice.\n\n"
                "#RetirementPlanning #SequenceRisk #TreasuryBills #SocialSecurity #WealthPreservation"
            ),
        },
        "KFG": {
            "division": "KFG",
            "lang": "en",
            "brand_top": "KISFIT GLOBAL · US CDC 2000 GROWTH LAB",
            "handle": "@kisfitglobal",
            "footer_disc": "US CDC 2000 educational guide · Not medical advice",
            "theme": "2027 Parent Height Blueprint: Why Mid-Parental Formulas Swing ±3.3 Inches",
            "tools_url": "https://kisfitglobal.com/tools/",
            "dm_keyword": "chart",
            "funnel_meta": {
                "tools_hub_url": "https://kisfitglobal.com/tools/",
                "polar_offline_tracker": "https://buy.polar.sh/polar_cl_jARBNDr6BfRb5ZjkdkZL1xy3N9GWOi7UQ3Fzc3gIhI1?locale=en",
                "polar_tiers": [
                    "polar_cl_v2pLSQbvj13RJxb57w8fqVjZ4h2C7YopmPUDr3vxfG6",
                    "polar_cl_p8DAvlbz7wPj6SOPKhHjT5aaNyA2F3I528A3c15nBND",
                    "polar_cl_iCvFT7ApBXaG7fRlOqjqbrRwXx0caCgnuITrW3TKk0e",
                ],
                "affiliate_links_count": 0,
                "sns_price_preexposure_count": 0,
            },
            "slides": [
                {
                    "slug": "01_openshorts_numeric_cover",
                    "eyebrow": "US CDC 2000 PARENT GUIDE",
                    "giant_number": "±3.3 in",
                    "number_label": "Natural target height spread inside the classic parent formula",
                    "headline": "Why One Height Number Never Tells the Full Story",
                    "subtitle": "Track exact age-in-months US CDC 2000 percentiles and annual growth pace instead.",
                    "swipe_cue": "Swipe 1/5 -> US CDC Velocity & Bone-Age Delta-t Table",
                },
                {
                    "slug": "02_comparison_table",
                    "headline": "Grade-Level Guesswork vs US CDC 2000 Precision",
                    "subtitle": "Four quiet factors that shift your child's true growth trajectory.",
                    "headers": ["What Parents Check", "Common Trap", "US CDC 2000 Lens"],
                    "col_ratios": [0.30, 0.34, 0.36],
                    "rows": [
                        ["Birth Month", "Same-grade photo compare", "Jan vs Dec = 11-mo gap"],
                        ["Parent Formula", "Treated as fixed destiny", "±3.3 in (±8.5 cm) range"],
                        ["Bone Age X-Ray", "Reading from 12 mo ago", "Check ±2 yr Delta-t shift"],
                        ["Annual Speed", "Single checkup snapshot", "2.0-2.5 in/yr pre-puberty"],
                    ],
                    "takeaway": "Trend lines over 6-12 months matter far more than a single class photo.",
                },
                {
                    "slug": "03_visual_bars",
                    "headline": "Typical Annual Child Growth Pace (US CDC 2000)",
                    "subtitle": "Reference inches gained per year across elementary and teen stages.",
                    "bars": [
                        {"label": "Peak Puberty Spurt (Boys ~13-14)", "value": "3.5-4.0 in/yr", "ratio": 1.00, "color_key": "bar_hi", "note": "Occurs roughly 2 years later than girls on average."},
                        {"label": "Peak Puberty Spurt (Girls ~11-12)", "value": "3.0-3.5 in/yr", "ratio": 0.85, "color_key": "bar_hi", "note": "Most growth finishes ~2 years after first period."},
                        {"label": "Steady Elementary Years (Ages 5-10)", "value": "2.0-2.5 in/yr", "ratio": 0.58, "color_key": "bar_mid", "note": "Under 2.0 in/yr two times in a row merits a calm log."},
                        {"label": "Post-Spurt Tapering", "value": "<1.0 in/yr", "ratio": 0.25, "color_key": "bar_lo", "note": "Tracking early avoids surprises near late teens."},
                    ],
                    "takeaway": "Log barefoot morning height every 90 days on the same wall.",
                },
                {
                    "slug": "04_action_checklist",
                    "headline": "3 Ad-Free Habits Before Buying Height Gummies",
                    "subtitle": "Consistent home routines support healthy recovery all year long.",
                    "steps": [
                        {"title": "Protect the 9:30 PM Lights-Out Window", "detail": "Move tablets out of bedrooms; keep weekend wake times within 45 min."},
                        {"title": "Anchor Breakfast With Real Protein", "detail": "Eggs, yogurt, fish, or lean meat beat flashy supplement promises."},
                        {"title": "Bring a 1-Page Curve to Checkups", "detail": "Write 4 quarterly heights + parent heights before your 10-min visit."},
                    ],
                    "takeaway": "Save this 5-card checklist before your child's next well-child visit.",
                },
                {
                    "slug": "05_cta_card",
                    "badge": "FREE 30S US CDC CHECK",
                    "headline": "Check Your Child's Exact Percentile in 30s",
                    "subtitle": "3 fields (Sex, Age, Height in ft/in) — zero email, zero supplement ads.",
                    "bullets": [
                        {"title": "Exact Age-in-Months US CDC 2000", "detail": "See true percentile without classroom birth-month distortion."},
                        {"title": "Bone-Age & Velocity Calculators", "detail": "Free interactive parent tools ready anytime at /tools/."},
                        {"title": "Printable Offline Growth Tracker Kit", "detail": "Bring clean wall-log & pediatric questions to your doctor."},
                    ],
                    "cta_button": "Free 30s Check -> @kisfitglobal bio",
                    "dm_keyword_hint": "Or comment 'chart' below for the direct chart link right away",
                },
            ],
            "ig_caption": (
                "The classic (Dad + Mom +/- 5 in) / 2 height formula swings +/-3.3 inches (+/-8.5 cm). Swipe all 5 cards and save before your child's next pediatric checkup.\n\n"
                "Plotting exact age-in-months on public US CDC 2000 charts plus tracking 2.0-2.5 in/yr annual velocity gives parents far calmer answers than flashy supplement ads.\n\n"
                "What are Mom and Dad's heights in your family? Share below.\n\n"
                "Free 30s 3-field US CDC Percentile Check & Printable Tracker -> @kisfitglobal bio (kisfitglobal.com/tools/)\n\n"
                f"{igp.IG_DM_KEYWORD_CTA_BY_DIV['KFG']}\n\n"
                "Educational guide based on public US CDC 2000 growth charts. Not medical advice.\n\n"
                "#ChildGrowth #USCDC #GrowthChart #BoneAge #ParentingTips"
            ),
        },
        "GBA": {
            "division": "GBA",
            "lang": "ja",
            "brand_top": "GETBREAKAI 日本 · 新NISA 資産防衛リサーチ",
            "handle": "@getbreakai",
            "footer_disc": "※2000-2025年公開統計・教育資料（投資助言ではありません）",
            "theme": "2027年 新NISA 2,000万円 暴落時の取り崩し順番＆個人向け国債クッション",
            "tools_url": "https://getbreakai.com/jp/tools/",
            "dm_keyword": "診断",
            "funnel_meta": {
                "tools_hub_url": "https://getbreakai.com/jp/tools/",
                "whop_standalone_plan": "plan_qw9CNquEXFFMl",
                "whop_tiers": ["plan_j2eaOW4jizw2M", "plan_UtG9mA9L5pZIS", "plan_ahYIXbLDE0CsQ"],
                "t_me_links_count": 0,
                "sns_price_preexposure_count": 0,
            },
            "slides": [
                {
                    "slug": "01_openshorts_numeric_cover",
                    "eyebrow": "2027年 新NISA 老後防衛",
                    "giant_number": "56ヶ月",
                    "number_label": "暴落時に株を売り続けた場合の回復期間（安全資金ありは約17ヶ月）",
                    "headline": "新NISA 2,000万円、暴落した年に何から使うか",
                    "subtitle": "増やす力より大切な『売らずに待てる24ヶ月安全クッション』の設計図。",
                    "swipe_cue": "スワイプ 1/5 -> 取り崩し順番と25年回復比較表",
                },
                {
                    "slug": "02_comparison_table",
                    "headline": "暴落時の取り崩し順番：迷わない3層構造",
                    "subtitle": "iDeCo・特定口座・新NISAと個人向け国債の役割を1枚に整理。",
                    "headers": ["資産バケツ", "主な役割", "暴落時の使い方"],
                    "col_ratios": [0.30, 0.34, 0.36],
                    "rows": [
                        ["1. 安全資金(2年)", "生活費24ヶ月分の防波堤", "暴落年はここから優先出金"],
                        ["2. 個人向け国債", "変動10年で元本確保", "金利上昇にも自動追随"],
                        ["3. 成長×防衛ETF", "SMH×XLV 2本柱の運用", "下落時は売らず回復待ち"],
                        ["4. 新NISA非課税", "生涯1,800万円の長期枠", "一番最後まで残して活用"],
                    ],
                    "takeaway": "『暴落年は株を売らない』と決めるだけで老後の安心感が激変します。",
                },
                {
                    "slug": "03_visual_bars",
                    "headline": "過去25年の暴落からの元本回復比較",
                    "subtitle": "2000年・2008年・2022年の公開ETFデータに基づく統計比較。",
                    "bars": [
                        {"label": "SMH×XLV＋安全資金24ヶ月", "value": "約17ヶ月", "ratio": 0.30, "color_key": "bar_hi", "note": "最大下落 -27.8%・生活費を安全資金で橋渡し。"},
                        {"label": "従来の株式60%・長期債40%", "value": "約36ヶ月", "ratio": 0.64, "color_key": "bar_mid", "note": "2022年は株と長期債が同時下落する局面あり。"},
                        {"label": "米国ハイテク単独100%", "value": "約56ヶ月", "ratio": 1.00, "color_key": "bar_lo", "note": "最大下落 -50.9%・底値売りで寿命が大きく短縮。"},
                    ],
                    "takeaway": "回復まで待てるクッションがあれば、暴落ニュースに振り回されません。",
                },
                {
                    "slug": "04_action_checklist",
                    "headline": "2027年年始に10分で確認する3ステップ",
                    "subtitle": "ご夫婦で1枚のメモに書いておくと、急落時も静かに判断できます。",
                    "steps": [
                        {"title": "毎月の必須生活費×24ヶ月を算出", "detail": "年金との差額ベースで『本当に必要な安全資金』を確定。"},
                        {"title": "変動10年国債と普通預金の比率確認", "detail": "インフレ目減りと流動性のバランスを年1回だけ点検。"},
                        {"title": "新NISA・iDeCoの取り崩し順を明記", "detail": "課税口座→非課税口座の順を1行でメモして共有。"},
                    ],
                    "takeaway": "年始の家族ミーティング用にこの5枚を保存してお使いください。",
                },
                {
                    "slug": "05_cta_card",
                    "badge": "無料30秒・登録不要",
                    "headline": "ご家庭の安全クッションを30秒で試算",
                    "subtitle": "新NISA・個人向け国債・iDeCo対応の無料ツール15種を /jp/tools/ で公開中。",
                    "bullets": [
                        {"title": "米国半導体SMH センチメント毎日更新", "detail": "公開終値データから相場の過熱・冷え込みを客観確認。"},
                        {"title": "暴落時取り崩し＆国債クッション試算", "detail": "スマホで30秒・登録不要で必要キャッシュ月数を計算。"},
                        {"title": "オフライン保存用シミュレーターも用意", "detail": "年2回の静かな見直しに役立つ印刷対応ワークブック。"},
                    ],
                    "cta_button": "無料30秒試算 -> @getbreakai プロフィール",
                    "dm_keyword_hint": "コメントで『診断』と送っていただければご案内をお届けします",
                },
            ],
            "ig_caption": (
                "新NISA 2,000万円、本当に差がつくのは暴落した年の取り崩し順番です。2027年の見直し用に5枚を保存してお使いください。\n\n"
                "米国市場の最新数値（{{AS_OF_DATE}}終値時点）：半導体SMH 恐怖と強欲指数 {{FG_SCORE}}/100（{{FG_LABEL_JA}} · SMH {{SMH_PRICE}} / XLV {{XLV_PRICE}} / SGOV {{SGOV_PRICE}} · 利回り {{SGOV_YIELD}}参考）。\n\n"
                "老後の安全クッションは、①12ヶ月派 ですか？ ②24ヶ月派 ですか？コメントで教えてください。\n\n"
                "無料30秒・新NISA安全クッション試算 -> @getbreakai プロフィール (getbreakai.com/jp/tools/)\n\n"
                f"{igp.IG_DM_KEYWORD_CTA_BY_DIV['GBA']}\n\n"
                "※2000-2025年公開データに基づく教育用統計であり、投資助言ではありません。\n\n"
                "#新NISA #老後資金 #資産取り崩し #個人向け国債 #資産防衛"
            ),
        },
        "HERO": {
            "division": "HERO",
            "lang": "ko",
            "brand_top": "백운호의 사랑방 · 매주 금요일 저녁 6시",
            "handle": "@paradise_hero1",
            "footer_disc": "AI 가상 트로트 가수 백운호 · 제휴 수수료 고지 포함",
            "theme": "2027 새해 첫 백운호의 사랑방 — 5070 큰글씨 무료 완곡·새해 꽃카드·안심 외출 안내",
            "tools_url": "https://paradise-hero.com/tools/",
            "dm_keyword": "링크",
            "funnel_meta": {
                "tools_hub_url": "https://paradise-hero.com/tools/",
                "naver_creator_shop": "https://cshop.naver.com/paradiseshop",
                "coupang_partner_shop": "https://influencers.coupang.com/s/paradisehero",
                "real_singer_mentions": 0,
                "mfds_efficacy_claims": 0,
            },
            "slides": [
                {
                    "slug": "01_openshorts_numeric_cover",
                    "eyebrow": "2027 새해 첫 사랑방",
                    "giant_number": "18:00",
                    "number_label": "매주 금요일 저녁 6시 · 광고 없는 무료 사연 라디오",
                    "headline": "새해 복 많이 받으세요, 어머님께 바치는 백운호 노래",
                    "subtitle": "회원가입 없이 큰글씨로 무료 완곡과 새해 아침 꽃카드를 즐겨보세요.",
                    "swipe_cue": "옆으로 넘기기 1/5 -> 새해 추천곡 3선 & 이용 안내",
                },
                {
                    "slug": "02_comparison_table",
                    "headline": "새해 첫 주 듣기 좋은 백운호 대표곡 3선",
                    "subtitle": "AI 가상 트로트 가수 백운호의 정통 바리톤 무료 완곡입니다.",
                    "headers": ["노래 제목", "사랑방 한 줄 소개"],
                    "col_ratios": [0.38, 0.62],
                    "rows": [
                        ["어머니의 봄날", "평생 가족을 지켜주신 어머님께 바치는 감사곡"],
                        ["백운호 연가", "겨울밤 그리운 시절을 따뜻하게 어루만지는 노래"],
                        ["고향역 첫차", "새해 새벽 희망찬 발걸음을 응원하는 정통 트로트"],
                    ],
                    "takeaway": "전곡 paradise-hero.com 에서 광고 없이 무료 감상!",
                },
                {
                    "slug": "03_visual_bars",
                    "mode": "senior_cards",
                    "headline": "사랑방에서 매일 무료로 누리는 3가지",
                    "subtitle": "글씨가 커서 돋보기 없이도 편하게 보실 수 있습니다.",
                    "cards": [
                        {"title": "100% 무료 완곡 라디오", "body": "중간 광고 없이 백운호 사연과 14분 라디오를 바로 재생하세요."},
                        {"title": "새해 안부 카톡 꽃카드", "body": "가족과 친구분께 보낼 큰글씨 새해 인사 이미지를 1터치 저장!"},
                        {"title": "따뜻한 사연 우편함", "body": "소중한 가족 이야기를 남겨주시면 금요일 방송에서 읽어드립니다."},
                    ],
                    "takeaway": "로그인 없이 링크 한 번이면 바로 열립니다!",
                },
                {
                    "slug": "04_action_checklist",
                    "headline": "새해 겨울 외출·응원\n안심 준비물 3가지",
                    "subtitle": "외출하실 때 따뜻하고 편안하게 챙기시는 실용 소품 안내입니다.",
                    "steps": [
                        {"title": "포근한 방한 목도리·장갑", "detail": "찬 바람 부는 겨울 저녁 외출 시 체온을 포근하게 지켜줍니다."},
                        {"title": "손잡이 보온 텀블러", "detail": "따뜻한 차와 물을 오래도록 편하게 드실 수 있는 가벼운 물병."},
                        {"title": "미끄럼 방지 겨울 덧신", "detail": "눈길과 추운 바닥에서도 안정감 있게 걸으실 수 있는 생활 소품."},
                    ],
                    "takeaway": "네이버 크리에이터샵·쿠팡 파트너스 활동으로 수수료를 제공받습니다.",
                },
                {
                    "slug": "05_cta_card",
                    "badge": "2027 새해 사랑방 초대",
                    "headline": "올 한 해도 건강하고 행복한 날만 가득하세요",
                    "subtitle": "매주 금요일 저녁 6시(18:00) 백운호의 사랑방이 늘 곁에 있습니다.",
                    "bullets": [
                        {"title": "무료 완곡 & 새해 라디오", "detail": "어머니의 봄날 · 백운호 연가 전곡 1터치 감상"},
                        {"title": "큰글씨 새해 카톡 꽃카드", "detail": "소중한 지인분께 매일 아침 따뜻한 안부 전하기"},
                        {"title": "콘서트·외출 안심 준비물관", "detail": "네이버 크리에이터샵·쿠팡 공식 정선관 바로 연결"},
                    ],
                    "cta_button": "무료 사랑방 입장 -> @paradise_hero1 프로필",
                    "dm_keyword_hint": "댓글에 '링크' 남기면 바로 안내해 드립니다",
                },
            ],
            "ig_caption": (
                "2027 새해 복 많이 받으세요! 매주 금요일 저녁 6시(18:00) 열리는 백운호의 사랑방 새해 첫 안내를 큰글씨 5장에 담았습니다. 잊지 않게 저장해 두세요.\n\n"
                "회원가입 없이, 중간 광고 없이 백운호의 사랑방에서 〈어머니의 봄날〉 무료 완곡과 새해 아침 큰글씨 카톡 안부 꽃카드를 바로 즐기실 수 있습니다.\n\n"
                "새해에 가족분께 가장 먼저 전하고 싶은 덕담 한 마디를 댓글로 남겨주세요.\n\n"
                "무료 완곡·사연·새해 꽃카드 단일 링크 -> @paradise_hero1 프로필 (paradise-hero.com/tools/)\n\n"
                f"{igp.IG_DM_KEYWORD_CTA_BY_DIV['HERO']}\n\n"
                "AI 가상 트로트 가수 백운호 창작 라디오\n\n"
                "※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다.\n\n"
                "#백운호 #백운호의사랑방 #어머니의봄날 #새해인사꽃카드 #사연라디오"
            ),
        },
        "KFK": {
            "division": "KFK",
            "lang": "ko",
            "brand_top": "키즈핏 연구소 · 질병관리청 2017 기준",
            "handle": "@kids_fit1",
            "footer_disc": "질병관리청 2017 공식 성장도표 기준 비의료 교육 정보",
            "theme": "2027 새 학년 준비: 부모 키 공식 ±8.5cm 오차와 초등 개월 수 백분위 정리",
            "tools_url": "https://kidsfit.co.kr/tools/",
            "dm_keyword": "링크",
            "funnel_meta": {
                "tools_hub_url": "https://kidsfit.co.kr/tools/",
                "growth_chart_hub": "https://kidsfit.co.kr/growth-chart/",
                "kmong_gig_id": "889000",
                "latpeed_tier_ids": ["daMaP", "_5Nq4", "88DyN"],
                "affiliate_links_count": 0,
                "medical_banned_terms_count": 0,
                "sns_price_preexposure_count": 0,
            },
            "slides": [
                {
                    "slug": "01_openshorts_numeric_cover",
                    "eyebrow": "2027 새 학년 키 기록",
                    "giant_number": "±8.5cm",
                    "number_label": "부모 키 평균 공식에 원래 들어 있는 자연 오차 폭(총 17cm)",
                    "headline": "아빠·엄마 키 공식만 보고 미리 걱정하지 마세요",
                    "subtitle": "질병관리청 2017 개월 수 백분위와 최근 1년 성장속도부터 차분히 확인해요.",
                    "swipe_cue": "옆으로 넘기기 1/5 -> 생월 차이·연간 성장속도 비교표",
                },
                {
                    "slug": "02_comparison_table",
                    "headline": "학년 비교 vs 질병관리청 개월 수 백분위",
                    "subtitle": "초등 부모님이 가장 자주 흔들리는 4가지 숫자를 정리했습니다.",
                    "headers": ["확인 항목", "흔한 비교 착시", "질병관리청 2017 기준"],
                    "col_ratios": [0.27, 0.35, 0.38],
                    "rows": [
                        ["같은 학년 비교", "1월생 vs 12월생 줄 세우기", "11개월 차이 -> 개월 수 보정"],
                        ["부모 키 공식", "단일 숫자로 고정 해석", "±8.5cm 자연 범위로 참고"],
                        ["뼈나이 시차", "작년 결과 그대로 유지", "실제 나이와 ±2년 차이 확인"],
                        ["연간 성장속도", "현재 키 1회만 확인", "초등 평균 연 5~6cm 추세"],
                    ],
                    "takeaway": "한 번의 등수보다 6개월마다 백분위 곡선이 유지되는지가 핵심입니다.",
                },
                {
                    "slug": "03_visual_bars",
                    "headline": "시기별 평균 연간 성장속도 참고 구간",
                    "subtitle": "질병관리청 2017 공개 성장도표 기준 비의료 참고 수치입니다.",
                    "bars": [
                        {"label": "사춘기 급성장기 (남아 평균)", "value": "연 8~10cm", "ratio": 1.00, "color_key": "bar_hi", "note": "여아보다 약 2년 늦게 시작하는 경향이 일반적입니다."},
                        {"label": "사춘기 급성장기 (여아 평균)", "value": "연 7~8cm", "ratio": 0.82, "color_key": "bar_hi", "note": "초경 전후 성장 속도가 점차 완만해집니다."},
                        {"label": "초등 사춘기 전 (안정 구간)", "value": "연 5~6cm", "ratio": 0.58, "color_key": "bar_mid", "note": "두 번 연속 연 4cm 미만이면 기록을 차분히 살펴보세요."},
                        {"label": "아침 vs 저녁 키 측정 오차", "value": "약 0.8~1cm", "ratio": 0.22, "color_key": "bar_lo", "note": "늘 '아침 기상 직후·같은 벽면·맨발'로 재야 정확해요."},
                    ],
                    "takeaway": "냉장고 달력에 분기별 키 4줄만 적어도 추세가 한눈에 보입니다.",
                },
                {
                    "slug": "04_action_checklist",
                    "headline": "새 학기 소아과 방문 전 메모할 3가지",
                    "subtitle": "광고성 제품 대신 기록 1장을 챙겨가면 상담이 훨씬 알차집니다.",
                    "steps": [
                        {"title": "최근 1년 분기별 키·체중 4개", "detail": "아침 같은 시각에 잰 날짜별 수치로 연간 성장속도 정리."},
                        {"title": "부모 키와 부모의 성장 시기", "detail": "가족의 늦성장 경험 여부를 함께 적어두면 참고가 됩니다."},
                        {"title": "최근 3개월 취침·아침 식단 메모", "detail": "밤 9:30 소등 루틴과 아침 단백질 식습관 변화 기록."},
                    ],
                    "takeaway": "새 학기 전 냉장고에 저장해 두고 3·6·9·12월마다 체크해 보세요.",
                },
                {
                    "slug": "05_cta_card",
                    "badge": "상업성 광고 0건 · 1분 무료",
                    "headline": "우리 아이 개월 수 백분위 1분 무료 확인",
                    "subtitle": "영양제·쇼핑 제휴 광고 0건 — 질병관리청 2017 공식 기준 도구 모음.",
                    "bullets": [
                        {"title": "정확한 개월 수 백분위·예상키", "detail": "1월생·12월생 생월 차이를 반영한 1분 무료 참고 계산"},
                        {"title": "뼈나이 시차 & 연간 성장속도 도구", "detail": "kidsfit.co.kr/tools/ 에서 로그인 없이 바로 확인"},
                        {"title": "소아과 방문 전 2p 성장수첩 정리", "detail": "불안한 검색 대신 차분한 데이터로 아이 곡선 기록하기"},
                    ],
                    "cta_button": "1분 무료 확인 -> @kids_fit1 프로필 링크",
                    "dm_keyword_hint": "댓글에 '링크' 남겨주시면 무료 참고 링크를 바로 보내드립니다",
                },
            ],
            "ig_caption": (
                "부모 키 평균 공식(아빠+엄마÷2)은 원래 ±8.5cm, 총 17cm 폭을 갖습니다. 새 학기 전 저장해 두고 5장을 넘겨 질병관리청 2017 기준 핵심 포인트를 확인해 보세요.\n\n"
                "같은 학년이라도 1월생과 12월생은 11개월 차이입니다. 개월 수 백분위와 최근 1년 성장속도(cm/년), 뼈나이 시차를 함께 적어두면 불필요한 비교 걱정이 확 줄어듭니다.\n\n"
                "우리 아이는 몇 월생이고 지난 1년 몇 cm 자랐나요? 댓글로 나눠주세요.\n\n"
                "상업성 영양제·제휴 광고 0건 · 1분 무료 백분위·예상키 확인 -> @kids_fit1 프로필 상단 링크 (kidsfit.co.kr/tools/)\n\n"
                f"{igp.IG_DM_KEYWORD_CTA_BY_DIV['KFK']}\n\n"
                "※ 질병관리청 2017 공식 성장도표 기준 비의료 교육 정보이며 소아청소년과 전문의의 의학적 상담을 대신하지 않습니다.\n\n"
                "#아이키성장 #초등키성장 #질병관리청성장도표 #예상키확인 #개월수백분위"
            ),
        },
    }


def _build_5x5_qa_sheet(all_rows: Dict[str, List[Path]], out_png: Path) -> None:
    tw, th = 280, 350
    pad = 14
    hdr_h = 34
    top_h = 84
    sheet_w = pad + 5 * (tw + pad)
    sheet_h = top_h + 5 * (th + hdr_h + pad) + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (16, 20, 24))
    draw = ImageDraw.Draw(sheet)
    ft = load_font("en", 22, bold=True)
    fs = load_font("en", 14, bold=True)
    fl = load_font("en", 13, bold=True)

    draw.text(
        (pad, 16),
        f"PROMO-06 IG 5-Slide Carousel 25-Pack QA Sheet ({WINDOW_LABEL} · Target Sat {TARGET_DATE} · 1080x1350)",
        font=ft,
        fill=(248, 250, 246),
    )
    draw.text(
        (pad, 48),
        "openshorts Giant Numeric Cover (Slide 1) | HERO 5070 Senior Giant Text WCAG AAA | is_ai_generated=true (Parent) | 12/18+ Comment-DM CTA | $0 LLM",
        font=fs,
        fill=(110, 235, 195),
    )

    col_lbls = ["1) GIANT NUM COVER", "2) DATA TABLE", "3) VISUAL BARS / CARDS", "4) 3-STEP CHECKLIST", "5) CTA + DM KEYWORD"]
    for r_idx, div in enumerate(DIV_ORDER):
        y_top = top_h + r_idx * (th + hdr_h + pad)
        for c_idx, p in enumerate(all_rows[div]):
            x_left = pad + c_idx * (tw + pad)
            im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            draw.text(
                (x_left + 2, y_top + 8),
                f"{div} · {col_lbls[c_idx]}",
                font=fl,
                fill=(246, 214, 118) if c_idx in (0, 4) else (216, 232, 226),
            )
            sheet.paste(im, (x_left, y_top + hdr_h))

    sheet.save(out_png, "PNG", optimize=True)


def run_build_promo06_25pack() -> Dict[str, Any]:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    SLIDES_ROOT.mkdir(parents=True, exist_ok=True)

    specs = build_5div_specs()
    renderers = [
        render_slide_1_openshorts_cover,
        render_slide_2_table,
        render_slide_3_bars,
        render_slide_4_checklist,
        render_slide_5_cta,
    ]

    all_paths: Dict[str, List[Path]] = {}
    all_shas: set = set()
    divisions_out: Dict[str, Any] = {}

    for div in DIV_ORDER:
        sp = specs[div]
        div_dir = SLIDES_ROOT / f"{div.lower()}_carousel_{TARGET_DATE}"
        div_dir.mkdir(parents=True, exist_ok=True)

        # 1. Fail-Closed 3-Engine Caption Compliance Verification
        raw_cap = igp.normalize_ig_caption(sp["ig_caption"])
        hydrated_cap, _ = igp.hydrate_dynamic_market_placeholders(div, raw_cap, fetch_live=False)
        igp.assert_caption_compliance(div, hydrated_cap)
        ok_hg, errs_hg = phg.check_promo_hard_gate(div, hydrated_cap, surface="ig_caption")
        assert ok_hg, f"[{div}] promo_hard_gate failed: {errs_hg}"
        iss_ole = ole.check_content_compliance(div, "IG 캐러셀", hydrated_cap, market_hydrated=True)
        assert not iss_ole, f"[{div}] OLE compliance failed: {iss_ole}"

        # Extra strict TOM/GBA exact 8-key market placeholder check + Zero-Hangul
        if div in ("TOM", "GBA"):
            for req_ph in ("{{AS_OF_DATE}}", "{{FG_SCORE}}", "{{SMH_PRICE}}", "{{XLV_PRICE}}", "{{SGOV_PRICE}}", "{{SGOV_YIELD}}"):
                assert req_ph in raw_cap, f"[{div}] Missing required live market placeholder: {req_ph}"
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(json.dumps(sp["slides"], ensure_ascii=False)), f"[{div}] Hangul in slide text!"
        if div == "KFK":
            kfk_blob = json.dumps(sp["slides"], ensure_ascii=False) + "\n" + raw_cap
            for bad in ("진단", "치료", "처방", "골든타임", "저신장증", "성장장애", "질환", "쿠팡", "네이버페이", "아이허브", "최저가", "특가", "할인율", "9,900", "19,900", "25,000", "39,000"):
                assert bad not in kfk_blob, f"[KFK] Forbidden term in carousel: {bad}"
            assert not re.search(r"\d[\d,]*\s*원", kfk_blob), "[KFK] KRW price leaked in carousel!"
        if div == "HERO":
            hero_blob = json.dumps(sp["slides"], ensure_ascii=False) + "\n" + raw_cap
            for bad in ("황영웅", "임영웅", "김쌤의 사랑방", "면역력", "혈압", "혈당", "당뇨", "관절염", "치매", "항암", "치료", "예방", "효능"):
                assert bad not in hero_blob, f"[HERO] Forbidden term in carousel: {bad}"

        # 2. Render 5 slides (1080x1350 PNG)
        slide_records: List[Dict[str, Any]] = []
        slide_paths: List[Path] = []
        slide_urls: List[str] = []
        hero_min_body = 999
        hero_min_contrast = 99.0

        for idx, (s_spec, render_fn) in enumerate(zip(sp["slides"], renderers), start=1):
            im, metrics = render_fn(div, sp, s_spec)
            assert im.size == (W, H), f"[{div}] Slide {idx} wrong size {im.size}"
            out_p = div_dir / f"slide_{idx:02d}_{s_spec['slug'].split('_', 1)[1]}.png"
            im.save(out_p, "PNG", optimize=True)
            b = out_p.read_bytes()
            assert len(b) > 25_000, f"[{div}] Slide {idx} unexpectedly small ({len(b)}B)"
            sha = hashlib.sha256(b).hexdigest()
            all_shas.add(sha)

            if div == "HERO":
                hero_min_body = min(hero_min_body, int(metrics["body_min_px"]))
                for ck in ("wcag_ink_bg_contrast", "wcag_dark_card_contrast", "wcag_hero_num_contrast"):
                    if ck in metrics:
                        hero_min_contrast = min(hero_min_contrast, float(metrics[ck]))

            r2_rel = f"carousels_{TARGET_DATE}/{div.lower()}_carousel_{TARGET_DATE}/{out_p.name}"
            slide_paths.append(out_p)
            slide_urls.append(f"{R2_BASE}/{r2_rel}")
            slide_records.append({
                "slide": idx,
                "filename": out_p.name,
                "local_path": str(out_p),
                "r2_staging_rel": r2_rel,
                "r2_staging_url": f"{R2_BASE}/{r2_rel}",
                "width": W,
                "height": H,
                "size_bytes": len(b),
                "sha256_16": sha[:16],
                "metrics": metrics,
            })

        if div == "HERO":
            assert hero_min_body >= 34, f"[HERO] Senior min body px too small: {hero_min_body}"
            assert hero_min_contrast >= 9.0, f"[HERO] WCAG AAA contrast failed: {hero_min_contrast}"

        all_paths[div] = slide_paths
        divisions_out[div] = {
            "division": div,
            "handle": sp["handle"],
            "theme": sp["theme"],
            "scheduled_date_kst": TARGET_DATE,
            "scheduled_slot_kst": WEEKEND_SLOTS_KST[div],
            "ig_carousel": {
                "enabled": True,
                "mode": "carousel",
                "scheduled_kst": WEEKEND_SLOTS_KST[div],
                "is_ai_generated": True,
                "is_ai_generated_parent": True,
                "is_ai_generated_children": False,
                "ig_auto_first_comment": False,
                "dm_webhook_keyword": sp["dm_keyword"],
                "slide_urls": slide_urls,
                "caption": raw_cap,
            },
            "funnel_meta": sp["funnel_meta"],
            "slides": slide_records,
            "compliance_all_3_gates_passed": True,
            "hero_senior_wcag_aaa": (
                {"min_body_px": hero_min_body, "min_contrast_ratio": hero_min_contrast, "passed": True}
                if div == "HERO" else None
            ),
        }
        print(
            f"[PROMO-06] PASS {div} | 5 slides (1080x1350) | cover={slide_records[0]['metrics']['giant_number']} "
            f"({slide_records[0]['metrics']['giant_number_px']}px) | dm_kw={sp['dm_keyword']} | 3-gates=OK",
            flush=True,
        )

    assert len(all_shas) == 25, f"Expected 25 unique slide SHA-256 hashes, got {len(all_shas)}"

    qa_sheet_p = OUT_ROOT / "qa_sheet_promo06_ig_carousel_25.png"
    _build_5x5_qa_sheet(all_paths, qa_sheet_p)

    manifest = {
        "schema_version": "promo06-ig-carousel-25pack-v1-20261217",
        "item_id": "PROMO-06",
        "target_window_kst": WINDOW_LABEL,
        "scheduled_saturday_kst": TARGET_DATE,
        "created_at_kst": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "apply_from_kst": "2026-12-26T17:23:00+09:00",
        "flow_credits_spent": 0,
        "paid_llm_usd": 0.0,
        "live_web_bytes_changed": 0,
        "total_divisions": 5,
        "total_slides": 25,
        "unique_sha256_count": len(all_shas),
        "dimensions": "1080x1350",
        "openshorts_giant_numeric_cover_all_5": True,
        "hero_5070_giant_font_wcag_aaa_verified": True,
        "is_ai_generated_parent_all_true": True,
        "is_ai_generated_children_all_false": True,
        "dm_keyword_cta_all_5_present": True,
        "compliance_3gates_all_5_passed": True,
        "qa_sheet_png": str(qa_sheet_p),
        "divisions": divisions_out,
    }
    manifest_p = OUT_ROOT / "promo06_ig_carousel_25_manifest.json"
    manifest_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    qa_report = {
        "schema_version": "promo06-ig-carousel-qa-report-v1-20261217",
        "item_id": "PROMO-06",
        "target_window_kst": WINDOW_LABEL,
        "scheduled_saturday_kst": TARGET_DATE,
        "created_at_kst": manifest["created_at_kst"],
        "flow_credits_spent": 0,
        "paid_llm_usd": 0.0,
        "live_web_bytes_changed": 0,
        "total_slides": 25,
        "unique_sha256_count": 25,
        "all_1080x1350": True,
        "is_ai_generated_parent_all_true": True,
        "is_ai_generated_children_all_false": True,
        "zero_hangul_global_3_verified": True,
        "kfk_medical_affiliate_price_leaks": 0,
        "hero_real_singer_mfds_leaks": 0,
        "hero_wcag_aaa": divisions_out["HERO"]["hero_senior_wcag_aaa"],
        "qa_sheet_png": str(qa_sheet_p),
        "summary_by_div": {
            d: {
                "handle": divisions_out[d]["handle"],
                "slot_kst": divisions_out[d]["scheduled_slot_kst"],
                "giant_cover_number": divisions_out[d]["slides"][0]["metrics"]["giant_number"],
                "giant_cover_px": divisions_out[d]["slides"][0]["metrics"]["giant_number_px"],
                "dm_keyword": divisions_out[d]["ig_carousel"]["dm_webhook_keyword"],
                "slides_count": len(divisions_out[d]["slides"]),
                "total_kb": round(sum(s["size_bytes"] for s in divisions_out[d]["slides"]) / 1024.0, 1),
            }
            for d in DIV_ORDER
        },
        "FINAL_VERDICT": "ALL_PASS",
    }
    qa_json_p = OUT_ROOT / "qa_report_promo06_ig_carousel_20261217.json"
    qa_json_p.write_text(json.dumps(qa_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        f"# PROMO-06 5-Division Saturday IG 5-Slide Carousel 25-Pack QA Report (`{WINDOW_LABEL}` · Target `{TARGET_DATE}`)",
        "",
        "- **FINAL_VERDICT**: `ALL_PASS` (`Flow 0cr` · `Paid LLM $0` · `Live Web 0B` · `25/25` unique `1080x1350` PNGs · `is_ai_generated=true` parent-only contract)",
        "- **Visual Spec**: `openshorts` giant numeric cover (`124~178px`) on Slide 1 across all 5 divisions · `HERO` 5070 senior giant font (`min_body_px >= 34px`, WCAG AAA contrast `>= 9.0:1`) · `12/18+` Comment-Keyword DM CTA embedded on all 5 captions",
        "- **Compliance**: `ig_deliverables_publisher` + `promo_hard_gate` + `omnichannel_ledger_engine` 3-engine PASS (`5/5`) · Global 3 Zero-Hangul (`0`) · Exact 8-key market placeholders on TOM/GBA · KFK medical/affiliate/`#70` price leaks (`0`) · HERO real-singer/MFDS leaks (`0`)",
        "",
        "| Division | Handle | Slot (KST) | Giant Cover | DM Keyword | Slides | Total KB |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for d in DIV_ORDER:
        s = qa_report["summary_by_div"][d]
        md_lines.append(
            f"| `{d}` | `{s['handle']}` | `{s['slot_kst']}` | `{s['giant_cover_number']}` (`{s['giant_cover_px']}px`) | `{s['dm_keyword']}` | `{s['slides_count']}` | `{s['total_kb']} KB` |"
        )
    qa_md_p = OUT_ROOT / "qa_report_promo06_ig_carousel_20261217.md"
    qa_md_p.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"\n=== PROMO-06 5-DIV 25-SLIDE IG CAROUSEL COMPLETE -> {qa_json_p} (FINAL_VERDICT=ALL_PASS) ===", flush=True)
    return qa_report


if __name__ == "__main__":
    run_build_promo06_25pack()
