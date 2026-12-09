#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Regression Tests for Standing Directive #73 (2026-12-09):
  1. Zero-TTS Age-Segmented 3-Preset Pacing (`KFK`/`KFG` 13.5~15.0s · 72px; `GBA`/`TOM` 20.0~23.0s · 4 cuts x 4.5~5.5s · 88~96px; `HERO` 18.0~21.0s · 96px · 0 web UI)
  2. Verified `-14 LUFS` BGM/SFX & HERO Chorus Audio Assets (`cloud_automation/assets/{bgm,sfx}/`) + `0.35s` fade-in / `0.80s` fade-out
  3. Soft Gradient Scrim Editorial Overlay (`overlay_style == 'soft_scrim_drop_shadow'`, `has_thick_ai_box == False`, 1 core numeric accent) + HERO non-occlusion (`max_y <= 340`, `CTA x=60..930, y=1260..1560`)
  4. Playwright 2.0~2.5s Continuous Scroll helper (`scroll_d73_free_to_paid_preview`) + `finally: browser.close()` OOM guard
  5. 200-View Breakthrough Sequel Prioritization (promotes fresh Part-2 angle, blocks 3s hook-only duplicate clone)
  6. TOM KST 48h Automatic Catch-Up Window (prevents GHA queue-dropped 5-day silence while preserving default MWF discipline)
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import real_ui_mobile_recorder as ruim  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))


def test_d73_age_presets_and_zero_tts_timeline_plans() -> None:
    # 1. 3040 Parents (KFK / KFG): 13.5~15.0s, 72px, brisk cuts + uninterrupted 2.4s Free->Paid scroll cut
    for div in ("KFK", "KFG"):
        pr = zv.D73_AGE_PRESETS[div]
        assert 13.5 <= pr["target_dur_sec"] <= 15.0
        assert pr["font_px"] == 72
        plan = zv.build_d73_notts_timeline_plan(div, has_flow_clip=True, has_real_ui=True)
        tot = round(sum(s["dur_sec"] for s in plan), 2)
        assert 13.5 <= tot <= 15.0
        ui_cuts = [s for s in plan if s["uses_web_ui"]]
        assert len(ui_cuts) >= 1 and ui_cuts[0]["dur_sec"] >= 2.0

    # 2. 5070 Finance (GBA / TOM): NO hyper-compression! 20.0~23.0s, strictly 4 cuts x 4.5~5.5s, 88~96px
    for div in ("GBA", "TOM"):
        pr = zv.D73_AGE_PRESETS[div]
        assert 20.0 <= pr["target_dur_sec"] <= 23.0
        assert 88 <= pr["font_px"] <= 96
        plan = zv.build_d73_notts_timeline_plan(div, has_flow_clip=True, has_real_ui=True)
        assert len(plan) == 4
        assert all(4.5 <= s["dur_sec"] <= 5.5 for s in plan), f"{div} cut durations out of 4.5~5.5s: {plan}"
        tot = round(sum(s["dur_sec"] for s in plan), 2)
        assert 20.0 <= tot <= 23.0
        assert plan[1]["uses_web_ui"] is True and plan[1]["kind"] == "hybrid_ui_on_flow"

    # 3. 6070 Senior Story (HERO): 18.0~21.0s, 96px, ZERO web UI anywhere!
    pr_h = zv.D73_AGE_PRESETS["HERO"]
    assert 18.0 <= pr_h["target_dur_sec"] <= 21.0
    assert pr_h["font_px"] == 96
    hero_plan = zv.build_d73_notts_timeline_plan("HERO", has_flow_clip=True, has_real_ui=True)
    assert all(s["uses_web_ui"] is False for s in hero_plan)
    assert 18.0 <= round(sum(s["dur_sec"] for s in hero_plan), 2) <= 21.0


def test_d73_audio_kit_assets_and_notts_builder(tmp_path: Path) -> None:
    manifest_p = zv.BGM_DIR / "audio_kit_manifest.json"
    assert manifest_p.is_file(), f"Missing audio kit manifest: {manifest_p}"
    data = json.loads(manifest_p.read_text(encoding="utf-8"))
    assert data["target_lufs"] == -14.0
    assert data["fade_in_sec"] == 0.35 and data["fade_out_sec"] == 0.8
    for key in ("parents_3040_bgm", "finance_5070_bgm", "hero_chorus_climax"):
        entry = data["assets"][key]
        assert -16.5 <= float(entry["lufs"]) <= -12.0, f"{key} LUFS out of target range: {entry}"
        assert (CLOUD_DIR / "assets" / entry["path"]).is_file()

    # Build actual 14s KFK audio track (ZERO edge-tts!) and verify LUFS + fade specs
    out_m4a, meta = zv.build_d73_notts_audio_track("KFK", 14.0, tmp_path / "kfk_14s.m4a")
    assert out_m4a.is_file() and out_m4a.stat().st_size > 20_000
    assert meta["tts_used"] is False
    assert meta["fade_in_sec"] == 0.35 and meta["fade_out_sec"] == 0.80
    assert -16.5 <= float(meta["measured_lufs"]) <= -12.0


def test_d73_soft_scrim_overlay_and_hero_portrait_non_occlusion(tmp_path: Path) -> None:
    # TOM hook: soft scrim, As of YYYY-MM-DD, 'real cash' -> '24-Month T-Bill Buffer'
    tom_ov = zv.render_d73_soft_scrim_overlay_png(
        "TOM", "en", "Hold real cash for 24 months outside stocks",
        tmp_path / "tom_d73_hook.png", stage="hook",
        hook_copy="60 vs 65 Retirement Withdrawal Break-Even",
        smh_fg_meta={"score": 7.6, "as_of_date": "2026-12-08"},
    )
    assert tom_ov["overlay_style"] == "soft_scrim_drop_shadow"
    assert tom_ov["has_thick_ai_box"] is False
    assert tom_ov["all_boxes_in_safe_zone"] is True
    assert "24-Month T-Bill Buffer" in " ".join(tom_ov["subtitle_lines"])
    assert "real cash" not in " ".join(tom_ov["subtitle_lines"]).lower()
    # Zero tofu glyph check on English CTA strings (Windows Segoe UI lacks ①/②)
    for en_div in ("TOM", "KFG"):
        l1, l2 = zv.D73_CTA_2STEP_BY_DIV[en_div]
        assert "①" not in l1 and "②" not in l1 and "□" not in l1 and "□" not in l2

    # HERO hook & CTA: strict portrait non-occlusion (hook <=340, CTA x=60..930 y=1260..1560, 0 overlap)
    h_hook = zv.render_d73_soft_scrim_overlay_png(
        "HERO", "ko", "어머니 내 어머니 이제 울지 마세요",
        tmp_path / "hero_d73_hook.png", stage="hook",
        hook_copy="밤늦도록 재봉틀 돌리시던 어머니의 봄날",
    )
    assert h_hook["all_boxes_in_safe_zone"] is True
    assert h_hook["hook_box"][1] >= 140 and h_hook["hook_box"][3] <= 340

    h_cta = zv.render_d73_soft_scrim_overlay_png(
        "HERO", "ko", "어머니의 봄날이 오늘 피어납니다",
        tmp_path / "hero_d73_cta.png", stage="cta",
    )
    assert h_cta["all_boxes_in_safe_zone"] is True
    assert h_cta["cta_subtitle_overlap"] is False
    cb = h_cta["cta_box"]
    sb = h_cta["subtitle_box"]
    assert 60 <= cb[0] and cb[2] <= 930 and 1260 <= cb[1] and cb[3] <= 1560
    assert 1220 <= sb[1] and sb[3] <= cb[1]


def test_d73_playwright_continuous_scroll_and_oom_cleanup_contract() -> None:
    assert 2000 <= ruim.D73_CONTINUOUS_SCROLL_DURATION_MS <= 2500

    class _FakeScrollPage:
        def __init__(self) -> None:
            self.called_args = None

        def evaluate(self, script: str, arg: dict) -> dict:
            self.called_args = arg
            return {"startY": arg["startY"], "endY": arg["startY"] + arg["deltaY"], "durationMs": arg["durationMs"], "scrolledPx": arg["deltaY"]}

    fp = _FakeScrollPage()
    res = ruim.scroll_d73_free_to_paid_preview(fp, start_y=120, delta_y=540, duration_ms=2200)
    assert res["ok"] is True and res["durationMs"] == 2200 and res["scrolledPx"] == 540

    # Verify strict `finally:` browser.close() OOM cleanup exists in real_ui_mobile_recorder.py
    src = (CLOUD_DIR / "real_ui_mobile_recorder.py").read_text(encoding="utf-8")
    assert "finally:" in src and "browser.close()" in src


def test_d73_200view_sequel_priority_and_anti_clone_guard() -> None:
    metrics_db = {
        "posts": [
            {
                "div": "KFK",
                "topic_id": "kfk_bone_age_part1",
                "title": "초3 뼈나이 1년 빠르면 최종키 4cm 역전 신호",
                "script": "우리 아이 뼈나이가 실제 나이보다 빠르면 성장판 닫힘이 앞당겨집니다.",
                "views_24h": 340,
            }
        ]
    }
    pool = [
        {
            "topic_id": "kfk_backpack_weight",
            "title": "초등 책가방 무게 체중 10% 넘으면 자세 무너진다",
            "script": "무거운 책가방이 어깨와 척추 성장 리듬에 주는 영향.",
        },
        {
            # Hook-only clone (same body!) -> MUST NOT be promoted!
            "topic_id": "kfk_bone_age_clone",
            "title": "잠깐! 초3 뼈나이 1년 빠르면 최종키 4cm 역전 신호",
            "script": "우리 아이 뼈나이가 실제 나이보다 빠르면 성장판 닫힘이 앞당겨집니다.",
        },
        {
            # Distinct Part-2 opposite/deep-dive sequel in same bone-age family -> MUST be promoted to index 0!
            "topic_id": "kfk_bone_age_late_bloomer_part2",
            "title": "반대로 뼈나이 1년 느린 아이, 중학교 역전 골든타임 조건",
            "script": "성장판 여유가 남은 늦깎이 아이에게 밤 9시 수면과 단백질 타이밍이 결정적인 이유를 짚어봅니다.",
        },
    ]
    ordered = cpr.prioritize_200view_sequel_candidates("KFK", pool, metrics_db=metrics_db)
    assert ordered[0]["topic_id"] == "kfk_bone_age_late_bloomer_part2"
    assert ordered[0].get("sequel_priority") is True
    assert all(not c.get("sequel_priority") for c in ordered if c["topic_id"] == "kfk_bone_age_clone")


def test_d73_tom_48h_kst_catchup_window() -> None:
    # Wednesday KST -> normal MWF allow
    wed_kst = dt.datetime(2026, 12, 9, 21, 30, tzinfo=KST)
    ok_w, r_w = phg.is_tom_scheduled_publish_window(wed_kst, slot_id="SLOT_B")
    assert ok_w is True and r_w == "ok"

    # Thursday KST with NO last_tom_upload_kst -> preserves legacy MWF skip
    thu_kst = dt.datetime(2026, 12, 10, 21, 30, tzinfo=KST)
    ok_t_def, _ = phg.is_tom_scheduled_publish_window(thu_kst, slot_id="SLOT_B")
    assert ok_t_def is False

    # Thursday KST when last TOM upload was >= 48h ago (GHA cron dropped Wednesday!) -> automatic 48h KST catch-up!
    last_mon = dt.datetime(2026, 12, 7, 19, 30, tzinfo=KST)
    ok_t_cu, r_t_cu = phg.is_tom_scheduled_publish_window(thu_kst, slot_id="SLOT_B", last_tom_upload_kst=last_mon)
    assert ok_t_cu is True and "directive73_tom_48h_kst_catchup" in r_t_cu

    # Thursday KST when last TOM upload was only 24h ago -> NO catch-up spam!
    last_wed = dt.datetime(2026, 12, 9, 21, 30, tzinfo=KST)
    ok_t_recent, _ = phg.is_tom_scheduled_publish_window(thu_kst, slot_id="SLOT_B", last_tom_upload_kst=last_wed)
    assert ok_t_recent is False
