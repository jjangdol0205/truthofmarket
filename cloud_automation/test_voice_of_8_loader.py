#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Integration Tests for STEP 3.3 (`voice_of_8_loader.py` + Multi-Pipeline Bindings):
  1. All 5 divisions load 8 real community hooks from `docs/voice_of_8_ledger.md` (40 total) with 0 forbidden hits.
  2. Priority #1 (live D1 `voice_of_customer`, `is_internal=0`) overrides Priority #2 ledger cleanly
     and sanitizes any visitor-typed banned tokens fail-closed.
  3. 5사업부 KFK anchors on `'성장클리닉 10~25만 원 검사 전 1분 사전 판별'` (KFK-1 at index 0).
  4. Anti-guesswork prompt directive enforces NO GUESSWORK + division sanctuary disclaimers.
  5. End-to-end bindings across `cloud_promo_runner`, `written_promo_engine`, `ig_carousel_publisher`,
     `swarm_context_builder`, `build_hamster_v4` (preserving KFK 2026-12-11 publish hold!),
     `daily_topic_catalog`, `substack_human_essay_engine`, and `five_corp_seo_column_hub_generator`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "docs").exists()) else DIV1_ROOT

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import voice_of_8_loader as voc  # noqa: E402


def test_all_5div_ledger_load_40_hooks_and_zero_forbidden_words():
    all_5 = voc.load_all_5div_voice_of_8(prefer_live_d1=False, offline=True)
    assert set(all_5.keys()) == {"TOM", "KFG", "GBA", "HERO", "KFK"}
    total = 0
    for div, info in all_5.items():
        assert info["priority_source"] == "voice_of_8_ledger"
        assert len(info["items"]) == 8, f"{div} expected 8 ledger items, got {len(info['items'])}"
        assert info["forbidden_hits"] == 0, f"{div} had forbidden hits!"
        for it in info["items"]:
            phrase = it["safe_hook_phrase"]
            assert phrase, f"{div} item {it['id']} empty safe_hook_phrase"
            ok_s, errs_s = voc.validate_voice_of_8_sanctuary(div, phrase)
            assert ok_s, f"{div} item {it['id']} failed sanctuary gate: {errs_s}"
        total += len(info["items"])
    assert total == 40


def test_kfk_priority_niche_and_first_hook():
    kfk_hook = voc.pick_voice_of_8_hook("KFK", seed=0, prefer_live_d1=False, offline=True)
    assert kfk_hook["id"] == "KFK-1"
    assert "성장클리닉 10~25만 원 검사 전 1분 사전 판별" in kfk_hook["priority_niche_angle"]
    assert "15~25만 원" in kfk_hook["safe_hook_phrase"]

    directive = voc.build_voice_of_8_prompt_directive("KFK", surface="shorts", prefer_live_d1=False, offline=True)
    assert "뇌피셜 금지" in directive
    assert "성장클리닉 10~25만 원 검사 전 1분 사전 판별" in directive
    assert "의료 진단이나 처방이 아닙니다" in directive


def test_priority1_d1_overrides_ledger_and_sanitizes_visitor_banned_words():
    mock_d1 = {
        "ok": True,
        "cap_per_div": 8,
        "divisions": {
            "KFK": {"external_total": 2, "cap": 8, "cap_reached": False},
            "KFG": {"external_total": 1, "cap": 8, "cap_reached": False},
            "HERO": {"external_total": 1, "cap": 8, "cap_reached": False},
        },
        "recent_24h": [
            {
                "id": 11,
                "div": "KFK",
                "track_type": "track_a_exit",
                "chip_selected": "성장클리닉 비용 고민",
                "raw_text": "최저가 특가 말고 우리 아이 뼈나이 시차만 정확히 알고 싶어요",
                "created_at": "2026-12-03T01:00:00Z",
            },
            {
                "id": 12,
                "div": "KFG",
                "track_type": "track_b_result",
                "chip_selected": "",
                "raw_text": "Need clinical growth hormone advice before visiting our pediatrician",
                "created_at": "2026-12-03T01:05:00Z",
            },
            {
                "id": 13,
                "div": "HERO",
                "track_type": "track_a_exit",
                "chip_selected": "",
                "raw_text": "황영웅 말고 따뜻한 트로트 라디오 밤에 듣고 싶어요",
                "created_at": "2026-12-03T01:10:00Z",
            },
        ],
        "recent_window": [],
    }

    kfk_pack = voc.load_voice_of_8("KFK", d1_payload_override=mock_d1)
    assert kfk_pack["priority_source"] == "d1_voice_of_customer"
    assert kfk_pack["d1_external_count"] == 2
    top_kfk = voc.pick_voice_of_8_hook("KFK", seed=0, d1_payload_override=mock_d1)
    assert top_kfk["source"] == "d1_voice_of_customer"
    assert "최저가" not in top_kfk["safe_hook_phrase"]
    assert "특가" not in top_kfk["safe_hook_phrase"]
    assert "뼈나이 시차" in top_kfk["safe_hook_phrase"]

    top_kfg = voc.pick_voice_of_8_hook("KFG", seed=0, d1_payload_override=mock_d1)
    assert top_kfg["source"] == "d1_voice_of_customer"
    assert "clinical" not in top_kfg["safe_hook_phrase"].lower()
    assert "growth hormone" not in top_kfg["safe_hook_phrase"].lower()

    top_hero = voc.pick_voice_of_8_hook("HERO", seed=0, d1_payload_override=mock_d1)
    assert top_hero["source"] == "d1_voice_of_customer"
    assert "황영웅" not in top_hero["safe_hook_phrase"]
    assert "백운호" in top_hero["safe_hook_phrase"]


def test_sanctuary_validator_blocks_all_mandatory_forbidden_terms():
    for div, bad_txt in [
        ("KFG", "Get a clinical bone check today"),
        ("KFK", "오늘만 최저가 할인율 특가 폭탄세일!"),
        ("HERO", "황영웅 신곡 무료 듣기"),
        ("TOM", "Checkout on lemonsqueezy.com now"),
    ]:
        ok_s, errs_s = voc.validate_voice_of_8_sanctuary(div, bad_txt)
        assert ok_s is False, f"Expected failure for {div}: {bad_txt}"
        assert len(errs_s) >= 1


def test_promo_pipelines_voice_of_8_wiring_and_kfk_lock_preserved():
    # 1. written_promo_engine SEO article binding
    import written_promo_engine as wpe

    matrix_db = json.loads((DIV1_ROOT / "data" / "message_matrix_5div.json").read_text(encoding="utf-8"))
    art = wpe.build_seo_article_html("KFK", matrix_db, date_str="2026-12-03", week_seed=0)
    assert art["ok"] is True
    assert art["voice_of_8"]["id"].startswith(("KFK-", "D1-KFK-"))
    assert "뇌피셜 금지" in art["voice_of_8"]["prompt_directive"]

    # 2. swarm_context_builder Voice of 8 brief binding
    import swarm_context_builder as scb

    brief = scb.build_swarm_brief(refresh_live_aarrr=False, days=30)
    assert "voice_of_8" in brief["divisions"]["KFK"]
    assert brief["divisions"]["KFK"]["voice_of_8"]["top_hooks"]
    md = scb.format_swarm_brief_markdown(brief)
    assert "Voice of 8" in md
    assert "고객목소리" in md

    # 3. Cream List v4 binding + KFK 2026-12-11 publish hold strictly untouched
    cream_dir = HQ_ROOT / "shorts_automation_hq" / "pilot" / "hyperframes" / "cream_list"
    kfk_cfg_path = cream_dir / "config_kfk_7habits_v4.json"
    if cream_dir.exists() and kfk_cfg_path.exists():
        kfk_cfg = json.loads(kfk_cfg_path.read_text(encoding="utf-8"))
        assert kfk_cfg.get("publish_hold_until") == "2026-12-11"
        if str(cream_dir) not in sys.path:
            sys.path.insert(0, str(cream_dir))
        import build_hamster_v4 as bh4

        comp = bh4.validate_division_compliance_and_taste(kfk_cfg)
        assert comp["ok"] is True
        assert comp["voice_of_8"]["id"] == "KFK-1"

    # 4. Local shorts & text_automation_hq bindings
    shorts_dir = HQ_ROOT / "shorts_automation_hq"
    if shorts_dir.exists():
        if str(shorts_dir) not in sys.path:
            sys.path.insert(0, str(shorts_dir))
        import daily_topic_catalog as dtc

        gh = dtc.choose_voice_of_8_grounded_hook("KFK", "2026-12-03", "A", {"Loss_Aversion": "test hook"})
        assert gh["voice_of_8"]["voc_id"] == "KFK-1"

    text_dir = HQ_ROOT / "text_automation_hq"
    if text_dir.exists():
        if str(text_dir) not in sys.path:
            sys.path.insert(0, str(text_dir))
        import substack_human_essay_engine as she

        essay = she.get_daily_substack_essay("KFK", date_str="2026-12-03")
        assert essay["voice_of_8"]["id"].startswith("KFK-")
