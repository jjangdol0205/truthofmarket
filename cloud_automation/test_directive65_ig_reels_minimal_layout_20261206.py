#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standing Directive #65 Regression Test Suite (2026-12-06 — 5-Account IG Real Audit Overhaul):
  (a) [P0-2] ZERO `save_card` (beige 3-line table) & ZERO `PUBLIC DATA BENCHMARK` fixed bar charts
      across all 5 divisions' Shorts/Reels timelines & composers.
  (b) [P0-1] Strict YouTube MP4 vs Instagram Reels MP4 separation:
      IG overlays/MP4 contain ZERO `관련 동영상` / `Related Video` / `関連動画` / `/go/yt` / yellow CTA box,
      with Fail-Closed `ValueError` on any leakage, and real pixel verification on rendered IG vs YT MP4s.
  (c) [P0-3] TOM/GBA `smh_fg_meta` stale-cache data-consistency gate (`12/03 18.5` vs `12/02 6.7` mismatch
      blocked + synchronized single-metric minimal focus MP4 rendered) + KFG/KFK topic-specific minimal focus
      (bone age / backpack 10% never recycles unrelated generic percentile screen).
  (d) [P1-4] All 5 divisions' `build_ig_caption_with_line1_cta` output contains ZERO fixed 1·2·3 boilerplate
      checklists (KFK '책가방 무게 10%' & HERO included), retains episode keywords + binary question + `/go/ig`,
      and `check_promo_hard_gate(..., surface='ig_caption')` Fail-Closed blocks `/go/yt` & legacy 1·2·3 text.
"""

from __future__ import annotations

import re
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, List, Tuple

import numpy as np
import pytest
from PIL import Image

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import flow_character_track as fct  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import real_ui_mobile_recorder as rui  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def _count_yellow_cta_pixels_in_safezone(img_rgb: Image.Image) -> int:
    """Counts YouTube golden-yellow CTA box pixels `(R>=240, G>=205, B<=100)` inside `Y=1095..1270`."""
    arr = np.asarray(img_rgb.convert("RGB"), dtype=np.uint8)
    band = arr[1095:1270, 60:1020, :]
    mask = (band[:, :, 0] >= 240) & (band[:, :, 1] >= 205) & (band[:, :, 2] <= 100)
    return int(np.sum(mask))


def _make_silent_wav(path: Path, dur_sec: float = 12.2, sr: int = 24000) -> Path:
    n = int(sr * dur_sec)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b"\x00\x00" * n)
    return path


def test_p0_2_zero_save_card_and_zero_public_data_benchmark_across_all_5_divs() -> None:
    # 1. KFK timeline has 0 `save_card` and 0 `chart` segments
    for tot in (14.0, 20.0, 28.0):
        plan = zv.build_kfk_winner_timeline(tot, has_broll=True)
        kinds = [k for k, _ in plan]
        assert "save_card" not in kinds, f"Forbidden save_card in KFK timeline: {plan}"
        assert "chart" not in kinds, f"Forbidden chart in KFK timeline: {plan}"
        assert plan[0][0] == "hook" and 1.5 <= plan[0][1] <= 2.2

    # 2. `real_ui_mobile_recorder.py` has ZERO hardcoded English `PUBLIC DATA BENCHMARK` HTML badge
    rui_src = (CLOUD_DIR / "real_ui_mobile_recorder.py").read_text(encoding="utf-8")
    assert '<div class="eyebrow">PUBLIC DATA BENCHMARK</div>' not in rui_src

    # 3. `compose_zero_ai_short` & `compose_flow_character_short` & `cloud_promo_runner` Shorts path
    #    NEVER invoke `save_card_mp4` or `record_html_motion_chart_clip`
    zv_src = (CLOUD_DIR / "zero_ai_video_composer.py").read_text(encoding="utf-8")
    compose_fn_src = zv_src.split("def compose_zero_ai_short(", 1)[1].split("def compose_flagship_longform_16x9(", 1)[0]
    assert "render_saveable_3line_comparison_card_png" not in compose_fn_src
    assert "save_card_mp4" not in compose_fn_src
    assert "motion_chart_mp4.exists()" not in compose_fn_src

    cpr_src = (CLOUD_DIR / "cloud_promo_runner.py").read_text(encoding="utf-8")
    # Ensure `record_html_motion_chart_clip` is not called in the Shorts run_daily_cycle block
    cycle_tail = cpr_src[cpr_src.index("def render_hero_trot_music_short_mp4(") :]
    assert "record_html_motion_chart_clip(" not in cycle_tail


def test_p0_1_ig_overlay_fail_closed_and_separate_yt_vs_ig_mp4_rendering(tmp_path: Path, monkeypatch: Any) -> None:
    # 1. Fail-Closed `assert_ig_overlay_text_clean` blocks EVERY YouTube-only token
    for bad_tok in (
        "아래 관련 동영상 1번 터치",
        "Tap Related Video below",
        "下の関連動画を1タップ",
        "kidsfit.co.kr/go/yt",
        "https://truthofmarket.com/go/yt-b",
    ):
        with pytest.raises(ValueError, match="DIRECTIVE #65 IG OVERLAY BLOCKED"):
            phg.assert_ig_overlay_text_clean(bad_tok)

    # 2. `render_single_line_subtitle_png(..., platform="instagram")` strips yellow CTA box & /go/yt
    yt_png = tmp_path / "yt_tail.png"
    ig_png = tmp_path / "ig_tail.png"
    zv.render_single_line_subtitle_png(
        "KFK", "ko", "책가방 무게는 체중 10% 이하", yt_png,
        footer_go_url="kidsfit.co.kr/go/yt", show_ending_cta=True, platform="youtube",
    )
    zv.render_single_line_subtitle_png(
        "KFK", "ko", "책가방 무게는 체중 10% 이하", ig_png,
        footer_go_url="kidsfit.co.kr/go/yt", show_ending_cta=True, platform="instagram",
    )
    with Image.open(yt_png) as im_yt, Image.open(ig_png) as im_ig:
        assert _count_yellow_cta_pixels_in_safezone(im_yt) > 15_000, "Expected YouTube yellow CTA box on YT PNG"
        assert _count_yellow_cta_pixels_in_safezone(im_ig) == 0, "Yellow CTA box leaked into IG PNG!"

    # Passing forbidden YT text into IG subtitle MUST raise ValueError Fail-Closed
    with pytest.raises(ValueError, match="DIRECTIVE #65 IG OVERLAY BLOCKED"):
        zv.render_single_line_subtitle_png(
            "KFK", "ko", "아래 관련 동영상 1번 터치", tmp_path / "bad_ig.png", platform="instagram",
        )

    # `flow_character_track.render_ui_with_pip_overlay_png(..., platform="instagram")` also strips yellow CTA
    pip_ig_png = tmp_path / "pip_ig.png"
    pip_meta = fct.render_ui_with_pip_overlay_png(
        "KFK", "ko", "2026.12.06 체크", "책가방 무게 체중 10% 이하", None, pip_ig_png,
        show_ending_cta=True, platform="instagram",
    )
    assert pip_meta["show_ending_cta"] is False
    with Image.open(pip_ig_png) as im_pip:
        assert _count_yellow_cta_pixels_in_safezone(im_pip) == 0

    # 3. End-to-end `compose_zero_ai_short(..., out_mp4=yt_mp4, out_ig_mp4=ig_mp4)` renders TWO clean MP4s
    base_ui_mp4, _ = rui.render_minimal_single_metric_focus_mp4(
        "KFK",
        tmp_path / "focus_ui.mp4",
        episode_title="책가방 무게 10% 넘으면 초등 척추 압박",
        episode_body="초등학생 책가방 무게는 체중의 10% 이하로 맞춰야 합니다.",
        duration_sec=5.0,
    )

    def fake_tts(lines: List[str], voice_id: str, out_dir: Path, lang: str = "ko") -> Tuple[Path, List[Tuple[float, float, str]], float]:
        out_dir.mkdir(parents=True, exist_ok=True)
        wav_p = _make_silent_wav(out_dir / "voice.wav", dur_sec=12.4)
        cues = [(0.2, 5.8, lines[0]), (6.0, 12.1, lines[-1])]
        return wav_p, cues, 12.4

    monkeypatch.setattr(zv, "synthesize_chunked_speech_with_pauses", fake_tts)

    yt_mp4 = tmp_path / "kfk_yt.mp4"
    ig_mp4 = tmp_path / "kfk_ig.mp4"
    zv.compose_zero_ai_short(
        div="KFK",
        lang="ko",
        voice_id="ko-KR-SunHiNeural",
        spoken_script="책가방 무게가 체중의 10%를 넘으면 성장기 어깨에 부담이 쌓입니다. 오늘 저녁 가방 무게부터 확인해 보세요.",
        faceless_stock_mp4=None,
        real_ui_mp4=base_ui_mp4,
        motion_chart_mp4=None,
        out_mp4=yt_mp4,
        out_ig_mp4=ig_mp4,
    )
    assert yt_mp4.exists() and yt_mp4.stat().st_size > 50_000
    assert ig_mp4.exists() and ig_mp4.stat().st_size > 50_000

    # Extract final-tail frame (@10.8s) from BOTH MP4s and prove YT has yellow CTA while IG has 0 yellow CTA pixels!
    ffmpeg = zv._get_ffmpeg()
    yt_frame = tmp_path / "yt_tail_frame.png"
    ig_frame = tmp_path / "ig_tail_frame.png"
    for src_v, dst_f in ((yt_mp4, yt_frame), (ig_mp4, ig_frame)):
        subprocess.run(
            [ffmpeg, "-y", "-threads", "2", "-ss", "10.80", "-i", str(src_v), "-frames:v", "1", str(dst_f)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60,
        )
    with Image.open(yt_frame) as f_yt, Image.open(ig_frame) as f_ig:
        assert _count_yellow_cta_pixels_in_safezone(f_yt) > 15_000, "YT MP4 tail frame missing YouTube CTA box"
        assert _count_yellow_cta_pixels_in_safezone(f_ig) == 0, "IG MP4 tail frame leaked YouTube yellow CTA box!"

    # 4. Verify `cloud_promo_runner.py` passes `ig_rendered_mp4` (NEVER `rendered_mp4`) to `publish_instagram_reel_via_r2`
    cpr_src = (CLOUD_DIR / "cloud_promo_runner.py").read_text(encoding="utf-8")
    call_idx = cpr_src.index("ig_res = publish_instagram_reel_via_r2(")
    call_block = cpr_src[call_idx : call_idx + 260]
    assert "ig_rendered_mp4" in call_block
    assert "rendered_mp4," not in call_block.replace("ig_rendered_mp4,", "")


def test_p0_3_tom_smh_fg_stale_cache_mismatch_gate_and_kfg_kfk_topic_minimal_focus(tmp_path: Path) -> None:
    # 1. `?internal_check=1&nocache=<ts>` URL builder
    u_nc = rui._with_internal_check_and_nocache("https://truthofmarket.com/smh-fear-greed", ts_override=1796500000)
    assert "internal_check=1" in u_nc and "nocache=1796500000" in u_nc

    # 2. TOM stale cache mismatch: expected 12/03 18.5 ($469.17) vs stale DOM 12/02 6.7 ($455.42) -> MUST REJECT!
    smh_meta_today = {
        "as_of_date": "2026-12-03",
        "score": 18.5,
        "label_en": "Extreme Fear",
        "prices": {"SMH": 469.17},
    }
    stale_dom = "SMH Fear & Greed Index 6.7 / 100 · As of 2026-12-02 (12/02 Close) · SMH $455.42"
    fresh_dom = "SMH Fear & Greed Index 18.5 / 100 · As of 2026-12-03 (12/03 Close) · SMH $469.17"

    ok_stale, stale_errs = rui.verify_live_ui_matches_smh_fg_meta(stale_dom, smh_meta_today)
    assert ok_stale is False, f"Stale 12/02 6.7 DOM should be rejected against 12/03 18.5: {stale_errs}"
    assert any("stale_score_mismatch" in e for e in stale_errs)
    assert any("stale_date_mismatch" in e for e in stale_errs)
    assert any("stale_smh_price_mismatch" in e for e in stale_errs)

    ok_fresh, fresh_errs = rui.verify_live_ui_matches_smh_fg_meta(fresh_dom, smh_meta_today)
    assert ok_fresh is True and fresh_errs == []

    # 3. Synchronized TOM minimal focus MP4 renders clean 1080x1920 synced to 18.5 & $469.17 (Zero Hangul!)
    tom_focus_mp4, tom_meta = rui.render_minimal_single_metric_focus_mp4(
        "TOM", tmp_path / "tom_sync_focus.mp4", smh_fg_meta=smh_meta_today, duration_sec=4.0,
    )
    assert tom_focus_mp4.exists() and tom_focus_mp4.stat().st_size > 15_000
    assert tom_meta["hero_metric"] == "18.5 / 100"
    assert "469.17" in tom_meta["sub_label"] and "12/03" in tom_meta["sub_label"]
    assert not HANGUL_RE.search(tom_meta["hero_metric"] + tom_meta["sub_label"] + tom_meta["context_line"])

    # 4. KFG bone-age & KFK backpack 10% skip generic percentile UI and render topic-matched minimal focus!
    use_kfg, r_kfg = rui.should_use_minimal_focus_instead_of_generic_ui(
        "KFG", {"target_id": "kfg_growth_atelier"},
        episode_title="Why a 1-Year-Old Bone-Age X-Ray Skews Adult Height",
        episode_body="Adjust elapsed months before paying $300 for another wrist X-ray.",
    )
    assert use_kfg is True and "bone" in r_kfg
    kfg_metric = rui.extract_topic_focus_metric("KFG", "Bone-Age X-Ray Check", "Before a $300 wrist X-ray")
    assert "Bone Age" in kfg_metric["hero_metric"]
    assert not HANGUL_RE.search(kfg_metric["hero_metric"] + kfg_metric["sub_label"])

    use_kfk, r_kfk = rui.should_use_minimal_focus_instead_of_generic_ui(
        "KFK", {"target_id": "kfk_kdca_atelier"},
        episode_title="책가방 무게 10% 넘으면 초등 아이 척추가 눌립니다",
        episode_body="초등학생 책가방 무게는 체중의 10% 이하가 기준입니다.",
    )
    assert use_kfk is True and "책가방" in r_kfk
    kfk_metric = rui.extract_topic_focus_metric("KFK", "책가방 무게 10% 기준", "체중의 10% 이하")
    assert "10%" in kfk_metric["hero_metric"]


def test_p1_4_ig_captions_zero_boilerplate_123_all_5_divs_and_hard_gate_blocks_leaks() -> None:
    assert phg.IG_SAVE_CHECKLIST_3ITEM_BY_DIV == {}

    cases = {
        "KFK": (
            "책가방 무게가 체중의 10%를 넘으면 초등 성장 리듬이 흔들리는 이유 #Shorts",
            "초등학생 책가방 무게는 아이 체중의 10% 이하로 맞추는 것이 어깨·척추 부담을 줄이는 기준입니다.",
            "우리 아이 책가방 무게 확인해 보셨나요? 1번 체중 10% 이하 vs 2번 10% 초과·아직 안 재봄 (1번/2번으로 남겨주세요)",
            "책가방",
        ),
        "HERO": (
            "명절 끝 딸이 냉장고에 붙여둔 세 줄 인사, 백운호 〈어머니의 봄날〉 #Shorts",
            "자식 뒷모습 배웅하고 텅 빈 부엌에서 가슴 뭉클했던 어머님 사연과 백운호 노래를 들려드립니다.",
            "오늘 마음에 남은 백운호 노래는? 1번 어머니의 봄날 vs 2번 백운호 연가 (숫자만 남겨주세요)",
            "냉장고",
        ),
        "TOM": (
            "One -30% Crash in Year 1 of Retirement Cuts 401(k) Longevity by 9 Years #Shorts",
            "Holding 24 months of living bills in short Treasuries avoids selling stocks at the bottom.",
            "Biggest fear at 60+: 1) a 30% first-year crash or 2) steady inflation? Reply 1 or 2.",
            "401(k)",
        ),
        "KFG": (
            "Before a $300 Bone-Age X-Ray: Why Elapsed Months Shift Height Estimates #Shorts",
            "Track yearly inches gained on the US CDC 2000 curve before paying for repeat wrist X-rays.",
            "Before a $300 bone-age X-ray: 1) check home pace or 2) book now? Reply 1 or 2.",
            "Bone-Age",
        ),
        "GBA": (
            "【警告】50代の新NISA、朝9時の成行注文で老後資金を削る落とし穴 #Shorts",
            "25年データ(-27.8% vs -50.9%)で新NISAと個人向け国債の安全比率を落ち着いて確認しましょう。",
            "新NISAの安全資金、どちらを重視しますか？ ①銀行預金 ②個人向け国債（①か②で教えてください）",
            "成行注文",
        ),
    }
    retired_phrases = (
        "기상 직후 30분 이내 맨발로 매달 같은 날",
        "밤 9시 30분 전 소등으로 깊은 서파수면",
        "6개월 지난 뼈나이 결과는 경과 시차",
        "오늘 밤 어머님·아버님께 안부 전화 한 통 먼저 드리기",
        "Keep 24 months of bills in SGOV / T-Bills so you never sell",
        "Measure barefoot within 30 minutes of waking on hard flat floor",
        "生活費24ヶ月分の円預金・個人向け国債を株式と完全に分けて守る",
    )

    for div, (title, body, q, must_kw) in cases.items():
        cap = phg.build_ig_caption_with_line1_cta(
            div=div,
            title=title,
            slide_body=body,
            either_or_q=q,
            go_ig_url=phg.build_clean_go_link(div, "ig"),
        )
        assert must_kw in cap, f"{div} missing topic keyword {must_kw!r}: {cap}"
        assert "/go/yt" not in cap.lower(), f"{div} leaked /go/yt in IG caption: {cap}"
        assert "/go/ig" in cap.lower(), f"{div} missing /go/ig in IG caption: {cap}"
        for bp in retired_phrases:
            assert bp not in cap, f"{div} leaked retired boilerplate {bp!r}: {cap}"
        ok, errs = phg.check_promo_hard_gate(div, cap, surface="ig_caption")
        assert ok, f"{div} IG caption failed Hard Gate: {errs}"
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(cap)

    # Negative Fail-Closed tests on `check_promo_hard_gate(..., surface='ig_caption')`
    ok_yt_leak, errs_yt_leak = phg.check_promo_hard_gate("KFK", "책가방 체크 kidsfit.co.kr/go/yt", surface="ig_caption")
    assert not ok_yt_leak and "ig_caption_contains_yt_link" in errs_yt_leak

    ok_rel_leak, errs_rel_leak = phg.check_promo_hard_gate("KFK", "아래 관련 동영상 1번 터치하세요", surface="ig_caption")
    assert not ok_rel_leak and "ig_caption_contains_yt_related_video" in errs_rel_leak

    ok_bp_leak, errs_bp_leak = phg.check_promo_hard_gate(
        "KFK",
        "책가방 체크\n\n1. 기상 직후 30분 이내 맨발로 매달 같은 날 아이 키 기록하기",
        surface="ig_caption",
    )
    assert not ok_bp_leak and any("ig_caption_legacy_boilerplate_123" in e for e in errs_bp_leak)
