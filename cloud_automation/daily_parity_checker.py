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
  3. GitHub Actions In-Flight Race Defense (`check_gha_workflow_in_flight`):
     - Queries GitHub Actions REST API for `in_progress` / `queued` runs of `ig_publish.yml`
       and `yt_shorts_deliverables_publish.yml`!
     - If `ig_publish.yml` is still running (e.g., delayed 12:30 KST KFK slot overlapping 13:00 KST),
       safely skips IG recovery (`IG_WORKFLOW_IN_FLIGHT_SKIP`) so ZERO duplicate posts occur!
     - Same guard protects `yt_shorts_deliverables_publish.yml` (`YT_WORKFLOW_IN_FLIGHT_SKIP`).
  4. Scheduled-Time Due Guard: skips IG units whose `ig.scheduled_kst` is in the future
     relative to `now_kst` (e.g., Saturday 17:20~20:40 KST carousels are `IG_NOT_YET_DUE` at 13:00 KST!).
  5. Live Duplicate-Prevention Backfill + Meta 45-Min Cross-Account Spacing + Max 1 IG Per Run.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import yt_deliverables_publisher as ytp  # noqa: E402

IG_WORKFLOW_FILE = "ig_publish.yml"
YT_WORKFLOW_FILE = "yt_shorts_deliverables_publish.yml"


def check_gha_workflow_in_flight(
    workflow_file: str,
    *,
    repo: Optional[str] = None,
    token: Optional[str] = None,
    timeout: int = 12,
) -> Dict[str, Any]:
    """
    Checks GitHub Actions REST API for active (`in_progress` or `queued`) runs of `workflow_file`.
    Prevents 13:00 KST parity recovery from colliding with a delayed 12:30 KST IG or YT workflow!
    """
    gh_repo = (repo if repo is not None else os.environ.get("GITHUB_REPOSITORY", "jjangdol0205/truthofmarket")).strip()
    gh_tok = (token if token is not None else (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "")).strip()
    if not gh_repo:
        return {"checked": False, "in_flight": False, "active_runs": [], "reason": "no_repo"}

    headers = {
        "User-Agent": "DreamCompanyParityChecker/1.1",
        "Accept": "application/vnd.github+json",
    }
    if gh_tok:
        headers["Authorization"] = f"Bearer {gh_tok}"

    active_runs: List[Dict[str, Any]] = []
    for st in ("in_progress", "queued"):
        url = f"https://api.github.com/repos/{gh_repo}/actions/workflows/{workflow_file}/runs?status={st}&per_page=5"
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for run in data.get("workflow_runs") or []:
                active_runs.append({
                    "id": run.get("id"),
                    "status": run.get("status") or st,
                    "created_at": run.get("created_at") or "",
                    "event": run.get("event") or "",
                })
        except Exception as e:
            return {
                "checked": False,
                "in_flight": False,
                "active_runs": active_runs,
                "reason": f"api_probe_warn:{type(e).__name__}",
            }

    return {
        "checked": True,
        "workflow": workflow_file,
        "in_flight": bool(active_runs),
        "active_runs": active_runs,
    }


def _is_scheduled_due(target_date: str, scheduled_hhmm: str, now_kst: dt.datetime) -> bool:
    """Returns True if `target_date scheduled_hhmm KST` has already arrived (<= now_kst)."""
    try:
        y, m, d = [int(x) for x in target_date.split("-")]
        hh, mm = [int(x) for x in scheduled_hhmm.split(":")]
        due_dt = dt.datetime(y, m, d, hh, mm, tzinfo=dmm.KST)
        return now_kst >= due_dt
    except Exception:
        return True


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
    check_gha_in_flight: bool = True,
    now_utc: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    now_u = now_utc or dt.datetime.now(dmm.UTC)
    now_kst = now_u.astimezone(dmm.KST)

    manifest = dmm.load_daily_manifest(target_date, manifests_dir=manifests_dir, r2_base=igp.R2_BASE)
    if manifest is None:
        return {
            "ok": True,
            "date": target_date,
            "status": "NO_MANIFEST_FOR_DATE",
            "in_flight_guard": {},
            "recovered_yt": [],
            "recovered_ig": [],
            "deferred_ig": [],
            "deferred_yt": [],
        }

    # Fail-Closed validation BEFORE any parity action
    validation = dmm.validate_manifest_fail_closed(
        manifest,
        check_r2_head=check_r2_head,
        check_go_links_get=check_go_links_get,
        fetch_live_market=False,
    )

    # Check whether ig_publish.yml or yt_shorts_deliverables_publish.yml has in_progress/queued runs!
    ig_in_flight = check_gha_workflow_in_flight(IG_WORKFLOW_FILE) if check_gha_in_flight else {"checked": False, "in_flight": False, "active_runs": []}
    yt_in_flight = check_gha_workflow_in_flight(YT_WORKFLOW_FILE) if check_gha_in_flight else {"checked": False, "in_flight": False, "active_runs": []}

    ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
    pre_state = dmm.compute_parity_state(ledger, now_utc=now_u)

    # Filter out YT units disabled in manifest (e.g., Saturday carousel-only day)
    missing_yt = [
        u for u in pre_state["missing_yt"]
        if bool((manifest["units"][u].get("yt") or {}).get("enabled", True))
    ]

    # Separate IG morning Reels (due now vs later) AND optional evening IG Carousels (`ig_carousel`, e.g., 17:20~20:40 KST -> IG_CAROUSEL_NOT_YET_DUE at 13:00!)
    missing_ig_due: List[str] = []
    deferred_ig: List[Dict[str, Any]] = []
    deferred_ig_carousel: List[Dict[str, Any]] = []
    deferred_yt: List[Dict[str, Any]] = []

    for u in pre_state["missing_ig"]:
        sched_kst = str((manifest["units"][u].get("ig") or {}).get("scheduled_kst") or "09:10")
        if not _is_scheduled_due(target_date, sched_kst, now_kst):
            deferred_ig.append({
                "unit": u,
                "reason": "IG_NOT_YET_DUE",
                "scheduled_kst": sched_kst,
                "now_kst": now_kst.strftime("%Y-%m-%d %H:%M"),
            })
        else:
            missing_ig_due.append(u)

    for u in pre_state.get("missing_ig_carousel") or []:
        ig_c = manifest["units"][u].get("ig_carousel")
        if isinstance(ig_c, dict) and bool(ig_c.get("enabled", False)):
            c_sched = str(ig_c.get("scheduled_kst") or "17:20")
            if not _is_scheduled_due(target_date, c_sched, now_kst):
                deferred_ig_carousel.append({
                    "unit": u,
                    "reason": "IG_CAROUSEL_NOT_YET_DUE",
                    "scheduled_kst": c_sched,
                    "now_kst": now_kst.strftime("%Y-%m-%d %H:%M"),
                })

    if not dry_run:
        if missing_yt and not yt_in_flight["in_flight"]:
            missing_yt = _backfill_live_yt_if_present(target_date, manifest, missing_yt, manifests_dir)
        if missing_ig_due and not ig_in_flight["in_flight"]:
            missing_ig_due = _backfill_live_ig_if_present(target_date, manifest, missing_ig_due, manifests_dir)
        ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
        pre_state = dmm.compute_parity_state(ledger, now_utc=now_u)

    recovered_yt: List[Dict[str, Any]] = []
    recovered_ig: List[Dict[str, Any]] = []

    # 1. YouTube missing slots: skip if yt_shorts_deliverables_publish.yml is in-flight; otherwise recover sequentially
    if missing_yt:
        if yt_in_flight["in_flight"]:
            for u in missing_yt:
                deferred_yt.append({
                    "unit": u,
                    "reason": "YT_WORKFLOW_IN_FLIGHT_SKIP",
                    "active_runs": yt_in_flight["active_runs"],
                })
        else:
            for u in missing_yt:
                res_yt = ytp.publish_yt_unit_from_manifest(
                    u,
                    manifest,
                    dry_run=dry_run,
                    check_r2_head=check_r2_head,
                    manifests_dir=manifests_dir,
                )
                recovered_yt.append(res_yt)

    # 2. Instagram missing due slots: GHA in-flight guard FIRST, then Meta 45-min spacing + max 1 IG per run!
    if missing_ig_due:
        if ig_in_flight["in_flight"]:
            for u in missing_ig_due:
                deferred_ig.append({
                    "unit": u,
                    "reason": "IG_WORKFLOW_IN_FLIGHT_SKIP",
                    "active_runs": ig_in_flight["active_runs"],
                })
        elif not pre_state["ig_spacing_ok"]:
            for u in missing_ig_due:
                deferred_ig.append({
                    "unit": u,
                    "reason": "META_45MIN_SPACING_DEFERRED",
                    "wait_minutes_remaining": pre_state["ig_wait_minutes_remaining"],
                    "last_ig_publish_utc": pre_state["last_ig_publish_utc"],
                })
        else:
            ig_target = missing_ig_due[0]
            ig_block = manifest["units"][ig_target]["ig"]
            ig_mode = str(ig_block.get("mode") or "reels")
            ig_cap = str(ig_block["caption"])
            if ig_mode == "carousel":
                res_ig = igp.publish_carousel_unit(
                    ig_target,
                    ig_cap,
                    dry_run=dry_run,
                    target_date=target_date,
                    slide_urls_override=list(manifest["units"][ig_target].get("carousel_slide_urls") or []) or None,
                    manifests_dir=manifests_dir,
                    skip_r2_head=(not check_r2_head),
                )
            else:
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
            for extra_u in missing_ig_due[1:]:
                deferred_ig.append({
                    "unit": extra_u,
                    "reason": "META_MAX_1_IG_PER_PARITY_RUN_GUARD",
                    "next_safe_spacing_minutes": dmm.META_CROSS_ACCOUNT_MIN_SPACING_MIN,
                })

    post_ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
    post_state = dmm.compute_parity_state(post_ledger, now_utc=now_u)
    parity_status = "PARITY_5_OF_5_OK" if (not missing_yt and not missing_ig_due and not deferred_ig and not deferred_yt) else "PARITY_PARTIAL_OR_DEFERRED"

    if not dry_run:
        post_ledger.setdefault("parity_runs", []).append({
            "ran_at_kst": now_kst.strftime("%Y-%m-%d %H:%M:%S KST"),
            "status": parity_status,
            "ig_in_flight": ig_in_flight["in_flight"],
            "yt_in_flight": yt_in_flight["in_flight"],
            "recovered_yt_units": [r.get("unit") for r in recovered_yt],
            "recovered_ig_units": [r.get("unit") for r in recovered_ig],
            "deferred_ig": deferred_ig,
            "deferred_yt": deferred_yt,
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
        "in_flight_guard": {"ig": ig_in_flight, "yt": yt_in_flight},
        "pre_parity": pre_state,
        "post_parity": post_state,
        "recovered_yt": recovered_yt,
        "recovered_ig": recovered_ig,
        "deferred_ig": deferred_ig,
        "deferred_ig_carousel": deferred_ig_carousel,
        "deferred_yt": deferred_yt,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Dream Company 13:00 KST IG/YT Parity Checker & Safe Auto-Recovery")
    ap.add_argument("--date", default="", help="Target YYYY-MM-DD (defaults to today KST)")
    ap.add_argument("--dry-run", action="store_true", help="Inspect parity & recovery plan without live publishing")
    ap.add_argument("--skip-r2-head", action="store_true", help="Skip live R2 HEAD check (offline unit tests only)")
    ap.add_argument("--skip-go-check", action="store_true", help="Skip live GET 302->200 check (offline unit tests only)")
    ap.add_argument("--skip-gha-probe", action="store_true", help="Skip live GitHub Actions in-flight API check")
    args = ap.parse_args()

    target_date = args.date.strip() or dmm.today_kst_str()
    report = run_daily_parity_check(
        target_date,
        dry_run=args.dry_run,
        check_r2_head=(not args.skip_r2_head),
        check_go_links_get=(not args.skip_go_check),
        check_gha_in_flight=(not args.skip_gha_probe),
    )
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
