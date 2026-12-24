#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic unit tests for Standing Directive #86 ([HARNESS-GUARD-01]):
  1. Progress Check 2-strike consecutive defect / zero-progress early abort -> Blocked + diagnostic email.
  2. Strict 3-state exit taxonomy (Accepted / Blocked / Exhausted) — NEVER ok: True on Blocked/Exhausted/unverified.
  3. [DreamCompany 보고] 4-line Approval Package pinned top header format & validator.
  4. Integration checks across flow_omni12_full_burn_runner, flow_vault_dawn_runner, daily_parity_checker.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from unittest import mock

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
for _p in (str(CLOUD_DIR), str(HQ_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import daily_manifest_manager as dmm  # noqa: E402
import daily_parity_checker as dpc  # noqa: E402
import hq_harness_guard as hhg  # noqa: E402


def test_progress_check_aborts_on_2_consecutive_same_defects_and_resets_on_progress() -> None:
    guard = hhg.ProgressCheckGuard(max_consec_defects=2)

    s1 = guard.record_step(progress_made=False, error_line="TimeoutError: wave #81 empty")
    assert s1["should_abort"] is False
    assert s1["consec_no_progress"] == 1

    # Progress resets counter cleanly
    ok_step = guard.record_step(progress_made=True, progress_state=3)
    assert ok_step["should_abort"] is False
    assert guard.consec_no_progress == 0
    assert guard.consec_same_defect == 0

    # Two consecutive identical defects (differing only in wave # / job ID) abort at strike 2 (NOT 5!)
    a1 = guard.record_step(progress_made=False, error_line="TimeoutError: job W4_KFK_O560 wave #82")
    assert a1["should_abort"] is False
    a2 = guard.record_step(progress_made=False, error_line="TimeoutError: job W4_TOM_O522 wave #83")
    assert a2["should_abort"] is True
    assert a2["exit_status"] == hhg.EXIT_BLOCKED
    assert a2["consec_same_defect"] == 2
    assert "2strike" in a2["reason"]


def test_three_exit_states_never_mark_blocked_or_exhausted_or_unverified_as_ok() -> None:
    acc = hhg.build_harness_result(hhg.EXIT_ACCEPTED, reason="verified_pass")
    assert acc["ok"] is True and acc["exit_status"] == "Accepted" and acc["exit_code"] == 0

    blk = hhg.build_harness_result(hhg.EXIT_BLOCKED, reason="bridge_offline", ok=True)
    assert blk["ok"] is False and blk["exit_status"] == "Blocked" and blk["exit_code"] == 2

    exh = hhg.build_harness_result(hhg.EXIT_EXHAUSTED, reason="retry_limit_hit", ok=True)
    assert exh["ok"] is False and exh["exit_status"] == "Exhausted" and exh["exit_code"] == 3

    unv = hhg.build_harness_result(hhg.EXIT_ACCEPTED, reason="unverified_run", verified=False)
    assert unv["ok"] is False and unv["exit_status"] == "Blocked" and unv["exit_code"] == 2


def test_runtime_diagnostics_and_blocked_alert_email_contain_priority_port_error_and_4line_header() -> None:
    diag = hhg.collect_runtime_diagnostics(
        last_error_line="HTTPError 503: bridge timeout\nsecond line stripped",
        ports=(),
        http_probes={},
    )
    assert diag["process_priority"]
    assert "second line stripped" in diag["last_error_line"] and "\n" not in diag["last_error_line"]

    res = hhg.send_harness_blocked_alert_email(
        runner_name="flow_omni12_full_burn_runner.py",
        exit_status=hhg.EXIT_BLOCKED,
        stop_reason="progress_check_2strike_same_defect(empty_wave, consec=2)",
        diagnostics=diag,
        metrics_summary="waves=2, accepted=0",
        dry_run=True,
    )
    assert res["alert_needed"] is True
    assert "[Blocked]" in res["subject"]
    preview = res["text_preview"]
    ok_hdr, missing = hhg.validate_approval_package_header(preview)
    assert ok_hdr is True, f"Missing Approval Package items: {missing}"
    assert "프로세스 우선순위" in preview
    assert "포트/브리지 응답 상태" in preview
    assert "직전 에러 1줄" in preview


def test_approval_package_html_and_text_validators() -> None:
    html_hdr = hhg.format_approval_package_html(
        modified_files_and_web_bytes="hq_harness_guard.py (라이브 웹 변경 0B)",
        before_after_metrics="max_empty_waves 5->2 | exit_status 3종 분리",
        exit_status=hhg.EXIT_ACCEPTED,
        unverified_or_manual="없음",
    )
    ok_h, miss_h = hhg.validate_approval_package_header(html_hdr)
    assert ok_h is True and miss_h == []

    bad_ok, bad_miss = hhg.validate_approval_package_header("just a plain email without header")
    assert bad_ok is False and len(bad_miss) >= 4


def test_parity_checker_enforces_blocked_on_predawn_r2_and_2strike_yt_abort(tmp_path: Path) -> None:
    m_path = HQ_ROOT / "data" / "daily_manifests" / "manifest_2026-12-11.json"
    if not m_path.is_file():
        m_path = HQ_ROOT / "1사업부" / "data" / "daily_manifests" / "manifest_2026-12-11.json"
    manifest = json.loads(m_path.read_text(encoding="utf-8"))
    target_date = "2026-12-11"
    (tmp_path / f"manifest_{target_date}.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    # 1. Pre-dawn R2 404 -> Blocked (NOT ok: True!) and no noisy 4AM alert email
    predawn_utc = dt.datetime(2026, 12, 10, 19, 10, 0, tzinfo=dt.timezone.utc)  # 04:10 KST on 12/11
    with mock.patch.object(dmm, "validate_manifest_fail_closed", side_effect=dmm.ManifestValidationError("R2 HEAD check failed HTTP 404")):
        rep_pre = dpc.run_daily_parity_check(
            target_date,
            dry_run=False,
            manifests_dir=tmp_path,
            check_r2_head=True,
            check_go_links_get=False,
            check_gha_in_flight=False,
            send_alert_email=True,
            now_utc=predawn_utc,
        )
    assert rep_pre["status"] == "MANIFEST_R2_ASSETS_NOT_READY_YET"
    assert rep_pre["exit_status"] == hhg.EXIT_BLOCKED
    assert rep_pre["ok"] is False
    assert rep_pre["exit_code"] == 2
    assert rep_pre["email_alert"]["sent"] is False

    # 2. 2-strike consecutive identical YT publish errors -> aborts after 2 units instead of spinning all 5!
    daytime_utc = dt.datetime(2026, 12, 11, 4, 15, 0, tzinfo=dt.timezone.utc)  # 13:15 KST
    call_count = {"n": 0}

    def _fail_yt(*_a, **_kw):
        call_count["n"] += 1
        raise RuntimeError("HTTP 401 OAuth token revoked")

    with mock.patch.object(dpc, "_backfill_live_yt_if_present", side_effect=lambda _d, _m, missing, _dir, _e: missing), \
         mock.patch.object(dpc, "_backfill_live_ig_if_present", side_effect=lambda _d, _m, missing, _dir, _now, _ages, _e: []), \
         mock.patch.object(dpc, "_backfill_live_ig_carousel_if_present", side_effect=lambda _d, missing, _dir, _e: []), \
         mock.patch.object(dpc.ytp, "publish_yt_unit_from_manifest", side_effect=_fail_yt):
        rep_2s = dpc.run_daily_parity_check(
            target_date,
            dry_run=False,
            manifests_dir=tmp_path,
            check_r2_head=False,
            check_go_links_get=False,
            check_gha_in_flight=False,
            send_alert_email=False,
            now_utc=daytime_utc,
        )
    assert call_count["n"] == 2, f"Expected 2-strike early abort, got {call_count['n']} calls"
    assert rep_2s["exit_status"] == hhg.EXIT_BLOCKED
    assert rep_2s["ok"] is False
    assert rep_2s["exit_code"] == 2


def test_flow_runners_default_to_2_strike_limits() -> None:
    omni_p = HQ_ROOT / "scripts" / "flow_omni12_full_burn_runner.py"
    if not omni_p.is_file():
        pytest.skip("HQ root scripts/ not present in standalone GHA repo checkout")
    omni_src = omni_p.read_text(encoding="utf-8")
    assert 'default=2, help="Progress Check 2-strike' in omni_src
    assert "hhg.ProgressCheckGuard" in omni_src
    assert "hhg.send_harness_blocked_alert_email" in omni_src

    dawn_src = (HQ_ROOT / "scripts" / "flow_vault_dawn_runner.py").read_text(encoding="utf-8")
    assert "DEFAULT_MAX_CONSECUTIVE_FAILS = 2" in dawn_src
    assert "hhg.ProgressCheckGuard" in dawn_src
    assert "hhg.send_harness_blocked_alert_email" in dawn_src
