#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for [IG-GHA-FIX-01] (2026-12-19):
  - Fix A: rupload ProcessingFailedError -> single permanent R2 video_url fallback
           (rejects *.trycloudflare.com, ZERO retry on OAuthException / 190/4/17/32/613 / 401/403/429)
  - Fix B: #82 FOCUS-2-BIZ-01 frozen maintenance units (KFG/GBA/HERO) non-blocking exit 0,
           while active focus units (KFK/TOM) fail loudly with exit 1 (--strict-frozen override supported)
  - Fix C: 13:15 KST parity checker prioritizes KFK & TOM ahead of frozen units and exposes active_focus_ok
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest import mock

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import daily_parity_checker as dpc  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402


VALID_KFK_CAPTION = (
    "@kids_fit1 프로필 링크에서 무료 1분 예상키와 백분위를 확인해 보세요.\n\n"
    "초등 고학년을 앞두고 아이 성장 속도를 질병관리청 2017 기준으로 차분히 기록해 두세요.\n\n"
    "우리 아이는 지난 1년 몇 cm 자랐나요?\n\n"
    "질병관리청 2017 공개 성장도표 기준 비의료 교육 정보입니다.\n\n"
    "댓글에 '링크' 남겨주시면 질병관리청 2017 무료 1분 예상키·백분위 참고를 바로 보내드립니다.\n\n"
    "#아이키성장 #질병관리청성장도표 #초등맘"
)

VALID_GBA_CAPTION = (
    "インフレ率3%が続くと10年で購買力はどう変わるのか、2000-2025年公開データで整理しました。\n\n"
    "最新の米国半導体SMH 恐怖と強欲指数およびETF終値は @getbreakai プロフィール（getbreakai.com/jp/）にてリアルタイムで確認できます。\n\n"
    "※2000-2025年公開データに基づく教育用統計であり、投資助言ではありません。\n\n"
    "コメントで『診断』と送っていただければ、無料30秒チェックのご案内をすぐにお届けします。\n\n"
    "#新NISA #老後資金"
)


# ---------------------------------------------------------------------------
# Fix A: rupload ProcessingFailedError -> 1x permanent R2 video_url fallback
# ---------------------------------------------------------------------------
def test_fix_a_rupload_processing_failed_falls_back_once_to_permanent_r2_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IG_ACCESS_TOKEN_GBA", "IG_VALID_TEST_TOKEN_999999")
    monkeypatch.setenv("IG_USER_ID_GBA", "17841400000000003")

    r2_url = "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_2026-12-19_ig/gba_getbreakai_2026-12-19_ig.mp4"
    create_calls: List[Dict[str, str]] = []
    polled_ids: List[str] = []
    published_ids: List[str] = []

    def fake_create(ig_uid: str, params: Dict[str, str], *, unit: str, label_context: str) -> Tuple[int, Dict[str, Any], bool]:
        create_calls.append({"label": label_context, **dict(params)})
        if params.get("upload_type") == "resumable":
            return 200, {"id": "18098157209410395", "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/18098157209410395"}, True
        if params.get("video_url") == r2_url:
            return 200, {"id": "18098157209499999"}, True
        raise AssertionError(f"Unexpected container create params: {params}")

    def fake_rupload(uri: str, token: str, data: bytes) -> Tuple[int, Dict[str, Any]]:
        return 400, {
            "debug_info": {
                "retriable": False,
                "type": "ProcessingFailedError",
                "message": "Request processing failed",
            }
        }

    def fake_graph(method: str, url: str, form_data: Dict[str, Any] = None, timeout: int = 45) -> Tuple[int, Dict[str, Any]]:
        if method == "POST" and url.endswith("/media_publish"):
            published_ids.append(str((form_data or {}).get("creation_id") or ""))
            return 200, {"id": "18141584900999888"}
        if method == "GET" and url.endswith("/18141584900999888"):
            return 200, {
                "id": "18141584900999888",
                "permalink": "https://www.instagram.com/reel/MOCKFALLBACK/",
                "caption": VALID_GBA_CAPTION,
                "is_ai_generated": True,
            }
        raise AssertionError(f"Unexpected graph_request: {method} {url}")

    with (
        mock.patch.object(igp, "http_head_ok", return_value=(200, 19_856_978)),
        mock.patch.object(igp, "find_recent_live_duplicate", return_value=None),
        mock.patch.object(igp, "http_get_bytes", return_value=b"\x00" * 2048),
        mock.patch.object(igp, "_create_ig_media_container_with_ai_failsafe", side_effect=fake_create),
        mock.patch.object(igp, "rupload_mp4_bytes", side_effect=fake_rupload),
        mock.patch.object(igp, "poll_container_finished", side_effect=lambda cid, tok, **kw: polled_ids.append(cid)),
        mock.patch.object(igp, "graph_request", side_effect=fake_graph),
        mock.patch.object(igp, "_record_ig_to_unified_ledger_safe"),
    ):
        res = igp.publish_reel_unit(
            "GBA",
            VALID_GBA_CAPTION,
            dry_run=False,
            target_date="2026-12-19",
            mp4_url_override=r2_url,
            is_ai_generated=True,
        )

    assert res["status"] == "PUBLISHED"
    assert res["upload_mode"] == "r2_video_url_after_rupload_error"
    assert res["creation_id"] == "18098157209499999"
    assert res["media_id"] == "18141584900999888"
    assert len(create_calls) == 2
    assert create_calls[0]["upload_type"] == "resumable"
    assert create_calls[1]["video_url"] == r2_url
    assert create_calls[1]["is_ai_generated"] == "true"
    assert polled_ids == ["18098157209499999"]
    assert published_ids == ["18098157209499999"]


def test_fix_a_rejects_trycloudflare_url_on_rupload_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IG_ACCESS_TOKEN_KFK", "IG_VALID_TEST_TOKEN_999999")
    monkeypatch.setenv("IG_USER_ID_KFK", "17841400000000005")

    tunnel_url = "https://random-temp-host.trycloudflare.com/kfk_2026-12-19_ig.mp4"
    assert igp._is_permanent_public_r2_https_url(tunnel_url) is False
    assert igp._is_permanent_public_r2_https_url("https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/a.mp4") is True

    create_calls: List[Dict[str, Any]] = []

    def fake_create(ig_uid: str, params: Dict[str, str], *, unit: str, label_context: str) -> Tuple[int, Dict[str, Any], bool]:
        create_calls.append(dict(params))
        return 200, {"id": "18098157209410395", "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/18098157209410395"}, True

    with (
        mock.patch.object(igp, "http_head_ok", return_value=(200, 7_567_566)),
        mock.patch.object(igp, "find_recent_live_duplicate", return_value=None),
        mock.patch.object(igp, "http_get_bytes", return_value=b"\x00" * 2048),
        mock.patch.object(igp, "_create_ig_media_container_with_ai_failsafe", side_effect=fake_create),
        mock.patch.object(
            igp,
            "rupload_mp4_bytes",
            return_value=(400, {"debug_info": {"retriable": False, "type": "ProcessingFailedError", "message": "Request processing failed"}}),
        ),
    ):
        with pytest.raises(RuntimeError, match="rupload failed HTTP 400"):
            igp.publish_reel_unit(
                "KFK",
                VALID_KFK_CAPTION,
                dry_run=False,
                target_date="2026-12-19",
                mp4_url_override=tunnel_url,
            )

    # Zero fallback calls allowed for *.trycloudflare.com!
    assert len(create_calls) == 1


@pytest.mark.parametrize(
    "u_code, u_body",
    [
        (400, {"error": {"type": "OAuthException", "code": 190, "message": "Session expired"}}),
        (400, {"error": {"type": "OAuthException", "code": 4, "message": "Application request limit reached"}}),
        (400, {"error": {"type": "OAuthException", "code": 17, "message": "User request limit reached"}}),
        (400, {"error": {"type": "OAuthException", "code": 32, "message": "Page request limit reached"}}),
        (400, {"error": {"type": "OAuthException", "code": 613, "message": "Calls to this api have exceeded the rate limit"}}),
        (401, {"debug_info": {"type": "AuthError", "message": "Unauthorized"}}),
        (429, {"debug_info": {"type": "RateLimitError", "message": "Too many requests"}}),
    ],
)
def test_fix_a_oauth_or_rate_error_never_falls_back(
    monkeypatch: pytest.MonkeyPatch, u_code: int, u_body: Dict[str, Any]
) -> None:
    monkeypatch.setenv("IG_ACCESS_TOKEN_KFK", "IG_VALID_TEST_TOKEN_999999")
    monkeypatch.setenv("IG_USER_ID_KFK", "17841400000000005")

    r2_url = "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_2026-12-19_ig/kfk_kidsfit_2026-12-19_ig.mp4"
    create_calls: List[Dict[str, Any]] = []

    def fake_create(ig_uid: str, params: Dict[str, str], *, unit: str, label_context: str) -> Tuple[int, Dict[str, Any], bool]:
        create_calls.append(dict(params))
        return 200, {"id": "18098157209410395", "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/18098157209410395"}, True

    with (
        mock.patch.object(igp, "http_head_ok", return_value=(200, 7_567_566)),
        mock.patch.object(igp, "find_recent_live_duplicate", return_value=None),
        mock.patch.object(igp, "http_get_bytes", return_value=b"\x00" * 2048),
        mock.patch.object(igp, "_create_ig_media_container_with_ai_failsafe", side_effect=fake_create),
        mock.patch.object(igp, "rupload_mp4_bytes", return_value=(u_code, u_body)),
    ):
        with pytest.raises(RuntimeError, match="OAuth/rate error"):
            igp.publish_reel_unit(
                "KFK",
                VALID_KFK_CAPTION,
                dry_run=False,
                target_date="2026-12-19",
                mp4_url_override=r2_url,
            )

    # Zero fallback calls allowed on OAuth/rate errors (Meta 4-Rule Safety #4)!
    assert len(create_calls) == 1


# ---------------------------------------------------------------------------
# Fix B: #82 Frozen maintenance non-blocking exit 0 vs Active focus exit 1
# ---------------------------------------------------------------------------
def _fake_manifest_all_5() -> Dict[str, Any]:
    return {
        "date": "2026-12-19",
        "units": {
            u: {
                "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_2026-12-19/{u.lower()}.mp4",
                "ig": {
                    "mode": "reels",
                    "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_2026-12-19_ig/{u.lower()}_ig.mp4",
                    "caption": VALID_KFK_CAPTION if u == "KFK" else VALID_GBA_CAPTION,
                    "is_ai_generated": True,
                },
            }
            for u in igp.UNIT_ORDER
        },
    }


def test_fix_b_frozen_gba_failure_exits_0_nonblocking_and_strict_frozen_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    manifest = _fake_manifest_all_5()
    with (
        mock.patch.object(dmm, "load_daily_manifest", return_value=manifest),
        mock.patch.object(dmm, "validate_manifest_fail_closed", return_value={"ok": True}),
        mock.patch.object(igp, "publish_reel_unit", side_effect=RuntimeError("GBA rupload ProcessingFailedError")),
    ):
        # Default mode: frozen GBA fails non-blocking -> exits 0
        igp.main(["--mode", "reels", "--unit", "GBA", "--date", "2026-12-19", "--skip-go-check"])
        out = capsys.readouterr().out
        assert "[FROZEN_MAINTENANCE_NONBLOCKING] [GBA]" in out
        payload = json.loads(out[out.index("{"):])
        assert payload["ok"] is True
        assert payload["active_failures"] == 0
        assert payload["frozen_nonblocking_failures"] == 1
        assert payload["results"][0]["status"] == "FROZEN_UNIT_FAILED_NONBLOCKING"

        # --strict-frozen mode: exits 1
        with pytest.raises(SystemExit) as exc_info:
            igp.main(["--mode", "reels", "--unit", "GBA", "--date", "2026-12-19", "--skip-go-check", "--strict-frozen"])
        assert exc_info.value.code == 1


def test_fix_b_active_focus_kfk_failure_still_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    manifest = _fake_manifest_all_5()
    with (
        mock.patch.object(dmm, "load_daily_manifest", return_value=manifest),
        mock.patch.object(dmm, "validate_manifest_fail_closed", return_value={"ok": True}),
        mock.patch.object(igp, "publish_reel_unit", side_effect=RuntimeError("KFK token invalid")),
    ):
        with pytest.raises(SystemExit) as exc_info:
            igp.main(["--mode", "reels", "--unit", "KFK", "--date", "2026-12-19", "--skip-go-check"])
        assert exc_info.value.code == 1
        out = capsys.readouterr().out
        payload = json.loads(out[out.index("{"):])
        assert payload["ok"] is False
        assert payload["active_failures"] == 1
        assert payload["results"][0]["status"] == "FAILED"


def test_fix_b_unit_all_dry_run_continues_past_frozen_failure_and_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    manifest = _fake_manifest_all_5()
    called_units: List[str] = []

    def fake_pub(u: str, cap: str, **kw: Any) -> Dict[str, Any]:
        called_units.append(u)
        if u == "GBA":
            raise RuntimeError("GBA R2 timeout")
        return {"unit": u, "status": "DRY_RUN_PASS"}

    with (
        mock.patch.object(dmm, "load_daily_manifest", return_value=manifest),
        mock.patch.object(dmm, "validate_manifest_fail_closed", return_value={"ok": True}),
        mock.patch.object(igp, "publish_reel_unit", side_effect=fake_pub),
    ):
        igp.main(["--mode", "reels", "--unit", "ALL", "--date", "2026-12-19", "--skip-go-check", "--dry-run"])

    assert called_units == ["TOM", "KFG", "GBA", "HERO", "KFK"]
    out = capsys.readouterr().out
    payload = json.loads(out[out.index("{"):])
    assert payload["ok"] is True
    assert payload["active_failures"] == 0
    assert payload["frozen_nonblocking_failures"] == 1
    by_unit = {r["unit"]: r["status"] for r in payload["results"]}
    assert by_unit["GBA"] == "FROZEN_UNIT_FAILED_NONBLOCKING"
    assert by_unit["KFK"] == "DRY_RUN_PASS"
    assert by_unit["TOM"] == "DRY_RUN_PASS"


# ---------------------------------------------------------------------------
# Fix C: 13:15 KST Parity Checker prioritizes KFK & TOM before frozen units
# ---------------------------------------------------------------------------
def test_fix_c_parity_prioritizes_kfk_and_tom_over_frozen_gba(tmp_path: Path) -> None:
    assert dpc.prioritize_units_focus_first(["TOM", "KFG", "GBA", "HERO", "KFK"]) == [
        "KFK", "TOM", "KFG", "GBA", "HERO"
    ]
    assert dpc.prioritize_units_focus_first(["GBA", "KFK"]) == ["KFK", "GBA"]

    target_date = "2026-12-19"
    now_utc = dt.datetime(2026, 12, 19, 4, 15, tzinfo=dmm.UTC)  # 13:15 KST

    manifest = {
        "date": target_date,
        "units": {
            u: {
                "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{target_date}/{u.lower()}.mp4",
                "yt": {"enabled": True, "title": f"{u} title"},
                "ig": {
                    "mode": "reels",
                    "scheduled_kst": "09:10",
                    "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{target_date}_ig/{u.lower()}_ig.mp4",
                    "caption": VALID_KFK_CAPTION if u == "KFK" else VALID_GBA_CAPTION,
                    "is_ai_generated": True,
                },
            }
            for u in igp.UNIT_ORDER
        },
    }

    # Simulate 2026-12-19 13:15 KST where YT 5/5 done, IG TOM/KFG/HERO done, BOTH GBA & KFK missing!
    ledger = dmm.load_publish_ledger(target_date, manifests_dir=tmp_path)
    for u in igp.UNIT_ORDER:
        ledger["units"][u]["yt_status"] = "PUBLISHED"
        ledger["units"][u]["yt_video_id"] = f"vid_{u}"
    for u in ("TOM", "KFG", "HERO"):
        ledger["units"][u]["ig_status"] = "PUBLISHED"
        ledger["units"][u]["ig_media_id"] = f"ig_{u}"
    ledger["last_ig_publish_utc"] = "2026-12-19T02:46:45Z"  # 88 min before 13:15 KST (>45m spacing OK!)
    ledger["last_ig_publish_unit"] = "HERO"
    dmm.save_publish_ledger(target_date, ledger, manifests_dir=tmp_path)

    picked_units: List[str] = []

    def fake_ig_recover(u: str, cap: str, **kw: Any) -> Dict[str, Any]:
        picked_units.append(u)
        dmm.record_ig_publish(target_date, u, "18149999999999999", status="PUBLISHED", manifests_dir=tmp_path)
        return {"unit": u, "status": "PUBLISHED", "media_id": "18149999999999999"}

    with (
        mock.patch.object(dmm, "load_daily_manifest", return_value=manifest),
        mock.patch.object(dmm, "validate_manifest_fail_closed", return_value={"validated_units": 5}),
        mock.patch.object(dpc, "_backfill_live_ig_if_present", side_effect=lambda td, mf, miss, *a: list(miss)),
        mock.patch.object(igp, "publish_reel_unit", side_effect=fake_ig_recover),
    ):
        report = dpc.run_daily_parity_check(
            target_date,
            dry_run=False,
            manifests_dir=tmp_path,
            check_r2_head=False,
            check_go_links_get=False,
            check_gha_in_flight=False,
            send_alert_email=False,
            now_utc=now_utc,
        )

    # KFK MUST be recovered first ahead of frozen GBA!
    assert picked_units == ["KFK"]
    assert report["remaining_zero_ig"] == ["GBA"]
    assert report["remaining_active_ig"] == []
    assert report["active_focus_ok"] is True

    # Alert email distinguishes frozen-only info vs active P1
    info_mail = dpc.send_parity_failure_alert_email(report, dry_run=True)
    assert info_mail["subject"].startswith("[DreamCompany Frozen Maintenance Info]")

    p1_mail = dpc.send_parity_failure_alert_email(
        {**report, "remaining_zero_ig": ["KFK"], "active_focus_ok": False}, dry_run=True
    )
    assert p1_mail["subject"].startswith("[DreamCompany P1 Alert]")
