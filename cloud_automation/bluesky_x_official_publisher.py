#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/bluesky_x_official_publisher.py
================================================================================
Dream Company — Pillar B Official Free Social API Publisher (`$0` · Pure Stdlib)
Supports Official Free Write APIs ONLY for EN/JA 3 Divisions (`TOM`, `KFG`, `GBA`):
  1. Bluesky Official AT Protocol (`com.atproto.server.createSession` ->
     `com.atproto.repo.createRecord` `app.bsky.feed.post`):
     - Exact UTF-8 byte-offset link facets (`len(prefix.encode("utf-8"))`) so
       Japanese multibyte (`GBA`) clickable links NEVER break mid-character!
     - Routes clicks exclusively via live HTTP 302 `https://{domain}/go/bsky` (D1 tracked).
  2. X (Twitter) Official API v2 Free Write Tier (`POST https://api.x.com/2/tweets`):
     - Pure Python stdlib RFC 5849 OAuth 1.0a HMAC-SHA1 signing (zero paid deps).
     - Exact CJK-weighted 280-char enforcement (`t.co` URL = 23 weighted chars).
     - Routes clicks exclusively via live HTTP 302 `https://{domain}/go/x` (D1 tracked).

Hard Safety & Out-of-Scope Protections (Confirmed Intent SSOT 2026-11-29):
  - Strictly EN/JA 3 divisions ONLY (`TOM`, `KFG`, `GBA`). Korean Div 4 (`HERO`)
    and Div 5 (`KFK`) are explicitly excluded (zero foreign social accounts needed!).
  - Conservative Rate Cap: Maximum `1` post per division per platform per KST day
    (`data/social_bsky_x_publish_ledger.json`).
  - Automatic 24-Hour Cooldown on HTTP `429` or `403` responses (account safety).
  - 100% Fail-Open when API credentials are not registered yet (exit 0, zero crashes).
  - Fail-Closed Content Compliance (`promo_hard_gate.check_promo_hard_gate`,
    Zero-Hangul on EN/JA, zero banned phrases, brand signature attached).
================================================================================
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from typing import Any, Dict, FrozenSet, List, Optional, Tuple
import urllib.error
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from promo_hard_gate import check_promo_hard_gate, scrub_ai_slop  # noqa: E402
from written_promo_engine import (  # noqa: E402
    DECEMBER_SEASONAL_TOPICS,
    DIV_WEB_CONFIG,
    MATRIX_PATH,
    is_december_seasonal_window,
    select_article_ab_pair,
)
try:
    from brand_signature import append_brand_signature  # noqa: E402
except Exception:
    def append_brand_signature(div: str, base_text: str, channel: str = "social", episode: Any = None, path: Any = None, max_total_len: Any = None) -> str:  # type: ignore[misc]
        return str(base_text or "")

# Confirmed Intent SSOT (2026-11-29): EN/JA 3 Divisions ONLY! Korean HERO/KFK strictly excluded.
ALLOWED_GLOBAL_SOCIAL_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA")
EXCLUDED_KO_DIVS: FrozenSet[str] = frozenset({"HERO", "KFK"})

BLUESKY_PDS_BASE = "https://bsky.social"
BLUESKY_CREATE_SESSION_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.server.createSession"
BLUESKY_CREATE_RECORD_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.repo.createRecord"
X_API_V2_TWEETS_URL = "https://api.x.com/2/tweets"

MAX_POSTS_PER_DIV_PER_PLATFORM_PER_DAY = 1
COOLDOWN_HOURS_ON_429_403 = 24
BLUESKY_MAX_CHARS = 300
X_MAX_WEIGHTED_CHARS = 280
X_TCO_URL_WEIGHT = 23

LEDGER_PATH = ROOT / "data" / "social_bsky_x_publish_ledger.json"

# Existing live HTTP 302 `/go/bsky` and `/go/x` endpoints (verified HTTP 302 + D1 go_clicks tracked!)
DIV_SOCIAL_GO_LINKS: Dict[str, Dict[str, str]] = {
    "TOM": {"bsky": "https://truthofmarket.com/go/bsky", "x": "https://truthofmarket.com/go/x"},
    "KFG": {"bsky": "https://kisfitglobal.com/go/bsky", "x": "https://kisfitglobal.com/go/x"},
    "GBA": {"bsky": "https://getbreakai.com/go/bsky", "x": "https://getbreakai.com/go/x"},
}

HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")
URL_RE = re.compile(r"https?://\S+")


# ==============================================================================
# Ledger & 24h Cooldown Persistence
# ==============================================================================
def load_social_ledger(path: Path = LEDGER_PATH) -> Dict[str, Any]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("posts", [])
                data.setdefault("cooldowns", {})
                return data
        except Exception:
            pass
    return {"schema_version": "bsky-x-ledger-v1", "posts": [], "cooldowns": {}, "updated_at_kst": ""}


def save_social_ledger(ledger: Dict[str, Any], path: Path = LEDGER_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def count_posts_today(ledger: Dict[str, Any], div: str, platform: str, date_str: str) -> int:
    div_u = div.upper()
    plat_l = platform.lower()
    return sum(
        1
        for rec in (ledger.get("posts") or [])
        if isinstance(rec, dict)
        and str(rec.get("division") or "").upper() == div_u
        and str(rec.get("platform") or "").lower() == plat_l
        and str(rec.get("date") or "") == date_str
        and str(rec.get("status") or "") == "published_live"
    )


def get_active_cooldown_until(
    ledger: Dict[str, Any],
    div: str,
    platform: str,
    now_kst: Optional[dt.datetime] = None,
) -> Optional[str]:
    key = f"{div.upper()}:{platform.lower()}"
    raw_until = str((ledger.get("cooldowns") or {}).get(key) or "").strip()
    if not raw_until:
        return None
    try:
        until_dt = dt.datetime.fromisoformat(raw_until)
        if until_dt.tzinfo is None:
            until_dt = until_dt.replace(tzinfo=KST)
        cur = now_kst or dt.datetime.now(KST)
        if cur < until_dt:
            return until_dt.isoformat()
    except Exception:
        return None
    return None


def set_cooldown_24h(
    ledger: Dict[str, Any],
    div: str,
    platform: str,
    reason: str,
    now_kst: Optional[dt.datetime] = None,
) -> str:
    cur = now_kst or dt.datetime.now(KST)
    until = (cur + dt.timedelta(hours=COOLDOWN_HOURS_ON_429_403)).isoformat()
    key = f"{div.upper()}:{platform.lower()}"
    ledger.setdefault("cooldowns", {})[key] = until
    ledger.setdefault("cooldown_reasons", {})[key] = str(reason)[:160]
    return until


# ==============================================================================
# Bluesky UTF-8 Byte-Offset Facet Engine & X Weighted Length + OAuth 1.0a Signer
# ==============================================================================
def compute_utf8_link_facets(text: str, target_url: str = "") -> List[Dict[str, Any]]:
    """
    Computes AT Protocol `app.bsky.richtext.facet` byte ranges strictly using UTF-8 byte offsets
    (`len(prefix.encode("utf-8"))`), eliminating Japanese/multibyte link corruption!
    """
    facets: List[Dict[str, Any]] = []
    if target_url:
        start = 0
        while True:
            idx = text.find(target_url, start)
            if idx == -1:
                break
            byte_start = len(text[:idx].encode("utf-8"))
            byte_end = byte_start + len(target_url.encode("utf-8"))
            facets.append({
                "index": {"byteStart": byte_start, "byteEnd": byte_end},
                "features": [{"$type": "app.bsky.richtext.facet#link", "uri": target_url}],
            })
            start = idx + len(target_url)
        return facets

    for m in URL_RE.finditer(text):
        u = m.group(0).rstrip(".,)!?;:")
        byte_start = len(text[: m.start()].encode("utf-8"))
        byte_end = byte_start + len(u.encode("utf-8"))
        facets.append({
            "index": {"byteStart": byte_start, "byteEnd": byte_end},
            "features": [{"$type": "app.bsky.richtext.facet#link", "uri": u}],
        })
    return facets


def compute_x_weighted_len(text: str) -> int:
    """
    Computes X (Twitter) API v2 weighted tweet length:
      - Each HTTP/HTTPS URL counts as `23` (`t.co` wrapping).
      - CJK / full-width codepoints (>= 0x1100) count as `2`; ASCII/Latin count as `1`.
    """
    urls = URL_RE.findall(text)
    stripped = URL_RE.sub("", text)
    weight = len(urls) * X_TCO_URL_WEIGHT
    for ch in stripped:
        weight += 2 if ord(ch) >= 0x1100 else 1
    return weight


def _rfc5849_encode(val: str) -> str:
    return urllib.parse.quote(str(val), safe="~")


def build_x_oauth1_header(
    method: str,
    url: str,
    api_key: str,
    api_secret: str,
    access_token: str,
    access_secret: str,
    extra_params: Optional[Dict[str, str]] = None,
    nonce: Optional[str] = None,
    timestamp: Optional[str] = None,
) -> str:
    """Pure Python stdlib RFC 5849 OAuth 1.0a HMAC-SHA1 Authorization header builder for X API v2."""
    oauth_params: Dict[str, str] = {
        "oauth_consumer_key": api_key,
        "oauth_nonce": nonce or secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": timestamp or str(int(time.time())),
        "oauth_token": access_token,
        "oauth_version": "1.0",
    }
    parsed = urllib.parse.urlsplit(url)
    base_url = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path}"
    all_params: List[Tuple[str, str]] = []
    for k, v in oauth_params.items():
        all_params.append((_rfc5849_encode(k), _rfc5849_encode(v)))
    for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
        all_params.append((_rfc5849_encode(k), _rfc5849_encode(v)))
    for k, v in (extra_params or {}).items():
        all_params.append((_rfc5849_encode(k), _rfc5849_encode(v)))
    all_params.sort(key=lambda pair: (pair[0], pair[1]))

    param_str = "&".join(f"{k}={v}" for k, v in all_params)
    sig_base = "&".join([
        method.upper(),
        _rfc5849_encode(base_url),
        _rfc5849_encode(param_str),
    ])
    signing_key = f"{_rfc5849_encode(api_secret)}&{_rfc5849_encode(access_secret)}".encode("ascii")
    raw_sig = hmac.new(signing_key, sig_base.encode("ascii"), hashlib.sha1).digest()
    oauth_params["oauth_signature"] = base64.b64encode(raw_sig).decode("ascii")

    header_parts = [f'{_rfc5849_encode(k)}="{_rfc5849_encode(v)}"' for k, v in sorted(oauth_params.items())]
    return "OAuth " + ", ".join(header_parts)


# ==============================================================================
# Post Draft Composer (Fail-Closed Hard Gate + Division Length Budgeting)
# ==============================================================================
def build_social_post_spec(
    div: str,
    platform: str,
    date_str: str = "",
    week_seed: int = 0,
    matrix_db: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Builds a Hard-Gate-verified Bluesky or X post spec strictly for EN/JA 3 divisions (`TOM`, `KFG`, `GBA`).
    Explicitly refuses `HERO`/`KFK` per confirmed 2026-11-29 Intent SSOT!
    """
    div_u = str(div or "").upper().strip()
    plat_l = str(platform or "bsky").lower().strip()
    if plat_l not in ("bsky", "x"):
        raise ValueError(f"Unsupported platform '{platform}' (allowed: bsky, x)")
    if div_u not in ALLOWED_GLOBAL_SOCIAL_DIVS:
        raise ValueError(
            f"Division '{div_u}' excluded from Bluesky/X per 2026-11-29 Intent SSOT (allowed: {ALLOWED_GLOBAL_SOCIAL_DIVS})"
        )

    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    wcfg = DIV_WEB_CONFIG[div_u]
    lang = wcfg["lang"]
    go_link = DIV_SOCIAL_GO_LINKS[div_u][plat_l]

    if is_december_seasonal_window(today) and DECEMBER_SEASONAL_TOPICS.get(div_u):
        pool = DECEMBER_SEASONAL_TOPICS[div_u]
        item = pool[week_seed % len(pool)]
        raw_head = str(item["headline"]).strip()
        raw_lead = str(item["lead"]).strip()
        topic_id = str(item["id"])
    else:
        db = matrix_db if matrix_db is not None else json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
        arm_a, _ = select_article_ab_pair(db, div_u, week_seed=week_seed)
        raw_head = str(arm_a["hook_line"]).strip()
        raw_lead = str(arm_a["slide_script_body"]).strip()
        topic_id = str(arm_a["id"])

    head, _ = scrub_ai_slop(raw_head, lang=lang, max_em_dashes=0, is_html=False)
    lead, _ = scrub_ai_slop(raw_lead, lang=lang, max_em_dashes=0, is_html=False)
    head = head.replace("—", " - ").strip()
    lead = lead.replace("—", " - ").strip()

    cta_map = {
        "TOM": "Free 30-sec retirement stress check:",
        "KFG": "Free ad-free 60-sec US CDC height check:",
        "GBA": "無料30秒・新NISA暴落耐性チェック:",
    }
    cta_line = f"{cta_map[div_u]} {go_link}"
    sig_line = append_brand_signature(div_u, "", channel="social", max_total_len=65).strip()

    def _assemble(h_len: int, l_len: int, include_sig: bool = True) -> str:
        h_part = head[:h_len].rstrip(" ,.;:-")
        l_part = lead[:l_len].rstrip(" ,.;:-") if l_len > 0 else ""
        parts = [p for p in [h_part, l_part, cta_line, (sig_line if include_sig else "")] if p]
        return "\n\n".join(parts)

    if plat_l == "bsky":
        text = _assemble(110, 95, include_sig=True)
        if len(text) > BLUESKY_MAX_CHARS - 4:
            text = _assemble(95, 65, include_sig=True)
        if len(text) > BLUESKY_MAX_CHARS - 4:
            text = _assemble(95, 0, include_sig=True)
        if len(text) > BLUESKY_MAX_CHARS - 4:
            text = _assemble(80, 0, include_sig=False)
        facets = compute_utf8_link_facets(text, target_url=go_link)
        weighted_len = len(text)
    else:
        text = _assemble(95, 70, include_sig=True)
        for hl, ll, inc_s in ((85, 45, True), (85, 0, True), (72, 0, False), (52, 0, False)):
            if compute_x_weighted_len(text) <= X_MAX_WEIGHTED_CHARS - 4:
                break
            text = _assemble(hl, ll, include_sig=inc_s)
        facets = []
        weighted_len = compute_x_weighted_len(text)

    if HANGUL_RE.search(text):
        raise RuntimeError(f"[SOCIAL ZERO-HANGUL BLOCKED] {div_u}/{plat_l}: Hangul detected")
    ok, errs = check_promo_hard_gate(div_u, text, surface="youtube_desc")
    if not ok:
        raise RuntimeError(f"[SOCIAL HARD GATE BLOCKED] {div_u}/{plat_l}: {errs}")
    if plat_l == "bsky" and len(text) > BLUESKY_MAX_CHARS:
        raise RuntimeError(f"[BLUESKY LENGTH BLOCKED] {div_u}: len={len(text)} > {BLUESKY_MAX_CHARS}")
    if plat_l == "x" and weighted_len > X_MAX_WEIGHTED_CHARS:
        raise RuntimeError(f"[X LENGTH BLOCKED] {div_u}: weighted_len={weighted_len} > {X_MAX_WEIGHTED_CHARS}")

    return {
        "division": div_u,
        "platform": plat_l,
        "lang": lang,
        "date": today,
        "topic_id": topic_id,
        "text": text,
        "link": go_link,
        "facets": facets,
        "char_len": len(text),
        "utf8_bytes": len(text.encode("utf-8")),
        "x_weighted_len": weighted_len if plat_l == "x" else None,
    }


# ==============================================================================
# Official Publishers (100% Fail-Open on Missing Secrets, 24h Cooldown on 429/403)
# ==============================================================================
def publish_bluesky_post(
    spec: Dict[str, Any],
    dry_run: bool = False,
    ledger_path: Path = LEDGER_PATH,
    now_kst: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    div_u = spec["division"]
    date_str = spec["date"]
    ledger = load_social_ledger(ledger_path)

    cd_until = get_active_cooldown_until(ledger, div_u, "bsky", now_kst=now_kst)
    if cd_until:
        return {"ok": True, "skipped": f"cooldown_active_until:{cd_until}", "division": div_u, "platform": "bsky"}

    if count_posts_today(ledger, div_u, "bsky", date_str) >= MAX_POSTS_PER_DIV_PER_PLATFORM_PER_DAY:
        return {"ok": True, "skipped": f"daily_cap_reached({MAX_POSTS_PER_DIV_PER_PLATFORM_PER_DAY}/day)", "division": div_u, "platform": "bsky"}

    record_payload = {
        "$type": "app.bsky.feed.post",
        "text": spec["text"],
        "langs": [spec["lang"]],
        "facets": spec["facets"],
        "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    }

    if dry_run:
        return {
            "ok": True,
            "status": "dry_run_bsky_atproto_ready",
            "division": div_u,
            "platform": "bsky",
            "char_len": spec["char_len"],
            "utf8_bytes": spec["utf8_bytes"],
            "facets": spec["facets"],
            "link": spec["link"],
            "endpoint": BLUESKY_CREATE_RECORD_URL,
        }

    handle = os.getenv(f"BLUESKY_HANDLE_{div_u}", "").strip()
    app_pw = os.getenv(f"BLUESKY_APP_PASSWORD_{div_u}", "").strip()
    if not handle or not app_pw:
        return {"ok": True, "skipped": "awaiting_official_bluesky_secrets", "division": div_u, "platform": "bsky"}

    try:
        # Step 1: createSession
        req_s = urllib.request.Request(
            BLUESKY_CREATE_SESSION_URL,
            data=json.dumps({"identifier": handle, "password": app_pw}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOfficial/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req_s, timeout=20) as rs:
            sess = json.loads(rs.read().decode("utf-8", errors="replace"))
        did = str(sess.get("did") or "")
        jwt = str(sess.get("accessJwt") or "")
        if not did or not jwt:
            return {"ok": False, "error": "bsky_session_missing_did_or_jwt", "division": div_u, "platform": "bsky"}

        # Step 2: createRecord
        req_r = urllib.request.Request(
            BLUESKY_CREATE_RECORD_URL,
            data=json.dumps({
                "repo": did,
                "collection": "app.bsky.feed.post",
                "record": record_payload,
            }, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {jwt}",
                "Content-Type": "application/json",
                "User-Agent": "DreamCompany-BskyOfficial/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req_r, timeout=20) as rr:
            body = json.loads(rr.read().decode("utf-8", errors="replace"))
        uri = str(body.get("uri") or "")
        ledger.setdefault("posts", []).append({
            "division": div_u,
            "platform": "bsky",
            "date": date_str,
            "topic_id": spec["topic_id"],
            "post_uri": uri,
            "link": spec["link"],
            "status": "published_live",
            "published_at_kst": dt.datetime.now(KST).isoformat(),
        })
        ledger["posts"] = ledger["posts"][-300:]
        save_social_ledger(ledger, ledger_path)
        return {"ok": True, "status": "published_live", "division": div_u, "platform": "bsky", "uri": uri, "link": spec["link"]}
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="replace")[:200]
        if int(e.code) in (403, 429):
            until = set_cooldown_24h(ledger, div_u, "bsky", f"HTTP_{e.code}:{err_txt}", now_kst=now_kst)
            save_social_ledger(ledger, ledger_path)
            return {"ok": True, "skipped": f"cooldown_triggered_http_{e.code}_until:{until}", "division": div_u, "platform": "bsky"}
        return {"ok": False, "http_error": int(e.code), "body": err_txt, "division": div_u, "platform": "bsky"}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}", "division": div_u, "platform": "bsky"}


def publish_x_post(
    spec: Dict[str, Any],
    dry_run: bool = False,
    ledger_path: Path = LEDGER_PATH,
    now_kst: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    div_u = spec["division"]
    date_str = spec["date"]
    ledger = load_social_ledger(ledger_path)

    cd_until = get_active_cooldown_until(ledger, div_u, "x", now_kst=now_kst)
    if cd_until:
        return {"ok": True, "skipped": f"cooldown_active_until:{cd_until}", "division": div_u, "platform": "x"}

    if count_posts_today(ledger, div_u, "x", date_str) >= MAX_POSTS_PER_DIV_PER_PLATFORM_PER_DAY:
        return {"ok": True, "skipped": f"daily_cap_reached({MAX_POSTS_PER_DIV_PER_PLATFORM_PER_DAY}/day)", "division": div_u, "platform": "x"}

    if dry_run:
        sample_auth = build_x_oauth1_header(
            "POST", X_API_V2_TWEETS_URL, "dry_key", "dry_secret", "dry_token", "dry_token_secret",
            nonce="drynonce12345678", timestamp="1764400000",
        )
        return {
            "ok": True,
            "status": "dry_run_x_v2_oauth1_ready",
            "division": div_u,
            "platform": "x",
            "char_len": spec["char_len"],
            "x_weighted_len": spec["x_weighted_len"],
            "oauth_header_valid": sample_auth.startswith("OAuth ") and "oauth_signature=" in sample_auth,
            "link": spec["link"],
            "endpoint": X_API_V2_TWEETS_URL,
        }

    api_key = (os.getenv(f"X_API_KEY_{div_u}", "") or os.getenv("X_API_KEY", "")).strip()
    api_secret = (os.getenv(f"X_API_SECRET_{div_u}", "") or os.getenv("X_API_SECRET", "")).strip()
    access_token = os.getenv(f"X_ACCESS_TOKEN_{div_u}", "").strip()
    access_secret = os.getenv(f"X_ACCESS_SECRET_{div_u}", "").strip()
    if not (api_key and api_secret and access_token and access_secret):
        return {"ok": True, "skipped": "awaiting_official_x_oauth1_secrets", "division": div_u, "platform": "x"}

    auth_header = build_x_oauth1_header("POST", X_API_V2_TWEETS_URL, api_key, api_secret, access_token, access_secret)
    req = urllib.request.Request(
        X_API_V2_TWEETS_URL,
        data=json.dumps({"text": spec["text"]}, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-XOfficialV2/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
        tweet_id = str((body.get("data") or {}).get("id") or "")
        ledger.setdefault("posts", []).append({
            "division": div_u,
            "platform": "x",
            "date": date_str,
            "topic_id": spec["topic_id"],
            "tweet_id": tweet_id,
            "link": spec["link"],
            "status": "published_live",
            "published_at_kst": dt.datetime.now(KST).isoformat(),
        })
        ledger["posts"] = ledger["posts"][-300:]
        save_social_ledger(ledger, ledger_path)
        return {"ok": True, "status": "published_live", "division": div_u, "platform": "x", "tweet_id": tweet_id, "link": spec["link"]}
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="replace")[:200]
        if int(e.code) in (403, 429):
            until = set_cooldown_24h(ledger, div_u, "x", f"HTTP_{e.code}:{err_txt}", now_kst=now_kst)
            save_social_ledger(ledger, ledger_path)
            return {"ok": True, "skipped": f"cooldown_triggered_http_{e.code}_until:{until}", "division": div_u, "platform": "x"}
        return {"ok": False, "http_error": int(e.code), "body": err_txt, "division": div_u, "platform": "x"}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}", "division": div_u, "platform": "x"}


def run_global_3div_social_batch(
    date_str: str = "",
    divs: Tuple[str, ...] = ALLOWED_GLOBAL_SOCIAL_DIVS,
    platforms: Tuple[str, ...] = ("bsky", "x"),
    dry_run: bool = False,
    ledger_path: Path = LEDGER_PATH,
) -> Dict[str, Any]:
    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    week_seed = dt.datetime.now(KST).isocalendar().week
    matrix_db = json.loads(MATRIX_PATH.read_text(encoding="utf-8")) if MATRIX_PATH.exists() else None
    results: List[Dict[str, Any]] = []

    for div_raw in divs:
        div_u = str(div_raw or "").upper().strip()
        if div_u not in ALLOWED_GLOBAL_SOCIAL_DIVS:
            results.append({
                "division": div_u,
                "platform": "all",
                "publish": {"ok": True, "skipped": "excluded_ko_div_per_intent_ssot", "division": div_u},
            })
            continue
        for plat in platforms:
            spec = build_social_post_spec(div_u, plat, date_str=today, week_seed=week_seed, matrix_db=matrix_db)
            pub = (
                publish_bluesky_post(spec, dry_run=dry_run, ledger_path=ledger_path)
                if plat == "bsky"
                else publish_x_post(spec, dry_run=dry_run, ledger_path=ledger_path)
            )
            results.append({
                "division": div_u,
                "platform": plat,
                "topic_id": spec["topic_id"],
                "link": spec["link"],
                "char_len": spec["char_len"],
                "utf8_bytes": spec["utf8_bytes"],
                "x_weighted_len": spec["x_weighted_len"],
                "publish": pub,
            })

    return {
        "ok": all(bool((r.get("publish") or {}).get("ok")) for r in results),
        "date": today,
        "dry_run": dry_run,
        "allowed_divisions": list(ALLOWED_GLOBAL_SOCIAL_DIVS),
        "excluded_ko_divisions": sorted(EXCLUDED_KO_DIVS),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Dream Company Official Bluesky & X Free Tier Publisher (TOM/KFG/GBA ONLY)")
    parser.add_argument("--dry-run", action="store_true", help="Validate payloads, UTF-8 facets & OAuth 1.0a headers without network calls")
    parser.add_argument("--date", type=str, default="", help="Override YYYY-MM-DD date")
    parser.add_argument("--platform", choices=["all", "bsky", "x"], default="all")
    args = parser.parse_args()

    plats = ("bsky", "x") if args.platform == "all" else (args.platform,)
    res = run_global_3div_social_batch(date_str=args.date, platforms=plats, dry_run=args.dry_run)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
