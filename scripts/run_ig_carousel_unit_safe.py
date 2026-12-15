#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Dream Company — Standing Directive #76 Safe pythonw.exe IG Carousel Publisher (R2 24h-Auto-Refresh)
==================================================================================================
Why this script exists:
  - R2 bucket `dreamcompany-reels-staging` has a 24h auto-expire lifecycle rule (`auto-expire-reels-24h`).
  - Before publishing (or during `--preflight --refresh-r2`), this runner verifies all 5 local slide PNGs
    exist (>10KB) and automatically re-uploads any 404/expired slide to R2 so carousels NEVER fail with
    R2 HTTP 404 even when deferred to the next day.
  - 100% pythonw.exe safe: redirects sys.stdout/sys.stderr to a dedicated UTF-8 log file when None,
    uses CREATE_NO_WINDOW on all child processes, and enforces Meta 4-Rule safety (dedup, >=8h same-account,
    >=45m cross-account, zero auto-comments, 3-criteria verification).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

HQ_ROOT = Path(r"D:\드림컴퍼니")
LOG_FILE = HQ_ROOT / "deliverables" / "publish_queue_20261214" / "ig_carousel_pythonw.log"

if sys.platform == "win32":
    if sys.stdout is None:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        sys.stdout = LOG_FILE.open("a", encoding="utf-8", errors="replace")
    elif hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if sys.stderr is None:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        sys.stderr = LOG_FILE.open("a", encoding="utf-8", errors="replace")
    elif hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

sys.path.insert(0, str(HQ_ROOT / "cloud_automation"))
sys.path.insert(0, str(HQ_ROOT / "scripts"))

import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import run_ig_recovery_unit_20261212 as igrec  # noqa: E402

R2_BUCKET = "dreamcompany-reels-staging"
R2_PUB_BASE = "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev"
JSONL_LOG = HQ_ROOT / "deliverables" / "publish_queue_20261214" / "ig_carousel_publish_history.jsonl"
KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc


def _load_cf_env() -> Dict[str, str]:
    out: Dict[str, str] = {}
    env_p = HQ_ROOT / ".env"
    if env_p.exists():
        for raw in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = raw.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def ensure_carousel_slides_on_r2(slide_urls: List[str], *, allow_upload: bool = True) -> Dict[str, Any]:
    """Ensures all 5 slide PNGs exist locally (>10KB) and return HTTP 200 (>10KB) on R2; re-uploads if expired."""
    local_root = HQ_ROOT / "deliverables"
    cf_env = _load_cf_env() if allow_upload else {}
    acc = cf_env.get("CLOUDFLARE_ACCOUNT_ID", "")
    cf_tok = cf_env.get("CLOUDFLARE_API_TOKEN", "")

    checked = 0
    reuploaded = 0
    sizes: List[int] = []
    for url in slide_urls:
        rel = url.replace(R2_PUB_BASE + "/", "").lstrip("/")
        local_p = local_root / Path(rel)
        if not local_p.is_file() or local_p.stat().st_size < 10_000:
            raise RuntimeError(f"LOCAL_SLIDE_MISSING_OR_TOO_SMALL: {local_p}")
        data = local_p.read_bytes()
        st, cl = igp.http_head_ok(url)
        if st != 200 or cl != len(data):
            if not allow_upload:
                raise RuntimeError(f"R2_SLIDE_EXPIRED_OR_404: {url} (status={st}, cl={cl})")
            if not acc or not cf_tok:
                raise RuntimeError("Missing CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN for R2 refresh")
            safe_key = urllib.parse.quote(rel, safe="/-_.~")
            put_url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/r2/buckets/{R2_BUCKET}/objects/{safe_key}"
            req = urllib.request.Request(
                put_url,
                data=data,
                method="PUT",
                headers={
                    "Authorization": f"Bearer {cf_tok}",
                    "Content-Type": "image/png",
                    "User-Agent": "DreamCompanyR2CarouselRefresh/1.0",
                },
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                if resp.status not in (200, 201):
                    raise RuntimeError(f"R2 PUT failed for {rel}: HTTP {resp.status}")
            st2, cl2 = igp.http_head_ok(url)
            if st2 != 200 or cl2 != len(data):
                raise RuntimeError(f"R2 HEAD failed after upload for {url}: status={st2}, cl={cl2}")
            reuploaded += 1
            sizes.append(cl2)
        else:
            sizes.append(cl)
        checked += 1

    return {"checked": checked, "reuploaded": reuploaded, "sizes": sizes}


def _check_live_carousel_duplicate_and_8h(unit: str, publish_date_kst: str) -> Dict[str, Any]:
    uid = os.environ.get(f"IG_USER_ID_{unit}", "")
    tok = os.environ.get(f"IG_ACCESS_TOKEN_{unit}", "")
    u = f"https://graph.facebook.com/v22.0/{uid}/media?fields=id,media_type,timestamp,permalink,is_ai_generated&limit=5&access_token={tok}"
    r = json.loads(
        urllib.request.urlopen(
            urllib.request.Request(u, headers={"User-Agent": "DreamCompanyCarouselGuard/1.0"}),
            timeout=20,
        ).read().decode("utf-8")
    )
    items = r.get("data") or []
    now_u = dt.datetime.now(UTC)
    same_day_carousel = None
    latest_age_h = 999.0
    for idx, it in enumerate(items):
        ts_str = str(it.get("timestamp") or "")
        if not ts_str:
            continue
        ts_dt = dt.datetime.strptime(ts_str, "%Y-%m-%dT%H:%M:%S%z")
        if idx == 0:
            latest_age_h = (now_u - ts_dt.astimezone(UTC)).total_seconds() / 3600.0
        if (
            str(it.get("media_type") or "").upper() == "CAROUSEL_ALBUM"
            and ts_dt.astimezone(KST).strftime("%Y-%m-%d") == publish_date_kst
        ):
            same_day_carousel = it
    return {
        "safe_8h": latest_age_h >= 8.0,
        "hours_since_last": round(latest_age_h, 2),
        "duplicate_carousel_today": same_day_carousel,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Safe pythonw.exe IG Carousel Publisher with R2 24h auto-refresh")
    ap.add_argument("--unit", required=True, choices=["TOM", "KFG", "GBA", "HERO", "KFK"])
    ap.add_argument("--manifest-date", default="2026-12-12", help="Source manifest date containing ig_carousel")
    ap.add_argument("--preflight", action="store_true", help="Verify local PNGs, R2 HEAD 200, caption, IG token (no publish)")
    ap.add_argument("--no-r2-refresh", action="store_true", help="Do not re-upload missing slides during check")
    args = ap.parse_args()

    unit = args.unit.upper()
    igrec.load_ig_vault_to_env()
    man_path = dmm.get_manifest_path(args.manifest_date)
    manifest = json.loads(man_path.read_text(encoding="utf-8"))
    igc = manifest["units"][unit]["ig_carousel"]
    slide_urls = list(igc["slide_urls"])
    caption = str(igc["caption"])
    today_kst = dt.datetime.now(KST).strftime("%Y-%m-%d")

    r2_info = ensure_carousel_slides_on_r2(slide_urls, allow_upload=(not args.no_r2_refresh))
    live_chk = _check_live_carousel_duplicate_and_8h(unit, today_kst)

    if args.preflight:
        dry = igp.publish_carousel_unit(
            unit,
            caption,
            dry_run=True,
            target_date=args.manifest_date,
            slide_urls_override=slide_urls,
            skip_r2_head=False,
        )
        rep = {
            "mode": "preflight",
            "ran_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
            "unit": unit,
            "manifest_date": args.manifest_date,
            "r2": r2_info,
            "live_check": live_chk,
            "dry_run": dry,
            "verdict": "PREFLIGHT_PASS",
        }
        print(json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
        return 0

    if live_chk.get("duplicate_carousel_today"):
        print(f"[{unit}] [SKIP_DUPLICATE_CAROUSEL_TODAY] {live_chk['duplicate_carousel_today']}", flush=True)
        return 0
    if not live_chk.get("safe_8h"):
        raise SystemExit(f"[{unit}] [FAIL_CLOSED_META_8H] Only {live_chk['hours_since_last']}h since last IG post")

    # Enforce Meta >=45m cross-account spacing against today's ledger (or manifest ledger)
    ledger = dmm.load_publish_ledger(today_kst)
    pstate = dmm.compute_parity_state(ledger, now_utc=dt.datetime.now(UTC))
    if not pstate["ig_spacing_ok"]:
        raise SystemExit(
            f"[{unit}] [FAIL_CLOSED_META_45M] Wait {pstate['ig_wait_minutes_remaining']}m "
            f"(last={pstate['last_ig_publish_utc']})"
        )

    res = igp.publish_carousel_unit(
        unit,
        caption,
        dry_run=False,
        target_date=today_kst,
        slide_urls_override=slide_urls,
        skip_r2_head=False,
    )
    entry = {
        "ran_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "unit": unit,
        "manifest_date": args.manifest_date,
        "r2": r2_info,
        "live_pre_check": live_chk,
        "is_ai_generated": res.get("is_ai_generated"),
        "result": res,
    }
    JSONL_LOG.parent.mkdir(parents=True, exist_ok=True)
    with JSONL_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(json.dumps(entry, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
