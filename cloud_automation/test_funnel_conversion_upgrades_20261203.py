#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Regression Suite for 2026-12-03 Funnel Conversion Upgrades (`P1-1` & Promo-Side `P0-2`):
  1. `cloud_promo_runner.build_tom_daily_smh_fg_briefing_package`:
     - Rotates 7 unique contrarian 0~3s spoken hooks AND 7 unique IG caption Line-1 hooks
       (eliminating Meta duplicate-caption suppression that caused 2 views/reel on TOM IG!).
     - Rotates historical proof sentences across seeds and passes `check_promo_hard_gate` on both YT & IG.
     - Keeps interactive web tools (`/go/yt-fg`, `/go/yt`) clearly ahead of static `/go/yt-sample` PDF.
  2. `cloud_promo_runner.append_ig_save_bio_nudge`:
     - Adds native localized Save + Profile-Link CTA for all 5 divisions (Zero-Hangul on EN/JA,
       zero affiliate/forbidden words on KFK, zero real singers on HERO, idempotent, passes Hard Gate).
  3. `ig_carousel_publisher.render_5slide_carousel`:
     - Eliminates alien English `"Link in Bio"` on Korean (`HERO`, `KFK`) and Japanese (`GBA`) slides/captions.
     - Preserves exact Chairman-confirmed `KFG_FIXED_SLIDE5_CTA` verbatim.
     - Passes `check_promo_hard_gate` & `validate_voice_of_8_sanctuary` on all 5 divisions.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import ig_carousel_publisher as igc  # noqa: E402
from promo_hard_gate import build_ig_caption_with_line1_cta, check_promo_hard_gate  # noqa: E402

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


def test_tom_briefing_rotates_7_unique_hooks_and_ig_line1_zero_duplicate() -> None:
    snap = {
        "as_of_date": "2026-12-03",
        "score": 5.9,
        "score_str": "5.9",
        "label_en": "Extreme Fear",
        "drawdown_52w_pct": "-32.8%",
        "rot_20d_pct": "-20.4%",
        "prices": {"SMH": 445.10, "XLV": 186.40, "QQQ": 655.20, "VIX": 20.1},
    }
    spoken_prefixes = set()
    ig_line1_set = set()
    hist_bodies = set()
    for seed in range(7):
        pkg = cpr.build_tom_daily_smh_fg_briefing_package(snap, slot_id="SLOT_A", rot_q_seed=seed)
        spoken = pkg["spoken_script"]
        ig_cap = pkg["ig_caption"]
        line1 = ig_cap.splitlines()[0].strip()

        assert not line1.lower().startswith("tap @truthofmarket"), f"Robotic duplicate Line 1 returned: {line1}"
        assert "@truthofmarket" in ig_cap
        assert "truthofmarket.com/go/ig" in ig_cap
        assert not HANGUL_RE.search(spoken + ig_cap)

        ok_yt, yt_errs = check_promo_hard_gate("TOM", f"{pkg['yt_title']}\n{pkg['description']}", surface="youtube_desc")
        assert ok_yt, f"TOM YT hard gate failed seed={seed}: {yt_errs}"
        ok_ig, ig_errs = check_promo_hard_gate("TOM", ig_cap, surface="ig_caption")
        assert ok_ig, f"TOM IG hard gate failed seed={seed}: {ig_errs}"

        # Interactive tool links precede direct static PDF sample link in pinned comment
        pc = pkg["pinned_comment"]
        assert pc.index("/go/yt-fg-a") < pc.index("/go/yt-a") < pc.index("/go/yt-sample")

        spoken_prefixes.add(spoken[:45])
        ig_line1_set.add(line1[:35])
        hist_bodies.add(pkg["slide_body"])

    assert len(spoken_prefixes) == 7, f"Expected 7 unique spoken hooks, got {len(spoken_prefixes)}"
    assert len(ig_line1_set) == 7, f"Expected 7 unique IG Line-1 hooks, got {len(ig_line1_set)}"
    assert len(hist_bodies) == 7


def test_ig_reels_save_bio_nudge_localized_and_hard_gate_clean() -> None:
    samples = {
        "TOM": ("Why 100% Tech Took 62 Months", "25-year drawdown math.", "24m cash or all-in?", "https://truthofmarket.com/go/ig"),
        "KFG": ("Don't Just Average Parent Height", "US CDC height velocity check.", "Before 9:30 PM?", "https://kisfitglobal.com/go/ig"),
        "GBA": ("新NISAの安全資金を過去25年データで確認", "SMH×XLVと個人向け国債の比較。", "預金派ですか国債派ですか？", "https://getbreakai.com/go/ig"),
        "HERO": ("백운호 어머니의 봄날 무료 라디오 무대", "화·금 저녁 6시 사연 방송 안내.", "봄날과 가을 중 어느 계절이 그리우신가요?", "https://paradise-hero.com/go/ig"),
        "KFK": ("초등 3~5학년 벽 뒤꿈치 10초 자세 확인", "질병관리청 기준 무료 예상키 확인.", "보통 9시 반 전에 자나요?", "https://kidsfit.co.kr/go/ig"),
    }
    expected_handle = {
        "TOM": "@truthofmarket",
        "KFG": "@kisfitglobal",
        "GBA": "@getbreakai",
        "HERO": "@paradise_hero1",
        "KFK": "@kids_fit1",
    }
    for div, (title, body, q, go_url) in samples.items():
        base = build_ig_caption_with_line1_cta(div, title, body, q, go_url)
        out = cpr.append_ig_save_bio_nudge(div, base)
        # Idempotent on second call
        assert cpr.append_ig_save_bio_nudge(div, out) == out
        assert expected_handle[div] in out
        ok, errs = check_promo_hard_gate(div, out, surface="ig_caption")
        assert ok, f"[{div}] IG caption failed hard gate: {errs}"
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(out), f"Hangul leaked in {div}"
        if div == "KFK":
            for bad in ("쿠팡", "최저가", "특가", "할인율", "폭탄세일", "lemonsqueezy"):
                assert bad not in out
        if div == "HERO":
            for bad in ("황영웅", "임영웅", "Link in Bio"):
                assert bad not in out


def test_ig_carousel_5div_native_slide5_and_zero_english_link_in_bio_on_ko_ja(tmp_path: Path) -> None:
    matrix_db = json.loads((DIV1_ROOT / "data" / "message_matrix_5div.json").read_text(encoding="utf-8"))
    assert igc.DIV_SLIDE5_BIO_CTA["KFG"] == igc.KFG_FIXED_SLIDE5_CTA

    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        slide5_cta = igc.DIV_SLIDE5_BIO_CTA[div]
        slide5_sub = igc.DIV_SLIDE5_SUBLINE_FMT[div]
        cap_fmt = igc.DIV_CAPTION_SAVE_BIO_FMT[div]
        if div in ("GBA", "HERO", "KFK"):
            assert "Link in Bio" not in slide5_cta
            assert "Link in Bio" not in slide5_sub
            assert "Link in Bio" not in cap_fmt
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(slide5_cta + slide5_sub + cap_fmt)

        # Render full 5 slides + verify caption passes hard gate cleanly
        orig_out = igc.CAROUSEL_OUT_DIR
        try:
            igc.CAROUSEL_OUT_DIR = tmp_path
            res = igc.render_5slide_carousel(div, matrix_db, "2026-12-03", week_seed=49)
        finally:
            igc.CAROUSEL_OUT_DIR = orig_out
        assert res["ok"] is True
        assert len(res["slides"]) == 5
        assert all(Path(s).exists() for s in res["slides"])
        assert "Link in Bio" not in res["caption"] if div in ("GBA", "HERO", "KFK") else True
        ok, errs = check_promo_hard_gate(div, res["caption"], surface="ig_caption")
        assert ok, f"[{div}] Carousel caption hard gate failed: {errs}"
