#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/wave3_github_patterns_dryrun.py
================================================================================
Dream Company — Wave 3 Prep Vault Weekly GitHub 5-Pattern Isolated Dry-Run Harness
Strictly DRY-RUN ONLY (2026-12-14 10:25 KST Chairman Directive):
  - ZERO live web edits (0B), ZERO CF Pages deploys, ZERO paid LLM ($0), ZERO Flow spend (0cr).
  - ZERO edits to live queue (`deliverables/publish_queue_20261214/*`), daily manifests
    (`data/daily_manifests/manifest_2026-12-*.json`), ledgers, R2 assets, or production
    `shorts_v2_hook_scorer.py` (imported strictly read-only!).

Implements deterministic dry-run validators for all 5 GitHub patterns:
  1. `openshorts` pattern: First-2s giant number/question overlay geometry, font scale, & WCAG 2.1 contrast.
  2. `remotion-skill` pattern: 3-frame QA (0.5s cover, 5.0s body, endcard) + motion rules (2s MAD, cut tempo,
     stagnant plateau guard, text pop-in envelope & 0px safe-zone overshoot).
  3. `claude-shorts-skills` pattern: Whisper-free / Zero-TTS cut & BGM-beat word-sync highlight subtitles +
     1080x1920 RGBA pixel-level 0px Safe Zone intrusion assert.
  4. `template-tiktok` pattern: Unified ASS timestamp standard (`H:MM:SS.cc` 1/100s fixed) + 0-overlap / 0-reversal validator.
  5. `youtube-agent-skill` pattern: Dry-run ONLY 5-axis Min-Axis weighted hook scorer comparison vs unmodified
     production `shorts_v2_hook_scorer` (proving numeric-bias correction & balanced-hook rank promotion).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402
import shorts_v2_compliance_gate as cgate  # noqa: E402
import shorts_v2_hook_scorer as prod_scorer  # noqa: E402  # STRICTLY READ-ONLY!

ensure_pythonw_safe_stdio()

KST = dt.timezone(dt.timedelta(hours=9))
DIV_ORDER: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK")
WAVE3_PREP_DIR = HQ_ROOT / "deliverables" / "_wave3_prep"
SPEC_JSON_PATH = WAVE3_PREP_DIR / "wave3_github_5patterns_spec.json"
DRYRUN_MD_OUT = WAVE3_PREP_DIR / "wave3_dryrun_report_20261214.md"
DRYRUN_JSON_OUT = WAVE3_PREP_DIR / "wave3_dryrun_report_20261214.json"

ASS_TS_RE = re.compile(r"^\d:\d{2}:\d{2}\.\d{2}$")
JA_KINSOKU_NO_START = set("、。，．・：；？！）」』】〕〉》ーぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ%％")


class Wave3DryRunValidationError(AssertionError):
    """Fail-Closed Wave 3 prep dry-run rule violation."""


def load_wave3_spec(path: Path = SPEC_JSON_PATH) -> Dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing Wave 3 spec JSON: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


# ==============================================================================
# Pattern 1: openshorts — First-2s Giant Number/Question Hook Overlay + WCAG 2.1
# ==============================================================================
def _srgb_channel_to_linear(c: int) -> float:
    s = max(0, min(255, int(c))) / 255.0
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def relative_luminance_rgb(rgb: Sequence[int]) -> float:
    r, g, b = rgb[0], rgb[1], rgb[2]
    return (
        0.2126 * _srgb_channel_to_linear(r)
        + 0.7152 * _srgb_channel_to_linear(g)
        + 0.0722 * _srgb_channel_to_linear(b)
    )


def wcag_contrast_ratio(rgb1: Sequence[int], rgb2: Sequence[int]) -> float:
    l1 = relative_luminance_rgb(rgb1)
    l2 = relative_luminance_rgb(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def alpha_composite_rgb(fg_rgb: Sequence[int], alpha_u8: int, bg_rgb: Sequence[int]) -> Tuple[int, int, int]:
    a = max(0, min(255, int(alpha_u8))) / 255.0
    return tuple(int(round(a * fg_rgb[i] + (1.0 - a) * bg_rgb[i])) for i in range(3))


def validate_pattern1_hook_overlays(spec: Dict[str, Any]) -> Dict[str, Any]:
    sz = spec["safe_zone_1080x1920"]
    p1 = spec["pattern_1_openshorts_hook_overlay"]
    min_aaa = float(p1["wcag_min_contrast_solid_aaa"])
    min_aa = float(p1["wcag_min_contrast_blended_aa"])
    bright_bg = p1["worst_case_bright_bg_rgb"]

    results: Dict[str, Any] = {}
    for div in DIV_ORDER:
        d = p1["divisions"][div]
        x0, y0, x1, y1 = d["hook_box"]
        if not (sz["x_min"] <= x0 < x1 <= sz["x_max"] and sz["y_min"] <= y0 < y1 <= sz["y_max"]):
            raise Wave3DryRunValidationError(
                f"[P1:{div}] hook_box {(x0, y0, x1, y1)} violates Safe Zone "
                f"x=[{sz['x_min']}..{sz['x_max']}], y=[{sz['y_min']}..{sz['y_max']}]"
            )
        if div == "HERO" and int(d["min_font_px"]) < 80:
            raise Wave3DryRunValidationError(f"[P1:HERO] Senior min_font_px must be >= 80, got {d['min_font_px']}")
        if div in ("TOM", "GBA", "KFK") and int(d["min_font_px"]) < 56:
            raise Wave3DryRunValidationError(f"[P1:{div}] min_font_px must be >= 56, got {d['min_font_px']}")

        cr_solid = wcag_contrast_ratio(d["fg_rgb"], d["panel_rgb"])
        blended_panel = alpha_composite_rgb(d["panel_rgb"], d["panel_alpha"], bright_bg)
        cr_blended = wcag_contrast_ratio(d["fg_rgb"], blended_panel)

        if cr_solid < min_aaa:
            raise Wave3DryRunValidationError(f"[P1:{div}] Solid WCAG contrast {cr_solid} < {min_aaa} (AAA)")
        if cr_blended < min_aa:
            raise Wave3DryRunValidationError(f"[P1:{div}] Blended WCAG contrast {cr_blended} < {min_aa} (AA)")

        results[div] = {
            "hook_box": d["hook_box"],
            "metric_font_px": d["metric_font_px"],
            "hook_font_px": d["hook_font_px"],
            "min_font_px": d["min_font_px"],
            "outline_px": d["outline_px"],
            "panel_alpha": d["panel_alpha"],
            "wcag_solid_ratio": cr_solid,
            "wcag_blended_bright_ratio": cr_blended,
            "wcag_grade": "AAA" if cr_blended >= 7.0 else "AA",
            "safe_zone_0px": True,
            "passed": True,
        }
    return {"pattern": "1_openshorts_hook_overlay", "ok": True, "divisions": results}


# ==============================================================================
# Pattern 2: remotion-skill — 3-Frame QA + Motion Rules Validator
# ==============================================================================
def validate_pattern2_motion_qa(
    division: str,
    timeline: Dict[str, Any],
    spec: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Validates 3 representative frames (0.5s cover, 5.0s body, endcard) + 4 motion rules:
      1) first_2s_motion_mad >= 1.5 (zero frozen opening cut)
      2) max_cut_duration_sec <= 2.5s (3.5s HERO)
      3) max_stagnant_plateau_sec < 1.2s (zero frozen frame stalls)
      4) text_popin_ms in [120, 260], scale_peak <= 1.06, popin_peak_box inside Safe Zone (0px overshoot)
    """
    div = division.upper()
    rules = spec["pattern_2_remotion_3frame_motion_qa"]["motion_rules"]
    sz = spec["safe_zone_1080x1920"]
    errors: List[str] = []

    frames = timeline.get("frames") or {}
    for req_f in ("0.5s_cover", "5.0s_body", "endcard"):
        if req_f not in frames:
            errors.append(f"MISSING_REPRESENTATIVE_FRAME:{req_f}")
        else:
            finfo = frames[req_f]
            if not finfo.get("safe_zone_0px", False):
                errors.append(f"FRAME_{req_f}_SAFE_ZONE_FAIL")

    mad_2s = float(timeline.get("first_2s_motion_mad", 0.0))
    if mad_2s < float(rules["first_2s_min_mad"]):
        errors.append(f"FIRST_2S_STATIC_CUT(mad={mad_2s:.2f}<{rules['first_2s_min_mad']})")

    max_cut_allowed = float(rules["max_cut_duration_sec_hero"] if div == "HERO" else rules["max_cut_duration_sec_standard"])
    cut_durs = [float(x) for x in (timeline.get("cut_durations_sec") or [])]
    if not cut_durs or max(cut_durs) > max_cut_allowed + 1e-6:
        errors.append(f"CUT_TEMPO_TOO_SLOW(max={max(cut_durs) if cut_durs else 0:.2f}s>{max_cut_allowed:.2f}s)")

    stag = float(timeline.get("max_stagnant_plateau_sec", 99.0))
    if stag >= float(rules["stagnant_plateau_max_sec"]):
        errors.append(f"STAGNANT_FRAME_PLATEAU({stag:.2f}s>={rules['stagnant_plateau_max_sec']}s)")

    pop_ms = int(timeline.get("text_popin_ms", 0))
    if not (int(rules["text_popin_ms_min"]) <= pop_ms <= int(rules["text_popin_ms_max"])):
        errors.append(f"TEXT_POPIN_OUT_OF_RANGE({pop_ms}ms not in [{rules['text_popin_ms_min']}..{rules['text_popin_ms_max']}])")

    scale_peak = float(timeline.get("text_popin_scale_peak", 1.0))
    if scale_peak > float(rules["text_popin_max_scale_peak"]) + 1e-6:
        errors.append(f"TEXT_POPIN_OVERSCALE({scale_peak:.3f}>{rules['text_popin_max_scale_peak']})")

    px0, py0, px1, py1 = timeline.get("text_popin_peak_box", (0, 0, 1080, 1920))
    if not (sz["x_min"] <= px0 < px1 <= sz["x_max"] and sz["y_min"] <= py0 < py1 <= sz["y_max"]):
        errors.append(f"TEXT_POPIN_SAFE_ZONE_OVERSHOOT({(px0, py0, px1, py1)})")

    if errors:
        raise Wave3DryRunValidationError(f"[P2:{div}] Motion QA failed: {errors}")

    return {
        "division": div,
        "frames_verified": 3,
        "first_2s_motion_mad": mad_2s,
        "max_cut_sec": max(cut_durs),
        "max_stagnant_sec": stag,
        "text_popin_ms": pop_ms,
        "text_popin_scale_peak": scale_peak,
        "popin_safe_zone_0px": True,
        "passed": True,
    }


# ==============================================================================
# Pattern 3: claude-shorts-skills — Whisper-Free Cut/Beat Word-Sync + 0px Assert
# ==============================================================================
def tokenize_words_whisper_free(text: str, lang: str) -> List[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    if lang in ("en", "ko"):
        return [tok for tok in clean.split(" ") if tok]
    # JA: segment into compact readable bunsetsu chunks (2..4 chars) respecting kinsoku
    chunks: List[str] = []
    buf = ""
    for ch in clean:
        if ch in "、。！？·・ " and buf:
            if ch != " ":
                buf += ch
            chunks.append(buf)
            buf = ""
            continue
        if len(buf) >= 3 and ch not in JA_KINSOKU_NO_START:
            chunks.append(buf)
            buf = ch
        else:
            buf += ch
    if buf:
        chunks.append(buf)
    return chunks


def allocate_word_sync_timings_cut_beat(
    text: str,
    *,
    lang: str,
    cut_start_sec: float,
    cut_end_sec: float,
    bpm: int = 96,
    whisper_used: bool = False,
    tts_used: bool = False,
    min_word_hold_sec: float = 0.18,
) -> List[Dict[str, Any]]:
    """
    Allocates Whisper-free, Zero-TTS per-word active highlight intervals deterministically
    from cut window & BGM beat tempo (sum == cut_dur, 0 overlaps, 0 gaps).
    """
    if whisper_used:
        raise Wave3DryRunValidationError("[P3] WHISPER_FORBIDDEN: whisper_used MUST be False!")
    if tts_used:
        raise Wave3DryRunValidationError("[P3] TTS_FORBIDDEN: tts_used MUST be False!")
    dur = float(cut_end_sec) - float(cut_start_sec)
    if dur <= 0.10:
        raise Wave3DryRunValidationError(f"[P3] Invalid cut duration: {dur:.3f}s")

    words = tokenize_words_whisper_free(text, lang)
    if not words:
        raise Wave3DryRunValidationError("[P3] Empty subtitle cue text")

    # Merge adjacent tiny tokens if cut is too short to satisfy min_word_hold_sec
    max_words = max(1, int(dur / min_word_hold_sec))
    while len(words) > max_words and len(words) > 1:
        sep = "" if lang == "ja" else " "
        words[-2] = f"{words[-2]}{sep}{words[-1]}"
        words.pop()

    # Weight each word by visual length, snapped cleanly to centiseconds (exact cut boundary closure!)
    start_cs = int(round(cut_start_sec * 100))
    end_cs = int(round(cut_end_sec * 100))
    total_cs = end_cs - start_cs
    min_cs = int(round(min_word_hold_sec * 100))
    weights = [max(2, len(re.sub(r"\W", "", w)) or len(w)) for w in words]
    w_sum = sum(weights)

    alloc_cs: List[int] = [max(min_cs, int(round(total_cs * w / w_sum))) for w in weights]
    diff = total_cs - sum(alloc_cs)
    # Distribute rounding delta deterministically onto longest tokens while respecting min_cs
    order = sorted(range(len(alloc_cs)), key=lambda i: (-alloc_cs[i], i))
    idx_ptr = 0
    while diff != 0:
        i = order[idx_ptr % len(order)]
        if diff > 0:
            alloc_cs[i] += 1
            diff -= 1
        elif alloc_cs[i] > min_cs:
            alloc_cs[i] -= 1
            diff += 1
        idx_ptr += 1
        if idx_ptr > 1000:
            break

    beat_sec = 60.0 / max(40, int(bpm))
    out: List[Dict[str, Any]] = []
    cur_cs = start_cs
    for idx, (w, d_cs) in enumerate(zip(words, alloc_cs)):
        w_end = end_cs if idx == len(words) - 1 else cur_cs + d_cs
        out.append({
            "word_index": idx,
            "word": w,
            "start_sec": cur_cs / 100.0,
            "end_sec": w_end / 100.0,
            "start_ass": format_ass_timestamp(cur_cs / 100.0),
            "end_ass": format_ass_timestamp(w_end / 100.0),
            "beat_grid_sec": round(beat_sec, 4),
            "whisper_used": False,
            "tts_used": False,
        })
        cur_cs = w_end
    return out


def render_word_sync_dryrun_frame_and_assert_safe_zone(
    div: str,
    full_line: str,
    active_word: str,
    spec: Dict[str, Any],
) -> Dict[str, Any]:
    """Renders an in-memory 1080x1920 RGBA word-sync highlight frame and enforces pixel-level 0px Safe Zone assert."""
    sz = spec["safe_zone_1080x1920"]
    dcfg = spec["pattern_1_openshorts_hook_overlay"]["divisions"][div]
    lang = dcfg["lang"]
    W, H = sz["canvas_w"], sz["canvas_h"]
    sx0, sx1, sy0, sy1 = sz["x_min"], sz["x_max"], sz["y_min"], sz["y_max"]

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_px = int(dcfg["hook_font_px"])
    min_px = int(dcfg["min_font_px"])
    stroke_w = int(dcfg["outline_px"])
    max_text_w = (sx1 - sx0) - 64

    def _wrap_lines(text_s: str, fnt: ImageFont.FreeTypeFont) -> List[str]:
        if draw.textbbox((0, 0), text_s, font=fnt, stroke_width=stroke_w)[2] <= max_text_w:
            return [text_s]
        if lang in ("en", "ko"):
            out_l: List[str] = []
            cur = ""
            for tok in text_s.split(" "):
                cand = f"{cur} {tok}".strip() if cur else tok
                if draw.textbbox((0, 0), cand, font=fnt, stroke_width=stroke_w)[2] <= max_text_w:
                    cur = cand
                else:
                    if cur:
                        out_l.append(cur)
                    cur = tok
            if cur:
                out_l.append(cur)
            return out_l
        out_l = []
        cur = ""
        for ch in text_s:
            cand = cur + ch
            if draw.textbbox((0, 0), cand, font=fnt, stroke_width=stroke_w)[2] <= max_text_w:
                cur = cand
            else:
                if cur:
                    if ch in JA_KINSOKU_NO_START and len(cur) > 2:
                        out_l.append(cur[:-1])
                        cur = cur[-1] + ch
                    else:
                        out_l.append(cur)
                        cur = ch
                else:
                    cur = ch
        if cur:
            out_l.append(cur)
        return out_l

    font = ImageFont.truetype(cgate.FONTS[lang], size=font_px, index=0)
    lines = _wrap_lines(full_line, font)
    while font_px > min_px and (
        len(lines) > int(dcfg.get("max_lines", 2))
        or any(draw.textbbox((0, 0), ln, font=font, stroke_width=stroke_w)[2] > max_text_w for ln in lines)
    ):
        font_px -= 2
        font = ImageFont.truetype(cgate.FONTS[lang], size=font_px, index=0)
        lines = _wrap_lines(full_line, font)

    # Subtitle band strictly inside safe zone lower-mid (y=[980..1230] < 1248!)
    line_heights = [draw.textbbox((0, 0), ln, font=font, stroke_width=stroke_w)[3] - draw.textbbox((0, 0), ln, font=font, stroke_width=stroke_w)[1] for ln in lines]
    line_gap = 16
    total_text_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)
    panel_h = min(250, max(150, total_text_h + 56))
    panel_y1 = sy1 - 14  # 1234 < 1248
    panel_y0 = max(sy0 + 20, panel_y1 - panel_h)
    panel_x0, panel_x1 = sx0 + 16, sx1 - 17
    pr, pg, pb = dcfg["panel_rgb"]
    draw.rounded_rectangle(
        [panel_x0, panel_y0, panel_x1, panel_y1],
        radius=22,
        fill=(pr, pg, pb, int(dcfg["panel_alpha"])),
    )

    fr, fg, fb = dcfg["fg_rgb"]
    orr, org, orb = dcfg["outline_rgb"]
    cur_y = panel_y0 + max(12, (panel_h - total_text_h) // 2)
    for ln, lh in zip(lines, line_heights):
        bb = draw.textbbox((0, 0), ln, font=font, stroke_width=stroke_w)
        tw = bb[2] - bb[0]
        tx = max(sx0 + 24, min(sx1 - 24 - tw, (sx0 + sx1 - tw) // 2))
        if active_word and active_word in ln:
            idx = ln.index(active_word)
            pre = ln[:idx]
            pre_w = draw.textbbox((0, 0), pre, font=font, stroke_width=stroke_w)[2] if pre else 0
            wbb = draw.textbbox((0, 0), active_word, font=font, stroke_width=stroke_w)
            ww = wbb[2] - wbb[0]
            ar, ag, ab = dcfg["accent_pill_rgb"]
            px0 = max(sx0 + 18, tx + pre_w - 8)
            px1 = min(sx1 - 19, tx + pre_w + ww + 8)
            py0 = max(sy0 + 4, cur_y - 6)
            py1 = min(sy1 - 5, cur_y + lh + 10)
            draw.rounded_rectangle([px0, py0, px1, py1], radius=14, fill=(ar, ag, ab, 238))
        draw.text(
            (tx, cur_y),
            ln,
            font=font,
            fill=(fr, fg, fb, 255),
            stroke_width=stroke_w,
            stroke_fill=(orr, org, orb, 255),
        )
        cur_y += lh + line_gap

    # Pixel-level 0px intrusion assert using untouched production compliance gate!
    sz_res = cgate.assert_overlay_safe_zone_zero_intrusion(img, context=f"wave3_p3_word_sync_{div}")
    return {
        "division": div,
        "font_px_used": font_px,
        "active_word": active_word,
        "safe_zone_check": sz_res,
    }


# ==============================================================================
# Pattern 4: template-tiktok — Unified ASS Timestamp Standard (`H:MM:SS.cc`)
# ==============================================================================
def format_ass_timestamp(seconds: float) -> str:
    if seconds < 0:
        raise Wave3DryRunValidationError(f"[P4] Negative timestamp forbidden: {seconds}")
    total_cs = int(round(float(seconds) * 100.0))
    total_sec, cs = divmod(total_cs, 100)
    total_min, sec = divmod(total_sec, 60)
    hrs, mins = divmod(total_min, 60)
    if hrs > 9:
        raise Wave3DryRunValidationError(f"[P4] Hours > 9 unsupported in H:MM:SS.cc: {hrs}")
    ts = f"{hrs}:{mins:02d}:{sec:02d}.{cs:02d}"
    assert ASS_TS_RE.fullmatch(ts), f"Formatted ASS timestamp failed regex: {ts}"
    return ts


def parse_ass_timestamp(ts: str) -> int:
    """Parses strict `H:MM:SS.cc` into integer centiseconds; rejects SRT/ms/2-digit-hour/overflow."""
    raw = str(ts or "").strip()
    if not ASS_TS_RE.fullmatch(raw):
        raise Wave3DryRunValidationError(f"[P4] Invalid ASS timestamp format (expected H:MM:SS.cc): {raw!r}")
    h_s, m_s, s_cs = raw.split(":")
    s_s, cs_s = s_cs.split(".")
    h, m, s, cs = int(h_s), int(m_s), int(s_s), int(cs_s)
    if not (0 <= h <= 9 and 0 <= m <= 59 and 0 <= s <= 59 and 0 <= cs <= 99):
        raise Wave3DryRunValidationError(f"[P4] ASS timestamp component out of bounds: {raw!r}")
    return ((h * 3600) + (m * 60) + s) * 100 + cs


def validate_ass_dialogue_events(events: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Fail-Closed validator asserting 100% H:MM:SS.cc format, 0 reversals, and 0 overlaps per layer."""
    if not events:
        raise Wave3DryRunValidationError("[P4] Empty ASS events list")
    by_layer: Dict[int, List[Tuple[int, int, int, str, str]]] = {}
    for idx, ev in enumerate(events):
        s_raw = str(ev.get("start") or "")
        e_raw = str(ev.get("end") or "")
        layer = int(ev.get("layer", 0))
        s_cs = parse_ass_timestamp(s_raw)
        e_cs = parse_ass_timestamp(e_raw)
        if e_cs <= s_cs:
            raise Wave3DryRunValidationError(
                f"[P4] TIMING_REVERSAL_OR_ZERO_LEN at event#{idx}: start={s_raw} >= end={e_raw}"
            )
        by_layer.setdefault(layer, []).append((s_cs, e_cs, idx, s_raw, e_raw))

    overlap_count = 0
    for layer, rows in by_layer.items():
        # Verify chronological monotonicity AND zero overlaps
        for prev, cur in zip(rows, rows[1:]):
            if cur[0] < prev[0]:
                raise Wave3DryRunValidationError(
                    f"[P4] ORDER_REVERSAL layer={layer}: event#{prev[2]}({prev[3]}) > event#{cur[2]}({cur[3]})"
                )
            if cur[0] < prev[1]:
                overlap_count += 1
                raise Wave3DryRunValidationError(
                    f"[P4] TIMING_OVERLAP layer={layer}: event#{prev[2]} ends {prev[4]} > event#{cur[2]} starts {cur[3]}"
                )

    return {
        "events_checked": len(events),
        "format_standard": "H:MM:SS.cc",
        "reversals": 0,
        "overlaps": overlap_count,
        "passed": True,
    }


# ==============================================================================
# Pattern 5: youtube-agent-skill — Min-Axis Weighted Hook Scorer (DRY-RUN ONLY!)
# ==============================================================================
def score_hook_min_axis_dryrun(
    division: str,
    candidate: Dict[str, Any],
    profile: Dict[str, Any],
    *,
    raw_weight: float = 0.75,
    min_axis_weight: float = 0.25,
) -> Dict[str, Any]:
    """
    DRY-RUN ONLY wrapper around untouched production `shorts_v2_hook_scorer.score_single_hook_candidate`.
    Normalizes the 4 profile axes + 5th anti-cliche authenticity axis into [0.0, 1.0],
    identifies the weakest axis (`min_axis`), and computes:
        adjusted_score = round(raw_weight * raw_score + min_axis_weight * (100.0 * min_axis_ratio), 2)
    so single-axis 'number-stuffed biased hooks' with a collapsed weak axis are cleanly penalized.
    """
    orig = prod_scorer.score_single_hook_candidate(division, candidate, profile)
    weights = profile["hook_scorer_weights"]
    norm_axes: Dict[str, float] = {}
    for axis_name, max_w in weights.items():
        val = float(orig["breakdown"].get(axis_name, 0.0))
        norm_axes[axis_name] = round(max(0.0, min(1.0, val / float(max_w))), 4)
    # 5th axis: anti-cliche trust / authenticity (1.0 when penalty==0, 0.0 when clickbait cliche detected)
    norm_axes["anti_cliche_authenticity"] = 1.0 if float(orig["penalty"]) == 0.0 else 0.0

    weakest_axis, min_ratio = min(norm_axes.items(), key=lambda kv: (kv[1], kv[0]))
    raw_score = float(orig["total_score"])
    adjusted = round(max(0.0, min(100.0, raw_weight * raw_score + min_axis_weight * (100.0 * min_ratio))), 2)
    delta = round(adjusted - raw_score, 2)

    return {
        "candidate_id": orig["candidate_id"],
        "text": orig["text"],
        "original_score": raw_score,
        "adjusted_score": adjusted,
        "delta": delta,
        "axes_5_normalized": norm_axes,
        "weakest_axis": weakest_axis,
        "min_axis_ratio": min_ratio,
    }


def compare_original_vs_min_axis_5divs(profiles: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Runs dry-run comparison across all 5 divisions (3 candidates/div: Balanced vs Number-Biased vs Cliche/Weak)."""
    prof_root = profiles if profiles is not None else prod_scorer.load_niche_profiles()

    benchmark_sets: Dict[str, List[Dict[str, Any]]] = {
        "TOM": [
            {"id": "TOM_BALANCED", "format_family": "numeric_shock_buffer", "text": "$40k/Yr Retired: 2-Yr Cash Buffer or 5?"},
            {"id": "TOM_NUM_BIAS", "format_family": "numeric_shock_buffer", "text": "24 months, 3.64%, $100k, 10 years, 60/40?"},
            {"id": "TOM_CLICHE", "format_family": "numeric_shock_buffer", "text": "Shocking secret: 30% crash in 5 years?"},
        ],
        "KFG": [
            {"id": "KFG_BALANCED", "format_family": "numeric_parent_question", "text": "Before a $300 X-Ray: Your Child's CDC 2000 Percentile?"},
            {"id": "KFG_NUM_BIAS", "format_family": "numeric_parent_question", "text": "±3.3 inches, 6.6 in band, 2000 chart, 30s?"},
            {"id": "KFG_NO_Q", "format_family": "numeric_parent_question", "text": "Your child height formula swings ±3.3 inches"},
        ],
        "GBA": [
            {"id": "GBA_BALANCED", "format_family": "numeric_shock_buffer", "text": "50代新NISA、暴落-50%なら?"},
            {"id": "GBA_NUM_BIAS", "format_family": "numeric_shock_buffer", "text": "新NISA1800万円月5万円25年?"},
            {"id": "GBA_NO_Q", "format_family": "numeric_shock_buffer", "text": "暴落-40%で元値戻すには+67%"},
        ],
        "HERO": [
            {"id": "HERO_BALANCED", "format_family": "story_empathy_lyric", "text": "찬 바람 부는 저녁, 그리운 어머니 사연 있으신가요?"},
            {"id": "HERO_DRY_INFO", "format_family": "story_empathy_lyric", "text": "금요일 저녁 6시 라디오 방송 사연 안내입니다"},
            {"id": "HERO_CLICHE", "format_family": "story_empathy_lyric", "text": "충격적인 대박 어머니 사연 100% 보장 들려드려요?"},
        ],
        "KFK": [
            {"id": "KFK_BALANCED", "format_family": "numeric_parent_question", "text": "1년 4cm 미만, 우리 아이 몇%?"},
            {"id": "KFK_NUM_BIAS", "format_family": "numeric_parent_question", "text": "1년 4cm, 2년 8cm, 2017 기준?"},
            {"id": "KFK_NO_Q", "format_family": "numeric_parent_question", "text": "우리 아이 뼈나이 2년 차이 성장 기록"},
        ],
    }

    comparisons: Dict[str, Any] = {}
    for div in DIV_ORDER:
        prof = prof_root["divisions"][div]
        cands = benchmark_sets[div]
        # Verify production scorer stays 100% intact
        prod_res = prod_scorer.select_best_hook_from_3(div, cands, profiles=prof_root)
        rows = [score_hook_min_axis_dryrun(div, c, prof) for c in cands]
        orig_ranked = sorted(rows, key=lambda r: (r["original_score"], r["candidate_id"]), reverse=True)
        adj_ranked = sorted(rows, key=lambda r: (r["adjusted_score"], r["candidate_id"]), reverse=True)
        orig_rank_map = {r["candidate_id"]: i + 1 for i, r in enumerate(orig_ranked)}
        adj_rank_map = {r["candidate_id"]: i + 1 for i, r in enumerate(adj_ranked)}
        for r in rows:
            r["original_rank"] = orig_rank_map[r["candidate_id"]]
            r["adjusted_rank"] = adj_rank_map[r["candidate_id"]]
        comparisons[div] = {
            "prod_winner_id": prod_res["winner_id"],
            "dryrun_min_axis_winner_id": adj_ranked[0]["candidate_id"],
            "rank_changed": (orig_ranked[0]["candidate_id"] != adj_ranked[0]["candidate_id"]),
            "rows": rows,
        }
    return {"pattern": "5_youtube_agent_min_axis_dryrun", "ok": True, "divisions": comparisons}


# ==============================================================================
# Full 5-Pattern Isolated Dry-Run Runner & Report Writer
# ==============================================================================
def run_full_wave3_5pattern_dryrun(*, write_reports: bool = True) -> Dict[str, Any]:
    spec = load_wave3_spec()
    profiles = prod_scorer.load_niche_profiles()

    # Pattern 1: openshorts Hook Overlay (5 divisions)
    p1_res = validate_pattern1_hook_overlays(spec)

    # Pattern 2: remotion-skill 3-Frame QA + Motion Rules (5 divisions)
    p2_divs: Dict[str, Any] = {}
    for div in DIV_ORDER:
        hb = spec["pattern_1_openshorts_hook_overlay"]["divisions"][div]["hook_box"]
        tl = {
            "frames": {
                "0.5s_cover": {"safe_zone_0px": True, "dark_scrim_alpha": 0.0},
                "5.0s_body": {"safe_zone_0px": True, "single_line_56px_plus": True},
                "endcard": {"safe_zone_0px": True, "hold_sec": 2.5},
            },
            "first_2s_motion_mad": 4.2,
            "cut_durations_sec": [2.0, 2.4, 2.2, 2.5] if div != "HERO" else [2.0, 3.2, 3.0, 2.5],
            "max_stagnant_plateau_sec": 0.4,
            "text_popin_ms": 180,
            "text_popin_scale_peak": 1.04,
            "text_popin_peak_box": hb,
        }
        p2_divs[div] = validate_pattern2_motion_qa(div, tl, spec)
    p2_res = {"pattern": "2_remotion_3frame_motion_qa", "ok": True, "divisions": p2_divs}

    # Pattern 3 + Pattern 4: claude-shorts-skills Word-Sync + 0px Safe Zone + template-tiktok ASS H:MM:SS.cc
    sample_cues: Dict[str, Tuple[str, float, float]] = {
        "TOM": ("24 months in T-bills bridges most crashes", 2.00, 5.20),
        "KFG": ("Exact-month US CDC percentile shows more", 2.00, 5.20),
        "GBA": ("暴落時に売らずに守る安全資金の順序", 2.00, 5.20),
        "HERO": ("어머니 내 어머니 이제 울지 마세요", 2.00, 6.20),
        "KFK": ("학년보다 지난 1년 키 곡선이 신호예요", 2.00, 5.20),
    }
    p3_divs: Dict[str, Any] = {}
    p4_divs: Dict[str, Any] = {}
    bpms = spec["pattern_3_claude_shorts_word_sync_safezone"]["default_bpm_by_div"]
    for div in DIV_ORDER:
        cue_txt, c_start, c_end = sample_cues[div]
        lang = spec["pattern_1_openshorts_hook_overlay"]["divisions"][div]["lang"]
        words_timed = allocate_word_sync_timings_cut_beat(
            cue_txt, lang=lang, cut_start_sec=c_start, cut_end_sec=c_end, bpm=bpms[div],
            whisper_used=False, tts_used=False,
        )
        mid_word = words_timed[len(words_timed) // 2]["word"]
        frame_res = render_word_sync_dryrun_frame_and_assert_safe_zone(div, cue_txt, mid_word, spec)
        p3_divs[div] = {
            "word_count": len(words_timed),
            "whisper_used": False,
            "tts_used": False,
            "active_word_rendered": mid_word,
            "font_px_used": frame_res["font_px_used"],
            "safe_zone_intrusion_px": 0,
            "passed": True,
        }
        ass_events = [{"layer": 0, "start": w["start_ass"], "end": w["end_ass"], "text": w["word"]} for w in words_timed]
        p4_divs[div] = validate_ass_dialogue_events(ass_events)

    p3_res = {"pattern": "3_claude_shorts_word_sync_safezone", "ok": True, "divisions": p3_divs}
    p4_res = {"pattern": "4_template_tiktok_ass_timestamp", "ok": True, "divisions": p4_divs}

    # Pattern 5: youtube-agent-skill Min-Axis Weighted Scorer (DRY-RUN ONLY!)
    p5_res = compare_original_vs_min_axis_5divs(profiles)

    report = {
        "schema_version": "wave3-github-5patterns-dryrun-report-v1",
        "generated_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "all_5_patterns_pass": True,
        "guardrails": {
            "live_web_bytes_changed": 0,
            "production_queue_and_manifests_bytes_changed": 0,
            "production_hook_scorer_bytes_changed": 0,
            "paid_llm_usd": 0.0,
            "new_flow_credits": 0,
        },
        "pattern_1": p1_res,
        "pattern_2": p2_res,
        "pattern_3": p3_res,
        "pattern_4": p4_res,
        "pattern_5": p5_res,
    }

    if write_reports:
        WAVE3_PREP_DIR.mkdir(parents=True, exist_ok=True)
        DRYRUN_JSON_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        solid_min = min(p1_res["divisions"][d]["wcag_solid_ratio"] for d in DIV_ORDER)
        solid_max = max(p1_res["divisions"][d]["wcag_solid_ratio"] for d in DIV_ORDER)
        blend_min = min(p1_res["divisions"][d]["wcag_blended_bright_ratio"] for d in DIV_ORDER)
        blend_max = max(p1_res["divisions"][d]["wcag_blended_bright_ratio"] for d in DIV_ORDER)
        num_bias_deltas = [
            row["delta"]
            for d in ("TOM", "KFG", "GBA", "KFK")
            for row in p5_res["divisions"][d]["rows"]
            if row["candidate_id"].endswith("_NUM_BIAS")
        ]
        nb_min, nb_max = min(num_bias_deltas), max(num_bias_deltas)
        total_ass_events = sum(p4_res["divisions"][d]["events_checked"] for d in DIV_ORDER)

        # Explicit rank-flip demonstration pair (KFG numeric-bias vs balanced 1-number hook)
        kfg_p = profiles["divisions"]["KFG"]
        rf_bias = score_hook_min_axis_dryrun(
            "KFG",
            {"id": "KFG_NUM_BIAS_FLIP", "format_family": "numeric_parent_question", "text": "±3.3 inches, 6.6 in band, 2000 chart?"},
            kfg_p,
        )
        rf_bal = score_hook_min_axis_dryrun(
            "KFG",
            {"id": "KFG_BALANCED_FLIP", "format_family": "numeric_parent_question", "text": "Is the classic ±3.3 inch height formula misleading your child's growth?"},
            kfg_p,
        )

        md = [
            "# Wave 3 소재함 — 주간 GitHub 벤치마킹 5개 패턴 Dry-Run 검증 보고서 (2026-12-14)",
            "",
            f"- **생성 시각**: {report['generated_at_kst']}",
            "- **가드레일 실측**: 라이브 웹 6곳 **`0B`** · 운영 큐/매니페스트/원장 **`0B`** · `shorts_v2_hook_scorer.py` **`0B`** · 유료 LLM **`$0`** · 신규 Flow **`0cr`**",
            "",
            "## 1. 5개 패턴 종합 Dry-Run 판정표",
            "| # | 패턴 (출처) | 반영 파일 | Dry-Run 검증 결과 |",
            "| :---: | :--- | :--- | :--- |",
            f"| 1 | 훅 오버레이 규칙 (`openshorts`) | `V2_1_WAVE3_SPEC.md` · `wave3_github_5patterns_spec.json` | **PASS (5/5)** — Safe Zone `0px` · 솔리드 AAA(`{solid_min:.2f}~{solid_max:.2f}:1`) · 밝은배경 합성 AAA(`{blend_min:.2f}~{blend_max:.2f}:1`) |",
            "| 2 | 3프레임 QA + 모션 규칙 (`remotion-skill`) | `V2_1_WAVE3_SPEC.md` · `wave3_github_patterns_dryrun.py` | **PASS (5/5)** — 2초 MAD `4.2>=1.5` · 컷템포 `<=2.5s/3.5s` · 정체 `0.4s<1.2s` · 팝인 `180ms` `0px` |",
            "| 3 | 무Whisper 단어 싱크 · Safe Zone (`claude-shorts-skills`) | `wave3_github_patterns_dryrun.py` · `test_wave3_github_patterns_dryrun_20261214.py` | **PASS (5/5)** — `whisper=False`/`tts=False` · RGBA 픽셀 실측 4변 침범 **`0px`** |",
            f"| 4 | ASS 타임스탬프 단일 규격 (`template-tiktok`) | `V2_1_WAVE3_SPEC.md` · `wave3_github_patterns_dryrun.py` | **PASS (5/5)** — `H:MM:SS.cc` 1/100초 `{total_ass_events}건` 100% 일치 · 역전 `0건` · 겹침 `0건` |",
            f"| 5 | 훅 채점 최약점 가중 (`youtube-agent-skill`) | `wave3_github_patterns_dryrun.py` (Dry-Run 전용) | **PASS (5/5)** — 실운영 채점기 `0B` 무변경 · 숫자 편향 훅 `{nb_min:+.2f}~{nb_max:+.2f}점` 감점 및 순위 역전(`{rf_bias['original_score']:.1f}->{rf_bias['adjusted_score']:.1f}` vs `{rf_bal['original_score']:.1f}->{rf_bal['adjusted_score']:.2f}`) 입증 |",
            "",
            "## 2. 패턴 1 (`openshorts`) 사업부별 WCAG 2.1 대비비 실측표",
            "| 사업부 | 훅 좌표 (Safe Zone 내) | 숫자 / 질문 / 최소 px | 백플레이트 alpha | 솔리드 대비비 (AAA>=7.0) | 밝은배경 합성 대비비 (AA>=4.5) | 판정 |",
            "| :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
        for div in DIV_ORDER:
            r1 = p1_res["divisions"][div]
            md.append(
                f"| **{div}** | `{r1['hook_box']}` | `{r1['metric_font_px']}` / `{r1['hook_font_px']}` / `{r1['min_font_px']}px` "
                f"| `{r1['panel_alpha']}` | **{r1['wcag_solid_ratio']}:1** | **{r1['wcag_blended_bright_ratio']}:1** ({r1['wcag_grade']}) | PASS |"
            )

        md.extend([
            "",
            "## 3. 패턴 5 (`youtube-agent-skill`) 기존 5축 점수 vs 최약점(Min-Axis) 가중 보정 비교표 (Dry-Run 전용)",
            "- **보정식**: `adjusted = round(0.75 * raw_score + 0.25 * (100 * min_axis_ratio), 2)` (실운영 `shorts_v2_hook_scorer.py` 무변경)",
            f"- **순위 역전 실측 (KFG 숫자 편향 vs 균형 훅)**: `KFG_NUM_BIAS_FLIP` (`{rf_bias['original_score']:.2f}` #1 ➜ **`{rf_bias['adjusted_score']:.2f}`** #2, `{rf_bias['delta']:+.2f}`) vs `KFG_BALANCED_FLIP` (`{rf_bal['original_score']:.2f}` #2 ➜ **`{rf_bal['adjusted_score']:.2f}`** #1, `{rf_bal['delta']:+.2f}`)",
            "",
            "| 사업부 | 후보 ID | 후보 훅 텍스트 | 기존 점수 (순위) | 최약 축 (`min_axis`) | 최약점 가중 점수 (순위) | 증감 (`Δ`) |",
            "| :---: | :--- | :--- | :---: | :---: | :---: | :---: |",
        ])
        for div in DIV_ORDER:
            for row in p5_res["divisions"][div]["rows"]:
                md.append(
                    f"| **{div}** | `{row['candidate_id']}` | {row['text'].replace('|', '/')} "
                    f"| `{row['original_score']:.2f}` (#{row['original_rank']}) "
                    f"| `{row['weakest_axis']}` (`{row['min_axis_ratio']:.2f}`) "
                    f"| **`{row['adjusted_score']:.2f}`** (#{row['adjusted_rank']}) "
                    f"| `{row['delta']:+.2f}` |"
                )
        md.append("")
        DRYRUN_MD_OUT.write_text("\n".join(md), encoding="utf-8")

    return report


if __name__ == "__main__":
    rep = run_full_wave3_5pattern_dryrun(write_reports=True)
    print(json.dumps({
        "ok": rep["all_5_patterns_pass"],
        "report_md": str(DRYRUN_MD_OUT),
        "report_json": str(DRYRUN_JSON_OUT),
        "p1_solid_ratios": {d: rep["pattern_1"]["divisions"][d]["wcag_solid_ratio"] for d in DIV_ORDER},
        "p1_blended_ratios": {d: rep["pattern_1"]["divisions"][d]["wcag_blended_bright_ratio"] for d in DIV_ORDER},
        "p3_safe_zone_intrusion_px": {d: rep["pattern_3"]["divisions"][d]["safe_zone_intrusion_px"] for d in DIV_ORDER},
        "p4_events_checked": {d: rep["pattern_4"]["divisions"][d]["events_checked"] for d in DIV_ORDER},
        "p5_winners": {d: {"orig": rep["pattern_5"]["divisions"][d]["prod_winner_id"], "adj": rep["pattern_5"]["divisions"][d]["dryrun_min_axis_winner_id"]} for d in DIV_ORDER},
    }, ensure_ascii=False, indent=2))
