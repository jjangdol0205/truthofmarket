#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for Bluesky + X Dual Auth (OAuth 1.0a + OAuth 2.0 with encrypted D1 rotation)."""
from __future__ import annotations

import io
import json
import sys
import urllib.error
from pathlib import Path
from unittest.mock import patch

import pytest

CLOUD_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(CLOUD_DIR))
import bluesky_x_official_publisher as pub  # noqa: E402


class _FakeResp:
    def __init__(self, payload: dict, status: int = 200):
        self._raw = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_excluded_ko_divisions_hard_blocked() -> None:
    for div in ("HERO", "KFK"):
        with pytest.raises(ValueError):
            pub.build_social_post_spec(div, "x", date_str="2026-12-01")
        assert pub.fetch_d1_oauth2_refresh_token(div) is None
        ok, _ = pub.store_d1_oauth2_refresh_token(div, "dummy_rt")
        assert ok is False


def test_x_zero_budget_hold_default_skips_with_zero_http_calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("X_PAID_API_ENABLED", raising=False)
    monkeypatch.setenv("X_OAUTH2_CLIENT_ID_GBA", "cid_gba")
    monkeypatch.setenv("X_OAUTH2_CLIENT_SECRET_GBA", "csec_gba")
    monkeypatch.setenv("X_OAUTH2_REFRESH_TOKEN_GBA", "rt_gba")

    spec = pub.build_social_post_spec("GBA", "x", date_str="2026-12-03")
    with patch("urllib.request.urlopen", side_effect=AssertionError("MUST NOT call X API when X_PAID_API_ENABLED=false!")):
        res = pub.publish_x_post(spec, dry_run=False, ledger_path=tmp_path / "ledger.json")
    assert res["ok"] is True
    assert res["status"] == "skipped_zero_budget_until_revenue"
    assert res["estimated_cost_usd"] == 0.0


def test_x_oauth1a_tom_priority_zero_regression(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("X_PAID_API_ENABLED", "true")
    monkeypatch.setenv("X_API_KEY_TOM", "k1")
    monkeypatch.setenv("X_API_SECRET_TOM", "s1")
    monkeypatch.setenv("X_ACCESS_TOKEN_TOM", "t1")
    monkeypatch.setenv("X_ACCESS_SECRET_TOM", "ts1")
    monkeypatch.setenv("X_OAUTH2_CLIENT_ID_TOM", "ignored_cid")
    monkeypatch.setenv("X_OAUTH2_CLIENT_SECRET_TOM", "ignored_csec")

    calls = []

    def fake_urlopen(req, timeout=20):
        calls.append((req.full_url, req.get_header("Authorization")))
        return _FakeResp({"data": {"id": "19990001"}})

    spec = pub.build_social_post_spec("TOM", "x", date_str="2026-12-01")
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = pub.publish_x_post(spec, dry_run=False, ledger_path=tmp_path / "ledger.json")

    assert res["ok"] is True
    assert res["auth_mode"] == "oauth1a"
    assert res["tweet_id"] == "19990001"
    assert len(calls) == 1
    assert calls[0][0] == pub.X_API_V2_TWEETS_URL
    assert calls[0][1].startswith("OAuth ")


def test_x_oauth2_gba_d1_fetch_rotate_and_publish(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("X_PAID_API_ENABLED", "true")
    for k in ("X_API_KEY", "X_API_SECRET", "X_API_KEY_GBA", "X_API_SECRET_GBA", "X_ACCESS_TOKEN_GBA", "X_ACCESS_SECRET_GBA"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("WATCHDOG_ADMIN_TOKEN", "adm_secret_123")
    monkeypatch.setenv("X_OAUTH2_CLIENT_ID_GBA", "cid_gba")
    monkeypatch.setenv("X_OAUTH2_CLIENT_SECRET_GBA", "csec_gba")
    monkeypatch.setenv("X_OAUTH2_REFRESH_TOKEN_GBA", "env_fallback_rt")

    events = []

    def fake_urlopen(req, timeout=20):
        url = req.full_url
        method = req.get_method()
        auth = req.get_header("Authorization")
        events.append((method, url, auth))
        if method == "GET" and url.startswith(pub.HQ_OAUTH_VAULT_URL):
            assert auth == "Bearer adm_secret_123"
            return _FakeResp({"ok": True, "has_token": True, "refresh_token": "d1_rt_v1", "rotation_count": 1})
        if method == "POST" and url == pub.X_OAUTH2_TOKEN_URL:
            assert auth.startswith("Basic ")
            body = req.data.decode("utf-8")
            assert "refresh_token=d1_rt_v1" in body
            return _FakeResp({"access_token": "fresh_bearer_abc", "refresh_token": "rotated_rt_v2"})
        if method == "POST" and url == pub.HQ_OAUTH_VAULT_URL:
            payload = json.loads(req.data.decode("utf-8"))
            assert payload["div_code"] == "GBA"
            assert payload["refresh_token"] == "rotated_rt_v2"
            return _FakeResp({"ok": True, "stored": True, "encrypted_at_rest": True, "rotation_count": 2})
        if method == "POST" and url == pub.X_API_V2_TWEETS_URL:
            assert auth == "Bearer fresh_bearer_abc"
            return _FakeResp({"data": {"id": "20000002"}})
        raise AssertionError(f"Unexpected call: {method} {url}")

    spec = pub.build_social_post_spec("GBA", "x", date_str="2026-12-01")
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = pub.publish_x_post(spec, dry_run=False, ledger_path=tmp_path / "ledger.json")

    assert res["ok"] is True
    assert res["auth_mode"] == "oauth2_bearer"
    assert res["tweet_id"] == "20000002"
    assert res["rotation_status"] == "stored_rotation_2"
    # Verify exact sequence: D1 GET -> X OAuth2 refresh -> D1 POST store -> X Tweet POST
    assert [e[0] + ":" + e[1].split("?")[0] for e in events] == [
        f"GET:{pub.HQ_OAUTH_VAULT_URL}",
        f"POST:{pub.X_OAUTH2_TOKEN_URL}",
        f"POST:{pub.HQ_OAUTH_VAULT_URL}",
        f"POST:{pub.X_API_V2_TWEETS_URL}",
    ]


def test_x_oauth2_preserves_rotated_token_even_when_tweet_returns_429(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("X_PAID_API_ENABLED", "true")
    for k in ("X_API_KEY", "X_API_SECRET", "X_API_KEY_KFG", "X_API_SECRET_KFG", "X_ACCESS_TOKEN_KFG", "X_ACCESS_SECRET_KFG"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("WATCHDOG_ADMIN_TOKEN", "adm_secret_123")
    monkeypatch.setenv("X_OAUTH2_CLIENT_ID_KFG", "cid_kfg")
    monkeypatch.setenv("X_OAUTH2_CLIENT_SECRET_KFG", "csec_kfg")
    monkeypatch.setenv("X_OAUTH2_REFRESH_TOKEN_KFG", "seed_rt_kfg")

    stored_tokens = []

    def fake_urlopen(req, timeout=20):
        url = req.full_url
        method = req.get_method()
        if method == "GET" and url.startswith(pub.HQ_OAUTH_VAULT_URL):
            return _FakeResp({"ok": True, "has_token": False, "refresh_token": None, "rotation_count": 0})
        if method == "POST" and url == pub.X_OAUTH2_TOKEN_URL:
            return _FakeResp({"access_token": "bearer_kfg", "refresh_token": "rotated_kfg_v2"})
        if method == "POST" and url == pub.HQ_OAUTH_VAULT_URL:
            stored_tokens.append(json.loads(req.data.decode("utf-8"))["refresh_token"])
            return _FakeResp({"ok": True, "stored": True, "rotation_count": 1})
        if method == "POST" and url == pub.X_API_V2_TWEETS_URL:
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, io.BytesIO(b'{"detail":"rate limited"}'))
        raise AssertionError(f"Unexpected call: {method} {url}")

    spec = pub.build_social_post_spec("KFG", "x", date_str="2026-12-01")
    ledger_p = tmp_path / "ledger.json"
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = pub.publish_x_post(spec, dry_run=False, ledger_path=ledger_p)

    assert res["ok"] is True
    assert "cooldown_triggered_http_429" in res["skipped"]
    assert res["rotation_status"] == "stored_rotation_1"
    assert stored_tokens == ["rotated_kfg_v2"]
    assert pub.get_active_cooldown_until(pub.load_social_ledger(ledger_p), "KFG", "x") is not None


def test_dry_run_all_3_global_divisions_pass(tmp_path: Path) -> None:
    res = pub.run_global_3div_social_batch(date_str="2026-12-01", dry_run=True, ledger_path=tmp_path / "ledger.json")
    assert res["ok"] is True
    assert len(res["results"]) == 6
