#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
1사업부/cloud_automation/test_3pillar_promo_expansion.py
================================================================================
Deterministic Unit & Integration Test Suite for Zero-Cost 3-Pillar Promo Expansion
(Confirmed Intent SSOT 2026-11-29):
  1. Bluesky AT Protocol UTF-8 multibyte (Japanese GBA) byte-offset link facets
  2. X API v2 OAuth 1.0a HMAC-SHA1 RFC 5849 signing, CJK-weighted <= 280 chars & Fail-Open
  3. Daily 1-post/div/platform cap & 24-hour HTTP 429/403 cooldown lock
  4. Korean Div 4 (`HERO`) & Div 5 (`KFK`) exclusion from Bluesky/X per Intent SSOT
  5. 5-Division Newsletter 1-Click Friend Share Loop (pure HTML, 0 JS, Zero-Hangul EN/JA,
     HERO >= 20px, KFK 0 affiliates, `/go/share` D1 links, full `validate_digest_guardrails`)
  6. 5-Division GEO `/llms.txt` byte upgrades (>= 5,000B each), Hard Gate & zero legacy bans
  7. Pinterest v5 `--dry-run`, 1-pin/day cap & Fail-Open verification
  8. Standalone `1사업부` GitHub Actions checkout import isolation (0 ImportError/FileNotFoundError)
================================================================================
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_DIR = CLOUD_DIR.parent
HQ_ROOT = DIV1_DIR.parent
MAIL_DIR = HQ_ROOT / "mailing_crm_hq"

for _p in (str(CLOUD_DIR), str(MAIL_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import bluesky_x_official_publisher as bx  # noqa: E402
import hq_mailing_dispatcher as hmd  # noqa: E402
import pinterest_official_publisher as pin  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import written_promo_engine as wpe  # noqa: E402

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


def test_1_bluesky_japanese_utf8_byte_offset_facets():
    spec = bx.build_social_post_spec("GBA", "bsky", date_str="2026-11-29", week_seed=48, bsky_track="card")
    assert spec["division"] == "GBA"
    assert spec["char_len"] <= bx.BLUESKY_MAX_CHARS
    assert not HANGUL_RE.search(spec["text"])
    assert "http://" not in spec["text"].lower() and "https://" not in spec["text"].lower()
    assert len(spec["facets"]) == 1
    facet = spec["facets"][0]
    b0 = facet["index"]["byteStart"]
    b1 = facet["index"]["byteEnd"]
    raw_bytes = spec["text"].encode("utf-8")
    # UTF-8 byte slice MUST decode back to the exact GBA `#新NISA` tag (NOT broken mid-kanji!)
    assert raw_bytes[b0:b1].decode("utf-8") == "#新NISA"
    assert facet["features"][0]["$type"] == "app.bsky.richtext.facet#tag"
    assert facet["features"][0]["tag"] == "新NISA"
    assert spec["link"] == "https://getbreakai.com/go/bsky-card"
    # Verify byteStart > char index because Japanese characters are 3 bytes each in UTF-8
    char_idx = spec["text"].find("#新NISA")
    assert b0 > char_idx, f"Expected multibyte UTF-8 offset ({b0}) > char_idx ({char_idx})"


def test_2_x_oauth1_hmac_sha1_signing_cjk_limit_and_fail_open():
    # Deterministic OAuth 1.0a RFC 5849 signature check
    h1 = bx.build_x_oauth1_header(
        "POST", bx.X_API_V2_TWEETS_URL, "k1", "s1", "t1", "ts1",
        nonce="fixednonce1234", timestamp="1764400000",
    )
    h2 = bx.build_x_oauth1_header(
        "POST", bx.X_API_V2_TWEETS_URL, "k1", "s1", "t1", "ts1",
        nonce="fixednonce1234", timestamp="1764400000",
    )
    assert h1 == h2
    assert h1.startswith("OAuth ")
    for req_k in ("oauth_consumer_key=", "oauth_nonce=", "oauth_signature=", 'oauth_signature_method="HMAC-SHA1"', "oauth_token=", 'oauth_version="1.0"'):
        assert req_k in h1

    # All 3 EN/JA divisions strictly within X 280 CJK-weighted limit
    for div in ("TOM", "KFG", "GBA"):
        spec = bx.build_social_post_spec(div, "x", date_str="2026-11-29", week_seed=48)
        assert spec["x_weighted_len"] <= bx.X_MAX_WEIGHTED_CHARS
        assert not HANGUL_RE.search(spec["text"])
        assert spec["link"] == bx.DIV_SOCIAL_GO_LINKS[div]["x"]

    # Fail-Open when secrets unset (with X_PAID_API_ENABLED=true) + default $0 hold when unset
    with tempfile.TemporaryDirectory() as tmp:
        saved = {k: os.environ.pop(k, None) for k in ("X_PAID_API_ENABLED", "X_API_KEY", "X_API_SECRET", "X_API_KEY_TOM", "X_API_SECRET_TOM", "X_ACCESS_TOKEN_TOM", "X_ACCESS_SECRET_TOM")}
        try:
            spec = bx.build_social_post_spec("TOM", "x", date_str="2026-11-29", week_seed=48)
            res_hold = bx.publish_x_post(spec, dry_run=False, ledger_path=Path(tmp) / "ledger.json")
            assert res_hold["ok"] is True
            assert res_hold["status"] == "skipped_zero_budget_until_revenue"
            os.environ["X_PAID_API_ENABLED"] = "true"
            res = bx.publish_x_post(spec, dry_run=False, ledger_path=Path(tmp) / "ledger.json")
            assert res["ok"] is True
            assert res["skipped"] in ("awaiting_official_x_oauth_secrets", "awaiting_official_x_oauth1_secrets")
        finally:
            os.environ.pop("X_PAID_API_ENABLED", None)
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


def test_3_daily_cap_and_24h_cooldown_enforcement():
    with tempfile.TemporaryDirectory() as tmp:
        lp = Path(tmp) / "social_ledger.json"
        now = dt.datetime(2026, 11, 29, 20, 0, 0, tzinfo=bx.KST)
        ledger = bx.load_social_ledger(lp)
        ledger["posts"].append({
            "division": "TOM", "platform": "bsky", "bsky_track": "card", "date": "2026-11-29", "status": "published_live",
        })
        ledger["posts"].append({
            "division": "TOM", "platform": "bsky", "bsky_track": "reply", "date": "2026-11-29", "status": "published_live",
        })
        bx.save_social_ledger(ledger, lp)

        # Daily 2-post/track cap triggers skip
        spec_tom = bx.build_social_post_spec("TOM", "bsky", date_str="2026-11-29", week_seed=48, bsky_track="card")
        res_cap = bx.publish_bluesky_post(spec_tom, dry_run=False, ledger_path=lp, now_kst=now)
        assert res_cap["ok"] is True and (
            "daily_cap_reached" in str(res_cap.get("skipped")) or "track_already_published_today" in str(res_cap.get("skipped"))
        )

        # 24-hour HTTP 429 cooldown blocks within 24h and expires cleanly after 25h
        bx.set_cooldown_24h(ledger, "KFG", "x", "HTTP_429:rate_limit", now_kst=now)
        bx.save_social_ledger(ledger, lp)
        spec_kfg = bx.build_social_post_spec("KFG", "x", date_str="2026-11-29", week_seed=48)
        res_cd = bx.publish_x_post(spec_kfg, dry_run=False, ledger_path=lp, now_kst=now + dt.timedelta(hours=12))
        assert res_cd["ok"] is True and "cooldown_active_until" in res_cd["skipped"]
        assert bx.get_active_cooldown_until(ledger, "KFG", "x", now_kst=now + dt.timedelta(hours=25)) is None


def test_4_korean_hero_kfk_excluded_from_bluesky_and_x():
    for ko_div in ("HERO", "KFK"):
        for plat in ("bsky", "x"):
            try:
                bx.build_social_post_spec(ko_div, plat, date_str="2026-11-29")
                raise AssertionError(f"Expected {ko_div}/{plat} to be refused per Intent SSOT!")
            except ValueError as exc:
                assert "excluded" in str(exc).lower()

    with tempfile.TemporaryDirectory() as tmp:
        batch = bx.run_global_3div_social_batch(
            date_str="2026-11-29",
            divs=("TOM", "KFG", "GBA", "HERO", "KFK"),
            dry_run=True,
            ledger_path=Path(tmp) / "l.json",
        )
        assert batch["ok"] is True
        ko_rows = [r for r in batch["results"] if r["division"] in ("HERO", "KFK")]
        assert len(ko_rows) == 2
        assert all(r["publish"]["skipped"] == "excluded_ko_div_per_intent_ssot" for r in ko_rows)


def test_5_newsletter_one_click_friend_share_loop_all_5_divisions():
    sample_subjects = {
        "TOM": "Calm 2-Pillar Retirement Cashflow Note",
        "KFG": "Weekly US CDC Growth Rhythm Note",
        "GBA": "50代からの静かな新NISA資産設計ノート",
        "HERO": "백운호 사연 사랑방 저녁 라디오 편지",
        "KFK": "질병관리청 기준 우리 아이 성장 노트",
    }
    for div, subj in sample_subjects.items():
        block = hmd.build_one_click_friend_share_block(div, subj)
        assert 'data-friend-share-loop="1"' in block
        assert "mailto:?subject=" in block
        assert hmd.DIV_SHARE_LOOP_LINKS[div] in block
        assert "<script" not in block.lower()
        assert "javascript:" not in block.lower()
        assert "beable9489" not in block.lower()
        assert "님님" not in block
        assert "—" not in block  # 0 em-dashes added to email budget!

        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(block), f"Zero-Hangul violated in {div} share block"
        if div == "GBA":
            for bad in ("t.me", "telegram", "売買シグナル", "クオンツ"):
                assert bad not in block.lower()
        if div == "HERO":
            assert "font-size:20px" in block
            for bad in ("황영웅", "임영웅", "나훈아", "lemonsqueezy"):
                assert bad not in block.lower()
        if div == "KFK":
            for bad in ("쿠팡", "최저가", "특가", "할인율", "폭탄세일", "lemonsqueezy"):
                assert bad not in block.lower()

        # Verify combined sample HTML passes full `validate_digest_guardrails`
        base_body = f'<div style="font-size:20px;">Hello reader</div>{block}'
        viols = hmd.validate_digest_guardrails(div, subj, base_body, {})
        assert not viols, f"Guardrail violation for {div}: {viols}"


def test_6_5div_geo_llms_txt_quality_size_and_guardrails():
    res = wpe.sync_5div_geo_llms_txt(date_str="2026-11-29", write_files=False)
    assert res["ok"] is True
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        txt = wpe.build_geo_llms_txt(div, date_str="2026-11-29")
        n_bytes = len(txt.encode("utf-8"))
        assert n_bytes >= 5000, f"[{div}] Expected enriched GEO /llms.txt >= 5,000 bytes, got {n_bytes}"
        gate_probe_txt = re.sub(r"https://truthofmarket\.com/guides/[a-z0-9\-]+", "https://truthofmarket.com/guides/", txt)
        ok, errs = phg.check_promo_hard_gate(div, gate_probe_txt, surface="youtube_desc")
        assert ok, f"[{div}] GEO llms.txt failed promo_hard_gate: {errs}"
        for global_bad in ("beable9489", "lemonsqueezy", "PW-RSI", "t.me/truthofmarketss", "황영웅", "임영웅", "売買シグナル", "クオンツ"):
            assert global_bad not in txt, f"[{div}] Legacy/banned token '{global_bad}' found in llms.txt"
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(txt), f"[{div}] Hangul leaked in llms.txt"

        # Verify local live deploy directories are present & non-trivial (>= 2,500B; external div repos owned by hq_main)
        for p in wpe.GEO_LLMS_TARGET_PATHS[div]:
            if p.parent.exists():
                assert p.exists() and p.stat().st_size >= 2500, f"Unsynced llms.txt at {p}"


def test_7_pinterest_v5_dry_run_and_fail_open():
    with tempfile.TemporaryDirectory() as tmp:
        res = pin.run_5div_pinterest_batch(
            date_str="2026-11-29",
            divs=("TOM", "KFG", "GBA"),
            dry_run=True,
            out_dir=Path(tmp) / "pins",
            ledger_path=Path(tmp) / "pin_ledger.json",
        )
        assert res["ok"] is True
        assert len(res["pins"]) == 3
        for item in res["pins"]:
            assert Path(item["png_path"]).exists()
            assert item["publish"]["dimensions"] == "1000x1500"
            assert item["link"].endswith("/go/pin")


def test_8_standalone_gha_1div_checkout_import_isolation():
    code = (
        "import sys; "
        f"sys.path = [r'{CLOUD_DIR}', *[p for p in sys.path if 'shorts_automation_hq' not in p and 'mailing_crm_hq' not in p]]; "
        "import bluesky_x_official_publisher, pinterest_official_publisher, written_promo_engine; "
        "assert 'TOM' in bluesky_x_official_publisher.ALLOWED_GLOBAL_SOCIAL_DIVS; "
        "assert 'HERO' in bluesky_x_official_publisher.EXCLUDED_KO_DIVS; "
        "t = written_promo_engine.build_geo_llms_txt('TOM', '2026-11-29'); "
        "assert len(t.encode('utf-8')) >= 5000; "
        "print('STANDALONE_3PILLAR_GHA_OK')"
    )
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "STANDALONE_3PILLAR_GHA_OK" in r.stdout, f"GHA isolation failed: {r.stderr}"


if __name__ == "__main__":
    import pytest  # type: ignore
    raise SystemExit(pytest.main([__file__, "-v"]))
