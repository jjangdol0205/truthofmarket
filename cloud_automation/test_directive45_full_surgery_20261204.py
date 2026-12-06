#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Integration Tests for HQ Directive #45 Full Surgery (2026-12-04):
  - Surgery A: 21-day duplicate topic/sentence hard cooldown + >0.50 Jaccard/SequenceMatcher
               similarity Fail-Closed blocking (prefix-swap bypass eliminated; auto-swap or safe skip!)
  - Surgery B: shadow_14d early unlock on 2026-12-04 (ACTIVE mode), <0.5x channel median immediate
               0x cull, >=2.0x winner 70% exploit slot, D1 ab_hook_evolution_log + topic_hook_weights
  - Surgery C:
      * KFK: 21d seal on lips/heel/siblings + 14 distinct everyday-reversal topics + UI compressed to final 3.0~3.5s
      * HERO: song x slice 21d cooldown + <=1x/wk longform (Fri only) + Cut 4 fixed Kakao card CTA
      * GBA: SMH Fear & Greed daily bulletin 100% banned + 【警告】新NISA lineup + IG 48h cooldown
      * KFG: milk 4 cups 21d seal + myth-busting lineup + IG 48h cooldown
      * TOM: SMH bulletin retired + Mon/Wed/Fri 3x/wk low-frequency Flow cinematic + IG 48h cooldown
  - Surgery D: Internal /go/* & owned-domain probe forces `?internal_check=1` + `X-Internal-Test: 1`,
               Related Video (16:9 guide) + blue click link bridge audit, and 12/18 Go/No-Go config.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import ab_evolution_engine as abe  # noqa: E402
import cloud_promo_runner as cpr  # noqa: E402
import ig_carousel_publisher as igc  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import weekly_hill_climber as whc  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def test_surgery_a_21d_duplicate_cooldown_and_similarity_over_050_blocks_prefix_bypass() -> None:
    today = dt.date(2026, 12, 4)
    recent = [
        {
            "div": "KFG",
            "date": "2026-12-01",
            "topic_id": "kfg_myth_parent_avg_35in",
            "title": "Don't Just Average Mom and Dad's Height — It Misses by 3.5 Inches #Shorts",
            "spoken_script_excerpt": "Averaging mom and dad height alone can miss adult height by up to 3.5 inches on US CDC tables.",
        },
        {
            "div": "KFK",
            "date": "2026-11-30",
            "topic_id": "kfk_rev_desk_elbow_angle",
            "title": "초등학생 책상 높이 3cm만 낮춰도 척추 펴지며 키 크는 자세가 달라집니다 #Shorts",
            "spoken_script_excerpt": "초등학생 책상 높이가 팔꿈치보다 높으면 어깨가 올라가고 척추가 눌려 성장 자세가 무너집니다.",
        },
        # Older than 21 days -> MUST be allowed again!
        {
            "div": "KFG",
            "date": "2026-11-10",
            "topic_id": "kfg_myth_shoe_size_spurt",
            "title": "Two Shoe Sizes in 6 Months? The Growth Spurt Window Parents Often Miss",
        },
    ]

    # 1. Exact topic_id repeat inside 21d -> BLOCKED
    ok1, errs1, _ = phg.check_21d_duplicate_cooldown_gate(
        "KFG", "kfg_myth_parent_avg_35in", "Completely different title about pediatric shoes",
        recent_records=recent, today_date=today,
    )
    assert not ok1 and any("duplicate_topic_21d_cooldown" in e for e in errs1)

    # 2. Prefix-swap bypass attempt ("Pediatric Prep Guide: ..." on same title) -> BLOCKED by >0.50 similarity!
    ok2, errs2, meta2 = phg.check_21d_duplicate_cooldown_gate(
        "KFG", "kfg_brand_new_id",
        "Pediatric Prep Guide: Don't Just Average Mom and Dad's Height — It Misses by 3.5 Inches #Shorts",
        recent_records=recent, today_date=today,
    )
    assert not ok2, f"Prefix-swap bypass must be BLOCKED! meta={meta2}"
    assert meta2["max_title_similarity"] > 0.50
    assert any("title_similarity_over_0.50" in e for e in errs2)

    # 3. Korean prefix-swap bypass -> BLOCKED by >0.50 similarity!
    ok3, errs3, meta3 = phg.check_21d_duplicate_cooldown_gate(
        "KFK", "kfk_new_id",
        "부모 필수 성장 기록 · 초등학생 책상 높이 3cm만 낮춰도 척추 펴지며 키 크는 자세가 달라집니다",
        recent_records=recent, today_date=today,
    )
    assert not ok3 and meta3["max_title_similarity"] > 0.50

    # 4. Script similarity > 0.50 even with a different title -> BLOCKED!
    ok4, errs4, meta4 = phg.check_21d_duplicate_cooldown_gate(
        "KFG", "kfg_diff_tid",
        "Brand New Bedtime Window Question for Ages 6 to 11",
        script="Averaging mom and dad height alone can miss adult height by up to 3.5 inches on US CDC tables.",
        recent_records=recent, today_date=today,
    )
    assert not ok4 and meta4["max_script_similarity"] > 0.50
    assert any("script_similarity_over_0.50" in e for e in errs4)

    # 5. Record >= 21 days old (2026-11-10 -> 24 days old) -> ALLOWED!
    ok5, errs5, _ = phg.check_21d_duplicate_cooldown_gate(
        "KFG", "kfg_myth_shoe_size_spurt",
        "Two Shoe Sizes in 6 Months? The Growth Spurt Window Parents Often Miss",
        recent_records=recent, today_date=today,
    )
    assert ok5, f"24-day-old topic should pass 21d cooldown: {errs5}"

    # 6. Auto-swap to fresh unique candidate; if ALL exhausted -> return None (safe skip, ZERO prefix bypass!)
    cands = [
        {"topic_id": "kfg_myth_parent_avg_35in", "title": "Don't Just Average Mom and Dad's Height — It Misses by 3.5 Inches"},
        {"topic_id": "kfg_myth_puberty_18mo_jump", "title": "During Puberty, Bone Age Can Jump 18 Months Inside 12 Calendar Months"},
    ]
    chosen, rejs = cpr.select_non_duplicate_candidate_or_skip("KFG", cands, recent, today_date=today)
    assert chosen is not None and chosen["topic_id"] == "kfg_myth_puberty_18mo_jump"
    assert len(rejs) == 1

    chosen_none, rejs_all = cpr.select_non_duplicate_candidate_or_skip("KFG", cands[:1], recent, today_date=today)
    assert chosen_none is None and len(rejs_all) == 1


def test_surgery_b_shadow_14d_early_unlock_and_median_05x_cull() -> None:
    assert abe.DIRECTIVE_45_ACTIVE_UNLOCK is True
    assert abe.ACTIVE_UNLOCK_DATE == "2026-12-04"
    phase_today, day_today = abe.compute_learning_phase(eval_date=dt.date(2026, 12, 4))
    assert phase_today == "active_evolve"
    assert day_today == 10
    phase_before, _ = abe.compute_learning_phase(eval_date=dt.date(2026, 12, 3))
    assert phase_before == "shadow_14d"

    # Weekly hill climber quotas aligned to 70:30 & <0.5x immediate 0x cull
    assert whc.DIRECTIVE_45_ACTIVE_MODE is True
    assert whc.EXPLOITATION_QUOTA == 0.70
    assert whc.EXPLORATION_QUOTA == 0.30
    assert whc.MEDIAN_CULL_RATIO == 0.50
    assert whc.MEDIAN_WINNER_RATIO == 2.00

    # Verify today's persisted live snapshot & weights exist and are ACTIVE
    snap = json.loads((DIV1_ROOT / "data" / "promo_learning_snapshot.json").read_text(encoding="utf-8"))
    assert snap["phase"] == "active_evolve"
    assert snap["generated_at_kst"].startswith("2026-12-04")
    weights = json.loads((DIV1_ROOT / "data" / "topic_hook_weights.json").read_text(encoding="utf-8"))
    assert weights.get("directive_45_active_mode") is True
    assert weights["quotas"]["exploitation_quota"] == 0.70


def test_surgery_c_tom_mwf_3x_week_and_ig_48h_cooldown_until_20261206() -> None:
    # TOM allowed ONLY Mon/Wed/Fri on SLOT_B (Flow cinematic)
    # 2026-12-04 is Friday (allowed on SLOT_B, blocked on retired SLOT_A UI reel)
    fri_kst = dt.datetime(2026, 12, 4, 19, 23, tzinfo=phg.KST)
    sat_kst = dt.datetime(2026, 12, 5, 19, 23, tzinfo=phg.KST)
    sun_kst = dt.datetime(2026, 12, 6, 19, 23, tzinfo=phg.KST)
    mon_kst = dt.datetime(2026, 12, 7, 19, 23, tzinfo=phg.KST)
    tue_kst = dt.datetime(2026, 12, 8, 19, 23, tzinfo=phg.KST)
    wed_kst = dt.datetime(2026, 12, 9, 19, 23, tzinfo=phg.KST)
    thu_kst = dt.datetime(2026, 12, 10, 19, 23, tzinfo=phg.KST)

    for allowed_dt in (mon_kst, wed_kst, fri_kst):
        ok_b, _ = phg.is_tom_scheduled_publish_window(allowed_dt, slot_id="SLOT_B")
        assert ok_b, f"TOM SLOT_B should run on {allowed_dt.strftime('%a')}"
        ok_a, reason_a = phg.is_tom_scheduled_publish_window(allowed_dt, slot_id="SLOT_A")
        assert not ok_a and "slot_a_ui_reel_retired" in reason_a

    for blocked_dt in (tue_kst, thu_kst, sat_kst, sun_kst):
        ok_b, reason_b = phg.is_tom_scheduled_publish_window(blocked_dt, slot_id="SLOT_B")
        assert not ok_b and "tom_mwf_only_skip" in reason_b

    # IG 48h reset cooldown on TOM / KFG / GBA until 2026-12-06 19:00 KST
    during_cd = dt.datetime(2026, 12, 5, 12, 0, tzinfo=phg.KST)
    before_resume = dt.datetime(2026, 12, 6, 18, 55, tzinfo=phg.KST)
    after_resume = dt.datetime(2026, 12, 6, 19, 5, tzinfo=phg.KST)

    for div in ("TOM", "KFG", "GBA"):
        ok_d, r_d = phg.check_ig_reset_48h_cooldown(div, now_kst=during_cd)
        assert not ok_d and "48h_reset_cooldown" in r_d
        ok_b, _ = phg.check_ig_reset_48h_cooldown(div, now_kst=before_resume)
        assert not ok_b
        ok_a, _ = phg.check_ig_reset_48h_cooldown(div, now_kst=after_resume)
        assert ok_a

        # ig_carousel_publisher shares the exact same 48h guard!
        ok_car, r_car = igc._check_meta_rule3_and_rule4_guards(div, {}, now_ts=during_cd.timestamp())
        assert not ok_car and "48h_reset_cooldown" in r_car

        # Raw UI-only reel (`slot_a_realui`) on IG stays blocked even AFTER cooldown resume!
        res_ui = cpr.publish_instagram_reel_via_r2(
            div, Path("nonexistent.mp4"), "cap", "k.mp4",
            ab_track="slot_a_realui", now_kst_override=after_resume,
        )
        assert res_ui["ok"] is False and "flow_broll_only" in str(res_ui.get("skipped", ""))

    # KFK & HERO are NOT blocked by the TOM/KFG/GBA 48h IG reset cooldown
    for div in ("KFK", "HERO"):
        ok_ok, _ = phg.check_ig_reset_48h_cooldown(div, now_kst=during_cd)
        assert ok_ok


def test_surgery_c_gba_smh_bulletin_100pct_banned_and_nisa_warning_lineup() -> None:
    banned_gba_titles = [
        "米国半導体・恐怖指数3.7（高値比-36.8%）｜新NISA老後資金を守る統計 #Shorts",
        "米国半導体・恐怖指数4.7｜新NISA25年統計 #Shorts",
        "恐怖指数 5.9 局面での半導体チェック #Shorts",
        "SMH 恐怖指数 4.7 速報 #Shorts",
    ]
    for bad in banned_gba_titles:
        ok_bm, errs_bm = phg.check_bulletin_manual_opening_gate(bad)
        assert not ok_bm, f"GBA SMH bulletin MUST be blocked: {bad}"
        ok_dup, errs_dup, _ = phg.check_21d_duplicate_cooldown_gate("GBA", "t", bad)
        assert not ok_dup and any("gba_smh_fg_bulletin_banned" in e for e in errs_dup)

    # All GBA topics in DIV_CONFIGS must be 【警告】新NISA/retirement mistakes with ZERO SMH bulletin & ZERO Hangul
    gba_topics = cpr.DIV_CONFIGS["GBA"]["topics"]
    assert len(gba_topics) >= 7
    for tid, title in gba_topics:
        assert title.startswith("【警告】"), f"GBA topic missing 【警告】 hook: {title}"
        assert "恐怖指数" not in title and "SMH" not in title
        assert not HANGUL_RE.search(title)
        ok_hg, errs = phg.check_promo_hard_gate("GBA", title, surface="youtube_title")
        assert ok_hg, f"GBA topic {tid} failed Hard Gate: {errs}"
        ok_21, errs_21, _ = phg.check_21d_duplicate_cooldown_gate("GBA", tid, title)
        assert ok_21, f"GBA topic {tid} tripped 21d seal: {errs_21}"


def test_surgery_c_kfk_14_unique_topics_seal_and_ui_tail_3s_kfg_milk_seal_hero_cut4() -> None:
    # 1. KFK: 14 completely distinct everyday-reversal topics, ZERO lips/heel/siblings, pairwise sim <= 0.50
    kfk_topics = cpr.DIV_CONFIGS["KFK"]["topics"]
    assert len(kfk_topics) == 14
    for i, (tid, title) in enumerate(kfk_topics):
        ok_hg, errs = phg.check_promo_hard_gate("KFK", title, surface="youtube_title")
        assert ok_hg, f"KFK topic {tid} failed Hard Gate: {errs}"
        ok_21, errs_21, _ = phg.check_21d_duplicate_cooldown_gate("KFK", tid, title)
        assert ok_21, f"KFK topic {tid} tripped 21d seal: {errs_21}"
        for j in range(i + 1, len(kfk_topics)):
            sim = phg.compute_text_similarity(title, kfk_topics[j][1])
            assert sim["max_similarity"] <= 0.50, (
                f"KFK topics {tid} & {kfk_topics[j][0]} too similar ({sim['max_similarity']}): {title} vs {kfk_topics[j][1]}"
            )

    # KFK sealed spam topics (lips, heel, siblings) MUST be blocked!
    for bad_kfk in (
        "아침마다 입술이 바짝 마르고 물부터 찾는 초등 아이",
        "초등 3~5학년 부모님만 오늘 밤 꼭 확인하세요: 벽 뒤꿈치 10초 테스트",
        "같은 엄마 아빠 밑에서 자랐는데, 왜 형제 키가 최종 10cm까지 벌어질까요?",
    ):
        ok_k, errs_k, _ = phg.check_21d_duplicate_cooldown_gate("KFK", "x", bad_kfk, today_date=dt.date(2026, 12, 4))
        assert not ok_k and any("sealed_overused_topic_21d" in e for e in errs_k)

    # KFK video timeline (Directive #61 + #65: 1.5~2.2s raw hook cap -> topic-matched minimal focus -> final 3.0~3.5s real_ui; ZERO save_card/chart!)
    for tot in (16.0, 22.0, 30.0):
        plan = zv.build_kfk_winner_timeline(tot)
        assert plan[0][0] == "hook" and 1.5 <= plan[0][1] <= 2.2
        assert plan[-1][0] == "real_ui" and 3.0 <= plan[-1][1] <= 3.5
        assert sum(d for k, d in plan if k == "real_ui") <= 3.5
        assert not any(k in ("save_card", "chart") for k, _ in plan)

    # 2. KFG: milk 4 cups 21d sealed; all KFG topics pass Hard Gate & Zero-Hangul
    ok_milk, errs_milk, _ = phg.check_21d_duplicate_cooldown_gate(
        "KFG", "x", "Stop pouring 4 cups of plain milk a day hoping for extra height inches",
        today_date=dt.date(2026, 12, 4),
    )
    assert not ok_milk and any("kfg_milk_4cups_21d_seal" in e for e in errs_milk)
    for tid, title in cpr.DIV_CONFIGS["KFG"]["topics"]:
        assert not HANGUL_RE.search(title)
        ok_hg, errs = phg.check_promo_hard_gate("KFG", title, surface="youtube_title")
        assert ok_hg, f"KFG topic {tid} failed Hard Gate: {errs}"
        ok_21, errs_21, _ = phg.check_21d_duplicate_cooldown_gate("KFG", tid, title)
        assert ok_21, f"KFG topic {tid} tripped seal: {errs_21}"

    # 3. HERO: Cut 4 fixed Kakao card CTA + Directive #61 zero-URL spoken outro + song x slice 21d cooldown + <=1x/wk longform (Fri only!)
    assert "paradise-hero.com" in phg.HERO_CUT4_KAKAO_CARD_FULL
    assert "카톡" in phg.HERO_CUT4_KAKAO_CARD_FULL and "큰글씨 안부카드" in phg.HERO_CUT4_KAKAO_CARD_FULL
    assert "paradise-hero.com" in phg.ENDING_CTA_BY_DIV["HERO"]
    assert phg.HERO_DJ_OUTRO_SPOKEN_KO == "화면 아래 동그란 백운호 사진 누르시고 첫 줄 파란 글씨 터치하세요."
    assert not phg.HERO_SPOKEN_URL_FORBIDDEN_RE.search(phg.HERO_DJ_OUTRO_SPOKEN_KO)

    hero_recent = [
        {"div": "HERO", "date": "2026-12-03", "hero_song_slice_key": "01_mothers_spring:chorus1", "title": "Old title"},
    ]
    ok_hs, errs_hs, _ = phg.check_21d_duplicate_cooldown_gate(
        "HERO", "hero_mv_01_mothers_spring_chorus1", "새벽 정거장 어머니 사연",
        recent_records=hero_recent, today_date=dt.date(2026, 12, 4),
        hero_song_id="01_mothers_spring", hero_slice_id="chorus1",
    )
    assert not ok_hs and any("hero_song_slice_21d_cooldown" in e for e in errs_hs)

    # Verify HERO longform biweekly scheduler restricted to Friday ONLY (<=1x/week)
    hq_sched_path = HQ_ROOT / "shorts_automation_hq" / "hero_longform_biweekly_scheduler.py"
    if hq_sched_path.exists():
        sys.path.insert(0, str(hq_sched_path.parent))
        import hero_longform_biweekly_scheduler as hls  # noqa: E402
        assert hls.resolve_slot_for_date("2026-12-04") == "FRI"   # Friday -> allowed
        assert hls.resolve_slot_for_date("2026-12-08") is None    # Tuesday -> retired
        assert hls.resolve_slot_for_date("2026-12-06") is None    # Sunday -> retired


def test_surgery_d_internal_go_probe_headers_and_link_bridge_audit_and_gonogo() -> None:
    # 1. Internal /go/* and owned-domain probes MUST get ?internal_check=1 AND X-Internal-Test: 1
    for url in (
        "https://truthofmarket.com/go/yt",
        "https://kidsfit.co.kr/go/yt-a?foo=1",
        "https://getbreakai.com/jp/smh-fear-greed",
    ):
        safe_u, safe_h = phg.enforce_internal_check_probe(url, {"User-Agent": "Test"})
        assert "internal_check=1" in safe_u
        assert safe_h.get("X-Internal-Test") == "1"

    # External non-owned URLs (e.g. YouTube/Google) MUST NOT be mutated!
    ext_u, ext_h = phg.enforce_internal_check_probe("https://www.googleapis.com/youtube/v3/videos", {})
    assert "internal_check=1" not in ext_u
    assert "X-Internal-Test" not in ext_h

    # 2. Link bridge audit validates 16:9 guide + blue clickable /go/yt* link on all 5 divisions
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        cmt = phg.build_clean_social_comment(div, index_seed=1)
        go_u = phg.build_clean_go_link(div, "yt")
        guide_u = phg.FLAGSHIP_16X9_GUIDE_BY_DIV[div]["url"]
        desc = f"Free check: {go_u}\nGuide: {guide_u}\n\n{cmt}"
        audit = phg.build_short_link_bridge_audit(div, desc, cmt, yt_video_id="vid123", playlist_linked_ok=True)
        assert audit["bridge_ok"] is True, f"Link bridge failed for {div}: {audit}"
        assert audit["playlist_linked_ok"] is True
        assert audit["official_playlist_id"] == phg.OFFICIAL_PLAYLIST_BY_DIV[div]

    # 3. 12/18 Go/No-Go criteria file exists and is valid
    gonogo = json.loads((DIV1_ROOT / "data" / "promo_directive45_gonogo_20261218.json").read_text(encoding="utf-8"))
    assert gonogo["evaluation_date_kst"] == "2026-12-18"
    assert set(gonogo["gonogo_criteria_2026_12_18"]["by_division"].keys()) == {"TOM", "KFG", "GBA", "HERO", "KFK"}
