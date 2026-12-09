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
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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
        "title": "50代・60代 新NISA 3大落とし穴",
        "rows": [
            ("朝9時の成行注文・年360万一括", "高値掴みで回復長期化", "warn"),
            ("米国ETF配当の10%米国課税", "非課税枠でも自動天引き", "mid"),
            ("24ヶ月安全現金＋分割設計", "暴落時の取り崩しを回避", "win"),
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
        "title": "3 Pediatric Growth Myths (US CDC)",
        "rows": [
            ("Parent Avg Formula Only", "~3.3-3.5 in Tanner spread", "warn"),
            ("6-Month-Old Wrist X-Ray", "Shifts adult estimate 2 in", "mid"),
            ("9:30 PM + Yearly Velocity", "Steady 2.2 in/yr norm", "win"),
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
        "badge": "1초 캡처 저장 · 생활 반전 3줄표",
        "title": "집에서 놓치는 초등 키성장 3가지",
        "rows": [
            ("높은 책상·베개·밤 9시 형광등", "척추 압박·깊은 잠 단절", "warn"),
            ("6개월 전 뼈나이 그대로 계산", "예상키 최대 ±4cm 오차", "mid"),
            ("침실 20도·책상 3cm↓·1분 체크", "초등 표준 연 5~6cm 점검", "win"),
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
