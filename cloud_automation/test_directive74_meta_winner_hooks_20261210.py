"""
Regression test suite for Standing Directive #74 (2026-12-10):
Meta-Measured 5-Division Winner Hooks Overhaul (cloud_automation/ only; live web 0 bytes frozen).

Verifies:
  1. Div 1 (TOM): Meta winner hooks (`The Market Recovered. Their Money Didn't.`, `12 vs 24 vs 5yr`,
     `62 vs 67 vs 70`), `24-Month T-Bill Buffer` (zero `real cash`), locked binary comment (`12 months` vs `24 months`).
  2. Div 2 (KFG): Meta #1 winner `(Dad + Mom ± 5") ÷ 2` with `±3.3 in (±8.5 cm)` + US CDC age percentile promoted;
     `9:30 PM` / bedtime dominance retired from active topics, primary comments, seasonal topics, and carousel Q.
  3. Div 3 (GBA JP): `新NISA 2,000万円` halving fear (`半減`/`暴落`) + 3-step withdrawal order
     (`①個人向け国債・預金24ヶ月 → ②特定口座 → ③新NISA温存`), locked binary comment (`①株100%` vs `②24ヶ月安全資金`),
     preserved first-frame disclaimer `※年利3%・5%試算／元本保証なし（投資助言ではありません）`, zero `遅くない` / `【警告】`.
  4. Div 4 (HERO): MFDS / Fair Labeling & Advertising Act hard filter blocks all forbidden phrases;
     ONLY exact 3 approved commerce hooks (`HERO_COMMERCE_SAFE_HOOKS_3`) + mandatory 1-line FTC disclosure pass;
     existing Baek Woon-ho story Shorts rules (`0` mid-body web UI, zero real singers) preserved.
  5. Div 5 (KFK): `'겨울방학'` retired from active Shorts/SNS/written pools; Meta-viral
     `"아빠 170·엄마 158인데 예상키 180?"` + `뼈나이 ±2년` + `"우리 아이 몇 백분위?"` promoted with non-medical notice.
  6. All 44 TOM/KFG/GBA/KFK topics & 100 comments pass full Hard Gate + Directive #61 integrity + atomic bundle binding.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import ig_carousel_publisher as igc  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import topic_bundle_guard as tbg  # noqa: E402
import written_promo_engine as wpe  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402


HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


def test_d74_tom_meta_winner_hooks_and_12_vs_24_comment_lock() -> None:
    tom_topics = cpr.DIV_CONFIGS["TOM"]["topics"]
    assert len(tom_topics) == 10
    top3_ids = [tid for tid, _ in tom_topics[:3]]
    top3_titles = [t for _, t in tom_topics[:3]]

    assert top3_ids == [
        "tom_market_recovered_money_didnt",
        "tom_cash_buffer_12_24_60mo",
        "tom_social_security_62_67_70",
    ]
    assert top3_titles[0] == "The Market Recovered. Their Money Didn't."
    assert "12 Months vs 24 Months vs 5 Years" in top3_titles[1]
    assert "62 vs 67 vs 70" in top3_titles[2]

    # Zero 'real cash' anywhere in TOM topics or explainers; 24-Month T-Bill Buffer present
    for tid, title in tom_topics:
        body = cpr.TOPIC_BODY_EXPLAINERS[tid]
        assert "real cash" not in f"{title} {body}".lower()
        assert not HANGUL_RE.search(f"{title} {body}")
    assert cpr.META_WINNER_HOOKS_D74["TOM"]["cash_buffer_label"] == "24-Month T-Bill Buffer"
    assert "t-bill buffer" in cpr.TOPIC_BODY_EXPLAINERS["tom_cash_buffer_12_24_60mo"].lower()
    assert "24 months" in cpr.TOPIC_BODY_EXPLAINERS["tom_cash_buffer_12_24_60mo"].lower()
    assert "-20%" in cpr.TOPIC_BODY_EXPLAINERS["tom_market_recovered_money_didnt"]
    assert "+25%" in cpr.TOPIC_BODY_EXPLAINERS["tom_market_recovered_money_didnt"]

    # Primary comment locked to "12 months" vs "24 months"
    q0 = phg.COMMENT_QUESTION_BANK_20["TOM"][0]
    assert "12 months" in q0 and "24 months" in q0
    assert phg.is_valid_1vs2_question("TOM", q0)[0]
    assert "12 months" in cpr.PERSONA_TEMPLATES["TOM"]["either_or_questions"][0]
    assert "24 months" in cpr.PERSONA_TEMPLATES["TOM"]["either_or_questions"][0]
    assert "12 months" in igc.CAROUSEL_EITHER_OR_Q["TOM"] and "24 months" in igc.CAROUSEL_EITHER_OR_Q["TOM"]

    # Atomic bundle routing for all 3 Meta winners locks binary 12 vs 24 months comment
    for tid, title in tom_topics[:3]:
        b = tbg.build_atomic_topic_bundle("TOM", tid, title, cpr.TOPIC_BODY_EXPLAINERS[tid])
        assert "12 months" in b["comment_question"] and "24 months" in b["comment_question"]
        assert "real cash" not in str(b["focus_metric"]).lower()


def test_d74_kfg_parent_formula_33in_promoted_and_930pm_demoted() -> None:
    kfg_topics = cpr.DIV_CONFIGS["KFG"]["topics"]
    assert len(kfg_topics) == 10
    top2_titles = [t for _, t in kfg_topics[:2]]

    assert '(Dad + Mom ± 5") ÷ 2' in top2_titles[0]
    assert "±3.3 Inches" in top2_titles[0]
    assert "US CDC Percentile" in top2_titles[1]

    # Sleep / 9:30 PM bedtime dominance sharply removed from active KFG topic pool & primary slots
    for tid, title in kfg_topics:
        low = f"{tid} {title}".lower()
        assert "9:30 pm" not in low, f"9:30 PM must be demoted from KFG active topics: {title}"
        assert "sleep_debt" not in low and "bedtime_snack" not in low
        assert not HANGUL_RE.search(title)

    # ±3.3 inches & ±8.5 cm in primary body & atomic bundle
    body0 = cpr.TOPIC_BODY_EXPLAINERS["kfg_meta_mid_parental_33in"]
    assert "±3.3 inches" in body0 and "±8.5 cm" in body0 and "US CDC" in body0

    q0 = phg.COMMENT_QUESTION_BANK_20["KFG"][0]
    assert "±3.3 in" in q0 and "US CDC" in q0 and "9:30" not in q0
    assert phg.is_valid_1vs2_question("KFG", q0)[0]
    assert "9:30" not in phg.ENDING_SHARE_VOTE_BY_DIV["KFG"]
    assert "±3.3 in" in phg.ENDING_SHARE_VOTE_BY_DIV["KFG"]
    assert "9:30" not in igc.CAROUSEL_EITHER_OR_Q["KFG"]
    assert "±3.3 in" in igc.CAROUSEL_EITHER_OR_Q["KFG"]
    assert "9:30" not in wpe.DIV_DECEMBER_TOOL_URLS["KFG"]["label"]
    assert "±3.3 in" in wpe.DECEMBER_SEASONAL_TOPICS["KFG"][0]["headline"].lower()

    b = tbg.build_atomic_topic_bundle("KFG", "kfg_meta_mid_parental_33in", top2_titles[0], body0)
    assert b["topic_family"] == "kfg_mid_parental_myth"
    assert b["focus_metric"]["hero_metric"] == "±3.3 in"
    assert "9:30" not in b["comment_question"]


def test_d74_gba_nisa_2000m_halving_3step_order_and_binary_comment() -> None:
    gba_topics = cpr.DIV_CONFIGS["GBA"]["topics"]
    assert len(gba_topics) == 10
    top2_titles = [t for _, t in gba_topics[:2]]

    assert "新NISA 2,000万円" in top2_titles[0] and "半減" in top2_titles[0] and "3段階" in top2_titles[0]
    assert "株100%" in top2_titles[1] and "24ヶ月安全資金" in top2_titles[1]

    # Zero weak "遅くない", zero banned "【警告】", zero Hangul across all GBA pools
    for tid, title in gba_topics:
        body = cpr.TOPIC_BODY_EXPLAINERS[tid]
        assert "遅くない" not in f"{title} {body}"
        assert "【警告】" not in title
        assert not HANGUL_RE.search(f"{title} {body}")

    # 3-step withdrawal order & fixed first-frame disclaimer preserved
    meta_gba = cpr.META_WINNER_HOOKS_D74["GBA"]
    assert "①個人向け国債・預金24ヶ月 → ②特定口座 → ③新NISA温存" in meta_gba["withdrawal_order_3step"]
    assert tbg.GBA_FIRST_FRAME_DISCLAIMER_JA == "※年利3%・5%試算／元本保証なし（投資助言ではありません）"
    assert zv.D72_GBA_FIRST_FRAME_DISCLAIMER == "※年利3%・5%試算／元本保証なし（投資助言ではありません）"
    assert phg.check_promo_hard_gate("GBA", tbg.GBA_FIRST_FRAME_DISCLAIMER_JA, surface="youtube_desc")[0]

    # Locked binary first comment: ①株100% vs ②24ヶ月安全資金
    q0 = phg.COMMENT_QUESTION_BANK_20["GBA"][0]
    assert "①株100%" in q0 and "②24ヶ月安全資金" in q0
    assert phg.is_valid_1vs2_question("GBA", q0)[0]
    assert "①株100%" in phg.ENDING_SHARE_VOTE_BY_DIV["GBA"] and "②24ヶ月安全資金" in phg.ENDING_SHARE_VOTE_BY_DIV["GBA"]
    assert "①株100%" in igc.CAROUSEL_EITHER_OR_Q["GBA"] and "②24ヶ月安全資金" in igc.CAROUSEL_EITHER_OR_Q["GBA"]

    b = tbg.build_atomic_topic_bundle("GBA", "gba_meta_nisa_2000m_halving_order", top2_titles[0])
    assert b["topic_family"] == "gba_nisa_2000m_withdrawal_order"
    assert "①株100%" in b["comment_question"] and "②24ヶ月安全資金" in b["comment_question"]
    assert b["focus_metric"]["context_line"] == tbg.GBA_FIRST_FRAME_DISCLAIMER_JA


def test_d74_hero_mfds_ad_hard_filter_3_safe_hooks_and_ftc_disclosure() -> None:
    # 1. Exact 3 approved safe commerce hooks exist verbatim
    assert set(phg.HERO_COMMERCE_SAFE_HOOKS_3.keys()) == {"gift_compare", "drawer_reversal", "radio_tpo"}
    assert phg.HERO_COMMERCE_SAFE_HOOKS_3["gift_compare"] == (
        "또 냉장고에 쌓이는 홍삼 보내실 건가요? 매일 실제로 타 드시는 따뜻한 차"
    )
    assert phg.HERO_COMMERCE_SAFE_HOOKS_3["drawer_reversal"] == (
        "부모님이 비싼 효도 가전 안 쓰시는 진짜 이유 — 무겁고 복잡하면 손이 안 갑니다"
    )
    assert phg.HERO_COMMERCE_SAFE_HOOKS_3["radio_tpo"] == (
        "찬 바람 부는 저녁 6시, 백운호 사연 라디오 틀어놓고 곁들이는 겨울 다과"
    )

    # 2. MFDS / Fair Labeling & Advertising Act hard filter blocks EVERY forbidden claim
    forbidden_samples = [
        "환절기 기침에 좋은 따뜻한 차 추천",
        "목통증 개선에 딱 좋은 도라지청",
        "겨울 건조함을 확실하게 해결해 드립니다",
        "어머님 고민을 모두 해결하는 선물",
        "무릎 통증 완화에 도움되는 온열기",
        "침침한 시력 완화를 위한 효도 선물",
        "오늘만 한정수량 마감임박 특가 안내",
        "면역력 증진과 질병 예방을 위한 차",
    ]
    for bad in forbidden_samples:
        ok_hg, errs_hg = phg.check_promo_hard_gate("HERO", bad, surface="youtube_desc")
        assert not ok_hg, f"HERO MFDS/Ad hard filter FAILED to block: {bad}"
        ok_cc, errs_cc = phg.validate_hero_commerce_promo_copy(
            f"{phg.HERO_COMMERCE_SAFE_HOOKS_3['gift_compare']}\n{bad}\n{phg.HERO_FTC_DISCLOSURE_LINE}"
        )
        assert not ok_cc, f"HERO commerce validator FAILED to block mixed forbidden claim: {bad}"

    # 3. Unapproved commerce hook MUST fail even with FTC disclosure
    ok_unapproved, errs_unapproved = phg.validate_hero_commerce_promo_copy(
        f"오늘의 추천 효도 선물을 소개해 드립니다.\n{phg.HERO_FTC_DISCLOSURE_LINE}"
    )
    assert not ok_unapproved
    assert "hero_commerce_unapproved_hook_forbidden" in errs_unapproved

    # 4. Approved hook WITHOUT 1-line FTC disclosure MUST fail
    for hk, hook_txt in phg.HERO_COMMERCE_SAFE_HOOKS_3.items():
        ok_no_ftc, errs_no_ftc = phg.validate_hero_commerce_promo_copy(hook_txt, hook_key=hk)
        assert not ok_no_ftc, f"Missing FTC disclosure must be blocked for {hk}"
        assert "hero_commerce_missing_ftc_disclosure" in errs_no_ftc

        # 5. Approved hook WITH 1-line FTC disclosure MUST pass
        post = phg.build_hero_safe_commerce_post(hk, "따뜻한 겨울 준비물관에서 천천히 구경해 보세요.")
        assert phg.HERO_FTC_DISCLOSURE_LINE in post
        ok_pass, errs_pass = phg.validate_hero_commerce_promo_copy(post, hook_key=hk)
        assert ok_pass, f"Compliant HERO commerce post failed for {hk}: {errs_pass}"

    # 6. Existing Baek Woon-ho story Shorts rules remain strictly intact
    assert tbg.validate_directive72_compliance("HERO", "", is_mid_body_web_ui=True)[0] is False
    assert tbg.validate_directive72_compliance("HERO", "", is_mid_body_web_ui=False)[0] is True
    for _, title in cpr.DIV_CONFIGS["HERO"]["topics"]:
        assert "황영웅" not in title and "임영웅" not in title


def test_d74_kfk_winter_vacation_retired_and_meta_winners_promoted() -> None:
    kfk_topics = cpr.DIV_CONFIGS["KFK"]["topics"]
    assert len(kfk_topics) == 14
    top3_titles = [t for _, t in kfk_topics[:3]]

    assert "아빠 170·엄마 158인데 예상키 180?" in top3_titles[0]
    assert "우리 아이 몇 백분위?" in top3_titles[1] and "질병관리청" in top3_titles[1]
    assert "뼈나이 ±2년" in top3_titles[2]

    # Zero '겨울방학' across active KFK Shorts/SNS/written pools
    for tid, title in kfk_topics:
        body = cpr.TOPIC_BODY_EXPLAINERS[tid]
        assert "겨울방학" not in f"{title} {body}"
        for banned in ("최저가", "할인율", "특가", "폭탄세일", "쿠팡", "진단", "처방", "치료"):
            assert banned not in f"{title} {body}"

    assert "겨울방학" not in wpe.DIV_DECEMBER_TOOL_URLS["KFK"]["label"]
    for item in wpe.DECEMBER_SEASONAL_TOPICS["KFK"]:
        joined = " ".join(item.values())
        assert "겨울방학" not in joined, f"Retired '겨울방학' still present in KFK written pool: {item['id']}"
    assert "아빠 170·엄마 158인데 예상키 180?" in wpe.DECEMBER_SEASONAL_TOPICS["KFK"][0]["headline"]
    assert "뼈나이 ±2년" in wpe.DECEMBER_SEASONAL_TOPICS["KFK"][1]["headline"]
    assert "의료 행위 아님" in wpe.DECEMBER_SEASONAL_TOPICS["KFK"][0]["seasonal_note"]

    # Primary KFK comment & share vote use KDCA percentile + bone age ±2yr
    q0 = phg.COMMENT_QUESTION_BANK_20["KFK"][0]
    assert "질병관리청" in q0 and "백분위" in q0 and "뼈나이 ±2년" in q0
    assert phg.is_valid_1vs2_question("KFK", q0)[0]
    assert "백분위" in phg.ENDING_SHARE_VOTE_BY_DIV["KFK"] and "뼈나이 ±2년" in phg.ENDING_SHARE_VOTE_BY_DIV["KFK"]
    assert "백분위" in igc.CAROUSEL_EITHER_OR_Q["KFK"]

    # Atomic bundle routing for KFK Meta winner carries non-medical educational notice
    b = tbg.build_atomic_topic_bundle("KFK", "kfk_meta_parent_170_158_reversal", top3_titles[0])
    assert b["topic_family"] == "kfk_parent_reversal_percentile"
    assert "교육 참고" in b["free_cta_pointer"] and "의료 행위 아님" in b["free_cta_pointer"]


def test_d74_all_44_topics_and_100_comments_integrity_and_defaults() -> None:
    # Verify D74 visual hook defaults across all 5 divisions
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        assert div in zv.D74_META_WINNER_HOOK_DEFAULTS
        assert zv.D74_META_WINNER_HOOK_DEFAULTS[div].strip()
        assert phg.check_promo_hard_gate(div, zv.D74_META_WINNER_HOOK_DEFAULTS[div], surface="youtube_title")[0]

    # Verify all 44 topics across TOM/KFG/GBA/KFK pass full Directive #61 + Hard Gate + textbook opening
    total_checked = 0
    for div in ("TOM", "KFG", "GBA", "KFK"):
        for tid, title in cpr.DIV_CONFIGS[div]["topics"]:
            body = cpr.TOPIC_BODY_EXPLAINERS[tid]
            spoken = cpr.build_natural_spoken_hook(div, title, body, None, "comment?")
            desc = phg.dedupe_youtube_description_title(title, f"Link: https://example.com\n\n{title}\n\n{body}")
            ok_int, errs_int = phg.check_script_audio_integrity_gate(
                div=div,
                title=title,
                spoken_script=spoken,
                desc=desc,
                enforce_tom_compact=(div == "TOM"),
            )
            assert ok_int, f"{div}:{tid} failed integrity gate: {errs_int}"
            assert phg.check_promo_hard_gate(div, title, surface="youtube_title")[0], f"{div}:{tid} title blocked"
            assert phg.check_promo_hard_gate(div, spoken, surface="youtube_desc")[0], f"{div}:{tid} spoken blocked"
            assert phg.check_textbook_opening_gate(title)[0], f"{div}:{tid} textbook opening blocked"
            total_checked += 1
    assert total_checked == 44

    # Verify all 100 comments in COMMENT_QUESTION_BANK_20 pass 1vs2 & Hard Gate
    total_q = 0
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        bank = phg.COMMENT_QUESTION_BANK_20[div]
        assert len(bank) == 20 and len(set(bank)) == 20
        for q in bank:
            assert phg.is_valid_1vs2_question(div, q)[0], f"Bad question {div}: {q}"
            total_q += 1
    assert total_q == 100
