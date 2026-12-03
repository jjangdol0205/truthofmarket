#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Comprehensive Unit & Integration Tests for the Daily Viral Learning + Multichannel Metrics
+ 70:30 Champion/Challenger Compounding Loop (STEP 1~4).
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "data").exists()) else DIV1_ROOT

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_promo_crawler as crawler  # noqa: E402
import multichannel_metrics_tracker as tracker_mc  # noqa: E402
import promo_champion_challenger as cc  # noqa: E402


def test_outlier_detection_and_anti_plagiarism_guard():
    now_utc = dt.datetime(2026, 12, 3, 2, 30, 0, tzinfo=dt.timezone.utc)
    entries = [
        {"video_id": "v1", "title": "Normal Update 1", "views": 1000, "published_at": "2026-11-28T00:00:00Z", "duration_sec": 40, "channel_handle": "@TestCh", "channel_name": "Test"},
        {"video_id": "v2", "title": "Normal Update 2", "views": 1200, "published_at": "2026-11-29T00:00:00Z", "duration_sec": 45, "channel_handle": "@TestCh", "channel_name": "Test"},
        {"video_id": "v3", "title": "Normal Update 3", "views": 1100, "published_at": "2026-11-30T00:00:00Z", "duration_sec": 35, "channel_handle": "@TestCh", "channel_name": "Test"},
        {"video_id": "v_out", "title": "STOP Making These 5 Retirement Mistakes Before Age 60", "views": 4400, "published_at": "2026-12-01T12:00:00Z", "duration_sec": 42, "description": "Which mistake hit you?", "channel_handle": "@TestCh", "channel_name": "Test"},
    ]
    med, outliers = crawler.detect_channel_outliers(entries, now_utc=now_utc, min_multiplier=2.0, min_views=500)
    assert med == 1150.0
    assert len(outliers) == 1
    assert outliers[0]["video_id"] == "v_out"
    assert outliers[0]["outlier_ratio"] >= 3.5
    assert outliers[0]["within_7d"] is True
    assert outliers[0]["structure"]["desc_question_style"] == "explicit_question_prompt"

    # Anti-plagiarism detector blocks >=5 consecutive word copy
    assert crawler._has_verbatim_plagiarism(
        "STOP Making These 5 Retirement Mistakes Before Age 60",
        ["STOP Making These 5 Retirement Mistakes Before Age 60"],
    ) is True
    assert crawler._has_verbatim_plagiarism(
        "Age 58+ With $1M? How One -25% Year Hits Unbuffered 401(k)s",
        ["STOP Making These 5 Retirement Mistakes Before Age 60"],
    ) is False


def test_daily_crawler_offline_produces_zero_forbidden_zero_plagiarism_playbook(tmp_path: Path):
    pb = crawler.run_daily_promo_crawler(
        hq_root=tmp_path,
        div1_root=tmp_path,
        offline=True,
        now=dt.datetime(2026, 12, 3, 6, 30, 0, tzinfo=crawler.KST),
        write_outputs=True,
    )
    assert pb["total_forbidden_hits"] == 0
    assert pb["total_plagiarism_hits"] == 0
    assert (tmp_path / "docs" / "promo_viral_playbook.md").exists()
    assert (tmp_path / "data" / "promo_viral_playbook.json").exists()
    assert len(pb["divisions"]) == 5
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        ch = pb["divisions"][div]["today_challenger"]
        assert ch["sanctuary_ok"] is True
        assert ch["experiment_tag"].startswith(f"chl_{div.lower()}_")
    assert "성장클리닉 10~25만 원" in pb["divisions"]["KFK"]["today_challenger"]["kfk_priority_niche"]


def test_multichannel_48h_promote_and_3strike_demote_rules():
    now_utc = dt.datetime(2026, 12, 3, 2, 30, 0, tzinfo=dt.timezone.utc)
    assert tracker_mc.compute_age_hours_and_bucket("2026-12-02T20:00:00Z", now_utc)[1] == "24h"
    assert tracker_mc.compute_age_hours_and_bucket("2026-12-01T14:00:00Z", now_utc)[1] == "48h"
    assert tracker_mc.compute_age_hours_and_bucket("2026-11-29T00:00:00Z", now_utc)[1] == "7d"

    items = [
        # Challenger >= 48h with views >= 1.5x median (50 >= 1.5*20=30) -> PROMOTED_CHAMPION
        {
            "div_code": "KFG",
            "platform": "youtube",
            "post_id": "win_chl_1",
            "format_tag": "yt-list",
            "slot_role": "challenger",
            "experiment_tag": "chl_kfg_list_20261201",
            "published_at": "2026-11-30T10:00:00Z",
            "age_hours": 64.5,
            "views": 50,
            "saves": 0,
            "shares": 0,
            "go_clicks": 2,
            "channel_median_14d": 20.0,
            "status_verdict": "OBSERVING",
        },
        # Immature Challenger (< 48h) even with high views -> stays OBSERVING
        {
            "div_code": "TOM",
            "platform": "youtube",
            "post_id": "new_chl_1",
            "format_tag": "yt-fg",
            "slot_role": "challenger",
            "experiment_tag": "chl_tom_fg_20261203",
            "published_at": "2026-12-02T14:00:00Z",
            "age_hours": 12.5,
            "views": 100,
            "saves": 0,
            "shares": 0,
            "go_clicks": 5,
            "channel_median_14d": 15.0,
            "status_verdict": "OBSERVING",
        },
        # 3 consecutive matured YT posts < 0.5x median (all < 10 when med=20) -> DEMOTED_035X
        {
            "div_code": "GBA",
            "platform": "youtube",
            "post_id": "lose_1",
            "format_tag": "yt-short",
            "slot_role": "champion",
            "experiment_tag": "old_short",
            "published_at": "2026-11-30T10:00:00Z",
            "age_hours": 64.0,
            "views": 4,
            "saves": 0,
            "shares": 0,
            "go_clicks": 0,
            "channel_median_14d": 20.0,
            "status_verdict": "OBSERVING",
        },
        {
            "div_code": "GBA",
            "platform": "youtube",
            "post_id": "lose_2",
            "format_tag": "yt-short",
            "slot_role": "champion",
            "experiment_tag": "old_short",
            "published_at": "2026-11-29T10:00:00Z",
            "age_hours": 88.0,
            "views": 6,
            "saves": 0,
            "shares": 0,
            "go_clicks": 0,
            "channel_median_14d": 20.0,
            "status_verdict": "OBSERVING",
        },
        {
            "div_code": "GBA",
            "platform": "youtube",
            "post_id": "lose_3",
            "format_tag": "yt-short",
            "slot_role": "champion",
            "experiment_tag": "old_short",
            "published_at": "2026-11-28T10:00:00Z",
            "age_hours": 112.0,
            "views": 3,
            "saves": 0,
            "shares": 0,
            "go_clicks": 0,
            "channel_median_14d": 20.0,
            "status_verdict": "OBSERVING",
        },
    ]

    promoted, demoted, hqueue = tracker_mc.apply_48h_promotion_and_demotion_rules(items)
    by_id = {it["post_id"]: it for it in items}
    assert by_id["win_chl_1"]["status_verdict"] == "PROMOTED_CHAMPION"
    assert by_id["new_chl_1"]["status_verdict"] == "OBSERVING"
    assert by_id["lose_1"]["status_verdict"] == "DEMOTED_035X"
    assert len(promoted) == 1
    assert len(hqueue) == 1 and "TOM" in hqueue[0]["target_divs"]
    assert len(demoted) == 1 and demoted[0]["weight_multiplier"] == 0.35


def test_champion_challenger_70_30_allocation_and_demotion_skip(tmp_path: Path):
    # Generate clean playbook in tmp_path
    pb = crawler.run_daily_promo_crawler(hq_root=tmp_path, div1_root=tmp_path, offline=True, write_outputs=True)

    # Verify deterministic 70:30 distribution across 100 date/slot seeds
    roles = [
        cc.allocate_70_30_slot("KFK", f"2026-12-{1 + (i % 28):02d}", slot_id=f"S{i}", surface="shorts", hq_root=tmp_path, offline=True)["slot_role"]
        for i in range(100)
    ]
    challenger_count = roles.count("challenger")
    assert 15 <= challenger_count <= 45, f"Expected ~30% challengers, got {challenger_count}%"

    # Force challenger returns today's KFK playbook formula
    chl = cc.allocate_70_30_slot("KFK", "2026-12-03", force_role="challenger", hq_root=tmp_path, offline=True)
    assert chl["slot_role"] == "challenger"
    assert chl["sanctuary_ok"] is True
    assert "성장클리닉" in chl["challenger_title"]
    assert chl["experiment_tag"].startswith("chl_kfk_")

    # If KFK's challenger experiment_tag is marked DEMOTED_035X, allocator safely falls back to Champion
    pb_path = tmp_path / "data" / "promo_viral_playbook.json"
    pb_loaded = json.loads(pb_path.read_text(encoding="utf-8"))
    pb_loaded["demoted_tags"] = [{"div_code": "KFK", "format_tag": chl["format_tag"], "experiment_tag": chl["experiment_tag"]}]
    pb_path.write_text(json.dumps(pb_loaded, ensure_ascii=False, indent=2), encoding="utf-8")

    fallback = cc.allocate_70_30_slot("KFK", "2026-12-03", force_role="challenger", hq_root=tmp_path, offline=True)
    assert fallback["slot_role"] == "champion"


def test_pipeline_70_30_wiring_and_kfk_1211_hold_preserved():
    import written_promo_engine as wpe

    matrix_db = json.loads((DIV1_ROOT / "data" / "message_matrix_5div.json").read_text(encoding="utf-8"))
    art = wpe.build_seo_article_html("TOM", matrix_db, date_str="2026-12-03", week_seed=0)
    assert art["ok"] is True
    assert art["champion_challenger"]["quota_policy"] == "70:30"
    assert art["champion_challenger"]["slot_role"] in ("champion", "challenger")

    # Verify KFK 2026-12-11 pilot hold untouched
    kfk_cfg = HQ_ROOT / "shorts_automation_hq" / "pilot" / "hyperframes" / "cream_list" / "config_kfk_7habits_v4.json"
    if kfk_cfg.exists():
        assert json.loads(kfk_cfg.read_text(encoding="utf-8")).get("publish_hold_until") == "2026-12-11"
