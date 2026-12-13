#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive Unit Tests for Standing Directive #77 — Omnichannel Zero-Drop Single Ledger Engine."""
from __future__ import annotations

import copy
import datetime as dt
import sys
from pathlib import Path
from unittest import mock

import pytest

HQ_ROOT = Path(r"D:\드림컴퍼니")
sys.path.insert(0, str(HQ_ROOT / "scripts"))
sys.path.insert(0, str(HQ_ROOT / "cloud_automation"))

import omnichannel_ledger_engine as ole  # noqa: E402
import schtasks_safe_register as ssr  # noqa: E402


def _make_sample_entry(
    *,
    entry_id: str = "2026-12-13_TOM_IG_REELS",
    div: str = "TOM",
    ch: str = "IG 릴스",
    hhmm: str = "09:13",
    state: str = "예정",
    fpath: str = "-",
    caption: str = "3% inflation risk.\n\nEducational only, not financial advice.",
    scheduler_type: str = "gha_workflow",
    scheduler_ref: str = "ig_publish.yml",
    gha_cron: str = "13 0 * * *",
) -> dict:
    return {
        "entry_id": entry_id,
        "날짜": "2026-12-13",
        "사업부": div,
        "채널": ch,
        "콘텐츠 종류": "안 C 릴스",
        "예정 시각(KST)": hhmm,
        "파일 경로": fpath,
        "캡션/제목 경로": "-",
        "상태": state,
        "실제 URL": "",
        "비고": "",
        "caption_preview": caption,
        "scheduler_type": scheduler_type,
        "scheduler_ref": scheduler_ref,
        "gha_cron": gha_cron,
        "deferred": False,
    }


def test_rule1_hard_state_transitions_and_deferral_remark_only() -> None:
    e = _make_sample_entry()
    # Skipping 사전점검완료 -> FAIL
    with pytest.raises(ole.LedgerRuleError):
        ole.transition_entry_state(e, "발행완료")
    # Using '이연' as a state -> FAIL
    with pytest.raises(ole.LedgerRuleError):
        ole.transition_entry_state(e, "이연")
    # Valid strict chain
    ole.transition_entry_state(e, "사전점검완료")
    ole.transition_entry_state(e, "발행완료")
    # 검증완료 without URL -> FAIL
    with pytest.raises(ole.LedgerRuleError):
        ole.transition_entry_state(e, "검증완료")
    ole.transition_entry_state(e, "검증완료", actual_url="https://www.instagram.com/reel/TEST123/")
    assert e["상태"] == "검증완료"

    # Deferral keeps 상태='예정' and writes formatted 비고
    e2 = _make_sample_entry(entry_id="2026-12-13_TOM_IG_CAROUSEL", ch="IG 캐러셀", hhmm="17:20")
    ole.record_deferral(e2, "8시간 룰", "2026-12-13 17:23")
    assert e2["상태"] == "예정"
    assert e2["예정 시각(KST)"] == "17:23"
    assert e2["비고"] == "이연(8시간 룰, 2026-12-13 17:23)"
    ole.validate_entry_schema(e2)


def test_rule2_unmapped_or_untested_active_entry_fails_scheduler_verification(tmp_path: Path) -> None:
    # Unmapped active entry -> FAIL
    bad_unmapped = _make_sample_entry(scheduler_type="unmapped", scheduler_ref="")
    res1 = ole.verify_ledger_scheduler_mappings({"entries": [bad_unmapped]}, gha_workflows_dir=tmp_path, check_windows_live=False)
    assert res1["ok"] is False
    assert any("UNMAPPED_ACTIVE_ENTRY" in f["reason"] for f in res1["failures"])

    # Windows scheduled task without XML/self-test RC=0 -> FAIL
    bad_win = _make_sample_entry(scheduler_type="windows_schtask", scheduler_ref=r"\DC_Fake_Task")
    bad_win["win_task_name"] = r"\DC_Fake_Task"
    bad_win["scheduler_xml_verified"] = False
    bad_win["scheduler_self_test_rc"] = 1
    res2 = ole.verify_ledger_scheduler_mappings({"entries": [bad_win]}, gha_workflows_dir=tmp_path, check_windows_live=False)
    assert res2["ok"] is False
    assert any("WIN_TASK_MISSING_TEST_RECORD" in f["reason"] for f in res2["failures"])

    # Frozen channel is allowed without scheduler mapping (zero false alarm!)
    frozen = _make_sample_entry(ch="X", hhmm="-", state="동결", scheduler_type="frozen", scheduler_ref="FROZEN")
    res3 = ole.verify_ledger_scheduler_mappings({"entries": [frozen]}, gha_workflows_dir=tmp_path, check_windows_live=False)
    assert res3["ok"] is True and res3["frozen_count"] == 1


def test_rule3_per_item_t30_preflight_forbidden_terms_placeholders_and_spacing(tmp_path: Path) -> None:
    good_file = tmp_path / "good.mp4"
    good_file.write_bytes(b"0" * 2048)

    # 1. KFK forbidden term ('진단', '119cm') -> FAIL
    kfk_bad = _make_sample_entry(
        entry_id="kfk_bad", div="KFK", ch="IG 릴스", hhmm="12:33", fpath=str(good_file),
        caption="초4 키 119cm 진단 결과입니다.",
    )
    r_kfk = ole.run_per_item_t30_preflight(kfk_bad, [kfk_bad], env_map={"IG_ACCESS_TOKEN_KFK": "tok"}, check_r2_head=False)
    assert r_kfk["passed"] is False
    assert "BANNED_TERM:진단" in r_kfk["issues"] and "BANNED_TERM:119cm" in r_kfk["issues"]
    assert kfk_bad["상태"] == "예정"

    # 2. HERO legacy '김쌤의 사랑방' & missing 18:00 -> FAIL
    hero_bad = _make_sample_entry(
        entry_id="hero_bad", div="HERO", ch="IG 릴스", hhmm="11:43", fpath=str(good_file),
        caption="김쌤의 사랑방 [하이라이트 사연] 안내",
    )
    r_hero = ole.run_per_item_t30_preflight(hero_bad, [hero_bad], env_map={"IG_ACCESS_TOKEN_HERO": "tok"}, check_r2_head=False)
    assert r_hero["passed"] is False
    assert "HERO_BANNED:김쌤의 사랑방" in r_hero["issues"]
    assert "UNREPLACED_BRACKET_CHAR" in r_hero["issues"]
    assert "HERO_MISSING_LOUNGE_NAME" in r_hero["issues"]

    # 3. IG 8h violation & Pinterest >2/day cap -> FAIL
    tom_r = _make_sample_entry(div="TOM", ch="IG 릴스", hhmm="09:13", fpath=str(good_file))
    r_sp = ole.run_per_item_t30_preflight(
        tom_r, [tom_r], env_map={"IG_ACCESS_TOKEN_TOM": "tok"}, check_r2_head=False, same_account_last_age_hours=3.5
    )
    assert r_sp["passed"] is False and any("8H_VIOLATION" in i for i in r_sp["issues"])

    pin_e = _make_sample_entry(div="TOM", ch="핀터레스트", hhmm="07:17", fpath=str(good_file), caption="Pin drip")
    r_pin = ole.run_per_item_t30_preflight(pin_e, [pin_e], env_map={}, check_r2_head=False, pinterest_daily_count=5)
    assert r_pin["passed"] is False and any("PINTEREST_DAILY_CAP_EXCEEDED" in i for i in r_pin["issues"])

    # 4. Clean pass -> state transitions 예정 -> 사전점검완료!
    tom_ok = _make_sample_entry(div="TOM", ch="IG 릴스", hhmm="09:13", fpath=str(good_file))
    r_ok = ole.run_per_item_t30_preflight(
        tom_ok, [tom_ok], env_map={"IG_ACCESS_TOKEN_TOM": "tok"}, check_r2_head=False,
        same_account_last_age_hours=24.0, cross_account_last_age_min=60.0,
    )
    assert r_ok["passed"] is True
    assert tom_ok["상태"] == "사전점검완료"


def test_rule4_t10_postverify_schedules_recovery_and_cancels_when_already_live() -> None:
    e = _make_sample_entry(div="KFG", ch="IG 릴스", hhmm="10:03")
    now_t = dt.datetime(2026, 12, 13, 10, 15, tzinfo=ole.KST)

    # Case A: Missing after T+10m -> schedules recovery
    res_miss = ole.run_per_item_t10_postverify(e, [e], now_dt=now_t, dry_run=True, live_url_override="")
    assert res_miss["status"] == "MISSING_RECOVERY_SCHEDULED"
    assert e["recovery_task_name"].startswith("DC_Omni_Recover_20261213_KFG_")

    # Case B: Live post found -> advances to 검증완료 and cancels recovery task!
    res_live = ole.run_per_item_t10_postverify(
        e, [e], now_dt=now_t, dry_run=True, live_url_override="https://www.instagram.com/reel/LIVE_OK/"
    )
    assert res_live["status"] == "VERIFIED_LIVE"
    assert res_live["recovery_cancelled"] is True
    assert e["상태"] == "검증완료"
    assert e["실제 URL"] == "https://www.instagram.com/reel/LIVE_OK/"


def test_rule5_daily_close_2130_separates_deferred_and_ignores_frozen() -> None:
    ok_e = _make_sample_entry(entry_id="ok1", div="TOM", ch="IG 릴스", hhmm="09:13", state="검증완료")
    ok_e["실제 URL"] = "https://www.instagram.com/reel/OK1/"

    miss_e = _make_sample_entry(entry_id="m1", div="KFG", ch="IG 릴스", hhmm="10:03", state="사전점검완료")

    def_e = _make_sample_entry(entry_id="d1", div="GBA", ch="IG 캐러셀", hhmm="19:07", state="검증완료")
    def_e["실제 URL"] = "https://www.instagram.com/p/DEF1/"
    ole.record_deferral(def_e, "8시간 룰", "2026-12-13 19:07")

    frz_e = _make_sample_entry(entry_id="f1", div="TOM", ch="X", hhmm="-", state="동결", scheduler_type="frozen", scheduler_ref="FROZEN")

    rep = ole.run_daily_close_reconciliation_2130({"date": "2026-12-13", "entries": [ok_e, miss_e, def_e, frz_e]}, dry_run=True)
    assert rep["ok"] is False
    assert len(rep["mismatches"]) == 1 and rep["mismatches"][0]["사업부"] == "KFG"
    assert len(rep["deferred_items"]) == 1 and rep["deferred_items"][0]["사업부"] == "GBA"
    assert rep["frozen_count"] == 1
    assert "동결 채널(누락 제외): 1건" in rep["summary_text"]
    assert "이연 건 (누락과 구분 별도 보고)" in rep["summary_text"]


def test_rule6_production_20261213_ledger_and_new_omni_schedulers_pass() -> None:
    ledger = ole.load_omnichannel_ledger("2026-12-13")
    assert ledger is not None, "omnichannel_ledger_2026-12-13.json must exist"
    assert ledger["columns"] == list(ole.LEDGER_COLUMNS)

    by_id = {e["entry_id"]: e for e in ledger["entries"]}
    # HERO carousel already published -> 검증완료 with real URL & duplicate block note!
    hero_c = by_id["2026-12-13_HERO_IG_CAROUSEL"]
    assert hero_c["상태"] == "검증완료"
    assert "Dg2M8IhD00O" in hero_c["실제 URL"]
    # Deferred 4 carousels -> 상태 in ('예정', '사전점검완료', '발행완료', '검증완료'), 비고='이연(8시간 룰, ...)'
    for div, hhmm in (("TOM", "18:19"), ("KFG", "19:13"), ("GBA", "20:07"), ("KFK", "20:59")):
        ce = by_id[f"2026-12-13_{div}_IG_CAROUSEL"]
        assert ce["상태"] in ("예정", "사전점검완료", "발행완료", "검증완료")
        assert ce["예정 시각(KST)"] == hhmm
        assert ce["비고"] == f"이연(8시간 룰, 2026-12-13 {hhmm})"

    # Bug C regression: Bluesky entries point to real existing bluesky_x_official_publisher.py
    for div in ("TOM", "KFG", "GBA"):
        be = by_id[f"2026-12-13_{div}_BLUESKY"]
        assert be["파일 경로"].endswith("bluesky_x_official_publisher.py")
        assert Path(be["파일 경로"]).is_file()

    # Frozen channels explicitly marked '동결'
    frozen = [e for e in ledger["entries"] if e["상태"] == "동결"]
    assert len(frozen) >= 10

    # New Directive #77 Windows scheduled tasks pass strict XML & pythonw/WorkingDirectory verification
    for tn in (r"\DC_Omni_Guard_Ticker_10m", r"\DC_Omni_DailyClose_2130"):
        ver = ssr.verify_task_xml(tn)
        assert ver["xml_verified"] is True
        assert "pythonw.exe" in ver["execs"][0]["command"].lower()


def test_bug_a_yt_shorts_missing_actually_schedules_or_fails_closed_no_ghost_alert(tmp_path: Path) -> None:
    now_t = dt.datetime(2026, 12, 13, 9, 35, tzinfo=ole.KST)

    # Case 1: GHA dispatch fails -> falls back to real local pythonw.exe schtask registration
    yt_e = _make_sample_entry(entry_id="2026-12-13_TOM_YT_SHORTS", div="TOM", ch="YT 쇼츠", hhmm="08:23")
    reg_calls = []

    def fake_register(**kwargs):
        reg_calls.append(kwargs)
        return {"registered": True, "self_test": {"returncode": 0}}

    res = ole.run_per_item_t10_postverify(
        yt_e,
        [yt_e],
        now_dt=now_t,
        dry_run=False,
        live_url_override="",
        task_lookup_fn=lambda *a: None,
        yt_dispatch_fn=lambda div, d: {"dispatched": False, "reason": "no_token"},
        register_task_fn=fake_register,
    )
    assert res["status"] == "MISSING_RECOVERY_SCHEDULED"
    assert res["recovery"]["scheduled"] is True
    assert res["recovery"]["mode"] == "windows_pythonw_schtask"
    assert len(reg_calls) == 1
    assert reg_calls[0]["task_name"] == "DC_Omni_Recover_20261213_TOM_YT"
    assert any("yt_deliverables_publisher.py" in str(a) for a in reg_calls[0]["script_args"])

    # Case 2: Both GHA dispatch AND local schtask fail -> MISSING_RECOVERY_FAILED (NO ghost scheduled=True!)
    yt_fail = _make_sample_entry(entry_id="2026-12-13_KFG_YT_SHORTS", div="KFG", ch="YT 쇼츠", hhmm="08:23")

    def boom_register(**kwargs):
        raise RuntimeError("schtasks boom")

    res_fail = ole.run_per_item_t10_postverify(
        yt_fail,
        [yt_fail],
        now_dt=now_t,
        dry_run=False,
        live_url_override="",
        task_lookup_fn=lambda *a: None,
        yt_dispatch_fn=lambda div, d: {"dispatched": False},
        register_task_fn=boom_register,
    )
    assert res_fail["status"] == "MISSING_RECOVERY_FAILED"
    assert res_fail["recovery"]["scheduled"] is False
    assert yt_fail.get("recovery_task_registered") is False


def test_bug_b_no_infinite_snooze_and_dedup_telegram_alerts(tmp_path: Path) -> None:
    now_1011 = dt.datetime(2026, 12, 13, 10, 11, tzinfo=ole.KST)
    now_1021 = dt.datetime(2026, 12, 13, 10, 21, tzinfo=ole.KST)

    # Case 1: Existing future task in Windows Task Scheduler (e.g., DC_IG_AutoRecover_20261213_TOM_1015) -> NEVER overwrite!
    ig_e = _make_sample_entry(entry_id="2026-12-13_TOM_IG_REELS", div="TOM", ch="IG 릴스", hhmm="09:13")
    reg_calls = []
    res_exist = ole.run_per_item_t10_postverify(
        ig_e,
        [ig_e],
        now_dt=now_1011,
        dry_run=False,
        live_url_override="",
        task_lookup_fn=lambda d, div, ch, cur: {
            "task_name": "DC_IG_AutoRecover_20261213_TOM_1015",
            "slot_kst": "10:15",
            "scheduled_kst": "2026-12-13 10:15",
        },
        register_task_fn=lambda **kw: reg_calls.append(kw) or {"self_test": {"returncode": 0}},
    )
    assert res_exist["status"] == "RECOVERY_ALREADY_PENDING"
    assert len(reg_calls) == 0
    assert ig_e["recovery_scheduled_kst"] == "2026-12-13 10:15"

    # Case 2: Subsequent 10-min tick on already-scheduled recovery in ledger -> stays pinned, NEVER snoozes +55m!
    ig_e2 = _make_sample_entry(entry_id="2026-12-13_KFG_IG_REELS", div="KFG", ch="IG 릴스", hhmm="10:03")
    ig_e2["recovery_task_name"] = "DC_IG_Recover_20261213_KFG_1105"
    ig_e2["recovery_scheduled_kst"] = "2026-12-13 11:05"
    ig_e2["recovery_task_registered"] = True

    ledger = {
        "schema_version": ole.LEDGER_SCHEMA_VERSION,
        "date": "2026-12-13",
        "generated_at_kst": "2026-12-13 10:00:00 KST",
        "columns": list(ole.LEDGER_COLUMNS),
        "entries": [ig_e2],
    }
    ole.save_omnichannel_ledger(ledger, ledger_dir=tmp_path)
    with mock.patch.object(ole, "probe_live_entry_url", return_value=None):
        tick = ole.run_ticker_cycle("2026-12-13", dry_run=True, now_dt=now_1021, ledger_dir=tmp_path)
    assert tick["t10"][0]["status"] == "RECOVERY_ALREADY_PENDING"
    assert tick["alerts"] == []
    assert ig_e2["recovery_scheduled_kst"] == "2026-12-13 11:05"


def test_bug_c_and_weekend_market_close_date_validation(tmp_path: Path) -> None:
    # Bug C: _resolve_bluesky_publisher_path points to real bluesky_x_official_publisher.py
    bsky_p = ole._resolve_bluesky_publisher_path()
    assert bsky_p.name == "bluesky_x_official_publisher.py"
    assert bsky_p.is_file()

    # Weekend Friday close <= 3 calendar days allowed (Sat=1d, Sun=2d, Mon=3d -> PASS)
    for ref_d in ("2026-12-12", "2026-12-13", "2026-12-14"):
        ok, msg = ole.validate_market_close_date("2026-12-11", ref_d)
        assert ok is True, f"Friday close should pass on {ref_d}: {msg}"

    # Stale > 3 days on Sunday or > 2 days mid-week -> FAIL
    ok_stale_sun, msg_sun = ole.validate_market_close_date("2026-12-08", "2026-12-13")
    assert ok_stale_sun is False and "MARKET_CLOSE_STALE" in msg_sun
    ok_stale_wed, msg_wed = ole.validate_market_close_date("2026-12-11", "2026-12-16")
    assert ok_stale_wed is False and "MARKET_CLOSE_STALE" in msg_wed
    ok_future, msg_fut = ole.validate_market_close_date("2026-12-15", "2026-12-13")
    assert ok_future is False and "MARKET_CLOSE_FUTURE_DATE" in msg_fut

    # Preflight integration: Friday close 2026-12-11 passes on Sunday 2026-12-13; stale 2026-12-08 fails!
    good_mp4 = tmp_path / "tom.mp4"
    good_mp4.write_bytes(b"1" * 4096)
    e_ok = _make_sample_entry(
        div="TOM", ch="IG 릴스", hhmm="10:15", fpath=str(good_mp4),
        caption="US market close (2026-12-11): SMH 9.1/100.\n\nEducational only, not financial advice.",
    )
    r_ok = ole.run_per_item_t30_preflight(e_ok, [e_ok], env_map={"IG_ACCESS_TOKEN_TOM": "tok"}, check_r2_head=False)
    assert r_ok["passed"] is True, r_ok["issues"]

    e_stale = _make_sample_entry(
        div="TOM", ch="IG 릴스", hhmm="10:15", fpath=str(good_mp4),
        caption="US market close (2026-12-08): SMH 9.1/100.\n\nEducational only, not financial advice.",
    )
    r_stale = ole.run_per_item_t30_preflight(e_stale, [e_stale], env_map={"IG_ACCESS_TOKEN_TOM": "tok"}, check_r2_head=False)
    assert r_stale["passed"] is False and any("MARKET_CLOSE_STALE" in i for i in r_stale["issues"])
