#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Integration Tests for Component 3:
Flow 24,990 Credit Vault 48h/7d Performance Attribution
(`vault_clip_ids` -> `data/flow_vault_theme_scores.json`).
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import flow_character_track as fct  # noqa: E402
import multichannel_metrics_tracker as mc  # noqa: E402


def test_flow_character_track_passthrough_and_sanctuaries(tmp_path: Path) -> None:
    # Sanctuary invariants untouched
    assert fct.FLOW_CHAR_PILOT_DIVS == frozenset({"KFK"})
    assert "TOM" in fct.FINANCIAL_SHADOW_LOCKED_DIVS
    assert "GBA" in fct.FINANCIAL_SHADOW_LOCKED_DIVS

    # SLOT_A stays 100% protected with empty vault attribution fields
    res_a = fct.check_flow_character_eligibility(
        div="KFK",
        slot_id="SLOT_A",
        episode_key="KFK_2026-12-03_SLOT_A",
        vault_root=tmp_path,
        today_kst=dt.date(2026, 12, 3),
        allow_r2_hydrate=False,
    )
    assert res_a["eligible"] is False
    assert res_a["ab_track"] == "slot_a_realui"
    assert res_a["theme_tag"] == ""
    assert res_a["wave_id"] == ""
    assert res_a["vault_clip_ids"] == []
    assert res_a["vault_theme_tags"] == []

    # Financial div TOM stays shadow-locked through 2026-12-08
    res_tom = fct.check_flow_character_eligibility(
        div="TOM",
        slot_id="SLOT_B",
        episode_key="TOM_2026-12-03_SLOT_B",
        vault_root=tmp_path,
        today_kst=dt.date(2026, 12, 3),
        allow_r2_hydrate=False,
    )
    assert res_tom["eligible"] is False
    assert res_tom["flow_fallback_reason"] == "financial_div_shadow_14d_locked"

    # Valid SLOT_B KFK manifest passes through theme_tag, wave_id, vault_clip_ids, vault_theme_tags
    div5 = tmp_path / "div_5"
    clips_clean = div5 / "character_clips_clean"
    pip_dir = div5 / "character_pip"
    clips_clean.mkdir(parents=True, exist_ok=True)
    pip_dir.mkdir(parents=True, exist_ok=True)
    clip1 = clips_clean / "kfk_sleep_01.mp4"
    clip2 = clips_clean / "kfk_sleep_02.mp4"
    clip1.write_bytes(b"MP4" * 10_000)
    clip2.write_bytes(b"MP4" * 10_000)
    pip_png = pip_dir / "kfk_pip.png"
    pip_png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 2048)

    manifest = {
        "schema_version": "flow-character-manifest-v1",
        "division": "KFK",
        "wave_id": "wave_1_20261204",
        "pip_avatar_png": "character_pip/kfk_pip.png",
        "clips": [
            {
                "clip_id": "KFK_W1_SLEEP_01",
                "clean_clip_path": "character_clips_clean/kfk_sleep_01.mp4",
                "duration_sec": 6.5,
                "audio_streams": 0,
                "art_style": "stylized_original_character",
                "theme_tag": "kfk_sleep_golden_time",
                "wave_id": "wave_1_20261204",
                "tags": ["google_flow_web_studio"],
            },
            {
                "clip_id": "KFK_W1_SLEEP_02",
                "clean_clip_path": "character_clips_clean/kfk_sleep_02.mp4",
                "duration_sec": 6.2,
                "audio_streams": 0,
                "art_style": "stylized_original_character",
                "theme_tag": "kfk_posture_desk",
                "wave_id": "wave_1_20261204",
                "tags": ["google_flow_web_studio"],
            },
        ],
    }
    (div5 / "character_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    res_b = fct.check_flow_character_eligibility(
        div="KFK",
        slot_id="SLOT_B",
        episode_key="KFK_2026-12-03_SLOT_B_TEST",
        vault_root=tmp_path,
        lru_state_path=tmp_path / "lru.json",
        today_kst=dt.date(2026, 12, 3),
        persist_lru=False,
        allow_r2_hydrate=False,
    )
    assert res_b["eligible"] is True
    assert res_b["wave_id"] == "wave_1_20261204"
    assert res_b["theme_tag"] in ("kfk_sleep_golden_time", "kfk_posture_desk")
    assert set(res_b["vault_clip_ids"]) == {"KFK_W1_SLEEP_01", "KFK_W1_SLEEP_02"}
    assert set(res_b["vault_theme_tags"]) == {"kfk_sleep_golden_time", "kfk_posture_desk"}


def test_cloud_promo_runner_collect_episode_vault_attribution() -> None:
    # SLOT_A without vault clip -> empty dict (100% backward compatible)
    assert cpr.collect_episode_vault_attribution(vault_clip=None, flow_elig=None, ab_track="slot_a_realui") == {}

    # Merges & deduplicates B-roll vault clip + SLOT_B character clips cleanly
    attr = cpr.collect_episode_vault_attribution(
        vault_clip={"clip_id": "HERO_STAGE_01", "theme_tag": "hero_mother_spring", "wave_id": "wave_1"},
        flow_elig={
            "vault_clip_ids": ["KFK_W1_01", "HERO_STAGE_01"],
            "vault_theme_tags": ["kfk_sleep_930pm"],
            "wave_id": "wave_1",
        },
        ab_track="slot_b_flowchar",
    )
    assert attr["vault_clip_ids"] == ["HERO_STAGE_01", "KFK_W1_01"]
    assert attr["vault_theme_tags"] == ["hero_mother_spring", "kfk_sleep_930pm"]
    assert attr["vault_wave_id"] == "wave_1"


def test_compute_flow_vault_theme_scores_promote_demote_and_observing() -> None:
    now_utc = dt.datetime(2026, 12, 10, 0, 0, 0, tzinfo=dt.timezone.utc)
    updated_kst = "2026-12-10 09:00:00 KST"

    uploads = [
        # 1. Winner theme (3 matured >= 48h episodes, avg 70 views vs median 20 = 3.0x+, /go/ clicks) -> PROMOTED_CHAMPION (weight 2.0)
        {
            "div": "HERO",
            "date": "2026-12-06",
            "yt_video_id": "yt_win_1",
            "ig_media_id": "ig_win_1",
            "vault_clip_ids": ["HERO_W1_STAGE_01"],
            "vault_theme_tags": ["hero_mother_spring"],
            "vault_wave_id": "wave_1",
        },
        {
            "div": "HERO",
            "date": "2026-12-05",
            "yt_video_id": "yt_win_2",
            "vault_clip_ids": ["HERO_W1_STAGE_02"],
            "vault_theme_tags": ["hero_mother_spring"],
            "vault_wave_id": "wave_1",
        },
        {
            "div": "HERO",
            "date": "2026-12-04",
            "yt_video_id": "yt_win_3",
            "vault_clip_ids": ["HERO_W1_STAGE_03"],
            "vault_theme_tags": ["hero_mother_spring"],
            "vault_wave_id": "wave_1",
        },
        # 2. Immature theme (< 48h even with huge views=200) -> OBSERVING (weight 1.0)
        {
            "div": "KFG",
            "date": "2026-12-09",
            "yt_video_id": "yt_new_1",
            "vault_clip_ids": ["KFG_W1_WALL_01"],
            "vault_theme_tags": ["kfg_barefoot_wall"],
            "vault_wave_id": "wave_1",
        },
        # 3. 3 consecutive 48h+ underperformers (< 0.5x of median=20 => < 10) -> DEMOTED_035X (weight 0.35)
        {
            "div": "KFK",
            "date": "2026-12-07",
            "yt_video_id": "yt_lose_1",
            "vault_clip_ids": ["KFK_W1_BAD_01"],
            "vault_theme_tags": ["kfk_generic_bg"],
            "vault_wave_id": "wave_1",
        },
        {
            "div": "KFK",
            "date": "2026-12-06",
            "yt_video_id": "yt_lose_2",
            "vault_clip_ids": ["KFK_W1_BAD_02"],
            "vault_theme_tags": ["kfk_generic_bg"],
            "vault_wave_id": "wave_1",
        },
        {
            "div": "KFK",
            "date": "2026-12-05",
            "yt_video_id": "yt_lose_3",
            "vault_clip_ids": ["KFK_W1_BAD_03"],
            "vault_theme_tags": ["kfk_generic_bg"],
            "vault_wave_id": "wave_1",
        },
        # 4. Composite winner via manifest lookup fallback (3 matured episodes, moderate views=26 / 20=1.3x, strong /go/ & engagement) -> PROMOTED_CHAMPION
        {
            "div": "TOM",
            "date": "2026-12-06",
            "yt_video_id": "yt_comp_1",
            "vault_clip_ids": ["TOM_W1_CALM_01"],
        },
        {
            "div": "TOM",
            "date": "2026-12-05",
            "yt_video_id": "yt_comp_2",
            "vault_clip_ids": ["TOM_W1_CALM_01"],
        },
        {
            "div": "TOM",
            "date": "2026-12-04",
            "yt_video_id": "yt_comp_3",
            "vault_clip_ids": ["TOM_W1_CALM_01"],
        },
        # 5. TICKET-PROMO-01 guard: single-episode fluke (n=1 matured, 3.0x views, go=0) MUST stay OBSERVING (weight=1.0), NOT 2.0x!
        {
            "div": "KFK",
            "date": "2026-12-06",
            "yt_video_id": "yt_fluke_1",
            "vault_clip_ids": ["KFK_W1_LAMP_01"],
            "vault_theme_tags": ["kfk_bedtime_930_cozy_lamp"],
            "vault_wave_id": "wave_1",
        },
    ]

    all_items = [
        {
            "div_code": "HERO", "platform": "youtube", "post_id": "yt_win_1",
            "published_at": "2026-12-06T00:00:00Z", "age_hours": 96.0,
            "views": 60, "likes": 4, "comments": 2, "saves": 0, "shares": 0,
            "go_clicks": 2, "channel_median_14d": 20.0,
        },
        {
            "div_code": "HERO", "platform": "instagram", "post_id": "ig_win_1",
            "published_at": "2026-12-06T00:00:00Z", "age_hours": 96.0,
            "views": 10, "likes": 1, "comments": 0, "saves": 1, "shares": 1,
            "go_clicks": 1, "channel_median_14d": 15.0,
        },
        {
            "div_code": "HERO", "platform": "youtube", "post_id": "yt_win_2",
            "published_at": "2026-12-05T00:00:00Z", "age_hours": 120.0,
            "views": 70, "likes": 5, "comments": 2, "saves": 0, "shares": 0,
            "go_clicks": 2, "channel_median_14d": 20.0,
        },
        {
            "div_code": "HERO", "platform": "youtube", "post_id": "yt_win_3",
            "published_at": "2026-12-04T00:00:00Z", "age_hours": 144.0,
            "views": 70, "likes": 5, "comments": 1, "saves": 0, "shares": 0,
            "go_clicks": 1, "channel_median_14d": 20.0,
        },
        {
            "div_code": "KFG", "platform": "youtube", "post_id": "yt_new_1",
            "published_at": "2026-12-09T12:00:00Z", "age_hours": 12.0,
            "views": 200, "likes": 15, "comments": 4, "saves": 0, "shares": 0,
            "go_clicks": 5, "channel_median_14d": 20.0,
        },
        {
            "div_code": "KFK", "platform": "youtube", "post_id": "yt_lose_1",
            "published_at": "2026-12-07T00:00:00Z", "age_hours": 72.0,
            "views": 4, "likes": 0, "comments": 0, "saves": 0, "shares": 0,
            "go_clicks": 0, "channel_median_14d": 20.0,
        },
        {
            "div_code": "KFK", "platform": "youtube", "post_id": "yt_lose_2",
            "published_at": "2026-12-06T00:00:00Z", "age_hours": 96.0,
            "views": 6, "likes": 0, "comments": 0, "saves": 0, "shares": 0,
            "go_clicks": 0, "channel_median_14d": 20.0,
        },
        {
            "div_code": "KFK", "platform": "youtube", "post_id": "yt_lose_3",
            "published_at": "2026-12-05T00:00:00Z", "age_hours": 120.0,
            "views": 5, "likes": 0, "comments": 0, "saves": 0, "shares": 0,
            "go_clicks": 0, "channel_median_14d": 20.0,
        },
        {
            "div_code": "TOM", "platform": "youtube", "post_id": "yt_comp_1",
            "published_at": "2026-12-06T00:00:00Z", "age_hours": 96.0,
            "views": 26, "likes": 4, "comments": 2, "saves": 0, "shares": 0,
            "go_clicks": 3, "channel_median_14d": 20.0,
        },
        {
            "div_code": "TOM", "platform": "youtube", "post_id": "yt_comp_2",
            "published_at": "2026-12-05T00:00:00Z", "age_hours": 120.0,
            "views": 26, "likes": 4, "comments": 2, "saves": 0, "shares": 0,
            "go_clicks": 2, "channel_median_14d": 20.0,
        },
        {
            "div_code": "TOM", "platform": "youtube", "post_id": "yt_comp_3",
            "published_at": "2026-12-04T00:00:00Z", "age_hours": 144.0,
            "views": 26, "likes": 4, "comments": 2, "saves": 0, "shares": 0,
            "go_clicks": 2, "channel_median_14d": 20.0,
        },
        {
            "div_code": "KFK", "platform": "youtube", "post_id": "yt_fluke_1",
            "published_at": "2026-12-06T00:00:00Z", "age_hours": 96.0,
            "views": 60, "likes": 2, "comments": 0, "saves": 0, "shares": 0,
            "go_clicks": 0, "channel_median_14d": 20.0,
        },
    ]

    lookup = {"TOM_W1_CALM_01": ("tom_calm_retirement_broll", "wave_1")}
    out = mc.compute_flow_vault_theme_scores(
        uploads, all_items, now_utc=now_utc, updated_at_kst=updated_kst, clip_theme_lookup=lookup
    )
    assert out["updated_at_kst"] == updated_kst
    themes = out["themes"]

    # Verify required schema keys & verdicts
    for key in ("hero_mother_spring", "kfg_barefoot_wall", "kfk_generic_bg", "tom_calm_retirement_broll", "kfk_bedtime_930_cozy_lamp"):
        row = themes[key]
        for req_field in ("division", "episodes", "avg_views", "median_ratio", "go_clicks", "composite_score", "verdict", "weight"):
            assert req_field in row, f"Missing {req_field} in theme {key}"

    assert themes["hero_mother_spring"]["division"] == "HERO"
    assert themes["hero_mother_spring"]["episodes"] == 3
    assert themes["hero_mother_spring"]["avg_views"] == 70.0
    assert themes["hero_mother_spring"]["go_clicks"] == 6
    assert themes["hero_mother_spring"]["verdict"] == "PROMOTED_CHAMPION"
    assert themes["hero_mother_spring"]["weight"] == 2.0

    assert themes["kfg_barefoot_wall"]["verdict"] == "OBSERVING"
    assert themes["kfg_barefoot_wall"]["weight"] == 1.0

    assert themes["kfk_generic_bg"]["episodes"] == 3
    assert themes["kfk_generic_bg"]["verdict"] == "DEMOTED_035X"
    assert themes["kfk_generic_bg"]["weight"] == 0.35

    assert themes["tom_calm_retirement_broll"]["division"] == "TOM"
    assert themes["tom_calm_retirement_broll"]["verdict"] == "PROMOTED_CHAMPION"
    assert themes["tom_calm_retirement_broll"]["weight"] == 2.0
    assert "wave_1" in themes["tom_calm_retirement_broll"]["wave_ids"]

    assert themes["kfk_bedtime_930_cozy_lamp"]["episodes"] == 1
    assert themes["kfk_bedtime_930_cozy_lamp"]["verdict"] == "OBSERVING"
    assert themes["kfk_bedtime_930_cozy_lamp"]["weight"] == 1.0


def test_multichannel_tracker_writes_dual_flow_vault_theme_scores_and_workflow_adds_it(tmp_path: Path) -> None:
    hq = tmp_path / "hq"
    div1 = tmp_path / "hq" / "1사업부"
    (hq / "data").mkdir(parents=True, exist_ok=True)
    (div1 / "data").mkdir(parents=True, exist_ok=True)

    rep = mc.run_multichannel_metrics_tracker(
        hq_root=hq,
        div1_root=div1,
        offline=True,
        dry_run=False,
        now=dt.datetime(2026, 12, 3, 19, 0, 0, tzinfo=mc.KST),
    )
    assert "flow_vault_theme_scores_summary" in rep
    hq_scores = hq / "data" / "flow_vault_theme_scores.json"
    div1_scores = div1 / "data" / "flow_vault_theme_scores.json"
    assert hq_scores.exists() and div1_scores.exists()
    parsed = json.loads(hq_scores.read_text(encoding="utf-8"))
    assert parsed["schema_version"] == "flow-vault-theme-scores-v1"
    assert isinstance(parsed["themes"], dict)

    wf = (DIV1_ROOT / ".github" / "workflows" / "daily-promo-viral-metrics.yml").read_text(encoding="utf-8")
    assert "data/flow_vault_theme_scores.json" in wf
