r"""Tests for 2026-12-11 Chairman 3 Final Safety Guardrails in ig_deliverables_publisher.py."""
from __future__ import annotations

import pathlib
from unittest import mock

import pytest

import ig_deliverables_publisher as igp


SAMPLE_SNAPSHOT = {
    "AS_OF_DATE": "2026-12-10",
    "FG_SCORE": "14.5",
    "FG_LABEL_EN": "Extreme Fear",
    "FG_LABEL_JA": "極度の恐怖",
    "SMH_PRICE": "$441.20",
    "XLV_PRICE": "$184.10",
    "SGOV_PRICE": "$100.51",
    "SGOV_YIELD": "3.64%",
}


def test_guardrail1_dynamic_market_placeholder_hydration_and_safe_fallback() -> None:
    tom_tpl = (
        "Crash math.\n\n"
        "Live snapshot ({{AS_OF_DATE}}): {{FG_SCORE}}/100 ({{FG_LABEL_EN}} · "
        "SMH {{SMH_PRICE}} · XLV {{XLV_PRICE}} · SGOV {{SGOV_PRICE}} at {{SGOV_YIELD}}).\n\n"
        "Educational only; not financial advice."
    )
    out, src = igp.hydrate_dynamic_market_placeholders("TOM", tom_tpl, snapshot=SAMPLE_SNAPSHOT, fetch_live=False)
    assert src == "live_json:2026-12-10"
    assert "2026-12-10" in out and "$441.20" in out and "3.64%" in out
    assert "{{" not in out and "}}" not in out
    igp.assert_caption_compliance("TOM", out)

    # Safe fallback on network failure: ZERO stale yesterday prices, ZERO unexpanded placeholders!
    fb_out, fb_src = igp.hydrate_dynamic_market_placeholders("TOM", tom_tpl, snapshot=None, fetch_live=False)
    assert fb_src == "safe_realtime_fallback"
    assert "{{" not in fb_out and "$435.76" not in fb_out and "2026-12-09" not in fb_out
    igp.assert_caption_compliance("TOM", fb_out)

    gba_tpl = (
        "下落回復の算数。\n\n"
        "最新数値（{{AS_OF_DATE}}）：{{FG_SCORE}}/100（{{FG_LABEL_JA}} · SMH {{SMH_PRICE}} / "
        "XLV {{XLV_PRICE}} / SGOV {{SGOV_PRICE}} · {{SGOV_YIELD}}）。\n\n"
        "※投資助言ではありません。"
    )
    g_out, g_src = igp.hydrate_dynamic_market_placeholders("GBA", gba_tpl, snapshot=SAMPLE_SNAPSHOT, fetch_live=False)
    assert g_src == "live_json:2026-12-10" and "極度の恐怖" in g_out
    igp.assert_caption_compliance("GBA", g_out)

    g_fb, g_fb_src = igp.hydrate_dynamic_market_placeholders("GBA", gba_tpl, snapshot=None, fetch_live=False)
    assert g_fb_src == "safe_realtime_fallback" and "{{" not in g_fb and "$435.76" not in g_fb
    igp.assert_caption_compliance("GBA", g_fb)


def test_guardrail2_kfk_11_banned_terms_and_hero_legacy_phrase_blocked() -> None:
    base_kfk = (
        "초4 키 119cm 백분위 확인.\n\n"
        "질병관리청 2017 기준 비의료 교육 정보입니다."
    )
    igp.assert_caption_compliance("KFK", base_kfk)

    for bad in ("진단", "치료", "처방", "골든타임", "저신장증", "성장장애", "질환", "39,000", "39000", "19,900", "9,900"):
        with pytest.raises(AssertionError):
            igp.assert_caption_compliance("KFK", f"테스트 {bad} 문구.\n\n질병관리청 비의료")

    base_hero = (
        "오늘 저녁 6시 15분 본방, 백운호의 사랑방 라디오.\n\n"
        "AI 가상 트로트 가수 백운호 창작 라디오\n\n"
        "※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다."
    )
    igp.assert_caption_compliance("HERO", base_hero)

    with pytest.raises(AssertionError):
        igp.assert_caption_compliance("HERO", base_hero.replace("백운호의 사랑방", "김쌤의 사랑방"))


def test_guardrail3_date_isolation_paths_and_live_caption_audit() -> None:
    assert igp.get_reels_captions_rel("2026-12-11") == "reels_2026-12-11/captions_and_threads_2026-12-11.md"
    assert igp.get_reels_mp4_rel("TOM", "2026-12-11") == "reels_2026-12-11/tom_truthofmarket_2026-12-11.mp4"
    assert igp.get_reels_mp4_rel("KFK", "2026-12-10") == "reels_2026-12-10/kfk_kidsfit_2026-12-10.mp4"

    good_audit = igp.audit_live_caption_text("First line.\n\nSecond line truthofmarket.com.\n\nNot financial advice.")
    assert good_audit["has_double_newline"] is True
    assert good_audit["single_newlines"] == 0
    assert good_audit["dot_upper_glued"] == 0

    bad_audit = igp.audit_live_caption_text("Leaves a permanent gap.As of Dec 9.")
    assert bad_audit["has_double_newline"] is False
    assert bad_audit["dot_upper_glued"] == 1


def test_20261211_local_captions_md_all_5_units_pass_with_live_or_mock_snapshot() -> None:
    md_path = pathlib.Path(r"D:\드림컴퍼니\deliverables\reels_2026-12-11\captions_and_threads_2026-12-11.md")
    if not md_path.exists():
        pytest.skip("Local 2026-12-11 deliverables MD not mounted in CI runner")
    raw = md_path.read_bytes()
    assert b"\r" not in raw, "2026-12-11 captions MD must be pure LF"
    caps = igp.parse_reels_captions_from_md_text(raw.decode("utf-8"), str(md_path))
    assert "{{" in caps["TOM"] and "{{" in caps["GBA"]
    assert "오늘 저녁 6시 15분 본방" in caps["HERO"] and "백운호의 사랑방" in caps["HERO"]
    assert "4학년" in caps["KFK"] and "119cm" in caps["KFK"]
    for unit, cap in caps.items():
        hydrated, _ = igp.hydrate_dynamic_market_placeholders(unit, cap, snapshot=SAMPLE_SNAPSHOT, fetch_live=False)
        igp.assert_caption_compliance(unit, hydrated)
        # Also verify safe fallback path passes compliance!
        fb, _ = igp.hydrate_dynamic_market_placeholders(unit, cap, snapshot=None, fetch_live=False)
        igp.assert_caption_compliance(unit, fb)


def test_live_api_idempotent_dedup_and_spacing_guard() -> None:
    import datetime as dt

    now = dt.datetime(2026, 12, 11, 0, 30, 0, tzinfo=dt.timezone.utc)
    cap = "Selling stocks during a -20% drop locks in permanent loss.\n\nNot financial advice."

    # 1. Recent post 0.5h ago -> blocked (prevents delayed cron + workflow_dispatch double-post)
    recent_resp = (200, {"data": [{"id": "111", "timestamp": "2026-12-11T00:00:00+0000", "caption": "Different post", "permalink": "https://www.instagram.com/reel/AAA/"}]})
    with mock.patch.object(igp, "graph_request", return_value=recent_resp):
        dup = igp.find_recent_live_duplicate("uid", "tok", cap, now_utc=now)
        assert dup is not None and dup["reason"] == "recent_within_spacing_window" and dup["existing_media_id"] == "111"

    # 2. Same caption 12h ago -> blocked within 24h
    same_cap_resp = (200, {"data": [{"id": "222", "timestamp": "2026-12-10T12:30:00+0000", "caption": cap, "permalink": "https://www.instagram.com/reel/BBB/"}]})
    with mock.patch.object(igp, "graph_request", return_value=same_cap_resp):
        dup = igp.find_recent_live_duplicate("uid", "tok", cap, now_utc=now)
        assert dup is not None and dup["reason"] == "duplicate_caption_within_24h" and dup["existing_media_id"] == "222"

    # 3. Different caption 12h ago (yesterday's Reel) -> ALLOWED!
    old_diff_resp = (200, {"data": [{"id": "333", "timestamp": "2026-12-10T12:30:00+0000", "caption": "Yesterday completely different caption", "permalink": "https://www.instagram.com/reel/CCC/"}]})
    with mock.patch.object(igp, "graph_request", return_value=old_diff_resp):
        assert igp.find_recent_live_duplicate("uid", "tok", cap, now_utc=now) is None

