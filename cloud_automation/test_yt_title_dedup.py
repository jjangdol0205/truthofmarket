#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for YouTube Shorts anti-duplicate title guard & TOM daily angle rotation."""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloud_promo_runner as cpr  # noqa: E402
from promo_hard_gate import check_promo_hard_gate  # noqa: E402

HANGUL_RE = re.compile(r"[\uAC00-\uD7A3\u1100-\u11FF\u3130-\u318F]")


def test_exact_and_score_jitter_collision_resolved_for_tom():
    recent = [
        "SMH Fear & Greed Just Hit 3.7 (Extreme Fear): What Happened Below 10 Since 2000 #Shorts",
        "SMH Fear & Greed Just Hit 4.7 (Extreme Fear): What Happened Below 10 Since 2000 #Shorts",
    ]
    # Exact repeat
    out1 = cpr.ensure_unique_yt_title(
        "TOM",
        "SMH Fear & Greed Just Hit 3.7 (Extreme Fear): What Happened Below 10 Since 2000 #Shorts",
        recent,
        seed_key="2026-11-30:SLOT_A:1",
        date_str="2026-11-30",
    )
    assert cpr._title_norm_prefix28(out1) not in {cpr._title_norm_prefix28(r) for r in recent}
    assert cpr._title_raw_prefix28(out1) not in {cpr._title_raw_prefix28(r) for r in recent}
    assert "#Shorts" in out1
    assert len(out1) <= 95
    assert not HANGUL_RE.search(out1)

    # Score jitter repeat (same 26-char opening, score changed 3.7 -> 4.9)
    out2 = cpr.ensure_unique_yt_title(
        "TOM",
        "SMH Fear & Greed Just Hit 4.9 (Extreme Fear): What Happened Below 10 Since 2000 #Shorts",
        recent + [out1],
        seed_key="2026-11-30:SLOT_A:2",
        date_str="2026-11-30",
    )
    assert cpr._title_norm_prefix28(out2) not in {cpr._title_norm_prefix28(r) for r in recent + [out1]}
    assert cpr._title_template_prefix22(out2) not in {cpr._title_template_prefix22(r) for r in recent + [out1]}
    assert "#Shorts" in out2
    assert len(out2) <= 95
    assert not HANGUL_RE.search(out2)


def test_all_angle_prefixes_exhausted_triggers_date_fallback_and_no_prefix_stacking():
    base = "SMH Fear & Greed Hits 3.7 (Extreme Fear): What Happened Below 10 Since 2000"
    recent = [f"{base} #Shorts", f"Live Check: {base} #Shorts"] + [
        f"{p}{base} #Shorts" for p in cpr._DEDUP_ANGLE_PREFIXES["TOM"]
    ]
    out = cpr.ensure_unique_yt_title(
        "TOM",
        f"Live Check: {base} #Shorts",
        recent,
        seed_key="2026-11-30:exhaust",
        date_str="2026-11-30",
    )
    assert cpr._title_norm_prefix28(out) not in {cpr._title_norm_prefix28(r) for r in recent}
    assert "Live Check:" not in out  # old known prefix stripped, never stacked!
    assert "Nov 30" in out
    assert "#Shorts" in out
    assert len(out) <= 95
    assert not HANGUL_RE.search(out)


def test_tom_daily_briefing_rotates_7_unique_angles_even_when_weekend_score_unchanged():
    flat_snap = {
        "as_of_date": "2026-11-29",
        "score": 4.7,
        "score_str": "4.7",
        "label_en": "Extreme Fear",
        "drawdown_52w_pct": "-34.2%",
        "rot_20d_pct": "-22.1%",
        "prices": {"SMH": 440.06, "XLV": 184.20, "QQQ": 650.99, "VIX": 21.4},
    }
    seen_norm28 = set()
    seen_raw28 = set()
    for seed in range(7):
        pkg = cpr.build_tom_daily_smh_fg_briefing_package(flat_snap, slot_id="SLOT_A", rot_q_seed=seed)
        t = pkg["yt_title"]
        assert len(t) <= 98
        assert "#Shorts" in t
        assert not HANGUL_RE.search(t)
        ok_hg, errs = check_promo_hard_gate("TOM", f"{t}\n{pkg['description']}", surface="youtube_desc")
        assert ok_hg, f"Hard gate failed for seed={seed} title={t!r}: {errs}"
        n28 = cpr._title_norm_prefix28(t)
        r28 = cpr._title_raw_prefix28(t)
        assert n28 not in seen_norm28, f"Duplicate norm28 at seed={seed}: {t}"
        assert r28 not in seen_raw28, f"Duplicate raw28 at seed={seed}: {t}"
        seen_norm28.add(n28)
        seen_raw28.add(r28)


def test_all_5_divisions_dedup_guardrails():
    samples = {
        "TOM": "SMH Fear & Greed Hits 4.7 (Extreme Fear): 2000-2025 History #Shorts",
        "KFG": "US CDC Child Height Velocity Check: 6-Month Family Routine #Shorts",
        "GBA": "米国半導体・恐怖指数4.7（高値比-34.2%）｜新NISA25年統計 #Shorts",
        "HERO": "♪ 백운호 〈어머니의 봄날〉 1절 첫 소절 무대 #백운호 #트로트",
        "KFK": "6개월 전 찍은 우리 아이 뼈나이, 오늘 기준 시차 확인법 #Shorts",
    }
    for div, title in samples.items():
        out = cpr.ensure_unique_yt_title(div, title, [title], seed_key=f"2026-11-30:{div}", date_str="2026-11-30")
        assert out != title
        assert cpr._title_norm_prefix28(out) != cpr._title_norm_prefix28(title)
        assert len(out) <= 95
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(out), f"Hangul leaked in {div}: {out}"
        if div == "HERO":
            assert "백운호" in out and "황영웅" not in out
