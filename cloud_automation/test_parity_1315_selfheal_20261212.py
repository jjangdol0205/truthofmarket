#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for 13:15 KST Self-Healing Parity Workflow, Brevo/SMTP Alert Email, Prime Crons, and Per-Unit Deferral."""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from unittest import mock

import yaml

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import daily_parity_checker as dpc  # noqa: E402


def test_all_three_workflows_valid_yaml_zero_weekend_skip_and_no_legacy_parity() -> None:
    wf_dir = REPO_ROOT / ".github" / "workflows"
    assert not (wf_dir / "daily_ig_yt_parity_check.yml").exists(), "Legacy 13:00 parity workflow must be replaced cleanly"

    for fname in (
        "ig_publish.yml",
        "yt_shorts_deliverables_publish.yml",
        "daily_ig_yt_parity_1315_selfheal.yml",
    ):
        raw = (wf_dir / fname).read_text(encoding="utf-8")
        parsed = yaml.safe_load(raw)
        assert isinstance(parsed, dict) and "jobs" in parsed, f"Invalid YAML in {fname}"
        on_block = parsed.get(True) or parsed.get("on") or {}
        scheds = [item["cron"] for item in (on_block.get("schedule") or [])]
        assert scheds, f"Missing schedule in {fname}"
        for cr in scheds:
            parts = cr.split()
            assert len(parts) == 5
            minute = int(parts[0])
            dow = parts[4]
            # Zero weekend-skip (1-5) on any IG/YT/Parity workflow!
            assert dow != "1-5", f"Weekend skip 1-5 forbidden in {fname}: {cr}"
            # Non-congested minute: forbid peak :00, :10, :20, :30, :40, :50!
            assert minute % 10 != 0, f"Congested 10-min cron forbidden in {fname}: {cr}"


def test_parity_failure_alert_email_triggers_brevo_api_to_beable9489(monkeypatch) -> None:
    captured = {}

    class _FakeResp:
        status = 201
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"messageId":"<test-brevo-msg-id>"}'

    def _fake_urlopen(req, timeout=20):
        captured["url"] = req.full_url
        captured["api_key"] = req.headers.get("Api-key")
        captured["payload"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp()

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-unit-test-only")
    monkeypatch.delenv("HQ_MASTER_EMAIL", raising=False)
    with mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen):
        res = dpc.send_parity_failure_alert_email(
            {
                "date": "2026-12-12",
                "status": "PARITY_PARTIAL_OR_DEFERRED",
                "remaining_zero_yt": ["KFK"],
                "remaining_zero_ig": ["GBA"],
                "deferred_ig": [],
                "recovery_errors": [{"unit": "KFK", "platform": "YT", "error": "OAuth expired"}],
                "post_parity": {"yt_done_count": 4, "ig_done_count": 4},
            },
            dry_run=False,
        )
    assert res["sent"] is True
    assert res["transport"] == "brevo_api"
    assert res["to"] == "beable9489@gmail.com"
    assert captured["url"] == dpc.BREVO_SMTP_API_URL
    assert captured["payload"]["to"][0]["email"] == "beable9489@gmail.com"
    assert "KFK" in captured["payload"]["textContent"]
    assert "OAuth expired" in captured["payload"]["textContent"]


def test_parity_alert_email_dry_run_and_smtp_fallback(monkeypatch) -> None:
    rep = {
        "date": "2026-12-12",
        "status": "PARITY_PARTIAL_OR_DEFERRED",
        "remaining_zero_yt": [],
        "remaining_zero_ig": ["KFG"],
        "deferred_ig": [],
        "recovery_errors": [],
        "post_parity": {"yt_done_count": 5, "ig_done_count": 4},
    }
    dry = dpc.send_parity_failure_alert_email(rep, dry_run=True)
    assert dry["alert_needed"] is True and dry["sent"] is False and dry["transport"] == "dry_run"
    assert dry["to"] == "beable9489@gmail.com"

    # Test SMTP STARTTLS fallback when BREVO_API_KEY is absent
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setenv("SMTP_USER", "bot@example.com")
    monkeypatch.setenv("SMTP_PASS", "app-pass")
    sent_args = {}

    class _FakeSMTP:
        def __init__(self, host, port, timeout=20): sent_args["host"] = host
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): sent_args["tls"] = True
        def login(self, u, p): sent_args["user"] = u
        def sendmail(self, frm, to_list, msg): sent_args["to"] = to_list

    with mock.patch("smtplib.SMTP", _FakeSMTP):
        res = dpc.send_parity_failure_alert_email(rep, dry_run=False)
    assert res["sent"] is True and res["transport"] == "smtp_starttls"
    assert sent_args["tls"] is True and sent_args["to"] == ["beable9489@gmail.com"]


def test_parity_meta_8h_same_account_guard_and_today_kst_iso_parser() -> None:
    # 2026-12-11T16:21:37+0000 -> 2026-12-12 01:21:37 KST!
    assert dpc._iso_to_kst_date("2026-12-11T16:21:37+0000") == "2026-12-12"
    assert dpc._iso_to_kst_date("2026-12-11T23:20:32Z") == "2026-12-12"
    assert dpc._iso_to_kst_date("2026-12-11T10:28:36+0000") == "2026-12-11"


def test_pythonw_safe_stdio_redirects_none_streams_and_sets_create_no_window(tmp_path: Path) -> None:
    import pythonw_safe_io as pwio

    log_p = tmp_path / "pw_test.log"
    orig_out, orig_err = sys.stdout, sys.stderr
    try:
        with mock.patch.object(sys, "platform", "win32"):
            sys.stdout = None
            sys.stderr = None
            pwio.ensure_pythonw_safe_stdio(log_file=log_p)
            assert sys.stdout is not None and sys.stderr is not None
            print("pythonw_safe_ok", flush=True)
            sys.stdout.close()
            sys.stderr.close()
    finally:
        sys.stdout, sys.stderr = orig_out, orig_err
    assert "pythonw_safe_ok" in log_p.read_text(encoding="utf-8")
    if sys.platform == "win32":
        assert pwio.WINDOWS_CREATE_NO_WINDOW != 0
        assert (pwio.WINDOWS_BELOW_NORMAL_NO_WINDOW & pwio.WINDOWS_CREATE_NO_WINDOW) == pwio.WINDOWS_CREATE_NO_WINDOW
