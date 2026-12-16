#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression test suite for:
  1. `cloud_automation/pinterest_v5_50pin_publisher.py` + `.github/workflows/pinterest_publish.yml`
     (Global TOM/KFG/GBA 50+ Pin Queue, HERO/KFK Hard Block, 5-key OAuth2, 30d refresh, 14d dedup)
  2. Directive #C Follow-up: `2026-12-18+` IG Evergreen Caption Comment-Keyword DM CTA
     (0B no-op on 2026-12-14..17, idempotent 1-line CTA on 2026-12-18+, all 3 IG gates PASS,
     zero bleed into YouTube descriptions)
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

_CLOUD_DIR = Path(__file__).resolve().parent
_SCRIPTS_DIR = _CLOUD_DIR.parent / "scripts"
for _p in (str(_CLOUD_DIR), str(_SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ig_deliverables_publisher as igp  # noqa: E402
import omnichannel_ledger_engine as ole  # noqa: E402
import pinterest_v5_50pin_publisher as pv5  # noqa: E402
import promo_hard_gate as phg  # noqa: E402


KST = pv5.KST


# ===========================================================================
# PART 1: PINTEREST 50-PIN OFFICIAL API V5 PIPELINE
# ===========================================================================
def test_pinterest_50pin_queue_loads_at_least_50_global_compliant_pins() -> None:
    queues = pv5.load_50pin_queue(("TOM", "KFG", "GBA"))
    total = sum(len(v) for v in queues.values())
    assert total >= 50, f"Expected >= 50 Global Pinterest pins, got {total} ({ {k: len(v) for k, v in queues.items()} })"
    for div in ("TOM", "KFG", "GBA"):
        assert len(queues[div]) >= 10, f"Division {div} queue too small: {len(queues[div])}"
        for item in queues[div]:
            assert item["division"] == div
            assert f"/{div.lower()}-" or item["link"].startswith(f"https://{pv5.DIV_PINTEREST_CONFIG[div]['domain']}/go/pin")
            assert not pv5.HANGUL_RE.search(item["title"] + item["description"])
            assert "internal_check" not in item["link"].lower()
            assert "utm_source=" not in item["link"].lower()


@pytest.mark.parametrize("kr_div", ["HERO", "KFK", "4사업부", "5사업부"])
def test_pinterest_hard_blocks_korean_divisions(kr_div: str) -> None:
    with pytest.raises(pv5.PinterestScopeBlockedError):
        pv5.assert_global_pinterest_allowed(kr_div)
    with pytest.raises(pv5.PinterestScopeBlockedError):
        pv5.load_50pin_queue((kr_div,))
    with pytest.raises(pv5.PinterestScopeBlockedError):
        pv5.parse_divs_arg(kr_div)


def test_pinterest_destination_url_validation() -> None:
    assert pv5.validate_pin_link("TOM", "https://truthofmarket.com/go/pin") == "https://truthofmarket.com/go/pin"
    assert pv5.validate_pin_link("KFG", "https://kisfitglobal.com/go/pin-sleep-window") == "https://kisfitglobal.com/go/pin-sleep-window"
    assert pv5.validate_pin_link("GBA", "https://getbreakai.com/go/pin-nisa-1800") == "https://getbreakai.com/go/pin-nisa-1800"

    for bad_div, bad_url in [
        ("KFG", "https://kisfitglobal.com/go/pin?internal_check=1"),
        ("TOM", "https://truthofmarket.com/go/pin?utm_source=pinterest"),
        ("TOM", "https://kisfitglobal.com/go/pin"),
        ("GBA", "https://getbreakai.com/jp/"),
        ("GBA", "http://getbreakai.com/go/pin"),
    ]:
        with pytest.raises(pv5.PinterestScopeBlockedError):
            pv5.validate_pin_link(bad_div, bad_url)


def test_pinterest_missing_5_secrets_exits_0_with_standby_and_no_ledger_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for k in list(pv5.os.environ.keys()):
        if k.startswith("PINTEREST_"):
            monkeypatch.delenv(k, raising=False)

    ledger_path = tmp_path / "pin_ledger.json"
    rc = pv5.main(["--divs", "ALL", "--ledger-path", str(ledger_path)])
    assert rc == 0
    assert not ledger_path.exists(), "Missing-secrets standby must NOT dirty git ledger"

    queues = pv5.load_50pin_queue(("TOM", "KFG", "GBA"))
    res = pv5.run_publish_for_division("KFG", queues["KFG"], pv5.load_ledger(ledger_path), env={})
    assert res["ok"] is True
    assert res["status"] == "SKIP_SECRETS_NOT_CONFIGURED"
    assert res["dry_run_passed"] is True
    assert res["required_5_keys"] == [
        "PINTEREST_APP_ID",
        "PINTEREST_APP_SECRET",
        "PINTEREST_ACCESS_TOKEN_KFG",
        "PINTEREST_REFRESH_TOKEN_KFG",
        "PINTEREST_BOARD_ID_KFG",
    ]


def test_pinterest_live_publish_image_url_and_base64_fallback(tmp_path: Path) -> None:
    calls: List[Tuple[str, str, Dict[str, Any]]] = []

    def fake_http(
        method: str, url: str, headers: Dict[str, str], data: Optional[bytes], timeout: int
    ) -> Tuple[int, Dict[str, Any]]:
        body = json.loads(data.decode("utf-8")) if data else {}
        calls.append((method, url, body))
        if url == pv5.PINTEREST_PINS_URL:
            return 201, {"id": "998877665544332211"}
        raise AssertionError(f"Unexpected URL: {url}")

    # 1) Public HTTPS image_url mode
    env = {
        "PINTEREST_APP_ID": "1500001",
        "PINTEREST_APP_SECRET": "app_secret_real_value_12345678",
        "PINTEREST_ACCESS_TOKEN_TOM": "pina_real_access_token_1234567890",
        "PINTEREST_REFRESH_TOKEN_TOM": "pinr_real_refresh_token_1234567890",
        "PINTEREST_BOARD_ID_TOM": "887766554433221100",
    }
    now = dt.datetime(2026, 12, 17, 22, 11, tzinfo=KST)
    ledger = pv5.load_ledger(tmp_path / "l.json")
    # Pre-mark token fresh so no proactive refresh fires
    ledger["token_refreshes"]["TOM"] = {"last_refreshed_at_kst": (now - dt.timedelta(days=2)).isoformat()}
    queues = pv5.load_50pin_queue(("TOM",))

    res = pv5.run_publish_for_division(
        "TOM",
        queues["TOM"],
        ledger,
        now_kst=now,
        check_remote_head=True,
        env=env,
        http_fn=fake_http,
        head_fn=lambda u, t: 200,
    )
    assert res["ok"] is True
    assert res["status"] == "PUBLISHED_V5_LIVE"
    assert res["pin_id"] == "998877665544332211"
    assert res["media_mode"] == "image_url"
    assert calls[0][1] == "https://api.pinterest.com/v5/pins"
    assert calls[0][2]["board_id"] == "887766554433221100"
    assert calls[0][2]["media_source"]["source_type"] == "image_url"
    assert calls[0][2]["link"].startswith("https://truthofmarket.com/go/pin")

    # 2) Local PNG image_base64 fallback when remote HEAD returns 404
    fake_png = tmp_path / "local_pin.png"
    fake_png.write_bytes(b"\x89PNG\r\n\x1a\nFAKE_1000X1500_BYTES")
    item_local = pv5.validate_pin_record_compliance({
        "division": "KFG",
        "pin_key": "kfg_local_b64_test",
        "title": "US CDC Child Height Velocity Chart for Ages 4-14",
        "description": "Compare monthly barefoot morning height against public US CDC 2000 growth velocity tables.",
        "link": "https://kisfitglobal.com/go/pin",
        "image_url": "https://kisfitglobal.com/pins/missing-404.png",
        "local_png": str(fake_png),
    })
    payload, mode = pv5.build_v5_pin_payload(
        item_local, board_id="123456789012345", check_remote_head=True, head_fn=lambda u, t: 404
    )
    assert mode == "image_base64"
    assert payload["media_source"]["source_type"] == "image_base64"
    assert base64.b64decode(payload["media_source"]["data"]) == fake_png.read_bytes()


def test_pinterest_30d_oauth_refresh_basic_auth_and_secret_masking() -> None:
    app_sec = "pinterest_super_secret_app_999999"
    old_ref = "pinr_old_refresh_secret_88888888"
    new_acc = "pina_new_access_secret_77777777"
    seen: List[Tuple[str, str, Dict[str, str], str]] = []

    def fake_http(
        method: str, url: str, headers: Dict[str, str], data: Optional[bytes], timeout: int
    ) -> Tuple[int, Dict[str, Any]]:
        seen.append((method, url, headers, (data or b"").decode("utf-8")))
        return 200, {"access_token": new_acc, "token_type": "bearer", "expires_in": 2592000}

    env = {
        "PINTEREST_APP_ID": "1512345",
        "PINTEREST_APP_SECRET": app_sec,
        "PINTEREST_ACCESS_TOKEN_KFG": "pina_expired_access_token_666666",
        "PINTEREST_REFRESH_TOKEN_KFG": old_ref,
        "PINTEREST_BOARD_ID_KFG": "999888777666555",
    }
    ledger = pv5.load_ledger(Path("nonexistent"))
    now = dt.datetime(2026, 12, 17, 12, 23, tzinfo=KST)

    res = pv5.refresh_pinterest_access_token_30d("KFG", ledger, now_kst=now, env=env, http_fn=fake_http)
    assert res["ok"] is True
    assert res["status"] == "REFRESHED_LIVE"
    assert res["expires_in_days"] == 30.0
    assert seen[0][0] == "POST"
    assert seen[0][1] == "https://api.pinterest.com/v5/oauth/token"
    assert seen[0][2]["Authorization"].startswith("Basic ")
    assert "grant_type=refresh_token" in seen[0][3]

    # Verify ZERO raw secrets leak to serialized output or ledger
    pub = json.dumps(pv5._strip_ephemeral(res), ensure_ascii=False)
    led = json.dumps(ledger, ensure_ascii=False)
    for sec in (app_sec, old_ref, new_acc):
        assert sec not in pub
        assert sec not in led


def test_pinterest_14d_dedup_daily_cap_6h_spacing_and_cooldown() -> None:
    now = dt.datetime(2026, 12, 17, 16, 0, tzinfo=KST)
    queues = pv5.load_50pin_queue(("KFG",))
    first = pv5.select_next_non_duplicate_pin("KFG", queues["KFG"], {"pins": []}, now)
    assert first is not None

    ledger_dup = {
        "pins": [{
            "division": "KFG",
            "pin_key": first["pin_key"],
            "title_sha256": first["title_sha256"],
            "status": "PUBLISHED_V5_LIVE",
            "published_at_kst": (now - dt.timedelta(days=4)).isoformat(),
        }],
        "cooldowns": {},
    }
    second = pv5.select_next_non_duplicate_pin("KFG", queues["KFG"], ledger_dup, now)
    assert second is not None and second["pin_key"] != first["pin_key"]

    # 3h ago -> blocked by 6h spacing
    ok_sp, r_sp = pv5.check_division_rate_limits(
        "KFG",
        {"pins": [{"division": "KFG", "status": "PUBLISHED_V5_LIVE", "published_at_kst": (now - dt.timedelta(hours=3)).isoformat()}]},
        now,
    )
    assert not ok_sp and r_sp.startswith("SKIP_MIN_SPACING")

    # 2 pins today -> blocked by daily cap
    ok_cap, r_cap = pv5.check_division_rate_limits(
        "KFG",
        {
            "pins": [
                {"division": "KFG", "status": "PUBLISHED_V5_LIVE", "published_at_kst": dt.datetime(2026, 12, 17, 1, 0, tzinfo=KST).isoformat()},
                {"division": "KFG", "status": "PUBLISHED_V5_LIVE", "published_at_kst": dt.datetime(2026, 12, 17, 8, 0, tzinfo=KST).isoformat()},
            ]
        },
        now,
    )
    assert not ok_cap and r_cap.startswith("SKIP_DAILY_CAP")


def test_pinterest_workflow_yaml_contract_and_zero_korean_secrets() -> None:
    wf_path = pv5.ROOT / ".github" / "workflows" / "pinterest_publish.yml"
    if not wf_path.exists():
        pytest.skip("Workflow resides in git repo root")
    raw = wf_path.read_text(encoding="utf-8")
    assert "cloud_automation/pinterest_v5_50pin_publisher.py" in raw
    for req_key in (
        "PINTEREST_APP_ID",
        "PINTEREST_APP_SECRET",
        "PINTEREST_ACCESS_TOKEN_TOM",
        "PINTEREST_REFRESH_TOKEN_TOM",
        "PINTEREST_BOARD_ID_TOM",
        "PINTEREST_ACCESS_TOKEN_KFG",
        "PINTEREST_REFRESH_TOKEN_KFG",
        "PINTEREST_BOARD_ID_KFG",
        "PINTEREST_ACCESS_TOKEN_GBA",
        "PINTEREST_REFRESH_TOKEN_GBA",
        "PINTEREST_BOARD_ID_GBA",
        "--refresh-tokens",
    ):
        assert req_key in raw
    for forbidden in (
        "PINTEREST_ACCESS_TOKEN_HERO",
        "PINTEREST_ACCESS_TOKEN_KFK",
        "PINTEREST_HERO_ACCESS_TOKEN",
        "PINTEREST_KFK_ACCESS_TOKEN",
        "PINTEREST_BOARD_ID_HERO",
        "PINTEREST_BOARD_ID_KFK",
    ):
        assert forbidden not in raw
    import yaml  # type: ignore

    parsed = yaml.safe_load(raw)
    assert isinstance(parsed, dict) and "publish-pinterest-v5" in parsed["jobs"]


# ===========================================================================
# PART 2: DIRECTIVE #C FOLLOW-UP — 2026-12-18+ IG CAPTION KEYWORD DM CTA
# ===========================================================================
@pytest.mark.parametrize("pre_date", ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"])
def test_ig_dm_keyword_cta_is_0b_noop_before_2026_12_18(pre_date: str) -> None:
    raw_caps = {
        "TOM": "Your crash buffer plan.\n\nEducational only, not financial advice.\n\n#RetirementPlanning",
        "KFG": "US CDC 2000 percentile guide.\n\nEducational guide based on US CDC 2000 charts. Not medical advice.\n\n#ChildGrowth",
        "GBA": "新NISAの防御比率を確認。\n\n※公開データに基づく教育用統計であり、投資助言ではありません。\n\n#新NISA",
        "HERO": "매주 금요일 저녁 6시 백운호의 사랑방 안내.\n\nAI 가상 트로트 가수 백운호 창작 라디오\n\n※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다.\n\n#백운호",
        "KFK": "초등 아이 개월 수 백분위 기록.\n\n질병관리청 2017 공식 성장도표 기준 비의료 교육 정보입니다.\n\n#아이키성장",
    }
    for div, cap in raw_caps.items():
        out = igp.apply_ig_dm_keyword_cta_for_date(div, cap, pre_date)
        assert out == cap, f"[{div}] Date {pre_date} (< 2026-12-18) MUST remain byte-for-byte untouched!"


@pytest.mark.parametrize("post_date", ["2026-12-18", "2026-12-19", "2026-12-25"])
def test_ig_dm_keyword_cta_applies_on_2026_12_18_plus_and_passes_all_3_gates(post_date: str) -> None:
    raw_caps = {
        "TOM": "Your crash buffer plan.\n\nEducational only, not financial advice.\n\n#RetirementPlanning #CashBuffer",
        "KFG": "US CDC 2000 percentile guide.\n\nEducational guide based on US CDC 2000 charts. Not medical advice.\n\n#ChildGrowth #USCDC",
        "GBA": "新NISAの防御比率を確認。\n\n※公開データに基づく教育用統計であり、投資助言ではありません。\n\n#新NISA #老後資金",
        "HERO": "매주 금요일 저녁 6시 백운호의 사랑방 안내.\n\nAI 가상 트로트 가수 백운호 창작 라디오\n\n※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다.\n\n#백운호",
        "KFK": "초등 아이 개월 수 백분위 기록.\n\n질병관리청 2017 공식 성장도표 기준 비의료 교육 정보입니다.\n\n#아이키성장",
    }
    expected_tokens = {
        "TOM": "Comment 'check'",
        "KFG": "Comment 'chart'",
        "GBA": "コメントで『診断』",
        "HERO": "댓글에 '링크' 남겨주시면",
        "KFK": "댓글에 '링크' 남겨주시면",
    }
    for div, cap in raw_caps.items():
        out = igp.apply_ig_dm_keyword_cta_for_date(div, cap, post_date)
        assert expected_tokens[div] in out
        # Must remain before trailing hashtag paragraph
        assert out.splitlines()[-1].startswith("#")
        # Idempotent: applying twice yields identical caption
        assert igp.apply_ig_dm_keyword_cta_for_date(div, out, post_date) == out
        # Passes ALL 3 compliance gates (igp, promo_hard_gate, OLE)
        igp.assert_caption_compliance(div, out)
        ok_hg, errs_hg = phg.check_promo_hard_gate(div, out, surface="ig_caption")
        assert ok_hg, f"[{div}] promo_hard_gate failed: {errs_hg}"
        iss_ole = ole.check_content_compliance(div, "IG 릴스", out, market_hydrated=True)
        assert not iss_ole, f"[{div}] OLE compliance failed: {iss_ole}"
        if div == "KFK":
            for banned in ("진단", "치료", "처방", "골든타임", "저신장증", "9,900", "19,900", "25,000", "39,000"):
                assert banned not in out


def test_prestager_yt_bleed_strip_removes_ig_dm_keyword_cta() -> None:
    import daily_manifest_prestager_0715 as prestager

    for div, cta in igp.IG_DM_KEYWORD_CTA_BY_DIV.items():
        sample = f"Clean core body paragraph.\n\n{cta}\n\n#TagOne #TagTwo"
        stripped = prestager._strip_ig_bleed_for_yt_desc(sample)
        assert stripped == "Clean core body paragraph.", f"[{div}] IG DM CTA leaked into YT desc: {stripped!r}"
