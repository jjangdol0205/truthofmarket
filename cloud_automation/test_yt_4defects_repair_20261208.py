#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Verification & Regression Suite for 2026-12-08 20:00 KST
YouTube Shorts 4 Major Conversion Defect Repairs:
  1. Post-Publish Comment Sweep (`backfill_missing_yt_first_comments` Shorts interactive 1/2 + Studio 1-tap pin URL)
  2. Permanent Ban on Duplicate External CC Upload over Burn-in Subtitles (`captions.insert` Fail-Closed)
  3. Single `topic_id` Atomic Binding (KFG Morning-vs-Bedtime graphic & comment lock; zero 9:30 PM / dry lips drift)
  4. HERO Dynamic `{song_title}` + 2-Link Compression + Semantic Story-to-Clip Asset Matching + `taste >= 85` Cutoff
"""

from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloud_promo_runner as cpr
import promo_hard_gate as phg
import real_ui_mobile_recorder as rui
import reels_frame_spec as rfs
import topic_bundle_guard as tbg


def test_repair1_post_publish_comment_sweep_and_studio_pin() -> None:
    assert cpr.YT_SHORTS_ENGAGEMENT_COMMENT_ENABLED is True

    # HERO song-locked Short comment
    c_hero = tbg.build_post_publish_short_first_comment(
        "HERO", "hero_mv_yeonga", "밤늦도록 재봉틀 돌리며 교복 다려주시던 엄마의 어깨, 백운호 〈백운호 연가〉"
    )
    assert "〈백운호 연가〉" in c_hero and "어머니의 봄날" not in c_hero
    assert "http://" not in c_hero and "https://" not in c_hero

    # KFG Morning-vs-Bedtime locked Short comment (ZERO dry lips/mouth open!)
    c_kfg = tbg.build_post_publish_short_first_comment(
        "KFG", "KFG_S2_MORNING", "Kids Measure Half an Inch Shorter by Bedtime #Shorts"
    )
    assert "Morning" in c_kfg and "Night" in c_kfg
    assert "dry lips" not in c_kfg.lower() and "mouth open" not in c_kfg.lower()
    assert "http://" not in c_kfg and "https://" not in c_kfg

    # GBA High-Dividend locked Short comment (Zero-Hangul!)
    c_gba = tbg.build_post_publish_short_first_comment(
        "GBA", "GBA_S1_DIV", "利回り10%の高配当ファンドで元本が減る老後の算数 #Shorts"
    )
    assert "高配当" in c_gba and not re.search(r"[\uAC00-\uD7A3]", c_gba)

    # KFK Bone-Age locked Short comment
    c_kfk = tbg.build_post_publish_short_first_comment(
        "KFK", "KFK_S2_BONE", "초3 때 반에서 제일 크던 아이가 왜 중학교 가면 갑자기 역전될까요? #Shorts"
    )
    assert "뼈나이" in c_kfk and "입술" not in c_kfk


def test_repair2_duplicate_external_cc_hard_blocked_over_burnin() -> None:
    assert phg.YT_SHORTS_EXTERNAL_CC_UPLOAD_ENABLED is False

    sample_srt = "1\n00:00:00,100 --> 00:00:02,500\nSGOV 3.32% vs 0.01% broker sweep.\n"
    sample_cmt = "How many months of SGOV do you keep? Free check: https://truthofmarket.com/go/yt"
    fut_iso = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    # MUST FAIL if caller attempts external CC upload (`upload_srt=True`) over Burn-in Shorts!
    ok_dup, errs_dup = phg.check_youtube_release_3gates(
        "TOM", sample_srt, sample_cmt, publish_at_iso=fut_iso,
        require_publish_at=True, upload_srt=True, has_burnin_subtitles=True,
    )
    assert not ok_dup and any("duplicate_external_cc_over_burnin" in e for e in errs_dup), errs_dup

    # MUST PASS when Burn-in is active and external CC upload is OFF (`upload_srt=False`)!
    ok_clean, errs_clean = phg.check_youtube_release_3gates(
        "TOM", sample_srt, sample_cmt, publish_at_iso=fut_iso,
        require_publish_at=True, upload_srt=False, has_burnin_subtitles=True,
    )
    assert ok_clean, errs_clean

    # `upload_youtube_short_v3` itself must refuse `upload_srt=True` when `has_burnin_subtitles=True`
    res = cpr.upload_youtube_short_v3(
        "TOM", Path("dummy.mp4"), "Idle Cash 0.01% vs 3.32% #Shorts", "desc", sample_srt, sample_cmt,
        upload_srt=True, has_burnin_subtitles=True,
    )
    assert not res["ok"] and "blocked_by_duplicate_cc_gate" in res, res


def test_repair3_single_topic_id_lock_kfg_morning_bedtime_and_hero_dynamic_song() -> None:
    # 1) KFG Morning-vs-Bedtime graphic MUST be `0.5 in` (NEVER `9:30 PM` sleep!)
    fm = rui.extract_topic_focus_metric(
        "KFG",
        "Kids Measure Half an Inch Shorter by Bedtime #Shorts",
        "Gravity compresses spinal discs all day so measure barefoot within 30 min of waking.",
    )
    assert fm["hero_metric"] == "0.5 in" and "Morning vs Bedtime" in fm["sub_label"], fm
    assert "9:30" not in str(fm), fm

    # 2) Fail-Closed validator MUST catch KFG graphic/comment mismatch
    ok_bad, errs_bad = tbg.validate_atomic_topic_bundle(
        div="KFG",
        topic_id="KFG_S2_MORNING",
        title="Kids Measure Half an Inch Shorter by Bedtime #Shorts",
        focus_metric={"hero_metric": "9:30 PM", "sub_label": "Deep Sleep Growth Window", "context_line": ""},
        desc="Morning check: dry lips or mouth open?",
        comment_question="Morning check: dry lips/mouth open?",
    )
    assert not ok_bad
    assert any("TOPIC_GRAPHIC_MISMATCH" in e for e in errs_bad), errs_bad
    assert any("TOPIC_COMMENT_MISMATCH" in e for e in errs_bad), errs_bad

    # 3) HERO dynamic `{song_title}` + 2-link compression (ZERO hardcoded `어머니의 봄날`!)
    song = {"song_id": "baek_woon_ho_yeonga", "title": "백운호 연가"}
    sl = {"slice_id": "chorus2", "label": "엔딩 클라이맥스 무대", "cues": [[0.0, 4.0, "쉬어 가세요 내 사람아", "넓은 품 안에서"]]}
    hero_copy = cpr.build_hero_3step_flywheel_copy(
        song=song,
        sl=sl,
        opener_chosen="밤늦도록 재봉틀 돌리며 교복 다려주시던 엄마의 어깨",
        either_or_q="",
        utm_yt="https://paradise-hero.com/go/yt-a",
        utm_ig="https://paradise-hero.com/go/ig",
        disclosure_footer="\n※ 마음을 노래하는 AI 가상 트로트 가수 백운호 (白雲湖)\n",
    )
    desc = hero_copy["desc"]
    assert "〈백운호 연가〉" in desc and "어머니의 봄날" not in desc, desc
    urls = re.findall(r"https?://\S+", desc)
    assert len(urls) == 2, f"Expected strictly 2 HERO links, got {urls}"
    ok_h, errs_h = tbg.validate_atomic_topic_bundle(
        div="HERO", topic_id="hero_mv_yeonga", title="밤늦도록 재봉틀 〈백운호 연가〉",
        focus_metric={"hero_metric": "〈백운호 연가〉", "sub_label": "", "context_line": ""},
        desc=desc, comment_question=hero_copy["comment_question"], song_title="백운호 연가",
    )
    assert ok_h, errs_h

    # 4) HERO semantic asset matching picks warm mother/home clip over harbor clip!
    manifest = {
        "clips": [
            {"clip_id": "W1_HERO_HARBOR", "division": "HERO", "aspect_ratio": "9:16", "used_count": 0, "stage": 1, "hook_type": "loss", "theme_tag": "harbor_lantern_night_father"},
            {"clip_id": "W1_HERO_MOTHER", "division": "HERO", "aspect_ratio": "9:16", "used_count": 0, "stage": 1, "hook_type": "loss", "theme_tag": "warm_home_mother_kitchen_family"},
        ]
    }
    picked = cpr.select_flow_vault_clip(
        manifest, div="HERO", stage=1, hook_type="loss",
        story_text="밤늦도록 재봉틀 돌리며 교복 다려주시던 엄마의 어깨",
    )
    assert picked is not None and picked["clip_id"] == "W1_HERO_MOTHER", picked

    # 5) Taste < 85 (HERO 63 / KFG 75) blocked by reels_frame_spec
    for bad_score in (63, 75, 84):
        chk = rfs.validate_reels_frame_spec("KFG", [(60, 250, 960, 1500)], 0.10, "Kids measure 0.5 in shorter", bad_score)
        assert not chk["ok"] and any("TASTE_BELOW_85" in e for e in chk["errors"])


if __name__ == "__main__":
    for fn in (
        test_repair1_post_publish_comment_sweep_and_studio_pin,
        test_repair2_duplicate_external_cc_hard_blocked_over_burnin,
        test_repair3_single_topic_id_lock_kfg_morning_bedtime_and_hero_dynamic_song,
    ):
        fn()
        print(f"  [PASS] {fn.__name__}")
    print("YT_4DEFECTS_REPAIR_TESTS: 3/3 PASS")
