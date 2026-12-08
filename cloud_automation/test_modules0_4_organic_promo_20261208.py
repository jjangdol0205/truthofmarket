#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Verification & Regression Suite for Modules 0-4 + 2026-12-08 External Audit Fixes:
  - Bluesky decimal spacing (`(?<!\\d)\\.(?!\\d)`) & sentence splitting (`(?<!\\d)\\.(?:\\s+|$)`)
  - Bluesky live `/data/smh_fg_latest.json` freshness guard (<= 2 trading days)
  - Bluesky image-post self-reply pointer (`↓ Free 60s stress-test link in reply`)
  - Bluesky Module 1 TOM/KFG whitelist, mourning/epidemic Hard Skip, 72h author/topic cooldown, zero-URL reply
  - Module 0/2 `reels_frame_spec.py` (900x1250 safe box, <=0.13s numeric hook, >=85 taste, Option 2 cover)
  - Module 0/4 `caption_check.py` (R1-R5, line-5 @handle, #70 price lock, atomic CJK wrap, Graph API readback)
  - Module 3 Pinterest 1000x1500 visual anchor PNGs (TOM/KFG/GBA only, HERO/KFK hard-blocked)
  - Module 5 GBA note.com Japanese drafts in `3사업부/note_drafts/` (Zero-Hangul, zero advisory terms)
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bluesky_x_official_publisher as bsky
import caption_check as cc
import gba_note_draft_generator as gba_note
import pinterest_visual_anchor_pins as pin_anc
import reels_frame_spec as rfs


def test_bluesky_decimal_spacing_and_sentence_split_regression() -> None:
    # Bug #1: preserve `3.5 inch` and `2.0 to 2.6`, NEVER `3. 5` or `2. 0`
    broken = "Kids spread 3. 5 inch around mid-parental height and grow 2. 0 to 2. 6 in/yr.Next check US CDC."
    fixed = bsky.normalize_decimal_safe_text(broken)
    assert "3.5 inch" in fixed and "2.0 to 2.6" in fixed, fixed
    assert "3. 5" not in fixed and "2. 0" not in fixed and "2. 6" not in fixed, fixed
    assert "in/yr. Next" in fixed, fixed

    # Bug #2: `0.01%` must NEVER split at `0.` under 300-char sentence clamping!
    tom_text = (
        "Leaving safety cash in a 0.01% broker sweep quietly loses $3,310 a year on $100K "
        "while SGOV short Treasuries yield 3.32% as of Dec 2026. "
        "Across 2000-2025 drawdowns, a 24-month SGOV cash sleeve cut balanced recovery from 56 months to 17 months."
    )
    sents = bsky.split_complete_sentences_decimal_safe(tom_text)
    assert len(sents) == 2, f"Expected 2 intact sentences, got {len(sents)}: {sents}"
    assert "0.01%" in sents[0] and "3.32%" in sents[0], sents[0]
    assert not sents[0].endswith("0."), sents[0]

    # Simulate 300-char clamping with decimal right around boundary
    spec = bsky.build_social_post_spec("TOM", "bsky", date_str="2026-12-09", bsky_track="reply")
    assert len(spec["text"]) <= 300, len(spec["text"])
    assert "0. 01" not in spec["text"] and not spec["text"].endswith("0."), spec["text"]
    assert "↓ Free 60s stress-test link in reply" in spec["text"], spec["text"]


def test_bluesky_smh_fg_freshness_guard() -> None:
    # Fresh live JSON check (`truthofmarket.com` & `getbreakai.com`)
    for div in ("TOM", "GBA"):
        snap = bsky.fetch_live_smh_fg_latest(div, today_date="2026-12-08", max_trading_days=2, strict=True)
        assert snap is not None
        assert snap["as_of_date"] >= "2026-12-07"
        assert snap["trading_day_lag"] <= 2
        assert snap["smh_price"] > 0

    # Stale >2 trading days guard check
    assert bsky.count_trading_days_between("2026-12-02", "2026-12-08") == 4
    assert bsky.count_trading_days_between("2026-12-04", "2026-12-07") == 1  # Weekend excluded!
    assert bsky.count_trading_days_between("2026-12-07", "2026-12-08") == 1


def test_bluesky_module1_whitelist_blacklist_and_72h_cooldown() -> None:
    assert len(bsky.get_bsky_whitelist_handles("TOM")) == 12
    assert len(bsky.get_bsky_whitelist_handles("KFG")) == 6

    # Permanently excluded accounts blocked
    r_ex1 = bsky.evaluate_bsky_engagement_candidate("KFG", "peterhotezmdphd.bsky.social", "child height growth chart")
    r_ex2 = bsky.evaluate_bsky_engagement_candidate("KFG", "tom.medsky", "child height growth chart")
    assert not r_ex1["eligible"] and "permanently_excluded" in r_ex1["reason"]
    assert not r_ex2["eligible"] and "permanently_excluded" in r_ex2["reason"]

    # Mourning / epidemic / vaccine / politics 100% Hard Skip
    for bad_txt in [
        "So sad to hear our mentor passed away today, RIP.",
        "New measles outbreak reported; check vaccine schedule.",
        "New tariff election debate impacts markets.",
    ]:
        ev = bsky.evaluate_bsky_engagement_candidate("TOM", "bencarlson007.bsky.social", bad_txt)
        assert not ev["eligible"] and ev["reason"].startswith("hard_skip_blacklist"), ev

    # Off-finance gym/HGTV post on Ben Carlson skipped!
    ev_off = bsky.evaluate_bsky_engagement_candidate("TOM", "bencarlson007.bsky.social", "Just saw HGTV on a gym TV this morning")
    assert not ev_off["eligible"] and ev_off["reason"] == "tom_topic_mismatch_off_finance", ev_off

    # Eligible finance post + 72h same-author & same-topic cooldown enforcement
    now_u = dt.datetime(2026, 12, 8, 12, 0, tzinfo=dt.timezone.utc)
    ledger = {
        "whitelist_replies": [
            {
                "division": "TOM",
                "author_handle": "bencarlson007.bsky.social",
                "topic_key": "tom:sgov",
                "replied_at_utc": (now_u - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": "published_live",
            }
        ]
    }
    ev_auth_cd = bsky.evaluate_bsky_engagement_candidate("TOM", "bencarlson007.bsky.social", "Retirement drawdown math in bear markets", ledger=ledger, now_utc=now_u)
    assert not ev_auth_cd["eligible"] and "author_cooldown_72h" in ev_auth_cd["reason"], ev_auth_cd

    ev_top_cd = bsky.evaluate_bsky_engagement_candidate("TOM", "fullcarry.net", "Short treasury SGOV cash yields this quarter", ledger=ledger, now_utc=now_u)
    assert not ev_top_cd["eligible"] and "topic_cooldown_72h" in ev_top_cd["reason"], ev_top_cd

    ev_ok = bsky.evaluate_bsky_engagement_candidate("TOM", "fullcarry.net", "Sequence of returns drawdown in retirement portfolios", ledger=ledger, now_utc=now_u)
    assert ev_ok["eligible"], ev_ok

    # Zero-URL statistical replies for TOM & KFG
    for div, auth, parent in [
        ("TOM", "fullcarry.net", "SGOV treasury yield vs cash sweep"),
        ("KFG", "jessicacalarco.com", "Pre-puberty child height percentile growth spurt"),
    ]:
        rep = bsky.build_bsky_whitelist_reply_text(div, auth, parent)
        assert "http://" not in rep and "https://" not in rep and "/go/" not in rep, rep
        assert ("@truthofmarket.com" if div == "TOM" else "@kisfitglobal.com") in rep, rep


def test_module0_2_4_reels_spec_and_caption_check_and_graph_readback() -> None:
    # Reels 900x1250 safe area, 0.13s hook, >=85 taste, Option 2 cover
    ok_f = rfs.validate_reels_frame_spec("TOM", [(60, 250, 960, 1500)], 0.10, "SGOV 3.32% vs 0.01% cash sweep", 93)
    assert ok_f["ok"], ok_f
    bad_f = rfs.validate_reels_frame_spec("KFG", [(20, 200, 1020, 1600)], 0.25, "Hello everyone today we discuss", 75, True, 0.4)
    assert not bad_f["ok"]
    assert any("OUT_OF_900x1250" in e for e in bad_f["errors"])
    assert any("FIRST_NUMERIC_HOOK_TOO_LATE" in e for e in bad_f["errors"])
    assert any("TASTE_BELOW_85" in e for e in bad_f["errors"])
    assert any("COVER_OPTION2_DARK_SCRIM" in e for e in bad_f["errors"])

    # Atomic CJK wrap protects `600万円` and `-27.8%`
    img = Image.new("RGB", (600, 300), (255, 255, 255))
    dr = ImageDraw.Draw(img)
    f_ja = cc.load_cross_platform_font("ja", 36, bold=True)
    lines, _ = cc.wrap_text_atomic_tokens(dr, "つみたて600万円と最大下落-27.8%の比較表", f_ja, max_w=260, lang="ja")
    joined = "|".join(lines)
    assert "600万円" in joined and "-27.8%" in joined, joined

    # IG Caption R1-R5 + #70 + Graph API readback
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        cap = cc.build_canonical_5line_ig_caption(div, "", "2000-2025 verified reference data.")
        chk = cc.check_ig_caption_5rules(div, cap)
        assert chk["ok"], f"{div}: {chk}"
        rb = cc.verify_ig_post_readback_graph_api(
            div, "18000000000000001", "dummy", expected_slide_count=5,
            http_getter=lambda _u, _c=cap: {
                "id": "18000000000000001",
                "caption": _c,
                "media_type": "CAROUSEL_ALBUM",
                "permalink": "https://www.instagram.com/p/test/",
                "timestamp": "2026-12-08T08:00:00+0000",
                "children": {"data": [{"id": str(i), "media_type": "IMAGE"} for i in range(5)]},
            },
        )
        assert rb["ok"] and rb["children_count"] == 5, rb

    # Negative caption checks (R1 link on line 1, #70 price leak, R4 missing handle)
    bad_r1 = cc.check_ig_caption_5rules("KFK", "@kids_fit1 프로필 링크 https://kidsfit.co.kr/go/ig\n본문\n저장하세요\n#키즈핏\n👉 @kids_fit1 터치 → 프로필 상단 링크")
    assert not bad_r1["ok"] and any("R1_" in e for e in bad_r1["errors"])
    bad_p70 = cc.check_ig_caption_5rules("KFK", "초등 3학년 책상 밑 발 확인하세요\n단건 9,900원 리포트\n저장하세요\n#키즈핏\n👉 @kids_fit1 터치 → 프로필 상단 링크")
    assert not bad_p70["ok"] and any("DIRECTIVE70_PRICE" in e for e in bad_p70["errors"])


def test_module3_pinterest_anchors_and_module5_note_drafts() -> None:
    # Korean divisions strictly blocked from Pinterest
    for bad_div in ("HERO", "KFK"):
        try:
            pin_anc.assert_global_pin_div(bad_div)
            raise AssertionError(f"{bad_div} should be blocked")
        except pin_anc.PinterestAnchorBlockedError:
            pass

    # Verify all 6 rendered 1000x1500 anchor PNGs
    out_dir = ROOT / "data" / "pinterest_renders" / "anchors_20261208"
    expected_pngs = [
        "TOM_E1_donut_1000x1500.png",
        "TOM_E2_3donuts_1000x1500.png",
        "TOM_L1_3bucket_1000x1500.png",
        "KFG_C1_us_cdc_curve_1000x1500.png",
        "KFG_C2_age_table_1000x1500.png",
        "GBA_G1_nisa_donut_1000x1500.png",
    ]
    for fn in expected_pngs:
        p = out_dir / fn
        assert p.exists(), f"Missing pin PNG: {p}"
        with Image.open(p) as im:
            assert im.size == (1000, 1500), f"Bad size for {fn}: {im.size}"

    # Verify both GBA note.com drafts locally (Zero-Hangul, zero advisory violations, live 12/07 data)
    draft_dir = ROOT / "3사업부" / "note_drafts"
    for fn in (gba_note.DRAFT_1_FILENAME, gba_note.DRAFT_2_FILENAME):
        p = draft_dir / fn
        assert p.exists(), f"Missing note draft: {p}"
        txt = p.read_text(encoding="utf-8")
        res = gba_note.validate_ja_note_draft(txt, min_chars=2400)
        assert res["ok"] and res["hangul_count"] == 0 and res["advisory_violations"] == 0
        assert "$423.32" in txt and "$185.34" in txt and "$100.47" in txt


if __name__ == "__main__":
    tests = [
        test_bluesky_decimal_spacing_and_sentence_split_regression,
        test_bluesky_smh_fg_freshness_guard,
        test_bluesky_module1_whitelist_blacklist_and_72h_cooldown,
        test_module0_2_4_reels_spec_and_caption_check_and_graph_readback,
        test_module3_pinterest_anchors_and_module5_note_drafts,
    ]
    for fn in tests:
        fn()
        print(f"  [PASS] {fn.__name__}")
    print(f"ALL_TESTS_PASSED: {len(tests)}/{len(tests)}")
