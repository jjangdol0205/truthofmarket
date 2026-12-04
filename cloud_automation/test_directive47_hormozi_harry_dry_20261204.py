#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit Tests for Standing Directive #47 (2026-12-04):
  Alex Hormozi Value Equation x Harry Dry 3 Copywriting Rules Synchronization
  across Dream Company promo hook/CTA/evaluator/playbook pipeline (`$0` cost).
"""

from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "docs").exists()) else DIV1_ROOT

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsx  # noqa: E402
import daily_promo_crawler as dpc  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import taste_evaluator as te  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def test_harry_dry_rule1_zero_adjectives_penalized_and_scrubbed() -> None:
    assert te.EXTERNAL_PAID_EVAL_API_ENABLED is False

    # Hollow adjectives MUST be caught across KO / EN / JA
    ko_bad = te.evaluate_taste(
        "KFK",
        "정밀한 체계적인 최고의 키성장 안내",
        "병원 검사 15~25만 원 결제 직전, 혁신적인 프리미엄 분석을 확인하세요.",
        speech_bubble="최고의 키성장 분석",
        cta="비밀번호 없이 1분 질병관리청 2017 예상키 확인 + 소아과 질문 3가지 2p 샘플 PDF 무료 받기",
    )
    assert ko_bad["breakdown"]["item4_no_lecture_ai_15"]["hollow_adjective_hits"]
    assert ko_bad["breakdown"]["item4_no_lecture_ai_15"]["score"] < 15
    assert ko_bad["hormozi_harry_dry"]["zero_adjectives_ok"] is False

    en_bad = te.evaluate_taste(
        "TOM",
        "Comprehensive ultimate retirement strategy for 401(k)",
        "Leaving $100K in a 0.01% bank sweep: our revolutionary world-class premium breakdown.",
        speech_bubble="Ultimate 401(k) Guide",
        cta="No password, 60s 2000-2025 ETF stress-test + free 2-page sample PDF.",
    )
    assert en_bad["breakdown"]["item4_no_lecture_ai_15"]["hollow_adjective_hits"]
    assert en_bad["hormozi_harry_dry"]["zero_adjectives_ok"] is False

    ja_bad = te.evaluate_taste(
        "GBA",
        "圧倒的な革新的な新NISA対策",
        "新NISAの年間360万円一括投資で究極のプレミアム資産防衛を確認しましょう。",
        speech_bubble="究極の新NISA防衛",
        cta="パスワード不要・30秒の新NISA過去25年統計＋無料2ページ見本PDFを受け取る",
    )
    assert ja_bad["breakdown"]["item4_no_lecture_ai_15"]["hollow_adjective_hits"]
    assert ja_bad["hormozi_harry_dry"]["zero_adjectives_ok"] is False

    # Rewriter deterministically scrubs hollow adjectives and passes >= 85 with compliance_ok=True
    for div, bad_t, bad_s in (
        ("KFK", "정밀한 체계적인 최고의 키성장 안내", "병원 검사 15~25만 원 결제 직전 혁신적인 프리미엄 방법을 자세히 보기"),
        ("TOM", "Comprehensive ultimate cutting-edge 401(k) plan", "In today's world, our revolutionary premium guide. Learn more."),
        ("GBA", "圧倒的な究極の新NISA解説", "本動画では革新的なプレミアム投資について解説します。詳細を見る。"),
    ):
        refined = te.evaluate_and_refine_for_taste(div, bad_t, bad_s)
        assert refined["passed"] is True, f"{div} failed refinement: {refined}"
        assert refined["final_score"] >= te.PASS_THRESHOLD
        assert refined["evaluation"]["compliance_ok"] is True
        assert refined["evaluation"]["hormozi_harry_dry"]["zero_adjectives_ok"] is True
        assert refined["evaluation"]["hormozi_harry_dry"]["value_cta_ok"] is True
        if div in ("TOM", "KFG", "GBA"):
            joined = " ".join(refined["candidate"].values())
            assert not HANGUL_RE.search(joined), f"Hangul leaked in {div}: {joined}"


def test_harry_dry_rule2_zoom_in_and_rule3_value_cta_with_hormozi_equation() -> None:
    # Weak action-only CTA MUST be penalized
    weak = te.evaluate_taste(
        "KFK",
        "병원 검사 15~25만 원 결제 직전, 뼈나이 2살 빠르면 4cm 차이",
        "밤 9시 반 아이 침실 태블릿 불빛을 끄고 1분 체크하세요.",
        speech_bubble="병원 전 1분 뼈나이 체크",
        cta="지금 구독하세요 자세히 보기",
    )
    assert weak["breakdown"]["item5_free_tool_cta_15"]["weak_cta_hits"]
    assert weak["breakdown"]["item5_free_tool_cta_15"]["score"] <= 8
    assert weak["hormozi_harry_dry"]["zoom_in_ok"] is True
    assert weak["hormozi_harry_dry"]["value_cta_ok"] is False

    # Full Hormozi x Harry Dry copy across all 5 divisions MUST pass >= 85 with zero hollow adjectives
    gold_samples = {
        "KFK": (
            "병원 검사 15~25만 원 결제 직전, 뼈나이 시차 4cm 차이 확인",
            "밤 9시 반 아이 침실 태블릿 불빛 끄고, 병원 15~25만 원 결제 직전 뼈나이 오차 4cm를 먼저 확인하세요.",
            "병원 전 뼈나이 4cm 체크",
            te._DIV_FREE_TOOL_BRIDGES["KFK"],
        ),
        "KFG": (
            "Before bedtime at 9:30 PM, 25% of height is built by habits",
            "Parents spend $80 on gummies while one 9:30 PM tablet habit quietly cuts overnight recovery by 2 inches.",
            "9:30 PM Tablet Cuts 2 In",
            te._DIV_FREE_TOOL_BRIDGES["KFG"],
        ),
        "TOM": (
            "Leaving $100K in a 0.01% bank sweep loses $4,000/yr",
            "At age 60, leaving $100K in a 0.01% bank sweep quietly drops $4,000 a year vs 24 months of SGOV.",
            "0.01% Sweep Loses $4K/yr",
            te._DIV_FREE_TOOL_BRIDGES["TOM"],
        ),
        "GBA": (
            "新NISA年間360万円一括直後の暴落、老後資金5年遅れ",
            "65歳で新NISAの年間360万円を一括投資した直後に36%下落すると回復まで5年かかります。",
            "新NISA 360万円一括の罠",
            te._DIV_FREE_TOOL_BRIDGES["GBA"],
        ),
        "HERO": (
            "밤 10시 텅 빈 거실, 어머님 손등 떠올리는 백운호 6곡 무대",
            "평생 가족 밥상 차리느라 굳은살 박힌 어머님 손등, 밤 10시 텅 빈 거실에서 백운호 〈어머니의 봄날〉 1절을 들어보세요.",
            "어머님 위한 봄날 위로곡",
            te._DIV_FREE_TOOL_BRIDGES["HERO"],
        ),
    }
    for div, (t, s, b, c) in gold_samples.items():
        ev = te.evaluate_taste(div, t, s, speech_bubble=b, cta=c)
        assert ev["passed"] is True, f"{div} gold sample failed: {ev}"
        assert ev["total_score"] >= 90, f"{div} score too low: {ev['total_score']} ({ev['feedback']})"
        hh = ev["hormozi_harry_dry"]
        assert hh["zero_adjectives_ok"] is True
        assert hh["zoom_in_ok"] is True
        assert hh["value_cta_ok"] is True
        assert hh["hormozi_ok"] is True


def test_promo_ctas_and_playbook_permanently_embed_hormozi_harry_dry_rules(tmp_path: Path) -> None:
    # 1. Ending 1-tap CTAs + IG final CTAs + X/Bluesky CTAs: zero hollow adjectives & zero weak labels
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        cta = phg.resolve_ending_cta_for_div(div, has_related_video=True)
        hh = te.check_hormozi_harry_dry_rules(div, cta, cta, cta)
        assert hh["zero_adjectives_ok"] is True, f"{div} ending CTA has hollow adjective: {cta}"
        assert hh["value_cta_ok"] is True, f"{div} ending CTA lacks concrete value deliverable: {cta}"
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(cta)

    for div in ("TOM", "KFG", "GBA"):
        bio = bsx.X_NO_LINK_BIO_LINES[div]
        assert not HANGUL_RE.search(bio)
        assert "2p" in bio
        hh = te.check_hormozi_harry_dry_rules(div, bio, bio, bio)
        assert hh["zero_adjectives_ok"] is True
        assert hh["value_cta_ok"] is True

    # 2. `daily_promo_crawler.render_playbook_markdown()` permanently embeds Section 3 Hormozi x Harry Dry
    pb = dpc.run_daily_promo_crawler(
        hq_root=tmp_path,
        div1_root=tmp_path,
        offline=True,
        now=dt.datetime(2026, 12, 4, 6, 30, 0, tzinfo=dpc.KST),
        write_outputs=True,
    )
    md = (tmp_path / "docs" / "promo_viral_playbook.md").read_text(encoding="utf-8")
    for required_token in (
        "호르모지 가치 방정식",
        "해리 드라이 3법칙",
        "Standing Directive #47",
        "무형용사",
        "장면 확대",
        "수령 가치 버튼",
        "질병관리청 2017",
        "US CDC 2000",
        "2p",
    ):
        assert required_token in md, f"Missing {required_token!r} in rendered playbook"

    # 3. Both committed playbooks on disk also carry the updated section right now
    for pb_file in (DIV1_ROOT / "docs" / "promo_viral_playbook.md", HQ_ROOT / "docs" / "promo_viral_playbook.md"):
        if pb_file.exists():
            txt = pb_file.read_text(encoding="utf-8")
            assert "호르모지 가치 방정식" in txt and "해리 드라이 3법칙" in txt, f"Stale playbook: {pb_file}"
