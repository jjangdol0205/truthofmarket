#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standing Directive #64 Regression Test Suite (2026-12-06):
  1. 100/100 1-tap binary numbered-choice questions in `promo_hard_gate.COMMENT_QUESTION_BANK_20`
     (EN `1) ... or 2) ...? Reply 1 or 2.`, JA `①... ②...（①か②で教えてください）`,
      KO `1번 ... vs 2번 ... (숫자만 / 1번/2번)`), Zero-Hangul on EN/JA, zero AI clichés/banned terms.
  2. Shared SSOT S / A / C VoC intent classifier (`classify_voc_intent_grade`).
  3. `insight_crawler.py` read-only niche YouTube `commentThreads.list` VoC radar:
     ZERO `search.list` calls, quota hard-capped <= 30 units/run, C-grade discarded,
     `docs/insight_inbox.md` dedicated section upsert without breaking main table, 0 Telegram spam.
  4. `daily_promo_crawler.py` own-channel pure external viewer comment detector (YT/IG/BSKY):
     filters own accounts/DIDs/handles/channel IDs, bots, `--backfill-comments`, emoji/praise/spam,
     writes `external_voc_alerts` into `promo_post_metrics.json` (empty on 0 comments, Top-3 on >=1),
     and `multichannel_metrics_tracker.py` preserves `external_voc_alerts` cleanly.
  5. Zero new standalone VoC scripts (`voc_radar_collector.py` absent) & zero new cron workflows.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "4사업부").exists()) else DIV1_ROOT

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_promo_crawler as dpc  # noqa: E402
import insight_crawler as ic  # noqa: E402
import multichannel_metrics_tracker as mmt  # noqa: E402
import promo_hard_gate as phg  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


class _FakeHTTPResponse:
    def __init__(self, body: str, status: int = 200) -> None:
        self._buf = io.BytesIO(body.encode("utf-8"))
        self.status = status

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *args: Any) -> None:
        return None


def test_all_100_comment_questions_1vs2_binary_and_hard_gate_pass() -> None:
    total = 0
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        bank = phg.COMMENT_QUESTION_BANK_20[div]
        assert len(bank) == 20, f"{div} expected 20 questions, got {len(bank)}"
        assert len(set(bank)) == 20, f"{div} contains duplicate questions"

        for idx, q in enumerate(bank):
            ok_q, q_errs = phg.is_valid_1vs2_question(div, q)
            assert ok_q, f"{div}[{idx}] failed 1vs2 validator: {q_errs} :: {q}"

            # Crisp Bluesky-safe length check on global divisions (<= 95 chars)
            if div in ("TOM", "KFG", "GBA"):
                assert not HANGUL_RE.search(q), f"Hangul leaked in {div}[{idx}]: {q}"
                assert len(q) <= 95, f"{div}[{idx}] exceeds 95-char Bluesky ceiling ({len(q)}): {q}"

            if div == "GBA":
                assert "最適" not in q, f"Forbidden GBA term in GBA[{idx}]: {q}"
            if div == "HERO":
                assert "황영웅" not in q and "임영웅" not in q
            if div == "KFK":
                for banned in ("최저가", "할인율", "특가", "폭탄세일", "처방", "치료", "쿠팡"):
                    assert banned not in q, f"Forbidden KFK term {banned!r} in KFK[{idx}]: {q}"

            full_cmt = phg.build_clean_social_comment(div, index_seed=idx)
            assert q in full_cmt
            ok_hg, hg_errs = phg.check_promo_hard_gate(div, full_cmt, surface="youtube_comment")
            assert ok_hg, f"{div}[{idx}] full comment failed Hard Gate: {hg_errs}"
            total += 1

    assert total == 100


def test_voc_intent_grade_classifier_s_a_c_multilingual() -> None:
    # S-grade: concrete personal numbers, age, cost, asset size, comparison/purchase intent
    s_samples = [
        ("KFK", "초3 딸이 1년 동안 4cm만 자랐는데 뼈나이 검사 비용 20만원 내기 전에 확인해봐야 할까요?"),
        ("TOM", "At age 61 with $950k in my 401(k), should I hold 24 months of SGOV vs 60/40 bonds?"),
        ("KFG", "My 9-year-old grew 1.5 inches this year — is a $300 bone age X-ray worth paying for?"),
        ("GBA", "58歳で退職金1500万円です。新NISAと個人向け国債の比率は何割ずつ比較すればいいですか？"),
        ("HERO", "백운호 노래 CD 구매 비용이 얼마인가요? 어디서 들을 수 있는지 궁금합니다"),
    ]
    for div, txt in s_samples:
        res = phg.classify_voc_intent_grade(txt, div=div)
        assert res["grade"] == "S", f"Expected S for {div}: {txt} -> got {res}"

    # A-grade: concrete worry, misconception, or curiosity question for next Shorts script
    a_samples = [
        ("KFK", "아이 잠들기 전 스마트폰 끄는 시간이 키 성장에 정말 영향이 큰가요?"),
        ("TOM", "Why do target-date funds drop so much during inflation spikes?"),
        ("KFG", "Does mouth breathing at night really affect how well kids sleep and grow?"),
        ("GBA", "暴落時に狼狽売りしないための心のルールはどう作ればいいでしょうか？"),
        ("HERO", "금요일 저녁 라디오 사연은 어디서 어떻게 보내면 방송에 나오나요?"),
    ]
    for div, txt in a_samples:
        res = phg.classify_voc_intent_grade(txt, div=div)
        assert res["grade"] == "A", f"Expected A for {div}: {txt} -> got {res}"

    # C-grade: emoji-only, ultra-short, generic praise, spam/promo URLs -> DISCARD
    c_samples = [
        ("HERO", "🔥🔥👏👏💚"),
        ("KFK", "감사합니다"),
        ("KFK", "잘 보고 갑니다 최고예요!!"),
        ("TOM", "Great video! Thanks!"),
        ("GBA", "勉強になりました。ありがとうございます！"),
        ("TOM", "Check out my channel https://spam.example/crypto for 10x profits"),
        ("KFG", "DM me on WhatsApp for guaranteed tips"),
        ("KFK", "1번"),
    ]
    for div, txt in c_samples:
        res = phg.classify_voc_intent_grade(txt, div=div)
        assert res["grade"] == "C", f"Expected C for {div}: {txt} -> got {res}"


def test_insight_crawler_niche_voc_zero_search_list_and_quota_hard_cap(tmp_path: Path, monkeypatch: Any) -> None:
    # 1. Static source audit: ZERO youtube/v3/search endpoint & ZERO Telegram alerts in both crawlers
    for src_path in (CLOUD_DIR / "insight_crawler.py", CLOUD_DIR / "daily_promo_crawler.py"):
        src_txt = src_path.read_text(encoding="utf-8")
        assert "youtube/v3/search" not in src_txt, f"Forbidden search endpoint found in {src_path.name}"
        assert "api.telegram.org" not in src_txt, f"Forbidden Telegram push found in {src_path.name}"
        assert "master_hq_telegram_bridge" not in src_txt, f"Forbidden Telegram bridge found in {src_path.name}"

    # 2. Weekday cadence check (Mon/Wed/Thu/Fri = True; Tue/Sat/Sun = False; force=True overrides)
    assert ic.is_voc_radar_run_day(dt.datetime(2026, 12, 7, 7, 30, tzinfo=ic.KST)) is True   # Mon
    assert ic.is_voc_radar_run_day(dt.datetime(2026, 12, 8, 7, 30, tzinfo=ic.KST)) is False  # Tue
    assert ic.is_voc_radar_run_day(dt.datetime(2026, 12, 9, 7, 30, tzinfo=ic.KST)) is True   # Wed
    assert ic.is_voc_radar_run_day(dt.datetime(2026, 12, 10, 7, 30, tzinfo=ic.KST)) is True  # Thu
    assert ic.is_voc_radar_run_day(dt.datetime(2026, 12, 11, 7, 30, tzinfo=ic.KST)) is True  # Fri
    assert ic.is_voc_radar_run_day(dt.datetime(2026, 12, 6, 7, 30, tzinfo=ic.KST)) is False  # Sun
    assert ic.is_voc_radar_run_day(dt.datetime(2026, 12, 6, 7, 30, tzinfo=ic.KST), force=True) is True

    # 3. Mocked end-to-end niche commentThreads.list collection
    monkeypatch.setattr(ic, "_resolve_yt_voc_auth", lambda urlopen_fn=None: ("fake_bearer", ""))

    called_urls: List[str] = []
    called_methods: List[str] = []

    def fake_urlopen(req: Any, timeout: int = 10) -> _FakeHTTPResponse:
        url = req.full_url if hasattr(req, "full_url") else str(req)
        method = req.get_method() if hasattr(req, "get_method") else "GET"
        called_urls.append(url)
        called_methods.append(method)

        if "feeds/videos.xml" in url:
            ch = url.split("channel_id=")[-1][:8]
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">'
                f'<entry><yt:videoId>vid_{ch}_1</yt:videoId><title>Calm Retirement Guide</title></entry>'
                f'<entry><yt:videoId>vid_{ch}_2</yt:videoId><title>Growth Velocity Check</title></entry>'
                "</feed>"
            )
            return _FakeHTTPResponse(xml)

        if "youtube/v3/commentThreads" in url:
            payload = {
                "items": [
                    {
                        "snippet": {
                            "topLevelComment": {
                                "snippet": {
                                    "textOriginal": "At age 60 with $800k in IRA, how many months of SGOV cash vs stocks?",
                                    "likeCount": 42,
                                    "publishedAt": "2026-12-05T10:00:00Z",
                                }
                            }
                        }
                    },
                    {
                        "snippet": {
                            "topLevelComment": {
                                "snippet": {
                                    "textOriginal": "Why does bedtime drift slow down nightly growth hormones in kids?",
                                    "likeCount": 18,
                                    "publishedAt": "2026-12-05T11:00:00Z",
                                }
                            }
                        }
                    },
                    {
                        "snippet": {
                            "topLevelComment": {
                                "snippet": {
                                    "textOriginal": "초3 아이 1년 3.5cm 자랐는데 최저가 영양제 말고 뼈나이 검사 비용 20만원 꼭 내야 하나요?",
                                    "likeCount": 25,
                                    "publishedAt": "2026-12-05T12:00:00Z",
                                }
                            }
                        }
                    },
                    {
                        "snippet": {
                            "topLevelComment": {
                                "snippet": {
                                    "textOriginal": "Great video! Thanks!! 🔥👏",
                                    "likeCount": 99,
                                    "publishedAt": "2026-12-05T13:00:00Z",
                                }
                            }
                        }
                    },
                ]
            }
            return _FakeHTTPResponse(json.dumps(payload))

        raise AssertionError(f"Unexpected URL called: {url}")

    res = ic.collect_niche_youtube_voc_comments(
        root=tmp_path,
        now_kst=dt.datetime(2026, 12, 7, 7, 30, tzinfo=ic.KST),
        max_videos_per_div=5,
        max_quota_units=999,  # Must be hard-clamped to <= 30!
        force=False,
        offline=False,
        urlopen_fn=fake_urlopen,
    )

    assert res["ok"] is True and res["ran"] is True
    assert res["quota_hard_cap"] <= 30
    assert res["quota_units_used"] <= 30
    assert all(m == "GET" for m in called_methods), f"Non-GET call detected: {called_methods}"
    assert all("youtube/v3/search" not in u for u in called_urls), f"search.list called: {called_urls}"
    assert res["c_grade_discarded"] >= 1
    assert res["s_grade_total"] >= 1
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        top = res["by_div"][div]
        assert len(top) <= 3
        for item in top:
            assert item["grade"] in ("S", "A")
            assert "최저가" not in item["text"], f"Sanctuary term leaked: {item['text']}"

    # 4. Verify `docs/insight_inbox.md` upsert keeps main INS table valid & upserts VoC section cleanly
    inbox_p = tmp_path / "docs" / "insight_inbox.md"
    seen_p = tmp_path / "data" / "crawled_urls_seen.json"
    inbox_p.parent.mkdir(parents=True, exist_ok=True)
    inbox_p.write_text(
        ic.INBOX_HEADER + "| INS-20261206-01 | 2026-12-06 | `MODE_SIGNUP` | https://example.com | orig | TOM | `PENDING` |\n",
        encoding="utf-8",
    )
    assert ic.upsert_niche_voc_section_to_inbox(inbox_p, tmp_path, res, dry_run=False) is True
    # Run upsert a second time (idempotency check — only 1 VoC block!)
    assert ic.upsert_niche_voc_section_to_inbox(inbox_p, tmp_path, res, dry_run=False) is True

    # Now append a new INS table row — must land BEFORE DIRECTIVE64_VOC_RADAR_START!
    ic.append_to_insight_inbox(
        inbox_path=inbox_p,
        seen_path=seen_p,
        seen_store={"urls": {}},
        selected=[
            {
                "bottleneck_mode": "MODE_SIGNUP",
                "url": "https://example.com/2",
                "norm_url": "https://example.com/2",
                "title": "Signup warmth study",
                "description": "Short form wins",
                "source": "source_a_marketingexamples",
                "paragraphs": [],
                "stats": [],
            }
        ],
        bottleneck_info={"mode_targets": {"MODE_SIGNUP": ["TOM"]}},
        dry_run=False,
    )
    md_final = inbox_p.read_text(encoding="utf-8")
    assert md_final.count(ic.DIRECTIVE64_VOC_SECTION_START) == 1
    assert md_final.count(ic.DIRECTIVE64_VOC_SECTION_END) == 1
    assert md_final.index("INS-20261206-01") < md_final.index("https://example.com/2") < md_final.index(ic.DIRECTIVE64_VOC_SECTION_START)
    assert (tmp_path / "data" / "niche_voc_radar_latest.json").exists()


def test_daily_promo_crawler_external_voc_filters_own_bots_backfill_and_zero_noise() -> None:
    own_ids = {"UC_OWN_TOM_12345", "UC_OWN_KFK_99999"}
    raw_mixed = [
        # Own YT channel ID -> MUST FILTER OUT
        {"div": "TOM", "platform": "youtube", "post_id": "v1", "author_handle": "TruthOfMarket", "author_id": "UC_OWN_TOM_12345", "text": "At 60 with $1M how much SGOV?", "likes": 5, "published_at": "2026-12-06T01:00:00Z"},
        # Own YT handle -> MUST FILTER OUT
        {"div": "KFK", "platform": "youtube", "post_id": "v2", "author_handle": "@kidsfit01", "author_id": "UC_OTHER", "text": "초3 딸 1년 4cm 비용 얼마인가요?", "likes": 5, "published_at": "2026-12-06T01:00:00Z"},
        # Own IG username -> MUST FILTER OUT
        {"div": "HERO", "platform": "instagram", "post_id": "ig1", "author_handle": "paradise_hero1", "author_id": "ig_c1", "text": "백운호 노래 CD 얼마인가요?", "likes": 3, "published_at": "2026-12-06T01:00:00Z"},
        # Own Bluesky DID -> MUST FILTER OUT
        {"div": "TOM", "platform": "bluesky", "post_id": "bs1", "author_handle": "truthofmarket.com", "author_id": "did:plc:qzzvybbcdhui4dvtafrb4ibe", "text": "Free 60-second crash test at 62 with $900k?", "likes": 1, "published_at": "2026-12-06T01:00:00Z"},
        # Bot author -> MUST FILTER OUT
        {"div": "TOM", "platform": "youtube", "post_id": "v1", "author_handle": "Nightbot", "author_id": "UC_BOT", "text": "At 60 with $500k how to rebalance?", "likes": 0, "published_at": "2026-12-06T01:00:00Z"},
        # Own --backfill-comments 1st comment signature -> MUST FILTER OUT
        {"div": "KFG", "platform": "youtube", "post_id": "v3", "author_handle": "SomeoneElse", "author_id": "UC_X", "text": "Before a $300 Bone-Age X-Ray — check https://kisfitglobal.com/go/yt", "likes": 2, "published_at": "2026-12-06T01:00:00Z"},
        # Emoji-only & generic praise & spam -> MUST FILTER OUT
        {"div": "HERO", "platform": "youtube", "post_id": "v4", "author_handle": "RealMom1", "author_id": "UC_M1", "text": "💚👏🔥", "likes": 1, "published_at": "2026-12-06T01:00:00Z"},
        {"div": "HERO", "platform": "youtube", "post_id": "v4", "author_handle": "RealMom2", "author_id": "UC_M2", "text": "감사합니다 최고예요", "likes": 2, "published_at": "2026-12-06T01:00:00Z"},
        {"div": "TOM", "platform": "youtube", "post_id": "v1", "author_handle": "Spammer", "author_id": "UC_SPAM", "text": "DM me on Telegram https://t.me/fake_crypto", "likes": 0, "published_at": "2026-12-06T01:00:00Z"},
        # Pure 1-tap binary vote -> counted in poll_votes_count, NOT alert noise
        {"div": "KFK", "platform": "youtube", "post_id": "v2", "author_handle": "ParentVote", "author_id": "UC_PV", "text": "1번", "likes": 0, "published_at": "2026-12-06T01:00:00Z"},
        # REAL EXTERNAL S-GRADE #1 (KFK)
        {"div": "KFK", "platform": "youtube", "post_id": "v2", "author_handle": "RealParentKR", "author_id": "UC_EXT_1", "text": "초4 아들 1년에 4.2cm 컸는데 성장클리닉 20만원 검사 전에 집에서 먼저 확인해도 될까요?", "likes": 7, "published_at": "2026-12-06T02:00:00Z"},
        # REAL EXTERNAL S-GRADE #2 (TOM Bluesky)
        {"div": "TOM", "platform": "bluesky", "post_id": "bs2", "author_handle": "retiree62.bsky.social", "author_id": "did:plc:externalviewer999", "text": "Retiring at 63 with $1.2M IRA — how does a 24-month SGOV buffer compare to bonds?", "likes": 4, "published_at": "2026-12-06T02:30:00Z"},
        # REAL EXTERNAL A-GRADE #3 (KFG Instagram)
        {"div": "KFG", "platform": "instagram", "post_id": "ig2", "author_handle": "sarah_mom_tx", "author_id": "ig_ext_99", "text": "Does late weekend bedtime really slow down height growth over the school year?", "likes": 3, "published_at": "2026-12-06T03:00:00Z"},
        # REAL EXTERNAL A-GRADE #4 (GBA YouTube — 4th item, should stay in total_external_comments=4 while alerts caps at Top-3)
        {"div": "GBA", "platform": "youtube", "post_id": "v5", "author_handle": "tanaka_58", "author_id": "UC_EXT_4", "text": "相場が暴落した時に狼狽売りしないコツはありますか？", "likes": 1, "published_at": "2026-12-06T03:10:00Z"},
    ]

    payload = dpc.build_external_voc_alerts_payload(
        raw_mixed,
        own_channel_ids=own_ids,
        updated_at_kst="2026-12-06 06:33:00 KST",
        yt_quota_units_used=12,
    )
    assert payload["total_external_comments"] == 4
    assert payload["s_grade_count"] == 2
    assert payload["a_grade_count"] == 2
    assert payload["poll_votes_count"] == 1
    assert payload["filtered_out_count"] == 9
    assert len(payload["alerts"]) == 3
    assert payload["alerts"][0]["grade"] == "S"
    assert payload["alerts"][1]["grade"] == "S"
    assert payload["alerts"][2]["grade"] == "A"
    assert payload["briefing_line"].startswith("💬 순수 외부 시청자 댓글 4건 (S 2·A 2):")

    # Zero real external comments case -> empty alerts & empty briefing_line (0 morning noise!)
    zero_payload = dpc.build_external_voc_alerts_payload(
        raw_mixed[:10],  # ONLY own/bot/backfill/emoji/praise/spam/1-tap vote
        own_channel_ids=own_ids,
        updated_at_kst="2026-12-06 06:33:00 KST",
    )
    assert zero_payload["total_external_comments"] == 0
    assert zero_payload["alerts"] == []
    assert zero_payload["briefing_line"] == ""


def test_daily_promo_crawler_mocked_read_only_and_metrics_preservation(tmp_path: Path, monkeypatch: Any) -> None:
    # Seed existing promo_post_metrics.json with YT + IG posts
    metrics_p = tmp_path / "data" / "promo_post_metrics.json"
    metrics_p.parent.mkdir(parents=True, exist_ok=True)
    metrics_p.write_text(
        json.dumps(
            {
                "schema_version": "promo-post-metrics-v2",
                "items": [
                    {"div_code": "TOM", "platform": "youtube", "post_id": "yt_tom_1", "comments": 2, "published_at": "2026-12-05T10:00:00Z"},
                    {"div_code": "KFK", "platform": "instagram", "post_id": "ig_kfk_1", "comments": 1, "published_at": "2026-12-05T10:00:00Z"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(dpc, "_refresh_yt_token_for_div", lambda div, env_map, urlopen_fn=None: ("tok_tom" if div == "TOM" else ""))
    called_urls: List[str] = []
    called_methods: List[str] = []

    def fake_urlopen(req: Any, timeout: int = 8) -> _FakeHTTPResponse:
        url = req.full_url if hasattr(req, "full_url") else str(req)
        method = req.get_method() if hasattr(req, "get_method") else "GET"
        called_urls.append(url)
        called_methods.append(method)

        if "youtube/v3/channels" in url:
            return _FakeHTTPResponse(json.dumps({"items": [{"id": "UC_OWN_TOM"}]}))
        if "youtube/v3/commentThreads" in url:
            return _FakeHTTPResponse(
                json.dumps(
                    {
                        "items": [
                            {
                                "snippet": {
                                    "topLevelComment": {
                                        "snippet": {
                                            "textOriginal": "At 64 with $700k IRA, how much SGOV cash buffer do you keep?",
                                            "authorDisplayName": "RetireeBob",
                                            "authorChannelId": {"value": "UC_VIEWER_BOB"},
                                            "likeCount": 3,
                                            "publishedAt": "2026-12-06T00:00:00Z",
                                        }
                                    }
                                }
                            }
                        ]
                    }
                )
            )
        if "graph.facebook.com" in url and "/comments" in url:
            return _FakeHTTPResponse(
                json.dumps(
                    {
                        "data": [
                            {
                                "id": "c_ext_1",
                                "text": "우리 아이 밤 10시에 자는데 성장호르몬에 지장이 큰가요?",
                                "username": "seoul_mom_88",
                                "timestamp": "2026-12-06T00:30:00Z",
                                "like_count": 2,
                            }
                        ]
                    }
                )
            )
        if "getAuthorFeed" in url:
            return _FakeHTTPResponse(json.dumps({"feed": []}))
        raise AssertionError(f"Unexpected URL: {url}")

    alerts = dpc.collect_own_channel_external_voc(
        hq_root=tmp_path,
        env_map={"IG_ACCESS_TOKEN_KFK": "fake_ig_tok", "IG_USER_ID_KFK": "1784140000"},
        now_kst=dt.datetime(2026, 12, 6, 6, 33, tzinfo=dpc.KST),
        offline=False,
        urlopen_fn=fake_urlopen,
    )
    assert all(m == "GET" for m in called_methods)
    assert all("youtube/v3/search" not in u for u in called_urls)
    assert alerts["yt_quota_units_used"] <= 25
    assert alerts["total_external_comments"] == 2
    assert alerts["s_grade_count"] == 1
    assert alerts["a_grade_count"] == 1

    # Merge into promo_post_metrics.json without clobbering existing keys
    dpc.merge_external_voc_alerts_into_metrics_json(tmp_path, tmp_path, alerts)
    merged = json.loads(metrics_p.read_text(encoding="utf-8"))
    assert merged["schema_version"] == "promo-post-metrics-v2"
    assert len(merged["items"]) == 2
    assert merged["external_voc_alerts"]["total_external_comments"] == 2

    # Run multichannel_metrics_tracker (offline) — MUST preserve external_voc_alerts!
    rep = mmt.run_multichannel_metrics_tracker(
        hq_root=tmp_path,
        div1_root=tmp_path,
        offline=True,
        dry_run=False,
        now=dt.datetime(2026, 12, 6, 7, 3, tzinfo=mmt.KST),
    )
    assert rep.get("external_voc_alerts", {}).get("total_external_comments") == 2
    reloaded = json.loads(metrics_p.read_text(encoding="utf-8"))
    assert reloaded.get("external_voc_alerts", {}).get("total_external_comments") == 2


def test_directive64_no_standalone_voc_script_and_no_new_cron_workflow() -> None:
    # Zero standalone voc_radar_collector.py scripts created
    assert not (CLOUD_DIR / "voc_radar_collector.py").exists()
    assert not (HQ_ROOT / "cloud_automation" / "voc_radar_collector.py").exists()
    assert not (HQ_ROOT / "scripts" / "voc_radar_collector.py").exists()

    # Zero new voc cron workflow files
    wf_dir = DIV1_ROOT / ".github" / "workflows"
    if wf_dir.exists():
        voc_wfs = [p.name for p in wf_dir.glob("*.yml") if "voc" in p.name.lower()]
        assert voc_wfs == [], f"Unexpected new VoC workflow created: {voc_wfs}"
