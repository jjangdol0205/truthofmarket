r"""
Regression tests for Bluesky GHA #64 HTTP 502 UpstreamFailure recovery (2026-12-11):
  1) 502/503/504 & URLError exponential backoff retry (max 3 attempts: 4s -> 10s; ZERO retry on 400/401/403/429)
  2) Duplicate-parent shield & <=6h orphan parent (replyCount==0) self-reply auto-recovery + partial ledger persistence
  3) Case A (>300 graphemes -> <=295 decimal/domain-safe sentences), Case B (—, ±, ×, → UTF-8 facet byte offsets),
     Case C (multi-account batch try/except isolation)
"""
from __future__ import annotations

import datetime as dt
import io
import json
from pathlib import Path
from unittest import mock
import urllib.error
import urllib.request

import pytest

import bluesky_x_official_publisher as bsky


class _FakeHTTPResp:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _http_err(code: int, body: str = '{"error":"UpstreamFailure"}') -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url="https://bsky.social/xrpc/com.atproto.repo.createRecord",
        code=code,
        msg="ERR",
        hdrs=None,  # type: ignore[arg-type]
        fp=io.BytesIO(body.encode("utf-8")),
    )


def test_5xx_retry_backoff_4s_10s_and_never_retries_4xx() -> None:
    calls = {"n": 0}
    sleeps = []

    def _flaky_urlopen(req, timeout=20):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _http_err(502)
        if calls["n"] == 2:
            raise _http_err(503)
        return _FakeHTTPResp({"uri": "at://did:plc:test/app.bsky.feed.post/ok"})

    with mock.patch("urllib.request.urlopen", side_effect=_flaky_urlopen), mock.patch("time.sleep", side_effect=sleeps.append):
        raw = bsky._bsky_urlopen_with_5xx_retry(
            lambda: urllib.request.Request("https://bsky.social/xrpc/com.atproto.repo.createRecord", data=b"{}", method="POST"),
            op_name="test_5xx",
        )
    assert json.loads(raw.decode("utf-8"))["uri"].endswith("/ok")
    assert calls["n"] == 3
    assert sleeps == [4.0, 10.0]

    # URLError transient network failure also retries cleanly
    net_calls = {"n": 0}
    net_sleeps = []

    def _net_flaky(req, timeout=20):
        net_calls["n"] += 1
        if net_calls["n"] == 1:
            raise urllib.error.URLError("temporary dns glitch")
        return _FakeHTTPResp({"ok": True})

    with mock.patch("urllib.request.urlopen", side_effect=_net_flaky), mock.patch("time.sleep", side_effect=net_sleeps.append):
        raw2 = bsky._bsky_urlopen_with_5xx_retry(
            lambda: urllib.request.Request("https://bsky.social/xrpc/test", data=b"{}", method="POST"),
            op_name="test_urlerr",
        )
    assert json.loads(raw2.decode("utf-8"))["ok"] is True
    assert net_calls["n"] == 2 and net_sleeps == [4.0]

    # 400 / 401 / 403 / 429 MUST NEVER retry!
    for bad_code in (400, 401, 403, 429):
        c = {"n": 0}

        def _fail_4xx(req, timeout=20, code=bad_code):
            c["n"] += 1
            raise _http_err(code, '{"error":"ClientError"}')

        with mock.patch("urllib.request.urlopen", side_effect=_fail_4xx), mock.patch("time.sleep") as mock_sleep:
            with pytest.raises(urllib.error.HTTPError) as ei:
                bsky._bsky_urlopen_with_5xx_retry(
                    lambda: urllib.request.Request("https://bsky.social/xrpc/test", data=b"{}", method="POST"),
                    op_name=f"test_{bad_code}",
                )
            assert int(ei.value.code) == bad_code
            assert c["n"] == 1
            mock_sleep.assert_not_called()


def test_orphan_parent_recovery_attaches_only_self_reply_zero_duplicate_parent(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("BLUESKY_HANDLE_KFG", "kisfitglobal.com")
    monkeypatch.setenv("BLUESKY_APP_PASSWORD_KFG", "dummy-app-pw")

    spec = bsky.build_social_post_spec("KFG", "bsky", date_str="2026-12-11", week_seed=345, bsky_track="reply")
    ledger_path = tmp_path / "ledger.json"

    orphan_uri = "at://did:plc:myf3zgmkoe4yxdzwi6sathb5/app.bsky.feed.post/3n4dalnbmmx2f"
    orphan_cid = "bafyreies57oct2sr5fgelartf7okwpf5tpv2tegl433cvzjhi2ffrng5fm"
    now_utc = dt.datetime.now(dt.timezone.utc)
    recent_iso = (now_utc - dt.timedelta(hours=1, minutes=20)).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    live_feed = [
        {
            "uri": orphan_uri,
            "cid": orphan_cid,
            "author": "kisfitglobal.com",
            "text": spec["headline"] + "\n\nTrickier weekday dinner...",
            "created_at": recent_iso,
            "reply_count": 0,
        }
    ]

    create_records = []

    def _fake_urlopen(req, timeout=20):
        url = req.full_url
        if "createSession" in url:
            return _FakeHTTPResp({"did": "did:plc:myf3zgmkoe4yxdzwi6sathb5", "accessJwt": "jwt-ok", "handle": "kisfitglobal.com"})
        if "uploadBlob" in url:
            return _FakeHTTPResp({"blob": {"$type": "blob", "ref": {"$link": "bafyblob"}, "mimeType": "image/png", "size": 1234}})
        if "createRecord" in url:
            payload = json.loads(req.data.decode("utf-8"))
            create_records.append(payload)
            return _FakeHTTPResp({"uri": "at://did:plc:myf3zgmkoe4yxdzwi6sathb5/app.bsky.feed.post/3n4replyok", "cid": "bafyreply"})
        raise AssertionError(f"Unexpected URL: {url}")

    with (
        mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen),
        mock.patch.object(bsky, "fetch_public_bsky_author_posts", return_value=live_feed),
    ):
        res = bsky.publish_bluesky_post(spec, dry_run=False, ledger_path=ledger_path, retry_backoffs=(0.0, 0.0))

    assert res["ok"] is True
    assert res["status"] == "recovered_self_reply_live"
    assert res["recovered_orphan_parent"] is True
    assert res["uri"] == orphan_uri
    assert res["reply_uri"].endswith("/3n4replyok")
    # CRITICAL: ONLY 1 createRecord call (the self-reply), ZERO duplicate parent post!
    assert len(create_records) == 1
    assert create_records[0]["record"]["reply"]["root"] == {"uri": orphan_uri, "cid": orphan_cid}
    assert create_records[0]["record"]["reply"]["parent"] == {"uri": orphan_uri, "cid": orphan_cid}

    saved = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert len(saved["posts"]) == 1
    assert saved["posts"][0]["post_uri"] == orphan_uri
    assert saved["posts"][0]["reply_uri"].endswith("/3n4replyok")
    assert saved["posts"][0]["status"] == "published_live"


def test_parent_persisted_on_reply_502_exhaustion_and_recovered_on_next_run(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("BLUESKY_HANDLE_TOM", "truthofmarket.com")
    monkeypatch.setenv("BLUESKY_APP_PASSWORD_TOM", "dummy-app-pw")

    spec = bsky.build_social_post_spec("TOM", "bsky", date_str="2026-12-11", week_seed=345, bsky_track="reply")
    ledger_path = tmp_path / "ledger_partial.json"

    parent_calls = {"n": 0}
    reply_calls = {"n": 0}
    fail_reply = {"enabled": True}

    def _fake_urlopen(req, timeout=20):
        url = req.full_url
        if "createSession" in url:
            return _FakeHTTPResp({"did": "did:plc:qzzvybbcdhui4dvtafrb4ibe", "accessJwt": "jwt-ok", "handle": "truthofmarket.com"})
        if "uploadBlob" in url:
            return _FakeHTTPResp({"blob": {"$type": "blob", "ref": {"$link": "bafyblob"}, "mimeType": "image/png", "size": 1234}})
        if "createRecord" in url:
            payload = json.loads(req.data.decode("utf-8"))
            if "reply" in payload["record"]:
                reply_calls["n"] += 1
                if fail_reply["enabled"]:
                    raise _http_err(502)
                return _FakeHTTPResp({"uri": "at://did:plc:qzzvybbcdhui4dvtafrb4ibe/app.bsky.feed.post/3n4rep2", "cid": "bafyrep2"})
            parent_calls["n"] += 1
            return _FakeHTTPResp({"uri": "at://did:plc:qzzvybbcdhui4dvtafrb4ibe/app.bsky.feed.post/3n4par1", "cid": "bafypar1"})
        raise AssertionError(f"Unexpected URL: {url}")

    with (
        mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen),
        mock.patch.object(bsky, "fetch_public_bsky_author_posts", return_value=[]),
    ):
        res1 = bsky.publish_bluesky_post(
            spec, dry_run=False, ledger_path=ledger_path, reply_delay_override_sec=0.0, retry_backoffs=(0.0, 0.0)
        )
    assert res1["ok"] is False and res1["http_error"] == 502
    assert parent_calls["n"] == 1 and reply_calls["n"] == 3  # 3 attempts on 502!

    # Ledger persisted pending parent URI so next run will NEVER duplicate parent!
    saved1 = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert saved1["posts"][0]["status"] == "published_parent_reply_pending"
    assert saved1["posts"][0]["post_uri"].endswith("/3n4par1")

    # Run 2: PDS recovers -> ZERO new parent, attaches missing reply, upgrades ledger to published_live!
    fail_reply["enabled"] = False
    with (
        mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen),
        mock.patch.object(bsky, "fetch_public_bsky_author_posts", return_value=[]),
    ):
        res2 = bsky.publish_bluesky_post(
            spec, dry_run=False, ledger_path=ledger_path, reply_delay_override_sec=0.0, retry_backoffs=(0.0, 0.0)
        )
    assert res2["ok"] is True and res2["recovered_orphan_parent"] is True
    assert parent_calls["n"] == 1  # STILL 1 — ZERO duplicate parent!
    assert res2["reply_uri"].endswith("/3n4rep2")
    saved2 = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert len(saved2["posts"]) == 1 and saved2["posts"][0]["status"] == "published_live"


def test_case_a_grapheme_cap_295_preserves_decimals_and_domains() -> None:
    long_text = (
        "Pulling $50K during a -20.5% slump leaves a lasting gap even after +25.0% recovery on truthofmarket.com. "
        "Keep a 24-month SGOV buffer at 3.64% yield and ±3.3 in check on kisfitglobal.com before reacting. "
        "Third sentence pushes total length well past the 300 grapheme Bluesky cap so our complete-sentence trimmer "
        "must drop this final sentence cleanly without any ellipsis or broken numbers."
    )
    assert bsky.count_bsky_graphemes(long_text) > 300
    fitted = bsky.fit_bsky_complete_sentences_grapheme_safe(long_text, lang="en", max_graphemes=295)
    assert bsky.count_bsky_graphemes(fitted) <= 295
    assert "…" not in fitted and "..." not in fitted
    assert "-20.5%" in fitted and "+25.0%" in fitted and "3.64%" in fitted
    assert "truthofmarket.com" in fitted and "kisfitglobal.com" in fitted


def test_case_b_utf8_byte_offset_facets_with_multibyte_symbols() -> None:
    en_text = "Range ±3.3 in — SMH × XLV → free check.\n\n#Parenting"
    en_facets = bsky.compute_utf8_tag_facets(en_text, tag="#Parenting")
    bsky.assert_utf8_facets_valid(en_text, en_facets)
    raw_en = en_text.encode("utf-8")
    idx = en_facets[0]["index"]
    assert raw_en[idx["byteStart"]:idx["byteEnd"]].decode("utf-8") == "#Parenting"

    ja_text = "下落-30% → 回復+43% — SMH×XLV・±24ヶ月クッション。\n\n#新NISA"
    ja_facets = bsky.compute_utf8_tag_facets(ja_text, tag="#新NISA")
    bsky.assert_utf8_facets_valid(ja_text, ja_facets)
    raw_ja = ja_text.encode("utf-8")
    jidx = ja_facets[0]["index"]
    assert raw_ja[jidx["byteStart"]:jidx["byteEnd"]].decode("utf-8") == "#新NISA"


def test_case_c_multi_account_batch_isolation(tmp_path: Path) -> None:
    orig_build = bsky.build_social_post_spec

    def _boom_on_tom(div, platform, **kwargs):
        if str(div).upper() == "TOM":
            raise RuntimeError("simulated TOM account failure")
        return orig_build(div, platform, **kwargs)

    with mock.patch.object(bsky, "build_social_post_spec", side_effect=_boom_on_tom):
        out = bsky.run_global_3div_social_batch(
            date_str="2026-12-11",
            divs=("TOM", "KFG", "GBA"),
            platforms=("bsky",),
            bsky_tracks=("card",),
            dry_run=True,
            ledger_path=tmp_path / "batch_ledger.json",
        )
    by_div = {r["division"]: r for r in out["results"]}
    assert set(by_div.keys()) == {"TOM", "KFG", "GBA"}
    assert by_div["TOM"]["publish"]["ok"] is False
    assert "simulated TOM account failure" in by_div["TOM"]["publish"]["error"]
    # KFG and GBA MUST continue unaffected!
    assert by_div["KFG"]["publish"]["ok"] is True
    assert by_div["GBA"]["publish"]["ok"] is True
