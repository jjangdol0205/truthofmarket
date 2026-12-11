#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Regression Tests for 2026-12-11 Supreme Kaizen Council Promo Tickets:
  - TICKET-PROMO-01: Proportional `/go/` click attribution, YT slug mapping, and `len(matured) >= 3` guard
  - TICKET-PROMO-02: Permanent `@DoctorMike` / `@ytnnews24` removal + deny filter + `yt-fg` retirement
  - TICKET-PROMO-03: `ab_evolution_engine.py` `active_evolve` non-regression, bidirectional mirror, Sunday hill_climb cron
  - Standing Directive #75: Option C B-Track 80% / A-Track 20% schedule across all 5 divisions
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
HQ_ROOT = REPO_ROOT.parent if (REPO_ROOT.name == "1사업부" and (REPO_ROOT.parent / "data").exists()) else REPO_ROOT
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import ab_evolution_engine as ab  # noqa: E402
import cloud_promo_runner as cpr  # noqa: E402
import daily_promo_crawler as dpc  # noqa: E402
import multichannel_metrics_tracker as mc  # noqa: E402


def test_ticket_promo_01_proportional_go_clicks_conserves_exact_sum() -> None:
    rows = [
        {"post_id": "v1", "views": 500, "published_at": "2026-12-10T01:00:00Z", "go_clicks": 0},
        {"post_id": "v2", "views": 300, "published_at": "2026-12-09T01:00:00Z", "go_clicks": 0},
        {"post_id": "v3", "views": 200, "published_at": "2026-12-08T01:00:00Z", "go_clicks": 0},
    ]
    mc._distribute_go_clicks_proportionally(rows, 10)
    assert [r["go_clicks"] for r in rows] == [5, 3, 2]
    assert sum(r["go_clicks"] for r in rows) == 10

    # Largest-remainder tie breaking preserves exact integer sum
    tie_rows = [
        {"post_id": "a", "views": 100, "published_at": "2026-12-08T01:00:00Z", "go_clicks": 0},
        {"post_id": "b", "views": 100, "published_at": "2026-12-10T01:00:00Z", "go_clicks": 0},
        {"post_id": "c", "views": 100, "published_at": "2026-12-09T01:00:00Z", "go_clicks": 0},
    ]
    mc._distribute_go_clicks_proportionally(tie_rows, 5)
    assert sum(r["go_clicks"] for r in tie_rows) == 5
    assert tie_rows[1]["go_clicks"] == 2
    assert tie_rows[2]["go_clicks"] == 2
    assert tie_rows[0]["go_clicks"] == 1

    # Zero-views fallback still splits evenly without losing clicks
    zero_rows = [
        {"post_id": "z1", "views": 0, "published_at": "2026-12-10T01:00:00Z", "go_clicks": 0},
        {"post_id": "z2", "views": 0, "published_at": "2026-12-09T01:00:00Z", "go_clicks": 0},
        {"post_id": "z3", "views": 0, "published_at": "2026-12-08T01:00:00Z", "go_clicks": 0},
    ]
    mc._distribute_go_clicks_proportionally(zero_rows, 4)
    assert sum(r["go_clicks"] for r in zero_rows) == 4
    assert [r["go_clicks"] for r in zero_rows] == [2, 1, 1]

    # Zero clicks or empty rows -> no-op
    mc._distribute_go_clicks_proportionally([], 5)
    mc._distribute_go_clicks_proportionally(zero_rows, 0)
    assert sum(r["go_clicks"] for r in zero_rows) == 4


def test_ticket_promo_01_classify_yt_slugs_and_slot_b_flow_broll() -> None:
    assert mc.classify_yt_format_and_go_slug("Watch full sample at https://kidsfit.co.kr/go/yt-sample", 35) == (
        "yt-sample",
        "/go/yt-sample",
    )
    assert mc.classify_yt_format_and_go_slug("라디오 사연 https://paradise-hero.com/go/yt-radio", 900) == (
        "yt-radio",
        "/go/yt-radio",
    )
    assert mc.classify_yt_format_and_go_slug("안부 카드 https://paradise-hero.com/go/yt-card", 40) == (
        "yt-card",
        "/go/yt-card",
    )
    assert mc.classify_yt_format_and_go_slug("No go link in description", 35, {"ab_track": "slot_b_flow_broll"}) == (
        "yt-b",
        "/go/yt-b",
    )
    assert mc.classify_yt_format_and_go_slug("https://truthofmarket.com/go/yt-b", 35) == ("yt-b", "/go/yt-b")
    assert mc.classify_yt_format_and_go_slug("https://truthofmarket.com/go/yt-list", 35) == ("yt-list", "/go/yt-list")


def test_ticket_promo_01_matured_ge_3_guard_blocks_n1_and_n2_flukes() -> None:
    now_utc = dt.datetime(2026, 12, 11, 0, 0, 0, tzinfo=dt.timezone.utc)
    uploads = [
        # n=1 matured fluke (3.5x views, go=0) -> MUST NOT promote
        {"div": "KFK", "date": "2026-12-06", "yt_video_id": "fluke_1", "vault_theme_tags": ["kfk_bedtime_930_cozy_lamp"]},
        # n=2 matured strong -> STILL MUST NOT promote (< 3)
        {"div": "TOM", "date": "2026-12-06", "yt_video_id": "two_1", "vault_theme_tags": ["tom_two_eps"]},
        {"div": "TOM", "date": "2026-12-05", "yt_video_id": "two_2", "vault_theme_tags": ["tom_two_eps"]},
        # n=3 matured strong -> PROMOTES to 2.0x
        {"div": "TOM", "date": "2026-12-06", "yt_video_id": "three_1", "vault_theme_tags": ["tom_three_eps"]},
        {"div": "TOM", "date": "2026-12-05", "yt_video_id": "three_2", "vault_theme_tags": ["tom_three_eps"]},
        {"div": "TOM", "date": "2026-12-04", "yt_video_id": "three_3", "vault_theme_tags": ["tom_three_eps"]},
    ]
    all_items = [
        {"div_code": "KFK", "platform": "youtube", "post_id": "fluke_1", "published_at": "2026-12-06T00:00:00Z", "age_hours": 120.0, "views": 70, "likes": 3, "comments": 0, "saves": 0, "shares": 0, "go_clicks": 0, "channel_median_14d": 20.0},
        {"div_code": "TOM", "platform": "youtube", "post_id": "two_1", "published_at": "2026-12-06T00:00:00Z", "age_hours": 120.0, "views": 60, "likes": 4, "comments": 1, "saves": 0, "shares": 0, "go_clicks": 3, "channel_median_14d": 20.0},
        {"div_code": "TOM", "platform": "youtube", "post_id": "two_2", "published_at": "2026-12-05T00:00:00Z", "age_hours": 144.0, "views": 65, "likes": 4, "comments": 1, "saves": 0, "shares": 0, "go_clicks": 2, "channel_median_14d": 20.0},
        {"div_code": "TOM", "platform": "youtube", "post_id": "three_1", "published_at": "2026-12-06T00:00:00Z", "age_hours": 120.0, "views": 60, "likes": 4, "comments": 1, "saves": 0, "shares": 0, "go_clicks": 2, "channel_median_14d": 20.0},
        {"div_code": "TOM", "platform": "youtube", "post_id": "three_2", "published_at": "2026-12-05T00:00:00Z", "age_hours": 144.0, "views": 62, "likes": 3, "comments": 1, "saves": 0, "shares": 0, "go_clicks": 2, "channel_median_14d": 20.0},
        {"div_code": "TOM", "platform": "youtube", "post_id": "three_3", "published_at": "2026-12-04T00:00:00Z", "age_hours": 168.0, "views": 58, "likes": 3, "comments": 1, "saves": 0, "shares": 0, "go_clicks": 1, "channel_median_14d": 20.0},
    ]
    out = mc.compute_flow_vault_theme_scores(uploads, all_items, now_utc=now_utc, updated_at_kst="2026-12-11 09:00:00 KST")
    themes = out["themes"]
    assert themes["kfk_bedtime_930_cozy_lamp"]["verdict"] == "OBSERVING"
    assert themes["kfk_bedtime_930_cozy_lamp"]["weight"] == 1.0
    assert themes["tom_two_eps"]["verdict"] == "OBSERVING"
    assert themes["tom_two_eps"]["weight"] == 1.0
    assert themes["tom_three_eps"]["verdict"] == "PROMOTED_CHAMPION"
    assert themes["tom_three_eps"]["weight"] == 2.0


def test_ticket_promo_02_noise_handles_removed_and_yt_fg_retired(tmp_path: Path) -> None:
    banned = {"@doctormike", "@ytnnews24"}
    for div, entries in dpc.DEFAULT_BENCHMARK_HANDLES.items():
        for e in entries:
            assert str(e.get("handle") or "").strip().lower() not in banned, f"Found banned handle in DEFAULT_BENCHMARK_HANDLES[{div}]"

    # Deny filter blocks banned handles even if an external registry file still includes them
    fake_reg = tmp_path / "shorts_automation_hq" / "benchmark_targets_5div.json"
    fake_reg.parent.mkdir(parents=True, exist_ok=True)
    fake_reg.write_text(
        json.dumps(
            {
                "divisions": {
                    "KFG": {"benchmarks": [{"handle": "@DoctorMike", "name": "Doctor Mike"}, {"handle": "@Beachgem10", "name": "Dr. Martin"}]},
                    "KFK": {"benchmarks": [{"handle": "@ytnnews24", "name": "YTN"}, {"handle": "@EBSDocumentary", "name": "EBS"}]},
                }
            }
        ),
        encoding="utf-8",
    )
    loaded = dpc._load_benchmark_registry(tmp_path)
    assert all(e["handle"].lower() not in banned for e in loaded["KFG"])
    assert all(e["handle"].lower() not in banned for e in loaded["KFK"])
    assert any(e["handle"] == "@Beachgem10" for e in loaded["KFG"])
    assert any(e["handle"] == "@EBSDocumentary" for e in loaded["KFK"])

    # Real workspace benchmark_targets_5div.json (when present on HQ workspace) must also be clean
    ws_reg = HQ_ROOT / "shorts_automation_hq" / "benchmark_targets_5div.json"
    if ws_reg.exists():
        raw_text = ws_reg.read_text(encoding="utf-8").lower()
        assert "@doctormike" not in raw_text
        assert "@ytnnews24" not in raw_text

    # yt-fg retired in STRUCTURAL_CHALLENGER_TEMPLATES
    for div, templates in dpc.STRUCTURAL_CHALLENGER_TEMPLATES.items():
        for formula_key, tpl in templates.items():
            assert tpl.get("format_tag") != "yt-fg", f"Retired yt-fg still present in STRUCTURAL_CHALLENGER_TEMPLATES[{div}][{formula_key}]"


def test_ticket_promo_03_active_evolve_and_bidirectional_mirror(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    phase, sday = ab.compute_learning_phase(eval_date=dt.date(2026, 12, 11), force_shadow=False)
    assert phase == "active_evolve"
    assert sday == 17

    # Bidirectional mirror works from HQ -> 1사업부 and from 1사업부 -> HQ
    hq = tmp_path / "hq"
    div1 = hq / "1사업부"
    (hq / "data").mkdir(parents=True, exist_ok=True)
    (div1 / "data").mkdir(parents=True, exist_ok=True)

    # Case 1: running from HQ root mirrors to 1사업부/data
    monkeypatch.setattr(ab, "ROOT", hq)
    hq_snap = hq / "data" / "promo_learning_snapshot.json"
    hq_snap.write_text('{"phase":"active_evolve"}\n', encoding="utf-8")
    ab._mirror_data_json_bidirectional(hq_snap, "promo_learning_snapshot.json", '{"phase":"active_evolve"}\n')
    assert (div1 / "data" / "promo_learning_snapshot.json").read_text(encoding="utf-8") == '{"phase":"active_evolve"}\n'

    # Case 2: running from 1사업부 mirrors back to HQ/data
    monkeypatch.setattr(ab, "ROOT", div1)
    div1_snap = div1 / "data" / "promo_learning_snapshot.json"
    div1_snap.write_text('{"phase":"active_evolve","v":2}\n', encoding="utf-8")
    ab._mirror_data_json_bidirectional(div1_snap, "promo_learning_snapshot.json", '{"phase":"active_evolve","v":2}\n')
    assert (hq / "data" / "promo_learning_snapshot.json").read_text(encoding="utf-8") == '{"phase":"active_evolve","v":2}\n'

    # Verify Sunday 23:10 KST GHA hill_climb cron exists when workflow file is present
    wf_cands = [
        REPO_ROOT / ".github" / "workflows" / "daily-auto-promo.yml",
        HQ_ROOT / "1사업부" / ".github" / "workflows" / "daily-auto-promo.yml",
    ]
    for wf in wf_cands:
        if wf.exists():
            txt = wf.read_text(encoding="utf-8")
            assert '10 14 * * 0' in txt
            assert "weekly_hill_climber.py" in txt
            assert "data/topic_hook_weights.json" in txt
            break


def test_directive_75_option_c_btrack_80_20_schedule_all_broll_divisions() -> None:
    for div in ("TOM", "KFG", "GBA", "KFK"):
        btrack_count = 0
        total_slots = 0
        for doy in range(345, 350):  # 5 consecutive days
            # SLOT_B is always B-track (5/5)
            btrack_count += 1
            total_slots += 1
            # SLOT_A promoted 3 out of 5 days (60%)
            if cpr.should_promote_slot_a_to_btrack(div, "SLOT_A", doy):
                btrack_count += 1
            total_slots += 1
        assert btrack_count == 8 and total_slots == 10, f"{div} B-track ratio was {btrack_count}/{total_slots}, expected 8/10 (80%)"
        assert cpr.should_promote_slot_a_to_btrack(div, "SLOT_B", 345) is False
    # HERO runs its dedicated Baek Woon-ho Google Flow stage/Lyria pipeline (not FLOW_BROLL_SLOT_B_DIVS)
    assert cpr.should_promote_slot_a_to_btrack("HERO", "SLOT_A", 345) is False
