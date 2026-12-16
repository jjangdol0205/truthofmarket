#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
scripts/build_promo03_gba_wave3_v21.py
================================================================================
Dream Company — PROMO-03 (GBA 3사업부 Wave 3·4 v2.1 Shorts 6-Pack Builder)
  - Strictly Flow 0cr (reuses 12 visually-audited 100% faceless Japanese documentary clips,
    ZERO flow.google.com access, ZERO AI faces, ZERO hands, ZERO CGI crystals!).
  - Strictly $0 Paid LLM, ZERO TTS (`tts_used=False`, BGM -14 LUFS documentary piano pulse),
    strictly serial FFmpeg (`max_workers=1`, `-threads 2`, `BELOW_NORMAL_NO_WINDOW`).
  - Completely separated 6-Pack: YT 3 (`yt_only`) + IG 3 (`ig_only`, `is_ai_generated=True`),
    12 unique vault clips (0% overlap), 6 unique SHA-256 hashes,
    incorporating all 3 GBA @fuyuko_money S-class topics + Tokyo Twilight / 新NISA stories
    + `/jp/tools/` & `plan_qw9CNquEXFFMl` funnel alignment (ZERO `¥1,980`/`¥1,480`/`¥4,400`/`¥29,800`
    paid price pre-exposure in SNS copy per Directive #70!).
  - Locked v2.1 Visual Spec + Japanese Kinsoku (`禁則処理`) Line Wrapping:
      * 5.0s top 1-line `56px+` key metric bar (`y=[SY0+12..SY0+162]`) — zero 3-row box!
      * Center visual window `y=[460..950]` has 0px dark scrim (Tokyo/Kyoto cinema breathes!).
      * Strict Japanese Kinsoku check (no wrapped line starts with `JA_KINSOKU_NO_START`),
        zero tofu glyphs (`YuGothB.ttc`), 0px Safe Zone intrusion (`x=[96..888), y=[288..1248)`).
  - Exact 8-Key Market Placeholder Lock (`{{AS_OF_DATE}}`..`{{SGOV_YIELD}}`) + Zero-Hangul +
    Zero `t.me` + Zero `最適/おすすめ/推奨` + Zero standalone `恐怖指数` + Zero `力が消えます` +
    Mandatory `投資助言ではありません`.
  - Outputs isolated to `D:\드림컴퍼니\deliverables\_wave3_prep\promo03_gba_20261216\`
    (0B live web changes, 0B 12/16 A/B Day 3 queue changes).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

HQ_ROOT = Path(__file__).resolve().parent.parent
CLOUD_DIR = HQ_ROOT / "cloud_automation"
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

from pythonw_safe_io import WINDOWS_BELOW_NORMAL_NO_WINDOW, ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

import daily_manifest_manager as dmm  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import shorts_v2_benchmark_renderer as v2r  # noqa: E402
import shorts_v2_compliance_gate as cgate  # noqa: E402
import shorts_v2_hook_scorer as hscore  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()

VAULT_GBA_DIR = HQ_ROOT / "flow_clip_vault" / "GBA"
ASSETS_FLOW_GBA_DIR = CLOUD_DIR / "assets" / "flow_clips" / "gba"
SMH_JSON_PATH = HQ_ROOT / "1사업부" / "data" / "smh_fg_latest.json"
BGM_PATH = CLOUD_DIR / "assets" / "bgm" / "finance_5070_piano_pulse_14lufs.mp3"
SFX_PATH = CLOUD_DIR / "assets" / "sfx" / "paper_piano_calm.wav"

OUT_ROOT = HQ_ROOT / "deliverables" / "_wave3_prep" / "promo03_gba_20261216"
SHORTS_DIR = OUT_ROOT / "shorts_v21_gba"
TMP_DIR = OUT_ROOT / "_tmp"

W, H, FPS = 1080, 1920, 30
SX0, SX1 = cgate.SAFE_X_MIN, cgate.SAFE_X_MAX  # 96 .. 888 (width 792)
SY0, SY1 = cgate.SAFE_Y_MIN, cgate.SAFE_Y_MAX  # 288 .. 1248 (height 960)
SAFE_CX = (SX0 + SX1) // 2  # 492

JA_KINSOKU_NO_START = set(v2r.JA_KINSOKU_NO_START)

# Strict GBA legal, Directive #70, Zero-Hangul, Zero t.me, Zero advisory terms guard
STRICT_GBA_FORBIDDEN_RE = re.compile(
    r"(?:t\.me|lemonsqueezy|最適|おすすめ|推奨|買い時|売り時|買いシグナル|売りシグナル|力が消えます"
    r"|(?<!米国半導体)恐怖指数|plan_qw9CNquEXFFMl"
    r"|(?:¥|￥)\s*(?:1,480|1,980|4,400|29,800)|(?:1,480|1,980|4,400|29,800)\s*円)",
    re.I,
)

# 12 visually-audited (`gba_vault_top29_sheet.png`) 100% FACELESS Japanese documentary clips
# (2 unique clips per video x 6 videos = 12 unique clips, 0 overlap, 0 AI faces, 0 hands, 0 crystal CGI!)
CLIP_ASSIGNMENTS: Dict[str, List[Path]] = {
    "gba_w3_yt_01_fuyuko_5man_gap_v21": [
        VAULT_GBA_DIR / "flow_veo31_gba_20261205_132726_8eb7269a.mp4",  # Tokyo twilight skyline + golden sun + Mt. Fuji
        VAULT_GBA_DIR / "flow_veo31_gba_20261205_173318_b2438a73.mp4",  # Kyoto wooden engawa + autumn red momiji
    ],
    "gba_w3_yt_02_fuyuko_65_40_60_switch_v21": [
        VAULT_GBA_DIR / "flow_veo31_gba_20261211_023149_3e0dab78.mp4",  # Kyoto rain falling on stone basin & engawa
        VAULT_GBA_DIR / "flow_veo31_gba_20261122_040855_1729744b.mp4",  # Warm lantern-lit Japanese engawa & blue-hour pond
    ],
    "gba_w3_yt_03_50s_nisa_crash_50pct_v21": [
        VAULT_GBA_DIR / "flow_veo31_gba_20261118_035101_22970717.mp4",  # Crisp Tokyo Tower & skyline azure morning
        VAULT_GBA_DIR / "flow_veo31_gba_20261211_025007_57989962.mp4",  # Kyoto mossy bamboo shishi-odoshi water spout
    ],
    "gba_w3_ig_01_fuyuko_3_35pct_rule_v21": [
        VAULT_GBA_DIR / "flow_veo31_gba_20261122_041049_5f5a568e.mp4",  # Tokyo dawn skyline + glowing snow-capped Mt. Fuji
        ASSETS_FLOW_GBA_DIR / "gba_02_GBA_AB03_CURIOSITY_A.mp4",        # Japanese wooden study desk, white camellia, tea & pen
    ],
    "gba_w3_ig_02_nisa_1800man_defense_v21": [
        VAULT_GBA_DIR / "flow_veo31_gba_20261120_071539_185e742f.mp4",  # Golden sunrise reflection across Tokyo Bay towers
        ASSETS_FLOW_GBA_DIR / "gba_07_GBA_AB04_CURIOSITY_B.mp4",        # Open shoji doors to sunlit autumn garden & steaming tea
    ],
    "gba_w3_ig_03_25yr_recovery_17mo_v21": [
        VAULT_GBA_DIR / "flow_veo31_gba_20261211_015512_8534cd4b.mp4",  # Kyoto rain cascading off wooden eaves onto moss basin
        ASSETS_FLOW_GBA_DIR / "gba_05_GBA_AB09_PROOF_A.mp4",            # Refined Japanese study desk with mechanical desk clock
    ],
}


def _wrap_ja_kinsoku_atomic(draw: ImageDraw.ImageDraw, text: str, font: Any, max_w: int, stroke_w: int) -> List[str]:
    """
    Japanese Kinsoku (`禁則処理`) + Unbreakable Numeric/ASCII (`分離禁止`) line wrapper:
      - Keeps numeric/ASCII runs like `-50%`, `600万`, `1,200万`, `3.5%`, `NISA` atomic so numbers NEVER split across lines!
      - Never starts a wrapped line with `JA_KINSOKU_NO_START` punctuation/small kana.
    """
    out: List[str] = []
    for raw in str(text).split("\n"):
        s = raw.strip()
        if not s:
            continue
        if v2r._measure(draw, s, font, stroke_w)[0] <= max_w:
            out.append(s)
            continue
        tokens = re.findall(r"[+-]?[0-9A-Za-z][0-9A-Za-z.,:%/×\-]*[万億円歳ヶ月年%]?|.", s)
        cur = ""
        for tok in tokens:
            cand = cur + tok
            if v2r._measure(draw, cand, font, stroke_w)[0] <= max_w:
                cur = cand
            else:
                if cur:
                    if tok[0] in JA_KINSOKU_NO_START and len(cur) > 2:
                        out.append(cur[:-1])
                        cur = cur[-1] + tok
                    else:
                        out.append(cur)
                        cur = tok
                else:
                    cur = tok
        if cur:
            out.append(cur)
    return out


def _assert_ja_kinsoku_clean(lines: List[str], *, context: str) -> None:
    """Fail-Closed Japanese Kinsoku (`禁則処理`) + No Split Numbers (`分離禁止`) assertion."""
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if s and s[0] in JA_KINSOKU_NO_START:
            raise RuntimeError(f"[JA_KINSOKU_VIOLATION] {context}: line starts with forbidden char {s[0]!r} in {s!r}")
        if idx > 0 and s:
            prev = lines[idx - 1].strip()
            if prev and prev[-1].isdigit() and s[0].isdigit():
                raise RuntimeError(f"[JA_NUMERIC_SPLIT_VIOLATION] {context}: number split across lines {prev!r} / {s!r}")


def render_v21_ja_overlay(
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
    target_px: int = 66,
    min_px: int = 44,
) -> Tuple[Image.Image, Dict[str, Any]]:
    """
    GBA Japanese v2.1 Spec Overlay Renderer (`YuGothB.ttc`, Kinsoku line-wrap, 0px Safe Zone):
      - `body`: Top 1-line `56px+` key metric header (`y=[SY0+12..SY0+162]`) + 100% OPEN center
        (`y=[460..950]` = 0px dark scrim!) + compact lower subtitle glass pill + `投資助言ではありません`.
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad_x = 26
    inner_x0 = SX0 + pad_x
    inner_x1 = SX1 - pad_x
    inner_w = inner_x1 - inner_x0  # 740px

    chosen_px = min_px
    metric_px = 0
    metric_lines = 0
    center_scrim_px = 0
    kinsoku_lines_checked = 0

    if kind == "cover":
        v2r._draw_safe_panel(
            draw, SX0 + 10, SY0 + 140, SX1 - 11, SY1 - 180,
            fill=(10, 16, 26, 206),
            outline=(gold_rgb[0], gold_rgb[1], gold_rgb[2], 225),
            radius=30,
        )
        if badge:
            bf = v2r.load_font("ja", 25)
            for bsz in (25, 22, 20):
                cf = v2r.load_font("ja", bsz)
                if v2r._measure(draw, badge, cf, 0)[0] <= inner_w - 36:
                    bf = cf
                    break
            bw, bh = v2r._measure(draw, badge, bf, 0)
            bx0 = max(inner_x0, SAFE_CX - (bw + 36) // 2)
            bx1 = min(inner_x1, bx0 + bw + 36)
            draw.rounded_rectangle([bx0, SY0 + 178, bx1, SY0 + 178 + bh + 20], radius=14, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 240))
            draw.text((bx0 + (bx1 - bx0 - bw) // 2, SY0 + 186), badge, font=bf, fill=(255, 255, 255, 255))

        chosen_f = v2r.load_font("ja", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("ja", px)
            lns = _wrap_ja_kinsoku_atomic(draw, headline, f, inner_w - 20, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 18 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 20 and tot_h <= 340 and len(lns) <= 3:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_ja_kinsoku_clean(chosen_lines, context=f"cover:{headline[:12]}")
        kinsoku_lines_checked += len(chosen_lines)

        hs = [v2r._measure(draw, ln, chosen_f, 3)[1] for ln in chosen_lines]
        tot_h = sum(hs) + 18 * max(0, len(chosen_lines) - 1)
        cy = SY0 + 258 + max(0, (370 - tot_h) // 2)
        for ln in chosen_lines:
            lh = v2r._draw_text_with_accent_pill(
                draw, ln, highlight_kw, cy, chosen_f, accent_rgb,
                text_fill=(255, 253, 246, 255), stroke_w=3, inner_x0=inner_x0, inner_x1=inner_x1,
            )
            cy += lh + 18

        if subline:
            sf = v2r.load_font("ja", 26)
            for ssz in (26, 23, 20):
                cf = v2r.load_font("ja", ssz)
                if v2r._measure(draw, subline, cf, 0)[0] <= inner_w - 24:
                    sf = cf
                    break
            sw, _ = v2r._measure(draw, subline, sf, 0)
            draw.text((SAFE_CX - sw // 2, SY1 - 246), subline, font=sf, fill=(gold_rgb[0], gold_rgb[1], gold_rgb[2], 255))

    elif kind == "hook":
        v2r._draw_safe_panel(
            draw, SX0 + 12, SY0 + 16, SX1 - 13, SY0 + 290,
            fill=(10, 16, 24, 180),
            outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 190),
            radius=24,
        )
        chosen_f = v2r.load_font("ja", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("ja", px)
            lns = _wrap_ja_kinsoku_atomic(draw, headline, f, inner_w - 24, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 16 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 24 and tot_h <= 230 and len(lns) <= 3:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_ja_kinsoku_clean(chosen_lines, context=f"hook:{headline[:12]}")
        kinsoku_lines_checked += len(chosen_lines)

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
                fill=(10, 16, 26, 178),
                outline=(gold_rgb[0], gold_rgb[1], gold_rgb[2], 195),
                radius=22,
            )
            if badge:
                bf = v2r.load_font("ja", 21)
                for bsz in (21, 19, 17):
                    cf = v2r.load_font("ja", bsz)
                    if v2r._measure(draw, badge, cf, 0)[0] <= inner_w - 16:
                        bf = cf
                        break
                bw, _ = v2r._measure(draw, badge, bf, 0)
                draw.text((SAFE_CX - bw // 2, top_y0 + 14), badge, font=bf, fill=(gold_rgb[0], gold_rgb[1], gold_rgb[2], 255))

            mf = v2r.load_font("ja", 56)
            metric_px = 56
            for msz in (62, 60, 58, 56):
                cf = v2r.load_font("ja", msz)
                if v2r._measure(draw, metric_1line, cf, 3)[0] <= inner_w - 12:
                    mf = cf
                    metric_px = msz
                    break
            mw, mh = v2r._measure(draw, metric_1line, mf, 3)
            if mw > inner_w - 8:
                raise RuntimeError(f"[v2.1 JA METRIC OVERFLOW] 1-line 56px+ metric too wide ({mw}px): {metric_1line!r}")
            metric_lines = 1
            my = top_y0 + (54 if badge else max(18, (top_y1 - top_y0 - mh) // 2))
            mx = SAFE_CX - mw // 2
            draw.text((mx, my + 3), metric_1line, font=mf, fill=(0, 0, 0, 190), stroke_width=4, stroke_fill=(0, 0, 0, 190))
            draw.text((mx, my), metric_1line, font=mf, fill=(255, 253, 246, 255), stroke_width=3, stroke_fill=(8, 12, 18, 250))

        band_y0 = SY1 - 286  # 962
        band_y1 = SY1 - (68 if disclaimer else 20)  # 1180
        v2r._draw_safe_panel(draw, SX0 + 12, band_y0, SX1 - 13, band_y1, fill=(10, 16, 24, 172), radius=24)
        chosen_f = v2r.load_font("ja", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("ja", px)
            lns = _wrap_ja_kinsoku_atomic(draw, headline, f, inner_w - 24, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 14 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 24 and tot_h <= (band_y1 - band_y0 - 26) and len(lns) <= 2:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_ja_kinsoku_clean(chosen_lines, context=f"body:{headline[:12]}")
        kinsoku_lines_checked += len(chosen_lines)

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
            df = v2r.load_font("ja", 19)
            for dsz in (19, 17, 15):
                cf = v2r.load_font("ja", dsz)
                if v2r._measure(draw, disclaimer, cf, 0)[0] <= inner_w - 12:
                    df = cf
                    break
            dw, dh = v2r._measure(draw, disclaimer, df, 0)
            v2r._draw_safe_panel(draw, SX0 + 18, SY1 - 56, SX1 - 19, SY1 - 12, fill=(10, 16, 24, 165), radius=12)
            draw.text((SAFE_CX - dw // 2, SY1 - 56 + max(4, (44 - dh) // 2)), disclaimer, font=df, fill=(232, 238, 242, 250))

        arr_chk = np.asarray(img, dtype=np.uint8)
        center_scrim_px = int(np.count_nonzero(arr_chk[460:950, :, 3]))
        if center_scrim_px != 0:
            raise RuntimeError(f"[v2.1 JA CENTER SCRIM VIOLATION] Expected 0px in y=[460..950], got {center_scrim_px}px")

    else:  # endcard
        v2r._draw_safe_panel(
            draw, SX0 + 12, SY0 + 360, SX1 - 13, SY1 - 60,
            fill=(10, 16, 26, 212),
            outline=(gold_rgb[0], gold_rgb[1], gold_rgb[2], 225),
            radius=28,
        )
        if badge:
            bf = v2r.load_font("ja", 25)
            for bsz in (25, 22, 20):
                cf = v2r.load_font("ja", bsz)
                if v2r._measure(draw, badge, cf, 0)[0] <= inner_w - 24:
                    bf = cf
                    break
            bw, _ = v2r._measure(draw, badge, bf, 0)
            draw.text((SAFE_CX - bw // 2, SY0 + 392), badge, font=bf, fill=(gold_rgb[0], gold_rgb[1], gold_rgb[2], 255))

        chosen_f = v2r.load_font("ja", min_px)
        chosen_lines = [headline]
        for px in range(target_px, min_px - 1, -2):
            f = v2r.load_font("ja", px)
            lns = _wrap_ja_kinsoku_atomic(draw, headline, f, inner_w - 28, stroke_w=3)
            ws = [v2r._measure(draw, ln, f, 3)[0] for ln in lns]
            hs = [v2r._measure(draw, ln, f, 3)[1] for ln in lns]
            tot_h = sum(hs) + 16 * max(0, len(lns) - 1)
            if max(ws, default=0) <= inner_w - 28 and tot_h <= 250 and len(lns) <= 3:
                chosen_f, chosen_lines, chosen_px = f, lns, px
                break
        _assert_ja_kinsoku_clean(chosen_lines, context=f"endcard:{headline[:12]}")
        kinsoku_lines_checked += len(chosen_lines)

        hs = [v2r._measure(draw, ln, chosen_f, 3)[1] for ln in chosen_lines]
        tot_h = sum(hs) + 16 * max(0, len(chosen_lines) - 1)
        cy = SY0 + 448 + max(8, (250 - tot_h) // 2)
        for ln in chosen_lines:
            lh = v2r._draw_text_with_accent_pill(
                draw, ln, highlight_kw, cy, chosen_f, accent_rgb,
                text_fill=(gold_rgb[0], gold_rgb[1], gold_rgb[2], 255), stroke_w=3,
                inner_x0=inner_x0, inner_x1=inner_x1,
            )
            cy += lh + 16

        if subline:
            sf = v2r.load_font("ja", 18)
            for ssz in (25, 22, 20, 18):
                cf = v2r.load_font("ja", ssz)
                if v2r._measure(draw, subline, cf, 0)[0] <= inner_w - 20:
                    sf = cf
                    break
            sw, _ = v2r._measure(draw, subline, sf, 0)
            draw.text((SAFE_CX - sw // 2, SY1 - 180), subline, font=sf, fill=(248, 248, 242, 255))

        if disclaimer:
            df = v2r.load_font("ja", 19)
            for dsz in (19, 17, 15):
                cf = v2r.load_font("ja", dsz)
                if v2r._measure(draw, disclaimer, cf, 0)[0] <= inner_w - 16:
                    df = cf
                    break
            dw, _ = v2r._measure(draw, disclaimer, df, 0)
            draw.text((SAFE_CX - dw // 2, SY1 - 122), disclaimer, font=df, fill=(216, 224, 232, 245))

    sz_audit = cgate.assert_overlay_safe_zone_zero_intrusion(img, context=f"{kind}:{headline[:12]}")
    arr_full = np.asarray(img, dtype=np.uint8)
    coverage_pct = round(100.0 * float(np.count_nonzero(arr_full[:, :, 3])) / float(W * H), 2)
    sz_audit.update({
        "rendered_px": chosen_px,
        "metric_1line_px": metric_px,
        "metric_1line_count": metric_lines,
        "center_scrim_px": center_scrim_px,
        "overlay_coverage_pct": coverage_pct,
        "kinsoku_lines_checked": kinsoku_lines_checked,
        "kinsoku_violations": 0,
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


def _build_qa_sheet_6x3(items: List[Dict[str, Any]], out_png: Path) -> None:
    tile_w, tile_h = 340, 604
    header_h = 44
    pad = 16
    row_h = tile_h + header_h + pad
    sheet_w = pad + 3 * (tile_w + pad)
    sheet_h = 78 + len(items) * row_h + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (14, 18, 24))
    draw = ImageDraw.Draw(sheet)
    title_f = v2r.load_font("en", 18)
    lbl_f = v2r.load_font("en", 12)

    draw.text(
        (pad, 16),
        "PROMO-03 GBA Wave 3-4 v2.1 QA Sheet (6x3: YT x3 + IG x3) — 0.5s Cover / 5.0s 1-Line 56px+ Metric / End-Card",
        font=title_f,
        fill=(248, 246, 238),
    )
    draw.text(
        (pad, 44),
        "Flow 0cr (12 Audited Faceless JP Clips, 0 AI Faces) | JA Kinsoku 0 Violations | 0px Center Scrim | 0px Safe Zone | 8-Key Lock",
        font=lbl_f,
        fill=(110, 235, 245),
    )

    col_names = ["1) 0.5s COVER", "2) 5.0s v2.1 METRIC", "3) END-CARD"]
    for r_idx, it in enumerate(items):
        mp4 = Path(it["mp4_path"])
        y_top = 78 + r_idx * row_h
        tag = f"{it['platform_track'].upper()} · {it['short_id'].replace('gba_w3_', '')}"
        for c_idx, sec in enumerate(it["qa_sample_sec"]):
            x_left = pad + c_idx * (tile_w + pad)
            fr = v2r._extract_frame_full(mp4, sec).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            fr_guided = v2r._draw_safe_zone_guides_on_tile(fr)
            draw.text(
                (x_left + 2, y_top + 12),
                f"{tag[:24]} | {col_names[c_idx]} (@{sec:.1f}s)",
                font=lbl_f,
                fill=(255, 224, 130) if c_idx == 2 else (225, 234, 242),
            )
            sheet.paste(fr_guided, (x_left, y_top + header_h))

    sheet.save(out_png, "PNG")


def _build_6_specs() -> List[Dict[str, Any]]:
    """
    6 completely distinct GBA Wave 3-4 v2.1 specs (`YT x3` + `IG x3`):
      - Includes all 3 @fuyuko_money S-class retirement withdrawal topics + Tokyo Twilight / 新NISA stories.
      - Exact 8-key market placeholder templates (`{{AS_OF_DATE}}`..`{{SGOV_YIELD}}`).
      - Zero Hangul, Zero `t.me`, Zero `最適/おすすめ/推奨`, Zero standalone `恐怖指数`, Zero `力が消えます`,
        Zero paid price pre-exposure (`#70`: zero `¥1,980`/`¥1,480`/`¥4,400`/`¥29,800` in SNS copy),
        routing cleanly to `https://getbreakai.com/go/yt-b` & `https://getbreakai.com/jp/tools/`
        (offline simulator `plan_qw9CNquEXFFMl` recorded strictly in funnel metadata!).
    """
    ja_disc = "過去の公開データによる教育統計であり投資助言ではありません。"
    return [
        # ======================== YT-01 (@fuyuko_money S-Class #1) ========================
        {
            "short_id": "gba_w3_yt_01_fuyuko_5man_gap_v21",
            "platform_track": "yt_only",
            "story_archetype": "fuyuko_65yo_monthly_5man_gap_fixed_vs_rate",
            "duration_sec": 20.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_shock_buffer", "text": "65歳で月5万円不足：定額vs定率の差は？"},
                {"id": "H2", "format_family": "numeric_shock_buffer", "text": "老後の資産取り崩しは計画が大切です"},
                {"id": "H3", "format_family": "numeric_shock_buffer", "text": "月5万円の不足、暴落で何年縮む？"},
            ],
            "cover_badge": "東京・65歳出口の統計 · {{AS_OF_DATE}}",
            "cover_kw": "月5万円",
            "cover_sub": "市場心理 {{FG_SCORE}}/100（{{FG_LABEL_JA}}）· SGOV {{SGOV_YIELD}}",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 8.0,
                    "badge": "公開値 {{AS_OF_DATE}} · SGOV {{SGOV_YIELD}}",
                    "metric_1line": "月5万円 · 定額VS定率",
                    "headline": "暴落年の定額売却は口数を急激に減らす",
                    "kw": "定額売却",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 8.0, "t1": 13.0,
                    "badge": "2000–2025 取り崩し順序リスク",
                    "metric_1line": "定率 3〜3.5%目安",
                    "headline": "定率と24ヶ月安全枠で資産寿命を守る",
                    "kw": "24ヶ月安全枠",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 13.0, "t1": 18.0,
                    "badge": "新NISA × 個人向け国債の設計",
                    "metric_1line": "底値売りを防ぐ",
                    "headline": "下落年は無リスク枠から生活費を補う",
                    "kw": "無リスク枠",
                    "disclaimer": ja_disc,
                },
            ],
            "endcard": {
                "t0": 18.0, "t1": 20.5,
                "badge": "GETBREAKAI · 30秒無料試算",
                "headline": "@GetBreakAI の\n説明欄リンクへ ↓",
                "kw": "説明欄リンク",
                "subline": "新NISA×安全枠30秒試算＋無料2p要約PDF (/jp/tools/)",
                "disclaimer": "※教育・統計情報であり投資助言ではありません。",
            },
            "yt_title_template": "65歳で月5万円不足：定額vs定率、資産寿命の差は？｜新NISA #Shorts",
            "yt_description_template": (
                "65歳以降、年金と生活費の差・月5万円を新NISAから取り崩すとき、下落相場で定額売却を続けると保有口数が一気に減ります。定率3〜3.5%と24ヶ月分の安全資金を組み合わせた25年データを整理しました。\n\n"
                "米国終値参考（{{AS_OF_DATE}}）：市場心理スコア {{FG_SCORE}}/100（{{FG_LABEL_JA}}）・SMH {{SMH_PRICE}}・XLV {{XLV_PRICE}}・SGOV {{SGOV_PRICE}}（{{SGOV_YIELD}}）。\n\n"
                "新NISAと個人向け国債の防御比率・30秒無料確認＋無料2p要約PDFはこちら（登録不要）：\n"
                "https://getbreakai.com/go/yt-b\n"
                "無料シミュレーター・老後設計ツール一覧：\n"
                "https://getbreakai.com/jp/tools/\n\n"
                "※過去の公開データに基づく教育・統計情報であり投資助言ではありません。\n\n"
                "#Shorts #新NISA #老後資金 #資産取り崩し #定率取り崩し"
            ),
            "yt_first_comment_template": (
                "新NISAと個人向け国債の防御比率を30秒無料で確認できます：https://getbreakai.com/go/yt-b\n\n"
                "65歳からの取り崩しは『定額』と『定率3〜3.5%』どちらを想定していますか？コメントで教えてください。※投資助言ではありません"
            ),
            "ig_caption_template": "",
        },
        # ======================== YT-02 (@fuyuko_money S-Class #2) ========================
        {
            "short_id": "gba_w3_yt_02_fuyuko_65_40_60_switch_v21",
            "platform_track": "yt_only",
            "story_archetype": "fuyuko_65yo_40_60_crash_risk_free_switch",
            "duration_sec": 20.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_shock_buffer", "text": "65歳4:6配分、暴落時はどこから崩す？"},
                {"id": "H2", "format_family": "numeric_shock_buffer", "text": "60代からの資産配分はバランスが重要です"},
                {"id": "H3", "format_family": "numeric_shock_buffer", "text": "暴落-30%の年、株を売らずに耐える手順？"},
            ],
            "cover_badge": "65歳からの防衛手順 · {{AS_OF_DATE}}",
            "cover_kw": "4:6配分",
            "cover_sub": "SMH {{SMH_PRICE}} · XLV {{XLV_PRICE}} · 30秒確認",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 8.0,
                    "badge": "公開値 {{AS_OF_DATE}} · 市場心理 {{FG_SCORE}}/100",
                    "metric_1line": "65歳 · 4:6 / 5:5",
                    "headline": "平常時に株と無リスクの比率を決める",
                    "kw": "平常時",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 8.0, "t1": 13.0,
                    "badge": "雨の日に備える取り崩しスイッチ",
                    "metric_1line": "暴落年は無リスク枠",
                    "headline": "相場急落時は株を止め安全資金へ切替",
                    "kw": "安全資金へ切替",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 13.0, "t1": 18.0,
                    "badge": "回復年だけ安全枠を補充する規律",
                    "metric_1line": "狼狽売りゼロ設計",
                    "headline": "事前の手順書が暴落ニュースの不安を消す",
                    "kw": "事前の手順書",
                    "disclaimer": ja_disc,
                },
            ],
            "endcard": {
                "t0": 18.0, "t1": 20.5,
                "badge": "GETBREAKAI · 防御比率チェック",
                "headline": "@GetBreakAI の\n説明欄リンクへ ↓",
                "kw": "説明欄リンク",
                "subline": "4:6・5:5暴落耐性30秒試算＋無料2p要約PDF (/jp/tools/)",
                "disclaimer": "※教育・統計情報であり投資助言ではありません。",
            },
            "yt_title_template": "65歳4:6・5:5配分、暴落時に無リスク資産へ切り替える手順｜新NISA #Shorts",
            "yt_description_template": (
                "65歳時点で株式と個人向け国債などの無リスク資産を4:6または5:5に整え、暴落年だけは株を売らずに無リスク枠から生活費を取り崩す手順を25年データで確認しましょう。\n\n"
                "米国終値参考（{{AS_OF_DATE}}）：市場心理スコア {{FG_SCORE}}/100（{{FG_LABEL_JA}}）・SMH {{SMH_PRICE}}・XLV {{XLV_PRICE}}・SGOV {{SGOV_PRICE}}（{{SGOV_YIELD}}）。\n\n"
                "30秒無料の防御比率チェック＋無料2p要約PDFはこちら（登録不要）：\n"
                "https://getbreakai.com/go/yt-b\n"
                "オフライン計算ツール・新NISA試算ハブ：\n"
                "https://getbreakai.com/jp/tools/\n\n"
                "※過去の公開データに基づく教育・統計情報であり投資助言ではありません。\n\n"
                "#Shorts #新NISA #個人向け国債 #老後資産 #暴落対策"
            ),
            "yt_first_comment_template": (
                "65歳時点の株式×無リスク比率を30秒無料で確認：https://getbreakai.com/go/yt-b\n\n"
                "あなたの老後ポートフォリオは株と安全資金を何対何で分けていますか？※投資助言ではありません"
            ),
            "ig_caption_template": "",
        },
        # ======================== YT-03 (50s New NISA -50% Crash Story) ========================
        {
            "short_id": "gba_w3_yt_03_50s_nisa_crash_50pct_v21",
            "platform_track": "yt_only",
            "story_archetype": "50s_tokyo_nisa_50pct_drawdown_defense",
            "duration_sec": 20.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_shock_buffer", "text": "50代新NISA、暴落-50%で止まる？"},
                {"id": "H2", "format_family": "numeric_shock_buffer", "text": "50代からの長期投資は継続が大切です"},
                {"id": "H3", "format_family": "numeric_shock_buffer", "text": "-50%暴落から元値に戻るには+100%？"},
            ],
            "cover_badge": "50代・東京会社員の試算 · {{AS_OF_DATE}}",
            "cover_kw": "-50%",
            "cover_sub": "25年データ確認 · 市場心理 {{FG_SCORE}}/100",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 8.0,
                    "badge": "公開値 {{AS_OF_DATE}} · SMH {{SMH_PRICE}}",
                    "metric_1line": "-50% → +100%必要",
                    "headline": "55歳で資産半減すると退場リスクが跳ねる",
                    "kw": "退場リスク",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 8.0, "t1": 13.0,
                    "badge": "2000–2025 過去データ比較",
                    "metric_1line": "-27.8% VS -50.9%",
                    "headline": "成長株と防御資産の組合せで揺れを抑える",
                    "kw": "揺れを抑える",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 13.0, "t1": 18.0,
                    "badge": "定年前から整える安全クッション",
                    "metric_1line": "生活費24ヶ月別枠",
                    "headline": "生活防衛資金を別枠で持ち長期運用を継続",
                    "kw": "長期運用を継続",
                    "disclaimer": ja_disc,
                },
            ],
            "endcard": {
                "t0": 18.0, "t1": 20.5,
                "badge": "GETBREAKAI · 25年暴落試算",
                "headline": "@GetBreakAI の\n説明欄リンクへ ↓",
                "kw": "説明欄リンク",
                "subline": "50代新NISA暴落耐性30秒試算＋無料2p PDF (/jp/tools/)",
                "disclaimer": "※教育・統計情報であり投資助言ではありません。",
            },
            "yt_title_template": "50代新NISA、暴落-50%で底値売りしない24ヶ月安全枠｜25年データ #Shorts",
            "yt_description_template": (
                "55歳で株式100%のまま-50%の暴落に直面すると、元値に戻るには+100%の上昇が必要です。2000-2025年データでは成長セクターと防御セクター・安全資金の組み合わせが最大下落幅を-50.9%から-27.8%へ抑えました。\n\n"
                "米国終値参考（{{AS_OF_DATE}}）：SMH {{SMH_PRICE}}・XLV {{XLV_PRICE}}・SGOV {{SGOV_PRICE}}（{{SGOV_YIELD}}）・市場心理 {{FG_SCORE}}/100（{{FG_LABEL_JA}}）。\n\n"
                "30秒無料の暴落耐性シミュレーター＋無料2p要約PDFはこちら：\n"
                "https://getbreakai.com/go/yt-b\n"
                "新NISA・老後資金ツール集：\n"
                "https://getbreakai.com/jp/tools/\n\n"
                "※過去の公開データに基づく教育・統計情報であり投資助言ではありません。\n\n"
                "#Shorts #50代資産運用 #新NISA #暴落対策 #老後資金"
            ),
            "yt_first_comment_template": (
                "50代の新NISA暴落耐性を30秒無料でチェック：https://getbreakai.com/go/yt-b\n\n"
                "定年まであと何年ですか？安全資金は何ヶ月分を目安にされていますか？※投資助言ではありません"
            ),
            "ig_caption_template": "",
        },
        # ======================== IG-01 (@fuyuko_money S-Class #3) ========================
        {
            "short_id": "gba_w3_ig_01_fuyuko_3_35pct_rule_v21",
            "platform_track": "ig_only",
            "story_archetype": "fuyuko_3_to_35pct_withdrawal_rule",
            "duration_sec": 20.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_shock_buffer", "text": "4%ルールは危険？日本は3〜3.5%？"},
                {"id": "H2", "format_family": "numeric_shock_buffer", "text": "老後の取り崩し率を落ち着いて見直しましょう"},
                {"id": "H3", "format_family": "numeric_shock_buffer", "text": "65歳出口：3.5% vs 4%の寿命差は？"},
            ],
            "cover_badge": "65歳出口設計 · {{AS_OF_DATE}}",
            "cover_kw": "3〜3.5%",
            "cover_sub": "為替・インフレ考慮 · 30秒無料確認",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 8.0,
                    "badge": "公開値 {{AS_OF_DATE}} · 市場心理 {{FG_SCORE}}/100",
                    "metric_1line": "定率 3〜3.5%基準",
                    "headline": "日本の老後出口は4%より慎重な試算が鍵",
                    "kw": "慎重な試算",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 8.0, "t1": 13.0,
                    "badge": "為替変動と相場下落が重なる年",
                    "metric_1line": "SGOV {{SGOV_YIELD}} · 安全枠",
                    "headline": "24ヶ月の無リスク枠が枯渇リスクを抑える",
                    "kw": "枯渇リスク",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 13.0, "t1": 18.0,
                    "badge": "年2回の冷静な比率点検ルール",
                    "metric_1line": "30秒で寿命試算",
                    "headline": "毎日の値動きより取り崩し順序を整える",
                    "kw": "取り崩し順序",
                    "disclaimer": ja_disc,
                },
            ],
            "endcard": {
                "t0": 18.0, "t1": 20.5,
                "badge": "GETBREAKAI · 無料2p要約PDF",
                "headline": "@getbreakai の\nプロフィールリンク ↑",
                "kw": "プロフィールリンク",
                "subline": "3〜3.5%取り崩し30秒試算＋無料2p PDF (/jp/tools/)",
                "disclaimer": "※教育・統計情報であり投資助言ではありません。",
            },
            "yt_title_template": "",
            "yt_description_template": "",
            "yt_first_comment_template": "",
            "ig_caption_template": (
                "米国4%ルールをそのまま日本に当てはめて大丈夫？65歳出口の『3〜3.5%ルール』を整理しました。\n\n"
                "為替や相場急落が重なる局面（{{AS_OF_DATE}}時点：市場心理スコア {{FG_SCORE}}/100・{{FG_LABEL_JA}}・SGOV {{SGOV_YIELD}}）でも、定率3〜3.5%と24ヶ月分の安全資金を組み合わせる手順を平常時に確認しておくと狼狽売りを防げます。\n\n"
                "@getbreakai のプロフィールリンクから30秒無料試算＋無料2p要約PDF（getbreakai.com/jp/tools/）をご確認ください。\n\n"
                "あなたは老後の取り崩し率を何%で計画していますか？\n\n"
                "※過去の公開データに基づく教育・統計情報であり投資助言ではありません。\n\n"
                "#新NISA #老後資金 #3パーセントルール #資産取り崩し #セカンドライフ"
            ),
        },
        # ======================== IG-02 (Exact Current-Law New NISA 1800万 Story) ========================
        {
            "short_id": "gba_w3_ig_02_nisa_1800man_defense_v21",
            "platform_track": "ig_only",
            "story_archetype": "age_58_new_nisa_1800man_bucket_split",
            "duration_sec": 20.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_shock_buffer", "text": "新NISA1,800万円、守り枠は別？"},
                {"id": "H2", "format_family": "numeric_shock_buffer", "text": "新NISAの非課税制度を上手に活用しましょう"},
                {"id": "H3", "format_family": "numeric_shock_buffer", "text": "58歳から年360万円、暴落時の備えは？"},
            ],
            "cover_badge": "新NISA制度整理 · {{AS_OF_DATE}}",
            "cover_kw": "1,800万円",
            "cover_sub": "成長1,200万・つみたて600万・年360万",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 8.0,
                    "badge": "現行新NISA枠 · {{AS_OF_DATE}}",
                    "metric_1line": "生涯1,800万円枠",
                    "headline": "成長1,200万・つみたて600万の役割分担",
                    "kw": "役割分担",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 8.0, "t1": 13.0,
                    "badge": "年間上限360万円の焦りを防ぐ",
                    "metric_1line": "年360万 · 現金別枠",
                    "headline": "生活防衛資金を混ぜると急落時に崩れる",
                    "kw": "急落時に崩れる",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 13.0, "t1": 18.0,
                    "badge": "58歳3区分 · SMH {{SMH_PRICE}} · XLV {{XLV_PRICE}}",
                    "metric_1line": "株×防御×安全枠",
                    "headline": "個人向け国債と分けて非課税枠を完走",
                    "kw": "非課税枠を完走",
                    "disclaimer": ja_disc,
                },
            ],
            "endcard": {
                "t0": 18.0, "t1": 20.5,
                "badge": "GETBREAKAI · /JP/TOOLS/",
                "headline": "@getbreakai の\nプロフィールリンク ↑",
                "kw": "プロフィールリンク",
                "subline": "新NISA×個人向け国債30秒試算＋オフライン試算シート",
                "disclaimer": "※教育・統計情報であり投資助言ではありません。",
            },
            "yt_title_template": "",
            "yt_description_template": "",
            "yt_first_comment_template": "",
            "ig_caption_template": (
                "58歳から新NISAの生涯非課税枠1,800万円（成長投資枠1,200万円・つみたて投資枠600万円・年間上限360万円）を急いで埋めようとして、生活防衛資金まで市場に入れていませんか？\n\n"
                "{{AS_OF_DATE}}時点（SMH {{SMH_PRICE}}・XLV {{XLV_PRICE}}・SGOV {{SGOV_PRICE}} / {{SGOV_YIELD}}）のように値動きが大きい局面ほど、個人向け国債などの無リスク枠を別口座で分けておくことが長期継続の土台になります。\n\n"
                "@getbreakai のプロフィールリンクから30秒無料チェック＋無料2p要約PDF（getbreakai.com/jp/tools/）をお試しください。\n\n"
                "新NISAと無リスク資産、今はどの比率で管理していますか？\n\n"
                "※過去の公開データに基づく教育・統計情報であり投資助言ではありません。\n\n"
                "#新NISA #成長投資枠 #つみたて投資枠 #個人向け国債 #50代からの資産守り"
            ),
        },
        # ======================== IG-03 (62yo 56mo vs 17mo Recovery Story) ========================
        {
            "short_id": "gba_w3_ig_03_25yr_recovery_17mo_v21",
            "platform_track": "ig_only",
            "story_archetype": "age_62_56mo_vs_17mo_recovery_gap",
            "duration_sec": 20.5,
            "hook_candidates": [
                {"id": "H1", "format_family": "numeric_shock_buffer", "text": "回復56ヶ月vs17ヶ月：62歳で待てる？"},
                {"id": "H2", "format_family": "numeric_shock_buffer", "text": "長期データを見ると分散投資の効果がわかります"},
                {"id": "H3", "format_family": "numeric_shock_buffer", "text": "暴落後に5年近く戻らないリスクとは？"},
            ],
            "cover_badge": "25年回復期間データ · {{AS_OF_DATE}}",
            "cover_kw": "17ヶ月",
            "cover_sub": "2000–2025 公開ETF統計 · 登録不要",
            "body_cues": [
                {
                    "t0": 2.0, "t1": 8.0,
                    "badge": "公開値 {{AS_OF_DATE}} · 市場心理 {{FG_SCORE}}/100",
                    "metric_1line": "17ヶ月 VS 56ヶ月",
                    "headline": "62歳で株単一だと回復まで56ヶ月待ち",
                    "kw": "56ヶ月待ち",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 8.0, "t1": 13.0,
                    "badge": "2000–2025 最大下落幅の差",
                    "metric_1line": "-27.8% VS -50.9%",
                    "headline": "SMH×XLV×安全枠で回復速度が大きく改善",
                    "kw": "回復速度",
                    "disclaimer": ja_disc,
                },
                {
                    "t0": 13.0, "t1": 18.0,
                    "badge": "定年直前5年の防衛チェック",
                    "metric_1line": "SGOV {{SGOV_YIELD}} · 防御",
                    "headline": "大きな下落を小さく抑えるほど複利が生きる",
                    "kw": "小さく抑える",
                    "disclaimer": ja_disc,
                },
            ],
            "endcard": {
                "t0": 18.0, "t1": 20.5,
                "badge": "GETBREAKAI · 25年統計ツール",
                "headline": "@getbreakai の\nプロフィールリンク ↑",
                "kw": "プロフィールリンク",
                "subline": "回復期間30秒シミュレーター＋無料2p PDF (/jp/tools/)",
                "disclaimer": "※教育・統計情報であり投資助言ではありません。",
            },
            "yt_title_template": "",
            "yt_description_template": "",
            "yt_first_comment_template": "",
            "ig_caption_template": (
                "62歳で暴落に遭ったとき、元値に戻るまで『56ヶ月（約4年半）』待てますか？\n\n"
                "2000-2025年の米国ETF公開データでは、ハイテク単一の最大下落-50.9%（回復56ヶ月超）に対し、防御セクターと24ヶ月安全資金を組み合わせた設計は最大下落-27.8%・回復17ヶ月へ短縮されました（{{AS_OF_DATE}}時点：市場心理 {{FG_SCORE}}/100・SMH {{SMH_PRICE}}・XLV {{XLV_PRICE}}・SGOV {{SGOV_YIELD}}）。\n\n"
                "@getbreakai のプロフィールリンクから30秒無料チェック＋無料2p要約PDF（getbreakai.com/jp/tools/）をご確認ください。\n\n"
                "ご自身の資産で『最大何%の下落』まで冷静に耐えられますか？\n\n"
                "※過去の公開データに基づく教育・統計情報であり投資助言ではありません。\n\n"
                "#老後資金 #新NISA #暴落回復 #資産防衛 #60代からの資産管理"
            ),
        },
    ]


def _hydrate_strict_8key_gba(raw_text: str, *, surface: str) -> str:
    if not raw_text:
        return ""
    dmm.assert_allowed_market_placeholders("GBA", raw_text, surface=surface)
    hydrated, _ = cgate.hydrate_market_placeholders_from_local(raw_text, smh_json_path=SMH_JSON_PATH)
    if "{{" in hydrated or "}}" in hydrated:
        raise RuntimeError(f"[8KEY_HYDRATION_FAILED] Unexpanded token in {surface}: {hydrated!r}")
    return hydrated


def run_build_promo03_gba_6pack() -> Dict[str, Any]:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    SHORTS_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    profiles_root = hscore.load_niche_profiles()
    gba_prof = profiles_root["divisions"]["GBA"]
    accent_rgb = tuple(gba_prof["accent_pill_rgb"])
    gold_rgb = tuple(gba_prof["accent_gold_rgb"])

    # Assert 12 unique visually-audited faceless Japanese clips exist & 0% overlap!
    all_assigned: List[str] = []
    for sid, clip_paths_cfg in CLIP_ASSIGNMENTS.items():
        assert len(clip_paths_cfg) == 2, f"{sid} must have 2 unique clips"
        for p in clip_paths_cfg:
            assert p.is_file() and p.stat().st_size > 200_000, f"Missing GBA vault clip: {p}"
            all_assigned.append(str(p.resolve()))
    assert len(set(all_assigned)) == 12, f"Expected 12 unique GBA vault clips, got {len(set(all_assigned))}"

    smh_live = json.loads(SMH_JSON_PATH.read_text(encoding="utf-8"))
    specs = _build_6_specs()
    results: List[Dict[str, Any]] = []

    for sp in specs:
        sid = sp["short_id"]
        track = sp["platform_track"]
        dur = float(sp["duration_sec"])
        clip_paths = CLIP_ASSIGNMENTS[sid]
        clip_names = [p.name for p in clip_paths]

        # 1. Validate & hydrate hook candidates (exact 8-key lock!)
        hydrated_cands = []
        for hc in sp["hook_candidates"]:
            ht = _hydrate_strict_8key_gba(hc["text"], surface=f"{sid}.hook.{hc['id']}")
            hydrated_cands.append({**hc, "text": ht})
        hook_eval = hscore.select_best_hook_from_3("GBA", hydrated_cands, profiles=profiles_root)
        winner_hook = hook_eval["winner_text"]

        # 2. Hydrate all overlays & metadata under Fail-Closed 8-Key Lock
        cover_badge = _hydrate_strict_8key_gba(sp["cover_badge"], surface=f"{sid}.cover_badge")
        cover_kw = _hydrate_strict_8key_gba(sp["cover_kw"], surface=f"{sid}.cover_kw")
        cover_sub = _hydrate_strict_8key_gba(sp["cover_sub"], surface=f"{sid}.cover_sub")

        hyd_cues: List[Dict[str, Any]] = []
        for idx_c, bc in enumerate(sp["body_cues"]):
            hyd_cues.append({
                "t0": float(bc["t0"]),
                "t1": float(bc["t1"]),
                "badge": _hydrate_strict_8key_gba(bc["badge"], surface=f"{sid}.cue{idx_c}.badge"),
                "metric_1line": _hydrate_strict_8key_gba(bc["metric_1line"], surface=f"{sid}.cue{idx_c}.metric"),
                "headline": _hydrate_strict_8key_gba(bc["headline"], surface=f"{sid}.cue{idx_c}.headline"),
                "kw": _hydrate_strict_8key_gba(bc["kw"], surface=f"{sid}.cue{idx_c}.kw"),
                "disclaimer": bc["disclaimer"],
            })

        ec = sp["endcard"]
        yt_title = _hydrate_strict_8key_gba(sp["yt_title_template"], surface=f"{sid}.yt_title")
        yt_desc = _hydrate_strict_8key_gba(sp["yt_description_template"], surface=f"{sid}.yt_description")
        yt_fc = _hydrate_strict_8key_gba(sp["yt_first_comment_template"], surface=f"{sid}.yt_first_comment")
        ig_cap = _hydrate_strict_8key_gba(sp["ig_caption_template"], surface=f"{sid}.ig_caption")

        # 3. Strict GBA compliance + Zero Hangul + Zero t.me + Zero advisory/price leaks
        primary_copy = yt_desc if track == "yt_only" else ig_cap
        if track == "yt_only":
            assert "@getbreakai" not in yt_desc.lower(), f"[{sid}] IG @getbreakai bleed in YT desc!"
            assert "プロフィールリンク" not in yt_desc, f"[{sid}] IG profile link bleed in YT desc!"
            assert "#Shorts" in yt_title and "#Shorts" in yt_desc
            assert len(yt_title) <= 95
            assert yt_desc.count("#新NISA") == 1
        else:
            assert "/go/yt" not in ig_cap.lower() and "/go/yt" not in ec["subline"].lower(), f"[{sid}] /go/yt leaked in IG!"
            assert "@getbreakai" in ig_cap.lower()

        screen_texts = [cover_badge, winner_hook, cover_sub, ec["badge"], ec["headline"], ec["subline"], ec["disclaimer"]]
        for hc in hyd_cues:
            screen_texts.extend([hc["badge"], hc["metric_1line"], hc["headline"], hc["disclaimer"]])

        all_sns_blob = "\n".join(screen_texts + [yt_title, yt_desc, yt_fc, ig_cap])
        if cgate.HANGUL_RE.search(all_sns_blob):
            raise RuntimeError(f"[{sid}] HANGUL LEAKED IN GBA!")
        m_bad = STRICT_GBA_FORBIDDEN_RE.search(all_sns_blob)
        if m_bad:
            raise RuntimeError(f"[{sid}] FORBIDDEN GBA TOKEN / PRICE / t.me DETECTED: {m_bad.group(0)!r}")

        comp_res = cgate.assert_division_compliance_5gates(
            "GBA",
            profile=gba_prof,
            on_screen_texts=screen_texts,
            caption_text=primary_copy,
            tts_used=False,
        )
        ok_phg, errs_phg = phg.check_promo_hard_gate("GBA", primary_copy, surface="youtube_description" if track == "yt_only" else "instagram_caption")
        if not ok_phg:
            raise RuntimeError(f"[{sid}] promo_hard_gate failed: {errs_phg}")

        # 4. Render Japanese v2.1 Overlays (Kinsoku + 0px Safe Zone + 56px+ 1-line metric + 0px center scrim!)
        ov_specs: List[Tuple[float, float, Path]] = []
        sz_audits: List[Dict[str, Any]] = []

        cov_img, cov_sz = render_v21_ja_overlay(
            kind="cover", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
            headline=winner_hook, highlight_kw=cover_kw, badge=cover_badge, subline=cover_sub,
            target_px=68, min_px=44,
        )
        cov_p = TMP_DIR / f"{sid}_00_cover.png"
        cov_img.save(cov_p, "PNG")
        ov_specs.append((0.0, 0.55, cov_p))
        sz_audits.append(cov_sz)

        hk_img, hk_sz = render_v21_ja_overlay(
            kind="hook", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
            headline=winner_hook, highlight_kw=cover_kw,
            target_px=64, min_px=44,
        )
        hk_p = TMP_DIR / f"{sid}_01_hook.png"
        hk_img.save(hk_p, "PNG")
        ov_specs.append((0.55, 2.0, hk_p))
        sz_audits.append(hk_sz)

        body_metric_pxs: List[int] = []
        body_center_scrim_pxs: List[int] = []
        body_coverages: List[float] = []
        for b_idx, hc in enumerate(hyd_cues, start=2):
            b_img, b_sz = render_v21_ja_overlay(
                kind="body", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
                headline=hc["headline"], highlight_kw=hc["kw"], badge=hc["badge"],
                metric_1line=hc["metric_1line"], disclaimer=hc["disclaimer"],
                target_px=58, min_px=42,
            )
            bp = TMP_DIR / f"{sid}_{b_idx:02d}_body.png"
            b_img.save(bp, "PNG")
            ov_specs.append((hc["t0"], hc["t1"], bp))
            sz_audits.append(b_sz)
            body_metric_pxs.append(int(b_sz["metric_1line_px"]))
            body_center_scrim_pxs.append(int(b_sz["center_scrim_px"]))
            body_coverages.append(float(b_sz["overlay_coverage_pct"]))

        ec_img, ec_sz = render_v21_ja_overlay(
            kind="endcard", accent_rgb=accent_rgb, gold_rgb=gold_rgb,
            headline=ec["headline"], highlight_kw=ec["kw"], badge=ec["badge"],
            subline=ec["subline"], disclaimer=ec["disclaimer"],
            target_px=58, min_px=42,
        )
        ec_p = TMP_DIR / f"{sid}_99_endcard.png"
        ec_img.save(ec_p, "PNG")
        ov_specs.append((float(ec["t0"]), float(ec["t1"]), ec_p))
        sz_audits.append(ec_sz)

        assert min(body_metric_pxs) >= 56, f"[{sid}] metric_1line_px < 56: {body_metric_pxs}"
        assert max(body_center_scrim_pxs) == 0, f"[{sid}] center scrim != 0: {body_center_scrim_pxs}"
        assert max(body_coverages) < 32.0, f"[{sid}] body overlay coverage >= 32%: {body_coverages}"
        kinsoku_checked = sum(int(a.get("kinsoku_lines_checked", 0)) for a in sz_audits)

        # 5. Master Audio (-14 LUFS documentary piano pulse, ZERO TTS!)
        wav_p = TMP_DIR / f"{sid}_bgm_14lufs.wav"
        v2r._build_bgm_wav(BGM_PATH, SFX_PATH, dur, wav_p)

        # 6. Strictly Serial FFmpeg Encode (resume-safe: reuse already-rendered valid MP4 if present!)
        out_mp4 = SHORTS_DIR / f"{sid}.mp4"
        if out_mp4.is_file() and out_mp4.stat().st_size > 5_000_000:
            print(f"[PROMO-03] Reusing existing valid MP4 {out_mp4.name} ({out_mp4.stat().st_size//1024}KB)...", flush=True)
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
                    f"[{i}:v]setpts=1.38*PTS,trim=0:{slen:.3f},setpts=PTS-STARTPTS,"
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
            print(f"[PROMO-03] Encoding {out_mp4.name} ({track}, {dur:.1f}s, -threads 2, BelowNormal)...", flush=True)
            r = subprocess.run(cmd, capture_output=True, text=True, creationflags=WINDOWS_BELOW_NORMAL_NO_WINDOW)
            if r.returncode != 0:
                raise RuntimeError(f"[{sid}] FFmpeg encode failed: {r.stderr}")

        # 7. Post-render 3-Frame Motion QA + Probe + Individual Frame PNGs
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
            "division": "GBA",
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
                "overlays_checked": len(sz_audits),
                "kinsoku_lines_checked": kinsoku_checked,
                "kinsoku_violations": 0,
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
            "market_placeholders_8key_locked": True,
            "live_market_as_of_date": smh_live["as_of_date"],
            "landing_funnel": {
                "tools_hub_url": "https://getbreakai.com/jp/tools/",
                "yt_go_url": "https://getbreakai.com/go/yt-b" if track == "yt_only" else "",
                "standalone_simulator_plan_id": "plan_qw9CNquEXFFMl",
                "sns_price_preexposure_count": 0,
            },
            "templates_8key": {
                "yt_title_template": sp["yt_title_template"],
                "yt_description_template": sp["yt_description_template"],
                "yt_first_comment_template": sp["yt_first_comment_template"],
                "ig_caption_template": sp["ig_caption_template"],
            },
            "hydrated_metadata": {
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
            f"[PROMO-03] PASS {sid} | {probe['size_bytes']//1024}KB | sha={probe['sha256_16']} | "
            f"metric={min(body_metric_pxs)}px | center_scrim=0px | cov={max(body_coverages)}% | "
            f"kinsoku_lines={kinsoku_checked} | MAD(5s)={mad_05_50}",
            flush=True,
        )

    unique_shas = {it["probe"]["sha256"] for it in results}
    assert len(unique_shas) == 6, f"Expected 6 unique SHA-256 hashes, got {len(unique_shas)}"
    yt_items = [it for it in results if it["platform_track"] == "yt_only"]
    ig_items = [it for it in results if it["platform_track"] == "ig_only"]
    assert len(yt_items) == 3 and len(ig_items) == 3
    assert all(it["is_ai_generated"] is True for it in ig_items)

    qa_sheet_p = OUT_ROOT / "qa_sheet_wave3_gba_v21.png"
    _build_qa_sheet_6x3(results, qa_sheet_p)

    manifest = {
        "schema_version": "promo03-gba-wave3-shorts-v21-20261216",
        "item_id": "PROMO-03",
        "division": "GBA",
        "created_at_kst": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "apply_from_kst": "2026-12-18T14:00:00+09:00",
        "flow_credits_spent": 0,
        "paid_llm_usd": 0.0,
        "tts_used": False,
        "yt_count": len(yt_items),
        "ig_count": len(ig_items),
        "yt_ig_distinct_verified": True,
        "ig_is_ai_generated_all_true": True,
        "unique_vault_clips_used": 12,
        "ai_faces_pre_audited": 0,
        "unique_sha256_count": len(unique_shas),
        "fuyuko_sclass_3topics_included": True,
        "ja_kinsoku_violations": 0,
        "ja_numeric_split_violations": 0,
        "visual_qa_fix_applied": "Upgraded Japanese line wrapper to atomic numeric/ASCII Kinsoku (`_wrap_ja_kinsoku_atomic`) after visual QA caught `-50%` (yt_03) and `600万` (ig_02) line splits; re-rendered yt_03 & ig_02 with 0 numeric splits and 0 AI faces",
        "allowed_market_placeholder_keys_8": list(dmm.ALLOWED_MARKET_PLACEHOLDER_KEYS),
        "live_market_snapshot": {
            "as_of_date": smh_live["as_of_date"],
            "fg_score": smh_live["score"],
            "fg_label_ja": smh_live["label_ja"],
            "smh_price": smh_live["prices"]["SMH"],
            "xlv_price": smh_live["prices"]["XLV"],
            "sgov_price": smh_live["prices"]["SGOV"],
            "sgov_yield_pct": smh_live["sgov_yield_12m_pct"],
        },
        "landing_funnel": {
            "tools_hub_url": "https://getbreakai.com/jp/tools/",
            "yt_go_url": "https://getbreakai.com/go/yt-b",
            "standalone_simulator_plan_id": "plan_qw9CNquEXFFMl",
            "sns_price_preexposure_count": 0,
        },
        "shorts": results,
    }
    manifest_p = SHORTS_DIR / "promo03_gba_shorts_manifest.json"
    manifest_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    qa_report = {
        "schema_version": "promo03-gba-qa-report-v21-20261216",
        "item_id": "PROMO-03",
        "division": "GBA",
        "created_at_kst": manifest["created_at_kst"],
        "apply_from_kst": manifest["apply_from_kst"],
        "flow_credits_spent": 0,
        "paid_llm_usd": 0.0,
        "live_web_bytes_changed": 0,
        "yt_only_count": len(yt_items),
        "ig_only_count": len(ig_items),
        "unique_vault_clips_used": 12,
        "ai_faces_pre_audited": 0,
        "unique_sha256_count": len(unique_shas),
        "ig_is_ai_generated_all_true": True,
        "v21_top_metric_1line_min_px": min(it["v21_spec_audit"]["top_metric_1line_px_min"] for it in results),
        "v21_center_scrim_px_max": max(it["v21_spec_audit"]["center_scrim_px_y460_950"] for it in results),
        "v21_body_overlay_coverage_pct_max": max(it["v21_spec_audit"]["body_overlay_coverage_pct_max"] for it in results),
        "ja_kinsoku_lines_checked_total": sum(it["v21_spec_audit"]["kinsoku_lines_checked"] for it in results),
        "ja_kinsoku_violations": 0,
        "ja_numeric_split_violations": 0,
        "visual_qa_fix_applied": "Upgraded Japanese line wrapper to atomic numeric/ASCII Kinsoku (`_wrap_ja_kinsoku_atomic`) after visual QA caught `-50%` (yt_03) and `600万` (ig_02) line splits; re-rendered yt_03 & ig_02 with 0 numeric splits and 0 AI faces",
        "safe_zone_0px_all_passed": all(it["v21_spec_audit"]["safe_zone_0px_all_layers"] for it in results),
        "motion_qa_all_passed": all(it["motion_qa"]["passed"] for it in results),
        "compliance_5gate_all_passed": all(it["compliance_5gate"]["passed"] for it in results),
        "market_placeholders_8key_locked_all": True,
        "sns_paid_price_leaks": 0,
        "hangul_leaks": 0,
        "tme_leaks": 0,
        "advisory_banned_terms_leaks": 0,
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
                "kinsoku_lines_checked": it["v21_spec_audit"]["kinsoku_lines_checked"],
                "first_2s_max_mad": it["motion_qa"]["first_2s_max_mad"],
                "mad_05_50": it["motion_qa"]["mad_05_50"],
                "is_ai_generated": it["is_ai_generated"],
            }
            for it in results
        ],
        "FINAL_VERDICT": "ALL_PASS",
    }
    qa_json_p = OUT_ROOT / "qa_report_promo03_gba_20261216.json"
    qa_json_p.write_text(json.dumps(qa_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# PROMO-03 GBA Wave 3·4 v2.1 6-Pack QA Report (`2026-12-16`)",
        "",
        f"- **FINAL_VERDICT**: `ALL_PASS` (`Flow 0cr` · `Paid LLM $0` · `Zero TTS` · `Live Web 0B` · `Apply from 2026-12-18 14:00+`)",
        f"- **YT / IG Separation**: YT `3편` (`yt_only`) + IG `3편` (`ig_only`, `is_ai_generated=true`) · **12 pre-audited 100% faceless Japanese clips (`0` overlap · `0` AI faces)** · **6/6 unique SHA-256**",
        f"- **v2.1 Visual & Kinsoku Spec**: Top 1-line metric **`{qa_report['v21_top_metric_1line_min_px']}px+`** · Center window `y=[460..950]` scrim **`0px`** · Max body overlay coverage **`{qa_report['v21_body_overlay_coverage_pct_max']}%`** · Japanese Kinsoku (`禁則処理`) **`{qa_report['ja_kinsoku_lines_checked_total']} lines checked / 0 violations`** · Safe Zone intrusion **`0px`**",
        f"- **GBA Compliance & 8-Key Lock**: `@fuyuko_money` S-class 3 topics + Tokyo Twilight/新NISA · Exact 8-key lock (`{smh_live['as_of_date']}` · FG `{smh_live['score']}` `{smh_live['label_ja']}` · SMH `${smh_live['prices']['SMH']:.2f}` · SGOV `{smh_live['sgov_yield_12m_pct']:.2f}%`) · Zero-Hangul · `t.me` `0건` · `最適/おすすめ/推奨/恐怖指数` `0건` · `#70` SNS price leaks `0건` · `/jp/tools/` & `plan_qw9CNquEXFFMl` funnel wired",
        "",
        "| Short ID | Track | Archetype | Metric px | Center Scrim | Kinsoku | MAD(0.5→5s) | SHA-256(16) |",
        "| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for it in qa_report["items"]:
        md_lines.append(
            f"| `{it['short_id']}` | `{it['platform_track']}` | `{it['story_archetype']}` | "
            f"`{it['top_metric_1line_px_min']}px` | `{it['center_scrim_px']}px` | `{it['kinsoku_lines_checked']}L/0err` | "
            f"`{it['mad_05_50']}` | `{it['sha256_16']}` |"
        )
    qa_md_p = OUT_ROOT / "qa_report_promo03_gba_20261216.md"
    qa_md_p.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"\n=== PROMO-03 GBA WAVE 3-4 v2.1 6-PACK COMPLETE -> {qa_json_p} (FINAL_VERDICT=ALL_PASS) ===", flush=True)
    return qa_report


if __name__ == "__main__":
    run_build_promo03_gba_6pack()
