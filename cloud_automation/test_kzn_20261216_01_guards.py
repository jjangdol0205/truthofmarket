#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KZN-20261216-01 (2026-12-16 08:15 KST Supreme Kaizen Council) Regression Guard Suite:
  1. Bluesky `card_direct_tools` clean non-UTM `/tools/` isolation (zero `/go/bsky-card` pollution)
     + TOM/GBA 80:20 & KFG 50:50 workflow ratio check + GBA @fuyuko_money S-class 3 topics.
  2. Exact 8-Key Market Placeholder Lock in `daily_manifest_manager.py`
     (Fail-Closed rejection of `{{SMH_FG_SCORE}}`, `{SMH_FG}`, `{GAP_100K}`).
  3. `daily_manifest_prestager_0715.py` 2026-12-18+ YT description IG `@handle` & duplicate hashtag
     removal + KFG `"3-field (Sex, Age, Height)"` / `30s` alignment (preserving 12/16 A/B Day 3).
  4. Local PC Flow Branch-2 patches (skipped gracefully on GHA when `shorts_automation_hq/` is absent).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsx  # noqa: E402
import daily_manifest_manager as dmm  # noqa: E402


def _load_prestager():
    for cand in (
        REPO_ROOT / "scripts" / "daily_manifest_prestager_0715.py",
        REPO_ROOT.parent / "scripts" / "daily_manifest_prestager_0715.py",
    ):
        if cand.is_file():
            spec = importlib.util.spec_from_file_location("daily_manifest_prestager_0715_kzn", cand)
            assert spec and spec.loader
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    pytest.skip("daily_manifest_prestager_0715.py not present in this checkout")


def test_bluesky_card_direct_tools_isolation_and_gba_fuyuko_topics(tmp_path: Path) -> None:
    expected_urls = {
        "TOM": "https://truthofmarket.com/tools/",
        "KFG": "https://kisfitglobal.com/tools/",
        "GBA": "https://getbreakai.com/jp/tools/",
    }
    assert bsx.DIV_SOCIAL_DIRECT_TOOLS_LINKS == expected_urls

    empty_ledger = {"posts": [], "cooldowns": {}}
    ledger_path = tmp_path / "social_ledger.json"

    for div, url in expected_urls.items():
        spec = bsx.build_social_post_spec(
            div,
            "bsky",
            date_str="2026-12-16",
            week_seed=50,
            bsky_track="card_direct_tools",
            card_out_dir=tmp_path,
            ledger=empty_ledger,
        )
        assert spec["bsky_track"] == "card_direct_tools"
        assert spec["go_slug"] == "tools-direct"
        assert spec["link"] == url
        assert "utm_" not in spec["link"] and "/go/" not in spec["link"]
        if div == "GBA":
            assert "fuyuko" in spec["topic_id"]

        res = bsx.publish_bluesky_post(spec, dry_run=True, ledger_path=ledger_path)
        assert res["ok"] is True
        assert res["bsky_track"] == "card_direct_tools"
        assert res["go_slug"] == "tools-direct"
        assert res["link"] == url
        assert res["embed_preview"]["$type"] == "app.bsky.embed.external"
        assert res["embed_preview"]["external"]["uri"] == url

    # Midday direct-tools slot normalizes ledger tag to `card_direct_tools` and permits 2nd daily direct-tools card
    spec_mid = bsx.build_social_post_spec(
        "TOM",
        "bsky",
        date_str="2026-12-16",
        week_seed=51,
        bsky_track="card_direct_tools_midday",
        card_out_dir=tmp_path,
        ledger=empty_ledger,
    )
    assert spec_mid["bsky_track"] == "card_direct_tools"
    assert spec_mid["bsky_slot_track"] == "card_direct_tools_midday"
    assert spec_mid["link"] == expected_urls["TOM"]

    # Verify all 3 GBA @fuyuko_money S-class topics are present and strictly compliant
    gba_bank = {it["id"]: it for it in bsx.BLUESKY_EVERGREEN_TOPIC_BANK["GBA"]}
    fuyuko_ids = (
        "gba_eg_25_fuyuko_3_35pct_rule",
        "gba_eg_27_fuyuko_65_40_60_crash_switch",
        "gba_eg_28_fuyuko_5man_gap_fixed_vs_rate",
    )
    for fid in fuyuko_ids:
        assert fid in gba_bank, f"Missing GBA @fuyuko_money topic: {fid}"
        combo = f"{gba_bank[fid]['headline']} {gba_bank[fid]['lead']}"
        assert "投資助言ではありません" in combo
        for banned in ("最適", "おすすめ", "推奨", "t.me"):
            assert banned not in combo, f"Banned token {banned!r} in {fid}"


def test_bluesky_workflow_ratio_and_direct_tools_slots() -> None:
    wf_candidates = (
        REPO_ROOT / ".github" / "workflows" / "social-bsky-x-golden.yml",
        REPO_ROOT / "1사업부" / ".github" / "workflows" / "social-bsky-x-golden.yml",
    )
    wf_path = next((p for p in wf_candidates if p.is_file()), None)
    if wf_path is None:
        pytest.skip("social-bsky-x-golden.yml not present in this checkout")
    src = wf_path.read_text(encoding="utf-8")
    assert "card_direct_tools" in src
    assert "card_direct_tools_midday" in src
    assert "MOD5=$((DOY % 5))" in src
    assert "MOD4=$((DOY % 4))" in src


def test_exact_8_key_market_placeholder_lock_fail_closed() -> None:
    assert dmm.ALLOWED_MARKET_PLACEHOLDER_KEYS == (
        "AS_OF_DATE",
        "FG_SCORE",
        "FG_LABEL_EN",
        "FG_LABEL_JA",
        "SMH_PRICE",
        "XLV_PRICE",
        "SGOV_PRICE",
        "SGOV_YIELD",
    )

    valid_txt = (
        "As of {{AS_OF_DATE}}: FG {{FG_SCORE}}/100 ({{FG_LABEL_EN}} / {{FG_LABEL_JA}}), "
        "SMH {{SMH_PRICE}}, XLV {{XLV_PRICE}}, SGOV {{SGOV_PRICE}} ({{SGOV_YIELD}})."
    )
    dmm.assert_allowed_market_placeholders("TOM", valid_txt, surface="yt.description")

    for bad_token in ("{{SMH_FG_SCORE}}", "{SMH_FG}", "{GAP_100K}", "{{UNKNOWN_METRIC}}"):
        with pytest.raises(dmm.ManifestValidationError):
            dmm.assert_allowed_market_placeholders("TOM", f"Today check {bad_token} now.", surface="ig.caption")

    # Also verify hydrate_yt_market_placeholders fails closed even when fetch_live=False
    with pytest.raises(dmm.ManifestValidationError):
        dmm.hydrate_yt_market_placeholders(
            "TOM",
            {"title": "Check {{SMH_FG_SCORE}} #Shorts", "description": "desc", "first_comment": "fc"},
            fetch_live=False,
        )


def test_prestager_1218_yt_desc_hygiene_and_kfg_3field() -> None:
    pm = _load_prestager()

    tom_ig_cap = (
        "2000-2025 historical stress-test: 24 months of SGOV cut recovery time.\n\n"
        "Tap the link in @truthofmarket profile link for the free 2-Page Crisis Summary PDF.\n\n"
        "Educational historical data only; not financial advice.\n\n"
        "#RetirementPlanning #CashBuffer #SGOV"
    )
    yt_tom_18 = pm._build_yt_metadata("TOM", "2026-12-18", "Retired Into a -20% Crash?", tom_ig_cap)
    assert "@truthofmarket" not in yt_tom_18["description"]
    assert "profile link" not in yt_tom_18["description"].lower()
    assert yt_tom_18["description"].count("#RetirementPlanning") == 1
    assert "not financial advice" in yt_tom_18["description"].lower()

    kfg_ig_cap = (
        "Two 10-year-olds at 4'6\" can project 3 inches apart.\n\n"
        "Free 30s check via @kisfitglobal profile link!\n\n"
        "Educational only; not medical advice.\n\n"
        "#ChildGrowth #USCDC"
    )
    yt_kfg_18 = pm._build_yt_metadata("KFG", "2026-12-18", "Before a $300 X-Ray: CDC 2000?", kfg_ig_cap)
    assert "@kisfitglobal" not in yt_kfg_18["description"]
    assert "exact-month" not in yt_kfg_18["description"].lower()
    assert "exact age-in-months" not in yt_kfg_18["first_comment"].lower()
    assert "3-field (Sex, Age, Height)" in yt_kfg_18["description"]
    assert "3-field (Sex, Age, Height)" in yt_kfg_18["first_comment"]
    assert "30s" in yt_kfg_18["description"]

    # 12/16 A/B Day 3 locked behavior preserved verbatim
    yt_kfg_16 = pm._build_yt_metadata("KFG", "2026-12-16", "Before a $300 X-Ray: CDC 2000?", kfg_ig_cap)
    assert "exact-month" in yt_kfg_16["description"]


def test_local_flow_branch2_patches_when_present() -> None:
    hq_root = REPO_ROOT if (REPO_ROOT / "shorts_automation_hq").is_dir() else REPO_ROOT.parent
    bridge_p = hq_root / "shorts_automation_hq" / "hq_cdp_bridge_daemon.py"
    fgen_p = hq_root / "shorts_automation_hq" / "flow_veo31_fast_generator.py"
    runner_p = hq_root / "scripts" / "flow_vault_dawn_runner.py"
    if not (bridge_p.is_file() and fgen_p.is_file() and runner_p.is_file()):
        pytest.skip("Local-only Flow CDP bridge scripts not tracked in this checkout")

    assert "_patient_actual_mode" in bridge_p.read_text(encoding="utf-8")
    fgen_src = fgen_p.read_text(encoding="utf-8")
    assert "flow 에이전트" in fgen_src.lower()
    assert "건너뛰기" in fgen_src
    assert "agentSwitchedOff" in fgen_src
    runner_src = runner_p.read_text(encoding="utf-8")
    assert "workspace_hydrated" in runner_src
    assert 'button[aria-label="설정"]' in runner_src
