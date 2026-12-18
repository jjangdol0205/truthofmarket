#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression test suite for `cloud_automation/threads_official_publisher.py`
and `.github/workflows/threads_publish.yml`.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

_CLOUD_DIR = Path(__file__).resolve().parent
if str(_CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(_CLOUD_DIR))

import threads_official_publisher as top  # noqa: E402


KST = top.KST


# ---------------------------------------------------------------------------
# 1. Evergreen Pool Completeness & Zero-Violation Compliance Audit
# ---------------------------------------------------------------------------
def test_kfk_evergreen_pool_has_20_unique_compliant_items() -> None:
    pool = top.EVERGREEN_THREADS_POOLS["KFK"]
    assert len(pool) >= 20, "KFK pool must cover >= 14 days without exhaustion"
    ids = [it["post_id"] for it in pool]
    hashes = [top.normalize_body_hash(it["text"]) for it in pool]
    assert len(set(ids)) == len(pool), "Duplicate post_id in KFK pool"
    assert len(set(hashes)) == len(pool), "Duplicate body hash in KFK pool"

    for it in pool:
        link = top.build_target_link("KFK", it)
        assert link == "https://kidsfit.co.kr/go/threads"
        # Attachment mode check
        top.validate_threads_post_compliance(
            "KFK",
            it["text"],
            link_attachment=link,
            media_type="TEXT",
        )
        # First-reply mode check
        top.validate_threads_post_compliance(
            "KFK",
            it["text"],
            first_reply_text=it["first_reply_text"],
            media_type="TEXT",
        )


def test_all_5_divisions_evergreen_pools_pass_compliance() -> None:
    for div in top.DIV_ORDER:
        pool = top.EVERGREEN_THREADS_POOLS[div]
        assert len(pool) >= 1
        for it in pool:
            link = top.build_target_link(div, it)
            top.validate_threads_post_compliance(div, it["text"], link_attachment=link, media_type="TEXT")
            top.validate_threads_post_compliance(
                div, it["text"], first_reply_text=it["first_reply_text"], media_type="TEXT"
            )


# ---------------------------------------------------------------------------
# 2. KFK Fail-Closed Guardrails (Medical / Affiliate / #70 Price / Domain)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad_snippet",
    [
        "우리 아이 성장 진단 받아보세요",
        "병원에서 키 치료 시작했어요",
        "성장 호르몬 처방 후기입니다",
        "성장 골든타임 놓치지 마세요",
        "저신장증 예방 체크리스트",
        "성장장애가 걱정된다면 확인",
        "최저가 공동구매 진행 중",
        "오늘만 특가 할인율 안내",
        "쿠팡 로켓배송으로 주문했어요",
        "네이버페이 적립 제휴 링크",
        "아이허브 영양제 추천 목록",
        "단건 리포트 9,900원에 확인하세요",
        "6개월 트래커 19,900원 안내",
        "크몽 25,000원 패키지 오픈",
        "연간 패스 39,000원 안내",
        "무료 아닌 1500원 참고자료",
    ],
)
def test_kfk_fail_closed_blocks_banned_terms_and_prices(bad_snippet: str) -> None:
    txt = f"{bad_snippet}\n\n(질병관리청 2017 기준 비의료 참고)"
    with pytest.raises(top.ThreadsComplianceError):
        top.validate_threads_post_compliance("KFK", txt)


def test_kfk_requires_kdca_and_non_medical_markers() -> None:
    with pytest.raises(top.ThreadsComplianceError):
        top.validate_threads_post_compliance("KFK", "초등 아이 키 성장 습관을 꾸준히 기록해 보세요.")
    with pytest.raises(top.ThreadsComplianceError):
        top.validate_threads_post_compliance("KFK", "질병관리청 2017 성장도표를 참고해 기록해 보세요.")


def test_kfk_blocks_external_or_affiliate_domains() -> None:
    valid_text = "초등 아이 키 백분위를 기록해 두세요. (질병관리청 2017 기준 비의료 참고)"
    with pytest.raises(top.ThreadsComplianceError):
        top.validate_threads_post_compliance("KFK", valid_text, link_attachment="https://coupang.com/vp/123")
    with pytest.raises(top.ThreadsComplianceError):
        top.validate_threads_post_compliance(
            "KFK", valid_text, first_reply_text="참고 https://evil-affiliate.example/deal"
        )


def test_image_post_rejects_link_attachment_per_meta_spec() -> None:
    valid_text = "초등 아이 키 백분위를 기록해 두세요. (질병관리청 2017 기준 비의료 참고)"
    with pytest.raises(top.ThreadsComplianceError):
        top.validate_threads_post_compliance(
            "KFK",
            valid_text,
            link_attachment="https://kidsfit.co.kr/go/threads",
            media_type="IMAGE",
            image_url="https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/sample.png",
        )
    # IMAGE without link_attachment passes
    top.validate_threads_post_compliance(
        "KFK",
        valid_text,
        media_type="IMAGE",
        image_url="https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/sample.png",
    )


def test_length_over_500_chars_rejected() -> None:
    too_long = ("초등 성장 기록 " * 80) + "질병관리청 비의료"
    assert len(too_long) > 500
    with pytest.raises(top.ThreadsComplianceError):
        top.validate_threads_post_compliance("KFK", too_long)


# ---------------------------------------------------------------------------
# 3. Multi-Account Credential Resolution & Isolation + Missing Secrets Exit 0
# ---------------------------------------------------------------------------
def test_missing_secrets_exits_0_with_skip_status_and_dry_run_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for k in list(top.os.environ.keys()):
        if k.startswith("THREADS_"):
            monkeypatch.delenv(k, raising=False)

    ledger_path = tmp_path / "threads_ledger.json"
    rc = top.main(["--divisions", "KFK", "--ledger-path", str(ledger_path)])
    assert rc == 0
    # Missing secrets standby must NOT dirty the git ledger
    assert not ledger_path.exists()

    ledger = top.load_ledger(ledger_path)
    res = top.run_publish_for_division("KFK", ledger, env={})
    assert res["ok"] is True
    assert res["status"] == "SKIP_SECRETS_NOT_CONFIGURED"
    assert res["dry_run_passed"] is True
    assert res["compliance_passed"] is True
    assert res["required_secrets"] == ["THREADS_ACCESS_TOKEN_KFK", "THREADS_USER_ID_KFK"]


def test_fallback_token_isolated_to_kfk_only() -> None:
    env = {
        "THREADS_ACCESS_TOKEN": "THAA_REALISTIC_FALLBACK_SAMPLE_TOKEN_1234567890",
        "THREADS_USER_ID": "26412345678901234",
    }
    kfk_creds = top.resolve_threads_credentials("KFK", env=env)
    tom_creds = top.resolve_threads_credentials("TOM", env=env)
    assert kfk_creds["configured"] is True
    assert kfk_creds["token_source"] == "THREADS_ACCESS_TOKEN"
    assert tom_creds["configured"] is False, "TOM must NEVER inherit KFK global fallback credentials"


def test_dummy_placeholder_secrets_rejected_safely() -> None:
    env = {
        "THREADS_ACCESS_TOKEN_KFK": "your_threads_token_placeholder_12345",
        "THREADS_USER_ID_KFK": "123456789012345",
    }
    creds = top.resolve_threads_credentials("KFK", env=env)
    assert creds["configured"] is False
    assert creds["token_reason"] == "dummy_placeholder"


# ---------------------------------------------------------------------------
# 4. 14-Day Dedup, 8-Hour Gap, Daily Cap (2/day), & 12h OAuth Cooldown
# ---------------------------------------------------------------------------
def test_14_day_dedup_skips_recently_published_posts() -> None:
    now = dt.datetime(2026, 12, 17, 9, 0, tzinfo=KST)
    first_item = top.select_next_non_duplicate_post("KFK", top.load_ledger(Path("nonexistent")), now, slot="morning")
    assert first_item is not None

    ledger = {
        "published": [
            {
                "division": "KFK",
                "post_id": first_item["post_id"],
                "body_sha256": top.normalize_body_hash(first_item["text"]),
                "status": "PUBLISHED_LIVE",
                "published_at_kst": (now - dt.timedelta(days=5)).isoformat(),
            }
        ],
        "oauth_errors": {},
        "token_refreshes": {},
    }
    second_item = top.select_next_non_duplicate_post("KFK", ledger, now, slot="morning")
    assert second_item is not None
    assert second_item["post_id"] != first_item["post_id"]

    # After 15 days (> 14d), original post is eligible again
    ledger["published"][0]["published_at_kst"] = (now - dt.timedelta(days=15)).isoformat()
    re_eligible = top.select_next_non_duplicate_post("KFK", ledger, now, slot="morning")
    assert re_eligible is not None
    assert re_eligible["post_id"] == first_item["post_id"]


def test_8h_same_account_gap_and_2_per_day_cap_and_oauth_cooldown() -> None:
    now = dt.datetime(2026, 12, 17, 15, 0, tzinfo=KST)
    # 5 hours ago -> blocked by 8h gap
    ledger_gap = {
        "published": [
            {"division": "KFK", "status": "PUBLISHED_LIVE", "published_at_kst": (now - dt.timedelta(hours=5)).isoformat()}
        ],
        "oauth_errors": {},
    }
    ok, reason = top.check_account_rate_limits("KFK", ledger_gap, now)
    assert not ok and reason.startswith("SKIP_RATE_LIMIT_8H")

    # 9 hours ago, 1 post today -> allowed
    ledger_ok = {
        "published": [
            {"division": "KFK", "status": "PUBLISHED_LIVE", "published_at_kst": (now - dt.timedelta(hours=9)).isoformat()}
        ],
        "oauth_errors": {},
    }
    ok2, reason2 = top.check_account_rate_limits("KFK", ledger_ok, now)
    assert ok2 and reason2 == "OK"

    # 2 posts already today (00:30 and 09:00) -> blocked by daily cap
    ledger_cap = {
        "published": [
            {"division": "KFK", "status": "PUBLISHED_LIVE", "published_at_kst": dt.datetime(2026, 12, 17, 0, 30, tzinfo=KST).isoformat()},
            {"division": "KFK", "status": "PUBLISHED_LIVE", "published_at_kst": dt.datetime(2026, 12, 17, 9, 0, tzinfo=KST).isoformat()},
        ],
        "oauth_errors": {},
    }
    ok3, reason3 = top.check_account_rate_limits("KFK", ledger_cap, dt.datetime(2026, 12, 17, 20, 0, tzinfo=KST))
    assert not ok3 and reason3.startswith("SKIP_DAILY_CAP")

    # OAuth error 3 hours ago -> blocked by 12h cooldown
    ledger_oauth = {
        "published": [],
        "oauth_errors": {"KFK": {"timestamp_kst": (now - dt.timedelta(hours=3)).isoformat()}},
    }
    ok4, reason4 = top.check_account_rate_limits("KFK", ledger_oauth, now)
    assert not ok4 and reason4.startswith("SKIP_OAUTH_COOLDOWN")


# ---------------------------------------------------------------------------
# 5. Official 2-Step Publish + Optional Own First Reply + Policy Host Lock
# ---------------------------------------------------------------------------
def test_live_publish_2step_with_link_attachment_mocked() -> None:
    calls: List[Tuple[str, str, Dict[str, Any]]] = []

    def fake_http(method: str, url: str, params: Dict[str, Any], timeout: int) -> Tuple[int, Dict[str, Any]]:
        calls.append((method, url, dict(params)))
        if method == "POST" and url.endswith("/threads"):
            return 200, {"id": "17840000000000001"}
        if method == "GET" and url.endswith("/17840000000000001"):
            return 200, {"status": "FINISHED"}
        if method == "POST" and url.endswith("/threads_publish"):
            return 200, {"id": "17990000000000099"}
        raise AssertionError(f"Unexpected call: {method} {url}")

    env = {
        "THREADS_ACCESS_TOKEN_KFK": "THAA_VALID_PRODUCTION_LIKE_SECRET_9876543210",
        "THREADS_USER_ID_KFK": "26499999999999999",
        "THREADS_ENABLE_FIRST_REPLY_LINK": "false",
    }
    ledger = top.load_ledger(Path("nonexistent"))
    now = dt.datetime(2026, 12, 17, 8, 19, tzinfo=KST)

    res = top.run_publish_for_division(
        "KFK", ledger, now_kst=now, env=env, http_fn=fake_http, sleep_fn=lambda _: None
    )
    assert res["ok"] is True
    assert res["status"] == "PUBLISHED_LIVE"
    assert res["threads_post_id"] == "17990000000000099"
    assert res["first_reply_enabled"] is False
    assert res["link_attachment"] == "https://kidsfit.co.kr/go/threads"
    assert len(calls) == 3
    assert calls[0][1] == "https://graph.threads.net/v1.0/26499999999999999/threads"
    assert calls[0][2]["media_type"] == "TEXT"
    assert calls[0][2]["link_attachment"] == "https://kidsfit.co.kr/go/threads"
    assert "reply_to_id" not in calls[0][2]
    assert calls[2][1] == "https://graph.threads.net/v1.0/26499999999999999/threads_publish"
    assert calls[2][2]["creation_id"] == "17840000000000001"
    assert len(ledger["published"]) == 1


def test_live_publish_with_own_first_reply_toggle_mocked() -> None:
    calls: List[Tuple[str, str, Dict[str, Any]]] = []
    cid_seq = iter(["17840000000000011", "17840000000000022"])
    pid_seq = iter(["17990000000000111", "17990000000000222"])

    def fake_http(method: str, url: str, params: Dict[str, Any], timeout: int) -> Tuple[int, Dict[str, Any]]:
        calls.append((method, url, dict(params)))
        if method == "POST" and url.endswith("/threads"):
            return 200, {"id": next(cid_seq)}
        if method == "GET":
            return 200, {"status": "FINISHED"}
        if method == "POST" and url.endswith("/threads_publish"):
            return 200, {"id": next(pid_seq)}
        raise AssertionError(f"Unexpected call: {method} {url}")

    env = {
        "THREADS_ACCESS_TOKEN_KFK": "THAA_VALID_PRODUCTION_LIKE_SECRET_9876543210",
        "THREADS_USER_ID_KFK": "26499999999999999",
        "THREADS_ENABLE_FIRST_REPLY_LINK": "true",
    }
    ledger = top.load_ledger(Path("nonexistent"))
    now = dt.datetime(2026, 12, 17, 19, 19, tzinfo=KST)

    res = top.run_publish_for_division(
        "KFK", ledger, now_kst=now, env=env, http_fn=fake_http, sleep_fn=lambda _: None
    )
    assert res["ok"] is True
    assert res["status"] == "PUBLISHED_LIVE"
    assert res["link_mode"] == "first_reply"
    assert res["link_attachment"] is None
    assert res["first_reply_enabled"] is True
    assert res["first_reply_result"]["ok"] is True
    assert res["first_reply_result"]["threads_post_id"] == "17990000000000222"
    # Verify main post has no link_attachment and reply strictly targets our own post_id!
    assert "link_attachment" not in calls[0][2]
    assert calls[3][2]["reply_to_id"] == "17990000000000111"
    assert "kidsfit.co.kr/go/threads" in calls[3][2]["text"]


def test_http_layer_blocks_non_official_threads_host() -> None:
    with pytest.raises(top.ThreadsPolicyError):
        top.default_threads_http("GET", "https://evil.example.com/v1.0/me", {})


# ---------------------------------------------------------------------------
# 6. 60-Day Long-Lived Token Refresh (`th_refresh_token`) & Zero Token Leaks
# ---------------------------------------------------------------------------
def test_token_refresh_60d_and_secret_masking() -> None:
    raw_old = "THAA_OLD_SECRET_TOKEN_SHOULD_NEVER_APPEAR_999999"
    raw_new = "THAA_NEW_SECRET_TOKEN_SHOULD_NEVER_APPEAR_888888"
    called: List[Tuple[str, str, Dict[str, Any]]] = []

    def fake_http(method: str, url: str, params: Dict[str, Any], timeout: int) -> Tuple[int, Dict[str, Any]]:
        called.append((method, url, dict(params)))
        return 200, {"access_token": raw_new, "token_type": "bearer", "expires_in": 5184000}

    env = {
        "THREADS_ACCESS_TOKEN_KFK": raw_old,
        "THREADS_USER_ID_KFK": "26499999999999999",
    }
    ledger = top.load_ledger(Path("nonexistent"))
    now = dt.datetime(2026, 12, 17, 11, 17, tzinfo=KST)

    res = top.refresh_threads_long_lived_token("KFK", ledger, now_kst=now, env=env, http_fn=fake_http)
    assert res["ok"] is True
    assert res["status"] == "REFRESHED_LIVE"
    assert res["expires_in_days"] == 60.0
    assert called[0][0] == "GET"
    assert called[0][1] == "https://graph.threads.net/refresh_access_token"
    assert called[0][2]["grant_type"] == "th_refresh_token"

    # Public serialized output & ledger MUST NEVER contain raw old or new tokens
    public_json = json.dumps(top._strip_ephemeral(res), ensure_ascii=False)
    ledger_json = json.dumps(ledger, ensure_ascii=False)
    assert raw_old not in public_json and raw_new not in public_json
    assert raw_old not in ledger_json and raw_new not in ledger_json

    # Fresh token (< 40d) skips refresh without force
    res2 = top.refresh_threads_long_lived_token(
        "KFK", ledger, now_kst=now + dt.timedelta(days=10), env=env, http_fn=fake_http
    )
    assert res2["ok"] is True
    assert res2["status"] == "SKIP_TOKEN_FRESH"


def test_token_refresh_missing_secrets_exits_0() -> None:
    ledger = top.load_ledger(Path("nonexistent"))
    res = top.refresh_threads_long_lived_token("KFK", ledger, env={})
    assert res["ok"] is True
    assert res["status"] == "SKIP_SECRETS_NOT_CONFIGURED"


def test_workflow_yaml_contract_when_present() -> None:
    wf_path = top.ROOT / ".github" / "workflows" / "threads_publish.yml"
    if not wf_path.exists():
        pytest.skip("Workflow file only resides in git repo root")
    raw = wf_path.read_text(encoding="utf-8")
    assert "cloud_automation/threads_official_publisher.py" in raw
    assert "THREADS_ACCESS_TOKEN_KFK" in raw
    assert "THREADS_USER_ID_KFK" in raw
    assert "THREADS_ENABLE_FIRST_REPLY_LINK" in raw
    assert "--refresh-tokens" in raw
    for div in ("TOM", "KFG", "GBA", "HERO"):
        assert f"THREADS_ACCESS_TOKEN_{div}" in raw
        assert f"THREADS_USER_ID_{div}" in raw
    try:
        import yaml  # type: ignore

        parsed = yaml.safe_load(raw)
        assert isinstance(parsed, dict)
        assert "jobs" in parsed and "threads-official" in parsed["jobs"]
        on_cfg = parsed.get("on") if "on" in parsed else parsed.get(True)
        assert isinstance(on_cfg, dict)
        assert "schedule" not in on_cfg, "GHA schedule crons must stay disabled (local Task Scheduler is SSOT)"
        assert "workflow_dispatch" in on_cfg
        inputs = on_cfg["workflow_dispatch"]["inputs"]
        assert inputs["link_mode"]["default"] == "first_reply"
        assert inputs["enable_first_reply_link"]["default"] == "true"
    except ImportError:
        pass


def test_threads_publish_retries_on_code24_4279009_and_succeeds() -> None:
    media_not_found_body = {
        "error": {
            "message": "The requested resource does not exist",
            "code": 24,
            "type": "OAuthException",
            "error_subcode": 4279009,
            "is_transient": False,
            "error_user_msg": "The media with id 17908407204655574 cannot be found.",
            "error_user_title": "Media Not Found",
        }
    }
    publish_calls = 0
    sleeps: List[float] = []

    def fake_http(method: str, url: str, params: Dict[str, Any], timeout: int) -> Tuple[int, Dict[str, Any]]:
        nonlocal publish_calls
        if method == "POST" and url.endswith("/threads"):
            return 200, {"id": "17908407204655574"}
        if method == "GET":
            return 200, {"status": "FINISHED"}
        if method == "POST" and url.endswith("/threads_publish"):
            publish_calls += 1
            if publish_calls <= 2:
                return 400, media_not_found_body
            return 200, {"id": "17990000000000777"}
        raise AssertionError(f"Unexpected call: {method} {url}")

    env = {
        "THREADS_ACCESS_TOKEN_KFK": "THAA_VALID_PRODUCTION_LIKE_SECRET_9876543210",
        "THREADS_USER_ID_KFK": "30012694631649472",
        "THREADS_ENABLE_FIRST_REPLY_LINK": "false",
    }
    ledger = top.load_ledger(Path("nonexistent"))
    now = dt.datetime(2026, 12, 19, 8, 30, tzinfo=KST)

    res = top.run_publish_for_division(
        "KFK",
        ledger,
        now_kst=now,
        env=env,
        http_fn=fake_http,
        sleep_fn=lambda sec: sleeps.append(sec),
    )
    assert res["ok"] is True
    assert res["status"] == "PUBLISHED_LIVE"
    assert res["threads_post_id"] == "17990000000000777"
    assert publish_calls == 3
    assert sleeps == [5.0, 10.0]
    assert ledger.get("oauth_errors", {}) == {}


def test_threads_publish_code24_4279009_exhausted_does_not_trigger_12h_oauth_cooldown() -> None:
    media_not_found_body = {
        "error": {
            "message": "The requested resource does not exist",
            "code": 24,
            "type": "OAuthException",
            "error_subcode": 4279009,
            "error_user_msg": "The media with id 17908407204655574 cannot be found.",
            "error_user_title": "Media Not Found",
        }
    }
    publish_calls = 0
    sleeps: List[float] = []

    def fake_http(method: str, url: str, params: Dict[str, Any], timeout: int) -> Tuple[int, Dict[str, Any]]:
        nonlocal publish_calls
        if method == "POST" and url.endswith("/threads"):
            return 200, {"id": "17908407204655574"}
        if method == "GET":
            return 200, {"status": "FINISHED"}
        if method == "POST" and url.endswith("/threads_publish"):
            publish_calls += 1
            return 400, media_not_found_body
        raise AssertionError(f"Unexpected call: {method} {url}")

    env = {
        "THREADS_ACCESS_TOKEN_KFK": "THAA_VALID_PRODUCTION_LIKE_SECRET_9876543210",
        "THREADS_USER_ID_KFK": "30012694631649472",
        "THREADS_ENABLE_FIRST_REPLY_LINK": "false",
    }
    ledger = top.load_ledger(Path("nonexistent"))
    now = dt.datetime(2026, 12, 19, 8, 30, tzinfo=KST)

    res = top.run_publish_for_division(
        "KFK",
        ledger,
        now_kst=now,
        env=env,
        http_fn=fake_http,
        sleep_fn=lambda sec: sleeps.append(sec),
    )
    assert res["ok"] is False
    assert res["status"] == "PUBLISH_FAILED"
    assert publish_calls == 4
    assert sleeps == [5.0, 10.0, 15.0]
    assert res["error"]["is_media_not_found"] is True
    assert res["error"]["is_oauth_error"] is False
    assert res["ledger_mutated"] is False
    assert "KFK" not in (ledger.get("oauth_errors") or {})


def test_threads_publish_real_oauth_code190_fails_fast_and_sets_12h_cooldown() -> None:
    auth_err_body = {
        "error": {
            "message": "Error validating access token: Session has expired.",
            "type": "OAuthException",
            "code": 190,
            "error_subcode": 463,
        }
    }
    publish_calls = 0
    sleeps: List[float] = []

    def fake_http(method: str, url: str, params: Dict[str, Any], timeout: int) -> Tuple[int, Dict[str, Any]]:
        nonlocal publish_calls
        if method == "POST" and url.endswith("/threads"):
            return 200, {"id": "17908407204655579"}
        if method == "GET":
            return 200, {"status": "FINISHED"}
        if method == "POST" and url.endswith("/threads_publish"):
            publish_calls += 1
            return 400, auth_err_body
        raise AssertionError(f"Unexpected call: {method} {url}")

    env = {
        "THREADS_ACCESS_TOKEN_KFK": "THAA_VALID_PRODUCTION_LIKE_SECRET_9876543210",
        "THREADS_USER_ID_KFK": "30012694631649472",
        "THREADS_ENABLE_FIRST_REPLY_LINK": "false",
    }
    ledger = top.load_ledger(Path("nonexistent"))
    now = dt.datetime(2026, 12, 19, 8, 30, tzinfo=KST)

    res = top.run_publish_for_division(
        "KFK",
        ledger,
        now_kst=now,
        env=env,
        http_fn=fake_http,
        sleep_fn=lambda sec: sleeps.append(sec),
    )
    assert res["ok"] is False
    assert res["status"] == "PUBLISH_FAILED"
    assert publish_calls == 1
    assert sleeps == []
    assert res["error"]["is_oauth_error"] is True
    assert res["error"]["is_media_not_found"] is False
    assert res["ledger_mutated"] is True
    assert "KFK" in ledger["oauth_errors"]


