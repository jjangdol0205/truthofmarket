#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
1사업부/cloud_automation/test_p1_hooks_3gates_and_pinterest.py
================================================================================
Deterministic Unit & Integration Verification Suite for PHASE 2 [P1]:
  [P1-1]
    1. Textbook-Definition Opening Regex Auto-Gate (blocks KO/EN/JA textbook intros,
       passes all 5-division 11/30 empirical high-CTR hooks)
    2. `cloud_promo_runner.py` 5-division topics & `flow_short_drama_bible_5div.json`
       invariants pass Textbook Gate + Promo Hard Gate
    3. YouTube 3 Mandatory Release Auto-Gates (`check_youtube_release_3gates`):
       (a) Official synchronized `.srt` upload mandatory (`upload_srt=True`, zero ASR-only)
       (b) First pinned comment clean `/go/yt*` link mandatory (zero raw UTM)
       (c) `status.publishAt` random staggered future schedule mandatory for Shorts (`sleep 0s`)
  [P1-5C & D]
    4. Global 1·2·3 ONLY Pinterest API v5 (`TOM`, `KFG`, `GBA`) — Korean `HERO` & `KFK`
       HARD-BLOCKED at code level in both `pinterest_global_v5_publisher.py` and
       `pinterest_official_publisher.py`, plus GHA workflow secret hygiene
    5. Destination URL guard strictly enforces `/go/pin*` (blocks `?internal_check` & raw UTM)
    6. Conservative rate limiter (`1-2 pins/day`, `>= 6.0h` min spacing, `sleep 0s`, Fail-Open)
    7. Magazine `1000x1500` PNG rendering (`KFG`, `TOM`, `GBA`), Zero-Hangul, v5 `image_base64`
       payload & KFG Standard Access Submission Kit file verification
================================================================================
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from PIL import Image
import pytest

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_DIR = CLOUD_DIR.parent
HQ_ROOT = DIV1_DIR.parent
KIT_DIR = HQ_ROOT / "pinterest_standard_access_kit"

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import flagship_longform_producer as flp  # noqa: E402
import pinterest_global_v5_publisher as pgv5  # noqa: E402
import pinterest_official_publisher as pold  # noqa: E402
import promo_hard_gate as phg  # noqa: E402

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


def test_p1_1_textbook_definition_opening_regex_blocks_and_allows():
    bad_openings = [
        "키성장이란 무엇일까요? 오늘 알아보겠습니다.",
        "뼈나이 검사란 무엇인지 총정리합니다.",
        "오늘은 신NISA에 대해 알아보겠습니다.",
        "What is bone age and why does it matter?",
        "In this video we will explain what SMH ETF is.",
        "Bone age is defined as skeletal maturity.",
        "新NISAとは何かを分かりやすく解説します。",
        "今回は成長投資枠についてご紹介します。",
    ]
    for bad in bad_openings:
        ok, hits = phg.check_textbook_opening_gate(bad)
        assert not ok, f"Expected textbook opening to be BLOCKED: {bad}"
        assert hits, f"Expected matched regex reason for: {bad}"

    good_empirical_hooks = [
        "어머니 부엌 불빛, 다 식은 국 한 그릇에 눈물이 왈칵 쏟아진 저녁 | 백운호",
        "우리 아이 책상 높이가 키보다 5cm 안 맞을 때, 밤에 꼭 바꿔야 할 1가지",
        "Most girls reach final height 2 years after first period — 60s US CDC pace check",
        "Bone age jumped 18 months in one year — why Delta-t lag changes adult height",
        "Retiring at 58 into a -34% chip crash: why SMH + XLV + 24m SGOV recovered in 17m",
        "新NISA1,800万円に米国ETFを入れると600万円が枠外になる仕組みと暴落25年統計",
    ]
    for good in good_empirical_hooks:
        ok, hits = phg.check_textbook_opening_gate(good)
        assert ok, f"Empirical high-CTR hook was falsely blocked ({hits}): {good}"


def test_p1_1_all_5div_topics_and_bible_pass_gates():
    for div, cfg in cpr.DIV_CONFIGS.items():
        topics = cfg.get("topics") or []
        assert len(topics) >= 5, f"[{div}] Expected >= 5 high-CTR topics"
        for idx, item in enumerate(topics):
            title_s = str(item[1]) if isinstance(item, (tuple, list)) and len(item) >= 2 else str(item)
            ok_tb, errs_tb = phg.check_textbook_opening_gate(title_s)
            assert ok_tb, f"[{div}] topic[{idx}] failed textbook opening gate: {title_s} -> {errs_tb}"
            ok_tg, reason_tg = cpr.check_text_gate(
                div,
                title_s,
                f"Link: {phg.DIV_GO_LINKS[div]['yt_a']}",
                "1\n00:00:00,000 --> 00:00:03,000\n" + title_s,
                vocal_highlight_sec=15.0 if div == "HERO" else 0.0,
            )
            assert ok_tg, f"[{div}] topic[{idx}] failed check_text_gate: {title_s} -> {reason_tg}"
            ok_hg, errs_hg = phg.check_promo_hard_gate(div, title_s, surface="youtube_title")
            assert ok_hg, f"[{div}] topic[{idx}] failed promo_hard_gate: {title_s} -> {errs_hg}"

    bible_path = CLOUD_DIR / "data" / "flow_short_drama_bible_5div.json"
    bible = json.loads(bible_path.read_text(encoding="utf-8"))
    inv = bible.get("global_invariants") or {}
    assert inv.get("forbid_textbook_definition_opening") is True
    assert inv.get("require_official_srt_upload") is True
    assert inv.get("require_go_yt_first_comment") is True
    assert inv.get("require_publish_at_staggered_zero_sleep") is True
    winners = inv.get("empirical_high_ctr_winners_20261130") or {}
    for d in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        assert d in winners and winners[d]


def test_p1_1_youtube_release_3gates_fail_closed():
    valid_srt = "1\n00:00:00,000 --> 00:00:03,500\nMost girls reach final height 2 years after first period.\n"
    valid_comment = "Free 60-sec US CDC height check: https://kisfitglobal.com/go/yt-a"
    future_iso = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Happy path passes all 3 gates:
    # (1) Burn-in Shorts (2026-12-08 Repair #2): external CC upload MUST be False (zero double subtitles!)
    ok_sh, errs_sh = phg.check_youtube_release_3gates(
        div="KFG",
        srt_text=valid_srt,
        pinned_comment=valid_comment,
        publish_at_iso=future_iso,
        require_publish_at=True,
        upload_srt=False,
        has_burnin_subtitles=True,
    )
    assert ok_sh and not errs_sh, f"Expected Burn-in Short 3-gate payload to pass, got: {errs_sh}"
    ok_dup_cc, errs_dup_cc = phg.check_youtube_release_3gates(
        div="KFG",
        srt_text=valid_srt,
        pinned_comment=valid_comment,
        publish_at_iso=future_iso,
        require_publish_at=True,
        upload_srt=True,
        has_burnin_subtitles=True,
    )
    assert not ok_dup_cc and any("duplicate_external_cc_over_burnin" in e for e in errs_dup_cc)

    # (2) Non-burnin Long-Form (`has_burnin_subtitles=False`): external official SRT mandatory
    ok, errs = phg.check_youtube_release_3gates(
        div="KFG",
        srt_text=valid_srt,
        pinned_comment=valid_comment,
        publish_at_iso=future_iso,
        require_publish_at=True,
        upload_srt=True,
        has_burnin_subtitles=False,
    )
    assert ok and not errs, f"Expected valid 3-gate payload to pass, got: {errs}"

    # Gate (a) Non-burnin SRT mandatory & valid timestamps
    ok_a1, errs_a1 = phg.check_youtube_release_3gates("KFG", valid_srt, valid_comment, future_iso, True, upload_srt=False, has_burnin_subtitles=False)
    assert not ok_a1 and any("gate_a_" in e for e in errs_a1)
    ok_a2, errs_a2 = phg.check_youtube_release_3gates("KFG", "no timestamps here", valid_comment, future_iso, True, upload_srt=False, has_burnin_subtitles=True)
    assert not ok_a2 and any("gate_a_" in e for e in errs_a2)

    # Gate (b) First pinned comment clean /go/yt* mandatory
    ok_b1, errs_b1 = phg.check_youtube_release_3gates("KFG", valid_srt, "Check our site soon!", future_iso, True, False, True)
    assert not ok_b1 and any("gate_b_" in e for e in errs_b1)
    ok_b2, errs_b2 = phg.check_youtube_release_3gates(
        "KFG", valid_srt, "Link: https://kisfitglobal.com/go/yt-a?utm_source=youtube", future_iso, True, False, True
    )
    assert not ok_b2 and any("gate_b_" in e for e in errs_b2)
    ok_b3, errs_b3 = phg.check_youtube_release_3gates(
        "TOM", valid_srt, "Wrong host: https://kisfitglobal.com/go/yt-a", future_iso, True, False, True
    )
    assert not ok_b3 and any("gate_b_" in e for e in errs_b3)

    # Gate (c) Future status.publishAt mandatory for Shorts (sleep 0s)
    ok_c1, errs_c1 = phg.check_youtube_release_3gates("KFG", valid_srt, valid_comment, "", True, False, True)
    assert not ok_c1 and any("gate_c_" in e for e in errs_c1)
    ok_c2, errs_c2 = phg.check_youtube_release_3gates("KFG", valid_srt, valid_comment, "2020-01-01T00:00:00Z", True, False, True)
    assert not ok_c2 and any("gate_c_" in e for e in errs_c2)

    # Longforms allow immediate publish when require_publish_at=False, while STILL enforcing SRT + comment
    ok_lf, errs_lf = phg.check_youtube_release_3gates("KFG", valid_srt, valid_comment, "", require_publish_at=False, upload_srt=True, has_burnin_subtitles=False)
    assert ok_lf and not errs_lf

    # Source-level invariant check (2026-12-08 Repair #2): Burn-in Shorts NEVER upload duplicate external CC (`do_srt = False`)!
    cpr_src = (CLOUD_DIR / "cloud_promo_runner.py").read_text(encoding="utf-8")
    assert "do_srt = False" in cpr_src
    assert "has_burnin_subtitles=True" in cpr_src
    assert "check_youtube_release_3gates(" in cpr_src
    flp_src = (CLOUD_DIR / "flagship_longform_producer.py").read_text(encoding="utf-8")
    assert "check_youtube_release_3gates(" in flp_src


def test_p1_5c_pinterest_hard_blocks_korean_hero_and_kfk():
    for kr_div in ("HERO", "KFK"):
        with pytest.raises(pgv5.PinterestScopeBlockedError):
            pgv5.assert_global_pinterest_allowed(kr_div)
        with pytest.raises(pgv5.PinterestScopeBlockedError):
            pgv5.build_global_pin_spec(kr_div)
        with pytest.raises(pgv5.PinterestScopeBlockedError):
            pgv5.run_global_pinterest_batch(divs=(kr_div,), dry_run=True)
        with pytest.raises(PermissionError):
            pold.build_pin_spec(kr_div, date_str="2026-11-30")

    # Verify GHA workflow contains ZERO Korean HERO/KFK Pinterest tokens or board IDs
    wf = (DIV1_DIR / ".github" / "workflows" / "daily-auto-promo.yml").read_text(encoding="utf-8")
    for forbidden in (
        "PINTEREST_ACCESS_TOKEN_HERO",
        "PINTEREST_ACCESS_TOKEN_KFK",
        "PINTEREST_HERO_ACCESS_TOKEN",
        "PINTEREST_KFK_ACCESS_TOKEN",
        "PINTEREST_BOARD_ID_HERO",
        "PINTEREST_BOARD_ID_KFK",
    ):
        assert forbidden not in wf, f"Forbidden KR Pinterest secret found in workflow: {forbidden}"
    assert "pinterest_global_v5_publisher.py" in wf
    assert "PINTEREST_GLOBAL_APP_ID" in wf
    assert "PINTEREST_KFG_ACCESS_TOKEN" in wf


def test_p1_5c_pinterest_destination_url_validator():
    assert pgv5.validate_pin_destination_link("KFG", "https://kisfitglobal.com/go/pin") == "https://kisfitglobal.com/go/pin"
    assert pgv5.validate_pin_destination_link("KFG", "https://kisfitglobal.com/go/pin-cdc") == "https://kisfitglobal.com/go/pin-cdc"
    assert pgv5.validate_pin_destination_link("TOM", "https://truthofmarket.com/go/pin") == "https://truthofmarket.com/go/pin"
    assert pgv5.validate_pin_destination_link("GBA", "https://getbreakai.com/go/pin") == "https://getbreakai.com/go/pin"

    bad_urls = [
        ("KFG", "https://kisfitglobal.com/go/pin?internal_check=1"),
        ("KFG", "https://kisfitglobal.com/go/pin?utm_source=pinterest"),
        ("KFG", "https://kisfitglobal.com/"),
        ("TOM", "https://kisfitglobal.com/go/pin"),
        ("GBA", "http://getbreakai.com/go/pin"),
    ]
    for div, url in bad_urls:
        with pytest.raises(ValueError):
            pgv5.validate_pin_destination_link(div, url)


def test_p1_5c_pinterest_rate_limit_1_to_2_per_day_6h_spacing_and_fail_open():
    assert pgv5.MAX_PINS_PER_DIV_PER_DAY == 2
    assert pgv5.MIN_HOURS_BETWEEN_PINS == 6.0

    with tempfile.TemporaryDirectory() as tmp:
        lp = Path(tmp) / "ledger.json"
        out_dir = Path(tmp) / "pins"
        spec = pgv5.build_global_pin_spec("KFG", date_str="2026-11-30")
        png = pgv5.render_magazine_pin_1000x1500(spec, out_dir / "kfg.png")

        t0 = dt.datetime(2026, 11, 30, 8, 0, 0, tzinfo=pgv5.KST)
        ledger = pgv5.load_pin_ledger(lp)
        ledger["pins"].append({
            "division": "KFG",
            "date": "2026-11-30",
            "status": "published_v5_live",
            "published_at_kst": t0.isoformat(),
        })
        pgv5.save_pin_ledger(ledger, lp)

        # Within 6h -> blocked by spacing guard (zero sleep!)
        r_space = pgv5.publish_global_pin_v5("KFG", spec, png, dry_run=False, ledger_path=lp, now_kst=t0 + dt.timedelta(hours=2))
        assert r_space["ok"] is True and "min_spacing_guard" in str(r_space.get("skipped") or "")

        # Default Trial Lock (PINTEREST_API_STANDARD_APPROVED unset/false) blocks live v5 POST and directs to RSS!
        saved_appr = os.environ.pop("PINTEREST_API_STANDARD_APPROVED", None)
        try:
            r_trial = pgv5.publish_global_pin_v5("KFG", spec, png, dry_run=False, ledger_path=lp, now_kst=t0 + dt.timedelta(hours=6, minutes=30))
            assert r_trial["ok"] is True and r_trial.get("skipped") == "pinterest_api_v5_locked_trial_use_rss_autopublish"
        finally:
            if saved_appr is not None:
                os.environ["PINTEREST_API_STANDARD_APPROVED"] = saved_appr

        # After 6.5h with Standard Access approved & unset secrets -> passes spacing guard and fails-open gracefully
        saved = {k: os.environ.pop(k, None) for k in ("PINTEREST_KFG_ACCESS_TOKEN", "PINTEREST_ACCESS_TOKEN_KFG", "PINTEREST_KFG_BOARD_ID", "PINTEREST_BOARD_ID_KFG", "PINTEREST_API_STANDARD_APPROVED")}
        try:
            os.environ["PINTEREST_API_STANDARD_APPROVED"] = "true"
            r_open = pgv5.publish_global_pin_v5("KFG", spec, png, dry_run=False, ledger_path=lp, now_kst=t0 + dt.timedelta(hours=6, minutes=30))
            assert r_open["ok"] is True and "awaiting_PINTEREST_KFG_ACCESS_TOKEN" in str(r_open.get("skipped") or "")
        finally:
            os.environ.pop("PINTEREST_API_STANDARD_APPROVED", None)
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v

        # Add 2nd published pin -> 3rd attempt blocked by daily cap (2/day)
        ledger = pgv5.load_pin_ledger(lp)
        ledger["pins"].append({
            "division": "KFG",
            "date": "2026-11-30",
            "status": "published_v5_live",
            "published_at_kst": (t0 + dt.timedelta(hours=7)).isoformat(),
        })
        pgv5.save_pin_ledger(ledger, lp)
        r_cap = pgv5.publish_global_pin_v5("KFG", spec, png, dry_run=False, ledger_path=lp, now_kst=t0 + dt.timedelta(hours=14))
        assert r_cap["ok"] is True and "daily_cap_reached" in str(r_cap.get("skipped") or "")


def test_p1_5d_magazine_1000x1500_render_and_standard_access_kit():
    with tempfile.TemporaryDirectory() as tmp:
        res = pgv5.run_global_pinterest_batch(
            divs=("KFG", "TOM", "GBA"),
            date_str="2026-11-30",
            dry_run=True,
            out_dir=Path(tmp) / "pins",
            ledger_path=Path(tmp) / "ledger.json",
        )
        assert res["ok"] is True
        assert len(res["results"]) == 3
        for item in res["results"]:
            p = Path(item["png_path"])
            assert p.exists() and p.stat().st_size > 20_000
            with Image.open(p) as im:
                assert im.size == (1000, 1500), f"Expected 1000x1500, got {im.size}"
            assert item["media_source_type"] == "image_base64"
            assert item["link"].endswith("/go/pin")

    # Verify committed Standard Access Kit artifacts exist & pass cleanliness checks (when HQ kit dir is present)
    if KIT_DIR.exists():
        sample_dir = KIT_DIR / "sample_pins"
        for prefix in ("KFG_", "TOM_", "GBA_"):
            matches = list(sample_dir.glob(f"{prefix}*_1000x1500.png"))
            assert matches, f"Missing sample pin for {prefix} in {sample_dir}"
            with Image.open(matches[0]) as im:
                assert im.size == (1000, 1500)

        readme = KIT_DIR / "README_STANDARD_ACCESS_COPY_PASTE.md"
        assert readme.exists()
        md = readme.read_text(encoding="utf-8")
        for req in ("boards:read", "pins:read", "pins:write", "https://kisfitglobal.com/privacy", "https://kisfitglobal.com/go/pin", "1000x1500"):
            assert req in md, f"Missing required field '{req}' in README_STANDARD_ACCESS_COPY_PASTE.md"
        for bad in ("lemonsqueezy", "internal_check", "Delve into", "Game-changer"):
            assert bad.lower() not in md.lower(), f"Banned token '{bad}' in README_STANDARD_ACCESS_COPY_PASTE.md"
        # Every fenced ```text copy-paste block MUST be 100% English (Zero-Hangul)
        for block in re.findall(r"```text\s*(.*?)```", md, flags=re.S):
            assert not HANGUL_RE.search(block), f"Hangul found inside English copy-paste block: {block[:120]}"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
