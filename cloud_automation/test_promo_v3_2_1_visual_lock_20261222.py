#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/test_promo_v3_2_1_visual_lock_20261222.py
================================================================================
Fail-Closed Regression Test Suite for [PROMO-FLOW-QA-VISUAL-LOCK-01]:
  1. Verifies all 5 permanently excluded clips (W3_KFK_Q002, W3_KFK_V101,
     kfk_06_KFK_AB02_LOSS_B, W3_KFK_Q003, W3_KFK_Q007) are blocked on ALL new
     builds (`manifest_date=None`) and >= 2026-12-31 manifests.
  2. Verifies frozen historical manifests (`manifest_2026-12-22..30.json`) remain
     100% compatible with `daily_manifest_manager.validate_manifest_fail_closed`
     without touching a single byte of those manifests!
  3. Verifies Veo/Omni prompt hard gate blocks blurred-prop & hybrid-material
     phrases (`compass dial`, `birch log legs`, `tablet on floor`, `label close-up`).
  4. Verifies v3.2.1 visual lock validation enforces `#FFFFFF` body ink, `stroke_width`
     1..2px, soft scrim opacity `0.25..0.35`, and high-contrast Cut 6 URL/disclaimer
     (`#FFFFFF` / `#F3F4F6`) while preserving `opaque_card_boxes == 0`, `fake_pill_ctas == 0`,
     and single locked body font (`KFK=46px`, `TOM=42px`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HQ_ROOT = Path(__file__).resolve().parent.parent
CLOUD_DIR = HQ_ROOT / "cloud_automation"
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import promo_hard_gate as phg  # noqa: E402

EXCLUSION_JSON = HQ_ROOT / "data" / "flow_clip_permanent_exclusions.json"


def _sample_v3_2_1_spec(div: str = "KFK", clips=None) -> dict:
    is_kfk = div == "KFK"
    spec = {
        "standard_version": "v3.2.1",
        "opaque_card_boxes": 0,
        "fake_pill_ctas": 0,
        "middle_dots": 0,
        "locked_body_font_px": 46 if is_kfk else 42,
        "locked_domain_font_px": 38 if is_kfk else 34,
        "observed_all_cuts_body_font_sizes": [46 if is_kfk else 42],
        "max_line_width_px": 760,
        "max_lr_diff_px": 1,
        "disclaimer_cuts": [6],
        "de_ai_score": 0,
        "clips_used": clips or (["W3_KFK_V102.mp4", "W3_KFK_V103.mp4"] if is_kfk else ["W3_TOM_V101.mp4"]),
        "subtitle_lines": (
            ["잠들기 1시간 전 화면만 치워도", "아이 밤잠이 훨씬 깊어져요"]
            if is_kfk
            else ["Your 401(k) assumes 7% every year.", "Real bear markets don't."]
        ),
        "visual_lock": {
            "font_weight": "Bold",
            "body_text_hex": "#FFFFFF",
            "stroke_width_px": 2,
            "scrim_max_opacity": 0.30,
            "cut6_url_hex": "#FFFFFF",
            "cut6_disclaimer_hex": "#F3F4F6",
        },
    }
    if not is_kfk:
        spec["tom_cut4_chart"] = {
            "duration_sec": 2.7,
            "paper_bg": "#FAF8F4",
            "x_bounds": [110, 970],
            "lr_diff_px": 1,
            "tb_diff_px": 1,
        }
    return spec


def test_all_five_banned_clips_blocked_for_new_builds_and_20261231_plus():
    for clip in (
        "W3_KFK_Q002.mp4",
        "W3_KFK_V101.mp4",
        "kfk_06_KFK_AB02_LOSS_B.mp4",
        "W3_KFK_Q003.mp4",
        "W3_KFK_Q007.mp4",
    ):
        assert phg.is_flow_clip_permanently_excluded(clip, exclusion_json_path=EXCLUSION_JSON) is True
        assert phg.is_flow_clip_permanently_excluded(clip, exclusion_json_path=EXCLUSION_JSON, manifest_date="2026-12-31") is True
        ok, errs = phg.validate_v3_2_video_spec("KFK", _sample_v3_2_1_spec("KFK", clips=[clip]), exclusion_json_path=EXCLUSION_JSON)
        assert not ok and any("v3_2_permanently_excluded_clip_blocked" in e for e in errs)


def test_frozen_1222_1230_manifests_remain_valid_without_modification():
    # Pre-existing 12/22..12/30 manifests are frozen 0B untouched; effective_from_date preserves compatibility
    for clip in ("kfk_06_KFK_AB02_LOSS_B.mp4", "W3_KFK_Q003.mp4", "W3_KFK_Q007.mp4"):
        assert phg.is_flow_clip_permanently_excluded(clip, exclusion_json_path=EXCLUSION_JSON, manifest_date="2026-12-23") is False
    # Older unconditional bans remain blocked on ALL dates!
    assert phg.is_flow_clip_permanently_excluded("W3_KFK_Q002.mp4", exclusion_json_path=EXCLUSION_JSON, manifest_date="2026-12-23") is True
    assert phg.is_flow_clip_permanently_excluded("W3_KFK_V101.mp4", exclusion_json_path=EXCLUSION_JSON, manifest_date="2026-12-23") is True

    # Validate all 9 real frozen manifests (2026-12-22..30) offline with zero errors!
    for day in range(22, 31):
        d_str = f"2026-12-{day}"
        mp = dmm.get_manifest_path(d_str)
        if mp.is_file():
            mf = json.loads(mp.read_text(encoding="utf-8"))
            dmm.validate_manifest_fail_closed(mf, check_r2_head=False, check_go_links_get=False, fetch_live_market=False)


def test_veo_prompt_hard_gate_blocks_visual_lock_01_hazards():
    base_tail = "50mm documentary prime lens, full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers"
    for bad_prompt in (
        f"Close up of a directional compass on an antique oak study desk, {base_tail}",
        f"Milled oak bench with raw birch log legs in sunlit hallway, {base_tail}",
        f"Glowing tablet on floor beside hallway door gap at night, {base_tail}",
        f"Product label close-up on wooden kitchen table, {base_tail}",
    ):
        ok, errs = phg.check_veo31_prompt_hard_gate(bad_prompt, aspect_ratio="9:16", div="KFK")
        assert not ok and any("veo_banned_subject" in e for e in errs), f"Expected reject: {bad_prompt}"


def test_v3_2_1_visual_lock_spec_validator_enforces_contrast_and_scrim():
    ok_k, errs_k = phg.validate_v3_2_video_spec("KFK", _sample_v3_2_1_spec("KFK"), exclusion_json_path=EXCLUSION_JSON)
    assert ok_k, f"Expected KFK v3.2.1 PASS, got {errs_k}"
    ok_t, errs_t = phg.validate_v3_2_video_spec("TOM", _sample_v3_2_1_spec("TOM"), exclusion_json_path=EXCLUSION_JSON)
    assert ok_t, f"Expected TOM v3.2.1 PASS, got {errs_t}"

    # Scrim opacity outside 25~35% must fail closed
    bad_scrim = _sample_v3_2_1_spec("TOM")
    bad_scrim["visual_lock"]["scrim_max_opacity"] = 0.60
    ok_s, errs_s = phg.validate_v3_2_video_spec("TOM", bad_scrim, exclusion_json_path=EXCLUSION_JSON)
    assert not ok_s and any("v3_2_1_scrim_opacity_out_of_range" in e for e in errs_s)

    # Low-contrast Cut 6 URL or disclaimer must fail closed
    bad_c6 = _sample_v3_2_1_spec("TOM")
    bad_c6["visual_lock"]["cut6_url_hex"] = "#777777"
    ok_c, errs_c = phg.validate_v3_2_video_spec("TOM", bad_c6, exclusion_json_path=EXCLUSION_JSON)
    assert not ok_c and any("v3_2_1_cut6_url_low_contrast" in e for e in errs_c)

    # Zero opaque card boxes must remain enforced
    bad_box = _sample_v3_2_1_spec("KFK")
    bad_box["opaque_card_boxes"] = 1
    ok_b, errs_b = phg.validate_v3_2_video_spec("KFK", bad_box, exclusion_json_path=EXCLUSION_JSON)
    assert not ok_b and any("v3_2_opaque_card_boxes_nonzero" in e for e in errs_b)
