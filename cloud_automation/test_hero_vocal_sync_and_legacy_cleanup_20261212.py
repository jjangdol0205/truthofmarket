#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Regression Tests for 2026-12-12 HERO Vocal-Subtitle Sync,
Korean Particle Spacing Lint, and Legacy HERO Copy Cleanup:
  1. Blocks fixed uniform split regression on HERO song Shorts (`uniform_split_used is False`).
  2. Verifies real vocal onset alignment on a 5.2s instrumental-intro WAV (first subtitle starts
     at real vocal onset ~5.2s, NEVER at 0.0s, and phrases 2-3 snap onto real vocal bursts).
  3. Verifies Korean particle spacing lint auto-fixes ('당신의 인생 이 막' -> '당신의 인생이 막',
     plus all single-syllable particles [이가은는을를에도로와과]) with 0 false positives on
     legitimate determiners ('오늘 이 시간들이') and verbs ('집에 가 보자'), plus Fail-Closed assert.
  4. Verifies 0 legacy HERO copy ('6시 15분'/'18시 15분'/'18:15'/'김쌤의 사랑방'/'김쌤 & 가수 백운호의 오늘의 사랑방')
     across active `cloud_automation`, `data/brand_series_signatures.json`, `data/message_matrix_5div.json`,
     `build_hero_3step_flywheel_copy()`, and `promo_hard_gate.check_promo_hard_gate()`.
  5. End-to-end `compose_directive73_notts_short(div="HERO")` renders cleanly with real vocal onset
     sync and particle-cleaned `.srt` output.
"""

from __future__ import annotations

import json
import re
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import brand_signature as bsig  # noqa: E402
import cloud_promo_runner as cpr  # noqa: E402
import hero_vocal_sync as hvs  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402


def _write_delayed_vocal_intro_wav(out_wav: Path, intro_sec: float = 5.2, total_sec: float = 18.0) -> Path:
    """
    Synthesizes a deterministic 16kHz mono WAV with:
      - [0.0 .. intro_sec]: 100Hz low-bass instrumental intro (ZERO 300-3400Hz vocal energy)
      - [intro_sec .. intro_sec+3.6]: Vocal phrase 1 (440/880/1320Hz harmonic singing)
      - [intro_sec+4.4 .. intro_sec+8.0]: Vocal phrase 2 (520/1040/1560Hz harmonic singing)
      - [intro_sec+8.8 .. min(total_sec-0.4, intro_sec+12.2)]: Vocal phrase 3 (480/960/1440Hz)
    """
    sr = 16000
    n = int(round(total_sec * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    # Soft 100Hz bass accompaniment throughout (below 300Hz vocal bandpass!)
    sig = 0.25 * np.sin(2.0 * np.pi * 100.0 * t)
    phrases = [
        (intro_sec, intro_sec + 3.6, 440.0),
        (intro_sec + 4.4, intro_sec + 8.0, 520.0),
        (intro_sec + 8.8, min(total_sec - 0.4, intro_sec + 12.2), 480.0),
    ]
    for a, b, f0 in phrases:
        mask = (t >= a) & (t <= b)
        seg_t = t[mask]
        vocal = (
            0.42 * np.sin(2.0 * np.pi * f0 * seg_t)
            + 0.22 * np.sin(2.0 * np.pi * (2.0 * f0) * seg_t)
            + 0.12 * np.sin(2.0 * np.pi * (3.0 * f0) * seg_t)
        )
        sig[mask] += vocal
    pcm16 = np.clip(sig * 28000.0, -32767, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return out_wav


def test_hero_uniform_split_regression_blocked_and_sidecar_timestamps_used() -> None:
    cache_p = REPO_ROOT / "data" / "hero_vocal_timecodes_cache.json"
    assert cache_p.is_file(), f"Missing sidecar cache: {cache_p}"

    # blooming_camellia chorus1 starts at 42.37s with Demucs vocal cues:
    #   [0.35..7.13], [8.35..14.13], [16.43..21.70], [22.20..30.13]
    # In a 20.0s Short, ONLY cues 0..2 are actually sung; cue 3 (22.20s) MUST NOT be crammed early!
    cues, meta = hvs.align_hero_lyric_cues(
        lyric_lines=[
            "활짝 피어나세요 다시 피는 동백꽃",
            "당신의 인생 이 막 지금이 청춘입니다",
            "고운 스카프 두르고 봄바람 마주하며",
            "가벼운 발걸음으로 꽃길을 걸어가네",
        ],
        total_dur=20.0,
        hero_start_sec=42.37,
        song_id="blooming_camellia",
        cache_path=cache_p,
        allow_whisper=False,
    )
    assert meta["uniform_split_used"] is False
    assert meta["sync_source"] == "sidecar_cache:blooming_camellia:chorus1"
    assert len(cues) == 3, f"Cue 3 (22.20s) must be dropped from 20s window, got {cues}"
    assert abs(cues[0][0] - 0.35) <= 0.05
    assert abs(cues[1][0] - 8.35) <= 0.05, f"Cue 1 drifted early (uniform split regression?): {cues}"
    assert abs(cues[2][0] - 16.43) <= 0.05, f"Cue 2 drifted early (uniform split regression?): {cues}"
    assert "당신의 인생이 막" in cues[1][2]
    assert "당신의 인생 이 막" not in cues[1][2]

    # Calling align_hero_lyric_cues with neither timed cues nor sidecar nor audio MUST fail closed (no uniform split!)
    with pytest.raises(ValueError, match="fixed uniform split is permanently disabled"):
        hvs.align_hero_lyric_cues(
            ["가사 1", "가사 2"],
            total_dur=20.0,
            audio_path=None,
            song_id="nonexistent_song_id",
            cache_path=cache_p,
            allow_whisper=False,
        )


def test_delayed_vocal_onset_5s_intro_aligns_subtitle_start_to_real_onset(tmp_path: Path) -> None:
    wav_p = _write_delayed_vocal_intro_wav(tmp_path / "delayed_5s_intro.wav", intro_sec=5.2, total_sec=18.0)

    # 1. Runtime acoustic vocal onset fallback (simulating lightweight GHA runner on uncached song)
    cues, meta = hvs.align_hero_lyric_cues(
        lyric_lines=[
            "활짝 피어나세요 다시 피는 동백꽃",
            "당신의 인생 이 막 지금이 청춘입니다",
            "고운 스카프 두르고 봄바람 마주하며",
        ],
        total_dur=18.0,
        audio_path=wav_p,
        hero_start_sec=0.0,
        song_id="uncached_new_song",
        allow_whisper=False,
    )
    assert meta["uniform_split_used"] is False
    assert meta["sync_source"] == "acoustic_vocal_onset_fallback"
    assert len(cues) == 3
    # First subtitle MUST wait until ~5.2s real vocal onset (NEVER t=0.0s!)
    assert 4.80 <= cues[0][0] <= 5.55, f"First subtitle jumped ahead of 5.2s vocal onset: {cues[0]}"
    assert 9.20 <= cues[1][0] <= 10.10, f"Phrase 2 misaligned vs 9.6s onset: {cues[1]}"
    assert 13.60 <= cues[2][0] <= 14.50, f"Phrase 3 misaligned vs 14.0s onset: {cues[2]}"
    assert "당신의 인생이 막" in cues[1][2]

    # 2. Explicit cues starting at 0.35s against a 5.2s-intro audio -> acoustic guard auto-shifts onto onset!
    shifted_cues, s_meta = hvs.align_hero_lyric_cues(
        lyric_lines=["가사 1", "가사 2"],
        total_dur=18.0,
        audio_path=wav_p,
        hero_start_sec=0.0,
        explicit_timed_cues=[(0.35, 3.8, "첫 소절 가사"), (4.5, 8.0, "둘째 소절 가사")],
        allow_whisper=False,
    )
    assert s_meta["uniform_split_used"] is False
    assert s_meta["onset_shifted_sec"] >= 4.0
    assert 4.80 <= shifted_cues[0][0] <= 5.55


def test_korean_particle_spacing_lint_auto_fix_and_fail_closed_gate() -> None:
    cases = [
        ("당신의 인생 이 막 지금이 청춘입니다", "당신의 인생이 막 지금이 청춘입니다"),
        ("어머니 가 웃으시네", "어머니가 웃으시네"),
        ("세월 은 흘러가도", "세월은 흘러가도"),
        ("그대 는 내 사랑", "그대는 내 사랑"),
        ("눈물 을 감추시며", "눈물을 감추시며"),
        ("노래 를 불러드립니다", "노래를 불러드립니다"),
        ("고향 에 돌아가네", "고향에 돌아가네"),
        ("바람 도 쉬어가는 곳", "바람도 쉬어가는 곳"),
        ("꽃길 로 걸어가네", "꽃길로 걸어가네"),
        ("어머니 와 함께 걷는 길", "어머니와 함께 걷는 길"),
        ("추억 과 세월의 노래", "추억과 세월의 노래"),
        ("백운호의 사랑방 에서 만나요", "백운호의 사랑방에서 만나요"),
    ]
    for bad, expected in cases:
        with pytest.raises(ValueError, match="KOREAN_PARTICLE_LINT_FAIL"):
            hvs.assert_korean_particle_spacing_clean(bad)
        fixed, fixes = hvs.lint_and_fix_korean_particle_spacing(bad)
        assert fixed == expected, f"Expected {expected!r}, got {fixed!r}"
        assert len(fixes) >= 1
        hvs.assert_korean_particle_spacing_clean(fixed)

    # Zero false positives on legitimate Korean determiners & verbs!
    legit = [
        "오늘 이 시간들이 찬란한 노을이라",
        "지금 이 순간을 함께 걸어가요",
        "다시 이 길 위에서 만나요",
        "집에 가 보자 어머님",
    ]
    for ok_txt in legit:
        hvs.assert_korean_particle_spacing_clean(ok_txt)
        fixed, fixes = hvs.lint_and_fix_korean_particle_spacing(ok_txt)
        assert fixed == ok_txt and fixes == []

    # Audit ALL 6 songs in both catalog and sidecar cache -> 0 particle errors!
    cat = json.loads((REPO_ROOT / "data" / "baek_woonho_6songs_mv_catalog.json").read_text(encoding="utf-8"))
    for s in cat["songs"]:
        for sl in s["slices"]:
            for c in sl["cues"]:
                hvs.assert_korean_particle_spacing_clean(c[2], context=f"{s['song_id']}:{sl['slice_id']}:l1")
                hvs.assert_korean_particle_spacing_clean(c[3], context=f"{s['song_id']}:{sl['slice_id']}:l2")
    cache = json.loads((REPO_ROOT / "data" / "hero_vocal_timecodes_cache.json").read_text(encoding="utf-8"))
    assert len(cache["songs"]) == 6
    assert cache["uniform_split_allowed"] is False


def test_zero_legacy_hero_copy_regression_across_pipelines() -> None:
    # 1. Brand series signature must use '백운호의 사랑방' (0 legacy '김쌤 & 가수 백운호의 오늘의 사랑방')
    sig_header = bsig.format_series_header("HERO", episode=7, channel="yt")
    assert "백운호의 사랑방" in sig_header
    hvs.assert_hero_no_legacy_copy(sig_header, context="brand_series_signature")

    # 2. build_hero_3step_flywheel_copy across ALL 6 songs -> canonical time + lounge, 0 legacy, 0 particle typos
    cat = json.loads((REPO_ROOT / "data" / "baek_woonho_6songs_mv_catalog.json").read_text(encoding="utf-8"))
    for song in cat["songs"]:
        sl = song["slices"][0]
        cp = cpr.build_hero_3step_flywheel_copy(
            song=song,
            sl=sl,
            opener_chosen=cpr.HERO_EMOTIONAL_ONE_LINE_OPENERS[0],
            either_or_q=phg.pick_rotating_comment_question("HERO", 0),
            utm_yt="https://paradise-hero.com/go/yt-a",
            utm_ig="https://paradise-hero.com/go/ig",
            disclosure_footer="\n※ 마음을 노래하는 AI 가상 트로트 가수 백운호 (白雲湖)\n",
        )
        for field in ("slide_body", "pinned_comment", "desc"):
            txt = cp[field]
            assert "금요일 저녁 6시(18:00)" in txt
            assert "백운호의 사랑방" in txt
            hvs.assert_hero_no_legacy_copy(txt, context=f"{song['song_id']}:{field}")
            hvs.assert_korean_particle_spacing_clean(txt, context=f"{song['song_id']}:{field}")
            ok_hg, errs_hg = phg.check_promo_hard_gate("HERO", txt, surface=("youtube_comment" if field == "pinned_comment" else "youtube_desc"))
            assert ok_hg, f"Hard gate failed on {song['song_id']}:{field}: {errs_hg}"

    # 3. promo_hard_gate MUST reject legacy HERO phrases fail-closed
    for bad_phrase in ("매주 금요일 저녁 6시 15분 정규 라디오", "금요일 18:15 방송", "김쌤의 사랑방", "김쌤 & 가수 백운호의 오늘의 사랑방"):
        ok_bad, errs_bad = phg.check_promo_hard_gate("HERO", bad_phrase, surface="youtube_desc")
        assert ok_bad is False and any("hero_legacy_copy_forbidden" in e for e in errs_bad), f"Failed to block {bad_phrase!r}"

    # 4. Source sweep across active non-test files in cloud_automation + data configs
    forbidden_active = ("6시 15분", "18시 15분", "김쌤의 사랑방", "김쌤 & 가수 백운호의 오늘의 사랑방", "김쌤 & 가수 백운호", "오늘의 사랑방")
    guard_exempt = {"hero_vocal_sync.py", "promo_hard_gate.py", "daily_manifest_manager.py", "ig_deliverables_publisher.py"}
    for py_f in sorted(CLOUD_DIR.glob("*.py")):
        if py_f.name.startswith("test_") or py_f.name in guard_exempt:
            continue
        txt = py_f.read_text(encoding="utf-8", errors="ignore")
        for tok in forbidden_active:
            assert tok not in txt, f"Legacy HERO token {tok!r} leaked in active file {py_f.name}"
        assert not re.search(r"(?:금요일|화·금|금)\s*18:15", txt), f"Legacy HERO '18:15' leaked in {py_f.name}"

    for data_f in (REPO_ROOT / "data" / "brand_series_signatures.json", REPO_ROOT / "data" / "message_matrix_5div.json"):
        dtxt = data_f.read_text(encoding="utf-8")
        for tok in forbidden_active:
            assert tok not in dtxt, f"Legacy HERO token {tok!r} leaked in {data_f.name}"

    # 5. D73 CTA clean alignment (KFK zero '진단'/'처방', HERO '백운호의 사랑방')
    assert "진단" not in zv.D73_CTA_2STEP_BY_DIV["KFK"][0] and "처방" not in zv.D73_CTA_2STEP_BY_DIV["KFK"][0]
    assert "백운호의 사랑방" in zv.D73_CTA_2STEP_BY_DIV["HERO"][0]


def test_compose_directive73_hero_end_to_end_real_vocal_onset_and_particle_lint(tmp_path: Path) -> None:
    wav_p = _write_delayed_vocal_intro_wav(tmp_path / "hero_5s_intro.wav", intro_sec=5.2, total_sec=20.0)
    out_mp4 = tmp_path / "hero_synced_test.mp4"
    res = zv.compose_directive73_notts_short(
        div="HERO",
        lang="ko",
        spoken_script="활짝 피어나세요 다시 피는 동백꽃 당신의 인생 이 막 지금이 청춘입니다",
        hook_copy="밤 10시 텅 빈 거실, 오늘 하루도 애쓰신 어머님께",
        out_mp4=out_mp4,
        punchline_cues=[
            "활짝 피어나세요 다시 피는 동백꽃",
            "당신의 인생 이 막 지금이 청춘입니다",
            "고운 스카프 두르고 봄바람 마주하며",
        ],
        real_ui_mp4=None,
        flow_clip_paths=[],
        hero_vocal_mp3=wav_p,
        hero_start_sec=0.0,
        hero_song_id="uncached_e2e_test_song",
        clips_root=tmp_path / "empty_clips",
        persist_lru=False,
    )
    assert res["ok"] is True
    assert out_mp4.is_file() and out_mp4.stat().st_size > 20_000
    assert res["vocal_sync_meta"]["uniform_split_used"] is False
    assert res["vocal_sync_meta"]["sync_source"] == "acoustic_vocal_onset_fallback"
    assert 4.80 <= res["timed_cues"][0][0] <= 5.55, f"E2E HERO subtitle did not wait for 5.2s vocal onset: {res['timed_cues']}"
    assert "당신의 인생이 막" in res["srt_text"]
    assert "당신의 인생 이 막" not in res["srt_text"]
    hvs.assert_korean_particle_spacing_clean(res["srt_text"], context="e2e_hero_srt")
