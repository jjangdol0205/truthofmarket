#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dream Company — Daily 13:00 KST (04:00 UTC) IG/YT Parity Checker & Safe Auto-Recovery
================================================================================
Runs 30 minutes BEFORE the 13:30 KST RSS watchdog to inspect `publish_ledger_YYYY-MM-DD.json`
against `manifest_YYYY-MM-DD.json` across all 5 divisions (`TOM`, `KFG`, `GBA`, `HERO`, `KFK`).

Safety Guarantees:
  1. If today's `manifest_YYYY-MM-DD.json` does not exist -> exits 0 cleanly (`NO_MANIFEST_FOR_DATE`).
  2. Fail-Closed validation (`validate_manifest_fail_closed`) runs BEFORE any recovery publish.
  3. Live Duplicate-Prevention Backfill: before re-publishing any PENDING slot, probes live
     YouTube Data API (`playlistItems`) and Meta Graph API (`find_recent_live_duplicate` 7.5h guard)
     to backfill already-published IDs into the unified ledger instead of double-posting!
  4. YouTube Missing Slots: safely recovers all missing YT slots sequentially (`HERO -> TOM -> GBA -> KFG -> KFK`)
     in a single run via official YouTube Data API v3.
  5. Meta 4-Rule Safety Guard for IG Missing Slots:
     - Checks cross-account elapsed time since `last_ig_publish_utc`.
     - If `< 45` minutes elapsed -> DEFERS IG recovery (`META_45MIN_SPACING_DEFERRED`).
     - If `>= 45` minutes elapsed -> recovers AT MOST **1** IG slot per parity run
       (`MAX_IG_RECOVERIES_PER_PARITY_RUN = 1`) so multi-account bursts NEVER occur!
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import yt_deliverables_publisher as ytp  # noqa: E402


def _backfill_live_yt_if_present(
    target_date: str,
    manifest: Dict[str, Any],
    missing_yt: List[str],
    manifests_dir: Path,
) -> List[str]:
    still_missing: List[str] = []
    for u in missing_yt:
        if not str(os.environ.get(f"YT_REFRESH_TOKEN_{u}") or "").strip():
            still_missing.append(u)
            continue
        try:
            atok = ytp.refresh_yt_access_token(u)
            dup = ytp.find_existing_yt_video_by_title(u, atok, str(manifest["units"][u]["yt"]["title"]))
            if dup and dup.get("video_id"):
                dmm.record_yt_publish(
                    target_date,
                    u,
                    dup["video_id"],
                    status="BACKFILLED_LIVE",
                    published_at_utc=dup.get("published_at") or None,
                    manifests_dir=manifests_dir,
                )
                print(f"[PARITY_BACKFILL_YT] {u} already live -> {dup['video_id']}", flush=True)
                continue
        except Exception as e:
            print(f"[PARITY_WARN_YT_PROBE] {u}: {e}", flush=True)
        still_missing.append(u)
    return still_missing


def _backfill_live_ig_if_present(
    target_date: str,
    manifest: Dict[str, Any],
    missing_ig: List[str],
    manifests_dir: Path,
) -> List[str]:
    still_missing: List[str] = []
    for u in missing_ig:
        token = str(os.environ.get(f"IG_ACCESS_TOKEN_{u}") or "").strip()
        uid = str(os.environ.get(f"IG_USER_ID_{u}") or "").strip()
        if not token or not uid:
            still_missing.append(u)
            continue
        try:
            raw_cap = str(manifest["units"][u]["ig"]["caption"])
            hydrated, _ = igp.hydrate_dynamic_market_placeholders(u, raw_cap, fetch_live=False)
            dup = igp.find_recent_live_duplicate(uid, token, hydrated)
            if dup and dup.get("existing_media_id"):
                dmm.record_ig_publish(
                    target_date,
                    u,
                    str(dup["existing_media_id"]),
                    permalink=str(dup.get("existing_permalink") or ""),
                    status="BACKFILLED_LIVE",
                    published_at_utc=str(dup.get("existing_timestamp") or "") or None,
                    manifests_dir=manifests_dir,
                )
                print(
                    f"[PARITY_BACKFILL_IG] {u} already live (age={dup.get('age_hours')}h) -> {dup['existing_media_id']}",
                    flush=True,
                )
                continue
        except Exception as e:
            print(f"[PARITY_WARN_IG_PROBE] {u}: {e}", flush=True)
        still_missing.append(u)
    return still_missing


def run_daily_parity_check(
    target_date: str,
    *,
    dry_run: bool = False,
    manifests_dir: Path = dmm.DAILY_MANIFESTS_DIR,
    check_r2_head: bool = True,
    check_go_links_get: bool = True,
    now_utc: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    manifest = dmm.load_daily_manifest(target_date, manifests_dir=manifests_dir, r2_base=igp.R2_BASE)
    if manifest is None:
        return {
            "ok": True,
            "date": target_date,
            "status": "NO_MANIFEST_FOR_DATE",
            "recovered_yt": [],
            "recovered_ig": [],
            "deferred_ig": [],
        }

    # Fail-Closed validation BEFORE any parity action
    validation = dmm.validate_manifest_fail_closed(
        manifest,
        check_r2_head=check_r2_head,
        check_go_links_get=check_go_links_get,
        fetch_live_market=False,
    )

    ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
    pre_state = dmm.compute_parity_state(ledger, now_utc=now_utc)

    missing_yt = list(pre_state["missing_yt"])
    missing_ig = list(pre_state["missing_ig"])

    if not dry_run:
        if missing_yt:
            missing_yt = _backfill_live_yt_if_present(target_date, manifest, missing_yt, manifests_dir)
        if missing_ig:
            missing_ig = _backfill_live_ig_if_present(target_date, manifest, missing_ig, manifests_dir)
        # Recompute spacing state AFTER live backfills so last_ig_publish_utc is exact!
        ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
        pre_state = dmm.compute_parity_state(ledger, now_utc=now_utc)
        missing_yt = list(pre_state["missing_yt"])
        missing_ig = list(pre_state["missing_ig"])

    recovered_yt: List[Dict[str, Any]] = []
    recovered_ig: List[Dict[str, Any]] = []
    deferred_ig: List[Dict[str, Any]] = []

    # 1. YouTube missing slots: safe to recover sequentially in one run
    for u in missing_yt:
        res_yt = ytp.publish_yt_unit_from_manifest(
            u,
            manifest,
            dry_run=dry_run,
            check_r2_head=check_r2_head,
            manifests_dir=manifests_dir,
        )
        recovered_yt.append(res_yt)

    # 2. Instagram missing slots: strict Meta 45-min cross-account spacing + max 1 slot per parity run!
    if missing_ig:
        if not pre_state["ig_spacing_ok"]:
            for u in missing_ig:
                deferred_ig.append({
                    "unit": u,
                    "reason": "META_45MIN_SPACING_DEFERRED",
                    "wait_minutes_remaining": pre_state["ig_wait_minutes_remaining"],
                    "last_ig_publish_utc": pre_state["last_ig_publish_utc"],
                })
        else:
            ig_target = missing_ig[0]
            ig_cap = str(manifest["units"][ig_target]["ig"]["caption"])
            ig_mp4_url = str(manifest["units"][ig_target]["mp4_r2_url"])
            res_ig = igp.publish_reel_unit(
                ig_target,
                ig_cap,
                dry_run=dry_run,
                target_date=target_date,
                mp4_url_override=ig_mp4_url,
                manifests_dir=manifests_dir,
                skip_r2_head=(not check_r2_head),
            )
            recovered_ig.append(res_ig)
            for extra_u in missing_ig[1:]:
                deferred_ig.append({
                    "unit": extra_u,
                    "reason": "META_MAX_1_IG_PER_PARITY_RUN_GUARD",
                    "next_safe_spacing_minutes": dmm.META_CROSS_ACCOUNT_MIN_SPACING_MIN,
                })

    # Re-read ledger & append parity audit record (live mode only)
    post_ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
    post_state = dmm.compute_parity_state(post_ledger, now_utc=now_utc)
    parity_status = "PARITY_5_OF_5_OK" if (not post_state["missing_yt"] and not post_state["missing_ig"]) else "PARITY_PARTIAL_OR_DEFERRED"

    if not dry_run:
        post_ledger.setdefault("parity_runs", []).append({
            "ran_at_kst": dt.datetime.now(dmm.KST).strftime("%Y-%m-%d %H:%M:%S KST"),
            "status": parity_status,
            "recovered_yt_units": [r.get("unit") for r in recovered_yt],
            "recovered_ig_units": [r.get("unit") for r in recovered_ig],
            "deferred_ig": deferred_ig,
            "post_ig_done": post_state["ig_done_count"],
            "post_yt_done": post_state["yt_done_count"],
        })
        dmm.save_publish_ledger(target_date, post_ledger, manifests_dir=manifests_dir)

    return {
        "ok": True,
        "date": target_date,
        "dry_run": dry_run,
        "status": "DRY_RUN_PARITY_PASS" if dry_run else parity_status,
        "manifest_validated_units": validation["validated_units"],
        "pre_parity": pre_state,
        "post_parity": post_state,
        "recovered_yt": recovered_yt,
        "recovered_ig": recovered_ig,
        "deferred_ig": deferred_ig,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Dream Company 13:00 KST IG/YT Parity Checker & Safe Auto-Recovery")
    ap.add_argument("--date", default="", help="Target YYYY-MM-DD (defaults to today KST)")
    ap.add_argument("--dry-run", action="store_true", help="Inspect parity & recovery plan without live publishing")
    ap.add_argument("--skip-r2-head", action="store_true", help="Skip live R2 HEAD check (offline unit tests only)")
    ap.add_argument("--skip-go-check", action="store_true", help="Skip live GET 302->200 check (offline unit tests only)")
    args = ap.parse_args()

    target_date = args.date.strip() or dmm.today_kst_str()
    report = run_daily_parity_check(
        target_date,
        dry_run=args.dry_run,
        check_r2_head=(not args.skip_r2_head),
        check_go_links_get=(not args.skip_go_check),
    )
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
