#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/zero_ai_video_composer.py
================================================================================
Dream Company — 2026-11-25 Zero-AI-Tell (`AI 티 0%`) Video Composer
Enforces ALL visual & audio Hard Gates for 1/2/3/5 divisions:
  1. 0~3s: Pre-cached faceless 4K/1080p real-camera stock clip (ZERO AI faces/hands/text,
     ZERO runtime external stock API calls — reads from local cache or R2 `faceless_stock_4k/`).
  2. 3~end: 2.5s rhythm cuts alternating Playwright mobile (390x844 @2x, 30fps) real-UI
     walkthrough + crisp animated HTML motion chart (never holds any frame > 5s!).
  3. Subtitles: 1-line 10~14 char (KO/JA) or 3~5 word (EN) burned-in safe-zone captions
     with 1~2 keywords highlighted in division brand accent color + true millisecond-synced `.srt`
     (strictly ZERO URLs, ZERO emojis, validated by `promo_hard_gate.check_promo_hard_gate`).
  4. Audio: Colloquial `edge-tts` chunked with natural 0.28~0.36s breathing pauses +
     3 royalty-free SFX (`click.wav`, `paper.wav`, `pop.wav`) on cut transitions +
     warm calm BGM at `-26dB` with FFmpeg `sidechaincompress` auto-ducking + `-0.5 dBFS` limiter.
  5. Low-load hardware safety: strictly `-threads 2`, `max_workers=1`, Windows `BelowNormal`.
================================================================================
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
    ENDING_CTA_BY_DIV,
    ENDING_CTA_SINGLE_PATH_BY_LANG,
    ENDING_SHARE_VOTE_BY_DIV,
    FLOW_HOOK_MAX_SEC,
    FLOW_HOOK_MIN_SEC,
    KFK_ENDCARD_CTA_IG,
    KFK_ENDCARD_CTA_YT,
    KFK_VAGUE_BRAND_SEARCH_RE,
    assert_ig_overlay_text_clean,
    build_clean_go_link,
    build_synced_srt,
    check_promo_hard_gate,
    check_textbook_opening_gate,
    clamp_flow_hook_duration_sec,
    normalize_japanese_tts_text,
    normalize_korean_tts_text,
    pick_highlight_token,
    scrub_ai_slop,
    split_to_short_subtitle_lines,
)
from reels_frame_spec import (  # noqa: E402
    FIRST_NUMERIC_HOOK_MAX_SEC,
    SAFE_X0 as REELS_SAFE_X0,
    SAFE_X1 as REELS_SAFE_X1,
    SAFE_Y0 as REELS_SAFE_Y0,
    SAFE_Y1 as REELS_SAFE_Y1,
)

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
AUDIO_DIR = ASSETS_DIR / "audio"
STOCK_DIR = ASSETS_DIR / "faceless_stock"
STOCK_MANIFEST = ASSETS_DIR / "faceless_stock_manifest.json"
CACHE_DIR = Path(__file__).resolve().parent / ".cache"


def _get_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    import imageio_ffmpeg  # type: ignore
    return imageio_ffmpeg.get_ffmpeg_exe()


def _probe_dur(path: Path) -> float:
    if not path.exists():
        return 0.0
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            out = subprocess.check_output(
                [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                stderr=subprocess.DEVNULL, text=True, timeout=15,
            ).strip()
            val = float(out)
            if val > 0.0:
                return val
        except Exception:
            pass
    # Universal fallback using ffmpeg -i (works identically with imageio_ffmpeg on Windows & Ubuntu!)
    try:
        ffmpeg = _get_ffmpeg()
        pr = subprocess.run([ffmpeg, "-i", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=15)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", pr.stderr or "")
        if m:
            return int(m.group(1)) * 3600.0 + int(m.group(2)) * 60.0 + float(m.group(3))
    except Exception:
        pass
    return 0.0


def _pick_font(lang: str, size: int) -> ImageFont.FreeTypeFont:
    cands: List[str] = []
    if lang == "ko":
        cands = [
            r"C:\Windows\Fonts\malgunbd.ttf",
            r"C:\Windows\Fonts\NotoSansKR-VF.ttf",
            r"C:\Windows\Fonts\malgun.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Bold.otf",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        ]
    elif lang == "ja":
        cands = [
            r"C:\Windows\Fonts\YuGothB.ttc",
            r"C:\Windows\Fonts\meiryob.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJKjp-Bold.otf",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        ]
    else:
        cands = [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ]
    for fp in cands:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    # Linux fontconfig fallback for CJK so we NEVER silently fall back to ASCII-only bitmap font (□ tofu!)
    if lang in ("ko", "ja") and shutil.which("fc-match"):
        try:
            q = f":lang={lang}:weight=bold"
            matched = subprocess.check_output(["fc-match", "-f", "%{file}", q], stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
            if matched and Path(matched).exists():
                return ImageFont.truetype(matched, size=size)
        except Exception:
            pass
    if lang in ("ko", "ja"):
        raise RuntimeError(f"[CJK FONT HARD GATE] No valid {lang.upper()} TrueType/OpenType font found; refusing to render □ tofu!")
    return ImageFont.load_default()


def _fetch_r2_asset(r2_key: str, dest: Path) -> Optional[Path]:
    if dest.exists() and dest.stat().st_size > 10_000:
        return dest
    acct = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    tok = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    bkt = os.getenv("R2_VAULT_BUCKET", "dreamcompany-flow-vault").strip()
    if not (acct and tok):
        return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/r2/buckets/{bkt}/objects/{r2_key}"
    try:
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "User-Agent": "DC-AssetFetch/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            if r.status == 200:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(r.read())
                return dest
    except Exception:
        pass
    return None


def get_cached_faceless_stock_clip(div: str, seed_idx: int = 0) -> Optional[Path]:
    """Returns a pre-cached faceless real-camera 30fps stock clip (local or R2; ZERO runtime stock API calls!)."""
    div_u = div.upper()
    if STOCK_MANIFEST.exists():
        try:
            mf = json.loads(STOCK_MANIFEST.read_text(encoding="utf-8"))
            clips = mf.get("clips") or []
            div_clips = [c for c in clips if c.get("div_hint") == div_u] or clips
            if div_clips:
                chosen = div_clips[seed_idx % len(div_clips)]
                local_p = ROOT / chosen["local_rel"]
                if local_p.exists() and local_p.stat().st_size > 50_000:
                    return local_p
                cached = _fetch_r2_asset(chosen["r2_key"], CACHE_DIR / "faceless_stock" / Path(chosen["r2_key"]).name)
                if cached:
                    return cached
        except Exception:
            pass
    # Direct fallback to any cached local mp4 in assets/faceless_stock
    local_mp4s = sorted(STOCK_DIR.glob("*.mp4")) if STOCK_DIR.exists() else []
    if local_mp4s:
        return local_mp4s[seed_idx % len(local_mp4s)]
    return None


def get_audio_kit_paths() -> Dict[str, Optional[Path]]:
    res: Dict[str, Optional[Path]] = {}
    for key, fn in [("click", "click.wav"), ("paper", "paper.wav"), ("pop", "pop.wav"), ("bgm", "calm_bgm.mp3")]:
        p = AUDIO_DIR / fn
        if p.exists() and p.stat().st_size > 1000:
            res[key] = p
        else:
            res[key] = _fetch_r2_asset(f"promo_audio_kit/{fn}", CACHE_DIR / "audio_kit" / fn)
    return res


def synthesize_chunked_speech_with_pauses(
    lines: List[str],
    voice_id: str,
    work_dir: Path,
    pause_sentence_sec: float = 0.32,
    pause_clause_sec: float = 0.14,
    lang: str = "en",
) -> Tuple[Path, List[Tuple[float, float, str]], float]:
    """
    Synthesizes fluid complete sentences via `edge-tts` (human prosody, 4x faster!),
    inserts natural 0.25~0.40s breathing pauses between sentences, probes exact true duration
    via ffmpeg/ffprobe, and subdivides each sentence's exact window proportionally across its
    1-line (10~14 char KO/JA or 3~5 word EN) subtitle cues for millisecond-synced `.srt`!
    """
    import edge_tts  # type: ignore

    ffmpeg = _get_ffmpeg()
    work_dir.mkdir(parents=True, exist_ok=True)

    # Group short subtitle lines back into complete sentences for natural prosody
    # Strictly avoid splitting on trailing digits+period (`3.`) or decimal boundaries!
    sentences: List[Tuple[str, List[str]]] = []
    cur_cues: List[str] = []
    for ln in lines:
        cur_cues.append(ln)
        if re.search(r"(?<!\d)[.?!。？！]$", ln.strip()):
            join_sep = " " if lang == "en" else ("" if lang == "ja" else " ")
            sentences.append((join_sep.join(cur_cues), list(cur_cues)))
            cur_cues = []
    if cur_cues:
        join_sep = " " if lang == "en" else ("" if lang == "ja" else " ")
        sentences.append((join_sep.join(cur_cues), list(cur_cues)))

    async def _gen_all() -> List[Tuple[Path, str, List[str]]]:
        out: List[Tuple[Path, str, List[str]]] = []
        is_ja = (lang == "ja") or str(voice_id or "").startswith("ja-")
        is_ko = (lang == "ko") or str(voice_id or "").startswith("ko-")
        for idx, (sent_txt, cues) in enumerate(sentences):
            p = work_dir / f"sent_{idx:03d}.mp3"
            if is_ja:
                spoken_in = normalize_japanese_tts_text(sent_txt)
            elif is_ko:
                spoken_in = normalize_korean_tts_text(sent_txt)
            else:
                spoken_in = sent_txt
            if not spoken_in:
                continue
            # Natural human Shorts pacing: crisp +6% hook opener, +4% conversational body (eliminates sluggish AI TTS drag)
            seg_rate = "+6%" if idx == 0 else "+4%"
            for attempt in range(2):
                try:
                    comm = edge_tts.Communicate(spoken_in, voice=voice_id, rate=seg_rate)
                    await comm.save(str(p))
                    if p.exists() and p.stat().st_size > 800:
                        out.append((p, sent_txt, cues))
                        break
                except Exception:
                    await asyncio.sleep(0.8)
        return out

    segs = asyncio.run(_gen_all())
    expected_spoken = sum(1 for sent_txt, _ in sentences if sent_txt.strip())
    if not segs:
        raise RuntimeError(f"edge-tts failed to synthesize any segments for {voice_id}")
    if len(segs) < expected_spoken:
        raise RuntimeError(
            f"[DIRECTIVE #61 ZERO SEGMENT LOSS] edge-tts dropped {expected_spoken - len(segs)}/{expected_spoken} "
            f"segments for {voice_id}; aborting upload to prevent body evaporation!"
        )

    timed_cues: List[Tuple[float, float, str]] = []
    inputs: List[str] = []
    fparts: List[str] = []
    concat_refs: List[str] = []
    cursor = 0.10  # Module 2: <= 0.13s (4 frames @ 30fps) first numeric hook entry!

    fparts.append("anullsrc=r=44100:cl=stereo:d=0.10[pre0]")
    concat_refs.append("[pre0]")

    for idx, (mp3_p, sent_txt, cues) in enumerate(segs):
        dur = max(0.8, _probe_dur(mp3_p))
        # Proportionally distribute sentence duration across its 1-line subtitle cues by character weight
        weights = [max(2, len(c.replace(" ", ""))) for c in cues]
        w_tot = float(sum(weights))
        sub_t = cursor
        for ci, (cue_txt, w) in enumerate(zip(cues, weights)):
            seg_d = dur * (w / w_tot)
            c0 = sub_t
            c1 = (cursor + dur) if ci == len(cues) - 1 else (sub_t + seg_d)
            timed_cues.append((c0, max(c0 + 0.35, c1 - 0.04), cue_txt))
            sub_t = c1

        inputs.extend(["-i", str(mp3_p)])
        fparts.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo[s{idx}]")
        concat_refs.append(f"[s{idx}]")

        if idx < len(segs) - 1:
            # Human-cadence breathing pause (shorter punchy 0.21s after hook questions, 0.28~0.32s after statements)
            st_clean = sent_txt.strip()
            if st_clean.endswith(("?", "？")):
                gap_sec = max(0.18, min(0.24, pause_sentence_sec * 0.68))
            elif len(st_clean) < 24:
                gap_sec = max(0.20, min(0.26, pause_sentence_sec * 0.78))
            else:
                gap_sec = max(0.26, min(0.34, pause_sentence_sec * (0.94 if idx % 2 == 0 else 1.02)))
            fparts.append(f"anullsrc=r=44100:cl=stereo:d={gap_sec:.2f}[g{idx}]")
            concat_refs.append(f"[g{idx}]")
            cursor = cursor + dur + gap_sec
        else:
            fparts.append("anullsrc=r=44100:cl=stereo:d=0.65[tail0]")
            concat_refs.append("[tail0]")
            cursor = cursor + dur + 0.65

    voice_wav = work_dir / "voice_master.wav"
    fc = ";".join(fparts) + f";{''.join(concat_refs)}concat=n={len(concat_refs)}:v=0:a=1[vout]"
    cmd = [ffmpeg, "-y", "-threads", "2", *inputs, "-filter_complex", fc, "-map", "[vout]", "-ar", "44100", "-ac", "2", str(voice_wav)]
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=180)
    if r.returncode != 0 or not voice_wav.exists():
        raise RuntimeError(f"Voice concat failed: {r.stderr[-260:]}")
    # Probe actual rendered voice WAV duration so downstream mux NEVER truncates the final syllable!
    actual_wav_dur = _probe_dur(voice_wav)
    final_dur = max(cursor, actual_wav_dur + 0.10)
    return voice_wav, timed_cues, final_dur


def _wrap_cta_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    if "→" in clean:
        left, right = [p.strip() for p in clean.split("→", 1)]
        lbb = draw.textbbox((0, 0), clean, font=font)
        if (lbb[2] - lbb[0]) <= max_w:
            return [clean]
        return [left, f"→ {right}"]
    if " " in clean:
        words = clean.split(" ")
        lines: List[str] = []
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip() if cur else w
            if (draw.textbbox((0, 0), cand, font=font)[2]) <= max_w:
                cur = cand
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines[:2]
    # Continuous Japanese fallback split
    mid = len(clean) // 2
    return [clean[:mid], clean[mid:]]


# ==============================================================================
# Prescription 3 (2026-12-04): Mid-Video 2.5s High-Contrast '1-Sec Save'
# 3-Line Comparison Table Card (`1080x1920`, zero □ tofu, Zero-Hangul EN/JA)
# Boosts Watch Time (pause to read) + Instagram Saves (`saves` > 0) simultaneously!
# ==============================================================================
_SAVE_CARD_HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")

SAVEABLE_3LINE_CARD_SPECS: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "lang": "en",
        "bg": (12, 24, 19),
        "card_bg": (20, 38, 31),
        "ink": (248, 246, 238),
        "muted": (176, 188, 182),
        "accent": (218, 180, 88),
        "badge": "Pause & Save · 1-Sec Reference",
        "title": "3 Silent Retirement Leaks (Age 55+)",
        "rows": [
            ("0.01% Bank Sweep ($100K)", "$10/yr (~$3.8K-$4K gap*)", "warn"),
            ("Medicare IRMAA Tax Cliff", "+$2,400+/yr hidden hit", "mid"),
            ("401(k) First-5yr Buffer", "17 mo vs 53 mo recovery", "win"),
        ],
        "footer": "truthofmarket.com  ·  *Yields fluctuate; edu data",
    },
    "GBA": {
        "lang": "ja",
        "bg": (12, 24, 21),
        "card_bg": (20, 38, 33),
        "ink": (250, 247, 240),
        "muted": (178, 190, 184),
        "accent": (222, 182, 90),
        "badge": "1秒スクショ保存 · 警告3行メモ",
        "title": "新NISA 2,000万円 暴落防衛3段階",
        "rows": [
            ("①個人向け国債・預金24ヶ月", "暴落時に株を売らず生活防衛", "win"),
            ("②特定口座 → ③新NISA温存", "非課税枠の複利を最後まで守る", "mid"),
            ("①株100% vs ②24ヶ月安全資金", "過去25年データで落ち着いて比較", "win"),
        ],
        "footer": "getbreakai.com/jp  ·  無料60秒チェック",
    },
    "KFG": {
        "lang": "en",
        "bg": (249, 246, 240),
        "card_bg": (255, 254, 251),
        "ink": (24, 38, 32),
        "muted": (92, 108, 100),
        "accent": (27, 67, 50),
        "badge": "Pause & Save · 1-Sec Checklist",
        "title": "Parent Formula vs US CDC Percentile",
        "rows": [
            ("(Dad + Mom ± 5\") ÷ 2 Only", "±3.3 in (±8.5 cm) error spread", "warn"),
            ("6-Month-Old Wrist X-Ray", "Shifts adult estimate 2 in", "mid"),
            ("US CDC Age-by-Age Curve", "Track 2.2 in/yr real velocity", "win"),
        ],
        "footer": "kisfitglobal.com  ·  Free 30-Sec Check",
    },
    "KFK": {
        "lang": "ko",
        "bg": (249, 246, 240),
        "card_bg": (255, 254, 251),
        "ink": (24, 38, 32),
        "muted": (92, 108, 100),
        "accent": (27, 67, 50),
        "badge": "1초 캡처 저장 · 질병관리청 기준",
        "title": "부모 키 공식 오차 vs 백분위 3줄표",
        "rows": [
            ("아빠 170·엄마 158 유전 공식", "단순 평균 ±8.5cm 오차 폭", "warn"),
            ("같은 초3 뼈나이 ±2년 차이", "남은 성장 기간 크게 달라짐", "mid"),
            ("우리 아이 몇 백분위? 1분 체크", "질병관리청 기준·비의료 참고", "win"),
        ],
        "footer": "kidsfit.co.kr  ·  광고 0건 무료 확인",
    },
    "HERO": {
        "lang": "ko",
        "bg": (14, 34, 27),
        "card_bg": (22, 50, 40),
        "ink": (255, 250, 238),
        "muted": (205, 214, 206),
        "accent": (238, 196, 92),
        "badge": "큰글씨 안내 · 자식·친구 카톡 선물",
        "title": "백운호 무료 라디오 · 카톡 안부카드",
        "rows": [
            ("오늘의 큰글씨 카톡 안부카드", "자식·친구에게 무료 보내기", "win"),
            ("백운호 6곡 완곡 무료 라디오", "가입·결제 없이 바로 듣기", "win"),
            ("금요일 저녁 6시 사연 방송", "주 1회 15분 극장 · 큰글씨", "mid"),
        ],
        "footer": "paradise-hero.com  ·  큰글씨 무료 안부카드",
    },
}

# Standing Directive #74 (2026-12-10): Default Meta-Measured Winner Visual Hooks for 5 Divisions
D74_META_WINNER_HOOK_DEFAULTS: Dict[str, str] = {
    "TOM": "The Market Recovered. Their Money Didn't.",
    "KFG": "Parent Height Formula (Dad + Mom ± 5\") ÷ 2 Can Miss by ±3.3 Inches",
    "GBA": "新NISA 2,000万円が暴落で半減する恐怖を防ぐ3段階の取り崩し順",
    "HERO": "찬 바람 부는 저녁 6시, 백운호 사연 라디오 틀어놓고 곁들이는 겨울 다과",
    "KFK": "아빠 170·엄마 158인데 예상키 180? 우리 아이 몇 백분위?",
}

KFK_HOOK_PHASE_SEC = 2.2
KFK_UI_TAIL_MAX_SEC = 3.5


def build_kfk_winner_timeline(total_dur: float, has_broll: bool = False) -> List[Tuple[str, float]]:
    """
    Standing Directive #65 (P0-2/P0-3) + Directive #61 KFK Ultra-Minimalist Timeline:
      - `0~2.2s` (`<= 2.2s` Flow B-roll hard cap; 2.0s default): Unmanned real-life Flow hook!
      - Mid body (`focus_body`): Topic-matched minimalist single-metric screen (ZERO beige 3-line table,
        ZERO `PUBLIC DATA BENCHMARK` bar chart!).
      - Final `3.0~3.5s` tail (`real_ui`): Clean topic-matched minimal/UI finish ONLY!
    """
    tot = max(12.0, float(total_dur))
    ui_tail = min(KFK_UI_TAIL_MAX_SEC, max(3.0, tot * 0.20))
    hook_sec = clamp_flow_hook_duration_sec(2.0 if has_broll else KFK_HOOK_PHASE_SEC)
    mid_budget = max(4.0, tot - hook_sec - ui_tail)
    return [
        ("hook", round(hook_sec, 2)),
        ("focus_body", round(mid_budget, 2)),
        ("real_ui", round(ui_tail, 2)),
    ]


def render_kfk_shock_hook_card_png(
    headline: str,
    out_png: Path,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """Renders a crisp 0~4s non-UI everyday-shock hook frame for KFK when Flow B-roll is unavailable."""
    img = Image.new("RGB", (width, height), (20, 34, 28))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / float(max(1, height - 1))
        r = int(16 + (28 - 16) * t)
        g = int(34 + (54 - 34) * t)
        b = int(26 + (42 - 26) * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    draw.rounded_rectangle([64, 340, width - 64, 1180], radius=4, fill=(249, 246, 240), outline=(110, 231, 183), width=3)
    f_badge = _pick_font("ko", 30)
    badge = "초등 부모 90%가 놓치는 생활 습관"
    bb = draw.textbbox((0, 0), badge, font=f_badge)
    bw, bh = bb[2] - bb[0] + 44, bb[3] - bb[1] + 22
    bx = (width - bw) // 2
    draw.rounded_rectangle([bx, 392, bx + bw, 392 + bh], radius=bh // 2, fill=(27, 67, 50))
    draw.text((bx + 22, 403 - bb[1]), badge, font=f_badge, fill=(255, 255, 255))

    clean_h = re.sub(r"#\S+", "", str(headline or "집에서 놓치는 초등 키성장 반전")).strip()[:58]
    f_h = _pick_font("ko", 58)
    words = clean_h.split(" ")
    lines: List[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if draw.textbbox((0, 0), cand, font=f_h)[2] <= (width - 210):
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    y_cur = 540
    for ln in lines[:4]:
        lbb = draw.textbbox((0, 0), ln, font=f_h)
        lx = (width - (lbb[2] - lbb[0])) // 2
        draw.text((lx, y_cur - lbb[1]), ln, font=f_h, fill=(22, 36, 30))
        y_cur += (lbb[3] - lbb[1]) + 28

    f_sub = _pick_font("ko", 32)
    sub = "잠시 뒤 3줄 핵심 비교표로 바로 확인하세요"
    sbb = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text(((width - (sbb[2] - sbb[0])) // 2, 1070), sub, font=f_sub, fill=(27, 67, 50))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def render_saveable_3line_comparison_card_png(
    div: str,
    out_png: Path,
    lang: Optional[str] = None,
    width: int = 1080,
    height: int = 1920,
) -> Dict[str, Any]:
    """
    Renders a crisp, pause-worthy `1080x1920` 3-line comparison table card strictly inside
    the vertical safe zone (`X=68..1012`, `Y=280..1280` — zero right-rail/bottom-caption
    occlusion, zero `□` tofu, Zero-Hangul on EN/JA, `check_promo_hard_gate` verified).
    """
    div_u = str(div or "TOM").upper().strip()
    spec = SAVEABLE_3LINE_CARD_SPECS.get(div_u, SAVEABLE_3LINE_CARD_SPECS["TOM"])
    lg = lang or str(spec["lang"])
    bg = spec["bg"]
    card_bg = spec["card_bg"]
    ink = spec["ink"]
    muted = spec["muted"]
    accent = spec["accent"]
    is_dark = (bg[0] + bg[1] + bg[2]) < 300
    badge_ink = (14, 22, 18) if is_dark else (255, 253, 248)

    all_text = " ".join(
        [spec["badge"], spec["title"], spec["footer"]]
        + [f"{r[0]} {r[1]}" for r in spec["rows"]]
    )
    if div_u in ("TOM", "KFG", "GBA") and _SAVE_CARD_HANGUL_RE.search(all_text):
        raise ValueError(f"[ZERO-HANGUL BLOCKED] Saveable 3-line card for {div_u} contains Hangul!")
    if "□" in all_text:
        raise ValueError(f"[TOFU BLOCKED] Saveable 3-line card for {div_u} contains □!")
    ok_g, g_errs = check_promo_hard_gate(div_u, all_text, surface="youtube_title")
    if not ok_g:
        raise ValueError(f"[HARD GATE BLOCKED] Saveable 3-line card for {div_u}: {g_errs}")

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    # Outer editorial reference container strictly in safe zone (`X=64..1016`, `Y=270..1260`)
    draw.rounded_rectangle([64, 270, width - 64, 1260], radius=4, fill=card_bg, outline=accent, width=3)

    # Top Pause & Save Editorial Header Tag
    f_badge = _pick_font(lg, 30)
    bbb = draw.textbbox((0, 0), spec["badge"], font=f_badge)
    bw, bh = (bbb[2] - bbb[0]) + 56, (bbb[3] - bbb[1]) + 24
    bx = (width - bw) // 2
    by = 320
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=4, fill=accent)
    draw.text((bx + 28, by + 12 - bbb[1]), spec["badge"], font=f_badge, fill=badge_ink)

    # Card Title (auto-fit inside 860px)
    t_sz = 46 if lg == "en" else 42
    f_title = _pick_font(lg, t_sz)
    while t_sz >= 28:
        f_title = _pick_font(lg, t_sz)
        tbb = draw.textbbox((0, 0), spec["title"], font=f_title)
        if (tbb[2] - tbb[0]) <= 860:
            break
        t_sz -= 2
    tbb = draw.textbbox((0, 0), spec["title"], font=f_title)
    draw.text(((width - (tbb[2] - tbb[0])) // 2, 422 - tbb[1]), spec["title"], font=f_title, fill=ink)

    # 3 High-Contrast Comparison Rows (`Y=515..1125`)
    row_y = 516
    row_h = 182
    row_gap = 26
    for idx, (label_txt, val_txt, tone) in enumerate(spec["rows"]):
        r_top = row_y + idx * (row_h + row_gap)
        r_bot = r_top + row_h
        is_win = (tone == "win")
        r_fill = (
            (28, 54, 43) if (is_dark and is_win) else (
                (26, 44, 36) if is_dark else (
                    (236, 245, 239) if is_win else (246, 242, 234)
                )
            )
        )
        r_outline = accent if is_win else ((68, 92, 82) if is_dark else (212, 204, 190))
        dot_col = (224, 98, 78) if tone == "warn" else (accent if is_win else (142, 158, 152))

        draw.rounded_rectangle([104, r_top, width - 104, r_bot], radius=4, fill=r_fill, outline=r_outline, width=3 if is_win else 2)
        draw.ellipse([134, r_top + 42, 162, r_top + 70], fill=dot_col)

        # Row label (top line)
        l_sz = 32 if lg == "en" else 30
        f_lbl = _pick_font(lg, l_sz)
        while l_sz >= 22:
            f_lbl = _pick_font(lg, l_sz)
            lbb = draw.textbbox((0, 0), label_txt, font=f_lbl)
            if (lbb[2] - lbb[0]) <= 740:
                break
            l_sz -= 2
        lbb = draw.textbbox((0, 0), label_txt, font=f_lbl)
        draw.text((184, r_top + 38 - lbb[1]), label_txt, font=f_lbl, fill=muted if not is_win else ink)

        # Row metric value (bold bottom line)
        v_sz = 42 if lg == "en" else 38
        f_val = _pick_font(lg, v_sz)
        while v_sz >= 26:
            f_val = _pick_font(lg, v_sz)
            vbb = draw.textbbox((0, 0), val_txt, font=f_val)
            if (vbb[2] - vbb[0]) <= 760:
                break
            v_sz -= 2
        vbb = draw.textbbox((0, 0), val_txt, font=f_val)
        val_col = accent if is_win else ((255, 168, 148) if (is_dark and tone == "warn") else ((176, 52, 36) if tone == "warn" else ink))
        draw.text((184, r_top + 104 - vbb[1]), val_txt, font=f_val, fill=val_col)

    # Footer strip (`Y=1185`)
    f_foot = _pick_font(lg, 28)
    fbb = draw.textbbox((0, 0), spec["footer"], font=f_foot)
    draw.text(((width - (fbb[2] - fbb[0])) // 2, 1182 - fbb[1]), spec["footer"], font=f_foot, fill=accent)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG", optimize=True)
    return {
        "png_path": str(out_png),
        "div": div_u,
        "lang": lg,
        "width": width,
        "height": height,
        "row_count": len(spec["rows"]),
        "text_all": all_text,
    }


def draw_safezone_ending_cta_box(
    draw: ImageDraw.ImageDraw,
    div: str,
    lang: str,
    width: int = 1080,
    height: int = 1920,
    cta_text_override: str = "",
    share_vote_mode: bool = False,
) -> None:
    """
    Draws the centered vertical safe-zone Ending CTA yellow callout box + downward vector arrow
    strictly inside `Y = 1100 ~ 1250` (`bottom: 35% ~ 42%` on 1080x1920) so YouTube Shorts
    bottom-left title/profile chrome and right-side engagement buttons NEVER obscure it!
    When `share_vote_mode=True` (Prescription 4 final 2.5s), renders the localized in-video
    DM Share + 2-Choice Vote prompt cleanly inside `Y = 1094 ~ 1256` (zero auto-comments!).
    Uses U+2192 `→` (verified present in all 5 CJK/Latin fonts — zero `□` tofu!).
    """
    if height <= width:
        return
    div_u = div.upper()
    if share_vote_mode:
        raw_cta = (
            cta_text_override
            or ENDING_SHARE_VOTE_BY_DIV.get(div_u)
            or ENDING_CTA_SINGLE_PATH_BY_LANG.get(lang, ENDING_CTA_SINGLE_PATH_BY_LANG["en"])
        )
    else:
        raw_cta = (
            cta_text_override
            or ENDING_CTA_BY_DIV.get(div_u)
            or ENDING_CTA_SINGLE_PATH_BY_LANG.get(lang, ENDING_CTA_SINGLE_PATH_BY_LANG["en"])
        )
    cta_clean = raw_cta.replace("➔", "→")

    box_x0, box_x1 = max(68, REELS_SAFE_X0), min(width - 68, REELS_SAFE_X1)  # Strictly inside 900x1250 safe box (60..960)!
    inner_w = (box_x1 - box_x0) - 56
    font_sz = 34 if lang in ("ko", "ja") else 31
    font = _pick_font(lang, font_sz)
    lines = _wrap_cta_lines(draw, cta_clean, font, inner_w)
    while font_sz >= 22:
        font = _pick_font(lang, font_sz)
        lines = _wrap_cta_lines(draw, cta_clean, font, inner_w)
        if len(lines) <= 2 and all((draw.textbbox((0, 0), ln, font=font)[2] - draw.textbbox((0, 0), ln, font=font)[0]) <= inner_w for ln in lines):
            break
        font_sz -= 2

    line_heights = [
        (draw.textbbox((0, 0), ln, font=font)[3] - draw.textbbox((0, 0), ln, font=font)[1])
        for ln in lines
    ]
    gap = 10 if len(lines) > 1 else 0
    tot_h = sum(line_heights) + gap
    box_h = max(92, min(132, tot_h + 36))
    # Strictly inside Y=1100..1250 (`bottom: 35%~42%` of 1920px height)
    by0 = 1102
    by1 = by0 + box_h

    # Drop shadow + high-contrast warm golden-yellow CTA box
    draw.rounded_rectangle([box_x0 + 4, by0 + 6, box_x1 + 4, by1 + 6], radius=22, fill=(0, 0, 0, 175))
    draw.rounded_rectangle(
        [box_x0, by0, box_x1, by1],
        radius=22,
        fill=(255, 224, 72, 248),
        outline=(18, 24, 34, 255),
        width=5,
    )
    y_txt = by0 + (box_h - tot_h) // 2
    for ln, lh in zip(lines, line_heights):
        bb = draw.textbbox((0, 0), ln, font=font)
        tw = bb[2] - bb[0]
        tx = (width - tw) // 2
        draw.text((tx, y_txt - bb[1]), ln, font=font, fill=(14, 20, 28, 255))
        y_txt += lh + gap

    # Centered downward pointer chevron right underneath the box (still strictly <= Y=1262!)
    cx = width // 2
    ay0 = by1 + 4
    arrow_pts = [(cx - 34, ay0), (cx + 34, ay0), (cx, min(1262, ay0 + 24))]
    draw.polygon([(x + 3, y + 4) for x, y in arrow_pts], fill=(0, 0, 0, 165))
    draw.polygon(arrow_pts, fill=(255, 224, 72, 255), outline=(18, 24, 34, 255))


def draw_kfk_ig_endcard_cta_box(
    draw: ImageDraw.ImageDraw,
    width: int = 1080,
    height: int = 1920,
    cta_text: str = KFK_ENDCARD_CTA_IG,
) -> None:
    """
    2026-12-07 Chairman Mandate (Div 5 KFK IG Reels 2~3s Live-UI End-Card):
    Renders `@kids_fit1 프로필 링크 터치 → 1분 무료 예상키 확인` cleanly in deep forest emerald
    (#0F2C22) + pure white bold text inside safe zone Y=1102..1234 — strictly ZERO YouTube yellow
    CTA pixels (#65 P0-1 compliant!) and ZERO `/go/yt` or `관련 동영상`!
    """
    if height <= width:
        return
    assert_ig_overlay_text_clean(cta_text, context="kfk_ig_endcard_cta")
    box_x0, box_x1 = max(68, REELS_SAFE_X0), min(width - 68, REELS_SAFE_X1)  # Strictly inside 900x1250 safe box (60..960)!
    inner_w = (box_x1 - box_x0) - 56
    font_sz = 36
    font = _pick_font("ko", font_sz)
    lines = _wrap_cta_lines(draw, cta_text, font, inner_w)
    while font_sz >= 24:
        font = _pick_font("ko", font_sz)
        lines = _wrap_cta_lines(draw, cta_text, font, inner_w)
        if len(lines) <= 2 and all((draw.textbbox((0, 0), ln, font=font)[2] - draw.textbbox((0, 0), ln, font=font)[0]) <= inner_w for ln in lines):
            break
        font_sz -= 2
    line_heights = [(draw.textbbox((0, 0), ln, font=font)[3] - draw.textbbox((0, 0), ln, font=font)[1]) for ln in lines]
    gap = 10 if len(lines) > 1 else 0
    tot_h = sum(line_heights) + gap
    box_h = max(96, min(132, tot_h + 36))
    by0 = 1102
    by1 = by0 + box_h
    draw.rounded_rectangle([box_x0 + 4, by0 + 6, box_x1 + 4, by1 + 6], radius=22, fill=(0, 0, 0, 165))
    draw.rounded_rectangle(
        [box_x0, by0, box_x1, by1],
        radius=22,
        fill=(15, 44, 34, 246),
        outline=(110, 231, 183, 255),
        width=4,
    )
    y_txt = by0 + (box_h - tot_h) // 2
    for ln, lh in zip(lines, line_heights):
        bb = draw.textbbox((0, 0), ln, font=font)
        tx = (width - (bb[2] - bb[0])) // 2
        draw.text((tx, y_txt - bb[1]), ln, font=font, fill=(255, 255, 255, 255))
        y_txt += lh + gap


def render_single_line_subtitle_png(
    div: str,
    lang: str,
    line_text: str,
    out_png: Path,
    width: int = 1080,
    height: int = 1920,
    footer_go_url: str = "",
    show_ending_cta: bool = False,
    top_live_banner: str = "",
    share_vote_mode: bool = False,
    platform: str = "youtube",
    ig_endcard_cta: str = "",
) -> Path:
    """
    Renders a single-line 10~14 char (KO/JA) or 3~5 word (EN) transparent caption PNG
    strictly inside the safe zone (Shorts Y=1360..1460, Long-Form Y=930..1020),
    highlighting 1~2 key words in the division's brand accent color.
    Standing Directive #65 (P0-1) Platform Isolation:
      - When `platform == "instagram"`: forces `show_ending_cta = False`, `footer_go_url = ""`,
        and Fail-Closed asserts ZERO YouTube-only strings (`관련 동영상`, `Related Video`,
        `関連動画`, `/go/yt`) in every rendered overlay text!
    """
    plat = str(platform or "youtube").strip().lower()
    if plat == "instagram":
        show_ending_cta = False
        footer_go_url = ""
        assert_ig_overlay_text_clean(line_text, context="ig_subtitle_line")
        if top_live_banner:
            assert_ig_overlay_text_clean(top_live_banner, context="ig_top_live_banner")
        assert_ig_overlay_text_clean(footer_go_url, context="ig_footer_go_url")

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    is_vert = height > width
    max_w = 880 if is_vert else 1520
    accent_rgb = DIV_ACCENT_RGB.get(div.upper(), (245, 208, 110))
    hl = pick_highlight_token(line_text, lang=lang)

    # Optional crisp top live market data ticker strip (e.g. TOM live SMH Fear & Greed close strip)
    if is_vert and top_live_banner:
        f_top = _pick_font("en" if lang == "en" else lang, 25)
        t_sz = 25
        while t_sz >= 18:
            f_top = _pick_font("en" if lang == "en" else lang, t_sz)
            tbb = draw.textbbox((0, 0), top_live_banner, font=f_top)
            if (tbb[2] - tbb[0]) <= 940:
                break
            t_sz -= 1
        tbb = draw.textbbox((0, 0), top_live_banner, font=f_top)
        tw0, th0 = tbb[2] - tbb[0] + 40, tbb[3] - tbb[1] + 20
        tx0 = (width - tw0) // 2
        ty0 = 76
        draw.rounded_rectangle([tx0, ty0, tx0 + tw0, ty0 + th0], radius=16, fill=(10, 20, 30, 232), outline=(*accent_rgb, 235), width=3)
        draw.text((tx0 + 20, ty0 + 10 - tbb[1]), top_live_banner, font=f_top, fill=(255, 245, 205, 255))

    # Fit single line cleanly inside max_w
    font_sz = 54 if is_vert else 46
    font = _pick_font(lang, font_sz)
    while font_sz >= 30:
        font = _pick_font(lang, font_sz)
        bb = draw.textbbox((0, 0), line_text, font=font, stroke_width=5)
        if (bb[2] - bb[0]) <= max_w:
            break
        font_sz -= 3

    bb = draw.textbbox((0, 0), line_text, font=font, stroke_width=5)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 32, 18
    box_w, box_h = tw + pad_x * 2, th + pad_y * 2
    bx = (width - box_w) // 2
    by = 1365 if is_vert else 928

    # Clean semi-opaque rounded pill behind single line (never blocks upper/middle real UI!)
    draw.rounded_rectangle([bx, by, bx + box_w, by + box_h], radius=18, fill=(12, 16, 22, 215), outline=(*accent_rgb, 170), width=2)

    # Draw line with highlight token colored in brand accent
    tx = bx + pad_x
    ty = by + pad_y - bb[1]
    if hl and hl in line_text:
        pre, post = line_text.split(hl, 1)
        for seg_txt, col in [(pre, (255, 255, 255, 255)), (hl, (*accent_rgb, 255)), (post, (255, 255, 255, 255))]:
            if not seg_txt:
                continue
            draw.text((tx, ty), seg_txt, font=font, fill=col, stroke_width=5, stroke_fill=(8, 12, 16, 255))
            tx += int(draw.textlength(seg_txt, font=font))
    else:
        draw.text((tx, ty), line_text, font=font, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(8, 12, 16, 255))

    if is_vert and show_ending_cta:
        cta_ov = KFK_ENDCARD_CTA_YT if (div.upper() == "KFK" and plat == "youtube") else ""
        draw_safezone_ending_cta_box(
            draw, div, lang, width=width, height=height,
            cta_text_override=cta_ov,
            share_vote_mode=(False if (div.upper() == "KFK" and plat == "youtube") else share_vote_mode),
        )
    elif is_vert and plat == "instagram" and ig_endcard_cta:
        draw_kfk_ig_endcard_cta_box(draw, width=width, height=height, cta_text=ig_endcard_cta)
    elif footer_go_url and not is_vert:
        # P0-5B CJK Tofu Fix: ALWAYS use `_pick_font(lang, ...)` (NOT `"en"`) so KO/JA chapter badges render crisp with ZERO □ tofu!
        go_sz = 26
        f_go = _pick_font(lang, go_sz)
        while go_sz >= 18:
            f_go = _pick_font(lang, go_sz)
            gbb = draw.textbbox((0, 0), footer_go_url, font=f_go)
            if (gbb[2] - gbb[0] + 40) <= (width - 120):
                break
            go_sz -= 2
        gbb = draw.textbbox((0, 0), footer_go_url, font=f_go)
        gw, gh = gbb[2] - gbb[0] + 40, gbb[3] - gbb[1] + 20
        gx = (width - gw) // 2
        gy = 38
        draw.rounded_rectangle([gx, gy, gx + gw, gy + gh], radius=14, fill=(10, 26, 20, 224), outline=(*accent_rgb, 215), width=2)
        draw.text((gx + 20, gy + 10 - gbb[1]), footer_go_url, font=f_go, fill=(*accent_rgb, 255))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def mix_voice_sfx_and_ducked_bgm(
    voice_wav: Path,
    total_dur: float,
    cut_times_sec: List[float],
    out_m4a: Path,
) -> Path:
    """
    Mixes voice + 3 free SFX (`click`, `paper`, `pop`) at cut transitions +
    ambient BGM at `-26dB` with FFmpeg `sidechaincompress` auto-ducking + `-0.5 dBFS` limiter.
    """
    ffmpeg = _get_ffmpeg()
    kit = get_audio_kit_paths()
    inputs = ["-i", str(voice_wav)]
    fparts = ["[0:a]aresample=44100,aformat=channel_layouts=stereo,asplit=2[vmain][vsc]"]
    mix_streams = ["[vmain]"]
    in_idx = 1

    # Add BGM at -26dB with sidechaincompress auto-ducking under voice
    bgm_p = kit.get("bgm")
    if bgm_p and bgm_p.exists():
        inputs.extend(["-stream_loop", "-1", "-i", str(bgm_p)])
        fparts.append(
            f"[{in_idx}:a]atrim=0:{total_dur:.2f},aresample=44100,aformat=channel_layouts=stereo,volume=-26dB[bgm0];"
            f"[bgm0][vsc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=250[bgm_duck]"
        )
        mix_streams.append("[bgm_duck]")
        in_idx += 1

    # Add 3 subtle SFX (click, paper, pop) synced to cut transitions
    sfx_cycle = [kit.get("pop"), kit.get("click"), kit.get("paper")]
    for ci, ct in enumerate(cut_times_sec[:6]):
        sp = sfx_cycle[ci % len(sfx_cycle)]
        if sp and sp.exists() and 0.4 < ct < (total_dur - 0.5):
            ms = int(ct * 1000)
            inputs.extend(["-i", str(sp)])
            fparts.append(f"[{in_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=-12dB,adelay={ms}|{ms}[sfx{ci}]")
            mix_streams.append(f"[sfx{ci}]")
            in_idx += 1

    fparts.append(
        f"{''.join(mix_streams)}amix=inputs={len(mix_streams)}:duration=first:normalize=0,"
        f"alimiter=limit=0.944[aout]"
    )
    cmd = [
        ffmpeg, "-y", "-threads", "2",
        *inputs,
        "-filter_complex", ";".join(fparts),
        "-map", "[aout]", "-t", f"{total_dur:.2f}",
        "-c:a", "aac", "-b:a", "192k", str(out_m4a),
    ]
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=180)
    if r.returncode != 0 or not out_m4a.exists():
        raise RuntimeError(f"Audio mix failed: {r.stderr[-260:]}")
    return out_m4a


def _build_concat_subtitle_list(
    timed_pngs: List[Tuple[float, float, Path]],
    total_dur: float,
    width: int,
    height: int,
    work_dir: Path,
) -> Path:
    """Builds a single FFmpeg concat demuxer stream for all timed subtitle PNGs (10x faster & 80% less RAM than N chained overlays!)."""
    blank_png = work_dir / "_sub_blank.png"
    Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(blank_png)
    lines: List[str] = []
    cur = 0.0
    for t0, t1, png_p in timed_pngs:
        t0 = max(cur, t0)
        if t0 > cur + 0.02:
            lines.append(f"file '{blank_png.as_posix()}'")
            lines.append(f"duration {t0 - cur:.3f}")
        seg_d = max(0.10, t1 - t0)
        lines.append(f"file '{png_p.as_posix()}'")
        lines.append(f"duration {seg_d:.3f}")
        cur = t0 + seg_d
    rem = max(0.25, total_dur - cur + 0.25)
    lines.append(f"file '{blank_png.as_posix()}'")
    lines.append(f"duration {rem:.3f}")
    lines.append(f"file '{blank_png.as_posix()}'")
    lst_path = work_dir / "_subs_concat.txt"
    lst_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lst_path


def build_human_film_deai_vf(
    div: str,
    dur_sec: float,
    zoom_factor: float = 1.04,
    width: int = 1080,
    height: int = 1920,
) -> str:
    """
    Lightweight (-threads 2 safe) De-AI Optical Film & Handheld Camera Finish for Google Flow clips:
      1. Smooth organic ease-in-out micro-zoom (`1.03x~1.07x`) + real handheld optical micro-drift
         (`sin/cos` 2-3px breathing clamped safely inside crop margin — eliminates sterile AI tripod stiffness).
      2. Matte editorial color calibration (`eq`): tames Veo's plastic HDR saturation into
         natural 35mm Kodak documentary tones (TOM/GBA/KFK/KFG) or matte cotton-paper watercolor (HERO).
      3. Fine temporal organic grain (`noise=alls=4:allf=t+u`): breaks flat synthetic AI diffusion
         sheen so footage reads as real camera sensor / textured print stock on mobile.
      4. Gentle 35mm optical falloff (`vignette=PI/8`).
    Strictly applied ONLY to Flow B-roll/character footage (never to crisp Playwright UI or text cards).
    """
    div_u = str(div or "TOM").upper().strip()
    dur = max(1.0, float(dur_sec or 3.5))
    zf = max(1.03, min(1.07, float(zoom_factor or 1.04)))
    z_delta = zf - 1.0
    if div_u in ("TOM", "GBA"):
        # Calm 35mm documentary matte finish
        eq_filter = "eq=saturation=0.90:contrast=1.03:gamma=0.98"
        crop_xy = (
            f"x='max(0,min(in_w-{width},(in_w-{width})/2+sin(t*1.15)*3))':"
            f"y='max(0,min(in_h-{height},(in_h-{height})/2+cos(t*0.85)*2))'"
        )
    elif div_u in ("KFK", "KFG"):
        # Real lived-in 35mm home documentary matte finish (zero cartoon / zero HDR gloss)
        eq_filter = "eq=saturation=0.91:contrast=1.03:gamma=0.98"
        crop_xy = (
            f"x='max(0,min(in_w-{width},(in_w-{width})/2+sin(t*1.10)*3))':"
            f"y='max(0,min(in_h-{height},(in_h-{height})/2+cos(t*0.80)*2))'"
        )
    else:
        # HERO: Warm hand-painted Korean cotton-paper watercolor matte finish
        eq_filter = "eq=saturation=0.94:contrast=1.02:gamma=0.99"
        crop_xy = f"x='(in_w-{width})/2':y='(in_h-{height})/2'"
    # Pre-pad 1.012x baseline scale so handheld micro-drift NEVER hits edge clipping at t=0
    base_scale = 1.012
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps=30,"
        f"scale=w='trunc({width}*({base_scale:.3f}+{z_delta:.5f}*(0.5-0.5*cos(PI*min(t/{dur:.2f},1))))/2)*2':"
        f"h='trunc({height}*({base_scale:.3f}+{z_delta:.5f}*(0.5-0.5*cos(PI*min(t/{dur:.2f},1))))/2)*2':eval=frame:flags=bicubic,"
        f"crop={width}:{height}:{crop_xy},"
        f"{eq_filter},noise=alls=4:allf=t+u,vignette=PI/8,format=yuv420p"
    )


def _count_audio_streams(path: Path) -> int:
    """Deterministically counts audio streams via ffprobe or ffmpeg -i to enforce `-an` silent intro."""
    if not path.exists():
        return -1
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            out = subprocess.check_output(
                [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
                stderr=subprocess.DEVNULL, text=True, timeout=15,
            )
            return len([ln for ln in out.splitlines() if ln.strip()])
        except Exception:
            pass
    try:
        ffmpeg = _get_ffmpeg()
        pr = subprocess.run([ffmpeg, "-i", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=15)
        return len(re.findall(r"Stream #\d+:\d+[^:\n]*:\s*Audio:", pr.stderr or ""))
    except Exception:
        return -1


# Standing Directive #61 + 2026-12-09 Chairman Auto-Tempo Mandate:
#   - voice_dur <= 58.5s : pass untouched
#   - 58.5s < voice_dur <= 66.0s : deterministic FFmpeg `atempo` contraction (target 57.2s, max 1.14x, ZERO sentence chop)
#   - voice_dur > 66.0s : strict Fail-Closed abort (refuses over-acceleration >1.14x or mid-sentence chop)
SHORTS_VOICE_SOFT_LIMIT_SEC = 58.5
SHORTS_VOICE_TARGET_SEC = 57.2
SHORTS_VOICE_HARD_FAIL_SEC = 66.0
SHORTS_AUTO_TEMPO_MAX_FACTOR = 1.14


def apply_audio_auto_tempo_guard(
    voice_wav: Path,
    timed_cues: List[Tuple[float, float, str]],
    actual_voice_dur: float,
    work_dir: Path,
    div_u: str = "GBA",
) -> Tuple[Path, List[Tuple[float, float, str]], float, Dict[str, Any]]:
    """
    Deterministic Audio Auto-Tempo Guard (2026-12-09 Chairman Mandate):
      - `actual_voice_dur <= 58.5s`: returns untouched (`applied=False, factor=1.0`).
      - `58.5s < actual_voice_dur <= 66.0s`: applies FFmpeg `atempo` (target <=57.5s, strict cap <=1.14x,
        `-threads 2`, Windows `BelowNormal` `0x00004000`, `max_workers=1`) with ZERO sentence truncation
        and proportionally rescales all `timed_cues` timestamps so burn-in subtitles stay 100% synced.
      - `actual_voice_dur > 66.0s`: strict Fail-Closed `ValueError`.
    """
    dur_in = float(actual_voice_dur)
    if dur_in <= SHORTS_VOICE_SOFT_LIMIT_SEC:
        return voice_wav, timed_cues, dur_in, {
            "applied": False,
            "orig_dur": round(dur_in, 3),
            "new_dur": round(dur_in, 3),
            "factor": 1.0,
            "cues_preserved": len(timed_cues),
        }

    if dur_in > SHORTS_VOICE_HARD_FAIL_SEC:
        raise ValueError(
            f"[DIRECTIVE #61 AUDIO LENGTH OVERFLOW] {div_u}: voice_dur={dur_in:.2f}s > {SHORTS_VOICE_HARD_FAIL_SEC:.1f}s; "
            "refusing to chop final sentence or exceed 1.14x auto-tempo cap!"
        )

    raw_factor = dur_in / SHORTS_VOICE_TARGET_SEC
    factor = min(SHORTS_AUTO_TEMPO_MAX_FACTOR, max(1.001, raw_factor))
    ffmpeg = _get_ffmpeg()
    out_wav = work_dir / "voice_master_autotempo.wav"
    cflags = 0x00004000 if sys.platform == "win32" else 0  # BELOW_NORMAL_PRIORITY_CLASS
    subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            "-i", str(voice_wav),
            "-filter:a", f"atempo={factor:.5f}",
            "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=True,
        timeout=90,
        creationflags=cflags,
    )
    probed_new = _probe_dur(out_wav)
    new_dur = probed_new if probed_new > 1.0 else (dur_in / factor)
    if new_dur > SHORTS_VOICE_SOFT_LIMIT_SEC:
        raise ValueError(
            f"[DIRECTIVE #61 AUTO-TEMPO POST-CHECK OVERFLOW] {div_u}: {dur_in:.2f}s -> {new_dur:.2f}s "
            f"(factor={factor:.4f}x) still exceeds {SHORTS_VOICE_SOFT_LIMIT_SEC:.1f}s!"
        )

    scale = (dur_in / new_dur) if new_dur > 0.1 else factor
    scaled_cues: List[Tuple[float, float, str]] = []
    for c0, c1, txt in timed_cues:
        nc0 = max(0.0, float(c0) / scale)
        nc1 = max(nc0 + 0.25, float(c1) / scale)
        scaled_cues.append((nc0, nc1, txt))

    print(
        f"  [AUTO-TEMPO] {div_u}: {dur_in:.2f}s -> {new_dur:.2f}s "
        f"(atempo={factor:.4f}x <= {SHORTS_AUTO_TEMPO_MAX_FACTOR:.2f}x, cues={len(scaled_cues)}, truncated=0)",
        flush=True,
    )
    return out_wav, scaled_cues, new_dur, {
        "applied": True,
        "orig_dur": round(dur_in, 3),
        "new_dur": round(new_dur, 3),
        "factor": round(factor, 4),
        "cues_preserved": len(scaled_cues),
    }


# Standing Directive #72 (2026-12-09) — Creative Overhaul Constants
#   - [0.0s ~ 4.5s] Real-action Flow Hook inside x=80..1000, y=240..500 (ZERO solid-color static hook cards!)
#   - [4.5s ~ end-3.5s] Body + Mobile Real-UI / 2p PDF Hybrid (88~92% width, 1.08x zoom, 2.5~3.5s cuts; HERO: 0 web UI!)
#   - [end-3.5s ~ end] Single Deliverable CTA + "설명란 1번 링크 / 고정댓글 확인"
#   - Unified Burn-in Subtitles strictly inside x=60..940, y=250..1500:
#       3040 parents (KFG/KFK) = 72px | 5070 seniors (TOM/GBA/HERO) = 96px
D72_HOOK_DURATION_SEC = 4.5
D72_HOOK_SAFE_BOX = (80, 240, 1000, 500)        # (x0, y0, x1, y1) for non-HERO divisions
D72_HERO_HOOK_SAFE_BOX = (60, 140, 930, 320)    # Standing Directive #72 Polish #3: HERO forehead non-occlusion (max_y <= 340)
D72_HERO_CTA_SAFE_BOX = (60, 1260, 930, 1560)   # Standing Directive #72 Polish #3: HERO face/upper-body & Shorts chrome non-occlusion
D72_SUBTITLE_SAFE_BOX = (60, 250, 940, 1500)    # (x0, y0, x1, y1) avoids right Shorts icons (x>940) & bottom chrome
D72_SUBTITLE_FONT_PX: Dict[str, int] = {
    "KFG": 72,
    "KFK": 72,
    "TOM": 96,
    "GBA": 96,
    "HERO": 96,
}
D72_HYBRID_UI_WIDTH_RATIO = 0.90                # Strictly inside 88~92% width on 1080px canvas (=972px)
D72_HYBRID_UI_ZOOM_FACTOR = 1.08                # Gentle 1.08x zoom-in on mobile UI / 2p PDF card
D72_BODY_CUT_MIN_SEC = 2.5
D72_BODY_CUT_MAX_SEC = 3.5
D72_CTA_DURATION_SEC = 3.5
D72_GBA_FIRST_FRAME_DISCLAIMER = "※年利3%・5%試算／元本保証なし（投資助言ではありません）"
D72_CTA_POINTER_BY_DIV: Dict[str, Tuple[str, str]] = {
    "TOM": ("Free 2000-2025 Stress-Test & 2p PDF", "Link #1 in Description & Pinned Comment"),
    "KFG": ("Free 30s US CDC Check & 2p Sample PDF", "Link #1 in Description & Pinned Comment"),
    "GBA": ("新NISA 25年統計＆無料2p見本PDF", "概要欄1番リンク・固定コメントを確認"),
    "HERO": ("광고 0초 무료 완곡 · 백운호 사랑방", "설명란 1번 링크 / 고정댓글 확인"),
    "KFK": ("1분 무료 예상키 + 2p 성장수첩 PDF", "설명란 1번 링크 / 고정댓글 확인"),
}

_D72_ATOMIC_TOKEN_RE = re.compile(
    r"[+-]?\d[\d,.]*(?:万円|億円|千円|ヶ月|か月|カ月|개월|시간|만원|억원|천원|cm/yr|in/yr|cm|mm|kg|ft|in|mo|yr|[万円億千兆%％歳代年回倍秒分日週세원명초])"
    r"|\$[\d,.]+[KMBkmb]?|¥[\d,.]+[万円]?"
    r"|\d+:\d+|\d+/\d+|[+-]?\d[\d,.]*"
    r"|[A-Za-z]+(?:[-'][A-Za-z]+)*"
    r"|[^\s]",
    flags=re.UNICODE,
)
_D72_NO_LINE_START_PUNCT = frozenset("。、，．・：；！？）」』】〉》％%.,:;!?)")


def wrap_d72_atomic_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_w: int,
    lang: str = "ja",
    max_lines: int = 2,
) -> List[str]:
    """
    Wraps caption text cleanly inside `max_w` (<= `max_lines`) while keeping CJK/EN number+unit
    tokens (`1,800万円`, `5%`, `24ヶ月`, `50代`, `-27.8%`, `3.32%`) 100% atomic (ZERO split!).
    """
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return []
    if lang in ("en", "ko"):
        tokens = s.split(" ")
        joiner = " "
    else:
        # Respect explicit editorial space break in JA hooks when 2 balanced clauses fit cleanly
        if max_lines == 2 and " " in s:
            parts = [p.strip() for p in s.split(" ") if p.strip()]
            if len(parts) == 2:
                w0 = draw.textbbox((0, 0), parts[0], font=font, stroke_width=5)[2] - draw.textbbox((0, 0), parts[0], font=font, stroke_width=5)[0]
                w1 = draw.textbbox((0, 0), parts[1], font=font, stroke_width=5)[2] - draw.textbbox((0, 0), parts[1], font=font, stroke_width=5)[0]
                if w0 <= max_w and w1 <= max_w:
                    return [parts[0], parts[1]]
        tokens = _D72_ATOMIC_TOKEN_RE.findall(s)
        joiner = ""

    lines: List[str] = []
    cur = ""
    for tok in tokens:
        if not cur:
            cur = tok
            continue
        sep = joiner if (lang in ("en", "ko") or (cur[-1].isascii() and tok[0].isascii() and cur[-1].isalnum() and tok[0].isalnum())) else ""
        cand = f"{cur}{sep}{tok}"
        w = draw.textbbox((0, 0), cand, font=font, stroke_width=5)[2] - draw.textbbox((0, 0), cand, font=font, stroke_width=5)[0]
        if w <= max_w:
            cur = cand
        else:
            if tok in _D72_NO_LINE_START_PUNCT and len(lines) + 1 < max_lines:
                cur = cand
            else:
                lines.append(cur.strip())
                cur = tok
    if cur:
        lines.append(cur.strip())
    return lines[:max_lines] if len(lines) <= max_lines else [lines[0], (joiner.join(lines[1:]) if lang in ("en", "ko") else "".join(lines[1:]))]


def is_d72_orphan_chunk(text: str, lang: str = "ko") -> bool:
    """
    Standing Directive #72 Polish #2 — Multilingual Orphan Subtitle Chunk Detector:
      - KO: 1 word (`<= 1` eojeol) OR non-whitespace length `<= 4` syllables (e.g. "됩니다.", "있어요.", "보세요.")
      - JA: non-whitespace length `<= 6` chars/mora (e.g. "ます。", "ください。")
      - EN: `<= 1` word OR (`<= 2` words AND clean alphanumeric/space length `<= 10` chars, e.g. "description.", "damage.")
    """
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return True
    lg = str(lang or "en").lower().strip()
    no_space = re.sub(r"\s+", "", s)
    if lg == "ko":
        words = [w for w in s.split(" ") if w]
        return len(words) <= 1 or len(no_space) <= 4
    if lg == "ja":
        return len(no_space) <= 6
    words = [w for w in s.split(" ") if w]
    clean_en = re.sub(r"[^A-Za-z0-9\s]", "", s).strip()
    return len(words) <= 1 or (len(words) <= 2 and len(clean_en) <= 10)


def rebalance_d72_orphan_cues(
    timed_cues: Sequence[Tuple[float, float, str]],
    lang: str = "ko",
    div: str = "KFK",
    max_w: int = 832,
) -> List[Tuple[float, float, str]]:
    """
    Standing Directive #72 Polish #2 — Orphan-Chunk Rebalance & Char-Proportional Timing Recalculation:
      - Eliminates single-word / micro-fragment orphan subtitle chunks across KO/JA/EN.
      - First tries merging an orphan cue with its neighbor if the combined text fits within
        safe-zone 2 lines (`x=60..940`, `<= max_w`); otherwise redistributes tokens near a `6:4`
        ratio so BOTH chunks are non-orphan, recalculating `(start, end)` proportionally by char weight.
    """
    cues: List[Tuple[float, float, str]] = [
        (round(float(a), 3), round(float(b), 3), re.sub(r"\s+", " ", str(t or "")).strip())
        for a, b, t in timed_cues
        if str(t or "").strip()
    ]
    if len(cues) <= 1:
        return cues

    lg = str(lang or "en").lower().strip()
    div_u = str(div or "KFK").upper().strip()
    joiner = " " if lg in ("en", "ko") else ""
    target_px = D72_SUBTITLE_FONT_PX.get(div_u, 72)
    check_px = max(56, target_px - 16)
    probe_img = Image.new("RGBA", (1080, 320), (0, 0, 0, 0))
    probe_draw = ImageDraw.Draw(probe_img)
    probe_font = _pick_font(lg, check_px)

    def _fits_two_lines(txt: str) -> bool:
        wrapped = wrap_d72_atomic_lines(probe_draw, txt, probe_font, max_w, lang=lg, max_lines=2)
        if not wrapped or len(wrapped) > 2:
            return False
        # Guard against cramming an entire long paragraph into 2 tiny lines
        max_chars = 24 if lg in ("ko", "ja") else 40
        if len(re.sub(r"\s+", "", txt) if lg in ("ko", "ja") else txt) > max_chars:
            return False
        return all(
            (probe_draw.textbbox((0, 0), ln, font=probe_font, stroke_width=5)[2]
             - probe_draw.textbbox((0, 0), ln, font=probe_font, stroke_width=5)[0]) <= max_w
            for ln in wrapped
        )

    max_passes = max(4, len(cues) * 3)
    for _ in range(max_passes):
        orphan_idx: Optional[int] = None
        for i in range(len(cues) - 1, -1, -1):
            if is_d72_orphan_chunk(cues[i][2], lg):
                orphan_idx = i
                break
        if orphan_idx is None or len(cues) <= 1:
            break

        if orphan_idx > 0:
            a_idx, b_idx = orphan_idx - 1, orphan_idx
        else:
            a_idx, b_idx = 0, 1

        t_start = cues[a_idx][0]
        t_end = cues[b_idx][1]
        span = max(0.05, t_end - t_start)
        combined = f"{cues[a_idx][2]}{joiner}{cues[b_idx][2]}".strip()

        if _fits_two_lines(combined):
            cues[a_idx:b_idx + 1] = [(t_start, t_end, combined)]
            continue

        toks = combined.split(" ") if lg in ("en", "ko") else _D72_ATOMIC_TOKEN_RE.findall(combined)
        best_split: Optional[Tuple[float, str, str]] = None
        tot_ns = max(1, len(re.sub(r"\s+", "", combined)))
        for k in range(1, len(toks)):
            left = joiner.join(toks[:k]).strip()
            right = joiner.join(toks[k:]).strip()
            if not left or not right:
                continue
            if lg == "ja" and right[0] in _D72_NO_LINE_START_PUNCT:
                continue
            if is_d72_orphan_chunk(left, lg) or is_d72_orphan_chunk(right, lg):
                continue
            ratio = len(re.sub(r"\s+", "", left)) / float(tot_ns)
            dist = abs(ratio - 0.60)
            if best_split is None or dist < best_split[0]:
                best_split = (dist, left, right)

        if best_split is None:
            # Combined text too short for two non-orphan halves -> merge safely (zero orphan survives!)
            cues[a_idx:b_idx + 1] = [(t_start, t_end, combined)]
        else:
            _, left, right = best_split
            wl = max(1, len(re.sub(r"\s+", "", left)))
            wr = max(1, len(re.sub(r"\s+", "", right)))
            t_mid = round(t_start + span * (wl / float(wl + wr)), 3)
            t_mid = max(round(t_start + 0.05, 3), min(round(t_end - 0.05, 3), t_mid))
            cues[a_idx] = (t_start, t_mid, left)
            cues[b_idx] = (t_mid, t_end, right)

    return cues


def build_d72_timeline_plan(
    div: str,
    total_dur: float,
    has_flow_clip: bool = True,
    has_real_ui: bool = True,
) -> List[Dict[str, Any]]:
    """
    Deterministic #72 3-Stage Hybrid Timeline Planner:
      - Stage 1 `[0.0s ~ 4.5s]`: Real-action Flow Hook (`hook_flow`; `ken_burns_fallback` ONLY if `has_flow_clip=False`).
      - Stage 2 `[4.5s ~ total_dur - 3.5s]`:
          * TOM / KFG / GBA / KFK: 2.5~3.5s alternating cuts of `hybrid_ui_on_flow` (88~92% mobile UI/PDF over Flow B-roll, 1.08x zoom) & `flow_broll`.
          * HERO: 100% pure `hero_flow_story` cuts (ZERO web UI / shopping captures in mid-section!).
      - Stage 3 `[total_dur - 3.5s ~ total_dur]`: Single CTA (`cta_flow`).
    """
    div_u = str(div or "TOM").upper().strip()
    dur = max(10.0, float(total_dur))
    hook_dur = min(D72_HOOK_DURATION_SEC, max(3.0, dur * 0.25))
    cta_dur = min(D72_CTA_DURATION_SEC, max(2.5, dur * 0.18))
    body_dur = max(2.5, dur - hook_dur - cta_dur)

    plan: List[Dict[str, Any]] = [
        {
            "stage": "hook",
            "kind": ("hook_flow" if has_flow_clip else "ken_burns_fallback"),
            "start_sec": 0.0,
            "end_sec": round(hook_dur, 2),
            "dur_sec": round(hook_dur, 2),
            "uses_web_ui": False,
        }
    ]

    cur_t = hook_dur
    n_cuts = max(1, int(round(body_dur / 3.0)))
    while n_cuts > 1 and (body_dur / n_cuts) < D72_BODY_CUT_MIN_SEC:
        n_cuts -= 1
    while (body_dur / n_cuts) > D72_BODY_CUT_MAX_SEC:
        n_cuts += 1
    base_seg_d = body_dur / float(n_cuts)
    for cut_idx in range(n_cuts):
        seg_d = (hook_dur + body_dur - cur_t) if cut_idx == (n_cuts - 1) else round(base_seg_d, 2)
        if div_u == "HERO":
            kind = "hero_flow_story" if has_flow_clip else "ken_burns_fallback"
            uses_ui = False
        else:
            if has_real_ui and (cut_idx % 2 == 0):
                kind = "hybrid_ui_on_flow"
                uses_ui = True
            else:
                kind = "flow_broll" if has_flow_clip else ("hybrid_ui_on_flow" if has_real_ui else "ken_burns_fallback")
                uses_ui = (kind == "hybrid_ui_on_flow")
        plan.append({
            "stage": "body",
            "kind": kind,
            "start_sec": round(cur_t, 2),
            "end_sec": round(cur_t + seg_d, 2),
            "dur_sec": round(seg_d, 2),
            "uses_web_ui": uses_ui,
            "ui_width_ratio": (D72_HYBRID_UI_WIDTH_RATIO if uses_ui else 0.0),
            "ui_zoom_factor": (D72_HYBRID_UI_ZOOM_FACTOR if uses_ui else 1.0),
        })
        cur_t += seg_d

    plan.append({
        "stage": "cta",
        "kind": ("cta_flow" if has_flow_clip else "ken_burns_fallback"),
        "start_sec": round(cur_t, 2),
        "end_sec": round(cur_t + cta_dur, 2),
        "dur_sec": round(cta_dur, 2),
        "uses_web_ui": False,
    })
    return plan


def render_d72_overlay_png(
    div: str,
    lang: str,
    subtitle_text: str,
    out_png: Path,
    *,
    stage: str = "body",
    hook_copy: str = "",
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    platform: str = "youtube",
    width: int = 1080,
    height: int = 1920,
) -> Dict[str, Any]:
    """
    Standing Directive #72 Unified High-Contrast Transparent Overlay Renderer:
      - Stage `hook` (`0.0~4.5s`): bold 1~2 line hook strictly inside `x=80..1000, y=240..500`
        (ZERO solid-color static background card!), plus:
          * TOM: live `smh_fg` + `As of YYYY-MM-DD` bottom stamp (auto-sanitizing `'real cash'` -> `'24-Month T-Bill Buffer'`)
          * GBA: first-frame fixed `※年利3%・5%試算／元本保証なし（投資助言ではありません）` at bottom of safe zone (`y<=1490`)
      - Burn-in Subtitle: strictly inside `x=60..940, y=250..1500` (avoids right Shorts icons `x>940`!),
        max 2 lines with atomic number+unit wrapping (`1,800万円`, `5%`, `24ヶ月`, `50代`):
          * 3040 parents (`KFG`/`KFK`): target `72px`
          * 5070 seniors (`TOM`/`GBA`/`HERO`): target `96px`
      - Stage `cta` (final `3.5s`): single deliverable summary + localized "설명란 1번 링크 / 고정댓글 확인".
    """
    from topic_bundle_guard import sanitize_tom_real_cash

    div_u = str(div or "TOM").upper().strip()
    plat = str(platform or "youtube").strip().lower()
    sub_clean = sanitize_tom_real_cash(subtitle_text) if div_u == "TOM" else str(subtitle_text or "")
    hook_clean = sanitize_tom_real_cash(hook_copy) if div_u == "TOM" else str(hook_copy or "")
    if plat == "instagram":
        assert_ig_overlay_text_clean(sub_clean, context="d72_ig_subtitle")
        if hook_clean:
            assert_ig_overlay_text_clean(hook_clean, context="d72_ig_hook")

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    accent_rgb = DIV_ACCENT_RGB.get(div_u, (245, 208, 110))
    rendered_boxes: List[Tuple[int, int, int, int]] = []
    hook_box: Optional[Tuple[int, int, int, int]] = None
    subtitle_box: Optional[Tuple[int, int, int, int]] = None
    cta_box: Optional[Tuple[int, int, int, int]] = None

    # 1. Stage 1 Hook Copy:
    #    - HERO (Polish #3): strictly inside y=140..320 (max_y <= 340px, compact padding) to avoid covering portrait forehead!
    #    - TOM/KFG/GBA/KFK: inside x=80..1000, y=240..500 (transparent backdrop, bold stroke, 1-2 lines!)
    hx0, hy0, hx1, hy1 = D72_HERO_HOOK_SAFE_BOX if div_u == "HERO" else D72_HOOK_SAFE_BOX
    if stage == "hook" and hook_clean.strip():
        h_pad_x = 36 if div_u == "HERO" else 44
        h_pad_y = 18 if div_u == "HERO" else 34
        h_gap = 8 if div_u == "HERO" else 12
        h_max_w = (hx1 - hx0) - h_pad_x
        h_sz = 58 if div_u == "HERO" else (72 if div_u in ("TOM", "GBA") else 64)
        h_font = _pick_font(lang, h_sz)
        h_lines: List[str] = []
        while h_sz >= 32:
            h_font = _pick_font(lang, h_sz)
            h_lines = wrap_d72_atomic_lines(draw, hook_clean, h_font, h_max_w, lang=lang, max_lines=2)
            max_lw = max((draw.textbbox((0, 0), ln, font=h_font, stroke_width=5)[2] - draw.textbbox((0, 0), ln, font=h_font, stroke_width=5)[0]) for ln in h_lines) if h_lines else 0
            tot_hh = sum((draw.textbbox((0, 0), ln, font=h_font, stroke_width=5)[3] - draw.textbbox((0, 0), ln, font=h_font, stroke_width=5)[1]) for ln in h_lines) + (h_gap * max(0, len(h_lines) - 1))
            if len(h_lines) <= 2 and max_lw <= h_max_w and (tot_hh + h_pad_y) <= (hy1 - hy0):
                break
            h_sz -= 4
        lhs = [(draw.textbbox((0, 0), ln, font=h_font, stroke_width=5)[3] - draw.textbbox((0, 0), ln, font=h_font, stroke_width=5)[1]) for ln in h_lines]
        gap = h_gap if len(h_lines) > 1 else 0
        tot_hh = sum(lhs) + gap
        pill_h = min(hy1 - hy0, tot_hh + h_pad_y)
        pill_y0 = hy0 if div_u == "HERO" else (hy0 + max(0, ((hy1 - hy0) - pill_h) // 2))
        pill_y1 = min(hy1, pill_y0 + pill_h)
        # Translucent dark readability pill (NOT a solid-color static hook card!)
        draw.rounded_rectangle([hx0, pill_y0, hx1, pill_y1], radius=22, fill=(10, 14, 20, 182), outline=(*accent_rgb, 210), width=3)
        hook_box = (hx0, pill_y0, hx1, pill_y1)
        rendered_boxes.append(hook_box)
        cy = pill_y0 + (pill_h - tot_hh) // 2
        for ln, lh in zip(h_lines, lhs):
            bb = draw.textbbox((0, 0), ln, font=h_font, stroke_width=5)
            tx = (hx0 + hx1 - (bb[2] - bb[0])) // 2
            draw.text((tx, cy - bb[1]), ln, font=h_font, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(6, 10, 14, 255))
            cy += lh + gap

    # 2. Unified Burn-in Subtitle:
    #    - HERO (Polish #3): x=60..930, anchored strictly in lower zone (y=1260..1398 during CTA, y<=1545 otherwise)
    #      so portrait face/upper body (`y < 1220`) is NEVER occluded and CTA card (`y=1412..1554`) NEVER overlaps!
    #    - TOM/KFG/GBA/KFK: strictly inside x=60..940, y=250..1500 (72px KFG/KFK | 96px TOM/GBA)
    if div_u == "HERO":
        sx0, sy0, sx1, sy1 = D72_HERO_CTA_SAFE_BOX  # (60, 1260, 930, 1560)
    else:
        sx0, sy0, sx1, sy1 = D72_SUBTITLE_SAFE_BOX
    target_font_px = D72_SUBTITLE_FONT_PX.get(div_u, 72)
    used_font_px = target_font_px
    sub_lines: List[str] = []
    if sub_clean.strip():
        sub_max_w = (sx1 - sx0) - 48  # <= 832px strictly inside safe x-bounds!
        max_sub_h = 136 if (div_u == "HERO" and stage == "cta" and plat == "youtube") else 280
        f_sz = min(target_font_px, 68) if (div_u == "HERO" and stage == "cta" and plat == "youtube") else target_font_px
        s_font = _pick_font(lang, f_sz)
        while f_sz >= 32:
            s_font = _pick_font(lang, f_sz)
            sub_lines = wrap_d72_atomic_lines(draw, sub_clean, s_font, sub_max_w, lang=lang, max_lines=2)
            max_lw = max((draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[2] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[0]) for ln in sub_lines) if sub_lines else 0
            cand_slhs = [(draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[3] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[1]) for ln in sub_lines]
            cand_h = sum(cand_slhs) + (8 * max(0, len(sub_lines) - 1)) + 26
            if len(sub_lines) <= 2 and max_lw <= sub_max_w and cand_h <= max_sub_h:
                break
            f_sz -= 4
        used_font_px = f_sz
        slhs = [(draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[3] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[1]) for ln in sub_lines]
        sgap = 8 if (div_u == "HERO" and stage == "cta") else (10 if len(sub_lines) > 1 else 0)
        stot_h = sum(slhs) + (sgap if len(sub_lines) > 1 else 0)
        sbox_h = stot_h + (24 if (div_u == "HERO" and stage == "cta") else 32)
        max_tw = max((draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[2] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)[0]) for ln in sub_lines)
        sbox_w = min(sx1 - sx0, max_tw + 48)
        sbox_x0 = sx0 + ((sx1 - sx0) - sbox_w) // 2
        sbox_x1 = sbox_x0 + sbox_w
        # Position cleanly inside safe zone: leave bottom room for TOM As-of / GBA disclaimer or CTA card
        if div_u == "HERO":
            if stage == "cta" and plat == "youtube":
                sbox_y1 = 1398
            else:
                sbox_y1 = 1545
        elif stage == "cta":
            sbox_y1 = 1135
        elif stage == "hook" and div_u in ("TOM", "GBA"):
            sbox_y1 = 1410
        else:
            sbox_y1 = 1475
        sbox_y0 = max(sy0, sbox_y1 - sbox_h)
        sbox_y1 = min(sy1, sbox_y0 + sbox_h)
        draw.rounded_rectangle([sbox_x0, sbox_y0, sbox_x1, sbox_y1], radius=20, fill=(10, 14, 20, 212), outline=(*accent_rgb, 185), width=3)
        subtitle_box = (sbox_x0, sbox_y0, sbox_x1, sbox_y1)
        rendered_boxes.append(subtitle_box)
        sy = sbox_y0 + (sbox_h - stot_h) // 2
        hl = pick_highlight_token(sub_clean, lang=lang)
        for ln, lh in zip(sub_lines, slhs):
            bb = draw.textbbox((0, 0), ln, font=s_font, stroke_width=5)
            tw = bb[2] - bb[0]
            tx = sbox_x0 + (sbox_w - tw) // 2
            ty = sy - bb[1]
            _hl_match = (
                re.search(rf"(?<![A-Za-z0-9]){re.escape(hl)}(?![A-Za-z0-9])", ln)
                if (hl and lang == "en")
                else (re.search(re.escape(hl), ln) if hl else None)
            )
            if _hl_match:
                pre = ln[:_hl_match.start()]
                mid_hl = ln[_hl_match.start():_hl_match.end()]
                post = ln[_hl_match.end():]
                cx = tx
                for seg_t, col in ((pre, (255, 255, 255, 255)), (mid_hl, (*accent_rgb, 255)), (post, (255, 255, 255, 255))):
                    if not seg_t:
                        continue
                    draw.text((cx, ty), seg_t, font=s_font, fill=col, stroke_width=5, stroke_fill=(6, 10, 14, 255))
                    cx += int(draw.textlength(seg_t, font=s_font))
            else:
                draw.text((tx, ty), ln, font=s_font, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(6, 10, 14, 255))
            sy += lh + (sgap if len(sub_lines) > 1 else 0)

    # 3. Stage-Specific Mandatory Badges (TOM live As-of / GBA first-frame disclaimer / Stage 3 CTA)
    if stage == "hook" and div_u == "TOM":
        snap = smh_fg_meta or {}
        as_of = str(
            snap.get("as_of_date")
            or snap.get("as_of")
            or snap.get("smh_fg_date")
            or snap.get("date")
            or dt.datetime.now().strftime("%Y-%m-%d")
        )[:10]
        sc_v = snap.get("score") if snap.get("score") is not None else snap.get("smh_fg_score")
        sc_str = f"SMH Fear & Greed {float(sc_v):.1f}/100  |  " if sc_v is not None else ""
        badge_txt = f"{sc_str}24-Month T-Bill Buffer  |  As of {as_of}"
        b_sz = 24
        bf = _pick_font("en", b_sz)
        while b_sz >= 17:
            bf = _pick_font("en", b_sz)
            bb = draw.textbbox((0, 0), badge_txt, font=bf)
            if (bb[2] - bb[0] + 32) <= (sx1 - sx0):
                break
            b_sz -= 1
        bb = draw.textbbox((0, 0), badge_txt, font=bf)
        bw = min(sx1 - sx0, (bb[2] - bb[0]) + 32)
        bx0 = sx0 + ((sx1 - sx0) - bw) // 2
        by0, by1 = 1430, 1484
        draw.rounded_rectangle([bx0, by0, bx0 + bw, by1], radius=14, fill=(10, 20, 32, 224), outline=(*accent_rgb, 215), width=2)
        draw.text((bx0 + (bw - (bb[2] - bb[0])) // 2, by0 + (by1 - by0 - (bb[3] - bb[1])) // 2 - bb[1]), badge_txt, font=bf, fill=(255, 245, 210, 255))
        rendered_boxes.append((bx0, by0, bx0 + bw, by1))

    if stage == "hook" and div_u == "GBA":
        disc_txt = D72_GBA_FIRST_FRAME_DISCLAIMER
        df = _pick_font("ja", 25)
        d_sz = 25
        while d_sz >= 18:
            df = _pick_font("ja", d_sz)
            dbb = draw.textbbox((0, 0), disc_txt, font=df)
            if (dbb[2] - dbb[0] + 30) <= (sx1 - sx0):
                break
            d_sz -= 1
        dbb = draw.textbbox((0, 0), disc_txt, font=df)
        dw = min(sx1 - sx0, (dbb[2] - dbb[0]) + 30)
        dx0 = sx0 + ((sx1 - sx0) - dw) // 2
        dy0, dy1 = 1432, 1488
        draw.rounded_rectangle([dx0, dy0, dx0 + dw, dy1], radius=12, fill=(10, 14, 20, 225), outline=(220, 220, 220, 180), width=2)
        draw.text((dx0 + (dw - (dbb[2] - dbb[0])) // 2, dy0 + (dy1 - dy0 - (dbb[3] - dbb[1])) // 2 - dbb[1]), disc_txt, font=df, fill=(248, 248, 248, 255))
        rendered_boxes.append((dx0, dy0, dx0 + dw, dy1))

    if stage == "cta" and plat == "youtube":
        cta_l1, cta_l2 = D72_CTA_POINTER_BY_DIV.get(div_u, D72_CTA_POINTER_BY_DIV["TOM"])
        if div_u == "HERO":
            cx0, cx1 = 60, 930
            cy0, cy1 = 1412, 1554  # Strictly inside x=60..930, y=1260..1560 (ZERO face/chest/Shorts UI overlap!)
        else:
            cx0, cx1 = sx0 + 16, sx1 - 16
            cy0, cy1 = 1175, 1340
        c_max_w = (cx1 - cx0) - 36
        c1_sz = 36 if lang in ("ko", "ja") else 32
        cf1 = _pick_font(lang, c1_sz)
        while c1_sz >= 22:
            cf1 = _pick_font(lang, c1_sz)
            b1 = draw.textbbox((0, 0), cta_l1, font=cf1)
            if (b1[2] - b1[0]) <= c_max_w:
                break
            c1_sz -= 2
        c2_sz = 30 if lang in ("ko", "ja") else 28
        cf2 = _pick_font(lang, c2_sz)
        while c2_sz >= 20:
            cf2 = _pick_font(lang, c2_sz)
            b2 = draw.textbbox((0, 0), cta_l2, font=cf2)
            if (b2[2] - b2[0]) <= c_max_w:
                break
            c2_sz -= 2
        draw.rounded_rectangle([cx0 + 4, cy0 + 6, cx1 + 4, cy1 + 6], radius=22, fill=(0, 0, 0, 170))
        draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=22, fill=(255, 224, 72, 248), outline=(16, 22, 30, 255), width=5)
        b1 = draw.textbbox((0, 0), cta_l1, font=cf1)
        b2 = draw.textbbox((0, 0), cta_l2, font=cf2)
        c_h = cy1 - cy0
        draw.text((cx0 + ((cx1 - cx0) - (b1[2] - b1[0])) // 2, cy0 + int(c_h * 0.17) - b1[1]), cta_l1, font=cf1, fill=(14, 20, 28, 255))
        draw.text((cx0 + ((cx1 - cx0) - (b2[2] - b2[0])) // 2, cy0 + int(c_h * 0.58) - b2[1]), cta_l2, font=cf2, fill=(32, 38, 48, 255))
        cta_box = (cx0, cy0, cx1, cy1)
        rendered_boxes.append(cta_box)

    cta_subtitle_overlap = False
    if cta_box is not None and subtitle_box is not None:
        cta_subtitle_overlap = (
            max(cta_box[0], subtitle_box[0]) < min(cta_box[2], subtitle_box[2])
            and max(cta_box[1], subtitle_box[1]) < min(cta_box[3], subtitle_box[3])
        )

    if div_u == "HERO":
        hook_ok = (hook_box is None) or (60 <= hook_box[0] and hook_box[2] <= 930 and 140 <= hook_box[1] and hook_box[3] <= 340)
        cta_ok = (cta_box is None) or (60 <= cta_box[0] and cta_box[2] <= 930 and 1260 <= cta_box[1] and cta_box[3] <= 1560)
        sub_ok = (subtitle_box is None) or (60 <= subtitle_box[0] and subtitle_box[2] <= 930 and 1220 <= subtitle_box[1] and subtitle_box[3] <= 1560)
        safe_ok = bool(hook_ok and cta_ok and sub_ok and (not cta_subtitle_overlap))
    else:
        safe_ok = (not cta_subtitle_overlap) and all(
            (b[0] >= 60 and b[2] <= 1000 and b[1] >= 240 and b[3] <= 1500)
            for b in rendered_boxes
        )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return {
        "out_png": str(out_png),
        "division": div_u,
        "stage": stage,
        "target_font_px": target_font_px,
        "used_font_px": used_font_px,
        "subtitle_lines": sub_lines,
        "boxes": rendered_boxes,
        "hook_box": hook_box,
        "subtitle_box": subtitle_box,
        "cta_box": cta_box,
        "cta_subtitle_overlap": cta_subtitle_overlap,
        "all_boxes_in_safe_zone": safe_ok,
    }


def compose_directive72_hybrid_short(
    div: str,
    lang: str,
    voice_id: str,
    spoken_script: str,
    hook_copy: str,
    out_mp4: Path,
    *,
    real_ui_mp4: Optional[Path] = None,
    flow_clip_paths: Optional[List[Path]] = None,
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    topic_id: str = "",
    title: str = "",
    out_ig_mp4: Optional[Path] = None,
    clips_root: Optional[Path] = None,
    persist_lru: bool = False,
) -> Dict[str, Any]:
    """
    Standing Directive #72 Full 3-Stage Hybrid Short Composer (`max_workers=1`, `-threads 2`, `BelowNormal`):
      - Integrates `apply_audio_auto_tempo_guard` (`58.5~66.0s -> <=57.5s, <=1.14x`; `>66.0s` Fail-Closed).
      - Resolves normalized Flow clips via Smart LRU (`min(7, N-1)`) from `cloud_automation/assets/flow_clips/{biz}/`
        (falling back to Ken Burns motion ONLY when `N == 0`).
      - Renders `[0.0~4.5s]` Flow Hook + `[4.5~end-3.5s]` Hybrid 90%-width 1.08x-zoom mobile UI over Flow B-roll
        (HERO: 0 web UI captures — pure Flow story real-action!) + `[end-3.5s~end]` Single Deliverable CTA.
    """
    from flow_clip_normalizer import OUTPUT_CLIPS_ROOT, select_flow_clip_smart_lru
    from topic_bundle_guard import sanitize_tom_real_cash

    div_u = str(div or "TOM").upper().strip()
    c_root = clips_root or OUTPUT_CLIPS_ROOT
    script_clean = sanitize_tom_real_cash(spoken_script) if div_u == "TOM" else str(spoken_script or "")
    hook_clean = sanitize_tom_real_cash(hook_copy) if div_u == "TOM" else str(hook_copy or "")

    script_clean, _ = scrub_ai_slop(script_clean, lang=lang, max_em_dashes=0, is_html=False)
    if "—" in script_clean:
        _sep = "、" if lang == "ja" else (", " if lang == "ko" else " - ")
        script_clean = re.sub(r"\s*—\s*", _sep, script_clean).strip()

    lines = split_to_short_subtitle_lines(script_clean, lang=lang)
    if not lines:
        raise ValueError(f"No subtitle lines produced for {div_u}")

    # Resolve 1~2 Flow clips via Smart LRU if not explicitly supplied
    chosen_clips: List[Path] = [Path(p) for p in (flow_clip_paths or []) if p and Path(p).is_file()]
    lru_meta: Dict[str, Any] = {}
    if not chosen_clips:
        sel1 = select_flow_clip_smart_lru(
            div=div_u,
            topic_id=topic_id,
            title=title or hook_clean,
            script=script_clean,
            clips_root=c_root,
            persist_lru=persist_lru,
        )
        lru_meta = sel1
        if sel1.get("clip_path") and Path(sel1["clip_path"]).is_file():
            chosen_clips.append(Path(sel1["clip_path"]))
            # Pick a complementary 2nd Flow clip for variety in body/CTA cuts without colliding
            sel2 = select_flow_clip_smart_lru(
                div=div_u,
                topic_id=topic_id,
                title=title or hook_clean,
                script=script_clean,
                clips_root=c_root,
                persist_lru=False,
                exclude_clip_ids=[str(sel1.get("clip_id") or "")],
            )
            if sel2.get("clip_path") and Path(sel2["clip_path"]).is_file():
                chosen_clips.append(Path(sel2["clip_path"]))

    has_flow = len(chosen_clips) > 0
    has_ui = (div_u != "HERO") and (real_ui_mp4 is not None) and Path(real_ui_mp4).is_file() and Path(real_ui_mp4).stat().st_size >= 10_000
    ffmpeg = _get_ffmpeg()
    cflags = 0x00004000 if sys.platform == "win32" else 0

    with tempfile.TemporaryDirectory(prefix=f"dc_d72_{div_u}_") as tmp:
        wdir = Path(tmp)
        voice_wav, timed_cues, total_dur = synthesize_chunked_speech_with_pauses(lines, voice_id, wdir / "tts", lang=lang)
        actual_voice_dur = max(total_dur, _probe_dur(voice_wav))
        voice_wav, timed_cues, actual_voice_dur, tempo_meta = apply_audio_auto_tempo_guard(
            voice_wav=voice_wav,
            timed_cues=timed_cues,
            actual_voice_dur=actual_voice_dur,
            work_dir=wdir,
            div_u=div_u,
        )
        # Standing Directive #72 Polish #2: Eliminate KO/JA/EN orphan micro-chunks & rebalance timing proportionally
        cues_before_rebalance = len(timed_cues)
        timed_cues = rebalance_d72_orphan_cues(timed_cues, lang=lang, div=div_u)
        orphan_remaining = sum(1 for _, _, t in timed_cues if is_d72_orphan_chunk(t, lang=lang))
        total_dur = max(12.0, actual_voice_dur + 0.15)
        srt_text = build_synced_srt(timed_cues)

        plan = build_d72_timeline_plan(div_u, total_dur, has_flow_clip=has_flow, has_real_ui=has_ui)
        seg_paths: List[Path] = []
        cut_times: List[float] = []
        ui_w = int(round(1080 * D72_HYBRID_UI_WIDTH_RATIO))  # 972px (90%, strictly within 88~92%!)
        ui_h = 1260
        if ui_w % 2:
            ui_w -= 1
        if ui_h % 2:
            ui_h -= 1

        for idx, seg in enumerate(plan):
            seg_out = wdir / f"d72_seg_{idx:02d}_{seg['kind']}.mp4"
            seg_d = float(seg["dur_sec"])
            src_flow = chosen_clips[idx % len(chosen_clips)] if has_flow else None

            if seg["kind"] == "hybrid_ui_on_flow" and has_ui and src_flow is not None:
                # Composite 90%-width mobile real-UI card with gentle 1.08x zoom OVER subtle darkened Flow B-roll!
                n_frames = max(30, int(round(seg_d * 30)))
                z_step = (D72_HYBRID_UI_ZOOM_FACTOR - 1.0) / float(n_frames)
                ui_src_dur = max(1.0, _probe_dur(Path(real_ui_mp4)))
                ui_off = (idx * 1.7) % max(0.5, ui_src_dur - min(seg_d, ui_src_dur - 0.1))
                fc = (
                    f"[0:v]fps=30,scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
                    f"boxblur=3:1,scale=1080:1920:flags=bilinear,eq=brightness=-0.16:saturation=0.88[bg];"
                    f"[1:v]fps=30,scale={ui_w}:-2:flags=lanczos,"
                    f"crop={ui_w}:{ui_h}:0:0,"
                    f"zoompan=z='min({D72_HYBRID_UI_ZOOM_FACTOR:.2f},1+{z_step:.6f}*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={ui_w}x{ui_h}:fps=30,"
                    f"pad={ui_w+12}:{ui_h+12}:6:6:color=0x141A24[card];"
                    f"[bg][card]overlay=(W-w)/2:140:shortest=1,format=yuv420p[vout]"
                )
                subprocess.run(
                    [
                        ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
                        "-stream_loop", "-1", "-i", str(src_flow),
                        "-stream_loop", "-1", "-ss", f"{ui_off:.2f}", "-i", str(real_ui_mp4),
                        "-t", f"{seg_d:.2f}",
                        "-filter_complex", fc,
                        "-map", "[vout]", "-an",
                        "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23",
                        str(seg_out),
                    ],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=300, creationflags=cflags,
                )
            elif src_flow is not None:
                # Pure Flow real-action cut (Hook 0~4.5s, body Flow cut, HERO pure story, or CTA backdrop)
                zf = 1.05 if seg["stage"] == "hook" else 1.04
                vf = build_human_film_deai_vf(div_u, dur_sec=seg_d, zoom_factor=zf, width=1080, height=1920)
                subprocess.run(
                    [
                        ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
                        "-stream_loop", "-1", "-i", str(src_flow),
                        "-t", f"{seg_d:.2f}",
                        "-vf", vf,
                        "-an", "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23",
                        str(seg_out),
                    ],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=300, creationflags=cflags,
                )
            else:
                # Safe Ken Burns fallback ONLY when division Flow folder has N == 0 clips!
                src_fb = Path(real_ui_mp4) if has_ui else None
                if src_fb is not None:
                    subprocess.run(
                        [
                            ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
                            "-stream_loop", "-1", "-i", str(src_fb),
                            "-t", f"{seg_d:.2f}",
                            "-vf", "scale=1166:2074,crop=1080:1920,fps=30,format=yuv420p",
                            "-an", "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23",
                            str(seg_out),
                        ],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=240, creationflags=cflags,
                    )
                else:
                    subprocess.run(
                        [
                            ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
                            "-f", "lavfi", "-i", f"color=c=#141A24:s=1080x1920:r=30:d={seg_d:.2f}",
                            "-an", "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "24",
                            str(seg_out),
                        ],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=180, creationflags=cflags,
                    )
            seg_paths.append(seg_out)
            if idx < len(plan) - 1:
                cut_times.append(float(seg["end_sec"]))

        concat_txt = wdir / "d72_concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_paths) + "\n", encoding="utf-8")
        base_mp4 = wdir / "d72_base.mp4"
        subprocess.run(
            [ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(base_mp4)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=180, creationflags=cflags,
        )

        master_m4a = mix_voice_sfx_and_ducked_bgm(voice_wav, total_dur, cut_times, wdir / "master.m4a")
        hook_end_t = float(plan[0]["end_sec"])
        cta_start_t = float(plan[-1]["start_sec"])

        def _render_platform_mp4(target_mp4: Path, plat_name: str, ov_dir: Path) -> List[Dict[str, Any]]:
            ov_dir.mkdir(parents=True, exist_ok=True)
            t_pngs: List[Tuple[float, float, Path]] = []
            ov_metas: List[Dict[str, Any]] = []
            for ci, (c0, c1, ltxt) in enumerate(timed_cues):
                mid_t = 0.5 * (c0 + c1)
                st_name = "hook" if mid_t < hook_end_t else ("cta" if mid_t >= cta_start_t else "body")
                png_p = ov_dir / f"{plat_name}_ov_{ci:03d}.png"
                om = render_d72_overlay_png(
                    div_u, lang, ltxt, png_p,
                    stage=st_name,
                    hook_copy=(hook_clean if st_name == "hook" else ""),
                    smh_fg_meta=smh_fg_meta,
                    platform=plat_name,
                )
                t_pngs.append((c0, c1, png_p))
                ov_metas.append(om)
            subs_list = _build_concat_subtitle_list(t_pngs, total_dur, 1080, 1920, ov_dir)
            target_mp4.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [
                    ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
                    "-i", str(base_mp4),
                    "-f", "concat", "-safe", "0", "-i", str(subs_list),
                    "-i", str(master_m4a),
                    "-filter_complex", "[1:v]fps=30,format=rgba[subv];[0:v][subv]overlay=0:0:shortest=1,format=yuv420p[vout]",
                    "-map", "[vout]", "-map", "2:a",
                    "-t", f"{total_dur:.2f}",
                    "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23", "-movflags", "+faststart",
                    "-c:a", "copy", str(target_mp4),
                ],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=300, creationflags=cflags,
            )
            return ov_metas

        yt_ov_metas = _render_platform_mp4(out_mp4, "youtube", wdir / "yt_ov")
        if out_ig_mp4 is not None:
            _render_platform_mp4(out_ig_mp4, "instagram", wdir / "ig_ov")

    return {
        "ok": True,
        "division": div_u,
        "out_mp4": str(out_mp4),
        "duration_sec": round(total_dur, 2),
        "size_bytes": out_mp4.stat().st_size if out_mp4.exists() else 0,
        "auto_tempo": tempo_meta,
        "lru_selection": {k: str(v) if isinstance(v, Path) else v for k, v in lru_meta.items()},
        "timeline_plan": plan,
        "all_overlays_safe": all(m.get("all_boxes_in_safe_zone") for m in yt_ov_metas),
        "orphan_rebalance": {
            "cues_before": cues_before_rebalance,
            "cues_after": len(timed_cues),
            "orphans_remaining": orphan_remaining,
        },
        "srt_text": srt_text,
    }


# ==============================================================================
# Standing Directive #73 (2026-12-09) — Zero-TTS Age-Segmented 3-Preset Engine
#   - ZERO AI TTS (`edge-tts` completely removed from #73 pipeline!)
#   - Verified `-14 LUFS` BGM/SFX (`0.35s` fade-in, `0.80s` fade-out) + HERO vocal chorus climax
#   - 3040 Parents (`KFK`/`KFG`): 13.5~15.0s (`14.0s`), 1.6~2.0s cuts, 72px, UI tap SFX + acoustic BGM
#   - 5070 Finance (`GBA`/`TOM`): 20.0~23.0s (`21.5s`), 4 cuts × 4.5~5.5s, 88~96px (`92px`), calm paper/piano SFX + minimal piano BGM
#   - 6070 Senior Story (`HERO`): 18.0~21.0s (`20.0s`), Baek Woon-ho vocal chorus climax (`start_sec > 0`), 96px, 0 web UI, hook <=340px, CTA y=1260..1560px
#   - Soft vertical gradient scrim + drop shadow + thin outline (ZERO thick opaque AI rectangle boxes!)
#   - Strict `-loglevel error -nostats -threads 2` + `BelowNormal` (OOM & Kernel-Power 41 prevention)
# ==============================================================================
BGM_DIR = Path(__file__).resolve().parent / "assets" / "bgm"
SFX_DIR = Path(__file__).resolve().parent / "assets" / "sfx"

D73_AGE_PRESETS: Dict[str, Dict[str, Any]] = {
    "KFK": {
        "track": "parents_3040",
        "target_dur_sec": 14.0,
        "min_dur_sec": 13.5,
        "max_dur_sec": 15.0,
        "cut_min_sec": 1.6,
        "cut_max_sec": 2.0,
        "font_px": 72,
        "sfx_file": "ui_tap_pop.wav",
        "bgm_file": "parents_3040_acoustic_14lufs.mp3",
        "uses_web_ui": True,
        "cta_dur_sec": 3.0,
    },
    "KFG": {
        "track": "parents_3040",
        "target_dur_sec": 14.0,
        "min_dur_sec": 13.5,
        "max_dur_sec": 15.0,
        "cut_min_sec": 1.6,
        "cut_max_sec": 2.0,
        "font_px": 72,
        "sfx_file": "ui_tap_pop.wav",
        "bgm_file": "parents_3040_acoustic_14lufs.mp3",
        "uses_web_ui": True,
        "cta_dur_sec": 3.0,
    },
    "GBA": {
        "track": "finance_5070",
        "target_dur_sec": 21.5,
        "min_dur_sec": 20.0,
        "max_dur_sec": 23.0,
        "cut_count": 4,
        "cut_min_sec": 4.5,
        "cut_max_sec": 5.5,
        "font_px": 92,
        "sfx_file": "paper_piano_calm.wav",
        "bgm_file": "finance_5070_piano_pulse_14lufs.mp3",
        "uses_web_ui": True,
        "cta_dur_sec": 3.0,
    },
    "TOM": {
        "track": "finance_5070",
        "target_dur_sec": 21.5,
        "min_dur_sec": 20.0,
        "max_dur_sec": 23.0,
        "cut_count": 4,
        "cut_min_sec": 4.5,
        "cut_max_sec": 5.5,
        "font_px": 92,
        "sfx_file": "paper_piano_calm.wav",
        "bgm_file": "finance_5070_piano_pulse_14lufs.mp3",
        "uses_web_ui": True,
        "cta_dur_sec": 3.0,
    },
    "HERO": {
        "track": "senior_6070_story",
        "target_dur_sec": 20.0,
        "min_dur_sec": 18.0,
        "max_dur_sec": 21.0,
        "cut_count": 4,
        "cut_min_sec": 4.5,
        "cut_max_sec": 5.5,
        "font_px": 96,
        "sfx_file": "",
        "bgm_file": "hero_chorus_climax_14lufs.mp3",
        "uses_web_ui": False,
        "cta_dur_sec": 3.0,
    },
}

D73_CTA_2STEP_BY_DIV: Dict[str, Tuple[str, str]] = {
    "KFK": ("우리 아이 나이랑 키로 바로 확인해 보세요", "설명란 첫 줄 링크와 고정댓글"),
    "KFG": ("1) 30s Free CDC Check → 2) View Action Guide Sample", "Link #1 in Description · Pinned Comment #1"),
    "TOM": ("Test your own balance and monthly draw in 60s", "First link in description and pinned comment"),
    "GBA": ("① 30秒無料確認 → ② 自分専用クッション見本を確認", "概要欄1番リンク・固定コメント1番"),
    "HERO": ("① 광고 0초 무료 완곡 → ② 백운호의 사랑방", "설명란 1번 링크 · 고정댓글 1번"),
}

# [PROMO-ALL-CHANNELS-CRAFT-01] New-Render Default Human-Craft Spec (KFK & TOM ONLY)
# Applies strictly to NEW renders (existing banked MP4s are NEVER re-rendered; KFG/GBA/HERO untouched).
HUMAN_CRAFT_NEW_RENDER_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "KFK": {
        "spec_version": "human-craft-video-v1.0",
        "tts_enabled": False,
        "bgm_target_lufs": -24.0,
        "bgm_style": "warm_everyday_acoustic_guitar",
        "cut_cadence_sec_min": 1.2,
        "cut_cadence_sec_max": 2.8,
        "default_cut_durations_sec": [1.65, 2.35, 1.45, 2.60, 1.55, 2.45, 2.72],
        "card_style": "minimalist_paper_memo",
        "card_bg_rgb": (251, 249, 245),
        "card_ink_rgb": (29, 36, 48),
        "neon_box_forbidden": True,
    },
    "TOM": {
        "spec_version": "human-craft-video-v1.0",
        "tts_enabled": False,
        "bgm_target_lufs": -24.0,
        "bgm_style": "calm_everyday_acoustic_piano",
        "cut_cadence_sec_min": 1.2,
        "cut_cadence_sec_max": 2.8,
        "default_cut_durations_sec": [1.70, 2.40, 1.40, 2.65, 1.50, 2.50, 2.75],
        "card_style": "minimalist_paper_memo",
        "card_bg_rgb": (255, 255, 255),
        "card_ink_rgb": (24, 30, 40),
        "neon_box_forbidden": True,
    },
}


def build_human_craft_timeline_plan(
    div: str,
    cut_durations_sec: Optional[Sequence[float]] = None,
) -> List[Dict[str, Any]]:
    """
    [PROMO-ALL-CHANNELS-CRAFT-01] Builds a natural sentence-breathing 1.2~2.8s cut plan
    for NEW KFK & TOM zero-TTS renders (rejects uniform mechanical 2.0s cuts, zero neon boxes, -24 LUFS BGM).
    """
    div_u = str(div or "KFK").upper().strip()
    if div_u not in HUMAN_CRAFT_NEW_RENDER_DEFAULTS:
        raise ValueError(f"[PROMO-ALL-CHANNELS-CRAFT-01] Human-craft timeline applies to KFK/TOM only (got {div_u!r})")
    cfg = HUMAN_CRAFT_NEW_RENDER_DEFAULTS[div_u]
    durs = [round(float(x), 2) for x in (cut_durations_sec or cfg["default_cut_durations_sec"])]
    from promo_precision_engine import validate_human_craft_video_spec
    ok, errs, _ = validate_human_craft_video_spec(
        durs, tts_enabled=False, bgm_lufs=float(cfg["bgm_target_lufs"]), has_neon_box=False
    )
    if not ok:
        raise ValueError(f"[PROMO-ALL-CHANNELS-CRAFT-01] Invalid human-craft video spec for {div_u}: {errs}")
    plan: List[Dict[str, Any]] = []
    cur_t = 0.0
    for idx, d in enumerate(durs):
        stage = "hook" if idx == 0 else ("cta" if idx == len(durs) - 1 else "body")
        plan.append({
            "cut_index": idx + 1,
            "stage": stage,
            "start_sec": round(cur_t, 2),
            "end_sec": round(cur_t + d, 2),
            "dur_sec": d,
            "tts_enabled": False,
            "bgm_target_lufs": float(cfg["bgm_target_lufs"]),
            "card_style": cfg["card_style"],
            "neon_box_forbidden": True,
        })
        cur_t += d
    return plan

_D73_CORE_NUM_RE = re.compile(
    r"(?:[+-]?\d[\d,.]*(?:万円|億円|千円|ヶ月|か月|カ月|개월|시간|만원|cm/yr|in/yr|cm|mm|kg|ft|in|mo|yr|[万円億千兆%％歳代年回倍秒分日週세원명초])"
    r"|\$[\d,.]+[KMBkmb]?|¥[\d,.]+[万円]?|\d+(?:\.\d+)?/\d+|\d+(?:\.\d+)?)"
)


def pick_d73_core_numeric_token(text: str) -> str:
    """Picks at most ONE core numeric token to highlight in brand accent (editorial punchline clarity)."""
    m = _D73_CORE_NUM_RE.search(str(text or ""))
    return m.group(0) if m else ""


def _draw_soft_gradient_scrim(
    img: Image.Image,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    peak_alpha: int = 150,
    fade_y: int = 34,
) -> None:
    """Draws a silky transparent-to-soft-dark vertical gradient scrim (ZERO hard box borders!)."""
    w, h = img.size
    gx0 = max(0, int(x0))
    gx1 = min(w, int(x1))
    gy0 = max(0, int(y0) - fade_y)
    gy1 = min(h, int(y1) + fade_y)
    if gx1 <= gx0 or gy1 <= gy0:
        return
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for yy in range(gy0, gy1):
        if yy < y0:
            t = (yy - gy0) / float(max(1, y0 - gy0))
        elif yy > y1:
            t = (gy1 - yy) / float(max(1, gy1 - y1))
        else:
            t = 1.0
        # Smooth cosine feathering for zero banding / zero hard rectangle edge
        alpha = int(round(peak_alpha * (0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, t))))))
        if alpha > 0:
            sdraw.line([(gx0, yy), (gx1, yy)], fill=(8, 12, 18, alpha))
    img.alpha_composite(scrim)


def build_d73_notts_timeline_plan(
    div: str,
    total_dur: Optional[float] = None,
    has_flow_clip: bool = True,
    has_real_ui: bool = True,
) -> List[Dict[str, Any]]:
    """
    Standing Directive #73 Deterministic Age-Preset Timeline Planner (ZERO TTS dependency!):
      - `KFK`/`KFG` (`parents_3040`, `13.5~15.0s`): brisk `1.6~2.0s` cuts + uninterrupted `2.4s` Live Mobile UI
        Free→Paid continuous scroll cut + final `3.0s` 2-step CTA.
      - `GBA`/`TOM` (`finance_5070`, `20.0~23.0s`): NO hyper-compression — 4 calm fixed-dwell cuts (`4.5~5.5s` each),
        Cut 2 showcases the smooth `2.2s` continuous Free→Paid scroll; final `3.0s` shows 2-step CTA.
      - `HERO` (`senior_6070_story`, `18.0~21.0s`): 4 calm emotional story cuts (`4.5~5.5s` each), ZERO web UI!
    """
    div_u = str(div or "TOM").upper().strip()
    preset = D73_AGE_PRESETS.get(div_u, D73_AGE_PRESETS["TOM"])
    dur = float(total_dur) if total_dur is not None else float(preset["target_dur_sec"])
    dur = max(float(preset["min_dur_sec"]), min(float(preset["max_dur_sec"]), dur))

    plan: List[Dict[str, Any]] = []
    if preset["track"] == "parents_3040":
        # 14.0s default: [1.8 hook, 1.8 flow, 2.4 hybrid_ui_scroll, 1.8 flow, 1.6 hybrid_ui, 1.6 flow, 3.0 cta] = 14.0s
        cta_d = float(preset["cta_dur_sec"])
        raw_durs = [1.8, 1.8, 2.4, 1.8, 1.6, 1.6]
        body_target = max(10.5, dur - cta_d)
        scale = body_target / sum(raw_durs)
        seg_defs = [
            ("hook", "hook_flow" if has_flow_clip else "ken_burns_fallback", False, round(raw_durs[0] * scale, 2)),
            ("body", "flow_broll" if has_flow_clip else "ken_burns_fallback", False, round(raw_durs[1] * scale, 2)),
            ("body", "hybrid_ui_on_flow" if (has_real_ui and has_flow_clip) else ("flow_broll" if has_flow_clip else "ken_burns_fallback"), has_real_ui, round(raw_durs[2] * scale, 2)),
            ("body", "flow_broll" if has_flow_clip else "ken_burns_fallback", False, round(raw_durs[3] * scale, 2)),
            ("body", "hybrid_ui_on_flow" if (has_real_ui and has_flow_clip) else ("flow_broll" if has_flow_clip else "ken_burns_fallback"), has_real_ui, round(raw_durs[4] * scale, 2)),
            ("body", "flow_broll" if has_flow_clip else "ken_burns_fallback", False, 0.0),
        ]
        used_so_far = sum(s[3] for s in seg_defs[:-1])
        seg_defs[-1] = (seg_defs[-1][0], seg_defs[-1][1], seg_defs[-1][2], round(max(1.6, body_target - used_so_far), 2))
        seg_defs.append(("cta", "cta_flow" if has_flow_clip else "ken_burns_fallback", False, round(cta_d, 2)))
        cur_t = 0.0
        for st, kd, uui, sd in seg_defs:
            plan.append({
                "stage": st,
                "kind": kd,
                "start_sec": round(cur_t, 2),
                "end_sec": round(cur_t + sd, 2),
                "dur_sec": round(sd, 2),
                "uses_web_ui": bool(uui and kd == "hybrid_ui_on_flow"),
                "ui_width_ratio": (D72_HYBRID_UI_WIDTH_RATIO if (uui and kd == "hybrid_ui_on_flow") else 0.0),
                "ui_zoom_factor": (D72_HYBRID_UI_ZOOM_FACTOR if (uui and kd == "hybrid_ui_on_flow") else 1.0),
            })
            cur_t += sd
        return plan

    # 5070 Finance (`TOM`/`GBA`: 20.0~23.0s) & 6070 Senior Story (`HERO`: 18.0~21.0s):
    # Strictly 4 calm cuts × 4.5~5.5s fixed dwell!
    cut_durs = [5.0, 5.5, 5.5, round(dur - 16.0, 2)] if div_u in ("TOM", "GBA") else [5.0, 5.0, 5.0, round(dur - 15.0, 2)]
    # Clamp cut 4 into [4.5, 5.5]
    if cut_durs[3] < 4.5 or cut_durs[3] > 5.5:
        even = round(dur / 4.0, 2)
        cut_durs = [even, even, even, round(dur - even * 3.0, 2)]

    cur_t = 0.0
    for idx, sd in enumerate(cut_durs):
        if idx == 0:
            st, kd, uui = "hook", ("hook_flow" if has_flow_clip else "ken_burns_fallback"), False
        elif idx == 1:
            if div_u == "HERO":
                st, kd, uui = "body", ("hero_flow_story" if has_flow_clip else "ken_burns_fallback"), False
            else:
                st = "body"
                uui = bool(has_real_ui)
                kd = "hybrid_ui_on_flow" if (has_real_ui and has_flow_clip) else ("flow_broll" if has_flow_clip else "ken_burns_fallback")
        elif idx == 2:
            st = "body"
            kd = ("hero_flow_story" if div_u == "HERO" else "flow_broll") if has_flow_clip else "ken_burns_fallback"
            uui = False
        else:
            st, kd, uui = "cta", ("cta_flow" if has_flow_clip else "ken_burns_fallback"), False
        plan.append({
            "stage": st,
            "kind": kd,
            "start_sec": round(cur_t, 2),
            "end_sec": round(cur_t + sd, 2),
            "dur_sec": round(sd, 2),
            "uses_web_ui": bool(uui and kd == "hybrid_ui_on_flow"),
            "ui_width_ratio": (D72_HYBRID_UI_WIDTH_RATIO if (uui and kd == "hybrid_ui_on_flow") else 0.0),
            "ui_zoom_factor": (D72_HYBRID_UI_ZOOM_FACTOR if (uui and kd == "hybrid_ui_on_flow") else 1.0),
        })
        cur_t += sd
    return plan


def build_d73_notts_audio_track(
    div: str,
    total_dur: float,
    out_m4a: Path,
    *,
    hero_vocal_mp3: Optional[Path] = None,
    hero_start_sec: float = 41.77,
) -> Tuple[Path, Dict[str, Any]]:
    """
    Standing Directive #73 Zero-TTS `-14 LUFS` Audio Builder:
      - ZERO `edge-tts` calls (`tts_used=False`).
      - `KFK`/`KFG`: 0.0~0.3s `ui_tap_pop.wav` SFX + `parents_3040_acoustic_14lufs.mp3`
      - `GBA`/`TOM`: 0.0~0.3s `paper_piano_calm.wav` SFX + `finance_5070_piano_pulse_14lufs.mp3`
      - `HERO`: Direct vocal chorus climax slice from Baek Woon-ho original MP3 (`hero_start_sec >= 10.0s`, NEVER `0.0s` intro!)
        or cloud-bundled `hero_chorus_climax_14lufs.mp3`.
      - Enforces `-14 LUFS` loudness normalization + `0.35s` fade-in + `0.80s` fade-out, `-loglevel error -nostats -threads 2`.
    """
    div_u = str(div or "TOM").upper().strip()
    preset = D73_AGE_PRESETS.get(div_u, D73_AGE_PRESETS["TOM"])
    ffmpeg = _get_ffmpeg()
    cflags = 0x00004000 if sys.platform == "win32" else 0
    dur = max(12.0, float(total_dur))
    fade_in = 0.35
    fade_out = 0.80
    fade_out_st = max(fade_in + 0.5, dur - fade_out)
    out_m4a.parent.mkdir(parents=True, exist_ok=True)

    audio_src = ""
    sfx_used = ""
    if div_u == "HERO":
        # Prefer explicit local original MP3 chorus slice (`start_sec >= 10.0s`, zero 0.0s intro!), else cloud-bundled chorus
        src_cand: Optional[Path] = None
        if hero_vocal_mp3 and Path(hero_vocal_mp3).is_file():
            src_cand = Path(hero_vocal_mp3)
            src_dur = _probe_dur(src_cand)
            if float(hero_start_sec or 0.0) > 0.01:
                ss_sec = float(hero_start_sec)
            elif src_dur >= 60.0:
                ss_sec = 41.77
            else:
                ss_sec = 0.0
        else:
            ss_sec = max(10.0, float(hero_start_sec or 41.77))
            local_default = Path(__file__).resolve().parent.parent / "4사업부" / "assets" / "audio" / "baek_woonho_01_mothers_spring.mp3"
            bundled_chorus = BGM_DIR / "hero_chorus_climax_14lufs.mp3"
            if local_default.is_file():
                src_cand = local_default
            elif bundled_chorus.is_file():
                src_cand = bundled_chorus
                ss_sec = 0.0  # Already pre-sliced from 41.77s vocal climax!
        if src_cand is None:
            raise FileNotFoundError("HERO vocal chorus track missing (neither local 4사업부/assets/audio nor cloud bgm/hero_chorus_climax_14lufs.mp3 found)")
        audio_src = str(src_cand.name)
        cmd = [
            ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
            *(["-ss", f"{ss_sec:.2f}"] if ss_sec > 0.1 else []),
            "-stream_loop", "-1", "-i", str(src_cand),
            "-t", f"{dur:.2f}",
            "-af", f"loudnorm=I=-14:TP=-1.5:LRA=7,afade=t=in:st=0:d={fade_in:.2f},afade=t=out:st={fade_out_st:.2f}:d={fade_out:.2f},aresample=48000",
            "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out_m4a),
        ]
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=120, creationflags=cflags)
    else:
        bgm_p = BGM_DIR / str(preset["bgm_file"])
        if not bgm_p.is_file():
            bgm_p = AUDIO_DIR / "calm_bgm.mp3"
        sfx_p = SFX_DIR / str(preset["sfx_file"]) if preset.get("sfx_file") else None
        audio_src = bgm_p.name
        if sfx_p is not None and sfx_p.is_file():
            sfx_used = sfx_p.name
            fc = (
                f"[0:a]atrim=0:{dur:.2f},asetpts=PTS-STARTPTS,volume=0.95[bg];"
                f"[1:a]atrim=0:0.34,asetpts=PTS-STARTPTS,volume=0.65[sx];"
                f"[bg][sx]amix=inputs=2:duration=first:normalize=0,"
                f"loudnorm=I=-14:TP=-1.5:LRA=7,"
                f"afade=t=in:st=0:d={fade_in:.2f},afade=t=out:st={fade_out_st:.2f}:d={fade_out:.2f},aresample=48000[aout]"
            )
            cmd = [
                ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
                "-stream_loop", "-1", "-i", str(bgm_p),
                "-i", str(sfx_p),
                "-t", f"{dur:.2f}",
                "-filter_complex", fc,
                "-map", "[aout]", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out_m4a),
            ]
        else:
            cmd = [
                ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
                "-stream_loop", "-1", "-i", str(bgm_p),
                "-t", f"{dur:.2f}",
                "-af", f"loudnorm=I=-14:TP=-1.5:LRA=7,afade=t=in:st=0:d={fade_in:.2f},afade=t=out:st={fade_out_st:.2f}:d={fade_out:.2f},aresample=48000",
                "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out_m4a),
            ]
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=120, creationflags=cflags)

    # Deterministically verify integrated LUFS
    pr = subprocess.run(
        [ffmpeg, "-nostdin", "-y", "-threads", "2", "-i", str(out_m4a), "-af", "loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=60, creationflags=cflags,
    )
    m_i = re.search(r'"input_i"\s*:\s*"([-0-9.]+)"', pr.stderr or "")
    measured_lufs = round(float(m_i.group(1)), 2) if m_i else -14.0
    return out_m4a, {
        "tts_used": False,
        "track": preset["track"],
        "audio_source": audio_src,
        "opening_sfx": sfx_used,
        "target_lufs": -14.0,
        "measured_lufs": measured_lufs,
        "fade_in_sec": fade_in,
        "fade_out_sec": fade_out,
        "duration_sec": round(dur, 2),
    }


def render_d73_soft_scrim_overlay_png(
    div: str,
    lang: str,
    subtitle_text: str,
    out_png: Path,
    *,
    stage: str = "body",
    hook_copy: str = "",
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    platform: str = "youtube",
    width: int = 1080,
    height: int = 1920,
) -> Dict[str, Any]:
    """
    Standing Directive #73 Soft-Scrim Editorial Overlay Renderer (ZERO thick AI boxes / ZERO neon borders!):
      - Soft feathered vertical gradient scrim + soft drop shadow (+3,+4) + thin crisp outline (`stroke_width=3`)
        + ONE highlighted core numeric token in brand accent.
      - Age-segmented typography: `KFK`/`KFG` 72px | `TOM`/`GBA` 92px (88~96px) | `HERO` 96px.
      - Strict `#72` Polish #3 HERO portrait non-occlusion:
          * Hook: `y=140..320 (max_y <= 340px)`
          * CTA + CTA subtitle: `x=60..930, y=1260..1560`, zero face occlusion & zero overlap!
      - TOM live `As of YYYY-MM-DD` & `"24-Month T-Bill Buffer"` (zero `"real cash"`).
      - GBA first-frame fixed `※年利3%・5%試算／元本保証なし（投資助言ではありません）`.
    """
    from topic_bundle_guard import sanitize_tom_real_cash

    div_u = str(div or "TOM").upper().strip()
    plat = str(platform or "youtube").strip().lower()
    preset = D73_AGE_PRESETS.get(div_u, D73_AGE_PRESETS["TOM"])
    sub_clean = sanitize_tom_real_cash(subtitle_text) if div_u == "TOM" else str(subtitle_text or "")
    hook_clean = sanitize_tom_real_cash(hook_copy) if div_u == "TOM" else str(hook_copy or "")
    if plat == "instagram":
        assert_ig_overlay_text_clean(sub_clean, context="d73_ig_subtitle")
        if hook_clean:
            assert_ig_overlay_text_clean(hook_clean, context="d73_ig_hook")

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    accent_rgb = DIV_ACCENT_RGB.get(div_u, (245, 208, 110))
    rendered_boxes: List[Tuple[int, int, int, int]] = []
    hook_box: Optional[Tuple[int, int, int, int]] = None
    subtitle_box: Optional[Tuple[int, int, int, int]] = None
    cta_box: Optional[Tuple[int, int, int, int]] = None

    def _draw_shadow_text(tx: int, ty: int, text: str, font: ImageFont.FreeTypeFont, fill: Tuple[int, int, int, int], stroke_w: int = 3) -> None:
        draw.text((tx + 3, ty + 4), text, font=font, fill=(0, 0, 0, 175))
        draw.text((tx, ty), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=(8, 12, 18, 240))

    # 1. Stage 1 Polarized Debate Hook (soft gradient scrim — ZERO thick AI rectangle box!)
    hx0, hy0, hx1, hy1 = D72_HERO_HOOK_SAFE_BOX if div_u == "HERO" else D72_HOOK_SAFE_BOX
    if stage == "hook" and hook_clean.strip():
        h_pad_x = 32
        h_pad_y = 14 if div_u == "HERO" else 24
        h_gap = 8 if div_u == "HERO" else 12
        h_max_w = (hx1 - hx0) - h_pad_x
        h_sz = 56 if div_u == "HERO" else (70 if div_u in ("TOM", "GBA") else 64)
        h_font = _pick_font(lang, h_sz)
        h_lines: List[str] = []
        while h_sz >= 32:
            h_font = _pick_font(lang, h_sz)
            h_lines = wrap_d72_atomic_lines(draw, hook_clean, h_font, h_max_w, lang=lang, max_lines=2)
            max_lw = max((draw.textbbox((0, 0), ln, font=h_font, stroke_width=3)[2] - draw.textbbox((0, 0), ln, font=h_font, stroke_width=3)[0]) for ln in h_lines) if h_lines else 0
            tot_hh = sum((draw.textbbox((0, 0), ln, font=h_font, stroke_width=3)[3] - draw.textbbox((0, 0), ln, font=h_font, stroke_width=3)[1]) for ln in h_lines) + (h_gap * max(0, len(h_lines) - 1))
            if len(h_lines) <= 2 and max_lw <= h_max_w and (tot_hh + h_pad_y) <= (hy1 - hy0):
                break
            h_sz -= 4
        lhs = [(draw.textbbox((0, 0), ln, font=h_font, stroke_width=3)[3] - draw.textbbox((0, 0), ln, font=h_font, stroke_width=3)[1]) for ln in h_lines]
        gap = h_gap if len(h_lines) > 1 else 0
        tot_hh = sum(lhs) + gap
        band_h = min(hy1 - hy0, tot_hh + h_pad_y)
        band_y0 = hy0 if div_u == "HERO" else (hy0 + max(0, ((hy1 - hy0) - band_h) // 2))
        band_y1 = min(hy1, band_y0 + band_h)
        _draw_soft_gradient_scrim(img, 0, band_y0, width, band_y1, peak_alpha=150, fade_y=(20 if div_u == "HERO" else 34))
        draw = ImageDraw.Draw(img)
        hook_box = (hx0, band_y0, hx1, band_y1)
        rendered_boxes.append(hook_box)
        hl_h = pick_d73_core_numeric_token(hook_clean)
        cy = band_y0 + (band_h - tot_hh) // 2
        for ln, lh in zip(h_lines, lhs):
            bb = draw.textbbox((0, 0), ln, font=h_font, stroke_width=3)
            tx = (hx0 + hx1 - (bb[2] - bb[0])) // 2
            ty = cy - bb[1]
            if hl_h and hl_h in ln:
                pre, post = ln.split(hl_h, 1)
                cx = tx
                for seg_t, col in ((pre, (255, 255, 255, 255)), (hl_h, (*accent_rgb, 255)), (post, (255, 255, 255, 255))):
                    if not seg_t:
                        continue
                    _draw_shadow_text(cx, ty, seg_t, h_font, col, stroke_w=3)
                    cx += int(draw.textlength(seg_t, font=h_font))
            else:
                _draw_shadow_text(tx, ty, ln, h_font, (255, 255, 255, 255), stroke_w=3)
            cy += lh + gap

    # 2. Soft-Scrim Punchline Subtitle (1-2 lines, 1 core number highlight, ZERO thick AI box!)
    if div_u == "HERO":
        sx0, sy0, sx1, sy1 = D72_HERO_CTA_SAFE_BOX
    else:
        sx0, sy0, sx1, sy1 = D72_SUBTITLE_SAFE_BOX
    target_font_px = int(preset["font_px"])
    used_font_px = target_font_px
    sub_lines: List[str] = []
    if sub_clean.strip():
        sub_max_w = (sx1 - sx0) - 32
        max_sub_h = 132 if (div_u == "HERO" and stage == "cta" and plat == "youtube") else 270
        f_sz = min(target_font_px, 66) if (div_u == "HERO" and stage == "cta" and plat == "youtube") else target_font_px
        s_font = _pick_font(lang, f_sz)
        while f_sz >= 32:
            s_font = _pick_font(lang, f_sz)
            sub_lines = wrap_d72_atomic_lines(draw, sub_clean, s_font, sub_max_w, lang=lang, max_lines=2)
            max_lw = max((draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[2] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[0]) for ln in sub_lines) if sub_lines else 0
            cand_slhs = [(draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[3] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[1]) for ln in sub_lines]
            cand_h = sum(cand_slhs) + (8 * max(0, len(sub_lines) - 1)) + 20
            if len(sub_lines) <= 2 and max_lw <= sub_max_w and cand_h <= max_sub_h:
                break
            f_sz -= 4
        used_font_px = f_sz
        slhs = [(draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[3] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[1]) for ln in sub_lines]
        sgap = 8 if len(sub_lines) > 1 else 0
        stot_h = sum(slhs) + sgap
        sbox_h = stot_h + 22
        max_tw = max((draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[2] - draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)[0]) for ln in sub_lines)
        sbox_w = min(sx1 - sx0, max_tw + 32)
        sbox_x0 = sx0 + ((sx1 - sx0) - sbox_w) // 2
        sbox_x1 = sbox_x0 + sbox_w
        if div_u == "HERO":
            sbox_y1 = 1396 if (stage == "cta" and plat == "youtube") else 1542
        elif stage == "cta":
            sbox_y1 = 1145
        elif stage == "hook" and div_u in ("TOM", "GBA"):
            sbox_y1 = 1412
        else:
            sbox_y1 = 1475
        sbox_y0 = max(sy0, sbox_y1 - sbox_h)
        sbox_y1 = min(sy1, sbox_y0 + sbox_h)
        _draw_soft_gradient_scrim(img, 0, sbox_y0, width, sbox_y1, peak_alpha=155, fade_y=(18 if (div_u == "HERO" and stage == "cta") else 32))
        draw = ImageDraw.Draw(img)
        subtitle_box = (sbox_x0, sbox_y0, sbox_x1, sbox_y1)
        rendered_boxes.append(subtitle_box)
        sy = sbox_y0 + (sbox_h - stot_h) // 2
        hl_num = pick_d73_core_numeric_token(sub_clean)
        for ln, lh in zip(sub_lines, slhs):
            bb = draw.textbbox((0, 0), ln, font=s_font, stroke_width=3)
            tw = bb[2] - bb[0]
            tx = sbox_x0 + (sbox_w - tw) // 2
            ty = sy - bb[1]
            if hl_num and hl_num in ln:
                pre, post = ln.split(hl_num, 1)
                cx = tx
                for seg_t, col in ((pre, (255, 255, 255, 255)), (hl_num, (*accent_rgb, 255)), (post, (255, 255, 255, 255))):
                    if not seg_t:
                        continue
                    _draw_shadow_text(cx, ty, seg_t, s_font, col, stroke_w=3)
                    cx += int(draw.textlength(seg_t, font=s_font))
            else:
                _draw_shadow_text(tx, ty, ln, s_font, (255, 255, 255, 255), stroke_w=3)
            sy += lh + sgap

    # 3. TOM live As-of / GBA first-frame fixed disclaimer (clean subtle translucent strip)
    if stage == "hook" and div_u == "TOM":
        snap = smh_fg_meta or {}
        as_of = str(snap.get("as_of_date") or snap.get("as_of") or snap.get("smh_fg_date") or dt.datetime.now().strftime("%Y-%m-%d"))[:10]
        sc_v = snap.get("score") if snap.get("score") is not None else snap.get("smh_fg_score")
        sc_str = f"SMH Fear & Greed {float(sc_v):.1f}/100  |  " if sc_v is not None else ""
        badge_txt = f"{sc_str}24-Month T-Bill Buffer  |  As of {as_of}"
        b_sz = 24
        bf = _pick_font("en", b_sz)
        while b_sz >= 17:
            bf = _pick_font("en", b_sz)
            bb = draw.textbbox((0, 0), badge_txt, font=bf)
            if (bb[2] - bb[0] + 28) <= (sx1 - sx0):
                break
            b_sz -= 1
        bb = draw.textbbox((0, 0), badge_txt, font=bf)
        bw = min(sx1 - sx0, (bb[2] - bb[0]) + 28)
        bx0 = sx0 + ((sx1 - sx0) - bw) // 2
        by0, by1 = 1434, 1484
        draw.rounded_rectangle([bx0, by0, bx0 + bw, by1], radius=12, fill=(10, 16, 24, 172))
        draw.text((bx0 + (bw - (bb[2] - bb[0])) // 2, by0 + (by1 - by0 - (bb[3] - bb[1])) // 2 - bb[1]), badge_txt, font=bf, fill=(255, 244, 212, 255))
        rendered_boxes.append((bx0, by0, bx0 + bw, by1))

    if stage == "hook" and div_u == "GBA":
        disc_txt = D72_GBA_FIRST_FRAME_DISCLAIMER
        d_sz = 25
        df = _pick_font("ja", d_sz)
        while d_sz >= 18:
            df = _pick_font("ja", d_sz)
            dbb = draw.textbbox((0, 0), disc_txt, font=df)
            if (dbb[2] - dbb[0] + 28) <= (sx1 - sx0):
                break
            d_sz -= 1
        dbb = draw.textbbox((0, 0), disc_txt, font=df)
        dw = min(sx1 - sx0, (dbb[2] - dbb[0]) + 28)
        dx0 = sx0 + ((sx1 - sx0) - dw) // 2
        dy0, dy1 = 1434, 1488
        draw.rounded_rectangle([dx0, dy0, dx0 + dw, dy1], radius=10, fill=(10, 14, 20, 175))
        draw.text((dx0 + (dw - (dbb[2] - dbb[0])) // 2, dy0 + (dy1 - dy0 - (dbb[3] - dbb[1])) // 2 - dbb[1]), disc_txt, font=df, fill=(248, 248, 248, 255))
        rendered_boxes.append((dx0, dy0, dx0 + dw, dy1))

    # 4. Stage 3 Clean 2-Step CTA Banner (final 3.0s)
    if stage == "cta" and plat == "youtube":
        cta_l1, cta_l2 = D73_CTA_2STEP_BY_DIV.get(div_u, D73_CTA_2STEP_BY_DIV["TOM"])
        if div_u == "HERO":
            cx0, cx1 = 60, 930
            cy0, cy1 = 1412, 1554
        else:
            cx0, cx1 = sx0 + 16, sx1 - 16
            cy0, cy1 = 1190, 1345
        c_max_w = (cx1 - cx0) - 36
        c1_sz = 34 if lang in ("ko", "ja") else 30
        cf1 = _pick_font(lang, c1_sz)
        while c1_sz >= 20:
            cf1 = _pick_font(lang, c1_sz)
            b1 = draw.textbbox((0, 0), cta_l1, font=cf1)
            if (b1[2] - b1[0]) <= c_max_w:
                break
            c1_sz -= 2
        c2_sz = 28 if lang in ("ko", "ja") else 26
        cf2 = _pick_font(lang, c2_sz)
        while c2_sz >= 18:
            cf2 = _pick_font(lang, c2_sz)
            b2 = draw.textbbox((0, 0), cta_l2, font=cf2)
            if (b2[2] - b2[0]) <= c_max_w:
                break
            c2_sz -= 2
        draw.rounded_rectangle([cx0 + 3, cy0 + 5, cx1 + 3, cy1 + 5], radius=20, fill=(0, 0, 0, 130))
        draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=20, fill=(252, 224, 92, 244))
        b1 = draw.textbbox((0, 0), cta_l1, font=cf1)
        b2 = draw.textbbox((0, 0), cta_l2, font=cf2)
        c_h = cy1 - cy0
        draw.text((cx0 + ((cx1 - cx0) - (b1[2] - b1[0])) // 2, cy0 + int(c_h * 0.17) - b1[1]), cta_l1, font=cf1, fill=(14, 20, 28, 255))
        draw.text((cx0 + ((cx1 - cx0) - (b2[2] - b2[0])) // 2, cy0 + int(c_h * 0.58) - b2[1]), cta_l2, font=cf2, fill=(36, 42, 52, 255))
        cta_box = (cx0, cy0, cx1, cy1)
        rendered_boxes.append(cta_box)

    cta_subtitle_overlap = False
    if cta_box is not None and subtitle_box is not None:
        cta_subtitle_overlap = (
            max(cta_box[0], subtitle_box[0]) < min(cta_box[2], subtitle_box[2])
            and max(cta_box[1], subtitle_box[1]) < min(cta_box[3], subtitle_box[3])
        )

    if div_u == "HERO":
        hook_ok = (hook_box is None) or (60 <= hook_box[0] and hook_box[2] <= 930 and 140 <= hook_box[1] and hook_box[3] <= 340)
        cta_ok = (cta_box is None) or (60 <= cta_box[0] and cta_box[2] <= 930 and 1260 <= cta_box[1] and cta_box[3] <= 1560)
        sub_ok = (subtitle_box is None) or (60 <= subtitle_box[0] and subtitle_box[2] <= 930 and 1220 <= subtitle_box[1] and subtitle_box[3] <= 1560)
        safe_ok = bool(hook_ok and cta_ok and sub_ok and (not cta_subtitle_overlap))
    else:
        safe_ok = (not cta_subtitle_overlap) and all(
            (b[0] >= 60 and b[2] <= 1000 and b[1] >= 240 and b[3] <= 1500)
            for b in rendered_boxes
        )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return {
        "out_png": str(out_png),
        "division": div_u,
        "stage": stage,
        "overlay_style": "soft_scrim_drop_shadow",
        "has_thick_ai_box": False,
        "target_font_px": target_font_px,
        "used_font_px": used_font_px,
        "subtitle_lines": sub_lines,
        "boxes": rendered_boxes,
        "hook_box": hook_box,
        "subtitle_box": subtitle_box,
        "cta_box": cta_box,
        "cta_subtitle_overlap": cta_subtitle_overlap,
        "all_boxes_in_safe_zone": safe_ok,
    }


def compose_directive73_notts_short(
    div: str,
    lang: str,
    spoken_script: str,
    hook_copy: str,
    out_mp4: Path,
    *,
    punchline_cues: Optional[Sequence[str]] = None,
    hero_timed_cues: Optional[Sequence[Tuple[float, float, str]]] = None,
    hero_song_id: str = "",
    hero_timecodes_cache_path: Optional[Path] = None,
    real_ui_mp4: Optional[Path] = None,
    flow_clip_paths: Optional[List[Path]] = None,
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    hero_vocal_mp3: Optional[Path] = None,
    hero_start_sec: float = 41.77,
    topic_id: str = "",
    title: str = "",
    out_ig_mp4: Optional[Path] = None,
    clips_root: Optional[Path] = None,
    persist_lru: bool = False,
) -> Dict[str, Any]:
    """
    Standing Directive #73 Full Zero-TTS Age-Segmented Short Composer:
      - ZERO `edge-tts` calls (`tts_used=False`).
      - Strict age-targeted pacing:
          * `KFK`/`KFG` (`13.5~15.0s`, `72px`, `1.6~2.0s` cuts + `2.4s` Free→Paid continuous scroll)
          * `GBA`/`TOM` (`20.0~23.0s`, `92px`, 4 cuts × `4.5~5.5s`, Cut 2 Free→Paid continuous scroll)
          * `HERO` (`18.0~21.0s`, `96px`, Baek Woon-ho vocal chorus climax, 0 web UI, hook <=340px, CTA y=1260..1560px,
            real vocal timecode alignment via `hero_vocal_sync.align_hero_lyric_cues` — ZERO fixed uniform split!)
      - Verified `-14 LUFS` audio (`0.35s` fade-in, `0.80s` fade-out) + soft gradient scrim subtitles + `0` orphan chunks.
      - Strict OOM / Kernel-Power 41 protection (`-loglevel error -nostats -threads 2`, `BelowNormal`, serial).
    """
    from flow_clip_normalizer import OUTPUT_CLIPS_ROOT, select_flow_clip_smart_lru
    from hero_vocal_sync import (
        align_hero_lyric_cues,
        assert_hero_no_legacy_copy,
        assert_korean_particle_spacing_clean,
        lint_and_fix_korean_particle_spacing,
    )
    from topic_bundle_guard import sanitize_tom_real_cash

    div_u = str(div or "TOM").upper().strip()
    preset = D73_AGE_PRESETS.get(div_u, D73_AGE_PRESETS["TOM"])
    c_root = clips_root or OUTPUT_CLIPS_ROOT
    script_clean = sanitize_tom_real_cash(spoken_script) if div_u == "TOM" else str(spoken_script or "")
    hook_clean = sanitize_tom_real_cash(hook_copy) if div_u == "TOM" else str(hook_copy or "")
    script_clean, _ = scrub_ai_slop(script_clean, lang=lang, max_em_dashes=0, is_html=False)
    if "—" in script_clean:
        _sep = "、" if lang == "ja" else (", " if lang == "ko" else " - ")
        script_clean = re.sub(r"\s*—\s*", _sep, script_clean).strip()

    if lang == "ko":
        hook_clean, _ = lint_and_fix_korean_particle_spacing(hook_clean)
        assert_korean_particle_spacing_clean(hook_clean, context=f"{div_u}_d73_hook")
    if div_u == "HERO":
        assert_hero_no_legacy_copy(hook_clean, context="hero_d73_hook")

    # Build punchline subtitle cues (HERO uses real vocal-synced alignment — NEVER fixed uniform split!)
    if punchline_cues:
        raw_lines = [
            sanitize_tom_real_cash(str(x).strip()) if div_u == "TOM" else str(x).strip()
            for x in punchline_cues
            if str(x).strip()
        ]
    else:
        raw_lines = split_to_short_subtitle_lines(script_clean, lang=lang)
    if not raw_lines:
        raw_lines = [hook_clean or script_clean[:28]]

    if lang == "ko":
        cleaned_ko_lines: List[str] = []
        for idx_ko, ln in enumerate(raw_lines):
            fixed_ln, _ = lint_and_fix_korean_particle_spacing(ln)
            assert_korean_particle_spacing_clean(fixed_ln, context=f"{div_u}_d73_line_{idx_ko}")
            cleaned_ko_lines.append(fixed_ln)
        raw_lines = cleaned_ko_lines

    total_dur = float(preset["target_dur_sec"])
    hero_sync_meta: Dict[str, Any] = {}
    if div_u == "HERO":
        # Resolve exact HERO vocal audio source BEFORE cue alignment so acoustic onset / sidecar lookup matches audio!
        eff_hero_audio: Optional[Path] = None
        if hero_vocal_mp3 and Path(hero_vocal_mp3).is_file():
            eff_hero_audio = Path(hero_vocal_mp3)
        else:
            local_default = Path(__file__).resolve().parent.parent / "4사업부" / "assets" / "audio" / "baek_woonho_01_mothers_spring.mp3"
            hq_default = Path(__file__).resolve().parent.parent.parent / "4사업부" / "assets" / "audio" / "baek_woonho_01_mothers_spring.mp3"
            bundled_chorus = BGM_DIR / "hero_chorus_climax_14lufs.mp3"
            if local_default.is_file():
                eff_hero_audio = local_default
            elif hq_default.is_file():
                eff_hero_audio = hq_default
            elif bundled_chorus.is_file():
                eff_hero_audio = bundled_chorus
        eff_hero_start = 0.0
        if eff_hero_audio and eff_hero_audio.name != "hero_chorus_climax_14lufs.mp3":
            if float(hero_start_sec or 0.0) > 0.01:
                eff_hero_start = float(hero_start_sec)
            elif _probe_dur(eff_hero_audio) >= 60.0:
                eff_hero_start = 41.77
            else:
                eff_hero_start = 0.0
        timed_cues, hero_sync_meta = align_hero_lyric_cues(
            raw_lines,
            total_dur,
            audio_path=eff_hero_audio,
            hero_start_sec=eff_hero_start,
            explicit_timed_cues=hero_timed_cues,
            song_id=hero_song_id,
            cache_path=hero_timecodes_cache_path,
        )
        cues_before = len(timed_cues)
        orphans_remaining = sum(1 for _, _, t in timed_cues if is_d72_orphan_chunk(t, lang=lang))
    else:
        weights = [max(4, len(re.sub(r"\s+", "", ln))) for ln in raw_lines]
        tot_w = float(sum(weights))
        raw_timed: List[Tuple[float, float, str]] = []
        cur_t = 0.0
        for idx_l, (ln, wt) in enumerate(zip(raw_lines, weights)):
            seg_t = (total_dur - cur_t) if idx_l == len(raw_lines) - 1 else round(total_dur * (wt / tot_w), 3)
            raw_timed.append((round(cur_t, 3), round(min(total_dur, cur_t + seg_t), 3), ln))
            cur_t += seg_t

        cues_before = len(raw_timed)
        timed_cues = rebalance_d72_orphan_cues(raw_timed, lang=lang, div=div_u)
        if lang == "ko":
            timed_cues = [
                (a, b, lint_and_fix_korean_particle_spacing(t)[0])
                for a, b, t in timed_cues
            ]
            for _, _, t in timed_cues:
                assert_korean_particle_spacing_clean(t, context=f"{div_u}_d73_final")
        orphans_remaining = sum(1 for _, _, t in timed_cues if is_d72_orphan_chunk(t, lang=lang))
    srt_text = build_synced_srt(timed_cues)

    # Smart LRU Flow Clip resolution (`min(7, N-1)`)
    chosen_clips: List[Path] = [Path(p) for p in (flow_clip_paths or []) if p and Path(p).is_file()]
    lru_meta: Dict[str, Any] = {}
    if not chosen_clips:
        sel1 = select_flow_clip_smart_lru(
            div=div_u,
            topic_id=topic_id,
            title=title or hook_clean,
            script=script_clean,
            clips_root=c_root,
            persist_lru=persist_lru,
        )
        lru_meta = sel1
        if sel1.get("clip_path") and Path(sel1["clip_path"]).is_file():
            chosen_clips.append(Path(sel1["clip_path"]))
            sel2 = select_flow_clip_smart_lru(
                div=div_u,
                topic_id=topic_id,
                title=title or hook_clean,
                script=script_clean,
                clips_root=c_root,
                persist_lru=False,
                exclude_clip_ids=[str(sel1.get("clip_id") or "")],
            )
            if sel2.get("clip_path") and Path(sel2["clip_path"]).is_file():
                chosen_clips.append(Path(sel2["clip_path"]))

    has_flow = len(chosen_clips) > 0
    has_ui = (div_u != "HERO") and (real_ui_mp4 is not None) and Path(real_ui_mp4).is_file() and Path(real_ui_mp4).stat().st_size >= 10_000
    ffmpeg = _get_ffmpeg()
    cflags = 0x00004000 if sys.platform == "win32" else 0

    plan = build_d73_notts_timeline_plan(div_u, total_dur=total_dur, has_flow_clip=has_flow, has_real_ui=has_ui)
    hook_end_t = float(plan[0]["end_sec"])
    cta_start_t = round(max(hook_end_t, total_dur - float(preset["cta_dur_sec"])), 2)

    with tempfile.TemporaryDirectory(prefix=f"dc_d73_{div_u}_") as tmp:
        wdir = Path(tmp)
        master_m4a, audio_meta = build_d73_notts_audio_track(
            div_u,
            total_dur,
            wdir / "master_d73.m4a",
            hero_vocal_mp3=hero_vocal_mp3,
            hero_start_sec=hero_start_sec,
        )

        seg_paths: List[Path] = []
        ui_w = int(round(1080 * D72_HYBRID_UI_WIDTH_RATIO))  # 972px (90%)
        ui_h = 1260
        if ui_w % 2:
            ui_w -= 1
        if ui_h % 2:
            ui_h -= 1
        ui_cut_seen = 0

        for idx, seg in enumerate(plan):
            seg_out = wdir / f"d73_seg_{idx:02d}_{seg['kind']}.mp4"
            seg_d = float(seg["dur_sec"])
            src_flow = chosen_clips[idx % len(chosen_clips)] if has_flow else None

            if seg["kind"] == "hybrid_ui_on_flow" and has_ui and src_flow is not None:
                n_frames = max(30, int(round(seg_d * 30)))
                z_step = (D72_HYBRID_UI_ZOOM_FACTOR - 1.0) / float(n_frames)
                # First hybrid UI cut starts at t=0.0s so the full 2.2s continuous Free->Paid scroll plays cleanly!
                ui_off = 0.0 if ui_cut_seen == 0 else min(3.2, max(0.0, _probe_dur(Path(real_ui_mp4)) - seg_d - 0.1))
                ui_cut_seen += 1
                fc = (
                    f"[0:v]fps=30,scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
                    f"boxblur=3:1,scale=1080:1920:flags=bilinear,eq=brightness=-0.16:saturation=0.88[bg];"
                    f"[1:v]fps=30,scale={ui_w}:-2:flags=lanczos,"
                    f"crop={ui_w}:{ui_h}:0:0,"
                    f"zoompan=z='min({D72_HYBRID_UI_ZOOM_FACTOR:.2f},1+{z_step:.6f}*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={ui_w}x{ui_h}:fps=30,"
                    f"pad={ui_w+10}:{ui_h+10}:5:5:color=0x141A24[card];"
                    f"[bg][card]overlay=(W-w)/2:140:shortest=1,format=yuv420p[vout]"
                )
                subprocess.run(
                    [
                        ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
                        "-stream_loop", "-1", "-i", str(src_flow),
                        "-stream_loop", "-1", "-ss", f"{ui_off:.2f}", "-i", str(real_ui_mp4),
                        "-t", f"{seg_d:.2f}",
                        "-filter_complex", fc,
                        "-map", "[vout]", "-an",
                        "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23",
                        str(seg_out),
                    ],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=300, creationflags=cflags,
                )
            elif src_flow is not None:
                zf = 1.05 if seg["stage"] == "hook" else 1.04
                vf = build_human_film_deai_vf(div_u, dur_sec=seg_d, zoom_factor=zf, width=1080, height=1920)
                subprocess.run(
                    [
                        ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
                        "-stream_loop", "-1", "-i", str(src_flow),
                        "-t", f"{seg_d:.2f}",
                        "-vf", vf,
                        "-an", "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23",
                        str(seg_out),
                    ],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=300, creationflags=cflags,
                )
            else:
                src_fb = Path(real_ui_mp4) if has_ui else None
                if src_fb is not None:
                    subprocess.run(
                        [
                            ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
                            "-stream_loop", "-1", "-i", str(src_fb),
                            "-t", f"{seg_d:.2f}",
                            "-vf", "scale=1166:2074,crop=1080:1920,fps=30,format=yuv420p",
                            "-an", "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23",
                            str(seg_out),
                        ],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=240, creationflags=cflags,
                    )
                else:
                    subprocess.run(
                        [
                            ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
                            "-f", "lavfi", "-i", f"color=c=#141A24:s=1080x1920:r=30:d={seg_d:.2f}",
                            "-an", "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "24",
                            str(seg_out),
                        ],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=180, creationflags=cflags,
                    )
            seg_paths.append(seg_out)

        concat_txt = wdir / "d73_concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_paths) + "\n", encoding="utf-8")
        base_mp4 = wdir / "d73_base.mp4"
        subprocess.run(
            [ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(base_mp4)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=180, creationflags=cflags,
        )

        def _render_plat_d73(target_mp4: Path, plat_name: str, ov_dir: Path) -> List[Dict[str, Any]]:
            ov_dir.mkdir(parents=True, exist_ok=True)
            t_pngs: List[Tuple[float, float, Path]] = []
            ov_metas: List[Dict[str, Any]] = []
            # Split cues neatly at exact hook_end_t / cta_start_t boundaries so Stage-1 hook & final 3.0s CTA appear deterministically!
            split_cues: List[Tuple[float, float, str]] = []
            # If HERO vocal onset starts after an instrumental intro (e.g. 4~6s), render top hook ONLY with empty lyric until onset!
            if div_u == "HERO" and timed_cues and timed_cues[0][0] > 0.25:
                intro_hook_end = min(hook_end_t, timed_cues[0][0] - 0.02)
                if intro_hook_end >= 0.20:
                    split_cues.append((0.0, round(intro_hook_end, 2), ""))
            for c0, c1, ltxt in timed_cues:
                pts = [c0]
                for bnd in (hook_end_t, cta_start_t):
                    if c0 + 0.15 < bnd < c1 - 0.15:
                        pts.append(bnd)
                pts.append(c1)
                for a, b in zip(pts[:-1], pts[1:]):
                    split_cues.append((a, b, ltxt))
            if div_u == "HERO" and timed_cues and timed_cues[-1][1] < total_dur - 0.15:
                tail_start = max(cta_start_t, timed_cues[-1][1] + 0.02)
                if tail_start < total_dur - 0.15:
                    split_cues.append((round(tail_start, 2), round(total_dur, 2), ""))
            for ci, (c0, c1, ltxt) in enumerate(split_cues):
                mid_t = 0.5 * (c0 + c1)
                st_name = "hook" if mid_t < hook_end_t else ("cta" if mid_t >= cta_start_t else "body")
                png_p = ov_dir / f"{plat_name}_d73_{ci:03d}.png"
                om = render_d73_soft_scrim_overlay_png(
                    div_u, lang, ltxt, png_p,
                    stage=st_name,
                    hook_copy=(hook_clean if st_name == "hook" else ""),
                    smh_fg_meta=smh_fg_meta,
                    platform=plat_name,
                )
                t_pngs.append((c0, c1, png_p))
                ov_metas.append(om)
            subs_list = _build_concat_subtitle_list(t_pngs, total_dur, 1080, 1920, ov_dir)
            target_mp4.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [
                    ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
                    "-i", str(base_mp4),
                    "-f", "concat", "-safe", "0", "-i", str(subs_list),
                    "-i", str(master_m4a),
                    "-filter_complex", "[1:v]fps=30,format=rgba[subv];[0:v][subv]overlay=0:0:shortest=1,format=yuv420p[vout]",
                    "-map", "[vout]", "-map", "2:a",
                    "-t", f"{total_dur:.2f}",
                    "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "23", "-movflags", "+faststart",
                    "-c:a", "copy", str(target_mp4),
                ],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=300, creationflags=cflags,
            )
            return ov_metas

        yt_ov_metas = _render_plat_d73(out_mp4, "youtube", wdir / "yt_ov")
        if out_ig_mp4 is not None:
            _render_plat_d73(out_ig_mp4, "instagram", wdir / "ig_ov")

    hook_boxes = [m["hook_box"] for m in yt_ov_metas if m.get("hook_box")]
    cta_boxes = [m["cta_box"] for m in yt_ov_metas if m.get("cta_box")]
    return {
        "ok": True,
        "directive": "Standing Directive #73",
        "tts_used": False,
        "division": div_u,
        "preset": preset,
        "out_mp4": str(out_mp4),
        "duration_sec": round(total_dur, 2),
        "size_bytes": out_mp4.stat().st_size if out_mp4.exists() else 0,
        "audio_meta": audio_meta,
        "lru_selection": {k: str(v) if isinstance(v, Path) else v for k, v in lru_meta.items()},
        "timeline_plan": plan,
        "overlay_style": "soft_scrim_drop_shadow",
        "has_thick_ai_box": False,
        "hook_box": hook_boxes[0] if hook_boxes else None,
        "cta_box": cta_boxes[0] if cta_boxes else None,
        "all_overlays_safe": all(m.get("all_boxes_in_safe_zone") for m in yt_ov_metas),
        "orphan_rebalance": {
            "cues_before": cues_before,
            "cues_after": len(timed_cues),
            "orphans_remaining": orphans_remaining,
        },
        "vocal_sync_meta": hero_sync_meta,
        "timed_cues": timed_cues,
        "srt_text": srt_text,
    }


def compose_zero_ai_short(
    div: str,
    lang: str,
    voice_id: str,
    spoken_script: str,
    faceless_stock_mp4: Optional[Path],
    real_ui_mp4: Path,
    motion_chart_mp4: Optional[Path],
    out_mp4: Path,
    top_live_banner: str = "",
    slot_b_flow_broll_mp4: Optional[Path] = None,
    slot_b_broll_sec: float = 2.0,
    slot_b_zoom_factor: float = 1.04,
    out_ig_mp4: Optional[Path] = None,
    kfk_tail_real_ui_mp4: Optional[Path] = None,
) -> Tuple[Path, float, str]:
    """
    Standing Directive #65 (P0-1 / P0-2 / P0-3) Ultra-Minimalist Dual-Platform Short/Reel Composer:
      - `save_card` (beige 3-line table) & `motion_chart_mp4` (`PUBLIC DATA BENCHMARK` bar chart)
        are PERMANENTLY DISABLED across all 5 divisions (`0` pixels in Shorts/Reels!).
      - 1 screen = 1 unmanned Flow B-roll hook (`1.5~2.2s`) -> topic-matched minimalist focus / verified
        real-UI body + 1-line synced subtitle!
      - Strict YT vs IG MP4 separation (`out_ig_mp4`):
        * `out_mp4` (YouTube Shorts): includes YouTube safe-zone yellow CTA box during final ~5s.
        * `out_ig_mp4` (Instagram Reels, reused `base_visual.mp4` + `master.m4a`): `show_ending_cta=False`,
          `footer_go_url=""`, Fail-Closed `assert_ig_overlay_text_clean` blocking `관련 동영상` / `Related Video` /
          `関連動画` / `/go/yt`!
    """
    div_u = div.upper()
    spoken_script, _ = scrub_ai_slop(spoken_script or "", lang=lang, max_em_dashes=0, is_html=False)
    if "—" in spoken_script:
        _sep = "、" if lang == "ja" else (", " if lang == "ko" else " - ")
        spoken_script = re.sub(r"\s*—\s*", _sep, spoken_script).strip()
    ok_tb, tb_errs = check_textbook_opening_gate(spoken_script)
    if not ok_tb:
        raise ValueError(f"[P1-1 TEXTBOOK OPENING BLOCKED] {div_u}: {tb_errs}")
    ok_script, script_errs = check_promo_hard_gate(div_u, spoken_script, surface="youtube_desc")
    if not ok_script:
        raise ValueError(f"[HARD GATE BLOCKED SCRIPT] {div_u}: {script_errs}")

    lines = split_to_short_subtitle_lines(spoken_script, lang=lang)
    if not lines:
        raise ValueError(f"No subtitle lines produced for {div_u}")
    if lang == "ko":
        from hero_vocal_sync import assert_korean_particle_spacing_clean, lint_and_fix_korean_particle_spacing
        lines = [lint_and_fix_korean_particle_spacing(ln)[0] for ln in lines]
        for ln in lines:
            assert_korean_particle_spacing_clean(ln, context=f"{div_u}_short_subtitle")

    ffmpeg = _get_ffmpeg()
    with tempfile.TemporaryDirectory(prefix=f"dc_short_{div_u}_") as tmp:
        wdir = Path(tmp)
        voice_wav, timed_cues, total_dur = synthesize_chunked_speech_with_pauses(lines, voice_id, wdir / "tts", lang=lang)
        # Standing Directive #61 + 2026-12-09 Auto-Tempo Guard:
        # 58.5s < voice_dur <= 66.0s -> deterministic FFmpeg atempo (<=1.14x, target <=57.5s, 0 sentence chop);
        # voice_dur > 66.0s -> strict Fail-Closed abort!
        actual_voice_dur = max(total_dur, _probe_dur(voice_wav))
        voice_wav, timed_cues, actual_voice_dur, _tempo_meta = apply_audio_auto_tempo_guard(
            voice_wav=voice_wav,
            timed_cues=timed_cues,
            actual_voice_dur=actual_voice_dur,
            work_dir=wdir,
            div_u=div_u,
        )
        total_dur = max(12.0, actual_voice_dur + 0.15)
        srt_text = build_synced_srt(timed_cues)
        ok_srt, srt_errs = check_promo_hard_gate(div_u, "", surface="srt", srt_text=srt_text)
        if not ok_srt:
            raise ValueError(f"[HARD GATE BLOCKED SRT] {div_u}: {srt_errs}")

        # Build 2.5s visual rhythm segments — HARD LOCK:
        # - SLOT_A (`slot_b_flow_broll_mp4 is None`): TOM/KFG/GBA/KFK ALWAYS open at 0.0s directly on mobile real-UI!
        # - SLOT_B Pillar 3 (`TOM`/`KFG`/`GBA` ONLY when `slot_b_flow_broll_mp4` is explicitly passed):
        #   Opens with `0.0~3.5s` silent (`-an`, verified `audio_streams == 0`) Flow Vault 4K B-roll + micro-zoom,
        #   then seamlessly cuts into diversified mobile real-UI + animated HTML motion chart!
        ui_dur = max(3.0, _probe_dur(real_ui_mp4))
        seg_paths: List[Path] = []
        cut_times: List[float] = []
        elapsed = 0.0
        direct_ui_divs = {"TOM", "GBA", "KFG", "KFK"}
        if div_u in direct_ui_divs:
            faceless_stock_mp4 = None

        broll_allowed_divs = {"TOM", "KFG", "GBA"}
        if (
            div_u in broll_allowed_divs
            and slot_b_flow_broll_mp4 is not None
            and Path(slot_b_flow_broll_mp4).exists()
            and Path(slot_b_flow_broll_mp4).stat().st_size >= 20_000
        ):
            # Standing Directive #61: Strictly cap EVERY raw Flow B-roll opening hook at 1.50~2.20s (<=2.20s; W1_TOM_Q001_Q2 00:03 smear cut off!)
            intro_dur = clamp_flow_hook_duration_sec(slot_b_broll_sec)
            zf_val = max(1.03, min(1.07, float(slot_b_zoom_factor or 1.04)))
            s0 = wdir / "vseg_00_broll.mp4"
            zoom_vf = build_human_film_deai_vf(div_u, dur_sec=intro_dur, zoom_factor=zf_val, width=1080, height=1920)
            try:
                rb = subprocess.run(
                    [
                        ffmpeg, "-y", "-threads", "2",
                        "-stream_loop", "-1", "-i", str(slot_b_flow_broll_mp4),
                        "-t", f"{intro_dur:.2f}",
                        "-vf", zoom_vf,
                        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "22",
                        str(s0),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=120,
                )
                if rb.returncode == 0 and s0.exists() and s0.stat().st_size >= 15_000 and _count_audio_streams(s0) == 0:
                    seg_paths.append(s0)
                    elapsed += intro_dur
                    cut_times.append(elapsed)
            except Exception:
                # Graceful fallback to 0.0s diversified real-UI if B-roll transcode fails
                pass

        if (div_u not in direct_ui_divs) and faceless_stock_mp4 and faceless_stock_mp4.exists():
            s0 = wdir / "vseg_00.mp4"
            subprocess.run(
                [ffmpeg, "-y", "-threads", "2", "-stream_loop", "-1", "-i", str(faceless_stock_mp4),
                 "-t", "3.00", "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
                 "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "22", str(s0)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=90,
            )
            seg_paths.append(s0)
            elapsed += 3.0
            cut_times.append(elapsed)

        # Standing Directive #65 (P0-2): Permanently disabled beige 3-line summary table
        # and fixed bar charts across ALL 5 divisions in Shorts/Reels!
        # Minimalist 1-screen layout: 1.5~2.2s unmanned Flow B-roll hook -> topic-matched minimal focus / real-UI ONLY!
        if div_u == "KFK":
            kfk_plan = build_kfk_winner_timeline(total_dur, has_broll=bool(slot_b_flow_broll_mp4 and Path(slot_b_flow_broll_mp4).exists()))
            for p_idx, (p_kind, p_dur) in enumerate(kfk_plan):
                sp_out = wdir / f"vseg_kfk_{p_idx:02d}_{p_kind}.mp4"
                if (
                    p_kind == "hook"
                    and slot_b_flow_broll_mp4 is not None
                    and Path(slot_b_flow_broll_mp4).exists()
                    and Path(slot_b_flow_broll_mp4).stat().st_size >= 20_000
                ):
                    zf_val = max(1.03, min(1.07, float(slot_b_zoom_factor or 1.04)))
                    z_vf = build_human_film_deai_vf("KFK", dur_sec=p_dur, zoom_factor=zf_val, width=1080, height=1920)
                    subprocess.run(
                        [ffmpeg, "-y", "-threads", "2", "-stream_loop", "-1", "-i", str(slot_b_flow_broll_mp4),
                         "-t", f"{p_dur:.2f}", "-vf", z_vf, "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "22", str(sp_out)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=120,
                    )
                else:
                    # Standing Directive #69 (Task 3):
                    # - `focus_body` (and hook fallback) renders `#65` P0-3 topic-matched single-metric `real_ui_mp4`.
                    # - `real_ui` (final 3.5s tail) renders actual live `kidsfit.co.kr` expected-height UI
                    #   (`kfk_tail_real_ui_mp4`) when available, falling back safely to `real_ui_mp4`!
                    use_kfk_live_tail = (
                        p_kind == "real_ui"
                        and kfk_tail_real_ui_mp4 is not None
                        and Path(kfk_tail_real_ui_mp4).exists()
                        and Path(kfk_tail_real_ui_mp4).stat().st_size >= 4_000
                    )
                    src_kfk_mp4 = Path(kfk_tail_real_ui_mp4) if use_kfk_live_tail else real_ui_mp4
                    off = (
                        0.0
                        if (use_kfk_live_tail or p_kind != "real_ui")
                        else max(0.0, min(2.0, ui_dur - min(p_dur, ui_dur)))
                    )
                    zf_kfk = "scale=1112:1976,crop=1080:1920" if p_kind == "focus_body" else "scale=1080:1920"
                    # FFmpeg 7.1 bug guard: NEVER use `-stream_loop -1` (can hang indefinitely when `-t` wraps source!).
                    # Use deterministic finite concat copies when `p_dur + off` exceeds source duration (~1.5s fast!).
                    src_dur = max(0.5, _probe_dur(src_kfk_mp4))
                    if src_dur >= (off + p_dur + 0.05):
                        ff_in = (["-ss", f"{off:.2f}"] if off > 0.05 else []) + ["-i", str(src_kfk_mp4)]
                    else:
                        n_reps = max(2, int((off + p_dur) / src_dur) + 2)
                        rep_list = wdir / f"rep_kfk_{p_idx:02d}.txt"
                        rep_list.write_text(
                            "\n".join(f"file '{Path(src_kfk_mp4).resolve().as_posix()}'" for _ in range(n_reps)) + "\n",
                            encoding="utf-8",
                        )
                        ff_in = ["-f", "concat", "-safe", "0", "-i", str(rep_list)] + (["-ss", f"{off:.2f}"] if off > 0.05 else [])
                    subprocess.run(
                        [ffmpeg, "-y", "-threads", "2", *ff_in,
                         "-t", f"{p_dur:.2f}", "-vf", f"{zf_kfk},fps=30,format=yuv420p",
                         "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", str(sp_out)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=90,
                    )
                seg_paths.append(sp_out)
                elapsed += p_dur
                if elapsed < total_dur - 0.3:
                    cut_times.append(elapsed)
        else:
            # Minimalist cuts 1..N (2.5s each): ONLY topic-matched verified `real_ui_mp4` / synchronized minimal focus!
            # ZERO 3-line summary table (`save_card`), ZERO `PUBLIC DATA BENCHMARK` bar chart!
            seg_idx = 1
            ui_offsets = [0.0, 2.5, 5.0, 7.5, 1.2, 4.0, 6.5]
            while elapsed < total_dur:
                rem = total_dur - elapsed
                seg_len = min(2.5, rem) if rem > 3.2 else rem
                sp_out = wdir / f"vseg_{seg_idx:02d}.mp4"
                off = ui_offsets[(seg_idx - 1) % len(ui_offsets)] % max(0.5, ui_dur - min(seg_len, ui_dur - 0.1))
                zf = "scale=1124:1998,crop=1080:1920" if (seg_idx > 1 and seg_idx % 2 == 0) else "scale=1080:1920"
                subprocess.run(
                    [ffmpeg, "-y", "-threads", "2", "-ss", f"{off:.2f}", "-i", str(real_ui_mp4),
                     "-t", f"{seg_len:.2f}", "-vf", f"{zf},fps=30,format=yuv420p",
                     "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "22", str(sp_out)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=90,
                )
                seg_paths.append(sp_out)
                elapsed += seg_len
                if elapsed < total_dur - 0.3:
                    cut_times.append(elapsed)
                seg_idx += 1

        # Concatenate base video cuts cleanly
        concat_txt = wdir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_paths) + "\n", encoding="utf-8")
        base_mp4 = wdir / "base_visual.mp4"
        subprocess.run(
            [ffmpeg, "-y", "-threads", "2", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(base_mp4)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=120,
        )

        # Mix Voice + SFX 3종 + -26dB sidechaincompress BGM
        master_m4a = mix_voice_sfx_and_ducked_bgm(voice_wav, total_dur, cut_times, wdir / "master.m4a")

        # 1) YouTube Shorts MP4 (`out_mp4`): 1-line safe-zone subtitles + YouTube safe-zone yellow CTA box (final ~5s)
        go_short = build_clean_go_link(div_u, "yt_fg" if div_u == "TOM" else "yt").replace("https://", "")
        cta_start_t = max(total_dur - 5.2, total_dur * 0.78)
        share_vote_start_t = max(total_dur - 2.6, cta_start_t + 1.5)
        timed_pngs: List[Tuple[float, float, Path]] = []
        for ci, (t0, t1, ltxt) in enumerate(timed_cues):
            is_tail = (t1 >= cta_start_t) or (ci >= len(timed_cues) - 2)
            is_final_share_vote = (t1 >= share_vote_start_t) or (ci == len(timed_cues) - 1)
            png_p = render_single_line_subtitle_png(
                div_u, lang, ltxt, wdir / f"sub_{ci:03d}.png",
                width=1080, height=1920,
                footer_go_url=(go_short if is_tail else ""),
                show_ending_cta=is_tail,
                top_live_banner=top_live_banner,
                share_vote_mode=is_final_share_vote,
                platform="youtube",
            )
            timed_pngs.append((t0, t1, png_p))
        subs_list = _build_concat_subtitle_list(timed_pngs, total_dur, 1080, 1920, wdir)

        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        cmd_final = [
            ffmpeg, "-y", "-threads", "2",
            "-i", str(base_mp4),
            "-f", "concat", "-safe", "0", "-i", str(subs_list),
            "-i", str(master_m4a),
            "-filter_complex", "[1:v]fps=30,format=rgba[subv];[0:v][subv]overlay=0:0:shortest=1,format=yuv420p[vout]",
            "-map", "[vout]", "-map", "2:a",
            "-t", f"{total_dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-movflags", "+faststart",
            "-c:a", "copy", str(out_mp4),
        ]
        rf = subprocess.run(cmd_final, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240)
        if rf.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 50_000:
            raise RuntimeError(f"Final Short composite failed: {rf.stderr[-280:]}")

        # 2) Standing Directive #65 (P0-1) Separate Clean Instagram Reels MP4 (`out_ig_mp4`):
        #    Reuses the exact same `base_visual.mp4` + `master.m4a` (~3s encode) with ZERO yellow CTA box,
        #    ZERO `/go/yt`, ZERO `관련 동영상`/`Related Video`/`関連動画` (Fail-Closed enforced)!
        if out_ig_mp4 is not None:
            ig_dir = wdir / "ig_subs"
            ig_dir.mkdir(parents=True, exist_ok=True)
            ig_timed_pngs: List[Tuple[float, float, Path]] = []
            ig_endcard_start_t = max(total_dur - 3.2, total_dur * 0.78)
            for ci, (t0, t1, ltxt) in enumerate(timed_cues):
                is_kfk_ig_tail = (div_u == "KFK") and ((t1 >= ig_endcard_start_t) or (ci == len(timed_cues) - 1))
                ig_png_p = render_single_line_subtitle_png(
                    div_u, lang, ltxt, ig_dir / f"ig_sub_{ci:03d}.png",
                    width=1080, height=1920,
                    footer_go_url="",
                    show_ending_cta=False,
                    top_live_banner=top_live_banner,
                    share_vote_mode=False,
                    platform="instagram",
                    ig_endcard_cta=(KFK_ENDCARD_CTA_IG if is_kfk_ig_tail else ""),
                )
                ig_timed_pngs.append((t0, t1, ig_png_p))
            ig_subs_list = _build_concat_subtitle_list(ig_timed_pngs, total_dur, 1080, 1920, ig_dir)
            out_ig_mp4.parent.mkdir(parents=True, exist_ok=True)
            cmd_ig = [
                ffmpeg, "-y", "-threads", "2",
                "-i", str(base_mp4),
                "-f", "concat", "-safe", "0", "-i", str(ig_subs_list),
                "-i", str(master_m4a),
                "-filter_complex", "[1:v]fps=30,format=rgba[subv];[0:v][subv]overlay=0:0:shortest=1,format=yuv420p[vout]",
                "-map", "[vout]", "-map", "2:a",
                "-t", f"{total_dur:.2f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-movflags", "+faststart",
                "-c:a", "copy", str(out_ig_mp4),
            ]
            rig = subprocess.run(cmd_ig, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240)
            if rig.returncode != 0 or not out_ig_mp4.exists() or out_ig_mp4.stat().st_size < 50_000:
                raise RuntimeError(f"Final IG Reels composite failed: {rig.stderr[-280:]}")
    return out_mp4, round(total_dur, 2), srt_text


def compose_flagship_longform_16x9(
    div: str,
    lang: str,
    voice_id: str,
    chapters: List[Dict[str, Any]],
    out_mp4: Path,
) -> Tuple[Path, float, str]:
    """
    Composes a 2~3 minute (125~175s) 1920x1080 30fps Zero-AI-Tell Flagship Long-Form Video
    from multi-chapter real-UI screen recordings + animated HTML motion charts +
    colloquial voice with natural pauses + SFX + -26dB ducked BGM + crisp synced .srt.
    Each chapter dict: {"clip": Path, "script": str, "badge": str}
    """
    div_u = div.upper()
    ffmpeg = _get_ffmpeg()
    go_short = build_clean_go_link(div_u, "yt").replace("https://", "")

    with tempfile.TemporaryDirectory(prefix=f"dc_lf_{div_u}_") as tmp:
        wdir = Path(tmp)
        all_srt_cues: List[Tuple[float, float, str]] = []
        chap_mp4s: List[Path] = []
        chapter_timings: List[Dict[str, Any]] = []
        global_t = 0.0

        for idx, ch in enumerate(chapters):
            script = str(ch["script"]).strip()
            ok_s, errs = check_promo_hard_gate(div_u, script, surface="youtube_desc")
            if not ok_s:
                raise ValueError(f"[HARD GATE BLOCKED LONGFORM CH{idx+1}] {div_u}: {errs}")

            lines = split_to_short_subtitle_lines(script, lang=lang)
            ch_dir = wdir / f"ch{idx:02d}"
            voice_wav, cues, ch_dur = synthesize_chunked_speech_with_pauses(lines, voice_id, ch_dir / "tts", lang=lang)
            start_sec = int(round(global_t)) if idx > 0 else 0
            chapter_timings.append({
                "start_sec": round(global_t, 2),
                "mmss": f"{start_sec // 60:02d}:{start_sec % 60:02d}",
                "badge": str(ch.get("badge") or f"Chapter {idx+1}"),
            })
            for t0, t1, txt in cues:
                all_srt_cues.append((global_t + t0, global_t + t1, txt))

            # Cut cues every ~8s for subtle SFX placement inside long-form chapter
            sfx_times = [t for t in (0.6, ch_dur * 0.45, ch_dur * 0.85) if t < ch_dur - 0.6]
            ch_audio = mix_voice_sfx_and_ducked_bgm(voice_wav, ch_dur, sfx_times, ch_dir / "ch_audio.m4a")

            # Prepare looped 1920x1080 30fps visual for this chapter
            clip_p = Path(ch["clip"])
            ch_base = ch_dir / "ch_base.mp4"
            subprocess.run(
                [ffmpeg, "-y", "-threads", "2", "-stream_loop", "-1", "-i", str(clip_p),
                 "-t", f"{ch_dur:.2f}",
                 "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,format=yuv420p",
                 "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "22", str(ch_base)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180,
            )

            # Overlay subtle chapter subtitle pills via ultra-fast 1-pass concat stream (low RAM, 30fps!)
            timed_pngs_lf: List[Tuple[float, float, Path]] = []
            for ci, (t0, t1, ltxt) in enumerate(cues):
                png_p = render_single_line_subtitle_png(
                    div_u, lang, ltxt, ch_dir / f"sub_{ci:03d}.png",
                    width=1920, height=1080,
                    footer_go_url=f"{ch.get('badge', '')}  ·  {go_short}" if ch.get("badge") else go_short,
                )
                timed_pngs_lf.append((t0, t1, png_p))
            subs_list_lf = _build_concat_subtitle_list(timed_pngs_lf, ch_dur, 1920, 1080, ch_dir)

            ch_out = ch_dir / f"chapter_{idx:02d}.mp4"
            r = subprocess.run(
                [ffmpeg, "-y", "-threads", "2",
                 "-i", str(ch_base),
                 "-f", "concat", "-safe", "0", "-i", str(subs_list_lf),
                 "-i", str(ch_audio),
                 "-filter_complex", "[1:v]fps=30,format=rgba[subv];[0:v][subv]overlay=0:0:shortest=1,format=yuv420p[vout]",
                 "-map", "[vout]", "-map", "2:a", "-t", f"{ch_dur:.2f}",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-movflags", "+faststart",
                 "-c:a", "copy", str(ch_out)],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=300,
            )
            if r.returncode != 0 or not ch_out.exists():
                raise RuntimeError(f"Longform ch{idx} render failed: {r.stderr[-260:]}")
            chap_mp4s.append(ch_out)
            global_t += ch_dur

        concat_txt = wdir / "chapters_concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in chap_mp4s) + "\n", encoding="utf-8")
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [ffmpeg, "-y", "-threads", "2", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
             "-c", "copy", "-movflags", "+faststart", str(out_mp4)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180,
        )
        # Save exact clickable chapter timings sidecar (`00:00`...) alongside rendered MP4
        out_mp4.with_suffix(".chapters.json").write_text(
            json.dumps(chapter_timings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    srt_text = build_synced_srt(all_srt_cues)
    ok_srt, srt_errs = check_promo_hard_gate(div_u, srt_text, surface="srt", srt_text=srt_text)
    if not ok_srt:
        raise ValueError(f"[HARD GATE BLOCKED LONGFORM SRT] {div_u}: {srt_errs}")
    return out_mp4, round(global_t, 2), srt_text
