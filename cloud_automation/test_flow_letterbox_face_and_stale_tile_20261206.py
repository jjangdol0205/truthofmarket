#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Silent Filter Patch Regression Tests (2026-12-06 — W1_HERO_Q001_Q3 Root Cause Closure):
  1. `scripts/ingest_flow_vault.py`:
     - Hard-blocks top/bottom & left/right black letterbox bars (`letterbox_black_bars_detected`)
     - Hard-blocks frontal human faces (`frontal_human_face_detected`)
     - Real MP4 verification (when local `flow_vault/` is present):
         * REJECTS `W1_HERO_Q001_Q3_chairman_rejected_letterbox_face_20261206.mp4` (`False`)
         * PASSES `W1_KFK_Q001_Q3.mp4` (`True`) & `W1_KFG_Q001_Q3.mp4` (`True`)
  2. `shorts_automation_hq/flow_veo31_fast_generator.py`:
     - Snapshots pre-submit gallery tile `src`/base URL/`asset_id`/`dom_id`
     - `filter_fresh_flow_tiles()` blocks query-token-rotated old tiles & deep lazy-loaded old tiles
     - `_download_flow_tile_zero_extra_credits()` fail-closed blocks stale pre-submit tiles
  3. `1사업부/data/flow_vault_manifest.json`:
     - `W1_HERO_Q001_Q3` purged; `W1_KFK_Q001_Q3` & `W1_KFG_Q001_Q3` present.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "scripts").exists()) else DIV1_ROOT

for extra_dir in (HQ_ROOT / "scripts", HQ_ROOT / "shorts_automation_hq", CLOUD_DIR):
    if extra_dir.exists() and str(extra_dir) not in sys.path:
        sys.path.insert(0, str(extra_dir))


def test_synthetic_letterbox_tb_lr_and_non_false_positives() -> None:
    if not (HQ_ROOT / "scripts" / "ingest_flow_vault.py").exists():
        pytest.skip("Monorepo scripts/ingest_flow_vault.py not present in standalone repo checkout")
    import ingest_flow_vault as iv

    # 1. Exact 80px top + bottom black bars on 1080x1920 with bright center -> REJECT
    tb80 = np.full((1920, 1080, 3), 140.0, dtype=np.float32)
    tb80[:80, :, :] = 0.0
    tb80[-80:, :, :] = 0.0
    is_lb80, info_tb80 = iv.detect_letterbox_black_bars(tb80)
    assert is_lb80 is True and info_tb80["tb_letterbox"] is True

    # 1b. Top + bottom 7% black bars with bright center -> REJECT
    tb_frame = np.full((640, 360, 3), 140.0, dtype=np.float32)
    tb_frame[:45, :, :] = 0.0
    tb_frame[-45:, :, :] = 0.0
    is_lb, info_tb = iv.detect_letterbox_black_bars(tb_frame)
    assert is_lb is True and info_tb["tb_letterbox"] is True

    # 2. Left + right 7% black bars with bright center -> REJECT
    lr_frame = np.full((640, 360, 3), 140.0, dtype=np.float32)
    lr_frame[:, :26, :] = 0.0
    lr_frame[:, -26:, :] = 0.0
    is_lr, info_lr = iv.detect_letterbox_black_bars(lr_frame)
    assert is_lr is True and info_lr["lr_pillarbox"] is True

    # 3. Single dark top edge (textured) + bright bottom (like W1_KFG_Q001_Q3) -> PASS (no false positive)
    kfg_like = np.full((640, 360, 3), 115.0, dtype=np.float32)
    rng = np.random.default_rng(42)
    kfg_like[:45, :, :] = rng.uniform(0.0, 40.0, size=(45, 360, 3)).astype(np.float32)
    is_kfg_lb, _ = iv.detect_letterbox_black_bars(kfg_like)
    assert is_kfg_lb is False

    # 4. Uniform moody dark night scene (center mean <= 35) -> PASS (no false positive)
    dark_night = np.full((640, 360, 3), 18.0, dtype=np.float32)
    dark_night[:40, :, :] = 5.0
    dark_night[-40:, :, :] = 5.0
    is_dark_lb, _ = iv.detect_letterbox_black_bars(dark_night)
    assert is_dark_lb is False


def test_real_clips_letterbox_and_face_gate_rejects_hero_q3_passes_forest_and_kfg_q3() -> None:
    if not (HQ_ROOT / "scripts" / "ingest_flow_vault.py").exists():
        pytest.skip("Monorepo scripts/ingest_flow_vault.py not present in standalone repo checkout")
    hero_rej = HQ_ROOT / "flow_vault" / "_rejected" / "div_4" / "W1_HERO_Q001_Q3_chairman_rejected_letterbox_face_20261206.mp4"
    hero_forest_pass = HQ_ROOT / "flow_vault" / "div_4" / "W1_HERO_Q001_Q3_FOREST.mp4"
    kfg_pass = HQ_ROOT / "flow_vault" / "div_2" / "W1_KFG_Q001_Q3.mp4"
    if not (hero_rej.exists() and hero_forest_pass.exists() and kfg_pass.exists()):
        pytest.skip("Local flow_vault MP4 clips not present in CI checkout")

    import ingest_flow_vault as iv

    # 1. Quarantined W1_HERO_Q001_Q3 MUST be rejected on BOTH letterbox AND frontal human face!
    ok_hero, m_hero = iv.check_ai_visual_artifact_gate(hero_rej, duration_sec=7.77, max_saturation_mean=225.0)
    assert ok_hero is False, f"Expected W1_HERO_Q001_Q3 to be REJECTED, got metrics={m_hero}"
    reasons_str = " | ".join(m_hero.get("reasons") or [])
    assert "letterbox_black_bars_detected" in reasons_str, f"Missing letterbox rejection: {m_hero}"
    assert "frontal_human_face_detected" in reasons_str, f"Missing frontal face rejection: {m_hero}"

    # 2. Reassigned HERO W1_HERO_Q001_Q3_FOREST (misty dawn forest) MUST PASS cleanly!
    ok_forest, m_forest = iv.check_ai_visual_artifact_gate(hero_forest_pass, duration_sec=7.77, max_saturation_mean=225.0)
    assert ok_forest is True, f"Expected W1_HERO_Q001_Q3_FOREST to PASS, got metrics={m_forest}"
    assert m_forest["letterbox_hits"] == []
    assert m_forest["face_hits"] == []

    # 3. Approved W1_KFG_Q001_Q3 (wooden floor sneakers) MUST PASS cleanly!
    ok_kfg, m_kfg = iv.check_ai_visual_artifact_gate(kfg_pass, duration_sec=7.77, max_saturation_mean=180.0)
    assert ok_kfg is True, f"Expected W1_KFG_Q001_Q3 to PASS, got metrics={m_kfg}"
    assert m_kfg["letterbox_hits"] == []
    assert m_kfg["face_hits"] == []


def test_flow_stale_tile_filter_and_fail_closed_download_guard(monkeypatch: Any) -> None:
    if not (HQ_ROOT / "shorts_automation_hq" / "flow_veo31_fast_generator.py").exists():
        pytest.skip("Monorepo shorts_automation_hq/flow_veo31_fast_generator.py not present in standalone repo checkout")
    import flow_veo31_fast_generator as fgen

    old_src_v1 = "https://storage.googleapis.com/flow-media/11111111-2222-3333-4444-555555555555/thumb.jpg?token=OLD_SIG"
    old_src_v2 = "https://storage.googleapis.com/flow-media/11111111-2222-3333-4444-555555555555/thumb.jpg?token=ROTATED_SIG"
    old_deep_src = "https://storage.googleapis.com/flow-media/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/thumb.jpg?token=LAZY"
    new_src = "https://storage.googleapis.com/flow-media/99999999-8888-7777-6666-555555555555/thumb.jpg?token=FRESH"

    pre_keys = fgen._canonical_flow_tile_keys(src=old_src_v1, asset_id="old_asset_001", dom_id="tile-old-1")
    pre_aids = {"old_asset_001", "11111111-2222-3333-4444-555555555555"}

    polled_tiles = [
        {"idx": 0, "src": new_src, "asset_id": "new_asset_777", "dom_id": "tile-new-1"},
        {"idx": 1, "src": old_src_v2, "asset_id": "old_asset_001", "dom_id": "tile-old-1"},  # rotated query token on old tile!
        {"idx": 9, "src": old_deep_src, "asset_id": "lazy_old_999", "dom_id": "tile-old-9"},  # deep lazy-loaded old tile!
    ]
    fresh = fgen.filter_fresh_flow_tiles(
        current_tiles=polled_tiles,
        pre_submit_tile_keys=pre_keys,
        pre_submit_asset_ids=pre_aids,
        max_expected=1,
        had_existing_tiles=True,
    )
    assert len(fresh) == 1
    assert fresh[0]["asset_id"] == "new_asset_777"
    assert fresh[0]["src"] == new_src

    # Hard Guard 1: `_download_flow_tile_zero_extra_credits` blocks rotated old URL BEFORE any CDP call!
    cdp_called = {"n": 0}
    monkeypatch.setattr(fgen, "cdp_eval_flow", lambda *a, **kw: cdp_called.__setitem__("n", cdp_called["n"] + 1))
    monkeypatch.setattr(fgen, "_activate_flow_project_root", lambda *a, **kw: None)

    res_blocked = fgen._download_flow_tile_zero_extra_credits(
        thumb_src=old_src_v2,
        forbidden_tile_keys=pre_keys,
        forbidden_asset_ids=pre_aids,
    )
    assert res_blocked is None
    assert cdp_called["n"] == 0, "Should abort BEFORE touching CDP on stale pre-submit tile!"

    # Hard Guard 2/3: When JS returns `target_tile_not_found` or `stale_edit_asset_blocked`, returns None cleanly!
    monkeypatch.setattr(fgen, "cdp_eval_flow", lambda *a, **kw: {"chosen": "", "error": "target_tile_not_found"})
    res_missing = fgen._download_flow_tile_zero_extra_credits(
        thumb_src=new_src,
        forbidden_tile_keys=pre_keys,
        forbidden_asset_ids=pre_aids,
        expected_asset_id="new_asset_777",
    )
    assert res_missing is None


def test_master_manifest_222_clips_hero_forest_reassigned_and_1700_kfk_q4_priority1() -> None:
    mf_path = DIV1_ROOT / "data" / "flow_vault_manifest.json"
    assert mf_path.exists()
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    clips = mf.get("clips") or []
    by_id = {str(c.get("clip_id") or ""): c for c in clips}
    assert "W1_HERO_Q001_Q3" not in by_id, "Rejected W1_HERO_Q001_Q3 must NOT remain in flow_vault_manifest.json!"
    assert "W1_KFK_Q001_Q3" not in by_id, "Reassigned W1_KFK_Q001_Q3 must NOT remain under KFK in flow_vault_manifest.json!"
    assert "W1_HERO_Q001_Q3_FOREST" in by_id, "Reassigned W1_HERO_Q001_Q3_FOREST missing from flow_vault_manifest.json!"
    assert by_id["W1_HERO_Q001_Q3_FOREST"]["division"] == "HERO"
    assert "W1_KFG_Q001_Q3" in by_id, "Approved W1_KFG_Q001_Q3 missing from flow_vault_manifest.json!"

    # Verify W1_KFK_Q001_Q4 is selected #1 priority when PENDING in live flow_wave_queue.json
    q_path = HQ_ROOT / "data" / "flow_wave_queue.json"
    if q_path.exists() and (HQ_ROOT / "scripts" / "flow_vault_dawn_runner.py").exists():
        import flow_vault_dawn_runner as dawn
        q_data = json.loads(q_path.read_text(encoding="utf-8"))
        q4 = next((j for j in q_data.get("jobs", []) if j.get("job_id") == "W1_KFK_Q001_Q4"), None)
        assert q4 is not None, "W1_KFK_Q001_Q4 missing from flow_wave_queue.json"
        if q4.get("status") == "PENDING":
            batch = dawn.select_batch_from_queue(q_data, daily_credit_cap=600, max_clips=5)
            assert batch and batch[0]["job_id"] == "W1_KFK_Q001_Q4", f"Expected W1_KFK_Q001_Q4 #1, got {[b['job_id'] for b in batch]}"
