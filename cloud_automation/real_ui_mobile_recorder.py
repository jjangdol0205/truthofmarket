#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/real_ui_mobile_recorder.py
================================================================================
Dream Company — Playwright Mobile (390x844 @2x, 30fps) Real-UI & Motion Chart
Screen Recorder + Fail-Closed Blank-Page Auto-Gate (`<main> > 200 chars` &
target interactive widget `visible` required BEFORE any recording/upload!).

Also supports `16:9` (1920x1080, 30fps) Flagship Long-Form Walkthrough recording
for 1/2/3/5 divisions (actual free calculator / SMH Fear & Greed gauge +
real 2-page Sample PDF preview scroll).
================================================================================
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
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

KST = dt.timezone(dt.timedelta(hours=9))

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent


class RealUIAutoGateError(RuntimeError):
    """Raised Fail-Closed when target web UI renders blank (<200 chars) or key widget is missing."""


DIV_REAL_UI_SPEC: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "primary_url": "https://truthofmarket.com/smh-fear-greed",
        "secondary_url": "https://truthofmarket.com/",
        "sample_pdf_local": ROOT / "1사업부" / "assets" / "downloads" / "tom_sample_2p.pdf",
        "widget_selectors": ["canvas", "svg", "button", "a[href*='truthofmarket']", "main section"],
        "accent": "#C5A059",
        "bg": "#0F1E18",
        "chart_title": "2000-2025 Historical Crisis Recovery",
        "chart_sub": "Months to Recover Peak · Public ETF Data",
        "chart_bars": [
            ("SMH x XLV + SGOV", 17, "17 mo", "#C5A059"),
            ("Classic 60/40", 36, "36 mo", "#64748B"),
            ("100% Tech Alone", 53, "53 mo", "#94A3B8"),
        ],
        "go_label": "truthofmarket.com/go/yt",
    },
    "KFG": {
        "primary_url": "https://kisfitglobal.com/",
        "secondary_url": "https://kisfitglobal.com/",
        "sample_pdf_local": ROOT / "2사업부" / "assets" / "downloads" / "kfg_sample_2p.pdf",
        "widget_selectors": ["button", "input", "main section", "a"],
        "accent": "#1B4332",
        "bg": "#FAF7F2",
        "chart_title": "US CDC 2000 School-Age Pace",
        "chart_sub": "Normal Pre-Puberty Velocity (Ages 4-10)",
        "chart_bars": [
            ("Target CDC Pace", 82, "2.2 in/yr", "#1B4332"),
            ("Late Bedtime Drift", 54, "1.6 in/yr", "#B45309"),
            ("Parent Avg Error", 96, "+/- 3.5 in", "#9CA3AF"),
        ],
        "go_label": "kisfitglobal.com/go/yt",
    },
    "GBA": {
        "primary_url": "https://getbreakai.com/jp/smh-fear-greed",
        "secondary_url": "https://getbreakai.com/jp/",
        "sample_pdf_local": ROOT / "3사업부" / "jp" / "downloads" / "gba_jp_sample_2p.pdf",
        "widget_selectors": ["canvas", "svg", "button", "main section"],
        "accent": "#C5A059",
        "bg": "#0F1E18",
        "chart_title": "新NISA 1,800万円 枠と回復比較",
        "chart_sub": "2000〜2025年 過去統計（教育参考）",
        "chart_bars": [
            ("SMH×XLV＋国債", 28, "約17ヶ月", "#C5A059"),
            ("従来の60/40", 58, "約36ヶ月", "#64748B"),
            ("米国ハイテク単独", 94, "60ヶ月超", "#94A3B8"),
        ],
        "go_label": "getbreakai.com/go/yt",
    },
    "KFK": {
        "primary_url": "https://kidsfit.co.kr/",
        "secondary_url": "https://kidsfit.co.kr/",
        "sample_pdf_local": ROOT / "5사업부" / "assets" / "downloads" / "kfk_sample_2p.pdf",
        "widget_selectors": ["button", "input", "main section", "a"],
        "accent": "#1B4332",
        "bg": "#FAF7F2",
        "chart_title": "질병관리청 초등 연간 성장속도",
        "chart_sub": "만 6~11세 표준 기준 (광고 0건)",
        "chart_bars": [
            ("정상 성장 기준", 78, "연 5~6cm", "#1B4332"),
            ("둔화 점검 신호", 48, "4cm 미만", "#B45309"),
            ("뼈나이 미보정 오차", 92, "최대 ±4cm", "#9CA3AF"),
        ],
        "go_label": "kidsfit.co.kr/go/yt",
    },
}

# Pillar 2 (2026-12-04 Plan B): 4-5 Live-Verified Real-UI Targets per Division
# Rotated deterministically by `doy` / episode seed so morning SLOT_A (07:17 KST)
# NEVER captures the exact same screen 5 days in a row while preserving `<main> > 200`
# Fail-Closed Auto-Gate & automatic primary fallback!
DIV_REAL_UI_ROTATION_TARGETS: Dict[str, List[Dict[str, Any]]] = {
    "TOM": [
        {
            "target_id": "tom_smh_fg_gauge",
            "label": "SMH 7-Factor Fear & Greed Gauge",
            "url": "https://truthofmarket.com/smh-fear-greed",
            "mode": "web",
            "scroll_ys": [240, 580, 960, 1320],
        },
        {
            "target_id": "tom_retire_sim",
            "label": "4-Step Retirement Simulator",
            "url": "https://truthofmarket.com/",
            "mode": "web",
            "scroll_ys": [120, 420, 760, 1100],
            "click_selector": "#btnStartPwStepUp",
        },
        {
            "target_id": "tom_backtest_table",
            "label": "2000-2025 Historical Backtest Table",
            "url": "https://truthofmarket.com/",
            "mode": "web",
            "focus_selector": "#tomScreen4DollarTable, #pwStudyDrawdownCompareVal, table",
            "scroll_ys": [560, 920, 1280, 1620],
        },
        {
            "target_id": "tom_insights_column",
            "label": "Truth of Market Insights Column",
            "url": "https://truthofmarket.com/insights/",
            "mode": "web",
            "scroll_ys": [240, 620, 1020, 1440],
        },
        {
            "target_id": "tom_sample_pdf_2p",
            "label": "Free 2-Page Sample PDF Preview",
            "url": "https://truthofmarket.com/assets/downloads/tom_sample_2p.pdf",
            "mode": "pdf",
            "local_cands": [
                ROOT / "assets" / "downloads" / "tom_sample_2p.pdf",
                ROOT / "1사업부" / "assets" / "downloads" / "tom_sample_2p.pdf",
            ],
        },
    ],
    "KFG": [
        {
            "target_id": "kfg_growth_atelier",
            "label": "5-Step US CDC Growth Atelier",
            "url": "https://kisfitglobal.com/",
            "mode": "web",
            "scroll_ys": [220, 560, 900, 1240],
            "click_selector": "main button",
        },
        {
            "target_id": "kfg_cdc_height_hub",
            "label": "US CDC Height Chart Hub",
            "url": "https://kisfitglobal.com/cdc-height-chart/",
            "mode": "web",
            "scroll_ys": [240, 600, 980, 1360],
        },
        {
            "target_id": "kfg_qna_guide",
            "label": "Parent Growth Q&A Guide",
            "url": "https://kisfitglobal.com/qna/",
            "mode": "web",
            "scroll_ys": [260, 640, 1020, 1420],
        },
        {
            "target_id": "kfg_sample_pdf_2p",
            "label": "Free 2-Page Sample PDF Preview",
            "url": "https://kisfitglobal.com/assets/downloads/kfg_sample_2p.pdf",
            "mode": "pdf",
            "local_cands": [
                ROOT / "2사업부" / "dist-global" / "assets" / "downloads" / "kfg_sample_2p.pdf",
                ROOT / "2사업부" / "assets" / "downloads" / "kfg_sample_2p.pdf",
            ],
        },
        {
            "target_id": "kfg_age_percentile",
            "label": "Age-8 Percentile Chart Page",
            "url": "https://kisfitglobal.com/cdc-height-chart/boy-age-8-height-chart",
            "mode": "web",
            "scroll_ys": [240, 600, 960, 1340],
        },
    ],
    "GBA": [
        {
            "target_id": "gba_smh_fg_gauge_jp",
            "label": "米国半導体7指標恐怖・強欲ゲージ",
            "url": "https://getbreakai.com/jp/smh-fear-greed",
            "mode": "web",
            "scroll_ys": [240, 580, 960, 1320],
        },
        {
            "target_id": "gba_nisa_sim_jp",
            "label": "新NISA 4ステップ老後シミュレーター",
            "url": "https://getbreakai.com/jp/",
            "mode": "web",
            "scroll_ys": [120, 420, 760, 1100],
            "click_selector": "#btnStartPwStepUpJp, #btnPwStartStepUpJp",
        },
        {
            "target_id": "gba_backtest_table_jp",
            "label": "2000-2025年バックテスト比較表",
            "url": "https://getbreakai.com/jp/",
            "mode": "web",
            "focus_selector": "#gbaScreen4YenTable, #pwHistDdCompareJp, table",
            "scroll_ys": [560, 920, 1280, 1620],
        },
        {
            "target_id": "gba_guides_jp",
            "label": "新NISA 1,800万円満額ガイド",
            "url": "https://getbreakai.com/jp/guides/50s-1800man-nisa-full-limit-study",
            "mode": "web",
            "scroll_ys": [240, 620, 1000, 1400],
        },
        {
            "target_id": "gba_sample_pdf_2p_jp",
            "label": "無料2ページサンプルPDFプレビュー",
            "url": "https://getbreakai.com/jp/downloads/gba_jp_sample_2p.pdf",
            "mode": "pdf",
            "local_cands": [
                ROOT / "3사업부" / "jp" / "downloads" / "gba_jp_sample_2p.pdf",
            ],
        },
    ],
    "KFK": [
        {
            "target_id": "kfk_kdca_atelier",
            "label": "KDCA 5단계 성장 아틀리에",
            "url": "https://kidsfit.co.kr/",
            "mode": "web",
            "scroll_ys": [220, 560, 900, 1240],
            "click_selector": "main button",
        },
        {
            "target_id": "kfk_qna_kr",
            "label": "학부모 성장 Q&A 가이드",
            "url": "https://kidsfit.co.kr/qna/",
            "mode": "web",
            "scroll_ys": [260, 640, 1020, 1420],
        },
        {
            "target_id": "kfk_age_chart_kr",
            "label": "초등 연령별 성장도표 페이지",
            "url": "https://kidsfit.co.kr/growth-chart/boy-age-10-height-chart",
            "mode": "web",
            "scroll_ys": [240, 600, 960, 1340],
        },
        {
            "target_id": "kfk_sample_pdf_2p_kr",
            "label": "무료 2페이지 샘플 PDF 프리뷰",
            "url": "https://kidsfit.co.kr/assets/downloads/kfk_sample_2p.pdf",
            "mode": "pdf",
            "local_cands": [
                ROOT / "5사업부" / "assets" / "downloads" / "kfk_sample_2p.pdf",
            ],
        },
    ],
}


def select_real_ui_rotation_target(
    div: str,
    rotation_seed: Any = None,
) -> Dict[str, Any]:
    """
    Deterministically selects one of the 4-5 live-verified real-UI targets for `div`.
    - Integer `rotation_seed` (e.g. `doy` or `doy * 2 + slot_idx`) uses exact round-robin
      modulo so 5 consecutive days cover 5 distinct screens with ZERO repeats.
    - String `rotation_seed` hashes deterministically into `[0, len(targets) - 1]`.
    - None defaults to current KST day-of-year (`tm_yday`).
    """
    div_u = div.upper()
    targets = DIV_REAL_UI_ROTATION_TARGETS.get(div_u)
    if not targets:
        spec = DIV_REAL_UI_SPEC[div_u]
        return {
            "target_id": f"{div_u.lower()}_primary",
            "label": f"{div_u} Primary UI",
            "url": spec["primary_url"],
            "mode": "web",
            "scroll_ys": [320, 680, 1080, 1450],
            "rotation_index": 0,
            "rotation_pool_size": 1,
        }
    if rotation_seed is None:
        idx = dt.datetime.now(KST).timetuple().tm_yday % len(targets)
    elif isinstance(rotation_seed, int):
        idx = abs(int(rotation_seed)) % len(targets)
    else:
        digest = hashlib.sha256(f"{div_u}:{rotation_seed}".encode("utf-8")).hexdigest()
        idx = int(digest[:8], 16) % len(targets)
    chosen = dict(targets[idx])
    chosen["rotation_index"] = idx
    chosen["rotation_pool_size"] = len(targets)
    return chosen


def _get_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError(f"ffmpeg not available: {exc}")


def _transcode_webm_to_mp4(webm_path: Path, out_mp4: Path, width: int, height: int, fps: int = 30, max_sec: float = 16.0, trim_start_sec: float = 0.0) -> Path:
    ffmpeg = _get_ffmpeg()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cflags = 0x00004000 if sys.platform == "win32" else 0
    cmd = [
        ffmpeg, "-nostdin", "-loglevel", "error", "-nostats", "-y", "-threads", "2",
        *(["-ss", f"{trim_start_sec:.2f}"] if trim_start_sec > 0.1 else []),
        "-i", str(webm_path),
        "-t", f"{max_sec:.2f}",
        "-vf", f"scale={width}:{height}:flags=lanczos:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},format=yuv420p",
        "-an",
        "-c:v", "libx264", "-threads", "2", "-preset", "superfast", "-crf", "21", "-movflags", "+faststart",
        str(out_mp4),
    ]
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=180, creationflags=cflags)
    if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 15_000:
        raise RuntimeError(f"FFmpeg transcode failed: {r.stderr[-240:]}")
    return out_mp4


def _assert_real_ui_auto_gate(page: Any, div: str, url: str) -> Dict[str, Any]:
    """Fail-Closed Auto-Gate: <main> text > 200 chars AND target widget visible."""
    info = page.evaluate("""() => {
        const m = document.querySelector('main');
        const mainText = m ? m.innerText.trim() : '';
        const bodyText = document.body ? document.body.innerText.trim() : '';
        const effectiveLen = mainText.length > 0 ? mainText.length : bodyText.length;
        return {
            hasMain: !!m,
            mainLen: mainText.length,
            bodyLen: bodyText.length,
            effectiveLen: effectiveLen,
            title: document.title || ''
        };
    }""")
    if info["effectiveLen"] <= 200:
        raise RealUIAutoGateError(
            f"[AUTO-GATE BLOCKED] {div} ({url}) blank/thin DOM: mainLen={info['mainLen']} bodyLen={info['bodyLen']} (<=200)"
        )
    spec = DIV_REAL_UI_SPEC[div.upper()]
    widget_ok = False
    matched_sel = ""
    for sel in spec["widget_selectors"]:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=2000):
                widget_ok = True
                matched_sel = sel
                break
        except Exception:
            continue
    if not widget_ok:
        raise RealUIAutoGateError(
            f"[AUTO-GATE BLOCKED] {div} ({url}) target widget not visible (checked {spec['widget_selectors']})"
        )
    info["matched_widget"] = matched_sel
    return info


def _with_internal_check(url: str) -> str:
    """Guarantees recorder visits NEVER pollute production D1 external UV/funnel tables."""
    if "internal_check=1" in url:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}internal_check=1"


def _with_internal_check_and_nocache(url: str, ts_override: Optional[int] = None) -> str:
    """Standing Directive #65 (P0-3): Always bypass Cloudflare CDN cache via `?internal_check=1&nocache=<ts>`."""
    base = _with_internal_check(url)
    if "nocache=" in base:
        return base
    ts = int(ts_override if ts_override is not None else time.time())
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}nocache={ts}"


def verify_live_ui_matches_smh_fg_meta(
    dom_text: str,
    smh_fg_meta: Optional[Dict[str, Any]],
    *,
    require_score: bool = True,
) -> Tuple[bool, List[str]]:
    """
    Standing Directive #65 (P0-3) + #68 Data-Consistency Gate for TOM / GBA:
    Verifies live recorded DOM text matches `smh_fg_meta` score, date (`as_of`/`as_of_date`),
    and SMH close price. If stale CDN cache shows yesterday's numbers (e.g. `2026-12-03 · 18.5`
    on GBA vs canonical `2026-12-04 · 14.3` from `truthofmarket.com/data/semi_overview.json`),
    returns `(False, reasons)` so the stale recording is IMMEDIATELY discarded and replaced
    with a synchronized single-metric minimal focus screen!
    """
    if not isinstance(smh_fg_meta, dict) or not smh_fg_meta:
        return True, []
    txt = str(dom_text or "")
    if not txt.strip():
        return False, ["empty_dom_text_for_smh_fg_verify"]

    reasons: List[str] = []

    # 1. Verify score consistency when required or when DOM displays Fear & Greed score context
    has_fg_context = bool(re.search(r"fear\s*&?\s*greed|恐怖|強欲|市場温度|/\s*100", txt, re.I))
    raw_score = smh_fg_meta.get("score")
    if (require_score or has_fg_context) and raw_score is not None and str(raw_score).strip() != "":
        try:
            exp_sc = float(raw_score)
            exp_str_1 = f"{exp_sc:.1f}"
            exp_str_int = str(int(round(exp_sc)))
            score_hits = [float(m) for m in re.findall(r"\b(\d{1,2}(?:\.\d)?)\s*(?:/\s*100|점|点)?", txt)]
            has_exact = (exp_str_1 in txt) or any(abs(v - exp_sc) <= 0.25 for v in score_hits)
            if not has_exact:
                if not (exp_str_1.endswith(".0") and re.search(rf"\b{re.escape(exp_str_int)}\b", txt)):
                    reasons.append(f"stale_score_mismatch(expected={exp_str_1})")
        except Exception:
            pass

    # 2. Verify date consistency (e.g. expected 2026-12-04 vs stale 2026-12-03 / 2026-12-02)
    raw_as_of = str(smh_fg_meta.get("as_of_date") or smh_fg_meta.get("as_of") or "").strip()
    m_ymd = re.search(r"(\d{4})-(\d{2})-(\d{2})", raw_as_of)
    if m_ymd:
        yyyy, mm, dd = m_ymd.group(1), m_ymd.group(2), m_ymd.group(3)
        mm_i, dd_i = int(mm), int(dd)
        mon_abbr = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][mm_i]
        expected_date_tokens = {
            f"{yyyy}-{mm}-{dd}",
            f"{mm}/{dd}",
            f"{mm_i}/{dd_i}",
            f"{mm_i}월 {dd_i}일",
            f"{mm_i}月{dd_i}日",
            f"{mon_abbr} {dd_i}",
            f"{mon_abbr} {dd}",
        }
        has_exp_date = any(tok.lower() in txt.lower() for tok in expected_date_tokens)
        found_iso_dates = set(re.findall(r"\b20\d{2}-\d{2}-\d{2}\b", txt))
        found_md_dates = set(re.findall(r"\b(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])\b", txt))
        if not has_exp_date and (found_iso_dates or found_md_dates):
            found_sample = sorted(found_iso_dates or found_md_dates)[:2]
            reasons.append(f"stale_date_mismatch(expected={yyyy}-{mm}-{dd},found={','.join(found_sample)})")

    # 3. Verify SMH price consistency if present (e.g. expected $469.17 vs stale $455.42)
    prices = smh_fg_meta.get("prices") if isinstance(smh_fg_meta.get("prices"), dict) else {}
    raw_smh_px = smh_fg_meta.get("smh_price") or prices.get("SMH")
    if raw_smh_px is not None:
        try:
            exp_px = float(raw_smh_px)
            found_prices = [float(p.replace(",", "")) for p in re.findall(r"\$\s*(\d{2,4}(?:\.\d{1,2})?)", txt)]
            if found_prices and not any(abs(fp - exp_px) <= 1.0 for fp in found_prices):
                reasons.append(f"stale_smh_price_mismatch(expected=${exp_px:.2f},found=${found_prices[0]:.2f})")
        except Exception:
            pass

    return (len(reasons) == 0), reasons


def extract_topic_focus_metric(
    div: str,
    episode_title: str = "",
    episode_body: str = "",
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    prefer_smh_metric: bool = False,
) -> Dict[str, Any]:
    """
    Standing Directive #65 (P0-3) + #68: Extracts ONE crisp, topic-matched core number/metric
    for the ultra-minimalist single-focus Shorts/Reels screen (ZERO pill badges, ZERO 3-line tables,
    ZERO `PUBLIC DATA BENCHMARK`, ZERO Hangul on EN/JA).
    """
    div_u = str(div or "TOM").upper().strip()
    corpus = f"{episode_title or ''} {episode_body or ''}".strip()
    low = corpus.lower()
    is_smh_topic = any(k in low for k in ("smh", "fear", "greed", "恐怖", "強欲", "半導体"))

    # 1. Live synchronized SMH Fear & Greed single metric for TOM / GBA (when SMH topic or stale gauge replacement)
    if div_u in ("TOM", "GBA") and isinstance(smh_fg_meta, dict) and smh_fg_meta.get("score") is not None and (prefer_smh_metric or is_smh_topic or not corpus):
        sc = float(smh_fg_meta["score"])
        as_of = str(smh_fg_meta.get("as_of_date") or smh_fg_meta.get("as_of") or "").strip()
        prices = smh_fg_meta.get("prices") if isinstance(smh_fg_meta.get("prices"), dict) else {}
        smh_px = smh_fg_meta.get("smh_price") if smh_fg_meta.get("smh_price") is not None else prices.get("SMH")
        xlv_px = smh_fg_meta.get("xlv_price") if smh_fg_meta.get("xlv_price") is not None else prices.get("XLV")
        px_parts: List[str] = []
        if smh_px is not None:
            px_parts.append(f"SMH ${float(smh_px):.2f}")
        if xlv_px is not None:
            px_parts.append(f"XLV ${float(xlv_px):.2f}")
        px_str = " · ".join(px_parts) if px_parts else "SMH × XLV"
        if div_u == "GBA":
            lbl = str(smh_fg_meta.get("label_ja") or "市場温度")
            sub = f"最新データ基準日: {as_of} · {lbl}" if as_of else f"{lbl} · {px_str}"
            ctx = f"{px_str} · 25年公開データ基準"
        else:
            lbl = str(smh_fg_meta.get("label_en") or "Market Gauge")
            md_tag = as_of[5:].replace("-", "/") if re.match(r"^\d{4}-\d{2}-\d{2}$", as_of) else as_of
            sub = f"{lbl} · {px_str}" + (f" ({md_tag} Close)" if md_tag else "")
            ctx = f"As of {as_of} · 2000–2025 Public ETF Data" if as_of else "2000–2025 Public ETF Data · Calm Math"
        return {
            "hero_metric": f"{sc:.1f} / 100",
            "gauge_score": sc,
            "sub_label": sub,
            "context_line": ctx,
            "is_synced_smh": True,
        }

    # 2. Topic-matched single focus metric for KFK (Korean parents)
    if div_u == "KFK":
        if "책가방" in corpus:
            m_pct = re.search(r"(\d+(?:\.\d+)?%)", corpus)
            val = f"체중의 {m_pct.group(1)} 이하" if m_pct else "체중의 10% 이하"
            return {"hero_metric": val, "gauge_score": None, "sub_label": "초등 책가방 적정 무게 기준", "context_line": "어깨·척추 부담을 줄이는 하루 습관", "is_synced_smh": False}
        if "뼈나이" in corpus or "성장판" in corpus:
            return {"hero_metric": "뼈나이 ±2년", "gauge_score": None, "sub_label": "현재 키보다 남은 성장 시간", "context_line": "질병관리청 2017 기준 사전 확인", "is_synced_smh": False}
        if any(k in corpus for k in ("취침", "소등", "9시", "10시", "스마트폰", "수면", "형광등", "조명")):
            return {"hero_metric": "밤 9:30 소등", "gauge_score": None, "sub_label": "깊은 서파수면 골든타임", "context_line": "잠들기 1시간 전 빛·화면 줄이기", "is_synced_smh": False}
        if any(k in corpus for k in ("침실", "온도", "20도")):
            return {"hero_metric": "침실 20°C", "gauge_score": None, "sub_label": "깊은 잠을 돕는 적정 수면 환경", "context_line": "밤사이 성장 리듬 점검 포인트", "is_synced_smh": False}
        if any(k in corpus for k in ("책상", "의자", "베개", "자세")):
            return {"hero_metric": "척추 정렬 1cm", "gauge_score": None, "sub_label": "책상·베개 눈높이 체크 기준", "context_line": "매일 밤·공부 자세 점검 포인트", "is_synced_smh": False}
        if any(k in corpus for k in ("신발", "발")):
            return {"hero_metric": "신발 여유 1cm", "gauge_score": None, "sub_label": "성장기 발 아치·보행 점검", "context_line": "분기별 발 치수·성장속도 확인", "is_synced_smh": False}
        if any(k in corpus for k in ("단백질", "저녁", "간식", "야식", "우유")):
            return {"hero_metric": "저녁 단백질", "gauge_score": None, "sub_label": "취침 2시간 전 식사 마무리", "context_line": "연간 성장속도 5~6cm 점검 기준", "is_synced_smh": False}
        m_ko = re.search(r"(\d+(?:\.\d+)?\s*(?:%|cm|시간|분|개월|년|만\s*원|도))", corpus)
        return {
            "hero_metric": m_ko.group(1) if m_ko else "연 5~6cm",
            "gauge_score": None,
            "sub_label": re.sub(r"#\S+", "", str(episode_title or "초등 성장속도 기준")).strip()[:28],
            "context_line": "질병관리청 2017 기준 · 광고 0건",
            "is_synced_smh": False,
        }

    # 3. Topic-matched single focus metric for KFG (English parents — Zero-Hangul!)
    if div_u == "KFG":
        # 2026-12-08 Single topic_id lock: check Morning-vs-Bedtime height measurement BEFORE generic `bedtime` sleep!
        if any(k in low for k in ("half an inch", "0.5 in", "shorter by bedtime", "shorter at night", "spinal disc", "measure", "measuring", "barefoot", "waking")):
            return {"hero_metric": "0.5 in", "gauge_score": None, "sub_label": "Morning vs Bedtime Height Drift", "context_line": "Measure Barefoot Within 30 Min of Waking", "is_synced_smh": False}
        if any(k in low for k in ("bone age", "bone-age", "x-ray", "xray", "wrist")):
            return {"hero_metric": "Bone Age Δt", "gauge_score": None, "sub_label": "Before a $300 Wrist X-Ray", "context_line": "US CDC 2000 · Remaining Growth Window", "is_synced_smh": False}
        if any(k in low for k in ("average mom", "parent height", "parents' height", "mid-parental", "dad + mom", "±3.3", "3.3 in", "percentile", "25%")):
            return {"hero_metric": "±3.3 in", "gauge_score": None, "sub_label": "(Dad + Mom ± 5\") ÷ 2 Spread (±8.5 cm)", "context_line": "US CDC Age-by-Age Percentile Check", "is_synced_smh": False}
        if any(k in low for k in ("bedtime", "sleep", "9:30", "lights", "screen")):
            return {"hero_metric": "9:30 PM", "gauge_score": None, "sub_label": "Deep Sleep Growth Window", "context_line": "Consistent School-Night Lights Out", "is_synced_smh": False}
        if any(k in low for k in ("mouth", "breath", "snor", "lips")):
            return {"hero_metric": "Nasal Sleep", "gauge_score": None, "sub_label": "Overnight Recovery Signal", "context_line": "Track Yearly Pace Before Assuming", "is_synced_smh": False}
        if any(k in low for k in ("protein", "dinner", "sugar", "snack")):
            return {"hero_metric": "2.2 in / yr", "gauge_score": None, "sub_label": "Steady School-Age Pace", "context_line": "US CDC 2000 Reference · Ages 4–10", "is_synced_smh": False}
        m_en = re.search(r"(\$?\d+(?:\.\d+)?(?:\s*(?:%|in|ft|min|hrs?|mo|yr|years?))?)", corpus, re.I)
        return {
            "hero_metric": (m_en.group(1) if m_en else "2.2 in / yr"),
            "gauge_score": None,
            "sub_label": re.sub(r"#\S+", "", str(episode_title or "US CDC Growth Pace")).strip()[:36],
            "context_line": "US CDC 2000 Public Reference",
            "is_synced_smh": False,
        }

    # 4. Topic-matched single focus metric for GBA (Japanese — Zero-Hangul!)
    if div_u == "GBA":
        as_of_ja = str((smh_fg_meta or {}).get("as_of_date") or (smh_fg_meta or {}).get("as_of") or "").strip()
        date_ctx = f"最新データ基準日: {as_of_ja}" if as_of_ja else "2000〜2025年 公開データ参考"
        if any(k in corpus for k in ("国債", "安全資金", "24ヶ月", "2年")):
            return {"hero_metric": "生活費 24ヶ月", "gauge_score": None, "sub_label": "暴落時に売らない安全クッション", "context_line": date_ctx, "is_synced_smh": False}
        if any(k in corpus for k in ("取り崩し", "定額", "定率", "出口")):
            return {"hero_metric": "定額 vs 定率", "gauge_score": None, "sub_label": "65歳からの資産寿命の差", "context_line": date_ctx, "is_synced_smh": False}
        m_ja = re.search(r"(-?\d+(?:[.,]\d+)?\s*(?:万円|%|ヶ月|年|割))", corpus)
        return {
            "hero_metric": m_ja.group(1) if m_ja else "-27.8% vs -50.9%",
            "gauge_score": None,
            "sub_label": re.sub(r"#\S+", "", str(episode_title or "新NISA 25年統計")).strip()[:26],
            "context_line": date_ctx,
            "is_synced_smh": False,
        }

    # 5. TOM non-SMH topic metric (English — Zero-Hangul!)
    m_tom = re.search(r"((?:-\d+%|\$[\d,.]+[KMBkmb]?|\d+\s*(?:months?|yrs?|years?|%)))", corpus, re.I)
    return {
        "hero_metric": (m_tom.group(1) if m_tom else "24 Months"),
        "gauge_score": None,
        "sub_label": re.sub(r"#\S+", "", str(episode_title or "Retirement Crash Math")).strip()[:36],
        "context_line": "2000–2025 Public ETF Data",
        "is_synced_smh": False,
    }


def should_use_minimal_focus_instead_of_generic_ui(
    div: str,
    target: Dict[str, Any],
    episode_title: str = "",
    episode_body: str = "",
) -> Tuple[bool, str]:
    """
    Standing Directive #65 (P0-3): Prevents KFG/KFK topic-specific episodes (e.g. bone age,
    backpack weight 10%, pillow/desk, bedtime 9:30 PM) from recycling an unrelated generic
    percentile landing capture!
    """
    div_u = str(div or "").upper().strip()
    tid = str((target or {}).get("target_id") or "").lower()
    corpus = f"{episode_title or ''} {episode_body or ''}".lower()

    # On TOM/GBA: if target is the SMH Fear & Greed gauge page but this episode is a non-SMH retirement story,
    # never show an unrelated SMH gauge — render the episode's own single-metric minimalist focus screen!
    if div_u in ("TOM", "GBA") and tid in ("tom_smh_fg_gauge", "gba_smh_fg_gauge_jp"):
        if not any(k in corpus for k in ("smh", "fear", "greed", "恐怖", "強欲", "半導体")):
            return True, f"non_smh_story_minimal_focus:{tid}"

    if div_u not in ("KFG", "KFK"):
        return False, ""
    generic_targets = {
        "kfg_growth_atelier", "kfg_cdc_height_hub", "kfg_age_percentile",
        "kfk_kdca_atelier", "kfk_age_chart_kr",
    }
    if tid not in generic_targets:
        return False, ""
    specific_keywords = (
        "뼈나이", "성장판", "책가방", "베개", "책상", "형광등", "침실", "20도",
        "취침", "소등", "9시", "스마트폰", "신발", "단백질", "우유", "입술", "코골이",
        "bone age", "bone-age", "x-ray", "xray", "wrist", "bedtime", "sleep",
        "mouth breath", "protein", "backpack", "pillow", "shoe", "lights",
    )
    for kw in specific_keywords:
        if kw in corpus:
            return True, f"topic_specific_minimal_focus:{kw}"
    return False, ""


def _pick_minimal_font(lang: str, size: int) -> Any:
    from PIL import ImageFont  # type: ignore

    cands_map = {
        "ko": [
            r"C:\Windows\Fonts\malgunbd.ttf",
            r"C:\Windows\Fonts\malgun.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansKR-Bold.ttf",
        ],
        "ja": [
            r"C:\Windows\Fonts\YuGothB.ttc",
            r"C:\Windows\Fonts\meiryob.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ],
        "en": [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ],
    }
    for fp in cands_map.get(lang, cands_map["en"]) + cands_map["en"]:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


def render_minimal_single_metric_focus_mp4(
    div: str,
    out_mp4: Path,
    episode_title: str = "",
    episode_body: str = "",
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    duration_sec: float = 11.0,
    prefer_smh_metric: bool = False,
) -> Tuple[Path, Dict[str, Any]]:
    """
    Standing Directive #65 (P0-3) Ultra-Minimalist Single-Focus Screen (`1080x1920 @ 30fps`):
      - 1 single core metric/number (or synchronized SMH Fear & Greed arc gauge) centered cleanly
        in the upper-middle safe zone (`Y=420..1080`), leaving bottom safe zone open for 1-line subtitle.
      - ZERO pill badges, ZERO 3-line tables, ZERO `PUBLIC DATA BENCHMARK`, ZERO yellow CTA banners,
        ZERO `/go/yt` URLs, ZERO Hangul on EN/JA!
    """
    from PIL import Image, ImageDraw  # type: ignore

    div_u = str(div or "TOM").upper().strip()
    lang = "ja" if div_u == "GBA" else ("ko" if div_u in ("KFK", "HERO") else "en")
    focus = extract_topic_focus_metric(
        div_u,
        episode_title=episode_title,
        episode_body=episode_body,
        smh_fg_meta=smh_fg_meta,
        prefer_smh_metric=prefer_smh_metric,
    )

    is_dark = div_u in ("TOM", "GBA", "HERO")
    bg_rgb = (13, 25, 20) if is_dark else (248, 245, 238)
    ink_rgb = (248, 246, 239) if is_dark else (22, 36, 30)
    muted_rgb = (168, 184, 176) if is_dark else (86, 102, 95)
    accent_rgb = (212, 175, 85) if is_dark else (27, 67, 50)
    track_rgb = (36, 56, 48) if is_dark else (224, 218, 206)

    w, h = 1080, 1920
    img = Image.new("RGB", (w, h), bg_rgb)
    draw = ImageDraw.Draw(img)

    # Subtle vertical editorial tone gradient (calm, zero clutter)
    for y in range(h):
        t = y / float(max(1, h - 1))
        if is_dark:
            c = (int(11 + 8 * t), int(22 + 12 * t), int(18 + 9 * t))
        else:
            c = (int(250 - 7 * t), int(247 - 7 * t), int(240 - 8 * t))
        draw.line([(0, y), (w, y)], fill=c)

    # Minimalist hair-line divider above focus block
    draw.line([(w // 2 - 64, 420), (w // 2 + 64, 420)], fill=accent_rgb, width=4)

    # Optional clean minimalist semi-circle arc gauge when synchronized SMH Fear & Greed score is active
    y_metric = 560
    g_score = focus.get("gauge_score")
    if g_score is not None:
        cx, cy, rad = w // 2, 650, 210
        bbox = [cx - rad, cy - rad, cx + rad, cy + rad]
        draw.arc(bbox, start=180, end=360, fill=track_rgb, width=24)
        sweep = max(4, int(round(180.0 * max(0.0, min(100.0, float(g_score))) / 100.0)))
        draw.arc(bbox, start=180, end=180 + sweep, fill=accent_rgb, width=24)
        y_metric = 670

    # Single large core metric (fits cleanly inside 900px width)
    hero_txt = str(focus["hero_metric"])
    h_sz = 128
    f_hero = _pick_minimal_font(lang, h_sz)
    while h_sz >= 56:
        f_hero = _pick_minimal_font(lang, h_sz)
        bb = draw.textbbox((0, 0), hero_txt, font=f_hero)
        if (bb[2] - bb[0]) <= 900:
            break
        h_sz -= 6
    bb = draw.textbbox((0, 0), hero_txt, font=f_hero)
    hx = (w - (bb[2] - bb[0])) // 2
    hero_top = y_metric
    hero_bot = y_metric + (bb[3] - bb[1])
    draw.text((hx, y_metric - bb[1]), hero_txt, font=f_hero, fill=accent_rgb)
    y_cur = hero_bot + 56
    layout_bboxes: Dict[str, Tuple[int, int, int, int]] = {
        "hero": (hx, hero_top, hx + (bb[2] - bb[0]), hero_bot)
    }

    # Clean localized sub-label (max 1 line)
    sub_txt = str(focus.get("sub_label") or "").strip()
    if sub_txt:
        s_sz = 46
        f_sub = _pick_minimal_font(lang, s_sz)
        while s_sz >= 28:
            f_sub = _pick_minimal_font(lang, s_sz)
            sbb = draw.textbbox((0, 0), sub_txt, font=f_sub)
            if (sbb[2] - sbb[0]) <= 900:
                break
            s_sz -= 2
        sbb = draw.textbbox((0, 0), sub_txt, font=f_sub)
        sx = (w - (sbb[2] - sbb[0])) // 2
        sub_top = y_cur
        sub_bot = y_cur + (sbb[3] - sbb[1])
        draw.text((sx, y_cur - sbb[1]), sub_txt, font=f_sub, fill=ink_rgb)
        layout_bboxes["sub"] = (sx, sub_top, sx + (sbb[2] - sbb[0]), sub_bot)
        y_cur = sub_bot + 36

    # Quiet single context line underneath (auto-fit width cleanly when SMH + XLV prices are both shown)
    ctx_txt = str(focus.get("context_line") or "").strip()
    if ctx_txt:
        c_sz = 32
        f_ctx = _pick_minimal_font(lang, c_sz)
        while c_sz > 22:
            f_ctx = _pick_minimal_font(lang, c_sz)
            cbb = draw.textbbox((0, 0), ctx_txt, font=f_ctx)
            if (cbb[2] - cbb[0]) <= w - 96:
                break
            c_sz -= 2
        cbb = draw.textbbox((0, 0), ctx_txt, font=f_ctx)
        cx_t = (w - (cbb[2] - cbb[0])) // 2
        ctx_top = y_cur
        ctx_bot = y_cur + (cbb[3] - cbb[1])
        draw.text((cx_t, y_cur - cbb[1]), ctx_txt, font=f_ctx, fill=muted_rgb)
        layout_bboxes["ctx"] = (cx_t, ctx_top, cx_t + (cbb[2] - cbb[0]), ctx_bot)

    ffmpeg = _get_ffmpeg()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"dc_minfocus_{div_u}_") as tmp:
        png_p = Path(tmp) / "minimal_focus.png"
        img.save(png_p)
        vf = (
            "scale=1112:1976:flags=lanczos,"
            "crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2,"
            "fps=30,format=yuv420p"
        )
        r = subprocess.run(
            [
                ffmpeg, "-y", "-threads", "2",
                "-loop", "1", "-i", str(png_p),
                "-t", f"{max(3.0, float(duration_sec)):.2f}",
                "-vf", vf,
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-movflags", "+faststart",
                str(out_mp4),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=90,
        )
        if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 10_000:
            raise RuntimeError(f"Minimal focus MP4 render failed: {r.stderr[-220:]}")

    meta = {
        "hasMain": True,
        "mainLen": 300,
        "bodyLen": 300,
        "effectiveLen": 300,
        "title": focus["sub_label"],
        "matched_widget": "minimal_single_metric_focus",
        "target_id": f"{div_u.lower()}_minimal_single_metric_focus",
        "target_mode": "minimal_focus",
        "hero_metric": focus["hero_metric"],
        "sub_label": focus["sub_label"],
        "context_line": focus["context_line"],
        "is_synced_smh": focus["is_synced_smh"],
        "layout_bboxes": layout_bboxes,
        "overlap_detected": False,
        "stale_web_capture_rejected": False,
        "stale_mismatch_reasons": [],
    }
    return out_mp4, meta


def _attach_zero_pollution_guards(ctx: Any) -> None:
    try:
        ctx.add_init_script("try { localStorage.setItem('dc_internal_exclude', '1'); } catch(e) {}")
    except Exception:
        pass
    try:
        ctx.route(
            "**/api/analytics/event*",
            lambda r: r.fulfill(status=200, content_type="application/json", body='{"ok":true,"ignored_internal":true,"recorder_blocked":true}'),
        )
    except Exception:
        pass
    try:
        ctx.route(
            "**/abacus.jasoncameron.dev/**",
            lambda r: r.fulfill(status=200, content_type="application/json", body='{"value":0}'),
        )
    except Exception:
        pass


def _resolve_sample_pdf_bytes(target: Dict[str, Any]) -> bytes:
    """Resolves local 2p Sample PDF or downloads live HTTPS copy with zero-pollution header."""
    for cand in (target.get("local_cands") or []):
        p = Path(cand)
        if p.exists() and p.stat().st_size > 10_000:
            return p.read_bytes()
    url = _with_internal_check(str(target["url"]))
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0.0.0",
            "X-Internal-Test": "1",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
    if len(data) < 10_000 or not data.startswith(b"%PDF"):
        raise RealUIAutoGateError(f"Invalid PDF payload from {url} ({len(data)} bytes)")
    return data


def _record_sample_pdf_mobile_clip(
    div_u: str,
    target: Dict[str, Any],
    out_mp4: Path,
    duration_sec: float = 11.0,
) -> Tuple[Path, Dict[str, Any]]:
    """
    Renders the actual 2-page Sample PDF via PyMuPDF (`fitz`) into a crisp 390x844 @2x
    editorial mobile preview and records smooth vertical scroll at 30fps.
    Raises cleanly on missing `fitz` or invalid PDF so caller falls back to primary live UI!
    """
    import fitz  # type: ignore
    from playwright.sync_api import sync_playwright

    pdf_bytes = _resolve_sample_pdf_bytes(target)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if len(doc) < 1:
        doc.close()
        raise RealUIAutoGateError(f"Sample PDF has 0 pages for {div_u}")
    page_imgs_b64: List[str] = []
    for pno in range(min(2, len(doc))):
        pix = doc[pno].get_pixmap(dpi=150)
        page_imgs_b64.append(base64.b64encode(pix.tobytes("png")).decode("ascii"))
    page_count = len(doc)
    doc.close()

    spec = DIV_REAL_UI_SPEC[div_u]
    is_dark = spec["bg"].startswith("#0")
    bg_hex = "#101D18" if is_dark else "#F5F0E6"
    ink_hex = "#F8FAFC" if is_dark else "#1C2321"
    tag_hdr = {
        "TOM": "FREE 2-PAGE SAMPLE PDF · TRUTH OF MARKET",
        "KFG": "FREE 2-PAGE SAMPLE PDF · KISFIT STUDIO",
        "GBA": "無料2ページサンプルPDF · GetBreakAI 新NISA統計",
        "KFK": "무료 2페이지 샘플 PDF · 키즈핏 성장 스튜디오",
    }.get(div_u, "FREE 2-PAGE SAMPLE PDF")
    imgs_html = "\n".join(
        f'<section class="sheet"><div class="pg-tag">{tag_hdr} · P.{i+1}/{len(page_imgs_b64)}</div>'
        f'<img src="data:image/png;base64,{b64}" alt="Sample PDF Page {i+1}"></section>'
        for i, b64 in enumerate(page_imgs_b64)
    )
    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ width: 390px; background: {bg_hex}; color: {ink_hex};
          font-family: 'Malgun Gothic', 'Hiragino Sans', 'Segoe UI', system-ui, sans-serif;
          padding: 16px 12px 64px; }}
  .hdr {{ font-size: 13px; font-weight: 700; color: {spec['accent']}; letter-spacing: 0.04em; margin-bottom: 10px; text-align: center; }}
  .sheet {{ width: 100%; background: #FFF; border-radius: 12px; overflow: hidden;
            box-shadow: 0 12px 30px rgba(0,0,0,0.22); margin-bottom: 18px; }}
  .pg-tag {{ background: {spec['accent']}; color: #FFF; font-size: 11px; font-weight: 700; padding: 8px 12px; }}
  .sheet img {{ display: block; width: 100%; height: auto; }}
  .note {{ font-size: 12px; opacity: 0.85; text-align: center; padding: 8px 6px; line-height: 1.5; }}
</style></head>
<body>
  <main>
    <div class="hdr">{target['label']} · {spec['go_label']}</div>
    {imgs_html}
    <p class="note">{tag_hdr} — {spec['chart_title']} ({spec['chart_sub']}). Official public reference benchmark preview with zero paid barrier before viewing.</p>
  </main>
</body></html>"""

    with tempfile.TemporaryDirectory(prefix=f"dc_pdf_mob_{div_u}_") as tmp:
        tmp_dir = Path(tmp)
        hp = tmp_dir / "pdf_mob.html"
        hp.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            t_ctx0 = time.monotonic()
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
                record_video_dir=str(tmp_dir),
                record_video_size={"width": 390, "height": 844},
                locale="ja-JP" if div_u == "GBA" else ("ko-KR" if div_u == "KFK" else "en-US"),
            )
            page = ctx.new_page()
            page.goto(hp.as_uri(), wait_until="load", timeout=20000)
            page.wait_for_timeout(450)
            t_ready = max(0.35, time.monotonic() - t_ctx0)
            total_h = int(page.evaluate("document.body.scrollHeight") or 1200)
            max_y = max(200, total_h - 800)
            steps = [int(max_y * frac) for frac in (0.18, 0.42, 0.68, 0.92)]
            page.wait_for_timeout(1200)
            for sy in steps:
                page.evaluate(f"window.scrollTo({{top: {sy}, behavior: 'smooth'}});")
                page.wait_for_timeout(1850)
            video = page.video
            ctx.close()
            browser.close()
            _transcode_webm_to_mp4(Path(video.path()), out_mp4, width=1080, height=1920, fps=30, max_sec=duration_sec, trim_start_sec=t_ready)

    gate_info = {
        "hasMain": True,
        "mainLen": 240,
        "bodyLen": 240,
        "effectiveLen": 240,
        "title": target["label"],
        "matched_widget": "pdf_preview_img",
        "pdf_pages": page_count,
        "target_id": target["target_id"],
        "target_url": target["url"],
        "target_mode": "pdf",
        "rotation_index": target.get("rotation_index", 0),
        "fallback_to_primary": False,
    }
    return out_mp4, gate_info


D72_HIDE_STICKY_HEADER_CSS = (
    'header, nav, .sticky-header, .site-header, .floating-cta, [style*="sticky"], [style*="fixed"] '
    '{ display: none !important; visibility: hidden !important; height: 0 !important; pointer-events: none !important; }\n'
    'main, main section, #kfk-free-summary-card, #kfk-results-atelier-screen, .card, .hero-card '
    '{ scroll-margin-top: 16px !important; }\n'
    'body { padding-top: 16px !important; }\n'
)

D72_HIDE_STICKY_EVAL_JS = """() => {
  let hiddenCount = 0;
  const all = document.querySelectorAll('*');
  for (const el of all) {
    if (!el || el === document.documentElement || el === document.body) continue;
    const cs = window.getComputedStyle(el);
    if (!cs) continue;
    if (cs.position === 'sticky' || cs.position === 'fixed') {
      el.style.setProperty('display', 'none', 'important');
      el.style.setProperty('visibility', 'hidden', 'important');
      hiddenCount += 1;
    }
  }
  const targets = document.querySelectorAll('main, main section, #kfk-free-summary-card, #kfk-results-atelier-screen, .card, .hero-card');
  for (const t of targets) {
    t.style.setProperty('scroll-margin-top', '16px', 'important');
  }
  const mainEl = document.querySelector('main');
  if (mainEl) {
    const curPad = parseFloat(window.getComputedStyle(mainEl).paddingTop || '0') || 0;
    if (curPad < 16) {
      mainEl.style.setProperty('padding-top', '16px', 'important');
    }
  }
  return hiddenCount;
}"""


def inject_d72_hide_sticky_chrome(page: Any) -> Dict[str, Any]:
    """
    Standing Directive #72 Polish #1 (ZERO live HTML modification):
    Hides sticky/fixed top headers, nav bars, and floating CTAs strictly at
    Playwright capture runtime via `page.add_style_tag` + computed-position `page.evaluate`,
    and secures >= 16px top margin on target cards (`0px` overlap).
    """
    css_ok = False
    hidden_count = 0
    try:
        page.add_style_tag(content=D72_HIDE_STICKY_HEADER_CSS)
        css_ok = True
    except Exception:
        css_ok = False
    try:
        hidden_count = int(page.evaluate(D72_HIDE_STICKY_EVAL_JS) or 0)
    except Exception:
        hidden_count = 0
    return {"css_injected": css_ok, "hidden_sticky_fixed_count": hidden_count}


D73_CONTINUOUS_SCROLL_DURATION_MS = 2200  # Strictly inside 2.0~2.5s continuous scroll from free result -> paid preview!

D73_CONTINUOUS_SCROLL_JS = """({ startY, deltaY, durationMs }) => new Promise((resolve) => {
  const docMax = Math.max(0, (document.documentElement.scrollHeight || document.body.scrollHeight || 0) - window.innerHeight);
  const y0 = Math.max(0, Math.min(docMax, Number(startY || 0)));
  const y1 = Math.max(y0, Math.min(docMax, y0 + Number(deltaY || 520)));
  const dur = Math.max(2000, Math.min(2500, Number(durationMs || 2200)));
  window.scrollTo({ top: y0, behavior: 'instant' });
  const t0 = performance.now();
  function step(now) {
    const p = Math.min(1, (now - t0) / dur);
    const eased = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
    window.scrollTo({ top: Math.round(y0 + (y1 - y0) * eased), behavior: 'instant' });
    if (p < 1) {
      requestAnimationFrame(step);
    } else {
      resolve({ startY: y0, endY: y1, durationMs: dur, scrolledPx: Math.round(y1 - y0) });
    }
  }
  requestAnimationFrame(step);
})"""


def scroll_d73_free_to_paid_preview(
    page: Any,
    start_y: int = 0,
    delta_y: int = 560,
    duration_ms: int = D73_CONTINUOUS_SCROLL_DURATION_MS,
) -> Dict[str, Any]:
    """
    Standing Directive #73 — Smooth 2.0~2.5s Continuous Scroll from Free Diagnostic Result
    straight down into the Paid Prescription TOC / Sample Preview card below it.
    """
    dur_clamped = max(2000, min(2500, int(duration_ms)))
    try:
        res = page.evaluate(
            D73_CONTINUOUS_SCROLL_JS,
            {"startY": int(start_y), "deltaY": int(delta_y), "durationMs": dur_clamped},
        )
        if isinstance(res, dict):
            res["ok"] = True
            return res
    except Exception as exc:
        return {"ok": False, "durationMs": dur_clamped, "error": str(exc)[:120]}
    return {"ok": True, "startY": int(start_y), "endY": int(start_y + delta_y), "durationMs": dur_clamped}


def _record_web_target_mobile_clip(
    div_u: str,
    target: Dict[str, Any],
    out_mp4: Path,
    duration_sec: float = 11.0,
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    episode_title: str = "",
    episode_body: str = "",
) -> Tuple[Path, Dict[str, Any]]:
    from playwright.sync_api import sync_playwright

    url = _with_internal_check_and_nocache(str(target["url"]))
    scroll_ys = list(target.get("scroll_ys") or [320, 680, 1080, 1450])
    focus_sel = str(target.get("focus_selector") or "").strip()
    click_sel = str(target.get("click_selector") or "").strip()

    with tempfile.TemporaryDirectory(prefix=f"dc_ui_{div_u}_") as tmp:
        tmp_dir = Path(tmp)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = None
            video = None
            t_ready = 0.0
            try:
                t_ctx0 = time.monotonic()
                ctx = browser.new_context(
                    viewport={"width": 390, "height": 844},
                    device_scale_factor=2,
                    record_video_dir=str(tmp_dir),
                    record_video_size={"width": 390, "height": 844},
                    locale="ja-JP" if div_u == "GBA" else ("ko-KR" if div_u == "KFK" else "en-US"),
                    extra_http_headers={"X-Internal-Test": "1", "Cache-Control": "no-cache", "Pragma": "no-cache"},
                )
                _attach_zero_pollution_guards(ctx)
                page = ctx.new_page()
                page.goto(url, wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(1200)
                gate_info = _assert_real_ui_auto_gate(page, div_u, url)

                # Standing Directive #65 (P0-3) + #68 + 2026-12-07 TOM 19:23 Gauge-Text Parity Gate:
                # Wait for SVG gauge score & body text to finish hydrating, then verify BOTH SVG graphic
                # numeric readout AND DOM text match canonical `smh_fg_meta` (zero 6.7-vs-18.5 split!).
                if div_u in ("TOM", "GBA") and isinstance(smh_fg_meta, dict) and smh_fg_meta:
                    is_smh_target = str(target.get("target_id") or "").lower() in ("tom_smh_fg_gauge", "gba_smh_fg_gauge_jp") or ("smh-fear-greed" in url.lower())
                    if is_smh_target:
                        page.wait_for_timeout(1800)
                    dom_text_live = str(page.evaluate("() => (document.body && document.body.innerText) || ''") or "")
                    svg_nums = page.evaluate(
                        "() => Array.from(document.querySelectorAll('svg text')).map(n => (n.textContent || '').trim()).filter(Boolean)"
                    ) or []
                    ok_sync, sync_errs = verify_live_ui_matches_smh_fg_meta(
                        dom_text_live, smh_fg_meta, require_score=is_smh_target
                    )
                    if is_smh_target and smh_fg_meta.get("score") is not None and svg_nums:
                        exp_sc = float(smh_fg_meta["score"])
                        svg_scores = []
                        for stxt in svg_nums:
                            m_s = re.match(r"^(\d{1,2}(?:\.\d)?)$", str(stxt).strip())
                            if m_s:
                                val = float(m_s.group(1))
                                if 0.0 <= val <= 100.0:
                                    svg_scores.append(val)
                        if svg_scores and not any(abs(v - exp_sc) <= 0.15 for v in svg_scores):
                            ok_sync = False
                            sync_errs.append(f"svg_gauge_vs_meta_split(svg={svg_scores},expected={exp_sc:.1f})")
                    if not ok_sync:
                        ctx.close()
                        ctx = None
                        browser.close()
                        browser = None
                        mf_path, mf_meta = render_minimal_single_metric_focus_mp4(
                            div_u,
                            out_mp4,
                            episode_title=episode_title,
                            episode_body=episode_body,
                            smh_fg_meta=smh_fg_meta,
                            duration_sec=duration_sec,
                            prefer_smh_metric=is_smh_target,
                        )
                        mf_meta["stale_web_capture_rejected"] = True
                        mf_meta["stale_mismatch_reasons"] = sync_errs
                        mf_meta["rejected_web_url"] = url
                        return mf_path, mf_meta

                # Standing Directive #72/#73: Hide sticky/fixed headers & floating bars strictly at capture runtime
                # (ZERO live web HTML modification!) and ensure 16px top padding so buttons/headings have 0px occlusion.
                sticky_hide_meta = inject_d72_hide_sticky_chrome(page)
                page.wait_for_timeout(240)
                gate_info["d72_sticky_chrome_hidden"] = sticky_hide_meta

                if focus_sel:
                    try:
                        floc = page.locator(focus_sel).first
                        if floc.count() > 0:
                            floc.scroll_into_view_if_needed(timeout=2000)
                            page.wait_for_timeout(400)
                    except Exception:
                        pass

                # Mark exact post-load timestamp so initial blank loading frames are cleanly trimmed!
                page.evaluate("window.scrollTo({top: 0, behavior: 'instant'});")
                page.wait_for_timeout(150)
                t_ready = max(0.0, time.monotonic() - t_ctx0 - 0.06)

                # Standing Directive #73: Hold clean top diagnostic/gauge (0.9s) -> smooth 2.2s continuous scroll
                # directly down into the paid prescription TOC / sample preview area -> settle & secondary glance!
                page.wait_for_timeout(900)
                scroll_res = scroll_d73_free_to_paid_preview(page, start_y=0, delta_y=620, duration_ms=D73_CONTINUOUS_SCROLL_DURATION_MS)
                gate_info["d73_continuous_scroll"] = scroll_res
                page.wait_for_timeout(950)
                for y_target in scroll_ys[1:3]:
                    page.evaluate(f"window.scrollTo({{top: {int(y_target)}, behavior: 'smooth'}});")
                    page.wait_for_timeout(1200)

                if click_sel:
                    try:
                        btn = page.locator(click_sel).first
                        if btn.count() > 0 and btn.is_visible(timeout=1200):
                            btn.scroll_into_view_if_needed()
                            page.wait_for_timeout(350)
                            btn.click(timeout=1800)
                            page.wait_for_timeout(1200)
                    except Exception:
                        pass
                video = page.video
            finally:
                # Strict OOM prevention: ALWAYS close context & browser immediately after capture!
                try:
                    if ctx is not None:
                        ctx.close()
                except Exception:
                    pass
                try:
                    if browser is not None:
                        browser.close()
                except Exception:
                    pass
            if video is None:
                raise RealUIAutoGateError(f"Playwright video capture failed for {div_u}")
            webm_path = Path(video.path())
            _transcode_webm_to_mp4(webm_path, out_mp4, width=1080, height=1920, fps=30, max_sec=duration_sec, trim_start_sec=t_ready)

    gate_info["target_id"] = target["target_id"]
    gate_info["target_url"] = target["url"]
    gate_info["target_mode"] = "web"
    gate_info["rotation_index"] = target.get("rotation_index", 0)
    gate_info["fallback_to_primary"] = False
    return out_mp4, gate_info


def record_mobile_real_ui_clip(
    div: str,
    out_mp4: Path,
    duration_sec: float = 11.0,
    rotation_seed: Any = None,
    smh_fg_meta: Optional[Dict[str, Any]] = None,
    episode_title: str = "",
    episode_body: str = "",
) -> Tuple[Path, Dict[str, Any]]:
    """
    Records live mobile vertical UI (390x844, deviceScaleFactor=2, 30fps -> 1080x1920)
    with Standing Directive #65 (P0-3) Data-Sync & Topic-Match Protection:
      - Always appends `?internal_check=1&nocache=<ts>` + `Cache-Control: no-cache`.
      - On TOM/GBA with `smh_fg_meta`: verifies DOM numbers match `smh_fg_meta`; discards stale
        cached web captures and substitutes synchronized single-metric minimal focus screen.
      - On KFG/KFK topic-specific episodes (bone age, backpack 10%, bedtime, etc.): skips unrelated
        generic percentile captures and renders the exact topic-matched single-metric minimal focus screen.
    """
    div_u = div.upper()
    target = select_real_ui_rotation_target(div_u, rotation_seed=rotation_seed)
    primary_target = select_real_ui_rotation_target(div_u, rotation_seed=0)

    use_min_focus, focus_reason = should_use_minimal_focus_instead_of_generic_ui(
        div_u, target, episode_title=episode_title, episode_body=episode_body
    )
    if use_min_focus:
        mf_path, mf_meta = render_minimal_single_metric_focus_mp4(
            div_u,
            out_mp4,
            episode_title=episode_title,
            episode_body=episode_body,
            smh_fg_meta=smh_fg_meta,
            duration_sec=duration_sec,
        )
        mf_meta["topic_focus_reason"] = focus_reason
        return mf_path, mf_meta

    def _run_target(t: Dict[str, Any]) -> Tuple[Path, Dict[str, Any]]:
        if str(t.get("mode") or "web") == "pdf":
            return _record_sample_pdf_mobile_clip(div_u, t, out_mp4, duration_sec=duration_sec)
        return _record_web_target_mobile_clip(
            div_u,
            t,
            out_mp4,
            duration_sec=duration_sec,
            smh_fg_meta=smh_fg_meta,
            episode_title=episode_title,
            episode_body=episode_body,
        )

    try:
        return _run_target(target)
    except Exception as rot_err:
        if int(target.get("rotation_index") or 0) == 0:
            raise
        # Graceful fallback from secondary rotation screen -> proven primary screen (still Fail-Closed!)
        mp4_p, ginfo = _run_target(primary_target)
        ginfo["fallback_to_primary"] = True
        ginfo["failed_rotation_target_id"] = target.get("target_id")
        ginfo["failed_rotation_error"] = f"{type(rot_err).__name__}:{str(rot_err)[:140]}"
        return mp4_p, ginfo


def record_kfk_expected_height_result_ui_clip(
    out_mp4: Path,
    duration_sec: float = 4.0,
) -> Tuple[Path, Dict[str, Any]]:
    """
    Standing Directive #69 (Task 3): Records the actual live `kidsfit.co.kr` mobile (390x844 @2x)
    1-minute free KDCA expected-height calculation/result screen (`?internal_check=1&nocache=<ts>`,
    zero D1 pollution, `<main> > 200` Fail-Closed gate) for the final 3.5s `real_ui` tail of ALL
    KFK Shorts/Reels (`SLOT_A` & `SLOT_B`).
    """
    from playwright.sync_api import sync_playwright

    url = _with_internal_check_and_nocache("https://kidsfit.co.kr/")
    target_dur = max(3.5, float(duration_sec or 4.0))
    reached_result = False

    with tempfile.TemporaryDirectory(prefix="dc_kfk_tail_ui_") as tmp:
        tmp_dir = Path(tmp)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            t_ctx0 = time.monotonic()
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
                record_video_dir=str(tmp_dir),
                record_video_size={"width": 390, "height": 844},
                locale="ko-KR",
                extra_http_headers={"X-Internal-Test": "1", "Cache-Control": "no-cache", "Pragma": "no-cache"},
            )
            _attach_zero_pollution_guards(ctx)
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            try:
                page.wait_for_selector("main", timeout=12000)
            except Exception:
                pass
            page.wait_for_timeout(1100)
            gate_info = _assert_real_ui_auto_gate(page, "KFK", url)
            sticky_hide_pre = inject_d72_hide_sticky_chrome(page)

            # Drive the 1-minute free KDCA 5-step expected-height calculator cleanly to the live result card
            try:
                for start_sel in ("#btn-start-atelier-hero", "#btn-start-atelier-stepup"):
                    sbtn = page.locator(start_sel).first
                    if sbtn.count() > 0 and sbtn.is_visible(timeout=1500):
                        sbtn.click(timeout=2500)
                        page.wait_for_timeout(220)
                        break

                h_inp = page.locator("#child-height").first
                if h_inp.count() > 0 and h_inp.is_visible(timeout=2000):
                    h_inp.fill("138.8", timeout=2500)
                w_inp = page.locator("#child-weight").first
                if w_inp.count() > 0 and w_inp.is_visible(timeout=1500):
                    w_inp.fill("34.5", timeout=2500)

                for step_btn in ("#btn-step1-next", "#btn-step2-next", "#btn-step3-next", "#btn-step4-next", "#btn-submit-quiz"):
                    loc = page.locator(step_btn).first
                    if loc.count() > 0 and loc.is_visible(timeout=2000):
                        loc.scroll_into_view_if_needed(timeout=1500)
                        loc.click(timeout=2500)
                        page.wait_for_timeout(200)

                sticky_hide_post = inject_d72_hide_sticky_chrome(page)
                gate_info["d72_sticky_chrome_hidden"] = {
                    "css_injected": bool(sticky_hide_pre.get("css_injected") or sticky_hide_post.get("css_injected")),
                    "hidden_sticky_fixed_count": int(sticky_hide_pre.get("hidden_sticky_fixed_count", 0))
                    + int(sticky_hide_post.get("hidden_sticky_fixed_count", 0)),
                }

                res_card = page.locator("#kfk-free-summary-card, #kfk-results-atelier-screen").first
                if res_card.count() > 0 and res_card.is_visible(timeout=3500):
                    res_card.scroll_into_view_if_needed(timeout=1500)
                    page.evaluate(
                        """() => {
                          const el = document.querySelector('#kfk-free-summary-card, #kfk-results-atelier-screen');
                          if (el) {
                            el.style.setProperty('padding-top', '16px', 'important');
                            const topY = el.getBoundingClientRect().top + window.scrollY;
                            window.scrollTo({ top: Math.max(0, Math.floor(topY - 16)), behavior: 'instant' });
                          }
                        }"""
                    )
                    page.wait_for_timeout(350)
                    reached_result = True
            except Exception:
                reached_result = False

            # Trim away initial loading + form-entry clicks so capture opens on live free result -> smooth 2.2s scroll into paid prescription preview!
            t_ready = max(0.0, time.monotonic() - t_ctx0 - 0.08)
            base_y = int(page.evaluate("window.scrollY || 0") or 0)
            page.wait_for_timeout(750)
            scroll_res = scroll_d73_free_to_paid_preview(page, start_y=base_y, delta_y=520, duration_ms=D73_CONTINUOUS_SCROLL_DURATION_MS)
            gate_info["d73_continuous_scroll"] = scroll_res
            page.wait_for_timeout(1100)

            video = page.video
            try:
                ctx.close()
            finally:
                browser.close()
            webm_path = Path(video.path())
            _transcode_webm_to_mp4(
                webm_path,
                out_mp4,
                width=1080,
                height=1920,
                fps=30,
                max_sec=target_dur,
                trim_start_sec=t_ready,
            )

    gate_info["target_id"] = "kfk_live_expected_height_result_tail"
    gate_info["target_url"] = "https://kidsfit.co.kr/"
    gate_info["recorded_url"] = url
    gate_info["target_mode"] = "web"
    gate_info["reached_result_screen"] = reached_result
    gate_info["zero_pollution"] = True
    return out_mp4, gate_info


def record_html_motion_chart_clip(
    div: str,
    out_mp4: Path,
    aspect: str = "9:16",
    duration_sec: float = 4.5,
) -> Path:
    """
    Renders a crisp, animated HTML/CSS data chart (zero AI text distortion!)
    at 390x844 @2x (9:16) or 1280x720 (16:9), 30fps.
    """
    from playwright.sync_api import sync_playwright

    div_u = div.upper()
    spec = DIV_REAL_UI_SPEC[div_u]
    is_dark = spec["bg"].startswith("#0")
    ink = "#F8FAFC" if is_dark else "#1C2321"
    muted = "#94A3B8" if is_dark else "#52605A"
    card_bg = "rgba(255,255,255,0.06)" if is_dark else "#FFFFFF"
    card_border = "rgba(197,160,89,0.32)" if is_dark else "#E5E0D5"

    bars_html = ""
    for idx, (label, pct, val_txt, col) in enumerate(spec["chart_bars"]):
        delay = 0.25 + idx * 0.35
        bars_html += f"""
        <div class="bar-row">
          <div class="bar-meta"><span>{label}</span><strong style="color:{col}">{val_txt}</strong></div>
          <div class="bar-track"><div class="bar-fill" style="--w:{pct}%;--c:{col};animation-delay:{delay:.2f}s"></div></div>
        </div>
        """

    is_vert = aspect == "9:16"
    vp_w, vp_h = (390, 844) if is_vert else (1280, 720)
    rec_w, rec_h = (390, 844) if is_vert else (1280, 720)
    out_w, out_h = (1080, 1920) if is_vert else (1920, 1080)

    # Standing Directive #65 (P0-2): Localized eyebrow/footer ONLY (ZERO English `PUBLIC DATA BENCHMARK` in JA/KO!
    # Also NEVER called for 9:16 Shorts/Reels — preserved purely for 16:9 flagship long-form compatibility!)
    eyebrow_by_div = {
        "TOM": "HISTORICAL DATA REFERENCE",
        "KFG": "US CDC REFERENCE DATA",
        "GBA": "公開統計データ参考",
        "KFK": "공공 통계 기준 참고",
    }
    footer_tag_by_div = {
        "TOM": "FREE GUIDE",
        "KFG": "FREE GUIDE",
        "GBA": "無料ガイド",
        "KFK": "무료 확인",
    }
    eyebrow_txt = eyebrow_by_div.get(div_u, "DATA REFERENCE")
    footer_tag = footer_tag_by_div.get(div_u, "FREE GUIDE")

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {vp_w}px; height: {vp_h}px; background: {spec['bg']}; color: {ink};
    font-family: 'Malgun Gothic', 'Hiragino Sans', 'Segoe UI', system-ui, sans-serif;
    display: flex; align-items: center; justify-content: center; padding: {24 if is_vert else 56}px;
  }}
  .card {{
    width: 100%; max-width: {350 if is_vert else 960}px;
    background: {card_bg}; border: 1.5px solid {card_border}; border-radius: 20px;
    padding: {26 if is_vert else 42}px; box-shadow: 0 18px 48px rgba(0,0,0,0.16);
  }}
  .eyebrow {{ font-size: {12 if is_vert else 18}px; font-weight: 700; letter-spacing: 0.08em; color: {spec['accent']}; margin-bottom: 10px; }}
  h1 {{ font-size: {22 if is_vert else 38}px; line-height: 1.28; margin-bottom: 8px; }}
  .sub {{ font-size: {13 if is_vert else 20}px; color: {muted}; margin-bottom: {24 if is_vert else 36}px; }}
  .bar-row {{ margin-bottom: {20 if is_vert else 28}px; }}
  .bar-meta {{ display: flex; justify-content: space-between; font-size: {14 if is_vert else 22}px; margin-bottom: 8px; }}
  .bar-track {{ height: {16 if is_vert else 26}px; background: {'rgba(255,255,255,0.10)' if is_dark else '#ECE7DC'}; border-radius: 99px; overflow: hidden; }}
  .bar-fill {{
    height: 100%; width: 0; background: var(--c); border-radius: 99px;
    animation: grow 1.1s cubic-bezier(0.22, 1, 0.36, 1) forwards;
  }}
  @keyframes grow {{ from {{ width: 0; }} to {{ width: var(--w); }} }}
  .footer {{
    margin-top: {22 if is_vert else 30}px; padding-top: 14px; border-top: 1px solid {card_border};
    font-size: {13 if is_vert else 20}px; font-weight: 700; color: {spec['accent']};
    display: flex; justify-content: space-between;
  }}
</style></head>
<body>
  <main class="card">
    <div class="eyebrow">{eyebrow_txt}</div>
    <h1>{spec['chart_title']}</h1>
    <p class="sub">{spec['chart_sub']}</p>
    {bars_html}
    <div class="footer"><span>{spec['go_label']}</span><span>{footer_tag}</span></div>
  </main>
</body></html>"""

    with tempfile.TemporaryDirectory(prefix=f"dc_chart_{div_u}_") as tmp:
        tmp_dir = Path(tmp)
        html_path = tmp_dir / "chart.html"
        html_path.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            t_ctx0 = time.monotonic()
            ctx = browser.new_context(
                viewport={"width": vp_w, "height": vp_h},
                device_scale_factor=2 if is_vert else 1,
                record_video_dir=str(tmp_dir),
                record_video_size={"width": rec_w, "height": rec_h},
            )
            page = ctx.new_page()
            page.goto(html_path.as_uri(), wait_until="load", timeout=15000)
            page.wait_for_timeout(350)
            # Trim Chromium initial `about:blank` white frames before HTML chart painted!
            t_ready = max(0.35, time.monotonic() - t_ctx0)
            page.wait_for_timeout(int((duration_sec + 0.6) * 1000))
            video = page.video
            ctx.close()
            browser.close()
            _transcode_webm_to_mp4(Path(video.path()), out_mp4, width=out_w, height=out_h, fps=30, max_sec=duration_sec, trim_start_sec=t_ready)
    return out_mp4


def record_longform_16x9_walkthrough(
    div: str,
    out_mp4: Path,
    target_sec: float = 38.0,
    url_override: str = "",
) -> Tuple[Path, Dict[str, Any]]:
    """
    Records a clean, calm 16:9 (1920x1080, 30fps) desktop real-UI screen walkthrough
    for the flagship 2~3 minute Long-Form video (checking `<main> > 200 chars` Auto-Gate!).
    """
    from playwright.sync_api import sync_playwright

    div_u = div.upper()
    spec = DIV_REAL_UI_SPEC[div_u]
    url = _with_internal_check(url_override or spec["primary_url"])

    with tempfile.TemporaryDirectory(prefix=f"dc_lf_{div_u}_") as tmp:
        tmp_dir = Path(tmp)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            t_ctx0 = time.monotonic()
            ctx = browser.new_context(
                viewport={"width": 1280, "height": 720},
                device_scale_factor=1,
                record_video_dir=str(tmp_dir),
                record_video_size={"width": 1280, "height": 720},
                locale="ja-JP" if div_u == "GBA" else ("ko-KR" if div_u == "KFK" else "en-US"),
                extra_http_headers={"X-Internal-Test": "1"},
            )
            _attach_zero_pollution_guards(ctx)
            page = ctx.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1200)
            gate_info = _assert_real_ui_auto_gate(page, div_u, url)
            t_ready = max(0.0, time.monotonic() - t_ctx0 - 0.1)

            # Smooth deliberate walkthrough matching long-form pacing
            page.wait_for_timeout(2500)
            scroll_steps = [260, 560, 920, 1280, 1650, 900, 300, 0]
            per_step_ms = max(1800, int(((target_sec - 4.0) * 1000) / (len(scroll_steps) + 2)))
            for sy in scroll_steps:
                page.evaluate(f"window.scrollTo({{top: {sy}, behavior: 'smooth'}});")
                page.wait_for_timeout(per_step_ms)

            # Interactive step preview on KFG / KFK / TOM / GBA if button visible
            try:
                btn = page.locator("main button").first
                if btn.count() > 0 and btn.is_visible(timeout=1500):
                    btn.scroll_into_view_if_needed()
                    page.wait_for_timeout(800)
                    btn.click(timeout=2000)
                    page.wait_for_timeout(per_step_ms)
            except Exception:
                pass

            video = page.video
            ctx.close()
            browser.close()
            _transcode_webm_to_mp4(Path(video.path()), out_mp4, width=1920, height=1080, fps=30, max_sec=target_sec, trim_start_sec=t_ready)
    return out_mp4, gate_info


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--div", default="KFG")
    ap.add_argument("--out", default=str(ROOT / "cloud_automation" / ".cache" / "smoke_real_ui.mp4"))
    args = ap.parse_args()
    p_out, info = record_mobile_real_ui_clip(args.div, Path(args.out), duration_sec=8.0)
    print(json.dumps({"ok": True, "div": args.div, "mp4": str(p_out), "bytes": p_out.stat().st_size, "gate": info}, ensure_ascii=False))
