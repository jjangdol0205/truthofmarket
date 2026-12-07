#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standing Directive #69 (2026-12-07 08:21 KST Hotfix + Bluesky reply_midday + KFK 3.5s Live UI Tail)
Regression & Non-Mocked Live Verification Suite:
  1. Non-mocked live `fetch_live_smh_fg_snapshot(force_refresh=True)` against
     `https://truthofmarket.com/data/semi_overview.json` (list-typed `comparisons` crash fixed,
     `smh_fg_score`/`smh_fg_dd52w`/`smh_price`/`xlv_price` keys present, `smh_fg_meta` passed into
     `build_tom_daily_smh_fg_briefing_package`).
  2. `extract_topic_focus_metric()` displays BOTH `SMH $440.79` AND `XLV $185.38` on synchronized
     TOM & GBA fallback screens (`Zero-Hangul` enforced).
  3. Bluesky `reply_midday` track (`TOM` & `KFG`) builds unique `seed_offset=2` self-reply payload
     with 0 inline URLs + `/go/bsky-reply` card, `#Parenting` single tag (`#MedSky` hard blocked),
     independent ledger dedupe, and `social-bsky-x-golden.yml` enforces `>= 4h` inter-post intervals.
  4. Div 5 `KFK` records live mobile `kidsfit.co.kr/?internal_check=1` expected-height result screen
     (`<main> > 200`, zero D1 pollution) and pixel-proves `compose_zero_ai_short()` uses
     `kfk_tail_real_ui_mp4` specifically in the final `3.5s` (`p_kind == "real_ui"`) while keeping
     mid-video `focus_body` on `#65` P0-3 topic-matched single-metric focus, plus KFK YT Line 1
     & pinned comment bridge verification.
"""

from __future__ import annotations

import re
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsx  # noqa: E402
import cloud_promo_runner as runner  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import real_ui_mobile_recorder as rui  # noqa: E402
import zero_ai_video_composer as zvc  # noqa: E402

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


def test_task1_live_non_mocked_semi_overview_snapshot_and_tom_briefing() -> None:
    """Task 1 (Non-Mocked Live): fetch_live_smh_fg_snapshot(force_refresh=True) parses live list comparisons
    without AttributeError, populates all smh_fg_score/smh_fg_dd52w/SMH/XLV keys, and feeds TOM briefing."""
    snap = runner.fetch_live_smh_fg_snapshot(force_refresh=True)
    assert isinstance(snap, dict) and snap, "Live fetch_live_smh_fg_snapshot returned None/empty!"
    assert snap["as_of_date"] == "2026-12-04", f"Unexpected live as_of_date: {snap['as_of_date']}"
    # Directive #70 canonical snapshot unity: prefers live webpage SVG gauge source `smh_fg_latest.json` (20.2)
    # while still merging `semi_overview.json` list-typed comparisons (`SMH $440.79`, `XLV $185.38`, `-34.1%`).
    assert abs(float(snap["score"]) - 20.2) < 0.05, f"Unexpected score: {snap['score']}"
    assert abs(float(snap["smh_fg_score"]) - 20.2) < 0.05, f"Unexpected smh_fg_score: {snap.get('smh_fg_score')}"
    assert abs(float(snap["prices"]["SMH"]) - 440.79) < 0.05, f"Unexpected SMH price: {snap['prices']}"
    assert abs(float(snap["prices"]["XLV"]) - 185.38) < 0.05, f"Unexpected XLV price: {snap['prices']}"
    assert abs(float(snap["smh_price"]) - 440.79) < 0.05
    assert abs(float(snap["xlv_price"]) - 185.38) < 0.05
    assert snap["drawdown_52w_pct"] == "-34.1%", f"Unexpected drawdown_52w_pct: {snap['drawdown_52w_pct']}"
    assert snap["smh_fg_dd52w"] == "-34.1%", f"Unexpected smh_fg_dd52w: {snap.get('smh_fg_dd52w')}"
    assert snap["prev_1d"] is not None and snap["prev_1w"] is not None and snap["prev_1m"] is not None

    # Verify callers reading smh_fg_meta['smh_fg_score'] & ['smh_fg_dd52w'] work cleanly
    badge_tom = runner._pick_cover_metric_badge("TOM", 1, "SLOT_B", smh_fg_meta=snap)
    assert isinstance(badge_tom, str) and len(badge_tom) > 3

    pkg = runner.build_tom_daily_smh_fg_briefing_package(snap, slot_id="SLOT_B", rot_q_seed=1)
    assert abs(float(pkg["smh_fg_score"]) - 20.2) < 0.05
    assert pkg["smh_fg_as_of"] == "2026-12-04"
    assert pkg["smh_fg_dd52w"] == "-34.1%"

    # Verify runner passes smh_fg_meta (NOT None) into build_tom_daily_smh_fg_briefing_package
    cpr_src = (CLOUD_DIR / "cloud_promo_runner.py").read_text(encoding="utf-8")
    assert "build_tom_daily_smh_fg_briefing_package(smh_fg_meta," in cpr_src
    assert "build_tom_daily_smh_fg_briefing_package(None," not in cpr_src


def test_task1_xlv_and_smh_displayed_on_tom_and_gba_synchronized_fallback(tmp_path: Path) -> None:
    """Task 1 (XLV Sync): Synchronized TOM & GBA fallback screens show BOTH SMH $440.79 and XLV $185.38."""
    snap = runner.fetch_live_smh_fg_snapshot(force_refresh=True)
    assert snap is not None

    tom_focus = rui.extract_topic_focus_metric("TOM", smh_fg_meta=snap, prefer_smh_metric=True)
    assert tom_focus["hero_metric"] == "20.2 / 100"
    assert "SMH $440.79" in tom_focus["sub_label"]
    assert "XLV $185.38" in tom_focus["sub_label"]
    assert "12/04" in tom_focus["sub_label"]
    assert "2026-12-04" in tom_focus["context_line"]
    assert not HANGUL_RE.search(tom_focus["hero_metric"] + tom_focus["sub_label"] + tom_focus["context_line"])

    gba_focus = rui.extract_topic_focus_metric("GBA", smh_fg_meta=snap, prefer_smh_metric=True)
    assert gba_focus["hero_metric"] == "20.2 / 100"
    assert "最新データ基準日: 2026-12-04" in gba_focus["sub_label"]
    assert "SMH $440.79" in gba_focus["context_line"]
    assert "XLV $185.38" in gba_focus["context_line"]
    assert not HANGUL_RE.search(gba_focus["hero_metric"] + gba_focus["sub_label"] + gba_focus["context_line"])

    # Render synced GBA MP4 end-to-end to confirm clean font auto-fitting with SMH + XLV
    gba_mp4, gba_meta = rui.render_minimal_single_metric_focus_mp4(
        "GBA", tmp_path / "gba_sync_smh_xlv.mp4", smh_fg_meta=snap, duration_sec=3.5, prefer_smh_metric=True
    )
    assert gba_mp4.exists() and gba_mp4.stat().st_size > 15_000
    assert "XLV $185.38" in gba_meta["context_line"]


def test_task2_bluesky_reply_midday_tom_kfg_and_workflow_4h_spacing(tmp_path: Path) -> None:
    """Task 2: Bluesky `reply_midday` track works for TOM & KFG with seed_offset=2 unique copy,
    0 links in main post, self-reply /go/bsky-reply card, #MedSky block, and >=4h workflow gaps."""
    ledger_p = tmp_path / "bsky_ledger.json"

    for div in ("TOM", "KFG"):
        sp_card = bsx.build_social_post_spec(
            div, "bsky", date_str="2026-12-07", week_seed=341, bsky_track="card", card_out_dir=tmp_path
        )
        sp_reply = bsx.build_social_post_spec(
            div, "bsky", date_str="2026-12-07", week_seed=341, bsky_track="reply", card_out_dir=tmp_path
        )
        sp_mid = bsx.build_social_post_spec(
            div, "bsky", date_str="2026-12-07", week_seed=341, bsky_track="reply_midday", card_out_dir=tmp_path
        )
        assert sp_mid["bsky_track"] == "reply_midday"
        assert sp_mid["go_slug"] == "bsky-reply"
        assert sp_mid["link"].endswith("/go/bsky-reply")
        assert sp_mid["text"] != sp_card["text"], f"{div} reply_midday duplicated card copy!"
        assert sp_mid["text"] != sp_reply["text"], f"{div} reply_midday duplicated reply copy!"
        assert "http" not in sp_mid["text"].lower() and "/go/" not in sp_mid["text"].lower()
        assert sp_mid["reply_text"] and len(sp_mid["reply_text"]) >= 20
        if div == "KFG":
            assert sp_mid["single_hashtag"] == "#Parenting"
            assert "#medsky" not in sp_mid["text"].lower()

        res_mid = bsx.publish_bluesky_post(sp_mid, dry_run=True, ledger_path=ledger_p)
        assert res_mid["ok"] is True
        assert res_mid["status"] == "dry_run_bsky_reply_midday_ready"
        assert res_mid["embed_preview"]["main_embed"]["$type"] == "app.bsky.embed.images"
        assert res_mid["embed_preview"]["self_reply_embed"]["$type"] == "app.bsky.embed.external"
        assert res_mid["embed_preview"]["self_reply_embed"]["external"]["uri"].endswith("/go/bsky-reply")

    # Verify live publisher triggers self-reply for BOTH `reply` and `reply_midday`
    bsx_src = (CLOUD_DIR / "bluesky_x_official_publisher.py").read_text(encoding="utf-8")
    assert 'if track_l in ("reply", "reply_midday") and uri and cid:' in bsx_src
    assert '"reply_midday"' in bsx_src

    # Verify workflow cron mapping and >= 4h spacing for TOM, KFG, GBA
    wf_path = DIV1_ROOT / ".github" / "workflows" / "social-bsky-x-golden.yml"
    wf_txt = wf_path.read_text(encoding="utf-8")
    assert "reply_midday" in wf_txt
    assert '"41 17 * * *") DIVS="TOM"; PLAT="bsky"; TRACK="reply_midday"' in wf_txt
    assert '"11 18 * * *") DIVS="KFG"; PLAT="bsky"; TRACK="reply_midday"' in wf_txt
    assert '"17 3 * * *")  DIVS="GBA"; PLAT="bsky"; TRACK="card_midday"' in wf_txt

    # Parse all 9 scheduled crons and assert every inter-post interval within each div is >= 240 min (4h)
    sched_by_div: dict[str, list[tuple[int, str]]] = {"TOM": [], "KFG": [], "GBA": []}
    for m in re.finditer(r'"(\d+)\s+(\d+)\s+\*\s+\*\s+\*"\)\s*DIVS="(TOM|KFG|GBA)";\s*PLAT="bsky";\s*TRACK="([^"]+)"', wf_txt):
        minute, hour, div_k, trk = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)
        sched_by_div[div_k].append((hour * 60 + minute, trk))

    assert sorted(t for _, t in sched_by_div["TOM"]) == ["card", "reply", "reply_midday"]
    assert sorted(t for _, t in sched_by_div["KFG"]) == ["card", "reply", "reply_midday"]
    assert sorted(t for _, t in sched_by_div["GBA"]) == ["card", "card_midday", "reply"]

    for div_k, entries in sched_by_div.items():
        mins = sorted(m for m, _ in entries)
        gaps = [mins[i + 1] - mins[i] for i in range(len(mins) - 1)] + [(1440 - mins[-1]) + mins[0]]
        assert all(g >= 240 for g in gaps), f"{div_k} Bluesky cron gap < 4h: {gaps} (mins={mins})"


def _make_solid_mp4(path: Path, hex_color: str, dur_sec: float = 5.0) -> Path:
    ffmpeg = zvc._get_ffmpeg()
    subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            "-f", "lavfi", "-i", f"color=c={hex_color}:s=1080x1920:r=30",
            "-t", f"{dur_sec:.2f}",
            "-vf", "noise=alls=4:allf=t",
            "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            str(path),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60,
    )
    assert path.exists() and path.stat().st_size >= 20_000, f"Synthetic MP4 too small: {path.stat().st_size}"
    return path


def test_task3_kfk_live_35s_tail_ui_recorder_composer_and_yt_bridge(tmp_path: Path, monkeypatch) -> None:
    """Task 3: KFK records live kidsfit.co.kr expected-height result screen (?internal_check=1),
    composer renders it ONLY in the final 3.5s `real_ui` tail while keeping `focus_body` on topic focus,
    and KFK YT description Line 1 + pinned comment carry 1분 무료 예상키 + kidsfit.co.kr."""
    # 1. Confirm KFK_UI_TAIL_MAX_SEC == 3.5 and both SLOT_A & SLOT_B plans end with 3.5s `real_ui`
    assert zvc.KFK_UI_TAIL_MAX_SEC == 3.5
    plan_a = zvc.build_kfk_winner_timeline(20.0, has_broll=False)
    plan_b = zvc.build_kfk_winner_timeline(20.0, has_broll=True)
    assert plan_a[-1] == ("real_ui", 3.5) and plan_b[-1] == ("real_ui", 3.5)

    # 2. Live non-mocked Playwright recording of kidsfit.co.kr 1-min free expected-height result screen
    live_tail_mp4 = tmp_path / "kfk_live_expected_height_tail.mp4"
    out_p, gate = rui.record_kfk_expected_height_result_ui_clip(live_tail_mp4, duration_sec=4.0)
    assert out_p.exists() and out_p.stat().st_size > 20_000
    assert gate["hasMain"] is True and gate["effectiveLen"] > 200
    assert "internal_check=1" in gate["recorded_url"]
    assert gate["zero_pollution"] is True
    assert gate["reached_result_screen"] is True, f"Did not reach live KFK result screen: {gate}"

    # 3. Pixel-prove compose_zero_ai_short swaps ONLY the final 3.5s `real_ui` tail to `kfk_tail_real_ui_mp4`
    focus_body_mp4 = _make_solid_mp4(tmp_path / "kfk_focus_cream.mp4", "0xF5EFE6", dur_sec=6.0)
    tail_ui_mp4 = _make_solid_mp4(tmp_path / "kfk_tail_emerald.mp4", "0x1B4332", dur_sec=5.0)
    out_yt = tmp_path / "kfk_composed_yt.mp4"
    out_ig = tmp_path / "kfk_composed_ig.mp4"

    spoken_kfk = (
        "초등 아이 책가방 무게가 체중의 십 퍼센트를 넘으면 어깨와 척추가 눌립니다. "
        "매일 등교 전 가방 무게를 확인하는 작은 습관이 바른 성장을 지킵니다. "
        "일분 무료 예상키 결과 화면에서 우리 아이 기준을 직접 확인해 보세요."
    )

    # Deterministic local WAV stub for pixel-proof composition (avoids remote edge-tts flake while exercising full FFmpeg timeline!)
    def _fake_tts(lines, voice_id, out_dir, lang="ko"):
        out_dir.mkdir(parents=True, exist_ok=True)
        wav_p = out_dir / "fake_voice.wav"
        dur_tot = 14.0
        n_frames = int(24000 * dur_tot)
        with wave.open(str(wav_p), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(b"\x00\x00" * n_frames)
        step = dur_tot / max(1, len(lines))
        cues = [(round(i * step, 2), round((i + 1) * step - 0.1, 2), ln) for i, ln in enumerate(lines)]
        return wav_p, cues, dur_tot

    monkeypatch.setattr(zvc, "synthesize_chunked_speech_with_pauses", _fake_tts)
    yt_mp4, dur_s, _ = zvc.compose_zero_ai_short(
        div="KFK",
        lang="ko",
        voice_id="ko-KR-SunHiNeural",
        spoken_script=spoken_kfk,
        faceless_stock_mp4=None,
        real_ui_mp4=focus_body_mp4,
        motion_chart_mp4=None,
        out_mp4=out_yt,
        out_ig_mp4=out_ig,
        kfk_tail_real_ui_mp4=tail_ui_mp4,
    )
    assert yt_mp4.exists() and out_ig.exists() and dur_s >= 12.0

    # Sample top-center pixel (x=540, y=220, away from bottom subtitles/CTA) at mid-video vs tail (-1.2s)
    ffmpeg = zvc._get_ffmpeg()
    mid_png = tmp_path / "kfk_mid.png"
    tail_png = tmp_path / "kfk_tail.png"
    for ts_s, dst in ((max(2.0, dur_s * 0.40), mid_png), (max(1.0, dur_s - 1.2), tail_png)):
        subprocess.run(
            [ffmpeg, "-y", "-threads", "2", "-ss", f"{ts_s:.2f}", "-i", str(out_ig), "-frames:v", "1", str(dst)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60,
        )
    with Image.open(mid_png) as im_mid, Image.open(tail_png) as im_tail:
        r_m, g_m, b_m = im_mid.convert("RGB").getpixel((540, 220))
        r_t, g_t, b_t = im_tail.convert("RGB").getpixel((540, 220))
    # Mid frame should be bright cream (#F5EFE6 -> R>210, G>210, B>200)
    assert r_m > 200 and g_m > 200 and b_m > 190, f"Mid focus_body frame unexpected color: {(r_m, g_m, b_m)}"
    # Final 3.5s tail frame should be dark emerald (#1B4332 -> R<60, G>45, G>R)
    assert r_t < 70 and g_t > r_t and b_t < 90, f"Final 3.5s tail did NOT render kfk_tail_real_ui_mp4: {(r_t, g_t, b_t)}"

    # 4. Verify cloud_promo_runner wires record_kfk_expected_height_result_ui_clip into compose_zero_ai_short
    cpr_src = (CLOUD_DIR / "cloud_promo_runner.py").read_text(encoding="utf-8")
    assert "record_kfk_expected_height_result_ui_clip(" in cpr_src
    assert "kfk_tail_real_ui_mp4=kfk_tail_ui_mp4" in cpr_src

    # 5. Verify KFK YT Description Line 1 (SLOT_A + BOTH SLOT_B arms) & top pinned comment bridge
    for slot_id in ("SLOT_A", "SLOT_B"):
        for seed in (0, 1):
            br = phg.select_youtube_go_bridge("KFK", episode_seed=seed, slot_id=slot_id)
            assert "1분 무료" in br["label"] and "예상키" in br["label"], f"KFK {slot_id} seed={seed} missing 1분 무료 예상키: {br}"
            assert "kidsfit.co.kr/go/" in br["go_url"]

    cmt = phg.build_clean_social_comment("KFK", index_seed=1)
    assert "1분 무료" in cmt and "예상키" in cmt and "kidsfit.co.kr/go/yt" in cmt
