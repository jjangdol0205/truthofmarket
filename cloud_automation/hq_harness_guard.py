#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/hq_harness_guard.py
================================================================================
Dream Company — Standing Directive #86 ([HARNESS-GUARD-01]) Shared Harness Guard

Provides three deterministic, zero-live-web-change reliability primitives across
Flow coordinators, local batch runners, and GitHub Actions automation scripts:

1. Progress Check (2-Strike Consecutive Defect / Zero-Progress Early Abort):
   When the same error signature or empty wave repeats 2 consecutive times
   without new verified progress (e.g., 0 newly accepted clips / no state delta),
   abort immediately as `Blocked` (instead of burning 5~6 retries) and dispatch
   an immediate diagnostic alert email containing:
     - Process priority class (e.g., NORMAL_PRIORITY_CLASS / BELOW_NORMAL)
     - Port & bridge response status (e.g., TCP 9225/9333 + /health snippet)
     - Single-line last error summary

2. Strict 3-State Exit Taxonomy (`Accepted` / `Blocked` / `Exhausted`):
   - `Accepted`  (rc=0, ok=True)  : Live/verified validation passed.
   - `Blocked`   (rc=2, ok=False) : Prerequisite missing, auth/dependency failure,
                                    or 2-strike identical defect requiring escalation.
   - `Exhausted` (rc=3, ok=False) : Retry budget exceeded or zero-progress stagnation.
   NEVER maps `Blocked`, `Exhausted`, or unverified states to `ok=True` / `rc=0`.

3. `[DreamCompany 보고]` 4-Line Approval Package Top Header:
   Every completion report email begins with 4 fixed top fields:
     - 커밋/수정 파일 (라이브 웹 변경 바이트)
     - 변경 전·후 실측값 (대상 URL·HTTP 코드·핵심 수치)
     - 종료 상태 (Accepted / Blocked / Exhausted)
     - 미확인·수동 필요 항목 (없으면 '없음')
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

KST = dt.timezone(dt.timedelta(hours=9))

EXIT_ACCEPTED = "Accepted"
EXIT_BLOCKED = "Blocked"
EXIT_EXHAUSTED = "Exhausted"
VALID_EXIT_STATUSES = (EXIT_ACCEPTED, EXIT_BLOCKED, EXIT_EXHAUSTED)

DEFAULT_ALERT_EMAIL = "beable9489@gmail.com"
BREVO_SMTP_API_URL = "https://api.brevo.com/v3/smtp/email"

_WIN_PRIORITY_NAMES: Dict[int, str] = {
    0x00000040: "IDLE_PRIORITY_CLASS",
    0x00004000: "BELOW_NORMAL_PRIORITY_CLASS",
    0x00000020: "NORMAL_PRIORITY_CLASS",
    0x00008000: "ABOVE_NORMAL_PRIORITY_CLASS",
    0x00000080: "HIGH_PRIORITY_CLASS",
    0x00000100: "REALTIME_PRIORITY_CLASS",
}

_APPROVAL_PACKAGE_REQUIRED_LABELS = (
    "커밋/수정 파일",
    "변경 전·후 실측값",
    "종료 상태",
    "미확인·수동 필요 항목",
)


def normalize_exit_status(status: str) -> str:
    """Strictly validates status against the 3-state taxonomy (`Accepted` / `Blocked` / `Exhausted`)."""
    s = str(status or "").strip()
    if s in VALID_EXIT_STATUSES:
        return s
    low = s.lower()
    if low == "accepted":
        return EXIT_ACCEPTED
    if low == "blocked":
        return EXIT_BLOCKED
    if low == "exhausted":
        return EXIT_EXHAUSTED
    # Unverified or unknown statuses MUST NEVER be treated as Accepted!
    return EXIT_BLOCKED


def is_exit_ok(exit_status: str) -> bool:
    """Returns True ONLY for verified `Accepted`. `Blocked` and `Exhausted` ALWAYS return False."""
    return normalize_exit_status(exit_status) == EXIT_ACCEPTED


def exit_code_for_status(exit_status: str) -> int:
    """Deterministic process exit code: Accepted=0, Blocked=2, Exhausted=3."""
    norm = normalize_exit_status(exit_status)
    if norm == EXIT_ACCEPTED:
        return 0
    if norm == EXIT_BLOCKED:
        return 2
    return 3


def build_harness_result(
    exit_status: str,
    *,
    reason: str = "",
    verified: bool = True,
    **extra: Any,
) -> Dict[str, Any]:
    """
    Constructs a uniform result payload where `ok` is strictly `True` ONLY when
    `exit_status == 'Accepted'` AND `verified is True`.
    """
    norm = normalize_exit_status(exit_status)
    if not verified and norm == EXIT_ACCEPTED:
        norm = EXIT_BLOCKED
    res: Dict[str, Any] = {
        "ok": is_exit_ok(norm),
        "exit_status": norm,
        "exit_code": exit_code_for_status(norm),
    }
    if reason:
        res["exit_reason"] = str(reason)
    res.update(extra)
    # Re-assert invariants so `extra` can never sneak `ok: True` onto Blocked/Exhausted
    res["exit_status"] = norm
    res["ok"] = is_exit_ok(norm)
    res["exit_code"] = exit_code_for_status(norm)
    return res


def normalize_error_signature(error_line: str) -> str:
    """
    Normalizes an error string into a stable defect signature so repeated failures
    across sequential waves/jobs (differing only by job ID, timestamp, or port PID)
    match as the same consecutive defect.
    """
    raw = sanitize_single_line(error_line, max_len=160).lower()
    if not raw:
        return "empty_wave_no_progress"
    cleaned = re.sub(r"w\d+_[a-z0-9_]+", "<job>", raw)
    cleaned = re.sub(r"\b20\d{2}-\d{2}-\d{2}(?:[t ]\d{2}:\d{2}:\d{2}[^\s]*)?", "<ts>", cleaned)
    cleaned = re.sub(r"#\d+", "#<n>", cleaned)
    cleaned = re.sub(r"\b\d{3,}\b", "<num>", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:96] or "empty_wave_no_progress"


def sanitize_single_line(text: Any, max_len: int = 240) -> str:
    s = re.sub(r"[\r\n\t]+", " ", str(text or "")).strip()
    s = re.sub(r"\s{2,}", " ", s)
    return s[:max_len]


class ProgressCheckGuard:
    """
    [HARNESS-GUARD-01 #1] 2-Strike Consecutive Defect / Zero-Progress Early Abort Guard.

    Tracks verified progress across wave/job iterations. Whenever the same defect
    signature or an empty/zero-progress iteration repeats `max_consec_defects`
    (default 2) consecutive times with zero new progress, signals immediate abort
    with `exit_status = 'Blocked'` instead of spinning through 5+ wasted retries.
    """

    def __init__(self, max_consec_defects: int = 2, max_total_no_progress: Optional[int] = None) -> None:
        self.max_consec_defects = max(1, int(max_consec_defects))
        self.max_total_no_progress = (
            max(self.max_consec_defects, int(max_total_no_progress))
            if max_total_no_progress is not None
            else self.max_consec_defects
        )
        self.consec_no_progress: int = 0
        self.consec_same_defect: int = 0
        self.last_defect_sig: str = ""
        self.last_error_line: str = ""
        self.last_progress_state: Any = None
        self.history: List[Dict[str, Any]] = []

    def record_step(
        self,
        *,
        progress_made: bool,
        error_line: str = "",
        defect_sig: str = "",
        progress_state: Any = None,
    ) -> Dict[str, Any]:
        """Records one wave/retry iteration and returns abort decision."""
        if progress_made:
            self.consec_no_progress = 0
            self.consec_same_defect = 0
            self.last_defect_sig = ""
            self.last_error_line = ""
            self.last_progress_state = progress_state
            ev = {
                "progress_made": True,
                "consec_no_progress": 0,
                "consec_same_defect": 0,
                "should_abort": False,
                "exit_status": None,
            }
            self.history.append(ev)
            return ev

        one_line = sanitize_single_line(error_line) or "empty_wave_zero_progress"
        sig = normalize_error_signature(defect_sig or one_line)
        self.consec_no_progress += 1
        if sig == self.last_defect_sig:
            self.consec_same_defect += 1
        else:
            self.consec_same_defect = 1
        self.last_defect_sig = sig
        self.last_error_line = one_line

        should_abort = (
            self.consec_same_defect >= self.max_consec_defects
            or self.consec_no_progress >= self.max_total_no_progress
        )
        abort_status = EXIT_BLOCKED if should_abort else None
        reason = ""
        if should_abort:
            if self.consec_same_defect >= self.max_consec_defects:
                reason = f"progress_check_2strike_same_defect({sig}, consec={self.consec_same_defect})"
            else:
                reason = f"progress_check_zero_progress_stagnation(consec={self.consec_no_progress}, last={sig})"

        ev = {
            "progress_made": False,
            "defect_sig": sig,
            "last_error_line": one_line,
            "consec_no_progress": self.consec_no_progress,
            "consec_same_defect": self.consec_same_defect,
            "should_abort": should_abort,
            "exit_status": abort_status,
            "reason": reason,
        }
        self.history.append(ev)
        return ev


def get_process_priority_label() -> str:
    """Returns current process priority class (Windows Win32 API or POSIX nice)."""
    if sys.platform == "win32":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            pclass = int(kernel32.GetPriorityClass(kernel32.GetCurrentProcess()))
            name = _WIN_PRIORITY_NAMES.get(pclass, f"UNKNOWN_PRIORITY")
            return f"{name} (0x{pclass:04x}, pid={os.getpid()})"
        except Exception as exc:
            return f"WIN32_PRIORITY_READ_ERR({type(exc).__name__}, pid={os.getpid()})"
    try:
        nice_val = os.nice(0)
        return f"POSIX_NICE={nice_val} (pid={os.getpid()})"
    except Exception:
        return f"POSIX_DEFAULT (pid={os.getpid()})"


def probe_tcp_port(port: int, host: str = "127.0.0.1", timeout: float = 1.0) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        return sock.connect_ex((host, int(port))) == 0
    except Exception:
        return False
    finally:
        try:
            sock.close()
        except Exception:
            pass


def probe_http_endpoint(url: str, timeout: float = 3.5) -> str:
    """Probes an HTTP health endpoint without proxy interference and returns concise status."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(url, headers={"User-Agent": "DreamCompanyHarnessGuard/1.0"})
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read(300).decode("utf-8", errors="replace")
            return f"HTTP {resp.status} {sanitize_single_line(raw, max_len=140)}"
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code} {sanitize_single_line(e.reason, max_len=80)}"
    except Exception as exc:
        return f"UNREACHABLE ({type(exc).__name__}: {sanitize_single_line(exc, max_len=80)})"


def collect_runtime_diagnostics(
    *,
    last_error_line: str = "",
    ports: Sequence[int] = (9225, 9333),
    http_probes: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Collects the 3 diagnostic items required in [HARNESS-GUARD-01] alert emails:
      1. process_priority
      2. port_bridge_status (TCP ports + HTTP bridge/CDP endpoints)
      3. last_error_line (1-line summary)
    """
    prio = get_process_priority_label()
    port_states: Dict[str, str] = {}
    for p in ports:
        port_states[f"tcp:{int(p)}"] = "OPEN" if probe_tcp_port(int(p)) else "CLOSED"

    probes = http_probes
    if probes is None and (9225 in ports or 9333 in ports):
        probes = {}
        if 9225 in ports:
            probes["cdp_9225"] = "http://127.0.0.1:9225/json/version"
        if 9333 in ports:
            probes["bridge_9333"] = "http://127.0.0.1:9333/health?timeout=3"

    http_states: Dict[str, str] = {}
    for label, url in (probes or {}).items():
        http_states[label] = probe_http_endpoint(url, timeout=3.5)

    parts = [f"{k}={v}" for k, v in port_states.items()] + [f"{k}=[{v}]" for k, v in http_states.items()]
    summary_str = " | ".join(parts) if parts else "N/A (no local ports probed)"
    return {
        "captured_at_kst": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "process_priority": prio,
        "port_states": port_states,
        "http_states": http_states,
        "port_bridge_status": summary_str,
        "last_error_line": sanitize_single_line(last_error_line) or "N/A",
    }


def format_approval_package_text(
    *,
    modified_files_and_web_bytes: str,
    before_after_metrics: str,
    exit_status: str,
    unverified_or_manual: str = "없음",
) -> str:
    """Formats the pinned 4-line top Approval Package header in plain text."""
    norm_status = normalize_exit_status(exit_status)
    manual_clean = (unverified_or_manual or "").strip() or "없음"
    return "\n".join([
        "[승인 패키지 요약]",
        f"• 커밋/수정 파일 (라이브 웹 변경 바이트): {modified_files_and_web_bytes}",
        f"• 변경 전·후 실측값 (대상 URL·HTTP 코드·핵심 수치): {before_after_metrics}",
        f"• 종료 상태 (Accepted / Blocked / Exhausted): {norm_status}",
        f"• 미확인·수동 필요 항목: {manual_clean}",
    ])


def format_approval_package_html(
    *,
    modified_files_and_web_bytes: str,
    before_after_metrics: str,
    exit_status: str,
    unverified_or_manual: str = "없음",
) -> str:
    """Formats the pinned 4-line top Approval Package header in clean HTML."""
    norm_status = normalize_exit_status(exit_status)
    manual_clean = (unverified_or_manual or "").strip() or "없음"
    badge_color = "#15803D" if norm_status == EXIT_ACCEPTED else ("#B91C1C" if norm_status == EXIT_BLOCKED else "#B45309")
    return (
        '<div style="background:#F3F4F6;border-left:4px solid #111827;padding:12px 16px;margin-bottom:16px;font-size:14px;line-height:1.68;">'
        "<strong>[승인 패키지 요약]</strong><br>"
        f"• <strong>커밋/수정 파일 (라이브 웹 변경 바이트)</strong>: {html.escape(str(modified_files_and_web_bytes))}<br>"
        f"• <strong>변경 전·후 실측값 (대상 URL·HTTP 코드·핵심 수치)</strong>: {html.escape(str(before_after_metrics))}<br>"
        f"• <strong>종료 상태 (Accepted / Blocked / Exhausted)</strong>: "
        f'<strong style="color:{badge_color};">{html.escape(norm_status)}</strong><br>'
        f"• <strong>미확인·수동 필요 항목</strong>: {html.escape(manual_clean)}"
        "</div>"
    )


def validate_approval_package_header(body_text: str) -> Tuple[bool, List[str]]:
    """Checks that all 4 mandatory Approval Package items appear near the top of a report body."""
    head = str(body_text or "")[:1800]
    missing = [lbl for lbl in _APPROVAL_PACKAGE_REQUIRED_LABELS if lbl not in head]
    has_status = any(st in head for st in VALID_EXIT_STATUSES)
    if not has_status:
        missing.append("Accepted|Blocked|Exhausted")
    return (len(missing) == 0), missing


def _load_brevo_key(env: Optional[Dict[str, str]] = None) -> str:
    if env and str(env.get("BREVO_API_KEY") or "").strip():
        return str(env["BREVO_API_KEY"]).strip()
    if str(os.environ.get("BREVO_API_KEY") or "").strip():
        return str(os.environ["BREVO_API_KEY"]).strip()
    for cand in (
        Path(__file__).resolve().parent.parent / ".env",
        Path(r"D:\드림컴퍼니\.env"),
    ):
        if cand.is_file():
            for line in cand.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = line.strip()
                if s.startswith("BREVO_API_KEY="):
                    return s.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def send_harness_blocked_alert_email(
    *,
    runner_name: str,
    exit_status: str,
    stop_reason: str,
    diagnostics: Dict[str, Any],
    metrics_summary: str = "",
    modified_scope: str = "자동화 런타임 무변경 (라이브 웹 변경 0B)",
    manual_needed: str = "원인 확인 후 브리지/외부 의존성 복구 필요",
    env: Optional[Dict[str, str]] = None,
    to_email: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Dispatches an immediate diagnostic alert email via Brevo API when a loop aborts early
    as `Blocked` or `Exhausted`. Includes:
      - 4-line Approval Package Header
      - Process priority (`process_priority`)
      - Port/bridge response status (`port_bridge_status`)
      - Single-line last error (`last_error_line`)
    """
    norm_status = normalize_exit_status(exit_status)
    recipient = (
        to_email
        or (env or {}).get("HQ_MASTER_EMAIL")
        or os.environ.get("HQ_MASTER_EMAIL")
        or DEFAULT_ALERT_EMAIL
    ).strip()
    now_kst_str = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    subject = f"[DreamCompany 보고] [{norm_status}] {runner_name} 조기 중단 경보 ({stop_reason[:64]})"

    prio = str(diagnostics.get("process_priority") or get_process_priority_label())
    pb_status = str(diagnostics.get("port_bridge_status") or "N/A")
    last_err = sanitize_single_line(diagnostics.get("last_error_line") or stop_reason)

    header_txt = format_approval_package_text(
        modified_files_and_web_bytes=modified_scope,
        before_after_metrics=metrics_summary or f"stop_reason={stop_reason}",
        exit_status=norm_status,
        unverified_or_manual=manual_needed,
    )
    header_html = format_approval_package_html(
        modified_files_and_web_bytes=modified_scope,
        before_after_metrics=metrics_summary or f"stop_reason={stop_reason}",
        exit_status=norm_status,
        unverified_or_manual=manual_needed,
    )

    text_body = (
        f"{header_txt}\n\n"
        f"[조기 중단 진단 상세 — {now_kst_str}]\n"
        f"• 실행기: {runner_name}\n"
        f"• 중단 사유: {stop_reason}\n"
        f"• 프로세스 우선순위: {prio}\n"
        f"• 포트/브리지 응답 상태: {pb_status}\n"
        f"• 직전 에러 1줄: {last_err}\n"
    )
    html_body = (
        "<!doctype html><html><body style=\"font-family:'Malgun Gothic',sans-serif;line-height:1.68;color:#111827;max-width:720px;margin:0 auto;padding:16px;\">"
        f"{header_html}"
        f"<h3>조기 중단 진단 상세 ({html.escape(now_kst_str)})</h3>"
        "<ul>"
        f"<li><strong>실행기</strong>: <code>{html.escape(runner_name)}</code></li>"
        f"<li><strong>중단 사유</strong>: <code>{html.escape(stop_reason)}</code></li>"
        f"<li><strong>프로세스 우선순위</strong>: <code>{html.escape(prio)}</code></li>"
        f"<li><strong>포트/브리지 응답 상태</strong>: <code>{html.escape(pb_status)}</code></li>"
        f"<li><strong>직전 에러 1줄</strong>: <code>{html.escape(last_err)}</code></li>"
        "</ul>"
        "</body></html>"
    )

    if dry_run:
        return {
            "alert_needed": True,
            "sent": False,
            "transport": "dry_run",
            "to": recipient,
            "subject": subject,
            "text_preview": text_body,
        }

    api_key = _load_brevo_key(env)
    if not api_key:
        return {
            "alert_needed": True,
            "sent": False,
            "transport": "missing_brevo_api_key",
            "to": recipient,
            "subject": subject,
        }

    payload = {
        "sender": {"name": "Dream Company HQ Harness Guard", "email": "hello@truthofmarket.com"},
        "to": [{"email": recipient}],
        "subject": subject,
        "htmlContent": html_body,
        "textContent": text_body,
    }
    req = urllib.request.Request(
        BREVO_SMTP_API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "DreamCompanyHarnessGuard/1.0",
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
    except Exception as exc:
        return {
            "alert_needed": True,
            "sent": False,
            "transport": "brevo_error",
            "to": recipient,
            "subject": subject,
            "error": sanitize_single_line(exc, max_len=200),
        }
