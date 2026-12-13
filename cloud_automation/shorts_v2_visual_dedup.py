#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/shorts_v2_visual_dedup.py
================================================================================
Benchmark v2 Module ④ — Recent 7-Day Visual Duplicate Gate (dHash + pHash + Color Hist)
  - Lightweight pure Python (Pillow + NumPy + imageio_ffmpeg `-threads 2`, BelowNormal).
  - Extracts 3 representative frames per MP4:
      1) 0.5s cover frame
      2) 5.0s body frame
      3) end-card frame (max(1.0, dur - 1.2))
  - Computes 64-bit dHash, 64-bit 2D-DCT pHash, and 48-bin RGB histogram per frame.
  - Compares candidate video against recent 7-day published MP4s for the same division;
    triggers swap suggestion or warning when similarity exceeds threshold.
  - Also supports lightweight vault-clip & episode visual dedup for `ab_winner_queue_reorder.py`.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import imageio_ffmpeg
import numpy as np
from PIL import Image

CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))
from pythonw_safe_io import WINDOWS_BELOW_NORMAL_NO_WINDOW, ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
DEFAULT_CONFIG_PATH = HQ_ROOT / "config" / "niche_profiles.json"

# Precomputed 32x32 1D DCT-II basis matrix for fast zero-dependency 2D pHash!
_N = 32
_DCT_BASIS = np.zeros((_N, _N), dtype=np.float64)
for _k in range(_N):
    _alpha = math.sqrt(1.0 / _N) if _k == 0 else math.sqrt(2.0 / _N)
    for _n in range(_N):
        _DCT_BASIS[_k, _n] = _alpha * math.cos(math.pi * (2 * _n + 1) * _k / (2.0 * _N))


def compute_dhash_64(img: Image.Image) -> int:
    """Computes 64-bit horizontal gradient difference hash (9x8 grayscale)."""
    g = np.asarray(img.convert("L").resize((9, 8), Image.Resampling.BILINEAR), dtype=np.int16)
    diff = g[:, 1:] > g[:, :-1]
    bits = 0
    for val in diff.flatten():
        bits = (bits << 1) | int(bool(val))
    return bits


def compute_phash_64(img: Image.Image) -> int:
    """Computes 64-bit 2D-DCT perceptual hash (32x32 grayscale -> top-left 8x8 AC/DC coefficients)."""
    g = np.asarray(img.convert("L").resize((32, 32), Image.Resampling.BILINEAR), dtype=np.float64)
    dct_2d = _DCT_BASIS @ g @ _DCT_BASIS.T
    low_freq = dct_2d[:8, :8].flatten()
    med = float(np.median(low_freq[1:]))  # exclude DC term from median
    bits = 0
    for v in low_freq:
        bits = (bits << 1) | int(v > med)
    return bits


def compute_rgb_histogram_48(img: Image.Image) -> List[float]:
    """Computes normalized 48-bin (16 bins x RGB) color histogram vector."""
    arr = np.asarray(img.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR), dtype=np.uint8)
    vec: List[float] = []
    for ch in range(3):
        hist, _ = np.histogram(arr[:, :, ch], bins=16, range=(0, 256))
        h_f = hist.astype(np.float64)
        s = float(h_f.sum())
        if s > 0:
            h_f /= s
        vec.extend(round(float(x), 6) for x in h_f)
    return vec


def hamming_similarity_64(h1: int, h2: int) -> float:
    dist = int((int(h1) ^ int(h2)).bit_count())
    return round(1.0 - (dist / 64.0), 4)


def histogram_bhattacharyya_similarity(v1: Sequence[float], v2: Sequence[float]) -> float:
    a = np.asarray(v1, dtype=np.float64)
    b = np.asarray(v2, dtype=np.float64)
    # Per-channel sum is 1.0 -> total sum across 3 channels is 3.0; normalize by 3.0 -> [0.0 .. 1.0]
    bc = float(np.sum(np.sqrt(np.maximum(0.0, a * b)))) / 3.0
    return round(max(0.0, min(1.0, bc)), 4)


def fingerprint_image(img: Image.Image) -> Dict[str, Any]:
    return {
        "dhash": compute_dhash_64(img),
        "phash": compute_phash_64(img),
        "hist48": compute_rgb_histogram_48(img),
    }


def compare_frame_fingerprints(
    fp1: Dict[str, Any],
    fp2: Dict[str, Any],
    *,
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    w = weights or {"dhash": 0.40, "phash": 0.35, "color_hist": 0.25}
    d_sim = hamming_similarity_64(fp1["dhash"], fp2["dhash"])
    p_sim = hamming_similarity_64(fp1["phash"], fp2["phash"])
    h_sim = histogram_bhattacharyya_similarity(fp1["hist48"], fp2["hist48"])
    comb = round(w["dhash"] * d_sim + w["phash"] * p_sim + w["color_hist"] * h_sim, 4)
    return {"dhash_sim": d_sim, "phash_sim": p_sim, "hist_sim": h_sim, "combined": comb}


def probe_mp4_duration_sec(mp4_path: Path) -> float:
    cmd = [FFMPEG_EXE, "-nostats", "-threads", "2", "-i", str(mp4_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=WINDOWS_BELOW_NORMAL_NO_WINDOW)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
    if not m:
        return 14.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_frame_rgb_small(mp4_path: Path, sec: float, *, w: int = 180, h: int = 320) -> Image.Image:
    cmd = [
        FFMPEG_EXE, "-loglevel", "error", "-nostats", "-threads", "2",
        "-ss", f"{max(0.0, sec):.3f}", "-i", str(mp4_path),
        "-vf", f"scale={w}:{h}",
        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
    ]
    r = subprocess.run(cmd, capture_output=True, creationflags=WINDOWS_BELOW_NORMAL_NO_WINDOW)
    if r.returncode != 0 or len(r.stdout) < w * h * 3:
        # Fallback at t=0.1s if clip shorter than sec
        cmd_fb = [
            FFMPEG_EXE, "-loglevel", "error", "-nostats", "-threads", "2",
            "-ss", "0.100", "-i", str(mp4_path),
            "-vf", f"scale={w}:{h}",
            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
        ]
        r = subprocess.run(cmd_fb, capture_output=True, creationflags=WINDOWS_BELOW_NORMAL_NO_WINDOW)
        if r.returncode != 0 or len(r.stdout) < w * h * 3:
            raise RuntimeError(f"Frame extract failed for {mp4_path}@{sec}s")
    return Image.frombytes("RGB", (w, h), r.stdout[: w * h * 3])


def fingerprint_mp4_3frames(mp4_path: Path) -> Dict[str, Any]:
    """Extracts 3 representative frames (0.5s cover / 5.0s body / end-card) and computes dHash/pHash/hist48."""
    dur = probe_mp4_duration_sec(mp4_path)
    ts = {
        "0.5s_cover": min(0.5, max(0.1, dur * 0.1)),
        "5.0s_body": min(5.0, max(0.5, dur * 0.45)),
        "endcard": max(0.8, dur - 1.2),
    }
    frames: Dict[str, Dict[str, Any]] = {}
    for label, sec in ts.items():
        img = extract_frame_rgb_small(mp4_path, sec)
        frames[label] = fingerprint_image(img)
    return {
        "file": str(mp4_path),
        "duration_sec": round(dur, 2),
        "timestamps": {k: round(v, 2) for k, v in ts.items()},
        "frames": frames,
    }


def compare_mp4_fingerprints(fp_a: Dict[str, Any], fp_b: Dict[str, Any]) -> Dict[str, Any]:
    per_frame: Dict[str, Dict[str, float]] = {}
    scores: List[float] = []
    for k in ("0.5s_cover", "5.0s_body", "endcard"):
        if k in fp_a["frames"] and k in fp_b["frames"]:
            c = compare_frame_fingerprints(fp_a["frames"][k], fp_b["frames"][k])
            per_frame[k] = c
            scores.append(c["combined"])
    max_s = round(max(scores), 4) if scores else 0.0
    mean_s = round(sum(scores) / len(scores), 4) if scores else 0.0
    return {"max_frame_similarity": max_s, "mean_similarity": mean_s, "per_frame": per_frame}


def find_recent_7d_published_mp4s(
    division: str,
    *,
    reference_date: str = "2026-12-13",
    window_days: int = 7,
    deliverables_root: Path = HQ_ROOT / "deliverables",
) -> List[Path]:
    """Finds same-division MP4s from `deliverables/reels_YYYY-MM-DD/` within `[ref_date - window_days .. ref_date]`."""
    div_prefix = division.lower() + "_"
    ref_d = dt.date.fromisoformat(reference_date)
    start_d = ref_d - dt.timedelta(days=window_days)
    out: List[Path] = []
    if not deliverables_root.is_dir():
        return out
    for folder in sorted(deliverables_root.glob("reels_????-??-??")):
        m = re.fullmatch(r"reels_(\d{4}-\d{2}-\d{2})", folder.name)
        if not m:
            continue
        f_date = dt.date.fromisoformat(m.group(1))
        if start_d <= f_date <= ref_d:
            for mp4 in sorted(folder.glob("*.mp4")):
                if mp4.name.lower().startswith(div_prefix):
                    out.append(mp4)
    return out


def check_candidate_against_recent_7d(
    division: str,
    candidate_mp4: Path,
    *,
    recent_mp4s: Optional[Sequence[Path]] = None,
    recent_fps: Optional[Sequence[Dict[str, Any]]] = None,
    reference_date: str = "2026-12-13",
    frame_block_threshold: float = 0.88,
    mean_block_threshold: float = 0.84,
    warn_threshold: float = 0.78,
) -> Dict[str, Any]:
    """Evaluates a candidate MP4's 3 representative frames against recent 7-day published MP4s."""
    cand_fp = fingerprint_mp4_3frames(candidate_mp4)
    if recent_fps is not None:
        ref_list = list(recent_fps)
    else:
        mp4s = list(recent_mp4s) if recent_mp4s is not None else find_recent_7d_published_mp4s(division, reference_date=reference_date)
        ref_list = [fingerprint_mp4_3frames(p) for p in mp4s if Path(p).resolve() != candidate_mp4.resolve()]

    comparisons: List[Dict[str, Any]] = []
    worst_max = 0.0
    worst_mean = 0.0
    worst_file = ""
    for rfp in ref_list:
        cmp_res = compare_mp4_fingerprints(cand_fp, rfp)
        comparisons.append({"ref_file": Path(rfp["file"]).name, **cmp_res})
        if cmp_res["max_frame_similarity"] > worst_max:
            worst_max = cmp_res["max_frame_similarity"]
            worst_file = Path(rfp["file"]).name
        if cmp_res["mean_similarity"] > worst_mean:
            worst_mean = cmp_res["mean_similarity"]

    blocked = (worst_max >= frame_block_threshold) or (worst_mean >= mean_block_threshold)
    warned = (not blocked) and (worst_max >= warn_threshold or worst_mean >= warn_threshold)
    verdict = "BLOCK_DUPLICATE_SWAP_REQUIRED" if blocked else ("WARN_NEAR_SIMILAR" if warned else "PASS_UNIQUE")

    return {
        "division": division.upper(),
        "candidate_file": candidate_mp4.name,
        "compared_count_7d": len(ref_list),
        "worst_ref_file": worst_file or "-",
        "max_frame_similarity": worst_max,
        "mean_similarity": worst_mean,
        "blocked": blocked,
        "warned": warned,
        "verdict": verdict,
        "comparisons": comparisons,
    }


def select_non_duplicate_vault_clips(
    division: str,
    candidate_clips: Sequence[Path],
    recent_mp4s: Sequence[Path],
    *,
    count: int = 3,
    block_threshold: float = 0.86,
) -> Tuple[List[Path], List[Dict[str, Any]]]:
    """
    Pre-render clip selector: compares each Flow vault clip's opening/mid frame against recent 7d MP4s
    and picks the most visually distinct clips (automatically swapping out duplicate clips!).
    """
    if not candidate_clips:
        raise ValueError(f"[{division}] No candidate Flow clips available")

    recent_cover_fps: List[Tuple[str, Dict[str, Any]]] = []
    for rmp4 in recent_mp4s:
        try:
            rfp = fingerprint_mp4_3frames(rmp4)
            recent_cover_fps.append((rmp4.name, rfp["frames"]["0.5s_cover"]))
            recent_cover_fps.append((rmp4.name, rfp["frames"]["5.0s_body"]))
        except Exception:
            continue

    scored: List[Tuple[float, Path, Dict[str, Any]]] = []
    for clip in candidate_clips:
        try:
            c_img = extract_frame_rgb_small(clip, 1.0)
            c_fp = fingerprint_image(c_img)
            max_sim = 0.0
            worst_ref = "-"
            for rname, rfp in recent_cover_fps:
                sim = compare_frame_fingerprints(c_fp, rfp)["combined"]
                if sim > max_sim:
                    max_sim = sim
                    worst_ref = rname
            scored.append((max_sim, clip, {"clip": clip.name, "max_sim_vs_7d": max_sim, "worst_ref": worst_ref, "swapped_out": max_sim >= block_threshold}))
        except Exception:
            scored.append((0.5, clip, {"clip": clip.name, "max_sim_vs_7d": 0.5, "worst_ref": "probe_fallback", "swapped_out": False}))

    # Sort ascending by similarity (most visually distinct clips FIRST!)
    scored.sort(key=lambda x: (x[0], x[1].name))
    chosen = [x[1] for x in scored[:count]]
    audit_log = [x[2] for x in scored]
    return chosen, audit_log
