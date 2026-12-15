#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression test suite for 2026-12-15 IG Graph API `is_ai_generated=true` auto-attachment:
  1. Reels payload (resumable + R2 fallback) includes `is_ai_generated='true'`
  2. Single Image payload includes `is_ai_generated='true'`
  3. Carousel child payload (`is_carousel_item='true'`) MUST NOT include `is_ai_generated`
  4. Carousel parent payload (`media_type='CAROUSEL'`) MUST include `is_ai_generated='true'`
  5. Post-publish Readback parses `is_ai_generated` & records it in unified publish_ledger + merge
  6. Fail-Safe `#100` on `is_ai_generated` logs `[IG_AI_LABEL_PARAM_REJECTED]` and retries once safely
  7. Secondary active publishers (`ig_carousel_publisher`, `cloud_promo_runner`, `caption_check`, `run_ig_recovery_unit_20261212`, `instagram_graph_api_uploader`) enforce the same rules.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest.mock import patch

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
SCRIPTS_DIR = HQ_ROOT / "scripts"
for p in (str(CLOUD_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import caption_check as cc  # noqa: E402
import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402


VALID_TOM_CAPTION = (
    "Retirement drawdowns rarely fail because of returns alone.\n\n"
    "Holding 24 months of spending outside equities keeps forced selling at zero during sharp semiconductor swings.\n\n"
    "Which cash buffer fits your plan better — 12 months or 24 months? Comment 12 or 24 below.\n\n"
    "Free 30s SMH x XLV Stress Test via @truthofmarket bio (truthofmarket.com)\n\n"
    "Educational only, not financial advice.\n\n"
    "#RetirementPlanning #SequenceRisk"
)


def _mock_env(monkeypatch: pytest.MonkeyPatch, unit: str = "TOM") -> None:
    monkeypatch.setenv(f"IG_ACCESS_TOKEN_{unit}", "TEST_TOKEN_DO_NOT_ECHO")
    monkeypatch.setenv(f"IG_USER_ID_{unit}", "17841400000000001")


def test_reels_resumable_and_r2_fallback_attach_is_ai_generated_and_readback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_env(monkeypatch, "TOM")
    post_media_calls: List[Dict[str, str]] = []
    get_readback_calls: List[Dict[str, str]] = []

    def fake_graph_request(method: str, url: str, params: Dict[str, str], timeout: int = 30) -> Tuple[int, Dict[str, Any]]:
        if method == "GET" and url.endswith("/media"):
            return 200, {"data": []}
        if method == "POST" and url.endswith("/media"):
            post_media_calls.append(dict(params))
            if params.get("upload_type") == "resumable":
                return 200, {"id": "CRT_REEL_1", "uri": "https://rupload.facebook.com/ig-api-upload/v22.0/CRT_REEL_1"}
            return 200, {"id": "CRT_REEL_FB"}
        if method == "GET" and url.endswith("/CRT_REEL_1"):
            return 200, {"status_code": "FINISHED"}
        if method == "POST" and url.endswith("/media_publish"):
            return 200, {"id": "MED_REEL_1"}
        if method == "GET" and url.endswith("/MED_REEL_1"):
            get_readback_calls.append(dict(params))
            return 200, {
                "id": "MED_REEL_1",
                "permalink": "https://www.instagram.com/reel/TESTREEL1/",
                "caption": VALID_TOM_CAPTION,
                "is_ai_generated": True,
            }
        raise AssertionError(f"Unexpected graph call: {method} {url} {params}")

    monkeypatch.setattr(igp, "graph_request", fake_graph_request)
    monkeypatch.setattr(igp, "http_get_bytes", lambda _u, timeout=90: b"0" * 200_000)
    monkeypatch.setattr(igp, "rupload_mp4_bytes", lambda _u, _t, _b: (200, {"success": True}))

    res = igp.publish_reel_unit(
        "TOM",
        VALID_TOM_CAPTION,
        dry_run=False,
        target_date="2026-12-15",
        manifests_dir=tmp_path,
        skip_r2_head=True,
    )
    assert len(post_media_calls) == 1
    assert post_media_calls[0]["media_type"] == "REELS"
    assert post_media_calls[0]["upload_type"] == "resumable"
    assert post_media_calls[0]["is_ai_generated"] == "true"

    assert len(get_readback_calls) == 1
    assert "is_ai_generated" in get_readback_calls[0]["fields"]
    assert res["is_ai_generated"] is True
    assert res["is_ai_generated_requested"] is True

    ledger = dmm.load_publish_ledger("2026-12-15", manifests_dir=tmp_path)
    assert ledger["units"]["TOM"]["ig_media_id"] == "MED_REEL_1"
    assert ledger["units"]["TOM"]["ig_is_ai_generated"] is True


def test_reels_r2_fallback_also_attaches_is_ai_generated(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_env(monkeypatch, "GBA")
    post_media_calls: List[Dict[str, str]] = []

    gba_cap = (
        "新NISAの出口戦略は下落時のルールで決まります。\n\n"
        "生活費24ヶ月分の緩衝材があれば暴落時の狼狽売りを防げます。\n\n"
        "あなたの生活防衛資金は12ヶ月派ですか、24ヶ月派ですか？コメントで教えてください。\n\n"
        "無料診断は @getbreakai プロフィールリンク（getbreakai.com/jp/）から。\n\n"
        "※教育目的の情報提供であり投資助言ではありません。\n\n"
        "#新NISA #資産形成"
    )

    def fake_graph_request(method: str, url: str, params: Dict[str, str], timeout: int = 30) -> Tuple[int, Dict[str, Any]]:
        if method == "GET" and url.endswith("/media"):
            return 200, {"data": []}
        if method == "POST" and url.endswith("/media"):
            post_media_calls.append(dict(params))
            if params.get("upload_type") == "resumable":
                return 400, {"error": {"code": 100, "message": "Invalid parameter upload_type resumable"}}
            return 200, {"id": "CRT_FB_1"}
        if method == "GET" and url.endswith("/CRT_FB_1"):
            return 200, {"status_code": "FINISHED"}
        if method == "POST" and url.endswith("/media_publish"):
            return 200, {"id": "MED_FB_1"}
        if method == "GET" and url.endswith("/MED_FB_1"):
            return 200, {"id": "MED_FB_1", "permalink": "https://www.instagram.com/reel/FB1/", "caption": gba_cap, "is_ai_generated": True}
        raise AssertionError(f"Unexpected call: {method} {url}")

    monkeypatch.setattr(igp, "graph_request", fake_graph_request)
    monkeypatch.setattr(igp, "http_get_bytes", lambda _u, timeout=90: b"0" * 200_000)

    res = igp.publish_reel_unit(
        "GBA",
        gba_cap,
        dry_run=False,
        target_date="2026-12-15",
        manifests_dir=tmp_path,
        skip_r2_head=True,
    )
    assert len(post_media_calls) == 2
    assert post_media_calls[0]["is_ai_generated"] == "true"
    assert post_media_calls[1]["is_ai_generated"] == "true"
    assert "video_url" in post_media_calls[1]
    assert res["upload_mode"] == "r2_video_url_fallback"
    assert res["is_ai_generated"] is True


def test_single_image_payload_attaches_is_ai_generated_and_readback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_env(monkeypatch, "TOM")
    post_media_calls: List[Dict[str, str]] = []

    def fake_graph_request(method: str, url: str, params: Dict[str, str], timeout: int = 30) -> Tuple[int, Dict[str, Any]]:
        if method == "GET" and url.endswith("/media"):
            return 200, {"data": []}
        if method == "POST" and url.endswith("/media"):
            post_media_calls.append(dict(params))
            return 200, {"id": "CRT_IMG_1"}
        if method == "GET" and url.endswith("/CRT_IMG_1"):
            return 200, {"status_code": "FINISHED"}
        if method == "POST" and url.endswith("/media_publish"):
            return 200, {"id": "MED_IMG_1"}
        if method == "GET" and url.endswith("/MED_IMG_1"):
            assert "is_ai_generated" in params["fields"]
            return 200, {
                "id": "MED_IMG_1",
                "permalink": "https://www.instagram.com/p/TESTIMG1/",
                "caption": VALID_TOM_CAPTION,
                "is_ai_generated": True,
            }
        raise AssertionError(f"Unexpected call: {method} {url}")

    monkeypatch.setattr(igp, "graph_request", fake_graph_request)

    res = igp.publish_single_image_unit(
        "TOM",
        "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/test_single.png",
        VALID_TOM_CAPTION,
        dry_run=False,
        target_date="2026-12-15",
        manifests_dir=tmp_path,
        skip_r2_head=True,
    )
    assert len(post_media_calls) == 1
    assert post_media_calls[0]["image_url"].endswith("/test_single.png")
    assert post_media_calls[0]["is_ai_generated"] == "true"
    assert "is_carousel_item" not in post_media_calls[0]
    assert res["is_ai_generated"] is True
    ledger = dmm.load_publish_ledger("2026-12-15", manifests_dir=tmp_path)
    assert ledger["units"]["TOM"]["ig_is_ai_generated"] is True


def test_carousel_children_exclude_is_ai_generated_and_parent_includes_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _mock_env(monkeypatch, "TOM")
    child_calls: List[Dict[str, str]] = []
    parent_calls: List[Dict[str, str]] = []

    def fake_graph_request(method: str, url: str, params: Dict[str, str], timeout: int = 30) -> Tuple[int, Dict[str, Any]]:
        if method == "GET" and url.endswith("/media"):
            return 200, {"data": []}
        if method == "POST" and url.endswith("/media"):
            if params.get("is_carousel_item") == "true":
                child_calls.append(dict(params))
                return 200, {"id": f"CHILD_{len(child_calls)}"}
            parent_calls.append(dict(params))
            return 200, {"id": "PARENT_CAR_1"}
        if method == "GET" and (url.endswith("/PARENT_CAR_1") or "/CHILD_" in url):
            return 200, {"status_code": "FINISHED"}
        if method == "POST" and url.endswith("/media_publish"):
            return 200, {"id": "MED_CAR_1"}
        if method == "GET" and url.endswith("/MED_CAR_1"):
            assert "is_ai_generated" in params["fields"]
            return 200, {
                "id": "MED_CAR_1",
                "permalink": "https://www.instagram.com/p/TESTCAR1/",
                "caption": VALID_TOM_CAPTION,
                "is_ai_generated": True,
            }
        raise AssertionError(f"Unexpected call: {method} {url}")

    monkeypatch.setattr(igp, "graph_request", fake_graph_request)

    res = igp.publish_carousel_unit(
        "TOM",
        VALID_TOM_CAPTION,
        dry_run=False,
        target_date="2026-12-15",
        slide_urls_override=[f"https://example.com/s{i}.png" for i in range(1, 6)],
        manifests_dir=tmp_path,
        skip_r2_head=True,
    )
    assert len(child_calls) == 5
    for idx, c in enumerate(child_calls, 1):
        assert c["is_carousel_item"] == "true"
        assert "is_ai_generated" not in c, f"Carousel child #{idx} MUST NOT contain is_ai_generated!"

    assert len(parent_calls) == 1
    assert parent_calls[0]["media_type"] == "CAROUSEL"
    assert parent_calls[0]["is_ai_generated"] == "true"
    assert res["is_ai_generated"] is True

    ledger = dmm.load_publish_ledger("2026-12-15", manifests_dir=tmp_path)
    assert ledger["units"]["TOM"]["ig_carousel_media_id"] == "MED_CAR_1"
    assert ledger["units"]["TOM"]["ig_carousel_is_ai_generated"] is True


def test_failsafe_strips_is_ai_generated_only_on_code_100_rejection(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: List[Dict[str, str]] = []

    def fake_graph_request(method: str, url: str, params: Dict[str, str], timeout: int = 30) -> Tuple[int, Dict[str, Any]]:
        calls.append(dict(params))
        if "is_ai_generated" in params:
            return 400, {"error": {"code": 100, "message": "(#100) Invalid parameter: is_ai_generated"}}
        return 200, {"id": "CRT_SAFE_RETRY"}

    monkeypatch.setattr(igp, "graph_request", fake_graph_request)
    code, body, applied = igp._create_ig_media_container_with_ai_failsafe(
        "17841400000000001",
        {"media_type": "REELS", "is_ai_generated": "true", "access_token": "TOK"},
        unit="HERO",
        label_context="reels_resumable",
    )
    assert code == 200 and body["id"] == "CRT_SAFE_RETRY"
    assert applied is False
    assert len(calls) == 2
    assert "is_ai_generated" in calls[0]
    assert "is_ai_generated" not in calls[1]
    assert "[IG_AI_LABEL_PARAM_REJECTED]" in capsys.readouterr().out


def test_readback_parsing_and_ledger_merge_preserve_bools() -> None:
    # caption_check readback parses is_ai_generated
    cap = cc.build_canonical_5line_ig_caption("HERO", "", "2026-12-15 verified.")
    captured_urls: List[str] = []

    def fake_get(url: str) -> Dict[str, Any]:
        captured_urls.append(url)
        return {
            "id": "18505829647098316",
            "caption": cap,
            "media_type": "VIDEO",
            "permalink": "https://www.instagram.com/reel/HERO1/",
            "timestamp": "2026-12-15T02:46:30+0000",
            "is_ai_generated": True,
        }

    rb = cc.verify_ig_post_readback_graph_api("HERO", "18505829647098316", "TOK", http_getter=fake_get)
    assert rb["ok"] is True
    assert rb["is_ai_generated"] is True
    assert "is_ai_generated" in captured_urls[0]

    # daily_manifest_manager merge preserves both True and False without overwriting
    base = dmm._empty_ledger("2026-12-15")
    base["units"]["TOM"]["ig_media_id"] = "M1"
    base["units"]["TOM"]["ig_is_ai_generated"] = True
    base["units"]["HERO"]["ig_media_id"] = "M2"
    base["units"]["HERO"]["ig_is_ai_generated"] = False

    inc = dmm._empty_ledger("2026-12-15")
    inc["units"]["KFK"]["ig_carousel_media_id"] = "C1"
    inc["units"]["KFK"]["ig_carousel_is_ai_generated"] = True

    merged = dmm.merge_publish_ledgers(base, inc)
    assert merged["units"]["TOM"]["ig_is_ai_generated"] is True
    assert merged["units"]["HERO"]["ig_is_ai_generated"] is False
    assert merged["units"]["KFK"]["ig_carousel_is_ai_generated"] is True


def test_all_active_publishers_enforce_is_ai_generated_contract() -> None:
    """Static + structural audit across all active publisher modules in cloud_automation, scripts, 1사업부, shorts_automation_hq."""
    required_targets = [
        HQ_ROOT / "cloud_automation" / "ig_deliverables_publisher.py",
        HQ_ROOT / "cloud_automation" / "ig_carousel_publisher.py",
        HQ_ROOT / "cloud_automation" / "cloud_promo_runner.py",
    ]
    optional_mirror_targets = [
        HQ_ROOT / "1사업부" / "cloud_automation" / "ig_carousel_publisher.py",
        HQ_ROOT / "1사업부" / "cloud_automation" / "cloud_promo_runner.py",
        HQ_ROOT / "shorts_automation_hq" / "instagram_graph_api_uploader.py",
    ]
    targets = list(required_targets) + [p for p in optional_mirror_targets if p.is_file()]
    for path in targets:
        assert path.is_file(), f"Missing required IG publisher: {path}"
        src = path.read_text(encoding="utf-8")
        assert '"is_ai_generated": "true"' in src or '["is_ai_generated"] = "true"' in src, f"Missing is_ai_generated=true in {path}"
        assert "[IG_AI_LABEL_PARAM_REJECTED]" in src, f"Missing #100 fail-safe log in {path}"
        # Ensure no carousel child block ever sets is_ai_generated alongside is_carousel_item
        for idx, line in enumerate(src.splitlines()):
            if "is_carousel_item" in line:
                window = "\n".join(src.splitlines()[max(0, idx - 3) : idx + 4])
                assert '"is_ai_generated": "true"' not in window, f"Carousel child contamination near {path}:{idx + 1}"

    # Verify run_ig_recovery_unit_20261212 & run_ig_carousel_unit_safe include is_ai_generated readback
    for sp in (
        HQ_ROOT / "scripts" / "run_ig_recovery_unit_20261212.py",
        HQ_ROOT / "scripts" / "run_ig_carousel_unit_safe.py",
    ):
        if sp.is_file():
            assert "is_ai_generated" in sp.read_text(encoding="utf-8")
