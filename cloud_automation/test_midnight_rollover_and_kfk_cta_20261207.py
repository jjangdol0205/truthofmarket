import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\드림컴퍼니\1사업부\cloud_automation")
import cloud_promo_runner as runner  # noqa: E402
from promo_hard_gate import check_promo_hard_gate  # noqa: E402
from short_drama_cinema_composer import load_drama_bible  # noqa: E402


def test_midnight_rollover_slot_b_attributes_previous_day_and_preserves_slot_a():
    """Delayed SLOT_B executing 00:00~06:59 KST MUST attribute to (now - 1 day)
    so today's SLOT_A (08:12 KST) is NEVER skipped by yt_daily_1per_div_already_done."""
    delayed_0530 = dt.datetime(2026, 12, 7, 5, 30, tzinfo=runner.KST)
    log_dt, log_str = runner.resolve_logical_slot_date(delayed_0530, "SLOT_B")
    assert log_str == "2026-12-06"
    assert log_dt.date() == dt.date(2026, 12, 6)

    # Boundary checks: 00:00 & 06:59 roll back; 07:00 & 20:18 stay on current date
    assert runner.resolve_logical_slot_date(dt.datetime(2026, 12, 7, 0, 0, tzinfo=runner.KST), "SLOT_B")[1] == "2026-12-06"
    assert runner.resolve_logical_slot_date(dt.datetime(2026, 12, 7, 6, 59, tzinfo=runner.KST), "SLOT_B")[1] == "2026-12-06"
    assert runner.resolve_logical_slot_date(dt.datetime(2026, 12, 7, 7, 0, tzinfo=runner.KST), "SLOT_B")[1] == "2026-12-07"
    assert runner.resolve_logical_slot_date(dt.datetime(2026, 12, 7, 20, 18, tzinfo=runner.KST), "SLOT_B")[1] == "2026-12-07"

    # SLOT_A NEVER rolls back to yesterday even during 00:00~06:59 KST
    assert runner.resolve_logical_slot_date(delayed_0530, "SLOT_A")[1] == "2026-12-07"
    assert runner.resolve_logical_slot_date(dt.datetime(2026, 12, 7, 8, 12, tzinfo=runner.KST), "SLOT_A")[1] == "2026-12-07"

    # End-to-end idempotency: delayed SLOT_B saved under 2026-12-06 leaves 2026-12-07 SLOT_A & SLOT_B clean!
    hist = {
        "uploads": [
            {
                "date": log_str,
                "slot": "SLOT_B",
                "div": "KFG",
                "yt_video_id": "FAKE_YT_PREV_NIGHT",
                "ig_media_id": "FAKE_IG_PREV_NIGHT",
            }
        ]
    }
    morning_0812 = dt.datetime(2026, 12, 7, 8, 12, tzinfo=runner.KST)
    _, morning_date = runner.resolve_logical_slot_date(morning_0812, "SLOT_A")
    assert morning_date == "2026-12-07"
    yt_already_a, ig_already_a = runner.compute_slot_idempotency(
        hist, morning_date, "SLOT_A", "KFG", has_proj2=False, active_pilot_divs=set()
    )
    assert yt_already_a is False
    assert ig_already_a is False

    evening_2018 = dt.datetime(2026, 12, 7, 20, 18, tzinfo=runner.KST)
    _, evening_date = runner.resolve_logical_slot_date(evening_2018, "SLOT_B")
    assert evening_date == "2026-12-07"
    yt_already_b, ig_already_b = runner.compute_slot_idempotency(
        hist, evening_date, "SLOT_B", "KFG", has_proj2=True, active_pilot_divs=set()
    )
    assert yt_already_b is False
    assert ig_already_b is False


def test_kfk_and_all_5div_drama_bible_soft_cta_and_scripts_pass_hard_gate():
    bible = load_drama_bible()
    assert bible and "divisions" in bible
    for div, cfg in bible["divisions"].items():
        cta = str(cfg.get("soft_cta_line") or "")
        assert cta, f"{div} missing soft_cta_line"
        ok_cta, cta_errs = check_promo_hard_gate(div, cta, surface="youtube_title")
        assert ok_cta, f"{div} soft_cta_line blocked by hard gate: {cta_errs} ({cta})"
        for story in cfg.get("stories") or []:
            full_spoken = " ".join(str(a.get("spoken") or "") for a in story.get("acts") or [])
            ok_sc, sc_errs = check_promo_hard_gate(div, full_spoken, surface="youtube_desc")
            assert ok_sc, f"{div}/{story.get('story_id')} blocked by hard gate: {sc_errs}"

    kfk_cta = bible["divisions"]["KFK"]["soft_cta_line"]
    for forbidden in ("진단", "처방", "치료"):
        assert forbidden not in kfk_cta


def test_daily_auto_promo_workflow_supports_optional_divs_dispatch_input():
    wf_path = Path(r"D:\드림컴퍼니\1사업부\.github\workflows\daily-auto-promo.yml")
    txt = wf_path.read_text(encoding="utf-8")
    assert "divs:" in txt
    assert 'INPUT_DIVS="${{ github.event.inputs.divs }}"' in txt
    assert 'TARGET_DIVS="$INPUT_DIVS"' in txt
