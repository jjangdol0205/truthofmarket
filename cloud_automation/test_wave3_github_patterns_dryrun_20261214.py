#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Isolated dry-run unit tests for Wave 3 Weekly GitHub 5 Patterns (0B live queue/web/scorer guarantee)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import wave3_github_patterns_dryrun as w3  # noqa: E402


def test_pattern1_openshorts_hook_overlay_5divs_wcag_and_safezone() -> None:
    spec = w3.load_wave3_spec()
    res = w3.validate_pattern1_hook_overlays(spec)
    assert res["ok"] is True
    for div in w3.DIV_ORDER:
        d = res["divisions"][div]
        assert d["passed"] is True
        assert d["wcag_solid_ratio"] >= 7.0
        assert d["wcag_blended_bright_ratio"] >= 4.5

    # Fail-Closed negative test: hook box intruding right blocked zone (>888) MUST fail!
    bad_spec = copy.deepcopy(spec)
    bad_spec["pattern_1_openshorts_hook_overlay"]["divisions"]["TOM"]["hook_box"] = [116, 360, 920, 760]
    with pytest.raises(w3.Wave3DryRunValidationError):
        w3.validate_pattern1_hook_overlays(bad_spec)


def test_pattern2_remotion_3frame_motion_qa_pass_and_fail_closed() -> None:
    spec = w3.load_wave3_spec()
    good_tl = {
        "frames": {
            "0.5s_cover": {"safe_zone_0px": True},
            "5.0s_body": {"safe_zone_0px": True},
            "endcard": {"safe_zone_0px": True},
        },
        "first_2s_motion_mad": 3.8,
        "cut_durations_sec": [2.0, 2.4, 2.3],
        "max_stagnant_plateau_sec": 0.3,
        "text_popin_ms": 180,
        "text_popin_scale_peak": 1.04,
        "text_popin_peak_box": [116, 360, 868, 760],
    }
    assert w3.validate_pattern2_motion_qa("TOM", good_tl, spec)["passed"] is True

    # Static opening cut (MAD < 1.5) -> FAIL
    bad_static = dict(good_tl, first_2s_motion_mad=0.2)
    with pytest.raises(w3.Wave3DryRunValidationError, match="FIRST_2S_STATIC_CUT"):
        w3.validate_pattern2_motion_qa("TOM", bad_static, spec)

    # Stagnant plateau >= 1.2s -> FAIL
    bad_stag = dict(good_tl, max_stagnant_plateau_sec=1.5)
    with pytest.raises(w3.Wave3DryRunValidationError, match="STAGNANT_FRAME_PLATEAU"):
        w3.validate_pattern2_motion_qa("TOM", bad_stag, spec)

    # Pop-in overshoot outside Safe Zone bottom (y1=1260 > 1248) -> FAIL
    bad_box = dict(good_tl, text_popin_peak_box=[116, 900, 868, 1260])
    with pytest.raises(w3.Wave3DryRunValidationError, match="TEXT_POPIN_SAFE_ZONE_OVERSHOOT"):
        w3.validate_pattern2_motion_qa("TOM", bad_box, spec)


def test_pattern3_claude_shorts_whisper_free_word_sync_and_0px_safezone() -> None:
    spec = w3.load_wave3_spec()
    # Whisper & TTS MUST raise Fail-Closed error
    with pytest.raises(w3.Wave3DryRunValidationError, match="WHISPER_FORBIDDEN"):
        w3.allocate_word_sync_timings_cut_beat("Test hook", lang="en", cut_start_sec=0.5, cut_end_sec=2.0, whisper_used=True)
    with pytest.raises(w3.Wave3DryRunValidationError, match="TTS_FORBIDDEN"):
        w3.allocate_word_sync_timings_cut_beat("Test hook", lang="en", cut_start_sec=0.5, cut_end_sec=2.0, tts_used=True)

    # Verify exact timing closure & RGBA 0px safe-zone across all 5 divisions
    samples = {
        "TOM": "24 months in T-bills bridges most crashes",
        "KFG": "Exact-month US CDC percentile shows more",
        "GBA": "暴落時に売らずに守る安全資金の順序",
        "HERO": "어머니 내 어머니 이제 울지 마세요",
        "KFK": "학년보다 지난 1년 키 곡선이 신호예요",
    }
    for div, txt in samples.items():
        lang = spec["pattern_1_openshorts_hook_overlay"]["divisions"][div]["lang"]
        words = w3.allocate_word_sync_timings_cut_beat(txt, lang=lang, cut_start_sec=2.0, cut_end_sec=5.2)
        assert words[0]["start_sec"] == 2.0
        assert words[-1]["end_sec"] == 5.2
        assert all(w["whisper_used"] is False and w["tts_used"] is False for w in words)
        frame = w3.render_word_sync_dryrun_frame_and_assert_safe_zone(div, txt, words[0]["word"], spec)
        assert frame["safe_zone_check"]["safe_zone_passed"] is True


def test_pattern4_template_tiktok_ass_timestamp_strict_and_overlap_guard() -> None:
    # Rounding boundary carry test: 59.996s MUST format as 0:01:00.00 (NEVER 0:00:60.00!)
    assert w3.format_ass_timestamp(0.0) == "0:00:00.00"
    assert w3.format_ass_timestamp(59.996) == "0:01:00.00"
    assert w3.parse_ass_timestamp("0:01:00.00") == 6000

    # Reject SRT comma, 2-digit hour, 3-digit ms, out-of-bounds seconds
    for bad_ts in ("00:00:01,500", "00:00:01.50", "0:00:01.500", "0:00:60.00", "0:60:00.00"):
        with pytest.raises(w3.Wave3DryRunValidationError):
            w3.parse_ass_timestamp(bad_ts)

    # Clean non-overlapping events PASS
    good_evs = [
        {"layer": 0, "start": "0:00:00.50", "end": "0:00:02.00", "text": "Hook"},
        {"layer": 0, "start": "0:00:02.00", "end": "0:00:04.50", "text": "Body"},
    ]
    assert w3.validate_ass_dialogue_events(good_evs)["passed"] is True

    # Reversal -> FAIL
    with pytest.raises(w3.Wave3DryRunValidationError, match="TIMING_REVERSAL"):
        w3.validate_ass_dialogue_events([{"layer": 0, "start": "0:00:04.00", "end": "0:00:03.50"}])

    # Overlap -> FAIL
    with pytest.raises(w3.Wave3DryRunValidationError, match="TIMING_OVERLAP"):
        w3.validate_ass_dialogue_events([
            {"layer": 0, "start": "0:00:00.50", "end": "0:00:02.50"},
            {"layer": 0, "start": "0:00:02.00", "end": "0:00:04.00"},
        ])


def test_pattern5_youtube_agent_min_axis_corrects_numeric_bias_dryrun_only() -> None:
    profs = w3.prod_scorer.load_niche_profiles()
    kfg_prof = profs["divisions"]["KFG"]

    # Number-stuffed biased hook (2 numbers, concise, question, but ZERO parent self-substitution -> weak axis = 0.15)
    num_biased = {"id": "BIAS", "format_family": "numeric_parent_question", "text": "±3.3 inches, 6.6 in band, 2000 chart?"}
    # Balanced hook (1 clear number, slightly longer 11 words -> concise=0.65, question=1.0, parent_sub=0.75)
    balanced = {"id": "BAL", "format_family": "numeric_parent_question", "text": "Is the classic ±3.3 inch height formula misleading your child's growth?"}

    r_bias = w3.score_hook_min_axis_dryrun("KFG", num_biased, kfg_prof)
    r_bal = w3.score_hook_min_axis_dryrun("KFG", balanced, kfg_prof)

    # Under raw production sum, number-biased beats balanced; under min-axis weighting, balanced wins!
    assert r_bias["original_score"] > r_bal["original_score"]
    assert r_bias["delta"] <= -15.0
    assert r_bal["adjusted_score"] > r_bias["adjusted_score"]

    # Full 5-pattern dry-run (no disk writes in unit test)
    rep = w3.run_full_wave3_5pattern_dryrun(write_reports=False)
    assert rep["all_5_patterns_pass"] is True
    assert rep["guardrails"]["production_hook_scorer_bytes_changed"] == 0
