#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/test_promo_v3_2_final_go_01_20261220.py
================================================================================
Regression & Fail-Closed Test Suite for [PROMO-V3-2-FINAL-GO-01]:
  1. Permanent v3.2 Hard Gate locks (KFK 46px / TOM 42px locked, zero card boxes/pills/middle-dots,
     <= 880px width, <= 2px centering, Cut 6-only disclaimer, TOM Cut 4 Wave 2 #FAF8F4 2.7s chart,
     permanent W3_KFK_Q002.mp4 clip ban, de_ai_score=0, Zero-Hangul on TOM).
  2. `daily_manifest_manager.py`: v3.2 Fail-Closed validation + frozen KFG/GBA/HERO `ig.enabled=False` & `yt.enabled=False`.
  3. `ig_deliverables_publisher.py` & `yt_deliverables_publisher.py` & `daily_parity_checker.py`:
     frozen divisions cleanly skipped (`SKIPPED_IG_DISABLED`, `SKIPPED_YT_DISABLED`), `--units KFK,TOM` strictly scoped.
  4. `daily_manifest_prestager_0715.py`: legacy pre-v3.2 fallback permanently Fail-Closed blocked for 2026-12-21+.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
SCRIPTS_DIR = HQ_ROOT / "scripts"
for _p in (str(CLOUD_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import daily_manifest_manager as dmm  # noqa: E402
import daily_parity_checker as dpc  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import yt_deliverables_publisher as ytp  # noqa: E402


def _sample_v3_2_kfk_spec() -> Dict[str, Any]:
    return {
        "standard_version": "v3.2",
        "opaque_card_boxes": 0,
        "fake_pill_ctas": 0,
        "middle_dots": 0,
        "locked_body_font_px": 46,
        "observed_all_cuts_body_font_sizes": [46],
        "max_line_width_px": 768,
        "max_lr_diff_px": 1,
        "disclaimer_cuts": [6],
        "de_ai_score": 0,
        "clips_used": ["W3_KFK_Q003.mp4", "W3_KFK_Q007.mp4"],
        "subtitle_lines": ["밤 10시 넘은 아이 방 문틈으로", "우리 아이 6개월 성장 속도 무료 확인"],
    }


def _sample_v3_2_tom_spec() -> Dict[str, Any]:
    return {
        "standard_version": "v3.2",
        "opaque_card_boxes": 0,
        "fake_pill_ctas": 0,
        "middle_dots": 0,
        "locked_body_font_px": 42,
        "observed_all_cuts_body_font_sizes": [42],
        "max_line_width_px": 790,
        "max_lr_diff_px": 1,
        "disclaimer_cuts": [6],
        "de_ai_score": 0,
        "clips_used": ["W3_TOM_Q001.mp4", "W3_TOM_Q002.mp4"],
        "tom_cut4_chart": {
            "duration_sec": 2.7,
            "paper_bg": "#FAF8F4",
            "x_bounds": [110, 970],
            "lr_diff_px": 0,
            "tb_diff_px": 1,
        },
        "subtitle_lines": ["Your 401(k) assumes 7% every year.", "Real bear markets don't."],
    }


def _sample_v3_2_manifest(date_str: str = "2026-12-21") -> Dict[str, Any]:
    def _frozen(sched: str, go_url: str, fb_url: str, handle: str, lang: str) -> Dict[str, Any]:
        return {
            "mp4_r2_url": "",
            "mp4_filename": "",
            "mp4_bytes": 0,
            "source_episode_id": "",
            "ig": {
                "enabled": False,
                "mode": "reels",
                "scheduled_kst": sched,
                "caption": "",
                "skip_reason": "FROZEN_MAINTENANCE_FOCUS_2_BIZ_01",
            },
            "ig_carousel": {"enabled": False, "mode": "carousel", "scheduled_kst": "18:13", "slide_urls": [], "caption": ""},
            "yt": {
                "enabled": False,
                "channel_handle": handle,
                "go_url": go_url,
                "fallback_url": fb_url,
                "category_id": "27",
                "lang": lang,
                "tags": ["Shorts"],
                "containsSyntheticMedia": False,
                "title": "",
                "description": "",
                "first_comment": "",
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
                "skip_reason": "FROZEN_MAINTENANCE_FOCUS_2_BIZ_01",
            },
        }

    return {
        "schema_version": dmm.SCHEMA_VERSION,
        "creative_standard": "v3.2",
        "directive_id": "PROMO-V3-2-FINAL-GO-01",
        "date": date_str,
        "generated_at_kst": f"{date_str} 07:15:00 KST",
        "r2_base_url": "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev",
        "active_units": ["KFK", "TOM"],
        "frozen_units": ["KFG", "GBA", "HERO"],
        "units": {
            "TOM": {
                "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{date_str}/tom_truthofmarket_{date_str}.mp4",
                "mp4_filename": f"tom_truthofmarket_{date_str}.mp4",
                "mp4_bytes": 2870000,
                "source_episode_id": f"tom_v3_2_{date_str}_yt",
                "v3_2_spec": _sample_v3_2_tom_spec(),
                "ig": {
                    "enabled": True,
                    "mode": "reels",
                    "scheduled_kst": "09:13",
                    "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{date_str}_ig/tom_truthofmarket_{date_str}_ig.mp4",
                    "mp4_filename": f"tom_truthofmarket_{date_str}_ig.mp4",
                    "mp4_bytes": 2800000,
                    "source_episode_id": f"tom_v3_2_{date_str}_ig",
                    "is_ai_generated": False,
                    "v3_2_spec": _sample_v3_2_tom_spec(),
                    "caption": (
                        "An age-73 RMD does not pause when stocks sit down 25%.\n\n"
                        "Keeping 24 months of upcoming distributions inside short Treasury bills protects your equity sleeve from forced bear-market sales.\n\n"
                        "How many months of living expenses do you keep outside equities? Share below.\n\n"
                        "Run the free retirement worksheet via @truthofmarket profile link (truthofmarket.com, no login).\n\n"
                        "Educational historical study only, not financial advice.\n\n"
                        "Comment 'check' below for the free 60s retirement stress-test link (sent right away).\n\n"
                        "#RetirementPlanning #CashBuffer #SequenceRisk #TreasuryBills"
                    ),
                },
                "ig_carousel": {"enabled": False, "mode": "carousel", "scheduled_kst": "17:23", "slide_urls": [], "caption": ""},
                "yt": {
                    "enabled": True,
                    "channel_handle": "@TruthOfMarketUS",
                    "go_url": "https://truthofmarket.com/go/yt-b",
                    "fallback_url": "https://truthofmarket.com/?utm_source=youtube&utm_medium=shorts",
                    "category_id": "27",
                    "lang": "en",
                    "tags": ["RetirementPlanning", "CashBuffer", "Shorts"],
                    "containsSyntheticMedia": False,
                    "title": "Your 401(k) assumes 7% every year. Real bear markets don't #Shorts",
                    "description": (
                        "Your 401(k) assumes 7% every year. Real bear markets do not.\n\n"
                        "Parking 24 months of living expenses in short T-Bills stops forced stock sales in a Year-1 drop.\n\n"
                        "Free retirement crash worksheet (no login):\nhttps://truthofmarket.com/go/yt-b\n\n"
                        "Educational historical study only, not financial advice.\n\n"
                        "#Shorts #RetirementPlanning #CashBuffer #SequenceRisk"
                    ),
                    "first_comment": (
                        "Run your free Year-1 crash worksheet here (no login): https://truthofmarket.com/go/yt-b\n\n"
                        "How many months of cash do you hold outside equities? Share below. (Educational study only, not financial advice.)"
                    ),
                    "privacyStatus": "public",
                    "selfDeclaredMadeForKids": False,
                },
            },
            "KFG": _frozen("10:03", "https://kisfitglobal.com/go/yt-b", "https://kisfitglobal.com/", "@kisfitglobal", "en"),
            "GBA": _frozen("10:53", "https://getbreakai.com/go/yt-b", "https://getbreakai.com/jp/", "@GetBreakAI", "ja"),
            "HERO": _frozen("11:43", "https://paradise-hero.com/go/yt", "https://paradise-hero.com/", "@김쌤의영웅라디오", "ko"),
            "KFK": {
                "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{date_str}/kfk_kidsfit_{date_str}.mp4",
                "mp4_filename": f"kfk_kidsfit_{date_str}.mp4",
                "mp4_bytes": 2740000,
                "source_episode_id": f"kfk_v3_2_{date_str}_yt",
                "v3_2_spec": _sample_v3_2_kfk_spec(),
                "ig": {
                    "enabled": True,
                    "mode": "reels",
                    "scheduled_kst": "12:33",
                    "mp4_r2_url": f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{date_str}_ig/kfk_kidsfit_{date_str}_ig.mp4",
                    "mp4_filename": f"kfk_kidsfit_{date_str}_ig.mp4",
                    "mp4_bytes": 2710000,
                    "source_episode_id": f"kfk_v3_2_{date_str}_ig",
                    "is_ai_generated": False,
                    "v3_2_spec": _sample_v3_2_kfk_spec(),
                    "caption": (
                        "아빠 엄마 키 평균 공식은 위아래로 8.5cm나 흔들리는 참고선이에요.\n\n"
                        "같은 학년이어도 생일 달 차이가 커서, 개월 수 기준 백분위부터 확인해 보는 게 훨씬 깔끔합니다.\n\n"
                        "우리 아이는 몇 학년인가요? 댓글로 편하게 남겨 주세요.\n\n"
                        "상업성 영양제 광고 없이 질병관리청 2017 공식 백분위는 @kids_fit1 프로필 링크 (kidsfit.co.kr)에서 1분 만에 무료로 보실 수 있어요.\n\n"
                        "질병관리청 2017 공식 성장도표 기준 비의료 교육 정보입니다.\n\n"
                        "댓글에 '링크' 남겨주시면 질병관리청 2017 무료 1분 예상키 참고를 바로 보내드립니다.\n\n"
                        "#아이키성장 #질병관리청성장도표 #초등키성장"
                    ),
                },
                "ig_carousel": {"enabled": False, "mode": "carousel", "scheduled_kst": "20:47", "slide_urls": [], "caption": ""},
                "yt": {
                    "enabled": True,
                    "channel_handle": "@kidsfit01",
                    "go_url": "https://kidsfit.co.kr/go/yt-b",
                    "fallback_url": "https://kidsfit.co.kr/?utm_source=youtube&utm_medium=shorts",
                    "category_id": "27",
                    "lang": "ko",
                    "tags": ["아이키성장", "질병관리청성장도표", "Shorts"],
                    "containsSyntheticMedia": False,
                    "title": "잠들기 1시간 전 화면만 치워도 아이 밤잠이 달라져요 #Shorts",
                    "description": (
                        "오늘 하루 잰 숫자보다 여섯 달 사이 자란 폭이 훨씬 중요해요.\n\n"
                        "상업성 영양제 광고 없이 질병관리청 2017 공식 백분위 무료 확인:\nhttps://kidsfit.co.kr/go/yt-b\n\n"
                        "질병관리청 2017 공식 성장도표 기준 비의료 교육 정보입니다.\n\n"
                        "#Shorts #아이키성장 #질병관리청성장도표 #초등키성장"
                    ),
                    "first_comment": (
                        "질병관리청 2017 공식 백분위 무료 확인 (광고 0건): https://kidsfit.co.kr/go/yt-b\n\n"
                        "우리 아이는 몇 학년, 몇 cm인가요? 댓글로 기록해 보세요. (질병관리청 2017 기준 비의료 교육 정보입니다.)"
                    ),
                    "privacyStatus": "public",
                    "selfDeclaredMadeForKids": False,
                },
            },
        },
    }


def test_v3_2_hard_gate_blocks_all_7_violations():
    assert phg.validate_v3_2_video_spec("KFK", _sample_v3_2_kfk_spec())[0]
    assert phg.validate_v3_2_video_spec("TOM", _sample_v3_2_tom_spec())[0]

    # 1) Card boxes / fake pills / middle dots
    assert not phg.validate_v3_2_video_spec("KFK", {**_sample_v3_2_kfk_spec(), "opaque_card_boxes": 1})[0]
    assert not phg.validate_v3_2_video_spec("KFK", {**_sample_v3_2_kfk_spec(), "fake_pill_ctas": 1})[0]
    assert not phg.validate_v3_2_video_spec("KFK", {**_sample_v3_2_kfk_spec(), "middle_dots": 1})[0]
    assert not phg.check_v3_2_copy_hard_gate("KFK", "부모 키 · 백분위")[0]
    assert not phg.check_v3_2_copy_hard_gate("TOM", "Bear market — cash buffer")[0]

    # 2) Variable cut font sizes or width > 880
    assert not phg.validate_v3_2_video_spec("KFK", {**_sample_v3_2_kfk_spec(), "observed_all_cuts_body_font_sizes": [43, 46, 50]})[0]
    assert not phg.validate_v3_2_video_spec("TOM", {**_sample_v3_2_tom_spec(), "locked_body_font_px": 36, "observed_all_cuts_body_font_sizes": [36]})[0]
    assert not phg.validate_v3_2_video_spec("TOM", {**_sample_v3_2_tom_spec(), "max_line_width_px": 885})[0]

    # 3) Horizontal drift > 2px
    assert not phg.validate_v3_2_video_spec("KFK", {**_sample_v3_2_kfk_spec(), "max_lr_diff_px": 5})[0]

    # 4) Disclaimers on Cuts 1-5
    assert not phg.validate_v3_2_video_spec("KFK", {**_sample_v3_2_kfk_spec(), "disclaimer_cuts": [1, 2, 3, 4, 5, 6]})[0]

    # 5) TOM Cut 4 Wave 2 chart duration / centering / paper color
    bad_c4 = copy.deepcopy(_sample_v3_2_tom_spec())
    bad_c4["tom_cut4_chart"]["duration_sec"] = 2.1
    assert not phg.validate_v3_2_video_spec("TOM", bad_c4)[0]
    bad_c4_bg = copy.deepcopy(_sample_v3_2_tom_spec())
    bad_c4_bg["tom_cut4_chart"]["paper_bg"] = "#111111"
    assert not phg.validate_v3_2_video_spec("TOM", bad_c4_bg)[0]

    # 6) Permanent clip ban W3_KFK_Q002.mp4
    assert phg.is_flow_clip_permanently_excluded("W3_KFK_Q002.mp4")
    assert not phg.validate_v3_2_video_spec("KFK", {**_sample_v3_2_kfk_spec(), "clips_used": ["W3_KFK_Q002.mp4"]})[0]

    # 7) De-AI nonzero & TOM Hangul leak
    assert not phg.validate_v3_2_video_spec("TOM", {**_sample_v3_2_tom_spec(), "de_ai_score": 5})[0]
    assert not phg.validate_v3_2_video_spec("TOM", {**_sample_v3_2_tom_spec(), "subtitle_lines": ["은퇴 현금흐름"]})[0]


def test_v3_2_manifest_validates_kfk_tom_and_skips_frozen_divisions(tmp_path: Path):
    m = _sample_v3_2_manifest("2026-12-21")
    rep = dmm.validate_manifest_fail_closed(m, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)
    assert rep["ok"] is True
    assert rep["units"]["KFK"]["ig_enabled"] is True and rep["units"]["KFK"]["yt_enabled"] is True
    assert rep["units"]["TOM"]["ig_enabled"] is True and rep["units"]["TOM"]["yt_enabled"] is True
    for frozen_u in ("KFG", "GBA", "HERO"):
        assert rep["units"][frozen_u]["frozen_disabled"] is True
        assert rep["units"][frozen_u]["ig_enabled"] is False
        assert rep["units"][frozen_u]["yt_enabled"] is False

    # Mutating KFK v3.2 YT copy with a middle dot MUST fail closed
    m_bad_dot = copy.deepcopy(m)
    m_bad_dot["units"]["KFK"]["yt"]["description"] += "\n성장 · 기록"
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m_bad_dot, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    # Mutating KFK YT & IG to share the same MP4 URL MUST fail closed
    m_bad_split = copy.deepcopy(m)
    m_bad_split["units"]["KFK"]["ig"]["mp4_r2_url"] = m_bad_split["units"]["KFK"]["mp4_r2_url"]
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m_bad_split, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)


def test_yt_publisher_and_parity_strictly_skip_frozen_units(tmp_path: Path):
    m = _sample_v3_2_manifest("2026-12-21")
    mp = tmp_path / "manifest_2026-12-21.json"
    mp.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")

    # Frozen units return SKIPPED_YT_DISABLED cleanly
    for frozen_u in ("KFG", "GBA", "HERO"):
        r = ytp.publish_yt_unit_from_manifest(frozen_u, m, dry_run=True, check_r2_head=False, manifests_dir=tmp_path)
        assert r["status"] == "SKIPPED_YT_DISABLED"

    # Active focus units pass dry-run
    for active_u in ("KFK", "TOM"):
        r = ytp.publish_yt_unit_from_manifest(active_u, m, dry_run=True, check_r2_head=False, manifests_dir=tmp_path)
        assert r["status"] == "DRY_RUN_PASS"

    # Parity scoped to KFK,TOM never touches frozen units
    now_utc = dt.datetime(2026, 12, 21, 4, 15, tzinfo=dmm.UTC)  # 13:15 KST
    rep = dpc.run_daily_parity_check(
        "2026-12-21",
        dry_run=True,
        manifests_dir=tmp_path,
        check_r2_head=False,
        check_go_links_get=False,
        check_gha_in_flight=False,
        send_alert_email=False,
        now_utc=now_utc,
        units_filter=["KFK", "TOM"],
    )
    assert rep["status"] == "DRY_RUN_PARITY_PASS"
    assert set(rep["remaining_zero_yt"]).issubset({"KFK", "TOM"})
    assert set(rep["remaining_zero_ig"]).issubset({"KFK", "TOM"})
    for frozen_u in ("KFG", "GBA", "HERO"):
        assert frozen_u not in rep["remaining_zero_yt"]
        assert frozen_u not in rep["remaining_zero_ig"]


def test_prestager_blocks_legacy_evergreen_fallback_from_20261221():
    import daily_manifest_prestager_0715 as pre
    with pytest.raises(dmm.ManifestValidationError, match="LEGACY_QUEUE_BLOCKED_V3_2_REQUIRED"):
        pre.run_prestage("2026-12-29", dry_run=True)
