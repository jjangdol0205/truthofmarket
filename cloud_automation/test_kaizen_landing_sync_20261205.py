#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit Tests for 2026-12-05 Kaizen Locked Landing Hook Synchronization
(Homepage Room 1921e31e -> Promo Room 849c7334):
  - HERO (`200b755`): "새벽 부엌 어머니 사연과 백운호 2분 45초 완곡 라디오" / 광고 0초·로그인 없음 / 금요일 저녁 6시(18:00)
  - KFG (`4562d17`): "Before a $300 Bone-Age X-Ray: Check Your Child's US CDC Height Percentile in 30s" (3 fields, ft/in, no email, 2p PDF)
  - GBA (`c3ddbeb`): "暴落時に狼狽売りしない新NISAと個人向け国債の比率を、25年データで30秒確認。" (-27.8% vs -50.9%, ZERO 最適, ZERO Hangul)
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

from PIL import Image

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "4사업부").exists()) else DIV1_ROOT

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsx  # noqa: E402
import build_pinterest_rss_feeds as bpin  # noqa: E402
import cloud_promo_runner as cpr  # noqa: E402
import daily_promo_crawler as dpc  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import taste_evaluator as te  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def test_kaizen_20261205_hero_kfg_gba_hooks_and_ctas_aligned() -> None:
    # 1. HERO locked landing message-match (광고 0초 · 로그인 없음 · 2분 45초 무료 완곡 · 금요일 저녁 6시(18:00))
    assert "새벽 부엌 어머니 사연" in cpr.HERO_EMOTIONAL_ONE_LINE_OPENERS[0]
    assert "2분 45초" in cpr.HERO_EMOTIONAL_ONE_LINE_OPENERS[0]
    assert "2분 45초" in phg.ENDING_CTA_RELATED_1TAP_BY_DIV["HERO"]
    assert "광고 0초" in phg.IG_VO8_DEFAULT_HOOK_BY_DIV["HERO"]
    assert "2분 45초" in te._DIV_FREE_TOOL_BRIDGES["HERO"]

    hero_cmt = phg.build_clean_social_comment("HERO", 0)
    assert "2분 45초 무료 완곡" in hero_cmt
    assert "금요일 저녁 6시(18:00)" in hero_cmt
    assert "백운호의 사랑방" in hero_cmt
    assert "18:15" not in hero_cmt
    assert "화·금" not in hero_cmt

    # 2. KFG locked landing message-match ($300 Bone-Age X-Ray · 30s · 3 fields · ft/in · no email · 2p PDF)
    assert "$300" in phg.ENDING_CTA_RELATED_1TAP_BY_DIV["KFG"]
    assert "30s" in phg.ENDING_CTA_RELATED_1TAP_BY_DIV["KFG"]
    assert "$300" in phg.IG_VO8_DEFAULT_HOOK_BY_DIV["KFG"]
    assert "ft/in" in phg.IG_VO8_DEFAULT_HOOK_BY_DIV["KFG"]
    kfg_cmt = phg.build_clean_social_comment("KFG", 0)
    assert "$300" in kfg_cmt and "30s" in kfg_cmt and "ft/in" in kfg_cmt
    assert not HANGUL_RE.search(kfg_cmt)
    assert "$300" in bsx.X_NO_LINK_BIO_LINES["KFG"] and "30s" in bsx.X_NO_LINK_BIO_LINES["KFG"]
    assert "$300" in te._DIV_FREE_TOOL_BRIDGES["KFG"] and "3 fields" in te._DIV_FREE_TOOL_BRIDGES["KFG"]

    # 3. GBA locked landing message-match (暴落時に狼狽売りしない新NISAと個人向け国債の比率 · -27.8% vs -50.9% · ZERO 最適)
    for gba_txt in (
        phg.ENDING_CTA_RELATED_1TAP_BY_DIV["GBA"],
        phg.IG_VO8_DEFAULT_HOOK_BY_DIV["GBA"],
        phg.build_clean_social_comment("GBA", 0),
        bsx.X_NO_LINK_BIO_LINES["GBA"],
        te._DIV_FREE_TOOL_BRIDGES["GBA"],
        dpc.STRUCTURAL_CHALLENGER_TEMPLATES["GBA"]["number_loss_contrast"]["title_template"],
        dpc.STRUCTURAL_CHALLENGER_TEMPLATES["GBA"]["number_loss_contrast"]["hook_3s_template"],
    ):
        assert "最適" not in gba_txt, f"Forbidden GBA term '最適' leaked: {gba_txt}"
        assert not HANGUL_RE.search(gba_txt), f"Hangul leaked in GBA: {gba_txt}"
    assert "-27.8%" in phg.IG_VO8_DEFAULT_HOOK_BY_DIV["GBA"] and "-50.9%" in phg.IG_VO8_DEFAULT_HOOK_BY_DIV["GBA"]
    assert "-27.8%" in te._DIV_FREE_TOOL_BRIDGES["GBA"] and "個人向け国債" in te._DIV_FREE_TOOL_BRIDGES["GBA"]

    # GBA Taste Evaluator rewriter scrubs '最適' if ever introduced
    ref_gba = te.evaluate_and_refine_for_taste("GBA", "最適な新NISA解説", "本動画では最適な投資を解説します。")
    assert ref_gba["passed"] is True
    assert "最適" not in " ".join(ref_gba["candidate"].values())


def test_kaizen_20261205_pinterest_pins_render_1000x1500_clean(tmp_path: Path) -> None:
    # Verify KFG ($300 X-Ray 30s) and GBA (-27.8% vs -50.9%) top DAILY_POOL pins render 1000x1500 cleanly
    kfg_pin = dict(bpin.DAILY_POOL["KFG"][0], div="KFG")
    gba_pin = dict(bpin.DAILY_POOL["GBA"][0], div="GBA")
    assert kfg_pin["slug_base"] == "pin-boneage-300"
    assert "$300" in kfg_pin["headline"] and "30s" in kfg_pin["headline"]
    assert gba_pin["slug_base"] == "pin-nisa-278"
    assert "暴落時に狼狽売りしない新NISAと個人向け国債の比率" in gba_pin["headline"]
    assert "最適" not in json.dumps(gba_pin, ensure_ascii=False)
    assert bpin.FORBIDDEN_RE.search("最適なポートフォリオ") is not None

    for div_code, spec in (("KFG", kfg_pin), ("GBA", gba_pin)):
        out_p = tmp_path / f"{div_code.lower()}_kaizen_pin.png"
        sz = bpin.render_editorial_pin(spec, out_p)
        assert sz > 20_000 and out_p.exists()
        with Image.open(out_p) as im:
            assert im.size == (1000, 1500)


def test_kaizen_20261205_playbook_synced_with_locked_hooks(tmp_path: Path) -> None:
    dpc.run_daily_promo_crawler(
        hq_root=tmp_path,
        div1_root=tmp_path,
        offline=True,
        now=dt.datetime(2026, 12, 5, 6, 30, 0, tzinfo=dpc.KST),
        write_outputs=True,
    )
    md = (tmp_path / "docs" / "promo_viral_playbook.md").read_text(encoding="utf-8")
    for tok in ("$300 Bone-Age X-Ray", "ft/in", "-27.8% vs -50.9%", "個人向け国債", "2분 45초 무료 완곡", "금요일 저녁 6시(18:00)"):
        assert tok in md, f"Missing synced Kaizen token {tok!r} in playbook"
    assert "最適" not in md
