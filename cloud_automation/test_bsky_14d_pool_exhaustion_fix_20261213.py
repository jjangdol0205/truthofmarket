#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for 2026-12-13 Bluesky 14-day dedupe pool exhaustion fix (GHA run 49082165331)."""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsky  # noqa: E402


PAID_PRICE_RE = re.compile(
    r"(?:\$(?:8\.99|9|19\.99|29|49(?:\.00)?|199)\b|¥(?:1,480|4,400|29,800)|(?:9,900|19,900|25,000|39,000)\s*원)",
    re.I,
)


def test_repro_run_49082165331_kfg_reply_midday_succeeds_against_prod_ledger(tmp_path: Path) -> None:
    """Exact reproduction of GHA 49082165331: KFG reply_midday on 2026-12-13 with production ledger."""
    prod_ledger_path = REPO_ROOT / "data" / "social_bsky_x_publish_ledger.json"
    assert prod_ledger_path.is_file()
    prod_ledger = json.loads(prod_ledger_path.read_text(encoding="utf-8"))
    prod_matrix = json.loads((REPO_ROOT / "data" / "message_matrix_5div.json").read_text(encoding="utf-8"))

    # Simulate exact KFG reply_midday run on 2026-12-13 (failed before fix with BSKY_14D_DUPLICATE_BLOCKED)
    spec = bsky.build_social_post_spec(
        div="KFG",
        platform="bsky",
        week_seed=13,
        date_str="2026-12-13",
        bsky_track="reply_midday",
        matrix_db=prod_matrix,
        card_out_dir=tmp_path,
        ledger=prod_ledger,
    )
    res = bsky.publish_bluesky_post(
        spec,
        dry_run=True,
        ledger_path=prod_ledger_path,
    )
    assert res["ok"] is True
    assert res["status"] == "dry_run_bsky_reply_midday_ready"
    assert not PAID_PRICE_RE.search(spec["text"])
    assert "#medsky" not in spec["text"].lower()


@pytest.mark.parametrize("start_date_str", ["2026-12-13", "2027-02-01"])
@pytest.mark.parametrize("div", ["TOM", "KFG", "GBA"])
def test_42_consecutive_posts_over_14_days_never_exhaust_pool(tmp_path: Path, start_date_str: str, div: str) -> None:
    """3 posts/day x 14 days = 42 consecutive posts must pass with ZERO BSKY_14D_DUPLICATE_BLOCKED."""
    prod_matrix = json.loads((REPO_ROOT / "data" / "message_matrix_5div.json").read_text(encoding="utf-8"))
    sim_ledger_path = tmp_path / f"sim_ledger_{div}_{start_date_str}.json"
    sim_ledger = {"schema_version": "social-bsky-x-v1", "posts": [], "cooldowns": {}, "whitelist_replies": []}
    sim_ledger_path.write_text(json.dumps(sim_ledger, ensure_ascii=False), encoding="utf-8")

    tracks = ("card", "reply", "reply_midday") if div in ("TOM", "KFG") else ("card", "card_midday", "reply")
    start_d = dt.date.fromisoformat(start_date_str)

    seen_headlines = set()
    for day_off in range(14):
        cur_date = (start_d + dt.timedelta(days=day_off)).isoformat()
        week_seed = (start_d + dt.timedelta(days=day_off)).timetuple().tm_yday
        for tr in tracks:
            spec = bsky.build_social_post_spec(
                div=div,
                platform="bsky",
                week_seed=week_seed,
                date_str=cur_date,
                bsky_track=tr,
                matrix_db=prod_matrix,
                card_out_dir=tmp_path,
                ledger=sim_ledger,
            )
            res = bsky.publish_bluesky_post(spec, dry_run=True, ledger_path=sim_ledger_path)
            assert res["ok"] is True, f"Failed on {div} {cur_date} {tr}: {res}"
            assert not PAID_PRICE_RE.search(spec["text"]), f"Paid price leaked: {spec['text']}"
            assert not PAID_PRICE_RE.search(spec.get("reply_text") or "")
            h_key = bsky._norm_dedupe_key(spec["headline"])
            assert h_key not in seen_headlines, f"Duplicate headline {spec['headline']} on {div} {cur_date} {tr}"
            seen_headlines.add(h_key)

            # Record simulated published_live entry in ledger
            sim_ledger["posts"].append({
                "date": cur_date,
                "division": div,
                "platform": "bsky",
                "bsky_track": tr,
                "status": "published_live",
                "headline": spec["headline"],
                "first_sentence": bsky._extract_first_core_sentence(spec["text"]),
            })
            sim_ledger_path.write_text(json.dumps(sim_ledger, ensure_ascii=False), encoding="utf-8")

    assert len(seen_headlines) == 42


def test_workflow_apt_install_fonts_has_retry_guard() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "social-bsky-x-golden.yml").read_text(encoding="utf-8")
    assert "for attempt in 1 2 3; do" in wf
    assert "--fix-missing fonts-noto-cjk fontconfig" in wf
