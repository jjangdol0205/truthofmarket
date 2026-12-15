#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Dream Company — Standing Directive #76 Meta-Safe IG Reel Recovery & 3-Criteria Verifier
=======================================================================================
Enforces:
  - --preflight mode: ZERO live publishing! Verifies absolute python.exe, vault tokens,
    manifest, local MP4 (>0B) + R2 HEAD 200 (>0B), caption formatting, live IG token health,
    and duplicate/8h readiness (exit 0 on PASS).
  - Guardrail #5 (Pre-Publish Live Duplicate Guard): Queries BOTH publish_ledger AND live
    IG Graph API latest 5 media items right before upload; skips cleanly if today (KST)
    already has a post on that account (0 duplicate guarantee).
  - Guardrail #3 (Post-Publish 3-Criteria Verification + Structured Log + Auto-Recovery):
      1) Reel URL (permalink) obtained
      2) Live IG Graph API HTTP 200 readback matching media_id & permalink
      3) Live caption formatting audit PASS (has_double_nl=True & dot_upper_glued=0)
    Logs verified record to D:\드림컴퍼니\data\daily_manifests\ig_verify_log_YYYY-MM-DD.json.
    On failure, auto-schedules same-day safe recovery (+50m cross-account, +8h same-account)
    via schtasks_safe_register.py (absolute python.exe + XML check + --preflight pass).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

if sys.platform == "win32":
    _pw_log = Path(r"D:\드림컴퍼니\deliverables\publish_queue_20261214\ig_recovery_pythonw.log")
    if sys.stdout is None:
        _pw_log.parent.mkdir(parents=True, exist_ok=True)
        sys.stdout = _pw_log.open("a", encoding="utf-8", errors="replace")
    elif hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if sys.stderr is None:
        _pw_log.parent.mkdir(parents=True, exist_ok=True)
        sys.stderr = _pw_log.open("a", encoding="utf-8", errors="replace")
    elif hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

HQ_ROOT = Path(r"D:\드림컴퍼니")
SCRIPTS_DIR = HQ_ROOT / "scripts"
sys.path.insert(0, str(HQ_ROOT / "cloud_automation"))
sys.path.insert(0, str(SCRIPTS_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import schtasks_safe_register as ssr  # noqa: E402

VAULT_PATH = HQ_ROOT / "shorts_automation_hq" / "data" / "instagram_api_vault.json"
LOG_JSONL = HQ_ROOT / "deliverables" / "publish_queue_20261214" / "ig_staggered_recovery_20261212.jsonl"
KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc


def load_ig_vault_to_env() -> Dict[str, Dict[str, str]]:
    v = json.loads(VAULT_PATH.read_text(encoding="utf-8"))
    meta: Dict[str, Dict[str, str]] = {}
    for div, rec in (v.get("divisions") or {}).items():
        d_up = div.upper()
        uid = str(rec.get("ig_user_id") or rec.get("instagram_business_account_id") or rec.get("user_id") or "").strip()
        tok = str(rec.get("access_token") or rec.get("long_lived_token") or rec.get("page_access_token") or "").strip()
        handle = str(rec.get("handle") or rec.get("username") or "").strip().lstrip("@")
        if uid:
            os.environ[f"IG_USER_ID_{d_up}"] = uid
        if tok:
            os.environ[f"IG_ACCESS_TOKEN_{d_up}"] = tok
        meta[d_up] = {"uid": uid, "handle": handle}
    return meta


def _parse_ig_ts_utc(ts_str: str) -> Optional[dt.datetime]:
    s = (ts_str or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)
        return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z").astimezone(UTC)
    except Exception:
        return None


def inspect_live_ig_account_state(unit: str, target_date: str) -> Dict[str, Any]:
    """Live IG Graph API read-only probe for duplicate guard (today KST) and Meta 8h same-account guard."""
    uid = os.environ.get(f"IG_USER_ID_{unit}", "")
    tok = os.environ.get(f"IG_ACCESS_TOKEN_{unit}", "")
    if not uid or not tok:
        raise RuntimeError(f"[{unit}] Missing IG_USER_ID_{unit} or IG_ACCESS_TOKEN_{unit}")
    u = (
        f"https://graph.facebook.com/v22.0/{uid}/media"
        f"?fields=id,media_type,media_product_type,timestamp,permalink,caption,is_ai_generated&limit=5&access_token={tok}"
    )
    req = urllib.request.Request(u, headers={"User-Agent": "DreamCompanyIGGuard/2.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        http_status = int(resp.status)
        r = json.loads(resp.read().decode("utf-8"))
    items = r.get("data") or []
    now_u = dt.datetime.now(UTC)
    today_posts: List[Dict[str, Any]] = []
    min_age_h = 999.0
    latest: Dict[str, Any] = {}
    for idx, it in enumerate(items):
        ts_dt = _parse_ig_ts_utc(str(it.get("timestamp") or ""))
        kst_str = ts_dt.astimezone(KST).strftime("%Y-%m-%d %H:%M:%S KST") if ts_dt else ""
        kst_date = ts_dt.astimezone(KST).strftime("%Y-%m-%d") if ts_dt else ""
        age_h = round(max(0.0, (now_u - ts_dt).total_seconds() / 3600.0), 2) if ts_dt else 999.0
        min_age_h = min(min_age_h, age_h)
        rec = {
            "id": str(it.get("id") or ""),
            "media_product_type": str(it.get("media_product_type") or ""),
            "media_type": str(it.get("media_type") or ""),
            "timestamp_utc": str(it.get("timestamp") or ""),
            "timestamp_kst": kst_str,
            "permalink": str(it.get("permalink") or ""),
            "caption": str(it.get("caption") or ""),
            "is_ai_generated": it.get("is_ai_generated") if isinstance(it.get("is_ai_generated"), bool) else None,
            "age_hours": age_h,
        }
        if idx == 0:
            latest = rec
        if kst_date == target_date:
            today_posts.append(rec)
    return {
        "http_status": http_status,
        "safe_8h": min_age_h >= 8.0,
        "hours_since_last": min_age_h,
        "already_posted_today_kst": bool(today_posts),
        "today_posts": today_posts,
        "latest": latest,
    }


def audit_caption_formatting(caption: str) -> Dict[str, Any]:
    """Standing Directive #76 Criterion ③: has_double_nl=True & dot_upper_glued=0."""
    txt = str(caption or "").replace("\r\n", "\n")
    has_double_nl = "\n\n" in txt
    # Detect missing space/newline between period and next uppercase ASCII letter (excluding domain/file/decimal)
    dot_upper_glued = len(re.findall(r"[a-z]\.[A-Z]", txt))
    return {
        "chars": len(txt),
        "has_double_nl": has_double_nl,
        "dot_upper_glued": dot_upper_glued,
        "passed": bool(has_double_nl and dot_upper_glued == 0),
    }


def verify_post_publish_3criteria(unit: str, media_id: str) -> Dict[str, Any]:
    """
    Standing Directive #76 Guardrail #3 (All 3 criteria required for success):
      1) Reel URL (permalink) obtained
      2) Live IG Graph API HTTP 200 readback matching media_id & permalink
      3) Caption formatting audit PASS (has_double_nl=True & dot_upper_glued=0)
    """
    tok = os.environ.get(f"IG_ACCESS_TOKEN_{unit}", "")
    u = f"https://graph.facebook.com/v22.0/{media_id}?fields=id,permalink,caption,timestamp,media_product_type,is_ai_generated&access_token={tok}"
    req = urllib.request.Request(u, headers={"User-Agent": "DreamCompanyIGVerify/2.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        http_status = int(resp.status)
        body = json.loads(resp.read().decode("utf-8"))

    permalink = str(body.get("permalink") or "").strip()
    caption = str(body.get("caption") or "")
    live_is_ai = body.get("is_ai_generated") if isinstance(body.get("is_ai_generated"), bool) else None
    ts_dt = _parse_ig_ts_utc(str(body.get("timestamp") or ""))
    ts_kst = ts_dt.astimezone(KST).strftime("%Y-%m-%d %H:%M:%S KST") if ts_dt else ""
    cap_aud = audit_caption_formatting(caption)

    c1_url = permalink.startswith("https://www.instagram.com/")
    c2_http = (http_status == 200 and str(body.get("id") or "") == str(media_id))
    c3_cap = bool(cap_aud["passed"])
    all_ok = bool(c1_url and c2_http and c3_cap)
    return {
        "unit": unit,
        "media_id": str(media_id),
        "permalink": permalink,
        "actual_published_kst": ts_kst,
        "is_ai_generated": live_is_ai,
        "criterion_1_url_ok": c1_url,
        "criterion_2_api_http_200_ok": c2_http,
        "criterion_3_caption_ok": c3_cap,
        "caption_audit": cap_aud,
        "verified_3_of_3": all_ok,
        "verified_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
    }


def record_verify_log(target_date: str, unit: str, record: Dict[str, Any]) -> Path:
    p = HQ_ROOT / "data" / "daily_manifests" / f"ig_verify_log_{target_date}.json"
    if p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
    else:
        data = {"schema_version": "ig-post-verify-log-v1", "date": target_date, "units": {}}
    data["units"][unit.upper()] = record
    data["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def schedule_same_day_safe_recovery(unit: str, target_date: str, *, min_offset_minutes: int = 52) -> Dict[str, Any]:
    """Auto-registers same-day safe recovery task (+50m+ cross-account, absolute python.exe + XML + --preflight)."""
    now_kst = dt.datetime.now(KST)
    cand_kst = now_kst + dt.timedelta(minutes=min_offset_minutes)
    # Respect publish_ledger last_ig_publish_utc (+50m safety buffer!)
    ledger = dmm.load_publish_ledger(target_date)
    last_iso = str(ledger.get("last_ig_publish_utc") or "")
    last_dt = _parse_ig_ts_utc(last_iso)
    if last_dt is not None:
        min_after_last = last_dt.astimezone(KST) + dt.timedelta(minutes=50)
        if min_after_last > cand_kst:
            cand_kst = min_after_last
    if cand_kst.strftime("%Y-%m-%d") != target_date:
        return {"scheduled": False, "reason": "SAME_DAY_WINDOW_EXCEEDED", "candidate_kst": cand_kst.isoformat()}

    hhmm = cand_kst.strftime("%H:%M")
    tname = f"DC_IG_AutoRecover_{target_date.replace('-', '')}_{unit}_{cand_kst.strftime('%H%M')}"
    script_p = str(SCRIPTS_DIR / "run_ig_recovery_unit_20261212.py")
    reg = ssr.safe_register_task(
        tname,
        ssr.ABSOLUTE_PYTHONW_EXE,
        ["-u", "-X", "utf8", script_p, "--unit", unit, "--date", target_date],
        schedule_flags=["/SC", "ONCE", "/SD", target_date, "/ST", hhmm],
        test_args=["-u", "-X", "utf8", script_p, "--unit", unit, "--date", target_date, "--preflight"],
    )
    return {"scheduled": True, "task_name": tname, "scheduled_kst": hhmm, "registration": reg}


def run_preflight_only(unit: str, target_date: str) -> Dict[str, Any]:
    """Zero-publish preflight verification: proves absolute exe, tokens, manifest, R2 HEAD 200, local MP4, & live API health."""
    ssr.validate_executable_absolute(sys.executable)
    load_ig_vault_to_env()
    man_path = dmm.get_manifest_path(target_date)
    assert man_path.is_file(), f"Manifest missing: {man_path}"
    manifest = json.loads(man_path.read_text(encoding="utf-8"))
    entry = manifest["units"][unit]
    mp4_url = igp.resolve_ig_reel_mp4_url(entry) or str(entry["mp4_r2_url"])
    ig_mp4_name = str((entry.get("ig") or {}).get("mp4_filename") or "").strip()
    mp4_name = str(entry.get("mp4_filename") or "")
    if ig_mp4_name:
        local_mp4 = HQ_ROOT / "deliverables" / f"reels_{target_date}_ig" / ig_mp4_name
    else:
        local_mp4 = HQ_ROOT / "deliverables" / f"reels_{target_date}" / mp4_name

    st, clen = igp.http_head_ok(mp4_url, timeout=20)
    assert st == 200 and clen > 0, f"[{unit}] R2 HEAD failed: status={st} len={clen}"
    local_bytes = local_mp4.stat().st_size if local_mp4.is_file() else 0
    assert local_bytes > 0, f"[{unit}] Local MP4 missing or 0B: {local_mp4}"

    cap_aud = audit_caption_formatting(str(entry["ig"]["caption"]))
    assert cap_aud["passed"], f"[{unit}] Caption formatting preflight failed: {cap_aud}"

    live_state = inspect_live_ig_account_state(unit, target_date)
    return {
        "mode": "PREFLIGHT_PASS",
        "unit": unit,
        "date": target_date,
        "executable": str(Path(sys.executable).resolve()),
        "r2_http_status": st,
        "r2_bytes": clen,
        "local_mp4_bytes": local_bytes,
        "caption_audit": cap_aud,
        "live_token_http_status": live_state["http_status"],
        "already_posted_today_kst": live_state["already_posted_today_kst"],
        "safe_8h": live_state["safe_8h"],
        "hours_since_last": live_state["hours_since_last"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", required=True, choices=["TOM", "KFG", "GBA", "HERO", "KFK"])
    ap.add_argument("--date", default="2026-12-12")
    ap.add_argument("--preflight", action="store_true", help="Run zero-publish preflight verification only")
    ap.add_argument("--lock-hero-and-defer-carousels", action="store_true")
    args = ap.parse_args()

    unit = args.unit.upper()
    target_date = args.date

    if args.preflight:
        pf = run_preflight_only(unit, target_date)
        print(json.dumps(pf, ensure_ascii=False, indent=2), flush=True)
        return 0

    load_ig_vault_to_env()
    man_path = dmm.get_manifest_path(target_date)
    manifest = json.loads(man_path.read_text(encoding="utf-8"))

    # Guardrail #5: Live IG Graph API + Ledger duplicate prevention BEFORE any upload!
    ledger = dmm.load_publish_ledger(target_date)
    if ledger["units"][unit].get("ig_media_id"):
        print(f"[{unit}] [SKIP_ALREADY_IN_LEDGER] ig_media_id={ledger['units'][unit]['ig_media_id']}", flush=True)
        return 0

    live_pre = inspect_live_ig_account_state(unit, target_date)
    if live_pre["already_posted_today_kst"]:
        existing = live_pre["today_posts"][0]
        dmm.record_ig_publish(
            target_date,
            unit,
            existing["id"],
            permalink=existing["permalink"],
            status="ALREADY_PUBLISHED_LIVE_DUPLICATE_GUARD",
            published_at_utc=existing["timestamp_utc"] or None,
            is_ai_generated=existing.get("is_ai_generated"),
        )
        ver = verify_post_publish_3criteria(unit, existing["id"])
        record_verify_log(target_date, unit, ver)
        print(f"[{unit}] [SKIP_LIVE_DUPLICATE_TODAY_KST] {existing['permalink']}", flush=True)
        return 0

    # Meta 45m cross-account & 8h same-account guards
    now_u = dt.datetime.now(UTC)
    pstate = dmm.compute_parity_state(ledger, now_utc=now_u)
    if not pstate["ig_spacing_ok"]:
        wait_m = int(pstate["ig_wait_minutes_remaining"]) + 5
        auto_rec = schedule_same_day_safe_recovery(unit, target_date, min_offset_minutes=max(50, wait_m))
        print(json.dumps({"unit": unit, "status": "DEFERRED_META_45M_RESCHEDULED", "auto_recovery": auto_rec}, ensure_ascii=False))
        return 0
    if not live_pre["safe_8h"]:
        raise SystemExit(f"[{unit}] [FAIL_CLOSED_META_8H] Only {live_pre['hours_since_last']}h since last post")

    ig_cap = str(manifest["units"][unit]["ig"]["caption"])
    mp4_url = igp.resolve_ig_reel_mp4_url(manifest["units"][unit]) or str(manifest["units"][unit]["mp4_r2_url"])
    try:
        res = igp.publish_reel_unit(
            unit,
            ig_cap,
            dry_run=False,
            target_date=target_date,
            mp4_url_override=mp4_url,
            skip_r2_head=False,
        )
        mid = str(res.get("media_id") or "")
        ver = verify_post_publish_3criteria(unit, mid)
        record_verify_log(target_date, unit, ver)
        if not ver["verified_3_of_3"]:
            raise RuntimeError(f"[{unit}] Post-publish 3-criteria verification FAILED: {ver}")
    except Exception as exc:
        fail_rec = {
            "unit": unit,
            "verified_3_of_3": False,
            "error": str(exc)[:300],
            "failed_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        }
        try:
            fail_rec["auto_recovery"] = schedule_same_day_safe_recovery(unit, target_date, min_offset_minutes=52)
        except Exception as rec_exc:
            fail_rec["auto_recovery_error"] = str(rec_exc)[:200]
        record_verify_log(target_date, unit, fail_rec)
        raise

    entry = {
        "ran_at_kst": now_u.astimezone(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "unit": unit,
        "result": res,
        "post_verify_3criteria": ver,
    }
    LOG_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with LOG_JSONL.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(json.dumps(entry, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
