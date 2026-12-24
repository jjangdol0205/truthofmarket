#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dream Company — Daily 13:15 KST (04:15 UTC + 04:23 UTC Backup) IG/YT Self-Healing Parity Checker
================================================================================================
Runs 7 days/week (weekday + weekend, zero weekend skips) to verify live YouTube Data API v3
and Instagram Graph API publish counts for today (KST) across ALL 5 divisions
(`TOM`, `KFG`, `GBA`, `HERO`, `KFK`), auto-recover any 0-count channels/platforms while
strictly honoring Meta 4-Rule Safety (>= 45m cross-account, >= 8h same-account, auto-comment OFF),
and immediately email `beable9489@gmail.com` (Brevo API -> SMTP fallback) if any 0-count gap
or API error remains after recovery.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import smtplib
import sys
import urllib.error
import urllib.request
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import hq_harness_guard as hhg  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import yt_deliverables_publisher as ytp  # noqa: E402
from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

IG_WORKFLOW_FILE = "ig_publish.yml"
YT_WORKFLOW_FILE = "yt_shorts_deliverables_publish.yml"
DEFAULT_ALERT_EMAIL = "beable9489@gmail.com"
BREVO_SMTP_API_URL = "https://api.brevo.com/v3/smtp/email"

# Standing Directive #82 ([FOCUS-2-BIZ-01]): recover KFK & TOM first before frozen maintenance units (KFG/GBA/HERO)
ACTIVE_FOCUS_UNITS = frozenset({"KFK", "TOM"})
FROZEN_MAINTENANCE_UNITS = frozenset({"KFG", "GBA", "HERO"})
PARITY_RECOVERY_PRIORITY_ORDER: List[str] = ["KFK", "TOM", "KFG", "GBA", "HERO"]


def prioritize_units_focus_first(units: List[str]) -> List[str]:
    """Sorts missing/recovery candidates so #82 active focus units (KFK, TOM) always precede frozen units."""
    rank = {u: idx for idx, u in enumerate(PARITY_RECOVERY_PRIORITY_ORDER)}
    return sorted(units, key=lambda u: (0 if u in ACTIVE_FOCUS_UNITS else 1, rank.get(u, 99), u))


def check_gha_workflow_in_flight(
    workflow_file: str,
    *,
    repo: Optional[str] = None,
    token: Optional[str] = None,
    timeout: int = 12,
) -> Dict[str, Any]:
    """Checks GitHub Actions REST API for active (`in_progress` or `queued`) runs of `workflow_file`."""
    gh_repo = (repo if repo is not None else os.environ.get("GITHUB_REPOSITORY", "jjangdol0205/truthofmarket")).strip()
    gh_tok = (token if token is not None else (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "")).strip()
    if not gh_repo:
        return {"checked": False, "in_flight": False, "active_runs": [], "reason": "no_repo"}

    headers = {
        "User-Agent": "DreamCompanyParityChecker/2.0",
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
    try:
        y, m, d = [int(x) for x in target_date.split("-")]
        hh, mm = [int(x) for x in scheduled_hhmm.split(":")]
        due_dt = dt.datetime(y, m, d, hh, mm, tzinfo=dmm.KST)
        return now_kst >= due_dt
    except Exception:
        return True


def _iso_to_kst_date(ts_str: str) -> str:
    s = (ts_str or "").strip()
    if not s:
        return ""
    try:
        if s.endswith("Z"):
            parsed = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        elif len(s) >= 5 and s[-5] in ("+", "-") and s[-3] != ":":
            parsed = dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")
        else:
            parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dmm.UTC)
        return parsed.astimezone(dmm.KST).strftime("%Y-%m-%d")
    except Exception:
        return ""


def _parse_iso_utc(ts_str: str) -> Optional[dt.datetime]:
    s = (ts_str or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            parsed = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        elif len(s) >= 5 and s[-5] in ("+", "-") and s[-3] != ":":
            parsed = dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")
        else:
            parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dmm.UTC)
        return parsed.astimezone(dmm.UTC)
    except Exception:
        return None


def _probe_live_yt_today_kst(unit: str, target_date: str, manifest_title: str) -> Optional[Dict[str, str]]:
    """Checks BOTH exact manifest title match AND any live upload on `target_date` (KST) via YouTube Data API v3."""
    if not str(os.environ.get(f"YT_REFRESH_TOKEN_{unit}") or "").strip():
        return None
    atok = ytp.refresh_yt_access_token(unit)
    dup = ytp.find_existing_yt_video_by_title(unit, atok, manifest_title)
    if dup and dup.get("video_id"):
        return {**dup, "match_type": "title_match"}
    ch = (ytp.yt_api_get_json(atok, "/channels?part=contentDetails&mine=true").get("items") or [{}])[0]
    upl_id = str(((ch.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads") or "")
    if not upl_id:
        return None
    items = ytp.yt_api_get_json(atok, f"/playlistItems?part=snippet&playlistId={upl_id}&maxResults=5").get("items") or []
    for it in items:
        sn = it.get("snippet") or {}
        pub = str(sn.get("publishedAt") or "")
        if _iso_to_kst_date(pub) == target_date:
            vid = str(((sn.get("resourceId") or {}).get("videoId")) or "")
            if vid:
                return {"video_id": vid, "published_at": pub, "title": str(sn.get("title") or ""), "match_type": "today_kst_live"}
    return None


def _probe_live_ig_today_kst(unit: str, target_date: str, manifest_caption: str, now_utc: dt.datetime) -> Tuple[Optional[Dict[str, Any]], float]:
    """
    Checks live Instagram Graph API for (a) any post published today (KST) or recent duplicate caption,
    and (b) hours elapsed since the account's latest live post (for Meta 8-hour same-account guard).
    """
    token = str(os.environ.get(f"IG_ACCESS_TOKEN_{unit}") or "").strip()
    uid = str(os.environ.get(f"IG_USER_ID_{unit}") or "").strip()
    if not token or not uid:
        return None, 999.0
    url = f"{igp.GRAPH_API_BASE}/{uid}/media?fields=id,media_product_type,timestamp,permalink,caption&limit=5&access_token={token}"
    req = urllib.request.Request(url, headers={"User-Agent": "DreamCompanyParityChecker/2.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
    items = data.get("data") or []
    min_age_hours = 999.0
    for it in items:
        ts_str = str(it.get("timestamp") or "")
        ts_dt = _parse_iso_utc(ts_str)
        if ts_dt is not None:
            age_h = max(0.0, (now_utc - ts_dt).total_seconds() / 3600.0)
            min_age_hours = min(min_age_hours, age_h)
        if _iso_to_kst_date(ts_str) == target_date:
            return {
                "existing_media_id": str(it.get("id") or ""),
                "existing_permalink": str(it.get("permalink") or ""),
                "existing_timestamp": ts_str,
                "age_hours": round(min_age_hours, 2),
                "match_type": "today_kst_live",
            }, min_age_hours
    # Fallback caption dedup check
    hydrated, _ = igp.hydrate_dynamic_market_placeholders(unit, manifest_caption, fetch_live=False)
    dup = igp.find_recent_live_duplicate(uid, token, hydrated)
    if dup and dup.get("existing_media_id"):
        return {**dup, "match_type": "caption_dup"}, min_age_hours
    return None, min_age_hours


def _backfill_live_yt_if_present(
    target_date: str,
    manifest: Dict[str, Any],
    missing_yt: List[str],
    manifests_dir: Path,
    errors_out: List[Dict[str, Any]],
) -> List[str]:
    still_missing: List[str] = []
    for u in missing_yt:
        if not str(os.environ.get(f"YT_REFRESH_TOKEN_{u}") or "").strip():
            still_missing.append(u)
            continue
        try:
            found = _probe_live_yt_today_kst(u, target_date, str(manifest["units"][u]["yt"]["title"]))
            if found and found.get("video_id"):
                dmm.record_yt_publish(
                    target_date,
                    u,
                    found["video_id"],
                    status="BACKFILLED_LIVE",
                    published_at_utc=found.get("published_at") or None,
                    manifests_dir=manifests_dir,
                )
                print(f"[PARITY_BACKFILL_YT] {u} already live ({found.get('match_type')}) -> {found['video_id']}", flush=True)
                continue
        except Exception as e:
            print(f"[PARITY_WARN_YT_PROBE] {u}: {e}", flush=True)
            errors_out.append({"unit": u, "platform": "YT", "stage": "live_probe", "error": str(e)[:300]})
        still_missing.append(u)
    return still_missing


def _backfill_live_ig_if_present(
    target_date: str,
    manifest: Dict[str, Any],
    missing_ig: List[str],
    manifests_dir: Path,
    now_utc: dt.datetime,
    same_account_ages_out: Dict[str, float],
    errors_out: List[Dict[str, Any]],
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
            found, age_h = _probe_live_ig_today_kst(u, target_date, raw_cap, now_utc)
            same_account_ages_out[u] = age_h
            if found and found.get("existing_media_id"):
                dmm.record_ig_publish(
                    target_date,
                    u,
                    str(found["existing_media_id"]),
                    permalink=str(found.get("existing_permalink") or ""),
                    status="BACKFILLED_LIVE",
                    published_at_utc=str(found.get("existing_timestamp") or "") or None,
                    manifests_dir=manifests_dir,
                )
                print(
                    f"[PARITY_BACKFILL_IG] {u} already live ({found.get('match_type')}, age={found.get('age_hours')}h) -> {found['existing_media_id']}",
                    flush=True,
                )
                continue
        except Exception as e:
            print(f"[PARITY_WARN_IG_PROBE] {u}: {e}", flush=True)
            errors_out.append({"unit": u, "platform": "IG", "stage": "live_probe", "error": str(e)[:300]})
        still_missing.append(u)
    return still_missing


def _probe_live_ig_carousel_today_kst(unit: str, target_date: str) -> Optional[Dict[str, Any]]:
    """Checks live Instagram Graph API for a CAROUSEL_ALBUM published today (KST)."""
    token = str(os.environ.get(f"IG_ACCESS_TOKEN_{unit}") or "").strip()
    uid = str(os.environ.get(f"IG_USER_ID_{unit}") or "").strip()
    if not token or not uid:
        return None
    url = f"{igp.GRAPH_API_BASE}/{uid}/media?fields=id,media_type,timestamp,permalink&limit=5&access_token={token}"
    req = urllib.request.Request(url, headers={"User-Agent": "DreamCompanyParityChecker/2.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
    for it in data.get("data") or []:
        ts_str = str(it.get("timestamp") or "")
        if str(it.get("media_type") or "").upper() == "CAROUSEL_ALBUM" and _iso_to_kst_date(ts_str) == target_date:
            return {
                "existing_media_id": str(it.get("id") or ""),
                "existing_permalink": str(it.get("permalink") or ""),
                "existing_timestamp": ts_str,
                "match_type": "today_kst_live_carousel",
            }
    return None


def _backfill_live_ig_carousel_if_present(
    target_date: str,
    missing_carousel: List[str],
    manifests_dir: Path,
    errors_out: List[Dict[str, Any]],
) -> List[str]:
    still_missing: List[str] = []
    for u in missing_carousel:
        token = str(os.environ.get(f"IG_ACCESS_TOKEN_{u}") or "").strip()
        uid = str(os.environ.get(f"IG_USER_ID_{u}") or "").strip()
        if not token or not uid:
            still_missing.append(u)
            continue
        try:
            found = _probe_live_ig_carousel_today_kst(u, target_date)
            if found and found.get("existing_media_id"):
                dmm.record_ig_publish(
                    target_date,
                    u,
                    str(found["existing_media_id"]),
                    permalink=str(found.get("existing_permalink") or ""),
                    status="BACKFILLED_LIVE",
                    published_at_utc=str(found.get("existing_timestamp") or "") or None,
                    manifests_dir=manifests_dir,
                    mode="carousel",
                )
                print(f"[PARITY_BACKFILL_IG_CAROUSEL] {u} already live -> {found['existing_media_id']}", flush=True)
                continue
        except Exception as e:
            print(f"[PARITY_WARN_IG_CAROUSEL_PROBE] {u}: {e}", flush=True)
            errors_out.append({"unit": u, "platform": "IG_CAROUSEL", "stage": "live_probe", "error": str(e)[:300]})
        still_missing.append(u)
    return still_missing


def send_parity_failure_alert_email(
    report: Dict[str, Any],
    *,
    to_email: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Sends an immediate diagnostic alert email to `beable9489@gmail.com` when any 0-count channel/platform
    remains unrecovered or an API/token error occurred during the 13:15 KST self-healing parity check.
    Transport priority: 1) Brevo API (`BREVO_API_KEY`) -> 2) SMTP STARTTLS (`SMTP_USER`/`SMTP_PASS`).
    """
    recipient = (to_email or os.environ.get("HQ_MASTER_EMAIL") or DEFAULT_ALERT_EMAIL).strip()
    t_date = str(report.get("date") or "")
    rem_yt = list(report.get("remaining_zero_yt") or [])
    rem_ig = list(report.get("remaining_zero_ig") or [])
    rem_ig_c = list(report.get("remaining_zero_ig_carousel") or [])
    errs = list(report.get("recovery_errors") or [])
    active_focus_ok = report.get("active_focus_ok")
    if active_focus_ok is None:
        active_focus_ok = not any(u in ACTIVE_FOCUS_UNITS for u in rem_yt + rem_ig + rem_ig_c) and not any(
            str(e.get("unit") or "").upper() in ACTIVE_FOCUS_UNITS for e in errs
        )

    exit_st = hhg.normalize_exit_status(str(report.get("exit_status") or (hhg.EXIT_ACCEPTED if active_focus_ok and not errs else hhg.EXIT_BLOCKED)))
    last_err_1line = hhg.sanitize_single_line(
        (errs[-1].get("error") if errs else "") or report.get("validation_error") or report.get("status") or "parity_gap"
    )
    diag = hhg.collect_runtime_diagnostics(last_error_line=last_err_1line, ports=())
    approval_hdr = hhg.format_approval_package_text(
        modified_files_and_web_bytes="GHA daily_parity_checker.py 자동 점검 (라이브 웹 변경 0B)",
        before_after_metrics=(
            f"date={t_date} | YT={report.get('post_parity', {}).get('yt_done_count', 0)}/5, "
            f"IG={report.get('post_parity', {}).get('ig_done_count', 0)}/5, "
            f"missing_yt={len(rem_yt)}, missing_ig={len(rem_ig)}, errors={len(errs)}"
        ),
        exit_status=exit_st,
        unverified_or_manual="없음" if exit_st == hhg.EXIT_ACCEPTED else f"패리티 미발행/에러 확인 필요 ({last_err_1line[:100]})",
    )

    alert_prefix = "[DreamCompany Frozen Maintenance Info]" if active_focus_ok else "[DreamCompany P1 Alert]"
    subject = f"{alert_prefix} [{exit_st}] {t_date} IG/YT Parity Gap (YT missing={len(rem_yt)}, IG missing={len(rem_ig)}, Carousel missing={len(rem_ig_c)}, errors={len(errs)})"
    body_lines = [
        approval_hdr,
        "",
        f"Dream Company Self-Healing Parity Alert ({t_date})",
        "",
        f"- Exit Status: {exit_st}",
        f"- Status: {report.get('status')}",
        f"- Process Priority: {diag['process_priority']}",
        f"- Port/Bridge Status: {diag['port_bridge_status']}",
        f"- Last Error (1-line): {diag['last_error_line']}",
        f"- Active Focus (KFK/TOM) OK: {bool(active_focus_ok)}",
        f"- Remaining 0-count YT channels: {rem_yt}",
        f"- Remaining 0-count IG accounts: {rem_ig}",
        f"- Remaining 0-count IG Carousels (due): {rem_ig_c}",
        f"- Deferred IG (Meta 45m/8h/in-flight guards): {report.get('deferred_ig')}",
        f"- Recovery API/Token Errors ({len(errs)}): {json.dumps(errs, ensure_ascii=False)}",
        f"- Post-recovery counts: YT={report.get('post_parity', {}).get('yt_done_count')}/5, IG={report.get('post_parity', {}).get('ig_done_count')}/5",
        "",
        "Action: Inspect GitHub Actions workflow daily_ig_yt_parity_1315_selfheal.yml logs and publish_ledger.",
    ]
    text_body = "\n".join(body_lines)

    if dry_run:
        return {
            "alert_needed": True,
            "sent": False,
            "transport": "dry_run",
            "to": recipient,
            "subject": subject,
        }

    # Transport 1: Brevo Transactional API
    brevo_key = str(os.environ.get("BREVO_API_KEY") or "").strip()
    if brevo_key:
        payload = {
            "sender": {"name": "Dream Company HQ Parity Bot", "email": "hello@truthofmarket.com"},
            "to": [{"email": recipient}],
            "subject": subject,
            "textContent": text_body,
        }
        req = urllib.request.Request(
            BREVO_SMTP_API_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "api-key": brevo_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "DreamCompanyParityAlert/2.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return {
                    "alert_needed": True,
                    "sent": True,
                    "transport": "brevo_api",
                    "http_status": int(resp.status),
                    "to": recipient,
                    "subject": subject,
                    "response": raw[:200],
                }
        except Exception as e:
            brevo_err = str(e)[:200]
    else:
        brevo_err = "missing_BREVO_API_KEY"

    # Transport 2: SMTP STARTTLS fallback
    smtp_user = str(os.environ.get("SMTP_USER") or os.environ.get("GMAIL_USER") or "").strip()
    smtp_pass = str(os.environ.get("SMTP_PASS") or os.environ.get("GMAIL_APP_PASSWORD") or "").strip()
    smtp_host = str(os.environ.get("SMTP_HOST") or "smtp.gmail.com").strip()
    smtp_port = int(os.environ.get("SMTP_PORT") or "587")
    if smtp_user and smtp_pass:
        try:
            msg = MIMEText(text_body, _charset="utf-8")
            msg["Subject"] = subject
            msg["From"] = smtp_user
            msg["To"] = recipient
            with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as srv:
                srv.starttls()
                srv.login(smtp_user, smtp_pass)
                srv.sendmail(smtp_user, [recipient], msg.as_string())
            return {
                "alert_needed": True,
                "sent": True,
                "transport": "smtp_starttls",
                "to": recipient,
                "subject": subject,
            }
        except Exception as e:
            return {
                "alert_needed": True,
                "sent": False,
                "transport": "smtp_failed",
                "to": recipient,
                "brevo_error": brevo_err,
                "smtp_error": str(e)[:200],
            }

    return {
        "alert_needed": True,
        "sent": False,
        "transport": "unconfigured_alert_transport",
        "to": recipient,
        "brevo_error": brevo_err,
        "subject": subject,
    }


def run_daily_parity_check(
    target_date: str,
    *,
    dry_run: bool = False,
    manifests_dir: Path = dmm.DAILY_MANIFESTS_DIR,
    check_r2_head: bool = True,
    check_go_links_get: bool = True,
    check_gha_in_flight: bool = True,
    send_alert_email: bool = True,
    now_utc: Optional[dt.datetime] = None,
    units_filter: Optional[List[str]] = None,
) -> Dict[str, Any]:
    now_u = now_utc or dt.datetime.now(dmm.UTC)
    now_kst = now_u.astimezone(dmm.KST)
    scoped_units = {u.strip().upper() for u in (units_filter or []) if u.strip()} or set(dmm.REQUIRED_UNITS)

    manifest = dmm.load_daily_manifest(target_date, manifests_dir=manifests_dir, r2_base=igp.R2_BASE)
    if manifest is None:
        no_man_exit = hhg.EXIT_ACCEPTED if dry_run else hhg.EXIT_BLOCKED
        return hhg.build_harness_result(
            no_man_exit,
            reason="no_manifest_for_date",
            date=target_date,
            status="NO_MANIFEST_FOR_DATE",
            in_flight_guard={},
            recovered_yt=[],
            recovered_ig=[],
            deferred_ig=[],
            deferred_yt=[],
            recovery_errors=[],
            remaining_zero_yt=[],
            remaining_zero_ig=[],
            email_alert={"alert_needed": False, "sent": False},
        )

    try:
        validation = dmm.validate_manifest_fail_closed(
            manifest,
            check_r2_head=check_r2_head,
            check_go_links_get=check_go_links_get,
            fetch_live_market=False,
        )
    except (dmm.ManifestValidationError, urllib.error.URLError, OSError) as val_exc:
        err_msg = f"{type(val_exc).__name__}: {val_exc}"[:360]
        is_predawn_r2_pending = (
            target_date == now_kst.strftime("%Y-%m-%d")
            and now_kst.hour < 6
            and ("R2" in err_msg or "HEAD check failed" in err_msg or "404" in err_msg)
        )
        if is_predawn_r2_pending:
            return hhg.build_harness_result(
                hhg.EXIT_BLOCKED,
                reason="manifest_r2_assets_not_ready_yet",
                date=target_date,
                dry_run=dry_run,
                status="MANIFEST_R2_ASSETS_NOT_READY_YET",
                validation_error=err_msg,
                active_focus_units=["KFK", "TOM"],
                in_flight_guard={},
                recovered_yt=[],
                recovered_ig=[],
                deferred_ig=[],
                deferred_yt=[],
                recovery_errors=[],
                remaining_zero_yt=[],
                remaining_zero_ig=[],
                email_alert={"alert_needed": False, "sent": False},
            )
        val_err_item = {
            "unit": "ALL",
            "platform": "MANIFEST",
            "stage": "validate_manifest_fail_closed",
            "error": err_msg,
        }
        fail_report: Dict[str, Any] = hhg.build_harness_result(
            hhg.EXIT_BLOCKED,
            reason="manifest_validation_failed",
            date=target_date,
            dry_run=dry_run,
            status="MANIFEST_VALIDATION_FAILED",
            validation_error=err_msg,
            active_focus_ok=False,
            active_focus_units=["KFK", "TOM"],
            frozen_maintenance_units=["KFG", "GBA", "HERO"],
            in_flight_guard={},
            recovered_yt=[],
            recovered_ig=[],
            deferred_ig=[],
            deferred_yt=[],
            remaining_zero_yt=[],
            remaining_zero_ig=[],
            remaining_zero_ig_carousel=[],
            recovery_errors=[val_err_item],
            email_alert={"alert_needed": False, "sent": False},
        )
        if send_alert_email:
            fail_report["email_alert"] = send_parity_failure_alert_email(fail_report, dry_run=dry_run)
        if not dry_run:
            post_ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
            post_ledger.setdefault("parity_runs", []).append({
                "ran_at_kst": now_kst.strftime("%Y-%m-%d %H:%M:%S KST"),
                "status": "MANIFEST_VALIDATION_FAILED",
                "recovery_errors": [val_err_item],
                "email_alert_sent": bool(fail_report["email_alert"].get("sent")),
            })
            dmm.save_publish_ledger(target_date, post_ledger, manifests_dir=manifests_dir)
        return fail_report

    ig_in_flight = check_gha_workflow_in_flight(IG_WORKFLOW_FILE) if check_gha_in_flight else {"checked": False, "in_flight": False, "active_runs": []}
    yt_in_flight = check_gha_workflow_in_flight(YT_WORKFLOW_FILE) if check_gha_in_flight else {"checked": False, "in_flight": False, "active_runs": []}

    ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
    pre_state = dmm.compute_parity_state(ledger, now_utc=now_u)

    missing_yt = [
        u for u in pre_state["missing_yt"]
        if u in scoped_units and bool((manifest["units"][u].get("yt") or {}).get("enabled", True))
    ]
    missing_ig_due: List[str] = []
    deferred_ig: List[Dict[str, Any]] = []
    deferred_ig_carousel: List[Dict[str, Any]] = []
    deferred_yt: List[Dict[str, Any]] = []
    recovery_errors: List[Dict[str, Any]] = []
    same_account_ages: Dict[str, float] = {}

    for u in pre_state["missing_ig"]:
        if u not in scoped_units or not bool((manifest["units"][u].get("ig") or {}).get("enabled", True)):
            continue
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

    missing_ig_carousel_due: List[str] = []
    for u in pre_state.get("missing_ig_carousel") or []:
        if u not in scoped_units:
            continue
        ig_c = manifest["units"][u].get("ig_carousel")
        if isinstance(ig_c, dict) and bool(ig_c.get("enabled", False)):
            c_sched = str(ig_c.get("scheduled_kst") or "17:23")
            if not _is_scheduled_due(target_date, c_sched, now_kst):
                deferred_ig_carousel.append({
                    "unit": u,
                    "reason": "IG_CAROUSEL_NOT_YET_DUE",
                    "scheduled_kst": c_sched,
                    "now_kst": now_kst.strftime("%Y-%m-%d %H:%M"),
                })
            else:
                missing_ig_carousel_due.append(u)

    # [IG-GHA-FIX-01 / #82] Prioritize active focus units (KFK, TOM) before frozen units
    # on Meta-rate-limited IG recovery queues (max 1 IG per parity run).
    missing_ig_due = prioritize_units_focus_first(missing_ig_due)
    missing_ig_carousel_due = prioritize_units_focus_first(missing_ig_carousel_due)

    if not dry_run:
        if missing_yt and not yt_in_flight["in_flight"]:
            missing_yt = _backfill_live_yt_if_present(target_date, manifest, missing_yt, manifests_dir, recovery_errors)
        if missing_ig_due and not ig_in_flight["in_flight"]:
            missing_ig_due = prioritize_units_focus_first(
                _backfill_live_ig_if_present(
                    target_date, manifest, missing_ig_due, manifests_dir, now_u, same_account_ages, recovery_errors
                )
            )
        if missing_ig_carousel_due and not ig_in_flight["in_flight"]:
            missing_ig_carousel_due = prioritize_units_focus_first(
                _backfill_live_ig_carousel_if_present(
                    target_date, missing_ig_carousel_due, manifests_dir, recovery_errors
                )
            )
        ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
        pre_state = dmm.compute_parity_state(ledger, now_utc=now_u)

    recovered_yt: List[Dict[str, Any]] = []
    recovered_ig: List[Dict[str, Any]] = []

    # 1. YouTube missing slots: skip if yt workflow in-flight; otherwise auto-recover with 2-strike Progress Check
    yt_progress_guard = hhg.ProgressCheckGuard(max_consec_defects=2)
    yt_2strike_blocked_reason = ""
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
                try:
                    res_yt = ytp.publish_yt_unit_from_manifest(
                        u,
                        manifest,
                        dry_run=dry_run,
                        check_r2_head=check_r2_head,
                        manifests_dir=manifests_dir,
                    )
                    recovered_yt.append(res_yt)
                    yt_progress_guard.record_step(progress_made=True, progress_state=len(recovered_yt))
                except Exception as e:
                    err_s = hhg.sanitize_single_line(f"{type(e).__name__}: {str(e)[:280]}")
                    recovery_errors.append({"unit": u, "platform": "YT", "stage": "recover_publish", "error": err_s})
                    chk = yt_progress_guard.record_step(progress_made=False, error_line=err_s)
                    if chk["should_abort"]:
                        yt_2strike_blocked_reason = chk["reason"]
                        break

    # 2. Instagram missing due slots: GHA in-flight guard + Meta 45m cross-account + Meta 8h same-account + max 1/run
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
            # Pick first unit that satisfies Meta 8-hour same-account guard
            picked: Optional[str] = None
            for cand in missing_ig_due:
                age_h = same_account_ages.get(cand, 999.0)
                if age_h < 8.0:
                    deferred_ig.append({
                        "unit": cand,
                        "reason": "META_8H_SAME_ACCOUNT_GUARD",
                        "hours_since_last_post": round(age_h, 2),
                    })
                elif picked is None:
                    picked = cand
                else:
                    deferred_ig.append({
                        "unit": cand,
                        "reason": "META_MAX_1_IG_PER_PARITY_RUN_GUARD",
                        "next_safe_spacing_minutes": dmm.META_CROSS_ACCOUNT_MIN_SPACING_MIN,
                    })
            if picked is not None:
                ig_block = manifest["units"][picked]["ig"]
                ig_mode = str(ig_block.get("mode") or "reels")
                ig_cap = str(ig_block["caption"])
                try:
                    if ig_mode == "carousel":
                        res_ig = igp.publish_carousel_unit(
                            picked,
                            ig_cap,
                            dry_run=dry_run,
                            target_date=target_date,
                            slide_urls_override=list(manifest["units"][picked].get("carousel_slide_urls") or []) or None,
                            manifests_dir=manifests_dir,
                            skip_r2_head=(not check_r2_head),
                        )
                    else:
                        ig_mp4_url = dmm.resolve_ig_mp4_r2_url(manifest["units"][picked])
                        ig_ai_flag = bool(ig_block.get("is_ai_generated", igp.DEFAULT_IS_AI_GENERATED))
                        res_ig = igp.publish_reel_unit(
                            picked,
                            ig_cap,
                            dry_run=dry_run,
                            target_date=target_date,
                            mp4_url_override=ig_mp4_url,
                            manifests_dir=manifests_dir,
                            skip_r2_head=(not check_r2_head),
                            is_ai_generated=ig_ai_flag,
                        )
                    recovered_ig.append(res_ig)
                except Exception as e:
                    recovery_errors.append({"unit": picked, "platform": "IG", "stage": "recover_publish", "error": str(e)[:300]})

    post_ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
    post_state = dmm.compute_parity_state(post_ledger, now_utc=now_u)
    remaining_zero_yt = [
        u for u in post_state["missing_yt"]
        if u in scoped_units and bool((manifest["units"][u].get("yt") or {}).get("enabled", True))
    ]
    not_due_ig_units = {d["unit"] for d in deferred_ig if d.get("reason") == "IG_NOT_YET_DUE"}
    remaining_zero_ig = [
        u for u in post_state["missing_ig"]
        if u in scoped_units
        and bool((manifest["units"][u].get("ig") or {}).get("enabled", True))
        and u not in not_due_ig_units
    ]
    not_due_carousel_units = {d["unit"] for d in deferred_ig_carousel if d.get("reason") == "IG_CAROUSEL_NOT_YET_DUE"}
    remaining_zero_ig_carousel = [
        u for u in (post_state.get("missing_ig_carousel") or [])
        if u in scoped_units
        and bool((manifest["units"][u].get("ig_carousel") or {}).get("enabled", False))
        and u not in not_due_carousel_units
    ]

    remaining_active_yt = [u for u in remaining_zero_yt if u in ACTIVE_FOCUS_UNITS]
    remaining_active_ig = [u for u in remaining_zero_ig if u in ACTIVE_FOCUS_UNITS]
    remaining_active_ig_carousel = [u for u in remaining_zero_ig_carousel if u in ACTIVE_FOCUS_UNITS]
    active_recovery_errors = [
        e for e in recovery_errors if str(e.get("unit") or "").upper() in ACTIVE_FOCUS_UNITS
    ]
    active_focus_ok = (
        not remaining_active_yt
        and not remaining_active_ig
        and not remaining_active_ig_carousel
        and not active_recovery_errors
    )

    parity_ok = (not remaining_zero_yt and not remaining_zero_ig and not remaining_zero_ig_carousel and not recovery_errors)
    parity_status = "PARITY_5_OF_5_OK" if parity_ok else "PARITY_PARTIAL_OR_DEFERRED"

    # Strict 3-state classification (HARNESS-GUARD-01): NEVER mark Blocked or Exhausted as ok=True!
    active_deferred_reasons = [
        d.get("reason", "")
        for d in (deferred_ig + deferred_ig_carousel + deferred_yt)
        if str(d.get("unit") or "").upper() in ACTIVE_FOCUS_UNITS
    ]
    if yt_2strike_blocked_reason:
        exit_status = hhg.EXIT_BLOCKED
        exit_reason = yt_2strike_blocked_reason
    elif active_recovery_errors:
        joined_err = " ".join(str(e.get("error") or "") for e in active_recovery_errors).lower()
        if any(k in joined_err for k in ("oauth", "401", "403", "404", "token", "missing", "unconfigured")):
            exit_status = hhg.EXIT_BLOCKED
        else:
            exit_status = hhg.EXIT_EXHAUSTED
        exit_reason = "active_focus_recovery_errors"
    elif not dry_run and not active_focus_ok:
        if active_deferred_reasons:
            exit_status = hhg.EXIT_BLOCKED
            exit_reason = f"active_focus_deferred({','.join(sorted(set(active_deferred_reasons)))})"
        else:
            exit_status = hhg.EXIT_EXHAUSTED
            exit_reason = "active_focus_gap_unrecovered"
    else:
        exit_status = hhg.EXIT_ACCEPTED
        exit_reason = "dry_run_verified" if dry_run else ("parity_5_of_5_ok" if parity_ok else "active_focus_ok")

    report: Dict[str, Any] = hhg.build_harness_result(
        exit_status,
        reason=exit_reason,
        date=target_date,
        dry_run=dry_run,
        status="DRY_RUN_PARITY_PASS" if dry_run else parity_status,
        active_focus_ok=active_focus_ok,
        active_focus_units=["KFK", "TOM"],
        frozen_maintenance_units=["KFG", "GBA", "HERO"],
        remaining_active_yt=remaining_active_yt,
        remaining_active_ig=remaining_active_ig,
        remaining_active_ig_carousel=remaining_active_ig_carousel,
        manifest_validated_units=validation["validated_units"],
        in_flight_guard={"ig": ig_in_flight, "yt": yt_in_flight},
        pre_parity=pre_state,
        post_parity=post_state,
        recovered_yt=recovered_yt,
        recovered_ig=recovered_ig,
        deferred_ig=deferred_ig,
        deferred_ig_carousel=deferred_ig_carousel,
        deferred_yt=deferred_yt,
        remaining_zero_yt=remaining_zero_yt,
        remaining_zero_ig=remaining_zero_ig,
        remaining_zero_ig_carousel=remaining_zero_ig_carousel,
        recovery_errors=recovery_errors,
        email_alert={"alert_needed": False, "sent": False},
    )

    # Trigger immediate diagnostic alert to beable9489@gmail.com if any 0-count gap or API error persists!
    need_alert = bool(recovery_errors or (not dry_run and (remaining_zero_yt or remaining_zero_ig or remaining_zero_ig_carousel)))
    if send_alert_email and need_alert:
        report["email_alert"] = send_parity_failure_alert_email(report, dry_run=dry_run)

    if not dry_run:
        post_ledger.setdefault("parity_runs", []).append({
            "ran_at_kst": now_kst.strftime("%Y-%m-%d %H:%M:%S KST"),
            "status": parity_status,
            "ig_in_flight": ig_in_flight["in_flight"],
            "yt_in_flight": yt_in_flight["in_flight"],
            "recovered_yt_units": [r.get("unit") for r in recovered_yt],
            "recovered_ig_units": [r.get("unit") for r in recovered_ig],
            "remaining_zero_yt": remaining_zero_yt,
            "remaining_zero_ig": remaining_zero_ig,
            "recovery_errors": recovery_errors,
            "email_alert_sent": bool(report["email_alert"].get("sent")),
            "post_ig_done": post_state["ig_done_count"],
            "post_yt_done": post_state["yt_done_count"],
        })
        dmm.save_publish_ledger(target_date, post_ledger, manifests_dir=manifests_dir)

    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Dream Company 13:15 KST Self-Healing IG/YT Parity Checker")
    ap.add_argument("--date", default="", help="Target YYYY-MM-DD (defaults to today KST)")
    ap.add_argument("--units", default="", help="Optional comma-separated subset of units to check/recover (e.g. KFK,TOM)")
    ap.add_argument("--dry-run", action="store_true", help="Inspect parity & recovery plan without live publishing")
    ap.add_argument("--skip-r2-head", action="store_true", help="Skip live R2 HEAD check (offline unit tests only)")
    ap.add_argument("--skip-go-check", action="store_true", help="Skip live GET 302->200 check (offline unit tests only)")
    ap.add_argument("--skip-gha-probe", action="store_true", help="Skip live GitHub Actions in-flight API check")
    ap.add_argument("--no-email-alert", action="store_true", help="Disable email alert dispatch")
    args = ap.parse_args()

    units_filter = [x.strip().upper() for x in args.units.split(",") if x.strip()] if args.units.strip() else None
    target_date = args.date.strip() or dmm.today_kst_str()
    report = run_daily_parity_check(
        target_date,
        dry_run=args.dry_run,
        check_r2_head=(not args.skip_r2_head),
        check_go_links_get=(not args.skip_go_check),
        check_gha_in_flight=(not args.skip_gha_probe),
        send_alert_email=(not args.no_email_alert),
        units_filter=units_filter,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return hhg.exit_code_for_status(str(report.get("exit_status") or hhg.EXIT_BLOCKED))


if __name__ == "__main__":
    raise SystemExit(main())
