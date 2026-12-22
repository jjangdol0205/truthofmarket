#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/build_promo_v3_2_1_visual_lock.py
================================================================================
Dream Company — [PROMO-FLOW-QA-VISUAL-LOCK-01]
Production v3.2.1 Visual Lock Subtitle & Scrim Renderer + Before/After QA Sheet:
  - Preserves 100% of #85 v3.2 locks:
      * Single locked body font size across ALL cuts (KFK=46px, TOM=42px), <=880px
      * Zero opaque card boxes (`opaque_card_boxes=0`), zero fake pill CTAs (`fake_pill_ctas=0`)
      * Individual-line true horizontal centering (`|left - right| <= 2px`)
      * Single centered disclaimer on Cut 6 ONLY (`disclaimer_cuts=[6]`)
  - Upgrades v3.2 -> v3.2.1 (all 4 Visual Lock Gates):
      1. Prop number/tick/clock/label blur ban (`kfk_06_KFK_AB02_LOSS_B.mp4` permanently excluded)
      2. Unrealistic placement & hybrid material ban (`W3_KFK_Q003.mp4`, `W3_KFK_Q007.mp4` permanently excluded)
      3. Cut 6 URL & disclaimer high-contrast lock:
         - Bold weight (`malgunbd.ttf` / `segoeuib.ttf`)
         - Bright high-contrast inks: URL `#FFFFFF`, Disclaimer `#F3F4F6` (`alpha=248`)
         - Crisp dark outline (`stroke_width=1`) + tight drop shadow (`+2px`)
         - Edge-free localized soft gradient scrim behind text zone ONLY (`max_opacity=0.30`, in `25~35%`)
      4. All-cut body subtitle crispness lock:
         - Bold weight (`malgunbd.ttf` / `georgiab.ttf`)
         - Pure white `#FFFFFF` + dark outline (`stroke_width=2`, `rgba(8,12,10,225)`)
         - Tight dual dark drop shadow (`+2px/+4px`, Gaussian blur `3.5px`)
         - Edge-free localized soft gradient scrim behind text band ONLY (`max_opacity=0.30`, in `25~35%`)
"""
from __future__ import annotations

import datetime as dt
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HQ_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(HQ_ROOT / "scripts"), str(HQ_ROOT / "cloud_automation")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_promo_sample_pilot_03_v3_2 as v32  # noqa: E402
import promo_hard_gate as phg  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
W, H = v32.W, v32.H
QA_DIR = HQ_ROOT / "deliverables" / "qa_visual_lock_01_20261222"
BEFORE_AFTER_PNG = QA_DIR / "qa_v3_2_vs_v3_2_1_before_after.png"
REPORT_JSON = QA_DIR / "v3_2_1_visual_lock_metrics.json"

# Exact v3.2.1 Visual Lock Constants (Fail-Closed aligned with promo_hard_gate.py)
V3_2_1_BODY_TEXT_HEX = "#FFFFFF"
V3_2_1_BODY_TEXT_RGBA = (255, 255, 255, 255)
V3_2_1_CUT6_URL_HEX = "#FFFFFF"
V3_2_1_CUT6_URL_RGBA = (255, 255, 255, 255)
V3_2_1_CUT6_DISC_HEX = "#F3F4F6"
V3_2_1_CUT6_DISC_RGBA = (243, 244, 246, 248)
V3_2_1_STROKE_RGBA = (8, 12, 10, 228)
V3_2_1_BODY_STROKE_PX = 2
V3_2_1_CUT6_STROKE_PX = 1
V3_2_1_SCRIM_MAX_OPACITY = 0.30  # 30.0% — dead-center inside mandated 25~35% range!
V3_2_1_SCRIM_PEAK_ALPHA = int(round(255 * V3_2_1_SCRIM_MAX_OPACITY))  # 77 / 255


def get_v3_2_1_visual_lock_metadata(lang: str) -> Dict[str, Any]:
    return {
        "standard_version": phg.V3_2_1_STANDARD_VERSION,
        "font_weight": "Bold (Malgun Gothic Bold)" if lang == "ko" else "Bold (Georgia Bold / Segoe UI Bold)",
        "body_text_hex": V3_2_1_BODY_TEXT_HEX,
        "stroke_width_px": V3_2_1_BODY_STROKE_PX,
        "stroke_rgba": list(V3_2_1_STROKE_RGBA),
        "drop_shadow_offsets_px": [2, 4],
        "drop_shadow_blur_px": 3.5,
        "scrim_max_opacity": V3_2_1_SCRIM_MAX_OPACITY,
        "scrim_peak_alpha_255": V3_2_1_SCRIM_PEAK_ALPHA,
        "scrim_edge_free_gradient": True,
        "cut6_url_font_weight": "Bold",
        "cut6_url_hex": V3_2_1_CUT6_URL_HEX,
        "cut6_disclaimer_font_weight": "Bold",
        "cut6_disclaimer_hex": V3_2_1_CUT6_DISC_HEX,
        "cut6_stroke_width_px": V3_2_1_CUT6_STROKE_PX,
        "opaque_card_boxes": 0,
        "fake_pill_ctas": 0,
    }


def build_v3_2_1_localized_soft_scrim(
    *,
    band_top_y: int = 1130,
    peak_top_y: int = 1275,
    peak_bot_y: int = 1445,
    band_bot_y: int = 1650,
    max_opacity: float = V3_2_1_SCRIM_MAX_OPACITY,
) -> Image.Image:
    """
    Edge-free localized soft gradient scrim behind the subtitle/footer text band ONLY.
    - ZERO hard box borders, ZERO sharp edges, 0% alpha above `band_top_y` & below `band_bot_y`.
    - Smooth cosine-bell fade in/out peaking at `max_opacity` (`0.25..0.35`, default `0.30`).
    """
    assert 0.25 <= max_opacity <= 0.35, f"Scrim opacity {max_opacity} out of [0.25, 0.35]"
    peak_alpha = int(round(255 * max_opacity))
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(scrim)
    for y in range(max(0, band_top_y), min(H, band_bot_y)):
        if y < peak_top_y:
            t = (y - band_top_y) / max(1, (peak_top_y - band_top_y))
            w_f = 0.5 * (1.0 - math.cos(math.pi * t))
        elif y <= peak_bot_y:
            w_f = 1.0
        else:
            t = (y - peak_bot_y) / max(1, (band_bot_y - peak_bot_y))
            w_f = 0.5 * (1.0 + math.cos(math.pi * t))
        a = int(round(peak_alpha * w_f))
        if a > 0:
            s_draw.line([(0, y), (W - 1, y)], fill=(6, 9, 8, a))
    return scrim


def render_v3_2_1_visual_lock_overlay_png(
    lang: str,
    lines: List[str],
    locked_body_px: int,
    locked_domain_px: int,
    disclaimer: str,
    out_png: Path,
    scrim_base: Image.Image | None = None,
    is_outro: bool = False,
) -> Dict[str, Any]:
    """
    v3.2.1 Visual Lock Editorial Subtitle Overlay Renderer:
      - Keeps locked body font size (KFK=46px, TOM=42px), <=880px width, <=2px line centering.
      - Pure #FFFFFF body ink + Bold weight + dark outline (`stroke_width=2`) + tight drop shadow.
      - Cut 6 URL (`#FFFFFF` Bold + `stroke_width=1`) & disclaimer (`#F3F4F6` Bold + `stroke_width=1`).
      - Localized edge-free soft gradient scrim (`30%` peak opacity, zero rectangular box edges).
    """
    if scrim_base is None:
        scrim_base = build_v3_2_1_localized_soft_scrim(
            band_top_y=1140,
            peak_top_y=1275,
            peak_bot_y=1560 if is_outro else 1435,
            band_bot_y=1700 if is_outro else 1600,
            max_opacity=V3_2_1_SCRIM_MAX_OPACITY,
        )

    canvas = scrim_base.copy()
    shadow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    text_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    t_draw = ImageDraw.Draw(text_layer)

    use_body_serif = (lang == "en")
    f_body = v32._load_sub_font(lang, locked_body_px, bold=True, serif=use_body_serif)
    # v3.2.1 upgrade: Cut 6 domain/URL & disclaimer upgraded to Bold for maximum legibility!
    f_domain = v32._load_sub_font(lang, locked_domain_px, bold=True, serif=False)

    rendered_items: List[Tuple[str, ImageFont.FreeTypeFont, int, Tuple[int, int, int, int], bool, int]] = []
    for idx, ln in enumerate(lines):
        is_domain_line = bool(is_outro and idx == len(lines) - 1)
        f = f_domain if is_domain_line else f_body
        px_sz = locked_domain_px if is_domain_line else locked_body_px
        col = V3_2_1_CUT6_URL_RGBA if is_domain_line else V3_2_1_BODY_TEXT_RGBA
        sw = V3_2_1_CUT6_STROKE_PX if is_domain_line else V3_2_1_BODY_STROKE_PX
        bb_chk = t_draw.textbbox((0, 0), ln, font=f, stroke_width=sw)
        w_chk = int(bb_chk[2] - bb_chk[0])
        assert w_chk <= v32.SUB_MAX_W, (
            f"[v3.2.1 FONT-LOCK OVERFLOW] {ln!r} exceeds {v32.SUB_MAX_W}px at {px_sz}px (got {w_chk}px)"
        )
        rendered_items.append((ln, f, px_sz, col, is_domain_line, sw))

    line_gap = 24
    line_boxes = [v32._measure_true_centered_x(t_draw, ln, f) for (ln, f, _, _, _, _) in rendered_items]
    total_h = sum(b["text_h"] for b in line_boxes) + line_gap * max(0, len(line_boxes) - 1)
    y_cursor = 1348 - total_h // 2

    line_metrics: List[Dict[str, Any]] = []
    for (ln, f, px_sz, col, is_dom, sw), bm in zip(rendered_items, line_boxes):
        x_draw = bm["x_draw"]
        y_draw = y_cursor - bm["bb1"]

        iso = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(iso).text((x_draw, y_draw), ln, font=f, fill=col, stroke_width=sw, stroke_fill=V3_2_1_STROKE_RGBA)
        ibb = iso.getbbox()
        if ibb is not None:
            v_left, v_right = int(ibb[0]), int(W - ibb[2])
            if abs(v_left - v_right) > 1:
                x_draw += int(round((v_right - v_left) / 2.0))
                iso = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(iso).text((x_draw, y_draw), ln, font=f, fill=col, stroke_width=sw, stroke_fill=V3_2_1_STROKE_RGBA)
                ibb = iso.getbbox()
            v_left, v_right = int(ibb[0]), int(W - ibb[2])
            vis_w = int(ibb[2] - ibb[0])
        else:
            v_left, v_right, vis_w = bm["left_margin"], bm["right_margin"], bm["text_w"]

        assert abs(v_left - v_right) <= 2, f"Line pixel center drift > 2px on {ln!r}: left={v_left}, right={v_right}"
        # Tight dual dark drop shadow + crisp dark outline + pure #FFFFFF text
        s_draw.text((x_draw, y_draw + 2), ln, font=f, fill=(0, 0, 0, 235), stroke_width=sw, stroke_fill=(0, 0, 0, 235))
        s_draw.text((x_draw, y_draw + 4), ln, font=f, fill=(0, 0, 0, 165), stroke_width=sw, stroke_fill=(0, 0, 0, 165))
        t_draw.text((x_draw, y_draw), ln, font=f, fill=col, stroke_width=sw, stroke_fill=V3_2_1_STROKE_RGBA)

        line_metrics.append({
            "text": ln,
            "role": "domain" if is_dom else "body",
            "font_size": px_sz,
            "stroke_width_px": sw,
            "text_w": vis_w,
            "left_margin": v_left,
            "right_margin": v_right,
            "lr_diff_px": abs(v_left - v_right),
        })
        y_cursor += bm["text_h"] + line_gap

    # Ending Cut 6 ONLY: high-contrast #F3F4F6 Bold disclaimer with crisp 1px dark outline + shadow
    disc_metric: Dict[str, Any] | None = None
    if is_outro and disclaimer.strip():
        f_disc = v32._load_sub_font(lang, 21, bold=True, serif=False)
        dm = v32._measure_true_centered_x(t_draw, disclaimer, f_disc)
        dx_draw = dm["x_draw"]
        dy_draw = 1524 - dm["bb1"]
        iso_d = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(iso_d).text(
            (dx_draw, dy_draw), disclaimer, font=f_disc, fill=V3_2_1_CUT6_DISC_RGBA,
            stroke_width=V3_2_1_CUT6_STROKE_PX, stroke_fill=V3_2_1_STROKE_RGBA,
        )
        idbb = iso_d.getbbox()
        if idbb is not None:
            dl, dr = int(idbb[0]), int(W - idbb[2])
            if abs(dl - dr) > 1:
                dx_draw += int(round((dr - dl) / 2.0))
                iso_d = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(iso_d).text(
                    (dx_draw, dy_draw), disclaimer, font=f_disc, fill=V3_2_1_CUT6_DISC_RGBA,
                    stroke_width=V3_2_1_CUT6_STROKE_PX, stroke_fill=V3_2_1_STROKE_RGBA,
                )
                idbb = iso_d.getbbox()
            dl, dr, dw = int(idbb[0]), int(W - idbb[2]), int(idbb[2] - idbb[0])
        else:
            dl, dr, dw = dm["left_margin"], dm["right_margin"], dm["text_w"]
        assert abs(dl - dr) <= 2, f"Disclaimer center drift > 2px: left={dl}, right={dr}"
        s_draw.text(
            (dx_draw, dy_draw + 2), disclaimer, font=f_disc, fill=(0, 0, 0, 225),
            stroke_width=V3_2_1_CUT6_STROKE_PX, stroke_fill=(0, 0, 0, 225),
        )
        t_draw.text(
            (dx_draw, dy_draw), disclaimer, font=f_disc, fill=V3_2_1_CUT6_DISC_RGBA,
            stroke_width=V3_2_1_CUT6_STROKE_PX, stroke_fill=V3_2_1_STROKE_RGBA,
        )
        disc_metric = {
            "text": disclaimer,
            "role": "disclaimer",
            "font_size": 21,
            "color_hex": V3_2_1_CUT6_DISC_HEX,
            "stroke_width_px": V3_2_1_CUT6_STROKE_PX,
            "text_w": dw,
            "left_margin": dl,
            "right_margin": dr,
            "lr_diff_px": abs(dl - dr),
        }

    blurred_shadow = shadow_layer.filter(ImageFilter.GaussianBlur(radius=3.5))
    canvas = Image.alpha_composite(canvas, blurred_shadow)
    canvas = Image.alpha_composite(canvas, text_layer)
    canvas.save(out_png, format="PNG")

    return {
        "standard_version": phg.V3_2_1_STANDARD_VERSION,
        "locked_body_font_size": locked_body_px,
        "lines": line_metrics,
        "disclaimer": disc_metric,
        "visual_lock": get_v3_2_1_visual_lock_metadata(lang),
    }


def _extract_clip_frame_9x16(clip_path: Path, at_sec: float, out_png: Path) -> Image.Image:
    assert clip_path.is_file(), f"Missing clip: {clip_path}"
    v32._run_ffmpeg([
        v32.FFMPEG, "-y", "-v", "error", "-threads", "2",
        "-ss", f"{at_sec:.2f}", "-i", str(clip_path),
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,eq=contrast=1.03:saturation=1.02:brightness=-0.015",
        "-frames:v", "1", str(out_png),
    ])
    return Image.open(out_png).convert("RGBA")


def build_before_after_comparison_sheet() -> Dict[str, Any]:
    """
    Renders a single high-resolution Before (v3.2) vs After (v3.2.1) comparison contact sheet:
      Row 1: TOM Cut 1 (Bright Ocean Wave) — v3.2 washed-out vs v3.2.1 crisp white+outline+30% scrim
      Row 2: TOM Cut 2 (Brass Scale) — v3.2 washed-out vs v3.2.1 crisp white+outline+30% scrim
      Row 3: TOM Cut 6 (Dark Notebook URL & Disclaimer) — v3.2 dim vs v3.2.1 high-contrast #FFFFFF/#F3F4F6 Bold
      Row 4: KFK Bright Sunlit Floor — v3.2 soft vs v3.2.1 crisp 46px Bold + outline + 30% scrim
      Row 5: Banned Clip #1 (kfk_06_KFK_AB02_LOSS_B garbled ruler) -> Clean Replacement (W3_KFK_V105 study desk)
      Row 6: Banned Clip #2 (W3_KFK_Q003 hallway floor tablet) -> Clean Replacement (W3_KFK_V102 bedside lamp)
      Row 7: Banned Clip #3 (W3_KFK_Q007 hybrid birch-log bench) -> Clean Replacement (W3_KFK_V103 solid oak hall)
    """
    QA_DIR.mkdir(parents=True, exist_ok=True)
    old_vig = v32._build_lower_vignette_layer()
    kfk_disc = "질병관리청 2017 기준 참고용이며 비의료 정보입니다"
    tom_disc = "Educational historical study only. Not financial advice."

    comparisons = [
        {
            "id": "01_tom_cut1_bright_wave",
            "before_l1": "BEFORE (v3.2) | TOM Cut 1 (W3_TOM_Q001)",
            "before_l2": "밝은 파도 배경에서 자막 경계 흐림",
            "after_l1": "AFTER (v3.2.1) | TOM Cut 1 (42px Bold)",
            "after_l2": "#FFFFFF + 2px 외곽선 + 30% 무경계 스크림",
            "lang": "en",
            "body_px": 42,
            "dom_px": 34,
            "is_outro": False,
            "disc": tom_disc,
            "before_clip": HQ_ROOT / "flow_vault" / "div_1" / "W3_TOM_Q001.mp4",
            "after_clip": HQ_ROOT / "flow_vault" / "div_1" / "W3_TOM_Q001.mp4",
            "sec": 1.6,
            "lines": ["Your 401(k) assumes 7% every year.", "Real bear markets don't."],
        },
        {
            "id": "02_tom_cut2_brass_scale",
            "before_l1": "BEFORE (v3.2) | TOM Cut 2 (W3_TOM_Q002)",
            "before_l2": "황동 저울 밝은 배경 자막 대비 부족",
            "after_l1": "AFTER (v3.2.1) | TOM Cut 2 (42px Bold)",
            "after_l2": "#FFFFFF + 2px 외곽선 + 30% 무경계 스크림",
            "lang": "en",
            "body_px": 42,
            "dom_px": 34,
            "is_outro": False,
            "disc": tom_disc,
            "before_clip": HQ_ROOT / "flow_vault" / "div_1" / "W3_TOM_Q002.mp4",
            "after_clip": HQ_ROOT / "flow_vault" / "div_1" / "W3_TOM_Q002.mp4",
            "sec": 1.4,
            "lines": ["Take a 25% hit in Year 1,", "and the next 25 years change fast."],
        },
        {
            "id": "03_tom_cut6_dark_url_disc",
            "before_l1": "BEFORE (v3.2) | TOM Cut 6 (W3_TOM_Q017)",
            "before_l2": "어두운 노트 배경 URL·면책문구 시인성 약함",
            "after_l1": "AFTER (v3.2.1) | TOM Cut 6 고대비 고정",
            "after_l2": "URL #FFFFFF Bold · 면책 #F3F4F6 Bold + 1px",
            "lang": "en",
            "body_px": 42,
            "dom_px": 34,
            "is_outro": True,
            "disc": tom_disc,
            "before_clip": HQ_ROOT / "flow_vault" / "div_1" / "W3_TOM_Q017.mp4",
            "after_clip": HQ_ROOT / "flow_vault" / "div_1" / "W3_TOM_Q017.mp4",
            "sec": 1.5,
            "lines": ["Run your Year-1 crash math free", "truthofmarket.com/tools"],
        },
        {
            "id": "04_kfk_bright_sunlit_floor",
            "before_l1": "BEFORE (v3.2) | KFK 밝은 햇살 바닥",
            "before_l2": "KFK_AB05_SELF_A 밝은 바닥 자막 묻힘",
            "after_l1": "AFTER (v3.2.1) | KFK 46px Bold 고정",
            "after_l2": "#FFFFFF + 2px 외곽선 + 그림자 + 30% 스크림",
            "lang": "ko",
            "body_px": 46,
            "dom_px": 38,
            "is_outro": False,
            "disc": kfk_disc,
            "before_clip": HQ_ROOT / "flow_vault" / "div_5" / "KFK_AB05_SELF_A.mp4",
            "after_clip": HQ_ROOT / "flow_vault" / "div_5" / "KFK_AB05_SELF_A.mp4",
            "sec": 1.2,
            "lines": ["잠들기 1시간 전 화면만 치워도", "아이 밤잠이 훨씬 깊어져요"],
        },
        {
            "id": "05_ban_ab02_garbled_ruler",
            "before_l1": "BEFORE [영구배제#1] kfk_06_KFK_AB02_LOSS_B",
            "before_l2": "원목 키측정기 '1426-25' AI 숫자 뭉개짐",
            "after_l1": "AFTER [자연대체] W3_KFK_V105 (원목 책상)",
            "after_l2": "숫자·눈금 0건 무지 원목 소품 + v3.2.1 자막",
            "lang": "ko",
            "body_px": 46,
            "dom_px": 38,
            "is_outro": False,
            "disc": kfk_disc,
            "before_clip": HQ_ROOT / "cloud_automation" / "assets" / "flow_clips" / "kfk" / "kfk_06_KFK_AB02_LOSS_B.mp4",
            "after_clip": HQ_ROOT / "flow_vault" / "div_5" / "W3_KFK_V105.mp4",
            "sec": 1.4,
            "lines": ["오늘 하루 잰 숫자는 잠깐이에요", "여섯 달 사이 자란 폭이 진짜예요"],
        },
        {
            "id": "06_ban_q003_floor_tablet",
            "before_l1": "BEFORE [영구배제#2] W3_KFK_Q003",
            "before_l2": "어두운 복도 바닥 문틈 태블릿 비현실 배치",
            "after_l1": "AFTER [자연대체] W3_KFK_V102 (침대 협탁)",
            "after_l2": "자연 실생활 협탁 스탠드 + v3.2.1 자막",
            "lang": "ko",
            "body_px": 46,
            "dom_px": 38,
            "is_outro": False,
            "disc": kfk_disc,
            "before_clip": HQ_ROOT / "flow_vault" / "div_5" / "W3_KFK_Q003.mp4",
            "after_clip": HQ_ROOT / "flow_vault" / "div_5" / "W3_KFK_V102.mp4",
            "sec": 1.4,
            "lines": ["잠들기 30분 전 환한 거실 불빛,", "깊은 잠을 1시간 늦춰요"],
        },
        {
            "id": "07_ban_q007_hybrid_bench",
            "before_l1": "BEFORE [영구배제#3] W3_KFK_Q007",
            "before_l2": "가공원목 상판 + 자작 통나무다리 이종 결합",
            "after_l1": "AFTER [자연대체] W3_KFK_V103 + Cut 6 고대비",
            "after_l2": "단일 원목 복도 + URL #FFFFFF · 면책 #F3F4F6",
            "lang": "ko",
            "body_px": 46,
            "dom_px": 38,
            "is_outro": True,
            "disc": kfk_disc,
            "before_clip": HQ_ROOT / "flow_vault" / "div_5" / "W3_KFK_Q007.mp4",
            "after_clip": HQ_ROOT / "flow_vault" / "div_5" / "W3_KFK_V103.mp4",
            "sec": 1.4,
            "lines": ["우리 아이 또래 백분위 1분 무료 확인", "kidsfit.co.kr/go/ig"],
        },
    ]

    # 2-column x 4-row grid of Before|After pairs (Telegram/Gmail optimal ratio ~1.85:1, w+h < 4600!)
    # Slots 1..7 = all 7 Before|After comparisons; Slot 8 = 1:1 Native Zoom Inset + v3.2.1 Lock Spec Card
    tw, th = 360, 640
    pair_gap = 26
    pair_w = tw * 2 + pair_gap  # 746 px
    col_gap = 32
    pad = 24
    lh = 48
    bh = 86
    cell_h = th + lh
    row_gap = 22
    sheet_w = pad + pair_w + col_gap + pair_w + pad  # 1572 px
    sheet_h = bh + pad + 4 * cell_h + 3 * row_gap + pad  # 2934 px
    sheet = Image.new("RGB", (sheet_w, sheet_h), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)

    f_title = ImageFont.truetype(r"C:\Windows\Fonts\malgunbd.ttf", 26)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", 16)
    f_lbl_b = ImageFont.truetype(r"C:\Windows\Fonts\malgunbd.ttf", 13)
    f_lbl_s = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", 12)
    f_card_h = ImageFont.truetype(r"C:\Windows\Fonts\malgunbd.ttf", 18)
    f_card_b = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", 14)

    draw.text(
        (pad, 16),
        "[PROMO-FLOW-QA-VISUAL-LOCK-01] v3.2 (좌 BEFORE) vs v3.2.1 (우 AFTER) 4대 시각 QA 보강 비교",
        font=f_title,
        fill=(248, 250, 252),
    )
    draw.text(
        (pad, 52),
        "① 소품 숫자뭉개짐 배제   ② 비현실 배치·이종재질 배제   ③ Cut 6 URL·면책 고대비(#FFFFFF/#F3F4F6 Bold)   ④ 전 컷 Bold+#FFFFFF+2px외곽선+30%무경계스크림",
        font=f_sub,
        fill=(186, 198, 210),
    )

    metrics_list = []
    zoom_sources: Dict[str, Tuple[Image.Image, Image.Image]] = {}
    with tempfile.TemporaryDirectory(prefix="v321_qa_") as td:
        tmp = Path(td)
        for idx, item in enumerate(comparisons):
            bg_before = _extract_clip_frame_9x16(item["before_clip"], item["sec"], tmp / f"{item['id']}_b_raw.png")
            bg_after = _extract_clip_frame_9x16(item["after_clip"], item["sec"], tmp / f"{item['id']}_a_raw.png")

            ov_b_png = tmp / f"{item['id']}_ov_before.png"
            v32.render_locked_font_subtitle_overlay_png(
                lang=item["lang"],
                lines=item["lines"],
                locked_body_px=item["body_px"],
                locked_domain_px=item["dom_px"],
                disclaimer=item["disc"] if item["is_outro"] else "",
                out_png=ov_b_png,
                vignette_base=old_vig,
                is_outro=item["is_outro"],
            )
            ov_a_png = tmp / f"{item['id']}_ov_after.png"
            m_after = render_v3_2_1_visual_lock_overlay_png(
                lang=item["lang"],
                lines=item["lines"],
                locked_body_px=item["body_px"],
                locked_domain_px=item["dom_px"],
                disclaimer=item["disc"] if item["is_outro"] else "",
                out_png=ov_a_png,
                is_outro=item["is_outro"],
            )

            comp_b = Image.alpha_composite(bg_before, Image.open(ov_b_png).convert("RGBA")).convert("RGB")
            comp_a = Image.alpha_composite(bg_after, Image.open(ov_a_png).convert("RGBA")).convert("RGB")

            if item["id"] in ("01_tom_cut1_bright_wave", "03_tom_cut6_dark_url_disc"):
                zoom_sources[item["id"]] = (comp_b, comp_a)

            grid_r = idx // 2
            grid_c = idx % 2
            x_left = pad + grid_c * (pair_w + col_gap)
            x_right = x_left + tw + pair_gap
            y_top = bh + pad + grid_r * (cell_h + row_gap)

            sheet.paste(comp_b.resize((tw, th), Image.Resampling.LANCZOS), (x_left, y_top))
            sheet.paste(comp_a.resize((tw, th), Image.Resampling.LANCZOS), (x_right, y_top))

            # Center arrow between BEFORE and AFTER
            ax = x_left + tw + 4
            ay = y_top + th // 2 - 14
            draw.text((ax, ay), "→", font=f_card_h, fill=(242, 226, 178))

            # 2-line bottom label bars (Red tint BEFORE, Emerald tint AFTER)
            draw.rectangle([x_left, y_top + th, x_left + tw, y_top + th + lh], fill=(64, 30, 32))
            draw.rectangle([x_right, y_top + th, x_right + tw, y_top + th + lh], fill=(20, 56, 42))
            draw.text((x_left + 8, y_top + th + 6), item["before_l1"], font=f_lbl_b, fill=(255, 224, 224))
            draw.text((x_left + 8, y_top + th + 26), item["before_l2"], font=f_lbl_s, fill=(235, 194, 194))
            draw.text((x_right + 8, y_top + th + 6), item["after_l1"], font=f_lbl_b, fill=(216, 255, 232))
            draw.text((x_right + 8, y_top + th + 26), item["after_l2"], font=f_lbl_s, fill=(184, 238, 208))

            metrics_list.append({
                "id": item["id"],
                "before_clip": item["before_clip"].name,
                "after_clip": item["after_clip"].name,
                "after_metrics": m_after,
            })

    # Slot 8 (Row 4, Col 2): High-Res Lower-Third Crop Zoom (TOM Cut 1 & Cut 6) + v3.2.1 Lock Audit Card
    s8_x = pad + pair_w + col_gap
    s8_y = bh + pad + 3 * (cell_h + row_gap)
    draw.rectangle([s8_x, s8_y, s8_x + pair_w, s8_y + cell_h], fill=(26, 30, 36), outline=(58, 68, 82), width=2)
    draw.text((s8_x + 16, s8_y + 14), "확대 검수 (Lower-Third 고해상도 크롭) + v3.2.1 Visual Lock 명세", font=f_card_h, fill=(246, 248, 250))

    # Zoom 1: TOM Cut 1 Bright Wave subtitle zone (y=1240..1470 from 1080x1920 -> crisp 352x122 side-by-side!)
    z_w, z_h = 348, 128
    if "01_tom_cut1_bright_wave" in zoom_sources:
        zb, za = zoom_sources["01_tom_cut1_bright_wave"]
        cb = zb.crop((80, 1255, 1000, 1465)).resize((z_w, z_h), Image.Resampling.LANCZOS)
        ca = za.crop((80, 1255, 1000, 1465)).resize((z_w, z_h), Image.Resampling.LANCZOS)
        zy1 = s8_y + 52
        sheet.paste(cb, (s8_x + 16, zy1))
        sheet.paste(ca, (s8_x + 16 + z_w + 18, zy1))
        draw.text((s8_x + 18, zy1 + z_h + 4), "▲ TOM Cut 1 BEFORE (밝은 파도 묻힘)", font=f_lbl_s, fill=(248, 196, 196))
        draw.text((s8_x + 18 + z_w + 18, zy1 + z_h + 4), "▲ TOM Cut 1 AFTER (#FFFFFF+2px+30%스크림)", font=f_lbl_s, fill=(192, 248, 214))

    # Zoom 2: TOM Cut 6 Dark Notebook URL & Disclaimer zone (y=1260..1585 -> crisp 348x150 side-by-side!)
    z2_h = 148
    if "03_tom_cut6_dark_url_disc" in zoom_sources:
        zb6, za6 = zoom_sources["03_tom_cut6_dark_url_disc"]
        cb6 = zb6.crop((60, 1265, 1020, 1585)).resize((z_w, z2_h), Image.Resampling.LANCZOS)
        ca6 = za6.crop((60, 1265, 1020, 1585)).resize((z_w, z2_h), Image.Resampling.LANCZOS)
        zy2 = s8_y + 210
        sheet.paste(cb6, (s8_x + 16, zy2))
        sheet.paste(ca6, (s8_x + 16 + z_w + 18, zy2))
        draw.text((s8_x + 18, zy2 + z2_h + 4), "▲ TOM Cut 6 BEFORE (URL·면책 어둡고 흐림)", font=f_lbl_s, fill=(248, 196, 196))
        draw.text((s8_x + 18 + z_w + 18, zy2 + z2_h + 4), "▲ TOM Cut 6 AFTER (URL #FFFFFF · 면책 #F3F4F6 Bold)", font=f_lbl_s, fill=(192, 248, 214))

    # Spec Summary Box at bottom of Slot 8
    sy = s8_y + 392
    draw.line([(s8_x + 16, sy - 8), (s8_x + pair_w - 16, sy - 8)], fill=(64, 76, 92), width=1)
    spec_lines = [
        ("v3.2.1 4대 Visual Lock 영구 하드게이트 (1월 신규 조립부터 전면 강제)", (244, 228, 178), f_lbl_b),
        ("• #85 불변: 단일 폰트(KFK 46px / TOM 42px), 카드박스 0 · 알약버튼 0 · 줄별 중앙 <=2px", (226, 232, 240), f_card_b),
        ("• 본문 자막: Bold + 순백 #FFFFFF + 어두운 외곽선 2px(rgba 8,12,10,228) + 그림자 +2/+4(블러 3.5)", (226, 232, 240), f_card_b),
        ("• Cut 6 URL/면책: Bold + URL #FFFFFF · 면책 #F3F4F6(a=248) + 1px 외곽선 + 그림자", (226, 232, 240), f_card_b),
        ("• 무경계 국소 스크림: 자막 영역 한정 코사인-벨 그라데이션 (최대 불투명도 30.0%, 경계선 0)", (226, 232, 240), f_card_b),
        ("• 영구 배제 3종 추가 (effective >= 2026-12-31, 12/22~30 동결큐 0B 무접촉):", (252, 206, 206), f_lbl_b),
        ("  1) kfk_06_KFK_AB02_LOSS_B.mp4 (키측정기 숫자 뭉개짐) -> W3_KFK_V105", (236, 214, 214), f_card_b),
        ("  2) W3_KFK_Q003.mp4 (복도 바닥 문틈 태블릿 비현실 배치) -> W3_KFK_V102", (236, 214, 214), f_card_b),
        ("  3) W3_KFK_Q007.mp4 (가공상판+자작 통나무다리 이종결합) -> W3_KFK_V103", (236, 214, 214), f_card_b),
        ("• flow_wave_queue.json PENDING 프롬프트 83/728건 선제 정화 완료 (12:57 KST)", (184, 244, 210), f_lbl_b),
        ("• 12/22~30 manifest 0B · 웹 HTML/JS/CSS 0B · Flow 0cr · 유료 LLM $0", (176, 194, 214), f_card_b),
    ]
    cy = sy + 2
    for txt, col, fnt in spec_lines:
        draw.text((s8_x + 18, cy), txt, font=fnt, fill=col)
        cy += 24 if fnt == f_lbl_b else 25

    sheet.save(BEFORE_AFTER_PNG, format="PNG", optimize=True)
    sz_bytes = BEFORE_AFTER_PNG.stat().st_size
    payload = {
        "ok": True,
        "generated_at_kst": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "before_after_png": str(BEFORE_AFTER_PNG),
        "before_after_bytes": sz_bytes,
        "before_after_mb": round(sz_bytes / (1024 * 1024), 2),
        "dimensions": f"{sheet_w}x{sheet_h}",
        "visual_lock_params_ko": get_v3_2_1_visual_lock_metadata("ko"),
        "visual_lock_params_en": get_v3_2_1_visual_lock_metadata("en"),
        "rows_count": len(metrics_list),
        "rows": metrics_list,
    }
    REPORT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = build_before_after_comparison_sheet()
    print(json.dumps({
        "ok": res["ok"],
        "before_after_png": res["before_after_png"],
        "before_after_bytes": res["before_after_bytes"],
        "before_after_mb": res["before_after_mb"],
        "dimensions": res["dimensions"],
        "rows_count": res["rows_count"],
    }, ensure_ascii=False, indent=2))
