#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dream Company Pinterest Official RSS 2.0 XML + 1000x1500 Cream Editorial PNG Generator
- Divisions: Global 3 Divisions — 2사업부 KFG (kisfitglobal.com), 1사업부 TOM (truthofmarket.com), 3사업부 GBA (getbreakai.com/jp/)
- Strictly 1000x1500 px (2:3 vertical) Pillow infographics (Zero AI faces, Zero Hangul, Zero emojis,
  Zero medical diagnosis / Zero personalized financial advice).
- Strictly Pinterest-compliant RSS 2.0 XML (<enclosure> + <media:content width="1000" height="1500">,
  same-domain /go/pin-... links, RFC 822 pubDate, unique non-permalink GUIDs).
- CLI:
    python scripts/build_pinterest_rss_feeds.py
    python scripts/build_pinterest_rss_feeds.py --append-daily --div KFG --count 1
    python scripts/build_pinterest_rss_feeds.py --append-daily --div ALL --count 1
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from typing import Any, Dict, List, Tuple
from xml.sax.saxutils import escape as xml_escape

from PIL import Image, ImageDraw, ImageFont

def _detect_default_root() -> pathlib.Path:
    """Auto-detect HQ monorepo root vs standalone 1사업부 repo root cross-platform (Windows & Linux GHA)."""
    here = pathlib.Path(__file__).resolve()
    parent = here.parent.parent  # scripts/ -> HQ or cloud_automation/ -> 1사업부
    if (parent / "1사업부").exists() or (parent / "2사업부").exists():
        return parent
    if (parent / "cloud_automation").exists() or (parent / "frontend").exists():
        return parent
    return parent


ROOT = _detect_default_root()
CATALOG_PATH = ROOT / "data" / "pinterest_rss_catalog.json"

PIN_W, PIN_H = 1000, 1500
MAX_DAILY_PINS_PER_DIV = 5  # Standing Directive #49 STEP 1: Hard daily ceiling (3~5 pins/day cap; CLI default 1)

# Cream Editorial Palette (WCAG AAA contrast >= 7:1 on body text)
BG_CREAM = (250, 247, 242)        # #FAF7F2
SURFACE_WHITE = (255, 255, 255)   # #FFFFFF
SURFACE_SOFT = (243, 248, 245)    # #F3F8F5
FOREST_DEEP = (15, 44, 34)        # #0F2C22
FOREST_MID = (27, 67, 50)         # #1B4332
GOLD_ACCENT = (197, 160, 89)      # #C5A059
GOLD_DARK = (146, 108, 42)        # #926C2A
INK_DARK = (17, 24, 39)           # #111827
INK_BODY = (51, 65, 85)           # #334155
INK_MUTED = (75, 85, 99)          # #4B5563
BORDER_WARM = (224, 217, 204)     # #E0D9CC
BAR_TRACK = (232, 226, 215)       # #E8E2D7
SLATE_BAR = (100, 116, 139)       # #64748B
RUST_SOFT = (154, 52, 18)         # #9A3412

FONT_DIR = pathlib.Path(r"C:\Windows\Fonts")

HANGUL_RE = re.compile(r"[\uAC00-\uD7A3\u1100-\u11FF\u3130-\u318F]")
FORBIDDEN_RE = re.compile(
    r"(guaranteed return|cure|diagnose|buy now signal|clinical|t\.me/|lemonsqueezy|買いシグナル|売りシグナル|今すぐ買う|元本保証|必ず儲かる|最適)",
    re.I,
)
CJK_RE = re.compile(r"[\u3040-\u30FF\u4E00-\u9FFF]")
NO_START_PUNCT = set("。、，．・：；！？）」』】〉》％%.,:;!?)")


def load_font(style: str, size: int) -> ImageFont.FreeTypeFont:
    candidates_map = {
        "serif_bold": ["georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf"],
        "serif": ["georgia.ttf", "times.ttf", "DejaVuSerif.ttf"],
        "serif_italic": ["georgiai.ttf", "timesi.ttf", "DejaVuSerif-Italic.ttf"],
        "sans_bold": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
        "sans_semi": ["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf"],
        "sans": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"],
        "jp_bold": ["YuGothB.ttc", "meiryob.ttc", "msgothic.ttc", "NotoSansCJK-Bold.ttc"],
        "jp_reg": ["YuGothM.ttc", "meiryo.ttc", "msgothic.ttc", "NotoSansCJK-Regular.ttc"],
    }
    for fn in candidates_map.get(style, ["segoeui.ttf"]):
        p = FONT_DIR / fn
        if p.exists():
            return ImageFont.truetype(str(p), size)
        lp = pathlib.Path("/usr/share/fonts/truetype/dejavu") / fn
        if lp.exists():
            return ImageFont.truetype(str(lp), size)
        jp_linux = pathlib.Path("/usr/share/fonts/opentype/noto") / fn
        if jp_linux.exists():
            return ImageFont.truetype(str(jp_linux), size)
    return ImageFont.load_default()


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    if not text or not text.strip():
        return []
    if CJK_RE.search(text):
        # Character-aware CJK wrapping (handles Japanese without spaces, keeps ASCII tokens intact where possible)
        lines: List[str] = []
        for para in text.splitlines():
            cur = ""
            i = 0
            n = len(para)
            while i < n:
                ch = para[i]
                # Group contiguous ASCII word/number tokens so e.g. "2008年" or "SMH" doesn't split awkwardly
                if ch.isascii() and (ch.isalnum() or ch in ".-+/%"):
                    j = i + 1
                    while j < n and para[j].isascii() and (para[j].isalnum() or para[j] in ".-+/%"):
                        j += 1
                    tok = para[i:j]
                    i = j
                else:
                    tok = ch
                    i += 1
                test = cur + tok
                bbox = draw.textbbox((0, 0), test, font=font)
                if bbox[2] - bbox[0] <= max_w or not cur:
                    cur = test
                else:
                    if len(tok) == 1 and tok in NO_START_PUNCT:
                        cur += tok
                        continue
                    lines.append(cur.strip())
                    cur = tok.lstrip()
            if cur.strip():
                lines.append(cur.strip())
        return lines

    words = text.split()
    if not words:
        return []
    lines = []
    cur = words[0]
    for w in words[1:]:
        test = f"{cur} {w}"
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_w:
            cur = test
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def draw_wrapped(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int],
    max_w: int,
    line_gap: int = 10,
    align: str = "left",
) -> int:
    lines = wrap_text(draw, text, font, max_w)
    cy = y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        lw = bbox[2] - bbox[0]
        lh = bbox[3] - bbox[1]
        lx = x + (max_w - lw) // 2 if align == "center" else x
        draw.text((lx, cy), line, font=font, fill=fill)
        cy += lh + line_gap
    return cy


def draw_rounded_box(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[int, int, int, int],
    radius: int,
    fill: Tuple[int, int, int],
    outline: Tuple[int, int, int] | None = None,
    width: int = 2,
) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


# Standing Directive #52 (P1-5): High-Intent Long-Tail Pinterest Search Keywords (Zero Hangul, Zero 最適, Zero Banned Words)
LONGTAIL_SEO_KEYWORDS_BY_DIV: Dict[str, Tuple[str, ...]] = {
    "KFG": (
        "child height percentile calculator US CDC",
        "bone age X-ray cost $300 checklist",
        "kids annual growth velocity inches per year",
        "predict child adult height ft in free",
        "pediatrician checkup height questions 2-page PDF",
    ),
    "TOM": (
        "401k sequence of returns risk 2000-2025",
        "24 month SGOV Treasury bill cash buffer",
        "SMH XLV retirement drawdown comparison",
        "0.01% bank sweep cash drag calculator",
        "retiree crash recovery 17 months vs 62 months",
    ),
    "GBA": (
        "新NISA 50代 60代 暴落対策 25年データ",
        "個人向け国債 変動10年 比率 目安",
        "新NISA 狼狽売り 回避 SMH XLV 比較",
        "老後資金 取り崩し 30秒 無料確認",
        "退職金 一括投資 リスク 公開統計",
    ),
}

GOLD_CTA_FILL = (232, 198, 114)   # High-contrast warm champagne gold CTA button (#E8C672)
GOLD_CTA_BORDER = (182, 140, 56)  # Crisp architectural gold stroke


def extract_3sec_numeric_stat_hook(spec: Dict[str, Any]) -> str:
    """
    Standing Directive #52 (P1-5): Extracts a crisp Harry Dry 3-second numeric hook badge
    for mobile Pinterest thumbnails (zero fluff adjectives, concrete numbers only).
    """
    explicit = str(spec.get("stat_hook") or "").strip()
    if explicit:
        return explicit
    div = str(spec.get("div") or "").upper()
    blob = f"{spec.get('headline', '')} {spec.get('subtitle', '')}"
    if div == "KFG":
        if "$300" in blob:
            return "$300 X-RAY  |  30s FREE US CDC CHECK (FT/IN)"
        if "9:00" in blob or "9:30" in blob:
            return "9:30 PM SLEEP  |  US CDC GROWTH VELOCITY"
        if "1/2" in blob:
            return "0.5 IN ERROR  |  MORNING BAREFOOT CHECK"
        return "30s FREE  |  US CDC 2000 + 2P PARENT PDF"
    if div == "GBA":
        if "-27.8%" in blob or "27.8" in blob or "狼狽売り" in blob:
            return "25年データ  |  -27.8% vs -50.9% ・ 30秒確認"
        if "15分" in blob or "指値" in blob:
            return "寄り付き15分回避  |  指値注文4ルール"
        return "2000-2025統計  |  24ヶ月防衛×2本柱 30秒確認"
    if "72%" in blob or "50/50" in blob:
        return "50/50 -> 72% DRIFT  |  2000-2025 STUDY"
    if "9:30" in blob or "15" in blob:
        return "SKIP 9:30 AM  |  LIMIT ORDER 4 RULES"
    return "2000-2025 DATA  |  60s FREE STRESS-TEST + 2P PDF"


def enrich_rss_description_longtail(div: str, base_desc: str, idx: int = 0) -> str:
    """Appends high-intent long-tail Pinterest search terms cleanly within Pinterest's 500-char SEO cap."""
    desc = str(base_desc or "").strip()
    pool = LONGTAIL_SEO_KEYWORDS_BY_DIV.get(div.upper(), ())
    if not pool:
        return desc[:495]
    picks = [pool[idx % len(pool)], pool[(idx + 1) % len(pool)]]
    missing = [kw for kw in picks if kw.lower() not in desc.lower()]
    if not missing:
        return desc[:495]
    sep = " ｜ 関連キーワード: " if div.upper() == "GBA" else " | Topics: "
    candidate = f"{desc}{sep}{' · '.join(missing)}"
    return candidate[:495] if len(candidate) <= 495 else desc[:495]


def render_editorial_pin(spec: Dict[str, Any], out_path: pathlib.Path) -> int:
    """Render a crisp 1000x1500 cream editorial infographic PNG tailored to spec['layout']."""
    img = Image.new("RGB", (PIN_W, PIN_H), BG_CREAM)
    draw = ImageDraw.Draw(img)

    div = spec["div"]
    is_jp = div == "GBA"
    if div == "KFG":
        brand_kicker = "KISFIT Studio  |  US CDC 2000 Growth Reference"
        domain_footer = "kisfitglobal.com"
        disclaimer = "Educational US CDC growth reference for parents only; not medical advice or diagnosis."
    elif div == "GBA":
        brand_kicker = "GetBreakAI Japan  |  2000-2025年 公開ETF統計データ"
        domain_footer = "getbreakai.com/jp/"
        disclaimer = "本図解は過去の公開ETF統計に基づく教育・情報提供目的の資料であり、個別の投資助言・売買推奨ではありません。"
    else:
        brand_kicker = "Truth of Market  |  2000-2025 Historical Study"
        domain_footer = "truthofmarket.com"
        disclaimer = "Independent educational historical ETF statistics only; not personalized investment advice."

    def f(style: str, size: int) -> ImageFont.FreeTypeFont:
        if is_jp:
            jp_style = "jp_bold" if ("bold" in style or "semi" in style) else "jp_reg"
            return load_font(jp_style, size)
        return load_font(style, size)

    # Outer architectural frame + subtle gold corner accents
    draw.rectangle([28, 28, PIN_W - 28, PIN_H - 28], outline=BORDER_WARM, width=3)
    draw.rectangle([40, 40, PIN_W - 40, PIN_H - 40], outline=GOLD_ACCENT, width=1)

    # Top archival header strip (Standing Directive #52 P1-5: Larger high-contrast mobile-scannable typography!)
    f_kicker = f("sans_bold", 20)
    f_tag = f("sans_bold", 23 if is_jp else 25)
    f_h1_lg = f("serif_bold", 50 if is_jp else 62)
    f_h1_md = f("serif_bold", 44 if is_jp else 54)
    f_sub = f("sans", 23 if is_jp else 26)
    f_sec = f("sans_bold", 22)
    f_card_t = f("serif_bold", 26 if is_jp else 28)
    f_card_b = f("sans", 21 if is_jp else 23)
    f_num = f("serif_bold", 42 if is_jp else 46)
    f_small = f("sans", 19 if is_jp else 20)
    f_cta = f("sans_bold", 26 if is_jp else 28)
    f_disc = f("sans", 16 if is_jp else 17)

    # Top dark emerald editorial masthead strip (Directive #59: crisp print geometry, zero SaaS pills)
    draw_rounded_box(draw, (64, 56, PIN_W - 64, 114), radius=3, fill=FOREST_DEEP)
    kb = draw.textbbox((0, 0), brand_kicker, font=f_kicker)
    draw.text(((PIN_W - (kb[2] - kb[0])) // 2, 72), brand_kicker, font=f_kicker, fill=(245, 236, 214))

    # 3-Second High-Contrast Numeric Hook Banner (editorial box, zero bubbly pill)
    stat_hook = extract_3sec_numeric_stat_hook(spec)
    eb = draw.textbbox((0, 0), stat_hook, font=f_tag)
    if (eb[2] - eb[0]) > (PIN_W - 180):
        f_tag = f("sans_bold", 20 if is_jp else 21)
        eb = draw.textbbox((0, 0), stat_hook, font=f_tag)
    ew = min(PIN_W - 128, (eb[2] - eb[0]) + 48)
    ex0 = (PIN_W - ew) // 2
    draw_rounded_box(draw, (ex0, 130, ex0 + ew, 182), radius=4, fill=GOLD_CTA_FILL, outline=FOREST_DEEP, width=2)
    draw.text((ex0 + (ew - (eb[2] - eb[0])) // 2, 141), stat_hook, font=f_tag, fill=FOREST_DEEP)

    # Main Editorial Serif Headline (auto-fits giant 50/62px down to 44/54px only if >3 lines)
    h1_lines = wrap_text(draw, spec["headline"], f_h1_lg, PIN_W - 136)
    f_h1 = f_h1_lg if len(h1_lines) <= 3 else f_h1_md
    y = draw_wrapped(draw, 68, 198, spec["headline"], f_h1, FOREST_DEEP, PIN_W - 136, line_gap=12 if is_jp else 14, align="center")
    # Thin gold divider rule with balanced descender breathing room
    y += 12
    draw.line([(360, y), (640, y)], fill=GOLD_ACCENT, width=5)
    y += 16
    # Subtitle
    y = draw_wrapped(draw, 84, y, spec["subtitle"], f_sub, INK_BODY, PIN_W - 168, line_gap=7, align="center")
    y += 14

    # Main Visual Module Panel (y .. 1255)
    panel_top = max(y, 464)
    panel_bot = 1248
    layout = spec.get("layout", "checklist")

    if layout == "checklist":
        items = spec["items"]
        n = len(items)
        avail_h = panel_bot - panel_top
        gap = 12 if n >= 6 else 14
        card_h = min(146, (avail_h - gap * (n - 1)) // n)
        cy = panel_top
        for idx, it in enumerate(items, 1):
            draw_rounded_box(draw, (70, cy, PIN_W - 70, cy + card_h), radius=14, fill=SURFACE_WHITE, outline=BORDER_WARM, width=2)
            # Number medallion
            mx, my = 96, cy + (card_h - 54) // 2
            draw_rounded_box(draw, (mx, my, mx + 54, my + 54), radius=27, fill=FOREST_MID)
            num_s = f"{idx:02d}"
            nb = draw.textbbox((0, 0), num_s, font=f_sec)
            draw.text((mx + (54 - (nb[2] - nb[0])) // 2, my + 13), num_s, font=f_sec, fill=(255, 255, 255))
            # Title & detail
            tx = 170
            tw = PIN_W - 70 - tx - 22
            f_it_t = f("serif_bold", (22 if n <= 5 else 19) if is_jp else (25 if n <= 5 else 21))
            f_it_b = f("sans", (19 if n <= 5 else 17) if is_jp else (21 if n <= 5 else 18))
            t_y = cy + (16 if n <= 5 else 9)
            after_t = draw_wrapped(draw, tx, t_y, it["title"], f_it_t, FOREST_DEEP, tw, line_gap=4)
            draw_wrapped(draw, tx, after_t + 3, it["detail"], f_it_b, INK_BODY, tw, line_gap=4)
            cy += card_h + gap

    elif layout == "bars":
        # Top summary metric strip (3 KPI tiles)
        kpis = spec.get("kpis", [])
        if kpis:
            kw = (PIN_W - 140 - 24) // 3
            for i, kp in enumerate(kpis[:3]):
                kx0 = 70 + i * (kw + 12)
                is_hi = i == 0
                bg_c = FOREST_DEEP if is_hi else SURFACE_WHITE
                fg_n = (245, 226, 175) if is_hi else FOREST_DEEP
                fg_l = (226, 240, 232) if is_hi else INK_MUTED
                draw_rounded_box(draw, (kx0, panel_top, kx0 + kw, panel_top + 146), radius=14, fill=bg_c, outline=FOREST_MID if is_hi else BORDER_WARM, width=2)
                vb = draw.textbbox((0, 0), kp["val"], font=f_num)
                draw.text((kx0 + (kw - (vb[2] - vb[0])) // 2, panel_top + 24), kp["val"], font=f_num, fill=fg_n)
                draw_wrapped(draw, kx0 + 14, panel_top + 86, kp["label"], f_small, fg_l, kw - 28, line_gap=4, align="center")
            chart_top = panel_top + 174
        else:
            chart_top = panel_top

        # Card with horizontal comparative bars
        draw_rounded_box(draw, (70, chart_top, PIN_W - 70, panel_bot), radius=16, fill=SURFACE_WHITE, outline=BORDER_WARM, width=2)
        draw.text((100, chart_top + 24), spec.get("chart_title", "REFERENCE COMPARISON"), font=f_sec, fill=GOLD_DARK)
        bars = spec["bars"]
        by = chart_top + 74
        step_h = (panel_bot - by - 36) // max(1, len(bars))
        bar_max_w = PIN_W - 220
        f_bar_lbl = f("sans_bold", 21 if is_jp else 24)
        f_bar_note = f("sans", 17 if is_jp else 19)
        for b in bars:
            label = b["label"]
            val_txt = b["val_text"]
            pct = max(0.08, min(1.0, float(b["pct"])))
            color = FOREST_MID if b.get("highlight") else (RUST_SOFT if b.get("warn") else SLATE_BAR)
            draw.text((100, by), label, font=f_bar_lbl, fill=INK_DARK)
            vb = draw.textbbox((0, 0), val_txt, font=f_bar_lbl)
            draw.text((PIN_W - 100 - (vb[2] - vb[0]), by), val_txt, font=f_bar_lbl, fill=color)
            bar_y = by + 38
            draw_rounded_box(draw, (100, bar_y, 100 + bar_max_w, bar_y + 34), radius=10, fill=BAR_TRACK)
            fill_w = max(36, int(bar_max_w * pct))
            draw_rounded_box(draw, (100, bar_y, 100 + fill_w, bar_y + 34), radius=10, fill=color)
            if b.get("note"):
                draw.text((100, bar_y + 42), b["note"], font=f_bar_note, fill=INK_MUTED)
            by += step_h

    elif layout == "matrix":
        # 2-column x 3-row structured visual grid
        cells = spec["cells"]
        cols = 2
        rows = math.ceil(len(cells) / 2)
        gap_x, gap_y = 20, 20
        cw = (PIN_W - 140 - gap_x) // 2
        ch = (panel_bot - panel_top - gap_y * (rows - 1)) // rows
        f_m_tag = f("sans_bold", 18 if is_jp else 19)
        f_m_t = f("serif_bold", 23 if is_jp else 27)
        f_m_d = f("sans", 19 if is_jp else 21)
        for idx, cell in enumerate(cells):
            r = idx // cols
            c = idx % cols
            x0 = 70 + c * (cw + gap_x)
            y0 = panel_top + r * (ch + gap_y)
            is_hi = bool(cell.get("highlight"))
            draw_rounded_box(
                draw,
                (x0, y0, x0 + cw, y0 + ch),
                radius=4,
                fill=SURFACE_SOFT if is_hi else SURFACE_WHITE,
                outline=FOREST_MID if is_hi else BORDER_WARM,
                width=2,
            )
            tag = cell["tag"]
            draw.text((x0 + 22, y0 + 18), tag, font=f_m_tag, fill=GOLD_DARK)
            y_cur = draw_wrapped(draw, x0 + 22, y0 + 48, cell["title"], f_m_t, FOREST_DEEP, cw - 44, line_gap=5)
            draw_wrapped(draw, x0 + 22, y_cur + 6, cell["detail"], f_m_d, INK_BODY, cw - 44, line_gap=5)

    elif layout == "gauge":
        # Top visual diagram frame (editorial hairline border) + 3 structured callout rows below
        diag_h = 355
        draw_rounded_box(draw, (70, panel_top, PIN_W - 70, panel_top + diag_h), radius=4, fill=SURFACE_WHITE, outline=BORDER_WARM, width=2)
        g_kind = spec.get("gauge_kind", "semicircle")
        if g_kind == "semicircle":
            cx, cy_arc, rad = PIN_W // 2, panel_top + 265, 195
            zones = [
                (180, 216, (185, 28, 28), "0-24\nExtreme Fear"),
                (216, 252, (217, 119, 6), "25-44\nFear"),
                (252, 288, (100, 116, 139), "45-55\nNeutral"),
                (288, 324, (21, 128, 61), "56-75\nGreed"),
                (324, 360, (15, 44, 34), "76-100\nExt. Greed"),
            ]
            bbox_arc = [cx - rad, cy_arc - rad, cx + rad, cy_arc + rad]
            for a0, a1, col, _lbl in zones:
                draw.arc(bbox_arc, start=a0, end=a1, fill=col, width=38)
            c_txt = spec.get("gauge_center", "0 - 100")
            f_gc = f("serif_bold", 44 if is_jp else 48)
            cb = draw.textbbox((0, 0), c_txt, font=f_gc)
            draw.text((cx - (cb[2] - cb[0]) // 2, cy_arc - 72), c_txt, font=f_gc, fill=FOREST_DEEP)
            sub_g = spec.get("gauge_sub", "7 Objective Public ETF Structure Indicators")
            f_gs = f("sans_bold", 20 if is_jp else 21)
            sb = draw.textbbox((0, 0), sub_g, font=f_gs)
            draw.text((cx - (sb[2] - sb[0]) // 2, cy_arc + 20), sub_g, font=f_gs, fill=INK_BODY)
        else:
            gx0, gy0, gx1, gy1 = 125, panel_top + 48, PIN_W - 125, panel_top + diag_h - 62
            draw.line([(gx0, gy1), (gx1, gy1)], fill=INK_MUTED, width=3)
            draw.line([(gx0, gy0), (gx0, gy1)], fill=INK_MUTED, width=3)
            for frac in (0.25, 0.5, 0.75):
                gy = int(gy1 - (gy1 - gy0) * frac)
                draw.line([(gx0, gy), (gx1, gy)], fill=BAR_TRACK, width=2)
            curves = [
                (0.88, GOLD_ACCENT, "90th"),
                (0.62, FOREST_DEEP, "50th"),
                (0.36, SLATE_BAR, "10th"),
            ]
            for scale, col, lbl in curves:
                pts = []
                for step in range(9):
                    t = step / 8.0
                    px = int(gx0 + (gx1 - gx0) * t)
                    py = int(gy1 - (gy1 - gy0) * (0.14 + scale * (0.22 + 0.68 * (t ** 0.85))))
                    pts.append((px, py))
                draw.line(pts, fill=col, width=6 if col == FOREST_DEEP else 4)
                draw.text((pts[-1][0] + 10, pts[-1][1] - 12), lbl, font=f("sans_bold", 19), fill=col)
            diag_cap = spec.get("gauge_sub", "Exact Age-in-Days Curve + Mid-Parental Range (+/- 3.5 in)")
            f_dc = f("sans_bold", 20 if is_jp else 21)
            dcb = draw.textbbox((0, 0), diag_cap, font=f_dc)
            draw.text(((PIN_W - (dcb[2] - dcb[0])) // 2, gy1 + 18), diag_cap, font=f_dc, fill=FOREST_DEEP)

        # 3 insight cards below diagram
        cards = spec["items"][:3]
        cy = panel_top + diag_h + 22
        gap = 16
        ch = (panel_bot - cy - gap * (len(cards) - 1)) // max(1, len(cards))
        f_gt = f("serif_bold", 23 if is_jp else 26)
        f_gb = f("sans", 20 if is_jp else 22)
        for idx, it in enumerate(cards, 1):
            draw_rounded_box(draw, (70, cy, PIN_W - 70, cy + ch), radius=14, fill=SURFACE_WHITE, outline=BORDER_WARM, width=2)
            draw.rectangle([70, cy, 84, cy + ch], fill=GOLD_ACCENT if idx == 2 else FOREST_MID)
            after_t = draw_wrapped(draw, 106, cy + 16, it["title"], f_gt, FOREST_DEEP, PIN_W - 200, line_gap=4)
            draw_wrapped(draw, 106, after_t + 4, it["detail"], f_gb, INK_BODY, PIN_W - 200, line_gap=4)
            cy += ch + gap

    # Bottom High-Contrast Champagne-Gold CTA Footer Band (1268 .. 1378 — tap-magnet contrast!)
    draw_rounded_box(draw, (64, 1268, PIN_W - 64, 1378), radius=16, fill=FOREST_DEEP)
    draw_rounded_box(draw, (76, 1278, PIN_W - 76, 1368), radius=12, fill=GOLD_CTA_FILL, outline=GOLD_CTA_BORDER, width=2)
    cta_line = f"{spec['cta_text']}  →  {domain_footer}" if is_jp else f"{spec['cta_text']}  ->  {domain_footer}"
    cb = draw.textbbox((0, 0), cta_line, font=f_cta)
    if (cb[2] - cb[0]) > (PIN_W - 184):
        f_cta = f("sans_bold", 21 if is_jp else 23)
        cb = draw.textbbox((0, 0), cta_line, font=f_cta)
    draw.text(((PIN_W - (cb[2] - cb[0])) // 2, 1308), cta_line, font=f_cta, fill=FOREST_DEEP)

    # Crisp educational disclaimer
    draw_wrapped(draw, 72, 1392, disclaimer, f_disc, INK_MUTED, PIN_W - 144, line_gap=4, align="center")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return out_path.stat().st_size


# =============================================================================
# Initial 6 KFG + 6 TOM Bootstrap Pin Specifications (Zero-Hangul, 0 Emojis)
# =============================================================================
INITIAL_CATALOG: Dict[str, List[Dict[str, Any]]] = {
    "KFG": [
        {
            "id": "kfg-pin-01",
            "filename": "kfg-pin-01.png",
            "slug": "pin-cdc-percentile",
            "eyebrow": "US CDC 2000 Reference Guide",
            "headline": "US CDC 2000 Height Percentile & Mid-Parental Range Guide",
            "subtitle": "Why two 10-year-olds born 8 months apart sit on different CDC height lines - and how family range works.",
            "layout": "gauge",
            "gauge_kind": "cdc_curve",
            "gauge_sub": "Exact Age-in-Days Percentile + Family Midpoint (+/- 3.5 in)",
            "items": [
                {"title": "1. Measure Exact Age in Months & Days", "detail": "Annual school-grade comparisons blur 9-11 months of natural height growth."},
                {"title": "2. Calculate Your Mid-Parental Range", "detail": "Boys: (Dad + Mom + 5 in) / 2. Girls: (Dad + Mom - 5 in) / 2, with a natural +/- 3.5 in band."},
                {"title": "3. Track the Curve, Not One Single Day", "detail": "Steady tracking along the same percentile line matters more than one afternoon check."},
            ],
            "cta_text": "Free 30s US CDC Percentile Calculator",
            "rss_title": "US CDC 2000 Height Percentile & Mid-Parental Range Guide for Parents",
            "rss_description": "Learn how exact age-in-days US CDC 2000 height percentiles work alongside your family mid-parental height range (+/- 3.5 inches). Compare standing height against official public charts without noisy supplement ads and preview our printable 2-page reference guide. Strictly educational reference for adult parents; not medical advice or diagnosis.",
        },
        {
            "id": "kfg-pin-02",
            "filename": "kfg-pin-02.png",
            "slug": "pin-7-habits",
            "eyebrow": "Daily Childhood Growth Habits",
            "headline": "7 Daily Sleep, Nutrition & Posture Habits for Steady Growth",
            "subtitle": "Calm, evidence-based evening and daytime routines parents can build at home without commercial supplements.",
            "layout": "checklist",
            "items": [
                {"title": "Lights Out Before 9:30 PM on School Nights", "detail": "Deep slow-wave sleep early in the night aligns with peak natural growth hormone pulses."},
                {"title": "Screens Off 45 Minutes Before Bed", "detail": "Protects calm melatonin onset and reduces restless tossing after bedtime."},
                {"title": "Balanced Dinner Protein + Calcium Pairing", "detail": "Pair lean protein (eggs, fish, poultry, tofu) with whole-food calcium and Vitamin D3."},
                {"title": "Skip Sugary Late-Night Snacks", "detail": "Spikes in late-evening insulin can compete with overnight deep-sleep recovery."},
                {"title": "20 Minutes of Daily Vertical Play", "detail": "Jump rope, basketball, soccer, or outdoor running provide healthy mechanical bone loading."},
                {"title": "Upright Desk & Backpack Posture", "detail": "Keep screens at eye level and stretch tight hamstrings and upper-back muscles nightly."},
                {"title": "Quiet Nasal Breathing Overnight", "detail": "Address stuffy noses early so sleep stays deep, restorative, and uninterrupted."},
            ],
            "cta_text": "Get Your Free 30-Day Printable Checklist",
            "rss_title": "7 Daily Sleep, Nutrition and Posture Habits for Steady Childhood Growth",
            "rss_description": "Build calm, realistic home routines covering pre-9:30 PM bedtime rhythm, dinner protein and calcium balance, 20 minutes of outdoor jumping play, upright desk posture, and restful nasal breathing. Practical printable checklist based on public pediatric wellness guidelines. Educational reference for parents only; not medical advice.",
        },
        {
            "id": "kfg-pin-03",
            "filename": "kfg-pin-03.png",
            "slug": "pin-bone-age",
            "eyebrow": "Pediatric Visit Preparation",
            "headline": "Understanding Bone-Age X-Ray Delta-t Before Your Visit",
            "subtitle": "Why a wrist bone-age reading taken 6 to 12 months ago must be time-adjusted before reading today's growth runway.",
            "layout": "gauge",
            "gauge_kind": "cdc_curve",
            "gauge_sub": "Elapsed Time (Delta-t) Shift: Past X-Ray Date -> Today's Growth Runway",
            "items": [
                {"title": "What Bone Age Measures", "detail": "A quick left-hand wrist X-ray compares skeletal maturation against chronological age."},
                {"title": "Why Elapsed Months (Delta-t) Matter", "detail": "Using a 9-month-old bone-age number without updating elapsed time skews adult height estimates."},
                {"title": "No X-Ray Yet? Totally Normal", "detail": "Most healthy children never need an X-ray; start with exact-age CDC percentiles and 6-month velocity."},
            ],
            "cta_text": "Try Free Time-Adjusted Growth Clock",
            "rss_title": "Understanding Bone-Age X-Ray Delta-t Before Your Pediatrician Visit",
            "rss_description": "Understand what a pediatric wrist bone-age X-ray shows, why elapsed months (Delta-t) between the exam date and today shift remaining growth-plate runway, and how to prepare calm questions before your well-child checkup. Strictly non-medical educational reference for adult parents; never a replacement for your pediatrician.",
        },
        {
            "id": "kfg-pin-04",
            "filename": "kfg-pin-04.png",
            "slug": "pin-velocity",
            "eyebrow": "Annual Growth Pace Reference",
            "headline": "12-Month Home Growth Velocity Chart (in/yr) by Age",
            "subtitle": "Typical prepubertal and pubertal annual height velocity bands so parents can track calm 30-to-90 day trends.",
            "layout": "bars",
            "kpis": [
                {"val": "2.2-2.6\"", "label": "Prepubertal Avg (Ages 5-9)"},
                {"val": "3.0-4.0\"", "label": "Peak Spurt Window"},
                {"val": "8:00 AM", "label": "Best Barefoot Wall Time"},
            ],
            "chart_title": "TYPICAL ANNUAL GROWTH VELOCITY REFERENCE (INCHES / YEAR)",
            "bars": [
                {"label": "Early Childhood (Ages 3-5)", "val_text": "2.5 - 3.0 in/yr", "pct": 0.72, "note": "Rapid early expansion gradually settling into a steady childhood lane."},
                {"label": "Elementary Steady Phase (Ages 6-9)", "val_text": "2.0 - 2.6 in/yr", "pct": 0.58, "highlight": True, "note": "Consistent annual pace (~5-6.5 cm/yr); check every 30-90 days barefoot."},
                {"label": "Girls Peak Growth Spurt (Ages 10-12)", "val_text": "2.8 - 3.6 in/yr", "pct": 0.88, "highlight": True, "note": "Typically peaks 12-18 months before menarche; sleep and nutrition matter most."},
                {"label": "Boys Peak Growth Spurt (Ages 12-14)", "val_text": "3.2 - 4.1 in/yr", "pct": 0.98, "highlight": True, "note": "Occurs later than girls; steady tracking prevents unnecessary late-bloomer worry."},
                {"label": "Late Adolescence Taper (Ages 15-17)", "val_text": "0.5 - 1.5 in/yr", "pct": 0.30, "note": "Natural gradual slowing as skeletal plates approach mature adult height."},
            ],
            "cta_text": "Track 6-Month Velocity on US CDC Charts",
            "rss_title": "12-Month Home Growth Velocity Chart in Inches Per Year by Age",
            "rss_description": "Compare typical childhood and adolescent height velocity bands in inches per year across ages 3 to 17, plus morning barefoot wall measurement tips that avoid evening spinal compression errors. Built on public US CDC reference curves for parents. Strictly educational wellness reference; not medical advice or diagnosis.",
        },
        {
            "id": "kfg-pin-05",
            "filename": "kfg-pin-05.png",
            "slug": "pin-pediatric-checklist",
            "eyebrow": "15-Minute Well-Child Checkup Prep",
            "headline": "5 Questions Parents Prepare for a 15-Minute Well-Child Visit",
            "subtitle": "Walk into your child's annual checkup calm, organized, and ready with clear growth-curve measurements.",
            "layout": "checklist",
            "items": [
                {"title": "1. Is Our 12-Month Velocity Staying on Curve?", "detail": "Ask whether the past 6-12 months of height gain match your child's own historical percentile lane."},
                {"title": "2. How Does Current Height Fit Our Family Range?", "detail": "Review both parents' heights together so genetics are weighed fairly alongside CDC percentiles."},
                {"title": "3. Are Puberty Timing & Maturation Pace On Track?", "detail": "Check whether growth tempo looks steady, early, or constitutionally delayed ('late bloomer')."},
                {"title": "4. Should We Check Baseline Vitamin D or Ferritin?", "detail": "If appetite or energy seems low, ask your doctor whether routine nutritional labs make sense."},
                {"title": "5. When Is a Wrist Bone-Age X-Ray Actually Useful?", "detail": "Clarify whether simple 6-month tracking is enough or if skeletal maturity data would add clarity."},
            ],
            "cta_text": "Download Free 2p Pediatric Prep Sample",
            "rss_title": "5 Questions Parents Prepare for a 15-Minute Pediatric Well-Child Checkup",
            "rss_description": "Make the most of your 15-minute pediatric appointment with five calm, structured questions covering 12-month growth velocity, family mid-parental height range, puberty tempo, routine nutrition markers, and when bone-age imaging is actually helpful. Educational parent prep checklist only; not medical advice.",
        },
        {
            "id": "kfg-pin-06",
            "filename": "kfg-pin-06.png",
            "slug": "pin-nutrition",
            "eyebrow": "Whole-Food Growth Meal Grid",
            "headline": "Calm Picky-Eater Protein, Calcium & Vitamin D3 Meal Grid",
            "subtitle": "Simple everyday family foods that cover key childhood bone-building nutrients without supplement hype.",
            "layout": "matrix",
            "cells": [
                {"tag": "Breakfast Protein", "title": "Eggs & Greek Yogurt", "detail": "Soft scrambled eggs or plain yogurt with berries start the day with high-leucine protein.", "highlight": True},
                {"tag": "Calcium Anchor", "title": "Milk, Tofu & Cheese", "detail": "Calcium-set tofu, cheddar cubes, or fortified oat/dairy milk build daily mineral intake."},
                {"tag": "Vitamin D3 Pair", "title": "Salmon & Morning Sun", "detail": "Baked salmon, sardines, eggs, and 15 minutes of outdoor play support calcium absorption.", "highlight": True},
                {"tag": "Zinc & Iron Boost", "title": "Lean Beef & Pumpkin Seeds", "detail": "Small dinner portions of tender beef, chicken thighs, beans, or seeds support steady appetite."},
                {"tag": "Smart After-School", "title": "Edamame & Apple Slices", "detail": "Whole-food snacks curb afternoon hunger without spoiling calm family dinners."},
                {"tag": "Evening Timing Rule", "title": "Finish Eating 2h Pre-Bed", "detail": "Light, steady dinners without late sugary desserts protect deep early-night sleep.", "highlight": True},
            ],
            "cta_text": "Open Free US CDC Growth & Habit Guide",
            "rss_title": "Calm Picky-Eater Protein, Calcium and Vitamin D3 Meal Grid for Growing Kids",
            "rss_description": "Discover a calm, practical six-block family meal grid pairing whole-food protein, calcium, Vitamin D3, zinc, and iron with smart evening meal timing for picky eaters - zero supplement sales pitches. Educational family nutrition reference for adult parents; consult your pediatrician for individual dietary needs.",
        },
    ],
    "TOM": [
        {
            "id": "tom-pin-01",
            "filename": "tom-pin-01.png",
            "slug": "pin-smh-xlv",
            "eyebrow": "2000-2025 Historical Case Study",
            "headline": "25-Year SMH x XLV Defensive Balance Backtest vs S&P 500",
            "subtitle": "Comparing historical crisis drawdowns and recovery periods across 1x spot semiconductor and healthcare ETFs.",
            "layout": "bars",
            "kpis": [
                {"val": "-27.8%", "label": "SMH x XLV Worst Crisis DD"},
                {"val": "17 mos", "label": "Historical Recovery Window"},
                {"val": "0.46x", "label": "Historical CAGR / |DD| Ratio"},
            ],
            "chart_title": "HISTORICAL WORST CRISIS DRAWDOWN (2000-2025, 1X SPOT SERIES)",
            "bars": [
                {"label": "SMH x XLV 2-Pillar Study Mix", "val_text": "-27.8% DD  |  ~12.8% CAGR", "pct": 0.37, "highlight": True, "note": "Semi-annual reset pairing secular semiconductor growth with non-cyclical healthcare."},
                {"label": "Traditional 60 / 40 Stock-Bond Mix", "val_text": "-32.3% DD  |  ~6.4% CAGR", "pct": 0.43, "note": "31-month recovery period; pressured during 2022 rapid rate-hike cycles."},
                {"label": "S&P 500 Index Alone", "val_text": "-50.9% DD  |  ~7.9% CAGR", "pct": 0.68, "warn": True, "note": "56-month peak-to-recovery window across 2000-2009 structural bear markets."},
                {"label": "100% Semiconductor (SMH Alone)", "val_text": "-74.6% DD  |  ~11.8% CAGR", "pct": 0.99, "warn": True, "note": "89-month recovery window; severe sequence risk for near-retirees without ballast."},
            ],
            "cta_text": "Run Free 30s 2000-2025 Stress Test",
            "rss_title": "25-Year SMH x XLV Defensive Balance Historical Backtest vs S&P 500",
            "rss_description": "Explore 2000-2025 historical statistics comparing 100% semiconductors (SMH), S&P 500 alone, traditional 60/40, and a balanced SMH x XLV healthcare-buffered study mix across Dot-Com, 2008, and 2022 downturns. Strictly independent educational market data research; past historical figures never guarantee future results.",
        },
        {
            "id": "tom-pin-02",
            "filename": "tom-pin-02.png",
            "slug": "pin-401k-habits",
            "eyebrow": "Ages 55-70 Portfolio Discipline",
            "headline": "7 Calm 401(k) & IRA Habits for Ages 55 to 70",
            "subtitle": "Quiet structural practices designed to reduce emotional market timing and protect household retirement peace.",
            "layout": "checklist",
            "items": [
                {"title": "Separate Living Cash From Long-Term Growth", "detail": "Ring-fence 24-36 months of household withdrawals in short-term Treasury liquidity (SGOV / T-Bills)."},
                {"title": "Check Single-Sector Tech Concentration Twice a Year", "detail": "Bull runs quietly push mega-cap tech weight past 50%+ right before cyclical downturns."},
                {"title": "Use Non-Leveraged 1x Spot ETFs Only", "detail": "Avoid daily 2x/3x leveraged ETF volatility decay inside retirement nest eggs."},
                {"title": "Place Limit Orders Instead of 9:30 AM Market Orders", "detail": "Avoid opening-bell bid-ask spread spikes on Fidelity, Schwab, or Vanguard."},
                {"title": "Rebalance on a Calm Calendar Rule", "detail": "Semi-annual or quarterly band checks replace impulsive headline-driven trading."},
                {"title": "Map Account Tax Location Early", "detail": "Understand taxable, Traditional IRA/401(k), and Roth rules years before RMDs start."},
                {"title": "Review One Weekly Regime Dashboard, Not 40 Headlines", "detail": "Objective public market-structure numbers keep long-term retirement plans steady."},
            ],
            "cta_text": "Open Free 2p Historical Workbook Sample",
            "rss_title": "7 Calm 401k and IRA Portfolio Habits for Pre-Retirees Ages 55 to 70",
            "rss_description": "Seven practical, noise-free retirement portfolio habits for ages 55-70: ring-fencing a 24-month Treasury reserve, auditing hidden tech concentration, sticking to 1x spot ETFs, using limit orders, and setting calendar rebalancing rules. Independent educational publisher research only; not fiduciary or tax advice.",
        },
        {
            "id": "tom-pin-03",
            "filename": "tom-pin-03.png",
            "slug": "pin-sorr-5yr",
            "eyebrow": "Sequence-of-Returns Risk Study",
            "headline": "Protecting the First 5 Years of Retirement From a Crash",
            "subtitle": "Why a -30% bear market in Year 1 of withdrawals hurts far more than the exact same drop in Year 15.",
            "layout": "matrix",
            "cells": [
                {"tag": "The Core Danger", "title": "Selling Shares at -35% Lows", "detail": "Forced monthly withdrawals during a downturn permanently shrink remaining share counts.", "highlight": True},
                {"tag": "2000 & 2008 Lesson", "title": "Recovery Months Matter", "detail": "Cutting recovery time from 56+ months toward 17-24 months preserves decades of runway."},
                {"tag": "Reserve Bucket", "title": "24-36 Mo Short Treasuries", "detail": "0-3 month T-Bills (SGOV) or money-market reserves fund living expenses without selling equities.", "highlight": True},
                {"tag": "Defensive Ballast", "title": "Non-Cyclical Healthcare", "detail": "Healthcare demand (XLV) historically showed shallower crisis declines than pure tech."},
                {"tag": "Growth Engine", "title": "Secular Innovation Core", "detail": "Keeping a measured growth sleeve helps fight 25-year retirement inflation drag."},
                {"tag": "Withdrawal Order", "title": "Draw Cash First in Storms", "detail": "Spend the Treasury buffer during deep drawdowns, then refill calmly after equities recover.", "highlight": True},
            ],
            "cta_text": "Stress-Test Your Retirement Mix (Free)",
            "rss_title": "Sequence-of-Returns Risk: Protecting the First 5 Years of Retirement",
            "rss_description": "Understand why early-retirement bear markets create disproportionate portfolio damage through forced low-price share sales, and study how pairing a 24-36 month short Treasury buffer with defensive healthcare ballast behaved across 2000, 2008, and 2022 crashes. Strictly educational historical research; not financial advice.",
        },
        {
            "id": "tom-pin-04",
            "filename": "tom-pin-04.png",
            "slug": "pin-sgov-cushion",
            "eyebrow": "3-Bucket Liquidity Study",
            "headline": "Building a 2-3 Year SGOV Cash Cushion Without Panic Selling",
            "subtitle": "How a transparent 3-bucket structure separates near-term living bills from multi-decade equity compounding.",
            "layout": "bars",
            "kpis": [
                {"val": "0-3 Mo", "label": "US T-Bill Duration (SGOV)"},
                {"val": "24-36m", "label": "Crisis Spending Runway"},
                {"val": "0", "label": "Forced Crash Stock Sales"},
            ],
            "chart_title": "ILLUSTRATIVE 3-BUCKET HOUSEHOLD RESERVE STRUCTURE (STUDY MODEL)",
            "bars": [
                {"label": "Bucket 1: Short Treasury Liquidity (SGOV / SPAXX)", "val_text": "10% - 20%  |  2-3 Yrs Cash", "pct": 0.35, "highlight": True, "note": "Covers living expenses during downturns so equities have time to recover."},
                {"label": "Bucket 2: Defensive Healthcare Ballast (XLV)", "val_text": "35% - 45%  |  Stability", "pct": 0.65, "highlight": True, "note": "Non-cyclical cash flows historically cushioned 2000, 2008, and 2022 bear markets."},
                {"label": "Bucket 3: Secular Growth Core (SMH 1x Spot)", "val_text": "40% - 55%  |  Compounding", "pct": 0.82, "note": "Long-horizon semiconductor growth sleeve; periodically trimmed when weights drift."},
            ],
            "cta_text": "Calculate Your 24-Month SGOV Buffer",
            "rss_title": "Building a 2 to 3 Year SGOV Treasury Cash Cushion for Retirement Peace",
            "rss_description": "Study a calm 3-bucket retirement framework separating 0-3 month US Treasury liquidity (SGOV or money-market reserves) from defensive healthcare (XLV) and secular growth (SMH) so market storms never force panic selling. Independent educational reference only; not personalized investment or tax advice.",
        },
        {
            "id": "tom-pin-05",
            "filename": "tom-pin-05.png",
            "slug": "pin-fg",
            "eyebrow": "7-Factor Market Structure Gauge",
            "headline": "SMH Fear & Greed 0-100 Discipline Map for Retirees",
            "subtitle": "Replacing 40 anxious financial headlines with 7 transparent public ETF metrics updated every US close.",
            "layout": "gauge",
            "gauge_kind": "semicircle",
            "gauge_center": "0 - 100",
            "gauge_sub": "125d MA  |  52w DD  |  SMH/XLV  |  RSI  |  Vol  |  QQQ  |  Drift",
            "items": [
                {"title": "Extreme Fear (0-24): Historical Stress Windows", "detail": "Past stress regimes (2008, 2020, 2022) highlighted why pre-built cash and healthcare cushions matter."},
                {"title": "Neutral Band (45-55): Quiet Baseline Conditions", "detail": "Semiconductors and healthcare track near long-term trend averages with balanced volatility."},
                {"title": "Extreme Greed (76-100): Drift Awareness Zone", "detail": "Extended rallies historically caused unadjusted portfolios to drift overweight into tech."},
            ],
            "cta_text": "Check Today's Live SMH Fear & Greed",
            "rss_title": "SMH Semiconductor Fear and Greed 0-100 Discipline Map for Long-Term Retirees",
            "rss_description": "Track today's free 0-100 SMH Semiconductor Fear and Greed Index built from 7 transparent public ETF metrics: 125-day momentum, 52-week drawdown, SMH/XLV defensive rotation, 14-day RSI, realized volatility, QQQ leadership, and 90-day weight drift. Strictly educational market statistics; zero buy/sell timing signals.",
        },
        {
            "id": "tom-pin-06",
            "filename": "tom-pin-06.png",
            "slug": "pin-rmd",
            "eyebrow": "Annual RMD & Rebalancing Prep",
            "headline": "Calm RMD & Quarterly Rebalancing Checklist for Retirees",
            "subtitle": "A repeatable, low-stress calendar checklist for organizing Required Minimum Distributions and drift resets.",
            "layout": "checklist",
            "items": [
                {"title": "1. Verify Prior Dec 31 Traditional IRA / 401(k) Balance", "detail": "RMDs are calculated from prior year-end tax-deferred balances using IRS Uniform Lifetime tables."},
                {"title": "2. Separate Your RMD Cash Early in Calm Markets", "detail": "Moving the year's distribution target into short Treasuries avoids selling stocks in a Q4 dip."},
                {"title": "3. Check SMH vs XLV Weight Drift Each Quarter", "detail": "Note whether your growth pillar has drifted more than +/- 5 percentage points from baseline."},
                {"title": "4. Harvest Rebalancing Trims Inside Tax-Deferred Accounts", "detail": "Adjusting weights inside an IRA or 401(k) avoids triggering immediate taxable capital gains."},
                {"title": "5. Confirm Federal & State Withholding Preferences", "detail": "Review tax withholding and QCD options with a qualified tax professional before December."},
            ],
            "cta_text": "Open Free 2026 RMD & SGOV Buffer Tool",
            "rss_title": "Calm RMD and Quarterly Rebalancing Checklist for Retirement Portfolios",
            "rss_description": "Use this calm five-step checklist to prepare Required Minimum Distributions, stage annual cash in short-term Treasury liquidity, monitor SMH vs XLV weight drift, and keep rebalancing organized inside retirement accounts. Educational reference only; always confirm tax calculations with a qualified CPA.",
        },
    ],
    "GBA": [
        {
            "id": "gba-pin-01",
            "filename": "gba-pin-01.png",
            "slug": "pin-smh-xlv-25yr",
            "eyebrow": "新NISA・過去25年暴落データ比較",
            "headline": "半導体(SMH)×ヘルスケア(XLV) 暴落耐性の過去25年統計",
            "subtitle": "2008年リーマン危機・2022年インフレ下落局面における2本柱分散の最大下落幅を静かに確認。",
            "layout": "bars",
            "kpis": [
                {"val": "25年間", "label": "2000-2025 公開ETF検証"},
                {"val": "2本柱", "label": "成長(SMH)×防衛(XLV)"},
                {"val": "年2回", "label": "落ち着いた配分確認"},
            ],
            "chart_title": "歴史的下落局面における最大ドローダウン比較（公開ETF統計）",
            "bars": [
                {"label": "SMH×XLV 2本柱バランス（過去統計）", "val_text": "下落幅を大きく緩和", "pct": 0.42, "highlight": True, "note": "景気敏感な半導体と生活必需の医療分野が互いの波を和らげる構造。"},
                {"label": "S&P 500 単独保有（2008年危機）", "val_text": "約 -55% 前後", "pct": 0.72, "note": "老後取崩し期に重なると回復までの心理的負担が大きくなりやすい。"},
                {"label": "半導体ETF単独集中（2000-2002年）", "val_text": "約 -75% 超", "pct": 0.94, "warn": True, "note": "単一セクター集中は好調期後の反動下落が非常に深くなる傾向。"},
            ],
            "cta_text": "1分で無料・老後暴落耐性データを確認",
            "rss_title": "新NISA・老後資金のためのSMH×XLV 過去25年暴落耐性データ比較",
            "rss_description": "2000年から2025年までの公開ETF統計を用い、米国半導体ETF(SMH)とディフェンシブ医療ETF(XLV)の2本柱バランスが2008年・2022年の下落局面でどのような値動きを示したかを静かに比較解説します。教育・情報提供目的の統計資料であり、個別の投資助言ではありません。",
        },
        {
            "id": "gba-pin-02",
            "filename": "gba-pin-02.png",
            "slug": "pin-sequence-24m",
            "eyebrow": "老後資産・順序リスクの仕組み",
            "headline": "退職直後の暴落が老後資金を削る「順序リスク」と24ヶ月現金クッション",
            "subtitle": "同じ平均リターンでも取崩し開始直後の下落で資産寿命が大きく変わる理由を過去データで整理。",
            "layout": "checklist",
            "items": [
                {"title": "1. 取崩し初期の暴落が一番ダメージが大きい", "detail": "株価が下がった月に生活費を売却すると、回復局面で戻る口数が永久に減ります。"},
                {"title": "2. 24ヶ月分の生活防衛資金を別枠で確保", "detail": "短期米国債(SGOV等)や円預金で2年分の緩衝材を持つと安値売りを避けやすくなります。"},
                {"title": "3. 市場が落ち着いている時期に補充を確認", "detail": "慌てて毎日チャートを見るのではなく、半年ごとに比率のズレだけを確認します。"},
                {"title": "4. 新NISA枠は長期の複利ベースとして整理", "detail": "短期生活費と長期資産の役割を分けることで、暴落ニュースに振り回されにくくなります。"},
            ],
            "cta_text": "老後キャッシュフロー統計ツールを無料体験",
            "rss_title": "退職直後の暴落に備える順序リスクと24ヶ月現金クッションの仕組み",
            "rss_description": "老後の取崩し期に直面しやすいリターン順序リスクの仕組みと、短期債や現金で24ヶ月分の生活防衛クッションを分ける考え方を過去25年の公開統計データで解説します。教育目的の情報整理であり、特定の金融商品を推奨するものではありません。",
        },
        {
            "id": "gba-pin-03",
            "filename": "gba-pin-03.png",
            "slug": "pin-smh-7factors",
            "eyebrow": "SMH 恐怖・強欲 温度計（0〜100）",
            "headline": "感情に流されないための7つの公開ETF構造指標マップ",
            "subtitle": "SNSの騒音ではなく、125日モメンタム・52週下落幅・SMH/XLV相対比の7指標で市場温度を客観視。",
            "layout": "gauge",
            "gauge_kind": "semicircle",
            "gauge_center": "0 - 100",
            "gauge_sub": "公開ETFデータに基づく7つの客観的構造指標",
            "items": [
                {"title": "0-24 極端な恐怖（過熱の剥落ゾーン）", "detail": "短期的な悲観ニュースが集中しやすい水準。冷静に元々の資産配分ルールを見直す時期。"},
                {"title": "45-55 中立レンジ（平常運転ゾーン）", "detail": "極端な偏りがなく、半年ごとの定期確認だけで静かに経過観察できる状態。"},
                {"title": "76-100 極端な強欲（偏り拡大ゾーン）", "detail": "半導体比率が当初予定より膨らみやすく、リバランス確認の重要度が高まる水準。"},
            ],
            "cta_text": "本日の無料SMH温度計データを見る",
            "rss_title": "感情を排して確認するSMH恐怖・強欲インデックス7つの公開ETF構造指標",
            "rss_description": "125日モメンタム、52週高値比、SMH対XLV防衛比率、14日RSI、実現ボラティリティなど7つの透明な公開ETF統計から市場温度を0〜100で可視化します。売買タイミング指示ではなく、落ち着いた状況把握のための教育データです。",
        },
        {
            "id": "gba-pin-04",
            "filename": "gba-pin-04.png",
            "slug": "pin-nisa-yearend",
            "eyebrow": "新NISA・年末点検チェックリスト",
            "headline": "50代・60代のための新NISA 年末リバランス5項目点検",
            "subtitle": "複雑なデイトレードは不要。年に1〜2回、15分で資産の傾きを整えるための静かな点検手順。",
            "layout": "checklist",
            "items": [
                {"title": "1. 今年のNISA非課税枠の残りと翌年予定を確認", "detail": "無理な駆け込みを避け、生活防衛資金を削らない範囲で年間計画を整理します。"},
                {"title": "2. 成長枠とディフェンシブ資産の比率ズレを計測", "detail": "好調相場の後はテック・半導体比率が当初より+10%以上膨らむことがあります。"},
                {"title": "3. 円建て生活費とドル建て資産の為替比率を把握", "detail": "円高局面でも慌てないよう、日本円キャッシュの月数を確認しておきます。"},
                {"title": "4. 信託報酬と重複保有ファンドをシンプルに整理", "detail": "似た指数の複数保有を把握し、管理しやすい2〜3本柱へ視認性を高めます。"},
                {"title": "5. 翌年の定期点検日をカレンダーに固定", "detail": "6月と12月など年2回に絞ることで、日々の相場ノイズから距離を保てます。"},
            ],
            "cta_text": "新NISA年末チェックツールを無料で開く",
            "rss_title": "50代・60代のための新NISA年末リバランス5項目チェックリスト",
            "rss_description": "新NISAの非課税枠確認、成長資産と防衛資産の比率ズレ点検、円建て生活防衛資金の確認、年2回の落ち着いたリバランス習慣を5ステップでまとめた教育チェックリストです。税務詳細は専門家へご確認ください。",
        },
        {
            "id": "gba-pin-05",
            "filename": "gba-pin-05.png",
            "slug": "pin-3bucket-model",
            "eyebrow": "3つのバケット構造（教育モデル）",
            "headline": "老後資金を「守る・増やす・備える」3層バケット整理図",
            "subtitle": "すべての資金を同じリスクに晒さず、使う時期に合わせて役割を分けるシンプルな資産整理術。",
            "layout": "matrix",
            "cells": [
                {"tag": "第1層・即時防衛", "title": "1〜2年分の生活費クッション", "detail": "円預金・短期国債(SGOV等)で暴落時でも生活費を安定確保。", "highlight": True},
                {"tag": "第2層・下落緩和", "title": "ディフェンシブ医療(XLV)", "detail": "景気後退期でも需要が底堅いヘルスケア領域で波を和らげる柱。"},
                {"tag": "第3層・インフレ対抗", "title": "AI半導体成長エンジン(SMH)", "detail": "10年以上の長期視点で購買力低下に備える成長の柱。"},
                {"tag": "点検頻度", "title": "年2回の静かな比率リセット", "detail": "毎日の値動きを追わず、±5%超のズレだけを機械的に確認。"},
                {"tag": "回避したい罠", "title": "暴落底値でのパニック売却", "detail": "事前に過去25年の下落幅を知ることで心理的耐久力を強化。"},
                {"tag": "無料サンプル", "title": "25年過去統計2ページ見本PDF", "detail": "登録不要でデータ構造と計算前提を事前に確認できます。", "highlight": True},
            ],
            "cta_text": "無料の過去統計ワークブック見本を見る",
            "rss_title": "老後資金を守る・増やす・備える 3層バケット資産整理モデル図解",
            "rss_description": "生活防衛の短期クッション、ディフェンシブ医療(XLV)、長期成長の半導体(SMH)を役割別に整理する3層バケット構造と年2回点検の考え方を公開統計ベースで図解します。教育目的のリサーチ資料です。",
        },
        {
            "id": "gba-pin-06",
            "filename": "gba-pin-06.png",
            "slug": "pin-drift-5050",
            "eyebrow": "比率ドリフトの過去統計",
            "headline": "放置した50/50配分が3年後に「テック72%集中」へ傾く現象",
            "subtitle": "上昇相場の勝ち組をそのまま放置すると、次の下落局面で想定以上のドローダウンを受けやすくなります。",
            "layout": "bars",
            "kpis": [
                {"val": "50/50", "label": "当初のバランス基準"},
                {"val": "72/28", "label": "未調整3年後の偏り例"},
                {"val": "年2回", "label": "静かな比率リセット"},
            ],
            "chart_title": "上昇サイクル後の配分ドリフト比較（教育用モデル）",
            "bars": [
                {"label": "当初設定（SMH 50% / XLV 50%）", "val_text": "50% / 50%", "pct": 0.50, "highlight": True, "note": "成長と防衛のバランスが取れたスタート地点。"},
                {"label": "上昇3年間リバランスなしの場合", "val_text": "72% SMH / 28% XLV", "pct": 0.72, "warn": True, "note": "下落サイクル到来時の下落幅が当初想定より大きく拡大しやすい。"},
                {"label": "半年ごとの定期リセット実施後", "val_text": "55% / 45% レンジ維持", "pct": 0.55, "highlight": True, "note": "過度に膨らんだ分を落ち着いて防衛・現金側へ戻す規律。"},
            ],
            "cta_text": "無料で過去25年ストレステストを実行",
            "rss_title": "放置した50/50資産配分がテック72%集中へ傾くドリフト現象と定期リセット",
            "rss_description": "上昇相場が続いた後に未調整のポートフォリオがどのように特定セクターへ偏り、次の下落局面でリスクが膨らむのかを過去データモデルで解説。年2回の落ち着いたリバランス規律の意義を整理します。",
        },
        {
            "id": "gba-pin-07",
            "filename": "gba-pin-07.png",
            "slug": "pin-crash-recovery",
            "eyebrow": "暴落からの回復期間データ",
            "headline": "2008年・2020年・2022年 過去3大下落の回復プロセス比較",
            "subtitle": "「どれくらい下がるか」と同じくらい重要な「元の水準に戻るまでの時間」を冷静に把握する。",
            "layout": "matrix",
            "cells": [
                {"tag": "2008年 リーマン危機", "title": "深い下落＋長期回復型", "detail": "金融危機では単一指数が大きく下落し、防衛資産の有無で回復年数に差が出ました。"},
                {"tag": "2020年 コロナショック", "title": "急落＋V字回復型", "detail": "1ヶ月強の急落後に素早く回復。パニック売却を避けたルールが明暗を分けました。"},
                {"tag": "2022年 金利上昇局面", "title": "株・長期債の同時下落", "detail": "伝統的な長期債分散が効きにくい局面で、ヘルスケア(XLV)と短期債が緩衝役に。", "highlight": True},
                {"tag": "老後設計の教訓①", "title": "最悪ケースを数字で先に知る", "detail": "過去の最大下落幅を把握しておくと、ニュース見出しへの過度な不安が減ります。"},
                {"tag": "老後設計の教訓②", "title": "生活費と運用資産の分離", "detail": "回復を待てる時間的余裕（24ヶ月キャッシュ）が最大の防衛線になります。"},
                {"tag": "毎朝のデータ習慣", "title": "朝の資産守り倶楽部（無料）", "detail": "騒がしい煽りなしでSMH×XLV構造データだけを静かにお届けします。", "highlight": True},
            ],
            "cta_text": "2000-2025年データ比較を無料確認",
            "rss_title": "2008年・2020年・2022年 過去3大下落局面の回復プロセスと老後防衛の教訓",
            "rss_description": "リーマン危機、コロナショック、2022年インフレ金利上昇局面における下落パターンと回復期間の違いを過去公開ETFデータから整理。老後資産を守るための時間分散とディフェンシブ配分の考え方を静かに解説します。",
        },
    ],
}

# Rotating daily editorial templates for `--append-daily`
DAILY_POOL: Dict[str, List[Dict[str, Any]]] = {
    "KFG": [
        {
            "slug_base": "pin-boneage-300",
            "eyebrow": "30-Second Parent Prep (ft/in)",
            "headline": "Before a $300 Bone-Age X-Ray: Check US CDC Height Percentile in 30s",
            "subtitle": "Enter 3 quick fields (no email needed, ft/in supported) and preview a free 2-page parent question sheet before paying for extra imaging.",
            "layout": "checklist",
            "items": [
                {"title": "1. Enter Age, Sex & Standing Height (ft/in)", "detail": "Takes 30 seconds across 3 fields with zero email gate or supplement ads."},
                {"title": "2. Compare Against US CDC 2000 Curve", "detail": "See exact peer percentile band before deciding whether a wrist X-ray is urgent."},
                {"title": "3. Check 12-Month Growth Pace", "detail": "Annual velocity between ages 4-10 often clarifies far more than one office reading."},
                {"title": "4. Preview Free 2-Page Sample PDF", "detail": "Bring clear, organized questions to your next pediatrician visit."},
            ],
            "cta_text": "Show My Child's US CDC Percentile (Free · 30s)",
            "rss_title": "Before a $300 Bone-Age X-Ray: Check Your Child's US CDC Height Percentile in 30s",
            "rss_description": "Before scheduling a $300 bone-age X-ray, check your child's US CDC 2000 height percentile in 30 seconds using 3 simple fields (ft/in supported, no email required) and preview a free 2-page pediatrician question sample PDF. Educational parent reference only; not medical advice.",
        },
        {
            "slug_base": "pin-sleep-window",
            "eyebrow": "Sleep & Growth Rhythm",
            "headline": "Why the 9:00-11:00 PM Deep-Sleep Window Matters for Kids",
            "subtitle": "How consistent school-night lights-out habits align with natural overnight recovery in elementary ages.",
            "layout": "checklist",
            "items": [
                {"title": "1. Anchor Wake & Sleep Within 30 Minutes", "detail": "Regular circadian timing supports deeper early-night slow-wave sleep cycles."},
                {"title": "2. Dim Overhead Lights After 8:30 PM", "detail": "Warm lamps help children transition smoothly away from homework and tablets."},
                {"title": "3. Keep Bedrooms Cool & Quiet", "detail": "Comfortable room temperature (66-70 F) reduces mid-night waking."},
                {"title": "4. Track Morning Height Monthly", "detail": "Barefoot 8:00 AM wall checks capture clean 30-day growth trends."},
            ],
            "cta_text": "Check US CDC Growth Curve Free",
            "rss_title": "Why Consistent Pre-9:30 PM Bedtimes Support Healthy Childhood Growth Rhythm",
            "rss_description": "Learn four practical evening sleep-hygiene habits for school-age children, including circadian anchoring, screen-free wind-down windows, bedroom temperature, and barefoot morning height tracking on US CDC charts. Educational wellness reference for parents only; not medical advice.",
        },
        {
            "slug_base": "pin-morning-measure",
            "eyebrow": "Accurate Home Tracking",
            "headline": "How to Measure Standing Height at Home Without 1/2-Inch Errors",
            "subtitle": "Small posture and time-of-day shifts can hide two full months of real childhood height progress.",
            "layout": "checklist",
            "items": [
                {"title": "1. Always Measure Within 30 Minutes of Waking", "detail": "Spinal discs compress up to 0.4-0.6 inches by late afternoon."},
                {"title": "2. Barefoot on Hard Flat Flooring", "detail": "Skip thick rugs or baseboards; align heels, calves, shoulders, and back of head."},
                {"title": "3. Use a Flat Book Held Perfectly Horizontal", "detail": "Keep eyes looking straight ahead (Frankfort horizontal plane) while marking lightly."},
                {"title": "4. Log Every 30-90 Days on US CDC Charts", "detail": "Quarterly intervals smooth out natural childhood growth pulses."},
            ],
            "cta_text": "Try Free US CDC Percentile Calculator",
            "rss_title": "How to Measure Your Child's Standing Height Accurately at Home",
            "rss_description": "Avoid common half-inch home measurement mistakes with four simple steps: morning barefoot wall alignment, flat-floor positioning, horizontal book leveling, and 30-to-90 day US CDC curve logging. Educational parent reference only; not medical advice or diagnosis.",
        },
    ],
    "TOM": [
        {
            "slug_base": "pin-limit-order",
            "eyebrow": "Calm Execution Reference",
            "headline": "Why Retirees Use Limit Orders Instead of 9:30 AM Market Orders",
            "subtitle": "Understanding opening-bell ETF spreads and clean self-directed order entry on major US brokerages.",
            "layout": "checklist",
            "items": [
                {"title": "1. Skip the First 15 Minutes After 9:30 AM ET", "detail": "ETF bid-ask spreads are widest during the chaotic opening auction window."},
                {"title": "2. Set a Clear Limit Price Near the Midpoint", "detail": "Limit orders cap your exact fill price instead of accepting sudden market-order slippage."},
                {"title": "3. Stick to Liquid 1x Spot ETFs", "detail": "Broadly traded 1x ETFs like SMH, XLV, and SGOV keep execution transparent."},
                {"title": "4. Review Twice a Year, Not Every Hour", "detail": "Calm written rules protect retirees from impulsive midday headlines."},
            ],
            "cta_text": "Open Free 2p Brokerage Study Sample",
            "rss_title": "Why Long-Term Retirees Prefer Limit Orders Over Opening-Bell Market Orders",
            "rss_description": "An educational guide to ETF bid-ask spreads, avoiding 9:30 AM ET opening volatility, and placing clean limit orders on self-directed US brokerage platforms such as Fidelity, Schwab, and Vanguard. Independent educational publisher reference only; not investment advice.",
        },
        {
            "slug_base": "pin-tech-drift",
            "eyebrow": "Portfolio Drift Study",
            "headline": "How a 50/50 Portfolio Quietly Drifts Into 72% Tech Concentration",
            "subtitle": "Historical 2000-2025 lessons on why unadjusted bull-market winners can double crash exposure before downturns.",
            "layout": "bars",
            "kpis": [
                {"val": "50/50", "label": "Starting Study Balance"},
                {"val": "72/28", "label": "Unrebalanced Bull Drift"},
                {"val": "2x / yr", "label": "Calm Reset Cadence"},
            ],
            "chart_title": "ILLUSTRATIVE WEIGHT DRIFT OVER A STRONG SEMICONDUCTOR CYCLE",
            "bars": [
                {"label": "Starting 2-Pillar Study Mix (SMH / XLV)", "val_text": "50% / 50%", "pct": 0.50, "highlight": True, "note": "Balanced growth and defensive healthcare baseline."},
                {"label": "After 3-Year Bull Run Without Reset", "val_text": "72% SMH / 28% XLV", "pct": 0.72, "warn": True, "note": "Significantly deeper drawdown vulnerability if a cyclical bear market arrives."},
                {"label": "After Semi-Annual Calendar Reset", "val_text": "55% / 45% Band", "pct": 0.55, "highlight": True, "note": "Systematically trims excess drift back into defensive healthcare and Treasury cash."},
            ],
            "cta_text": "Run Free 2000-2025 Stress Test",
            "rss_title": "How Unrebalanced Retirement Portfolios Quietly Drift Into Tech Concentration",
            "rss_description": "See how bull-market rallies gradually push a balanced portfolio overweight into cyclical tech and why semi-annual calendar resets paired with defensive healthcare ballast historically muted severe drawdowns. Educational historical market statistics only; not financial advice.",
        },
    ],
    "GBA": [
        {
            "slug_base": "pin-nisa-278",
            "eyebrow": "2000-2025年 公開ETF統計比較",
            "headline": "暴落時に狼狽売りしない新NISAと個人向け国債の比率を30秒確認",
            "subtitle": "極度の恐怖圏でも慌てず継続するための過去25年最大下落データ比較（教育目的・非投資助言）。",
            "layout": "bars",
            "kpis": [
                {"val": "-27.8%", "label": "SMH×XLV 最大下落"},
                {"val": "-50.9%", "label": "S&P500 最大下落"},
                {"val": "30秒", "label": "パスワード不要確認"},
            ],
            "chart_title": "2000–2025年 最大下落幅の公開統計比較（教育参考モデル）",
            "bars": [
                {"label": "S&P500 単独（過去25年 最大下落）", "val_text": "-50.9%", "pct": 0.90, "warn": True, "note": "大きな下落時に生活費のため取り崩すと、老後資金の回復が大きく遅れます。"},
                {"label": "SMH×XLV 2本柱バランス（過去25年 最大下落）", "val_text": "-27.8%", "pct": 0.50, "highlight": True, "note": "成長の半導体と防衛のヘルスケアを組み合わせ、下落の深さを抑えた公開データ。"},
                {"label": "＋個人向け国債・生活防衛キャッシュ併用", "val_text": "狼狽売り回避の目安", "pct": 0.34, "highlight": True, "note": "短期生活費を株式から切り離し、30秒確認と無料2ページ見本PDFで冷静に点検。"},
            ],
            "cta_text": "25年データで30秒無料確認＋2p見本PDF",
            "rss_title": "暴落時に狼狽売りしない新NISAと個人向け国債の比率を25年データ(-27.8% vs -50.9%)で30秒確認",
            "rss_description": "2000–2025年の公開ETF統計（SMH×XLV 最大下落 -27.8% vs S&P500 -50.9%）をもとに、暴落局面でも狼狽売りしないための新NISAと個人向け国債の比率目安を30秒で確認できる教育資料です。個別の投資助言・売買推奨ではありません。",
        },
        {
            "slug_base": "pin-limit-order",
            "eyebrow": "落ち着いた注文とスプレッド知識",
            "headline": "米国ETFで寄り付き直後の成行注文を避ける4つの基本ルール",
            "subtitle": "米国市場の開始直後は気配値スプレッドが広がりやすく、指値注文の基本を知ることで無駄なズレを防げます。",
            "layout": "checklist",
            "items": [
                {"title": "1. 米国市場オープン直後の15分間は静観する", "detail": "開始直後は出来高が集中し、ビッド・アスクの価格差が一時的に広がりやすい時間帯です。"},
                {"title": "2. 中値付近で落ち着いた指値注文を活用する", "detail": "成行注文による想定外の約定ズレを避け、希望上限価格を明確にして管理します。"},
                {"title": "3. 流動性の高い1倍現物ETFを中心構造に据える", "detail": "SMH・XLV・SGOVのような大型1倍ETFは価格形成の透明性が高いのが特徴です。"},
                {"title": "4. 確認頻度は年2回に絞りノイズを遮断する", "detail": "毎晩の相場チェックを手放し、あらかじめ決めた点検ルールだけで静かに運用します。"},
            ],
            "cta_text": "過去25年統計ガイドを無料で確認",
            "rss_title": "米国ETF取引で寄り付き直後の成行注文を避ける4つの静かな基本ルール",
            "rss_description": "米国ETFのビッド・アスクスプレッドの仕組みや、市場開始直後15分の値動き変動を避けるための指値注文の基礎知識を分かりやすく整理した教育ガイドです。投資助言ではなく公開市場の仕組み解説です。",
        },
        {
            "slug_base": "pin-cash-vs-eq",
            "eyebrow": "新NISA・インフレと生活防衛",
            "headline": "現金100%のインフレ目減りと株式100%の暴落リスクを比較",
            "subtitle": "極端な二者択一ではなく、短期防衛キャッシュと2本柱ETFで老後資産の耐久力を測る過去統計。",
            "layout": "bars",
            "kpis": [
                {"val": "24ヶ月", "label": "生活防衛キャッシュ目安"},
                {"val": "2本柱", "label": "SMH成長×XLV防衛"},
                {"val": "25年間", "label": "2000-2025 公開検証"},
            ],
            "chart_title": "老後資産アプローチ別のリスク特性比較（教育モデル）",
            "bars": [
                {"label": "現金・預金100%（長期インフレ耐性）", "val_text": "購買力低下リスク高", "pct": 0.78, "warn": True, "note": "元本名目額は変わらなくても、物価上昇が続くと実質価値が徐々に目減りします。"},
                {"label": "成長株・半導体100%集中（暴落耐性）", "val_text": "下落変動が非常に大", "pct": 0.90, "warn": True, "note": "長期リターンは高くても、取崩し期の大暴落で心理的に継続困難になりやすい。"},
                {"label": "24ヶ月現金＋SMH×XLV 2本柱バランス", "val_text": "成長と防衛を両立設計", "pct": 0.52, "highlight": True, "note": "短期生活費を守りつつ、長期の成長と下落耐性のバランスをデータで確認します。"},
            ],
            "cta_text": "1分で無料・老後資産バランスを確認",
            "rss_title": "現金100%のインフレ目減りと株式100%の暴落リスクを過去25年データで比較",
            "rss_description": "老後資産を現金のみで持つ場合のインフレ購買力リスクと、株式集中時の暴落リスクを比較し、24ヶ月生活防衛クッションとSMH×XLVの2本柱バランスという教育モデルを過去統計で整理します。",
        },
    ],
}

def _build_site_meta_for_root(root: pathlib.Path) -> Dict[str, Dict[str, Any]]:
    """Build cross-platform pin_dirs & rss_paths for either HQ monorepo or standalone 1사업부 (TOM) checkout."""
    is_hq_monorepo = (root / "1사업부").exists() or (root / "2사업부").exists()
    tom_base = (root / "1사업부") if is_hq_monorepo else root
    kfg_base = root / "2사업부"
    gba_base = root / "3사업부"
    return {
        "KFG": {
            "base_dir": kfg_base,
            "domain": "https://kisfitglobal.com",
            "link": "https://kisfitglobal.com/",
            "self_rss": "https://kisfitglobal.com/pinterest-rss.xml",
            "language": "en-us",
            "title": "KISFIT Studio — US CDC Growth Charts, Velocity & Parent Checklists",
            "description": "Calm, evidence-based US CDC 2000 height percentile charts, bone-age Delta-t explanations, annual growth velocity guides, and printable parent checklists. Strictly educational reference; zero supplement ads.",
            "pin_dirs": [
                kfg_base / "src" / "pins",
                kfg_base / "pins",
                kfg_base / "dist" / "pins",
                kfg_base / "dist-global" / "pins",
                kfg_base / ".gh-pages-kisfitglobal" / "pins",
            ],
            "rss_paths": [
                kfg_base / "src" / "pinterest-rss.xml",
                kfg_base / "pinterest-rss.xml",
                kfg_base / "dist" / "pinterest-rss.xml",
                kfg_base / "dist-global" / "pinterest-rss.xml",
                kfg_base / ".gh-pages-kisfitglobal" / "pinterest-rss.xml",
            ],
        },
        "TOM": {
            "base_dir": tom_base,
            "domain": "https://truthofmarket.com",
            "link": "https://truthofmarket.com/",
            "self_rss": "https://truthofmarket.com/pinterest-rss.xml",
            "language": "en-us",
            "title": "Truth of Market — Calm Retirement SMH x XLV & SGOV Historical Studies",
            "description": "Independent 2000-2025 historical ETF case studies comparing SMH x XLV defensive balance, 24-month SGOV cash cushions, sequence-of-returns risk, and the daily SMH Fear & Greed discipline map. Strictly educational statistics.",
            "pin_dirs": [
                tom_base / "frontend" / "public" / "pins",
                tom_base / "pins",
                tom_base / "dist" / "pins",
                tom_base / "frontend" / "dist" / "pins",
            ],
            "rss_paths": [
                tom_base / "frontend" / "public" / "pinterest-rss.xml",
                tom_base / "pinterest-rss.xml",
                tom_base / "dist" / "pinterest-rss.xml",
                tom_base / "frontend" / "dist" / "pinterest-rss.xml",
            ],
        },
        "GBA": {
            "base_dir": gba_base,
            "domain": "https://getbreakai.com",
            "link": "https://getbreakai.com/jp/",
            "self_rss": "https://getbreakai.com/jp/pinterest-rss.xml",
            "language": "ja",
            "title": "GetBreakAI Japan — 新NISA・老後暴落耐性データ図解（SMH×XLV 過去25年統計）",
            "description": "2000-2025年の公開ETF統計に基づき、新NISAと老後資産防衛のためのSMH×XLV 2本柱バランス、順序リスク、24ヶ月現金クッション、SMH恐怖・強欲7指標を静かに解説する独立系リサーチ図解フィード（教育目的・投資助言なし）。",
            "pin_dirs": [
                gba_base / "pins",
                gba_base / "dist" / "pins",
                gba_base / "cf_dist" / "pins",
                gba_base / "jp" / "pins",
                gba_base / "dist" / "jp" / "pins",
                gba_base / "cf_dist" / "jp" / "pins",
            ],
            "rss_paths": [
                gba_base / "jp" / "pinterest-rss.xml",
                gba_base / "dist" / "jp" / "pinterest-rss.xml",
                gba_base / "cf_dist" / "jp" / "pinterest-rss.xml",
                gba_base / "pinterest-rss.xml",
                gba_base / "dist" / "pinterest-rss.xml",
                gba_base / "cf_dist" / "pinterest-rss.xml",
            ],
        },
    }


SITE_META = _build_site_meta_for_root(ROOT)

ALL_DIVS = ("KFG", "TOM", "GBA")


def configure_repo_root(repo_root: pathlib.Path) -> None:
    """Reconfigure ROOT, CATALOG_PATH, and SITE_META dynamically for `--repo-root` or tests."""
    global ROOT, CATALOG_PATH, SITE_META
    ROOT = pathlib.Path(repo_root).resolve()
    CATALOG_PATH = ROOT / "data" / "pinterest_rss_catalog.json"
    SITE_META = _build_site_meta_for_root(ROOT)


def load_or_init_catalog() -> Dict[str, List[Dict[str, Any]]]:
    now_utc = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    data: Dict[str, List[Dict[str, Any]]] = {}
    if CATALOG_PATH.exists():
        try:
            loaded = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    dirty = False
    for div in ALL_DIVS:
        if not data.get(div):
            data[div] = []
            for idx, item in enumerate(INITIAL_CATALOG[div]):
                rec = dict(item)
                rec["div"] = div
                rec["guid"] = f"{rec['id']}-v1"
                pub_dt = now_utc - timedelta(hours=6 * idx)
                rec["pub_iso"] = pub_dt.isoformat()
                data[div].append(rec)
            dirty = True
        elif div == "GBA":
            # HQ Directive #46 (P0-4): Upgrade legacy hardcoded `"slug": "pin"` GBA items to unique `pin-<slug>` slugs
            init_slug_map = {it["id"]: it["slug"] for it in INITIAL_CATALOG["GBA"]}
            used_slugs = {str(it.get("slug") or "") for it in data["GBA"] if str(it.get("slug") or "") != "pin"}
            for it in data["GBA"]:
                if str(it.get("slug") or "").strip() == "pin":
                    item_id = str(it.get("id") or "")
                    if item_id in init_slug_map:
                        cand = init_slug_map[item_id]
                    else:
                        m_dt = re.search(r"(\d{8})(?:-(\d+))?", item_id)
                        if m_dt:
                            base = "pin-limit-order" if "指値" in str(it.get("headline", "")) or "成行" in str(it.get("headline", "")) else "pin-cash-vs-eq"
                            cand = f"{base}-{m_dt.group(1)}"[:32]
                            if cand in used_slugs and m_dt.group(2):
                                cand = f"{base[:18]}-{m_dt.group(1)}-{m_dt.group(2)}"[:32]
                        else:
                            cand = f"pin-{re.sub(r'[^a-z0-9-]+', '', item_id.lower())}"[:32]
                    it["slug"] = cand
                    used_slugs.add(cand)
                    dirty = True
    if dirty or not CATALOG_PATH.exists():
        CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CATALOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def append_daily_items(catalog: Dict[str, List[Dict[str, Any]]], div_arg: str, count: int) -> None:
    divs = list(ALL_DIVS) if div_arg == "ALL" else [div_arg]
    now_utc = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    date_tag = now_utc.strftime("%Y%m%d")
    req_count = max(1, min(MAX_DAILY_PINS_PER_DIV, int(count)))
    for div in divs:
        pool = DAILY_POOL[div]
        existing_guids = {it.get("guid") for it in catalog[div]}
        today_prefix = f"{div.lower()}-pin-{date_tag}-"
        today_existing = sum(1 for it in catalog[div] if str(it.get("id") or "").startswith(today_prefix))
        remaining = max(0, MAX_DAILY_PINS_PER_DIV - today_existing)
        if remaining <= 0:
            print(f"[DAILY-CAP-REACHED] {div} already has {today_existing}/{MAX_DAILY_PINS_PER_DIV} pins for {date_tag}")
            continue
        added = 0
        for n in range(1, MAX_DAILY_PINS_PER_DIV + 1):
            if added >= min(req_count, remaining):
                break
            pick = dict(pool[(len(catalog[div]) + n - 1) % len(pool)])
            item_id = f"{div.lower()}-pin-{date_tag}-{n:02d}"
            guid = f"{item_id}-v1"
            if guid in existing_guids:
                continue
            pick["id"] = item_id
            pick["div"] = div
            pick["filename"] = f"{item_id}.png"
            slug_base = pick.pop("slug_base")
            # HQ Directive #46 (P0-4): Unique `pin-<slug>-<date>` across ALL 3 divs (supported by 3사업부/functions/go/[slug].js:39)
            slug_suffix = f"-{date_tag}" if n == 1 else f"-{date_tag}-{n}"
            pick["slug"] = f"{slug_base}{slug_suffix}"[:32]
            pick["guid"] = guid
            pick["pub_iso"] = (now_utc - timedelta(minutes=5 * n)).isoformat()
            catalog[div].insert(0, pick)
            existing_guids.add(guid)
            added += 1
            print(f"[APPEND-DAILY] {div} -> {pick['filename']} (/go/{pick['slug']})")
        # Keep rolling window <= 50 items per Pinterest RSS recommendation
        catalog[div] = catalog[div][:50]
    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_rss_2_0(div: str, items: List[Dict[str, Any]], byte_sizes: Dict[str, int]) -> str:
    meta = SITE_META[div]
    domain = meta["domain"]
    channel_link = meta.get("link", f"{domain}/")
    self_rss = meta.get("self_rss", f"{domain}/pinterest-rss.xml")
    lang = meta.get("language", "en-us")
    now_rfc = format_datetime(datetime.now(timezone.utc))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        f"    <title>{xml_escape(meta['title'])}</title>",
        f"    <link>{xml_escape(channel_link)}</link>",
        f"    <description>{xml_escape(meta['description'])}</description>",
        f"    <language>{xml_escape(lang)}</language>",
        f"    <lastBuildDate>{now_rfc}</lastBuildDate>",
        f'    <atom:link href="{xml_escape(self_rss)}" rel="self" type="application/rss+xml" />',
    ]
    for idx_i, it in enumerate(items):
        img_url = f"{domain}/pins/{it['filename']}"
        link_url = f"{domain}/go/{it['slug']}"
        pub_dt = datetime.fromisoformat(it["pub_iso"])
        if pub_dt.tzinfo is None:
            pub_dt = pub_dt.replace(tzinfo=timezone.utc)
        pub_rfc = format_datetime(pub_dt)
        size_b = byte_sizes[it["filename"]]
        enriched_desc = enrich_rss_description_longtail(div, it["rss_description"], idx=idx_i)
        # Validate Zero-Hangul & Zero forbidden phrases
        check_blob = f"{it['rss_title']} {enriched_desc} {it.get('headline', '')} {it.get('subtitle', '')}"
        if HANGUL_RE.search(check_blob):
            raise RuntimeError(f"Hangul detected in {div} RSS item {it['id']}")
        if FORBIDDEN_RE.search(check_blob):
            raise RuntimeError(f"Forbidden term detected in {div} RSS item {it['id']}")
        lines.extend([
            "    <item>",
            f"      <title>{xml_escape(it['rss_title'])}</title>",
            f"      <link>{xml_escape(link_url)}</link>",
            f"      <description>{xml_escape(enriched_desc)}</description>",
            f'      <guid isPermaLink="false">{xml_escape(it["guid"])}</guid>',
            f"      <pubDate>{pub_rfc}</pubDate>",
            f'      <enclosure url="{xml_escape(img_url)}" length="{size_b}" type="image/png" />',
            f'      <media:content url="{xml_escape(img_url)}" medium="image" type="image/png" width="{PIN_W}" height="{PIN_H}" />',
            "    </item>",
        ])
    lines.extend(["  </channel>", "</rss>", ""])
    xml_text = "\n".join(lines)
    # Deterministic XML parse self-check
    ET.fromstring(xml_text.encode("utf-8"))
    return xml_text


def build_all(catalog: Dict[str, List[Dict[str, Any]]], divs: List[str] | None = None) -> None:
    target_divs = divs or list(ALL_DIVS)
    for div in target_divs:
        meta = SITE_META[div]
        base_dir = meta.get("base_dir")
        if base_dir is not None and not pathlib.Path(base_dir).exists():
            print(f"[SKIP {div}] division directory not present in this checkout: {base_dir}")
            continue
        primary_pin_dir = meta["pin_dirs"][0]
        if not primary_pin_dir.parent.exists():
            primary_pin_dir = meta["pin_dirs"][1] if len(meta["pin_dirs"]) > 1 else primary_pin_dir
        primary_pin_dir.mkdir(parents=True, exist_ok=True)
        byte_sizes: Dict[str, int] = {}

        for it in catalog[div]:
            out_png = primary_pin_dir / it["filename"]
            size_b = render_editorial_pin(it, out_png)
            # Verify exact 1000x1500 resolution via PIL reopen
            with Image.open(out_png) as im:
                if im.size != (PIN_W, PIN_H):
                    raise RuntimeError(f"Invalid PNG resolution for {out_png}: {im.size}")
            byte_sizes[it["filename"]] = size_b
            # Sync PNG to all division serving/staging dirs
            for ddir in meta["pin_dirs"]:
                if ddir == primary_pin_dir:
                    continue
                if ddir.parent.exists():
                    ddir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(out_png, ddir / it["filename"])
            print(f"[PNG {div}] {it['filename']} ({PIN_W}x{PIN_H}, {size_b:,}B) -> /go/{it['slug']}")

        rss_xml = build_rss_2_0(div, catalog[div], byte_sizes)
        for rp in meta["rss_paths"]:
            if rp.parent.exists():
                rp.write_text(rss_xml, encoding="utf-8", newline="\n")
                print(f"[RSS {div}] wrote {rp} ({len(catalog[div])} items, {len(rss_xml):,}B)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Pinterest Official RSS 2.0 XML + 1000x1500 PNG pins")
    parser.add_argument("--repo-root", type=str, default="", help="Override workspace or standalone division repo root (cross-platform CI)")
    parser.add_argument("--append-daily", action="store_true", help="Append 1-2 fresh daily pins before rebuilding RSS")
    parser.add_argument("--div", choices=["KFG", "TOM", "GBA", "ALL"], default="ALL", help="Target division (KFG, TOM, GBA, or ALL)")
    parser.add_argument("--count", type=int, default=1, help="Number of daily pins to append per division (1-2)")
    args = parser.parse_args()

    if args.repo_root:
        configure_repo_root(pathlib.Path(args.repo_root))

    catalog = load_or_init_catalog()
    if args.append_daily:
        append_daily_items(catalog, args.div, max(1, min(2, args.count)))
    target_divs = list(ALL_DIVS) if args.div == "ALL" else [args.div]
    build_all(catalog, divs=target_divs)
    print("[OK] Pinterest RSS 2.0 XML + 1000x1500 editorial PNG build complete!")


if __name__ == "__main__":
    main()
