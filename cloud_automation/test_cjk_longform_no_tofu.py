#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression test preventing CJK □ tofu boxes on 16:9 flagship longform chapter headers & subtitles."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import zero_ai_video_composer as zv  # noqa: E402


def test_cjk_fonts_resolve_to_real_truetype():
    for lang in ("ko", "ja", "en"):
        f = zv._pick_font(lang, 26)
        assert hasattr(f, "path") and f.path, f"[{lang}] Resolved to bitmap default font (tofu risk!): {f}"
        if lang in ("ko", "ja"):
            low = str(f.path).lower()
            assert "segoe" not in low and "arial" not in low and "dejavu" not in low, (
                f"[{lang}] Latin-only font selected for CJK: {f.path}"
            )


def test_longform_top_chapter_pill_renders_cjk_cleanly(tmp_path: Path):
    for div, lang, line, badge in [
        ("GBA", "ja", "新NISAの過去25年統計を確認します。", "01 · 新NISAで迷いやすい3つの壁  ·  getbreakai.com/go/yt"),
        ("KFK", "ko", "질병관리청 공식 또래 백분위를 계산합니다.", "01 · 단순 부모 키 평균이 어긋나는 이유  ·  kidsfit.co.kr/go/yt"),
    ]:
        out_png = tmp_path / f"{div}_sub.png"
        zv.render_single_line_subtitle_png(
            div=div,
            lang=lang,
            line_text=line,
            out_png=out_png,
            width=1920,
            height=1080,
            footer_go_url=badge,
        )
        assert out_png.exists() and out_png.stat().st_size > 15_000
