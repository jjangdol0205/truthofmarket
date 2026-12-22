#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dream Company — Unified Daily IG Reels & YT Shorts Manifest + Fail-Closed Validator + Unified Ledger
================================================================================
Single source of truth per publish date:
  - Schema:   data/daily_manifests/manifest_schema.json
  - Manifest: data/daily_manifests/manifest_YYYY-MM-DD.json
  - Ledger:   data/daily_manifests/publish_ledger_YYYY-MM-DD.json

Core Guarantees:
  1. Fail-Closed Preparation Gate (`validate_manifest_fail_closed`):
     - Requires ALL 5 divisions (`TOM`, `KFG`, `GBA`, `HERO`, `KFK`) to carry complete
       shared `mp4_r2_url`, `ig` metadata, and `yt` metadata (`selfDeclaredMadeForKids=False`,
       `HERO containsSyntheticMedia=True`, `privacyStatus="public"`).
     - Enforces IG compliance (double-newline, Hangul=0 on TOM/KFG/GBA, KFK 11+ banned terms,
       HERO `'백운호의 사랑방'` & `'김쌤의 사랑방'`=0, paid prices=0) + YT compliance
       (`promo_hard_gate`, `#Shorts`, disclosures, KFK banned tokens=0, HERO synthetic flag).
     - Verifies every `/go/yt*` link with HTTP **GET** (NOT HEAD — Cloudflare Pages Functions
       `/go/[slug].js` is `onRequestGet`-only and returns 404 on HEAD) confirming `302 -> 200`.
  2. Unified Ledger (`publish_ledger_YYYY-MM-DD.json`):
     - Records `ig_media_id`, `ig_permalink`, `ig_published_at_utc`, `yt_video_id`,
       `yt_comment_id`, `yt_shorts_url`, `yt_published_at_utc`, and cross-account
       `last_ig_publish_utc` so independent IG GHA, YT GHA, and 13:00 KST Parity Check
       never double-post and strictly honor Meta's 45-minute cross-account spacing rule.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import ig_deliverables_publisher as igp  # noqa: E402
from promo_hard_gate import (  # noqa: E402
    V3_2_STANDARD_VERSION,
    check_promo_hard_gate,
    check_v3_2_copy_hard_gate,
    validate_v3_2_video_spec,
)
from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc

SCHEMA_VERSION = "daily-reels-shorts-manifest-v1"
LEDGER_SCHEMA_VERSION = "daily-publish-ledger-v1"

DAILY_MANIFESTS_DIR = REPO_ROOT / "data" / "daily_manifests"
MANIFEST_SCHEMA_PATH = DAILY_MANIFESTS_DIR / "manifest_schema.json"

REQUIRED_UNITS: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK")
YT_PUBLISH_ORDER: Tuple[str, ...] = ("HERO", "TOM", "GBA", "KFG", "KFK")
IG_DEFAULT_SCHEDULE_KST: Dict[str, str] = {
    "TOM": "09:10",
    "KFG": "10:00",
    "GBA": "10:50",
    "HERO": "11:40",
    "KFK": "12:30",
}
DEFAULT_GO_URLS: Dict[str, Tuple[str, str]] = {
    "TOM": ("https://truthofmarket.com/go/yt-b", "https://truthofmarket.com/?utm_source=youtube&utm_medium=shorts"),
    "KFG": ("https://kisfitglobal.com/go/yt-b", "https://kisfitglobal.com/?utm_source=youtube&utm_medium=shorts"),
    "GBA": ("https://getbreakai.com/go/yt-b", "https://getbreakai.com/jp/?utm_source=youtube&utm_medium=shorts"),
    "HERO": ("https://paradise-hero.com/go/yt", "https://paradise-hero.com/?utm_source=youtube&utm_medium=shorts"),
    "KFK": ("https://kidsfit.co.kr/go/yt-b", "https://kidsfit.co.kr/?utm_source=youtube&utm_medium=shorts"),
}
EXPECTED_YT_HANDLES: Dict[str, str] = {
    "TOM": "@TruthOfMarketUS",
    "KFG": "@kisfitglobal",
    "GBA": "@GetBreakAI",
    "HERO": "@김쌤의영웅라디오",
    "KFK": "@kidsfit01",
}

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

ALLOWED_MARKET_PLACEHOLDER_KEYS: Tuple[str, ...] = (
    "AS_OF_DATE",
    "FG_SCORE",
    "FG_LABEL_EN",
    "FG_LABEL_JA",
    "SMH_PRICE",
    "XLV_PRICE",
    "SGOV_PRICE",
    "SGOV_YIELD",
)
_ALLOWED_MARKET_KEY_SET = frozenset(ALLOWED_MARKET_PLACEHOLDER_KEYS)
_DOUBLE_BRACE_PLACEHOLDER_RE = re.compile(r"\{\{([^}]*)\}\}")
_SINGLE_BRACE_TOKEN_RE = re.compile(r"\{([A-Z][A-Z0-9_]{2,})\}")


def assert_allowed_market_placeholders(unit: str, text: str, *, surface: str = "metadata") -> None:
    """
    Fail-Closed 8-Key Market Placeholder Lock (KZN-20261216-01 / PSC-20261216-03, 04):
      - ONLY exact 8 double-brace keys are allowed:
        {{AS_OF_DATE}}, {{FG_SCORE}}, {{FG_LABEL_EN}}, {{FG_LABEL_JA}},
        {{SMH_PRICE}}, {{XLV_PRICE}}, {{SGOV_PRICE}}, {{SGOV_YIELD}}.
      - Rejects typos/aliases like {{SMH_FG_SCORE}} AND single-brace tokens like {SMH_FG}, {GAP_100K}.
    """
    u = str(unit or "").upper()
    raw = str(text or "")
    if not raw or ("{" not in raw and "}" not in raw):
        return
    for raw_key in _DOUBLE_BRACE_PLACEHOLDER_RE.findall(raw):
        key = raw_key.strip()
        if key not in _ALLOWED_MARKET_KEY_SET:
            raise ManifestValidationError(
                f"[{u}] Forbidden market placeholder '{{{{{raw_key}}}}}' in {surface} "
                f"(allowed exact 8-key set: {', '.join(ALLOWED_MARKET_PLACEHOLDER_KEYS)})"
            )
    stripped_valid = _DOUBLE_BRACE_PLACEHOLDER_RE.sub("", raw)
    for bad_single in _SINGLE_BRACE_TOKEN_RE.findall(stripped_valid):
        raise ManifestValidationError(
            f"[{u}] Forbidden single-brace template placeholder '{{{bad_single}}}' in {surface} "
            f"(use exact 8-key double-brace syntax only)"
        )

META_CROSS_ACCOUNT_MIN_SPACING_MIN = 45.0
MAX_IG_RECOVERIES_PER_PARITY_RUN = 1


class ManifestValidationError(AssertionError):
    """Fail-Closed exception raised when a daily manifest fails schema, compliance, or link checks."""


def today_kst_str(now_utc: Optional[dt.datetime] = None) -> str:
    now = now_utc or dt.datetime.now(UTC)
    return now.astimezone(KST).strftime("%Y-%m-%d")


def get_manifest_path(target_date: str, manifests_dir: Path = DAILY_MANIFESTS_DIR) -> Path:
    if not DATE_RE.fullmatch(target_date or ""):
        raise ValueError(f"Invalid target_date (expected YYYY-MM-DD): {target_date!r}")
    return manifests_dir / f"manifest_{target_date}.json"


def get_ledger_path(target_date: str, manifests_dir: Path = DAILY_MANIFESTS_DIR) -> Path:
    if not DATE_RE.fullmatch(target_date or ""):
        raise ValueError(f"Invalid target_date (expected YYYY-MM-DD): {target_date!r}")
    return manifests_dir / f"publish_ledger_{target_date}.json"


def load_daily_manifest(
    target_date: str,
    manifests_dir: Path = DAILY_MANIFESTS_DIR,
    r2_base: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Loads local `data/daily_manifests/manifest_YYYY-MM-DD.json` first, then optional R2 mirror."""
    local_p = get_manifest_path(target_date, manifests_dir=manifests_dir)
    if local_p.is_file():
        return json.loads(local_p.read_text(encoding="utf-8"))
    if r2_base:
        url = f"{r2_base.rstrip('/')}/reels_{target_date}/manifest_{target_date}.json"
        try:
            raw = igp.http_get_bytes(url, timeout=20).decode("utf-8")
            return json.loads(raw)
        except Exception:
            return None
    return None


def verify_go_link_get_302_to_200(go_url: str, fallback_url: str = "", timeout: int = 15) -> Tuple[bool, str, str]:
    """
    Verifies a Cloudflare Pages Functions `/go/yt*` link using HTTP GET (NEVER HEAD,
    because Pages Functions `onRequestGet` returns 404 on HEAD).
    Returns `(ok, resolved_url, detail)`.
    """

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    op_noredir = urllib.request.build_opener(_NoRedirect())
    req = urllib.request.Request(
        go_url,
        method="GET",
        headers={"User-Agent": "Mozilla/5.0 DreamCompanyManifestValidator/1.0", "Cache-Control": "no-cache"},
    )
    step1 = 0
    loc = ""
    try:
        r1 = op_noredir.open(req, timeout=timeout)
        step1 = int(r1.status)
    except urllib.error.HTTPError as e:
        step1 = int(e.code)
        loc = str(e.headers.get("Location") or "")
    except Exception as e:
        return False, go_url, f"GET step1 error: {e}"

    final_status = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r2:
            final_status = int(r2.status)
    except urllib.error.HTTPError as e2:
        final_status = int(e2.code)
    except Exception as e2:
        return False, go_url, f"GET final error: {e2}"

    if step1 in (301, 302, 307, 308) and final_status == 200:
        return True, go_url, f"GET {step1}->200 ({loc[:80]})"

    if fallback_url:
        req_fb = urllib.request.Request(
            fallback_url,
            method="GET",
            headers={"User-Agent": "Mozilla/5.0 DreamCompanyManifestValidator/1.0"},
        )
        try:
            with urllib.request.urlopen(req_fb, timeout=timeout) as rfb:
                if int(rfb.status) == 200:
                    return True, fallback_url, f"FALLBACK GET 200 (go returned {step1}->{final_status})"
        except Exception as efb:
            return False, go_url, f"go={step1}->{final_status}; fallback err={efb}"

    return False, go_url, f"GET {step1}->{final_status} (expected 302->200)"


def hydrate_yt_market_placeholders(
    unit: str,
    yt_meta: Dict[str, Any],
    *,
    snapshot: Optional[Dict[str, str]] = None,
    fetch_live: bool = True,
) -> Tuple[Dict[str, Any], str]:
    """
    Dynamically substitutes {{AS_OF_DATE}}, {{FG_SCORE}}, {{FG_LABEL_EN}}, {{FG_LABEL_JA}},
    {{SMH_PRICE}}, {{XLV_PRICE}}, {{SGOV_PRICE}}, {{SGOV_YIELD}} in YT title, description,
    and first_comment from live smh_fg_latest.json (ZERO hardcoded stale yesterday numbers!).
    On network outage, swaps placeholder paragraphs for a clean date-independent sentence.
    """
    u = unit.upper()
    out = dict(yt_meta)
    fields = ("title", "description", "first_comment")
    for f in fields:
        assert_allowed_market_placeholders(u, str(out.get(f) or ""), surface=f"yt.{f}")
    has_placeholder = any("{{" in str(out.get(f) or "") for f in fields)
    if not has_placeholder:
        return out, "static_no_placeholders"

    snap = snapshot if snapshot is not None else (igp.fetch_live_market_snapshot(u) if fetch_live else None)
    if snap:
        for f in fields:
            val = str(out.get(f) or "")
            for k, v in snap.items():
                val = val.replace(f"{{{{{k}}}}}", str(v))
            out[f] = val
        return out, f"live_json:{snap['AS_OF_DATE']}"

    fallback_line = igp.LIVE_MARKET_FALLBACK_PARAGRAPH.get(u, "")
    for f in fields:
        raw = str(out.get(f) or "")
        if "{{" not in raw and "}}" not in raw:
            continue
        if f == "title":
            out[f] = re.sub(r"\s*[\(\（]?[^()\（\）]*\{\{[^}]+\}\}[^()\（\）]*[\)\）]?", "", raw).strip()
            continue
        new_paras: List[str] = []
        for para in raw.split("\n\n"):
            if "{{" in para or "}}" in para:
                if fallback_line:
                    new_paras.append(fallback_line)
            else:
                new_paras.append(para)
        out[f] = "\n\n".join(new_paras)
    return out, "safe_realtime_fallback"


def assert_yt_unit_compliance(unit: str, yt: Dict[str, Any]) -> None:
    u = unit.upper()
    if not isinstance(yt, dict):
        raise ManifestValidationError(f"[{u}] Missing or invalid yt metadata block")

    req_keys = (
        "channel_handle",
        "title",
        "description",
        "first_comment",
        "go_url",
        "fallback_url",
        "category_id",
        "lang",
        "tags",
        "privacyStatus",
        "selfDeclaredMadeForKids",
        "containsSyntheticMedia",
    )
    for k in req_keys:
        if k not in yt:
            raise ManifestValidationError(f"[{u}] yt block missing required key: {k}")

    title = str(yt["title"] or "").strip()
    desc = str(yt["description"] or "").strip()
    comment = str(yt["first_comment"] or "").strip()
    go_url = str(yt["go_url"] or "").strip()
    all_text = f"{title}\n{desc}\n{comment}"

    if not title or len(title) > 100:
        raise ManifestValidationError(f"[{u}] yt.title invalid length: {len(title)}")
    if "{{" in all_text or "}}" in all_text:
        raise ManifestValidationError(f"[{u}] Unexpanded dynamic market placeholder in yt metadata!")
    if "#Shorts" not in title or "#Shorts" not in desc:
        raise ManifestValidationError(f"[{u}] yt.title and yt.description must both include #Shorts")
    if not desc or not comment:
        raise ManifestValidationError(f"[{u}] yt.description or yt.first_comment empty")
    if not go_url.startswith("https://") or "/go/yt" not in go_url:
        raise ManifestValidationError(f"[{u}] yt.go_url must be https://.../go/yt*: {go_url!r}")
    if yt["privacyStatus"] != "public":
        raise ManifestValidationError(f"[{u}] yt.privacyStatus must be 'public', got {yt['privacyStatus']!r}")
    if yt["selfDeclaredMadeForKids"] is not False:
        raise ManifestValidationError(f"[{u}] yt.selfDeclaredMadeForKids MUST be False")
    if u == "HERO" and yt["containsSyntheticMedia"] is not True:
        raise ManifestValidationError("[HERO] yt.containsSyntheticMedia MUST be True (GEMINI.md 3-②)")
    if not isinstance(yt["tags"], list) or not yt["tags"]:
        raise ManifestValidationError(f"[{u}] yt.tags must be non-empty list")
    if "lemonsqueezy" in all_text.lower():
        raise ManifestValidationError(f"[{u}] Forbidden 'lemonsqueezy' found in yt metadata")

    for surf, txt in (("youtube_title", title), ("youtube_description", desc), ("youtube_comment", comment)):
        ok, errs = check_promo_hard_gate(u, txt, surface=surf)
        if not ok:
            raise ManifestValidationError(f"[{u}] promo_hard_gate failed on {surf}: {errs}")

    if u == "HERO":
        if "백운호의 사랑방" not in desc or "백운호의 사랑방" not in comment:
            raise ManifestValidationError("[HERO] yt metadata must contain '백운호의 사랑방'")
        if "김쌤의 사랑방" in all_text:
            raise ManifestValidationError("[HERO] Forbidden legacy phrase '김쌤의 사랑방' in yt metadata")
        for bad_t in ("18시 15분", "6시 15분", "18:15"):
            if bad_t in all_text:
                raise ManifestValidationError(f"[HERO] Legacy broadcast time {bad_t!r} found; unify to '금요일 저녁 6시(18:00)'")
        if "AI 가상 트로트 가수 백운호" not in desc:
            raise ManifestValidationError("[HERO] Missing 'AI 가상 트로트 가수 백운호' in yt.description")
        for bad in ("황영웅", "임영웅", "면역력", "혈당", "혈압", "효능", "치유", "치료", "예방", "개선", "완화", "관절염", "항암", "특효", "골드 VIP"):
            if bad in all_text:
                raise ManifestValidationError(f"[HERO] Forbidden MFDS/singer token in yt metadata: {bad}")
    elif u == "TOM":
        if HANGUL_RE.search(all_text):
            raise ManifestValidationError("[TOM] Hangul leaked in yt metadata")
        if "not financial advice" not in desc.lower():
            raise ManifestValidationError("[TOM] Missing 'not financial advice' in yt.description")
        if re.search(r"\$(?:9|29|199)\b", all_text):
            raise ManifestValidationError("[TOM] Paid tier price leaked in yt metadata")
    elif u == "GBA":
        if HANGUL_RE.search(all_text):
            raise ManifestValidationError("[GBA] Hangul leaked in yt metadata")
        if "投資助言ではありません" not in desc or "投資助言ではありません" not in comment:
            raise ManifestValidationError("[GBA] Missing '投資助言ではありません' in yt metadata")
        if re.search(r"(?:¥|￥)?(?:1,480|4,400|29,800)\s*円?", all_text) or "t.me" in all_text.lower():
            raise ManifestValidationError("[GBA] Paid price or t.me leaked in yt metadata")
    elif u == "KFG":
        if HANGUL_RE.search(all_text):
            raise ManifestValidationError("[KFG] Hangul leaked in yt metadata")
        if "not medical advice" not in desc.lower():
            raise ManifestValidationError("[KFG] Missing 'not medical advice' in yt.description")
        if re.search(r"\$(?:8\.99|19\.99|49(?:\.00)?)\b", all_text):
            raise ManifestValidationError("[KFG] Paid price leaked in yt metadata")
    elif u == "KFK":
        if "질병관리청" not in desc or "비의료" not in desc:
            raise ManifestValidationError("[KFK] Missing KDCA non-medical disclosure in yt.description")
        for bad in (
            "진단", "치료", "처방", "골든타임", "저신장증", "성장장애", "질환",
            "39,000", "39000", "19,900", "19900", "9,900", "9900", "25,000", "25000",
            "최저가", "할인율", "특가", "폭탄세일", "쿠팡",
        ):
            if bad in all_text.lower():
                raise ManifestValidationError(f"[KFK] Forbidden term/price in yt metadata: {bad}")


def resolve_ig_mp4_r2_url(unit_entry: Dict[str, Any]) -> str:
    """Resolve IG Reels MP4 URL prioritizing `ig.mp4_r2_url` -> `ig_mp4_r2_url` -> legacy `mp4_r2_url`."""
    if not isinstance(unit_entry, dict):
        return ""
    ig_blk = unit_entry.get("ig") if isinstance(unit_entry.get("ig"), dict) else {}
    for cand in (
        ig_blk.get("mp4_r2_url"),
        unit_entry.get("ig_mp4_r2_url"),
        unit_entry.get("mp4_r2_url"),
    ):
        s = str(cand or "").strip()
        if s:
            return s
    return ""


YT_IG_SPLIT_ENFORCE_FROM_DATE = "2026-12-17"
HERO_CONSECUTIVE_DEDUP_ENFORCE_FROM_DATE = "2026-12-18"

HERO_CANONICAL_SONG_MAP: Dict[str, Tuple[str, ...]] = {
    "mothers_spring": ("mothers_spring", "어머니의 봄날", "hero_ab_hook_"),
    "baek_woon_ho_yeonga": ("baek_woon_ho_yeonga", "백운호 연가"),
    "harbor_light": ("harbor_light", "항구의 등불"),
    "blooming_camellia": ("blooming_camellia", "다시 피는 동백꽃"),
    "hometown_first_train": ("hometown_first_train", "고향역 첫차"),
    "golden_sunset_of_life": ("golden_sunset_of_life", "내 인생의 금빛 노을"),
}

HERO_SONG_ID_TO_TITLE: Dict[str, str] = {
    "mothers_spring": "어머니의 봄날",
    "baek_woon_ho_yeonga": "백운호 연가",
    "harbor_light": "항구의 등불",
    "blooming_camellia": "다시 피는 동백꽃",
    "hometown_first_train": "고향역 첫차",
    "golden_sunset_of_life": "내 인생의 금빛 노을",
}


def normalize_hero_clip_id(raw: Any) -> str:
    """Normalize clip filename/path/id to canonical lowercase stem (e.g. 'hero_01_mother_sewing')."""
    s = str(raw or "").strip().replace("\\", "/")
    if not s:
        return ""
    base = s.rsplit("/", 1)[-1].strip()
    if "." in base:
        base = base.rsplit(".", 1)[0]
    return base.strip().lower()


def normalize_hero_song_id(raw_song_id: Any = "", raw_song_title: Any = "", fallback_text: Any = "") -> str:
    """Resolve canonical Baek Woon-ho song_id from explicit id/title or episode/title/caption text."""
    for raw in (raw_song_id, raw_song_title):
        s = str(raw or "").strip()
        if not s:
            continue
        low = s.lower()
        if low in HERO_CANONICAL_SONG_MAP:
            return low
        for canonical, aliases in HERO_CANONICAL_SONG_MAP.items():
            for alias in aliases:
                if alias.lower() in low or alias in s:
                    return canonical
        # Preserve unknown future new Baek Woon-ho song IDs explicitly instead of dropping them
        if raw is raw_song_id and re.fullmatch(r"[a-z0-9_\-]+", low):
            return low

    fb = str(fallback_text or "").strip()
    if fb:
        fb_low = fb.lower()
        for canonical, aliases in HERO_CANONICAL_SONG_MAP.items():
            for alias in aliases:
                if alias.lower() in fb_low or alias in fb:
                    return canonical
    return ""


def extract_hero_clip_ids_from_record(rec: Dict[str, Any]) -> List[str]:
    """Extract sorted unique normalized clip IDs from any manifest unit, ig block, or queue/episode record."""
    if not isinstance(rec, dict):
        return []
    found = set()
    for list_key in ("clip_ids", "vault_clip_ids", "clips"):
        vals = rec.get(list_key)
        if isinstance(vals, (list, tuple, set)):
            for v in vals:
                cid = normalize_hero_clip_id(v)
                if cid:
                    found.add(cid)
    for single_key in ("clip_open", "clip_body", "source_open_clip", "source_body_clip"):
        cid = normalize_hero_clip_id(rec.get(single_key))
        if cid:
            found.add(cid)
    return sorted(found)


def extract_hero_song_and_clips(hero_entry: Dict[str, Any], *, track: str = "yt") -> Dict[str, Any]:
    """Extract canonical HERO (song_id, song_title, clip_ids, episode_id) for 'yt' or 'ig' track."""
    if not isinstance(hero_entry, dict):
        return {"song_id": "", "song_title": "", "clip_ids": [], "episode_id": ""}
    t = str(track or "yt").lower()
    ig_blk = hero_entry.get("ig") if isinstance(hero_entry.get("ig"), dict) else {}
    yt_blk = hero_entry.get("yt") if isinstance(hero_entry.get("yt"), dict) else {}

    if t == "ig" and (ig_blk.get("mp4_r2_url") or ig_blk.get("source_episode_id") or ig_blk.get("song_id") or ig_blk.get("clip_ids")):
        src = ig_blk
        ep_id = str(ig_blk.get("source_episode_id") or "").strip()
        fb_text = f"{ep_id}\n{ig_blk.get('caption') or ''}"
    else:
        src = hero_entry
        ep_id = str(hero_entry.get("source_episode_id") or hero_entry.get("ab_hook_id") or "").strip()
        fb_text = f"{ep_id}\n{yt_blk.get('title') or ''}\n{ig_blk.get('caption') or ''}"

    song_id = normalize_hero_song_id(
        src.get("song_id") or (yt_blk.get("song_id") if t == "yt" else ""),
        src.get("song_title") or (yt_blk.get("song_title") if t == "yt" else ""),
        fb_text,
    )
    song_title = str(src.get("song_title") or HERO_SONG_ID_TO_TITLE.get(song_id, "")).strip()
    clip_ids = extract_hero_clip_ids_from_record(src)
    if not clip_ids and t == "yt":
        clip_ids = extract_hero_clip_ids_from_record(yt_blk)
    return {
        "song_id": song_id,
        "song_title": song_title,
        "clip_ids": clip_ids,
        "episode_id": ep_id,
    }


def validate_hero_consecutive_dedup(
    manifest: Dict[str, Any],
    *,
    previous_manifest: Optional[Dict[str, Any]] = None,
    manifests_dir: Optional[Path] = DAILY_MANIFESTS_DIR,
    enforce_from_date: str = HERO_CONSECUTIVE_DEDUP_ENFORCE_FROM_DATE,
) -> Dict[str, Any]:
    """
    Fail-Closed HERO consecutive-day song & clip duplication blocker (effective 2026-12-18+).
    Preserves locked 12/14~12/16 A/B hook experiment and 12/17 transition untouched.
    From `enforce_from_date` onward:
      1) Active HERO YT and IG reels MUST declare non-empty `song_id` and `clip_ids`.
      2) Same-day YT vs IG HERO MUST NOT share `song_id` or any clip in `clip_ids`.
      3) Consecutive-day (D-1 -> D) HERO YT MUST NOT repeat `song_id` or any clip in `clip_ids`.
      4) Consecutive-day (D-1 -> D) HERO IG MUST NOT repeat `song_id` or any clip in `clip_ids`.
    """
    date_s = str(manifest.get("date") or "")
    if not DATE_RE.fullmatch(date_s) or date_s < enforce_from_date:
        return {"enforced": False, "date": date_s, "reason": f"before_{enforce_from_date}"}

    hero_entry = (manifest.get("units") or {}).get("HERO")
    if not isinstance(hero_entry, dict):
        raise ManifestValidationError(f"[HERO] Missing HERO entry for consecutive dedup on {date_s}")

    yt_blk = hero_entry.get("yt") if isinstance(hero_entry.get("yt"), dict) else {}
    ig_blk = hero_entry.get("ig") if isinstance(hero_entry.get("ig"), dict) else {}
    yt_enabled = bool(yt_blk.get("enabled", True))
    ig_enabled = bool(ig_blk.get("enabled", True))
    ig_reels = ig_enabled and str(ig_blk.get("mode") or "") == "reels"
    if not yt_enabled and not ig_reels:
        return {"enforced": False, "date": date_s, "reason": "hero_frozen_disabled", "ok": True}

    curr_yt = extract_hero_song_and_clips(hero_entry, track="yt")
    curr_ig = extract_hero_song_and_clips(hero_entry, track="ig")

    if yt_enabled:
        if not curr_yt["song_id"]:
            raise ManifestValidationError(
                f"[HERO] Consecutive dedup ({enforce_from_date}+) requires non-empty HERO YT song_id on {date_s}"
            )
        if not curr_yt["clip_ids"]:
            raise ManifestValidationError(
                f"[HERO] Consecutive dedup ({enforce_from_date}+) requires non-empty HERO YT clip_ids on {date_s}"
            )

    if ig_reels:
        if not curr_ig["song_id"]:
            raise ManifestValidationError(
                f"[HERO] Consecutive dedup ({enforce_from_date}+) requires non-empty HERO IG song_id on {date_s}"
            )
        if not curr_ig["clip_ids"]:
            raise ManifestValidationError(
                f"[HERO] Consecutive dedup ({enforce_from_date}+) requires non-empty HERO IG clip_ids on {date_s}"
            )

    if yt_enabled and ig_reels:
        if curr_yt["song_id"] == curr_ig["song_id"]:
            raise ManifestValidationError(
                f"[HERO] Same-day YT/IG song repeat blocked on {date_s}: song_id={curr_yt['song_id']!r}"
            )
        same_day_clips = sorted(set(curr_yt["clip_ids"]) & set(curr_ig["clip_ids"]))
        if same_day_clips:
            raise ManifestValidationError(
                f"[HERO] Same-day YT/IG clip repeat blocked on {date_s}: clips={same_day_clips}"
            )

    prev_date = (dt.date.fromisoformat(date_s) - dt.timedelta(days=1)).isoformat()
    prev_m = previous_manifest
    if prev_m is None and manifests_dir is not None:
        prev_p = get_manifest_path(prev_date, manifests_dir=manifests_dir)
        if prev_p.is_file():
            prev_m = json.loads(prev_p.read_text(encoding="utf-8"))

    prev_checked = False
    if isinstance(prev_m, dict) and isinstance((prev_m.get("units") or {}).get("HERO"), dict):
        prev_checked = True
        prev_hero = prev_m["units"]["HERO"]
        prev_yt = extract_hero_song_and_clips(prev_hero, track="yt")
        prev_ig = extract_hero_song_and_clips(prev_hero, track="ig")

        if yt_enabled:
            if prev_yt["song_id"] and curr_yt["song_id"] == prev_yt["song_id"]:
                raise ManifestValidationError(
                    f"[HERO] Consecutive-day YT song repeat blocked ({prev_date} -> {date_s}): song_id={curr_yt['song_id']!r}"
                )
            yt_clip_overlap = sorted(set(prev_yt["clip_ids"]) & set(curr_yt["clip_ids"]))
            if yt_clip_overlap:
                raise ManifestValidationError(
                    f"[HERO] Consecutive-day YT clip repeat blocked ({prev_date} -> {date_s}): clips={yt_clip_overlap}"
                )

        if ig_reels:
            if prev_ig["song_id"] and curr_ig["song_id"] == prev_ig["song_id"]:
                raise ManifestValidationError(
                    f"[HERO] Consecutive-day IG song repeat blocked ({prev_date} -> {date_s}): song_id={curr_ig['song_id']!r}"
                )
            ig_clip_overlap = sorted(set(prev_ig["clip_ids"]) & set(curr_ig["clip_ids"]))
            if ig_clip_overlap:
                raise ManifestValidationError(
                    f"[HERO] Consecutive-day IG clip repeat blocked ({prev_date} -> {date_s}): clips={ig_clip_overlap}"
                )

    return {
        "enforced": True,
        "date": date_s,
        "prev_date": prev_date,
        "prev_manifest_checked": prev_checked,
        "yt_song_id": curr_yt["song_id"],
        "yt_clip_ids": curr_yt["clip_ids"],
        "ig_song_id": curr_ig["song_id"],
        "ig_clip_ids": curr_ig["clip_ids"],
        "ok": True,
    }


def validate_hero_queue_consecutive_dedup(
    hero_items: List[Dict[str, Any]],
    *,
    enforce_from_date: str = HERO_CONSECUTIVE_DEDUP_ENFORCE_FROM_DATE,
) -> Dict[str, Any]:
    """
    Fail-Closed queue validator for chronological HERO schedule items (2026-12-18+).
    Raises `ManifestValidationError` if any consecutive-day pair (D-1 -> D where D >= enforce_from_date)
    repeats the same song_id or shares any clip_id.
    """
    dated: List[Tuple[dt.date, str, Dict[str, Any]]] = []
    for it in hero_items:
        if not isinstance(it, dict):
            continue
        d_str = str(it.get("scheduled_date_kst") or it.get("date") or "").strip()
        if not DATE_RE.fullmatch(d_str):
            continue
        dated.append((dt.date.fromisoformat(d_str), d_str, it))
    dated.sort(key=lambda x: x[0])

    checked_pairs = 0
    for (d_prev, s_prev, prev_it), (d_curr, s_curr, curr_it) in zip(dated, dated[1:]):
        if s_curr < enforce_from_date:
            continue
        if (d_curr - d_prev).days != 1:
            continue
        checked_pairs += 1
        prev_song = normalize_hero_song_id(
            prev_it.get("song_id"),
            prev_it.get("song_title"),
            f"{prev_it.get('id') or ''}\n{prev_it.get('episode_id') or ''}\n{prev_it.get('hook_2s') or ''}",
        )
        curr_song = normalize_hero_song_id(
            curr_it.get("song_id"),
            curr_it.get("song_title"),
            f"{curr_it.get('id') or ''}\n{curr_it.get('episode_id') or ''}\n{curr_it.get('hook_2s') or ''}",
        )
        if prev_song and curr_song and prev_song == curr_song:
            raise ManifestValidationError(
                f"[HERO_QUEUE] Consecutive-day song repeat blocked ({s_prev} -> {s_curr}): "
                f"song_id={curr_song!r} ({prev_it.get('id')} -> {curr_it.get('id')})"
            )
        prev_clips = set(extract_hero_clip_ids_from_record(prev_it))
        curr_clips = set(extract_hero_clip_ids_from_record(curr_it))
        overlap = sorted(prev_clips & curr_clips)
        if overlap:
            raise ManifestValidationError(
                f"[HERO_QUEUE] Consecutive-day clip repeat blocked ({s_prev} -> {s_curr}): "
                f"clips={overlap} ({prev_it.get('id')} -> {curr_it.get('id')})"
            )

    return {"ok": True, "enforce_from_date": enforce_from_date, "checked_pairs": checked_pairs}


def validate_manifest_fail_closed(
    manifest: Dict[str, Any],
    *,
    check_r2_head: bool = False,
    check_go_links_get: bool = True,
    fetch_live_market: bool = False,
    market_snapshot_override: Optional[Dict[str, str]] = None,
    previous_manifest: Optional[Dict[str, Any]] = None,
    manifests_dir: Optional[Path] = DAILY_MANIFESTS_DIR,
    check_hero_consecutive_dedup: bool = True,
) -> Dict[str, Any]:
    """
    Fail-Closed validator for `manifest_YYYY-MM-DD.json`.
    Immediately raises `ManifestValidationError` if ANY division (`TOM`, `KFG`, `GBA`, `HERO`, `KFK`)
    has missing/invalid shared MP4 URL, IG caption/compliance, YT metadata/compliance,
    or broken `/go/yt*` GET 302->200 link.
    """
    if not isinstance(manifest, dict):
        raise ManifestValidationError("Manifest root must be a JSON object")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise ManifestValidationError(f"Unsupported schema_version: {manifest.get('schema_version')!r}")
    date_s = str(manifest.get("date") or "")
    if not DATE_RE.fullmatch(date_s):
        raise ManifestValidationError(f"Invalid manifest date: {date_s!r}")
    units = manifest.get("units")
    if not isinstance(units, dict):
        raise ManifestValidationError("Manifest missing 'units' object")

    missing_units = [u for u in REQUIRED_UNITS if u not in units]
    if missing_units:
        raise ManifestValidationError(f"Manifest missing required divisions: {missing_units}")

    creative_standard = str(manifest.get("creative_standard") or "").strip()
    is_v3_2_manifest = (creative_standard in (V3_2_STANDARD_VERSION, "v3.2.1"))

    summary_units: Dict[str, Any] = {}
    for u in REQUIRED_UNITS:
        entry = units[u]
        if not isinstance(entry, dict):
            raise ManifestValidationError(f"[{u}] Unit entry must be an object")

        # 1. IG block validation (supports 'reels', 'carousel', and explicit frozen `ig.enabled=False`)
        ig_block = entry.get("ig")
        if not isinstance(ig_block, dict):
            raise ManifestValidationError(f"[{u}] Missing 'ig' metadata block")
        ig_enabled = bool(ig_block.get("enabled", True))
        ig_mode = ig_block.get("mode")
        if ig_mode not in ("reels", "carousel"):
            raise ManifestValidationError(f"[{u}] Invalid ig.mode: {ig_mode!r}")
        sched = str(ig_block.get("scheduled_kst") or "")
        if not re.fullmatch(r"\d{2}:\d{2}", sched):
            raise ManifestValidationError(f"[{u}] Invalid ig.scheduled_kst: {sched!r}")

        yt_block = entry.get("yt")
        if not isinstance(yt_block, dict):
            raise ManifestValidationError(f"[{u}] Missing 'yt' metadata block")
        yt_enabled = bool(yt_block.get("enabled", True))

        if not ig_enabled and not yt_enabled:
            summary_units[u] = {
                "ig_enabled": False,
                "ig_mode": ig_mode,
                "ig_scheduled_kst": sched,
                "yt_enabled": False,
                "frozen_disabled": True,
                "skip_reason": str(ig_block.get("skip_reason") or yt_block.get("skip_reason") or "frozen_maintenance"),
            }
            continue

        raw_cap = str(ig_block.get("caption") or "")
        if ig_enabled and not raw_cap.strip():
            raise ManifestValidationError(f"[{u}] Empty ig.caption")

        mp4_url = str(entry.get("mp4_r2_url") or "").strip()
        mp4_fn = str(entry.get("mp4_filename") or "").strip()
        ig_explicit_mp4_url = str(ig_block.get("mp4_r2_url") or entry.get("ig_mp4_r2_url") or "").strip()
        ig_mp4_url = resolve_ig_mp4_r2_url(entry)
        slide_urls = list(entry.get("carousel_slide_urls") or [])
        r2_bytes = int(entry.get("mp4_bytes") or 0)
        ig_r2_bytes = int(ig_block.get("mp4_bytes") or r2_bytes or 0)
        slides_verified = 0

        if (ig_enabled and ig_mode == "reels") or yt_enabled:
            if not mp4_url.startswith("https://") or not mp4_url.endswith(".mp4"):
                raise ManifestValidationError(f"[{u}] Invalid mp4_r2_url: {mp4_url!r}")
            if not mp4_fn.endswith(".mp4"):
                raise ManifestValidationError(f"[{u}] Invalid mp4_filename: {mp4_fn!r}")
            if check_r2_head:
                st, clen = igp.http_head_ok(mp4_url, timeout=20)
                if st != 200 or clen <= 100_000:
                    raise ManifestValidationError(f"[{u}] R2 MP4 HEAD check failed: status={st} bytes={clen}")
                r2_bytes = clen

        if ig_enabled and ig_mode == "reels" and ig_explicit_mp4_url:
            if not ig_explicit_mp4_url.startswith("https://") or not ig_explicit_mp4_url.endswith(".mp4"):
                raise ManifestValidationError(f"[{u}] Invalid ig.mp4_r2_url: {ig_explicit_mp4_url!r}")
            if yt_enabled and ig_explicit_mp4_url == mp4_url:
                raise ManifestValidationError(
                    f"[{u}] YT/IG separation violation on {date_s}: ig.mp4_r2_url must differ from YT mp4_r2_url"
                )
            yt_ep = str(entry.get("source_episode_id") or "").strip()
            ig_ep = str(ig_block.get("source_episode_id") or "").strip()
            if yt_enabled and yt_ep and ig_ep and yt_ep == ig_ep:
                raise ManifestValidationError(
                    f"[{u}] YT/IG separation violation on {date_s}: ig.source_episode_id ({ig_ep}) equals YT source_episode_id"
                )
            if check_r2_head:
                ig_st, ig_clen = igp.http_head_ok(ig_explicit_mp4_url, timeout=20)
                if ig_st != 200 or ig_clen <= 100_000:
                    raise ManifestValidationError(
                        f"[{u}] R2 IG MP4 HEAD check failed: {ig_explicit_mp4_url} (status={ig_st} bytes={ig_clen})"
                    )
                ig_r2_bytes = ig_clen

        # Permanent 2026-12-17+ Fail-Closed Rule: IG Reels MP4 MUST be distinct from YT Shorts MP4
        if date_s >= YT_IG_SPLIT_ENFORCE_FROM_DATE and ig_enabled and ig_mode == "reels" and yt_enabled:
            if not ig_explicit_mp4_url or ig_mp4_url == mp4_url:
                raise ManifestValidationError(
                    f"[{u}] Permanent YT/IG split required from {YT_IG_SPLIT_ENFORCE_FROM_DATE}+: "
                    f"ig.mp4_r2_url must be explicitly set and distinct from YT mp4_r2_url ({mp4_url!r})"
                )

        if ig_enabled and ig_mode == "carousel":
            if len(slide_urls) != 5 or not all(isinstance(s, str) and s.startswith("https://") and s.endswith(".png") for s in slide_urls):
                raise ManifestValidationError(f"[{u}] Carousel mode requires exact 5 https://...png carousel_slide_urls")
            if check_r2_head:
                for su in slide_urls:
                    st, clen = igp.http_head_ok(su, timeout=20)
                    if st != 200 or clen <= 10_000:
                        raise ManifestValidationError(f"[{u}] R2 carousel slide HEAD failed: {su} (status={st} bytes={clen})")
                    slides_verified += 1

        hydrate_src = "disabled"
        if ig_enabled:
            assert_allowed_market_placeholders(u, raw_cap, surface="ig.caption")
            hydrated_cap, hydrate_src = igp.hydrate_dynamic_market_placeholders(
                u, raw_cap, snapshot=market_snapshot_override, fetch_live=fetch_live_market
            )
            try:
                igp.assert_caption_compliance(u, hydrated_cap)
            except AssertionError as e:
                raise ManifestValidationError(f"[{u}] IG compliance failed: {e}") from e
            if is_v3_2_manifest:
                ok_ig_c, ig_c_errs = check_v3_2_copy_hard_gate(u, hydrated_cap, surface="instagram_caption")
                if not ok_ig_c:
                    raise ManifestValidationError(f"[{u}] v3.2 IG copy gate failed: {ig_c_errs}")
                ok_ig_v, ig_v_errs = validate_v3_2_video_spec(
                    u, ig_block.get("v3_2_spec") or {}, manifest_date=date_s
                )
                if not ok_ig_v:
                    raise ManifestValidationError(f"[{u}] v3.2 IG video spec gate failed: {ig_v_errs}")

        # 1b. Optional same-day afternoon IG Carousel block (`ig_carousel`, e.g., Saturday 17:20~20:40 KST)
        ig_carousel_block = entry.get("ig_carousel")
        ig_carousel_enabled = False
        ig_carousel_sched = ""
        ig_carousel_hydration = "none"
        if isinstance(ig_carousel_block, dict) and bool(ig_carousel_block.get("enabled", False)):
            ig_carousel_enabled = True
            ig_carousel_sched = str(ig_carousel_block.get("scheduled_kst") or "")
            if not re.fullmatch(r"\d{2}:\d{2}", ig_carousel_sched):
                raise ManifestValidationError(f"[{u}] Invalid ig_carousel.scheduled_kst: {ig_carousel_sched!r}")
            c_slides = list(ig_carousel_block.get("slide_urls") or [])
            if len(c_slides) != 5 or not all(isinstance(s, str) and s.startswith("https://") and s.endswith(".png") for s in c_slides):
                raise ManifestValidationError(f"[{u}] ig_carousel requires exact 5 https://...png slide_urls")
            slide_urls = c_slides
            if check_r2_head:
                for su in c_slides:
                    st, clen = igp.http_head_ok(su, timeout=20)
                    if st != 200 or clen <= 10_000:
                        raise ManifestValidationError(f"[{u}] R2 ig_carousel slide HEAD failed: {su} (status={st} bytes={clen})")
                    slides_verified += 1
            c_raw_cap = str(ig_carousel_block.get("caption") or "")
            assert_allowed_market_placeholders(u, c_raw_cap, surface="ig_carousel.caption")
            c_hydrated, ig_carousel_hydration = igp.hydrate_dynamic_market_placeholders(
                u, c_raw_cap, snapshot=market_snapshot_override, fetch_live=fetch_live_market
            )
            try:
                igp.assert_caption_compliance(u, c_hydrated)
            except AssertionError as e:
                raise ManifestValidationError(f"[{u}] ig_carousel compliance failed: {e}") from e

        # 2. YT block validation (hydrates dynamic market placeholders first; always checks /go/ GET 302->200!)
        yt_hydrate_src = "disabled"
        if yt_enabled:
            hydrated_yt, yt_hydrate_src = hydrate_yt_market_placeholders(
                u, yt_block, snapshot=market_snapshot_override, fetch_live=fetch_live_market
            )
            assert_yt_unit_compliance(u, hydrated_yt)
            if is_v3_2_manifest:
                for fld_name, surf in (("title", "youtube_title"), ("description", "youtube_description"), ("first_comment", "youtube_comment")):
                    ok_yc, yc_errs = check_v3_2_copy_hard_gate(u, str(hydrated_yt.get(fld_name) or ""), surface=surf)
                    if not ok_yc:
                        raise ManifestValidationError(f"[{u}] v3.2 YT {fld_name} gate failed: {yc_errs}")
                ok_yt_v, yt_v_errs = validate_v3_2_video_spec(
                    u, entry.get("v3_2_spec") or {}, manifest_date=date_s
                )
                if not ok_yt_v:
                    raise ManifestValidationError(f"[{u}] v3.2 YT video spec gate failed: {yt_v_errs}")
        else:
            go_u = str(yt_block.get("go_url") or "").strip()
            if not go_u.startswith("https://") or "/go/yt" not in go_u:
                raise ManifestValidationError(f"[{u}] yt.go_url required even when yt.enabled=False: {go_u!r}")
            hydrated_yt = yt_block

        go_detail = "skipped_offline"
        if check_go_links_get:
            ok_go, resolved_go, go_detail = verify_go_link_get_302_to_200(
                str(hydrated_yt["go_url"]),
                str(hydrated_yt.get("fallback_url") or ""),
            )
            if not ok_go:
                raise ManifestValidationError(f"[{u}] /go/ link GET 302->200 failed: {go_detail}")
        else:
            resolved_go = str(hydrated_yt["go_url"])

        summary_units[u] = {
            "ig_enabled": ig_enabled,
            "ig_mode": ig_mode,
            "mp4_r2_url": mp4_url,
            "mp4_bytes": r2_bytes,
            "ig_mp4_r2_url": ig_mp4_url,
            "ig_mp4_bytes": ig_r2_bytes,
            "yt_ig_separated": bool(ig_mp4_url and mp4_url and ig_mp4_url != mp4_url),
            "ig_scheduled_kst": sched,
            "ig_hydration": hydrate_src,
            "ig_carousel_enabled": ig_carousel_enabled,
            "ig_carousel_scheduled_kst": ig_carousel_sched,
            "ig_carousel_hydration": ig_carousel_hydration,
            "carousel_slides_count": len(slide_urls),
            "carousel_slides_head_ok": slides_verified,
            "yt_enabled": yt_enabled,
            "yt_hydration": yt_hydrate_src,
            "yt_synthetic": bool(hydrated_yt.get("containsSyntheticMedia", False)),
            "yt_kids": bool(hydrated_yt.get("selfDeclaredMadeForKids", False)),
            "go_url": resolved_go,
            "go_check": go_detail,
            "creative_standard": creative_standard or "legacy",
        }

    hero_dedup_report: Dict[str, Any] = {"enforced": False, "reason": "disabled"}
    if check_hero_consecutive_dedup:
        hero_dedup_report = validate_hero_consecutive_dedup(
            manifest,
            previous_manifest=previous_manifest,
            manifests_dir=manifests_dir,
        )

    return {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "date": date_s,
        "validated_units": len(summary_units),
        "units": summary_units,
        "hero_consecutive_dedup": hero_dedup_report,
    }


def _empty_ledger(target_date: str) -> Dict[str, Any]:
    return {
        "schema_version": LEDGER_SCHEMA_VERSION,
        "date": target_date,
        "updated_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "last_ig_publish_utc": "",
        "last_ig_publish_unit": "",
        "units": {
            u: {
                "ig_status": "PENDING",
                "ig_media_id": "",
                "ig_permalink": "",
                "ig_published_at_utc": "",
                "ig_is_ai_generated": None,
                "ig_carousel_status": "PENDING",
                "ig_carousel_media_id": "",
                "ig_carousel_permalink": "",
                "ig_carousel_published_at_utc": "",
                "ig_carousel_is_ai_generated": None,
                "yt_status": "PENDING",
                "yt_video_id": "",
                "yt_comment_id": "",
                "yt_shorts_url": "",
                "yt_published_at_utc": "",
            }
            for u in REQUIRED_UNITS
        },
        "parity_runs": [],
    }


def load_publish_ledger(target_date: str, manifests_dir: Path = DAILY_MANIFESTS_DIR) -> Dict[str, Any]:
    p = get_ledger_path(target_date, manifests_dir=manifests_dir)
    if p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("schema_version", LEDGER_SCHEMA_VERSION)
            data.setdefault("date", target_date)
            data.setdefault("last_ig_publish_utc", "")
            data.setdefault("last_ig_publish_unit", "")
            data.setdefault("parity_runs", [])
            units = data.setdefault("units", {})
            base = _empty_ledger(target_date)["units"]
            for u in REQUIRED_UNITS:
                if u not in units or not isinstance(units[u], dict):
                    units[u] = dict(base[u])
                else:
                    for k, v in base[u].items():
                        units[u].setdefault(k, v)
            return data
    return _empty_ledger(target_date)


def save_publish_ledger(
    target_date: str,
    ledger: Dict[str, Any],
    manifests_dir: Path = DAILY_MANIFESTS_DIR,
) -> Path:
    manifests_dir.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    p = get_ledger_path(target_date, manifests_dir=manifests_dir)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return p


def _parse_iso_utc(ts_raw: str) -> Optional[dt.datetime]:
    s = (ts_raw or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    elif re.search(r"[+-]\d{4}$", s):
        s = s[:-2] + ":" + s[-2:]
    try:
        parsed = dt.datetime.fromisoformat(s)
        return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except Exception:
        return None


def record_ig_publish(
    target_date: str,
    unit: str,
    media_id: str,
    permalink: str = "",
    status: str = "PUBLISHED",
    published_at_utc: Optional[str] = None,
    manifests_dir: Path = DAILY_MANIFESTS_DIR,
    mode: str = "reels",
    is_ai_generated: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Records IG publish in unified ledger with STRICT key separation:
      - mode=='reels'    -> writes `ig_status`, `ig_media_id`, `ig_permalink`, `ig_published_at_utc`, `ig_is_ai_generated`
      - mode=='carousel' -> writes `ig_carousel_status`, `ig_carousel_media_id`, `ig_carousel_permalink`, `ig_carousel_published_at_utc`, `ig_carousel_is_ai_generated`
    Both update `last_ig_publish_utc` so Meta 45-min cross-account spacing stays exact.
    """
    u = unit.upper()
    ledger = load_publish_ledger(target_date, manifests_dir=manifests_dir)
    ts = published_at_utc or dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    rec = ledger["units"][u]
    if str(mode or "reels").lower() == "carousel":
        rec["ig_carousel_status"] = status
        if media_id:
            rec["ig_carousel_media_id"] = str(media_id)
        if permalink:
            rec["ig_carousel_permalink"] = str(permalink)
        rec["ig_carousel_published_at_utc"] = ts
        if is_ai_generated is not None:
            rec["ig_carousel_is_ai_generated"] = bool(is_ai_generated)
    else:
        rec["ig_status"] = status
        if media_id:
            rec["ig_media_id"] = str(media_id)
        if permalink:
            rec["ig_permalink"] = str(permalink)
        rec["ig_published_at_utc"] = ts
        if is_ai_generated is not None:
            rec["ig_is_ai_generated"] = bool(is_ai_generated)

    # Track the most recent IG publish timestamp across ALL 5 accounts for Meta 45-min spacing
    prev_dt = _parse_iso_utc(str(ledger.get("last_ig_publish_utc") or ""))
    new_dt = _parse_iso_utc(ts)
    if new_dt and (prev_dt is None or new_dt >= prev_dt):
        ledger["last_ig_publish_utc"] = new_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        ledger["last_ig_publish_unit"] = u

    save_publish_ledger(target_date, ledger, manifests_dir=manifests_dir)
    return ledger


def record_yt_publish(
    target_date: str,
    unit: str,
    video_id: str,
    comment_id: str = "",
    status: str = "PUBLISHED",
    published_at_utc: Optional[str] = None,
    manifests_dir: Path = DAILY_MANIFESTS_DIR,
) -> Dict[str, Any]:
    u = unit.upper()
    ledger = load_publish_ledger(target_date, manifests_dir=manifests_dir)
    ts = published_at_utc or dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    rec = ledger["units"][u]
    rec["yt_status"] = status
    if video_id:
        rec["yt_video_id"] = str(video_id)
        rec["yt_shorts_url"] = f"https://youtube.com/shorts/{video_id}"
    if comment_id:
        rec["yt_comment_id"] = str(comment_id)
    rec["yt_published_at_utc"] = ts
    save_publish_ledger(target_date, ledger, manifests_dir=manifests_dir)
    return ledger


def compute_parity_state(
    ledger: Dict[str, Any],
    *,
    now_utc: Optional[dt.datetime] = None,
    min_ig_spacing_minutes: float = META_CROSS_ACCOUNT_MIN_SPACING_MIN,
) -> Dict[str, Any]:
    """Computes missing IG/YT slots and Meta 45-minute cross-account spacing eligibility."""
    now = now_utc or dt.datetime.now(UTC)
    units_map = ledger.get("units") or {}
    missing_ig: List[str] = []
    missing_ig_carousel: List[str] = []
    missing_yt: List[str] = []
    latest_ig_dt: Optional[dt.datetime] = _parse_iso_utc(str(ledger.get("last_ig_publish_utc") or ""))

    for u in REQUIRED_UNITS:
        rec = units_map.get(u) or {}
        if not str(rec.get("ig_media_id") or "").strip():
            missing_ig.append(u)
        else:
            u_dt = _parse_iso_utc(str(rec.get("ig_published_at_utc") or ""))
            if u_dt and (latest_ig_dt is None or u_dt > latest_ig_dt):
                latest_ig_dt = u_dt
        if not str(rec.get("ig_carousel_media_id") or "").strip():
            missing_ig_carousel.append(u)
        else:
            uc_dt = _parse_iso_utc(str(rec.get("ig_carousel_published_at_utc") or ""))
            if uc_dt and (latest_ig_dt is None or uc_dt > latest_ig_dt):
                latest_ig_dt = uc_dt

    for u in YT_PUBLISH_ORDER:
        rec = units_map.get(u) or {}
        if not str(rec.get("yt_video_id") or "").strip():
            missing_yt.append(u)

    if latest_ig_dt is None:
        ig_elapsed_min = 9999.0
        ig_spacing_ok = True
        ig_wait_min = 0.0
    else:
        ig_elapsed_min = max(0.0, (now - latest_ig_dt).total_seconds() / 60.0)
        ig_spacing_ok = ig_elapsed_min >= float(min_ig_spacing_minutes)
        ig_wait_min = round(max(0.0, float(min_ig_spacing_minutes) - ig_elapsed_min), 1)

    return {
        "missing_ig": missing_ig,
        "missing_ig_carousel": missing_ig_carousel,
        "missing_yt": missing_yt,
        "ig_done_count": len(REQUIRED_UNITS) - len(missing_ig),
        "ig_carousel_done_count": len(REQUIRED_UNITS) - len(missing_ig_carousel),
        "yt_done_count": len(YT_PUBLISH_ORDER) - len(missing_yt),
        "last_ig_publish_utc": latest_ig_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if latest_ig_dt else "",
        "ig_elapsed_minutes": round(ig_elapsed_min, 1) if latest_ig_dt else None,
        "ig_spacing_ok": ig_spacing_ok,
        "ig_wait_minutes_remaining": ig_wait_min,
        "max_ig_recoveries_per_run": MAX_IG_RECOVERIES_PER_PARITY_RUN,
    }


def build_and_save_daily_manifest(
    target_date: str,
    units_payload: Dict[str, Dict[str, Any]],
    *,
    r2_base: str = igp.R2_BASE,
    manifests_dir: Path = DAILY_MANIFESTS_DIR,
    check_r2_head: bool = False,
    check_go_links_get: bool = True,
    fetch_live_market: bool = False,
) -> Tuple[Path, Dict[str, Any]]:
    """
    Constructs `manifest_YYYY-MM-DD.json`, executes Fail-Closed validation BEFORE writing,
    and saves atomically ONLY when all 5 divisions pass every gate.
    """
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "date": target_date,
        "generated_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "r2_base_url": r2_base.rstrip("/"),
        "units": units_payload,
    }
    report = validate_manifest_fail_closed(
        manifest,
        check_r2_head=check_r2_head,
        check_go_links_get=check_go_links_get,
        fetch_live_market=fetch_live_market,
    )
    manifests_dir.mkdir(parents=True, exist_ok=True)
    out_path = get_manifest_path(target_date, manifests_dir=manifests_dir)
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out_path)
    return out_path, report


def merge_publish_ledgers(base_ledger: Dict[str, Any], incoming_ledger: Dict[str, Any]) -> Dict[str, Any]:
    """
    Conflict-free JSON merge for concurrent GHA ledger commits (`ig_publish.yml`,
    `yt_shorts_deliverables_publish.yml`, `daily_ig_yt_parity_check.yml`):
    preserves every non-empty `ig_*` and `yt_*` field from BOTH sides and keeps
    the latest `last_ig_publish_utc` timestamp.
    """
    date_s = str(incoming_ledger.get("date") or base_ledger.get("date") or today_kst_str())
    merged = _empty_ledger(date_s)
    b_units = base_ledger.get("units") or {}
    i_units = incoming_ledger.get("units") or {}

    latest_ig_dt: Optional[dt.datetime] = None
    latest_ig_unit = ""

    for candidate in (base_ledger, incoming_ledger):
        c_dt = _parse_iso_utc(str(candidate.get("last_ig_publish_utc") or ""))
        if c_dt and (latest_ig_dt is None or c_dt >= latest_ig_dt):
            latest_ig_dt = c_dt
            latest_ig_unit = str(candidate.get("last_ig_publish_unit") or latest_ig_unit)

    for u in REQUIRED_UNITS:
        bu = b_units.get(u) or {}
        iu = i_units.get(u) or {}
        rec = merged["units"][u]
        # Prefer incoming non-empty IG Reels, IG Carousel, and YT fields independently (ZERO cross-overwrite!)
        for grp_key, grp_fields in (
            ("ig_media_id", ("ig_status", "ig_media_id", "ig_permalink", "ig_published_at_utc")),
            ("ig_carousel_media_id", ("ig_carousel_status", "ig_carousel_media_id", "ig_carousel_permalink", "ig_carousel_published_at_utc")),
            ("yt_video_id", ("yt_status", "yt_video_id", "yt_comment_id", "yt_shorts_url", "yt_published_at_utc")),
        ):
            src_u = iu if str(iu.get(grp_key) or "").strip() else (bu if str(bu.get(grp_key) or "").strip() else iu)
            alt_u = bu if src_u is iu else iu
            for fld in grp_fields:
                val = str(src_u.get(fld) or "").strip() or str(alt_u.get(fld) or "").strip()
                if val:
                    rec[fld] = val
        for ai_fld in ("ig_is_ai_generated", "ig_carousel_is_ai_generated"):
            if iu.get(ai_fld) is not None:
                rec[ai_fld] = bool(iu.get(ai_fld))
            elif bu.get(ai_fld) is not None:
                rec[ai_fld] = bool(bu.get(ai_fld))
        for ts_fld in ("ig_published_at_utc", "ig_carousel_published_at_utc"):
            u_ig_dt = _parse_iso_utc(str(rec.get(ts_fld) or ""))
            if u_ig_dt and (latest_ig_dt is None or u_ig_dt > latest_ig_dt):
                latest_ig_dt = u_ig_dt
                latest_ig_unit = u

    if latest_ig_dt:
        merged["last_ig_publish_utc"] = latest_ig_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        merged["last_ig_publish_unit"] = latest_ig_unit

    # Merge parity_runs deduplicated by ran_at_kst
    seen_runs = set()
    runs_out: List[Dict[str, Any]] = []
    for run_entry in list(base_ledger.get("parity_runs") or []) + list(incoming_ledger.get("parity_runs") or []):
        if isinstance(run_entry, dict):
            rk = str(run_entry.get("ran_at_kst") or json.dumps(run_entry, sort_keys=True))
            if rk not in seen_runs:
                seen_runs.add(rk)
                runs_out.append(run_entry)
    merged["parity_runs"] = runs_out[-20:]
    merged["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    return merged


def main() -> int:
    ap = argparse.ArgumentParser(description="Dream Company Unified Daily Manifest Validator & Ledger Utility")
    ap.add_argument("--validate", action="store_true", help="Fail-Closed validate manifest_YYYY-MM-DD.json")
    ap.add_argument("--merge-ledger", nargs=2, metavar=("INCOMING_JSON", "TARGET_JSON"), help="Conflict-free merge INCOMING ledger into TARGET ledger")
    ap.add_argument("--date", default="", help="Target YYYY-MM-DD (defaults to today KST)")
    ap.add_argument("--check-r2", action="store_true", help="Verify HTTP HEAD 200 on every mp4_r2_url / carousel_slide_urls")
    ap.add_argument("--skip-go-check", action="store_true", help="Skip live GET 302->200 /go/ check (offline tests only)")
    ap.add_argument("--fetch-live-market", action="store_true", help="Hydrate TOM/GBA placeholders against live smh_fg_latest.json")
    args = ap.parse_args()

    if args.merge_ledger:
        inc_p, tgt_p = Path(args.merge_ledger[0]), Path(args.merge_ledger[1])
        inc_d = json.loads(inc_p.read_text(encoding="utf-8"))
        tgt_d = json.loads(tgt_p.read_text(encoding="utf-8")) if tgt_p.is_file() else _empty_ledger(str(inc_d.get("date") or today_kst_str()))
        merged = merge_publish_ledgers(tgt_d, inc_d)
        tgt_p.parent.mkdir(parents=True, exist_ok=True)
        tmp = tgt_p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, tgt_p)
        print(f"MERGED_LEDGER_OK: {tgt_p}", flush=True)
        return 0

    target_date = args.date.strip() or today_kst_str()
    if args.validate:
        manifest = load_daily_manifest(target_date)
        if manifest is None:
            print(f"[FAIL_CLOSED] Manifest not found: {get_manifest_path(target_date)}", flush=True)
            return 2
        res = validate_manifest_fail_closed(
            manifest,
            check_r2_head=args.check_r2,
            check_go_links_get=(not args.skip_go_check),
            fetch_live_market=args.fetch_live_market,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
