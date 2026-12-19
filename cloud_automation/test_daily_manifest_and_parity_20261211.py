#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Tests for Unified Daily IG/YT Manifest, Unified Ledger,
Repeating Cron Guards, and 13:00 KST Parity Auto-Recovery (2026-12-11).
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path
from unittest import mock

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import daily_parity_checker as dpc  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import yt_deliverables_publisher as ytp  # noqa: E402

SAMPLE_SNAPSHOT = {
    "AS_OF_DATE": "2026-12-10",
    "FG_SCORE": "7.4",
    "FG_LABEL_EN": "Extreme Fear",
    "FG_LABEL_JA": "極度の恐怖",
    "SMH_PRICE": "$413.49",
    "XLV_PRICE": "$179.64",
    "SGOV_PRICE": "$100.50",
    "SGOV_YIELD": "3.64%",
}


def _load_real_20261211_manifest() -> dict:
    p = REPO_ROOT / "data" / "daily_manifests" / "manifest_2026-12-11.json"
    assert p.is_file(), f"Missing canonical manifest: {p}"
    return json.loads(p.read_text(encoding="utf-8"))


def test_manifest_schema_exists_and_20261211_manifest_passes_fail_closed_validation() -> None:
    schema_p = REPO_ROOT / "data" / "daily_manifests" / "manifest_schema.json"
    assert schema_p.is_file()
    schema = json.loads(schema_p.read_text(encoding="utf-8"))
    assert schema["properties"]["schema_version"]["const"] == dmm.SCHEMA_VERSION
    assert set(schema["properties"]["units"]["required"]) == {"TOM", "KFG", "GBA", "HERO", "KFK"}

    manifest = _load_real_20261211_manifest()
    res = dmm.validate_manifest_fail_closed(
        manifest,
        check_r2_head=False,
        check_go_links_get=False,
        fetch_live_market=False,
        market_snapshot_override=SAMPLE_SNAPSHOT,
    )
    assert res["ok"] is True
    assert res["validated_units"] == 5
    assert res["units"]["HERO"]["yt_synthetic"] is True
    for u in dmm.REQUIRED_UNITS:
        assert res["units"][u]["yt_kids"] is False


def test_manifest_validator_is_strictly_fail_closed_on_missing_or_bad_fields() -> None:
    base = _load_real_20261211_manifest()

    # 1. Missing any division -> Fail-Closed
    m1 = copy.deepcopy(base)
    del m1["units"]["KFK"]
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m1, check_go_links_get=False, market_snapshot_override=SAMPLE_SNAPSHOT)

    # 2. Missing yt block -> Fail-Closed
    m2 = copy.deepcopy(base)
    del m2["units"]["TOM"]["yt"]
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m2, check_go_links_get=False, market_snapshot_override=SAMPLE_SNAPSHOT)

    # 3. HERO containsSyntheticMedia=False -> Fail-Closed
    m3 = copy.deepcopy(base)
    m3["units"]["HERO"]["yt"]["containsSyntheticMedia"] = False
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m3, check_go_links_get=False, market_snapshot_override=SAMPLE_SNAPSHOT)

    # 4. selfDeclaredMadeForKids=True -> Fail-Closed
    m4 = copy.deepcopy(base)
    m4["units"]["KFG"]["yt"]["selfDeclaredMadeForKids"] = True
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m4, check_go_links_get=False, market_snapshot_override=SAMPLE_SNAPSHOT)

    # 5. KFK banned medical/price term -> Fail-Closed
    m5 = copy.deepcopy(base)
    m5["units"]["KFK"]["yt"]["description"] += "\n골든타임 진단 19,900원"
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m5, check_go_links_get=False, market_snapshot_override=SAMPLE_SNAPSHOT)

    # 6. GBA Hangul leak -> Fail-Closed
    m6 = copy.deepcopy(base)
    m6["units"]["GBA"]["yt"]["first_comment"] += " 한글누출"
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m6, check_go_links_get=False, market_snapshot_override=SAMPLE_SNAPSHOT)

    # 7. HERO legacy '김쌤의 사랑방' -> Fail-Closed
    m7 = copy.deepcopy(base)
    m7["units"]["HERO"]["yt"]["description"] = m7["units"]["HERO"]["yt"]["description"].replace("백운호의 사랑방", "김쌤의 사랑방")
    with pytest.raises(dmm.ManifestValidationError):
        dmm.validate_manifest_fail_closed(m7, check_go_links_get=False, market_snapshot_override=SAMPLE_SNAPSHOT)

    # 8. Broken /go/ GET 302->200 -> Fail-Closed
    with mock.patch.object(dmm, "verify_go_link_get_302_to_200", return_value=(False, "https://kidsfit.co.kr/go/yt-b", "GET 404->404")):
        with pytest.raises(dmm.ManifestValidationError):
            dmm.validate_manifest_fail_closed(base, check_go_links_get=True, market_snapshot_override=SAMPLE_SNAPSHOT)


def test_unified_ledger_records_ig_yt_and_enforces_meta_45min_and_max1_ig_parity_guard(tmp_path: Path) -> None:
    manifest = _load_real_20261211_manifest()
    target_date = "2026-12-11"
    (tmp_path / f"manifest_{target_date}.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    # Record 2 IG units (most recent 20 minutes ago) and 3 YT units
    now_utc = dt.datetime(2026, 12, 11, 4, 0, 0, tzinfo=dt.timezone.utc)  # 13:00 KST
    dmm.record_ig_publish(target_date, "TOM", "ig_tom_1", published_at_utc="2026-12-11T00:10:00Z", manifests_dir=tmp_path)
    dmm.record_ig_publish(target_date, "KFG", "ig_kfg_1", published_at_utc="2026-12-11T03:40:00Z", manifests_dir=tmp_path)
    dmm.record_yt_publish(target_date, "HERO", "yt_hero_1", comment_id="cmt_h", manifests_dir=tmp_path)
    dmm.record_yt_publish(target_date, "TOM", "yt_tom_1", comment_id="cmt_t", manifests_dir=tmp_path)
    dmm.record_yt_publish(target_date, "GBA", "yt_gba_1", comment_id="cmt_g", manifests_dir=tmp_path)

    # Case A: Only 20 min elapsed since KFG IG publish (< 45m) -> YT recovers 2 missing, IG DEFERS all 3!
    rep_wait = dpc.run_daily_parity_check(
        target_date,
        dry_run=True,
        manifests_dir=tmp_path,
        check_r2_head=False,
        check_go_links_get=False,
        check_gha_in_flight=False,
        now_utc=now_utc,
    )
    assert rep_wait["ok"] is True
    assert [r["unit"] for r in rep_wait["recovered_yt"]] == ["KFG", "KFK"]
    assert rep_wait["recovered_ig"] == []
    # [IG-GHA-FIX-01 / #82] Active focus unit (KFK) prioritized ahead of frozen units (GBA, HERO)
    assert [d["unit"] for d in rep_wait["deferred_ig"]] == ["KFK", "GBA", "HERO"]
    assert all(d["reason"] == "META_45MIN_SPACING_DEFERRED" for d in rep_wait["deferred_ig"])

    # Case B: 50 min elapsed since KFG IG publish (>= 45m) -> IG recovers AT MOST 1 (KFK first per #82), defers GBA & HERO!
    now_safe = dt.datetime(2026, 12, 11, 4, 30, 0, tzinfo=dt.timezone.utc)  # 13:30 KST (50m after 03:40Z)
    rep_one = dpc.run_daily_parity_check(
        target_date,
        dry_run=True,
        manifests_dir=tmp_path,
        check_r2_head=False,
        check_go_links_get=False,
        check_gha_in_flight=False,
        now_utc=now_safe,
    )
    assert [r["unit"] for r in rep_one["recovered_ig"]] == ["KFK"]
    assert [d["unit"] for d in rep_one["deferred_ig"]] == ["GBA", "HERO"]
    assert all(d["reason"] == "META_MAX_1_IG_PER_PARITY_RUN_GUARD" for d in rep_one["deferred_ig"])

    # Case C: Missing date manifest -> exits cleanly without error
    rep_none = dpc.run_daily_parity_check(
        "2099-01-01",
        dry_run=True,
        manifests_dir=tmp_path,
        check_r2_head=False,
        check_go_links_get=False,
        check_gha_in_flight=False,
    )
    assert rep_none["ok"] is True and rep_none["status"] == "NO_MANIFEST_FOR_DATE"


def test_parity_gha_in_flight_guard_and_json_conflict_free_ledger_merge(tmp_path: Path) -> None:
    manifest = _load_real_20261211_manifest()
    target_date = "2026-12-11"
    (tmp_path / f"manifest_{target_date}.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    # 1. When ig_publish.yml AND yt_shorts_deliverables_publish.yml are in_progress/queued -> BOTH channels skipped cleanly!
    def _fake_in_flight(wf_file: str, **_kw):
        return {"checked": True, "workflow": wf_file, "in_flight": True, "active_runs": [{"id": 99901, "status": "in_progress"}]}

    with mock.patch.object(dpc, "check_gha_workflow_in_flight", side_effect=_fake_in_flight):
        rep = dpc.run_daily_parity_check(
            target_date,
            dry_run=True,
            manifests_dir=tmp_path,
            check_r2_head=False,
            check_go_links_get=False,
            check_gha_in_flight=True,
            now_utc=dt.datetime(2026, 12, 11, 4, 0, 0, tzinfo=dt.timezone.utc),  # 13:00 KST
        )
    assert rep["recovered_ig"] == [] and rep["recovered_yt"] == []
    assert len(rep["deferred_ig"]) == 5 and all(d["reason"] == "IG_WORKFLOW_IN_FLIGHT_SKIP" for d in rep["deferred_ig"])
    assert len(rep["deferred_yt"]) == 5 and all(d["reason"] == "YT_WORKFLOW_IN_FLIGHT_SKIP" for d in rep["deferred_yt"])

    # 2. Conflict-free JSON ledger merge keeps BOTH concurrent IG + YT updates intact
    ig_only = dmm._empty_ledger(target_date)
    ig_only["units"]["KFK"]["ig_status"] = "PUBLISHED"
    ig_only["units"]["KFK"]["ig_media_id"] = "ig_kfk_999"
    ig_only["units"]["KFK"]["ig_published_at_utc"] = "2026-12-11T03:30:00Z"
    ig_only["last_ig_publish_utc"] = "2026-12-11T03:30:00Z"
    ig_only["last_ig_publish_unit"] = "KFK"

    yt_only = dmm._empty_ledger(target_date)
    yt_only["units"]["HERO"]["yt_status"] = "PUBLISHED"
    yt_only["units"]["HERO"]["yt_video_id"] = "yt_hero_888"
    yt_only["units"]["HERO"]["yt_comment_id"] = "cmt_hero_777"

    merged = dmm.merge_publish_ledgers(ig_only, yt_only)
    assert merged["units"]["KFK"]["ig_media_id"] == "ig_kfk_999"
    assert merged["units"]["HERO"]["yt_video_id"] == "yt_hero_888"
    assert merged["units"]["HERO"]["yt_comment_id"] == "cmt_hero_777"
    assert merged["last_ig_publish_utc"] == "2026-12-11T03:30:00Z"
    assert merged["last_ig_publish_unit"] == "KFK"


def test_manifest_20261212_full_integrated_5revisions_and_dual_ledger_keys(tmp_path: Path) -> None:
    p12 = REPO_ROOT / "data" / "daily_manifests" / "manifest_2026-12-12.json"
    assert p12.is_file(), f"Missing 2026-12-12 manifest: {p12}"
    m12 = json.loads(p12.read_text(encoding="utf-8"))
    assert m12["delivery_profile"] == "full_reels_shorts_and_carousel"

    # Verify ALL 5 Chairman 21:09 Final Revisions across IG + YT + Carousel!
    # 1) HERO: '김쌤의 사랑방' 0건, '18시 15분'/'6시 15분' 0건, '금요일 저녁 6시(18:00)' + '백운호의 사랑방' + synthetic=True
    hero_all = json.dumps(m12["units"]["HERO"], ensure_ascii=False)
    for bad in ("김쌤의 사랑방", "18시 15분", "6시 15분", "18:15"):
        assert bad not in hero_all, f"[HERO] Forbidden legacy string {bad!r}"
    assert "금요일 저녁 6시(18:00)" in m12["units"]["HERO"]["ig"]["caption"]
    assert "금요일 저녁 6시(18:00)" in m12["units"]["HERO"]["yt"]["description"]
    assert "금요일 저녁 6시(18:00)" in m12["units"]["HERO"]["yt"]["first_comment"]
    assert m12["units"]["HERO"]["yt"]["containsSyntheticMedia"] is True

    # 2) TOM: ZERO paid price '$9'/'$29'/'$199' (allowing '$937,500' sequence-risk math), includes /tools/rmd-sgov-buffer & /go/yt-b
    tom_all = json.dumps(m12["units"]["TOM"], ensure_ascii=False)
    assert re.search(r"\$9(?!\d)", tom_all) is None, "[TOM] Paid price $9 must be 0"
    assert "$29" not in tom_all and "$199" not in tom_all
    assert "https://truthofmarket.com/tools/rmd-sgov-buffer" in m12["units"]["TOM"]["yt"]["first_comment"]

    # 3) GBA: ZERO '2,000万円'/'86歳'/'12ページ', exact 794万円 + 約83〜85歳 + exact premise verbatim + /jp/tools/nisa-taxable-withdrawal-order
    gba_reels_yt = json.dumps({"ig": m12["units"]["GBA"]["ig"], "yt": m12["units"]["GBA"]["yt"]}, ensure_ascii=False)
    for bad in ("2,000万円", "2000万円", "86歳", "12ページ"):
        assert bad not in gba_reels_yt, f"[GBA] Legacy string {bad!r} still present"
    exact_premise = "※年利約4.9%積立・取り崩し期3.5〜4.5%想定（税金考慮せず・投資助言ではありません）"
    assert exact_premise in m12["units"]["GBA"]["ig"]["caption"]
    assert exact_premise in m12["units"]["GBA"]["yt"]["description"]
    assert "794万円" in m12["units"]["GBA"]["ig"]["caption"] and "約83〜85歳" in m12["units"]["GBA"]["ig"]["caption"]
    assert "https://getbreakai.com/jp/tools/nisa-taxable-withdrawal-order" in m12["units"]["GBA"]["yt"]["first_comment"]

    # 4) KFG: Age + Height (ft/in) required, Bone Age optional
    assert "Bone Age optional" in m12["units"]["KFG"]["ig"]["caption"]
    assert "Bone Age optional" in m12["units"]["KFG"]["yt"]["first_comment"]

    # 5) KFK: ZERO '진단', ZERO '119cm', maintains 뼈나이 검사 시기
    kfk_all = json.dumps(m12["units"]["KFK"], ensure_ascii=False)
    assert "진단" not in kfk_all and "119cm" not in kfk_all
    assert "뼈나이 검사는 몇 학년부터" in m12["units"]["KFK"]["ig"]["caption"]

    # 6) Afternoon carousel dynamic market placeholders on TOM & GBA (ZERO hardcoded stale prices!)
    for u in ("TOM", "GBA"):
        c_cap = m12["units"][u]["ig_carousel"]["caption"]
        assert "{{AS_OF_DATE}}" in c_cap and "{{FG_SCORE}}" in c_cap and "{{SMH_PRICE}}" in c_cap
        for stale in ("Dec 9", "2026-12-09", "2026-12-10", "$435.76", "$413.49", "12.0/100", "7.4/100"):
            assert stale not in c_cap

    fri_snapshot = {
        "AS_OF_DATE": "2026-12-11",
        "FG_SCORE": "9.2",
        "FG_LABEL_EN": "Extreme Fear",
        "FG_LABEL_JA": "極度の恐怖",
        "SMH_PRICE": "$418.25",
        "XLV_PRICE": "$180.10",
        "SGOV_PRICE": "$100.52",
        "SGOV_YIELD": "3.65%",
    }
    res = dmm.validate_manifest_fail_closed(
        m12,
        check_r2_head=False,
        check_go_links_get=False,
        fetch_live_market=False,
        market_snapshot_override=fri_snapshot,
    )
    assert res["ok"] is True and res["validated_units"] == 5
    assert all(res["units"][u]["ig_mode"] == "reels" and res["units"][u]["yt_enabled"] is True for u in dmm.REQUIRED_UNITS)
    # Meta 8-hour same-account safety guard (2026-12-12 afternoon Reels recovery):
    # HERO (01:21 KST Reel) keeps Sat 19:59 carousel enabled; TOM/KFG/GBA/KFK carousels cleanly deferred!
    assert res["units"]["HERO"]["ig_carousel_enabled"] is True and res["units"]["HERO"]["carousel_slides_count"] == 5
    for defer_u in ("TOM", "KFG", "GBA", "KFK"):
        assert m12["units"][defer_u]["ig_carousel"]["enabled"] is False
        assert "META_8H" in str(m12["units"][defer_u]["ig_carousel"].get("defer_reason") or "")
        assert len(m12["units"][defer_u]["ig_carousel"]["slide_urls"]) == 5
    # Verify full 5-unit carousel hydration & parity defer behavior on an enabled copy as well
    m12_enabled = json.loads(json.dumps(m12))
    for u in dmm.REQUIRED_UNITS:
        m12_enabled["units"][u]["ig_carousel"]["enabled"] = True
    res_en = dmm.validate_manifest_fail_closed(
        m12_enabled,
        check_r2_head=False,
        check_go_links_get=False,
        fetch_live_market=False,
        market_snapshot_override=fri_snapshot,
    )
    assert res_en["units"]["TOM"]["ig_carousel_hydration"] == "live_json:2026-12-11"
    assert res_en["units"]["GBA"]["ig_carousel_hydration"] == "live_json:2026-12-11"

    # 7) Dual-key ledger separation: morning IG Reels (`ig_media_id`) vs afternoon IG Carousel (`ig_carousel_media_id`) NEVER collide!
    dmm.record_ig_publish("2026-12-12", "TOM", "reel_tom_0910", published_at_utc="2026-12-12T00:10:00Z", manifests_dir=tmp_path, mode="reels")
    dmm.record_ig_publish("2026-12-12", "TOM", "carousel_tom_1720", published_at_utc="2026-12-12T08:20:00Z", manifests_dir=tmp_path, mode="carousel")
    led = dmm.load_publish_ledger("2026-12-12", manifests_dir=tmp_path)
    assert led["units"]["TOM"]["ig_media_id"] == "reel_tom_0910"
    assert led["units"]["TOM"]["ig_carousel_media_id"] == "carousel_tom_1720"
    assert led["last_ig_publish_utc"] == "2026-12-12T08:20:00Z"

    # 8) At Saturday 13:15 KST (04:15 UTC), morning YT + IG Reels are checked while afternoon 17:23~20:47 carousels are IG_CAROUSEL_NOT_YET_DUE!
    (tmp_path / "manifest_2026-12-12.json").write_text(json.dumps(m12_enabled, ensure_ascii=False), encoding="utf-8")
    p2 = tmp_path / "clean_parity"
    p2.mkdir()
    (p2 / "manifest_2026-12-12.json").write_text(json.dumps(m12_enabled, ensure_ascii=False), encoding="utf-8")
    # Simulate all 5 morning YT + all 5 morning IG Reels already published by 12:30 KST
    for u in dmm.REQUIRED_UNITS:
        dmm.record_yt_publish("2026-12-12", u, f"yt_{u}", comment_id=f"c_{u}", manifests_dir=p2)
        dmm.record_ig_publish("2026-12-12", u, f"ig_{u}", published_at_utc="2026-12-12T03:30:00Z", manifests_dir=p2, mode="reels")
    rep_1300 = dpc.run_daily_parity_check(
        "2026-12-12",
        dry_run=True,
        manifests_dir=p2,
        check_r2_head=False,
        check_go_links_get=False,
        check_gha_in_flight=False,
        now_utc=dt.datetime(2026, 12, 12, 4, 15, 0, tzinfo=dt.timezone.utc),  # Sat 13:15 KST
    )
    assert rep_1300["recovered_yt"] == [] and rep_1300["recovered_ig"] == []
    assert len(rep_1300["deferred_ig_carousel"]) == 5
    assert all(d["reason"] == "IG_CAROUSEL_NOT_YET_DUE" for d in rep_1300["deferred_ig_carousel"])

    # 9) YT dynamic market placeholder hydration & safe fallback still works cleanly
    tom_yt_tpl = {
        "title": "Why a -30% Crash Needs +43% #Shorts",
        "description": "Live US close ({{AS_OF_DATE}}): SMH {{FG_SCORE}}/100 · SMH {{SMH_PRICE}} · XLV {{XLV_PRICE}} · SGOV {{SGOV_PRICE}} ({{SGOV_YIELD}}).\n\nEducational only, not financial advice.\n\n#Shorts",
        "first_comment": "Latest {{AS_OF_DATE}} score {{FG_SCORE}}/100 at https://truthofmarket.com/go/yt-b",
    }
    hy_tom, src_tom = dmm.hydrate_yt_market_placeholders("TOM", tom_yt_tpl, snapshot=fri_snapshot, fetch_live=False)
    assert src_tom == "live_json:2026-12-11"
    assert "2026-12-11" in hy_tom["description"] and "$418.25" in hy_tom["description"] and "9.2/100" in hy_tom["first_comment"]
    fb_tom, fb_src = dmm.hydrate_yt_market_placeholders("TOM", tom_yt_tpl, snapshot=None, fetch_live=False)
    assert fb_src == "safe_realtime_fallback" and "{{" not in fb_tom["description"] and "{{" not in fb_tom["first_comment"]


def test_workflows_repeating_crons_independent_concurrency_and_1300_parity() -> None:
    wf_dir = REPO_ROOT / ".github" / "workflows"
    ig_wf = (wf_dir / "ig_publish.yml").read_text(encoding="utf-8")
    yt_wf = (wf_dir / "yt_shorts_deliverables_publish.yml").read_text(encoding="utf-8")
    parity_wf = (wf_dir / "daily_ig_yt_parity_1315_selfheal.yml").read_text(encoding="utf-8")

    # 1. Non-congested prime-minute daily Reels crons + Saturday 17:23~20:47 KST Carousel crons (>=8h 10m gap, >=48m spacing!)
    assert "11 12 *" not in ig_wf
    assert "10 1 * * 6" not in ig_wf
    for cron_expr in (
        '"13 0 * * *"', '"3 1 * * *"', '"53 1 * * *"', '"43 2 * * *"', '"33 3 * * *"',
        '"23 8 * * 0,6"', '"13 9 * * 0,6"', '"7 10 * * 0,6"', '"59 10 * * 0,6"', '"47 11 * * 0,6"',
    ):
        assert cron_expr in ig_wf, f"Missing IG prime cron {cron_expr}"
    assert "--skip-if-no-manifest" in ig_wf
    assert "--merge-ledger" in ig_wf

    # 2. YT Shorts daily repeating prime minutes (08:23 KST + 08:41 KST backup) + manifest guard + merge-ledger
    assert '"23 23 * * *"' in yt_wf
    assert '"41 23 * * *"' in yt_wf
    assert "yt_deliverables_publisher.py" in yt_wf
    assert "--skip-if-no-manifest" in yt_wf
    assert "--merge-ledger" in yt_wf

    # 3. 13:15 KST + 13:23 KST + 21:23 KST post-carousel Self-Healing Parity workflow + actions: read + BREVO/beable9489@gmail.com + merge-ledger
    assert '"15 4 * * *"' in parity_wf
    assert '"23 4 * * *"' in parity_wf
    assert '"23 12 * * *"' in parity_wf
    assert "daily_parity_checker.py" in parity_wf
    assert "actions: read" in parity_wf
    assert "GITHUB_TOKEN" in parity_wf
    assert "beable9489@gmail.com" in parity_wf
    assert "BREVO_API_KEY" in parity_wf
    assert "--merge-ledger" in parity_wf

    # 4. Per-division/independent concurrency groups across all 3 workflows (zero cross-division queue blocking!)
    assert "dreamcompany-ig-${{" in ig_wf
    assert "dreamcompany-yt-${{" in yt_wf
    assert "dreamcompany-parity-1315-selfheal" in parity_wf
