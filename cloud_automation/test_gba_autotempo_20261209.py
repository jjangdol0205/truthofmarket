#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Regression Tests for 2026-12-09 Chairman Urgent Directive:
  1. Audio Auto-Tempo Guard (`58.5s < voice_dur <= 66.0s` -> FFmpeg `atempo`, target <=57.5s, cap <=1.14x, ZERO sentence chop)
  2. Strict Fail-Closed above 66.0s (`voice_dur > 66.0s` -> ValueError)
  3. Zero-op passthrough when `voice_dur <= 58.5s`
  4. Japanese (GBA) Shorts 32~45s default script budget & kanji/number bloat prevention
"""

from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import daily_promo_crawler as dpc  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402


def _make_sine_wav(path: Path, dur_sec: float, sr: int = 16000) -> Path:
    """Generates a deterministic stereo PCM WAV of exact duration `dur_sec`."""
    n_frames = int(round(dur_sec * sr))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        # Fast deterministic 220Hz tone chunk repeated to avoid slow per-sample Python loop
        one_sec = bytearray()
        for i in range(sr):
            val = int(4000 * math.sin(2.0 * math.pi * 220.0 * (i / sr)))
            one_sec.extend(struct.pack("<hh", val, val))
        full_secs = n_frames // sr
        rem_frames = n_frames % sr
        for _ in range(full_secs):
            wf.writeframes(one_sec)
        if rem_frames > 0:
            wf.writeframes(one_sec[: rem_frames * 4])
    return path


def test_auto_tempo_contracts_60_52s_to_under_57_5s_without_chopping(tmp_path: Path) -> None:
    src_wav = _make_sine_wav(tmp_path / "gba_60_52.wav", 60.52)
    cues = [
        (0.10, 15.00, "50代の新NISA、株安と円高が同時に来た年"),
        (15.20, 35.00, "生活費を株から売ると資産寿命が縮みます。"),
        (35.30, 59.87, "下のリンクから30秒で25年統計を確認できます。"),
    ]
    out_wav, new_cues, new_dur, meta = zv.apply_audio_auto_tempo_guard(
        voice_wav=src_wav,
        timed_cues=cues,
        actual_voice_dur=60.52,
        work_dir=tmp_path,
        div_u="GBA",
    )

    assert meta["applied"] is True
    assert out_wav.exists() and out_wav != src_wav
    assert new_dur <= 57.5, f"Expected <=57.5s after auto-tempo, got {new_dur:.3f}s"
    assert 1.0 < meta["factor"] <= zv.SHORTS_AUTO_TEMPO_MAX_FACTOR
    # Zero sentence truncation: exact same cue count & untouched final sentence text!
    assert len(new_cues) == len(cues)
    assert [c[2] for c in new_cues] == [c[2] for c in cues]
    assert new_cues[-1][2] == cues[-1][2]
    assert new_cues[-1][1] <= new_dur + 0.05
    # Verify actual probed audio file matches new_dur cleanly
    probed = zv._probe_dur(out_wav)
    assert 56.5 <= probed <= 57.5, f"Probed WAV duration out of expected band: {probed:.3f}s"


def test_auto_tempo_respects_1_14x_cap_near_66s_upper_bound(tmp_path: Path) -> None:
    src_wav = _make_sine_wav(tmp_path / "gba_65_80.wav", 65.80)
    cues = [(0.10, 30.0, "一文目。"), (30.2, 65.15, "最終文を切らずに収めます。")]
    out_wav, new_cues, new_dur, meta = zv.apply_audio_auto_tempo_guard(
        voice_wav=src_wav,
        timed_cues=cues,
        actual_voice_dur=65.80,
        work_dir=tmp_path,
        div_u="GBA",
    )
    assert meta["applied"] is True
    assert meta["factor"] <= 1.14
    assert new_dur <= zv.SHORTS_VOICE_SOFT_LIMIT_SEC
    assert len(new_cues) == 2 and new_cues[-1][2] == "最終文を切らずに収めます。"


def test_auto_tempo_fail_closed_above_66s(tmp_path: Path) -> None:
    src_wav = _make_sine_wav(tmp_path / "gba_66_50.wav", 2.0)  # Fast dummy file; actual_voice_dur drives Fail-Closed
    with pytest.raises(ValueError, match="DIRECTIVE #61 AUDIO LENGTH OVERFLOW"):
        zv.apply_audio_auto_tempo_guard(
            voice_wav=src_wav,
            timed_cues=[(0.1, 66.0, "長すぎる原稿。")],
            actual_voice_dur=66.50,
            work_dir=tmp_path,
            div_u="GBA",
        )


def test_auto_tempo_noop_under_58_5s(tmp_path: Path) -> None:
    src_wav = _make_sine_wav(tmp_path / "gba_38_0.wav", 2.0)
    cues = [(0.1, 37.5, "38秒の適正原稿。")]
    out_wav, new_cues, new_dur, meta = zv.apply_audio_auto_tempo_guard(
        voice_wav=src_wav,
        timed_cues=cues,
        actual_voice_dur=38.0,
        work_dir=tmp_path,
        div_u="GBA",
    )
    assert meta["applied"] is False
    assert meta["factor"] == 1.0
    assert out_wav == src_wav
    assert new_cues == cues
    assert new_dur == 38.0


def test_gba_shorts_target_budget_32_to_45s() -> None:
    # 1. Constants & crawler templates sit strictly inside 32~45s
    assert cpr.GBA_SHORTS_TARGET_DUR_MIN_SEC == 32
    assert cpr.GBA_SHORTS_TARGET_DUR_MAX_SEC == 45
    gba_tpls = dpc.STRUCTURAL_CHALLENGER_TEMPLATES["GBA"]
    assert 32 <= gba_tpls["number_loss_contrast"]["target_duration_sec"] <= 45
    assert 32 <= gba_tpls["warning_before_action"]["target_duration_sec"] <= 45

    # 2. Swarm 2-sentence 160-char GBA body MUST NOT get stacked to 330+ chars (60.52s regression!)
    swarm_body = (
        "夜に証券口座で新NISAの配当利回り5%だけを見て選ぶ50代・60代が多いですが、"
        "実は米国株の配当には10%の米国課税がかかり、さらに暴落で元本が30%超下落すると手取り差は一気に広がります。"
        "ご自身の1,800万円枠で成長柱と医療防衛柱に個人向け国債を添えた過去25年統計の回復月数と下落耐性は、30秒無料で確認できます。"
    )
    spoken = cpr.build_natural_spoken_hook(
        div="GBA",
        title="50代の新NISA、株安と円高が同時に来た年の取り崩し計算",
        slide_body=swarm_body,
        smh_fg_meta={"smh_fg_score": 7.6, "smh_fg_dd52w": "-36.8%"},
        either_or_q="安全資金は銀行預金と個人向け国債のどちらを軸にされていますか？",
    )
    assert len(spoken) <= cpr.GBA_SHORTS_MAX_JA_CHARS, f"GBA spoken script bloated: {len(spoken)} chars -> {spoken}"
    assert spoken.endswith(("。", "！", "？")), f"Final sentence truncated: {spoken[-20:]}"

    # 3. Hard Gate flags >260 JA char bloat before TTS
    bloated = swarm_body + "さらに銀行預金2,000万円を10年放置するとインフレで実質約400万円分が目減りするデータも確認しておくべきです。" * 2
    ok_b, errs_b = phg.check_script_audio_integrity_gate(
        div="GBA",
        title="新NISAの配当利回り5%と暴落時の手取り差",
        spoken_script=bloated,
    )
    assert ok_b is False and any("gba_script_too_long_ja_chars" in e for e in errs_b)


def test_gba_ig_caption_rewrites_youtube_below_link() -> None:
    import caption_check as cc

    cap = cc.build_canonical_5line_ig_caption(
        div="GBA",
        hook_l1="退職金の銀行窓口セット商品に署名する前に確認すべき差",
        body_l2="最初の高金利の裏で手数料が老後資金を削ります。下のリンクから30秒で新NISAの25年統計を確認できます。",
        save_l3="見直し用に保存して比較してください。",
    )
    assert "下のリンク" not in cap
    r5 = cc.check_ig_caption_5rules("GBA", cap)
    assert r5["ok"] is True, r5["errors"]
    ok_hg, errs_hg = phg.check_promo_hard_gate("GBA", cap, surface="ig_caption")
    assert ok_hg is True, errs_hg
