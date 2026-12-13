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
    import yaml

    wf_text = (REPO_ROOT / ".github" / "workflows" / "social-bsky-x-golden.yml").read_text(encoding="utf-8")
    parsed = yaml.safe_load(wf_text)
    assert isinstance(parsed, dict) and "jobs" in parsed
    assert "BACKOFFS=(0 5 15)" in wf_text
    assert "for attempt in 1 2 3; do" in wf_text
    assert "--no-install-recommends" in wf_text
    assert "sudo apt-get clean" in wf_text
    assert "sudo rm -rf /var/lib/apt/lists/*" in wf_text


def test_case_a_first_candidate_14d_dup_bypasses_to_next_non_duplicate_and_succeeds(tmp_path: Path) -> None:
    """Case (a): 1st candidate hits BSKY_14D_DUPLICATE_BLOCKED -> bypasses up to 3x -> succeeds on non-overlapping 2nd candidate."""
    from unittest import mock

    ledger_path = tmp_path / "case_a_ledger.json"
    ledger_path.write_text(
        json.dumps({"schema_version": "social-bsky-x-v1", "posts": [], "cooldowns": {}, "whitelist_replies": []}),
        encoding="utf-8",
    )

    orig_publish = bsky.publish_bluesky_post
    seen_specs = []

    def _dup_first_then_real_guard(spec, **kwargs):
        seen_specs.append((spec["topic_id"], spec["headline"]))
        if len(seen_specs) == 1:
            raise bsky.BlueskyDuplicateBlockedError(
                f"[BSKY_14D_DUPLICATE_BLOCKED] {spec['division']}: duplicate_headline_within_14d(2026-12-10)"
            )
        return orig_publish(spec, **kwargs)

    with mock.patch.object(bsky, "publish_bluesky_post", side_effect=_dup_first_then_real_guard):
        out = bsky.run_global_3div_social_batch(
            date_str="2026-12-13",
            divs=("KFG",),
            platforms=("bsky",),
            bsky_tracks=("reply_midday",),
            dry_run=True,
            ledger_path=ledger_path,
        )

    assert out["ok"] is True
    assert len(seen_specs) == 2
    # Must have switched to a genuinely distinct non-overlapping headline!
    assert bsky._norm_dedupe_key(seen_specs[0][1]) != bsky._norm_dedupe_key(seen_specs[1][1])
    pub = out["results"][0]["publish"]
    assert pub["ok"] is True
    assert pub["dup_fallback_attempts"] == 1
    assert pub["bypassed_duplicate_count"] == 1


def test_case_b_all_candidates_collide_14d_skips_with_zero_publish_and_exit_0(tmp_path: Path, monkeypatch, capsys) -> None:
    """Case (b): Every candidate collides within 14d -> 0 published, SKIP_DUPLICATE logged, CLI exits 0."""
    from unittest import mock

    ledger_path = tmp_path / "case_b_ledger.json"
    ledger_path.write_text(
        json.dumps({"schema_version": "social-bsky-x-v1", "posts": [], "cooldowns": {}, "whitelist_replies": []}),
        encoding="utf-8",
    )

    publish_attempts = []
    network_calls = []

    def _always_dup(spec, **kwargs):
        publish_attempts.append(spec["headline"])
        raise bsky.BlueskyDuplicateBlockedError(
            f"[BSKY_14D_DUPLICATE_BLOCKED] {spec['division']}: duplicate_headline_within_14d(2026-12-10)"
        )

    monkeypatch.setattr(bsky, "LEDGER_PATH", ledger_path)
    monkeypatch.setattr(
        sys,
        "argv",
        ["bluesky_x_official_publisher.py", "--divs", "KFG", "--platform", "bsky", "--bsky-track", "reply_midday", "--date", "2026-12-13", "--dry-run"],
    )
    with (
        mock.patch.object(bsky, "publish_bluesky_post", side_effect=_always_dup),
        mock.patch("urllib.request.urlopen", side_effect=lambda *a, **kw: network_calls.append(a)),
    ):
        rc = bsky.main()

    captured = capsys.readouterr()
    assert rc == 0, f"Expected exit 0 on SKIP_DUPLICATE, got {rc}"
    assert len(network_calls) == 0, "Must publish 0 posts when all candidates collide!"
    assert len(publish_attempts) == bsky.MAX_BSKY_DUP_FALLBACK_ATTEMPTS + 1  # initial + 3 fallbacks = 4
    assert "[SKIP_DUPLICATE]" in captured.out
    # Parse trailing JSON summary from stdout
    json_start = captured.out.index("{")
    summary = json.loads(captured.out[json_start:])
    assert summary["ok"] is True
    pub = summary["results"][0]["publish"]
    assert pub["ok"] is True
    assert pub["skipped"] is True
    assert pub["reason"] == "SKIP_DUPLICATE"


def test_case_c_real_api_auth_error_stays_fail_closed_exit_1(tmp_path: Path, monkeypatch, capsys) -> None:
    """Case (c): Genuine API/auth failure MUST remain Fail-Closed (ok=False, exit 1), never swallowed as SKIP_DUPLICATE."""
    from unittest import mock

    ledger_path = tmp_path / "case_c_ledger.json"
    ledger_path.write_text(
        json.dumps({"schema_version": "social-bsky-x-v1", "posts": [], "cooldowns": {}, "whitelist_replies": []}),
        encoding="utf-8",
    )

    monkeypatch.setattr(bsky, "LEDGER_PATH", ledger_path)
    monkeypatch.setattr(
        sys,
        "argv",
        ["bluesky_x_official_publisher.py", "--divs", "TOM", "--platform", "bsky", "--bsky-track", "card", "--date", "2026-12-13", "--dry-run"],
    )
    with mock.patch.object(bsky, "publish_bluesky_post", side_effect=RuntimeError("Bluesky createSession HTTP 401 Invalid identifier or password")):
        rc = bsky.main()

    captured = capsys.readouterr()
    assert rc == 1, f"Expected Fail-Closed exit 1 on real API error, got {rc}"
    assert "[SOCIAL_ACCOUNT_ISOLATED_ERROR]" in captured.err
    json_start = captured.out.index("{")
    summary = json.loads(captured.out[json_start:])
    assert summary["ok"] is False
    pub = summary["results"][0]["publish"]
    assert pub["ok"] is False
    assert pub.get("reason") != "SKIP_DUPLICATE"
    assert "HTTP 401" in pub["error"]
