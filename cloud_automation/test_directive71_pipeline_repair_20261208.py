#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for 2026-12-08 HQ Urgent 4-Item Video Pipeline Repair:
  1. HERO 21-day / >0.50 similarity fallback (lyric-rich slide_body + multi-candidate retry loop)
  2. promo_hard_gate.py __main__ self-test compliance (TOM profile CTA + KFK explicit CTA)
  3. dawn_0200 community & Studio worker fixes (zero daytime CDP, TOM aliases, no silent applied_ops=[])
  4. live_web_deployer.py zero---autostash rollback lock on dirty working trees
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import promo_hard_gate as phg  # noqa: E402


def _sample_hero_songs():
    cat_path = Path(r"D:\드림컴퍼니\4사업부\data\baek_woonho_6songs_mv_catalog.json")
    if cat_path.exists():
        return json.loads(cat_path.read_text(encoding="utf-8"))["songs"]
    return [
        {
            "song_id": "hometown_first_train",
            "title": "고향역 첫차",
            "filename": "hometown_first_train.mp3",
            "slices": [
                {
                    "slice_id": "chorus1",
                    "label": "하이라이트 후렴 무대",
                    "duration_sec": 34.0,
                    "min_cue_vocal_ratio": 0.9,
                    "cues": [
                        [0.35, 6.43, "기적 소리 울리며", "달려가는 고향역 첫차"],
                        [6.98, 13.28, "차창 밖에 스쳐 가는", "그리운 고향 산천아"],
                    ],
                },
                {
                    "slice_id": "verse1",
                    "label": "1절 첫 소절 무대",
                    "duration_sec": 32.0,
                    "min_cue_vocal_ratio": 0.85,
                    "cues": [
                        [0.35, 6.1, "희미한 가로등 불", "새벽 안개 정거장에"],
                    ],
                },
            ],
        },
        {
            "song_id": "harbor_light",
            "title": "항구의 등불",
            "filename": "harbor_light.mp3",
            "slices": [
                {
                    "slice_id": "chorus1",
                    "label": "하이라이트 후렴 무대",
                    "duration_sec": 34.0,
                    "min_cue_vocal_ratio": 0.92,
                    "cues": [
                        [0.35, 7.38, "불을 켜라 항구의 등불", "어두운 밤바다에"],
                        [7.88, 13.78, "지친 어선 길 비추는", "따뜻한 등대처럼"],
                    ],
                },
            ],
        },
    ]


def test_hero_recovers_from_dec05_boilerplate_record_and_passes_final_gate():
    """Replays exact 2026-12-05 HERO boilerplate record that caused 12/06-12/07 skips."""
    songs = _sample_hero_songs()
    dec05_record = {
        "div": "HERO",
        "date": "2026-12-05",
        "topic_id": "hero_mv_baek_woon_ho_yeonga_chorus1",
        "hero_song_slice_key": "baek_woon_ho_yeonga:chorus1",
        "title": "명절 끝 딸이 냉장고 문에 몰래 붙이고 간 세 줄 인사, 백운호 〈백운호 연가〉 #백운호 #트로트",
        "spoken_script_excerpt": (
            "명절 끝 딸이 냉장고 문에 몰래 붙이고 간 세 줄 인사. 광고 0초·로그인 없음, "
            "AI 가상 트로트 가수 백운호 〈백운호 연가〉 (하이라이트 후렴 무대 · 왕글씨 가사). "
            "백운호 〈어머니의 봄날〉 2분 45초 무료 완곡 듣기와 매주 금요일 저녁 6시 정규 15분 사연 라디오 (18:15 방송), "
            "무료 라디오방에서 바로 이어 들으세요. 자식·친구에게 카톡으로 보내는 오늘의 큰글씨 안부카드 무료 받기(paradise-hero.co"
        ),
    }
    chosen, rejs = cpr.select_hero_mv_candidate_with_fallback(
        songs_list=songs,
        rot_idx=342 * 2,  # 2026-12-08 SLOT_A
        recent_records=[dec05_record],
        today_date=dt.date(2026, 12, 8),
        utm_yt="https://paradise-hero.com/go/yt-a",
        utm_ig="https://paradise-hero.com/go/ig",
    )
    assert chosen is not None, f"HERO fallback unexpectedly skipped! rejections={rejs[:3]}"
    # Final 21-day gate on exact chosen title + slide_body MUST PASS (zero pre/final mismatch!)
    ok_final, errs_final, meta_final = phg.check_21d_duplicate_cooldown_gate(
        div="HERO",
        topic_id=chosen["topic_id"],
        title=chosen["title"],
        script=chosen["script"],
        recent_records=[dec05_record],
        today_date=dt.date(2026, 12, 8),
        hero_song_id=chosen["hero_song_id"],
        hero_slice_id=chosen["hero_slice_id"],
    )
    assert ok_final, f"Final gate rejected fallback winner: {errs_final} meta={meta_final}"
    assert meta_final["max_script_similarity"] <= 0.50


def test_hero_fallback_cycles_past_forced_similarity_collision():
    """Forces first candidate to collide >0.50 on BOTH title & script -> must auto-fallback and pass."""
    songs = _sample_hero_songs()
    rot_idx = 342 * 2
    first_song, first_slice = cpr.order_hero_song_slices_chorus_first(songs, rot_idx)[0]
    first_opener = cpr.HERO_EMOTIONAL_ONE_LINE_OPENERS[rot_idx % len(cpr.HERO_EMOTIONAL_ONE_LINE_OPENERS)]
    first_copy = cpr.build_hero_3step_flywheel_copy(
        song=first_song,
        sl=first_slice,
        opener_chosen=first_opener,
        either_or_q=phg.pick_rotating_comment_question("HERO", rot_idx),
        utm_yt="https://paradise-hero.com/go/yt-a",
        utm_ig="https://paradise-hero.com/go/ig",
    )
    collision_rec = {
        "div": "HERO",
        "date": "2026-12-07",
        "topic_id": f"hero_mv_other_collision",
        "hero_song_slice_key": "other_song:chorus2",
        "title": f"{first_opener} — 백운호 〈{first_song['title']}〉 #백운호 #트로트"[:95],
        "spoken_script_excerpt": first_copy["slide_body"][:240],
    }
    chosen, rejs = cpr.select_hero_mv_candidate_with_fallback(
        songs_list=songs,
        rot_idx=rot_idx,
        recent_records=[collision_rec],
        today_date=dt.date(2026, 12, 8),
        utm_yt="https://paradise-hero.com/go/yt-a",
        utm_ig="https://paradise-hero.com/go/ig",
    )
    assert chosen is not None, f"Fallback failed to recover from collision: {rejs[:3]}"
    assert len(rejs) >= 1, "Expected at least 1 blocked collision before fallback succeeded"
    assert chosen["title"] != collision_rec["title"]


def test_promo_hard_gate_main_self_test_passes():
    r = subprocess.run(
        [sys.executable, "-X", "utf8", str(CLOUD_DIR / "promo_hard_gate.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert r.returncode == 0, f"promo_hard_gate.py self-test failed: {r.stderr}\n{r.stdout}"
    assert "PROMO_HARD_GATE SELF-TEST PASS" in r.stdout


def test_live_web_deployer_forbids_autostash_and_protects_dirty_tree():
    lwd_path = Path(r"D:\드림컴퍼니\text_automation_hq\live_web_deployer.py")
    if not lwd_path.exists():
        return
    src = lwd_path.read_text(encoding="utf-8")
    # Zero `--autostash` flags in live git commands
    assert '"--autostash"' not in src and "'--autostash'" not in src
    assert "_has_dirty_protected_or_unrelated_changes" in src


def test_dawn_0200_worker_fixes_static_checks():
    comm_p = Path(r"D:\드림컴퍼니\shorts_automation_hq\youtube_5channel_community_automator.py")
    up_p = Path(r"D:\드림컴퍼니\shorts_automation_hq\youtube_5channel_auto_uploader.py")
    if not (comm_p.exists() and up_p.exists()):
        return
    comm_src = comm_p.read_text(encoding="utf-8")
    up_src = up_p.read_text(encoding="utf-8")
    # Studio Posts tab first + Create->Create post helper + TOM TruthOfMarket alias
    assert "build_studio_create_post_js" in comm_src
    assert '"truthofmarket"' in comm_src
    assert '"truthofmarket"' in up_src
    # Detailed related-video status + zero silent applied_ops=[] completion + circuit breakers
    assert "attach_related_longform_video_in_studio_detailed" in up_src
    assert "no_ops_applied(" in up_src
    assert "failed_switch_channels" in up_src
    assert "stopped_before_daytime_cutoff" in up_src
