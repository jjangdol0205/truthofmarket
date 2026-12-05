#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit Tests for Standing Directive #52 (2026-12-05):
  - P0-1: 3div `getbreakai_jp_autopilot.yml` CI hardening + `autopost_jp_marketing.py` Py3.11/Linux safety
  - P0-2: Community publisher Shadow-DOM / `role=textbox` / `plaintext-only` / multilingual `aria-label` focus fallback
  - P0-3: HERO Friday longform scheduler (`<=1x/week` FRI lock, safe missed-Friday supplement, on-disk EP03 reuse)
  - P1-4: Bluesky Card winner amplification 2x -> 3x/day (Morning Card + Midday Card + Evening Reply, 9 off-peak crons)
  - P1-5: Pinterest 1000x1500 3-sec numeric hook pill, high-contrast gold CTA band, and long-tail search SEO
"""

from __future__ import annotations

import ast
import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml
from PIL import Image

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "3사업부").exists()) else DIV1_ROOT
WF_DIR = DIV1_ROOT / ".github" / "workflows"

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))
if (HQ_ROOT / "shorts_automation_hq").exists() and str(HQ_ROOT / "shorts_automation_hq") not in sys.path:
    sys.path.insert(0, str(HQ_ROOT / "shorts_automation_hq"))

import bluesky_x_official_publisher as bsx  # noqa: E402
import build_pinterest_rss_feeds as bpin  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def test_p0_1_div3_autopilot_workflow_and_python311_linux_hardening() -> None:
    div3_dir = HQ_ROOT / "3사업부"
    if not div3_dir.exists():
        return
    wf_p = div3_dir / ".github" / "workflows" / "getbreakai_jp_autopilot.yml"
    wf_txt = wf_p.read_text(encoding="utf-8")
    parsed = yaml.safe_load(wf_txt)
    assert isinstance(parsed, dict)
    assert "concurrency" in parsed
    assert "13 21 * * 1-5" in wf_txt
    assert "for attempt in 1 2 3" in wf_txt
    assert "timeout-minutes:" in wf_txt

    ap_src = (div3_dir / "scripts" / "autopost_jp_marketing.py").read_text(encoding="utf-8")
    assert ast.parse(ap_src, feature_version=(3, 11)) is not None
    assert "timeout=45" in ap_src
    assert 'shutil.which("curl")' in ap_src


def test_p0_2_community_editor_shadow_dom_multilingual_focus_and_url_fallback() -> None:
    shorts_dir = HQ_ROOT / "shorts_automation_hq"
    if not shorts_dir.exists():
        return
    import youtube_5channel_community_automator as yca  # noqa: E402

    assert any('plaintext-only' in s for s in yca.COMMUNITY_EDITOR_SELECTORS)
    assert any('role="textbox"' in s for s in yca.COMMUNITY_EDITOR_SELECTORS)
    assert any('ytcp-post-creation-dialog' in s for s in yca.COMMUNITY_EDITOR_SELECTORS)
    for kw in ("게시물", "投稿", "post"):
        assert kw in yca.COMMUNITY_EDITOR_ARIA_KEYWORDS

    focus_js = yca.build_community_editor_focus_js()
    open_js = yca.build_community_open_box_js()
    sub_js = yca.build_community_submit_js()
    for js_blob in (focus_js, open_js, sub_js):
        assert "shadowRoot" in js_blob
    assert "isSearchLike" in focus_js
    assert "plaintext-only" in focus_js

    # Simulate HERO (@김쌤의영웅라디오) & GBA (@GetBreakAI) failing focus on URL 1 and succeeding on URL 2 via Shadow DOM retry
    class _FakeBridge(yca.BridgeCommunityClient):
        def __init__(self) -> None:
            self.target_id = "fake"
            self.navs: List[str] = []
            self.focus_calls = 0
            self.inserted: List[str] = []
            self.clicked_pts: List[tuple] = []

        def call(self, method: str, params: Any = None) -> Dict[str, Any]:
            return {}

        def switch_to_channel(self, *args: Any, **kwargs: Any) -> bool:
            return True

        def click_xy(self, x: float, y: float) -> None:
            self.clicked_pts.append((x, y))

        def insert_text_clean(self, text: str) -> None:
            self.inserted.append(text)

        def eval(self, expr: str) -> Any:
            if expr.startswith("location.href = "):
                self.navs.append(expr)
                return None
            if "trigKws" in expr:  # open_box_js
                return True
            if "text_post_fallback" in expr:  # poll_mode probe
                return "text_post_fallback"
            if "scored.sort" in expr:  # focus_editor_js
                self.focus_calls += 1
                # Fail first 4 retries on URL 1 (/my_community), succeed on URL 2 (/posts)
                if len(self.navs) >= 2:
                    return {"x": 420, "y": 310, "matched_by": "shadow_walk:div", "score": 95, "aria": "게시물 작성"}
                return None
            if "post-button" in expr:  # submit_js
                return True
            return None

    import time as _t
    orig_sleep = _t.sleep
    _t.sleep = lambda *_a, **_k: None
    try:
        for div, handle, cid in (("HERO", "@김쌤의영웅라디오", "UCVsUonyLFpyWHfLi0tqJzPg"), ("GBA", "@GetBreakAI", "UCz_lV9K4EUZylnnS8zXGrng")):
            fb = _FakeBridge()
            res = fb.publish_community_poll({
                "post_id": f"2026-12-05_{div}_COMM_POLL",
                "div_code": div,
                "channel_id": cid,
                "channel_handle": handle,
                "poll_key": "test_poll",
                "full_post_text": f"https://example.com/go/yt | {div} test",
                "options": ["A", "B", "C", "D"],
            })
            assert res["div_code"] == div
            assert len(fb.navs) >= 2  # Fell back cleanly to URL 2 instead of crashing on URL 1
            assert fb.inserted and fb.clicked_pts
    finally:
        _t.sleep = orig_sleep


def test_p0_3_hero_friday_scheduler_integrity_and_missed_friday_supplement() -> None:
    shorts_dir = HQ_ROOT / "shorts_automation_hq"
    if not shorts_dir.exists():
        return
    import hero_longform_biweekly_scheduler as hls  # noqa: E402

    assert hls.HERO_MAX_LONGFORM_PER_WEEK == 1
    assert hls.resolve_slot_for_date("2026-12-04") == "FRI"
    assert hls.resolve_slot_for_date("2026-12-08") is None  # Tuesday strictly blocked!
    src = Path(hls.__file__).read_text(encoding="utf-8")
    assert "Tue/Fri" not in src

    # Saturday 2026-12-05 with 0 episodes in ISO week 49 -> eligible for 1x weekend catch-up
    sat_kst = dt.datetime(2026, 12, 5, 10, 30, 0, tzinfo=hls.KST)
    empty_ledger = {"by_date": {"2026-11-28": {"status": "PUBLISHED"}}, "episodes": {}}
    sup = hls.find_missed_friday_supplement_slot(empty_ledger, now_kst=sat_kst)
    assert sup == ("2026-12-05", "FRI_SUPPLEMENT")

    # Once 1 episode is already scheduled in ISO week 49 -> strictly skipped (<=1/week!)
    done_ledger = {"by_date": {"2026-12-04": {"status": "SCHEDULED"}}, "episodes": {}}
    assert hls.find_missed_friday_supplement_slot(done_ledger, now_kst=sat_kst) is None

    # Verify real on-disk episode_03 passes MP4 probe cleanly
    ep3_mp4 = HQ_ROOT / "4사업부" / "content" / "episode_03" / "episode_03_master.mp4"
    if ep3_mp4.exists():
        probe = hls.probe_longform_mp4(ep3_mp4)
        assert probe["resolution"] == "1920x1080"
        assert probe["has_audio"] is True
        assert 540.0 <= probe["duration_sec"] <= 1500.0


def test_p1_4_bluesky_3x_daily_card_winner_amplification(tmp_path: Path) -> None:
    assert bsx.MAX_BSKY_POSTS_PER_DIV_PER_DAY == 3
    wf_txt = (WF_DIR / "social-bsky-x-golden.yml").read_text(encoding="utf-8")
    parsed = yaml.safe_load(wf_txt)
    assert isinstance(parsed, dict)
    for cron_str in (
        "37 13 * * *", "41 17 * * *", "37 0 * * *",
        "7 14 * * *", "11 18 * * *", "37 1 * * *",
        "37 22 * * *", "17 3 * * *", "37 11 * * *",
    ):
        assert cron_str in wf_txt, f"Missing 3x/day golden cron {cron_str}"
    assert 'TRACK="card_midday"' in wf_txt

    # Verify morning `card`, midday `card_midday`, and evening `reply` all build valid distinct specs
    for div in ("TOM", "KFG", "GBA"):
        sp_am = bsx.build_social_post_spec(div, "bsky", date_str="2026-12-05", week_seed=10, bsky_track="card", card_out_dir=tmp_path)
        sp_md = bsx.build_social_post_spec(div, "bsky", date_str="2026-12-05", week_seed=10, bsky_track="card_midday", card_out_dir=tmp_path)
        sp_pm = bsx.build_social_post_spec(div, "bsky", date_str="2026-12-05", week_seed=10, bsky_track="reply", card_out_dir=tmp_path)
        assert sp_am["go_slug"] == "bsky-card"
        assert sp_md["go_slug"] == "bsky-card"
        assert sp_pm["go_slug"] == "bsky-reply"
        assert sp_am["card_png_path"] != sp_md["card_png_path"]
        assert not HANGUL_RE.search(sp_am["text"] + sp_md["text"] + sp_pm["text"])

        lp = tmp_path / f"ledger_{div}.json"
        r_md = bsx.publish_bluesky_post(sp_md, dry_run=True, ledger_path=lp)
        assert r_md["ok"] is True
        assert r_md["embed_preview"]["$type"] == "app.bsky.embed.external"


def test_p1_5_pinterest_3sec_numeric_hook_high_contrast_cta_and_longtail_seo(tmp_path: Path) -> None:
    for div in ("KFG", "TOM", "GBA"):
        spec = dict(bpin.DAILY_POOL[div][0], div=div)
        hook = bpin.extract_3sec_numeric_stat_hook(spec)
        assert any(ch.isdigit() for ch in hook), f"{div} stat hook lacks concrete number: {hook}"
        assert not HANGUL_RE.search(hook)
        assert "最適" not in hook

        enriched = bpin.enrich_rss_description_longtail(div, spec["rss_description"], idx=0)
        assert len(enriched) <= 495
        assert not HANGUL_RE.search(enriched)
        assert "最適" not in enriched

        out_p = tmp_path / f"{div.lower()}_d52_pin.png"
        sz = bpin.render_editorial_pin(spec, out_p)
        assert sz > 20_000 and out_p.exists()
        with Image.open(out_p) as im:
            assert im.size == (1000, 1500)
            # Verify high-contrast champagne gold CTA band rendered cleanly inside Y=1285..1360
            cta_px = im.getpixel((120, 1300))
            assert cta_px == bpin.GOLD_CTA_FILL, f"{div} missing high-contrast gold CTA pixel: {cta_px}"
