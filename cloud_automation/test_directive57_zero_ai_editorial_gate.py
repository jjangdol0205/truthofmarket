#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_directive57_zero_ai_editorial_gate.py
Standing Directive #57 — Zero-AI v2 Editorial Hard Gate & Fleet Publishing 0-Hit Verification
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIV1_ROOT = ROOT.parent
HQ_ROOT = DIV1_ROOT.parent

for p in (
    ROOT,
    HQ_ROOT / "shorts_automation_hq",
    HQ_ROOT / "4사업부" / "scripts",
    HQ_ROOT / "mailing_crm_hq",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import promo_hard_gate as phg
import brevo_calculator_tag_sequences as bcts
import ig_carousel_publisher as igc
import flagship_longform_producer as flp
import written_promo_engine as wpe
import youtube_community_post_publisher as ycp
import package_youtube_metadata as pym


def test_directive57_ko_en_ja_v2_cliches_blocked() -> None:
    ko_bad = [
        "오늘의 은퇴 프로토콜을 공개합니다.",
        "반드시 알아야 할 성장 5계명입니다.",
        "두 ETF의 황금 배합 공식입니다.",
        "이 습관이 실질적 차이를 만들어냅니다.",
        "매일 점검하는 것이 핵심입니다.",
        "이 도구를 완벽히 활용하실 수 있습니다.",
        "체계적인 루틴으로 키 성장을 극대화하세요.",
        "혁신적인 방법이자 압도적인 치트키입니다.",
        "결론적으로 총정리해서 알아보겠습니다.",
        "지금부터 차근차근 살펴보겠습니다.",
        "목표 달성!",
    ]
    for sample in ko_bad:
        ok, errs = phg.check_ai_slop_gate(sample)
        assert not ok, f"Expected KO v2 AI cliché to be blocked: {sample}"
        assert any(e.startswith("ai_cliche:") for e in errs), f"Expected ai_cliche error for: {sample}, got {errs}"

    en_bad = [
        "Let us delve into retirement withdrawal math today.",
        "This 2-pillar mix is a true game-changer for retirees.",
        "A rich tapestry of market cycles over twenty years.",
        "In today's fast-paced world, planning matters.",
        "Unlock your retirement confidence with one chart.",
        "Supercharge your 401k allocation before age 60.",
        "Skyrocket your portfolio returns without stress.",
        "A revolutionary approach to passive cashflow.",
        "Unleash the potential of steady quarterly checks.",
        "Rebalance your ETFs effortlessly every December.",
        "Track monthly growth seamlessly from your phone.",
    ]
    for sample in en_bad:
        ok, errs = phg.check_ai_slop_gate(sample)
        assert not ok, f"Expected EN v2 AI cliché to be blocked: {sample}"
        assert any(e.startswith("ai_cliche:") for e in errs), f"Expected ai_cliche error for: {sample}, got {errs}"

    ja_bad = [
        "いかがでしたでしょうか。新NISAの基本でした。",
        "50代からの新NISAを徹底解説します。",
        "老後資金の完全攻略ガイドをお届けします。",
        "まとめると、早めの確認が大切です。",
        "革新的な資産設計で圧倒的な差がつきます。",
    ]
    for sample in ja_bad:
        ok, errs = phg.check_ai_slop_gate(sample)
        assert not ok, f"Expected JA v2 AI cliché to be blocked: {sample}"
        assert any(e.startswith("ai_cliche:") for e in errs), f"Expected ai_cliche error for: {sample}, got {errs}"


def test_directive57_arrow_chain_and_exclamation_overuse_blocked() -> None:
    ok_a1, errs_a1 = phg.check_ai_slop_gate("下のリンクをタップ ➔ 無料チェックを開く")
    assert not ok_a1 and "ai_slop:arrow_chain" in errs_a1

    ok_a2, errs_a2 = phg.check_ai_slop_gate("無料サンプル→買い切り→月額という構成です。")
    assert not ok_a2 and "ai_slop:arrow_chain" in errs_a2

    ok_exc, errs_exc = phg.check_ai_slop_gate(
        "지금 확인하세요! 오늘 밤 시작해요! 절대 놓치지 마세요! 바로 눌러보세요!"
    )
    assert not ok_exc and any(e.startswith("ai_slop:exclamation_overuse") for e in errs_exc)

    ok_calm, errs_calm = phg.check_ai_slop_gate(
        "매주 금요일 저녁 6시 백운호 사연 라디오에서 따뜻한 안부를 나눕니다."
    )
    assert ok_calm, f"Calm human prose should pass, got {errs_calm}"


def test_directive57_div5_kfk_medical_and_div3_gba_advisory_blocked() -> None:
    for word in ("진단", "처방", "치료"):
        ok, errs = phg.check_promo_hard_gate(
            "KFK",
            f"질병관리청 기준 우리 아이 1분 무료 예상키 {word} 안내입니다.",
            surface="social_post",
        )
        assert not ok, f"KFK medical word '{word}' must be Fail-Closed"
        assert "div_KFK_banned:kfk_medical_forbidden" in errs, f"Expected kfk_medical_forbidden, got {errs}"

    for phrase in ("最適配分をご案内", "今が買い時です", "おすすめ銘柄3選", "絶対に儲かる方法"):
        ok, errs = phg.check_promo_hard_gate("GBA", phrase, surface="social_post")
        assert not ok, f"GBA advisory risk '{phrase}' must be Fail-Closed, got {errs}"


def test_directive57_scrub_ai_slop_cleans_v2_patterns() -> None:
    raw_ko = "오늘의 프로토콜과 5계명을 결론적으로 총정리해서 알아보겠습니다 ➔ 지금 확인."
    cleaned_ko, rep_ko = phg.scrub_ai_slop(raw_ko, lang="ko")
    assert rep_ko["passed_after_scrub"] is True, f"KO scrub failed: {cleaned_ko!r} -> {rep_ko}"
    ok_ko, errs_ko = phg.check_ai_slop_gate(cleaned_ko)
    assert ok_ko, f"Cleaned KO text should pass gate: {cleaned_ko!r} -> {errs_ko}"

    raw_en = "Let us delve into this game-changer and effortlessly supercharge your plan."
    cleaned_en, rep_en = phg.scrub_ai_slop(raw_en, lang="en")
    assert rep_en["passed_after_scrub"] is True, f"EN scrub failed: {cleaned_en!r} -> {rep_en}"
    ok_en, errs_en = phg.check_ai_slop_gate(cleaned_en)
    assert ok_en, f"Cleaned EN text should pass gate: {cleaned_en!r} -> {errs_en}"


def test_directive57_brevo_48_templates_zero_ai_hits() -> None:
    rep = bcts.validate_all_templates()
    assert rep["ok"] is True
    assert rep["total_templates_verified"] == 48


def test_directive57_message_matrix_5div_zero_ai_hits() -> None:
    matrix_path = DIV1_ROOT / "data" / "message_matrix_5div.json"
    data = json.loads(matrix_path.read_text(encoding="utf-8"))
    failures = []
    for div, payload in data.get("divisions", {}).items():
        sb = payload.get("storybrand_7parts", {})
        for key, val in sb.items():
            texts = [val] if isinstance(val, str) else (val if isinstance(val, list) else list(val.values()) if isinstance(val, dict) else [])
            for t in texts:
                if isinstance(t, str) and t.strip():
                    ok, errs = phg.check_promo_hard_gate(div, t, surface="body")
                    if not ok:
                        failures.append(f"{div}.storybrand.{key}: {errs}")
        for item in payload.get("matrix", []):
            iid = item.get("id", "unknown")
            combined = "\n".join(
                str(item.get(f, ""))
                for f in ("hook_line", "slide_script_body", "cta")
                if item.get(f)
            )
            ok, errs = phg.check_promo_hard_gate(div, combined, surface="body")
            if not ok:
                failures.append(f"{iid}: {errs}")
            fp = str(item.get("flow_visual_prompt", "") or "")
            if fp:
                ok_fp, errs_fp = phg.check_ai_slop_gate(fp)
                if not ok_fp:
                    failures.append(f"{iid}.flow_visual_prompt: {errs_fp}")
    assert not failures, f"message_matrix_5div.json Zero-AI v2 failures: {failures[:10]}"


def test_directive57_social_longform_community_radio_zero_ai_hits() -> None:
    failures = []

    # 1. IG Carousel copy blocks (5 divisions)
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        lines = [
            igc.CAROUSEL_EITHER_OR_Q.get(div, ""),
            igc.CAROUSEL_BIP_NOTE.get(div, ""),
            igc.DIV_SLIDE5_BIO_CTA.get(div, ""),
            igc.DIV_CAPTION_SAVE_BIO_FMT.get(div, "").format(go_ig="https://example.com/go/ig"),
        ]
        ok, errs = phg.check_promo_hard_gate(div, "\n".join(lines), surface="social_post")
        if not ok:
            failures.append(f"ig_carousel.{div}: {errs}")

    # 2. Flagship Longform scripts (TOM, KFG, GBA, KFK)
    for div, spec in flp.FLAGSHIP_SPECS.items():
        body = spec["yt_title"] + "\n" + "\n".join(ch["badge"] + "\n" + ch["script"] for ch in spec["chapters"])
        ok, errs = phg.check_promo_hard_gate(div, body, surface="youtube_desc")
        if not ok:
            failures.append(f"longform.{div}: {errs}")

    # 3. YouTube Community Posts (all 5 divisions, both 1-sec & daily templates)
    for div, item in ycp.ONE_SEC_POLL_STANDARD_BY_DIV.items():
        text = "\n".join([item["headline"], *item["brief_points"], item["cta_block"], *item["options"]])
        ok, errs = phg.check_promo_hard_gate(div, text, surface="social_post")
        if not ok:
            failures.append(f"yt_community_single.{div}: {errs}")
    for div, items in ycp.DAILY_BRIEFING_TEMPLATES_BY_DIV.items():
        for item in items:
            text = "\n".join([item["headline"], *item["brief_points"], item["cta_block"], *item["options"]])
            ok, errs = phg.check_promo_hard_gate(div, text, surface="social_post")
            if not ok:
                failures.append(f"yt_community.{div}.{item['key']}: {errs}")

    # 4. Div 4 HERO YouTube Radio Metadata (pinned comment & description)
    meta = pym.build_youtube_metadata({"episode_number": 7, "featured_song": "어머니의 봄날"})
    for field in ("title", "description", "pinned_comment"):
        ok, errs = phg.check_promo_hard_gate("HERO", meta[field], surface="youtube_desc")
        if not ok:
            failures.append(f"hero_radio_meta.{field}: {errs}")

    # 5. Written Promo Engine llms.txt & SEO article HTML across all 5 divisions
    matrix_db = json.loads((DIV1_ROOT / "data" / "message_matrix_5div.json").read_text(encoding="utf-8"))
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        llms = wpe.build_geo_llms_txt(div)
        ok_slop, errs_slop = phg.check_ai_slop_gate(llms)
        if not ok_slop:
            failures.append(f"llms_txt.slop.{div}: {errs_slop}")
        llms_prose = "\n".join(ln for ln in llms.splitlines() if not ln.lstrip().startswith("- https://"))
        ok, errs = phg.check_promo_hard_gate(div, llms_prose, surface="body")
        if not ok:
            failures.append(f"llms_txt.{div}: {errs}")
        art = wpe.build_seo_article_html(div, matrix_db, date_str="2026-12-03", week_seed=0)
        if not art.get("ok"):
            failures.append(f"seo_article.{div}: {art.get('errors')}")

    assert not failures, f"Fleet publishing templates Zero-AI v2 failures: {failures}"


def test_20261206_supreme_council_5050_go_router_and_numeric_parity() -> None:
    import re
    # 1. SLOT_A stays 100% locked to /go/yt on TOM/KFG/GBA/KFK
    for div in ("TOM", "KFG", "GBA", "KFK"):
        for seed in (0, 1, 2, 3):
            b_a = phg.select_youtube_go_bridge(div, episode_seed=seed, slot_id="SLOT_A")
            assert b_a["route_kind"] == "yt" and b_a["go_url"].endswith("/go/yt")

    # 2. SLOT_B splits 50:50 on TOM/KFG/KFK & 67% /go/yt-sample on GBA
    for div in ("TOM", "KFG", "KFK"):
        kinds = [phg.select_youtube_go_bridge(div, episode_seed=s, slot_id="SLOT_B")["route_kind"] for s in range(4)]
        assert kinds.count("yt") == 2 and kinds.count("yt_sample") == 2, f"{div}: {kinds}"
    gba_kinds = [phg.select_youtube_go_bridge("GBA", episode_seed=s, slot_id="SLOT_B")["route_kind"] for s in range(6)]
    assert gba_kinds.count("yt_sample") == 4 and gba_kinds.count("yt") == 2, f"GBA: {gba_kinds}"

    # 3. HERO always uses /go/yt-card
    b_hero = phg.select_youtube_go_bridge("HERO", episode_seed=1, slot_id="SLOT_B")
    assert b_hero["route_kind"] == "yt_card" and b_hero["go_url"].endswith("/go/yt-card")

    # 4. Zero ungrounded '62 months'/'62mo'/'62ヶ月' or unverified KFK '숨은 키 2~3cm' in core promo files
    for fname in ("cloud_promo_runner.py", "zero_ai_video_composer.py", "build_pinterest_rss_feeds.py", "brevo_calculator_tag_sequences.py"):
        txt = (ROOT / fname).read_text(encoding="utf-8")
        assert not re.search(r"62\s*(?:mo(?:nths?)?|ヶ月)", txt, re.I), f"Stale 62mo found in {fname}"
        assert not re.search(r"숨은\s*키\s*[23]", txt), f"Unverified hidden height claim found in {fname}"

