#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression test suite (2026-12-16 Chairman Urgent Directive):
  1) `daily_parity_checker.py` IG Reels self-heal MUST use `ig.mp4_r2_url` (`reels_YYYY-MM-DD_ig/*`)
     and `is_ai_generated=True`, NEVER falling back to YouTube `mp4_r2_url`.
  2) `daily_manifest_manager.py` Fail-Closed HERO consecutive-day song & clip dedup guard (2026-12-18+),
     including same-day YT/IG song & clip non-overlap and mandatory explicit metadata.
  3) `ab_winner_queue_reorder.py` preserves 12/16 YT A/B Day 3 & 12/18 14:00 KST adjudication while
     guaranteeing 0 consecutive-day HERO song/clip collisions across all 3 possible HERO A/B winners.
  4) `daily_manifest_prestager_0715.py` builds 12/17 -> 12/18 -> 12/19 -> 12/20 sequential manifests
     with dynamic HERO song titles and 0 consecutive-day song/clip collisions (YT & IG).
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
SCRIPTS_DIR = HQ_ROOT / "scripts"
for p in (str(CLOUD_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import ab_winner_queue_reorder as qmod  # noqa: E402
import daily_manifest_manager as dmm  # noqa: E402
import daily_parity_checker as dpc  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402


def _make_manifest(
    target_date: str,
    *,
    hero_yt_song: str = "hometown_first_train",
    hero_yt_clips: List[str] = None,
    hero_ig_song: str = "blooming_camellia",
    hero_ig_clips: List[str] = None,
    include_hero_meta: bool = True,
) -> Dict[str, Any]:
    if hero_yt_clips is None:
        hero_yt_clips = ["hero_06_HERO_AB01_LOSS_A.mp4", "hero_07_HERO_AB04_CURIOSITY_B.mp4"]
    if hero_ig_clips is None:
        hero_ig_clips = ["hero_04_dawn_radio_tea.mp4", "hero_04_HERO_AB07_PATTERN_A.mp4"]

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

    units: Dict[str, Any] = {}
    for div in dmm.REQUIRED_UNITS:
        yt_url = f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{target_date}/{div.lower()}_{target_date}.mp4"
        ig_url = f"https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/reels_{target_date}_ig/{div.lower()}_{target_date}_ig.mp4"
        ig_blk: Dict[str, Any] = {
            "mode": "reels",
            "scheduled_kst": "09:13",
            "mp4_r2_url": ig_url,
            "mp4_filename": f"{div.lower()}_{target_date}_ig.mp4",
            "mp4_bytes": 6_000_000,
            "source_episode_id": f"{div.lower()}_ig_{target_date}",
            "is_ai_generated": True,
            "caption": caps[div],
        }
        entry: Dict[str, Any] = {
            "mp4_r2_url": yt_url,
            "mp4_filename": f"{div.lower()}_{target_date}.mp4",
            "mp4_bytes": 5_000_000,
            "source_episode_id": f"{div.lower()}_yt_{target_date}",
            "ig": ig_blk,
            "yt": {
                "enabled": True,
                "channel_handle": "@test",
                "title": f"{div} test title {target_date} #Shorts",
                "description": f"{caps[div]}\n\n{go_urls[div]}\n\n#Shorts",
                "first_comment": f"{caps[div]} {go_urls[div]}",
                "go_url": go_urls[div],
                "fallback_url": go_urls[div],
                "category_id": "10" if div == "HERO" else "27",
                "lang": "ko" if div in ("HERO", "KFK") else ("ja" if div == "GBA" else "en"),
                "tags": ["Shorts"],
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": (div == "HERO"),
            },
        }
        if div == "HERO" and include_hero_meta:
            entry["song_id"] = hero_yt_song
            entry["song_title"] = dmm.HERO_SONG_ID_TO_TITLE.get(hero_yt_song, hero_yt_song)
            entry["clip_ids"] = list(hero_yt_clips)
            ig_blk["song_id"] = hero_ig_song
            ig_blk["song_title"] = dmm.HERO_SONG_ID_TO_TITLE.get(hero_ig_song, hero_ig_song)
            ig_blk["clip_ids"] = list(hero_ig_clips)
        units[div] = entry

    return {
        "schema_version": dmm.SCHEMA_VERSION,
        "date": target_date,
        "generated_at_kst": f"{target_date} 07:15:00 KST",
        "r2_base_url": "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev",
        "units": units,
    }


def test_parity_checker_ig_recovery_uses_separated_ig_mp4_url_and_ai_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    m16 = _make_manifest("2026-12-16")
    (tmp_path / "manifest_2026-12-16.json").write_text(json.dumps(m16, ensure_ascii=False), encoding="utf-8")

    # Mark YT 5/5 PUBLISHED and TOM/KFG IG PUBLISHED, leave GBA IG PENDING
    ledger = dmm._empty_ledger("2026-12-16")
    for u in dmm.REQUIRED_UNITS:
        ledger["units"][u]["yt_status"] = "PUBLISHED"
        ledger["units"][u]["yt_video_id"] = f"vid_{u}"
    for u in ("TOM", "KFG"):
        ledger["units"][u]["ig_status"] = "PUBLISHED"
        ledger["units"][u]["ig_media_id"] = f"ig_{u}"
        ledger["units"][u]["ig_published_at_utc"] = "2026-12-16T00:00:00Z"
    ledger["last_ig_publish_utc"] = "2026-12-16T00:00:00Z"
    ledger["last_ig_publish_unit"] = "KFG"
    dmm.save_publish_ledger("2026-12-16", ledger, manifests_dir=tmp_path)

    captured: Dict[str, Any] = {}

    def _fake_publish_reel(unit, caption, **kwargs):
        captured["unit"] = unit
        captured["mp4_url_override"] = kwargs.get("mp4_url_override")
        captured["is_ai_generated"] = kwargs.get("is_ai_generated")
        dmm.record_ig_publish("2026-12-16", unit, "ig_recovered_gba", manifests_dir=tmp_path, is_ai_generated=True)
        return {"unit": unit, "status": "PUBLISHED", "media_id": "ig_recovered_gba"}

    monkeypatch.setattr(igp, "publish_reel_unit", _fake_publish_reel)
    monkeypatch.setattr(dpc, "_backfill_live_ig_if_present", lambda d, m, miss, md, nu, ages, errs: miss)

    rep = dpc.run_daily_parity_check(
        "2026-12-16",
        dry_run=False,
        manifests_dir=tmp_path,
        check_r2_head=False,
        check_go_links_get=False,
        check_gha_in_flight=False,
        send_alert_email=False,
        now_utc=dt.datetime(2026, 12, 16, 4, 15, 0, tzinfo=dmm.UTC),
    )
    assert rep["ok"] is True
    assert captured["unit"] == "GBA"
    assert captured["mp4_url_override"] == m16["units"]["GBA"]["ig"]["mp4_r2_url"]
    assert "/reels_2026-12-16_ig/" in captured["mp4_url_override"]
    assert captured["mp4_url_override"] != m16["units"]["GBA"]["mp4_r2_url"]
    assert captured["is_ai_generated"] is True


def test_dmm_hero_consecutive_song_and_clip_fail_closed_from_20261218(tmp_path: Path) -> None:
    m17 = _make_manifest(
        "2026-12-17",
        hero_yt_song="harbor_light",
        hero_yt_clips=["hero_03_snowy_bus_stop.mp4", "hero_04_dawn_radio_tea.mp4"],
        hero_ig_song="baek_woon_ho_yeonga",
        hero_ig_clips=["hero_02_sunset_river.mp4", "hero_03_HERO_AB05_SELF_A.mp4"],
    )
    (tmp_path / "manifest_2026-12-17.json").write_text(json.dumps(m17, ensure_ascii=False), encoding="utf-8")

    # 1) Same YT song as D-1 -> FAIL-CLOSED
    m18_same_yt_song = _make_manifest(
        "2026-12-18",
        hero_yt_song="harbor_light",
        hero_yt_clips=["hero_06_HERO_AB01_LOSS_A.mp4", "hero_07_HERO_AB04_CURIOSITY_B.mp4"],
        hero_ig_song="blooming_camellia",
        hero_ig_clips=["hero_04_HERO_AB07_PATTERN_A.mp4", "hero_05_HERO_AB09_PROOF_A.mp4"],
    )
    with pytest.raises(dmm.ManifestValidationError, match="Consecutive-day YT song repeat blocked"):
        dmm.validate_manifest_fail_closed(m18_same_yt_song, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    # 2) Different YT song, overlapping YT clip with D-1 -> FAIL-CLOSED
    m18_same_yt_clip = _make_manifest(
        "2026-12-18",
        hero_yt_song="hometown_first_train",
        hero_yt_clips=["hero_04_dawn_radio_tea.mp4", "hero_06_HERO_AB01_LOSS_A.mp4"],
        hero_ig_song="blooming_camellia",
        hero_ig_clips=["hero_04_HERO_AB07_PATTERN_A.mp4", "hero_05_HERO_AB09_PROOF_A.mp4"],
    )
    with pytest.raises(dmm.ManifestValidationError, match="Consecutive-day YT clip repeat blocked"):
        dmm.validate_manifest_fail_closed(m18_same_yt_clip, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    # 3) Same IG song as D-1 -> FAIL-CLOSED
    m18_same_ig_song = _make_manifest(
        "2026-12-18",
        hero_yt_song="hometown_first_train",
        hero_yt_clips=["hero_06_HERO_AB01_LOSS_A.mp4", "hero_07_HERO_AB04_CURIOSITY_B.mp4"],
        hero_ig_song="baek_woon_ho_yeonga",
        hero_ig_clips=["hero_04_HERO_AB07_PATTERN_A.mp4", "hero_05_HERO_AB09_PROOF_A.mp4"],
    )
    with pytest.raises(dmm.ManifestValidationError, match="Consecutive-day IG song repeat blocked"):
        dmm.validate_manifest_fail_closed(m18_same_ig_song, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    # 4) Same IG clip as D-1 -> FAIL-CLOSED
    m18_same_ig_clip = _make_manifest(
        "2026-12-18",
        hero_yt_song="hometown_first_train",
        hero_yt_clips=["hero_06_HERO_AB01_LOSS_A.mp4", "hero_07_HERO_AB04_CURIOSITY_B.mp4"],
        hero_ig_song="blooming_camellia",
        hero_ig_clips=["hero_03_HERO_AB05_SELF_A.mp4", "hero_05_HERO_AB09_PROOF_A.mp4"],
    )
    with pytest.raises(dmm.ManifestValidationError, match="Consecutive-day IG clip repeat blocked"):
        dmm.validate_manifest_fail_closed(m18_same_ig_clip, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    # 5) Same-day YT vs IG song or clip collision -> FAIL-CLOSED
    m18_same_day_song = _make_manifest(
        "2026-12-18",
        hero_yt_song="hometown_first_train",
        hero_yt_clips=["hero_06_HERO_AB01_LOSS_A.mp4", "hero_07_HERO_AB04_CURIOSITY_B.mp4"],
        hero_ig_song="hometown_first_train",
        hero_ig_clips=["hero_04_HERO_AB07_PATTERN_A.mp4", "hero_05_HERO_AB09_PROOF_A.mp4"],
    )
    with pytest.raises(dmm.ManifestValidationError, match="Same-day YT/IG song repeat blocked"):
        dmm.validate_manifest_fail_closed(m18_same_day_song, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    m18_same_day_clip = _make_manifest(
        "2026-12-18",
        hero_yt_song="hometown_first_train",
        hero_yt_clips=["hero_06_HERO_AB01_LOSS_A.mp4", "hero_07_HERO_AB04_CURIOSITY_B.mp4"],
        hero_ig_song="blooming_camellia",
        hero_ig_clips=["hero_07_HERO_AB04_CURIOSITY_B.mp4", "hero_05_HERO_AB09_PROOF_A.mp4"],
    )
    with pytest.raises(dmm.ManifestValidationError, match="Same-day YT/IG clip repeat blocked"):
        dmm.validate_manifest_fail_closed(m18_same_day_clip, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    # 6) Missing explicit clip_ids on 2026-12-18+ -> FAIL-CLOSED (cannot bypass!)
    m18_no_meta = _make_manifest("2026-12-18", include_hero_meta=False)
    with pytest.raises(dmm.ManifestValidationError, match="requires non-empty HERO YT"):
        dmm.validate_manifest_fail_closed(m18_no_meta, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)

    # 7) Completely disjoint D-1 -> D songs and clips -> PASS
    m18_clean = _make_manifest(
        "2026-12-18",
        hero_yt_song="hometown_first_train",
        hero_yt_clips=["hero_06_HERO_AB01_LOSS_A.mp4", "hero_07_HERO_AB04_CURIOSITY_B.mp4"],
        hero_ig_song="blooming_camellia",
        hero_ig_clips=["hero_04_HERO_AB07_PATTERN_A.mp4", "hero_05_HERO_AB09_PROOF_A.mp4"],
    )
    rep = dmm.validate_manifest_fail_closed(m18_clean, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)
    assert rep["ok"] is True
    assert rep["hero_consecutive_dedup"]["enforced"] is True
    assert rep["hero_consecutive_dedup"]["prev_manifest_checked"] is True
    assert rep["hero_consecutive_dedup"]["ok"] is True


def test_dmm_preserves_locked_20261216_ab_day3_and_legacy_manifests(tmp_path: Path) -> None:
    m15 = _make_manifest(
        "2026-12-15",
        hero_yt_song="mothers_spring",
        hero_yt_clips=["hero_03_HERO_AB05_SELF_A.mp4", "hero_01_mother_sewing.mp4"],
        hero_ig_song="mothers_spring",
        hero_ig_clips=["hero_03_HERO_AB05_SELF_A.mp4", "hero_01_mother_sewing.mp4"],
    )
    (tmp_path / "manifest_2026-12-15.json").write_text(json.dumps(m15, ensure_ascii=False), encoding="utf-8")

    m16 = _make_manifest(
        "2026-12-16",
        hero_yt_song="mothers_spring",
        hero_yt_clips=["hero_04_dawn_radio_tea.mp4", "hero_01_mother_sewing.mp4"],
        hero_ig_song="golden_sunset_of_life",
        hero_ig_clips=["hero_01_HERO_Q01.mp4", "hero_02_HERO_AB03_CURIOSITY_A.mp4"],
    )
    rep = dmm.validate_manifest_fail_closed(m16, check_r2_head=False, check_go_links_get=False, manifests_dir=tmp_path)
    assert rep["ok"] is True
    assert rep["hero_consecutive_dedup"]["enforced"] is False


def test_ab_reorder_hero_zero_consecutive_collisions_all_3_winners() -> None:
    if not (HQ_ROOT / "deliverables" / "evergreen_14d_20261212" / "manifest_evergreen_14d.json").is_file():
        pytest.skip("Workspace evergreen deliverables not present in isolated CI repo")

    base = qmod.build_master_125_queue_manifest(write_outputs=False, enrich_source_manifests=False)
    # 12/18 14:00 KST adjudication preserved
    assert base["ab_winner_scoring_policy"]["aggregation_date_kst"] == "2026-12-18"
    assert base["ab_winner_scoring_policy"]["aggregation_time_kst"] == "14:00"

    for hero_winner in ("story_memory", "direct_question", "comfort_promise"):
        winners = {
            "TOM": "loss_aversion",
            "KFG": "myth_buster",
            "GBA": "number_contrast",
            "HERO": hero_winner,
            "KFK": "number_contrast",
        }
        reord = qmod.reorder_evergreen_queue_from_winners(base, winners, reorder_start_date="2026-12-19")
        hero_items = [it for it in reord["queues"]["evergreen_60_videos"]["items"] if it["division"] == "HERO"]
        early = [it for it in hero_items if it["scheduled_date_kst"] < "2026-12-19"]
        assert [it["ep"] for it in early] == [1, 2]

        # Contiguous winner prefix on 12/19+
        late = [it for it in hero_items if it["scheduled_date_kst"] >= "2026-12-19"]
        seen_false = False
        for it in late:
            if it["hook_type"] != hero_winner:
                seen_false = True
            else:
                assert not seen_false, f"[{hero_winner}] Winner prefix broken"

        # ZERO consecutive-day song or clip overlap from 12/18 -> 12/28!
        lookup = qmod._load_hero_episode_media_lookup()
        slice_1218_plus = [
            qmod._enrich_hero_item_media(it, lookup)
            for it in hero_items
            if it["scheduled_date_kst"] >= "2026-12-18"
        ]
        qrep = dmm.validate_hero_queue_consecutive_dedup(slice_1218_plus, enforce_from_date="2026-12-19")
        assert qrep["ok"] is True
        assert qrep["checked_pairs"] == 10


def test_prestager_sequential_20261217_to_20261220_zero_hero_song_clip_repeat(tmp_path: Path) -> None:
    if not (HQ_ROOT / "deliverables" / "evergreen_14d_20261212" / "manifest_evergreen_14d.json").is_file():
        pytest.skip("Workspace deliverables not present in isolated CI repo")
    import daily_manifest_prestager_0715 as pre  # noqa: E402

    # 1) 12/16 YT A/B Day 3 Variant C strictly preserved
    m16, _, _ = pre.build_manifest_with_split_mp4s("2026-12-16", manifests_dir=tmp_path)
    assert m16["units"]["HERO"]["source_episode_id"] == "hero_ab_hook_C_comfort_promise"
    assert m16["units"]["HERO"]["song_id"] == "mothers_spring"
    assert "어머니의 봄날" in m16["units"]["HERO"]["yt"]["title"]
    (tmp_path / "manifest_2026-12-16.json").write_text(json.dumps(m16, ensure_ascii=False), encoding="utf-8")

    # 2) Build sequential 12/17 -> 12/18 -> 12/19 -> 12/20 manifests and validate Fail-Closed each day
    built: Dict[str, Dict[str, Any]] = {}
    for d in ("2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20"):
        m, yt_mp4s, ig_mp4s = pre.build_manifest_with_split_mp4s(d, manifests_dir=tmp_path)
        rep = dmm.validate_manifest_fail_closed(
            m,
            check_r2_head=False,
            check_go_links_get=False,
            manifests_dir=tmp_path,
        )
        assert rep["ok"] is True
        (tmp_path / f"manifest_{d}.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        built[d] = m
        hero = m["units"]["HERO"]
        assert hero["song_id"] and hero["song_title"] and hero["clip_ids"]
        assert hero["ig"]["song_id"] and hero["ig"]["clip_ids"]
        assert hero["song_title"] in hero["yt"]["title"] or hero["song_title"] in hero["yt"]["description"]
        assert yt_mp4s["HERO"].resolve() != ig_mp4s["HERO"].resolve()

    # Explicitly assert consecutive-day non-overlap across 12/17->18, 12/18->19, 12/19->20
    for d_prev, d_curr in (("2026-12-17", "2026-12-18"), ("2026-12-18", "2026-12-19"), ("2026-12-19", "2026-12-20")):
        hp = built[d_prev]["units"]["HERO"]
        hc = built[d_curr]["units"]["HERO"]
        assert hp["song_id"] != hc["song_id"], f"YT song repeat {d_prev}->{d_curr}"
        assert set(hp["clip_ids"]).isdisjoint(set(hc["clip_ids"])), f"YT clip repeat {d_prev}->{d_curr}"
        assert hp["ig"]["song_id"] != hc["ig"]["song_id"], f"IG song repeat {d_prev}->{d_curr}"
        assert set(hp["ig"]["clip_ids"]).isdisjoint(set(hc["ig"]["clip_ids"])), f"IG clip repeat {d_prev}->{d_curr}"
        assert hc["song_id"] != hc["ig"]["song_id"], f"Same-day YT/IG song repeat on {d_curr}"
        assert set(hc["clip_ids"]).isdisjoint(set(hc["ig"]["clip_ids"])), f"Same-day YT/IG clip repeat on {d_curr}"
