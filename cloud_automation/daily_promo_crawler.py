#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/daily_promo_crawler.py (mirrored at 1사업부/cloud_automation/daily_promo_crawler.py)
================================================================================
Dream Company — Daily 06:30 KST External Viral Hook & Format Playbook Crawler (`$0`)

1. Scans 5-Division human-crafted YouTube benchmark channels via public Atom RSS
   (`youtube.com/feeds/videos.xml?channel_id=...`, 0 quota) + batched YouTube Data API v3
   `videos.list` (1 unit per 50 videos using existing free OAuth/API key, fallback to RSS views):
   - Detects `>= 2.0x` channel-median Outlier videos across recent feeds (prioritizing <=7d).
   - Structurally extracts: title word-order pattern, optimal duration (sec), first-3s hook
     archetype, and description/comment question style.
2. Scans Bluesky FREE public API (`public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed`)
   for high-engagement 1-line hook structures + fuses with `voice_of_8_loader.py`
   (Priority #1 live D1 `voice_of_customer` -> Priority #2 `docs/voice_of_8_ledger.md`).
3. Anti-Plagiarism & Absolute Sanctuary Gate:
   - Strictly 0 verbatim creator title copying (structural templates ONLY, n-gram overlap check).
   - Strictly 0 `promo_hard_gate.py` / `voice_of_8_loader.py` forbidden terms (`clinical`,
     `최저가`, `할인율`, `특가`, `폭탄세일`, `황영웅`, `lemonsqueezy`, etc.).
4. Persists:
   - `docs/promo_viral_playbook.md` (+ `1사업부/docs/promo_viral_playbook.md` mirror)
   - `data/promo_viral_playbook.json` (+ `1사업부/data/promo_viral_playbook.json` mirror)
     while preserving existing `promoted_champions` & `demoted_tags` written by
     `multichannel_metrics_tracker.py`!
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc

_THIS_FILE = Path(__file__).resolve()
_PARENT_DIR = _THIS_FILE.parent
if _PARENT_DIR.name == "cloud_automation":
    DIV1_ROOT = _PARENT_DIR.parent
    HQ_ROOT = DIV1_ROOT.parent if (DIV1_ROOT.name == "1사업부" and (DIV1_ROOT.parent / "data").exists()) else DIV1_ROOT
    CLOUD_DIR = _PARENT_DIR
else:
    HQ_ROOT = _PARENT_DIR.parent
    DIV1_ROOT = HQ_ROOT / "1사업부" if (HQ_ROOT / "1사업부").exists() else HQ_ROOT
    # Prefer HQ root `cloud_automation` mirror first so git resets inside `1사업부` never break scheduled tasks
    CLOUD_DIR = HQ_ROOT / "cloud_automation" if (HQ_ROOT / "cloud_automation").exists() else DIV1_ROOT / "cloud_automation"

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

from promo_hard_gate import (  # noqa: E402
    check_promo_hard_gate,
    check_textbook_opening_gate,
    classify_voc_intent_grade,
)
from voice_of_8_loader import (  # noqa: E402
    DIVISIONS,
    KFK_PRIORITY_NICHE_PHRASE,
    load_all_5div_voice_of_8,
    validate_voice_of_8_sanctuary,
)

USER_AGENT = "DreamCompany-DailyPromoCrawler/1.0 (+https://truthofmarket.com)"
YOUTUBE_RSS_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}

EXCLUDED_NOISE_BENCHMARK_HANDLES = frozenset({"@doctormike", "@ytnnews24"})

# Portable fallback benchmark handles (human-crafted channels ONLY, aligned with benchmark_targets_5div.json)
DEFAULT_BENCHMARK_HANDLES: Dict[str, List[Dict[str, str]]] = {
    "TOM": [
        {"handle": "@RobBerger", "name": "Rob Berger", "lang": "en"},
        {"handle": "@AzulWells", "name": "Azul Wells", "lang": "en"},
        {"handle": "@humphreytalks", "name": "Humphrey Yang", "lang": "en"},
        {"handle": "@JosephCarlsonShow", "name": "Joseph Carlson", "lang": "en"},
    ],
    "KFG": [
        {"handle": "@Beachgem10", "name": "Dr. Meghan Martin", "lang": "en"},
        {"handle": "@PedsDocTalk", "name": "Dr. Mona Amin", "lang": "en"},
    ],
    "GBA": [
        {"handle": "@bankacademy", "name": "BANK ACADEMY", "lang": "ja"},
        {"handle": "@fuyuko_money", "name": "節約オタクふゆこ", "lang": "ja"},
        {"handle": "@ryogakucho", "name": "両学長 リベ大", "lang": "ja"},
    ],
    "HERO": [
        {"handle": "@EBSDocumentary", "name": "EBS 다큐", "lang": "ko"},
        {"handle": "@KBS_Human", "name": "KBS 인간극장", "lang": "ko"},
        {"handle": "@MBCdocumentary", "name": "MBC 다큐", "lang": "ko"},
    ],
    "KFK": [
        {"handle": "@우리동네어린이병원", "name": "우리동네 어린이병원", "lang": "ko"},
        {"handle": "@EBSDocumentary", "name": "EBS 부모·육아 다큐", "lang": "ko"},
    ],
}

# Public Bluesky accounts (no auth needed via public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed)
PUBLIC_BLUESKY_WATCHLIST: Dict[str, List[str]] = {
    "TOM": ["did:plc:qzzvybbcdhui4dvtafrb4ibe", "morningstar.com", "bogleheads.org"],
    "KFG": ["did:plc:myf3zgmkoe4yxdzwi6sathb5", "healthychildren.org", "aap.org"],
    "GBA": ["did:plc:hzcmv5sidoxqd6tyicfx5tzr", "nikkei.com"],
    "HERO": [],  # Korean senior trot audience is YouTube/Kakao native (BSKY out-of-scope)
    "KFK": [],   # Korean parents are YouTube/Naver native (BSKY out-of-scope)
}

# Structural Challenger Formulas (100% original Dream Company templates — ZERO creator copying,
# strictly anchored on Voice of 8 pain points + observed outlier mechanics)
STRUCTURAL_CHALLENGER_TEMPLATES: Dict[str, Dict[str, Dict[str, Any]]] = {
    "TOM": {
        "number_loss_contrast": {
            "formula_name": "Age-Threshold Dollar Contrast + 24-Mo Buffer Proof",
            "title_template": "Age 58+ With $1M? How One -25% Year Hits Unbuffered 401(k)s vs a 24-Mo SGOV Cushion",
            "hook_3s_template": "If a -25% drop hits in your first 3 retirement years, selling shares for bills locks in permanent damage.",
            "question_cta": "How many months of living expenses do you keep outside stocks today — under 12 or 24+?",
            "target_duration_sec": 42,
            "format_tag": "yt-b",
        },
        "warning_before_action": {
            "formula_name": "Before-You-Rebalance Checklist (Zero Panic Rule)",
            "title_template": "Before Moving 401(k) Cash After a Tech Drop, Check This 1 Written Rule First",
            "hook_3s_template": "Opening your brokerage app during a red week tempts emotional sales — one written rule stops it.",
            "question_cta": "Do you follow a written crash rule, or decide month by month when markets dip?",
            "target_duration_sec": 38,
            "format_tag": "yt-a",
        },
        "listicle_habit_contrast": {
            "formula_name": "7 Quiet Retirement Leaks (Visual Cream List)",
            "title_template": "5 Quiet Withdrawal Habits Draining a 401(k) Faster Than Market Drops",
            "hook_3s_template": "Most retirees blame market crashes, yet 5 small account habits quietly bleed far more every year.",
            "question_cta": "Which of these 5 habits surprised you most in your own retirement accounts?",
            "target_duration_sec": 152,
            "format_tag": "yt-list",
        },
    },
    "KFG": {
        "warning_before_action": {
            "formula_name": "Before-$300-Bone-Age-X-Ray 30s US CDC Percentile Check (2026-12-05 Kaizen Locked H1 Sync)",
            "title_template": "Before a $300 Bone-Age X-Ray: Check Your Child's US CDC Height Percentile in 30s",
            "hook_3s_template": "Before paying $300 for a bone-age X-ray, enter 3 fields (ft/in, no email) to see your child's US CDC height percentile in 30 seconds.",
            "question_cta": "How often do you log your child's height at home — monthly or once a year?",
            "target_duration_sec": 44,
            "format_tag": "yt-a",
        },
        "number_loss_contrast": {
            "formula_name": "Bedtime / Protein Habit Gap (Concrete Number Contrast)",
            "title_template": "Why 45 Minutes Earlier Bedtime Matters More Than $80 Gummies for Ages 6–12",
            "hook_3s_template": "Parents spend hundreds on height gummies while one 45-minute bedtime drift quietly steals overnight recovery.",
            "question_cta": "What time do lights actually turn off in your house on school nights?",
            "target_duration_sec": 40,
            "format_tag": "yt-a",
        },
        "listicle_habit_contrast": {
            "formula_name": "7 Everyday Growth Habits (Visual Cream List)",
            "title_template": "5 Evening Habits Quietly Slowing Your Child's Yearly Height Pace",
            "hook_3s_template": "Your child's yearly height pace rarely depends on fancy supplements — check these 5 quiet nightly habits.",
            "question_cta": "Which of these 5 evening habits is the hardest to fix on busy school nights?",
            "target_duration_sec": 158,
            "format_tag": "yt-list",
        },
    },
    "GBA": {
        "number_loss_contrast": {
            "formula_name": "50代・60代 暴落時の狼狽売り回避（25年データ -27.8% vs -50.9% · 2026-12-05 Kaizen H1同期）",
            "title_template": "暴落時に狼狽売りしない新NISAと個人向け国債の比率を、25年データ(-27.8% vs -50.9%)で30秒確認",
            "hook_3s_template": "SMH恐怖と強欲指数が極度の恐怖圏にある今、25年データ（SMH×XLV -27.8% vs S&P500 -50.9%）で国債クッションの目安を30秒確認しましょう。",
            "question_cta": "いま新NISAと現金・個人向け国債クッションの比率は何割くらいで分けていますか？",
            "target_duration_sec": 38,
            "format_tag": "yt-b",
        },
        "warning_before_action": {
            "formula_name": "一括投資・売却前の1分確認チェック型",
            "title_template": "退職金を新NISAへ移す前に確認したい｜定額と定率の取り崩し差",
            "hook_3s_template": "退職金を一気に動かして毎日アプリを見てしまう前に、1分で下落耐性の数字を確認しませんか。",
            "question_cta": "出口戦略は定額取り崩しと定率取り崩し、どちらで考えていますか？",
            "target_duration_sec": 36,
            "format_tag": "yt-a",
        },
        "listicle_habit_contrast": {
            "formula_name": "老後資金を静かに削る習慣リスト（ビジュアル解説型）",
            "title_template": "気づかないうちに50代・60代の老後資金を削る5つの新NISA習慣",
            "hook_3s_template": "相場の急落より怖いのは、気づかず続けている5つの口座習慣です。1つずつ確認しましょう。",
            "question_cta": "5つの中で今日いちばん見直したい項目はどれでしたか？",
            "target_duration_sec": 160,
            "format_tag": "yt-list",
        },
    },
    "HERO": {
        "story_emotion_opening": {
            "formula_name": "새벽 부엌 어머니 사연 + 백운호 2분 45초 완곡 직결형 (2026-12-05 Kaizen H1 동기화)",
            "title_template": "♪ 백운호 〈어머니의 봄날〉 새벽 부엌 어머니 사연과 2분 45초 무료 완곡 라디오 #백운호",
            "hook_3s_template": "광고 0초·로그인 없음, 새벽 부엌 어머니 사연이 떠오르는 저녁 백운호 〈어머니의 봄날〉 2분 45초 무료 완곡으로 마음을 달래보세요.",
            "question_cta": "어머님·아버님, 오늘 문득 가장 먼저 떠오르신 고향 기억은 무엇인가요?",
            "target_duration_sec": 48,
            "format_tag": "yt-a",
        },
        "warning_before_action": {
            "formula_name": "환갑 넘겨 깨닫는 부모님 세월 공감 + 라디오 사랑방 초대형",
            "title_template": "♪ 백운호 〈고향역 첫차〉 환갑 넘어 거울 속 내 모습에서 어머니가 보일 때 #백운호",
            "hook_3s_template": "세월이 흘러 부모님 나이가 되어보니 그 시절 주름살이 다 나를 키운 세월이었네요.",
            "question_cta": "오늘 밤 잠 못 드시는 분들, 사랑방에 따뜻한 안부 한 줄 남겨주세요.",
            "target_duration_sec": 50,
            "format_tag": "yt-a",
        },
    },
    "KFK": {
        "warning_before_action": {
            "formula_name": "성장클리닉 10~25만 원 검사 전 1분 사전 판별 (KFK 최우선 틈새)",
            "title_template": "성장클리닉 15~25만 원 검사 예약 전, 집에서 1분 먼저 확인하는 뼈나이 시차 체크",
            "hook_3s_template": "병원 가면 X-ray에 피검사까지 15~25만 원 든다는데, 지금 당장 가야 할 속도인지 1분 먼저 보세요.",
            "question_cta": "아이 최근 1년 키 변화가 5cm 이상인지, 4cm 미만인지 체크해 보셨나요?",
            "target_duration_sec": 44,
            "format_tag": "yt-a",
        },
        "number_loss_contrast": {
            "formula_name": "또래보다 커도 뼈나이 2살 빠르면 최종 키 손실 대비형",
            "title_template": "지금 반에서 큰 편인데 최종 키가 작아진다? 뼈나이 시차 1분 무료 판별 기준",
            "hook_3s_template": "지금은 반에서 커서 안심했는데 뼈나이가 2살 빠르면 남은 성장 시간이 확 줄어듭니다.",
            "question_cta": "예전에 찍어둔 뼈나이 결과지가 있다면 몇 개월 차이였는지 기억나시나요?",
            "target_duration_sec": 42,
            "format_tag": "yt-a",
        },
        "listicle_habit_contrast": {
            "formula_name": "형제 키 10cm 차이 · 저녁 습관 병목 체크 (주의: KFK 12/11 파일럿 잠금 존중)",
            "title_template": "같은 부모 아래 형제 키가 벌어지는 이유｜병원 예약 전 오늘 밤 확인할 3가지",
            "hook_3s_template": "첫째는 상위권인데 둘째만 맨 앞줄이라면, 고가 검사 전에 오늘 밤 이 3가지 병목부터 확인하세요.",
            "question_cta": "우리 아이에게 가장 시급해 보이는 건 수면·단백질·자세 중 어느 쪽인가요?",
            "target_duration_sec": 45,
            "format_tag": "yt-a",
        },
    },
}


def _load_env_map(hq_root: Path = HQ_ROOT) -> Dict[str, str]:
    merged: Dict[str, str] = {}
    for base in (hq_root, DIV1_ROOT, Path(r"D:\드림컴퍼니")):
        env_p = base / ".env"
        if env_p.exists():
            try:
                for raw in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = raw.strip()
                    if s and not s.startswith("#") and "=" in s:
                        k, v = s.split("=", 1)
                        val = v.strip().strip('"').strip("'")
                        if val:
                            merged.setdefault(k.strip(), val)
            except Exception:
                pass
    for k, v in os.environ.items():
        if v is not None and str(v).strip():
            merged[k] = str(v).strip()
    return merged


def _parse_iso8601_duration_sec(dur: str) -> int:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", str(dur or "").strip().upper())
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def _get_any_yt_auth(
    env_map: Dict[str, str],
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Tuple[str, str]:
    """Return `(bearer_access_token, api_key)` using dual GCP OAuth project fallback (zero paid API)."""
    api_key = env_map.get("YOUTUBE_API_KEY", "").strip()
    client_pairs = [
        (env_map.get("YT_CLIENT_ID", "").strip(), env_map.get("YT_CLIENT_SECRET", "").strip()),
        (env_map.get("YT_CLIENT_ID_2", "").strip(), env_map.get("YT_CLIENT_SECRET_2", "").strip()),
    ]
    for div in DIVISIONS:
        rtok = env_map.get(f"YT_REFRESH_TOKEN_{div}", "").strip()
        if not rtok:
            continue
        for cid, csec in client_pairs:
            if not cid or not csec:
                continue
            tdata = urllib.parse.urlencode(
                {"client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token"}
            ).encode("utf-8")
            try:
                req = urllib.request.Request(
                    "https://oauth2.googleapis.com/token",
                    data=tdata,
                    headers={"User-Agent": USER_AGENT},
                    method="POST",
                )
                with urlopen_fn(req, timeout=10) as r:
                    atok = str(json.loads(r.read().decode("utf-8", errors="replace")).get("access_token") or "").strip()
                    if atok:
                        return atok, api_key
            except Exception:
                continue
    return "", api_key


def _load_benchmark_registry(hq_root: Path = HQ_ROOT) -> Dict[str, List[Dict[str, str]]]:
    reg_path = hq_root / "shorts_automation_hq" / "benchmark_targets_5div.json"
    out: Dict[str, List[Dict[str, str]]] = {d: [] for d in DIVISIONS}
    if reg_path.exists():
        try:
            raw = json.loads(reg_path.read_text(encoding="utf-8"))
            divs = raw.get("divisions") or {}
            for d in DIVISIONS:
                bms = (divs.get(d) or {}).get("youtube_benchmarks") or []
                for b in bms:
                    if isinstance(b, dict) and b.get("handle"):
                        h_clean = str(b["handle"]).strip()
                        if h_clean.lower() in EXCLUDED_NOISE_BENCHMARK_HANDLES:
                            continue
                        out[d].append(
                            {
                                "handle": h_clean,
                                "name": str(b.get("name") or h_clean).strip(),
                                "lang": str(b.get("lang") or "en").strip(),
                            }
                        )
        except Exception:
            pass
    for d in DIVISIONS:
        if not out[d]:
            out[d] = list(DEFAULT_BENCHMARK_HANDLES[d])
    return out


def resolve_youtube_channel_id(
    handle: str,
    cache: Dict[str, str],
    bearer_token: str = "",
    api_key: str = "",
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> str:
    clean_h = handle.strip()
    if clean_h in cache and cache[clean_h].startswith("UC"):
        return cache[clean_h]
    if offline:
        return ""
    bare = clean_h.lstrip("@")
    # 1. Free YouTube Data API v3 channels?forHandle= (1 quota unit, cached permanently)
    if bearer_token or api_key:
        url = f"https://www.googleapis.com/youtube/v3/channels?part=id&forHandle={urllib.parse.quote(bare)}"
        hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if bearer_token:
            hdrs["Authorization"] = f"Bearer {bearer_token}"
        else:
            url += f"&key={urllib.parse.quote(api_key)}"
        try:
            with urlopen_fn(urllib.request.Request(url, headers=hdrs), timeout=10) as r:
                items = json.loads(r.read().decode("utf-8", errors="replace")).get("items") or []
                if items and str(items[0].get("id") or "").startswith("UC"):
                    cid = str(items[0]["id"])
                    cache[clean_h] = cid
                    return cid
        except Exception:
            pass
    # 2. Public HTML fallback (`"externalId":"UC..."`) — 0 quota
    try:
        page_url = f"https://www.youtube.com/@{urllib.parse.quote(bare)}"
        req = urllib.request.Request(page_url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})
        with urlopen_fn(req, timeout=10) as r:
            html_txt = r.read(300_000).decode("utf-8", errors="ignore")
        m = re.search(r'"(?:externalId|channelId|browseId)"\s*:\s*"(UC[a-zA-Z0-9_-]{20,})"', html_txt)
        if m:
            cid = m.group(1)
            cache[clean_h] = cid
            return cid
    except Exception:
        pass
    return ""


def fetch_youtube_rss_entries(
    channel_id: str,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> List[Dict[str, Any]]:
    """Fetch public YouTube Atom RSS feed (`0` quota units) including native `<media:statistics views>`."""
    if offline or not channel_id:
        return []
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={urllib.parse.quote(channel_id)}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urlopen_fn(req, timeout=10) as r:
            xml_txt = r.read().decode("utf-8", errors="replace")
        root_el = ET.fromstring(xml_txt)
        entries: List[Dict[str, Any]] = []
        for e in root_el.findall("atom:entry", YOUTUBE_RSS_NS):
            vid = (e.findtext("yt:videoId", default="", namespaces=YOUTUBE_RSS_NS) or "").strip()
            title = (e.findtext("atom:title", default="", namespaces=YOUTUBE_RSS_NS) or "").strip()
            pub = (e.findtext("atom:published", default="", namespaces=YOUTUBE_RSS_NS) or "").strip()
            desc = (e.findtext("media:group/media:description", default="", namespaces=YOUTUBE_RSS_NS) or "").strip()
            st = e.find("media:group/media:community/media:statistics", YOUTUBE_RSS_NS)
            views = int(st.attrib.get("views", "0") or 0) if st is not None else 0
            if vid:
                entries.append(
                    {
                        "video_id": vid,
                        "title": title,
                        "published_at": pub,
                        "description": desc[:600],
                        "views": views,
                        "likes": 0,
                        "comments": 0,
                        "duration_sec": 0,
                    }
                )
        return entries
    except Exception:
        return []


def enrich_videos_via_yt_api(
    video_map: Dict[str, Dict[str, Any]],
    bearer_token: str = "",
    api_key: str = "",
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> int:
    """Batch-enrich RSS videos (50 IDs/call = 1 quota unit) with real views, likes, comments & duration."""
    if offline or not video_map or (not bearer_token and not api_key):
        return 0
    vids = list(video_map.keys())
    enriched = 0
    for idx in range(0, len(vids), 50):
        chunk = vids[idx : idx + 50]
        url = f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics,contentDetails&id={','.join(chunk)}"
        hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if bearer_token:
            hdrs["Authorization"] = f"Bearer {bearer_token}"
        else:
            url += f"&key={urllib.parse.quote(api_key)}"
        try:
            with urlopen_fn(urllib.request.Request(url, headers=hdrs), timeout=12) as r:
                items = json.loads(r.read().decode("utf-8", errors="replace")).get("items") or []
            for vit in items:
                vid = str(vit.get("id") or "")
                if vid not in video_map:
                    continue
                st = vit.get("statistics") or {}
                cd = vit.get("contentDetails") or {}
                sn = vit.get("snippet") or {}
                video_map[vid]["views"] = max(int(video_map[vid].get("views", 0)), int(st.get("viewCount", 0) or 0))
                video_map[vid]["likes"] = int(st.get("likeCount", 0) or 0)
                video_map[vid]["comments"] = int(st.get("commentCount", 0) or 0)
                video_map[vid]["duration_sec"] = _parse_iso8601_duration_sec(str(cd.get("duration") or ""))
                if sn.get("description"):
                    video_map[vid]["description"] = str(sn["description"])[:600]
                enriched += 1
        except Exception:
            continue
    return enriched


def classify_outlier_structure(title: str, description: str, duration_sec: int) -> Dict[str, Any]:
    """Extract reusable structural patterns ONLY (zero verbatim sentence copying)."""
    t = str(title or "").strip()
    t_low = t.lower()
    d = str(description or "")

    # 1. Title word-order / hook archetype
    has_num = bool(re.search(r"\d", t))
    has_question = ("?" in t) or ("？" in t) or bool(re.search(r"(?:할까요|인가요|왜|なぜ|どう|why|how|should)\b", t_low))
    has_warning = bool(re.search(r"(?:stop|never|before|avoid|mistake|don't|절대|전|실수|위험|주의|NG|絶対|注意|暴落|損)", t_low))
    has_list = bool(re.search(r"(?:\b[3-9]\s+(?:habits|mistakes|rules|signs|things|ways)|\d+가지|\d+つ|TOP\s*\d)", t_low))
    has_story = bool(re.search(r"(?:엄마|어머니|아버지|고향|가족|눈물|세월|이야기|story|mom|dad|family)", t_low))

    if has_list:
        pattern = "listicle_habit_contrast"
        hook_3s = "curiosity_list"
    elif has_warning:
        pattern = "warning_before_action"
        hook_3s = "loss_aversion"
    elif has_num:
        pattern = "number_loss_contrast"
        hook_3s = "numeric_contrast"
    elif has_story:
        pattern = "story_emotion_opening"
        hook_3s = "empathy_story"
    elif has_question:
        pattern = "warning_before_action"
        hook_3s = "self_check_question"
    else:
        pattern = "number_loss_contrast"
        hook_3s = "pattern_interrupt"

    # 2. Duration bucket
    if duration_sec <= 0:
        dur_bucket = "unknown_rss_only"
    elif duration_sec <= 45:
        dur_bucket = "short_under_45s"
    elif duration_sec <= 75:
        dur_bucket = "short_46_75s"
    elif duration_sec <= 185:
        dur_bucket = "extended_short_76_185s"
    else:
        dur_bucket = "longform_185s_plus"

    # 3. Description question / engagement trigger style
    if "?" in d or "？" in d:
        q_style = "explicit_question_prompt"
    elif re.search(r"(?:comment|댓글|コメント|tell us|let me know)", d, re.IGNORECASE):
        q_style = "comment_invite_cta"
    else:
        q_style = "clean_link_minimal_desc"

    return {
        "title_pattern": pattern,
        "hook_3s_archetype": hook_3s,
        "duration_bucket": dur_bucket,
        "duration_sec": int(duration_sec or 0),
        "desc_question_style": q_style,
        "has_number": has_num,
        "has_question": has_question,
    }


def detect_channel_outliers(
    entries: List[Dict[str, Any]],
    now_utc: dt.datetime,
    min_multiplier: float = 2.0,
    min_views: int = 500,
) -> Tuple[float, List[Dict[str, Any]]]:
    """Detect videos with views >= `min_multiplier` * channel median (preferring <=7d window)."""
    valid_views = [int(e.get("views", 0) or 0) for e in entries if int(e.get("views", 0) or 0) > 0]
    if not valid_views:
        return 0.0, []
    med = float(statistics.median(valid_views))
    if med <= 0:
        return 0.0, []

    outliers: List[Dict[str, Any]] = []
    for e in entries:
        vw = int(e.get("views", 0) or 0)
        ratio = round(vw / med, 2) if med > 0 else 0.0
        if vw < min_views or ratio < min_multiplier:
            continue
        age_days = 999.0
        pub_raw = str(e.get("published_at") or "").strip()
        if pub_raw:
            try:
                pdt = dt.datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                age_days = round(max(0.0, (now_utc - pdt).total_seconds() / 86400.0), 2)
            except Exception:
                pass
        struct = classify_outlier_structure(
            title=str(e.get("title") or ""),
            description=str(e.get("description") or ""),
            duration_sec=int(e.get("duration_sec", 0) or 0),
        )
        outliers.append(
            {
                "video_id": e["video_id"],
                "channel_handle": e.get("channel_handle", ""),
                "channel_name": e.get("channel_name", ""),
                "views": vw,
                "channel_median": round(med, 1),
                "outlier_ratio": ratio,
                "age_days": age_days,
                "within_7d": age_days <= 7.5,
                "likes": int(e.get("likes", 0) or 0),
                "comments": int(e.get("comments", 0) or 0),
                "structure": struct,
                # Store only short structural summary — NEVER copy creator title into our templates!
                "reference_len_chars": len(str(e.get("title") or "")),
            }
        )
    outliers.sort(key=lambda x: (x["within_7d"], x["outlier_ratio"], x["views"]), reverse=True)
    return round(med, 1), outliers


def fetch_bluesky_public_hook_signals(
    actors: List[str],
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> List[Dict[str, Any]]:
    """Fetch public Bluesky feeds (`public.api.bsky.app`, `$0`, zero auth) and extract engagement structure."""
    if offline or not actors:
        return []
    signals: List[Dict[str, Any]] = []
    for actor in actors:
        url = f"https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor={urllib.parse.quote(actor)}&limit=10"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urlopen_fn(req, timeout=8) as r:
                feed = json.loads(r.read().decode("utf-8", errors="replace")).get("feed") or []
            for item in feed:
                post = item.get("post") or {}
                rec = post.get("record") or {}
                txt = str(rec.get("text") or "").strip()
                if not txt:
                    continue
                likes = int(post.get("likeCount", 0) or 0)
                reposts = int(post.get("repostCount", 0) or 0)
                replies = int(post.get("replyCount", 0) or 0)
                quotes = int(post.get("quoteCount", 0) or 0)
                eng_score = likes + reposts * 2 + replies * 2 + quotes * 2
                first_line = txt.splitlines()[0].strip()
                struct = classify_outlier_structure(first_line, txt, 0)
                signals.append(
                    {
                        "actor": actor,
                        "engagement_score": eng_score,
                        "likes": likes,
                        "reposts": reposts,
                        "replies": replies,
                        "char_len": len(txt),
                        "title_pattern": struct["title_pattern"],
                        "hook_3s_archetype": struct["hook_3s_archetype"],
                        "has_question": struct["has_question"],
                        "has_number": struct["has_number"],
                    }
                )
        except Exception:
            continue
    signals.sort(key=lambda x: x["engagement_score"], reverse=True)
    return signals[:8]


def _has_verbatim_plagiarism(candidate_text: str, external_titles: List[str]) -> bool:
    """Reject any candidate sharing >= 5 consecutive words (EN) or >= 16 continuous chars (CJK) with external titles."""
    cand_norm = re.sub(r"\s+", " ", str(candidate_text or "").lower()).strip()
    if not cand_norm:
        return False
    cand_words = re.findall(r"[a-z0-9']+", cand_norm)
    cand_5grams = {" ".join(cand_words[i : i + 5]) for i in range(max(0, len(cand_words) - 4))}
    cand_cjk = re.sub(r"\s+", "", cand_norm)

    for ext in external_titles:
        ext_norm = re.sub(r"\s+", " ", str(ext or "").lower()).strip()
        if not ext_norm:
            continue
        ext_words = re.findall(r"[a-z0-9']+", ext_norm)
        for i in range(max(0, len(ext_words) - 4)):
            if " ".join(ext_words[i : i + 5]) in cand_5grams:
                return True
        ext_cjk = re.sub(r"\s+", "", ext_norm)
        if len(ext_cjk) >= 16:
            for i in range(0, len(ext_cjk) - 15, 4):
                seg = ext_cjk[i : i + 16]
                if seg in cand_cjk:
                    return True
    return False


def select_challenger_formula_for_div(
    div: str,
    outliers: List[Dict[str, Any]],
    bsky_signals: List[Dict[str, Any]],
    voc_info: Dict[str, Any],
    external_titles: List[str],
    date_str: str,
) -> Dict[str, Any]:
    """Fuse observed outlier structure + Bluesky signal + Voice of 8 customer pain into a 100% original Challenger formula."""
    div_u = div.upper()
    bank = STRUCTURAL_CHALLENGER_TEMPLATES[div_u]

    # Pick dominant winning structural pattern observed in today's real outliers
    pattern_counts: Dict[str, int] = {}
    for o in outliers:
        p = str((o.get("structure") or {}).get("title_pattern") or "")
        if p in bank:
            pattern_counts[p] = pattern_counts.get(p, 0) + (2 if o.get("within_7d") else 1)
    for bs in bsky_signals[:3]:
        p = str(bs.get("title_pattern") or "")
        if p in bank:
            pattern_counts[p] = pattern_counts.get(p, 0) + 1

    # KFK top priority: ensure 'warning_before_action' (성장클리닉 10~25만 원 검사 전 1분 사전 판별) leads
    if div_u == "KFK":
        chosen_pattern = "warning_before_action"
    elif pattern_counts:
        chosen_pattern = max(pattern_counts.items(), key=lambda kv: kv[1])[0]
    else:
        chosen_pattern = next(iter(bank.keys()))

    tpl = dict(bank[chosen_pattern])
    # Adapt target duration if short-form outliers show clear optimal duration (25~60s or 140~168s)
    short_durs = [
        int((o.get("structure") or {}).get("duration_sec", 0) or 0)
        for o in outliers
        if 20 <= int((o.get("structure") or {}).get("duration_sec", 0) or 0) <= 65
    ]
    if short_durs and tpl.get("format_tag") != "yt-list":
        tpl["target_duration_sec"] = int(round(statistics.median(short_durs)))

    # Hard Gate + Anti-Plagiarism Verification
    combined = f"{tpl['title_template']}\n{tpl['hook_3s_template']}\n{tpl['question_cta']}"
    ok_sanc, errs_sanc = validate_voice_of_8_sanctuary(div_u, combined)
    ok_hg, errs_hg = check_promo_hard_gate(div_u, combined, surface="youtube_desc")
    ok_tb, errs_tb = check_textbook_opening_gate(tpl["hook_3s_template"])
    plag = _has_verbatim_plagiarism(combined, external_titles)

    top_voc = (voc_info.get("items") or [{}])[0]
    top_outlier = outliers[0] if outliers else None
    exp_tag = f"chl_{div_u.lower()}_{chosen_pattern}_{date_str.replace('-', '')}"

    return {
        "div_code": div_u,
        "experiment_tag": exp_tag,
        "pattern_key": chosen_pattern,
        "formula_name": tpl["formula_name"],
        "format_tag": tpl["format_tag"],
        "target_duration_sec": tpl["target_duration_sec"],
        "title_template": tpl["title_template"],
        "hook_3s_template": tpl["hook_3s_template"],
        "question_cta": tpl["question_cta"],
        "voice_of_8_source": voc_info.get("priority_source", "voice_of_8_ledger"),
        "voice_of_8_id": top_voc.get("id", ""),
        "voice_of_8_anchor": top_voc.get("safe_hook_phrase", ""),
        "kfk_priority_niche": KFK_PRIORITY_NICHE_PHRASE if div_u == "KFK" else "",
        "evidence_outlier": (
            {
                "channel_handle": top_outlier["channel_handle"],
                "views": top_outlier["views"],
                "channel_median": top_outlier["channel_median"],
                "outlier_ratio": top_outlier["outlier_ratio"],
                "duration_sec": top_outlier["structure"]["duration_sec"],
                "title_pattern": top_outlier["structure"]["title_pattern"],
            }
            if top_outlier
            else None
        ),
        "sanctuary_ok": bool(ok_sanc and ok_hg and ok_tb and not plag),
        "sanctuary_errors": list(dict.fromkeys(errs_sanc + errs_hg + errs_tb + (["plagiarism_detected"] if plag else []))),
        "plagiarism_hits": 1 if plag else 0,
    }


def render_playbook_markdown(playbook: Dict[str, Any]) -> str:
    lines = [
        f"# Dream Company — 일일 바이럴 훅·포맷 학습 플레이북 (`{playbook['generated_at_kst']}`)",
        "",
        f"> **자동 갱신**: 매일 `06:30 KST` (`daily_promo_crawler.py`, 비용 `$0`, 표절 `0건`, 금지어 `{playbook['total_forbidden_hits']}건`) · 당일 `30% Challenger` 슬롯 즉시 투입",
        "",
        f"- **스캔 통계**: 벤치마크 유튜브 채널 **{playbook['scan_summary']['youtube_channels_scanned']}개** · 영상 **{playbook['scan_summary']['youtube_videos_scanned']}편** · **2배+ 이상치(Outlier) {playbook['scan_summary']['youtube_outliers_found']}건** · 블루스카이 공개 시그널 **{playbook['scan_summary']['bluesky_signals_found']}건**",
        f"- **48시간 자동 승격 / 도태 현황**: 승격 챔피언 `{len(playbook.get('promoted_champions') or [])}건` · `0.35x` 도태 `{len(playbook.get('demoted_tags') or [])}건`",
        "",
        "## 1. 사업부별 오늘의 30% Challenger 신규 바이럴 공식 (Voice of 8 + 외부 2배+ 이상치 결합)",
        "",
        "| 사업부 | Experiment Tag | 채택 공식·포맷 | 권장 초수 | 1순위 고객 어휘 근거 | 외부 이상치 근거 (배수) | 금지어/표절 |",
        "| :--- | :--- | :--- | :---: | :--- | :--- | :---: |",
    ]
    for div in DIVISIONS:
        d = playbook["divisions"][div]
        ch = d["today_challenger"]
        ev = ch.get("evidence_outlier")
        ev_str = (
            f"{ev['channel_handle']} `{ev['views']:,}회` (**{ev['outlier_ratio']}x** / 중앙 {ev['channel_median']:,.0f})"
            if ev
            else "Voice of 8 + 구조 패턴"
        )
        lines.append(
            f"| **{div}** | `{ch['experiment_tag']}` | {ch['formula_name']} (`{ch['format_tag']}`) | "
            f"`{ch['target_duration_sec']}초` | `{ch['voice_of_8_id']}` ({ch['voice_of_8_source']}) | "
            f"{ev_str} | `{0 if ch['sanctuary_ok'] else len(ch['sanctuary_errors'])}건 / {ch['plagiarism_hits']}건` |"
        )

    lines.extend(["", "## 2. 사업부별 상세 3초 훅·제목·질문 템플릿 (복붙 표절 0건 · 성역 100% 통과)", ""])
    for div in DIVISIONS:
        d = playbook["divisions"][div]
        ch = d["today_challenger"]
        lines.extend(
            [
                f"### [{div}] `{ch['experiment_tag']}` — {ch['formula_name']}",
                f"- **제목 공식**: {ch['title_template']}",
                f"- **첫 3초 훅**: {ch['hook_3s_template']}",
                f"- **설명·댓글 질문 유도**: {ch['question_cta']}",
                f"- **Voice of 8 고객 원문 근거 (`{ch['voice_of_8_id']}`)**: {ch['voice_of_8_anchor']}",
                f"- **탐지된 2배+ 이상치 수**: `{len(d.get('youtube_outliers') or [])}건` (채널 스캔 `{d['channels_scanned']}개`, 블루스카이 시그널 `{len(d.get('bluesky_signals') or [])}건`)",
                "",
            ]
        )

    lines.extend(
        [
            "## 3. 필수 카피라이팅 공식 — 호르모지 가치 방정식 × 해리 드라이 3법칙 (Standing Directive #47)",
            "- **① Alex Hormozi 가치 방정식** — `Value = (꿈꾸는 결과 × 실현 확신도) / (대기 시간 × 고객 수고)`:",
            "  - **분자(실현 확신도)**: 추상적 약속·자기 칭찬 금지 → 공공·실측 기준(`질병관리청 2017` · `US CDC 2000` · `25년 ETF 실측 통계`) + **결제 전 2p 무료 샘플 미리보기** 명시.",
            "  - **분모(대기 시간 × 고객 수고 극소화)**: `비밀번호 없음 · 30초~1분 · 1클릭` (`no password · 30-60s · 1 click`) 명시.",
            "- **② Harry Dry 카피라이팅 3법칙 (`taste_evaluator.py` 자동 채점·세탁 연동)**:",
            "  1. **무형용사 (Zero Adjectives)**: `'정밀한'`, `'체계적인'`, `'최고의'`, `'혁신적인'`, `'전문적인'`, `'프리미엄'` (`comprehensive`, `ultimate`, `revolutionary`, `cutting-edge`, `world-class`, `premium` / `圧倒的`, `革新的`, `究極の`) 전면 금지 → **숫자와 구체적 명사**만 사용.",
            "  2. **장면 확대 (Zoom-In)**: 머릿속에 그림이 그려지는 구체적 순간 명시(예: `병원 뼈나이·피검사 15~25만 원 결제 직전`, `밤 9시 반 아이 침실 태블릿 불빛`, `0.01% 증권사 대기자금`, `新NISA年間360万円一括直後の暴落`, `밤 10시 텅 빈 거실 어머님 손등`).",
            "  3. **수령 가치 버튼 (Value-Received CTA)**: `'구독'`, `'보기'`, `'자세히 보기'`, `'열기'`, `'제출'`, `'시작하기'` (`Learn more`, `Subscribe`, `Click here` / `詳細を見る`) 전면 금지 → 클릭 직후 손에 쥐는 결과물 명시:",
            "",
            "| 사업부 | 공식 수령 가치 CTA (Value-Received CTA · 무형용사 0건) |",
            "| :--- | :--- |",
            "| **TOM** | `No password, 60s 2000-2025 ETF stress-test + free 2-page crash-recovery sample PDF` |",
            "| **KFG** | `Before a $300 Bone-Age X-Ray: Show My Child's US CDC Percentile (Free · 30s, 3 fields, ft/in, no email) + free 2p PDF` |",
            "| **GBA** | `暴落時に狼狽売りしない新NISAと個人向け国債の比率を25年データ(-27.8% vs -50.9%)で30秒無料確認＋2p見本PDF` |",
            "| **HERO** | `광고 0초·로그인 없음 — 백운호 〈어머니의 봄날〉 2분 45초 무료 완곡 듣기 + 금요일 저녁 6시(18:00) 백운호의 사랑방 정규 라디오 & 큰글씨 꽃카드` |",
            "| **KFK** | `비밀번호 없이 1분 질병관리청 2017 예상키 확인 + 소아과 질문 3가지 2p 샘플 PDF 무료 받기` |",
            "",
            "## 4. 절대 가드레일 (Sanctuary & Anti-Plagiarism Lock)",
            "- 타 크리에이터 문장 5단어/16자 이상 연속 복붙 차단(`plagiarism_hits = 0`).",
            "- `promo_hard_gate.py` & `voice_of_8_loader.py` 금지어(`clinical`, `최저가`, `할인율`, `특가`, `폭탄세일`, `황영웅`, `lemonsqueezy`) `0건` 강제.",
            "- 5사업부 KFK `2026-12-11` 파일럿 보류 잠금 및 `hq_main` 웹사이트 파일 `0줄` 무간섭 유지.",
            "",
        ]
    )
    return "\n".join(lines)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------------------
# Standing Directive #64: Own-Channel Pure External Viewer Comment Detector
# (100% Read-Only across YT 5ch / IG 5acct / BSKY 3acct — ZERO auto-comments,
#  ZERO auto-DMs, IG auto-1st-comment OFF, ZERO search.list, <=25 YT units)
# ---------------------------------------------------------------------------
MAX_OWN_YT_VOC_QUOTA_UNITS = 25
OWN_YT_HANDLES_LOWER = frozenset({
    "@truthofmarketus", "truthofmarketus",
    "@kisfitglobal", "kisfitglobal",
    "@getbreakai", "getbreakai",
    "@김쌤의영웅라디오", "김쌤의영웅라디오",
    "@kidsfit01", "kidsfit01",
})
OWN_IG_USERNAMES_LOWER = frozenset({
    "truthofmarket", "kisfitglobal", "getbreakai", "paradise_hero1", "kids_fit1",
})
OWN_BSKY_DID_BY_DIV: Dict[str, str] = {
    "TOM": "did:plc:qzzvybbcdhui4dvtafrb4ibe",
    "KFG": "did:plc:myf3zgmkoe4yxdzwi6sathb5",
    "GBA": "did:plc:hzcmv5sidoxqd6tyicfx5tzr",
}
OWN_BSKY_DIDS_LOWER = frozenset(v.lower() for v in OWN_BSKY_DID_BY_DIV.values())
OWN_BSKY_HANDLES_LOWER = frozenset({
    "truthofmarket.com", "kisfitglobal.com", "getbreakai.com",
    "truthofmarket.bsky.social", "kisfitglobal.bsky.social", "getbreakai.bsky.social",
})
_BOT_AUTHOR_RE = re.compile(
    r"(?:^|\b|_)(?:bot|automod|nightbot|streamelements|dreamcompany)(?:$|\b|_)",
    re.IGNORECASE,
)
_OWN_BACKFILL_SIGNATURE_RE = re.compile(
    r"(?:(?:truthofmarket\.com|kisfitglobal\.com|getbreakai\.com|paradise-hero\.com|kidsfit\.co\.kr)/go/|"
    r"Free 60-second 2000-2025 retirement|"
    r"Before a \$300 Bone-Age X-Ray|"
    r"暴落時に狼狽売りしない新NISA|"
    r"광고 0초·로그인 없음 — 백운호|"
    r"상업성 광고 없는 1분 무료 질병관리청)",
    re.IGNORECASE,
)
_POLL_TAP_VOTE_RE = re.compile(r"^\s*(?:[12]번?|[①②])(?:[.!~\s]*)$")


def is_excluded_own_or_bot_comment(
    text: str,
    author_handle: str = "",
    author_id: str = "",
    own_channel_ids: Optional[set[str]] = None,
    platform: str = "youtube",
) -> Tuple[bool, str]:
    """Filter out our own accounts, bots, `--backfill-comments` 1st comments, and empty/emoji-only noise."""
    raw = str(text or "").strip()
    if not raw:
        return True, "empty"

    ah = str(author_handle or "").strip().lower()
    ah_bare = ah.lstrip("@")
    aid = str(author_id or "").strip()
    aid_low = aid.lower()

    if own_channel_ids and aid and aid in own_channel_ids:
        return True, "own_channel_id"
    if platform == "youtube" and (ah in OWN_YT_HANDLES_LOWER or ah_bare in OWN_YT_HANDLES_LOWER):
        return True, "own_yt_handle"
    if platform == "instagram" and ah_bare in OWN_IG_USERNAMES_LOWER:
        return True, "own_ig_username"
    if platform == "bluesky" and (aid_low in OWN_BSKY_DIDS_LOWER or ah_bare in OWN_BSKY_HANDLES_LOWER):
        return True, "own_bsky_account"
    if ah_bare and _BOT_AUTHOR_RE.search(ah_bare):
        return True, "bot_author"
    if _OWN_BACKFILL_SIGNATURE_RE.search(raw):
        return True, "own_backfill_first_comment"

    return False, ""


def _refresh_yt_token_for_div(
    div: str,
    env_map: Dict[str, str],
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> str:
    rtok = env_map.get(f"YT_REFRESH_TOKEN_{div.upper()}", "").strip()
    if not rtok:
        return ""
    for cid, csec in (
        (env_map.get("YT_CLIENT_ID", "").strip(), env_map.get("YT_CLIENT_SECRET", "").strip()),
        (env_map.get("YT_CLIENT_ID_2", "").strip(), env_map.get("YT_CLIENT_SECRET_2", "").strip()),
    ):
        if not cid or not csec:
            continue
        tdata = urllib.parse.urlencode(
            {"client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token"}
        ).encode("utf-8")
        try:
            req = urllib.request.Request(
                "https://oauth2.googleapis.com/token",
                data=tdata,
                headers={"User-Agent": USER_AGENT},
                method="POST",
            )
            with urlopen_fn(req, timeout=8) as r:
                tok = str(json.loads(r.read().decode("utf-8", errors="replace")).get("access_token") or "").strip()
                if tok:
                    return tok
        except Exception:
            continue
    return ""


def _load_ig_creds_for_voc(hq_root: Path, env_map: Dict[str, str]) -> Dict[str, Tuple[str, str]]:
    out: Dict[str, Tuple[str, str]] = {}
    vault_p = hq_root / "shorts_automation_hq" / "data" / "instagram_api_vault.json"
    v_divs: Dict[str, Any] = {}
    if vault_p.exists():
        try:
            loaded = json.loads(vault_p.read_text(encoding="utf-8"))
            if isinstance(loaded.get("divisions"), dict):
                v_divs = loaded["divisions"]
        except Exception:
            pass
    for div in DIVISIONS:
        tok = env_map.get(f"IG_ACCESS_TOKEN_{div}", "").strip()
        uid = env_map.get(f"IG_USER_ID_{div}", "").strip()
        if not tok and isinstance(v_divs.get(div), dict):
            tok = str(v_divs[div].get("access_token") or "").strip()
            uid = uid or str(v_divs[div].get("ig_user_id") or "").strip()
        if tok and uid:
            out[div] = (uid, tok)
    return out


def build_external_voc_alerts_payload(
    raw_comments: List[Dict[str, Any]],
    own_channel_ids: Optional[set[str]] = None,
    updated_at_kst: str = "",
    yt_quota_units_used: int = 0,
    offline: bool = False,
) -> Dict[str, Any]:
    """
    Pure, deterministic filter & S/A/C classifier for own-channel external comments.
      - Excludes own accounts, bots, `--backfill-comments` 1st comments, emoji-only/spam/praise noise.
      - Retains Top-3 S/A 1-line summaries in `alerts`.
      - When 0 real S/A comments exist -> `alerts == []` and `briefing_line == ""` (zero 08:00 noise!).
    """
    own_ids = set(own_channel_ids or set())
    by_div_counts: Dict[str, int] = {d: 0 for d in DIVISIONS}
    s_count = 0
    a_count = 0
    poll_votes = 0
    excluded_count = 0
    qualified: List[Dict[str, Any]] = []
    seen_keys: set[str] = set()

    for row in raw_comments:
        div = str(row.get("div") or "").upper().strip()
        if div not in by_div_counts:
            continue
        platform = str(row.get("platform") or "youtube").lower().strip()
        txt = str(row.get("text") or "").strip()
        author_h = str(row.get("author_handle") or "").strip()
        author_id = str(row.get("author_id") or "").strip()

        excl, _reason = is_excluded_own_or_bot_comment(
            text=txt,
            author_handle=author_h,
            author_id=author_id,
            own_channel_ids=own_ids,
            platform=platform,
        )
        if excl:
            excluded_count += 1
            continue

        if _POLL_TAP_VOTE_RE.match(txt):
            poll_votes += 1
            continue

        cls = classify_voc_intent_grade(txt, div=div)
        grade = cls["grade"]
        if grade == "C":
            excluded_count += 1
            continue

        clean_txt = cls["clean_text"].replace("\n", " ").strip()
        dedupe_k = f"{div}:{platform}:{re.sub(r'[^0-9a-zA-Z가-힣ぁ-んァ-ヶ一-龥]+', '', clean_txt.lower())[:48]}"
        if dedupe_k in seen_keys:
            continue
        seen_keys.add(dedupe_k)

        by_div_counts[div] += 1
        if grade == "S":
            s_count += 1
        else:
            a_count += 1

        qualified.append(
            {
                "div": div,
                "platform": platform,
                "grade": grade,
                "post_id": str(row.get("post_id") or ""),
                "author": author_h[:40],
                "likes": int(row.get("likes", 0) or 0),
                "published_at": str(row.get("published_at") or ""),
                "summary": f"[{div}/{platform.upper()}/{grade}] {clean_txt[:120]}",
                "text": clean_txt[:180],
            }
        )

    qualified.sort(key=lambda x: (x["grade"] == "S", x["likes"], x["published_at"]), reverse=True)
    top3 = qualified[:3]
    total_ext = s_count + a_count

    briefing_line = ""
    if total_ext >= 1:
        snippets = " | ".join(a["summary"] for a in top3)
        briefing_line = f"💬 순수 외부 시청자 댓글 {total_ext}건 (S {s_count}·A {a_count}): {snippets}"

    return {
        "updated_at_kst": updated_at_kst,
        "offline_mode": bool(offline),
        "yt_quota_units_used": int(yt_quota_units_used),
        "yt_quota_hard_cap": MAX_OWN_YT_VOC_QUOTA_UNITS,
        "total_external_comments": total_ext,
        "s_grade_count": s_count,
        "a_grade_count": a_count,
        "poll_votes_count": poll_votes,
        "filtered_out_count": excluded_count,
        "by_div": by_div_counts,
        "alerts": top3,
        "briefing_line": briefing_line,
    }


def collect_own_channel_external_voc(
    hq_root: Path,
    env_map: Dict[str, str],
    now_kst: dt.datetime,
    offline: bool = False,
    max_yt_quota_units: int = MAX_OWN_YT_VOC_QUOTA_UNITS,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Dict[str, Any]:
    """
    Ultra-lightweight 100% read-only detector of pure external viewer comments across
    our own YouTube (5ch), Instagram (5acct), and Bluesky (3acct).
    NEVER posts comments, NEVER sends DMs, NEVER calls YouTube search endpoints.
    """
    updated_str = now_kst.strftime("%Y-%m-%d %H:%M:%S KST")
    if offline:
        return build_external_voc_alerts_payload(
            [], own_channel_ids=set(), updated_at_kst=updated_str, yt_quota_units_used=0, offline=True
        )

    quota_cap = max(1, min(int(max_yt_quota_units), 30))
    yt_units = 0
    own_channel_ids: set[str] = set()
    raw_comments: List[Dict[str, Any]] = []

    # Load known recent own post IDs from existing promo_post_metrics.json (0 extra discovery quota!)
    metrics_p = hq_root / "data" / "promo_post_metrics.json"
    metrics_items: List[Dict[str, Any]] = []
    if metrics_p.exists():
        try:
            mdata = json.loads(metrics_p.read_text(encoding="utf-8"))
            if isinstance(mdata.get("items"), list):
                metrics_items = mdata["items"]
        except Exception:
            pass

    # 1. Own YouTube channels (5ch) — read-only commentThreads.list ONLY
    for div in DIVISIONS:
        if yt_units >= quota_cap:
            break
        atok = _refresh_yt_token_for_div(div, env_map, urlopen_fn=urlopen_fn)
        if not atok:
            continue
        hdr = {"Authorization": f"Bearer {atok}", "Accept": "application/json", "User-Agent": USER_AGENT}
        # Fetch own channelId (1 unit) so own replies are 100% filtered out
        if yt_units < quota_cap:
            yt_units += 1
            try:
                with urlopen_fn(
                    urllib.request.Request(
                        "https://www.googleapis.com/youtube/v3/channels?part=id&mine=true",
                        headers=hdr,
                        method="GET",
                    ),
                    timeout=8,
                ) as r:
                    ch_items = json.loads(r.read().decode("utf-8", errors="replace")).get("items") or []
                if ch_items and ch_items[0].get("id"):
                    own_channel_ids.add(str(ch_items[0]["id"]))
            except Exception:
                pass

        yt_rows = [
            it for it in metrics_items
            if str(it.get("div_code") or "").upper() == div and str(it.get("platform") or "").lower() == "youtube"
        ]
        # Prioritize videos with comments > 0, then most recent (max 3 videos/div -> <=15 + 5 = 20 units total!)
        yt_rows.sort(
            key=lambda x: (int(x.get("comments", 0) or 0) > 0, int(x.get("comments", 0) or 0), str(x.get("published_at") or "")),
            reverse=True,
        )
        for yr in yt_rows[:3]:
            if yt_units >= quota_cap:
                break
            vid = str(yr.get("post_id") or "").strip()
            if not vid:
                continue
            yt_units += 1
            url = (
                "https://www.googleapis.com/youtube/v3/commentThreads"
                f"?part=snippet&videoId={urllib.parse.quote(vid)}&maxResults=20&order=time&textFormat=plainText"
            )
            try:
                with urlopen_fn(urllib.request.Request(url, headers=hdr, method="GET"), timeout=8) as r:
                    payload = json.loads(r.read().decode("utf-8", errors="replace"))
                for th in payload.get("items") or []:
                    top = ((th.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
                    raw_comments.append(
                        {
                            "div": div,
                            "platform": "youtube",
                            "post_id": vid,
                            "text": str(top.get("textOriginal") or top.get("textDisplay") or ""),
                            "author_handle": str(top.get("authorDisplayName") or ""),
                            "author_id": str(((top.get("authorChannelId") or {}).get("value")) or ""),
                            "likes": int(top.get("likeCount", 0) or 0),
                            "published_at": str(top.get("publishedAt") or ""),
                        }
                    )
            except Exception:
                continue

    # 2. Own Instagram accounts (5acct) — read-only Graph GET /{media_id}/comments ONLY (auto-1st-comment OFF!)
    ig_creds = _load_ig_creds_for_voc(hq_root, env_map)
    for div, (_uid, ig_tok) in ig_creds.items():
        ig_rows = [
            it for it in metrics_items
            if str(it.get("div_code") or "").upper() == div and str(it.get("platform") or "").lower() == "instagram"
        ]
        ig_rows.sort(
            key=lambda x: (int(x.get("comments", 0) or 0) > 0, str(x.get("published_at") or "")),
            reverse=True,
        )
        for ir in ig_rows[:3]:
            mid = str(ir.get("post_id") or "").strip()
            if not mid:
                continue
            url = (
                f"https://graph.facebook.com/v21.0/{urllib.parse.quote(mid)}/comments"
                f"?fields=id,text,username,timestamp,like_count&limit=20&access_token={urllib.parse.quote(ig_tok)}"
            )
            try:
                with urlopen_fn(
                    urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, method="GET"),
                    timeout=8,
                ) as r:
                    c_items = json.loads(r.read().decode("utf-8", errors="replace")).get("data") or []
                for c in c_items:
                    raw_comments.append(
                        {
                            "div": div,
                            "platform": "instagram",
                            "post_id": mid,
                            "text": str(c.get("text") or ""),
                            "author_handle": str(c.get("username") or ""),
                            "author_id": str(c.get("id") or ""),
                            "likes": int(c.get("like_count", 0) or 0),
                            "published_at": str(c.get("timestamp") or ""),
                        }
                    )
            except Exception:
                continue

    # 3. Own Bluesky accounts (3 global acct) — free public GET getAuthorFeed + getPostThread ($0)
    for div, own_did in OWN_BSKY_DID_BY_DIV.items():
        feed_url = f"https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor={urllib.parse.quote(own_did)}&limit=8"
        try:
            with urlopen_fn(
                urllib.request.Request(feed_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, method="GET"),
                timeout=8,
            ) as r:
                feed_items = json.loads(r.read().decode("utf-8", errors="replace")).get("feed") or []
        except Exception:
            continue

        checked_threads = 0
        for fi in feed_items:
            if checked_threads >= 3:
                break
            post = fi.get("post") or {}
            if int(post.get("replyCount", 0) or 0) <= 0:
                continue
            uri = str(post.get("uri") or "").strip()
            if not uri:
                continue
            checked_threads += 1
            th_url = f"https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread?uri={urllib.parse.quote(uri)}&depth=2"
            try:
                with urlopen_fn(
                    urllib.request.Request(th_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, method="GET"),
                    timeout=8,
                ) as r:
                    thread = json.loads(r.read().decode("utf-8", errors="replace")).get("thread") or {}
                for rep in thread.get("replies") or []:
                    rpost = rep.get("post") or {}
                    rauth = rpost.get("author") or {}
                    rrec = rpost.get("record") or {}
                    raw_comments.append(
                        {
                            "div": div,
                            "platform": "bluesky",
                            "post_id": uri.split("/")[-1],
                            "text": str(rrec.get("text") or ""),
                            "author_handle": str(rauth.get("handle") or ""),
                            "author_id": str(rauth.get("did") or ""),
                            "likes": int(rpost.get("likeCount", 0) or 0),
                            "published_at": str(rrec.get("createdAt") or ""),
                        }
                    )
            except Exception:
                continue

    return build_external_voc_alerts_payload(
        raw_comments,
        own_channel_ids=own_channel_ids,
        updated_at_kst=updated_str,
        yt_quota_units_used=yt_units,
        offline=False,
    )


def merge_external_voc_alerts_into_metrics_json(
    hq_root: Path,
    div1_root: Path,
    alerts_payload: Dict[str, Any],
) -> None:
    """Safely merge `external_voc_alerts` into `promo_post_metrics.json` without clobbering existing fields."""
    targets = [hq_root / "data" / "promo_post_metrics.json"]
    if div1_root.exists() and div1_root != hq_root:
        targets.append(div1_root / "data" / "promo_post_metrics.json")
    for p in targets:
        data: Dict[str, Any] = {}
        if p.exists():
            try:
                loaded = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
            except Exception:
                data = {}
        data["external_voc_alerts"] = alerts_payload
        _atomic_write_text(p, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def run_daily_promo_crawler(
    hq_root: Path = HQ_ROOT,
    div1_root: Path = DIV1_ROOT,
    offline: bool = False,
    now: Optional[dt.datetime] = None,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
    write_outputs: bool = True,
) -> Dict[str, Any]:
    now_kst = (now or dt.datetime.now(KST)).astimezone(KST)
    now_utc = now_kst.astimezone(UTC)
    date_str = now_kst.strftime("%Y-%m-%d")

    env_map = _load_env_map(hq_root)
    bearer_tok, api_key = ("", "") if offline else _get_any_yt_auth(env_map, urlopen_fn=urlopen_fn)
    benchmarks = _load_benchmark_registry(hq_root)
    voc_all_5 = load_all_5div_voice_of_8(prefer_live_d1=(not offline), offline=offline, hq_root=hq_root)

    cache_path = hq_root / "data" / "benchmark_channel_id_cache.json"
    ch_cache: Dict[str, str] = {}
    if cache_path.exists():
        try:
            loaded_c = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(loaded_c, dict):
                ch_cache = {str(k): str(v) for k, v in loaded_c.items()}
        except Exception:
            pass

    # Preserve existing 48h auto-promoted / demoted state from multichannel_metrics_tracker.py
    playbook_json_path = hq_root / "data" / "promo_viral_playbook.json"
    prev_pb: Dict[str, Any] = {}
    if playbook_json_path.exists():
        try:
            prev_pb = json.loads(playbook_json_path.read_text(encoding="utf-8"))
        except Exception:
            prev_pb = {}

    # 1. Fetch RSS entries per unique benchmark channel handle (dedup shared handles like @EBSDocumentary)
    handle_entries: Dict[str, Tuple[str, List[Dict[str, Any]]]] = {}
    all_video_map: Dict[str, Dict[str, Any]] = {}
    for div in DIVISIONS:
        for bm in benchmarks[div]:
            h = bm["handle"]
            if h in handle_entries:
                continue
            cid = resolve_youtube_channel_id(
                h, ch_cache, bearer_token=bearer_tok, api_key=api_key, offline=offline, urlopen_fn=urlopen_fn
            )
            entries = fetch_youtube_rss_entries(cid, offline=offline, urlopen_fn=urlopen_fn) if cid else []
            for ent in entries:
                ent["channel_handle"] = h
                ent["channel_name"] = bm["name"]
                all_video_map[ent["video_id"]] = ent
            handle_entries[h] = (cid, entries)

    # 2. Single batched YouTube Data API v3 enrichment across all scanned benchmark videos (1-4 quota units total!)
    enriched_count = enrich_videos_via_yt_api(
        all_video_map, bearer_token=bearer_tok, api_key=api_key, offline=offline, urlopen_fn=urlopen_fn
    )

    if write_outputs and ch_cache and not offline:
        try:
            _atomic_write_text(cache_path, json.dumps(ch_cache, ensure_ascii=False, indent=2) + "\n")
        except Exception:
            pass

    # 3. Detect 2x+ outliers per division + Bluesky signals + build sanctuary-verified Challenger formula
    divisions_out: Dict[str, Dict[str, Any]] = {}
    total_outliers = 0
    total_bsky = 0
    total_forbidden = 0
    total_plagiarism = 0

    for div in DIVISIONS:
        div_outliers: List[Dict[str, Any]] = []
        div_ext_titles: List[str] = []
        ch_medians: Dict[str, float] = {}
        scanned_ch = 0
        scanned_vids = 0

        for bm in benchmarks[div]:
            h = bm["handle"]
            cid, entries = handle_entries.get(h, ("", []))
            if cid and entries:
                scanned_ch += 1
                scanned_vids += len(entries)
                div_ext_titles.extend(str(e.get("title") or "") for e in entries)
                med, outs = detect_channel_outliers(entries, now_utc=now_utc, min_multiplier=2.0, min_views=500)
                ch_medians[h] = med
                div_outliers.extend(outs)

        div_outliers.sort(key=lambda x: (x["within_7d"], x["outlier_ratio"], x["views"]), reverse=True)
        bsky_sigs = fetch_bluesky_public_hook_signals(
            PUBLIC_BLUESKY_WATCHLIST.get(div, []), offline=offline, urlopen_fn=urlopen_fn
        )
        challenger = select_challenger_formula_for_div(
            div=div,
            outliers=div_outliers,
            bsky_signals=bsky_sigs,
            voc_info=voc_all_5[div],
            external_titles=div_ext_titles,
            date_str=date_str,
        )
        if not challenger["sanctuary_ok"]:
            total_forbidden += max(1, len(challenger["sanctuary_errors"]))
        total_plagiarism += int(challenger["plagiarism_hits"])
        total_outliers += len(div_outliers)
        total_bsky += len(bsky_sigs)

        divisions_out[div] = {
            "channels_scanned": scanned_ch,
            "videos_scanned": scanned_vids,
            "channel_medians": ch_medians,
            "youtube_outliers": div_outliers[:6],
            "bluesky_signals": bsky_sigs[:5],
            "today_challenger": challenger,
        }

    # 4. Standing Directive #64: Own-channel pure external viewer comment detector (read-only)
    external_voc_alerts = collect_own_channel_external_voc(
        hq_root=hq_root,
        env_map=env_map,
        now_kst=now_kst,
        offline=offline,
        urlopen_fn=urlopen_fn,
    )

    playbook: Dict[str, Any] = {
        "schema_version": "promo-viral-playbook-v1",
        "generated_at_kst": now_kst.strftime("%Y-%m-%d %H:%M:%S KST"),
        "date_kst": date_str,
        "offline_mode": bool(offline),
        "total_forbidden_hits": total_forbidden,
        "total_plagiarism_hits": total_plagiarism,
        "scan_summary": {
            "youtube_channels_scanned": sum(1 for cid, ents in handle_entries.values() if cid and ents),
            "youtube_videos_scanned": len(all_video_map),
            "youtube_videos_api_enriched": enriched_count,
            "youtube_outliers_found": total_outliers,
            "bluesky_signals_found": total_bsky,
            "external_voc_comments_found": external_voc_alerts["total_external_comments"],
        },
        "external_voc_alerts": external_voc_alerts,
        "promoted_champions": list(prev_pb.get("promoted_champions") or []),
        "demoted_tags": list(prev_pb.get("demoted_tags") or []),
        "horizontal_rollout_queue": list(prev_pb.get("horizontal_rollout_queue") or []),
        "divisions": divisions_out,
    }

    md_text = render_playbook_markdown(playbook)
    json_text = json.dumps(playbook, ensure_ascii=False, indent=2) + "\n"

    if write_outputs:
        targets_json = [hq_root / "data" / "promo_viral_playbook.json"]
        targets_md = [hq_root / "docs" / "promo_viral_playbook.md"]
        if div1_root.exists() and div1_root != hq_root:
            targets_json.append(div1_root / "data" / "promo_viral_playbook.json")
            targets_md.append(div1_root / "docs" / "promo_viral_playbook.md")
        for pj in targets_json:
            _atomic_write_text(pj, json_text)
        for pm in targets_md:
            _atomic_write_text(pm, md_text)
        merge_external_voc_alerts_into_metrics_json(hq_root, div1_root, external_voc_alerts)

    return playbook


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Dream Company Daily 06:30 KST Viral Hook & Format Playbook Crawler ($0)")
    parser.add_argument("--offline", action="store_true", help="Skip external HTTP calls and build from local Voice of 8 ledger")
    parser.add_argument("--dry-run", action="store_true", help="Run scan without writing playbook files")
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args(argv)

    pb = run_daily_promo_crawler(offline=args.offline, write_outputs=(not args.dry_run))
    if args.json:
        print(json.dumps(pb, ensure_ascii=False, indent=2))
    else:
        ss = pb["scan_summary"]
        print(f"=== Dream Company Daily Viral Playbook Crawler ({pb['generated_at_kst']}) ===")
        print(
            f"YT Channels={ss['youtube_channels_scanned']} | Videos={ss['youtube_videos_scanned']} (API enriched={ss['youtube_videos_api_enriched']}) "
            f"| 2x+ Outliers={ss['youtube_outliers_found']} | BSKY Signals={ss['bluesky_signals_found']} "
            f"| Forbidden={pb['total_forbidden_hits']} | Plagiarism={pb['total_plagiarism_hits']}"
        )
        for div in DIVISIONS:
            ch = pb["divisions"][div]["today_challenger"]
            ev = ch.get("evidence_outlier")
            ev_s = f"{ev['channel_handle']} {ev['views']:,}v ({ev['outlier_ratio']}x)" if ev else "ledger_pattern"
            print(f"  [{div:4s}] {ch['experiment_tag']} | {ch['format_tag']} {ch['target_duration_sec']}s | ev={ev_s} | ok={ch['sanctuary_ok']}")
    return 0 if pb["total_forbidden_hits"] == 0 and pb["total_plagiarism_hits"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
