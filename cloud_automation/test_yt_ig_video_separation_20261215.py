#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression test suite for 2026-12-15 Phase 1: YT/IG Video Separation + is_ai_generated=true + 07:15 Idempotency.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any, Dict

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
SCRIPTS_DIR = HQ_ROOT / "scripts"
for p in (str(CLOUD_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402


def test_resolve_ig_mp4_priority_order() -> None:
    u1 = {
        "mp4_r2_url": "https://r2.example/yt.mp4",
        "ig_mp4_r2_url": "https://r2.example/ig_top.mp4",
        "ig": {"mp4_r2_url": "https://r2.example/ig_nested.mp4"},
    }
    assert igp.resolve_ig_reel_mp4_url(u1) == "https://r2.example/ig_nested.mp4"
    assert dmm.resolve_ig_mp4_r2_url(u1) == "https://r2.example/ig_nested.mp4"

    u2 = {
        "mp4_r2_url": "https://r2.example/yt.mp4",
        "ig_mp4_r2_url": "https://r2.example/ig_top.mp4",
        "ig": {},
    }
    assert igp.resolve_ig_reel_mp4_url(u2) == "https://r2.example/ig_top.mp4"
    assert dmm.resolve_ig_mp4_r2_url(u2) == "https://r2.example/ig_top.mp4"

    u3 = {"mp4_r2_url": "https://r2.example/yt_legacy.mp4", "ig": {}}
    assert igp.resolve_ig_reel_mp4_url(u3) == "https://r2.example/yt_legacy.mp4"
    assert dmm.resolve_ig_mp4_r2_url(u3) == "https://r2.example/yt_legacy.mp4"


def _make_valid_manifest(target_date: str, *, include_ig_split: bool, duplicate_ig_url: bool = False) -> Dict[str, Any]:
    units: Dict[str, Any] = {}
    caps = {
        "TOM": "US retirement sequence risk matters.\n\nKeep 24 months of spending outside equities.\n\nEducational only, not financial advice.\n\n#Retirement",
        "KFG": "US CDC 2000 percentile tracks real growth.\n\nCheck exact age in months.\n\nNot medical advice.\n\n#ChildGrowth",
        "GBA": "新NISAの出口は安全資産比率で決まります。\n\n生活費24ヶ月分を守りましょう。\n\n※投資助言ではありません。\n\n#新NISA",
        "HERO": "매주 금요일 저녁 6시(18:00) 백운호의 사랑방 본방송 안내\n\n마음을 노래하는 AI 가상 트로트 가수 백운호 (白雲湖) 창작 라디오\n\n※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다.\n\n#백운호",
        "KFK": "질병관리청 2017 공식 성장도표 기준입니다.\n\n비의료 교육 정보이며 영양제 광고 0건입니다.\n\n#아이키성장",
    }
    go_urls = {
        "TOM": "https://truthofmarket.com/go/yt-b",
        "KFG": "https://kisfitglobal.com/go/yt-b",
        "GBA": "https://getbreakai.com/go/yt-b",
        "HERO": "https://paradise-hero.com/go/yt",
        "KFK": "https://kidsfit.co.kr/go/yt-b",
    }
    for div in dmm.REQUIRED_UNITS:
        yt_url = f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{target_date}/{div.lower()}_{target_date}.mp4"
        ig_blk: Dict[str, Any] = {
            "mode": "reels",
            "scheduled_kst": "09:13",
            "caption": caps[div],
        }
        if include_ig_split:
            ig_blk["mp4_r2_url"] = (
                yt_url
                if duplicate_ig_url
                else f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{target_date}_ig/{div.lower()}_{target_date}_ig.mp4"
            )
            ig_blk["source_episode_id"] = f"{div.lower()}_ig_ep_unique"
            ig_blk["is_ai_generated"] = True
        units[div] = {
            "mp4_r2_url": yt_url,
            "mp4_filename": f"{div.lower()}_{target_date}.mp4",
            "mp4_bytes": 5_000_000,
            "source_episode_id": f"{div.lower()}_yt_ep_unique",
            "ig": ig_blk,
            "yt": {
                "enabled": True,
                "channel_handle": "@test",
                "title": f"{div} test title #Shorts",
                "description": f"{caps[div]}\n\n{go_urls[div]}\n\n#Shorts",
                "first_comment": f"{caps[div]} {go_urls[div]}",
                "go_url": go_urls[div],
                "fallback_url": go_urls[div],
                "category_id": "27",
                "lang": "ko" if div in ("HERO", "KFK") else ("ja" if div == "GBA" else "en"),
                "tags": ["Shorts"],
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": (div == "HERO"),
            },
        }
    return {
        "schema_version": dmm.SCHEMA_VERSION,
        "date": target_date,
        "generated_at_kst": f"{target_date} 07:15:00 KST",
        "r2_base_url": "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev",
        "units": units,
    }


def test_permanent_20261217_plus_fail_closed_yt_ig_separation() -> None:
    # 2026-12-17 without ig.mp4_r2_url MUST FAIL-CLOSED
    m_missing = _make_valid_manifest("2026-12-17", include_ig_split=False)
    with pytest.raises(dmm.ManifestValidationError, match="Permanent YT/IG split required"):
        dmm.validate_manifest_fail_closed(m_missing, check_r2_head=False, check_go_links_get=False)

    # 2026-12-17 with identical ig.mp4_r2_url == yt mp4_r2_url MUST FAIL-CLOSED
    m_dup = _make_valid_manifest("2026-12-17", include_ig_split=True, duplicate_ig_url=True)
    with pytest.raises(dmm.ManifestValidationError, match="YT/IG separation violation"):
        dmm.validate_manifest_fail_closed(m_dup, check_r2_head=False, check_go_links_get=False)

    # 2026-12-17 with distinct ig.mp4_r2_url MUST PASS and report yt_ig_separated=True
    m_ok = _make_valid_manifest("2026-12-17", include_ig_split=True, duplicate_ig_url=False)
    rep = dmm.validate_manifest_fail_closed(m_ok, check_r2_head=False, check_go_links_get=False)
    assert rep["ok"] is True
    for div in dmm.REQUIRED_UNITS:
        assert rep["units"][div]["yt_ig_separated"] is True
        assert rep["units"][div]["ig_mp4_r2_url"] != rep["units"][div]["mp4_r2_url"]


def test_legacy_20261215_manifest_without_ig_mp4_remains_backward_compatible() -> None:
    m_legacy = _make_valid_manifest("2026-12-15", include_ig_split=False)
    rep = dmm.validate_manifest_fail_closed(m_legacy, check_r2_head=False, check_go_links_get=False)
    assert rep["ok"] is True
    assert rep["units"]["TOM"]["yt_ig_separated"] is False


def test_20261216_prestager_preserves_yt_variant_c_and_separates_ig_reels() -> None:
    if not (HQ_ROOT / "deliverables" / "ab_hooks" / "manifest_ab_hooks.json").is_file():
        pytest.skip("Workspace deliverables not present in isolated CI repo")
    import daily_manifest_prestager_0715 as pre  # noqa: E402

    manifest, yt_mp4s, ig_mp4s = pre.build_manifest_with_split_mp4s("2026-12-16")
    rep = dmm.validate_manifest_fail_closed(manifest, check_r2_head=False, check_go_links_get=False)
    assert rep["ok"] is True
    assert len(yt_mp4s) == 5 and len(ig_mp4s) == 5
    for div in pre.DIV_ORDER:
        u = manifest["units"][div]
        # YT MUST preserve locked A/B Day 3 Variant C
        assert "_ab_hook_C_" in u["source_episode_id"], f"[{div}] YT lost A/B Variant C: {u['source_episode_id']}"
        # IG MUST be strictly separate from YT
        assert u["ig"]["mp4_r2_url"].endswith(f"_2026-12-16_ig.mp4")
        assert "/reels_2026-12-16_ig/" in u["ig"]["mp4_r2_url"]
        assert u["ig"]["mp4_r2_url"] != u["mp4_r2_url"]
        assert u["ig"]["source_episode_id"] != u["source_episode_id"]
        assert u["ig"]["is_ai_generated"] is True
        assert yt_mp4s[div].resolve() != ig_mp4s[div].resolve()
        assert igp.resolve_ig_reel_mp4_url(u) == u["ig"]["mp4_r2_url"]


def test_prestager_idempotency_preserves_already_staged_20261216(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    if not (HQ_ROOT / "scripts" / "daily_manifest_prestager_0715.py").is_file():
        pytest.skip("Prestager script not present")
    import daily_manifest_prestager_0715 as pre  # noqa: E402

    staged_manifest = _make_valid_manifest("2026-12-16", include_ig_split=True)
    m_path = tmp_path / "manifest_2026-12-16.json"
    m_path.write_text(json.dumps(staged_manifest, ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(dmm, "get_manifest_path", lambda _d, manifests_dir=None: m_path)
    monkeypatch.setattr(dmm, "validate_manifest_fail_closed", lambda *a, **k: {"ok": True})

    res = pre.run_prestage("2026-12-16", dry_run=False)
    assert res["ok"] is True
    assert res["status"] == "ALREADY_STAGED_AND_VERIFIED_IDEMPOTENT"
