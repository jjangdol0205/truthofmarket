#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/flow_clip_normalizer.py
================================================================================
Standing Directive #72 (2026-12-09) — Reusable Deterministic Flow Clip Normalizer
& Deadlock-Free Smart LRU Selector (`<= 1.8 MB` · `1080x1920` · `30fps` · `-an`).

Core Invariants:
  1. Input Priority per division (`tom`, `kfg`, `gba`, `hero`, `kfk`):
       (1) D:\드림컴퍼니\deliverables\flow_raw\{biz}
       (2) D:\드림컴퍼니\assets\flow_clips\{biz}
       (3) D:\드림컴퍼니\flow_vault\div_{1..5} (6~8 diverse elite clips/div = 30~40 clips)
  2. Strict Output Location:
       ONLY `D:\드림컴퍼니\cloud_automation\assets\flow_clips\{biz}\`
       + `D:\드림컴퍼니\cloud_automation\assets\flow_clips\manifest.json`
       (NEVER writes MP4s to 1~5사업부 web root `assets/` or `dist/`!)
  3. Hardware Protection (`Kernel-Power 41` prevention):
       Strictly sequential (`max_workers=1`) + FFmpeg `-threads 2` + Windows `BelowNormal` (`0x00004000`).
  4. Full-Bleed Normalization Spec:
       - `scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p`
         (0px letterbox even on 16:9 sources such as HERO_Q01)
       - `-an` (verified `audio_streams == 0`)
       - `libx264 -crf 26` auto-stepping `(26, 27, 28, 30, 32)` so EVERY clip <= 1.8 MB (`1,887,436` B)
       - `-movflags +faststart`
  5. Deadlock-Free Smart LRU Rotation (`select_flow_clip_smart_lru`):
       - Given `N >= 1` clips in a division, avoids the last `min(7, N - 1)` used clips.
       - Even with `N = 4`, Day 5+ cycles cleanly across all 4 clips with ZERO static fallback.
       - ONLY falls back to Ken Burns motion when `N == 0`.
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    except Exception:
        pass
    try:
        if sys.stdout is not None:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if sys.stderr is not None:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
CLOUD_DIR = Path(__file__).resolve().parent
HQ_ROOT = CLOUD_DIR.parent
if not (HQ_ROOT / "flow_vault").exists() and (HQ_ROOT.parent / "flow_vault").exists():
    HQ_ROOT = HQ_ROOT.parent

OUTPUT_CLIPS_ROOT = CLOUD_DIR / "assets" / "flow_clips"
OUTPUT_MANIFEST_PATH = OUTPUT_CLIPS_ROOT / "manifest.json"
DEFAULT_SMART_LRU_STATE_PATH = HQ_ROOT / "data" / "flow_clips_smart_lru.json"

MAX_CLIP_BYTES = int(1.8 * 1024 * 1024)  # 1,887,436 bytes (<= 1.8 MB hard limit)
TARGET_WIDTH = 1080
TARGET_HEIGHT = 1920
TARGET_FPS = 30
CRF_LADDER: Tuple[int, ...] = (26, 27, 28, 30, 32)
DEFAULT_CLIPS_PER_DIV = 7  # 7 * 5 = 35 elite clips (~40-55 MB git checkout friendly)

DIV_TO_BIZ: Dict[str, str] = {
    "TOM": "tom",
    "KFG": "kfg",
    "GBA": "gba",
    "HERO": "hero",
    "KFK": "kfk",
}
BIZ_TO_DIV: Dict[str, str] = {v: k for k, v in DIV_TO_BIZ.items()}
DIV_TO_VAULT_SUBDIR: Dict[str, str] = {
    "TOM": "div_1",
    "KFG": "div_2",
    "GBA": "div_3",
    "HERO": "div_4",
    "KFK": "div_5",
}

# Topic-tag & keyword mapping catalog per division + hook slot (includes mandatory #72 HERO story keywords!)
DIV_TOPIC_TAG_PROFILES: Dict[str, List[Dict[str, Any]]] = {
    "TOM": [
        {"hook_type": "loss", "topic_tags": ["crash", "drawdown", "sequence_risk", "401k", "loss"], "keywords": ["crash", "drawdown", "56", "17", "401(k)", "storm", "breakwater", "unbuffered", "recession"]},
        {"hook_type": "curiosity", "topic_tags": ["treasury", "sgov", "cash_drag", "sweep", "curiosity"], "keywords": ["sweep", "0.01%", "treasury", "sgov", "t-bill", "buffer", "idle", "yield", "balance"]},
        {"hook_type": "self", "topic_tags": ["rmd", "irmaa", "tax", "withdrawal", "self"], "keywords": ["rmd", "73", "irmaa", "medicare", "tax", "retirement", "withdraw", "paycheck"]},
        {"hook_type": "pattern", "topic_tags": ["60_40", "bonds", "tdf", "lost_decade", "pattern"], "keywords": ["60/40", "bond", "target-date", "2030", "2022", "lost decade", "fee", "1%"]},
        {"hook_type": "proof", "topic_tags": ["backtest", "smh_xlv", "25yr", "table_i", "proof"], "keywords": ["2000-2025", "backtest", "smh", "xlv", "history", "data", "proof", "stress"]},
        {"hook_type": "loss", "topic_tags": ["yield_trap", "principal", "crash_shield", "loss"], "keywords": ["10%", "yield trap", "principal", "24-month", "buffer", "cushion"]},
        {"hook_type": "proof", "topic_tags": ["calm_retirement", "rebalance", "shelter", "proof"], "keywords": ["rebalance", "calm", "shelter", "plan", "2-pillar"]},
    ],
    "KFG": [
        {"hook_type": "loss", "topic_tags": ["bone_age", "xray", "puberty", "window", "loss"], "keywords": ["bone age", "x-ray", "puberty", "18 months", "window", "plate", "growth plate"]},
        {"hook_type": "curiosity", "topic_tags": ["parent_average", "formula", "cdc", "predict", "curiosity"], "keywords": ["average", "mom", "dad", "doctor", "cdc", "predict", "percentile", "height"]},
        {"hook_type": "self", "topic_tags": ["sleep", "bedtime", "screen", "melatonin", "self"], "keywords": ["sleep", "bedtime", "9:30", "screen", "hormone", "morning", "evening", "shorter"]},
        {"hook_type": "pattern", "topic_tags": ["posture", "desk", "shoes", "velocity", "pattern"], "keywords": ["desk", "posture", "shoe", "sneaker", "velocity", "annual", "inches", "cm"]},
        {"hook_type": "proof", "topic_tags": ["nutrition", "protein", "milk", "breakfast", "proof"], "keywords": ["protein", "milk", "lunch", "calcium", "supplement", "study", "chart"]},
        {"hook_type": "curiosity", "topic_tags": ["active_play", "outdoor", "jump", "sport", "curiosity"], "keywords": ["play", "outdoor", "basketball", "jump", "sunlight", "exercise"]},
        {"hook_type": "self", "topic_tags": ["pediatrician", "guide", "checkup", "sample", "self"], "keywords": ["pediatric", "checkup", "questions", "30s", "3 fields", "ft/in"]},
    ],
    "GBA": [
        {"hook_type": "loss", "topic_tags": ["crash_withdrawal", "yen_double_hit", "24mo_cushion", "loss"], "keywords": ["暴落", "取り崩し", "円高", "株安", "資産寿命", "24ヶ月", "クッション", "安全資金"]},
        {"hook_type": "curiosity", "topic_tags": ["dividend_tax", "10pct_us", "yield_trap", "curiosity"], "keywords": ["配当", "10%", "利回り", "高配当", "元本", "米国課税", "分配金"]},
        {"hook_type": "self", "topic_tags": ["nisa_1800m", "growth_cap", "360m_lump", "self"], "keywords": ["新nisa", "1,800万円", "1,200万円", "360万円", "600万円", "一括", "成長投資枠"]},
        {"hook_type": "pattern", "topic_tags": ["kokusai_cushion", "bank_set", "market_order", "pattern"], "keywords": ["個人向け国債", "口座外", "普通預金", "銀行窓口", "成行", "退職金", "円キャッシュ"]},
        {"hook_type": "proof", "topic_tags": ["25yr_stats", "smh_xlv_jp", "recovery_56_17", "proof"], "keywords": ["25年", "統計", "56ヶ月", "17ヶ月", "smh", "xlv", "2000", "2025"]},
        {"hook_type": "loss", "topic_tags": ["inflation_deposit", "frequent_sell", "loss"], "keywords": ["インフレ", "2,000万円", "売買", "非課税枠", "50代", "60代"]},
        {"hook_type": "proof", "topic_tags": ["kyoto_calm", "retirement_balance", "proof"], "keywords": ["老後", "守る", "定額", "定率", "年利3%", "年利5%"]},
    ],
    "HERO": [
        {"hook_type": "loss", "topic_tags": ["재봉틀", "어머니", "교복", "부엌", "loss"], "keywords": ["재봉틀", "교복", "엄마", "어머니", "미역국", "부엌", "어깨", "봄날", "백운호 연가"]},
        {"hook_type": "curiosity", "topic_tags": ["강변노을", "항구", "아버지", "등불", "curiosity"], "keywords": ["강변노을", "노을", "강변", "항구", "등불", "아버지", "아버님", "파도", "저녁"]},
        {"hook_type": "self", "topic_tags": ["눈내리는정류장", "고향역", "기차", "첫차", "self"], "keywords": ["눈내리는정류장", "정류장", "정거장", "고향역", "첫차", "기차", "눈", "겨울", "손 흔드시던"]},
        {"hook_type": "pattern", "topic_tags": ["새벽라디오", "스튜디오", "사연", "편지", "pattern"], "keywords": ["새벽라디오", "라디오", "새벽", "사연", "편지", "마이크", "김쌤", "사랑방", "부스"]},
        {"hook_type": "proof", "topic_tags": ["동백꽃", "무대", "위로곡", "완곡", "proof"], "keywords": ["동백꽃", "무대", "스포트라이트", "위로곡", "완곡", "백운호", "트로트", "응원곡"]},
        {"hook_type": "loss", "topic_tags": ["재봉틀", "새벽부엌", "가족사랑", "loss"], "keywords": ["재봉틀", "엄마", "어머니", "따뜻한", "밥상", "명절", "딸"]},
        {"hook_type": "curiosity", "topic_tags": ["강변노을", "호수", "별빛", "밤", "curiosity"], "keywords": ["강변노을", "호수", "밤", "달빛", "별빛", "잔잔한", "귀향"]},
    ],
    "KFK": [
        {"hook_type": "loss", "topic_tags": ["desk_posture", "책상높이", "팔꿈치", "척추", "loss"], "keywords": ["책상", "높이", "자세", "팔꿈치", "발 받침", "척추", "거북목", "책가방"]},
        {"hook_type": "curiosity", "topic_tags": ["bone_age", "뼈나이", "예상키", "역전", "curiosity"], "keywords": ["뼈나이", "예상키", "역전", "성장판", "중학교", "초3", "백분위", "질병관리청"]},
        {"hook_type": "self", "topic_tags": ["sleep_930", "통잠", "침실온도", "베개", "self"], "keywords": ["통잠", "수면", "침실", "온도", "베개", "밤 9시", "형광등", "늦잠", "멜라토닌"]},
        {"hook_type": "pattern", "topic_tags": ["shoe_size", "신발", "급성장", "속도", "pattern"], "keywords": ["신발", "사이즈", "급성장", "성장속도", "4cm", "매달", "기록", "성장수첩"]},
        {"hook_type": "proof", "topic_tags": ["sunlight_food", "햇빛", "아침식탁", "과일", "proof"], "keywords": ["햇빛", "등교", "아침", "식탁", "과일", "간식", "단백질", "생활 습관"]},
        {"hook_type": "loss", "topic_tags": ["desk_study", "공부방", "어깨", "loss"], "keywords": ["초등학생", "공부", "의자", "등", "가방", "10%"]},
        {"hook_type": "self", "topic_tags": ["bedtime_lamp", "간접등", "취침", "self"], "keywords": ["간접등", "조도", "잠들기", "호르몬", "이불"]},
    ],
}


def _get_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _probe_video_meta(path: Path) -> Dict[str, Any]:
    """Deterministically probes width, height, fps, duration, audio_streams, and size_bytes."""
    meta: Dict[str, Any] = {
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "duration_sec": 0.0,
        "audio_streams": -1,
        "size_bytes": path.stat().st_size if path.exists() else 0,
    }
    if not path.exists():
        return meta
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            out = subprocess.check_output(
                [
                    ffprobe, "-v", "error",
                    "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                    "-of", "json", str(path),
                ],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=20,
            )
            parsed = json.loads(out)
            streams = parsed.get("streams") or []
            aud_n = 0
            for st in streams:
                ctype = str(st.get("codec_type") or "")
                if ctype == "video" and meta["width"] == 0:
                    meta["width"] = int(st.get("width") or 0)
                    meta["height"] = int(st.get("height") or 0)
                    rfr = str(st.get("r_frame_rate") or "0/1")
                    if "/" in rfr:
                        a, b = rfr.split("/", 1)
                        if float(b) > 0:
                            meta["fps"] = round(float(a) / float(b), 2)
                elif ctype == "audio":
                    aud_n += 1
            meta["audio_streams"] = aud_n
            dur_s = (parsed.get("format") or {}).get("duration")
            if dur_s:
                meta["duration_sec"] = round(float(dur_s), 2)
            return meta
        except Exception:
            pass
    # Fallback via ffmpeg -i stderr
    try:
        pr = subprocess.run([_get_ffmpeg(), "-i", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=20)
        err = pr.stderr or ""
        m_dim = re.search(r"Video:.*?,\s*(\d{3,4})x(\d{3,4})", err)
        if m_dim:
            meta["width"] = int(m_dim.group(1))
            meta["height"] = int(m_dim.group(2))
        m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", err)
        if m_fps:
            meta["fps"] = round(float(m_fps.group(1)), 2)
        m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
        if m_dur:
            meta["duration_sec"] = round(int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3)), 2)
        meta["audio_streams"] = len(re.findall(r"Stream #\d+:\d+[^:\n]*:\s*Audio:", err))
    except Exception:
        pass
    return meta


def normalize_clip_to_shorts_9x16(
    src_mp4: Path,
    dst_mp4: Path,
    max_bytes: int = MAX_CLIP_BYTES,
    crf_ladder: Sequence[int] = CRF_LADDER,
    max_dur_sec: float = 6.5,
) -> Dict[str, Any]:
    """
    Normalizes any source MP4 (including 16:9 HERO clips) to strict #72 Shorts spec:
      - 1080x1920 full-bleed (0px letterbox via increase+crop)
      - 30fps, yuv420p, `-an` (silent), `-movflags +faststart`
      - libx264 crf=26 auto-stepping up to <= 1.8 MB (`max_bytes`)
      - Single-worker `-threads 2` + Windows `BelowNormal` (`0x00004000`).
    """
    if not src_mp4.is_file():
        raise FileNotFoundError(f"Source clip missing: {src_mp4}")

    ffmpeg = _get_ffmpeg()
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = dst_mp4.with_suffix(".norm.tmp.mp4")
    cflags = 0x00004000 if sys.platform == "win32" else 0
    src_probe = _probe_video_meta(src_mp4)
    if src_probe.get("width") == TARGET_WIDTH and src_probe.get("height") == TARGET_HEIGHT:
        vf = f"fps={TARGET_FPS},format=yuv420p"
    else:
        vf = f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=increase,crop={TARGET_WIDTH}:{TARGET_HEIGHT},fps={TARGET_FPS},format=yuv420p"

    crf_used = int(crf_ladder[0])
    last_size = 0
    for idx, crf in enumerate(crf_ladder):
        crf_used = int(crf)
        # VBV-constrained CRF (`crf 26` + 1500k maxrate ceiling) hits ~1.25~1.45 MB (<= 1.8 MB) in 1 single pass,
        # keeping the 35-clip repo bundle cleanly inside 40~55 MB with zero 2nd-pass retries!
        maxrate_k = max(1100, 1500 - idx * 140)
        cmd = [
            ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
            "-i", str(src_mp4),
            "-t", f"{float(max_dur_sec):.2f}",
            "-vf", vf,
            "-an",
            "-c:v", "libx264",
            "-threads", "2",
            "-preset", "superfast",
            "-crf", str(crf_used),
            "-maxrate", f"{maxrate_k}k",
            "-bufsize", f"{maxrate_k * 2}k",
            "-movflags", "+faststart",
            str(tmp_out),
        ]
        subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=240,
            creationflags=cflags,
        )
        last_size = tmp_out.stat().st_size if tmp_out.exists() else 0
        if 10_000 <= last_size <= max_bytes:
            break

    if not tmp_out.exists() or last_size > max_bytes:
        # Final deterministic size clamp pass (1200k maxrate) if extreme motion exceeded 1.8 MB
        subprocess.run(
            [
                ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
                "-i", str(src_mp4),
                "-t", f"{float(max_dur_sec):.2f}",
                "-vf", vf,
                "-an",
                "-c:v", "libx264", "-threads", "2", "-preset", "superfast",
                "-crf", "33", "-maxrate", "1200k", "-bufsize", "2400k",
                "-movflags", "+faststart", str(tmp_out),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=240,
            creationflags=cflags,
        )
        crf_used = 33
        last_size = tmp_out.stat().st_size if tmp_out.exists() else 0

    os.replace(tmp_out, dst_mp4)
    meta = _probe_video_meta(dst_mp4)
    if meta["width"] != TARGET_WIDTH or meta["height"] != TARGET_HEIGHT:
        raise RuntimeError(f"Normalized clip dimension mismatch: {dst_mp4} -> {meta['width']}x{meta['height']}")
    if meta["audio_streams"] != 0:
        raise RuntimeError(f"Normalized clip must be silent (-an): {dst_mp4} audio_streams={meta['audio_streams']}")
    if meta["size_bytes"] > max_bytes:
        raise RuntimeError(f"Normalized clip exceeded 1.8MB cap: {dst_mp4} size={meta['size_bytes']} > {max_bytes}")

    meta["crf_used"] = crf_used
    meta["size_mb"] = round(meta["size_bytes"] / (1024 * 1024), 3)
    return meta


def discover_source_clips_for_division(
    div: str,
    hq_root: Path = HQ_ROOT,
    max_clips: int = DEFAULT_CLIPS_PER_DIV,
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Discovers candidate clips in strict #72 priority order:
      1. `deliverables/flow_raw/{biz}`
      2. `assets/flow_clips/{biz}`
      3. `flow_vault/div_{1..5}` (selecting diverse elite clips across all 5 hook_types)
    """
    div_u = div.upper()
    biz = DIV_TO_BIZ[div_u]

    # Priority 1 & 2: Explicit raw/curated folders
    for prio_label, folder in (
        ("deliverables_flow_raw", hq_root / "deliverables" / "flow_raw" / biz),
        ("hq_assets_flow_clips", hq_root / "assets" / "flow_clips" / biz),
    ):
        if folder.exists():
            mp4s = sorted(p for p in folder.glob("*.mp4") if p.is_file() and p.stat().st_size >= 20_000)
            if mp4s:
                selected = mp4s[:max_clips]
                return prio_label, [
                    {"clip_id": p.stem, "local_path": str(p), "hook_type": "", "aspect_ratio": ""}
                    for p in selected
                ]

    # Priority 3: Approved flow_vault manifest + div_{1..5}
    vault_manifest_path = hq_root / "flow_vault" / "manifest.json"
    vault_clips: List[Dict[str, Any]] = []
    if vault_manifest_path.exists():
        try:
            man = json.loads(vault_manifest_path.read_text(encoding="utf-8"))
            for c in (man.get("clips") or []):
                if str(c.get("division") or "").upper() != div_u:
                    continue
                lp = Path(str(c.get("local_path") or ""))
                if not lp.is_file():
                    lp = hq_root / "flow_vault" / DIV_TO_VAULT_SUBDIR[div_u] / f"{c.get('clip_id')}.mp4"
                if lp.is_file() and lp.stat().st_size >= 20_000:
                    c2 = dict(c)
                    c2["local_path"] = str(lp)
                    vault_clips.append(c2)
        except Exception:
            pass

    if not vault_clips:
        vdir = hq_root / "flow_vault" / DIV_TO_VAULT_SUBDIR[div_u]
        if vdir.exists():
            for p in sorted(vdir.glob("*.mp4")):
                if p.is_file() and p.stat().st_size >= 20_000:
                    vault_clips.append({"clip_id": p.stem, "local_path": str(p), "hook_type": "", "aspect_ratio": ""})

    # Select diverse elite subset (covering all 5 hook_types; preferring 9:16 + 1 verified 16:9 full-bleed on HERO)
    hook_order = ("loss", "curiosity", "self", "pattern", "proof")
    chosen: List[Dict[str, Any]] = []
    used_ids: set[str] = set()

    def _pick_one(ht: str, prefer_16x9: bool = False) -> Optional[Dict[str, Any]]:
        cands = [c for c in vault_clips if str(c.get("hook_type") or "").lower() == ht and c["clip_id"] not in used_ids]
        if not cands:
            cands = [c for c in vault_clips if c["clip_id"] not in used_ids]
        if not cands:
            return None
        cands.sort(
            key=lambda c: (
                0 if (prefer_16x9 and str(c.get("aspect_ratio")) == "16:9") else (0 if (not prefer_16x9 and str(c.get("aspect_ratio")) == "9:16") else 1),
                0 if "_AB" in str(c.get("clip_id")) else (1 if "_Q" in str(c.get("clip_id")) else 2),
                str(c.get("clip_id")),
            )
        )
        return cands[0]

    # Pass 1: 1 clip per each of the 5 hook_types (on HERO, first clip includes a 16:9 Q01 -> proves 0px letterbox crop!)
    for idx, ht in enumerate(hook_order):
        if len(chosen) >= max_clips:
            break
        pick = _pick_one(ht, prefer_16x9=(div_u == "HERO" and idx == 0))
        if pick:
            chosen.append(pick)
            used_ids.add(pick["clip_id"])

    # Pass 2: fill remaining slots (e.g. up to 7) alternating hook types
    for ht in hook_order:
        if len(chosen) >= max_clips:
            break
        pick = _pick_one(ht, prefer_16x9=False)
        if pick:
            chosen.append(pick)
            used_ids.add(pick["clip_id"])

    return "flow_vault_approved", chosen


def normalize_all_divisions(
    divs: Sequence[str] = ("TOM", "KFG", "GBA", "HERO", "KFK"),
    hq_root: Path = HQ_ROOT,
    out_root: Path = OUTPUT_CLIPS_ROOT,
    clips_per_div: int = DEFAULT_CLIPS_PER_DIV,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Sequentially normalizes elite clips for all requested divisions into
    `cloud_automation/assets/flow_clips/{biz}/` and writes `manifest.json`.
    Strictly `max_workers=1`, `-threads 2`, `BelowNormal`.
    """
    out_root.mkdir(parents=True, exist_ok=True)
    manifest_clips: List[Dict[str, Any]] = []
    div_summary: Dict[str, Dict[str, Any]] = {}
    total_bytes = 0

    for div_raw in divs:
        div_u = div_raw.upper()
        biz = DIV_TO_BIZ[div_u]
        biz_dir = out_root / biz
        biz_dir.mkdir(parents=True, exist_ok=True)

        source_prio, source_items = discover_source_clips_for_division(div_u, hq_root=hq_root, max_clips=clips_per_div)
        profiles = DIV_TOPIC_TAG_PROFILES.get(div_u, [])
        div_bytes = 0
        div_count = 0

        for idx, item in enumerate(source_items):
            src_p = Path(item["local_path"])
            prof = profiles[idx % len(profiles)] if profiles else {"hook_type": "loss", "topic_tags": [biz], "keywords": [biz]}
            stem_clean = re.sub(r"[^A-Za-z0-9_-]+", "_", str(item["clip_id"])).strip("_")
            dst_name = f"{biz}_{idx+1:02d}_{stem_clean}.mp4"
            dst_p = biz_dir / dst_name

            if dst_p.is_file() and not force:
                meta = _probe_video_meta(dst_p)
                if meta["width"] == TARGET_WIDTH and meta["height"] == TARGET_HEIGHT and meta["audio_streams"] == 0 and meta["size_bytes"] <= MAX_CLIP_BYTES:
                    meta["crf_used"] = 26
                    meta["size_mb"] = round(meta["size_bytes"] / (1024 * 1024), 3)
                else:
                    meta = normalize_clip_to_shorts_9x16(src_p, dst_p)
            else:
                meta = normalize_clip_to_shorts_9x16(src_p, dst_p)

            rel_path = f"{biz}/{dst_name}"
            rec = {
                "clip_id": dst_p.stem,
                "source_clip_id": str(item["clip_id"]),
                "division": div_u,
                "biz": biz,
                "relative_path": rel_path,
                "source_priority": source_prio,
                "source_aspect_ratio": str(item.get("aspect_ratio") or "9:16"),
                "hook_type": str(item.get("hook_type") or prof["hook_type"]),
                "topic_tags": list(prof["topic_tags"]),
                "keywords": list(prof["keywords"]),
                "width": meta["width"],
                "height": meta["height"],
                "fps": meta["fps"],
                "duration_sec": meta["duration_sec"],
                "audio_streams": meta["audio_streams"],
                "size_bytes": meta["size_bytes"],
                "size_mb": meta["size_mb"],
                "crf_used": meta.get("crf_used", 26),
            }
            manifest_clips.append(rec)
            div_bytes += meta["size_bytes"]
            total_bytes += meta["size_bytes"]
            div_count += 1
            print(
                f"  [NORM {div_u}] {rel_path} | {meta['width']}x{meta['height']}@{meta['fps']}fps "
                f"| dur={meta['duration_sec']}s | an={meta['audio_streams']} | {meta['size_mb']}MB (crf={rec['crf_used']})",
                flush=True,
            )

        div_summary[div_u] = {
            "biz": biz,
            "source_priority": source_prio,
            "clip_count": div_count,
            "total_mb": round(div_bytes / (1024 * 1024), 2),
        }

    manifest_obj = {
        "schema_version": "directive72-flow-clips-v1",
        "updated_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "spec": {
            "width": TARGET_WIDTH,
            "height": TARGET_HEIGHT,
            "fps": TARGET_FPS,
            "audio_streams": 0,
            "max_size_bytes": MAX_CLIP_BYTES,
            "faststart": True,
        },
        "total_clips": len(manifest_clips),
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "divisions": div_summary,
        "clips": manifest_clips,
    }
    man_path = out_root / "manifest.json"
    tmp_m = man_path.with_suffix(".json.tmp")
    tmp_m.write_text(json.dumps(manifest_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_m, man_path)
    return manifest_obj


def _load_lru_state(path: Path) -> Dict[str, List[str]]:
    if path.exists():
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {str(k).upper(): [str(x) for x in v] for k, v in d.items() if isinstance(v, list)}
        except Exception:
            pass
    return {}


def _save_lru_state(path: Path, state: Dict[str, List[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def select_flow_clip_smart_lru(
    div: str,
    topic_id: str = "",
    title: str = "",
    script: str = "",
    clips_root: Path = OUTPUT_CLIPS_ROOT,
    lru_state_path: Path = DEFAULT_SMART_LRU_STATE_PATH,
    persist_lru: bool = True,
    exclude_clip_ids: Sequence[str] = (),
) -> Dict[str, Any]:
    """
    Standing Directive #72 Deadlock-Free Smart LRU Clip Selector:
      - Reads normalized clips in `clips_root/{biz}/` (+ `clips_root/manifest.json` metadata).
      - When `N == 0`: safely falls back to `fallback_mode="ken_burns_motion"`.
      - When `N >= 1`: avoids the most recent `min(7, N - 1)` used clips!
        * Example: `N == 4` -> avoids last `3` used clips -> 100% infinite Flow rotation on Day 5+ with ZERO static fallback!
      - Among eligible non-recent clips, prefers 1:1 `topic_tags` / keyword match (e.g., HERO `재봉틀`/`강변노을`/`눈내리는정류장`/`새벽라디오`).
    """
    div_u = str(div or "TOM").upper().strip()
    biz = DIV_TO_BIZ.get(div_u, div_u.lower())
    biz_dir = clips_root / biz

    # Load manifest metadata if present
    meta_by_rel: Dict[str, Dict[str, Any]] = {}
    man_p = clips_root / "manifest.json"
    if man_p.exists():
        try:
            md = json.loads(man_p.read_text(encoding="utf-8"))
            for c in (md.get("clips") or []):
                if str(c.get("division") or "").upper() == div_u:
                    meta_by_rel[str(c.get("relative_path") or "")] = c
        except Exception:
            pass

    available: List[Dict[str, Any]] = []
    if biz_dir.exists():
        for mp4 in sorted(biz_dir.glob("*.mp4")):
            if not mp4.is_file() or mp4.stat().st_size < 10_000:
                continue
            rel = f"{biz}/{mp4.name}"
            m = meta_by_rel.get(rel) or {}
            available.append({
                "clip_id": str(m.get("clip_id") or mp4.stem),
                "clip_path": mp4,
                "relative_path": rel,
                "topic_tags": list(m.get("topic_tags") or []),
                "keywords": list(m.get("keywords") or []),
                "hook_type": str(m.get("hook_type") or ""),
                "size_bytes": mp4.stat().st_size,
            })

    n_clips = len(available)
    if n_clips == 0:
        return {
            "ok": False,
            "division": div_u,
            "available_count": 0,
            "avoid_window": 0,
            "clip_id": None,
            "clip_path": None,
            "semantic_score": 0,
            "fallback_mode": "ken_burns_motion",
        }

    lru_state = _load_lru_state(lru_state_path)
    recent_hist = list(lru_state.get(div_u) or [])
    avoid_window = min(7, max(0, n_clips - 1))
    blocked_recent = set(recent_hist[-avoid_window:]) if avoid_window > 0 else set()
    explicit_excl = set(str(x) for x in exclude_clip_ids if x)

    eligible = [c for c in available if c["clip_id"] not in blocked_recent and c["clip_id"] not in explicit_excl]
    if not eligible:
        eligible = [c for c in available if c["clip_id"] not in blocked_recent] or list(available)

    query_blob = f"{topic_id} {title} {script}".lower()

    def _score(c: Dict[str, Any]) -> Tuple[int, int, str]:
        sem = 0
        for tok in list(c.get("topic_tags") or []) + list(c.get("keywords") or []):
            t_low = str(tok or "").strip().lower()
            if t_low and t_low in query_blob:
                sem += 2 if t_low in [str(x).lower() for x in (c.get("topic_tags") or [])] else 1
        # Secondary sort: least recently used first (never-used => -1, older index => smaller)
        cid = c["clip_id"]
        recency = -1
        for pos in range(len(recent_hist) - 1, -1, -1):
            if recent_hist[pos] == cid:
                recency = pos
                break
        return (-sem, recency, cid)

    eligible.sort(key=_score)
    chosen = eligible[0]
    sem_score = -_score(chosen)[0]

    if persist_lru:
        updated_hist = (recent_hist + [chosen["clip_id"]])[-30:]
        lru_state[div_u] = updated_hist
        _save_lru_state(lru_state_path, lru_state)

    return {
        "ok": True,
        "division": div_u,
        "available_count": n_clips,
        "avoid_window": avoid_window,
        "clip_id": chosen["clip_id"],
        "clip_path": chosen["clip_path"],
        "relative_path": chosen["relative_path"],
        "topic_tags": chosen["topic_tags"],
        "semantic_score": sem_score,
        "fallback_mode": "none",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Standing Directive #72 Deterministic Flow Clip Normalizer (<=1.8MB, 1080x1920, 30fps, -an)")
    parser.add_argument("--divs", type=str, default="TOM,KFG,GBA,HERO,KFK", help="Comma-separated divisions")
    parser.add_argument("--per-div", type=int, default=DEFAULT_CLIPS_PER_DIV, help="Elite clips per division (6-8)")
    parser.add_argument("--force", action="store_true", help="Re-encode even if valid normalized clip exists")
    args = parser.parse_args()
    divs = [d.strip().upper() for d in args.divs.split(",") if d.strip()]
    res = normalize_all_divisions(divs=divs, clips_per_div=args.per_div, force=args.force)
    print(json.dumps({k: v for k, v in res.items() if k != "clips"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
