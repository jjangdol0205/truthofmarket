r"""Regression tests for Instagram caption paragraph-break preservation & UTF-8 POST encoding (2026-12-10)."""
from __future__ import annotations

import pathlib
import re
import urllib.parse
import urllib.request
from unittest import mock

import pytest

import ig_deliverables_publisher as igp


def test_normalize_ig_caption_promotes_single_newlines_and_strips_cr() -> None:
    raw = (
        "The market recovered. Why didn't their retirement money?  \r\n"
        "\r\n"
        "Pulling $50K out leaves a permanent gap.\r\n"
        "As of Dec 9, 2026, SMH Fear & Greed sits at 12.0/100.\r\n"
        "\r\n\r\n\r\n"
        "Educational only, not financial advice.\r\n"
    )
    out = igp.normalize_ig_caption(raw)
    assert "\r" not in out
    assert not re.search(r"(?<!\n)\n(?!\n)", out)
    assert "permanent gap.\n\nAs of Dec 9, 2026" in out
    assert "\n\n\n" not in out
    igp.assert_caption_compliance("TOM", out)


def test_assert_caption_compliance_catches_glued_and_single_newline() -> None:
    good = (
        "Hook line.\n\n"
        "Body paragraph with truthofmarket.com reference.\n\n"
        "Educational only, not financial advice."
    )
    igp.assert_caption_compliance("TOM", good)

    with pytest.raises(AssertionError):
        igp.assert_caption_compliance("TOM", "Hook line.\nSingle newline.\n\nnot financial advice.")

    with pytest.raises(AssertionError):
        igp.assert_caption_compliance("TOM", "Hook line.\r\n\r\nnot financial advice.")

    with pytest.raises(AssertionError):
        igp.assert_caption_compliance("TOM", "Leaves a permanent gap.As of Dec 9.\n\nnot financial advice.")


def test_all_5_carousel_captions_pass_compliance_with_double_newlines() -> None:
    assert set(igp.CAROUSEL_CAPTIONS.keys()) == {"TOM", "KFG", "GBA", "HERO", "KFK"}
    sample_snap = {
        "AS_OF_DATE": "2026-12-11",
        "FG_SCORE": "7.4",
        "FG_LABEL_EN": "Extreme Fear",
        "FG_LABEL_JA": "極度の恐怖",
        "SMH_PRICE": "$413.49",
        "XLV_PRICE": "$179.64",
        "SGOV_PRICE": "$100.50",
        "SGOV_YIELD": "3.64%",
    }
    assert "{{" in igp.CAROUSEL_CAPTIONS["TOM"] and "{{" in igp.CAROUSEL_CAPTIONS["GBA"]
    assert "Dec 9" not in igp.CAROUSEL_CAPTIONS["TOM"] and "2026-12-09" not in igp.CAROUSEL_CAPTIONS["GBA"]
    for unit, cap in igp.CAROUSEL_CAPTIONS.items():
        hydrated, _ = igp.hydrate_dynamic_market_placeholders(unit, cap, snapshot=sample_snap, fetch_live=False)
        igp.assert_caption_compliance(unit, hydrated)
        assert hydrated.count("\n\n") >= 4
        fb, _ = igp.hydrate_dynamic_market_placeholders(unit, cap, snapshot=None, fetch_live=False)
        igp.assert_caption_compliance(unit, fb)


def test_graph_request_post_sends_utf8_form_body_preserving_double_newlines() -> None:
    captured = {}

    class _FakeResp:
        status = 200

        def read(self) -> bytes:
            return b'{"id":"12345"}'

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _fake_urlopen(req: urllib.request.Request, timeout: int = 45):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["content_type"] = req.get_header("Content-type")
        captured["body"] = req.data
        return _FakeResp()

    sample_caption = "첫 번째 문단입니다.\n\n두 번째 문단입니다.\n\nnot financial advice."
    with mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen):
        code, body = igp.graph_request(
            "POST",
            "https://graph.facebook.com/v22.0/17841400000000000/media",
            {"caption": sample_caption, "media_type": "REELS", "access_token": "tok"},
        )

    assert code == 200 and body == {"id": "12345"}
    assert "?" not in captured["url"]
    assert captured["method"] == "POST"
    assert captured["content_type"] == "application/x-www-form-urlencoded; charset=utf-8"
    assert b"%0A%0A" in captured["body"]
    parsed = urllib.parse.parse_qs(captured["body"].decode("utf-8"))
    assert parsed["caption"] == [sample_caption]


def test_local_deliverables_captions_md_if_present_has_pure_lf_and_double_newlines() -> None:
    md_path = pathlib.Path(r"D:\드림컴퍼니\deliverables\reels_2026-12-10\captions_and_threads_2026-12-10.md")
    if not md_path.exists():
        pytest.skip("Local deliverables MD not mounted in CI runner")
    raw_bytes = md_path.read_bytes()
    assert b"\r" not in raw_bytes, "Local captions MD must use pure LF"
    blocks = re.findall(r"```text\n(.*?)\n```", raw_bytes.decode("utf-8"), flags=re.DOTALL)
    assert len(blocks) == 10
    for idx, unit in ((0, "TOM"), (2, "KFG"), (4, "GBA"), (6, "HERO"), (8, "KFK")):
        igp.assert_caption_compliance(unit, blocks[idx])
