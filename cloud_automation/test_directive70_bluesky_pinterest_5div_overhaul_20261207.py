#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standing Directive #70 + Batches 1-6 (2026-12-07 11:28-11:59 KST Chairman Mega-Release)
Comprehensive Regression & Non-Mocked Verification Suite:
  1. Bluesky 3 Quality Guards & Remediation Ops:
     - `BLUESKY_THIRD_PARTY_AUTO_REPLY_ENABLED is False`
     - SECURE 2.0 RMD age 73 / 2033 age 75 (Hard Reject age 70 / 70.5 / 72)
     - Japan New NISA `生涯1,800万円` / `成長1,200万円` / `つみたて600万円` / `年間360万円` (Hard Reject wrong cap)
     - Zero ellipsis truncation (`…` / `...`) + `<=300` graphemes + 14-day duplicate headline/sentence blocker
     - Dynamic KFG card eyebrow/rows + 30~90s contextual self-reply (zero boilerplate)
     - `bluesky_profile_and_cleanup_ops.py` 4-element profile specs (`avatar_*`, `banner_*`), verbatim TOM reply & zero-link GBA thank-you
  2. Pinterest `1000x1500` Mobile-236px Template:
     - TOM / KFG / GBA render clean `1000x1500` vertical posters with <=8w EN titles and zero `$8.99` paid price leak
  3. 5사업부 KFK Naver Clip Permanent Freeze + No Vague Search + Separate YT/IG End-Cards:
     - `KFK_NAVER_CLIP_PERMANENTLY_FROZEN is True` & zero `_NaverClip_Clean.mp4`
     - `KFK_VAGUE_BRAND_SEARCH_RE` Hard Reject (`네이버에 키즈핏 검색`)
     - KFK YT end-card vs KFK IG emerald non-yellow end-card (zero yellow pixels / zero `/go/yt`) + KFK Line-1 IG CTA
     - KFK `'성장판 잠김'` excessive medical fear Hard Reject
  4. 1사업부 TOM Single-Snapshot Gauge Parity + Shorts Link-Comment OFF + End-Card:
     - `YT_SHORTS_LINK_COMMENT_ENABLED is False` (keeps Long-Form clickable comments)
     - TOM Shorts end-card `"Tap @TruthOfMarketUS → Tap first link in profile"`
     - `real_ui_mobile_recorder` SVG-gauge-vs-DOM-text split detector present
  5. 2사업부 KFG Brand Unification + Word-Complete <=70-Char YT Titles + 0px Overlap:
     - `'KISFIT Bio Labs'` Hard Reject
     - `format_clean_complete_yt_title()` fixes mid-word cut like `'growth wave is c #Shorts'` and passes `assert_yt_title_complete_70()`
     - `render_minimal_single_metric_focus_mp4("KFG", ...)` verifies `overlap_detected is False`
  6. 3사업부 GBA & 4사업부 HERO + Standing Directive #70 Global 4 Rules:
     - GBA standalone `恐怖指数` & Korean translationese `力が消えます` Hard Reject + TTS replacement `目減りします` -> `めべりします`
     - HERO health-supplement affiliate pitch (`어머님필수`, `무릎과 눈이`, `관절·홍삼·루테인`) Hard Reject + Friday 18:00 schedule alignment
     - `#70` `SNS_PAID_PRICE_PREEXPOSURE_RE` Hard Reject across all 5 divisions (`9,900원`, `19,900원`, `39,000원`, `$8.99`, `$9`, `$29/mo`, `$199/yr`, `¥1,480`, `¥4,400`, `¥29,800`)
     - IG Cover `render_dynamic_reel_cover_png()` verifies `horizontal_clip is False` across all 5 divisions
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
WORKSPACE_ROOT = DIV1_ROOT.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_profile_and_cleanup_ops as bops  # noqa: E402
import bluesky_x_official_publisher as bsx  # noqa: E402
import build_pinterest_rss_feeds as pin_rss  # noqa: E402
import cloud_promo_runner as runner  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import real_ui_mobile_recorder as rui  # noqa: E402
import written_promo_engine as wpe  # noqa: E402
import zero_ai_video_composer as zvc  # noqa: E402


def test_batch1_bluesky_3_guards_profiles_and_ops_dry_run(tmp_path: Path) -> None:
    assert bsx.BLUESKY_THIRD_PARTY_AUTO_REPLY_ENABLED is False

    # Guard 1: Current law fact gate (US SECURE 2.0 RMD 73/75 & JP New NISA 1800万/1200万/600万/360万)
    with pytest.raises(bsx.BlueskyFactGateBlockedError):
        bsx.assert_bsky_current_law_facts(
            "TOM", "Why retirees over 70 face RMD surprises in volatile tech years."
        )

    good_rmd = bsx.assert_bsky_current_law_facts(
        "TOM", "Under SECURE 2.0, RMD starts at age 73 today and rises to age 75 in 2033."
    )
    assert "73" in good_rmd and "2033" in good_rmd

    with pytest.raises(bsx.BlueskyFactGateBlockedError):
        bsx.assert_bsky_current_law_facts(
            "GBA", "新NISAの生涯非課税枠1,200万円の上限ルールを50代から点検。"
        )

    good_nisa = bsx.assert_bsky_current_law_facts(
        "GBA", "新NISAの生涯非課税枠1,800万円（成長投資枠1,200万円・つみたて投資枠600万円・年間360万円）を冷静に整理。"
    )
    assert "1,800万円" in good_nisa

    # Guard 2: Zero ellipsis truncation & <=300 graphemes + 14-day duplicate block
    with pytest.raises(bsx.BlueskyTruncationBlockedError):
        bsx.assert_bsky_no_truncation("Why retirees over 70 chase… #Retirement")

    clean_post = bsx.assert_bsky_no_truncation(
        "Balanced 50/50 portfolios recovered in 17 months vs 56 months for all-tech. #Retirement"
    )
    assert clean_post.endswith("#Retirement")

    ledger = {
        "posts": [
            {
                "division": "TOM",
                "platform": "bsky",
                "status": "published_live",
                "date": "2026-12-05",
                "headline": "Why 24 Months of T-Bills Prevents Panic Selling",
                "first_sentence": "Why 24 Months of T-Bills Prevents Panic Selling during market drawdowns.",
            }
        ]
    }
    is_dup, reason = bsx.is_bsky_duplicate_within_14d(
        ledger,
        "TOM",
        "Why 24 Months of T-Bills Prevents Panic Selling",
        "Why 24 Months of T-Bills Prevents Panic Selling during market drawdowns.",
        "2026-12-07",
    )
    assert is_dup is True and reason

    # Guard 3: Dynamic KFG cards + 30~90s contextual self-reply (zero boilerplate)
    sp_kfg_0 = bsx.build_social_post_spec("KFG", "bsky", date_str="2026-12-07", week_seed=10, bsky_track="reply", card_out_dir=tmp_path)
    sp_kfg_1 = bsx.build_social_post_spec("KFG", "bsky", date_str="2026-12-08", week_seed=11, bsky_track="reply", card_out_dir=tmp_path)
    assert sp_kfg_0["reply_text"] != sp_kfg_1["reply_text"]
    assert "full free table and 2-page" not in sp_kfg_0["reply_text"].lower()
    assert 30 <= bsx.BLUESKY_SELF_REPLY_DELAY_MIN_SEC < bsx.BLUESKY_SELF_REPLY_DELAY_MAX_SEC <= 90

    # Profile assets (avatar + banner for all 3 accounts) exist & match display names
    for div_l in ("tom", "kfg", "gba"):
        av = CLOUD_DIR / "assets" / "bsky" / f"avatar_{div_l}.png"
        bn = CLOUD_DIR / "assets" / "bsky" / f"banner_{div_l}.png"
        assert av.exists() and av.stat().st_size > 5_000, f"Missing {av}"
        assert bn.exists() and bn.stat().st_size > 5_000, f"Missing {bn}"
    assert bops.BSKY_PROFILE_SPECS["KFG"]["displayName"] == "KISFIT Studio | US CDC Child Growth"
    assert bops.BSKY_PROFILE_SPECS["GBA"]["displayName"] == "新NISA・老後資産の統計研究室"

    # Verify exact verbatim correction reply & pure Japanese thank-you (0 URLs!)
    assert bops.TOM_RMD_CORRECTION_REPLY_TEXT == (
        "Thank you for catching that — under SECURE 2.0, the RMD age is 73, rising to 75 in 2033. "
        "Removing the outdated post so no one is misled."
    )
    assert "http" not in bops.GBA_OKANE_THANK_YOU_TEXT.lower() and "/go/" not in bops.GBA_OKANE_THANK_YOU_TEXT.lower()


def test_batch2_pinterest_1000x1500_mobile_236px_and_kfk_freeze(tmp_path: Path) -> None:
    # 2-A: Pinterest 1000x1500 posters for TOM, KFG, GBA (zero $8.99 price leak)
    samples = [
        {"div": "TOM", "headline": "Balanced Portfolio vs All-Tech Recovery", "subtitle": "2000-2025 CRASH RECOVERY", "bullets": ["17 mo", "vs 56 mo"]},
        {"div": "KFG", "headline": "Check Bone-Age Lag Before X-Ray", "subtitle": "CHECK BEFORE WRIST X-RAY", "bullets": ["$300", "30s FREE"]},
        {"div": "GBA", "headline": "50代の新NISA 安全枠設計", "subtitle": "新NISA 生涯非課税・成長1,200万", "bullets": ["1,800万円", "年360万円"]},
    ]
    for spec in samples:
        out_p = tmp_path / f"pin_{spec['div'].lower()}.png"
        sz = pin_rss.render_editorial_pin(spec, out_p)
        assert sz > 15_000 and out_p.exists()
        with Image.open(out_p) as im:
            assert im.size == (1000, 1500), f"{spec['div']} pin size mismatch: {im.size}"

    # Confirm pinterest_global_v5_publisher has ZERO `$8.99` or standalone `恐怖指数`
    pv5_src = (CLOUD_DIR / "pinterest_global_v5_publisher.py").read_text(encoding="utf-8")
    assert "$8.99" not in pv5_src
    assert "毎日更新・恐怖指数" not in pv5_src

    # 2-B: KFK Naver Clip permanently frozen in build_clean_real_yt_shorts_kfk.py
    kfk_script = WORKSPACE_ROOT / "5사업부" / "scripts" / "build_clean_real_yt_shorts_kfk.py"
    kfk_src = kfk_script.read_text(encoding="utf-8")
    assert "KFK_NAVER_CLIP_PERMANENTLY_FROZEN = True" in kfk_src
    assert "assert_kfk_script_no_vague_search" in kfk_src
    assert "out_clip =" not in kfk_src and "coupang-kidsfit.html" not in kfk_src

    # 2-C: KFK vague brand search blocked & distinct YT vs IG end-cards + Line-1 IG CTA
    ok_vague, errs_vague = phg.check_promo_hard_gate(
        "KFK", "지금 네이버에 키즈핏 검색해서 예상키를 확인하세요.", surface="youtube_desc"
    )
    assert not ok_vague and "kfk_vague_naver_brand_search_forbidden" in errs_vague

    ok_fear, errs_fear = phg.check_promo_hard_gate(
        "KFK", "밤 10시 넘기면 무릎 성장판 잠김이 시작됩니다.", surface="youtube_title"
    )
    assert not ok_fear and any("kfk_excessive_medical_fear_forbidden" in e for e in errs_fear)

    assert "설명란 첫 줄" in phg.KFK_ENDCARD_CTA_YT and "kidsfit.co.kr" in phg.KFK_ENDCARD_CTA_YT
    assert "@kids_fit1 프로필 링크 터치" in phg.KFK_ENDCARD_CTA_IG
    assert "/go/yt" not in phg.KFK_ENDCARD_CTA_IG

    # Render KFK IG emerald end-card & assert zero bright-yellow banner pixels
    canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    zvc.draw_kfk_ig_endcard_cta_box(draw, 1080, 1920, phg.KFK_ENDCARD_CTA_IG)
    # Scan banner band (Y=1450..1850) to verify zero bright yellow (R>220, G>200, B<80) pixels
    bright_yellow = 0
    for y in range(1450, 1850, 4):
        for x in range(80, 1000, 4):
            r, g, b, a = canvas.getpixel((x, y))
            if a > 120 and r > 220 and g > 200 and b < 80:
                bright_yellow += 1
    assert bright_yellow == 0, f"KFK IG endcard must NOT use bright yellow banner (found {bright_yellow} yellow px)!"


def test_batch3_4_tom_kfg_parity_titles_and_0px_overlap(tmp_path: Path) -> None:
    # Batch 3: TOM canonical 20.2 snapshot, Shorts link-comment OFF, TOM Shorts end-card
    assert runner.YT_SHORTS_LINK_COMMENT_ENABLED is False
    assert phg.ENDING_CTA_BY_DIV["TOM"] == "Tap @TruthOfMarketUS → Tap first link in profile"
    assert phg.ENDING_CTA_RELATED_1TAP_BY_DIV["TOM"] == "Tap @TruthOfMarketUS → Tap first link in profile"
    rui_src = (CLOUD_DIR / "real_ui_mobile_recorder.py").read_text(encoding="utf-8")
    assert "svg_gauge_vs_meta_split" in rui_src

    # Batch 4: KFG brand unification + <=70 char word-complete YT titles + 0px overlap
    ok_bio, errs_bio = phg.check_promo_hard_gate("KFG", "KISFIT Bio Labs height velocity report", surface="youtube_desc")
    assert not ok_bio and any("legacy_brand" in e for e in errs_bio)

    cut_raw = "When your child's growth wave is coming up before middle school check the real US CDC pace now #Shorts"
    fixed = phg.format_clean_complete_yt_title(cut_raw, max_chars=70, ensure_shorts_tag=True)
    ok_t, errs_t = phg.assert_yt_title_complete_70(fixed, max_chars=70)
    assert ok_t and not errs_t, f"Title gate failed: {fixed!r} -> {errs_t}"
    assert len(fixed) <= 70

    # Explicitly assert mid-word truncated title fails
    ok_bad_t, _ = phg.assert_yt_title_complete_70("Child's growth wave is c #Shorts")
    assert not ok_bad_t

    # KFG 0px overlap verification
    kfg_mp4, kfg_meta = rui.render_minimal_single_metric_focus_mp4(
        "KFG", tmp_path / "kfg_overlap_check.mp4", duration_sec=3.0
    )
    assert kfg_mp4.exists() and kfg_mp4.stat().st_size > 10_000
    assert kfg_meta.get("overlap_detected") is False


def test_batch5_6_gba_hero_and_directive70_global_rules(tmp_path: Path) -> None:
    # Batch 5 (GBA): standalone 恐怖指数 & Korean translationese 力が消えます Hard Reject
    ok_vix, errs_vix = phg.check_promo_hard_gate("GBA", "最新恐怖指数メモ：今朝の数字を確認", surface="youtube_title")
    assert not ok_vix and any("gba_vix_kyofu_shisu_forbidden" in e for e in errs_vix)

    ok_ok_sent, _ = phg.check_promo_hard_gate(
        "GBA", "米国半導体センチメント(Fear & Greed)メモ：25年データで確認", surface="youtube_title"
    )
    assert ok_ok_sent

    ok_kr, errs_kr = phg.check_promo_hard_gate("GBA", "インフレで現金の力が消えます。", surface="youtube_desc")
    assert not ok_kr and any("gba_korean_translationese" in e for e in errs_kr)
    norm_ja = phg.normalize_japanese_tts_text("インフレで現金の力が消えます。")
    assert "力が消えます" not in norm_ja and ("目減りします" in norm_ja or "めべりします" in norm_ja)

    # Batch 5 (HERO): health-supplement pitch Hard Reject & Friday 18:00 schedule alignment
    ok_supp, errs_supp = phg.check_promo_hard_gate(
        "HERO", "[어머님필수] 무릎과 눈이 튼튼하셔야 관절·홍삼·루테인 쇼핑", surface="youtube_title"
    )
    assert not ok_supp and any("hero_health_supplement_pitch_forbidden" in e for e in errs_supp)

    hero_llms = wpe.build_geo_llms_txt("HERO")
    assert "매주 금요일 저녁 6시" in hero_llms and "화·금·일" not in hero_llms
    # KFK llms.txt (on-site seo_article) must still succeed cleanly!
    kfk_llms = wpe.build_geo_llms_txt("KFK")
    assert "kidsfit.co.kr" in kfk_llms

    # Batch 6 (Directive #70): ZERO paid price pre-exposure across ALL 5 divisions on SNS surfaces
    price_probes = [
        ("TOM", "Grab our 14-page workbook ($9 Starter) or $29/mo club today."),
        ("TOM", "Annual research suite is $199/yr."),
        ("KFG", "Download the US CDC report for $8.99 or $19.99 6-month pass."),
        ("GBA", "完全版ワークブックは¥1,480買い切り、月額¥4,400です。"),
        ("KFK", "래피드 2단계 유료 패스 9,900원 / 19,900원 / 39,000원 안내"),
    ]
    for div, sample in price_probes:
        for surf in ("youtube_desc", "ig_caption", "bsky", "pinterest"):
            ok_p, errs_p = phg.check_promo_hard_gate(div, sample, surface=surf)
            assert not ok_p and "directive70_sns_paid_price_preexposure_forbidden" in errs_p, (
                f"Failed to block paid price on {div}/{surf}: {sample}"
            )

    # Batch 6 (#70): IG Cover zero horizontal clipping across all 5 divisions
    for div, hook in [
        ("TOM", "Balanced 50/50 vs All-Tech Recovery"),
        ("KFG", "Check Bone-Age Lag Before X-Ray"),
        ("GBA", "50代の新NISAで避けたい資産防衛ミス"),
        ("HERO", "어머니의 봄날 사연과 백운호 대표곡"),
        ("KFK", "밤 10시 이후 취침이 키성장에 미치는 영향"),
    ]:
        cov = runner.render_dynamic_reel_cover_png(div, hook, tmp_path / f"cov_{div.lower()}.png")
        assert cov["horizontal_clip"] is False, f"{div} IG cover clipped horizontally: {cov}"
        assert cov["cover_style"] == "option2_raw_photo_1line_shadow_only"
