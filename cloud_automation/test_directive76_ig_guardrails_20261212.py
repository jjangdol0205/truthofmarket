#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for Standing Directive #76 — 6 Permanent Anti-Drop Guardrails for Instagram Publishing."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest import mock

import pytest

HQ_ROOT = Path(r"D:\드림컴퍼니")
sys.path.insert(0, str(HQ_ROOT / "scripts"))
sys.path.insert(0, str(HQ_ROOT / "cloud_automation"))

import ig_publish_guardrails_hq as guard  # noqa: E402
import run_ig_recovery_unit_20261212 as igrec  # noqa: E402
import schtasks_safe_register as ssr  # noqa: E402


def test_rule1_rejects_relative_executables_and_bare_bat_python(tmp_path: Path) -> None:
    for bad in ("python", "python.exe", "python3", "wscript.exe", "cmd.exe", "node", ""):
        with pytest.raises(ssr.SafeRegisterError):
            ssr.validate_executable_absolute(bad)

    assert ssr.validate_executable_absolute(ssr.ABSOLUTE_PYTHON_EXE) == ssr.ABSOLUTE_PYTHON_EXE

    bad_bat = tmp_path / "bad_wrapper.bat"
    bad_bat.write_text("@echo off\npython scripts\\foo.py --run\n", encoding="utf-8")
    hits = ssr.audit_wrapper_for_bare_calls(bad_bat)
    assert len(hits) == 1

    good_bat = tmp_path / "good_wrapper.bat"
    good_bat.write_text(f'@echo off\n"{ssr.ABSOLUTE_PYTHON_EXE}" "D:\\드림컴퍼니\\scripts\\foo.py"\n', encoding="utf-8")
    assert ssr.audit_wrapper_for_bare_calls(good_bat) == []


def test_rule1_rejects_lf_only_double_cr_and_utf8_no_chcp_bat(tmp_path: Path) -> None:
    lf_utf8 = tmp_path / "lf_utf8.bat"
    lf_utf8.write_bytes('@echo off\n"C:\\Python\\python.exe" "D:\\드림컴퍼니\\foo.py"\n'.encode("utf-8"))
    codes = {x["code"] for x in ssr.audit_bat_encoding_and_crlf(lf_utf8)}
    assert "LF_ONLY_LINE_ENDINGS" in codes
    assert "NON_ASCII_WITHOUT_CHCP_65001" in codes

    crcr_bat = tmp_path / "crcr.bat"
    crcr_bat.write_bytes(b'@echo off\r\r\necho ok\r\r\n')
    assert {x["code"] for x in ssr.audit_bat_encoding_and_crlf(crcr_bat)} == {"DOUBLE_CR_CORRUPTION"}

    ascii_crlf = tmp_path / "clean_ascii.bat"
    ascii_crlf.write_bytes(b'@echo off\r\n"C:\\Python\\python.exe" "%~dp0foo.py"\r\n')
    assert ssr.audit_bat_encoding_and_crlf(ascii_crlf) == []


def test_rule1_all_repaired_and_registered_tasks_pass_xml_audit() -> None:
    for tn in (
        r"\DC_IG_Preflight_30m_0840",
        r"\DC_IG_PostVerify_10m",
        r"\DC_IG_Proactive_Watchdog_1307",
        r"\DC_IG_Proactive_Watchdog_2117",
        r"\DC_IG_Carousel_20261213_TOM",
        r"\DC_IG_Carousel_20261213_KFG",
        r"\DC_IG_Carousel_20261213_GBA",
        r"\DC_IG_Carousel_20261213_KFK",
        r"\HQ_5Div_Hourly_AutoPromo",
        r"\HQ_TOM_DailyCloseSync_0630",
        r"\HQ_Master_Telegram_Bridge_Watchdog",
        r"\FamilyAssetReport_TelegramEditBridge",
        r"\DreamCompany_Div4_Daily_MovingToon_YouTube",
        r"\HQ_5Div_Daily10_Shorts_Instagram_Automation",
    ):
        ver = ssr.verify_task_xml(tn)
        assert ver["xml_verified"] is True


def test_rule2_preflight_30m_alerts_on_missing_or_zero_byte_asset() -> None:
    fake_manifest = {
        "date": "2099-01-01",
        "units": {
            d: {
                "mp4_r2_url": f"https://example.invalid/{d}.mp4",
                "mp4_filename": f"missing_{d}.mp4",
                "mp4_bytes": 0,
                "ig": {"scheduled_kst": "09:13", "caption": "Line one.\n\nLine two."},
            }
            for d in guard.DIV_ORDER
        },
    }
    with mock.patch.object(guard.dmm, "load_daily_manifest", return_value=fake_manifest), \
         mock.patch.object(guard.igp, "http_head_ok", return_value=(404, 0)):
        rep = guard.run_preflight_30m("2099-01-01", dry_run=True, check_r2=True)
    assert rep["status"] == "PREFLIGHT_30M_ALERT_TRIGGERED"
    assert len(rep["issues"]) >= 10  # 5 local missing + 5 R2 404
    assert rep["alert"]["dry_run"] is True


def test_rule3_caption_audit_and_3criteria_post_verify() -> None:
    good = igrec.audit_caption_formatting("First paragraph.\n\nSecond paragraph with spacing.")
    assert good["passed"] is True and good["has_double_nl"] is True and good["dot_upper_glued"] == 0

    bad_single = igrec.audit_caption_formatting("No double newline.\nSingle break only.")
    assert bad_single["passed"] is False

    bad_glued = igrec.audit_caption_formatting("Hello world.Next sentence glued.\n\nSecond line.")
    assert bad_glued["passed"] is False and bad_glued["dot_upper_glued"] == 1

    class _FakeResp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self):
            return json.dumps({
                "id": "18244148251318136",
                "permalink": "https://www.instagram.com/reel/Dg1gWJYAaB7/",
                "caption": "Hook line.\n\nBody paragraph.",
                "timestamp": "2026-12-12T05:01:33+0000",
            }).encode("utf-8")

    with mock.patch("urllib.request.urlopen", return_value=_FakeResp()):
        ver = igrec.verify_post_publish_3criteria("TOM", "18244148251318136")
    assert ver["verified_3_of_3"] is True
    assert ver["criterion_1_url_ok"] is True
    assert ver["criterion_2_api_http_200_ok"] is True
    assert ver["criterion_3_caption_ok"] is True


def test_rule4_proactive_watchdog_detects_zero_and_dedups_alerts(tmp_path: Path) -> None:
    state_file = tmp_path / "watchdog_state.json"

    def _fake_live(div: str, tdate: str):
        if div == "KFK":
            return {"http_status": 200, "safe_8h": True, "hours_since_last": 26.0, "already_posted_today_kst": False, "today_posts": [], "latest": {}}
        return {
            "http_status": 200, "safe_8h": False, "hours_since_last": 1.5,
            "already_posted_today_kst": True,
            "today_posts": [{"id": f"mid_{div}", "permalink": f"https://www.instagram.com/reel/{div}/", "timestamp_utc": "2026-12-12T01:00:00+0000"}],
            "latest": {},
        }

    def _fake_ver(div: str, mid: str):
        return {
            "unit": div, "media_id": mid, "permalink": f"https://www.instagram.com/reel/{div}/",
            "actual_published_kst": "2026-12-12 10:00:00 KST", "verified_3_of_3": True,
            "caption_audit": {"passed": True, "has_double_nl": True, "dot_upper_glued": 0},
        }

    with mock.patch.object(guard, "_watchdog_state_path", return_value=state_file), \
         mock.patch.object(guard, "_has_pending_recovery_task", return_value=None), \
         mock.patch.object(guard.igrec, "load_ig_vault_to_env", return_value={}), \
         mock.patch.object(guard.igrec, "inspect_live_ig_account_state", side_effect=_fake_live), \
         mock.patch.object(guard.igrec, "verify_post_publish_3criteria", side_effect=_fake_ver), \
         mock.patch.object(guard.igrec, "record_verify_log"), \
         mock.patch.object(guard.igrec, "schedule_same_day_safe_recovery", return_value={"scheduled": True, "task_name": "DC_IG_Auto_KFK", "scheduled_kst": "14:00"}), \
         mock.patch.object(guard, "send_telegram_alert", return_value={"sent": True}) as m_tg:
        rep1 = guard.run_proactive_watchdog_30m("2026-12-12", dry_run=False, slot_tag="1307")
        assert rep1["missing_count"] == 1 and rep1["posted_today_count"] == 4
        assert rep1["alert"]["sent"] is True
        assert m_tg.call_count == 1

        # Second invocation on same date/slot/missing set MUST be idempotent (zero duplicate Telegram spam!)
        rep2 = guard.run_proactive_watchdog_30m("2026-12-12", dry_run=False, slot_tag="1307")
        assert rep2["alert"]["idempotent_skipped"] is True
        assert m_tg.call_count == 1
