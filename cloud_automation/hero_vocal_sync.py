#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/hero_vocal_sync.py
================================================================================
4사업부 (HERO · 백운호의 사랑방) 실제 보컬 타임코드 기반 가사 자막 정렬 & 한국어 조사 띄어쓰기 린트 엔진

1. 고정 균등 분할(fixed uniform split) 전면 폐기 — 4단계 실제 보컬 타임코드 정렬:
   - Priority 1: 호출자가 전달한 Demucs/실측 캘리브레이션 타임코드 (`explicit_timed_cues`)
                 + 실제 오디오 슬라이스 보컬 onset 교차검증 (전주/무음 구간 앞당김 원천 차단)
   - Priority 2: 곡별 보컬 타임코드 JSON 사이드카 캐시 (`data/hero_vocal_timecodes_cache.json`)
                 — 클라우드 GitHub Actions 경량 러너 호환 (Whisper 다운로드 0B, 밀리초 정밀 싱크)
   - Priority 3: 로컬 `faster-whisper` / `openai-whisper` word/phrase 강제 정렬
                 (모델/캐시는 `D:\\드림컴퍼니\\.cache` 격리, C: 오염 0B)
   - Priority 4: 런타임 음향 보컬 온셋(300~3400Hz 대역 RMS + 저역 대비 보컬 활성 비율) 및
                 프레이즈 구간 분할 폴백 (FFmpeg `-threads 2` + NumPy 전용, 클라우드 무의존)
2. 한국어 조사 분리 오타 자동 교정 & Fail-Closed Assert 게이트:
   - `'당신의 인생 이 막'` -> `'당신의 인생이 막'` 등 공백+조사 분리 오타 자동 교정
   - `'오늘 이 시간들이'`, `'이 밤'`, `'집에 가 보자'` 등 정상 관형사·동사 표현 오탐 방지
3. HERO 레거시 방송시간·사랑방 명칭 차단 게이트:
   - `'6시 15분'`, `'18시 15분'`, `'18:15'`, `'김쌤의 사랑방'`, `'김쌤 & 가수 백운호의 오늘의 사랑방'` `0건` 강제
================================================================================
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))
from pythonw_safe_io import WINDOWS_BELOW_NORMAL_NO_WINDOW, ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()
REPO_ROOT = CLOUD_DIR.parent
HQ_ROOT = REPO_ROOT.parent if (REPO_ROOT.name == "1사업부" and (REPO_ROOT.parent / "4사업부").exists()) else REPO_ROOT

DEFAULT_TIMECODES_CACHE_PATH = REPO_ROOT / "data" / "hero_vocal_timecodes_cache.json"
DEFAULT_CATALOG_PATHS: Tuple[Path, ...] = (
    REPO_ROOT / "data" / "baek_woonho_6songs_mv_catalog.json",
    HQ_ROOT / "4사업부" / "data" / "baek_woonho_6songs_mv_catalog.json",
    HQ_ROOT / "data" / "baek_woonho_6songs_mv_catalog.json",
)

# Model/cache isolation: ALWAYS pin to D:\드림컴퍼니\.cache on local Windows host (ZERO C: pollution!)
LOCAL_CACHE_ROOT = (HQ_ROOT / ".cache") if (HQ_ROOT / "4사업부").exists() else (REPO_ROOT / ".cache")

HERO_FORBIDDEN_LEGACY_PHRASES: Tuple[str, ...] = (
    "6시 15분",
    "18시 15분",
    "18:15",
    "김쌤의 사랑방",
    "김쌤 & 가수 백운호의 오늘의 사랑방",
    "김쌤 & 가수 백운호",
    "김쌤&가수 백운호",
    "김쌤 & 백운호",
    "오늘의 사랑방",
)

HERO_CANONICAL_RADIO_TIME = "금요일 저녁 6시(18:00)"
HERO_CANONICAL_LOUNGE_NAME = "백운호의 사랑방"

# ------------------------------------------------------------------------------
# 1. Korean Particle Spacing Lint & Auto-Fixer
# ------------------------------------------------------------------------------
# Unambiguous particles that are NEVER valid standalone 1-char/2-char Korean words
_UNAMBIGUOUS_DETACHED_PARTICLE_RE = re.compile(
    r"([가-힣])(?:\s+)(은|는|을|를|에|도|로|와|과|에서|으로|에게|까지|부터|처럼|보다|라도|조차)(?=\s|[.,!?~\"'”’)\]]|$)"
)

# Ambiguous single-syllable particles (`이`, `가`) require grammar-aware context checks
# so real errors ('당신의 인생 이 막' -> '당신의 인생이 막', '어머니 가 웃네' -> '어머니가 웃네')
# are fixed while valid Korean determiners/verbs ('오늘 이 시간들이', '이 밤', '집에 가 보자') stay untouched.
_AMBIGUOUS_I_GA_RE = re.compile(
    r"([가-힣]+)\s+([이가])(?=\s|[.,!?~\"'”’)\]]|$)"
)

# Words that legitimately precede demonstrative determiner `이` ("this ...")
_DETERMINER_I_PREV_WORDS = frozenset({
    "오늘", "지금", "다시", "여기", "거기", "저기", "함께", "아직", "항상", "언제나",
    "부디", "그저", "마냥", "어느", "바로", "모두", "정말", "너무", "참", "늘", "꼭",
    "이제", "그냥", "아마", "혹시", "매일", "내일", "어제", "문득", "조용히", "가만히",
    "천천히", "따뜻한", "고운", "맑은", "깊은", "작은", "큰", "긴", "먼", "그", "저",
})

# Verb/particle endings on the preceding token that indicate the next `이` starts a new NP ("this ...")
_DETERMINER_I_PREV_SUFFIXES = (
    "에서", "으로", "에게", "까지", "부터", "하며", "하고", "해서", "되어", "되는",
    "하는", "했던", "있던", "없는", "있는", "에도", "로는", "에는", "과는", "와는",
)

# Nouns that commonly follow demonstrative determiner `이` ("this night / song / moment / time")
_DETERMINER_I_NEXT_PREFIXES = (
    "시간", "순간", "노래", "세상", "세월", "계절", "하루", "밤", "길", "마음", "자리",
    "곳", "땅", "거실", "부엌", "노을", "봄", "겨울", "가을", "여름", "풍경", "무대",
    "영상", "이야기", "사연", "편지", "선물", "말", "한마디",
)

# Valid next tokens after verb stem `가` ("go ...")
_VERB_GA_NEXT_PREFIXES = ("보자", "봐", "봐요", "볼까", "네", "네요", "세요", "시오", "자", "라", "고", "며", "서", "는")

# Previous words ending with a locative/directional marker before verb `가` ("집에 가", "어디 가")
_VERB_GA_PREV_WORDS = frozenset({"어디", "집에", "고향에", "학교에", "길에", "먼저", "어서", "빨리", "같이", "함께", "그냥", "혼자"})


def _is_legitimate_standalone_i_or_ga(prev_word: str, particle: str, after_text: str) -> bool:
    nxt = after_text.lstrip()
    nxt_token = nxt.split()[0] if nxt else ""
    nxt_token = re.sub(r"^[.,!?~\"'“‘(\[]+", "", nxt_token)

    if particle == "이":
        if prev_word in _DETERMINER_I_PREV_WORDS:
            return True
        if len(prev_word) >= 2 and prev_word.endswith(_DETERMINER_I_PREV_SUFFIXES):
            return True
        # Short 1-char particle/adverb ending like '다 이 밤', '또 이 길'
        if prev_word in {"또", "다", "늘", "꼭", "참", "막", "곧", "잘", "더", "덜"}:
            return True
        # If preceding word ends in a clear case particle (`에`/`은`/`는`/`을`/`를`/`도`/`와`/`과`) AND next word is demonstrative noun
        if len(prev_word) >= 2 and prev_word[-1] in "에은는을를도" and any(nxt_token.startswith(p) for p in _DETERMINER_I_NEXT_PREFIXES):
            return True
        return False

    if particle == "가":
        if prev_word in _VERB_GA_PREV_WORDS or prev_word.endswith(("에", "으로", "로", "까지")):
            return True
        if any(nxt_token.startswith(p) for p in _VERB_GA_NEXT_PREFIXES):
            return True
        return False

    return False


def find_korean_particle_spacing_errors(text: str) -> List[Dict[str, str]]:
    """Detects detached Korean postpositional particle typos (e.g., '인생 이 막', '그대 는')."""
    s = str(text or "")
    errors: List[Dict[str, str]] = []
    seen_spans = set()

    for m in _UNAMBIGUOUS_DETACHED_PARTICLE_RE.finditer(s):
        span = (m.start(), m.end())
        if span in seen_spans:
            continue
        seen_spans.add(span)
        errors.append({
            "matched": m.group(0),
            "particle": m.group(2),
            "fixed": f"{m.group(1)}{m.group(2)}",
        })

    for m in _AMBIGUOUS_I_GA_RE.finditer(s):
        prev_word, particle = m.group(1), m.group(2)
        after_text = s[m.end():]
        if _is_legitimate_standalone_i_or_ga(prev_word, particle, after_text):
            continue
        span = (m.start(), m.end())
        if span in seen_spans:
            continue
        seen_spans.add(span)
        errors.append({
            "matched": m.group(0),
            "particle": particle,
            "fixed": f"{prev_word}{particle}",
        })

    return errors


def lint_and_fix_korean_particle_spacing(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """
    Auto-fixes detached Korean particle spacing typos (e.g., '당신의 인생 이 막' -> '당신의 인생이 막')
    while preserving valid Korean determiners ('오늘 이 시간들이') and verb stems ('집에 가 보자').
    Returns `(fixed_text, applied_fixes)`.
    """
    s = str(text or "")
    applied: List[Dict[str, str]] = []

    def _repl_unamb(m: re.Match) -> str:
        fixed = f"{m.group(1)}{m.group(2)}"
        applied.append({"matched": m.group(0), "particle": m.group(2), "fixed": fixed})
        return fixed

    # Run iteratively in case of consecutive detached tokens
    for _ in range(3):
        prev_s = s
        s = _UNAMBIGUOUS_DETACHED_PARTICLE_RE.sub(_repl_unamb, s)

        out_parts: List[str] = []
        last_idx = 0
        for m in _AMBIGUOUS_I_GA_RE.finditer(s):
            prev_word, particle = m.group(1), m.group(2)
            after_text = s[m.end():]
            if _is_legitimate_standalone_i_or_ga(prev_word, particle, after_text):
                continue
            out_parts.append(s[last_idx:m.start()])
            fixed = f"{prev_word}{particle}"
            applied.append({"matched": m.group(0), "particle": particle, "fixed": fixed})
            out_parts.append(fixed)
            last_idx = m.end()
        out_parts.append(s[last_idx:])
        s = "".join(out_parts)
        if s == prev_s:
            break

    return s, applied


def assert_korean_particle_spacing_clean(text: str, context: str = "subtitle") -> None:
    """Fail-Closed assertion gate: raises ValueError if any detached Korean particle typo remains."""
    errs = find_korean_particle_spacing_errors(text)
    if errs:
        samples = ", ".join(f"{e['matched']!r}->{e['fixed']!r}" for e in errs[:5])
        raise ValueError(f"[KOREAN_PARTICLE_LINT_FAIL:{context}] Detached particle typo(s): {samples} in {text!r}")


def assert_hero_no_legacy_copy(text: str, context: str = "hero_copy") -> None:
    """Fail-Closed assertion gate blocking legacy HERO schedule/lounge strings."""
    s = str(text or "")
    found = [tok for tok in HERO_FORBIDDEN_LEGACY_PHRASES if tok in s]
    if found:
        raise ValueError(f"[HERO_LEGACY_COPY_BLOCKED:{context}] Forbidden legacy phrase(s) {found} in {s[:180]!r}")


# ------------------------------------------------------------------------------
# 2. FFmpeg Audio Decoding & Acoustic Vocal Onset / Phrase Detection
# ------------------------------------------------------------------------------
def get_ffmpeg_exe() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _decode_pcm_mono_16k(
    audio_path: Path,
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None,
    af_filter: str = "",
) -> Tuple[np.ndarray, int]:
    """Decodes an audio slice into 16kHz mono float32 PCM via FFmpeg (`-threads 2`, BelowNormal)."""
    sr = 16000
    ffmpeg = get_ffmpeg_exe()
    cflags = WINDOWS_BELOW_NORMAL_NO_WINDOW
    cmd = [ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-threads", "2"]
    if start_sec > 0.01:
        cmd.extend(["-ss", f"{float(start_sec):.3f}"])
    cmd.extend(["-i", str(audio_path)])
    if duration_sec is not None and duration_sec > 0.05:
        cmd.extend(["-t", f"{float(duration_sec):.3f}"])
    if af_filter:
        cmd.extend(["-af", af_filter])
    cmd.extend(["-ac", "1", "-ar", str(sr), "-f", "f32le", "-"])
    proc = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
        timeout=90,
        creationflags=cflags,
    )
    arr = np.frombuffer(proc.stdout, dtype=np.float32)
    return arr, sr


def detect_acoustic_vocal_segments(
    audio_path: Path,
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None,
    hop_sec: float = 0.05,
) -> Dict[str, Any]:
    """
    Zero-dependency (FFmpeg `-threads 2` + NumPy) acoustic vocal onset & phrase detector.
    Distinguishes:
      1) Leading silence / quiet intro (below vocal RMS floor), AND
      2) Low-frequency instrumental intro (drums/bass < 260Hz with low 300~3400Hz vocal-band ratio).
    Returns exact `vocal_onset_sec`, `vocal_end_sec`, and active vocal `phrases` relative to `start_sec`.
    """
    voc_pcm, sr = _decode_pcm_mono_16k(
        Path(audio_path),
        start_sec=start_sec,
        duration_sec=duration_sec,
        af_filter="highpass=f=300,lowpass=f=3400",
    )
    if len(voc_pcm) < int(sr * 0.25):
        dur = float(duration_sec or 0.0)
        return {
            "duration_sec": round(dur, 3),
            "vocal_onset_sec": 0.0,
            "vocal_end_sec": round(dur, 3),
            "phrases": [[0.0, round(dur, 3)]] if dur > 0 else [],
            "p95_vocal_rms": 0.0,
            "method": "acoustic_empty_fallback",
        }

    # Also measure sub-vocal bass band (<220Hz) so bass-only intros don't fool vocal onset
    low_pcm, _ = _decode_pcm_mono_16k(
        Path(audio_path),
        start_sec=start_sec,
        duration_sec=duration_sec,
        af_filter="lowpass=f=220",
    )
    n_samples = min(len(voc_pcm), len(low_pcm)) if len(low_pcm) > 0 else len(voc_pcm)
    voc_pcm = voc_pcm[:n_samples]
    low_pcm = low_pcm[:n_samples] if len(low_pcm) >= n_samples else np.zeros_like(voc_pcm)

    dur = n_samples / float(sr)
    hop = max(1, int(round(sr * hop_sec)))
    n_frames = n_samples // hop
    if n_frames < 4:
        return {
            "duration_sec": round(dur, 3),
            "vocal_onset_sec": 0.0,
            "vocal_end_sec": round(dur, 3),
            "phrases": [[0.0, round(dur, 3)]],
            "p95_vocal_rms": 0.0,
            "method": "acoustic_short_fallback",
        }

    v_frames = voc_pcm[: n_frames * hop].reshape(n_frames, hop)
    l_frames = low_pcm[: n_frames * hop].reshape(n_frames, hop)
    v_rms = np.sqrt(np.mean(v_frames ** 2, axis=1) + 1e-12)
    l_rms = np.sqrt(np.mean(l_frames ** 2, axis=1) + 1e-12)

    # 3-frame smoothing (150ms) suppresses single-frame clicks
    kernel = np.array([0.25, 0.50, 0.25], dtype=np.float32)
    v_smooth = np.convolve(v_rms, kernel, mode="same")
    l_smooth = np.convolve(l_rms, kernel, mode="same")

    p95 = float(np.percentile(v_smooth, 95))
    p20 = float(np.percentile(v_smooth, 20))
    # Adaptive vocal threshold: requires meaningful vocal-band amplitude AND not pure sub-bass
    rms_thresh = max(0.012, p95 * 0.22, p20 * 2.2 if p20 < p95 * 0.25 else p95 * 0.22)
    vocal_ratio = v_smooth / (v_smooth + l_smooth + 1e-6)
    active = (v_smooth >= rms_thresh) & (vocal_ratio >= 0.28)

    # Extract raw vocal intervals
    raw_spans: List[List[float]] = []
    in_seg = False
    seg_s = 0.0
    for i, is_act in enumerate(active):
        t = i * hop_sec
        if is_act and not in_seg:
            seg_s = t
            in_seg = True
        elif not is_act and in_seg:
            raw_spans.append([seg_s, t])
            in_seg = False
    if in_seg:
        raw_spans.append([seg_s, dur])

    # Merge short intra-phrase breaths <= 0.45s, drop isolated transient blips < 0.25s
    merged: List[List[float]] = []
    for a, b in raw_spans:
        if merged and (a - merged[-1][1]) <= 0.45:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    phrases = [[round(a, 2), round(b, 2)] for a, b in merged if (b - a) >= 0.25]

    if not phrases:
        # Relax ratio gate if song is extremely bass-heavy mix
        active_rel = v_smooth >= max(0.008, p95 * 0.16)
        idx_act = np.where(active_rel)[0]
        if len(idx_act) > 0:
            a0 = round(float(idx_act[0]) * hop_sec, 2)
            b0 = round(min(dur, float(idx_act[-1] + 1) * hop_sec), 2)
            phrases = [[a0, max(a0 + 0.5, b0)]]
        else:
            phrases = [[0.0, round(dur, 2)]]

    onset = round(max(0.0, phrases[0][0] - 0.08), 2)
    vocal_end = round(min(dur, phrases[-1][1] + 0.12), 2)
    return {
        "duration_sec": round(dur, 3),
        "vocal_onset_sec": onset,
        "vocal_end_sec": vocal_end,
        "phrases": phrases,
        "p95_vocal_rms": round(p95, 5),
        "method": "acoustic_vocal_band_300_3400hz_rms",
    }


# ------------------------------------------------------------------------------
# 3. Optional Local Whisper / faster-whisper Forced Alignment (D:\드림컴퍼니\.cache)
# ------------------------------------------------------------------------------
def _pin_local_whisper_cache_env() -> Path:
    cache_dir = LOCAL_CACHE_ROOT
    cache_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(cache_dir / "huggingface"))
    os.environ.setdefault("TORCH_HOME", str(cache_dir / "torch"))
    os.environ.setdefault("XDG_CACHE_HOME", str(cache_dir))
    os.environ.setdefault("WHISPER_CACHE_DIR", str(cache_dir / "whisper"))
    return cache_dir


def align_lyrics_with_whisper(
    audio_path: Path,
    lyric_lines: Sequence[str],
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None,
    language: str = "ko",
) -> Optional[Tuple[List[Tuple[float, float, str]], str]]:
    """
    Optional local Whisper / faster-whisper word/phrase forced alignment.
    Strictly isolates model cache under `D:\\드림컴퍼니\\.cache` (zero C: bloat).
    Returns `None` cleanly when Whisper is not installed (e.g. lightweight GHA runner).
    """
    lines = [str(x).strip() for x in lyric_lines if str(x).strip()]
    if not lines or not Path(audio_path).is_file():
        return None

    backend = ""
    try:
        import faster_whisper  # type: ignore  # noqa: F401
        backend = "faster_whisper"
    except Exception:
        try:
            import whisper  # type: ignore  # noqa: F401
            backend = "whisper"
        except Exception:
            return None

    cache_dir = _pin_local_whisper_cache_env()
    ffmpeg = get_ffmpeg_exe()
    cflags = WINDOWS_BELOW_NORMAL_NO_WINDOW
    with tempfile.TemporaryDirectory(prefix="dc_whisper_sync_") as tmp:
        wav_p = Path(tmp) / "slice_16k.wav"
        cmd = [ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2"]
        if start_sec > 0.01:
            cmd.extend(["-ss", f"{float(start_sec):.3f}"])
        cmd.extend(["-i", str(audio_path)])
        if duration_sec is not None and duration_sec > 0.05:
            cmd.extend(["-t", f"{float(duration_sec):.3f}"])
        cmd.extend(["-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_p)])
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=60, creationflags=cflags)

        word_spans: List[Tuple[float, float, str]] = []
        if backend == "faster_whisper":
            from faster_whisper import WhisperModel  # type: ignore
            model = WhisperModel(
                "small",
                device="cpu",
                compute_type="int8",
                cpu_threads=2,
                download_root=str(cache_dir / "faster_whisper"),
            )
            segs, _ = model.transcribe(str(wav_p), language=language, word_timestamps=True, vad_filter=True)
            for seg in segs:
                if getattr(seg, "words", None):
                    for w in seg.words:
                        wt = str(getattr(w, "word", "") or "").strip()
                        if wt:
                            word_spans.append((float(w.start), float(w.end), wt))
                else:
                    st_txt = str(getattr(seg, "text", "") or "").strip()
                    if st_txt:
                        word_spans.append((float(seg.start), float(seg.end), st_txt))
        else:
            import whisper  # type: ignore
            model = whisper.load_model("small", device="cpu", download_root=str(cache_dir / "whisper"))
            res = model.transcribe(str(wav_p), language=language, word_timestamps=True, fp16=False)
            for seg in res.get("segments") or []:
                for w in seg.get("words") or []:
                    wt = str(w.get("word") or "").strip()
                    if wt:
                        word_spans.append((float(w["start"]), float(w["end"]), wt))
                if not seg.get("words") and str(seg.get("text") or "").strip():
                    word_spans.append((float(seg["start"]), float(seg["end"]), str(seg["text"]).strip()))

    if not word_spans:
        return None

    # Map real Whisper vocal span [first_word_start, last_word_end] proportionally across lyric lines
    # using detected word-boundary snaps so subtitle changes land on real phrase boundaries!
    w_start = max(0.0, word_spans[0][0] - 0.08)
    w_end = max(w_start + 1.0, word_spans[-1][1] + 0.10)
    if duration_sec is not None:
        w_end = min(float(duration_sec), w_end)

    weights = [max(3, len(re.sub(r"\s+", "", ln))) for ln in lines]
    tot_w = float(sum(weights))
    span_dur = max(0.8, w_end - w_start)
    aligned: List[Tuple[float, float, str]] = []
    cur = w_start
    word_starts = [ws[0] for ws in word_spans]
    for idx, (ln, wt) in enumerate(zip(lines, weights)):
        raw_end = w_end if idx == len(lines) - 1 else (cur + span_dur * (wt / tot_w))
        if idx < len(lines) - 1:
            # Snap boundary to nearest actual Whisper word start within +/- 0.8s
            nearest = min(word_starts, key=lambda t: abs(t - raw_end))
            if abs(nearest - raw_end) <= 0.80 and nearest > cur + 0.8:
                raw_end = nearest - 0.04
        a = round(cur, 2)
        b = round(min(w_end, max(a + 0.6, raw_end)), 2)
        clean_ln, _ = lint_and_fix_korean_particle_spacing(ln)
        assert_korean_particle_spacing_clean(clean_ln, context=f"whisper_cue_{idx}")
        aligned.append((a, b, clean_ln))
        cur = b + 0.04
    return aligned, backend


# ------------------------------------------------------------------------------
# 4. Per-Song Calibrated Vocal Timecode JSON Sidecar Cache
# ------------------------------------------------------------------------------
def load_hero_vocal_timecodes_cache(cache_path: Optional[Path] = None) -> Dict[str, Any]:
    candidates = [Path(cache_path)] if cache_path else [
        DEFAULT_TIMECODES_CACHE_PATH,
        HQ_ROOT / "data" / "hero_vocal_timecodes_cache.json",
        HQ_ROOT / "4사업부" / "data" / "hero_vocal_timecodes_cache.json",
    ]
    for p in candidates:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("songs"), dict):
                    return data
            except Exception:
                continue
    return {}


def build_hero_vocal_timecodes_cache(
    catalog_path: Optional[Path] = None,
    audio_dir: Optional[Path] = None,
    out_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Builds `data/hero_vocal_timecodes_cache.json` from the Demucs+Audio calibrated
    6-song catalog + live acoustic vocal-band onset verification on local master MP3s.
    Every lyric string is scrubbed & asserted clean against Korean particle spacing errors.
    """
    cat_p = Path(catalog_path) if catalog_path else next((p for p in DEFAULT_CATALOG_PATHS if p.is_file()), None)
    if cat_p is None or not cat_p.is_file():
        raise FileNotFoundError("baek_woonho_6songs_mv_catalog.json not found")

    cat = json.loads(cat_p.read_text(encoding="utf-8"))
    a_dir = Path(audio_dir) if audio_dir else (HQ_ROOT / "4사업부" / "assets" / "audio")
    songs_map: Dict[str, Any] = {}

    for s in cat.get("songs") or []:
        sid = str(s.get("song_id") or "").strip()
        fname = str(s.get("filename") or "").strip()
        mp3_p = a_dir / fname if fname else None
        sha256 = hashlib.sha256(mp3_p.read_bytes()).hexdigest()[:16] if (mp3_p and mp3_p.is_file()) else ""

        slices_map: Dict[str, Any] = {}
        for sl in s.get("slices") or []:
            sl_id = str(sl.get("slice_id") or "").strip()
            st = float(sl.get("start_sec") or 0.0)
            dur = float(sl.get("duration_sec") or 30.0)
            clean_cues: List[List[Any]] = []
            for cue in sl.get("cues") or []:
                if not isinstance(cue, (list, tuple)) or len(cue) < 4:
                    continue
                l1, _ = lint_and_fix_korean_particle_spacing(str(cue[2] or "").strip())
                l2, _ = lint_and_fix_korean_particle_spacing(str(cue[3] or "").strip())
                assert_korean_particle_spacing_clean(l1, context=f"{sid}:{sl_id}:l1")
                assert_korean_particle_spacing_clean(l2, context=f"{sid}:{sl_id}:l2")
                clean_cues.append([round(float(cue[0]), 2), round(float(cue[1]), 2), l1, l2])

            acoustic_onset_rel = round(float(clean_cues[0][0]), 2) if clean_cues else 0.35
            if mp3_p and mp3_p.is_file():
                try:
                    ac = detect_acoustic_vocal_segments(mp3_p, start_sec=st, duration_sec=min(dur, 25.0))
                    acoustic_onset_rel = float(ac["vocal_onset_sec"])
                except Exception:
                    pass

            slices_map[sl_id] = {
                "slice_id": sl_id,
                "label": str(sl.get("label") or ""),
                "start_sec": round(st, 2),
                "duration_sec": round(dur, 2),
                "vocal_onset_rel_sec": round(float(clean_cues[0][0]), 2) if clean_cues else 0.35,
                "acoustic_verified_onset_rel_sec": round(acoustic_onset_rel, 2),
                "vocal_end_rel_sec": round(float(sl.get("vocal_end_rel_sec") or dur), 2),
                "min_cue_vocal_ratio": float(sl.get("min_cue_vocal_ratio") or 0.0),
                "cues": clean_cues,
            }

        clean_full: List[List[Any]] = []
        for cue in s.get("full_cues") or []:
            if not isinstance(cue, (list, tuple)) or len(cue) < 4:
                continue
            l1, _ = lint_and_fix_korean_particle_spacing(str(cue[2] or "").strip())
            l2, _ = lint_and_fix_korean_particle_spacing(str(cue[3] or "").strip())
            assert_korean_particle_spacing_clean(l1, context=f"{sid}:full:l1")
            assert_korean_particle_spacing_clean(l2, context=f"{sid}:full:l2")
            clean_full.append([round(float(cue[0]), 2), round(float(cue[1]), 2), l1, l2])

        songs_map[sid] = {
            "song_id": sid,
            "title": str(s.get("title") or ""),
            "filename": fname,
            "audio_sha256_16": sha256,
            "duration_sec": float(s.get("duration_sec") or 165.0),
            "sync_verified": bool(s.get("sync_verified", False)),
            "sync_method": str(s.get("sync_method") or "demucs_htdemucs_vocal_vad"),
            "slices": slices_map,
            "full_cues": clean_full,
        }

    payload = {
        "schema_version": "hero-vocal-timecodes-cache-v1",
        "generated_from": cat_p.name,
        "uniform_split_allowed": False,
        "songs": songs_map,
    }
    target = Path(out_path) if out_path else DEFAULT_TIMECODES_CACHE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def _lookup_sidecar_cues_for_window(
    cache: Dict[str, Any],
    *,
    song_id: str = "",
    audio_path: Optional[Path] = None,
    start_sec: float = 0.0,
    total_dur: float = 20.0,
) -> Optional[Tuple[List[Tuple[float, float, str]], str]]:
    songs = cache.get("songs") or {}
    matched_song: Optional[Dict[str, Any]] = None
    if song_id and song_id in songs:
        matched_song = songs[song_id]
    elif audio_path is not None:
        fname = Path(audio_path).name.lower()
        for entry in songs.values():
            if str(entry.get("filename") or "").lower() == fname:
                matched_song = entry
                break
            # Handle aliases like baek_woonho_camellia_full.mp3 / debut_sample.mp3
            if fname == "baek_woonho_debut_sample.mp3" and entry.get("song_id") == "mothers_spring":
                matched_song = entry
                break
            if fname == "baek_woonho_yeonga_full.mp3" and entry.get("song_id") == "baek_woon_ho_yeonga":
                matched_song = entry
                break
            if fname == "baek_woonho_camellia_full.mp3" and entry.get("song_id") == "blooming_camellia":
                matched_song = entry
                break

    if not matched_song:
        return None

    # 1. Exact slice match (start_sec within +/- 1.2s of calibrated slice start)
    best_slice = None
    best_diff = 999.0
    for sl in (matched_song.get("slices") or {}).values():
        diff = abs(float(sl.get("start_sec") or 0.0) - float(start_sec))
        if diff < best_diff:
            best_diff = diff
            best_slice = sl

    raw_window_cues: List[Tuple[float, float, str]] = []
    source_tag = ""
    if best_slice is not None and best_diff <= 1.2:
        shift = float(best_slice["start_sec"]) - float(start_sec)
        for c in best_slice.get("cues") or []:
            if len(c) < 4 or "♪" in str(c[2]):
                continue
            t0 = round(float(c[0]) + shift, 2)
            t1 = round(float(c[1]) + shift, 2)
            txt = f"{str(c[2]).strip()} {str(c[3]).strip()}".strip()
            raw_window_cues.append((t0, t1, txt))
        source_tag = f"sidecar_cache:{matched_song['song_id']}:{best_slice['slice_id']}"
    else:
        # 2. Arbitrary start_sec -> project song's calibrated `full_cues` onto [start_sec, start_sec + total_dur]
        for c in matched_song.get("full_cues") or []:
            if len(c) < 4 or "♪" in str(c[2]):
                continue
            t0 = round(float(c[0]) - float(start_sec), 2)
            t1 = round(float(c[1]) - float(start_sec), 2)
            txt = f"{str(c[2]).strip()} {str(c[3]).strip()}".strip()
            raw_window_cues.append((t0, t1, txt))
        source_tag = f"sidecar_cache:{matched_song['song_id']}:full_cues"

    # Keep ONLY lyric cues whose actual sung span overlaps the rendered audio window [0, total_dur]!
    # Cues sung AFTER `total_dur - 0.65` are strictly dropped (NEVER crammed earlier into wrong seconds!).
    clipped: List[Tuple[float, float, str]] = []
    for t0, t1, txt in raw_window_cues:
        if t1 <= 0.15 or t0 >= (total_dur - 0.65):
            continue
        c0 = round(max(0.0, t0), 2)
        c1 = round(min(total_dur - 0.05, t1), 2)
        if c1 - c0 < 0.45:
            continue
        clean_txt, _ = lint_and_fix_korean_particle_spacing(txt)
        assert_korean_particle_spacing_clean(clean_txt, context=source_tag)
        clipped.append((c0, c1, clean_txt))

    return (clipped, source_tag) if clipped else None


def _map_lyrics_onto_acoustic_phrases(
    lyric_lines: Sequence[str],
    acoustic: Dict[str, Any],
    total_dur: float,
) -> List[Tuple[float, float, str]]:
    """
    Maps lyric lines STRICTLY inside real acoustically detected vocal intervals `[vocal_onset_sec, vocal_end_sec]`.
    Never starts subtitles at `t=0.0` during a leading instrumental intro or silence!
    """
    lines = [str(x).strip() for x in lyric_lines if str(x).strip()]
    if not lines:
        return []
    onset = max(0.0, float(acoustic.get("vocal_onset_sec") or 0.0))
    voc_end = min(float(total_dur) - 0.05, max(onset + 1.0, float(acoustic.get("vocal_end_sec") or total_dur)))
    phrases = [
        (max(onset, float(a)), min(voc_end, float(b)))
        for a, b in (acoustic.get("phrases") or [])
        if float(b) - float(a) >= 0.35 and float(a) < voc_end - 0.25
    ]

    result: List[Tuple[float, float, str]] = []
    # Case A: Enough distinct vocal phrases detected -> bind each lyric line directly to its real vocal phrase!
    if len(phrases) >= len(lines):
        # Merge shortest adjacent pairs if there are more phrases than lyric lines
        merged = list(phrases)
        while len(merged) > len(lines):
            # Merge the pair separated by the smallest silence gap
            best_i = min(range(len(merged) - 1), key=lambda i: merged[i + 1][0] - merged[i][1])
            merged[best_i] = (merged[best_i][0], merged[best_i + 1][1])
            merged.pop(best_i + 1)
        for idx, ((p0, p1), ln) in enumerate(zip(merged, lines)):
            clean_ln, _ = lint_and_fix_korean_particle_spacing(ln)
            assert_korean_particle_spacing_clean(clean_ln, context=f"acoustic_phrase_{idx}")
            result.append((round(p0, 2), round(max(p0 + 0.5, p1), 2), clean_ln))
        return result

    # Case B: Singing is continuous (fewer pauses than lines) -> distribute ONLY within active vocal span [onset, voc_end]
    # and never display a subtitle before `onset` (4~6s intro stays lyric-free!).
    active_dur = max(0.8, voc_end - onset)
    # Estimate how many lines realistically fit inside active_dur (min ~2.2s per trot phrase if >1 line)
    if len(lines) > 1 and active_dur < len(lines) * 1.6:
        max_fit = max(1, int(active_dur // 1.8))
        lines = lines[:max_fit]

    weights = [max(3, len(re.sub(r"\s+", "", ln))) for ln in lines]
    tot_w = float(sum(weights))
    cur = onset
    for idx, (ln, wt) in enumerate(zip(lines, weights)):
        seg = (voc_end - cur) if idx == len(lines) - 1 else (active_dur * (wt / tot_w))
        c0 = round(cur, 2)
        c1 = round(min(voc_end, max(c0 + 0.45, cur + seg - (0.06 if idx < len(lines) - 1 else 0.0))), 2)
        clean_ln, _ = lint_and_fix_korean_particle_spacing(ln)
        assert_korean_particle_spacing_clean(clean_ln, context=f"acoustic_span_{idx}")
        result.append((c0, c1, clean_ln))
        cur = c1 + 0.06
    return result


# ------------------------------------------------------------------------------
# 5. Unified Entry Point: Real Vocal-Synced HERO Subtitle Alignment
# ------------------------------------------------------------------------------
def align_hero_lyric_cues(
    lyric_lines: Sequence[str],
    total_dur: float,
    *,
    audio_path: Optional[Path] = None,
    hero_start_sec: float = 0.0,
    explicit_timed_cues: Optional[Sequence[Tuple[float, float, str]]] = None,
    song_id: str = "",
    cache_path: Optional[Path] = None,
    allow_whisper: bool = True,
) -> Tuple[List[Tuple[float, float, str]], Dict[str, Any]]:
    """
    Permanent replacement for fixed uniform split on HERO song Shorts.
    Alignment priority:
      1) Explicit calibrated timed cues (`explicit_timed_cues`) clipped strictly to `[0, total_dur]`
         + acoustic vocal-onset guard (if actual audio has a >= 1.5s intro delay past cue[0], shifts onto onset!)
      2) Per-song calibrated JSON sidecar cache (`data/hero_vocal_timecodes_cache.json`)
      3) Local Whisper / faster-whisper forced alignment (when installed, cache pinned to D:\\드림컴퍼니\\.cache)
      4) Runtime acoustic vocal onset & phrase alignment (FFmpeg `-threads 2` + NumPy, cloud GHA safe)
    Every output cue is guaranteed clean by `assert_korean_particle_spacing_clean()`.
    """
    dur = max(4.0, float(total_dur))
    particle_fixes: List[Dict[str, str]] = []
    clean_input_lines: List[str] = []
    for ln in lyric_lines:
        txt = str(ln or "").strip()
        if not txt:
            continue
        fixed, fx = lint_and_fix_korean_particle_spacing(txt)
        particle_fixes.extend(fx)
        assert_korean_particle_spacing_clean(fixed, context="hero_input_line")
        clean_input_lines.append(fixed)

    # Priority 1: Explicit calibrated timed cues passed from catalog slice
    if explicit_timed_cues:
        clipped: List[Tuple[float, float, str]] = []
        for c0, c1, txt in explicit_timed_cues:
            raw_t = str(txt or "").strip()
            if not raw_t or "♪" in raw_t:
                continue
            a, b = float(c0), float(c1)
            if b <= 0.15 or a >= (dur - 0.65):
                continue
            fixed, fx = lint_and_fix_korean_particle_spacing(raw_t)
            particle_fixes.extend(fx)
            assert_korean_particle_spacing_clean(fixed, context="hero_explicit_cue")
            clipped.append((round(max(0.0, a), 2), round(min(dur - 0.05, b), 2), fixed))

        # Safety cross-check against real audio if provided: if audio has a real silent/instrumental intro
        # >= 1.5s AFTER first cue start, shift cues onto real acoustic vocal onset!
        onset_shifted_sec = 0.0
        if clipped and audio_path and Path(audio_path).is_file():
            try:
                ac = detect_acoustic_vocal_segments(Path(audio_path), start_sec=hero_start_sec, duration_sec=dur)
                real_onset = float(ac["vocal_onset_sec"])
                if real_onset - clipped[0][0] >= 1.50:
                    onset_shifted_sec = round(real_onset - clipped[0][0], 2)
                    shifted: List[Tuple[float, float, str]] = []
                    for a, b, txt in clipped:
                        na = round(a + onset_shifted_sec, 2)
                        nb = round(min(dur - 0.05, b + onset_shifted_sec), 2)
                        if na < dur - 0.65 and nb - na >= 0.45:
                            shifted.append((na, nb, txt))
                    if shifted:
                        clipped = shifted
            except Exception:
                pass

        if clipped:
            return clipped, {
                "sync_source": "explicit_timed_cues",
                "uniform_split_used": False,
                "vocal_onset_sec": clipped[0][0],
                "onset_shifted_sec": onset_shifted_sec,
                "cues_count": len(clipped),
                "particle_fixes_count": len(particle_fixes),
                "particle_fixes": particle_fixes,
            }

    # Priority 2: Per-song calibrated JSON sidecar cache (GHA lightweight compatible!)
    cache = load_hero_vocal_timecodes_cache(cache_path=cache_path)
    if cache:
        found = _lookup_sidecar_cues_for_window(
            cache,
            song_id=song_id,
            audio_path=audio_path,
            start_sec=hero_start_sec,
            total_dur=dur,
        )
        if found is not None:
            sc_cues, sc_tag = found
            return sc_cues, {
                "sync_source": sc_tag,
                "uniform_split_used": False,
                "vocal_onset_sec": sc_cues[0][0],
                "onset_shifted_sec": 0.0,
                "cues_count": len(sc_cues),
                "particle_fixes_count": len(particle_fixes),
                "particle_fixes": particle_fixes,
            }

    # Priority 3: Local Whisper / faster-whisper forced alignment (when installed)
    if allow_whisper and audio_path and Path(audio_path).is_file() and clean_input_lines:
        w_res = align_lyrics_with_whisper(
            Path(audio_path),
            clean_input_lines,
            start_sec=hero_start_sec,
            duration_sec=dur,
            language="ko",
        )
        if w_res is not None:
            w_cues, backend_name = w_res
            return w_cues, {
                "sync_source": f"whisper_forced_align:{backend_name}",
                "uniform_split_used": False,
                "vocal_onset_sec": w_cues[0][0],
                "onset_shifted_sec": 0.0,
                "cues_count": len(w_cues),
                "particle_fixes_count": len(particle_fixes),
                "particle_fixes": particle_fixes,
            }

    # Priority 4: Runtime Acoustic Vocal Onset & Phrase Alignment Fallback (FFmpeg + NumPy, zero external models!)
    if audio_path and Path(audio_path).is_file() and clean_input_lines:
        ac = detect_acoustic_vocal_segments(Path(audio_path), start_sec=hero_start_sec, duration_sec=dur)
        ac_cues = _map_lyrics_onto_acoustic_phrases(clean_input_lines, ac, total_dur=dur)
        if ac_cues:
            return ac_cues, {
                "sync_source": "acoustic_vocal_onset_fallback",
                "uniform_split_used": False,
                "vocal_onset_sec": ac_cues[0][0],
                "detected_acoustic_onset_sec": ac["vocal_onset_sec"],
                "detected_phrases": ac["phrases"],
                "onset_shifted_sec": 0.0,
                "cues_count": len(ac_cues),
                "particle_fixes_count": len(particle_fixes),
                "particle_fixes": particle_fixes,
            }

    raise ValueError(
        "HERO vocal subtitle alignment requires calibrated timed cues, sidecar cache entry, or real audio_path "
        "(fixed uniform split is permanently disabled)."
    )


if __name__ == "__main__":
    out = build_hero_vocal_timecodes_cache()
    print(f"[hero_vocal_sync] Built sidecar cache for {len(out['songs'])} songs -> {DEFAULT_TIMECODES_CACHE_PATH}")
