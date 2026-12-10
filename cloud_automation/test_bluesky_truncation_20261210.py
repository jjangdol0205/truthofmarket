r"""
Regression test suite for 2026-12-10 Bluesky TOM truncation patch (`bluesky_x_official_publisher.py`):
  1. Colon-time protection: `9:30 AM` NEVER splits into `widest right after the 9` (`(?<!\d):\s+`).
  2. Domain & decimal protection: `truthofmarket.com`, `9.5%`, `12.0/100`, `±3.3 in` NEVER get broken or space-injected.
  3. Zero duplicate punctuation (`Reply 1 or 2.?`, `教えてください）？`) + strict `<= 300` graphemes.
"""
from __future__ import annotations

import sys
from pathlib import Path

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsx  # noqa: E402


def test_normalize_protects_domains_and_decimals() -> None:
    s1 = "Check truthofmarket.com when SMH hits 12. 0/100 after a 9. 5% drop."
    out1 = bsx.normalize_decimal_safe_text(s1)
    assert "truthofmarket.com" in out1 and "truthofmarket. com" not in out1
    assert "12.0/100" in out1 and "12. 0" not in out1
    assert "9.5%" in out1 and "9. 5" not in out1

    s2 = "Visit kisfitglobal.com or kidsfit.co.kr for ±3. 3 in parent formula data."
    out2 = bsx.normalize_decimal_safe_text(s2)
    assert "kisfitglobal.com" in out2 and "kidsfit.co.kr" in out2
    assert "±3.3 in" in out2


def test_sentence_split_preserves_times_decimals_and_domains() -> None:
    cases = [
        "Bid-ask spreads on sector ETFs are widest right after the 9:30 AM opening bell when overnight orders collide.",
        "Bid-ask spreads are widest right after the 9.5% drop on truthofmarket.com today.",
        "SMH 12.0/100 shows extreme fear while ±3.3 in remains the classic Tanner spread.",
    ]
    for txt in cases:
        sents = bsx.split_complete_sentences_decimal_safe(txt)
        assert len(sents) == 1, f"Unexpected mid-token sentence split: {sents}"
        assert sents[0] == txt


def test_tom_930am_post_never_truncates_after_9_and_no_dot_question() -> None:
    # Exact reproduction of 2026-12-10 10:01 KST TOM post `3n4boisnnrm2t` across card & reply tracks!
    for track in ("reply", "card"):
        for wk in range(10):
            spec = bsx.build_social_post_spec(
                "TOM",
                "bsky",
                date_str="2026-12-10",
                week_seed=wk,
                bsky_track=track,
            )
            txt = spec["text"]
            assert len(txt) <= 300, f"Exceeded 300 chars ({track}/{wk}): {len(txt)}"
            assert "right after the 9\n" not in txt and not txt.endswith("after the 9"), f"9:30 colon split leaked: {txt}"
            assert ".?" not in txt, f"Duplicate .? leaked: {txt}"
            assert "12. 0" not in txt and "truthofmarket. com" not in txt


def test_all_3_global_divs_bsky_clean_punctuation_and_limits() -> None:
    for div in ("TOM", "KFG", "GBA"):
        for wk in range(8):
            for track in ("card", "reply"):
                spec = bsx.build_social_post_spec(div, "bsky", date_str="2026-12-10", week_seed=wk, bsky_track=track)
                txt = spec["text"]
                assert len(txt) <= 300, f"{div}[{wk}/{track}] > 300 chars: {len(txt)}"
                assert ".?" not in txt, f"{div}[{wk}/{track}] duplicate .?: {txt}"
                assert "）？" not in txt and ")?" not in txt, f"{div}[{wk}/{track}] duplicate bracket+?: {txt}"
                assert "…" not in txt and "..." not in txt, f"{div}[{wk}/{track}] ellipsis truncation: {txt}"
                assert "truthofmarket. com" not in txt and "kisfitglobal. com" not in txt and "getbreakai. com" not in txt
                assert "right after the 9\n" not in txt
                bsx.assert_bsky_no_truncation(txt)
