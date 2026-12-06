#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Integration Tests for 2026-12-04 4 Prescriptions
(November Stalled Video Views Revival):
  - Prescription 1: `revive_nov_stalled_shorts.py` (0 deletes, 0 re-uploads, <=15 cap,
                    all replacement titles & playlists pass Hard Gate + Zero-Hangul)
  - Prescription 2: Bulletin/manual opening ban (`promo_hard_gate.py`, `taste_evaluator.py`)
                    + plain-language <=15-word loss hooks on `TOM` & `GBA`
  - Prescription 3: 1080x1920 Saveable 3-Line Comparison Table Card (all 5 divs, zero □ tofu,
                    Zero-Hangul EN/JA, zero banned/affiliate terms)
  - Prescription 4: Seamless loop ending script + final 2.5s safe-zone DM Share & 2-Choice Vote overlay
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict

import pytest
from PIL import Image, ImageDraw

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import revive_nov_stalled_shorts as rev  # noqa: E402
import taste_evaluator as te  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def test_prescription2_bulletin_manual_opening_gate_and_taste_penalty() -> None:
    bad_titles = [
        ("GBA", "最新恐怖指数メモ：50代・60代の新NISA｜半導体-34.2%局面 #Shorts"),
        ("GBA", "【実画面ガイド】毎日無料の米国半導体・恐怖と強欲指数＆新NISA25年統計の使い方"),
        ("TOM", "SMH Gauge 4.7/100 (-34.2%): SMH Solo vs SMH x XLV Crash History #Shorts"),
        ("TOM", "Drawdown History: Retiring Into a -34.2% Chip Drop? #Shorts"),
        ("TOM", "Why 60/40 Long Bonds Underperformed in 2022 #Shorts"),
        ("KFK", "영양제 광고 없는 1분 무료 질병관리청 예상키 실화면 안내"),
        ("KFK", "질병청 성장 체크 · 아침마다 입술이 바짝 마르는 초등 아이 #Shorts"),
        ("KFG", "How to Check Your Child's Real Growth Pace in 60 Seconds (US CDC 2000 Walkthrough)"),
    ]
    for div, bad_t in bad_titles:
        ok_bm, errs_bm = phg.check_bulletin_manual_opening_gate(bad_t)
        assert not ok_bm, f"Bulletin/manual title should be BLOCKED: {bad_t}"
        assert errs_bm
        ok_tb, _ = phg.check_textbook_opening_gate(bad_t)
        assert not ok_tb

        ev = te.evaluate_taste(div, bad_t, f"{bad_t} Check our free link.", speech_bubble="Check", cta="Free check")
        assert ev["breakdown"]["item1_concreteness_25"]["score"] <= 3
        assert ev["breakdown"]["item1_concreteness_25"]["bulletin_manual_hits"]

    # Upgraded TOM & GBA loss-aversion hooks MUST pass cleanly with zero Hangul & zero jargon bulletins
    snap = {
        "as_of_date": "2026-12-04",
        "score": 6.7,
        "score_str": "6.7",
        "label_en": "Extreme Fear",
        "label_ja": "極度の恐怖",
        "drawdown_52w_pct": "-31.9%",
        "rot_20d_pct": "-20.4%",
        "prices": {"SMH": 440.0, "XLV": 184.0, "QQQ": 650.0, "VIX": 21.0},
    }
    for slot in ("SLOT_A", "SLOT_B"):
        for seed in range(5):
            pkg = cpr.build_tom_daily_smh_fg_briefing_package(snap, slot_id=slot, rot_q_seed=seed)
            ok_bm, errs = phg.check_bulletin_manual_opening_gate(pkg["yt_title"])
            assert ok_bm, f"TOM {slot} seed={seed} tripped bulletin gate: {pkg['yt_title']} -> {errs}"
            words = [w for w in re.sub(r"#\S+", "", pkg["yt_title"]).split() if w.strip("-—–")]
            assert len(words) <= 15, f"TOM title > 15 words ({len(words)}): {pkg['yt_title']}"
            assert not HANGUL_RE.search(pkg["yt_title"] + pkg["spoken_script"])

    for ht in ("loss", "curiosity", "self", "pattern", "proof"):
        for slot in ("SLOT_A", "SLOT_B"):
            nt, nb, nd, _ = cpr.apply_live_smh_fg_timeliness_hook("GBA", "t", "body", "t\n\nb\n\nc", ht, slot, snap)
            ok_bm, errs = phg.check_bulletin_manual_opening_gate(nt)
            assert ok_bm, f"GBA {ht}/{slot} tripped bulletin gate: {nt} -> {errs}"
            assert not HANGUL_RE.search(nt + nb)
            ok_hg, hg_errs = phg.check_promo_hard_gate("GBA", nt, surface="youtube_title")
            assert ok_hg, f"GBA {ht}/{slot} hard gate failed: {hg_errs}"


def test_prescription3_saveable_3line_comparison_card_all_5_divs(tmp_path: Path) -> None:
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        out_p = tmp_path / f"save_card_{div}.png"
        meta = zv.render_saveable_3line_comparison_card_png(div, out_p)
        assert out_p.exists() and out_p.stat().st_size > 20_000
        with Image.open(out_p) as im:
            assert im.size == (1080, 1920)
            assert im.mode == "RGB"
        assert meta["row_count"] == 3
        assert "□" not in meta["text_all"]
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(meta["text_all"])
        ok_hg, errs = phg.check_promo_hard_gate(div, meta["text_all"], surface="youtube_title")
        assert ok_hg, f"3-line card failed hard gate for {div}: {errs}"


def test_prescription4_seamless_loop_and_share_vote_safezone_overlay(tmp_path: Path) -> None:
    # Standing Directive #61: Complete grammatical closers with proper terminal punctuation (0 dangling mid-clause fragments!)
    for div, sample, expected_tail in [
        ("TOM", "Leaving $100K idle costs years of income. Thanks for watching!", "Check your 25-year stress test at the link below."),
        ("KFG", "Open-mouth sleep quietly disrupts deep sleep. Subscribe for more!", "Run the free 30-second US CDC check at the link below."),
        ("GBA", "朝9時の成行注文は隠れ損失になります。ご視聴ありがとうございました。", "下のリンクから30秒で新NISAの25年統計を確認できます。"),
        ("KFK", "침실 온도 2도만 낮춰도 밤사이 성장 리듬이 달라집니다. 이상입니다.", "아래 링크에서 광고 없이 1분 무료 예상키를 바로 확인해 보세요."),
        ("HERO", "어머님께 바치는 백운호 노래입니다. 시청해 주셔서 감사합니다.", "화면 아래 동그란 백운호 사진 누르시고 첫 줄 파란 글씨 터치하세요."),
    ]:
        looped = phg.build_seamless_loop_script(div, sample)
        assert looped.endswith(expected_tail), f"{div} unexpected ending: {looped!r}"
        assert not phg.DANGLING_TRUNCATED_ENDING_RE.search(looped)
        # Idempotent — calling twice never duplicates closer
        assert phg.build_seamless_loop_script(div, looped) == looped
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(looped)

    # Render final-2.5s share/vote CTA box for all 5 divs without crashing or leaking Hangul/tofu
    for div, lang in [("TOM", "en"), ("KFG", "en"), ("GBA", "ja"), ("HERO", "ko"), ("KFK", "ko")]:
        txt = phg.ENDING_SHARE_VOTE_BY_DIV[div]
        assert "□" not in txt
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(txt)
        ok_hg, errs = phg.check_promo_hard_gate(div, txt, surface="youtube_title")
        assert ok_hg, f"Share/vote line blocked for {div}: {errs}"
        im = Image.new("RGBA", (1080, 1920), (14, 24, 20, 255))
        zv.draw_safezone_ending_cta_box(ImageDraw.Draw(im), div, lang, width=1080, height=1920, share_vote_mode=True)
        out_p = tmp_path / f"sv_{div}.png"
        im.save(out_p)
        assert out_p.exists() and out_p.stat().st_size > 5_000


def test_prescription1_revive_nov_stalled_shorts_safety_locks_and_dry_run(tmp_path: Path) -> None:
    assert rev.ALLOW_VIDEO_DELETE is False
    assert rev.ALLOW_REUPLOAD is False
    assert rev.MAX_TITLE_UPDATES_PER_RUN <= 15

    # Ensure zero videos.delete or videos.insert exist in source code!
    src = (CLOUD_DIR / "revive_nov_stalled_shorts.py").read_text(encoding="utf-8")
    assert "videos.delete" not in src.replace("never calls `videos.delete`", "")
    assert "videos.insert" not in src.replace("never calls `videos.insert`", "")

    # Dry-run across all 5 divisions validates EVERY replacement title & all 5 official playlists
    res = rev.run_revival(
        target_divs=["TOM", "KFG", "GBA", "HERO", "KFK"],
        dry_run=True,
        max_updates=15,
        ledger_path=tmp_path / "ledger.json",
    )
    assert res["errors"] == [], f"Dry-run validation errors: {res['errors']}"
    assert 10 <= len(res["titles_planned"]) <= 15
    assert len(res["playlists"]) == 5
    for pl in res["playlists"]:
        assert pl["video_count"] >= 5
