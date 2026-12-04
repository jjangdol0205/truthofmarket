#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Regression Suite for 2026-12-03 /deep-research Promo & CI Audit Fixes (P0-1 ~ P2-1):
  - P0-1: Monday 06:11 KST (`11 21 * * 0`) excluded from video_promo, yt_stage2, written_promo (0 simultaneous 5-div IG burst)
  - P0-2: Cross-platform `build_pinterest_rss_feeds.py --repo-root` in `cloud_automation/` + CI commit paths + no silent `|| true`
  - P1-1: `ig_carousel_publisher.py` Meta Rule #4 (12h OAuthException cooldown) + Rule #3 (8h self & 45m cross-account gap)
  - P1-2: `daily_promo_crawler.py` dual-GCP (`YT_CLIENT_ID_2`) fallback + `daily-promo-viral-metrics.yml` `if: always()` commit & fail gate
  - P2-1: `insight-crawler-mwf.yml` 22:35 UTC stagger + rebase before push, `daily-auto-promo.yml` no silent `|| true`,
          `daily_market_sync.yml` Telegram `continue-on-error: true`, `pinterest_official_publisher.py` docstring accuracy.
"""

from __future__ import annotations

import io
import json
import os
import sys
import time
import urllib.error
from pathlib import Path
from unittest.mock import patch

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
WF_DIR = DIV1_ROOT / ".github" / "workflows"

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import build_pinterest_rss_feeds as pin_rss  # noqa: E402
import daily_promo_crawler as crawler  # noqa: E402
import ig_carousel_publisher as ig_car  # noqa: E402
import pinterest_official_publisher as pold  # noqa: E402


def test_p0_1_monday_0611_excluded_from_video_yt_stage2_and_written_promo() -> None:
    wf = (WF_DIR / "daily-auto-promo.yml").read_text(encoding="utf-8")
    assert wf.count("github.event.schedule != '11 21 * * 0'") >= 3, (
        "Monday 06:11 KST (11 21 * * 0) MUST be excluded from video_promo, yt_stage2, and written_promo!"
    )


def test_p0_2_pinterest_rss_builder_cross_platform_repo_root_and_ci_hook(tmp_path: Path) -> None:
    # Simulate standalone 1사업부 Ubuntu checkout (no D:\드림컴퍼니 hardcoded path!)
    (tmp_path / "frontend" / "public").mkdir(parents=True, exist_ok=True)
    (tmp_path / "dist").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)

    orig_root = pin_rss.ROOT
    try:
        pin_rss.configure_repo_root(tmp_path)
        cat = pin_rss.load_or_init_catalog()
        before_n = len(cat["TOM"])
        pin_rss.append_daily_items(cat, "TOM", 1)
        assert len(cat["TOM"]) == before_n + 1
        pin_rss.build_all(cat, divs=["TOM"])

        assert (tmp_path / "data" / "pinterest_rss_catalog.json").exists()
        assert (tmp_path / "pinterest-rss.xml").exists()
        assert (tmp_path / "frontend" / "public" / "pinterest-rss.xml").exists()
        assert (tmp_path / "dist" / "pinterest-rss.xml").exists()
        xml = (tmp_path / "pinterest-rss.xml").read_text(encoding="utf-8")
        assert xml.lower().count("<item>") == before_n + 1
        assert len(list((tmp_path / "pins").glob("*.png"))) == before_n + 1
    finally:
        pin_rss.configure_repo_root(orig_root)

    wf = (WF_DIR / "daily-auto-promo.yml").read_text(encoding="utf-8")
    assert (
        "cloud_automation/build_pinterest_rss_feeds.py --append-daily --repo-root . --div ALL" in wf
        or "cloud_automation/build_pinterest_rss_feeds.py --append-daily --repo-root . --div TOM" in wf
    )
    assert "build_pinterest_rss_feeds.py --append-daily || true" not in wf
    for req_path in ("pins/", "pinterest-rss.xml", "frontend/public/pins/", "frontend/public/pinterest-rss.xml", "data/pinterest_rss_catalog.json"):
        assert req_path in wf, f"Missing commit path in daily-auto-promo.yml: {req_path}"


def test_p1_1_ig_carousel_meta_rule3_45m_and_rule4_12h_cooldown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    hist_p = tmp_path / "promo_history.json"
    now_t = 1_764_750_000.0

    # 1. 45-minute cross-account gap guard blocks KFG when TOM published 15 minutes ago
    hist_p.write_text(json.dumps({"uploads": [], "ig_cooldown_until": {}, "ig_last_publish_ts": {"TOM": now_t - 900}}), encoding="utf-8")
    valid_tok = "EAA" + "A" * 60
    monkeypatch.setenv("IG_ACCESS_TOKEN_KFG", valid_tok)
    monkeypatch.setenv("IG_USER_ID_KFG", ig_car.ALLOWED_IG_ACCOUNTS["KFG"]["ig_user_id"])
    res_cross = ig_car.publish_ig_carousel("KFG", [], "cap", "2026-12-03", dry_run=False, history_path=hist_p, now_ts=now_t)
    assert res_cross["ok"] is True
    assert "meta_45m_cross_account_gap_guard" in str(res_cross.get("skipped"))

    # 2. OAuthException sets 12-hour cooldown in promo_history.json and subsequent call is deferred!
    hist_p.write_text(json.dumps({"uploads": [], "ig_cooldown_until": {}, "ig_last_publish_ts": {}}), encoding="utf-8")
    fake_png = tmp_path / "s1.png"
    fake_png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 100)

    def _raise_oauth(req, timeout=30):
        raise urllib.error.HTTPError(
            req.full_url, 400, "Bad Request", {}, io.BytesIO(b'{"error":{"type":"OAuthException","code":190}}')
        )

    with patch.object(ig_car, "_check_meta_live_ig_cap", return_value=(True, "ok", {})), patch.object(
        ig_car, "stage_png_to_r2_24h", return_value="https://r2.example/s1.png"
    ), patch("urllib.request.urlopen", side_effect=_raise_oauth):
        res_err = ig_car.publish_ig_carousel("KFG", [str(fake_png)], "cap", "2026-12-03", dry_run=False, history_path=hist_p, now_ts=now_t)
    assert res_err["ok"] is False
    saved_hist = json.loads(hist_p.read_text(encoding="utf-8"))
    assert float(saved_hist["ig_cooldown_until"]["KFG"]) >= now_t + 12 * 3600 - 1

    # Next attempt 1 hour later is safely deferred by 12h cooldown with 0 API calls
    res_cool = ig_car.publish_ig_carousel("KFG", [str(fake_png)], "cap", "2026-12-03", dry_run=False, history_path=hist_p, now_ts=now_t + 3600)
    assert res_cool["ok"] is True
    assert "meta_12h_cooldown_active" in str(res_cool.get("skipped"))


def test_p1_2_crawler_dual_gcp_fallback_and_workflow_fault_isolation() -> None:
    calls = []

    class _FakeResp:
        def __init__(self, body: dict):
            self._b = json.dumps(body).encode("utf-8")
        def read(self):
            return self._b
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def _fake_open(req, timeout=10):
        body = req.data.decode("utf-8")
        calls.append(body)
        if "client_id=cid2" in body:
            return _FakeResp({"access_token": "tok_from_gcp2"})
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(b"invalid_grant"))

    env_map = {
        "YT_CLIENT_ID": "cid1",
        "YT_CLIENT_SECRET": "sec1",
        "YT_CLIENT_ID_2": "cid2",
        "YT_CLIENT_SECRET_2": "sec2",
        "YT_REFRESH_TOKEN_HERO": "rt_hero",
    }
    tok, _ = crawler._get_any_yt_auth(env_map, urlopen_fn=_fake_open)
    assert tok == "tok_from_gcp2"
    assert any("client_id=cid2" in c for c in calls)

    wf = (WF_DIR / "daily-promo-viral-metrics.yml").read_text(encoding="utf-8")
    # Ensure crawler step receives YT_CLIENT_ID_2 and commit runs with if: always() + final failure gate
    crawler_sec = wf.split("id: metrics", 1)[0]
    assert "YT_CLIENT_ID_2" in crawler_sec and "YT_CLIENT_SECRET_2" in crawler_sec
    assert "continue-on-error: true" in crawler_sec
    assert "if: always()" in wf
    assert "steps.crawler.outcome" in wf and "steps.metrics.outcome" in wf


def test_p2_1_cron_collision_silent_true_market_sync_and_docstring() -> None:
    ic_wf = (WF_DIR / "insight-crawler-mwf.yml").read_text(encoding="utf-8")
    assert '"35 22 * * 0,2,4"' in ic_wf
    assert '"30 22 * * 0,2,4"' not in ic_wf
    assert "git pull --rebase --autostash origin main" in ic_wf

    dap_wf = (WF_DIR / "daily-auto-promo.yml").read_text(encoding="utf-8")
    assert "cloud_automation/ab_evolution_engine.py || true" not in dap_wf
    assert "written_promo_engine.py --evolve-ab --ping-indexnow || true" not in dap_wf

    ms_wf = (WF_DIR / "daily_market_sync.yml").read_text(encoding="utf-8")
    tg_block = ms_wf.split("Broadcast English Daily Briefing", 1)[1][:220]
    assert "continue-on-error: true" in tg_block

    assert "All 5 Divisions" not in (pold.__doc__ or "")
    assert "Global 3 Divisions" in (pold.__doc__ or "")


def test_p0_3_ig_carousel_rotation_prevents_tom_starvation() -> None:
    """Verify Mon/Wed/Fri IG carousel rotates fairly across all 5 divisions instead of starving KFG/GBA/HERO/KFK."""
    hist: dict = {"ig_carousel_last_publish_ts": {}, "ig_last_publish_ts": {}}
    seen_first: list[str] = []
    base_ts = 1_800_000_000.0
    for day_idx in range(5):
        order = ig_car.select_carousel_rotation_order(hist, f"2026-12-{4 + day_idx:02d}")
        winner = order[0]
        seen_first.append(winner)
        hist["ig_carousel_last_publish_ts"][winner] = base_ts + day_idx * 172_800
        hist["ig_last_publish_ts"][winner] = base_ts + day_idx * 172_800
    assert set(seen_first) == {"TOM", "KFG", "GBA", "HERO", "KFK"}, f"Starvation detected: {seen_first}"
    # 6th cycle must wrap back to the earliest published division
    next_order = ig_car.select_carousel_rotation_order(hist, "2026-12-10")
    assert next_order[0] == seen_first[0]


def test_p0_4_yt_comment_backfill_5div_wide_and_fault_isolated() -> None:
    """Verify YT comment backfill scans >=15 recent videos across all 5 divisions and isolates HTTP 403 per video."""
    import inspect
    import cloud_promo_runner as cpr

    sig = inspect.signature(cpr.backfill_missing_yt_first_comments)
    assert int(sig.parameters["max_per_div"].default) >= 15

    src = (CLOUD_DIR / "cloud_promo_runner.py").read_text(encoding="utf-8")
    assert 'backfill_missing_yt_first_comments(["TOM", "KFG", "GBA", "HERO", "KFK"]' in src
    assert "comments_disabled_skip" in src


def test_p1_3_offpeak_prime_crons_and_branch_parity() -> None:
    """Verify social-bsky-x-golden.yml and daily-promo-viral-metrics.yml avoid :00/:30 cron storms & match handlers."""
    import re
    import yaml

    for wf_name in ("social-bsky-x-golden.yml", "daily-promo-viral-metrics.yml"):
        txt = (WF_DIR / wf_name).read_text(encoding="utf-8")
        parsed = yaml.safe_load(txt)
        assert isinstance(parsed, dict)
        crons = re.findall(r'cron:\s*"([^"]+)"', txt)
        assert len(crons) >= 3
        for c in crons:
            minute = int(c.split()[0])
            assert minute not in (0, 30), f"{wf_name} has peak-storm cron minute :{minute:02d} ({c})"
            # Verify each cron appears at least twice (schedule definition + case/if handler)
            assert txt.count(c) >= 2, f"{wf_name} cron '{c}' missing matching case/if handler"

