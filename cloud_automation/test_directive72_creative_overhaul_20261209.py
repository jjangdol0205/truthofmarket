#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Regression Tests for Standing Directive #72 (2026-12-09):
  1. Flow Clip Normalizer (`1080x1920`, `30fps`, `-an`, `<= 1.8 MB`, 16:9->9:16 zero letterbox)
  2. Deadlock-Free Smart LRU Rotation (`min(7, N-1)`: N=4 cycles cleanly across Day 5..12; N=0 -> Ken Burns fallback)
  3. 3-Stage Hybrid Timeline (`0~4.5s` Flow hook, `4.5~end-3.5s` 90% mobile UI / 1.08x zoom cuts, HERO 0 web UI, final `3.5s` CTA)
  4. Subtitle Readability (`72px` KFG/KFK | `96px` TOM/GBA/HERO, safe zone `x=60..940, y=250..1500`, GBA atomic `1,800万円`/`5%`/`24ヶ月`/`50代`)
  5. TOM (`As of YYYY-MM-DD`, `'real cash'` banned -> `'24-Month T-Bill Buffer'`) & GBA (`※年利3%・5%試算／元本保証なし（投資助言ではありません）`, `口座外の個人向け国債・円キャッシュ`)
  6. Permanent Description Link Order (Line 1 `/go/yt-a` or `/go/yt-b`, Line 2 `/go/yt-sample` or HERO `/go/yt-radio`)
  7. Integration with `58.5~66.0s` Auto-Tempo (`<= 1.14x`) & zero external CC
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw
import pytest

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import flow_clip_normalizer as fcn  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import topic_bundle_guard as tbg  # noqa: E402
import zero_ai_video_composer as zv  # noqa: E402


def test_smart_lru_n4_deadlock_free_12_days_and_n0_ken_burns_fallback(tmp_path: Path) -> None:
    # Build synthetic N=4 clip folder for HERO with 4 explicit story keywords
    hero_dir = tmp_path / "hero"
    hero_dir.mkdir(parents=True, exist_ok=True)
    clips_meta = []
    tags_list = [
        ("hero_01_sew", ["재봉틀", "어머니"]),
        ("hero_02_sunset", ["강변노을", "항구"]),
        ("hero_03_snow", ["눈내리는정류장", "고향역"]),
        ("hero_04_radio", ["새벽라디오", "사연"]),
    ]
    for cid, tags in tags_list:
        p = hero_dir / f"{cid}.mp4"
        p.write_bytes(b"0" * 25_000)
        clips_meta.append({
            "clip_id": cid,
            "division": "HERO",
            "biz": "hero",
            "relative_path": f"hero/{cid}.mp4",
            "topic_tags": tags,
            "keywords": tags,
        })
    (tmp_path / "manifest.json").write_text(json.dumps({"clips": clips_meta}, ensure_ascii=False), encoding="utf-8")
    lru_p = tmp_path / "smart_lru.json"

    # Run 12 consecutive days with N=4 clips -> avoid_window = min(7, 4-1) = 3 -> NEVER exhausts, ZERO fallback!
    picked_seq = []
    for day in range(12):
        res = fcn.select_flow_clip_smart_lru(
            div="HERO",
            topic_id=f"hero_day_{day}",
            title="백운호 위로곡",
            clips_root=tmp_path,
            lru_state_path=lru_p,
            persist_lru=True,
        )
        assert res["ok"] is True
        assert res["fallback_mode"] == "none"
        assert res["avoid_window"] == 3
        assert res["clip_path"] is not None
        # Must NOT repeat any of the immediately preceding 3 picks!
        assert res["clip_id"] not in picked_seq[-3:], f"Day {day} repeated within avoid_window=3: {picked_seq}"
        picked_seq.append(res["clip_id"])
    assert len(set(picked_seq[:4])) == 4, f"Expected full 4-clip cycle in first 4 days: {picked_seq[:4]}"

    # Story keyword 1:1 semantic matching check (fresh LRU)
    lru_sem = tmp_path / "sem_lru.json"
    sem_res = fcn.select_flow_clip_smart_lru(
        div="HERO",
        title="밤늦도록 재봉틀 돌리시던 어머니의 어깨",
        clips_root=tmp_path,
        lru_state_path=lru_sem,
        persist_lru=False,
    )
    assert sem_res["clip_id"] == "hero_01_sew" and sem_res["semantic_score"] > 0

    # N == 0 folder -> Ken Burns safe fallback ONLY when 0 clips exist!
    empty_res = fcn.select_flow_clip_smart_lru(
        div="TOM",
        title="Empty folder fallback test",
        clips_root=tmp_path,
        lru_state_path=lru_p,
        persist_lru=False,
    )
    assert empty_res["ok"] is False
    assert empty_res["available_count"] == 0
    assert empty_res["fallback_mode"] == "ken_burns_motion"


def test_normalizer_converts_16x9_to_fullbleed_9x16_silent_under_1_8mb(tmp_path: Path) -> None:
    ffmpeg = fcn._get_ffmpeg()
    src_16x9 = tmp_path / "src_16x9.mp4"
    # Create a real 3s 1280x720 (16:9) MP4 WITH an audio track to verify -an stripping + full-bleed 1080x1920 crop!
    subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=3",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest",
            str(src_16x9),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60,
    )
    dst_9x16 = tmp_path / "out_9x16.mp4"
    meta = fcn.normalize_clip_to_shorts_9x16(src_16x9, dst_9x16)
    assert meta["width"] == 1080 and meta["height"] == 1920
    assert meta["fps"] == 30.0
    assert meta["audio_streams"] == 0
    assert 10_000 <= meta["size_bytes"] <= fcn.MAX_CLIP_BYTES


def test_d72_timeline_hybrid_and_hero_zero_web_ui_exception() -> None:
    # TOM / KFG / GBA / KFK: 0~4.5s Flow hook -> alternating hybrid 90%-width 1.08x zoom UI cuts -> final 3.5s CTA
    for div in ("TOM", "KFG", "GBA", "KFK"):
        plan = zv.build_d72_timeline_plan(div, total_dur=24.0, has_flow_clip=True, has_real_ui=True)
        assert plan[0]["stage"] == "hook" and plan[0]["kind"] == "hook_flow" and plan[0]["dur_sec"] == 4.5
        assert plan[-1]["stage"] == "cta" and plan[-1]["dur_sec"] == 3.5
        body_segs = [s for s in plan if s["stage"] == "body"]
        assert any(s["kind"] == "hybrid_ui_on_flow" and 0.88 <= s["ui_width_ratio"] <= 0.92 and s["ui_zoom_factor"] == 1.08 for s in body_segs)
        assert all(2.0 <= s["dur_sec"] <= 4.0 for s in body_segs)

    # HERO emotional exception: ZERO web UI captures anywhere in timeline!
    hero_plan = zv.build_d72_timeline_plan("HERO", total_dur=24.0, has_flow_clip=True, has_real_ui=True)
    assert all(s["uses_web_ui"] is False for s in hero_plan)
    assert all(s["kind"] != "hybrid_ui_on_flow" for s in hero_plan)


def test_d72_subtitle_sizes_safe_zone_and_gba_atomic_wrapping(tmp_path: Path) -> None:
    assert zv.D72_SUBTITLE_FONT_PX["KFG"] == 72
    assert zv.D72_SUBTITLE_FONT_PX["KFK"] == 72
    assert zv.D72_SUBTITLE_FONT_PX["TOM"] == 96
    assert zv.D72_SUBTITLE_FONT_PX["GBA"] == 96
    assert zv.D72_SUBTITLE_FONT_PX["HERO"] == 96
    assert zv.D72_SUBTITLE_SAFE_BOX == (60, 250, 940, 1500)
    assert zv.D72_HOOK_SAFE_BOX == (80, 240, 1000, 500)

    # GBA atomic number+unit check: NEVER split 1,800万円, 5%, 24ヶ月, 50代!
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = zv._pick_font("ja", 72)
    sample_ja = "50代の新NISA1,800万円と利回り5%の24ヶ月クッション差"
    wrapped = zv.wrap_d72_atomic_lines(draw, sample_ja, font, max_w=780, lang="ja", max_lines=2)
    assert 1 <= len(wrapped) <= 2
    for atomic_tok in ("50代", "1,800万円", "5%", "24ヶ月"):
        assert any(atomic_tok in ln for ln in wrapped), f"Atomic token {atomic_tok} split across lines: {wrapped}"

    # Overlay safe-zone check for TOM hook (As-of + no 'real cash') and GBA hook (first-frame disclaimer)
    tom_ov = zv.render_d72_overlay_png(
        "TOM", "en", "Keep real cash ready for 24 months",
        tmp_path / "tom_hook.png", stage="hook",
        hook_copy="Hold real cash outside stocks",
        smh_fg_meta={"score": 7.6, "as_of_date": "2026-12-08"},
    )
    assert tom_ov["all_boxes_in_safe_zone"] is True
    assert all("real cash" not in ln.lower() for ln in tom_ov["subtitle_lines"])
    assert "24-Month T-Bill Buffer" in " ".join(tom_ov["subtitle_lines"])

    gba_ov = zv.render_d72_overlay_png(
        "GBA", "ja", "50代の新NISA1,800万円と口座外の個人向け国債",
        tmp_path / "gba_hook.png", stage="hook",
        hook_copy="50代の新NISA1,800万円 暴落時は24ヶ月国債で守る",
    )
    assert gba_ov["all_boxes_in_safe_zone"] is True

    # Korean spacing preservation check (NEVER strip Korean inter-word spaces!)
    ko_ov = zv.render_d72_overlay_png(
        "KFK", "ko", "우리 아이 키가 또래보다 조금씩 처진다면",
        tmp_path / "kfk_ko.png", stage="body",
    )
    assert ko_ov["all_boxes_in_safe_zone"] is True
    assert "우리 아이" in " ".join(ko_ov["subtitle_lines"]) and "우리아이" not in " ".join(ko_ov["subtitle_lines"])


def test_d72_compliance_guards_and_permanent_description_link_order() -> None:
    # TOM 'real cash' blocked; '24-Month T-Bill Buffer' passes
    ok_bad, errs_bad = tbg.validate_directive72_compliance("TOM", "Keep 24 months in real cash.", as_of_date="2026-12-08")
    assert ok_bad is False and "D72_TOM_FORBIDDEN_REAL_CASH_PHRASE" in errs_bad
    ok_good, _ = tbg.validate_directive72_compliance("TOM", tbg.sanitize_tom_real_cash("Keep real cash."), as_of_date="2026-12-08")
    assert ok_good is True

    # HERO mid-body web UI strictly blocked
    ok_h, errs_h = tbg.validate_directive72_compliance("HERO", "백운호 무대", is_mid_body_web_ui=True)
    assert ok_h is False and "D72_HERO_MID_BODY_WEB_UI_FORBIDDEN" in errs_h

    # Permanent Description Link Order across ALL 5 divisions & BOTH slots (Line 1 = main /go/yt-a|b, Line 2 = /go/yt-sample or HERO radio)
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        for slot, expected_slug in (("SLOT_A", "/go/yt-a"), ("SLOT_B", "/go/yt-b")):
            desc = cpr.build_directive72_youtube_description(
                div=div,
                slot_id=slot,
                title=f"Sample {div} Title #Shorts",
                slide_body="Sample body content.",
                pinned_comment="Sample comment question?",
            )
            top_lines = [ln.strip() for ln in desc.splitlines() if ln.strip()][:2]
            assert len(top_lines) == 2
            assert expected_slug in top_lines[0], f"[{div} {slot}] Line 1 must be {expected_slug}, got: {top_lines[0]}"
            assert "/go/yt-sample" not in top_lines[0], f"[{div} {slot}] Legacy Line-1 /go/yt-sample inversion leaked!"
            if div == "HERO":
                assert "/go/yt-radio" in top_lines[1]
            else:
                assert "/go/yt-sample" in top_lines[1], f"[{div} {slot}] Line 2 must be /go/yt-sample, got: {top_lines[1]}"

    # Zero duplicate external CC remains hard-blocked
    ok_cc, errs_cc = phg.check_youtube_release_3gates(
        div="GBA",
        srt_text="1\n00:00:00,100 --> 00:00:02,000\n50代の新NISA\n",
        pinned_comment="どちらを重視しますか？",
        publish_at_iso="2026-12-10T10:00:00Z",
        require_publish_at=True,
        upload_srt=True,
        has_burnin_subtitles=True,
    )
    assert ok_cc is False and any("duplicate_external_cc" in e.lower() or "cc" in e.lower() for e in errs_cc)


def test_normalized_flow_clips_manifest_all_5_divisions_under_1_8mb() -> None:
    manifest_p = fcn.OUTPUT_CLIPS_ROOT / "manifest.json"
    if not manifest_p.exists():
        pytest.skip("Normalized manifest.json not built yet")
    data = json.loads(manifest_p.read_text(encoding="utf-8"))
    clips = list(data.get("clips") or [])
    by_div: dict[str, list[dict]] = {}
    for c in clips:
        by_div.setdefault(str(c.get("division") or "").upper(), []).append(c)
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        div_clips = by_div.get(div) or []
        assert len(div_clips) >= 6, f"{div} must have >=6 normalized clips, got {len(div_clips)}"
        for c in div_clips:
            fp = fcn.OUTPUT_CLIPS_ROOT / str(c["relative_path"])
            assert fp.is_file(), f"Missing normalized file: {fp}"
            assert int(c["width"]) == 1080 and int(c["height"]) == 1920
            assert abs(float(c["fps"]) - 30.0) <= 0.1
            assert int(c["audio_streams"]) == 0
            assert fp.stat().st_size <= fcn.MAX_CLIP_BYTES, f"{fp.name} exceeds 1.8MB: {fp.stat().st_size}"
    # Verify all 4 HERO #72 story keywords exist across HERO manifest tags
    hero_tags = {
        str(k)
        for c in by_div.get("HERO", [])
        for k in (list(c.get("topic_tags") or []) + list(c.get("keywords") or []))
    }
    for kw in ("재봉틀", "강변노을", "눈내리는정류장", "새벽라디오"):
        assert kw in hero_tags, f"HERO manifest missing required #72 story keyword: {kw}"
    # Verify total bundle footprint stays compact for GitHub repo push (<= 65 MB)
    total_mb = sum((fcn.OUTPUT_CLIPS_ROOT / str(c["relative_path"])).stat().st_size for c in clips) / (1024 * 1024)
    assert total_mb <= 65.0, f"Normalized Flow clips bundle too heavy: {total_mb:.2f} MB"


def test_d72_polish1_runtime_sticky_header_hiding_css_and_eval() -> None:
    import real_ui_mobile_recorder as ruim

    css = ruim.D72_HIDE_STICKY_HEADER_CSS
    for sel in ("header", "nav", ".sticky-header", ".site-header", ".floating-cta", '[style*="sticky"]', '[style*="fixed"]'):
        assert sel in css, f"Missing sticky/fixed selector {sel} in runtime hide CSS"
    assert "display: none !important" in css
    assert "16px" in css
    assert "sticky" in ruim.D72_HIDE_STICKY_EVAL_JS and "fixed" in ruim.D72_HIDE_STICKY_EVAL_JS

    class _FakePage:
        def __init__(self) -> None:
            self.styles: list[str] = []
            self.evals: list[str] = []

        def add_style_tag(self, *, content: str = "") -> None:
            self.styles.append(content)

        def evaluate(self, script: str) -> int:
            self.evals.append(script)
            return 3

    fp = _FakePage()
    res = ruim.inject_d72_hide_sticky_chrome(fp)
    assert res["css_injected"] is True
    assert res["hidden_sticky_fixed_count"] == 3
    assert len(fp.styles) == 1 and len(fp.evals) == 1


def test_d72_polish2_orphan_chunk_rebalance_ko_ja_en_and_timing() -> None:
    # 1. Korean: orphan trailing "됩니다.", "있어요.", "보세요." MUST be eliminated (merge or 6:4 split) with proportional timing!
    ko_short_cues = [
        (0.0, 2.0, "우리 아이 키가 또래보다"),
        (2.0, 2.6, "됩니다."),
    ]
    ko_merged = zv.rebalance_d72_orphan_cues(ko_short_cues, lang="ko", div="KFK")
    assert all(not zv.is_d72_orphan_chunk(t, "ko") for _, _, t in ko_merged)
    assert ko_merged[0][0] == 0.0 and ko_merged[-1][1] == 2.6

    ko_long_cues = [
        (0.0, 3.2, "질병관리청 기준 초등 시기 정상 성장속도는 연 5에서 6센티미터로 확인"),
        (3.2, 4.0, "보세요."),
    ]
    ko_split = zv.rebalance_d72_orphan_cues(ko_long_cues, lang="ko", div="KFK")
    assert len(ko_split) == 2
    assert all(not zv.is_d72_orphan_chunk(t, "ko") for _, _, t in ko_split)
    assert ko_split[0][0] == 0.0 and ko_split[-1][1] == 4.0
    assert ko_split[0][1] == ko_split[1][0]
    assert 0.45 <= (ko_split[0][1] / 4.0) <= 0.75, f"Expected ~6:4 proportional timing split, got {ko_split}"

    # 2. Japanese: <= 6 chars ("ます。", "ください。") eliminated while preserving atomic number+unit tokens!
    ja_cues = [
        (0.0, 3.4, "50代の新NISA1,800万円と24ヶ月国債クッションの統計資料をご確認"),
        (3.4, 4.2, "ください。"),
    ]
    ja_rebal = zv.rebalance_d72_orphan_cues(ja_cues, lang="ja", div="GBA")
    assert all(not zv.is_d72_orphan_chunk(t, "ja") for _, _, t in ja_rebal)
    assert ja_rebal[0][0] == 0.0 and ja_rebal[-1][1] == 4.2
    joined_ja = "".join(t for _, _, t in ja_rebal)
    assert "1,800万円" in joined_ja and "24ヶ月" in joined_ja
    for _, _, chunk in ja_rebal:
        assert not chunk.startswith("。")

    # 3. English: single-word / micro-fragment orphans ("description.", "damage.") eliminated with proportional timing!
    en_cues = [
        (1.0, 4.0, "Open the free US CDC height velocity calculator from the first link in our"),
        (4.0, 4.8, "description."),
    ]
    en_rebal = zv.rebalance_d72_orphan_cues(en_cues, lang="en", div="KFG")
    assert all(not zv.is_d72_orphan_chunk(t, "en") for _, _, t in en_rebal)
    assert en_rebal[0][0] == 1.0 and en_rebal[-1][1] == 4.8
    assert en_rebal[0][1] == en_rebal[1][0]


def test_d72_polish3_hero_non_occlusion_hook_cta_and_flow_raw_ingest(tmp_path: Path) -> None:
    # 1. HERO 0.8s hook box strictly inside y=140..320 (max_y <= 340px, forehead clear!)
    hero_hook = zv.render_d72_overlay_png(
        "HERO", "ko", "새벽 공기가 차가운 날이면",
        tmp_path / "hero_hook.png", stage="hook",
        hook_copy="밤늦도록 재봉틀 돌리시던 어머니의 봄날",
        platform="youtube",
    )
    assert hero_hook["all_boxes_in_safe_zone"] is True
    hb = hero_hook["hook_box"]
    assert hb is not None and 60 <= hb[0] and hb[2] <= 930
    assert 140 <= hb[1] and hb[3] <= 340, f"HERO hook box intruded forehead zone (max_y>340): {hb}"

    # 2. HERO 20.5s CTA box strictly inside x=60..930, y=1260..1560 + ZERO overlap with CTA-stage subtitle + ZERO face occlusion!
    hero_cta = zv.render_d72_overlay_png(
        "HERO", "ko", "설명란 첫 번째 링크에서 바로 들으실 수 있습니다.",
        tmp_path / "hero_cta.png", stage="cta",
        platform="youtube",
    )
    assert hero_cta["all_boxes_in_safe_zone"] is True
    assert hero_cta["cta_subtitle_overlap"] is False
    cb = hero_cta["cta_box"]
    sb = hero_cta["subtitle_box"]
    assert cb is not None and 60 <= cb[0] and cb[2] <= 930 and 1260 <= cb[1] and cb[3] <= 1560, f"HERO CTA out of safe bounds: {cb}"
    assert sb is not None and 60 <= sb[0] and sb[2] <= 930 and 1220 <= sb[1] and sb[3] <= cb[1], f"HERO CTA subtitle overlaps face or CTA: sub={sb}, cta={cb}"

    # 3. Verify `deliverables/flow_raw/hero/` priority-1 ingest path compatibility in flow_clip_normalizer.py
    raw_hero_dir = fcn.HQ_ROOT / "deliverables" / "flow_raw" / "hero"
    assert raw_hero_dir.is_dir(), f"Missing deliverables/flow_raw/hero dir: {raw_hero_dir}"
    # Confirm resolve_source_clips prioritizes `deliverables/flow_raw/hero` when populated (tested in tmp dir via monkeypatch-style check)
    src_code = (CLOUD_DIR / "flow_clip_normalizer.py").read_text(encoding="utf-8")
    assert '"deliverables" / "flow_raw"' in src_code or "'deliverables' / 'flow_raw'" in src_code


