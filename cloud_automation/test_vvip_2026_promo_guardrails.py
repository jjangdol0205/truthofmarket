#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Fail-Closed Regression Tests for 2026 VVIP 1-Year Archive Promo Guardrails.
Verifies all 5 directives without network calls ($0).
"""

from __future__ import annotations

import datetime as dt
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import flagship_longform_producer as flp
import ig_carousel_publisher as icp
import promo_hard_gate as phg
import vvip_2026_promo_guardrails as vvip
import weekly_hill_climber as whc


def test_p0_hyperframes_and_auto_dm_hard_blocked() -> None:
    assert phg.HYPERFRAMES_PERMANENTLY_BANNED is True
    assert phg.AUTO_DM_COMMENT_BAIT_FORBIDDEN is True
    assert phg.STATIC_SLIDE_REEL_FORBIDDEN is True
    assert whc.HYPERFRAMES_PERMANENTLY_BANNED_20261201 is True

    for div, bad_txt in [
        ("KFK", "Hyperframes 자동 템플릿으로 만든 쇼츠"),
        ("TOM", "Generated with HeyGen AI avatar today"),
        ("KFK", "크롬 자동 발행 확장 프로그램으로 올렸습니다"),
        ("KFG", 'Comment "GROWTH" below and we\'ll DM you the link'),
        ("KFK", '댓글로 "성장" 남기면 DM으로 링크 보내드려요'),
        ("GBA", "コメントでリンクを送ります"),
    ]:
        ok, errs = phg.check_promo_hard_gate(div, bad_txt, surface="ig_caption")
        assert not ok, f"Expected hard gate failure for ({div}): {bad_txt}"
        assert errs


def test_p0_youtube_role_separation_8min_vs_shorts_and_community() -> None:
    ok_lf_short, errs_lf = vvip.validate_youtube_role_separation(
        "TOM", "LONGFORM_YPP", 130.0, "Free 60s check at https://truthofmarket.com/go/yt"
    )
    assert not ok_lf_short and any("ypp_longform_under_8min" in e for e in errs_lf)

    ok_lf_pass, errs_lf2 = vvip.validate_youtube_role_separation(
        "HERO", "LONGFORM_YPP", 610.0, "백운호 15분 사연 라디오 https://paradise-hero.com/go/yt"
    )
    assert ok_lf_pass, f"Unexpected errors: {errs_lf2}"

    ok_sh_pass, errs_sh = vvip.validate_youtube_role_separation(
        "GBA", "SHORTS_FUNNEL", 38.0, "新NISA 25年データ確認 https://getbreakai.com/go/yt"
    )
    assert ok_sh_pass, f"Unexpected errors: {errs_sh}"

    ok_comm_pass, errs_c = vvip.validate_youtube_role_separation(
        "KFK", "COMMUNITY_DAILY", 0.0, "우리 아이 취침 시간은 몇 시인가요? https://kidsfit.co.kr/go/yt"
    )
    assert ok_comm_pass, f"Unexpected errors: {errs_c}"

    ok_comm_cpu, errs_c2 = vvip.validate_youtube_role_separation(
        "KFK", "COMMUNITY_DAILY", 30.0, "https://kidsfit.co.kr/go/yt"
    )
    assert not ok_comm_cpu and any("zero_video_encoding" in e for e in errs_c2)


def test_p0_ascii_filename_and_high_ctr_thumbnail_3rules() -> None:
    assert phg.assert_ascii_media_filename("https://kidsfit.co.kr/assets/og/og-share-kfk-result.png")[0] is True
    assert phg.assert_ascii_media_filename("https://kidsfit.co.kr/assets/썸네일_한글.png")[0] is False

    ok_th, meta = vvip.validate_thumbnail_3rules(
        filename_or_path="tom_longform_thumb_1280x720.png",
        width=1280,
        height=720,
        copy_zone_width_ratio=0.64,
        negative_space_ratio=0.35,
        fg_rgb=(248, 250, 252),
        bg_rgb=(15, 30, 24),
    )
    assert ok_th and meta["wcag_contrast"] >= 7.0, meta

    bad_th, bad_meta = vvip.validate_thumbnail_3rules(
        filename_or_path="한글썸네일.png",
        width=1280,
        height=720,
        copy_zone_width_ratio=0.90,
        negative_space_ratio=0.10,
        fg_rgb=(130, 130, 130),
        bg_rgb=(150, 150, 150),
    )
    assert not bad_th and len(bad_meta["errors"]) >= 4

    # Render actual upgraded 3-principle flagship thumbnail to temp ASCII path
    with tempfile.TemporaryDirectory(prefix="dc_thumb_vvip_") as td:
        out_p = Path(td) / "tom_thumb_1280x720.png"
        flp.render_editorial_thumbnail_1280x720("TOM", out_p)
        assert out_p.exists() and out_p.stat().st_size > 15_000


def test_p0_press_style_osmu_anti_copypaste() -> None:
    src = "2000-2025 historical ETF study shows -27.8% vs -50.9% drawdown for SMH x XLV. Check https://truthofmarket.com/go/yt"
    ok_dup, meta_dup = vvip.validate_osmu_native_adaptation("TOM", src, src, "bluesky")
    assert not ok_dup and any("osmu_copypaste_too_similar" in e for e in meta_dup["errors"])

    adapted = (
        "Age 58+ retirees rarely fail from low bull-market gains—they get hurt selling shares during a -50% drawdown. "
        "Our 25-year SMH x XLV study (-27.8% worst drop, 17-mo recovery) lets you test a 24-month SGOV cash buffer in 60s: "
        "https://truthofmarket.com/go/bsky"
    )
    ok_ok, meta_ok = vvip.validate_osmu_native_adaptation("TOM", src, adapted, "bluesky")
    assert ok_ok, meta_ok


def test_p0_ig_2stage_and_meta4_daily_cap_and_static_reel_block() -> None:
    ok_static, errs_s = vvip.validate_ig_2stage_and_meta4(
        div="GBA",
        media_type="REELS",
        is_static_slide_video=True,
        caption="新NISA 25年データ確認 https://getbreakai.com/go/ig",
        media_url="https://pub-r2.example.com/gba_reel_20261205.mp4",
        same_day_count=0,
        same_account_gap_sec=10 * 3600,
        cross_account_gap_sec=60 * 60,
    )
    assert not ok_static and any("static_slide_reel_forbidden" in e for e in errs_s)

    ok_dyn, errs_d = vvip.validate_ig_2stage_and_meta4(
        div="GBA",
        media_type="REELS",
        is_static_slide_video=False,
        caption="新NISAの暴落耐性を25年統計(-27.8% vs -50.9%)で30秒確認 → https://getbreakai.com/go/ig",
        media_url="https://pub-r2.example.com/gba_dynamic_reel_20261205.mp4",
        same_day_count=1,
        same_account_gap_sec=9 * 3600,
        cross_account_gap_sec=55 * 60,
    )
    assert ok_dyn, errs_d

    # Verify ig_carousel_publisher enforces <= 2/day cap on shared promo_history
    now_dt = dt.datetime(2026, 12, 10, 14, 0, tzinfo=icp.KST)
    hist_2 = {
        "ig_cooldown_until": {},
        "ig_last_publish_ts": {"GBA": now_dt.timestamp() - 9 * 3600},
        "uploads": [
            {"div": "GBA", "date": "2026-12-10", "ig_ok": True},
            {"div": "GBA", "date": "2026-12-10", "ig_ok": True},
        ],
    }
    ok_cap, reason_cap = icp._check_meta_rule3_and_rule4_guards("GBA", hist_2, now_ts=now_dt.timestamp())
    assert not ok_cap and "meta_daily_2post_cap_reached" in reason_cap


def test_p1_seasonal_calendar_and_hold_redlist_locks() -> None:
    triggers = vvip.get_active_seasonal_triggers(today=dt.date(2026, 12, 5), window_days=4)
    assert len(triggers) >= 3, f"Expected active December triggers, got {triggers}"
    assert any(t["div"] == "GBA" and t["stage"] == "D-30" for t in triggers)
    assert len(vvip.QUESTION_20_DECOMPOSITION_STAGES) == 20
    assert set(vvip.AEO_VARIANTS_AND_3QUERY_AUDIT.keys()) == {"TOM", "KFG", "GBA", "HERO", "KFK"}
    for div_k, spec in vvip.AEO_VARIANTS_AND_3QUERY_AUDIT.items():
        assert len(spec["chatgpt_3_comparison_queries"]) == 3, div_k

    # HOLD & RED LIST Fail-Closed
    assert not vvip.assert_no_red_list_or_hold_violation("hero_naver_clip_6step_reverse_track", "HERO")[0]
    assert not vvip.assert_no_red_list_or_hold_violation("hero_youtube_shopping_6_7pct", "HERO")[0]
    assert not vvip.assert_no_red_list_or_hold_violation("gba_japan_threads_loop", "GBA")[0]
    assert not vvip.assert_no_red_list_or_hold_violation("kfk_naver_blog_unfreeze", "KFK")[0]
    assert not vvip.assert_no_red_list_or_hold_violation("hyperframes_mass_template_yt", "KFK")[0]
    assert vvip.HARDWARE_GUARDRAILS["max_workers"] == 1
    assert vvip.HARDWARE_GUARDRAILS["ffmpeg_threads"] == 2
