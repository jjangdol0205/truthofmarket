#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Verification Suite for HQ Directive #46 (2026-12-04):
  P0-1: IG Reels Line-1 Voice-of-8 Hook (<110 chars, 0 URLs) + 3-item save checklist + final @handle CTA
        & isolated Dawn Mon/Wed/Fri IG Carousel cron (`27 20 * * 0,2,4`, zero midnight DOW rollover).
  P0-2: YT Shorts 1-tap Related Video arrow CTA, viewer-comment-safe `/go/yt` comment backfill (max_per_div>=35),
        TOM $9 Whop Tier-1 unification (`plan_xIpLzFNR8SlMz`, 0 $19 Gumroad), & Dawn 02:00 KST worker.
  P0-3: Bluesky binary-choice engagement question prompt + dual-workflow (`social-bsky-x-golden.yml` + catch-up).
  P0-4: Pinterest GBA unique `pin-<slug>` slugs (0 duplicate `/go/pin`) + `daily-auto-promo.yml` cron parity & `--div ALL`.
  P0-5: Div 4 HERO zero real-singer/song/fandom/personal-Gmail residues + Friday 18:00 KST 1x/week policy.
  P1-6: KFK pSEO/llms.txt 3-tier Latpeed unification (`9,900원 daMaP / 19,900원 _5Nq4 / 39,000원 88DyN`).
"""

from __future__ import annotations

import inspect
import json
import re
import sys
from pathlib import Path
from unittest.mock import patch

import yaml

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "4사업부").exists()) else DIV1_ROOT
WF_DIR = DIV1_ROOT / ".github" / "workflows"

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import bluesky_x_official_publisher as bsx  # noqa: E402
import build_pinterest_rss_feeds as bpin  # noqa: E402
import cloud_promo_runner as cpr  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import written_promo_engine as wpe  # noqa: E402

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


class _FakeHTTPResp:
    def __init__(self, payload: dict, status: int = 200):
        self._raw = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_p0_1_ig_caption_line1_hook_3item_checklist_final_profile_cta_and_carousel_cron() -> None:
    handles = {
        "TOM": "@truthofmarket",
        "KFG": "@kisfitglobal",
        "GBA": "@getbreakai",
        "HERO": "@paradise_hero1",
        "KFK": "@kids_fit1",
    }
    samples = {
        "TOM": ("Why a -30% drop in year 1 of retirement cuts 401(k) longevity by 9 years", "2000-2025 comparison.", "24m cash or all-in?"),
        "KFG": ("Why trusting a 1-year-old wrist X-ray note skews your child's predicted height", "US CDC velocity check.", "Before 9:30 PM?"),
        "GBA": ("【警告】新NISAの暴落局面で一番損をする50代の共通点とは？", "過去25年の公開統計データ比較。", "預金派ですか、国債派ですか？"),
        "HERO": ("어머니 주름진 손 떠오르는 밤, 백운호 〈어머니의 봄날〉 한 소절 위로", "매주 금요일 저녁 6시 백운호 사연 라디오.", "어느 계절이 가장 그리우세요?"),
        "KFK": ("초등 아이 잠들기 전 스마트폰 20분이 밤 성장호르몬을 깎는 이유", "질병관리청 2017 기준 1분 무료 예상키 확인.", "9시 반 전에 잠드나요?"),
    }
    for div, (title, body, q) in samples.items():
        cap = phg.build_ig_caption_with_line1_cta(div, title, body, q, phg.build_clean_go_link(div, "ig"))
        lines = [ln.strip() for ln in cap.splitlines() if ln.strip()]
        line1 = lines[0]
        last_line = lines[-1]
        assert len(line1) < 110, f"{div} Line 1 >= 110 chars ({len(line1)}): {line1}"
        assert not re.search(r"https?://|/go/|\.com|\.co\.kr", line1, re.I), f"{div} raw URL leaked on Line 1: {line1}"
        assert not re.match(r"^(?:프로필\s*링크|tap\s+@|プロフィールの?リンク)", line1, re.I), f"{div} old Line-1 anti-pattern: {line1}"
        # Standing Directive #65 (P1-4): ZERO legacy fixed 1·2·3 boilerplate checklists; body + binary question + handle CTA!
        assert not (len(lines) >= 4 and lines[1].startswith("1.") and lines[2].startswith("2.") and lines[3].startswith("3.")), (
            f"{div} legacy boilerplate 1·2·3 checklist leaked: {lines[1:4]}"
        )
        assert body in cap, f"{div} episode-specific body missing from IG caption"
        assert handles[div] in last_line, f"{div} missing handle on final CTA line: {last_line}"
        ok, errs = phg.check_promo_hard_gate(div, cap, surface="ig_caption")
        assert ok, f"{div} IG caption failed Hard Gate: {errs}"
        if div in ("TOM", "KFG", "GBA"):
            assert not HANGUL_RE.search(cap), f"Hangul leaked in {div}"

    wf_txt = (WF_DIR / "daily-auto-promo.yml").read_text(encoding="utf-8")
    parsed = yaml.safe_load(wf_txt)
    assert isinstance(parsed, dict)
    assert 'cron: "27 20 * * 0,2,4"' in wf_txt
    assert "github.event.schedule != '27 20 * * 0,2,4'" in wf_txt
    assert '[ "$SCHED" = "27 20 * * 0,2,4" ]' in wf_txt
    assert '3 14 * * 1,3,5' not in wf_txt


def test_p0_2_yt_1tap_related_video_cta_comment_backfill_tom_whop9_and_dawn_worker(monkeypatch) -> None:
    # 1. Related Video 1-tap arrow CTA enabled across all 5 divisions
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        cta_rel = phg.resolve_ending_cta_for_div(div, has_related_video=True)
        assert "→" in cta_rel
        assert re.search(r"related\s*video|관련\s*동영상|関連動画", cta_rel, re.I)
        cta_fb = phg.resolve_ending_cta_for_div(div, has_related_video=False)
        assert not re.search(r"related\s*video|관련\s*동영상|関連動画", cta_fb, re.I)

    # 2. TOM $19 Gumroad removed; unified to Whop Tier-1 $9 (`plan_xIpLzFNR8SlMz`) + `/go/yt`
    runner_src = (CLOUD_DIR / "cloud_promo_runner.py").read_text(encoding="utf-8")
    longform_src = (CLOUD_DIR / "flagship_longform_producer.py").read_text(encoding="utf-8")
    assert "calm-retirement-blueprint-smh-xlv-sgov" not in runner_src
    assert "calm-retirement-blueprint-smh-xlv-sgov" not in longform_src
    assert "https://whop.com/checkout/plan_xIpLzFNR8SlMz" in runner_src
    assert "https://whop.com/checkout/plan_xIpLzFNR8SlMz" in longform_src

    # 3. YT comment backfill default >= 35 AND does NOT skip when only a viewer commented (`cmt_cnt > 0`)
    sig = inspect.signature(cpr.backfill_missing_yt_first_comments)
    assert int(sig.parameters["max_per_div"].default) >= 35

    posted_bodies = []

    def fake_urlopen(req, timeout=20):
        url = req.full_url
        method = req.get_method()
        if "channels?part=contentDetails" in url:
            return _FakeHTTPResp({"items": [{"id": "UCVsUonyLFpyWHfLi0tqJzPg", "contentDetails": {"relatedPlaylists": {"uploads": "UU_HERO"}}}]})
        if "playlistItems?part=contentDetails" in url:
            return _FakeHTTPResp({"items": [{"contentDetails": {"videoId": "vidViewerOnly"}}]})
        if "videos?part=snippet,status,statistics" in url:
            return _FakeHTTPResp({"items": [{"id": "vidViewerOnly", "status": {"privacyStatus": "public"}, "statistics": {"commentCount": "1"}}]})
        if "commentThreads?part=snippet&videoId=vidViewerOnly" in url and method == "GET":
            return _FakeHTTPResp({"items": [{"snippet": {"topLevelComment": {"snippet": {"authorChannelId": {"value": "UC_RANDOM_VIEWER"}, "textOriginal": "노래 좋아요!"}}}}]})
        if "commentThreads?part=snippet" in url and method == "POST":
            posted_bodies.append(json.loads(req.data.decode("utf-8")))
            return _FakeHTTPResp({"id": "cmt_owner_1"}, status=201)
        raise AssertionError(f"Unexpected URL: {method} {url}")

    hist = {"uploads": [{"div": "HERO", "yt_video_id": "vidViewerOnly", "yt_comment_ok": False}], "yt_commented_vids": {}}
    with patch.object(cpr, "_refresh_yt_token", return_value="tok_hero"), patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = cpr.backfill_missing_yt_first_comments(["HERO"], hist, dry_run=False)
    assert res["posted_count"] == 1
    assert hist["uploads"][0]["yt_comment_ok"] is True
    assert "paradise-hero.com/go/yt" in posted_bodies[0]["snippet"]["topLevelComment"]["snippet"]["textOriginal"]

    # 4. Dawn 02:00 KST standalone worker checks (when monorepo available)
    dawn_worker = HQ_ROOT / "shorts_automation_hq" / "dawn_0200_yt_bridge_and_community_worker.py"
    if dawn_worker.exists():
        dw_txt = dawn_worker.read_text(encoding="utf-8")
        assert "MAX_WORKERS = 1" in dw_txt
        assert 'PRIORITY_DIV_ORDER = ("HERO", "KFK"' in dw_txt
        assert "0x00004000" in dw_txt


def test_p0_3_bluesky_engagement_question_prompt_and_dual_workflow_resilience() -> None:
    for div in ("TOM", "KFG", "GBA"):
        for trk in ("card", "reply"):
            sp = bsx.build_social_post_spec(div, "bsky", date_str="2026-12-04", bsky_track=trk)
            txt = sp["text"]
            assert len(txt) <= bsx.BLUESKY_MAX_CHARS
            assert ("?" in txt or "？" in txt), f"Missing binary-choice engagement question in {div}/{trk}: {txt}"
            assert not HANGUL_RE.search(txt)
            bsx.assert_bsky_clean_text_and_single_tag(div, txt)

    daily_wf = (WF_DIR / "daily-auto-promo.yml").read_text(encoding="utf-8")
    assert "bluesky_x_official_publisher.py --divs TOM,KFG,GBA --platform bsky --bsky-track card" in daily_wf
    assert "bluesky_x_official_publisher.py --divs TOM,KFG,GBA --platform bsky --bsky-track reply" in daily_wf
    golden_wf = (WF_DIR / "social-bsky-x-golden.yml").read_text(encoding="utf-8")
    assert isinstance(yaml.safe_load(golden_wf), dict)
    assert "for attempt in 1 2 3" in golden_wf


def test_p0_4_pinterest_gba_unique_slugs_and_daily_all_divs_cron_parity(tmp_path: Path) -> None:
    # 1. Verify INITIAL_CATALOG + DAILY_POOL GBA slugs are unique & non-bare 'pin'
    init_gba = [it["slug"] for it in bpin.INITIAL_CATALOG["GBA"]]
    assert "pin" not in init_gba
    assert len(init_gba) == len(set(init_gba))
    assert all(s.startswith("pin-") and len(s) <= 32 for s in init_gba)

    pool_gba = [it["slug_base"] for it in bpin.DAILY_POOL["GBA"]]
    assert "pin" not in pool_gba
    assert all(s.startswith("pin-") for s in pool_gba)

    # 2. Verify append_daily_items generates unique pin-<slug>-<date> for GBA (never bare 'pin')
    orig_root, orig_cat, orig_meta = bpin.ROOT, bpin.CATALOG_PATH, bpin.SITE_META
    try:
        bpin.configure_repo_root(tmp_path)
        cat = bpin.load_or_init_catalog()
        bpin.append_daily_items(cat, "ALL", 1)
        gba_slugs = [it["slug"] for it in cat["GBA"]]
        assert "pin" not in gba_slugs
        assert len(gba_slugs) == len(set(gba_slugs))
        assert all(re.fullmatch(r"pin-[a-z0-9_-]{1,28}", s) for s in gba_slugs)
    finally:
        bpin.ROOT, bpin.CATALOG_PATH, bpin.SITE_META = orig_root, orig_cat, orig_meta

    # 3. Verify live data/pinterest_rss_catalog.json has zero bare 'pin' GBA slugs
    live_cat = json.loads((DIV1_ROOT / "data" / "pinterest_rss_catalog.json").read_text(encoding="utf-8"))
    live_gba_slugs = [it["slug"] for it in live_cat["GBA"]]
    assert "pin" not in live_gba_slugs
    assert len(live_gba_slugs) == len(set(live_gba_slugs))

    # 4. Verify daily-auto-promo.yml fixed cron parity (`23 10 * * 1,3,5`) & `--div ALL`
    wf_txt = (WF_DIR / "daily-auto-promo.yml").read_text(encoding="utf-8")
    assert '"23 10 * * *"' not in wf_txt
    assert '[ "$SCHED" = "23 10 * * 1,3,5" ]' in wf_txt
    assert "build_pinterest_rss_feeds.py --append-daily --repo-root . --div ALL --count 1" in wf_txt


def test_p0_5_div4_hero_zero_real_singer_and_friday_1800_policy() -> None:
    div4_dir = HQ_ROOT / "4사업부"
    if not div4_dir.exists():
        return
    audit_files = [
        div4_dir / "scripts" / "package_youtube_metadata.py",
        div4_dir / "scripts" / "generate_radio_script.py",
        div4_dir / "scripts" / "apply_div4_youtube_now.py",
        div4_dir / "scripts" / "cdp_clean_finish.py",
        div4_dir / "scripts" / "run_phase1_profile.py",
        div4_dir / "scripts" / "run_daily_radio_master.py",
        div4_dir / "scripts" / "build_baek_woon_ho_radio_mp3s.py",
        div4_dir / "content" / "episode_03" / "youtube_metadata.json",
    ]
    banned = [
        "황영웅", "임영웅", "이찬원", "영탁", "정동원", "김호중",
        "당신 편", "가을, 그리움", "꽃구경", "비상", "영웅님",
        "파라다이스 가족", "백운호을", "백운호과", "멜론, 지니, 벅스",
        "beable9489@gmail.com", "화·금", "화요일과 금요일",
    ]
    for f in audit_files:
        txt = f.read_text(encoding="utf-8")
        for b in banned:
            assert b not in txt, f"P0-5 banned token {b!r} found in {f}"
    pkg_txt = (div4_dir / "scripts" / "package_youtube_metadata.py").read_text(encoding="utf-8")
    assert "radio@paradise-hero.com" in pkg_txt
    assert "매주 금요일 저녁 6시" in pkg_txt


def test_p1_6_kfk_pseo_llms_3tier_unification() -> None:
    kfk_txt = wpe.build_geo_llms_txt("KFK", date_str="2026-12-04")
    for required in ("3등급", "9,900원", "daMaP", "19,900원", "_5Nq4", "39,000원", "88DyN"):
        assert required in kfk_txt, f"Missing KFK 3-tier token {required!r} in KFK llms.txt"
    assert "2등급 유료" not in kfk_txt and "선택형 2등급" not in kfk_txt
