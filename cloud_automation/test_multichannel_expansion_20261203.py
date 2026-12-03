#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Verification Suite for 2026-12-03 Chairman Multichannel Expansion Order:
  STEP 1: Bluesky 2x/day (Card vs Reply A/B), 0 inline URLs, exact 1 trailing tag UTF-8 byte facets,
          #MedSky hard-block on KFG, 1200x675 < 900KB PNG cards, golden-hour workflow.
  STEP 2: X No-Link $0.015 Shield (`XLinkCostBombBlockedError` blocks any URL) &
          07:00 KST 1x/day X Read Credit Guard (19:00 KST = 0 X API calls).
  STEP 3: Pinterest Trial API v5 Hard Lock (`PINTEREST_API_STANDARD_APPROVED=false` default)
          in BOTH `pinterest_global_v5_publisher` & `pinterest_official_publisher` + daily RSS fail-open hook.
  STEP 4: 5-Channel `multichannel_metrics_tracker` (YT/IG/Bsky Card-vs-Reply/X/Pin) &
          08:00 KPI Telegram HTML 5-channel rendering safety.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_DIR = CLOUD_DIR.parent
HQ_ROOT = DIV1_DIR.parent if (DIV1_DIR.name == "1사업부" and (DIV1_DIR.parent / "scripts").exists()) else DIV1_DIR

for _p in (str(CLOUD_DIR), str(HQ_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import bluesky_x_official_publisher as bsx  # noqa: E402
import multichannel_metrics_tracker as mc  # noqa: E402
import pinterest_global_v5_publisher as pgv5  # noqa: E402
import pinterest_official_publisher as pold  # noqa: E402
import written_promo_engine as wpe  # noqa: E402

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


class _FakeHTTPResp:
    def __init__(self, payload, status: int = 200):
        self._raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


# ==============================================================================
# STEP 1: Bluesky 2x/Day Card vs Reply A/B, 0 Inline URLs, Single Tag, #MedSky Block
# ==============================================================================
def test_step1_bsky_zero_inline_urls_single_utf8_tag_and_1200x675_png():
    for div in ("TOM", "KFG", "GBA"):
        for track in ("card", "reply"):
            spec = bsx.build_social_post_spec(div, "bsky", date_str="2026-12-03", bsky_track=track)
            txt = spec["text"]
            assert not HANGUL_RE.search(txt), f"Hangul leaked in {div}"
            # Zero inline URLs allowed in Bluesky text
            assert "http://" not in txt.lower()
            assert "https://" not in txt.lower()
            assert "www." not in txt.lower()
            assert "/go/" not in txt.lower()
            # Exactly 1 trailing hashtag + exact UTF-8 byte offsets
            tags = re.findall(r"(?:^|\s)(#[^\s#]+)", txt)
            assert len(tags) == 1, f"Expected exactly 1 tag for {div}, got {tags}"
            assert len(spec["facets"]) == 1
            f0 = spec["facets"][0]
            b0, b1 = f0["index"]["byteStart"], f0["index"]["byteEnd"]
            raw_b = txt.encode("utf-8")
            assert raw_b[b0:b1].decode("utf-8") == tags[0]
            assert f0["features"][0]["$type"] == "app.bsky.richtext.facet#tag"
            assert f0["features"][0]["tag"] == tags[0].lstrip("#")
            if div == "GBA":
                assert tags[0] == "#新NISA"
                assert b0 > txt.find("#新NISA")  # Japanese multibyte UTF-8 offset > char index
            if div == "KFG":
                assert tags[0] == "#Parenting"
                assert "#medsky" not in txt.lower()
            # Correct `/go/bsky-card` vs `/go/bsky-reply` destination link
            assert spec["link"].endswith(f"/go/bsky-{track}")
            # 1200x675 PNG < 900KB verified
            png_p = Path(spec["card_png_path"])
            assert png_p.exists()
            assert 1000 < png_p.stat().st_size < 900_000
            with Image.open(png_p) as im:
                assert im.size == (1200, 675)


def test_step1_bsky_hard_blocks_medsky_and_inline_urls():
    with pytest.raises(bsx.BlueskyPolicyBlockedError):
        bsx.assert_bsky_clean_text_and_single_tag("KFG", "US CDC height velocity insight for parents #MedSky")
    with pytest.raises(bsx.BlueskyPolicyBlockedError):
        bsx.assert_bsky_clean_text_and_single_tag("TOM", "Check https://truthofmarket.com/go/bsky #EconSky")
    with pytest.raises(bsx.BlueskyPolicyBlockedError):
        bsx.assert_bsky_clean_text_and_single_tag("TOM", "Two hashtags are blocked #EconSky #FinSky")


def test_step1_bsky_card_vs_reply_embeds_and_2x_day_idempotency(tmp_path: Path):
    lp = tmp_path / "social_ledger.json"
    calls = []

    def _fake_urlopen(req, timeout=20):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        body = json.loads(req.data.decode("utf-8")) if (hasattr(req, "data") and req.data and "uploadBlob" not in url) else {}
        calls.append((url, body))
        if "createSession" in url:
            return _FakeHTTPResp({"did": "did:plc:test123", "accessJwt": "jwt_tok"})
        if "uploadBlob" in url:
            return _FakeHTTPResp({"blob": {"$type": "blob", "ref": {"$link": "bafkreitest"}, "mimeType": "image/png", "size": 12345}})
        if "createRecord" in url:
            idx = sum(1 for u, _ in calls if "createRecord" in u)
            return _FakeHTTPResp({"uri": f"at://did:plc:test123/app.bsky.feed.post/rk{idx}", "cid": f"cid{idx}"})
        raise AssertionError(f"Unexpected URL: {url}")

    env_patch = {"BLUESKY_HANDLE_TOM": "tom.bsky.social", "BLUESKY_APP_PASSWORD_TOM": "app-pw-1234"}
    with patch.dict(os.environ, env_patch, clear=False), patch("urllib.request.urlopen", side_effect=_fake_urlopen), patch("time.sleep", return_value=None):
        # 1. Track A (`card`): 1 createRecord with app.bsky.embed.external
        spec_card = bsx.build_social_post_spec("TOM", "bsky", date_str="2026-12-03", bsky_track="card")
        res_card = bsx.publish_bluesky_post(spec_card, dry_run=False, ledger_path=lp)
        assert res_card["ok"] is True and res_card["status"] == "published_live" and res_card["bsky_track"] == "card"

        card_rec = [b for u, b in calls if "createRecord" in u][-1]["record"]
        assert card_rec["embed"]["$type"] == "app.bsky.embed.external"
        assert card_rec["embed"]["external"]["uri"] == "https://truthofmarket.com/go/bsky-card"
        assert card_rec["embed"]["external"]["thumb"]["$type"] == "blob"

        # Duplicate `card` same day -> skipped
        res_card_dup = bsx.publish_bluesky_post(spec_card, dry_run=False, ledger_path=lp)
        assert res_card_dup["ok"] is True and "track_already_published_today(card)" in str(res_card_dup.get("skipped"))

        # 2. Track B (`reply`) SAME DAY -> allowed (2x/day total!), main has images, self-reply has external card
        spec_rep = bsx.build_social_post_spec("TOM", "bsky", date_str="2026-12-03", bsky_track="reply")
        res_rep = bsx.publish_bluesky_post(spec_rep, dry_run=False, ledger_path=lp)
        assert res_rep["ok"] is True and res_rep["status"] == "published_live" and res_rep["bsky_track"] == "reply"
        assert res_rep.get("reply_uri", "").endswith("/rk3")

        create_recs = [b["record"] for u, b in calls if "createRecord" in u]
        assert len(create_recs) == 3  # 1 card + 1 reply-main + 1 reply-child
        assert create_recs[1]["embed"]["$type"] == "app.bsky.embed.images"
        assert "reply" not in create_recs[1]
        assert create_recs[2]["embed"]["$type"] == "app.bsky.embed.external"
        assert create_recs[2]["embed"]["external"]["uri"] == "https://truthofmarket.com/go/bsky-reply"
        assert create_recs[2]["reply"]["root"]["uri"].endswith("/rk2")


# ==============================================================================
# STEP 2: X No-Link $0.015 Shield & 07:00 KST 1x/Day Read Credit Guard
# ==============================================================================
def test_step2_x_no_link_cost_bomb_shield_blocks_all_urls():
    for bad in (
        "Read more at https://truthofmarket.com/go/x",
        "Visit http://getbreakai.com/jp/ today",
        "Check www.kisfitglobal.com now",
        "Click /go/x for details",
        "See truthofmarket.com/tools/rmd",
    ):
        with pytest.raises(bsx.XLinkCostBombBlockedError):
            bsx.assert_x_zero_links(bad)

    for div in ("TOM", "KFG", "GBA"):
        spec = bsx.build_social_post_spec(div, "x", date_str="2026-12-03")
        assert spec["no_link_shield"] is True
        bsx.assert_x_zero_links(spec["text"])
        assert spec["x_weighted_len"] <= 245
        assert bsx.X_NO_LINK_BIO_LINES[div] in spec["text"]


def test_step2_x_read_credit_guard_0700_only_and_1900_zero_calls(tmp_path: Path):
    # Create synthetic ledger with 15 published GBA tweets to verify default X_READ_MAX_TWEETS=7 cap!
    led_path = tmp_path / "1사업부" / "data" / "social_bsky_x_publish_ledger.json"
    led_path.parent.mkdir(parents=True, exist_ok=True)
    posts_15 = [
        {"division": "GBA", "platform": "x", "date": "2026-12-03", "tweet_id": f"18900000000000000{i:02d}", "status": "published_live"}
        for i in range(1, 16)
    ]
    led_path.write_text(json.dumps({"posts": posts_15}), encoding="utf-8")

    x_api_calls = []

    def _fake_x_urlopen(req, timeout=12):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        x_api_calls.append(url)
        return _FakeHTTPResp(
            {
                "data": [
                    {
                        "id": "1890000000000000014",
                        "text": "GBA NISA test 14",
                        "created_at": "2026-12-03T01:00:00Z",
                        "public_metrics": {"impression_count": 320, "like_count": 11, "retweet_count": 4, "reply_count": 2, "quote_count": 1, "bookmark_count": 7},
                    },
                    {
                        "id": "1890000000000000015",
                        "text": "GBA NISA test 15",
                        "created_at": "2026-12-02T01:00:00Z",
                        "public_metrics": {"impression_count": 180, "like_count": 5, "retweet_count": 1, "reply_count": 0, "quote_count": 0, "bookmark_count": 3},
                    },
                ]
            }
        )

    go_clicks = {("GBA", "x"): 9}
    dt_0700 = dt.datetime(2026, 12, 3, 7, 0, 0, tzinfo=mc.KST)
    dt_1900 = dt.datetime(2026, 12, 3, 19, 0, 0, tzinfo=mc.KST)

    # 0. Default Zero-Budget Hold (`X_PAID_READ_ENABLED` unset/false) -> ZERO X API calls EVEN AT 07:00 KST, free /go/x kept!
    env_hold = {"X_BEARER_TOKEN": "test_bearer_token", "X_PAID_READ_ENABLED": "false"}
    items_hold, st_hold = mc.collect_x_metrics_guarded(
        tmp_path, env_hold, {}, go_clicks, dt_0700, dt_0700.astimezone(mc.UTC), urlopen_fn=_fake_x_urlopen
    )
    assert len(x_api_calls) == 0, "Zero-budget hold MUST make 0 X API calls!"
    assert st_hold["GBA"]["status"] == "x_read_paused_zero_budget"
    assert st_hold["GBA"]["max_tweets_cap"] == 7
    assert st_hold["GBA"]["go_x_clicks_14d"] == 9
    assert any(it["platform"] == "x" and it["go_clicks"] == 9 for it in items_hold)

    # 1. Enabled (`X_PAID_READ_ENABLED=true`) at 19:00 KST -> ZERO X API calls (`x_read_skipped_credit_guard_1900`), free `/go/x` kept!
    env_enabled = {"X_BEARER_TOKEN": "test_bearer_token", "X_PAID_READ_ENABLED": "true"}
    assert mc.is_x_morning_batch_window(dt_1900) is False
    items_19, st_19 = mc.collect_x_metrics_guarded(
        tmp_path, env_enabled, {}, go_clicks, dt_1900, dt_1900.astimezone(mc.UTC), urlopen_fn=_fake_x_urlopen
    )
    assert len(x_api_calls) == 0, f"19:00 KST must make 0 X API calls, got {x_api_calls}"
    assert st_19["GBA"]["status"] == "x_read_skipped_credit_guard_1900"
    assert st_19["GBA"]["go_x_clicks_14d"] == 9

    # 2. Enabled (`X_PAID_READ_ENABLED=true`) at 07:00 KST -> EXACTLY 1 batched read capped to ONLY last 7 tweet IDs (9..15)!
    assert mc.is_x_morning_batch_window(dt_0700) is True
    items_07, st_07 = mc.collect_x_metrics_guarded(
        tmp_path, env_enabled, {}, go_clicks, dt_0700, dt_0700.astimezone(mc.UTC), urlopen_fn=_fake_x_urlopen
    )
    assert len(x_api_calls) == 1
    ids_param = x_api_calls[0].split("ids=", 1)[1].split("&", 1)[0].split(",")
    assert len(ids_param) == 7, f"Expected default X_READ_MAX_TWEETS=7 cap, got {len(ids_param)}"
    assert ids_param[0] == "1890000000000000009" and ids_param[-1] == "1890000000000000015"
    assert st_07["GBA"]["status"] == "ok"
    assert st_07["GBA"]["total_impressions"] == 500
    assert st_07["GBA"]["total_bookmarks"] == 10
    assert len(items_07) == 2


# ==============================================================================
# STEP 3: Pinterest Trial API v5 Hard Lock & Daily RSS Fail-Open Hook
# ==============================================================================
def test_step3_pinterest_trial_api_v5_hard_locked_by_default(tmp_path: Path):
    lp = tmp_path / "pin_ledger.json"
    out_dir = tmp_path / "pins"

    # Even if tokens & board IDs ARE present, default PINTEREST_API_STANDARD_APPROVED=false MUST block POST /v5/pins!
    env_with_tokens = {
        "PINTEREST_API_STANDARD_APPROVED": "false",
        "PINTEREST_KFG_ACCESS_TOKEN": "pina_trial_token",
        "PINTEREST_KFG_BOARD_ID": "1234567890",
        "PINTEREST_ACCESS_TOKEN_TOM": "pina_trial_token",
        "PINTEREST_BOARD_ID_TOM": "1234567890",
    }
    with patch.dict(os.environ, env_with_tokens, clear=False), patch(
        "urllib.request.urlopen", side_effect=AssertionError("MUST NOT call Pinterest Trial API v5!")
    ):
        assert pgv5.is_pinterest_standard_approved() is False
        assert pold.is_pinterest_standard_approved() is False

        spec_g = pgv5.build_global_pin_spec("KFG", date_str="2026-12-03")
        png_g = pgv5.render_magazine_pin_1000x1500(spec_g, out_dir / "kfg.png")
        r_g = pgv5.publish_global_pin_v5("KFG", spec_g, png_g, dry_run=False, ledger_path=lp)
        assert r_g["ok"] is True
        assert r_g["skipped"] == "pinterest_api_v5_locked_trial_use_rss_autopublish"
        assert "https://kisfitglobal.com/pinterest-rss.xml" in r_g["rss_urls"]

        spec_o = pold.build_pin_spec("TOM", date_str="2026-12-03")
        png_o = pold.render_pin_png_1000x1500(spec_o, out_dir / "tom.png")
        r_o = pold.publish_pin_v5("TOM", spec_o, png_o, dry_run=False, ledger_path=lp)
        assert r_o["ok"] is True
        assert r_o["skipped"] == "pinterest_api_v5_locked_trial_use_rss_autopublish"
        assert "https://truthofmarket.com/pinterest-rss.xml" in r_o["rss_urls"]

    # Daily RSS builder hook fails open cleanly when script is not present
    rss_hook = wpe.trigger_pinterest_rss_daily_append(dry_run=False)
    assert rss_hook["ok"] is True


# ==============================================================================
# STEP 4: 5-Channel Metrics Tracker, 08:00 KPI HTML Safety & Workflows
# ==============================================================================
def test_step4_5channel_kpi_html_and_workflow_invariants():
    # Verify Pinterest RSS collector parses <item> counts and attaches free /go/pin clicks
    def _fake_rss_open(req, timeout=8):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "kisfitglobal.com" in url:
            return _FakeHTTPResp("<rss><channel><item><title>1</title></item><item><title>2</title></item></channel></rss>")
        return _FakeHTTPResp("<rss><channel><item><title>1</title></item></channel></rss>")

    pin_items, pin_st = mc.collect_pinterest_rss_metrics(
        {("KFG", "pin"): 4, ("TOM", "pin"): 2},
        dt.datetime(2026, 12, 3, 2, 0, 0, tzinfo=mc.UTC),
        urlopen_fn=_fake_rss_open,
    )
    assert len(pin_items) == 3
    assert pin_st["KFG"]["rss_items"] == 2 and pin_st["KFG"]["go_pin_clicks_14d"] == 4
    assert pin_st["HERO"]["status"] == "skipped_korean_div_out_of_scope"

    # Verify 08:00 KPI morning report formats all 5 channels cleanly with Telegram HTML safety (when HQ scripts present)
    sc_path = HQ_ROOT / "data" / "hq_5div_kpi_scorecard.json"
    kpi_script = HQ_ROOT / "scripts" / "hq_kpi_scorecard_tracker.py"
    if sc_path.exists() and kpi_script.exists():
        import hq_kpi_scorecard_tracker as kpi  # noqa: E402

        sc = json.loads(sc_path.read_text(encoding="utf-8"))
        sc["multichannel_post_metrics"] = {
            "total_items": 220,
            "summary_by_platform": {
                "youtube": {"posts": 170, "views": 18500, "views_delta": 120},
                "instagram": {"posts": 40, "views": 950, "saves": 12},
                "bluesky": {
                    "posts": 6,
                    "ab_tracks": {
                        "card": {"posts": 3, "go_clicks_14d": 8},
                        "reply": {"posts": 3, "go_clicks_14d": 11},
                    },
                },
                "x": {"posts": 2, "go_clicks_14d": 5},
                "pinterest": {"rss_items": 15, "go_clicks_14d": 6},
            },
            "slot_verdicts": {"promoted_to_champion": 1, "demoted_035x": 0},
        }
        html_out = kpi.format_morning_kpi_report_html(sc, "2026-12-03")
        assert kpi.validate_telegram_safe_html(html_out) is True
        assert "Bsky Card 3/8 vs Reply 3/11" in html_out
        assert "X 2편·/go/ 5" in html_out
        assert "Pin RSS 15·/go/ 6" in html_out

    # Verify all 3 GHA workflows contain exact golden-hour crons & locks
    golden_wf = (DIV1_DIR / ".github" / "workflows" / "social-bsky-x-golden.yml").read_text(encoding="utf-8")
    for cron_str in ("37 13 * * *", "37 0 * * *", "7 14 * * *", "37 1 * * *", "37 22 * * *", "37 11 * * *"):
        assert cron_str in golden_wf, f"Missing golden cron {cron_str}"
    assert "X_ENABLE_MEDIA_UPLOAD" in golden_wf
    assert "X_PAID_API_ENABLED" in golden_wf

    daily_wf = (DIV1_DIR / ".github" / "workflows" / "daily-auto-promo.yml").read_text(encoding="utf-8")
    assert "PINTEREST_API_STANDARD_APPROVED" in daily_wf
    assert "X_PAID_API_ENABLED" in daily_wf
    assert "build_pinterest_rss_feeds.py --append-daily" in daily_wf

    metrics_wf = (DIV1_DIR / ".github" / "workflows" / "daily-promo-viral-metrics.yml").read_text(encoding="utf-8")
    assert "X_BEARER_TOKEN" in metrics_wf
    assert "X_PAID_READ_ENABLED" in metrics_wf
    assert "X_READ_MAX_TWEETS" in metrics_wf
    assert "X_OAUTH2_REFRESH_TOKEN_GBA" in metrics_wf
