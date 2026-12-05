#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Fail-Closed Tests for Standing Directive #56 (Safety Pins #2 & #5):
  1. Vanity CTR Illusion Penalty (`ab_evolution_engine.py` + `weekly_hill_climber.py`)
     including strict 2026-12-09 shadow-unlock date enforcement.
  2. Brevo Calculator Tag 3~5 Email Sequences (`brevo_calculator_tag_sequences.py`):
     48 templates across D1/D2/D3/D5, dry-run default, live-user test-send block,
     mandatory non-advisory / non-medical disclaimers + 1-click unsubscribe, 250/day cap.
  3. Flow Vault Fixed Space Sheet (`flow_character_track.py`): 5-div lighting/stage/backdrop lock.
  4. Div 4 HERO Senior Survival (YouTube Inauthentic Policy Defense) & Naver Shopping Connect Gate
     (30,000~100,000 KRW · rating >= 4.7 · reviews >= 100 · FTC disclosure · HERO-only).
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ab_evolution_engine as abe
import brevo_calculator_tag_sequences as bseq
import flow_character_track as fct
import promo_hard_gate as phg
import vvip_2026_promo_guardrails as vvip
import weekly_hill_climber as whc


def test_vanity_ctr_penalty_scoring_and_1209_shadow_schedule() -> None:
    # App-banner 7.9% CTR illusion with 0 /go/ clicks and 0 signups -> severe 0.30x penalty
    vanity_item = {
        "div_code": "TOM",
        "platform": "youtube_shorts",
        "views": 420,
        "views_per_day": 140.0,
        "likes": 28,
        "comments": 4,
        "saves": 5,
        "shares": 2,
        "reported_ctr": 7.9,
        "go_clicks_7d": 0,
        "site_conversions_7d": 0,
    }
    real_conv_item = {
        "div_code": "TOM",
        "platform": "youtube_shorts",
        "views": 180,
        "views_per_day": 60.0,
        "likes": 12,
        "comments": 3,
        "saves": 4,
        "shares": 2,
        "reported_ctr": 3.1,
        "go_clicks_7d": 9,
        "site_conversions_7d": 3,
    }
    vp = abe.compute_vanity_ctr_penalty(vanity_item)
    rp = abe.compute_vanity_ctr_penalty(real_conv_item)
    assert vp["is_vanity_ctr"] is True and vp["severity"] == "severe" and vp["multiplier"] == abe.VANITY_CTR_SEVERE_MULT
    assert rp["is_vanity_ctr"] is False and rp["multiplier"] == 1.0

    zero_go = {"total_clicks": 0, "slugs": {}}
    zero_fun = {"landing_view": 0, "total_conversions": 0, "paid_success": 0, "checkout_click": 0}
    s_vanity = abe.compute_item_reward_score("TOM", vanity_item, zero_go, zero_fun)
    s_real = abe.compute_item_reward_score("TOM", real_conv_item, {"total_clicks": 9, "slugs": {"yt": 9}}, {"landing_view": 9, "total_conversions": 3, "paid_success": 0, "checkout_click": 1})
    assert s_real > s_vanity * 1.8, f"Real converting item ({s_real}) must decisively beat vanity CTR item ({s_vanity})"

    # Strict 12/09 shadow unlock verification
    assert abe.VANITY_CTR_SHADOW_UNLOCK_DATE == "2026-12-09"
    assert abe.is_vanity_ctr_demotion_unlocked(dt.date(2026, 12, 8)) is False
    assert abe.is_vanity_ctr_demotion_unlocked(dt.date(2026, 12, 9)) is True

    # End-to-end ab_evolution_engine weight auto-demotion after 2026-12-09
    base_db = abe.load_matrix()
    assert base_db is not None
    with tempfile.TemporaryDirectory(prefix="dc_vanity_test_") as td:
        m_path = Path(td) / "matrix.json"
        m_path.write_text(json.dumps(base_db, ensure_ascii=False, indent=2), encoding="utf-8")
        # 12 vanity items on TOM_S1_LOSS (high views, 7.9% CTR, 0 /go/, 0 conversions)
        items = [
            {
                "div_code": "TOM",
                "platform": "youtube_shorts",
                "content_id": f"vanity_{i}",
                "title": f"Vanity high ctr banner {i}",
                "hook_type": "loss",
                "matrix_id": "TOM_S1_LOSS",
                "published_at": "2026-12-05T08:00:00Z",
                "views": 500,
                "views_per_day": 100.0,
                "likes": 20,
                "comments": 2,
                "saves": 2,
                "shares": 1,
                "reported_ctr": 0.079,
                "go_clicks_7d": 0,
                "site_conversions_7d": 0,
            }
            for i in range(12)
        ]
        # 1) Pre-12/09 shadow guard: eval_date=2026-12-08 must NOT apply vanity_ctr_demoted yet!
        orig_ing, orig_log = abe.ingest_to_central_d1, abe.record_ab_hook_evolution_log_d1
        abe.ingest_to_central_d1 = lambda p, e: {"ok": True}
        abe.record_ab_hook_evolution_log_d1 = lambda rw, r, a, e: {"ok": True}
        try:
            m_pre = Path(td) / "matrix_pre1209.json"
            m_pre.write_text(json.dumps(base_db, ensure_ascii=False, indent=2), encoding="utf-8")
            abe.run_promo_learning_cycle(
                matrix_path=m_pre,
                snapshot_path=Path(td) / "snap_pre.json",
                eval_date=dt.date(2026, 12, 8),
                dry_run=False,
                injected_items=copy.deepcopy(items),
                injected_go={d: {"total_clicks": 0, "slugs": {}} for d in abe.DIVISIONS},
                injected_funnel={d: {"landing_view": 0, "quiz_complete": 0, "email_signup": 0, "checkout_click": 0, "paid_success": 0, "story_submit": 0, "share_click": 0, "gift_download": 0, "total_conversions": 0} for d in abe.DIVISIONS},
            )
            pre_db = json.loads(m_pre.read_text(encoding="utf-8"))
            pre_loss = next(c for c in pre_db["divisions"]["TOM"]["matrix"] if c["id"] == "TOM_S1_LOSS")
            assert not pre_loss.get("vanity_ctr_demoted"), "Vanity auto-demotion must remain shadowed before 2026-12-09!"

            # 2) Post-12/09 unlock: eval_date=2026-12-09 MUST demote TOM_S1_LOSS weight below 1.0!
            res = abe.run_promo_learning_cycle(
                matrix_path=m_path,
                snapshot_path=Path(td) / "snap2.json",
                eval_date=dt.date(2026, 12, 9),
                dry_run=False,
                injected_items=copy.deepcopy(items),
                injected_go={d: {"total_clicks": 0, "slugs": {}} for d in abe.DIVISIONS},
                injected_funnel={d: {"landing_view": 0, "quiz_complete": 0, "email_signup": 0, "checkout_click": 0, "paid_success": 0, "story_submit": 0, "share_click": 0, "gift_download": 0, "total_conversions": 0} for d in abe.DIVISIONS},
            )
            assert res["ok"] is True and res["matrix_mutated"] is True
        finally:
            abe.ingest_to_central_d1, abe.record_ab_hook_evolution_log_d1 = orig_ing, orig_log

        mutated = json.loads(m_path.read_text(encoding="utf-8"))
        tom_loss = next(c for c in mutated["divisions"]["TOM"]["matrix"] if c["id"] == "TOM_S1_LOSS")
        assert tom_loss.get("vanity_ctr_demoted") is True
        assert float(tom_loss["weight"]) < 1.0


def test_brevo_calculator_tag_sequences_and_safety_gates() -> None:
    rep = bseq.validate_all_templates()
    assert rep["ok"] is True
    assert rep["total_templates_verified"] == 48
    assert set(rep["by_div"].keys()) == {"TOM", "KFG", "GBA", "KFK"}
    assert bseq.DEFAULT_DRY_RUN is True
    assert bseq.BREVO_DAILY_SHARED_CAP == 250

    # Disclaimer kind & 1-click unsubscribe checks across all 4 divs
    em_tom = bseq.render_and_validate_sequence_email("TOM", "tom_sorr_crash_gap", 1, "alice@gmail.com")
    em_gba = bseq.render_and_validate_sequence_email("GBA", "gba_nisa_360_lumpsum", 1, "tanaka@gmail.com")
    em_kfg = bseq.render_and_validate_sequence_email("KFG", "kfg_bone_age_delta_t", 1, "sarah@gmail.com")
    em_kfk = bseq.render_and_validate_sequence_email("KFK", "kfk_bone_age_delta_t", 1, "minji@naver.com", nickname="민지님")
    assert em_tom["disclaimer_kind"] == "non_investment_advisory"
    assert em_gba["disclaimer_kind"] == "non_investment_advisory"
    assert em_kfg["disclaimer_kind"] == "non_medical"
    assert em_kfk["disclaimer_kind"] == "non_medical"
    assert "님님" not in em_kfk["text_content"]
    for em in (em_tom, em_gba, em_kfg, em_kfk):
        assert "/api/unsubscribe?" in em["html_content"]

    # Zero accidental live-user test dispatch
    ok_dry, r_dry = bseq.assert_safe_send_gate("real.customer@gmail.com", live_send=False, is_test_run=True)
    assert not ok_dry and r_dry == "dry_run_mode_active_live_send_disabled"

    ok_test_real, r_tr = bseq.assert_safe_send_gate("real.customer@gmail.com", live_send=True, is_test_run=True, internal_test_allowlist=["qa.owner@dreamcompany.internal"])
    assert not ok_test_real and "blocked_real_user_in_test_mode" in r_tr

    ok_live_notok, r_nt = bseq.assert_safe_send_gate("real.customer@gmail.com", live_send=True, is_test_run=False, confirm_live_token="wrong", expected_live_token="secret123")
    assert not ok_live_notok and "blocked_missing_or_mismatched_live_confirm_token" in r_nt

    ok_dummy, r_dm = bseq.assert_safe_send_gate("qa_test@example.com", live_send=True, is_test_run=False, confirm_live_token="secret123", expected_live_token="secret123")
    assert not ok_dummy and "blocked_dummy_or_invalid_recipient" in r_dm

    # Brevo 250/day shared cap enforcement
    assert bseq.check_brevo_daily_shared_cap(249, 1, lane="P2_CALCULATOR_TAG_SEQ", lane_sent_today=10)[0] is True
    assert bseq.check_brevo_daily_shared_cap(250, 1, lane="P2_CALCULATOR_TAG_SEQ", lane_sent_today=10)[0] is False
    assert bseq.check_brevo_daily_shared_cap(120, 1, lane="P2_CALCULATOR_TAG_SEQ", lane_sent_today=110)[0] is False


def test_flow_vault_space_sheet_5divs() -> None:
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        sp = fct.get_space_sheet(div)
        assert sp["space_id"].startswith(f"SPACE_{div}_")
        block = fct.build_space_sheet_prompt_block(div)
        ok, errs = fct.validate_space_sheet_prompt(div, block)
        assert ok, f"Space sheet prompt failed for {div}: {errs}"

    ok_bad, errs_bad = fct.validate_space_sheet_prompt("HERO", "random prompt with western_3d_pixar and hyperframes")
    assert not ok_bad and len(errs_bad) >= 3


def test_hero_inauthentic_policy_defense_and_naver_shopping_connect_gate() -> None:
    valid_script = {
        "original_commentary_segments": [
            "사랑방 가족 어머님들, 전직 국어교사 김쌤입니다. 오늘 들려드릴 백운호의 오리지널 신곡 〈어머니의 봄날〉 첫 소절에는 평생 가족 밥상을 지키신 어머님의 손등과 봄날의 온기가 담겨 있습니다.",
            "가사 속 '새벽 부엌'이라는 표현을 천천히 곱씹어 보시면, 자식들 깨울세라 발소리조차 죽이시던 우리네 어머니의 세월이 그대로 그려집니다. 오늘도 애쓰신 어머님께 진심으로 박수를 보냅니다.",
        ],
        "viewer_stories": [
            "대구에서 사연 보내주신 이순자 어머님께서 명절 뒤 텅 빈 거실에서 백운호 노래로 큰 위로를 받으셨다고 따뜻한 편지를 남겨주셨습니다."
        ],
        "unique_visual_scenes": 6,
        "front_portrait_ratio": 0.16,
    }
    valid_upload = {
        "title": "[금요라디오 3화] 어머님 사연과 백운호 〈어머니의 봄날〉 해설 #백운호 #김쌤의영웅라디오",
        "description": "김쌤의 오리지널 국어 해설과 어머님 사연 낭독, 백운호 오리지널 트로트 무대입니다. https://paradise-hero.com/go/yt",
        "status": {"privacyStatus": "private", "containsSyntheticMedia": True},
    }
    ok_yt, yt_errs = vvip.validate_hero_youtube_inauthentic_defense(valid_script, valid_upload)
    assert ok_yt, yt_errs

    # Missing containsSyntheticMedia + missing viewer story + high portrait ratio -> Fail-Closed
    bad_script = {"original_commentary_segments": ["짧음"], "viewer_stories": [], "unique_visual_scenes": 1, "front_portrait_ratio": 0.75}
    bad_upload = {"title": "반복 영상", "description": "단순 루프", "status": {"privacyStatus": "public", "containsSyntheticMedia": False}}
    ok_bad_yt, bad_yt_errs = vvip.validate_hero_youtube_inauthentic_defense(bad_script, bad_upload)
    assert not ok_bad_yt and len(bad_yt_errs) >= 5

    # Naver Shopping Connect: HERO valid high-conversion item (30k~100k, rating>=4.7, reviews>=100, FTC disclosure)
    ftc = "네이버 쇼핑 커넥트 활동의 일환으로 판매 발생 시 일정액의 수수료를 제공받습니다."
    good_prod = {"title": "시니어 무릎 보온 안심 콘서트 방석 세트", "price_krw": 49000, "rating": 4.8, "review_count": 324, "is_cover_or_sliding_banner": False}
    assert vvip.validate_hero_naver_shopping_connect_item("HERO", good_prod, ftc)[0] is True

    # KFK (Div 5) MUST ALWAYS BE BLOCKED (제휴 0건 절대 엄수!)
    ok_kfk, errs_kfk = vvip.validate_hero_naver_shopping_connect_item("KFK", good_prod, ftc)
    assert not ok_kfk and "affiliate_strictly_hero_only_blocked_on_KFK" in errs_kfk

    # Bad price / rating / reviews / missing FTC / cover banner -> Fail-Closed
    bad_prod = {"title": "저가 테스트 상품", "price_krw": 15000, "rating": 4.2, "review_count": 12, "is_cover_or_sliding_banner": True}
    ok_bp, errs_bp = vvip.validate_hero_naver_shopping_connect_item("HERO", bad_prod, "대가성 문구 누락")
    assert not ok_bp and len(errs_bp) >= 5
