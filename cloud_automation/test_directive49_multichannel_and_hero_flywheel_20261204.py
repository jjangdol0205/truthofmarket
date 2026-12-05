#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit Tests for Standing Directive #49 (2026-12-04):
  - STEP 1: One-Source 5+ Multichannel Parity & Attribution Integrity
      * Global 1/2/3 (TOM, KFG, GBA): Bluesky 2x/day (Card Champion vs Reply Challenger A/B),
        X no-link ($0.015, 1x/day batched read guard), Pinterest RSS 2.0 (1000x1500 PNG, <=5/day cap)
      * Domestic 4/5 (HERO, KFK): Separated `/go/yt`, `/go/ig`, `/go/clip`, `/go/blog`, `/go/kakao`
        attribution into D1 `promo_post_metrics` (strictly within Worker ALLOWED_PLATFORMS, zero double-count,
        KFK manual Naver blog/clip publishing stays FROZEN)
  - STEP 4: Div 4 (HERO) Baek Woon-ho AI Music 3-Step Flywheel Lock
      * Emotional Chorus 15~30s front-loaded ahead of verse1 + giant karaoke lyric subtitles
      * Exact per-song 3-Min Full MV + Friday 18:00 15-Min Radio + `/go/yt` & `/go/ig` radio room chain
      * Strictly Friday 18:00 1x/week (ZERO Tuesday longform expansion / ZERO `화·금` / ZERO real singers)
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import yaml

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "4사업부").exists()) else DIV1_ROOT
WF_DIR = DIV1_ROOT / ".github" / "workflows"

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsx  # noqa: E402
import build_pinterest_rss_feeds as bpin  # noqa: E402
import cloud_promo_runner as cpr  # noqa: E402
import multichannel_metrics_tracker as mmt  # noqa: E402
import promo_hard_gate as phg  # noqa: E402

WORKER_ALLOWED_PLATFORMS = {"youtube", "instagram", "bluesky", "x", "pinterest", "naver_clip", "other"}


def test_step1_global_3div_bsky_2x_x_nolink_and_pinterest_daily_cap(tmp_path: Path) -> None:
    # 1. Bluesky 3x/day (2x Card Winner: morning + midday, 1x Reply A/B) & X no-link ($0.015) guards
    assert bsx.MAX_BSKY_POSTS_PER_DIV_PER_DAY >= 3
    assert bsx.MAX_X_POSTS_PER_DIV_PER_DAY == 1
    assert bsx.ALLOWED_GLOBAL_SOCIAL_DIVS == ("TOM", "KFG", "GBA")

    golden_wf = (WF_DIR / "social-bsky-x-golden.yml").read_text(encoding="utf-8")
    parsed_wf = yaml.safe_load(golden_wf)
    assert isinstance(parsed_wf, dict)
    for div in ("TOM", "KFG", "GBA"):
        assert f'DIVS="{div}"' in golden_wf
    assert 'TRACK="card"' in golden_wf
    assert 'TRACK="reply"' in golden_wf

    # X 07:00 KST 1x/day credit guard: evening 19:00 KST MUST make 0 API calls
    evening_kst = dt.datetime(2026, 12, 4, 19, 3, 0, tzinfo=mmt.KST)
    morning_kst = dt.datetime(2026, 12, 4, 7, 3, 0, tzinfo=mmt.KST)
    assert mmt.is_x_morning_batch_window(morning_kst) is True
    assert mmt.is_x_morning_batch_window(evening_kst) is False

    # 2. Pinterest RSS 2.0: 1000x1500 PNG & hard daily cap <= 5/div/day (even across repeated calls)
    assert (bpin.PIN_W, bpin.PIN_H) == (1000, 1500)
    assert 3 <= bpin.MAX_DAILY_PINS_PER_DIV <= 5

    orig_root, orig_cat, orig_meta = bpin.ROOT, bpin.CATALOG_PATH, bpin.SITE_META
    try:
        bpin.configure_repo_root(tmp_path)
        cat = bpin.load_or_init_catalog()
        before_counts = {d: len(cat[d]) for d in bpin.ALL_DIVS}
        # Attempt to append 9 pins across two invocations -> MUST cap strictly at MAX_DAILY_PINS_PER_DIV (5)
        bpin.append_daily_items(cat, "ALL", 4)
        bpin.append_daily_items(cat, "ALL", 5)
        for d in bpin.ALL_DIVS:
            added = len(cat[d]) - before_counts[d]
            assert added == bpin.MAX_DAILY_PINS_PER_DIV, f"{d} daily cap violated: added={added}"
            slugs = [it["slug"] for it in cat[d]]
            assert len(slugs) == len(set(slugs)), f"{d} duplicate slugs after multi-pin append: {slugs}"
    finally:
        bpin.ROOT, bpin.CATALOG_PATH, bpin.SITE_META = orig_root, orig_cat, orig_meta


def test_step1_domestic_4_5_go_slugs_separated_in_d1_promo_post_metrics() -> None:
    # 1. Canonical shortlinks defined in promo_hard_gate for HERO & KFK
    for div in ("HERO", "KFK"):
        for slug_k in ("yt", "ig", "clip", "blog", "kakao"):
            url = phg.build_clean_go_link(div, slug_k)
            assert url.endswith(f"/go/{slug_k}"), f"{div}/{slug_k} -> {url}"

    # 2. Channel aggregation separates ALL 5 domestic slugs alongside global channels
    go_map = {
        ("TOM", "bsky-card"): 11,
        ("TOM", "bsky-reply"): 4,
        ("GBA", "pin-cash-20261204"): 2,
        ("HERO", "yt"): 9,
        ("HERO", "yt-radio"): 3,
        ("HERO", "ig"): 5,
        ("HERO", "ig-b"): 2,
        ("HERO", "clip"): 4,
        ("HERO", "blog"): 6,
        ("HERO", "kakao"): 14,
        ("KFK", "yt"): 8,
        ("KFK", "ig"): 3,
        ("KFK", "clip"): 7,
        ("KFK", "blog"): 5,
        ("KFK", "kakao"): 2,
    }
    agg = mmt._aggregate_go_clicks_by_channel(go_map)
    assert agg["yt"] == 20
    assert agg["ig"] == 10
    assert agg["clip"] == 11
    assert agg["blog"] == 11
    assert agg["kakao"] == 16
    assert agg["bsky_card"] == 11 and agg["bsky_reply"] == 4 and agg["bsky"] == 15
    assert agg["pin"] == 2

    # 3. `collect_domestic_go_slug_metrics` emits separated D1 rows with ZERO double-counting
    # Simulate existing YT/IG post rows that already absorbed HERO /go/yt=9 and KFK /go/yt=8, /go/ig=3
    existing_rows = [
        {"div_code": "HERO", "platform": "youtube", "post_id": "hero_vid_1", "go_slug": "/go/yt", "go_clicks": 9},
        {"div_code": "KFK", "platform": "youtube", "post_id": "kfk_vid_1", "go_slug": "/go/yt", "go_clicks": 8},
        {"div_code": "KFK", "platform": "instagram", "post_id": "kfk_ig_1", "go_slug": "/go/ig", "go_clicks": 3},
    ]
    now_utc = dt.datetime(2026, 12, 4, 13, 30, 0, tzinfo=dt.timezone.utc)
    dom_items, dom_status = mmt.collect_domestic_go_slug_metrics(go_map, now_utc, existing_items=existing_rows, offline=False)

    # Every emitted item MUST satisfy live Cloudflare Worker ALLOWED_PLATFORMS
    for it in dom_items:
        assert it["platform"] in WORKER_ALLOWED_PLATFORMS, f"Invalid D1 platform: {it['platform']}"

    by_id = {it["post_id"]: it for it in dom_items}
    assert by_id["go_clip_hero"]["platform"] == "naver_clip" and by_id["go_clip_hero"]["go_slug"] == "/go/clip" and by_id["go_clip_hero"]["go_clicks"] == 4
    assert by_id["go_blog_hero"]["platform"] == "other" and by_id["go_blog_hero"]["go_slug"] == "/go/blog" and by_id["go_blog_hero"]["go_clicks"] == 6
    assert by_id["go_kakao_hero"]["platform"] == "other" and by_id["go_kakao_hero"]["go_slug"] == "/go/kakao" and by_id["go_kakao_hero"]["go_clicks"] == 14
    assert by_id["go_clip_kfk"]["platform"] == "naver_clip" and by_id["go_clip_kfk"]["go_clicks"] == 7
    assert by_id["go_blog_kfk"]["platform"] == "other" and by_id["go_blog_kfk"]["go_clicks"] == 5
    assert by_id["go_kakao_kfk"]["platform"] == "other" and by_id["go_kakao_kfk"]["go_clicks"] == 2

    # Unmatched remainder only (HERO yt-radio=3, HERO ig+ig-b=7; KFK yt & ig already 100% attributed -> ZERO remainder!)
    assert by_id["go_yt_unmatched_hero"]["go_clicks"] == 3
    assert by_id["go_ig_unmatched_hero"]["go_clicks"] == 7
    assert "go_yt_unmatched_kfk" not in by_id
    assert "go_ig_unmatched_kfk" not in by_id
    assert dom_status["KFK"]["kfk_manual_naver_publish_frozen"] is True
    assert dom_status["HERO"]["go_kakao_clicks_14d"] == 14


def test_step4_hero_baek_woonho_chorus_first_giant_lyrics_and_3step_flywheel() -> None:
    # 1. Chorus 15~30s window & giant senior karaoke lyric constants
    assert 15.0 <= cpr.HERO_CHORUS_MIN_SEC <= 20.0
    assert cpr.HERO_CHORUS_MAX_SEC == 30.0
    assert cpr.HERO_LYRIC_FONT_MAIN_PX >= 72
    assert cpr.HERO_LYRIC_FONT_SUB_PX >= 68
    assert "금요일 저녁 6시" in cpr.HERO_LONGFORM_RADIO_SCHEDULE_LABEL
    assert "화·금" not in cpr.HERO_LONGFORM_RADIO_SCHEDULE_LABEL

    # 2. Load real 6-song catalog and assert ALL 12 chorus slices come BEFORE ALL 6 verse1 slices
    cat_path = HQ_ROOT / "4사업부" / "data" / "baek_woonho_6songs_mv_catalog.json"
    if not cat_path.exists():
        cat_path = DIV1_ROOT / "data" / "baek_woonho_6songs_mv_catalog.json"
    assert cat_path.exists(), f"Missing HERO catalog: {cat_path}"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    songs = cat["songs"]
    assert len(songs) == 6

    ordered = cpr.order_hero_song_slices_chorus_first(songs, rot_idx=5)
    assert len(ordered) == 18
    first_12_ids = [sl["slice_id"] for _, sl in ordered[:12]]
    last_6_ids = [sl["slice_id"] for _, sl in ordered[12:]]
    assert all(sid.startswith("chorus") for sid in first_12_ids), f"Non-chorus in top 12: {first_12_ids}"
    assert all(sid.startswith("verse") for sid in last_6_ids), f"Unexpected tail slices: {last_6_ids}"

    # 3. Verify 3-step flywheel copy across ALL 6 songs (per-song MV + Friday 18:00 15m radio + /go/yt & /go/ig)
    for song in songs:
        chorus_sl = next(sl for sl in song["slices"] if sl["slice_id"].startswith("chorus"))
        copy = cpr.build_hero_3step_flywheel_copy(
            song=song,
            sl=chorus_sl,
            opener_chosen=cpr.HERO_EMOTIONAL_ONE_LINE_OPENERS[0],
            either_or_q=phg.pick_rotating_comment_question("HERO", 0),
            utm_yt="https://paradise-hero.com/go/yt-a",
            utm_ig="https://paradise-hero.com/go/ig",
            disclosure_footer="",
        )
        if song["song_id"] == "mothers_spring":
            assert copy["matched_mv_url"] == "https://www.youtube.com/watch?v=pWAPQDb-KRE"
            assert copy["matched_radio_url"] == "https://www.youtube.com/watch?v=QRMLZZzhtnE"
        elif song["song_id"] == "harbor_light":
            assert copy["matched_mv_url"] == "https://www.youtube.com/watch?v=DI1YG_yeWYs"
            assert copy["matched_radio_url"] == "https://www.youtube.com/watch?v=ST1k-nKO2L4"

        for surface, txt in (("youtube_desc", copy["desc"]), ("youtube_comment", copy["pinned_comment"])):
            ok_hg, errs_hg = phg.check_promo_hard_gate("HERO", txt, surface=surface)
            assert ok_hg, f"HERO {song['song_id']} {surface} failed Hard Gate: {errs_hg}"
            assert "3분 완곡 MV" in txt
            assert "매주 금요일 저녁 6시 정규 15분 사연 라디오" in txt
            assert "https://paradise-hero.com/go/yt-a" in txt
            for banned in ("화·금", "화요일", "황영웅", "임영웅"):
                assert banned not in txt, f"Banned token {banned!r} in HERO {song['song_id']} {surface}"
        assert "https://paradise-hero.com/go/ig" in copy["desc"]

        bridge = phg.build_short_link_bridge_audit("HERO", copy["desc"], copy["pinned_comment"])
        assert bridge["bridge_ok"] is True, f"HERO {song['song_id']} bridge audit failed: {bridge}"

    # 4. HERO cover metric badge pool must NOT contain stale `화·금`
    for idx in range(10):
        sub = cpr._pick_cover_metric_badge("HERO", idx, "SLOT_A")
        assert "화·금" not in sub, f"Stale 화·금 in cover badge: {sub}"
