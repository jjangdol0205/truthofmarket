#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/pinterest_v5_50pin_publisher.py
================================================================================
Dream Company — Official Pinterest API v5 (`https://api.pinterest.com/v5/pins`)
50+ Pin Catalog Auto-Publisher & 30-Day OAuth2 Refresh Engine

Scope & Fail-Closed Guardrails (#39 Master Directive):
  1. Global 3 Divisions ONLY:
     - `TOM` (@beable9489, `truthofmarket.com`)
     - `KFG` (@jjangdol0205, `kisfitglobal.com`)
     - `GBA` (@beable1988, `getbreakai.com`)
     - Korean divisions (`HERO`, `KFK`) are HARD-BLOCKED at code level
       (`PinterestScopeBlockedError`).
  2. Existing 50+ Pin Catalog & Local 1000x1500 PNG Asset Integration:
     - Loads pins from `data/pinterest_rss_catalog.json` (121 pins on main),
       `data/pinterest_3x2_schedule_manifest.json` (anchor renders), and
       `data/pinterest_renders/*.png` (strictly excluding any legacy HERO/KFK files).
     - Prefers official verified public HTTPS PNG URL (`media_source.source_type = image_url`)
       with automatic fallback to `image_base64` when a local 1000x1500 PNG exists.
     - Enforces clean same-domain `/go/pin` or `/go/pin-{slug}` destination URLs
       (zero raw UTM, zero `?internal_check`).
  3. Secrets-Missing Graceful Standby (`exit 0` Guarantee):
     - Requires 5-key OAuth2 configuration (`PINTEREST_APP_ID`, `PINTEREST_APP_SECRET`,
       `PINTEREST_ACCESS_TOKEN_{DIV}`, `PINTEREST_REFRESH_TOKEN_{DIV}`,
       `PINTEREST_BOARD_ID_{DIV}`, with legacy `PINTEREST_{DIV}_*` & global aliases).
     - When unconfigured or placeholder values are present, validates the 50+ pin
       queue & compliance in dry-run mode and exits `0` with
       `SKIP_SECRETS_NOT_CONFIGURED (dry_run_passed=true)` without mutating ledger.
  4. Automatic 30-Day Access Token Refresh (`POST /v5/oauth/token`):
     - Refreshes automatically when token age >= 25 days (before 30d expiry),
       on `--refresh-tokens`, or on HTTP 401 retry-once.
     - Masks all tokens/secrets across stdout, stderr, errors, and ledger.
  5. Anti-Spam & Compliance Gates:
     - 14-day duplicate prevention (by `pin_key` AND normalized `title_sha256`).
     - Max 2 live pins/division/day (KST) + min 6h spacing + 24h cooldown on 401/403/429.
     - Zero-Hangul on TOM/KFG/GBA + `#70` zero paid price leaks + zero GBA `t.me`/`恐怖指数`.
================================================================================
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent

DEFAULT_CATALOG_PATH = ROOT / "data" / "pinterest_rss_catalog.json"
DEFAULT_ANCHOR_MANIFEST_PATH = ROOT / "data" / "pinterest_3x2_schedule_manifest.json"
DEFAULT_RENDERS_DIR = ROOT / "data" / "pinterest_renders"
DEFAULT_LEDGER_PATH = ROOT / "data" / "pinterest_v5_50pin_ledger.json"

PINTEREST_API_BASE = "https://api.pinterest.com/v5"
PINTEREST_PINS_URL = f"{PINTEREST_API_BASE}/pins"
PINTEREST_OAUTH_TOKEN_URL = f"{PINTEREST_API_BASE}/oauth/token"
PINTEREST_BOARDS_URL = f"{PINTEREST_API_BASE}/boards"

ALLOWED_GLOBAL_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA")
FORBIDDEN_KR_DIVS: Tuple[str, ...] = ("HERO", "KFK", "4사업부", "5사업부")

DIV_PINTEREST_CONFIG: Dict[str, Dict[str, str]] = {
    "TOM": {
        "account_handle": "beable9489",
        "domain": "truthofmarket.com",
        "default_go_pin": "https://truthofmarket.com/go/pin",
        "pins_base_url": "https://truthofmarket.com/pins",
        "rss_url": "https://truthofmarket.com/pinterest-rss.xml",
        "lang": "en",
    },
    "KFG": {
        "account_handle": "jjangdol0205",
        "domain": "kisfitglobal.com",
        "default_go_pin": "https://kisfitglobal.com/go/pin",
        "pins_base_url": "https://kisfitglobal.com/pins",
        "rss_url": "https://kisfitglobal.com/pinterest-rss.xml",
        "lang": "en",
    },
    "GBA": {
        "account_handle": "beable1988",
        "domain": "getbreakai.com",
        "default_go_pin": "https://getbreakai.com/go/pin",
        "pins_base_url": "https://getbreakai.com/pins",
        "rss_url": "https://getbreakai.com/jp/pinterest-rss.xml",
        "lang": "ja",
    },
}

DEDUP_WINDOW_DAYS = 14
MAX_PINS_PER_DIV_PER_DAY = 2
MIN_HOURS_BETWEEN_PINS = 6.0
COOLDOWN_HOURS_ON_API_ERROR = 24.0
TOKEN_REFRESH_INTERVAL_DAYS = 25  # Refresh 5 days before 30-day expiry

HANGUL_RE = re.compile(r"[\uAC00-\uD7A3\u1100-\u11FF\u3130-\u318F]")
USD_PAID_PRICE_RE = re.compile(r"\$\s*(?:8\.99|9|12\.99|19\.99|29|49(?:\.00)?|199)\b")
JPY_PAID_PRICE_RE = re.compile(r"(?:¥|￥)\s*(?:1,?480|1,?980|4,?400|29,?800)\b|(?:1,?480|1,?980|4,?400|29,?800)\s*円")
BOARD_ID_RE = re.compile(r"^\d{5,30}$")
TOKEN_CHAR_RE = re.compile(r"^[A-Za-z0-9._|\-~+/=]+$")

DUMMY_MARKERS: Tuple[str, ...] = (
    "dummy",
    "your_",
    "placeholder",
    "replace_me",
    "changeme",
    "paste_",
    "todo",
    "test_token",
    "xxx",
    "none",
    "null",
    "undefined",
)

GBA_FORBIDDEN_SUBSTRINGS: Tuple[str, ...] = (
    "t.me/",
    "telegram",
    "【警告】",
)
GBA_STANDALONE_FEAR_INDEX_RE = re.compile(r"(?<!強欲)恐怖指数")


class PinterestScopeBlockedError(ValueError):
    """Fail-Closed block for Korean divisions (HERO/KFK) or invalid destination links."""


class PinterestComplianceError(ValueError):
    """Fail-Closed block for Pin title/description/link/media compliance violations."""


class PinterestPolicyError(PermissionError):
    """Fail-Closed block for unauthorized API endpoints or methods."""


# ---------------------------------------------------------------------------
# Scope, Secret Masking & 5-Key OAuth2 Credential Resolution
# ---------------------------------------------------------------------------
def assert_global_pinterest_allowed(div: str) -> str:
    u = str(div or "").strip().upper()
    if u in FORBIDDEN_KR_DIVS or u in ("HERO", "KFK"):
        raise PinterestScopeBlockedError(
            f"[PINTEREST_39_HARD_BLOCK] Korean division '{u}' (HERO/KFK) is strictly forbidden on Pinterest!"
        )
    if u not in ALLOWED_GLOBAL_DIVS:
        raise PinterestScopeBlockedError(
            f"[PINTEREST_39_HARD_BLOCK] Unknown Pinterest division '{u}'. Allowed: {ALLOWED_GLOBAL_DIVS}"
        )
    return u


def mask_secret(value: str) -> str:
    s = str(value or "").strip()
    if not s:
        return "<EMPTY>"
    if len(s) <= 8:
        return "***"
    return f"{s[:4]}...{s[-4:]}(len={len(s)})"


def redact_secrets_in_text(text: str, secrets_to_hide: Sequence[str] = ()) -> str:
    out = str(text or "")
    for sec in secrets_to_hide:
        s = str(sec or "").strip()
        if s and len(s) >= 6:
            out = out.replace(s, mask_secret(s))
            out = out.replace(urllib.parse.quote(s, safe=""), mask_secret(s))
    out = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-+/=]+", r"\1***REDACTED***", out, flags=re.IGNORECASE)
    out = re.sub(r"(Basic\s+)[A-Za-z0-9+/=]+", r"\1***REDACTED***", out, flags=re.IGNORECASE)
    out = re.sub(r"(refresh_token=)[^&\s\"']+", r"\1***REDACTED***", out, flags=re.IGNORECASE)
    return out


def _clean_secret(raw: str, min_len: int = 8) -> Tuple[bool, str, str]:
    cleaned = str(raw or "").strip().strip('"').strip("'").replace("\r", "").replace("\n", "").strip()
    if not cleaned:
        return False, "", "missing_or_empty"
    low = cleaned.lower()
    if any(m in low for m in DUMMY_MARKERS):
        return False, "", "dummy_placeholder"
    if len(cleaned) < min_len or not TOKEN_CHAR_RE.match(cleaned):
        return False, "", f"malformed(len={len(cleaned)})"
    return True, cleaned, "valid"


def resolve_pinterest_5keys(div: str, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Resolves the 5 official Pinterest v5 OAuth2 GitHub Secrets for a global division:
      1. `PINTEREST_APP_ID` (alias: `PINTEREST_GLOBAL_APP_ID`)
      2. `PINTEREST_APP_SECRET` (alias: `PINTEREST_GLOBAL_APP_SECRET`)
      3. `PINTEREST_ACCESS_TOKEN_{DIV}` (aliases: `PINTEREST_{DIV}_ACCESS_TOKEN`)
      4. `PINTEREST_REFRESH_TOKEN_{DIV}` (aliases: `PINTEREST_{DIV}_REFRESH_TOKEN`)
      5. `PINTEREST_BOARD_ID_{DIV}` (aliases: `PINTEREST_{DIV}_BOARD_ID`)
    Single-account fallback (`PINTEREST_ACCESS_TOKEN` / `PINTEREST_REFRESH_TOKEN` / `PINTEREST_BOARD_ID`)
    is strictly scoped to `PINTEREST_FALLBACK_DIVISION` (default `KFG`) to prevent cross-account leaks.
    """
    u = assert_global_pinterest_allowed(div)
    e = env if env is not None else os.environ
    fallback_div = (e.get("PINTEREST_FALLBACK_DIVISION") or "KFG").strip().upper()

    def _pick(keys: Sequence[str]) -> Tuple[str, str]:
        for k in keys:
            v = str(e.get(k, "") or "").strip()
            if v:
                return k, v
        return keys[0], ""

    app_id_k, app_id_raw = _pick(("PINTEREST_APP_ID", "PINTEREST_GLOBAL_APP_ID"))
    app_sec_k, app_sec_raw = _pick(("PINTEREST_APP_SECRET", "PINTEREST_GLOBAL_APP_SECRET"))

    tok_keys = [f"PINTEREST_ACCESS_TOKEN_{u}", f"PINTEREST_{u}_ACCESS_TOKEN"]
    ref_keys = [f"PINTEREST_REFRESH_TOKEN_{u}", f"PINTEREST_{u}_REFRESH_TOKEN"]
    brd_keys = [f"PINTEREST_BOARD_ID_{u}", f"PINTEREST_{u}_BOARD_ID"]
    if u == fallback_div:
        tok_keys.append("PINTEREST_ACCESS_TOKEN")
        ref_keys.append("PINTEREST_REFRESH_TOKEN")
        brd_keys.append("PINTEREST_BOARD_ID")

    tok_k, tok_raw = _pick(tok_keys)
    ref_k, ref_raw = _pick(ref_keys)
    brd_k, brd_raw = _pick(brd_keys)

    ok_app_id, app_id, r_app_id = _clean_secret(app_id_raw, min_len=4)
    ok_app_sec, app_sec, r_app_sec = _clean_secret(app_sec_raw, min_len=8)
    ok_tok, tok, r_tok = _clean_secret(tok_raw, min_len=16)
    ok_ref, ref, r_ref = _clean_secret(ref_raw, min_len=16)

    brd_clean = brd_raw.strip().strip('"').strip("'")
    ok_brd = bool(BOARD_ID_RE.match(brd_clean))
    r_brd = "valid" if ok_brd else ("missing_or_empty" if not brd_clean else "malformed_numeric_board_id")

    # Full 5-key check (for automated production + 30d token refresh)
    all_5_configured = bool(ok_app_id and ok_app_sec and ok_tok and ok_ref and ok_brd)
    # Refresh-capable even if current access_token expired/blank, as long as app_id+app_secret+refresh_token+board_id exist
    can_refresh = bool(ok_app_id and ok_app_sec and ok_ref)
    can_publish = bool(ok_brd and (ok_tok or can_refresh))

    missing_keys: List[str] = []
    if not ok_app_id:
        missing_keys.append("PINTEREST_APP_ID")
    if not ok_app_sec:
        missing_keys.append("PINTEREST_APP_SECRET")
    if not ok_tok:
        missing_keys.append(f"PINTEREST_ACCESS_TOKEN_{u}")
    if not ok_ref:
        missing_keys.append(f"PINTEREST_REFRESH_TOKEN_{u}")
    if not ok_brd:
        missing_keys.append(f"PINTEREST_BOARD_ID_{u}")

    return {
        "division": u,
        "account_handle": DIV_PINTEREST_CONFIG[u]["account_handle"],
        "all_5_configured": all_5_configured,
        "can_publish": can_publish,
        "can_refresh": can_refresh,
        "app_id": app_id,
        "app_id_source": app_id_k,
        "app_secret": app_sec,
        "app_secret_source": app_sec_k,
        "access_token": tok,
        "access_token_source": tok_k,
        "access_token_masked": mask_secret(tok),
        "refresh_token": ref,
        "refresh_token_source": ref_k,
        "refresh_token_masked": mask_secret(ref),
        "board_id": brd_clean if ok_brd else "",
        "board_id_source": brd_k,
        "missing_keys": missing_keys,
        "required_5_keys": [
            "PINTEREST_APP_ID",
            "PINTEREST_APP_SECRET",
            f"PINTEREST_ACCESS_TOKEN_{u}",
            f"PINTEREST_REFRESH_TOKEN_{u}",
            f"PINTEREST_BOARD_ID_{u}",
        ],
        "reasons": {
            "app_id": r_app_id,
            "app_secret": r_app_sec,
            "access_token": r_tok,
            "refresh_token": r_ref,
            "board_id": r_brd,
        },
    }


# ---------------------------------------------------------------------------
# Destination Link & Content Compliance Validators (Fail-Closed)
# ---------------------------------------------------------------------------
def validate_pin_link(div: str, url: str) -> str:
    u = assert_global_pinterest_allowed(div)
    s = str(url or "").strip()
    host = DIV_PINTEREST_CONFIG[u]["domain"]
    low = s.lower()
    if "internal_check" in low:
        raise PinterestScopeBlockedError(f"[{u}] Forbidden internal_check in Pin link: {s}")
    if "utm_source=" in low or "utm_medium=" in low:
        raise PinterestScopeBlockedError(f"[{u}] Raw UTM query forbidden; use clean /go/pin*: {s}")
    if not re.match(rf"^https://{re.escape(host)}/go/pin(?:-[a-z0-9-]+)?$", s):
        raise PinterestScopeBlockedError(
            f"[{u}] Pin destination URL must match https://{host}/go/pin or /go/pin-*, got: {s}"
        )
    return s


def _sanitize_pin_text_for_compliance(div: str, title: str, description: str) -> Tuple[str, str]:
    u = assert_global_pinterest_allowed(div)
    t = re.sub(r"\s+", " ", str(title or "")).strip()
    d = re.sub(r"\s+", " ", str(description or "")).strip()
    # Scrub legacy paid price leaks & GBA standalone 恐怖指数 defensively if catalog had legacy entries
    if u in ("TOM", "KFG"):
        t = USD_PAID_PRICE_RE.sub("", t)
        d = USD_PAID_PRICE_RE.sub("", d)
    elif u == "GBA":
        t = JPY_PAID_PRICE_RE.sub("", t)
        d = JPY_PAID_PRICE_RE.sub("", d)
        t = GBA_STANDALONE_FEAR_INDEX_RE.sub("恐怖と強欲指数", t)
        d = GBA_STANDALONE_FEAR_INDEX_RE.sub("恐怖と強欲指数", d)
        t = t.replace("【警告】", "")
        d = d.replace("【警告】", "")
    t = re.sub(r"\s{2,}", " ", t).strip()[:100]
    d = re.sub(r"\s{2,}", " ", d).strip()[:500]
    return t, d


def validate_pin_record_compliance(record: Dict[str, Any]) -> Dict[str, Any]:
    u = assert_global_pinterest_allowed(str(record.get("division") or ""))
    link = validate_pin_link(u, str(record.get("link") or ""))
    title, desc = _sanitize_pin_text_for_compliance(
        u,
        str(record.get("title") or ""),
        str(record.get("description") or ""),
    )
    alt = re.sub(r"\s+", " ", str(record.get("alt_text") or title)).strip()[:500]

    if len(title) < 8:
        raise PinterestComplianceError(f"[{u}] Pin title too short ({len(title)} chars): {title!r}")
    if len(desc) < 20:
        raise PinterestComplianceError(f"[{u}] Pin description too short ({len(desc)} chars)")

    combined = f"{title}\n{desc}\n{alt}"
    if HANGUL_RE.search(combined):
        raise PinterestComplianceError(f"[{u}] Hangul leaked in Global Pinterest pin '{record.get('pin_key')}'")
    if u in ("TOM", "KFG") and USD_PAID_PRICE_RE.search(combined):
        raise PinterestComplianceError(f"[{u}] #70 paid price leak in pin '{record.get('pin_key')}'")
    if u == "GBA":
        if JPY_PAID_PRICE_RE.search(combined):
            raise PinterestComplianceError(f"[GBA] #70 JPY paid price leak in pin '{record.get('pin_key')}'")
        for bad in GBA_FORBIDDEN_SUBSTRINGS:
            if bad.lower() in combined.lower():
                raise PinterestComplianceError(f"[GBA] Forbidden term '{bad}' in pin '{record.get('pin_key')}'")
        if GBA_STANDALONE_FEAR_INDEX_RE.search(combined):
            raise PinterestComplianceError(f"[GBA] Standalone '恐怖指数' detected in pin '{record.get('pin_key')}'")

    img_url = str(record.get("image_url") or "").strip()
    local_png = str(record.get("local_png") or "").strip()
    if not img_url and not local_png:
        raise PinterestComplianceError(f"[{u}] Pin '{record.get('pin_key')}' missing both image_url and local_png")
    if img_url and not img_url.startswith("https://"):
        raise PinterestComplianceError(f"[{u}] Pin image_url must be https://, got {img_url}")

    out = dict(record)
    out.update({
        "division": u,
        "title": title,
        "description": desc,
        "alt_text": alt,
        "link": link,
        "title_sha256": hashlib.sha256(title.lower().encode("utf-8")).hexdigest()[:16],
    })
    return out


# ---------------------------------------------------------------------------
# 50+ Pin Catalog & Local 1000x1500 PNG Loader
# ---------------------------------------------------------------------------
def _normalize_pin_slug(raw_slug: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", str(raw_slug or "").strip().lower()).strip("-")
    if not s:
        return "pin"
    if not s.startswith("pin"):
        s = f"pin-{s}"
    return s


def load_50pin_queue(
    divs: Sequence[str] = ALLOWED_GLOBAL_DIVS,
    *,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    anchor_manifest_path: Path = DEFAULT_ANCHOR_MANIFEST_PATH,
    renders_dir: Path = DEFAULT_RENDERS_DIR,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Builds the unified, deduplicated 50+ Pin Queue strictly for Global divisions (`TOM`, `KFG`, `GBA`):
      Source 1: `data/pinterest_rss_catalog.json` (primary 1000x1500 catalog -> official `/pins/{filename}` + `/go/pin-{slug}`)
      Source 2: `data/pinterest_3x2_schedule_manifest.json` (anchor 1000x1500 renders)
      Source 3: `data/pinterest_renders/*.png` (local Global 1000x1500 PNGs; HERO/KFK strictly ignored)
    """
    allowed_set = [assert_global_pinterest_allowed(d) for d in divs]
    queues: Dict[str, List[Dict[str, Any]]] = {d: [] for d in allowed_set}
    seen_keys: Dict[str, set] = {d: set() for d in allowed_set}

    # Index any local PNGs by basename so catalog items can fall back to local image_base64 if needed
    local_png_by_name: Dict[str, Path] = {}
    if renders_dir.is_dir():
        for png in sorted(renders_dir.rglob("*.png")):
            up_name = png.name.upper()
            if "HERO" in up_name or "KFK" in up_name:
                continue
            local_png_by_name[png.name] = png

    # 1. Primary catalog (`data/pinterest_rss_catalog.json`)
    if catalog_path.is_file():
        cat = json.loads(catalog_path.read_text(encoding="utf-8"))
        for d in allowed_set:
            cfg = DIV_PINTEREST_CONFIG[d]
            for it in cat.get(d) or []:
                if not isinstance(it, dict):
                    continue
                pin_key = str(it.get("id") or it.get("slug") or it.get("filename") or "").strip()
                if not pin_key or pin_key in seen_keys[d]:
                    continue
                fn = str(it.get("filename") or "").strip()
                slug = _normalize_pin_slug(str(it.get("slug") or ""))
                link = f"https://{cfg['domain']}/go/{slug}" if slug != "pin" else cfg["default_go_pin"]
                img_url = f"{cfg['pins_base_url']}/{fn}" if fn else ""
                local_match = local_png_by_name.get(fn)
                raw_title = str(it.get("rss_title") or it.get("headline") or "").strip()
                raw_desc = str(it.get("rss_description") or it.get("subtitle") or raw_title).strip()
                raw_alt = str(it.get("headline") or raw_title).strip()
                rec = validate_pin_record_compliance({
                    "division": d,
                    "pin_key": pin_key,
                    "source": "pinterest_rss_catalog",
                    "filename": fn,
                    "title": raw_title,
                    "description": raw_desc,
                    "alt_text": raw_alt,
                    "link": link,
                    "image_url": img_url,
                    "local_png": str(local_match) if local_match else "",
                })
                queues[d].append(rec)
                seen_keys[d].add(pin_key)

    # 2. Anchor 3x2 schedule manifest (`data/pinterest_3x2_schedule_manifest.json`)
    if anchor_manifest_path.is_file():
        am = json.loads(anchor_manifest_path.read_text(encoding="utf-8"))
        for p in am.get("pins") or []:
            if not isinstance(p, dict):
                continue
            d = str(p.get("division") or "").strip().upper()
            if d not in queues:
                continue
            tpl = str(p.get("template") or "anchor").strip()
            pin_key = f"{d.lower()}_{tpl.lower()}"
            if pin_key in seen_keys[d]:
                continue
            png_raw = str(p.get("png_path") or "").strip()
            png_p = Path(png_raw) if png_raw else None
            if png_p and not png_p.is_file():
                png_p = local_png_by_name.get(png_p.name)
            if not png_p or not png_p.is_file():
                continue
            rec = validate_pin_record_compliance({
                "division": d,
                "pin_key": pin_key,
                "source": "pinterest_3x2_anchor",
                "filename": png_p.name,
                "title": str(p.get("title") or ""),
                "description": str(p.get("description") or ""),
                "alt_text": str(p.get("title") or ""),
                "link": str(p.get("link") or DIV_PINTEREST_CONFIG[d]["default_go_pin"]),
                "image_url": "",
                "local_png": str(png_p),
            })
            queues[d].append(rec)
            seen_keys[d].add(pin_key)

    return queues


# ---------------------------------------------------------------------------
# Persistent Ledger, 14-Day Dedup & Rate Limits
# ---------------------------------------------------------------------------
def load_ledger(path: Path = DEFAULT_LEDGER_PATH) -> Dict[str, Any]:
    if path.is_file():
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("pins", [])
                d.setdefault("cooldowns", {})
                d.setdefault("token_refreshes", {})
                return d
        except Exception:
            pass
    return {
        "schema_version": "pinterest-v5-50pin-ledger-v1",
        "pins": [],
        "cooldowns": {},
        "token_refreshes": {},
    }


def save_ledger(ledger: Dict[str, Any], path: Path = DEFAULT_LEDGER_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).isoformat()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _parse_iso(ts: str) -> Optional[dt.datetime]:
    if not ts:
        return None
    try:
        parsed = dt.datetime.fromisoformat(ts)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=KST)
        return parsed
    except Exception:
        return None


def check_division_rate_limits(
    div: str,
    ledger: Dict[str, Any],
    now_kst: dt.datetime,
) -> Tuple[bool, str]:
    u = assert_global_pinterest_allowed(div)
    cd = (ledger.get("cooldowns") or {}).get(u)
    if isinstance(cd, dict):
        until = _parse_iso(str(cd.get("until_kst") or ""))
        if until is not None and now_kst < until:
            rem_h = (until - now_kst).total_seconds() / 3600.0
            return False, f"SKIP_API_COOLDOWN({rem_h:.1f}h_left)"

    today_str = now_kst.strftime("%Y-%m-%d")
    live = [
        r for r in (ledger.get("pins") or [])
        if str(r.get("division") or "").upper() == u and r.get("status") == "PUBLISHED_V5_LIVE"
    ]

    today_cnt = 0
    latest_ts: Optional[dt.datetime] = None
    for r in live:
        pts = _parse_iso(str(r.get("published_at_kst") or ""))
        if pts is None:
            continue
        if pts.astimezone(KST).strftime("%Y-%m-%d") == today_str:
            today_cnt += 1
        if latest_ts is None or pts > latest_ts:
            latest_ts = pts

    if today_cnt >= MAX_PINS_PER_DIV_PER_DAY:
        return False, f"SKIP_DAILY_CAP({today_cnt}/{MAX_PINS_PER_DIV_PER_DAY})"
    if latest_ts is not None:
        gap_h = (now_kst - latest_ts).total_seconds() / 3600.0
        if 0 <= gap_h < MIN_HOURS_BETWEEN_PINS:
            return False, f"SKIP_MIN_SPACING({gap_h:.1f}h<{MIN_HOURS_BETWEEN_PINS:.0f}h)"
    return True, "OK"


def select_next_non_duplicate_pin(
    div: str,
    queue_items: Sequence[Dict[str, Any]],
    ledger: Dict[str, Any],
    now_kst: dt.datetime,
) -> Optional[Dict[str, Any]]:
    u = assert_global_pinterest_allowed(div)
    if not queue_items:
        return None
    cutoff = now_kst - dt.timedelta(days=DEDUP_WINDOW_DAYS)
    recent_keys = set()
    recent_hashes = set()
    for r in ledger.get("pins") or []:
        if str(r.get("division") or "").upper() != u or r.get("status") != "PUBLISHED_V5_LIVE":
            continue
        pts = _parse_iso(str(r.get("published_at_kst") or ""))
        if pts is not None and pts >= cutoff:
            if r.get("pin_key"):
                recent_keys.add(str(r["pin_key"]))
            if r.get("title_sha256"):
                recent_hashes.add(str(r["title_sha256"]))

    doy = now_kst.timetuple().tm_yday
    rotated = list(queue_items[doy % len(queue_items):]) + list(queue_items[: doy % len(queue_items)])
    for item in rotated:
        if item["pin_key"] in recent_keys or item["title_sha256"] in recent_hashes:
            continue
        return dict(item)
    return None


# ---------------------------------------------------------------------------
# Official Pinterest API v5 HTTP Layer + 30-Day OAuth2 Token Refresher
# ---------------------------------------------------------------------------
HttpFunc = Callable[[str, str, Dict[str, str], Optional[bytes], int], Tuple[int, Dict[str, Any]]]
HeadFunc = Callable[[str, int], int]


def default_http(
    method: str,
    url: str,
    headers: Dict[str, str],
    data: Optional[bytes],
    timeout: int = 30,
) -> Tuple[int, Dict[str, Any]]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "api.pinterest.com":
        raise PinterestPolicyError(f"Blocked non-official Pinterest API host: {parsed.hostname}")
    req = urllib.request.Request(url, data=data, method=method.upper(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        safe = redact_secrets_in_text(raw)
        try:
            body = json.loads(safe)
        except Exception:
            body = {"raw_error": safe[:360]}
        return int(e.code), body
    except Exception as e:
        return 599, {"error": redact_secrets_in_text(str(e))[:320]}


def default_head_status(url: str, timeout: int = 12) -> int:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "DreamCompanyPinterestV5/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as e:
        return int(e.code)
    except Exception:
        return 0


def refresh_pinterest_access_token_30d(
    div: str,
    ledger: Dict[str, Any],
    *,
    now_kst: Optional[dt.datetime] = None,
    dry_run: bool = False,
    force: bool = False,
    env: Optional[Dict[str, str]] = None,
    http_fn: HttpFunc = default_http,
) -> Dict[str, Any]:
    """
    Official Pinterest API v5 30-day Access Token refresh:
      POST https://api.pinterest.com/v5/oauth/token
      Authorization: Basic base64(app_id:app_secret)
      Content-Type: application/x-www-form-urlencoded
      Body: grant_type=refresh_token&refresh_token=...
    """
    u = assert_global_pinterest_allowed(div)
    now = now_kst or dt.datetime.now(KST)
    creds = resolve_pinterest_5keys(u, env=env)

    if not creds["can_refresh"]:
        return {
            "division": u,
            "ok": True,
            "status": "SKIP_SECRETS_NOT_CONFIGURED",
            "dry_run_passed": True,
            "missing_keys": creds["missing_keys"],
            "required_5_keys": creds["required_5_keys"],
            "ledger_mutated": False,
        }

    ref_meta = (ledger.get("token_refreshes") or {}).get(u) or {}
    last_ref = _parse_iso(str(ref_meta.get("last_refreshed_at_kst") or ""))
    age_days = (now - last_ref).days if last_ref is not None else 999
    if not force and age_days < TOKEN_REFRESH_INTERVAL_DAYS and creds["access_token"]:
        return {
            "division": u,
            "ok": True,
            "status": "SKIP_TOKEN_FRESH",
            "age_days": age_days,
            "refresh_interval_days": TOKEN_REFRESH_INTERVAL_DAYS,
            "access_token_masked": creds["access_token_masked"],
            "ledger_mutated": False,
        }

    if dry_run:
        return {
            "division": u,
            "ok": True,
            "status": "DRY_RUN_REFRESH_READY",
            "endpoint": PINTEREST_OAUTH_TOKEN_URL,
            "grant_type": "refresh_token",
            "age_days": age_days,
            "refresh_token_masked": creds["refresh_token_masked"],
            "ledger_mutated": False,
        }

    basic = base64.b64encode(f"{creds['app_id']}:{creds['app_secret']}".encode("utf-8")).decode("ascii")
    form = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": creds["refresh_token"],
    }).encode("utf-8")
    code, body = http_fn(
        "POST",
        PINTEREST_OAUTH_TOKEN_URL,
        {
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "DreamCompanyPinterestV5/1.0",
        },
        form,
        25,
    )
    if code >= 400 or not body.get("access_token"):
        return {
            "division": u,
            "ok": False,
            "status": "REFRESH_FAILED",
            "http_code": code,
            "error_detail": redact_secrets_in_text(
                json.dumps(body, ensure_ascii=False)[:300],
                [creds["app_secret"], creds["refresh_token"], creds["access_token"]],
            ),
            "ledger_mutated": False,
        }

    new_access = str(body["access_token"]).strip()
    new_refresh = str(body.get("refresh_token") or "").strip()
    expires_in = int(body.get("expires_in") or 2592000)  # 30 days default
    expires_at = (now + dt.timedelta(seconds=expires_in)).isoformat()

    ledger.setdefault("token_refreshes", {})[u] = {
        "last_refreshed_at_kst": now.isoformat(),
        "expires_in_sec": expires_in,
        "estimated_expires_at_kst": expires_at,
        "access_token_masked": mask_secret(new_access),
        "refresh_rotated": bool(new_refresh),
    }
    return {
        "division": u,
        "ok": True,
        "status": "REFRESHED_LIVE",
        "expires_in_sec": expires_in,
        "expires_in_days": round(expires_in / 86400.0, 1),
        "estimated_expires_at_kst": expires_at,
        "new_access_token_masked": mask_secret(new_access),
        "refresh_rotated": bool(new_refresh),
        "ledger_mutated": True,
        "_ephemeral_access_token": new_access,
        "_ephemeral_refresh_token": new_refresh,
    }


def _sync_github_secret(secret_name: str, secret_value: str, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    e = env if env is not None else os.environ
    gh_pat = (e.get("GH_SECRETS_PAT") or "").strip()
    if not gh_pat or not secret_value:
        return {"synced": False, "reason": "GH_SECRETS_PAT_not_configured"}
    sub_env = dict(os.environ)
    sub_env["GH_TOKEN"] = gh_pat
    try:
        proc = subprocess.run(
            ["gh", "secret", "set", secret_name],
            input=secret_value,
            text=True,
            capture_output=True,
            timeout=25,
            env=sub_env,
            check=False,
        )
        if proc.returncode == 0:
            return {"synced": True, "secret_name": secret_name}
        return {
            "synced": False,
            "secret_name": secret_name,
            "reason": redact_secrets_in_text((proc.stderr or proc.stdout or f"rc={proc.returncode}")[:200], [secret_value, gh_pat]),
        }
    except Exception as exc:
        return {
            "synced": False,
            "secret_name": secret_name,
            "reason": redact_secrets_in_text(str(exc)[:200], [secret_value, gh_pat]),
        }


def _strip_ephemeral(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_ephemeral(v) for k, v in obj.items() if not str(k).startswith("_ephemeral_")}
    if isinstance(obj, list):
        return [_strip_ephemeral(v) for v in obj]
    return obj


# ---------------------------------------------------------------------------
# Media Source Resolution & Live Pin Publish (`POST /v5/pins`)
# ---------------------------------------------------------------------------
def build_v5_pin_payload(
    item: Dict[str, Any],
    board_id: str,
    *,
    check_remote_head: bool = False,
    head_fn: HeadFunc = default_head_status,
) -> Tuple[Dict[str, Any], str]:
    """
    Constructs an official Pinterest v5 `POST /v5/pins` payload.
    Prefers verified public HTTPS `image_url`; falls back to `image_base64` from local PNG.
    """
    clean = validate_pin_record_compliance(item)
    img_url = str(clean.get("image_url") or "").strip()
    local_png = Path(str(clean.get("local_png") or "")) if clean.get("local_png") else None

    media_source: Optional[Dict[str, str]] = None
    media_mode = ""

    if img_url:
        if not check_remote_head or head_fn(img_url, 12) == 200:
            media_source = {"source_type": "image_url", "url": img_url}
            media_mode = "image_url"

    if media_source is None and local_png and local_png.is_file():
        b64 = base64.b64encode(local_png.read_bytes()).decode("ascii")
        media_source = {
            "source_type": "image_base64",
            "content_type": "image/png",
            "data": b64,
        }
        media_mode = "image_base64"

    if media_source is None:
        raise PinterestComplianceError(
            f"[{clean['division']}] Neither live image_url ({img_url}) nor local_png is available for '{clean['pin_key']}'"
        )

    payload = {
        "board_id": str(board_id).strip(),
        "title": clean["title"][:100],
        "description": clean["description"][:500],
        "link": clean["link"],
        "alt_text": clean["alt_text"][:500],
        "media_source": media_source,
    }
    return payload, media_mode


def run_publish_for_division(
    div: str,
    queue_items: Sequence[Dict[str, Any]],
    ledger: Dict[str, Any],
    *,
    now_kst: Optional[dt.datetime] = None,
    dry_run: bool = False,
    check_remote_head: bool = False,
    env: Optional[Dict[str, str]] = None,
    http_fn: HttpFunc = default_http,
    head_fn: HeadFunc = default_head_status,
) -> Dict[str, Any]:
    u = assert_global_pinterest_allowed(div)
    now = now_kst or dt.datetime.now(KST)
    creds = resolve_pinterest_5keys(u, env=env)

    # 1. Rate limits & 24h error cooldown
    ok_rate, rate_reason = check_division_rate_limits(u, ledger, now)
    if not ok_rate and not dry_run:
        return {"division": u, "ok": True, "status": rate_reason, "queue_size": len(queue_items), "ledger_mutated": False}

    # 2. Pick next 14-day non-duplicate pin (skip unreachable remote PNGs when checking live HEAD)
    selected: Optional[Dict[str, Any]] = None
    payload: Optional[Dict[str, Any]] = None
    media_mode = ""

    candidate = select_next_non_duplicate_pin(u, queue_items, ledger, now)
    if candidate is None:
        return {
            "division": u,
            "ok": True,
            "status": "SKIP_14D_QUEUE_EXHAUSTED",
            "queue_size": len(queue_items),
            "ledger_mutated": False,
        }

    # If live HEAD check is enabled and first candidate's URL is 404 without local fallback, scan remaining eligible items
    ordered_scan = [candidate] + [it for it in queue_items if it["pin_key"] != candidate["pin_key"]]
    cutoff = now - dt.timedelta(days=DEDUP_WINDOW_DAYS)
    recent_keys = {
        str(r.get("pin_key"))
        for r in (ledger.get("pins") or [])
        if str(r.get("division") or "").upper() == u
        and r.get("status") == "PUBLISHED_V5_LIVE"
        and (_parse_iso(str(r.get("published_at_kst") or "")) or dt.datetime.min.replace(tzinfo=KST)) >= cutoff
    }
    for cand in ordered_scan:
        if cand["pin_key"] in recent_keys:
            continue
        try:
            payload, media_mode = build_v5_pin_payload(
                cand,
                board_id=creds["board_id"] or "000000000000000000",
                check_remote_head=(check_remote_head and not dry_run),
                head_fn=head_fn,
            )
            selected = cand
            break
        except PinterestComplianceError:
            if not check_remote_head:
                raise
            continue

    if selected is None or payload is None:
        return {
            "division": u,
            "ok": True,
            "status": "SKIP_NO_REACHABLE_PIN_MEDIA",
            "queue_size": len(queue_items),
            "ledger_mutated": False,
        }

    base = {
        "division": u,
        "account_handle": DIV_PINTEREST_CONFIG[u]["account_handle"],
        "queue_size": len(queue_items),
        "pin_key": selected["pin_key"],
        "title": payload["title"],
        "link": payload["link"],
        "media_mode": media_mode,
        "compliance_passed": True,
        "all_5_secrets_configured": creds["all_5_configured"],
        "rate_limit_status": rate_reason,
    }

    # 3. Dry-run or Missing 5 Secrets Graceful Standby (exit 0!)
    if dry_run:
        return {
            **base,
            "ok": True,
            "status": "DRY_RUN_PASS",
            "required_5_keys": creds["required_5_keys"],
            "missing_keys": creds["missing_keys"],
            "ledger_mutated": False,
        }

    if not creds["can_publish"]:
        return {
            **base,
            "ok": True,
            "status": "SKIP_SECRETS_NOT_CONFIGURED",
            "dry_run_passed": True,
            "missing_keys": creds["missing_keys"],
            "required_5_keys": creds["required_5_keys"],
            "ledger_mutated": False,
        }

    # 4. Auto-refresh 30d access token proactively when >=25d old or missing
    active_token = creds["access_token"]
    ledger_mutated = False
    ref_summary: Optional[Dict[str, Any]] = None
    if creds["can_refresh"]:
        ref_res = refresh_pinterest_access_token_30d(
            u, ledger, now_kst=now, dry_run=False, force=(not active_token), env=env, http_fn=http_fn
        )
        if ref_res.get("status") == "REFRESHED_LIVE" and ref_res.get("_ephemeral_access_token"):
            active_token = str(ref_res["_ephemeral_access_token"])
            ledger_mutated = True
            ref_summary = _strip_ephemeral(ref_res)

    if not active_token:
        return {
            **base,
            "ok": False,
            "status": "TOKEN_UNAVAILABLE_AFTER_REFRESH",
            "refresh_result": ref_summary,
            "ledger_mutated": ledger_mutated,
        }

    # 5. Live `POST https://api.pinterest.com/v5/pins` (retry once after 401 token refresh)
    def _post_pin(tok: str) -> Tuple[int, Dict[str, Any]]:
        return http_fn(
            "POST",
            PINTEREST_PINS_URL,
            {
                "Authorization": f"Bearer {tok}",
                "Content-Type": "application/json",
                "User-Agent": "DreamCompanyPinterestV5/1.0",
            },
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            30,
        )

    code, body = _post_pin(active_token)
    if code == 401 and creds["can_refresh"]:
        ref2 = refresh_pinterest_access_token_30d(
            u, ledger, now_kst=now, dry_run=False, force=True, env=env, http_fn=http_fn
        )
        if ref2.get("status") == "REFRESHED_LIVE" and ref2.get("_ephemeral_access_token"):
            active_token = str(ref2["_ephemeral_access_token"])
            ledger_mutated = True
            ref_summary = _strip_ephemeral(ref2)
            code, body = _post_pin(active_token)

    if code >= 400 or not body.get("id"):
        if code in (401, 403, 429):
            until_iso = (now + dt.timedelta(hours=COOLDOWN_HOURS_ON_API_ERROR)).isoformat()
            ledger.setdefault("cooldowns", {})[u] = {
                "until_kst": until_iso,
                "http_code": code,
                "reason": redact_secrets_in_text(json.dumps(body, ensure_ascii=False)[:200], [active_token]),
            }
            ledger_mutated = True
            return {
                **base,
                "ok": True,
                "status": f"SKIP_API_COOLDOWN_HTTP_{code}",
                "cooldown_until_kst": until_iso,
                "ledger_mutated": ledger_mutated,
            }
        return {
            **base,
            "ok": False,
            "status": "PUBLISH_FAILED",
            "http_code": code,
            "error_detail": redact_secrets_in_text(json.dumps(body, ensure_ascii=False)[:300], [active_token]),
            "ledger_mutated": ledger_mutated,
        }

    pin_id = str(body["id"])
    ledger.setdefault("pins", []).append({
        "division": u,
        "pin_key": selected["pin_key"],
        "title_sha256": selected["title_sha256"],
        "pin_id": pin_id,
        "board_id": creds["board_id"],
        "link": payload["link"],
        "title": payload["title"],
        "media_mode": media_mode,
        "status": "PUBLISHED_V5_LIVE",
        "published_at_kst": now.isoformat(),
    })
    ledger["pins"] = ledger["pins"][-500:]
    if u in (ledger.get("cooldowns") or {}):
        ledger["cooldowns"].pop(u, None)

    return {
        **base,
        "ok": True,
        "status": "PUBLISHED_V5_LIVE",
        "pin_id": pin_id,
        "board_id": creds["board_id"],
        "refresh_result": ref_summary,
        "ledger_mutated": True,
    }


def parse_divs_arg(raw: str) -> List[str]:
    s = (raw or "ALL").strip().upper()
    if s == "ALL":
        return list(ALLOWED_GLOBAL_DIVS)
    parts = [p.strip() for p in s.split(",") if p.strip()]
    return [assert_global_pinterest_allowed(p) for p in parts]


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Dream Company Official Pinterest API v5 50+ Pin Publisher & 30-Day OAuth2 Refresher"
    )
    ap.add_argument("--divs", default="ALL", help="Comma-separated Global divisions (TOM,KFG,GBA) or ALL")
    ap.add_argument("--dry-run", action="store_true", help="Validate 50+ pin queue & compliance without live POST")
    ap.add_argument("--audit-queue", action="store_true", help="Print full 50+ pin queue summary and exit 0")
    ap.add_argument("--refresh-tokens", action="store_true", help="Refresh 30-day OAuth2 access tokens via /v5/oauth/token")
    ap.add_argument("--force-refresh", action="store_true", help="Force token refresh regardless of 25-day interval")
    ap.add_argument("--sync-github-secrets", action="store_true", help="Sync refreshed tokens via gh secret set if GH_SECRETS_PAT exists")
    ap.add_argument("--check-remote-head", action="store_true", help="Verify remote PNG HEAD 200 before live POST")
    ap.add_argument("--catalog-path", default=str(DEFAULT_CATALOG_PATH))
    ap.add_argument("--anchor-manifest-path", default=str(DEFAULT_ANCHOR_MANIFEST_PATH))
    ap.add_argument("--renders-dir", default=str(DEFAULT_RENDERS_DIR))
    ap.add_argument("--ledger-path", default=str(DEFAULT_LEDGER_PATH))
    args = ap.parse_args(argv)

    divs = parse_divs_arg(args.divs)
    queues = load_50pin_queue(
        divs,
        catalog_path=Path(args.catalog_path),
        anchor_manifest_path=Path(args.anchor_manifest_path),
        renders_dir=Path(args.renders_dir),
    )

    if args.audit_queue:
        total = sum(len(v) for v in queues.values())
        print(json.dumps({
            "ok": total >= 50 or len(divs) < 3,
            "mode": "audit_queue",
            "total_pins_loaded": total,
            "counts_by_div": {d: len(queues[d]) for d in divs},
            "sample_by_div": {
                d: (queues[d][0] if queues[d] else None) for d in divs
            },
        }, ensure_ascii=False, indent=2), flush=True)
        return 0

    ledger_path = Path(args.ledger_path)
    ledger = load_ledger(ledger_path)
    now_kst = dt.datetime.now(KST)

    results: List[Dict[str, Any]] = []
    any_hard_failure = False
    ledger_dirty = False

    for d in divs:
        if args.refresh_tokens:
            res = refresh_pinterest_access_token_30d(
                d, ledger, now_kst=now_kst, dry_run=args.dry_run, force=args.force_refresh
            )
            if args.sync_github_secrets and res.get("status") == "REFRESHED_LIVE":
                if res.get("_ephemeral_access_token"):
                    res["access_token_sync"] = _sync_github_secret(
                        f"PINTEREST_ACCESS_TOKEN_{d}", str(res["_ephemeral_access_token"])
                    )
                if res.get("_ephemeral_refresh_token"):
                    res["refresh_token_sync"] = _sync_github_secret(
                        f"PINTEREST_REFRESH_TOKEN_{d}", str(res["_ephemeral_refresh_token"])
                    )
        else:
            res = run_publish_for_division(
                d,
                queues[d],
                ledger,
                now_kst=now_kst,
                dry_run=args.dry_run,
                check_remote_head=args.check_remote_head,
            )

        if res.get("ledger_mutated"):
            ledger_dirty = True
        if not res.get("ok"):
            any_hard_failure = True
        results.append(_strip_ephemeral(res))

    if ledger_dirty and not args.dry_run:
        save_ledger(ledger, ledger_path)

    print(json.dumps({
        "ok": not any_hard_failure,
        "mode": "refresh_tokens" if args.refresh_tokens else ("dry_run" if args.dry_run else "publish"),
        "timestamp_kst": now_kst.isoformat(),
        "total_pins_loaded": sum(len(queues[d]) for d in divs),
        "counts_by_div": {d: len(queues[d]) for d in divs},
        "ledger_saved": bool(ledger_dirty and not args.dry_run),
        "results": results,
    }, ensure_ascii=False, indent=2), flush=True)
    return 1 if any_hard_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
