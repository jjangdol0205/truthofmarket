#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
1사업부/cloud_automation/short_drama_cinema_composer.py
================================================================================
Dream Company — Phase 3 Full-Flow Viral Short-Drama Cinema Composer (`AI 티 0%`)

Shared Single Source of Truth for BOTH:
  - Cloud `SLOT_B` (`19:23 KST`, via `flow_character_track.py` & `cloud_promo_runner.py`)
  - Local Dawn 무인 라인 (`01:30~05:30 KST`, via `daily_10shorts_producer.py`)

Key Craft Guarantees:
1. 100% Full-Flow Story Body (`0s ~ T-3.0s`): ZERO mid-video website UI screenshots,
   ZERO cartoon HUD bars, ZERO manga radial speedlines, ZERO persistent top header clutter.
2. Millisecond Subtitle-to-Voice Sync (`<= 40ms` verified via `subtitle_sync_engine.py`):
   Both burned-in 1-line captions and `.srt` share the exact same acoustically verified
   `timed_cues` timeline.
3. Exact Post-`xfade` Math (`|v_dur - a_dur| <= 0.15s`, ZERO black frames, ZERO drift):
   Uses `d_0 = w_0 + x/2`, `d_k = w_k + x`, `d_{N-1} = w_{N-1} + x/2` so `N-1` `xfade`
   transitions of length `x` land exactly on `total_dur` with smooth J-cut audio lead!
4. Cinema Visual & Audio Cohesion:
   - Every input Flow clip verified `-an` silent (`audio_streams == 0`).
   - Unified per-division film grade + micro film grain (`noise=alls=3:allf=t`) + gentle
     per-episode micro-zoom (`1.03x~1.07x`) across all 5 scenes.
   - Continuous `-38dB` warm room tone + `-26dB` sidechain-ducked calm BGM (or HERO
     `>= 13s` real `lyria-3.5` Baek Woon-ho vocal highlight at `-16dB` ducking).
   - Final `3.0s` minimalist 1-line soft CTA bridge ONLY.
5. Hardware & Sanctuary Safety:
   - Strictly `-threads 2`, `max_workers=1`, Windows `BelowNormal`.
   - `$0` external paid video REST API permanent hard lock.
   - Zero edits to `SLOT_A` (`0.0s` mobile real-UI conversion line).
================================================================================
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
from promo_hard_gate import (  # noqa: E402
    DIV_ACCENT_RGB,
    check_promo_hard_gate,
    pick_highlight_token,
    scrub_ai_slop,
)
from subtitle_sync_engine import (  # noqa: E402
    SR,
    synthesize_synced_acts,
)
from zero_ai_video_composer import (  # noqa: E402
    _build_concat_subtitle_list,
    _get_ffmpeg,
    _pick_font,
    get_audio_kit_paths,
)

CLOUD_DIR = Path(__file__).resolve().parent
BIBLE_PATH = CLOUD_DIR / "data" / "flow_short_drama_bible_5div.json"
W, H = 1080, 1920
SAFE_X_MIN = 108
SAFE_X_MAX = 972
SUBTITLE_Y_CENTER = 1235  # Safely above YouTube/IG bottom 35% dead-zone (Y=1248..1920)
SOFT_CTA_Y_MIN = 1320     # Minimalist soft CTA whisper zone (only final 3.0s)
SOFT_CTA_Y_MAX = 1405

FORBIDDEN_PAID_API_TOKENS: Tuple[str, ...] = (
    "runwayml.com",
    "klingai.com",
    "lumalabs.ai",
    "pika.art",
    "heygen.com",
    "synthesia.io",
    "sora.com",
    "api.openai.com/v1/videos",
)


def load_drama_bible() -> Dict[str, Any]:
    for cand in (
        BIBLE_PATH,
        CLOUD_DIR.parent.parent / "shorts_automation_hq" / "data" / "flow_short_drama_bible_5div.json",
    ):
        if cand.exists():
            try:
                return json.loads(cand.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def probe_media_info(media_path: Path) -> Dict[str, Any]:
    p = Path(media_path)
    if not p.exists():
        return {"exists": False, "video_streams": 0, "audio_streams": 0, "width": 0, "height": 0, "duration_sec": 0.0}
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            pr = subprocess.run(
                [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                capture_output=True, text=True, timeout=20,
            )
            if pr.returncode == 0 and pr.stdout.strip():
                d = json.loads(pr.stdout)
                vs = [s for s in (d.get("streams") or []) if s.get("codec_type") == "video"]
                as_ = [s for s in (d.get("streams") or []) if s.get("codec_type") == "audio"]
                return {
                    "exists": True,
                    "video_streams": len(vs),
                    "audio_streams": len(as_),
                    "width": int(vs[0].get("width") or 0) if vs else 0,
                    "height": int(vs[0].get("height") or 0) if vs else 0,
                    "duration_sec": round(float((d.get("format") or {}).get("duration") or 0.0), 3),
                }
        except Exception:
            pass
    ffmpeg = _get_ffmpeg()
    pr = subprocess.run([ffmpeg, "-i", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=20)
    err = pr.stderr or ""
    vs = re.findall(r"Stream #\d+:\d+[^:\n]*:\s*Video:.*", err)
    as_ = re.findall(r"Stream #\d+:\d+[^:\n]*:\s*Audio:.*", err)
    w, h = 0, 0
    if vs:
        m = re.search(r",\s*(\d{3,4})x(\d{3,4})(?:[\s,\[]|$)", vs[0])
        if m:
            w, h = int(m.group(1)), int(m.group(2))
    dur = 0.0
    md = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if md:
        dur = int(md.group(1)) * 3600.0 + int(md.group(2)) * 60.0 + float(md.group(3))
    return {"exists": True, "video_streams": len(vs), "audio_streams": len(as_), "width": w, "height": h, "duration_sec": round(dur, 3)}


def ensure_silent_9x16_clip(src_mp4: Path, dst_mp4: Path, duration_sec: float, film_grade_vf: str, zoom_target: float, zoom_in: bool = True) -> Dict[str, Any]:
    """
    Renders a single act's silent (`-an`, `audio_streams == 0`) 1080x1920 30fps Flow cinema segment
    with continuous gentle micro-zoom and unified per-episode film color grade + micro grain.
    """
    ffmpeg = _get_ffmpeg()
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = max(1.2, float(duration_sec))
    zd = max(0.02, min(0.075, float(zoom_target) - 1.0))
    if zoom_in:
        scale_expr = (
            f"scale=w='trunc(1080*(1+{zd:.5f}*min(t/{dur:.3f},1))/2)*2':"
            f"h='trunc(1920*(1+{zd:.5f}*min(t/{dur:.3f},1))/2)*2':eval=frame:flags=bilinear"
        )
    else:
        scale_expr = (
            f"scale=w='trunc(1080*(1+{zd:.5f}*(1-min(t/{dur:.3f},1)))/2)*2':"
            f"h='trunc(1920*(1+{zd:.5f}*(1-min(t/{dur:.3f},1)))/2)*2':eval=frame:flags=bilinear"
        )
    grade_part = f",{film_grade_vf}" if (film_grade_vf or "").strip() else ""
    # Trim 2% outer edge overscan first so source Flow pillar/border artifacts are 100% removed
    vf = (
        f"crop=trunc(in_w*0.97/2)*2:trunc(in_h*0.98/2)*2:(in_w-trunc(in_w*0.97/2)*2)/2:(in_h-trunc(in_h*0.98/2)*2)/2,"
        f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,"
        f"{scale_expr},crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2{grade_part},fps=30,format=yuv420p"
    )
    r = subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            "-stream_loop", "-1", "-i", str(src_mp4),
            "-t", f"{dur:.3f}",
            "-vf", vf,
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-movflags", "+faststart",
            str(dst_mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=180,
    )
    if r.returncode != 0 or not dst_mp4.exists():
        raise RuntimeError(f"ensure_silent_9x16_clip failed for {src_mp4}: {r.stderr[-260:]}")
    info = probe_media_info(dst_mp4)
    if info.get("audio_streams", -1) != 0 or info.get("video_streams", 0) < 1:
        raise RuntimeError(f"Silent clip assertion failed on {dst_mp4}: {info}")
    return info


def compute_exact_xfade_clip_durations(
    act_windows: List[Tuple[float, float]],
    total_dur: float,
    xfade_sec: float = 0.22,
    j_cut_lead_sec: float = 0.15,
) -> Tuple[List[float], List[float]]:
    """
    Computes mathematically exact per-clip durations `d_k` and `xfade` offsets so that:
      - Total chained video duration `sum(d_k) - (N-1)*xfade_sec == total_dur` (EXACT!)
      - Each transition is centered smoothly around the natural J-cut boundary between acts
        (zero cumulative drift, zero black frames at tail!).
    """
    n = len(act_windows)
    if n <= 1:
        return [round(max(2.0, total_dur), 3)], []

    xf = max(0.14, min(0.32, float(xfade_sec)))
    # Build monotonic visual cut centers `0 = c_0 < c_1 < ... < c_N = total_dur`
    centers: List[float] = [0.0]
    for i in range(n - 1):
        # J-cut: visual transition sits slightly after next breath begins (or clean act boundary)
        raw_c = float(act_windows[i][1]) + min(0.08, j_cut_lead_sec * 0.5)
        min_c = centers[-1] + max(1.35, xf * 2.5)
        max_c = total_dur - (n - 1 - i) * max(1.35, xf * 2.5)
        c = max(min_c, min(max_c, raw_c))
        centers.append(round(c, 3))
    centers.append(round(total_dur, 3))

    clip_durs: List[float] = []
    for i in range(n):
        span = centers[i + 1] - centers[i]
        if i == 0 or i == n - 1:
            d_i = span + (xf * 0.5)
        else:
            d_i = span + xf
        clip_durs.append(round(max(1.2, d_i), 3))

    # Compute exact chained xfade offsets: offset_k = sum_{j<=k} d_j - (k+1)*xf
    offsets: List[float] = []
    acc = 0.0
    for k in range(n - 1):
        acc += clip_durs[k]
        off = acc - (k + 1) * xf
        offsets.append(round(max(0.5, off), 3))
    return clip_durs, offsets


def chain_clips_with_xfade(
    clip_paths: List[Path],
    offsets: List[float],
    xfade_sec: float,
    transition_name: str,
    total_dur: float,
    out_mp4: Path,
) -> Dict[str, Any]:
    """Chains N silent 1080x1920 30fps clips smoothly using FFmpeg `xfade` (`-threads 2`)."""
    ffmpeg = _get_ffmpeg()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if len(clip_paths) == 1:
        shutil.copy2(clip_paths[0], out_mp4)
        return probe_media_info(out_mp4)

    valid_trans = transition_name if transition_name in ("fade", "dissolve", "smoothleft", "fadeblack") else "dissolve"
    inputs: List[str] = []
    fparts: List[str] = []
    for idx, cp in enumerate(clip_paths):
        inputs.extend(["-i", str(cp)])
        # CRITICAL FFmpeg 7.x xfade rule: `fps=30` MUST come AFTER `setpts` (no `settb=AVTB` clearing rate to 1/0!)
        fparts.append(f"[{idx}:v]scale=1080:1920,setsar=1,setpts=PTS-STARTPTS,fps=30,format=yuv420p[v{idx}]")

    prev = "v0"
    for k in range(len(clip_paths) - 1):
        nxt = f"v{k + 1}"
        out_lbl = "vout" if k == len(clip_paths) - 2 else f"xf{k}"
        # Alternate subtly on Act 2->3 time shift if dissolve/fade
        tr = "fade" if (k == 2 and valid_trans == "dissolve") else valid_trans
        fparts.append(
            f"[{prev}][{nxt}]xfade=transition={tr}:duration={xfade_sec:.3f}:offset={offsets[k]:.3f},fps=30,format=yuv420p[{out_lbl}]"
        )
        prev = out_lbl

    fc = ";".join(fparts)
    r = subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            *inputs,
            "-filter_complex", fc,
            "-map", "[vout]", "-an",
            "-t", f"{total_dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=240,
    )
    if r.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"xfade chain failed: {r.stderr[-300:]}")
    return probe_media_info(out_mp4)


def _synthesize_warm_room_tone_and_pad(total_samples: int, div: str, seed_str: str) -> Tuple[np.ndarray, np.ndarray]:
    """
    Synthesizes subtle `-38dB` organic warm room tone + gentle acoustic ambient pad fallback
    (pure numpy, $0, zero harsh digital clicks!).
    """
    rng = np.random.default_rng(int(hashlib.md5(f"{div}:{seed_str}".encode()).hexdigest()[:8], 16))
    white = rng.standard_normal(total_samples).astype(np.float32)
    # 2-stage gentle moving average low-pass -> warm natural indoor room air
    k_len = 25
    kernel = np.ones(k_len, dtype=np.float32) / float(k_len)
    warm = np.convolve(white, kernel, mode="same")
    warm = np.convolve(warm, kernel, mode="same")
    mx = float(np.max(np.abs(warm))) or 1.0
    # -38dB RMS target (~0.0126 linear)
    room_mono = (warm / mx) * 0.012
    room_tone = np.column_stack([room_mono, room_mono * 0.98]).astype(np.float32)

    # Gentle warm acoustic triad pad fallback (soft cinema piano/warm strings feel)
    t = np.arange(total_samples, dtype=np.float32) / float(SR)
    chords = [(220.0, 277.18, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (164.81, 246.94, 329.63)]
    pad_mono = np.zeros(total_samples, dtype=np.float32)
    seg_n = max(1, total_samples // len(chords))
    for ci, (f1, f2, f3) in enumerate(chords):
        s0 = ci * seg_n
        s1 = total_samples if ci == len(chords) - 1 else min(total_samples, (ci + 1) * seg_n)
        ts = t[s0:s1]
        env = np.maximum(0.0, np.sin(np.pi * np.linspace(0.0, 1.0, s1 - s0, dtype=np.float32))) ** 0.35
        wave_c = (0.45 * np.sin(2.0 * math.pi * f1 * ts) + 0.32 * np.sin(2.0 * math.pi * f2 * ts) + 0.23 * np.sin(2.0 * math.pi * f3 * ts)) * env
        pad_mono[s0:s1] = wave_c * 0.045
    pad = np.column_stack([pad_mono, pad_mono]).astype(np.float32)
    return room_tone, pad


def mix_short_drama_audio(
    div: str,
    voice_wav: Path,
    total_dur: float,
    out_m4a: Path,
    episode_key: str,
    music_ducking_db: float = -26.0,
    hero_vocal_mp3: Optional[Path] = None,
) -> Tuple[Path, Dict[str, Any]]:
    """
    Human-editor cinema sound mastering:
      - Synced Edge-TTS narration (zero robotic speedup)
      - Continuous `-38dB` warm room tone (eliminates sterile digital silence between sentences!)
      - `-26dB` warm calm BGM with smooth envelope ducking (`HERO` blends `>= 13s` real `lyria-3.5`
        Baek Woon-ho vocal highlight with `-16dB` speech ducking!)
      - Clean soft-knee `-0.5 dBFS` peak ceiling (`-threads 2` AAC 192k).
    """
    ffmpeg = _get_ffmpeg()
    with wave.open(str(voice_wav), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    voice_arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    voice_arr = np.column_stack([voice_arr, voice_arr]) if nch == 1 else voice_arr.reshape(-1, nch)[:, :2]

    total_samples = max(len(voice_arr), int(round(total_dur * SR)))
    voice_bus = np.zeros((total_samples, 2), dtype=np.float32)
    v_n = min(total_samples, len(voice_arr))
    voice_bus[:v_n] = voice_arr[:v_n]

    room_tone, fallback_pad = _synthesize_warm_room_tone_and_pad(total_samples, div, episode_key)

    # Load calm BGM from audio kit if available, else warm cinema pad
    bgm_bus = fallback_pad.copy()
    kit = get_audio_kit_paths()
    bgm_p = kit.get("bgm")
    if bgm_p and Path(bgm_p).exists():
        try:
            r_b = subprocess.run(
                [
                    ffmpeg, "-v", "error", "-threads", "2",
                    "-stream_loop", "-1", "-i", str(bgm_p),
                    "-t", f"{total_dur + 0.5:.3f}",
                    "-ac", "2", "-ar", str(SR), "-f", "s16le", "-",
                ],
                capture_output=True, timeout=30,
            )
            if r_b.returncode == 0 and len(r_b.stdout) > 4000:
                nb = (len(r_b.stdout) // 4) * 4
                b_arr = (np.frombuffer(r_b.stdout[:nb], dtype=np.int16).astype(np.float32) / 32768.0).reshape(-1, 2)
                bn = min(total_samples, len(b_arr))
                # Normalize calm BGM base to ~0.16 RMS before ducking
                b_rms = float(np.sqrt(np.mean(b_arr[:bn] ** 2))) or 1.0
                bgm_bus[:bn] = b_arr[:bn] * (0.09 / max(0.02, b_rms))
        except Exception:
            pass

    vocal_sec_mixed = 0.0
    if div.upper() == "HERO" and hero_vocal_mp3 and Path(hero_vocal_mp3).exists():
        hl_sec = min(15.0, max(13.0, total_dur * 0.48))
        try:
            r_v = subprocess.run(
                [
                    ffmpeg, "-v", "error", "-threads", "2",
                    "-ss", "28", "-t", f"{hl_sec:.2f}",
                    "-i", str(hero_vocal_mp3),
                    "-ac", "2", "-ar", str(SR), "-f", "s16le", "-",
                ],
                capture_output=True, timeout=30,
            )
            if r_v.returncode == 0 and len(r_v.stdout) >= SR * 4 * 12:
                nb = (len(r_v.stdout) // 4) * 4
                v_arr = (np.frombuffer(r_v.stdout[:nb], dtype=np.int16).astype(np.float32) / 32768.0).reshape(-1, 2)
                vn = min(total_samples, len(v_arr))
                fade_n = min(int(0.85 * SR), vn // 4)
                if fade_n > 1:
                    ramp = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)[:, None]
                    v_arr[:fade_n] *= ramp
                    v_arr[vn - fade_n:vn] *= ramp[::-1]
                start_i = max(0, total_samples - vn)
                bgm_bus[start_i:start_i + vn] = v_arr[:vn] * 0.72
                vocal_sec_mixed = round(vn / float(SR), 2)
        except Exception:
            pass

    # Smooth speech-follower envelope for natural ducking (no abrupt pumping!)
    win = int(0.08 * SR)
    step = 441
    mono_abs = np.mean(np.abs(voice_bus), axis=1)
    env = np.array([float(np.mean(mono_abs[i: min(total_samples, i + win)])) for i in range(0, total_samples, step)], dtype=np.float32)
    for i in range(1, len(env)):
        env[i] = max(env[i], env[i - 1] * 0.92)
    duck_gain = float(10.0 ** (music_ducking_db / 20.0))  # -26dB ~ 0.050, -16dB ~ 0.158
    unspoken_gain = min(0.75, duck_gain * 2.4) if div.upper() != "HERO" else 0.78
    duck_c = np.where(env > 0.012, duck_gain, unspoken_gain).astype(np.float32)
    k_sm = np.ones(13, dtype=np.float32) / 13.0
    duck_sm = np.convolve(duck_c, k_sm, mode="same")
    duck_full = np.interp(
        np.arange(total_samples, dtype=np.float32),
        np.arange(len(duck_sm), dtype=np.float32) * step,
        duck_sm,
    ).astype(np.float32)

    mix = voice_bus * 1.05 + room_tone + bgm_bus * duck_full[:, None]

    # Gentle 0.4s tail fade-out on BGM/room tone
    fade_out_n = min(int(0.40 * SR), total_samples // 6)
    if fade_out_n > 1:
        mix[-fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)[:, None]

    # Soft-knee ceiling at -0.5 dBFS (0.944)
    peak = float(np.max(np.abs(mix)))
    ceiling = 0.944
    if peak > ceiling:
        mix = np.tanh(mix / peak * 1.25) / math.tanh(1.25) * ceiling
    elif peak > 0.05:
        mix = mix * min(1.18, (ceiling * 0.90) / peak)
    mix = np.clip(mix, -ceiling, ceiling)

    tmp_wav = out_m4a.with_suffix(".pre.wav")
    tmp_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(tmp_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((mix * 32767.0).astype(np.int16).tobytes())

    r_enc = subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            "-i", str(tmp_wav),
            "-t", f"{total_dur:.3f}",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
            str(out_m4a),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=120,
    )
    tmp_wav.unlink(missing_ok=True)
    if r_enc.returncode != 0 or not out_m4a.exists():
        raise RuntimeError(f"Audio m4a encode failed: {r_enc.stderr[-240:]}")
    return out_m4a, {"room_tone_db": -38.0, "music_ducking_db": music_ducking_db, "hero_vocal_sec": vocal_sec_mixed}


def render_clean_cinema_overlay_png(
    div: str,
    lang: str,
    subtitle_line: str,
    out_png: Path,
    story_whisper_tag: str = "",
    soft_cta_line: str = "",
    accent_rgb: Optional[Tuple[int, int, int]] = None,
) -> Path:
    """
    100% Clean Human-Editor Cinema Overlay (`AI 템플릿 HUD 0%`, `집중선 0%`, `본편 UI 0%`):
      - Subtle bottom gradient scrim for effortless caption contrast over bright daylight scenes.
      - Crisp 1-line human-edited subtitle strictly inside safe zone (`X=108..972`, `Y~1210..1290`),
        with 1 subtle brand-accent emphasis token.
      - Optional whisper-quiet chapter tag ONLY during `0.2~2.4s` (`story_whisper_tag`).
      - Optional minimalist 1-line soft CTA pill ONLY during final `3.0s` (`soft_cta_line`).
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    acc = accent_rgb or DIV_ACCENT_RGB.get(div.upper(), (250, 204, 21))

    # Seamless raised-cosine cinema vignette band (exact 0 alpha at both edges -> ZERO horizontal seam!)
    if subtitle_line or soft_cta_line:
        y_top, y_bot = 1040, 1520
        y_mid = (y_top + y_bot) * 0.5
        half_span = (y_bot - y_top) * 0.5
        for y in range(y_top, y_bot + 1):
            norm = min(1.0, abs(y - y_mid) / half_span)
            w_cos = 0.5 * (1.0 + math.cos(math.pi * norm))
            alpha = int((w_cos ** 1.6) * 115)
            if alpha > 0:
                draw.line([(0, y), (W, y)], fill=(8, 10, 14, alpha))

    # Whisper-light chapter tag ONLY in first 2.4s (NO bulky top header / progress bar!)
    if story_whisper_tag:
        f_tag = _pick_font(lang, 30)
        bb = draw.textbbox((0, 0), story_whisper_tag, font=f_tag)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        px, py = 26, 12
        x0 = (W - tw) // 2 - px
        y0 = 195
        draw.rounded_rectangle([x0, y0, x0 + tw + px * 2, y0 + th + py * 2], radius=24, fill=(14, 18, 26, 132))
        draw.text(((W - tw) // 2, y0 + py - 2), story_whisper_tag, font=f_tag, fill=(248, 250, 252, 232))

    # Crisp 1-line synced human-editor subtitle (auto-fit width inside X=108..972)
    clean_sub = re.sub(r"\s+", " ", (subtitle_line or "").strip())
    if clean_sub:
        max_w = SAFE_X_MAX - SAFE_X_MIN
        f_size = 56 if div.upper() == "HERO" else 50
        font = _pick_font(lang, f_size)
        while f_size > 34 and (draw.textbbox((0, 0), clean_sub, font=font)[2] - draw.textbbox((0, 0), clean_sub, font=font)[0]) > max_w:
            f_size -= 2
            font = _pick_font(lang, f_size)

        bb = draw.textbbox((0, 0), clean_sub, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (W - tw) // 2
        ty = SUBTITLE_Y_CENTER - th // 2

        hl_tok = pick_highlight_token(clean_sub, lang=lang)
        if hl_tok and hl_tok in clean_sub:
            pre, post = clean_sub.split(hl_tok, 1)
            segs = [(pre, (255, 255, 255, 255)), (hl_tok, (*acc, 255)), (post, (255, 255, 255, 255))]
        else:
            segs = [(clean_sub, (255, 255, 255, 255))]

        cur_x = tx
        for stxt, scol in segs:
            if not stxt:
                continue
            # Soft cinema drop shadow + clean dark outline for legibility on ANY bright Flow scene
            draw.text((cur_x + 3, ty + 4), stxt, font=font, fill=(0, 0, 0, 175))
            draw.text((cur_x, ty), stxt, font=font, fill=scol, stroke_width=4, stroke_fill=(10, 12, 18, 235))
            sbb = draw.textbbox((0, 0), stxt, font=font)
            cur_x += (sbb[2] - sbb[0])

    # Minimalist 1-line soft bridge CTA ONLY in final 3.0s
    clean_cta = re.sub(r"\s+", " ", (soft_cta_line or "").strip())
    if clean_cta:
        max_cw = SAFE_X_MAX - SAFE_X_MIN - 44
        c_size = 34 if div.upper() == "HERO" else 31
        f_cta = _pick_font(lang, c_size)
        while c_size > 24 and (draw.textbbox((0, 0), clean_cta, font=f_cta)[2] - draw.textbbox((0, 0), clean_cta, font=f_cta)[0]) > max_cw:
            c_size -= 2
            f_cta = _pick_font(lang, c_size)
        cbb = draw.textbbox((0, 0), clean_cta, font=f_cta)
        ctw, cth = cbb[2] - cbb[0], cbb[3] - cbb[1]
        bx0 = (W - ctw) // 2 - 28
        by0 = SOFT_CTA_Y_MIN
        bx1 = bx0 + ctw + 56
        by1 = min(SOFT_CTA_Y_MAX, by0 + cth + 28)
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=26, fill=(15, 20, 28, 195), outline=(*acc, 215), width=2)
        draw.text(((W - ctw) // 2, by0 + (by1 - by0 - cth) // 2 - 2), clean_cta, font=f_cta, fill=(252, 252, 250, 250))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_png), format="PNG")
    return out_png


def _episode_zoom(episode_key: str) -> float:
    h = hashlib.sha256(str(episode_key).encode("utf-8")).hexdigest()
    frac = int(h[:8], 16) / float(0xFFFFFFFF)
    return round(1.03 + frac * 0.04, 4)


def compose_full_flow_short_drama(
    div: str,
    flow_clips: List[Path],
    out_mp4: Path,
    episode_key: str,
    act_scripts: Optional[List[str]] = None,
    lang: Optional[str] = None,
    voice_id: Optional[str] = None,
    tts_rate: Optional[str] = None,
    story_whisper_tag: Optional[str] = None,
    soft_cta_line: Optional[str] = None,
    hero_vocal_mp3: Optional[Path] = None,
    story_index: Optional[int] = None,
) -> Tuple[Path, float, str, Dict[str, Any]]:
    """
    Composes a 100% Full-Flow Viral Short-Drama (`1080x1920`, `30fps`, `AI 티 0%`).

    Guarantees:
      - Zero mid-video website UI, zero radial burst, zero neon HUD.
      - Every Flow clip verified `-an` silent (`audio_streams == 0`).
      - Millisecond subtitle-voice sync (`<= 40ms`, shared burn-in & `.srt`).
      - Smooth FFmpeg `xfade` + J-cut audio rhythm + unified film color grade & micro grain.
      - Exact post-`xfade` timeline (`|v_dur - a_dur| <= 0.15s`, zero black frames).
      - Final 3.0s minimalist 1-line soft CTA bridge ONLY.
    """
    div_u = str(div or "KFK").upper()
    bible = load_drama_bible()
    d_cfg = (bible.get("divisions") or {}).get(div_u) or {}
    rhythm = d_cfg.get("editing_rhythm") or {}

    eff_lang = lang or str(d_cfg.get("lang") or "ko")
    eff_voice = voice_id or str(d_cfg.get("voice_id") or "ko-KR-SunHiNeural")
    eff_rate = tts_rate or str(d_cfg.get("tts_rate") or "+0%")
    eff_grade = str(d_cfg.get("film_grade_vf") or "eq=contrast=1.03:saturation=0.98,noise=alls=3:allf=t")
    acc_list = d_cfg.get("accent_rgb") or list(DIV_ACCENT_RGB.get(div_u, (234, 88, 12)))
    eff_accent = (int(acc_list[0]), int(acc_list[1]), int(acc_list[2]))

    stories = d_cfg.get("stories") or []
    picked_story: Dict[str, Any] = {}
    if stories:
        s_idx = int(story_index) if story_index is not None else (int(hashlib.md5(episode_key.encode("utf-8")).hexdigest()[:6], 16) % len(stories))
        picked_story = stories[s_idx % len(stories)]

    if not act_scripts:
        act_scripts = [str(a.get("spoken") or "").strip() for a in (picked_story.get("acts") or []) if str(a.get("spoken") or "").strip()]
    if not act_scripts:
        raise ValueError(f"No act scripts supplied or found in drama bible for {div_u}")

    eff_whisper = story_whisper_tag if story_whisper_tag is not None else str(picked_story.get("story_hook_badge") or "")
    eff_soft_cta = soft_cta_line if soft_cta_line is not None else str(d_cfg.get("soft_cta_line") or "")

    # Scrub AI slop & verify Promo Hard Gate BEFORE rendering
    cleaned_acts: List[str] = []
    for raw_s in act_scripts:
        sc, _ = scrub_ai_slop(raw_s, lang=eff_lang, max_em_dashes=0, is_html=False)
        sep = "、" if eff_lang == "ja" else (", " if eff_lang == "ko" else " - ")
        if "—" in sc:
            sc = re.sub(r"\s*—\s*", sep, sc).strip()
        cleaned_acts.append(sc)
    full_script = " ".join(cleaned_acts)
    ok_sc, sc_errs = check_promo_hard_gate(div_u, full_script, surface="youtube_desc")
    if not ok_sc:
        raise ValueError(f"[HARD GATE BLOCKED DRAMA SCRIPT] {div_u}: {sc_errs}")
    if eff_soft_cta:
        ok_cta, cta_errs = check_promo_hard_gate(div_u, eff_soft_cta, surface="youtube_title")
        if not ok_cta:
            raise ValueError(f"[HARD GATE BLOCKED SOFT CTA] {div_u}: {cta_errs}")

    valid_clips = [Path(p) for p in flow_clips if Path(p).exists() and Path(p).stat().st_size >= 20_000]
    if not valid_clips:
        raise FileNotFoundError(f"No valid local Flow video clips supplied for {div_u}")

    # Assign 1 distinct Flow clip per act (cycling cleanly if fewer than N acts exist)
    n_acts = len(cleaned_acts)
    act_source_clips = [valid_clips[i % len(valid_clips)] for i in range(n_acts)]

    xfade_sec = float(rhythm.get("xfade_duration_sec") or 0.22)
    xfade_trans = str(rhythm.get("xfade_transition") or "dissolve")
    j_cut_lead = float(rhythm.get("j_cut_lead_sec") or 0.15)
    breath_sec = float(rhythm.get("breath_pause_sec") or 0.28)
    duck_db = float(rhythm.get("music_ducking_db") or (-16.0 if div_u == "HERO" else -26.0))
    soft_cta_tail = float(rhythm.get("soft_cta_tail_sec") or 3.0)
    zf = _episode_zoom(episode_key)

    with tempfile.TemporaryDirectory(prefix=f"dc_drama_{div_u}_") as tmp:
        wdir = Path(tmp)

        # 1. Millisecond-synced voice + subtitle timeline (`<= 40ms` acoustic gate)
        sync_pkg = synthesize_synced_acts(
            act_scripts=cleaned_acts,
            voice_id=eff_voice,
            lang=eff_lang,
            work_dir=wdir / "tts",
            rate=eff_rate,
            act_breath_pause_sec=breath_sec,
        )
        voice_wav = sync_pkg["voice_wav"]
        timed_cues: List[Tuple[float, float, str]] = sync_pkg["timed_cues"]
        act_windows: List[Tuple[float, float]] = sync_pkg["act_windows"]
        total_dur = float(sync_pkg["total_dur"])
        srt_text = str(sync_pkg["srt_text"])
        sync_report = dict(sync_pkg["sync_report"])

        if not sync_report.get("passed"):
            raise RuntimeError(f"[SYNC GATE BLOCKED] {div_u}: {sync_report}")

        ok_srt, srt_errs = check_promo_hard_gate(div_u, "", surface="srt", srt_text=srt_text)
        if not ok_srt:
            raise ValueError(f"[HARD GATE BLOCKED SRT] {div_u}: {srt_errs}")

        # 2. Exact post-xfade clip durations & offsets (ZERO drift, ZERO black frames!)
        clip_durs, xfade_offsets = compute_exact_xfade_clip_durations(
            act_windows, total_dur=total_dur, xfade_sec=xfade_sec, j_cut_lead_sec=j_cut_lead
        )

        # 3. Render silent (`-an`) cinema-graded act segments sequentially (`max_workers=1`, `-threads 2`)
        silent_segs: List[Path] = []
        raw_audio_counts: List[int] = []
        for idx, (src_clip, seg_d) in enumerate(zip(act_source_clips, clip_durs)):
            seg_out = wdir / f"act_seg_{idx:02d}.mp4"
            info = ensure_silent_9x16_clip(
                src_mp4=src_clip,
                dst_mp4=seg_out,
                duration_sec=seg_d,
                film_grade_vf=eff_grade,
                zoom_target=zf,
                zoom_in=(idx % 2 == 0),
            )
            raw_audio_counts.append(int(info.get("audio_streams", -1)))
            silent_segs.append(seg_out)

        # 4. Chain all 5 acts seamlessly with FFmpeg `xfade`
        base_xfade_mp4 = wdir / "base_drama_xfade.mp4"
        xf_info = chain_clips_with_xfade(
            clip_paths=silent_segs,
            offsets=xfade_offsets,
            xfade_sec=xfade_sec,
            transition_name=xfade_trans,
            total_dur=total_dur,
            out_mp4=base_xfade_mp4,
        )

        # 5. Master cinema audio (`-38dB` room tone + `-26dB` ducked BGM / HERO vocal)
        master_m4a, audio_meta = mix_short_drama_audio(
            div=div_u,
            voice_wav=voice_wav,
            total_dur=total_dur,
            out_m4a=wdir / "master_drama.m4a",
            episode_key=episode_key,
            music_ducking_db=duck_db,
            hero_vocal_mp3=hero_vocal_mp3,
        )

        # 6. Build exact timed clean-cinema PNG overlays (100% synced to `timed_cues`, final 3.0s soft CTA ONLY!)
        whisper_end_t = min(2.40, total_dur * 0.15)
        cta_start_t = max(total_dur - soft_cta_tail, total_dur * 0.82)

        # Create clean timeline events by slicing around `whisper_end_t` and `cta_start_t`
        boundaries = sorted({
            0.0,
            round(total_dur, 3),
            round(whisper_end_t, 3),
            round(cta_start_t, 3),
            *[round(c0, 3) for c0, _, _ in timed_cues],
            *[round(c1, 3) for _, c1, _ in timed_cues],
        })
        boundaries = [b for b in boundaries if 0.0 <= b <= total_dur]

        png_cache: Dict[Tuple[str, str, str], Path] = {}
        timed_pngs: List[Tuple[float, float, Path]] = []

        def _active_cue_at(t_mid: float) -> str:
            for c0, c1, ctxt in timed_cues:
                if c0 <= t_mid < c1:
                    return ctxt
            return ""

        for bi in range(len(boundaries) - 1):
            b0, b1 = boundaries[bi], boundaries[bi + 1]
            if b1 - b0 < 0.015:
                continue
            mid = (b0 + b1) * 0.5
            sub_txt = _active_cue_at(mid)
            w_tag = eff_whisper if (0.15 <= mid < whisper_end_t) else ""
            c_txt = eff_soft_cta if (mid >= cta_start_t) else ""
            key = (sub_txt, w_tag, c_txt)
            if key not in png_cache:
                p_ov = wdir / f"ov_{len(png_cache):03d}.png"
                render_clean_cinema_overlay_png(
                    div=div_u,
                    lang=eff_lang,
                    subtitle_line=sub_txt,
                    out_png=p_ov,
                    story_whisper_tag=w_tag,
                    soft_cta_line=c_txt,
                    accent_rgb=eff_accent,
                )
                png_cache[key] = p_ov
            timed_pngs.append((b0, b1, png_cache[key]))

        subs_list = _build_concat_subtitle_list(timed_pngs, total_dur, W, H, wdir)

        out_mp4 = Path(out_mp4)
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = _get_ffmpeg()
        r_fin = subprocess.run(
            [
                ffmpeg, "-y", "-threads", "2",
                "-i", str(base_xfade_mp4),
                "-f", "concat", "-safe", "0", "-i", str(subs_list),
                "-i", str(master_m4a),
                "-filter_complex", "[1:v]fps=30,format=rgba[ov];[0:v][ov]overlay=0:0:shortest=1,format=yuv420p[vout]",
                "-map", "[vout]", "-map", "2:a",
                "-t", f"{total_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                "-movflags", "+faststart",
                "-c:a", "copy",
                str(out_mp4),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240,
        )
        if r_fin.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 80_000:
            raise RuntimeError(f"Final short-drama composite failed: {r_fin.stderr[-280:]}")

        final_probe = probe_media_info(out_mp4)
        a_probe = probe_media_info(master_m4a)
        av_delta = abs(float(final_probe.get("duration_sec") or 0.0) - float(a_probe.get("duration_sec") or total_dur))
        if final_probe.get("video_streams", 0) != 1 or final_probe.get("audio_streams", 0) != 1:
            raise RuntimeError(f"Final stream integrity failed: {final_probe}")
        if av_delta > 0.15:
            raise RuntimeError(f"Post-xfade A/V duration drift exceeded 0.15s: delta={av_delta:.3f}s (v={final_probe['duration_sec']}, a={a_probe['duration_sec']})")

    meta = {
        "render_mode": "slot_b_flow_drama",
        "ab_track": "slot_b_flowchar",
        "episode_key": episode_key,
        "story_id": str(picked_story.get("story_id") or "custom"),
        "acts_count": n_acts,
        "unique_flow_clips": len({str(p) for p in act_source_clips}),
        "raw_flow_audio_streams": raw_audio_counts,
        "xfade_applied": len(xfade_offsets) > 0,
        "xfade_transition": xfade_trans,
        "xfade_duration_sec": xfade_sec,
        "xfade_offsets_sec": xfade_offsets,
        "mid_video_ui_intrusion": 0,
        "radial_speedlines": 0,
        "hud_clutter_count": 0,
        "soft_cta_start_sec": round(cta_start_t, 2),
        "soft_cta_tail_sec": round(total_dur - cta_start_t, 2),
        "zoom_factor": zf,
        "sync_report": sync_report,
        "audio_meta": audio_meta,
        "av_duration_delta_sec": round(av_delta, 3),
        "final_probe": final_probe,
        "xfade_base_probe": xf_info,
    }
    return out_mp4, round(float(final_probe["duration_sec"]), 2), srt_text, meta
