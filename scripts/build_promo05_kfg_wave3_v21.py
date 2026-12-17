#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
scripts/build_promo05_kfg_wave3_v21.py
================================================================================
Dream Company — PROMO-05 (KFG 2사업부 Wave 3·4 v2.1 Shorts 4-Pack Builder)
  - Strictly Flow 0cr (reuses 8 visually-audited 100% faceless American family home
    & growth-log clips from `kfg_new24_audit_sheet.png` + `kfg_seed4_sheet.png`:
    ZERO AI faces, ZERO cartoons, ZERO 3D skeletons, ZERO watermarks, 0% overlap!).
  - Strictly $0 Paid LLM, ZERO TTS (`tts_used=False`, acoustic parent BGM -14 LUFS),
    strictly serial FFmpeg (`max_workers=1`, `-threads 2`, `BELOW_NORMAL_NO_WINDOW`).
  - Completely separated 4-Pack (`14.5s` KFG profile target):
      * YT 2 (`yt_only`) + IG 2 (`ig_only`, `is_ai_generated=True`, emerald non-yellow
        end-card + 12/18+ Comment `'chart'` DM keyword CTA synced with official webhook
        `https://api.truthofmarket.com/api/webhook/meta-ig-comments`).
      * 8 unique vault clips (0% overlap), 4 unique SHA-256 hashes.
      * Bridged to US CDC 2000 3-field free check (`kisfitglobal.com/go/yt-b` & `/tools/`)
        and Polar.sh Offline Tracker Kit (`polar_cl_jARBNDr6BfRb5ZjkdkZL1xy3N9GWOi7UQ3Fzc3gIhI1?locale=en`)
        recorded strictly in structured `landing_funnel` metadata (ZERO paid prices & ZERO
        affiliates in SNS copy per #70 & GEMINI.md!).
  - Locked v2.1 Visual Spec:
      * Top 1-line `56px+` key metric header (`y=[SY0+12..SY0+162]`) — zero 3-row box!
      * Center visual window `y=[460..950]` has 0px dark scrim!
      * Zero-Hangul (`0건`), zero tofu glyphs, 0px Safe Zone intrusion (`x=[96..888), y=[288..1248)`).
  - Outputs isolated to `D:\드림컴퍼니\deliverables\_wave3_prep\promo05_kfg_20261217\`
    (0B live web changes, 0B 12/14~16 A/B queue or 12/17 live schedule changes).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

HQ_ROOT = Path(__file__).resolve().parent.parent
CLOUD_DIR = HQ_ROOT / "cloud_automation"
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

from pythonw_safe_io import WINDOWS_BELOW_NORMAL_NO_WINDOW, ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

import ig_deliverables_publisher as igp  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import shorts_v2_benchmark_renderer as v2r  # noqa: E402
import shorts_v2_compliance_gate as cgate  # noqa: E402
import shorts_v2_hook_scorer as hscore  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()

VAULT_KFG_DIR = HQ_ROOT / "flow_clip_vault" / "KFG"
BGM_PATH = CLOUD_DIR / "assets" / "bgm" / "parents_3040_acoustic_14lufs.mp3"
SFX_PATH = CLOUD_DIR / "assets" / "sfx" / "ui_tap_pop.wav"

OUT_ROOT = HQ_ROOT / "deliverables" / "_wave3_prep" / "promo05_kfg_20261217"
SHORTS_DIR = OUT_ROOT / "shorts_v21_kfg"
TMP_DIR = OUT_ROOT / "_tmp"

W, H, FPS = 1080, 1920, 30
SX0, SX1 = cgate.SAFE_X_MIN, cgate.SAFE_X_MAX  # 96 .. 888 (width 792)
SY0, SY1 = cgate.SAFE_Y_MIN, cgate.SAFE_Y_MAX  # 288 .. 1248 (height 960)
SAFE_CX = (SX0 + SX1) // 2  # 492

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")

# Strict KFG medical, affiliate, Hangul, and #70 paid-price guard
STRICT_KFG_FORBIDDEN_RE = re.compile(
    r"(?:\bdiagnos(?:e|is|tic)\b|\bprescri(?:be|ption)\b|\b119cm\b|\blemonsqueezy\b"
    r"|\bamazon\b|\bamzn\.to\b|\biherb\b|\baffiliate\b|\bsponsored\s+gumm"
    r"|\$\s*(?:8\.99|12\.99|19\.99|49(?:\.00)?)\b"
    r"|구독|무료|성장판|질병관리청)",
    re.I,
)

# 8 visually-audited (`kfg_new24_audit_sheet.png` + `kfg_seed4_sheet.png`) 100% faceless American home clips
# (2 unique clips x 4 videos = 8 unique clips, 0% overlap, 0 AI faces, 0 cartoons, 0 3D skeletons, 0 watermarks!)
CLIP_ASSIGNMENTS: Dict[str, List[Path]] = {
    "kfg_w3_yt_01_bone_age_2yr_tracker_v21": [
        VAULT_KFG_DIR / "flow_veo31_kfg_20261217_015840_40e97aae.mp4",           # Fresh 12/17: red kid sneakers beside white parent sneakers in sunlit hall
        VAULT_KFG_DIR / "seed_kfg_a1037ecd_Pencil_writing_on_notebook_paper_9.mp4",  # Tactile macro pencil logging height measurements in notebook
    ],
    "kfg_w3_yt_02_annual_2in_velocity_v21": [
        VAULT_KFG_DIR / "flow_veo31_kfg_20261211_014745_904d05e2.mp4",           # Golden-hour oak floor close-up of child & adult sneakers
        VAULT_KFG_DIR / "flow_veo31_kfg_20261217_023511_e85fbf17.mp4",           # Fresh 12/17: sunlit wooden study desk & open spiral growth notebook
    ],
    "kfg_w3_ig_01_10pm_door_sleep_v21": [
        VAULT_KFG_DIR / "flow_veo31_kfg_20261206_131917_a55056c5.mp4",           # 10 PM hallway with cracked bedroom door blue tablet glow
        VAULT_KFG_DIR / "flow_veo31_kfg_20261207_130252_2affdd37.mp4",           # Warm bedside lamp bedroom after screens-off bedtime routine
    ],
    "kfg_w3_ig_02_morning_protein_cdc_v21": [
        VAULT_KFG_DIR / "seed_kfg_c678926c_Breakfast_egg_on_plate_202b4b7b.mp4",  # Steaming protein breakfast egg & tomatoes in morning sunlight
        VAULT_KFG_DIR / "flow_veo31_kfg_20261206_170610_f36186c7.mp4",           # Sunlit American kitchen/dining table with clean printable tracker notebook
    ],
}

POLAR_OFFLINE_TRACKER_URL = "https://buy.polar.sh/polar_cl_jARBNDr6BfRb5ZjkdkZL1xy3N9GWOi7UQ3Fzc3gIhI1?locale=en"
POLAR_TIER_SLUGS = [
    "polar_cl_v2pLSQbvj13RJxb57w8fqVjZ4h2C7YopmPUDr3vxfG6",
    "polar_cl_p8DAvlbz7wPj6SOPKhHjT5aaNyA2F3I528A3c15nBND",
    "polar_cl_iCvFT7ApBXaG7fRlOqjqbrRwXx0caCgnuITrW3TKk0e",
]


def _assert_en_wrap_clean(lines: List[str], *, context: str) -> None:
    """Ensures no numeric or symbol split across wrapped English lines and zero Hangul."""
    blob = "\n".join(lines)
    if HANGUL_RE.search(blob):
        raise RuntimeError(f"[KFG ZERO_HANGUL VIOLATION] {context}: {blob!r}")
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if idx > 0 and s:
            prev = lines[idx - 1].strip()
            if prev and prev[-1].isdigit() and s[0].isdigit():
                raise RuntimeError(f"[EN_NUMERIC_SPLIT] {context}: {prev!r} / {s!r}")


def render_v21_en_overlay(
    *,
    kind: str,
    accent_rgb: Tuple[int, int, int],
    gold_rgb: Tuple[int, int, int],
    headline: str,
    highlight_kw: str = "",
    badge: str = "",
    metric_1line: str = "",
    subline: str = "",
    disclaimer: str = "",
    ig_emerald_endcard: bool = False,
    target_px: int = 66,
    min_px: int = 42,
) -> Tuple[Image.Image, Dict[str, Any]]:
    """
    KFG English v2.1 Spec Overlay Renderer (0px Safe Zone, 0px center scrim):
      - `body`: Top 1-line `56px+` key metric header (`y=[SY0+12..SY0+162]`) + 100% OPEN center
        (`y=[460..950]` = 0px dark scrim!) + compact lower subtitle glass pill + US CDC non-medical strip.
      - `endcard` with `ig_emerald_endcard=True`: Emerald/mint non-yellow palette (ZERO bright yellow pixels!).
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad_x = 26
    inner_x0 = SX0 + pad_x
    inner_x1 = SX1 - pad_x
    inner_w = inner_x1 - inner_x0  # 740px

    emerald_bright = (110, 231, 183)
    border_rgb = emerald_bright if ig_emerald_endcard else gold_rgb
    headline_fill = (232, 255, 245, 255) if ig_emerald_endcard else (gold_rgb[0], gold_rgb[1], gold_rgb[2], 255)

    chosen_px = min_px
    metric_px = 0
    metric_lines = 0
    center_scrim_px = 0

    if kind == "cover":
        v2r._draw_safe_panel(
            draw, SX0 + 10, SY0 + 140, SX1 - 11, SY1 - 180,
            fill=(10, 20, 18, 204),
            outline=(emerald_bright[0], emerald_bright[1], emerald_bright[2], 220),
            radius=30,
        )
        if badge:
            bf = v2r.load_font("en", 24)
            for bsz in (24, 22, 20, 18):
                cf = v2r.load_font("en", bsz)
                if v2r._measure(draw, badge, cf, 0)[0] <= inner_w - 36:
                    bf = cf
                    break
            bw, bh = v2r._measure(draw, badge, bf, 0)
            bx0 = max(inner_x0, SAFE_CX - (bw + 36) // 2)
            bx1 = min(inner_x1, bx0 + bw + 36)
            draw.rounded_rectangle([bx0, SY0 + 178, bx1, SY0 + 178 + bh + 20], radius=14, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 242))
            draw.text((bx0 + (bx1 - bx0 - bw) // 2, SY0 + 186), badge, font=bf, fill=(255, 255, 255, 255))

        chosen_f = v2r.load_font("en", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("en", px)
            lns = v2r._wrap_text(draw, headline, f, "en", inner_w - 20, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 18 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 20 and tot_h <= 340 and len(lns) <= 3:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_en_wrap_clean(chosen_lines, context=f"cover:{headline[:14]}")

        hs = [v2r._measure(draw, ln, chosen_f, 3)[1] for ln in chosen_lines]
        tot_h = sum(hs) + 18 * max(0, len(chosen_lines) - 1)
        cy = SY0 + 258 + max(0, (370 - tot_h) // 2)
        for ln in chosen_lines:
            lh = v2r._draw_text_with_accent_pill(
                draw, ln, highlight_kw, cy, chosen_f, accent_rgb,
                text_fill=(255, 253, 248, 255), stroke_w=3, inner_x0=inner_x0, inner_x1=inner_x1,
            )
            cy += lh + 18

        if subline:
            sf = v2r.load_font("en", 24)
            for ssz in (24, 22, 20, 18):
                cf = v2r.load_font("en", ssz)
                if v2r._measure(draw, subline, cf, 0)[0] <= inner_w - 24:
                    sf = cf
                    break
            sw, _ = v2r._measure(draw, subline, sf, 0)
            draw.text((SAFE_CX - sw // 2, SY1 - 246), subline, font=sf, fill=(emerald_bright[0], emerald_bright[1], emerald_bright[2], 255))

    elif kind == "hook":
        v2r._draw_safe_panel(
            draw, SX0 + 12, SY0 + 16, SX1 - 13, SY0 + 290,
            fill=(10, 20, 18, 178),
            outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 210),
            radius=24,
        )
        chosen_f = v2r.load_font("en", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("en", px)
            lns = v2r._wrap_text(draw, headline, f, "en", inner_w - 24, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 16 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 24 and tot_h <= 230 and len(lns) <= 3:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_en_wrap_clean(chosen_lines, context=f"hook:{headline[:14]}")

        hs = [v2r._measure(draw, ln, chosen_f, 3)[1] for ln in chosen_lines]
        tot_h = sum(hs) + 16 * max(0, len(chosen_lines) - 1)
        cy = SY0 + 16 + max(16, (274 - tot_h) // 2)
        for ln in chosen_lines:
            lh = v2r._draw_text_with_accent_pill(
                draw, ln, highlight_kw, cy, chosen_f, accent_rgb,
                stroke_w=3, inner_x0=inner_x0, inner_x1=inner_x1,
            )
            cy += lh + 16

    elif kind == "body":
        if metric_1line:
            top_y0, top_y1 = SY0 + 12, SY0 + 162  # 300 .. 450
            v2r._draw_safe_panel(
                draw, SX0 + 12, top_y0, SX1 - 13, top_y1,
                fill=(10, 20, 18, 178),
                outline=(emerald_bright[0], emerald_bright[1], emerald_bright[2], 200),
                radius=22,
            )
            if badge:
                bf = v2r.load_font("en", 22)
                for bsz in (22, 20, 18):
                    cf = v2r.load_font("en", bsz)
                    if v2r._measure(draw, badge, cf, 0)[0] <= inner_w - 16:
                        bf = cf
                        break
                bw, _ = v2r._measure(draw, badge, bf, 0)
                draw.text((SAFE_CX - bw // 2, top_y0 + 14), badge, font=bf, fill=(emerald_bright[0], emerald_bright[1], emerald_bright[2], 255))

            mf = v2r.load_font("en", 56)
            metric_px = 56
            for msz in (62, 60, 58, 56):
                cf = v2r.load_font("en", msz)
                if v2r._measure(draw, metric_1line, cf, 3)[0] <= inner_w - 12:
                    mf = cf
                    metric_px = msz
                    break
            mw, mh = v2r._measure(draw, metric_1line, mf, 3)
            if mw > inner_w - 8:
                raise RuntimeError(f"[v2.1 EN METRIC OVERFLOW] 1-line 56px+ metric too wide ({mw}px): {metric_1line!r}")
            metric_lines = 1
            my = top_y0 + (54 if badge else max(18, (top_y1 - top_y0 - mh) // 2))
            mx = SAFE_CX - mw // 2
            draw.text((mx, my + 3), metric_1line, font=mf, fill=(0, 0, 0, 190), stroke_width=4, stroke_fill=(0, 0, 0, 190))
            draw.text((mx, my), metric_1line, font=mf, fill=(255, 253, 248, 255), stroke_width=3, stroke_fill=(8, 16, 14, 250))

        band_y0 = SY1 - 286  # 962
        band_y1 = SY1 - (68 if disclaimer else 20)  # 1180
        v2r._draw_safe_panel(draw, SX0 + 12, band_y0, SX1 - 13, band_y1, fill=(10, 20, 18, 172), radius=24)
        chosen_f = v2r.load_font("en", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("en", px)
            lns = v2r._wrap_text(draw, headline, f, "en", inner_w - 24, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 14 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 24 and tot_h <= (band_y1 - band_y0 - 26) and len(lns) <= 2:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_en_wrap_clean(chosen_lines, context=f"body:{headline[:14]}")

        hs = [v2r._measure(draw, ln, chosen_f, 3)[1] for ln in chosen_lines]
        tot_h = sum(hs) + 14 * max(0, len(chosen_lines) - 1)
        cy = band_y0 + max(12, (band_y1 - band_y0 - tot_h) // 2)
        for ln in chosen_lines:
            lh = v2r._draw_text_with_accent_pill(
                draw, ln, highlight_kw, cy, chosen_f, accent_rgb,
                stroke_w=3, inner_x0=inner_x0, inner_x1=inner_x1,
            )
            cy += lh + 14

        if disclaimer:
            df = v2r.load_font("en", 19)
            for dsz in (19, 17, 15):
                cf = v2r.load_font("en", dsz)
                if v2r._measure(draw, disclaimer, cf, 0)[0] <= inner_w - 12:
                    df = cf
                    break
            dw, dh = v2r._measure(draw, disclaimer, df, 0)
            v2r._draw_safe_panel(draw, SX0 + 18, SY1 - 56, SX1 - 19, SY1 - 12, fill=(10, 20, 18, 165), radius=12)
            draw.text((SAFE_CX - dw // 2, SY1 - 56 + max(4, (44 - dh) // 2)), disclaimer, font=df, fill=(232, 244, 240, 250))

        arr_chk = np.asarray(img, dtype=np.uint8)
        center_scrim_px = int(np.count_nonzero(arr_chk[460:950, :, 3]))
        if center_scrim_px != 0:
            raise RuntimeError(f"[v2.1 EN CENTER SCRIM VIOLATION] Expected 0px in y=[460..950], got {center_scrim_px}px")

    else:  # endcard (IG emerald non-yellow vs YT warm emerald-gold)
        v2r._draw_safe_panel(
            draw, SX0 + 12, SY0 + 360, SX1 - 13, SY1 - 60,
            fill=(10, 24, 20, 214) if ig_emerald_endcard else (10, 18, 22, 212),
            outline=(border_rgb[0], border_rgb[1], border_rgb[2], 230),
            radius=28,
        )
        if badge:
            bf = v2r.load_font("en", 24)
            for bsz in (24, 22, 20, 18):
                cf = v2r.load_font("en", bsz)
                if v2r._measure(draw, badge, cf, 0)[0] <= inner_w - 24:
                    bf = cf
                    break
            bw, _ = v2r._measure(draw, badge, bf, 0)
            draw.text((SAFE_CX - bw // 2, SY0 + 392), badge, font=bf, fill=(border_rgb[0], border_rgb[1], border_rgb[2], 255))

        chosen_f = v2r.load_font("en", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("en", px)
            lns = v2r._wrap_text(draw, headline, f, "en", inner_w - 28, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 16 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 28 and tot_h <= 250 and len(lns) <= 3:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_en_wrap_clean(chosen_lines, context=f"endcard:{headline[:14]}")

        hs = [v2r._measure(draw, ln, chosen_f, 3)[1] for ln in chosen_lines]
        tot_h = sum(hs) + 16 * max(0, len(chosen_lines) - 1)
        cy = SY0 + 448 + max(8, (250 - tot_h) // 2)
        for ln in chosen_lines:
            lh = v2r._draw_text_with_accent_pill(
                draw, ln, highlight_kw, cy, chosen_f, accent_rgb,
                text_fill=headline_fill, stroke_w=3,
                inner_x0=inner_x0, inner_x1=inner_x1,
            )
            cy += lh + 16

        if subline:
            sf = v2r.load_font("en", 18)
            for ssz in (24, 22, 20, 18):
                cf = v2r.load_font("en", ssz)
                if v2r._measure(draw, subline, cf, 0)[0] <= inner_w - 20:
                    sf = cf
                    break
            sw, _ = v2r._measure(draw, subline, sf, 0)
            draw.text((SAFE_CX - sw // 2, SY1 - 180), subline, font=sf, fill=(246, 250, 248, 255))

        if disclaimer:
            df = v2r.load_font("en", 19)
            for dsz in (19, 17, 15):
                cf = v2r.load_font("en", dsz)
                if v2r._measure(draw, disclaimer, cf, 0)[0] <= inner_w - 16:
                    df = cf
                    break
            dw, _ = v2r._measure(draw, disclaimer, df, 0)
            draw.text((SAFE_CX - dw // 2, SY1 - 122), disclaimer, font=df, fill=(214, 232, 226, 245))

        if ig_emerald_endcard:
            arr_ig = np.asarray(img, dtype=np.uint8)
            yellow_mask = (arr_ig[:, :, 3] > 120) & (arr_ig[:, :, 0] > 220) & (arr_ig[:, :, 1] > 200) & (arr_ig[:, :, 2] < 80)
            if int(np.count_nonzero(yellow_mask)) > 0:
                raise RuntimeError("[KFG IG ENDCARD] Bright yellow pixels detected on emerald IG endcard!")

    sz_audit = cgate.assert_overlay_safe_zone_zero_intrusion(img, context=f"{kind}:{headline[:14]}")
    arr_full = np.asarray(img, dtype=np.uint8)
    coverage_pct = round(100.0 * float(np.count_nonzero(arr_full[:, :, 3])) / float(W * H), 2)
    sz_audit.update({
        "rendered_px": chosen_px,
        "metric_1line_px": metric_px,
        "metric_1line_count": metric_lines,
        "center_scrim_px": center_scrim_px,
        "overlay_coverage_pct": coverage_pct,
    })
    return img, sz_audit


def _compute_frame_mad(im1: Image.Image, im2: Image.Image) -> float:
    a = np.asarray(im1.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), dtype=np.float32)
    b = np.asarray(im2.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), dtype=np.float32)
    return round(float(np.mean(np.abs(a - b))), 2)


def _probe_mp4_meta(mp4_path: Path) -> Dict[str, Any]:
    cmd = [FFMPEG_EXE, "-nostats", "-threads", "2", "-i", str(mp4_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=WINDOWS_BELOW_NORMAL_NO_WINDOW)
    err = r.stderr or ""
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    dur = round(int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3)), 2) if m_dur else 0.0
    sha = hashlib.sha256(mp4_path.read_bytes()).hexdigest()
    return {
        "duration_sec": dur,
        "is_1080x1920": "1080x1920" in err,
        "has_h264": "h264" in err.lower(),
        "has_aac_audio": "aac" in err.lower(),
        "size_bytes": mp4_path.stat().st_size,
        "sha256": sha,
        "sha256_16": sha[:16],
    }


def _build_qa_sheet_4x3(items: List[Dict[str, Any]], out_png: Path) -> None:
    tile_w, tile_h = 340, 604
    header_h = 44
    pad = 16
    row_h = tile_h + header_h + pad
    sheet_w = pad + 3 * (tile_w + pad)
    sheet_h = 78 + len(items) * row_h + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (14, 18, 22))
    draw = ImageDraw.Draw(sheet)
    title_f = v2r.load_font("en", 18)
    lbl_f = v2r.load_font("en", 12)

    draw.text(
        (pad, 16),
        "PROMO-05 KFG Wave 3-4 v2.1 QA Sheet (4x3: YT x2 + IG x2) — 0.5s Cover / 5.0s 1-Line 56px+ Metric / End-Card",
        font=title_f,
        fill=(248, 250, 246),
    )
    draw.text(
        (pad, 44),
        "Flow 0cr (8 Faceless US Home Clips, 0 AI Faces, 0 Affiliates, 0 Hangul) | 0px Center Scrim | 0px Safe Zone | 14.5s",
        font=lbl_f,
        fill=(110, 235, 195),
    )

    col_names = ["1) 0.5s COVER", "2) 5.0s v2.1 METRIC", "3) END-CARD"]
    for r_idx, it in enumerate(items):
        mp4 = Path(it["mp4_path"])
        y_top = 78 + r_idx * row_h
        tag = f"{it['platform_track'].upper()} · {it['short_id'].replace('kfg_w3_', '')}"
        for c_idx, sec in enumerate(it["qa_sample_sec"]):
            x_left = pad + c_idx * (tile_w + pad)
            fr = v2r._extract_frame_full(mp4, sec).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            fr_guided = v2r._draw_safe_zone_guides_on_tile(fr)
            draw.text(
                (x_left + 2, y_top + 12),
                f"{tag[:24]} | {col_names[c_idx]} (@{sec:.1f}s)",
                font=lbl_f,
                fill=(130, 245, 200) if c_idx == 2 else (225, 238, 234),
            )
            sheet.paste(fr_guided, (x_left, y_top + header_h))

    sheet.save(out_png, "PNG")


def _build_4_specs() -> List[Dict[str, Any]]:
    """
    4 completely distinct KFG Wave 3-4 v2.1 specs (`YT x2` + `IG x2`, `14.5s` KFG target):
      - 3-field US CDC 2000 percentile check (Sex, Age, Height in ft/in) + Offline Printable Growth Tracker Kit bridge.
      - IG captions natively include the 12/18+ official webhook Comment `'chart'` DM CTA!
      - Zero Hangul, zero medical bans, zero affiliates, zero #70 paid prices in SNS copy!
    """
    en_disc = "US CDC 2000 public reference · Educational only, not medical advice"
    ig_dm_cta = igp.IG_DM_KEYWORD_CTA_BY_DIV["KFG"]
    return [
        # ======================== YT-01 (Bone-Age ±2yr Delta-t + Offline Pediatric Tracker) ========================
        {
            "short_id": "kfg_w3_yt_01_bone_age_2yr_tracker_v21",
            "platform_track": "yt_only",
            "story_archetype": "bone_age_2yr_gap_offline_pediatric_tracker",
            "duration_sec": 14.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_parent_question", "text": "Bone age +2 yrs: your child's %?"},
                {"id": "H2", "format_family": "numeric_parent_question", "text": "Children grow at different skeletal paces"},
                {"id": "H3", "format_family": "numeric_parent_question", "text": "Same 4 ft 6 in, 3-inch gap: why?"},
            ],
            "cover_badge": "US CDC 2000 · BONE-AGE DELTA-T",
            "cover_kw": "+2 yrs",
            "cover_sub": "Free 30s 3-field check · Zero supplement ads",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 6.0,
                    "badge": "SAME HEIGHT · DIFFERENT GROWTH LANE",
                    "metric_1line": "Bone Age ±2 yrs -> 3 in",
                    "headline": "Two 10-year-olds can finish 3 inches apart",
                    "kw": "3 inches",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 6.0, "t1": 9.5,
                    "badge": "3-FIELD US CDC 2000 PERCENTILE CHECK",
                    "metric_1line": "Sex · Age · Height (ft/in)",
                    "headline": "Check exact age-in-months before the visit",
                    "kw": "age-in-months",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 9.5, "t1": 12.0,
                    "badge": "PRINTABLE OFFLINE GROWTH TRACKER",
                    "metric_1line": "30s Free · Printable Log",
                    "headline": "Bring a 1-page curve to your pediatrician",
                    "kw": "1-page curve",
                    "disclaimer": en_disc,
                },
            ],
            "endcard": {
                "t0": 12.0, "t1": 14.5,
                "badge": "KISFIT GLOBAL · US CDC 2000",
                "headline": "Link in description\nkisfitglobal.com ↓",
                "kw": "Link in description",
                "subline": "Free 30s US CDC check + printable offline growth tracker",
                "disclaimer": en_disc,
            },
            "yt_title": "Bone Age +2 Yrs: Why Same-Height Kids Finish 3 Inches Apart | US CDC #Shorts",
            "yt_description": (
                "Two 10-year-olds stand at the exact same 4 ft 6 in height, yet a 2-year bone-age gap can shift final adult height by nearly 3 inches.\n\n"
                "Run our free 30-second 3-field (Sex, Age, Height in ft/in) US CDC 2000 percentile check and grab the printable offline growth tracker kit (zero supplement ads):\n"
                "https://kisfitglobal.com/go/yt-b\n"
                "All US CDC 2000 growth calculators & printable visit prep tools:\n"
                "https://kisfitglobal.com/tools/\n\n"
                "Educational reference based on public US CDC 2000 growth charts; not medical advice.\n\n"
                "#Shorts #ChildGrowth #USCDC #BoneAge #ParentingTips"
            ),
            "yt_first_comment": (
                "Free 30s 3-field (Sex, Age, Height) US CDC 2000 percentile check & printable offline tracker (zero supplement ads): https://kisfitglobal.com/go/yt-b\n\n"
                "Drop your child's age and height (ft/in) below — Bone Age optional! (Educational reference based on public US CDC 2000 charts; not medical advice.)"
            ),
            "ig_caption": "",
        },
        # ======================== YT-02 (Annual <2 in/yr Velocity & Monthly Wall Log) ========================
        {
            "short_id": "kfg_w3_yt_02_annual_2in_velocity_v21",
            "platform_track": "yt_only",
            "story_archetype": "annual_under_2in_growth_velocity_wall_log",
            "duration_sec": 14.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_parent_question", "text": "Under 2 in/yr: your child's pace?"},
                {"id": "H2", "format_family": "numeric_parent_question", "text": "Tracking annual height growth helps parents"},
                {"id": "H3", "format_family": "numeric_parent_question", "text": "Same sneakers 1 year: what's their %?"},
            ],
            "cover_badge": "US CDC 2000 · ANNUAL GROWTH PACE",
            "cover_kw": "2 in/yr",
            "cover_sub": "Same shoe size all year? Check pace in 30s",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 6.0,
                    "badge": "ELEMENTARY GROWTH SPEED BENCHMARK",
                    "metric_1line": "Typical: 2.0 to 2.5 in/yr",
                    "headline": "Under 2 inches a year deserves a calm log",
                    "kw": "2 inches",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 6.0, "t1": 9.5,
                    "badge": "STOP GUESSING FROM CLASS PHOTOS",
                    "metric_1line": "Barefoot AM Wall Check",
                    "headline": "Measure same time every 90 days on US CDC",
                    "kw": "90 days",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 9.5, "t1": 12.0,
                    "badge": "OFFLINE PRINTABLE WALL & VISIT LOG",
                    "metric_1line": "Zero Ads · 30s Free Check",
                    "headline": "Plot exact percentile curve before checkup",
                    "kw": "percentile curve",
                    "disclaimer": en_disc,
                },
            ],
            "endcard": {
                "t0": 12.0, "t1": 14.5,
                "badge": "KISFIT GLOBAL · VELOCITY CHECK",
                "headline": "Link in description\nkisfitglobal.com ↓",
                "kw": "Link in description",
                "subline": "Free 30s US CDC velocity check + offline printable tracker",
                "disclaimer": en_disc,
            },
            "yt_title": "Under 2 Inches a Year? Check Your Child's US CDC Growth Pace in 30s #Shorts",
            "yt_description": (
                "Same sneakers for 12 straight months? Pre-puberty kids typically grow 2.0 to 2.5 inches per year — tracking exact annual velocity beats guessing from school photos.\n\n"
                "Check your child's 3-field (Sex, Age, Height in ft/in) US CDC 2000 percentile and download our printable offline growth tracker kit (zero supplement ads):\n"
                "https://kisfitglobal.com/go/yt-b\n"
                "Free US CDC 2000 velocity & height calculators:\n"
                "https://kisfitglobal.com/tools/\n\n"
                "Educational reference based on public US CDC 2000 charts; not medical advice.\n\n"
                "#Shorts #GrowthVelocity #USCDC #ChildHeight #ParentingGuide"
            ),
            "yt_first_comment": (
                "Check your child's annual growth pace (in/yr) on official US CDC 2000 charts free in 30s: https://kisfitglobal.com/go/yt-b\n\n"
                "How many inches did your child grow in the last 12 months? (Educational reference based on US CDC 2000 tables; not medical advice.)"
            ),
            "ig_caption": "",
        },
        # ======================== IG-01 (10 PM Cracked Door Tablet Glow & Sleep Window + Comment 'chart' CTA) ========================
        {
            "short_id": "kfg_w3_ig_01_10pm_door_sleep_v21",
            "platform_track": "ig_only",
            "story_archetype": "10pm_door_crack_sleep_routine_offline_tracker",
            "duration_sec": 14.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_parent_question", "text": "10 PM tablet glow: your child's %?"},
                {"id": "H2", "format_family": "numeric_parent_question", "text": "Early lights-out routines support steady rest"},
                {"id": "H3", "format_family": "numeric_parent_question", "text": "9:30 PM lights out: what's their pace?"},
            ],
            "cover_badge": "10 PM HALLWAY STORY · US CDC 2000",
            "cover_kw": "10 PM",
            "cover_sub": "Before pricey gummies · 30s free CDC check",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 6.0,
                    "badge": "THE 10 PM CRACKED-DOOR SCREEN HABIT",
                    "metric_1line": "9:30 PM Screens Off",
                    "headline": "Deep early sleep beats crowded late nights",
                    "kw": "early sleep",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 6.0, "t1": 9.5,
                    "badge": "TRACK HABITS ON A REAL CURVE",
                    "metric_1line": "Monthly Barefoot Log",
                    "headline": "Compare 6-month pace on US CDC 2000 tables",
                    "kw": "6-month pace",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 9.5, "t1": 12.0,
                    "badge": "ZERO SUPPLEMENT ADS · PRINTABLE KIT",
                    "metric_1line": "30s Free · 3-Field Check",
                    "headline": "Check percentile & print your home tracker",
                    "kw": "home tracker",
                    "disclaimer": en_disc,
                },
            ],
            "endcard": {
                "t0": 12.0, "t1": 14.5,
                "badge": "KISFIT GLOBAL · PRINTABLE TRACKER",
                "headline": "@kisfitglobal\nTap profile link ↑",
                "kw": "profile link",
                "subline": "Free 30s US CDC check + printable offline tracker (zero ads)",
                "disclaimer": en_disc,
            },
            "yt_title": "",
            "yt_description": "",
            "yt_first_comment": "",
            "ig_caption": (
                "That blue light under the bedroom door at 10 PM adds up fast. Moving screens out of the bedroom by 9:30 PM and logging barefoot morning height once a month replaced nightly guesswork with calm US CDC 2000 data.\n\n"
                "Check your child's exact 3-field (Sex, Age, Height in ft/in) US CDC 2000 percentile free in 30 seconds at @kisfitglobal profile link (kisfitglobal.com/tools/) — zero supplement ads, plus an optional printable offline growth tracker for pediatric visits.\n\n"
                f"{ig_dm_cta}\n\n"
                "What time are lights out on school nights in your house?\n\n"
                "Educational parenting guide based on public US CDC 2000 growth charts. Not medical advice.\n\n"
                "#ChildGrowth #USCDC #KidsSleepRoutine #GrowthChart #ParentingTips"
            ),
        },
        # ======================== IG-02 (Protein Breakfast vs Gummies + 11-Month Birth-Month Gap + Comment 'chart' CTA) ========================
        {
            "short_id": "kfg_w3_ig_02_morning_protein_cdc_v21",
            "platform_track": "ig_only",
            "story_archetype": "home_protein_breakfast_zero_gummies_cdc_tracker",
            "duration_sec": 14.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_parent_question", "text": "Skip height gummies: your child's %?"},
                {"id": "H2", "format_family": "numeric_parent_question", "text": "Whole-food morning protein supports daily habits"},
                {"id": "H3", "format_family": "numeric_parent_question", "text": "Real breakfast + 30s check: what %?"},
            ],
            "cover_badge": "ZERO SUPPLEMENT ADS · US CDC 2000",
            "cover_kw": "height gummies",
            "cover_sub": "Whole-food breakfast + monthly US CDC curve",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 6.0,
                    "badge": "REAL KITCHEN BASICS OVER HYPE",
                    "metric_1line": "Eggs + Sleep + CDC Log",
                    "headline": "Steady protein meals beat flashy gummy ads",
                    "kw": "protein meals",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 6.0, "t1": 9.5,
                    "badge": "AGE-IN-MONTHS NOT GRADE LEVEL",
                    "metric_1line": "Jan vs Dec = 11 Mo Gap",
                    "headline": "Plot exact months on US CDC 2000 percentiles",
                    "kw": "exact months",
                    "disclaimer": en_disc,
                },
                {
                    "t0": 9.5, "t1": 12.0,
                    "badge": "AD-FREE PARENT GROWTH TRACKER",
                    "metric_1line": "30s Free · Offline Sheet",
                    "headline": "Save your child's curve for the next checkup",
                    "kw": "next checkup",
                    "disclaimer": en_disc,
                },
            ],
            "endcard": {
                "t0": 12.0, "t1": 14.5,
                "badge": "KISFIT GLOBAL · AD-FREE GUIDE",
                "headline": "@kisfitglobal\nTap profile link ↑",
                "kw": "profile link",
                "subline": "Free 30s US CDC 2000 percentile + printable growth tracker",
                "disclaimer": en_disc,
            },
            "yt_title": "",
            "yt_description": "",
            "yt_first_comment": "",
            "ig_caption": (
                "Before buying pricey height gummies, look at two basics: real protein on the breakfast plate and your child's exact age-in-months US CDC 2000 curve (remembering January vs December classmates are 11 months apart).\n\n"
                "Run the free 30-second 3-field (Sex, Age, Height in ft/in) US CDC 2000 percentile check via @kisfitglobal profile link (kisfitglobal.com/tools/) — zero supplement ads, plus a printable offline growth tracker ready for your pediatrician.\n\n"
                f"{ig_dm_cta}\n\n"
                "What's your go-to protein breakfast on busy school mornings?\n\n"
                "Educational parenting guide based on public US CDC 2000 growth charts. Not medical advice.\n\n"
                "#ChildGrowth #USCDC #KidsNutrition #GrowthChart #ParentingHacks"
            ),
        },
    ]


def run_build_promo05_kfg_4pack() -> Dict[str, Any]:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    SHORTS_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    profiles_root = hscore.load_niche_profiles()
    kfg_prof = profiles_root["divisions"]["KFG"]
    accent_rgb = tuple(kfg_prof["accent_pill_rgb"])
    gold_rgb = tuple(kfg_prof["accent_gold_rgb"])

    # Assert 8 unique visually-audited faceless US home clips exist & 0% overlap!
    all_assigned: List[str] = []
    for sid, clip_paths_cfg in CLIP_ASSIGNMENTS.items():
        assert len(clip_paths_cfg) == 2, f"{sid} must have 2 unique clips"
        for p in clip_paths_cfg:
            assert p.is_file() and p.stat().st_size > 200_000, f"Missing KFG vault clip: {p}"
            all_assigned.append(str(p.resolve()))
    assert len(set(all_assigned)) == 8, f"Expected 8 unique KFG clips, got {len(set(all_assigned))}"

    specs = _build_4_specs()
    results: List[Dict[str, Any]] = []

    for sp in specs:
        sid = sp["short_id"]
        track = sp["platform_track"]
        dur = float(sp["duration_sec"])
        clip_paths = CLIP_ASSIGNMENTS[sid]
        clip_names = [p.name for p in clip_paths]

        hook_eval = hscore.select_best_hook_from_3("KFG", sp["hook_candidates"], profiles=profiles_root)
        winner_hook = hook_eval["winner_text"]

        ec = sp["endcard"]
        yt_title = sp["yt_title"]
        yt_desc = sp["yt_description"]
        yt_fc = sp["yt_first_comment"]
        ig_cap = sp["ig_caption"]

        primary_copy = yt_desc if track == "yt_only" else ig_cap
        if track == "yt_only":
            assert "@kisfitglobal" not in yt_desc.lower(), f"[{sid}] IG @kisfitglobal bleed in YT desc!"
            assert "comment 'chart'" not in yt_desc.lower(), f"[{sid}] IG DM CTA bleed in YT desc!"
            assert "#Shorts" in yt_title and "#Shorts" in yt_desc
            assert len(yt_title) <= 95
        else:
            assert "/go/yt" not in ig_cap.lower() and "/go/yt" not in ec["subline"].lower(), f"[{sid}] /go/yt leaked in IG!"
            assert "Comment 'chart'" in ig_cap, f"[{sid}] Missing 12/18+ KFG IG Comment 'chart' CTA!"
            igp.assert_caption_compliance("KFG", ig_cap)

        screen_texts = [sp["cover_badge"], winner_hook, sp["cover_sub"], ec["badge"], ec["headline"], ec["subline"], ec["disclaimer"]]
        for hc in sp["body_cues"]:
            screen_texts.extend([hc["badge"], hc["metric_1line"], hc["headline"], hc["disclaimer"]])

        all_sns_blob = "\n".join(screen_texts + [yt_title, yt_desc, yt_fc, ig_cap])
        if HANGUL_RE.search(all_sns_blob):
            raise RuntimeError(f"[{sid}] ZERO-HANGUL VIOLATION in KFG SNS copy!")
        m_bad = STRICT_KFG_FORBIDDEN_RE.search(all_sns_blob)
        if m_bad:
            raise RuntimeError(f"[{sid}] FORBIDDEN KFG MEDICAL/AFFILIATE/PRICE TOKEN DETECTED: {m_bad.group(0)!r}")

        comp_res = cgate.assert_division_compliance_5gates(
            "KFG",
            profile=kfg_prof,
            on_screen_texts=screen_texts,
            caption_text=primary_copy,
            tts_used=False,
        )
        ok_phg, errs_phg = phg.check_promo_hard_gate(
            "KFG",
            primary_copy,
            surface="youtube_description" if track == "yt_only" else "ig_caption",
        )
        if not ok_phg:
            raise RuntimeError(f"[{sid}] promo_hard_gate failed: {errs_phg}")

        # Render v2.1 Overlays (0px Safe Zone + 56px+ 1-line metric + 0px center scrim + emerald IG endcard!)
        ov_specs: List[Tuple[float, float, Path]] = []
        sz_audits: List[Dict[str, Any]] = []

        cov_img, cov_sz = render_v21_en_overlay(
            kind="cover", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
            headline=winner_hook, highlight_kw=sp["cover_kw"], badge=sp["cover_badge"], subline=sp["cover_sub"],
            target_px=66, min_px=42,
        )
        cov_p = TMP_DIR / f"{sid}_00_cover.png"
        cov_img.save(cov_p, "PNG")
        ov_specs.append((0.0, 0.55, cov_p))
        sz_audits.append(cov_sz)

        hk_img, hk_sz = render_v21_en_overlay(
            kind="hook", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
            headline=winner_hook, highlight_kw=sp["cover_kw"],
            target_px=62, min_px=42,
        )
        hk_p = TMP_DIR / f"{sid}_01_hook.png"
        hk_img.save(hk_p, "PNG")
        ov_specs.append((0.55, 2.0, hk_p))
        sz_audits.append(hk_sz)

        body_metric_pxs: List[int] = []
        body_center_scrim_pxs: List[int] = []
        body_coverages: List[float] = []
        for b_idx, hc in enumerate(sp["body_cues"], start=2):
            b_img, b_sz = render_v21_en_overlay(
                kind="body", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
                headline=hc["headline"], highlight_kw=hc["kw"], badge=hc["badge"],
                metric_1line=hc["metric_1line"], disclaimer=hc["disclaimer"],
                target_px=56, min_px=40,
            )
            bp = TMP_DIR / f"{sid}_{b_idx:02d}_body.png"
            b_img.save(bp, "PNG")
            ov_specs.append((float(hc["t0"]), float(hc["t1"]), bp))
            sz_audits.append(b_sz)
            body_metric_pxs.append(int(b_sz["metric_1line_px"]))
            body_center_scrim_pxs.append(int(b_sz["center_scrim_px"]))
            body_coverages.append(float(b_sz["overlay_coverage_pct"]))

        ec_img, ec_sz = render_v21_en_overlay(
            kind="endcard", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
            headline=ec["headline"], highlight_kw=ec["kw"], badge=ec["badge"],
            subline=ec["subline"], disclaimer=ec["disclaimer"],
            ig_emerald_endcard=(track == "ig_only"),
            target_px=58, min_px=40,
        )
        ec_p = TMP_DIR / f"{sid}_99_endcard.png"
        ec_img.save(ec_p, "PNG")
        ov_specs.append((float(ec["t0"]), float(ec["t1"]), ec_p))
        sz_audits.append(ec_sz)

        assert min(body_metric_pxs) >= 56, f"[{sid}] metric_1line_px < 56: {body_metric_pxs}"
        assert max(body_center_scrim_pxs) == 0, f"[{sid}] center scrim != 0: {body_center_scrim_pxs}"
        assert max(body_coverages) < 32.0, f"[{sid}] body overlay coverage >= 32%: {body_coverages}"

        # Master Audio (-14 LUFS acoustic parent BGM + soft UI tap, ZERO TTS!)
        wav_p = TMP_DIR / f"{sid}_bgm_14lufs.wav"
        v2r._build_bgm_wav(BGM_PATH, SFX_PATH, dur, wav_p)

        # Strictly Serial FFmpeg Encode (max_workers=1, -threads 2, BelowNormal)
        out_mp4 = SHORTS_DIR / f"{sid}.mp4"
        if out_mp4.is_file() and out_mp4.stat().st_size > 4_000_000:
            print(f"[PROMO-05] Reusing existing valid MP4 {out_mp4.name} ({out_mp4.stat().st_size//1024}KB)...", flush=True)
        else:
            seg_t = dur / len(clip_paths)
            xf = 0.35
            cmd: List[str] = [FFMPEG_EXE, "-y", "-loglevel", "error", "-nostats", "-threads", "2"]
            for cp in clip_paths:
                cmd.extend(["-stream_loop", "-1", "-i", str(cp)])
            ov_start = len(clip_paths)
            for _, _, op in ov_specs:
                cmd.extend(["-i", str(op)])
            aud_idx = ov_start + len(ov_specs)
            cmd.extend(["-i", str(wav_p)])

            fc_parts: List[str] = []
            for i in range(len(clip_paths)):
                slen = seg_t + (xf if i < len(clip_paths) - 1 else 0.15)
                fc_parts.append(
                    f"[{i}:v]trim=0:{slen:.3f},setpts=PTS-STARTPTS,"
                    f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                    f"fps={FPS},format=yuv420p[v{i}]"
                )
            cur_v = "v0"
            for i in range(1, len(clip_paths)):
                off = i * seg_t
                nxt = f"xf{i}"
                fc_parts.append(f"[{cur_v}][v{i}]xfade=transition=fade:duration={xf:.2f}:offset={off:.3f}[{nxt}]")
                cur_v = nxt
            fc_parts.append(f"[{cur_v}]trim=0:{dur:.3f},setpts=PTS-STARTPTS,format=rgba[vbase]")
            cur_v = "vbase"
            for idx_o, (t0, t1, _) in enumerate(ov_specs):
                nxt = f"ov{idx_o}"
                en = f"gte(t,{t0:.3f})" if t1 >= dur - 0.01 else f"between(t,{t0:.3f},{t1 - 0.001:.3f})"
                fc_parts.append(f"[{cur_v}][{ov_start + idx_o}:v]overlay=0:0:eof_action=repeat:shortest=0:enable='{en}'[{nxt}]")
                cur_v = nxt
            fc_parts.append(f"[{cur_v}]format=yuv420p[vout]")

            cmd.extend([
                "-filter_complex", ";".join(fc_parts),
                "-map", "[vout]", "-map", f"{aud_idx}:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out_mp4),
            ])
            print(f"[PROMO-05] Encoding {out_mp4.name} ({track}, {dur:.1f}s, -threads 2, BelowNormal)...", flush=True)
            r = subprocess.run(cmd, capture_output=True, text=True, creationflags=WINDOWS_BELOW_NORMAL_NO_WINDOW)
            if r.returncode != 0:
                raise RuntimeError(f"[{sid}] FFmpeg encode failed: {r.stderr}")

        # Post-render 3-Frame Motion QA + Probe + Individual Frame PNGs
        probe = _probe_mp4_meta(out_mp4)
        assert probe["is_1080x1920"] and probe["has_h264"] and probe["has_aac_audio"] and probe["size_bytes"] > 500_000
        f00 = v2r._extract_frame_full(out_mp4, 0.1)
        f05 = v2r._extract_frame_full(out_mp4, 0.5)
        f15 = v2r._extract_frame_full(out_mp4, 1.5)
        f50 = v2r._extract_frame_full(out_mp4, 5.0)
        fend = v2r._extract_frame_full(out_mp4, round(dur - 1.2, 2))

        mad_00_05 = _compute_frame_mad(f00, f05)
        mad_05_15 = _compute_frame_mad(f05, f15)
        mad_05_50 = _compute_frame_mad(f05, f50)
        mad_50_end = _compute_frame_mad(f50, fend)
        motion_passed = (max(mad_00_05, mad_05_15) >= 1.5) and (mad_05_50 >= 5.0) and (mad_50_end >= 5.0)
        assert motion_passed, f"[{sid}] 3-frame motion QA failed: {mad_00_05}, {mad_05_15}, {mad_05_50}, {mad_50_end}"

        fr_05_p = SHORTS_DIR / f"{sid}_frame_05s.png"
        fr_50_p = SHORTS_DIR / f"{sid}_frame_50s.png"
        fr_ec_p = SHORTS_DIR / f"{sid}_frame_endcard.png"
        f05.save(fr_05_p, "PNG")
        f50.save(fr_50_p, "PNG")
        fend.save(fr_ec_p, "PNG")

        results.append({
            "short_id": sid,
            "division": "KFG",
            "platform_track": track,
            "story_archetype": sp["story_archetype"],
            "is_ai_generated": True,
            "containsSyntheticMedia": False,
            "selfDeclaredMadeForKids": False,
            "privacyStatus": "public",
            "vault_clip_files": clip_names,
            "mp4_path": str(out_mp4),
            "probe": probe,
            "hook_scoring": hook_eval,
            "winner_hook": winner_hook,
            "v21_spec_audit": {
                "top_metric_1line_px_min": min(body_metric_pxs),
                "top_metric_1line_px_all": body_metric_pxs,
                "center_scrim_px_y460_950": max(body_center_scrim_pxs),
                "body_overlay_coverage_pct_max": max(body_coverages),
                "safe_zone_0px_all_layers": all(a["safe_zone_passed"] for a in sz_audits),
                "ig_emerald_non_yellow_verified": (track == "ig_only"),
                "overlays_checked": len(sz_audits),
                "v21_passed": True,
            },
            "motion_qa": {
                "mad_00_05": mad_00_05,
                "mad_05_15": mad_05_15,
                "mad_05_50": mad_05_50,
                "mad_50_endcard": mad_50_end,
                "first_2s_max_mad": max(mad_00_05, mad_05_15),
                "passed": motion_passed,
            },
            "compliance_5gate": comp_res,
            "landing_funnel": {
                "tools_hub_url": "https://kisfitglobal.com/tools/",
                "yt_go_url": "https://kisfitglobal.com/go/yt-b" if track == "yt_only" else "",
                "polar_offline_tracker_key": "KFG_OFFLINE_TRACKER_KIT",
                "polar_offline_tracker_checkout_url": POLAR_OFFLINE_TRACKER_URL,
                "polar_tier_slugs": POLAR_TIER_SLUGS,
                "ig_dm_webhook_keyword": "chart" if track == "ig_only" else "",
                "affiliate_links_count": 0,
                "sns_price_preexposure_count": 0,
            },
            "metadata": {
                "yt_title": yt_title,
                "yt_description": yt_desc,
                "yt_first_comment": yt_fc,
                "ig_caption": ig_cap,
            },
            "qa_sample_sec": [0.5, 5.0, round(dur - 1.2, 2)],
            "frames": {
                "0.5s": str(fr_05_p),
                "5.0s": str(fr_50_p),
                "endcard": str(fr_ec_p),
            },
        })
        print(
            f"[PROMO-05] PASS {sid} | {probe['size_bytes']//1024}KB | sha={probe['sha256_16']} | "
            f"metric={min(body_metric_pxs)}px | center_scrim=0px | cov={max(body_coverages)}% | "
            f"MAD(5s)={mad_05_50}",
            flush=True,
        )

    unique_shas = {it["probe"]["sha256"] for it in results}
    assert len(unique_shas) == 4, f"Expected 4 unique SHA-256 hashes, got {len(unique_shas)}"
    yt_items = [it for it in results if it["platform_track"] == "yt_only"]
    ig_items = [it for it in results if it["platform_track"] == "ig_only"]
    assert len(yt_items) == 2 and len(ig_items) == 2
    assert all(it["is_ai_generated"] is True for it in ig_items)

    qa_sheet_p = OUT_ROOT / "qa_sheet_wave3_kfg_v21.png"
    _build_qa_sheet_4x3(results, qa_sheet_p)

    manifest = {
        "schema_version": "promo05-kfg-wave3-shorts-v21-20261217",
        "item_id": "PROMO-05",
        "division": "KFG",
        "created_at_kst": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "apply_from_kst": "2026-12-18T14:00:00+09:00",
        "flow_credits_spent": 0,
        "paid_llm_usd": 0.0,
        "tts_used": False,
        "yt_count": len(yt_items),
        "ig_count": len(ig_items),
        "yt_ig_distinct_verified": True,
        "ig_is_ai_generated_all_true": True,
        "ig_emerald_endcard_all_true": True,
        "ig_dm_keyword_cta_all_present": True,
        "unique_vault_clips_used": 8,
        "ai_faces_pre_audited": 0,
        "zero_hangul_verified": True,
        "unique_sha256_count": len(unique_shas),
        "affiliate_links_count": 0,
        "medical_banned_terms_count": 0,
        "sns_paid_price_leaks": 0,
        "landing_funnel": {
            "tools_hub_url": "https://kisfitglobal.com/tools/",
            "yt_go_url": "https://kisfitglobal.com/go/yt-b",
            "polar_offline_tracker_key": "KFG_OFFLINE_TRACKER_KIT",
            "polar_offline_tracker_checkout_url": POLAR_OFFLINE_TRACKER_URL,
            "polar_tier_slugs": POLAR_TIER_SLUGS,
            "affiliate_links_count": 0,
            "sns_price_preexposure_count": 0,
        },
        "shorts": results,
    }
    manifest_p = SHORTS_DIR / "promo05_kfg_shorts_manifest.json"
    manifest_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    qa_report = {
        "schema_version": "promo05-kfg-qa-report-v21-20261217",
        "item_id": "PROMO-05",
        "division": "KFG",
        "created_at_kst": manifest["created_at_kst"],
        "apply_from_kst": manifest["apply_from_kst"],
        "flow_credits_spent": 0,
        "paid_llm_usd": 0.0,
        "live_web_bytes_changed": 0,
        "yt_only_count": len(yt_items),
        "ig_only_count": len(ig_items),
        "unique_vault_clips_used": 8,
        "ai_faces_pre_audited": 0,
        "zero_hangul_verified": True,
        "unique_sha256_count": len(unique_shas),
        "ig_is_ai_generated_all_true": True,
        "ig_emerald_non_yellow_all_passed": True,
        "ig_dm_keyword_cta_all_present": True,
        "v21_top_metric_1line_min_px": min(it["v21_spec_audit"]["top_metric_1line_px_min"] for it in results),
        "v21_center_scrim_px_max": max(it["v21_spec_audit"]["center_scrim_px_y460_950"] for it in results),
        "v21_body_overlay_coverage_pct_max": max(it["v21_spec_audit"]["body_overlay_coverage_pct_max"] for it in results),
        "safe_zone_0px_all_passed": all(it["v21_spec_audit"]["safe_zone_0px_all_layers"] for it in results),
        "motion_qa_all_passed": all(it["motion_qa"]["passed"] for it in results),
        "compliance_5gate_all_passed": all(it["compliance_5gate"]["passed"] for it in results),
        "medical_banned_terms_leaks": 0,
        "affiliate_leaks": 0,
        "sns_paid_price_leaks": 0,
        "qa_sheet_png": str(qa_sheet_p),
        "items": [
            {
                "short_id": it["short_id"],
                "platform_track": it["platform_track"],
                "story_archetype": it["story_archetype"],
                "vault_clip_files": it["vault_clip_files"],
                "duration_sec": it["probe"]["duration_sec"],
                "size_bytes": it["probe"]["size_bytes"],
                "sha256_16": it["probe"]["sha256_16"],
                "top_metric_1line_px_min": it["v21_spec_audit"]["top_metric_1line_px_min"],
                "center_scrim_px": it["v21_spec_audit"]["center_scrim_px_y460_950"],
                "body_coverage_pct_max": it["v21_spec_audit"]["body_overlay_coverage_pct_max"],
                "first_2s_max_mad": it["motion_qa"]["first_2s_max_mad"],
                "mad_05_50": it["motion_qa"]["mad_05_50"],
                "is_ai_generated": it["is_ai_generated"],
            }
            for it in results
        ],
        "FINAL_VERDICT": "ALL_PASS",
    }
    qa_json_p = OUT_ROOT / "qa_report_promo05_kfg_20261217.json"
    qa_json_p.write_text(json.dumps(qa_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# PROMO-05 KFG Wave 3·4 v2.1 4-Pack QA Report (`2026-12-17`)",
        "",
        "- **FINAL_VERDICT**: `ALL_PASS` (`Flow 0cr` · `Paid LLM $0` · `Zero TTS` · `Live Web 0B` · `14.5s` · `Apply from 2026-12-18 14:00+`)",
        "- **YT / IG Separation**: YT `2` (`yt_only`) + IG `2` (`ig_only`, `is_ai_generated=true`, emerald non-yellow end-card, 12/18+ `Comment 'chart'` DM CTA) · **8 pre-audited faceless US home clips (`0` overlap · `0` AI faces · `0` cartoons/CGI)** · **4/4 unique SHA-256**",
        f"- **v2.1 Visual Spec**: Top 1-line metric **`{qa_report['v21_top_metric_1line_min_px']}px+`** · Center window `y=[460..950]` scrim **`0px`** · Max body overlay coverage **`{qa_report['v21_body_overlay_coverage_pct_max']}%`** · Safe Zone intrusion **`0px`**",
        "- **KFG Compliance & Funnel**: `Zero-Hangul` (`0`) · `CDC 2000` + `not medical advice` 전원 완비 · 의료 금지어 **`0`** · 제휴 **`0`** · `#70` SNS 가격 노출 **`0`** · `/tools/` & Polar.sh Offline Tracker Kit (`polar_cl_jARBNDr6BfRb5ZjkdkZL1xy3N9GWOi7UQ3Fzc3gIhI1`) 퍼널 메타 연결",
        "",
        "| Short ID | Track | Archetype | Metric px | Center Scrim | Coverage | MAD(0.5->5s) | SHA-256(16) |",
        "| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for it in qa_report["items"]:
        md_lines.append(
            f"| `{it['short_id']}` | `{it['platform_track']}` | `{it['story_archetype']}` | "
            f"`{it['top_metric_1line_px_min']}px` | `{it['center_scrim_px']}px` | `{it['body_coverage_pct_max']}%` | "
            f"`{it['mad_05_50']}` | `{it['sha256_16']}` |"
        )
    qa_md_p = OUT_ROOT / "qa_report_promo05_kfg_20261217.md"
    qa_md_p.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"\n=== PROMO-05 KFG WAVE 3-4 v2.1 4-PACK COMPLETE -> {qa_json_p} (FINAL_VERDICT=ALL_PASS) ===", flush=True)
    return qa_report


if __name__ == "__main__":
    run_build_promo05_kfg_4pack()
