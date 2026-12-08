#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/reels_frame_spec.py
================================================================================
Dream Company — Module 0 & Module 2 Shorts / Reels Frame & Cover Specification:
  - Canvas: 1080x1920 vertical video
  - Safe Area Box: x in [60, 960], y in [250, 1500]  => 900x1250 px strictly!
  - 0.0s micro-motion (zero frozen static cut) + <= 0.13s (4 frames @ 30fps)
    first concrete numeric hook (ZERO greeting / brand intro delay!)
  - Taste Cutoff Gate: >= 85/100 Fail-Closed (`taste_evaluator.py`)
  - Cover Option 2 (#68): Natural real-scene frame + 0% dark scrim + 1 light white
    headline line, ZERO bottom subtitle bar, ZERO AI 3D faces, ZERO paid price
  - Hardware Thermal Lock: FFmpeg max_workers=1, -threads 2, BelowNormal
================================================================================
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from caption_check import (  # noqa: E402
    DIRECTIVE70_PRICE_PREEXPOSURE_RE,
    FORBIDDEN_SANCTUARY_RE,
    load_cross_platform_font,
    wrap_text_atomic_tokens,
)

REELS_CANVAS_W = 1080
REELS_CANVAS_H = 1920
SAFE_X0 = 60
SAFE_X1 = 960
SAFE_Y0 = 250
SAFE_Y1 = 1500
SAFE_W = SAFE_X1 - SAFE_X0  # 900
SAFE_H = SAFE_Y1 - SAFE_Y0  # 1250

FIRST_NUMERIC_HOOK_MAX_SEC = 0.13  # 4 frames @ 30fps
TASTE_CUTOFF_SCORE = 85
FFMPEG_THERMAL_LOCK: Dict[str, Any] = {
    "max_workers": 1,
    "threads": 2,
    "priority": "BelowNormal",
}

GREETING_INTRO_BLOCK_RE = re.compile(
    r"^(?:안녕하세요|여러분|반갑습니다|hello|hi\s+everyone|welcome\s+back|こんにちは|皆さん|今回は|本日は)",
    flags=re.IGNORECASE,
)
NUMERIC_HOOK_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%|개월|ヶ月|년|年|cm|in|ft|원|円|\$|만|万|초|秒|분|分|세|歳|mo|yr|x)?")

# Division-specific subtitle & hook visual specs (Module 2)
DIV_REELS_SUBTITLE_SPEC: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "lang": "en",
        "font_px": 72,
        "y_range": (1180, 1400),
        "text_rgb": (255, 255, 255),
        "accent_rgb": (255, 215, 64),
        "bar_rgba": (0, 0, 0, 235),
        "max_lines": 2,
    },
    "GBA": {
        "lang": "ja",
        "font_px": 68,
        "y_range": (1180, 1400),
        "text_rgb": (255, 255, 255),
        "accent_rgb": (255, 215, 64),
        "bar_rgba": (0, 0, 0, 235),
        "max_lines": 2,
        "banned_words": ("【警告】", "NG行動", "危険"),
    },
    "KFG": {
        "lang": "en",
        "font_px": 72,
        "y_range": (1180, 1400),
        "text_rgb": (255, 255, 255),
        "bar_rgba": (0, 0, 0, 240),
        "max_lines": 2,
    },
    "KFK": {
        "lang": "ko",
        "font_px": 72,
        "y_range": (1180, 1400),
        "text_rgb": (255, 255, 255),
        "bar_rgba": (0, 0, 0, 240),
        "max_chars_per_line": 12,
        "max_lines": 2,
    },
    "HERO": {
        "lang": "ko",
        "font_px": 96,
        "min_font_px": 80,
        "y_range": (1100, 1380),
        "text_rgb": (255, 240, 180),  # Cream-yellow #FFF0B4 (ZERO gray text!)
        "bar_rgba": (0, 0, 0, 255),   # 100% solid black bar
        "max_chars_per_line": 9,
        "max_lines": 1,
        "min_hold_sec": 3.0,
    },
}


def validate_reels_frame_spec(
    div: str,
    overlay_boxes: Sequence[Tuple[int, int, int, int]],
    first_numeric_sec: float,
    opening_text: str,
    taste_score: int,
    cover_has_subtitle_bar: bool = False,
    cover_dark_scrim_alpha: float = 0.0,
    has_zero_sec_motion: bool = True,
) -> Dict[str, Any]:
    """
    Deterministic Fail-Closed validator for Module 2 Shorts/Reels frame, timing,
    85-point taste cutoff, and Directive #68 Option 2 clean cover compliance.
    """
    div_u = str(div or "").upper().strip()
    errors: List[str] = []

    for idx, (x0, y0, x1, y1) in enumerate(overlay_boxes):
        if x0 < SAFE_X0 or x1 > SAFE_X1 or y0 < SAFE_Y0 or y1 > SAFE_Y1:
            errors.append(
                f"BOX_{idx}_OUT_OF_900x1250_SAFE_AREA(got=({x0},{y0},{x1},{y1}),"
                f"allowed=({SAFE_X0},{SAFE_Y0},{SAFE_X1},{SAFE_Y1}))"
            )
        if x1 <= x0 or y1 <= y0:
            errors.append(f"BOX_{idx}_INVALID_DIMENSIONS")

    if float(first_numeric_sec) > FIRST_NUMERIC_HOOK_MAX_SEC + 1e-6:
        errors.append(
            f"FIRST_NUMERIC_HOOK_TOO_LATE({first_numeric_sec:.3f}s>{FIRST_NUMERIC_HOOK_MAX_SEC:.2f}s)"
        )
    if not has_zero_sec_motion:
        errors.append("STATIC_0S_CUT_FORBIDDEN_NEEDS_MICRO_MOTION")

    op = str(opening_text or "").strip()
    if GREETING_INTRO_BLOCK_RE.search(op):
        errors.append(f"GREETING_INTRO_FORBIDDEN:{op[:40]}")
    if div_u != "HERO" and not NUMERIC_HOOK_RE.search(op):
        errors.append(f"OPENING_MISSING_CONCRETE_NUMBER:{op[:50]}")
    if DIRECTIVE70_PRICE_PREEXPOSURE_RE.search(op):
        errors.append("DIRECTIVE70_PRICE_PREEXPOSURE_IN_OPENING")
    if FORBIDDEN_SANCTUARY_RE.search(op):
        errors.append("FORBIDDEN_SANCTUARY_TERM_IN_OPENING")
    if div_u == "GBA":
        for bw in DIV_REELS_SUBTITLE_SPEC["GBA"]["banned_words"]:
            if bw in op:
                errors.append(f"GBA_BANNED_ALARMIST_WORD:{bw}")

    if int(taste_score) < TASTE_CUTOFF_SCORE:
        errors.append(f"TASTE_BELOW_85_CUTOFF(score={taste_score}<{TASTE_CUTOFF_SCORE})")

    if cover_has_subtitle_bar:
        errors.append("COVER_SUBTITLE_BAR_OVERLAP_FORBIDDEN")
    if float(cover_dark_scrim_alpha) > 0.0:
        errors.append(f"COVER_OPTION2_DARK_SCRIM_FORBIDDEN(alpha={cover_dark_scrim_alpha})")

    return {
        "ok": len(errors) == 0,
        "division": div_u,
        "safe_box": [SAFE_X0, SAFE_Y0, SAFE_X1, SAFE_Y1],
        "safe_size": f"{SAFE_W}x{SAFE_H}",
        "first_numeric_sec": float(first_numeric_sec),
        "taste_score": int(taste_score),
        "ffmpeg_lock": FFMPEG_THERMAL_LOCK,
        "errors": errors,
    }


def render_clean_cover_option2_png(
    div: str,
    headline_1line: str,
    out_path: Path,
    bg_photo_path: Optional[Path] = None,
    stat_badge: str = "",
    canvas_size: Tuple[int, int] = (1080, 1350),
) -> Dict[str, Any]:
    """
    Directive #68 Option 2 Clean Cover Renderer:
      - Natural real photo background (center-cropped cleanly) or warm daylight studio tone
      - 0% dark full-frame scrim overlay (cover_dark_scrim_alpha = 0.0)
      - 0% bottom subtitle bar, 0% AI 3D faces
      - Crisp light 1-line white headline (soft subtle drop-shadow for legibility, NO dark box!)
    """
    div_u = str(div or "").upper().strip()
    lang = DIV_REELS_SUBTITLE_SPEC.get(div_u, {}).get("lang", "en")
    w, h = canvas_size

    if bg_photo_path is not None and Path(bg_photo_path).exists():
        src = Image.open(bg_photo_path).convert("RGB")
        sw, sh = src.size
        scale = max(w / max(1, sw), h / max(1, sh))
        nw, nh = max(w, int(round(sw * scale))), max(h, int(round(sh * scale)))
        resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
        left = (nw - w) // 2
        top = (nh - h) // 2
        img = resized.crop((left, top, left + w, top + h))
        bg_source = str(bg_photo_path)
    else:
        # Clean natural daylight editorial canvas (zero dark scrim, high contrast for white headline)
        base_map = {
            "TOM": (26, 60, 48),
            "KFG": (32, 74, 96),
            "GBA": (26, 60, 48),
            "HERO": (52, 78, 62),
            "KFK": (36, 86, 66),
        }
        r0, g0, b0 = base_map.get(div_u, (28, 64, 52))
        img = Image.new("RGB", (w, h), (r0, g0, b0))
        draw_bg = ImageDraw.Draw(img)
        # Subtle warm sunlit top-to-bottom natural gradient (NOT a dark scrim)
        for y in range(h):
            t = y / max(1, h - 1)
            c = (
                min(255, int(r0 + 22 * (1.0 - t))),
                min(255, int(g0 + 24 * (1.0 - t))),
                min(255, int(b0 + 18 * (1.0 - t))),
            )
            draw_bg.line([(0, y), (w, y)], fill=c)
        bg_source = "natural_daylight_editorial_fallback"

    draw = ImageDraw.Draw(img)
    clean_hl = re.sub(r"\s+", " ", str(headline_1line or "")).strip()
    if DIRECTIVE70_PRICE_PREEXPOSURE_RE.search(clean_hl):
        raise ValueError(f"[COVER_PRICE_PREEXPOSURE_BLOCKED] {clean_hl}")

    # Light white 1-line headline strictly inside center safe zone (no dark scrim!)
    max_text_w = w - 144  # 72px left/right margins
    f_hl = load_cross_platform_font(lang, 56, bold=False, serif=(lang == "en"))
    lines, f_hl = wrap_text_atomic_tokens(
        draw,
        clean_hl,
        f_hl,
        max_w=max_text_w,
        max_lines=1,
        lang=lang,
        min_font_size=28,
        start_font_size=56,
        bold=False,
        serif=(lang == "en"),
    )
    hl_txt = lines[0] if lines else clean_hl
    tw = draw.textlength(hl_txt, font=f_hl)
    tx = int((w - tw) // 2)
    ty = int(h * 0.44)
    # Soft 2px optical drop-shadow ONLY on glyphs (0% dark scrim box!)
    draw.text((tx + 2, ty + 2), hl_txt, font=f_hl, fill=(18, 24, 22))
    draw.text((tx, ty), hl_txt, font=f_hl, fill=(255, 255, 255))

    if stat_badge:
        f_st = load_cross_platform_font(lang, 92, bold=True)
        st_lines, f_st = wrap_text_atomic_tokens(
            draw,
            str(stat_badge).strip(),
            f_st,
            max_w=max_text_w,
            max_lines=1,
            lang=lang,
            min_font_size=44,
            start_font_size=92,
            bold=True,
        )
        st_txt = st_lines[0]
        stw = draw.textlength(st_txt, font=f_st)
        stx = int((w - stw) // 2)
        sty = int(h * 0.28)
        draw.text((stx + 2, sty + 2), st_txt, font=f_st, fill=(18, 24, 22))
        draw.text((stx, sty), st_txt, font=f_st, fill=(235, 198, 92))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return {
        "ok": True,
        "cover_mode": "DIRECTIVE68_OPTION_2_CLEAN",
        "dark_scrim_alpha": 0.0,
        "has_subtitle_bar": False,
        "bg_source": bg_source,
        "dimensions": f"{w}x{h}",
        "headline_1line": hl_txt,
        "out_path": str(out_path),
    }


if __name__ == "__main__":
    res = validate_reels_frame_spec(
        div="TOM",
        overlay_boxes=[(60, 260, 960, 1480)],
        first_numeric_sec=0.10,
        opening_text="SGOV 3.32% vs 0.01% broker sweep (As of Dec 2026)",
        taste_score=95,
    )
    assert res["ok"], res
    print(json.dumps(res, ensure_ascii=False))
