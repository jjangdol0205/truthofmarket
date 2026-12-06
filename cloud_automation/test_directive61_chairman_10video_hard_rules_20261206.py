#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standing Directive #61 (2026-12-06 Chairman 10-Video Full Audit Permanent Hard Rules)
Comprehensive Fail-Closed Regression Suite covering Sections A, B, and C:
  - A: Flow wave queue rebalance (GBA Q2 CANCELLED, TOM Q2 <=2.2s, 3 rejected Q2 -> 3 priority Q3 PENDING,
       all PENDING jobs pass Veo 3.1 hard gate, manifest=220 clips).
  - B: Veo 3.1 prompt lock (0 `35mm`/`film stock`/`film strip`/`vintage frame`, mandatory full-bleed 9:16,
       0 banned subjects; enforced in planner, generator, dawn_runner, promo_hard_gate; 1.5~2.2s hook cap).
  - C: Audio/TTS/Script fixes:
       C-1: 0 body evaporation, 0 dangling truncated endings ("그래서 방금 보신 것처럼—" / "だからこそ最初に話した通はい"),
            0 title-script mismatch (`dC9vmMYsqUU` pillow vs temp), JA sentence preservation in `taste_evaluator`.
       C-2: JA TTS pronunciation dictionary (`新NISA->しんニーサ`, `成行注文->なりゆきちゅうもん`, Kanji preserved on screen)
            + 0 duplicate title lines in YouTube descriptions.
       C-3: HERO zero English URL readout in TTS + exact fixed outro + first-4s story narration parameter & gate.
       C-4: TOM 25-30s (<=85 words) & <=2 core numbers, 0 `gumroad.com` across all active promo publishers,
            KFG first-2s loss hook + direct spoken CTA.
"""

from __future__ import annotations

import inspect
import json
import re
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
ROOT_DIR = CLOUD_DIR.parent.parent
sys.path.insert(0, str(CLOUD_DIR))
if (ROOT_DIR / "scripts").exists():
    sys.path.insert(0, str(ROOT_DIR / "scripts"))
if (ROOT_DIR / "shorts_automation_hq").exists():
    sys.path.insert(0, str(ROOT_DIR / "shorts_automation_hq"))

import cloud_promo_runner as cpr  # noqa: E402
import flow_character_track as fct  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import taste_evaluator as te  # noqa: E402
import zero_ai_video_composer as zvc  # noqa: E402


def test_section_b_veo31_prompt_hard_gate_and_generator_fail_closed() -> None:
    good_9x16 = (
        "Unmanned natural-light documentary live-action video inside a quiet Korean apartment hallway at 10 PM: "
        "cool blue tablet glow spilling softly from the crack of a slightly ajar bedroom door onto dark oak flooring, "
        f"completely unoccupied empty still-life frame, {phg.VEO_REQUIRED_FULL_BLEED_9X16_CLAUSE}."
    )
    ok_g, errs_g = phg.check_veo31_prompt_hard_gate(good_9x16, aspect_ratio="9:16", div="KFK")
    assert ok_g and not errs_g, errs_g

    # 1. Banned film-border keywords (case-insensitive 0 hits!)
    for tok in ("35mm", "35MM", "film stock", "film strip", "vintage frame", "Kodak Portra"):
        ok, errs = phg.check_veo31_prompt_hard_gate(good_9x16 + f" {tok}", aspect_ratio="9:16")
        assert not ok and any("veo_banned_film_border_keyword" in e for e in errs), f"Should block {tok}: {errs}"

    # 2. Missing mandatory full-bleed 9:16 clause
    ok_m, errs_m = phg.check_veo31_prompt_hard_gate(
        "Unmanned sunlit wooden entryway with two pairs of children sneakers, natural morning light, zero text.",
        aspect_ratio="9:16",
    )
    assert not ok_m and "veo_missing_full_bleed_9x16_clause" in errs_m

    # 3. Banned subjects (faces, spoons/forks, height tick marks, clocks, silhouettes, giant objects)
    for bad_sub in (
        "front-facing face of a smiling child",
        "eating hand holding a metal spoon and fork",
        "close-up of wooden height tick marks and analog desk clock",
        "dignified singer silhouette standing on stage",
        "gigantic oversized teacup",
    ):
        ok_s, errs_s = phg.check_veo31_prompt_hard_gate(
            f"{bad_sub}, {phg.VEO_REQUIRED_FULL_BLEED_9X16_CLAUSE}.",
            aspect_ratio="9:16",
        )
        assert not ok_s and any("veo_banned_subject" in e for e in errs_s), f"Should block {bad_sub}: {errs_s}"

    # 4. Generator itself fails closed BEFORE calling Chrome CDP
    if (ROOT_DIR / "shorts_automation_hq" / "flow_veo31_fast_generator.py").exists():
        import flow_veo31_fast_generator as fgen
        with pytest.raises(ValueError, match="DIRECTIVE #61 VEO PROMPT BLOCKED"):
            fgen.generate_live_flow_clip_via_bridge(
                div_code="KFK",
                prompt="Shot on 35mm Kodak Portra film strip with ruler height tick marks",
                episode_id="TEST_BAD",
                aspect_ratio="9:16",
            )


def test_section_a_b5_flow_hook_duration_cap_and_queue_manifest_rebalance() -> None:
    # 1. Hook duration strictly capped inside 1.50~2.20s (`<=2.2s`)
    assert 1.50 <= fct.SLOT_B_BROLL_INTRO_SEC <= 2.20
    assert 1.50 <= fct.HOOK_CLIP_SEC <= 2.20
    assert phg.clamp_flow_hook_duration_sec(4.5) == 2.20
    assert phg.clamp_flow_hook_duration_sec(3.5, {"max_hook_duration_sec": 2.2}) == 2.20
    assert phg.clamp_flow_hook_duration_sec(0.8) == 1.50

    kfk_tl = zvc.build_kfk_winner_timeline(22.0, has_broll=True)
    assert kfk_tl[0][0] == "hook" and 1.50 <= kfk_tl[0][1] <= 2.20

    # 2. Verify live manifest (220 clips, rejected 3 purged, W1_TOM_Q001_Q2 max_hook_duration_sec=2.2)
    mf_path = CLOUD_DIR.parent / "data" / "flow_vault_manifest.json"
    if mf_path.exists():
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        clips = mf.get("clips") or []
        cids = {str(c.get("clip_id") or "") for c in clips}
        for purged in ("W1_KFK_Q001_Q2", "W1_KFG_Q001_Q2", "W1_HERO_Q001_Q2"):
            assert purged not in cids, f"Rejected clip still in manifest: {purged}"
        tom_q2 = next((c for c in clips if c.get("clip_id") == "W1_TOM_Q001_Q2"), None)
        assert tom_q2 is not None and float(tom_q2.get("max_hook_duration_sec", 99)) <= 2.2

    # 3. Verify live flow_wave_queue.json (monorepo)
    q_path = ROOT_DIR / "data" / "flow_wave_queue.json"
    if q_path.exists():
        import flow_vault_dawn_runner as dawn
        q_data = json.loads(q_path.read_text(encoding="utf-8"))
        by_id = {j["job_id"]: j for j in q_data.get("jobs", [])}
        assert by_id["W1_GBA_Q001_Q2"]["status"] == "CANCELLED"
        for rej_id in ("W1_KFK_Q001_Q2", "W1_KFG_Q001_Q2", "W1_HERO_Q001_Q2"):
            assert by_id[rej_id]["status"] == "REJECTED_CHAIRMAN_20261206"
        # Verify priority ordering deterministically (re-marking Q3 PENDING on an in-memory copy so live completed batches don't flake!)
        q_sim = {
            **q_data,
            "jobs": [
                (
                    {**j, "status": "PENDING"}
                    if j.get("job_id") in ("W1_KFK_Q001_Q3", "W1_KFG_Q001_Q3", "W1_HERO_Q001_Q3")
                    else ({**j, "status": "DONE"} if j.get("job_id") == "W1_KFK_Q001_Q4" else j)
                )
                for j in q_data.get("jobs", [])
            ],
        }
        batch = dawn.select_batch_from_queue(q_sim, daily_credit_cap=600, max_clips=5)
        assert [j["job_id"] for j in batch[:3]] == ["W1_KFK_Q001_Q3", "W1_KFG_Q001_Q3", "W1_HERO_Q001_Q3"]


def test_section_c1_all_44_topics_integrity_zero_evaporation_and_mismatch_block() -> None:
    # 1. Every single topic across TOM/KFG/GBA/KFK passes Directive #61 full integrity gate
    checked = 0
    for div in ("TOM", "KFG", "GBA", "KFK"):
        for tid, title in cpr.DIV_CONFIGS[div]["topics"]:
            assert tid in cpr.TOPIC_BODY_EXPLAINERS, f"Missing body explainer for {div}:{tid}"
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
            assert ok_int, f"{div}:{tid} failed Directive #61 integrity gate: {errs_int} | spoken={spoken}"
            ok_hg, errs_hg = phg.check_promo_hard_gate(div, spoken, surface="youtube_desc")
            assert ok_hg, f"{div}:{tid} failed promo_hard_gate: {errs_hg}"
            checked += 1
    assert checked == 44

    # 2. Negative tests: body evaporation, dangling half-cut ending, dC9vmMYsqUU pillow-vs-temp mismatch
    ok_evap, errs_evap = phg.check_script_audio_integrity_gate(
        "GBA",
        "【警告】朝9時の成行注文だけは避けてください",
        "朝9時の成行注文だけは避けてください。だからこそ、最初に話した通り、",
    )
    assert not ok_evap
    assert any("body_evaporation" in e for e in errs_evap)
    assert "truncated_or_dangling_final_sentence" in errs_evap

    ok_mis, errs_mis = phg.check_script_audio_integrity_gate(
        "KFK",
        "어른 베개 베고 자는 아이, 밤사이 목 각도 꺾이면 성장 리듬이 뚝 끊깁니다 #Shorts",
        "새벽마다 이불 차고 깨는 아이, 침실 온도 2도만 바꿔도 밤사이 성장 리듬이 달라집니다. 잠들기 전 환기부터 점검해 보세요. 아래 링크에서 확인하세요.",
    )
    assert not ok_mis and any("title_script_keyword_mismatch" in e for e in errs_mis)

    # 3. Taste evaluator preserves Japanese body & NEVER overwrites concrete '어른 베개' topic with '침실 온도'!
    kfk_pillow_title = "어른 베개 베고 자는 아이, 밤사이 목 각도 꺾이면 성장 리듬이 뚝 끊깁니다"
    kfk_pillow_script = cpr.TOPIC_BODY_EXPLAINERS["kfk_rev_pillow_neck_4cm"]
    res_p = te.evaluate_and_refine_for_taste("KFK", kfk_pillow_title, kfk_pillow_script)
    assert "베개" in res_p["candidate"]["spoken_script"] and "침실 온도" not in res_p["candidate"]["spoken_script"]

    gba_title = "【警告】朝9時の成行注文だけは避けてください｜50代新NISAの隠れ損失"
    gba_script = cpr.TOPIC_BODY_EXPLAINERS["gba_warn_9am_market_order"]
    res_g = te.evaluate_and_refine_for_taste("GBA", gba_title, gba_script)
    assert "成行注文" in res_g["candidate"]["spoken_script"]
    assert len([x for x in re.split(r"(?<=[。？！])\s*", res_g["candidate"]["spoken_script"]) if len(x.strip()) >= 6]) >= 3


def test_section_c2_japanese_tts_pronunciation_and_zero_duplicate_desc_title() -> None:
    # TTS input converts high-risk Kanji while visual subtitles retain standard Kanji!
    sample = "【警告】朝9時の成行注文だけは避けてください。50代からの新NISAと個人向け国債で狼狽売りを防ぐ。"
    tts_in = phg.normalize_japanese_tts_text(sample)
    assert "しんニーサ" in tts_in
    assert "なりゆきちゅうもん" in tts_in
    assert "こじんむけこくさい" in tts_in
    assert "ろうばいうり" in tts_in
    assert "新NISA" not in tts_in and "成行注文" not in tts_in

    sub_lines = phg.split_to_short_subtitle_lines("50代からの新NISA、朝9時の成行注文に注意。", lang="ja")
    joined_subs = "".join(sub_lines)
    assert "新NISA" in joined_subs and "成行注文" in joined_subs

    # Duplicate title dedup
    t = "【警告】朝9時の成行注文だけは避けてください｜50代新NISAの隠れ損失 #Shorts"
    dup_desc = f"無料30秒: https://getbreakai.com/go/yt\n\n{t}\n\n【警告】朝9時の成行注文だけは避けてください｜50代新NISAの隠れ損失\n\n本文です。"
    cleaned_desc = phg.dedupe_youtube_description_title(t, dup_desc)
    assert cleaned_desc.count("朝9時の成行注文だけは避けてください") == 1


def test_section_c3_hero_zero_english_url_and_first_4s_story_wiring() -> None:
    assert phg.HERO_DJ_OUTRO_SPOKEN_KO == "화면 아래 동그란 백운호 사진 누르시고 첫 줄 파란 글씨 터치하세요."
    assert not phg.HERO_SPOKEN_URL_FORBIDDEN_RE.search(phg.HERO_DJ_OUTRO_SPOKEN_KO)
    assert phg.HERO_SPOKEN_URL_FORBIDDEN_RE.search("아래 paradise-hero.com에서 무료로 받으세요.")
    assert phg.HERO_SPOKEN_URL_FORBIDDEN_RE.search("패러다이스 대시 히어로 점 컴")

    ok_bad_hero, errs_bad_hero = phg.check_script_audio_integrity_gate(
        "HERO",
        "명절 끝 딸이 냉장고 문에 몰래 붙이고 간 세 줄 인사 — 백운호",
        "명절 끝 딸이 냉장고 문에 몰래 붙이고 간 세 줄 인사. paradise-hero.com에서 받으세요.",
    )
    assert not ok_bad_hero and "hero_spoken_english_url_forbidden" in errs_bad_hero

    ok_good_hero, errs_good_hero = phg.check_script_audio_integrity_gate(
        "HERO",
        "명절 끝 딸이 냉장고 문에 몰래 붙이고 간 세 줄 인사 — 백운호",
        f"명절 끝 딸이 냉장고 문에 몰래 붙이고 간 세 줄 인사. 백운호의 노래로 위로해 드립니다. {phg.HERO_DJ_OUTRO_SPOKEN_KO}",
    )
    assert ok_good_hero, errs_good_hero
    assert "opener_story" in inspect.signature(cpr.render_hero_trot_music_short_mp4).parameters


def test_section_c4_tom_compact_zero_gumroad_and_kfg_first_2s_hook_cta() -> None:
    # 1. All 12 TOM story packages (SLOT_A + SLOT_B) are <= 85 words (~25-30s) & <= 2 core numbers
    for slot_id in ("SLOT_A", "SLOT_B"):
        for seed in range(7):
            pkg = cpr.build_tom_daily_smh_fg_briefing_package(None, slot_id=slot_id, rot_q_seed=seed)
            ok_int, errs_int = phg.check_script_audio_integrity_gate(
                div="TOM",
                title=pkg["yt_title"],
                spoken_script=pkg["spoken_script"],
                desc=pkg["description"],
                enforce_tom_compact=True,
            )
            assert ok_int, f"TOM {slot_id} seed={seed} failed compactness/integrity: {errs_int} | {pkg['spoken_script']}"
            assert "gumroad" not in pkg["description"].lower()
            assert "gumroad" not in pkg["ig_caption"].lower()
            assert "gumroad" not in pkg["pinned_comment"].lower()

    # 2. Zero active Gumroad URLs in all active promo publisher code
    for fname in (
        "cloud_promo_runner.py",
        "flagship_longform_producer.py",
        "pinterest_global_v5_publisher.py",
        "pinterest_official_publisher.py",
        "build_pinterest_rss_feeds.py",
        "brevo_calculator_tag_sequences.py",
    ):
        txt = (CLOUD_DIR / fname).read_text(encoding="utf-8", errors="ignore")
        assert "gumroad.com" not in txt.lower(), f"Gumroad URL leaked in {fname}!"

    ok_gum, errs_gum = phg.check_promo_hard_gate("TOM", "Buy $19 PDF on https://beable6.gumroad.com/l/test", surface="youtube_desc")
    assert not ok_gum and any("gumroad_legacy_pg" in e for e in errs_gum)


def test_20261206_channel_audit_bluesky_did_custom_handle_x_and_tg_freeze(monkeypatch) -> None:
    import io
    import urllib.error
    import yaml
    import bluesky_x_official_publisher as bsx

    # 1. Exact immutable DID & custom domain maps
    assert bsx.BLUESKY_IMMUTABLE_DIDS == {
        "TOM": "did:plc:qzzvybbcdhui4dvtafrb4ibe",
        "KFG": "did:plc:myf3zgmkoe4yxdzwi6sathb5",
        "GBA": "did:plc:hzcmv5sidoxqd6tyicfx5tzr",
    }
    assert bsx.BLUESKY_CUSTOM_DOMAIN_HANDLES == {
        "TOM": "truthofmarket.com",
        "KFG": "kisfitglobal.com",
        "GBA": "getbreakai.com",
    }

    # 2. createSession 401 on stale legacy handle -> seamless automatic DID fallback!
    calls: list[tuple[str, dict]] = []

    class _FakeResp:
        def __init__(self, payload: dict):
            self._raw = json.dumps(payload).encode("utf-8")
        def read(self) -> bytes:
            return self._raw
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def fake_urlopen_fallback(req, timeout=20):
        body = json.loads(req.data.decode("utf-8"))
        calls.append((req.full_url, body))
        if req.full_url == bsx.BLUESKY_CREATE_SESSION_URL and body["identifier"] == "truthofmarket.bsky.social":
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error":"AuthenticationRequired"}'))
        if req.full_url == bsx.BLUESKY_CREATE_SESSION_URL and body["identifier"] == "did:plc:qzzvybbcdhui4dvtafrb4ibe":
            return _FakeResp({"did": "did:plc:qzzvybbcdhui4dvtafrb4ibe", "handle": "truthofmarket.bsky.social", "accessJwt": "jwt_ok"})
        if req.full_url == bsx.BLUESKY_UPDATE_HANDLE_URL:
            return _FakeResp({})
        raise AssertionError(f"Unexpected call: {req.full_url} {body}")

    monkeypatch.setattr(bsx.urllib.request, "urlopen", fake_urlopen_fallback)
    sess, used_id = bsx._bsky_create_session_with_did_fallback("TOM", "truthofmarket.bsky.social", "pw123")
    assert used_id == "did:plc:qzzvybbcdhui4dvtafrb4ibe"
    assert sess["accessJwt"] == "jwt_ok"

    # 3a. updateHandle migrates legacy handle -> custom domain
    upd = bsx._bsky_ensure_custom_domain_handle("TOM", "jwt_ok", "truthofmarket.bsky.social")
    assert upd["attempted"] is True and upd["updated"] is True and upd["handle"] == "truthofmarket.com"
    assert any(u == bsx.BLUESKY_UPDATE_HANDLE_URL and b == {"handle": "truthofmarket.com"} for u, b in calls)

    # 3b. Idempotent: already custom domain -> 0 API calls
    before_n = len(calls)
    noop = bsx._bsky_ensure_custom_domain_handle("TOM", "jwt_ok", "truthofmarket.com")
    assert noop["attempted"] is False and noop["status"] == "already_custom_domain"
    assert len(calls) == before_n

    # 3c. Non-fatal on HTTP 400 (DNS propagation lag) -> does NOT raise!
    def fake_urlopen_400(req, timeout=20):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(b'{"error":"InvalidHandle"}'))

    monkeypatch.setattr(bsx.urllib.request, "urlopen", fake_urlopen_400)
    nf = bsx._bsky_ensure_custom_domain_handle("GBA", "jwt_ok", "getbreakai.bsky.social")
    assert nf["attempted"] is True and nf["updated"] is False and nf["status"] == "nonfatal_http_400"

    # 4. X freeze in social-bsky-x-golden.yml (ALL 9 cron branches strictly PLAT="bsky")
    wf_dir = CLOUD_DIR.parent / ".github" / "workflows"
    golden_txt = (wf_dir / "social-bsky-x-golden.yml").read_text(encoding="utf-8")
    assert isinstance(yaml.safe_load(golden_txt), dict)
    assert 'PLAT="all"' not in golden_txt
    assert golden_txt.count('PLAT="bsky"') >= 10  # default + all 9 cron cases

    # 5. TOM Telegram channel (@truthofmarketss) freeze in daily_market_sync.yml
    sync_txt = (wf_dir / "daily_market_sync.yml").read_text(encoding="utf-8")
    sync_parsed = yaml.safe_load(sync_txt)
    assert isinstance(sync_parsed, dict)
    steps = sync_parsed["jobs"]["sync-market-data"]["steps"]
    tg_step = next(s for s in steps if "Broadcast English Daily Briefing" in str(s.get("name", "")))
    assert tg_step.get("if") == "${{ vars.TOM_TG_CHANNEL_ENABLED == 'true' }}"
    assert tg_step.get("continue-on-error") is True

