#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for 125-asset publish queue, A/B winner adjudication, and 12/19+ evergreen reorder."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_winner_queue_reorder as qmod  # noqa: E402


def test_master_125_queue_counts_and_meta_controls():
    m = qmod.build_master_125_queue_manifest(write_outputs=False, enrich_source_manifests=False)
    assert m["ab_winner_scoring_policy"]["aggregation_date_kst"] == "2026-12-18"
    assert m["ab_winner_scoring_policy"]["aggregation_time_kst"] == "14:00"
    assert m["ab_reorder_applied"]["scheduled_adjudication_date_kst"] == "2026-12-18"
    assert all(it["adjudication_48h_date_kst"] == "2026-12-18" for it in m["queues"]["ab_15_hooks"]["items"])
    assert m["counts"]["ab_hook_videos"] == 15
    assert m["counts"]["evergreen_videos"] == 60
    assert m["counts"]["pinterest_pins"] == 50
    assert m["counts"]["core_125_total"] == 125
    assert m["counts"]["saturday_carousel_pngs_2wks"] == 50
    assert m["guardrails"]["live_web_5domains_bytes_changed"] == 0
    assert m["guardrails"]["new_flow_credits_spent"] == 0

    # Phase A dates: strictly 12/14 ~ 12/16, identical per-account time across A/B/C, IG auto-comment OFF
    ab_items = m["queues"]["ab_15_hooks"]["items"]
    assert {it["scheduled_date_kst"] for it in ab_items} == {"2026-12-14", "2026-12-15", "2026-12-16"}
    for div in qmod.DIV_ORDER:
        d_items = [it for it in ab_items if it["division"] == div]
        assert len(d_items) == 3
        assert len({it["scheduled_time_kst"] for it in d_items}) == 1
        assert all(it["controls"]["ig_auto_first_comment"] is False for it in d_items)
        assert len({it["controls"]["yt_shorts_pinned_comment_template"] for it in d_items}) == 1

    # Cross-account gap >= 45 min & Saturday carousel offset == +8h 10m (490 min)
    times_min = sorted(int(t[:2]) * 60 + int(t[3:]) for t in qmod.MORNING_REEL_SLOTS_KST.values())
    for a, b in zip(times_min, times_min[1:]):
        assert (b - a) >= 45
    for div in qmod.DIV_ORDER:
        m_t = qmod.MORNING_REEL_SLOTS_KST[div]
        s_t = qmod.SATURDAY_CAROUSEL_SLOTS_KST[div]
        diff = (int(s_t[:2]) * 60 + int(s_t[3:])) - (int(m_t[:2]) * 60 + int(m_t[3:]))
        assert diff == 490  # exactly +8h 10m

    # Pinterest drip: strictly <= 2 pins/day/account, bulk publish forbidden
    pin_q = m["queues"]["pinterest_50_drip"]
    assert pin_q["bulk_publish_forbidden"] is True
    assert pin_q["max_pins_per_day_per_account"] == 2
    per_day_div = Counter((it["division"], it["scheduled_date_kst"]) for it in pin_q["items"])
    assert max(per_day_div.values()) == 2
    assert all(it["min_font_px"] >= 26 for it in pin_q["items"])


def test_ab_winner_forbids_views_only_and_prioritizes_3s_retention():
    # Variant A has huge raw views (5000) but poor 3s retention & watch time;
    # Variant C has fewer views (300) but highest 3s retention & watch time -> C MUST win!
    metrics = [
        {
            "variant": "A", "hook_type": "question", "views": 5000, "duration_sec": 20.0,
            "raw_3s_retention_pct": 42.0, "raw_3s_skip_available": True,
            "average_view_percentage": 38.0, "go_clicks_d1": 2, "comments_count": 1,
        },
        {
            "variant": "B", "hook_type": "number_contrast", "views": 600, "duration_sec": 20.0,
            "raw_3s_retention_pct": 61.0, "raw_3s_skip_available": True,
            "average_view_percentage": 55.0, "go_clicks_d1": 4, "comments_count": 2,
        },
        {
            "variant": "C", "hook_type": "loss_aversion", "views": 300, "duration_sec": 20.0,
            "raw_3s_retention_pct": 74.0, "raw_3s_skip_available": True,
            "average_view_percentage": 68.0, "go_clicks_d1": 5, "comments_count": 3,
        },
    ]
    res = qmod.evaluate_ab_winner("TOM", metrics)
    assert res["regime"] == "NORMAL_SAMPLE_GE_100_VIEWS"
    assert res["views_weight"] == 0.0
    assert res["views_only_forbidden"] is True
    assert res["winner_variant"] == "C"
    assert res["winner_hook_type"] == "loss_aversion"


def test_ab_winner_low_sample_under_100_and_api_transparency_fallback():
    # < 100 views/account & raw 3s skip NOT provided by API -> MUST NOT fabricate 3s skip!
    metrics = [
        {
            "variant": "A", "hook_type": "question", "views": 95, "duration_sec": 14.0,
            "avg_watch_time_sec": 6.0, "go_clicks_d1": 0, "comments_count": 0,
        },
        {
            "variant": "B", "hook_type": "number_contrast", "views": 42, "duration_sec": 14.0,
            "avg_watch_time_sec": 11.4, "go_clicks_d1": 3, "comments_count": 2,
        },
        {
            "variant": "C", "hook_type": "myth_buster", "views": 88, "duration_sec": 14.0,
            "avg_watch_time_sec": 8.5, "go_clicks_d1": 1, "comments_count": 1,
        },
    ]
    res = qmod.evaluate_ab_winner("KFG", metrics)
    assert res["regime"] == "LOW_SAMPLE_UNDER_100_VIEWS"
    assert res["views_weight"] == 0.0
    assert res["any_raw_3s_skip_available"] is False
    assert res["winner_variant"] == "B"
    assert res["winner_hook_type"] == "number_contrast"
    for r in res["ranked_variants"]:
        assert r["raw_3s_skip_available"] is False
        assert r["metric_source"]["retention_3s"].startswith("fallback_deterministic_watch_ratio<-")


def test_evergreen_deterministic_reorder_from_2026_12_19_preserves_early_slots_and_placeholders():
    m = qmod.build_master_125_queue_manifest(write_outputs=False)
    winners = {
        "TOM": "loss_aversion",
        "KFG": "myth_buster",
        "GBA": "number_contrast",
        "HERO": "comfort_promise",
        "KFK": "number_contrast",
    }
    reordered = qmod.reorder_evergreen_queue_from_winners(m, winners, reorder_start_date="2026-12-19")
    assert reordered["ab_reorder_applied"]["applied"] is True
    evg_items = reordered["queues"]["evergreen_60_videos"]["items"]

    for div, win_ht in winners.items():
        div_items = [it for it in evg_items if it["division"] == div]
        # 12/17 and 12/18 MUST stay locked to ep01 & ep02 untouched!
        early = [it for it in div_items if it["scheduled_date_kst"] < "2026-12-19"]
        assert [it["ep"] for it in early] == [1, 2]
        assert all(it["reordered_by_ab_winner"] is False for it in early)

        # 12/19+ MUST place ALL matching winner hook_type episodes strictly at the front!
        late = [it for it in div_items if it["scheduled_date_kst"] >= "2026-12-19"]
        assert len(late) == 10
        flags = [it["hook_type"] == win_ht for it in late]
        assert any(flags), f"{div} must have >=1 promoted episode for {win_ht}"
        # All True flags must form a contiguous prefix (no True after False)
        seen_false = False
        for fl in flags:
            if not fl:
                seen_false = True
            else:
                assert not seen_false, f"{div} promoted order broken: {flags}"

        # Dynamic market placeholders preserved on TOM & GBA
        if div in ("TOM", "GBA"):
            for it in div_items:
                assert it["dynamic_market_injection"]["source_file"] == "smh_fg_latest.json"
                assert set(qmod.REQUIRED_MARKET_PLACEHOLDERS).issubset(
                    set(it["dynamic_market_injection"]["required_placeholders"])
                )
