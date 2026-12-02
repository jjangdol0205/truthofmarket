#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Verification Suite for 2026-12-02 Deep Research Promotion P0/P1 Fixes.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

HQ_ROOT = Path(r"D:\드림컴퍼니")
DIV1_DIR = HQ_ROOT / "1사업부"
CLOUD_DIR = DIV1_DIR / "cloud_automation"
MAILING_DIR = HQ_ROOT / "mailing_crm_hq"
DIV3_SCRIPTS = HQ_ROOT / "3사업부" / "scripts"

for p in (str(CLOUD_DIR), str(MAILING_DIR), str(DIV3_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import weekly_hill_climber as whc  # noqa: E402
import cloud_promo_runner as cpr  # noqa: E402
import written_promo_engine as wpe  # noqa: E402
import pinterest_global_v5_publisher as pgv5  # noqa: E402
import bluesky_x_official_publisher as bsx  # noqa: E402
import hq_mailing_dispatcher as hmd  # noqa: E402


def test_p0_3_weekly_hill_climber_posix_path_safe():
    # Pass raw Windows-backslash string inside PurePosixPath check (simulates Ubuntu Linux runner receiving D:\...)
    res = whc.assert_rsi_write_allowed(Path(r"D:\드림컴퍼니\1사업부\data\topic_hook_weights.json"))
    assert str(res).replace("\\", "/").endswith("/data/topic_hook_weights.json")
    whc.run_governance_sanctuary_unit_tests()


def test_p0_2a_cloud_promo_runner_anti_repetition_and_kfk_pdf():
    assert cpr.DIV_CONFIGS["KFK"]["sample_pdf"] == "https://kidsfit.co.kr/assets/downloads/kfk_sample_2p.pdf"
    matrix_db = {
        "divisions": {
            "KFG": {
                "matrix": [
                    {"id": "KFG_A", "stage": 1, "hook_type": "loss", "weight": 2.0, "hook_line": "A", "slide_script_body": "A", "cta": "A", "utm_content": "a"},
                    {"id": "KFG_B", "stage": 1, "hook_type": "self", "weight": 1.0, "hook_line": "B", "slide_script_body": "B", "cta": "B", "utm_content": "b"},
                ]
            }
        }
    }
    weights_db = {"divisions": {"KFG": {"hook_weights": {"loss": 2.0, "self": 1.0}}}, "quotas": {"exploration_quota": 0.0}}
    cell_first, mode1 = cpr.select_hill_climbed_cell_80_20(matrix_db, "KFG", "2026-12-02", 0, weights_db, None, recent_matrix_ids=[])
    assert cell_first and cell_first["id"] == "KFG_A"
    # Passing KFG_A as recently uploaded MUST rotate to KFG_B instead of repeating KFG_A!
    cell_next, mode2 = cpr.select_hill_climbed_cell_80_20(matrix_db, "KFG", "2026-12-02", 0, weights_db, None, recent_matrix_ids=["KFG_A"])
    assert cell_next and cell_next["id"] == "KFG_B"


def test_p0_4_written_promo_engine_existing_roots_and_pseo_indexnow():
    tom_roots = wpe.DIV_WEB_CONFIG["TOM"]["local_roots"]
    assert any(p.exists() for p in tom_roots), f"No existing TOM root: {tom_roots}"
    umap = wpe.build_5div_indexnow_url_map()
    total_urls = sum(len(v) for v in umap.values())
    assert total_urls >= 55, f"Expected pSEO URLs in IndexNow batch, got {total_urls}"


def test_p0_5_pinterest_and_bluesky_daily_rotation():
    for div in ("KFG", "TOM", "GBA"):
        tids = {pgv5.build_global_pin_spec(div, date_str="2026-12-02", variant_idx=i)["topic_id"] for i in range(4)}
        assert len(tids) == 4, f"Pinterest {div} must have >= 4 distinct variants, got {tids}"
    # Bluesky/X uses day-of-year (tm_yday) rather than ISO week
    bsx_src = (CLOUD_DIR / "bluesky_x_official_publisher.py").read_text(encoding="utf-8")
    assert "tm_yday" in bsx_src
    assert "isocalendar().week" not in bsx_src


def test_p0_6_brevo_soft_bounce_dummy_filter_and_7day_refund():
    assert hmd.is_dummy_or_blocked_recipient("audit-check-20261123@example.invalid") is True
    assert hmd.is_dummy_or_blocked_recipient("anything@foo.invalid") is True
    assert hmd.is_dummy_or_blocked_recipient("smoke_test@gmail.com") is True
    assert hmd.is_dummy_or_blocked_recipient("real.parent2026@gmail.com") is False

    p3_txt = (MAILING_DIR / "phase3_retention_delivery_engine.py").read_text(encoding="utf-8")
    assert "14-Day Refund" not in p3_txt
    assert "14日間返金" not in p3_txt
    assert "14일 안심 환불" not in p3_txt


def test_p0_7_and_p1_3_gba_llms_clean_and_kfg_no_clinical():
    import gba_jp_auto_promotion_engine as gba_eng  # noqa: E402
    gba_eng.update_dual_llms_txt()
    for p in (HQ_ROOT / "3사업부" / "llms.txt", HQ_ROOT / "3사업부" / "jp" / "llms.txt"):
        txt = p.read_text(encoding="utf-8")
        assert "/jp/guides/" in txt
        assert "14-Day" not in txt
        assert "14日間" not in txt
        for bad in ("aapl-", "msft-", "googl-", "amzn-", "pltr-", "avgo-"):
            assert bad not in txt.lower()

    hub_txt = (HQ_ROOT / "text_automation_hq" / "five_corp_seo_column_hub_generator.py").read_text(encoding="utf-8")
    kfg_section = hub_txt.split('"KFG": [', 1)[1][:3500]
    assert not re.search(r"\bclinical\b", kfg_section, re.I)

    plan_txt = (HQ_ROOT / "data" / "hq_5div_weekly_monthly_plan.json").read_text(encoding="utf-8")
    for bad in ("296100", "골드 VIP", "lemonsqueezy", "AF7865143"):
        assert bad not in plan_txt

    cfg_txt = (HQ_ROOT / "shorts_automation_hq" / "config_5div_schedule.json").read_text(encoding="utf-8")
    assert "두뇌발달" not in cfg_txt
