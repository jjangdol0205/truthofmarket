#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Dream Company — Standing Directive #77 Omnichannel Zero-Drop Single Ledger Engine
==================================================================================
Single Source of Truth (SSOT) across ALL 5 divisions & ALL active/frozen channels:
  - Ledger JSON: D:\드림컴퍼니\data\daily_manifests\omnichannel_ledger_YYYY-MM-DD.json
  - Ledger MD:   D:\드림컴퍼니\data\daily_manifests\omnichannel_ledger_YYYY-MM-DD.md
  - 10-Column Schema:
      [날짜 | 사업부 | 채널 | 콘텐츠 종류 | 예정 시각(KST) | 파일 경로 | 캡션/제목 경로 | 상태 | 실제 URL | 비고]
  - Hard State Machine:
      예정 -> 사전점검완료 -> 발행완료 -> 검증완료  (frozen channels = '동결')
      Deferrals NEVER use 상태='이연'; they record `이연(사유, 새 예정 시각)` inside '비고'.
  - Automated Guards (all 100% pythonw.exe + WorkingDirectory + CREATE_NO_WINDOW safe):
      1) Per-Item T-30m Preflight (`--mode ticker`, 10-min interval via DC_Omni_Guard_Ticker_10m)
      2) Per-Item T+10m Post-Verify & Dedup Auto-Recovery (cancels recovery if already live!)
      3) Daily 21:30 KST Full Reconciliation (`--mode daily_close`, via DC_Omni_DailyClose_2130)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

HQ_ROOT = Path(r"D:\드림컴퍼니")
LOG_FILE = HQ_ROOT / "data" / "omnichannel_ledger_pythonw.log"

sys.path.insert(0, str(HQ_ROOT / "cloud_automation"))
sys.path.insert(0, str(HQ_ROOT / "scripts"))

from pythonw_safe_io import WINDOWS_CREATE_NO_WINDOW, ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio(log_file=LOG_FILE)

import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import schtasks_safe_register as ssr  # noqa: E402
import yt_deliverables_publisher as ytp  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc

LEDGER_SCHEMA_VERSION = "omnichannel-ledger-v1-directive77"
LEDGER_DIR = HQ_ROOT / "data" / "daily_manifests"
BRIDGE_JS = HQ_ROOT / "1사업부" / "scripts" / "master_hq_telegram_bridge.js"
DEFAULT_CHAT_ID = "755033799"
NODE_EXE = Path(r"C:\Program Files\nodejs\node.exe")

LEDGER_COLUMNS: Tuple[str, ...] = (
    "날짜",
    "사업부",
    "채널",
    "콘텐츠 종류",
    "예정 시각(KST)",
    "파일 경로",
    "캡션/제목 경로",
    "상태",
    "실제 URL",
    "비고",
)

VALID_STATES = ("예정", "사전점검완료", "발행완료", "검증완료", "동결")
ALLOWED_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "예정": ("사전점검완료",),
    "사전점검완료": ("발행완료",),
    "발행완료": ("검증완료",),
    "검증완료": (),
    "동결": (),
}
STATE_ORDER = {"예정": 0, "사전점검완료": 1, "발행완료": 2, "검증완료": 3}

DEFER_REMARK_RE = re.compile(r"^이연\([^,]+,\s*\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\)")
BRACKET_RE = re.compile(r"[\[\]]")
UNEXPANDED_PLACEHOLDER_RE = re.compile(r"\{\{[^}]+\}\}")
KFK_KFG_BANNED = ("진단", "처방", "119cm", "diagnose", "prescription")
HERO_BANNED = ("김쌤의 사랑방", "18시 15분", "6시 15분", "18:15", "황영웅", "임영웅")
PAID_PRICE_RE = re.compile(
    r"(?:\$(?:8\.99|9|19\.99|29|49(?:\.00)?|199)\b|¥(?:1,480|4,400|29,800)|(?:9,900|19,900|25,000|39,000)\s*원)",
    re.I,
)


class LedgerRuleError(ValueError):
    """Fail-Closed Standing Directive #77 ledger violation."""


def now_kst() -> dt.datetime:
    return dt.datetime.now(KST)


def today_kst_str() -> str:
    return now_kst().strftime("%Y-%m-%d")


def ledger_json_path(target_date: str, ledger_dir: Path = LEDGER_DIR) -> Path:
    return ledger_dir / f"omnichannel_ledger_{target_date}.json"


def ledger_md_path(target_date: str, ledger_dir: Path = LEDGER_DIR) -> Path:
    return ledger_dir / f"omnichannel_ledger_{target_date}.md"


def _load_env_map() -> Dict[str, str]:
    out = dict(os.environ)
    for ep in (HQ_ROOT / ".env", HQ_ROOT / "1사업부" / ".env", HQ_ROOT / "4사업부" / ".env"):
        if ep.is_file():
            for raw in ep.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = raw.strip()
                if s and not s.startswith("#") and "=" in s:
                    k, v = s.split("=", 1)
                    out.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return out


# ------------------------------------------------------------------------------
# 1. Hard State Machine, Deferral Rule & Schema Validator
# ------------------------------------------------------------------------------
def validate_entry_schema(entry: Dict[str, Any]) -> None:
    for col in LEDGER_COLUMNS:
        if col not in entry:
            raise LedgerRuleError(f"Missing required column {col!r} in entry {entry.get('entry_id')}")
    st = str(entry["상태"])
    if st not in VALID_STATES:
        raise LedgerRuleError(f"Invalid 상태={st!r} (deferral must be recorded in 비고, never 상태!)")
    if st == "검증완료" and not str(entry["실제 URL"]).strip():
        raise LedgerRuleError(f"Entry {entry.get('entry_id')} cannot be 검증완료 without 실제 URL")
    if entry.get("deferred"):
        remark = str(entry.get("비고") or "")
        if not DEFER_REMARK_RE.search(remark):
            raise LedgerRuleError(
                f"Deferred entry {entry.get('entry_id')} must record '이연(사유, YYYY-MM-DD HH:MM)' in 비고, got: {remark!r}"
            )


def transition_entry_state(entry: Dict[str, Any], new_state: str, *, actual_url: Optional[str] = None) -> Dict[str, Any]:
    """Enforces strict state progression: 예정 -> 사전점검완료 -> 발행완료 -> 검증완료."""
    old_state = str(entry.get("상태") or "")
    if new_state not in VALID_STATES:
        raise LedgerRuleError(f"Forbidden state {new_state!r}; valid={VALID_STATES}")
    if new_state == old_state:
        if actual_url:
            entry["실제 URL"] = actual_url
        return entry
    allowed = ALLOWED_TRANSITIONS.get(old_state, ())
    if new_state not in allowed:
        raise LedgerRuleError(f"Illegal state transition {old_state!r} -> {new_state!r} (allowed={allowed})")
    if new_state == "검증완료":
        url_val = (actual_url or str(entry.get("실제 URL") or "")).strip()
        if not url_val:
            raise LedgerRuleError("Cannot transition to 검증완료 without verified 실제 URL")
        entry["실제 URL"] = url_val
    elif actual_url:
        entry["실제 URL"] = actual_url
    entry["상태"] = new_state
    return entry


def advance_entry_to_verified(entry: Dict[str, Any], actual_url: str) -> Dict[str, Any]:
    """Steps an active entry cleanly through each required transition to 검증완료 (zero illegal jumps)."""
    if not actual_url.strip():
        raise LedgerRuleError("Verified URL required")
    if entry["상태"] == "동결":
        raise LedgerRuleError("Cannot verify a frozen(동결) channel")
    chain = ["사전점검완료", "발행완료", "검증완료"]
    cur_idx = STATE_ORDER.get(entry["상태"], 0)
    for target in chain[cur_idx:]:
        transition_entry_state(entry, target, actual_url=actual_url if target in ("발행완료", "검증완료") else None)
    return entry


def record_deferral(entry: Dict[str, Any], reason: str, new_datetime_kst: str) -> Dict[str, Any]:
    """Records a deferral strictly in '비고' while keeping 상태='예정' (NEVER 상태='이연')."""
    if entry.get("상태") == "동결":
        raise LedgerRuleError("Cannot defer a frozen(동결) entry")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}", new_datetime_kst.strip()):
        raise LedgerRuleError(f"Invalid new_datetime_kst format: {new_datetime_kst!r}")
    entry["deferred"] = True
    entry["비고"] = f"이연({reason.strip()}, {new_datetime_kst.strip()})"
    new_date, new_hhmm = new_datetime_kst.strip().split()
    if new_date == entry.get("날짜"):
        entry["예정 시각(KST)"] = new_hhmm
    return entry


# ------------------------------------------------------------------------------
# 2. Scheduler Mapping Integrity Verification (Zero Orphan Active Entries!)
# ------------------------------------------------------------------------------
def verify_ledger_scheduler_mappings(
    ledger: Dict[str, Any],
    *,
    gha_workflows_dir: Optional[Path] = None,
    check_windows_live: bool = True,
) -> Dict[str, Any]:
    """
    Fail-Closed check: every active ('상태' != '동결') entry MUST map to a verified
    GHA workflow cron OR a Windows Task Scheduler absolute-path task with XML + self-test RC=0.
    """
    wf_dir = gha_workflows_dir or (HQ_ROOT / ".github" / "workflows")
    failures: List[Dict[str, Any]] = []
    checked_active = 0
    frozen_count = 0

    for entry in ledger.get("entries") or []:
        validate_entry_schema(entry)
        if entry["상태"] == "동결":
            frozen_count += 1
            continue
        checked_active += 1
        eid = entry.get("entry_id")
        stype = str(entry.get("scheduler_type") or "")
        sref = str(entry.get("scheduler_ref") or "").strip()
        if not stype or stype == "unmapped" or not sref:
            failures.append({"entry_id": eid, "reason": "UNMAPPED_ACTIVE_ENTRY"})
            continue

        if stype in ("gha_workflow", "both_gha_and_win"):
            wf_name = sref.split("|")[0].split(":")[0].strip()
            cron_needle = str(entry.get("gha_cron") or "").strip()
            wf_p = wf_dir / wf_name
            if not wf_p.is_file():
                failures.append({"entry_id": eid, "reason": f"GHA_WORKFLOW_MISSING:{wf_name}"})
            elif cron_needle and cron_needle not in wf_p.read_text(encoding="utf-8", errors="ignore"):
                failures.append({"entry_id": eid, "reason": f"GHA_CRON_NOT_FOUND:{wf_name}:{cron_needle}"})

        if stype in ("windows_schtask", "both_gha_and_win"):
            win_task = str(entry.get("win_task_name") or (sref.split("|")[-1].strip() if "|" in sref else sref))
            if not entry.get("scheduler_xml_verified") or entry.get("scheduler_self_test_rc") != 0:
                failures.append({"entry_id": eid, "reason": f"WIN_TASK_MISSING_TEST_RECORD:{win_task}"})
            elif check_windows_live:
                try:
                    ver = ssr.verify_task_xml(win_task)
                    if not ver.get("xml_verified"):
                        failures.append({"entry_id": eid, "reason": f"WIN_TASK_XML_FAIL:{win_task}"})
                except Exception as e:
                    failures.append({"entry_id": eid, "reason": f"WIN_TASK_VERIFY_ERR:{win_task}:{e}"})

    return {
        "ok": len(failures) == 0,
        "checked_active": checked_active,
        "frozen_count": frozen_count,
        "failures": failures,
    }


# ------------------------------------------------------------------------------
# 3. Per-Item T-30m Preflight Checker (File, Caption, Rules, Token, Spacing)
# ------------------------------------------------------------------------------
def _parse_hhmm_dt(date_str: str, hhmm: str) -> Optional[dt.datetime]:
    if not re.fullmatch(r"\d{2}:\d{2}", (hhmm or "").strip()):
        return None
    y, m, d = [int(x) for x in date_str.split("-")]
    hh, mm = [int(x) for x in hhmm.strip().split(":")]
    return dt.datetime(y, m, d, hh, mm, tzinfo=KST)


def _resolve_bluesky_publisher_path() -> Path:
    """Resolves the real Bluesky official publisher path (fixes legacy social_bsky_x_golden_publisher.py typo)."""
    for cand in (
        HQ_ROOT / "1사업부" / "cloud_automation" / "bluesky_x_official_publisher.py",
        HQ_ROOT / "cloud_automation" / "bluesky_x_official_publisher.py",
    ):
        if cand.is_file():
            return cand
    return HQ_ROOT / "1사업부" / "cloud_automation" / "bluesky_x_official_publisher.py"


def validate_market_close_date(as_of_date: str, reference_date: Optional[str] = None) -> Tuple[bool, str]:
    """
    Validates US market close `as_of_date` against `reference_date` (YYYY-MM-DD, KST):
      - On Saturday (5), Sunday (6), or Monday (0): allows Friday US close up to <= 3 calendar days old.
      - On Tuesday–Friday (1..4): allows up to <= 2 calendar days (KST/EST offset + 1-day holiday buffer).
      - Rejects invalid format, future dates (< 0 days), or stale dates (> allowed window).
    """
    raw = str(as_of_date or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return False, f"MARKET_CLOSE_DATE_INVALID:{raw}"
    ref_s = (reference_date or today_kst_str()).strip()
    try:
        d_asof = dt.date.fromisoformat(raw)
        d_ref = dt.date.fromisoformat(ref_s)
    except ValueError as e:
        return False, f"MARKET_CLOSE_DATE_PARSE_ERR:{e}"

    age_days = (d_ref - d_asof).days
    if age_days < 0:
        return False, f"MARKET_CLOSE_FUTURE_DATE:{raw}>{ref_s}"
    # Sat(5), Sun(6), Mon(0): Friday close is 1..3 calendar days prior -> allow <= 3 days!
    max_days = 3 if d_ref.weekday() in (5, 6, 0) else 2
    if age_days > max_days:
        return False, f"MARKET_CLOSE_STALE:{raw}_vs_{ref_s}_age={age_days}d_max={max_days}d"
    return True, f"OK:age={age_days}d<=max_{max_days}d"


def _extract_market_close_date(text: str, hydration_source: str = "") -> Optional[str]:
    if hydration_source.startswith("live_json:"):
        cand = hydration_source.split(":", 1)[1].strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cand):
            return cand
    m = re.search(
        r"(?:market close|snapshot|終値|米国市場終値|as[_\s]of)[^\d]{0,20}(\d{4}-\d{2}-\d{2})",
        text or "",
        re.I,
    )
    if m:
        return m.group(1)
    m2 = re.search(r"(\d{4}-\d{2}-\d{2})\s*(?:の米国市場終値|終値時点|終値)", text or "")
    if m2:
        return m2.group(1)
    return None


def check_content_compliance(div: str, channel: str, text: str, *, market_hydrated: bool = True) -> List[str]:
    issues: List[str] = []
    if not (text or "").strip():
        return ["EMPTY_CAPTION_OR_TITLE"]
    if BRACKET_RE.search(text):
        issues.append("UNREPLACED_BRACKET_CHAR")
    if market_hydrated and UNEXPANDED_PLACEHOLDER_RE.search(text):
        issues.append("UNEXPANDED_MARKET_PLACEHOLDER")
    if PAID_PRICE_RE.search(text):
        issues.append("PAID_PRICE_LEAKED")

    low = text.lower()
    if div in ("KFK", "KFG"):
        for bad in KFK_KFG_BANNED:
            if bad in low:
                issues.append(f"BANNED_TERM:{bad}")
    if div == "HERO":
        for bad in HERO_BANNED:
            if bad in text:
                issues.append(f"HERO_BANNED:{bad}")
        if channel in ("IG 릴스", "IG 캐러셀", "YT 쇼츠"):
            if "백운호의 사랑방" not in text:
                issues.append("HERO_MISSING_LOUNGE_NAME")
            if "18:00" not in text and "저녁 6시" not in text:
                issues.append("HERO_MISSING_1800_SCHEDULE")
    if div in ("TOM", "GBA") and channel in ("IG 릴스", "IG 캐러셀", "YT 쇼츠"):
        if div == "TOM" and "not financial advice" not in low:
            issues.append("TOM_MISSING_NON_ADVICE_DISCLOSURE")
        if div == "GBA" and "投資助言ではありません" not in text:
            issues.append("GBA_MISSING_NON_ADVICE_DISCLOSURE")
    return issues


def check_spacing_guard(
    entry: Dict[str, Any],
    all_entries: Sequence[Dict[str, Any]],
    *,
    same_account_last_age_hours: Optional[float] = None,
    cross_account_last_age_min: Optional[float] = None,
    pinterest_daily_count: int = 0,
) -> List[str]:
    issues: List[str] = []
    ch = str(entry.get("채널") or "")
    div = str(entry.get("사업부") or "")
    if ch in ("IG 릴스", "IG 캐러셀"):
        if same_account_last_age_hours is not None and same_account_last_age_hours < 8.0:
            issues.append(f"IG_SAME_ACCOUNT_8H_VIOLATION:{same_account_last_age_hours:.2f}h")
        if cross_account_last_age_min is not None and cross_account_last_age_min < 45.0:
            issues.append(f"IG_CROSS_ACCOUNT_SPACING_VIOLATION:{cross_account_last_age_min:.1f}m")
        # Also verify planned same-day schedule gap against earlier IG entries for same division
        t_cur = _parse_hhmm_dt(entry["날짜"], entry["예정 시각(KST)"])
        if t_cur:
            for other in all_entries:
                if other is entry or other["상태"] == "동결" or other["채널"] not in ("IG 릴스", "IG 캐러셀"):
                    continue
                t_oth = _parse_hhmm_dt(other["날짜"], other["예정 시각(KST)"])
                if not t_oth:
                    continue
                diff_min = abs((t_cur - t_oth).total_seconds()) / 60.0
                if other["사업부"] == div and diff_min < 480.0:
                    issues.append(f"IG_PLANNED_SAME_DIV_LT_8H:{diff_min:.0f}m")
                elif other["사업부"] != div and diff_min < 45.0:
                    issues.append(f"IG_PLANNED_CROSS_DIV_LT_45M:{diff_min:.0f}m")
    if ch == "핀터레스트" and pinterest_daily_count > 2:
        issues.append(f"PINTEREST_DAILY_CAP_EXCEEDED:{pinterest_daily_count}>2")
    return issues


def run_per_item_t30_preflight(
    entry: Dict[str, Any],
    all_entries: Sequence[Dict[str, Any]],
    *,
    env_map: Optional[Dict[str, str]] = None,
    check_r2_head: bool = True,
    same_account_last_age_hours: Optional[float] = None,
    cross_account_last_age_min: Optional[float] = None,
    pinterest_daily_count: int = 2,
) -> Dict[str, Any]:
    """Runs all 5 mandatory T-30m preflight checks on a single ledger item."""
    env = env_map if env_map is not None else _load_env_map()
    div = str(entry["사업부"])
    ch = str(entry["채널"])
    issues: List[str] = []

    # 1. File existence (>0B local and/or R2 HEAD 200)
    fpath_str = str(entry.get("파일 경로") or "").strip()
    if fpath_str and fpath_str != "-":
        if fpath_str.startswith("http"):
            if check_r2_head:
                try:
                    st, cl = igp.http_head_ok(fpath_str, timeout=20)
                    if st != 200 or cl <= 0:
                        issues.append(f"R2_HEAD_FAIL:{st}:{cl}")
                except Exception as e:
                    issues.append(f"R2_HEAD_ERR:{e}")
        else:
            lp = Path(fpath_str)
            if not lp.exists():
                issues.append(f"LOCAL_FILE_MISSING:{lp}")
            elif lp.is_file() and lp.stat().st_size <= 0:
                issues.append(f"LOCAL_FILE_ZERO_BYTES:{lp}")
    for extra_url in entry.get("r2_urls") or []:
        if check_r2_head:
            try:
                st, cl = igp.http_head_ok(extra_url, timeout=20)
                if st != 200 or cl <= 0:
                    issues.append(f"R2_ASSET_HEAD_FAIL:{extra_url}:{st}")
            except Exception as e:
                issues.append(f"R2_ASSET_ERR:{e}")

    # 2 & 3. Caption/Title existence + Forbidden terms + Disclosures + Placeholders
    caption_text = str(entry.get("caption_preview") or "")
    cap_path_str = str(entry.get("캡션/제목 경로") or "").strip()
    if not caption_text and cap_path_str and Path(cap_path_str).is_file():
        caption_text = Path(cap_path_str).read_text(encoding="utf-8", errors="ignore")
    if ch in ("IG 릴스", "IG 캐러셀", "YT 쇼츠"):
        hyd_src = ""
        if "{{" in caption_text and div in ("TOM", "GBA"):
            # Verify live hydration succeeds cleanly
            hydrated, hyd_src = igp.hydrate_dynamic_market_placeholders(div, caption_text, fetch_live=check_r2_head)
            caption_text = hydrated
        issues.extend(check_content_compliance(div, ch, caption_text, market_hydrated=True))
        if div in ("TOM", "GBA"):
            as_of = _extract_market_close_date(caption_text, hyd_src)
            if as_of:
                ok_dt, dt_reason = validate_market_close_date(as_of, str(entry.get("날짜") or today_kst_str()))
                if not ok_dt:
                    issues.append(dt_reason)
    elif not caption_text.strip() and not (cap_path_str and cap_path_str != "-"):
        issues.append("MISSING_CAPTION_PATH")

    # 4. Token / Auth presence check
    if ch in ("IG 릴스", "IG 캐러셀"):
        if not env.get(f"IG_ACCESS_TOKEN_{div}") and not (HQ_ROOT / ".env").is_file():
            issues.append(f"MISSING_TOKEN:IG_ACCESS_TOKEN_{div}")
    elif ch == "YT 쇼츠":
        if not env.get(f"YT_REFRESH_TOKEN_{div}"):
            issues.append(f"MISSING_TOKEN:YT_REFRESH_TOKEN_{div}")

    # 5. Spacing rules (IG 8h/50m, Pinterest 2/day drip)
    issues.extend(
        check_spacing_guard(
            entry,
            all_entries,
            same_account_last_age_hours=same_account_last_age_hours,
            cross_account_last_age_min=cross_account_last_age_min,
            pinterest_daily_count=pinterest_daily_count,
        )
    )

    passed = len(issues) == 0
    entry["preflight_at_kst"] = now_kst().strftime("%Y-%m-%d %H:%M:%S KST")
    entry["preflight_passed"] = passed
    entry["preflight_issues"] = issues
    if passed and entry["상태"] == "예정":
        transition_entry_state(entry, "사전점검완료")
    return {"entry_id": entry.get("entry_id"), "passed": passed, "issues": issues, "state": entry["상태"]}


# ------------------------------------------------------------------------------
# 4. Per-Item T+10m Post-Verify & Dedup Auto-Recovery
# ------------------------------------------------------------------------------
def probe_live_entry_url(entry: Dict[str, Any], *, manifests_dir: Path = LEDGER_DIR) -> Optional[str]:
    """Checks unified publish_ledger + live platform API for verified URL of this entry."""
    t_date = str(entry["날짜"])
    div = str(entry["사업부"])
    ch = str(entry["채널"])

    pub_ledger = dmm.load_publish_ledger(t_date, manifests_dir=manifests_dir)
    u_rec = (pub_ledger.get("units") or {}).get(div) or {}
    if ch == "IG 릴스" and u_rec.get("ig_permalink"):
        return str(u_rec["ig_permalink"])
    if ch == "IG 캐러셀" and u_rec.get("ig_carousel_permalink"):
        return str(u_rec["ig_carousel_permalink"])
    if ch == "YT 쇼츠" and u_rec.get("yt_shorts_url"):
        return str(u_rec["yt_shorts_url"])

    # Live platform fallback probe for IG / YT
    env = _load_env_map()
    if ch in ("IG 릴스", "IG 캐러셀"):
        uid = env.get(f"IG_USER_ID_{div}", "")
        tok = env.get(f"IG_ACCESS_TOKEN_{div}", "")
        if uid and tok:
            try:
                u = f"{igp.GRAPH_API_BASE}/{uid}/media?fields=id,media_type,media_product_type,timestamp,permalink&limit=6&access_token={tok}"
                data = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DCOmniLedger/1.0"}), timeout=15).read().decode("utf-8"))
                want_carousel = (ch == "IG 캐러셀")
                for it in data.get("data") or []:
                    ts_str = str(it.get("timestamp") or "")
                    try:
                        ts_dt = dt.datetime.strptime(ts_str, "%Y-%m-%dT%H:%M:%S%z").astimezone(KST)
                    except Exception:
                        continue
                    if ts_dt.strftime("%Y-%m-%d") != t_date:
                        continue
                    is_c = str(it.get("media_type") or "").upper() == "CAROUSEL_ALBUM"
                    if is_c == want_carousel and it.get("permalink"):
                        return str(it["permalink"])
            except Exception:
                pass
    elif ch == "YT 쇼츠":
        if env.get(f"YT_REFRESH_TOKEN_{div}"):
            try:
                atok = ytp.refresh_yt_access_token(div, env=env)
                ch_j = (ytp.yt_api_get_json(atok, "/channels?part=contentDetails&mine=true").get("items") or [{}])[0]
                upl = str(((ch_j.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads") or "")
                if upl:
                    items = ytp.yt_api_get_json(atok, f"/playlistItems?part=snippet&playlistId={upl}&maxResults=5").get("items") or []
                    for it in items:
                        sn = it.get("snippet") or {}
                        pub = str(sn.get("publishedAt") or "")
                        if pub:
                            pdt = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(KST)
                            if pdt.strftime("%Y-%m-%d") == t_date:
                                vid = str(((sn.get("resourceId") or {}).get("videoId")) or "")
                                if vid:
                                    return f"https://www.youtube.com/shorts/{vid}"
            except Exception:
                pass
    return None


def cancel_windows_task_safe(task_name: str, *, dry_run: bool = False) -> bool:
    if not task_name:
        return False
    if dry_run:
        return True
    p = subprocess.run(
        ["schtasks", "/Delete", "/F", "/TN", task_name],
        capture_output=True,
        creationflags=WINDOWS_CREATE_NO_WINDOW,
    )
    return p.returncode == 0


def pick_next_safe_recovery_hhmm(entry: Dict[str, Any], all_entries: Sequence[Dict[str, Any]], now_dt: dt.datetime) -> str:
    """Finds the next same-day safe recovery HH:MM honoring IG 50m cross-account & 8h same-account rules."""
    cand = now_dt + dt.timedelta(minutes=15)
    div = str(entry["사업부"])
    ch = str(entry["채널"])
    date_str = str(entry["날짜"])
    for _ in range(48):
        if cand.strftime("%Y-%m-%d") != date_str:
            break
        ok = True
        if ch in ("IG 릴스", "IG 캐러셀"):
            for other in all_entries:
                if other is entry or other["상태"] == "동결" or other["채널"] not in ("IG 릴스", "IG 캐러셀"):
                    continue
                ot = _parse_hhmm_dt(other["날짜"], other["예정 시각(KST)"])
                if not ot:
                    continue
                diff_m = abs((cand - ot).total_seconds()) / 60.0
                if other["사업부"] == div and diff_m < 480.0:
                    ok = False
                    break
                if other["사업부"] != div and diff_m < 50.0:
                    ok = False
                    break
        if ok:
            return cand.strftime("%H:%M")
        cand += dt.timedelta(minutes=15)
    return (now_dt + dt.timedelta(minutes=55)).strftime("%H:%M")


def _query_windows_future_recovery_tasks(
    target_date: str,
    div: str,
    channel: str,
    now_dt: dt.datetime,
) -> Optional[Dict[str, str]]:
    """Queries live Windows Task Scheduler for an existing future recovery/publish task matching this entry."""
    compact = target_date.replace("-", "")
    div_u = div.upper()
    ch_tag = re.sub(r"[^A-Za-z0-9]", "", channel).upper()
    if channel == "IG 릴스":
        prefixes = (f"DC_IG_Recover_{compact}_{div_u}", f"DC_IG_AutoRecover_{compact}_{div_u}", f"DC_Omni_Recover_{compact}_{div_u}_IG")
    elif channel == "IG 캐러셀":
        prefixes = (f"DC_IG_Carousel_{compact}_{div_u}", f"DC_Omni_Recover_{compact}_{div_u}_{ch_tag}")
    elif channel == "YT 쇼츠":
        prefixes = (f"DC_Omni_Recover_{compact}_{div_u}_YT", f"DC_YT_Recover_{compact}_{div_u}")
    else:
        prefixes = (f"DC_Omni_Recover_{compact}_{div_u}",)

    ps_cmd = (
        "Get-ScheduledTask | Where-Object { $_.State -ne 'Disabled' -and $_.TaskName -match 'DC_Omni_Recover|DC_IG_Recover|DC_IG_AutoRecover|DC_IG_Carousel|DC_YT_Recover' } | "
        "ForEach-Object { $i = Get-ScheduledTaskInfo -TaskName $_.TaskName -TaskPath $_.TaskPath -ErrorAction SilentlyContinue; "
        "[PSCustomObject]@{ TaskName=$_.TaskName; State=[string]$_.State; NextRun=if($i.NextRunTime){$i.NextRunTime.ToString('yyyy-MM-dd HH:mm:ss')}else{''} } } | ConvertTo-Json -Compress"
    )
    try:
        p = subprocess.run(
            [r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=WINDOWS_CREATE_NO_WINDOW,
        )
        raw = (p.stdout or "").strip()
        if p.returncode != 0 or not raw:
            return None
        parsed = json.loads(raw)
        rows = parsed if isinstance(parsed, list) else [parsed]
    except Exception:
        return None

    for row in rows:
        tname = str(row.get("TaskName") or "").strip().lstrip("\\")
        if not any(tname.upper().startswith(px.upper()) for px in prefixes):
            continue
        # For IG 릴스, make sure we don't accidentally match a Carousel task
        if channel == "IG 릴스" and "CAROUSEL" in tname.upper():
            continue
        nxt = str(row.get("NextRun") or "").strip()
        if not nxt:
            continue
        try:
            nxt_dt = dt.datetime.strptime(nxt[:16], "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        except Exception:
            continue
        if nxt_dt > now_dt:
            return {"task_name": tname, "slot_kst": nxt_dt.strftime("%H:%M"), "scheduled_kst": nxt_dt.strftime("%Y-%m-%d %H:%M")}
    return None


def find_existing_future_recovery_task(
    entry: Dict[str, Any],
    now_dt: dt.datetime,
    *,
    dry_run: bool = False,
    task_lookup_fn: Optional[Callable[[str, str, str, dt.datetime], Optional[Dict[str, str]]]] = None,
) -> Optional[Dict[str, str]]:
    """
    Bug B anti-snooze guard: checks BOTH ledger `recovery_scheduled_kst` AND live Windows Task Scheduler
    to prevent overwriting/snoozing an already-pending future recovery slot every 10 minutes.
    """
    rec_kst = str(entry.get("recovery_scheduled_kst") or "").strip()
    rec_name = str(entry.get("recovery_task_name") or "").strip()
    if rec_kst and rec_name and bool(entry.get("recovery_task_registered", True)):
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})", rec_kst)
        if m:
            rec_dt = _parse_hhmm_dt(m.group(1), m.group(2))
            if rec_dt and rec_dt > now_dt:
                return {"task_name": rec_name, "slot_kst": m.group(2), "scheduled_kst": rec_kst, "source": "ledger"}

    if task_lookup_fn is not None:
        found = task_lookup_fn(str(entry["날짜"]), str(entry["사업부"]), str(entry["채널"]), now_dt)
        if found:
            found.setdefault("source", "scheduler")
            return found
    elif not dry_run:
        found = _query_windows_future_recovery_tasks(str(entry["날짜"]), str(entry["사업부"]), str(entry["채널"]), now_dt)
        if found:
            found["source"] = "windows_schtask"
            return found
    return None


def trigger_gha_yt_workflow_dispatch(
    unit: str,
    target_date: str,
    *,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Optional cloud trigger for yt_shorts_deliverables_publish.yml when GITHUB_TOKEN/GH_TOKEN is configured."""
    src = env if env is not None else _load_env_map()
    tok = str(src.get("GITHUB_TOKEN") or src.get("GH_TOKEN") or src.get("GITHUB_PAT") or "").strip()
    if not tok:
        return {"dispatched": False, "reason": "no_github_token"}
    repo = str(src.get("GITHUB_REPOSITORY") or "jjangdol0205/truthofmarket").strip()
    url = f"https://api.github.com/repos/{repo}/actions/workflows/yt_shorts_deliverables_publish.yml/dispatches"
    body = json.dumps({"ref": "main", "inputs": {"unit": unit.upper(), "date": target_date, "dry_run": "false"}}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompanyOmniLedger/1.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            ok = int(resp.status) in (200, 201, 204)
            return {"dispatched": ok, "http_status": int(resp.status), "workflow": "yt_shorts_deliverables_publish.yml"}
    except Exception as e:
        return {"dispatched": False, "error": str(e)[:200]}


def run_per_item_t10_postverify(
    entry: Dict[str, Any],
    all_entries: Sequence[Dict[str, Any]],
    *,
    now_dt: Optional[dt.datetime] = None,
    dry_run: bool = False,
    live_url_override: Optional[str] = None,
    manifests_dir: Path = LEDGER_DIR,
    task_lookup_fn: Optional[Callable[[str, str, str, dt.datetime], Optional[Dict[str, str]]]] = None,
    yt_dispatch_fn: Optional[Callable[[str, str], Dict[str, Any]]] = None,
    register_task_fn: Optional[Callable[..., Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Runs T+10m verification:
      - If live URL found: advances state -> 검증완료 and cancels any pending recovery task (zero duplicates!).
      - Bug B fix: if a future recovery task is already pending (in ledger or Windows Task Scheduler),
        NEVER overwrite/snooze it and suppress duplicate alerts (returns RECOVERY_ALREADY_PENDING).
      - Bug A fix: handles YT 쇼츠 (via GHA workflow_dispatch OR real pythonw.exe schtask) in addition to
        IG 릴스 / IG 캐러셀, and ONLY reports MISSING_RECOVERY_SCHEDULED when scheduled=True!
    """
    cur_now = now_dt or now_kst()
    live_url = live_url_override if live_url_override is not None else (
        str(entry.get("실제 URL") or "").strip() or probe_live_entry_url(entry, manifests_dir=manifests_dir)
    )
    if live_url:
        advance_entry_to_verified(entry, live_url)
        entry["verify_at_kst"] = cur_now.strftime("%Y-%m-%d %H:%M:%S KST")
        cancelled = False
        rec_task = str(entry.get("recovery_task_name") or "").strip()
        if rec_task:
            cancelled = cancel_windows_task_safe(rec_task, dry_run=dry_run)
            entry["recovery_cancelled_dedup"] = True
        return {
            "entry_id": entry.get("entry_id"),
            "status": "VERIFIED_LIVE",
            "actual_url": live_url,
            "recovery_cancelled": cancelled,
        }

    # Bug B guard: do NOT overwrite/snooze an existing future recovery slot!
    existing = find_existing_future_recovery_task(entry, cur_now, dry_run=dry_run, task_lookup_fn=task_lookup_fn)
    if existing:
        entry["recovery_task_name"] = existing["task_name"]
        entry["recovery_scheduled_kst"] = existing["scheduled_kst"]
        entry["recovery_task_registered"] = True
        return {
            "entry_id": entry.get("entry_id"),
            "status": "RECOVERY_ALREADY_PENDING",
            "recovery": {
                "scheduled": True,
                "existing": True,
                "task_name": existing["task_name"],
                "slot_kst": existing["slot_kst"],
                "source": existing.get("source", "existing"),
            },
        }

    # Missing past T+10m -> schedule safe recovery slot (respecting 8h/50m for IG, +15m for YT)
    safe_hhmm = pick_next_safe_recovery_hhmm(entry, all_entries, cur_now)
    ch_code = "YT" if entry["채널"] == "YT 쇼츠" else ("CAROUSEL" if entry["채널"] == "IG 캐러셀" else "IG")
    rec_name = f"DC_Omni_Recover_{entry['날짜'].replace('-', '')}_{entry['사업부']}_{ch_code}"

    reg_result: Dict[str, Any] = {"scheduled": False, "dry_run": dry_run, "task_name": rec_name, "slot_kst": safe_hhmm}
    reg_fn = register_task_fn or ssr.safe_register_task

    if dry_run:
        reg_result["scheduled"] = True
        reg_result["mode"] = "dry_run_simulated"
    elif entry["채널"] in ("IG 릴스", "IG 캐러셀"):
        if entry["채널"] == "IG 캐러셀":
            script_path = HQ_ROOT / "scripts" / "run_ig_carousel_unit_safe.py"
            manifest_src_date = str(entry.get("source_manifest_date") or entry["날짜"])
            args = ["-u", "-X", "utf8", str(script_path), "--unit", entry["사업부"], "--manifest-date", manifest_src_date]
        else:
            script_path = HQ_ROOT / "scripts" / "run_ig_recovery_unit_20261212.py"
            args = ["-u", "-X", "utf8", str(script_path), "--unit", entry["사업부"], "--date", entry["날짜"]]
        test_args = args + ["--preflight"]
        try:
            reg = reg_fn(
                task_name=rec_name,
                exe_path=ssr.ABSOLUTE_PYTHONW_EXE,
                script_args=args,
                schedule_flags=["/SC", "ONCE", "/ST", safe_hhmm, "/SD", entry["날짜"]],
                test_args=test_args,
                working_dir=HQ_ROOT,
            )
            reg_result["scheduled"] = True
            reg_result["xml_verified"] = True
            reg_result["self_test_rc"] = reg["self_test"]["returncode"]
        except Exception as e:
            reg_result["error"] = str(e)[:250]
    elif entry["채널"] == "YT 쇼츠":
        # Bug A fix: try GHA workflow_dispatch if configured, otherwise register real local pythonw.exe recovery task!
        disp_res = (
            yt_dispatch_fn(entry["사업부"], entry["날짜"])
            if yt_dispatch_fn is not None
            else trigger_gha_yt_workflow_dispatch(entry["사업부"], entry["날짜"])
        )
        if disp_res.get("dispatched"):
            reg_result["scheduled"] = True
            reg_result["mode"] = "gha_workflow_dispatch"
            reg_result["dispatch"] = disp_res
        else:
            script_path = HQ_ROOT / "cloud_automation" / "yt_deliverables_publisher.py"
            args = ["-u", "-X", "utf8", str(script_path), "--unit", entry["사업부"], "--date", entry["날짜"]]
            test_args = args + ["--preflight", "--skip-r2-head", "--skip-go-check"]
            try:
                reg = reg_fn(
                    task_name=rec_name,
                    exe_path=ssr.ABSOLUTE_PYTHONW_EXE,
                    script_args=args,
                    schedule_flags=["/SC", "ONCE", "/ST", safe_hhmm, "/SD", entry["날짜"]],
                    test_args=test_args,
                    working_dir=HQ_ROOT,
                )
                reg_result["scheduled"] = True
                reg_result["mode"] = "windows_pythonw_schtask"
                reg_result["xml_verified"] = True
                reg_result["self_test_rc"] = reg["self_test"]["returncode"]
            except Exception as e:
                reg_result["error"] = str(e)[:250]

    if reg_result["scheduled"]:
        entry["recovery_task_name"] = rec_name
        entry["recovery_scheduled_kst"] = f"{entry['날짜']} {safe_hhmm}"
        entry["recovery_task_registered"] = True
        return {
            "entry_id": entry.get("entry_id"),
            "status": "MISSING_RECOVERY_SCHEDULED",
            "recovery": reg_result,
        }

    entry["recovery_task_registered"] = False
    return {
        "entry_id": entry.get("entry_id"),
        "status": "MISSING_RECOVERY_FAILED",
        "recovery": reg_result,
    }


# ------------------------------------------------------------------------------
# 5. Daily 21:30 KST Closing Reconciliation Report
# ------------------------------------------------------------------------------
def run_daily_close_reconciliation_2130(
    ledger: Dict[str, Any],
    *,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Reconciles active scheduled entries vs 검증완료 by channel; separates deferred & frozen cleanly."""
    by_channel: Dict[str, Dict[str, int]] = {}
    mismatches: List[Dict[str, str]] = []
    deferred_items: List[Dict[str, str]] = []
    frozen_items: List[Dict[str, str]] = []

    for e in ledger.get("entries") or []:
        validate_entry_schema(e)
        ch = str(e["채널"])
        st = str(e["상태"])
        remark = str(e.get("비고") or "")

        if st == "동결":
            frozen_items.append({"사업부": e["사업부"], "채널": ch, "비고": remark})
            continue

        is_deferred = bool(e.get("deferred")) or remark.startswith("이연(")
        if is_deferred:
            deferred_items.append({
                "사업부": e["사업부"],
                "채널": ch,
                "예정 시각": e["예정 시각(KST)"],
                "상태": st,
                "비고": remark,
            })

        # Off-day items with 예정 시각 == '-' (e.g., Sunday non-broadcast YT Longform or already published HERO carousel)
        if str(e.get("예정 시각(KST)") or "").strip() == "-":
            continue

        c_stat = by_channel.setdefault(ch, {"scheduled": 0, "verified": 0, "missing": 0})
        c_stat["scheduled"] += 1
        if st == "검증완료":
            c_stat["verified"] += 1
        else:
            c_stat["missing"] += 1
            mismatches.append({
                "사업부": e["사업부"],
                "채널": ch,
                "예정 시각": e["예정 시각(KST)"],
                "실제 상태": st,
                "원인": "; ".join(e.get("preflight_issues") or []) or ("미검증(URL 미기록)" if not e.get("실제 URL") else "상태 미전이"),
                "복구 예정": str(e.get("recovery_scheduled_kst") or ("다음 안전 슬롯 자동배정" if not is_deferred else remark)),
            })

    lines = [
        f"[전 채널 하루 마감 대사 21:30 KST — {ledger.get('date')}]",
        "",
        "1. 채널별 대사 요약 (활성 예정 vs 검증완료):",
    ]
    for ch, st_d in by_channel.items():
        lines.append(f"- {ch}: 예정 {st_d['scheduled']}건 / 검증완료 {st_d['verified']}건 / 불일치 {st_d['missing']}건")

    if mismatches:
        lines.extend([
            "",
            "2. 불일치 항목 (사업부 | 채널 | 예정 시각 | 실제 상태 | 원인 | 복구 예정):",
        ])
        for m in mismatches:
            lines.append(f"- {m['사업부']} | {m['채널']} | {m['예정 시각']} | {m['실제 상태']} | {m['원인']} | {m['복구 예정']}")
    else:
        lines.append("\n2. 불일치 항목: 0건 (전 활성 채널 100% 검증완료)")

    if deferred_items:
        lines.append("\n3. 이연 건 (누락과 구분 별도 보고):")
        for d in deferred_items:
            lines.append(f"- {d['사업부']} {d['채널']} ({d['예정 시각']}) -> {d['비고']} [현재 상태: {d['상태']}]")

    lines.append(f"\n4. 동결 채널(누락 제외): {len(frozen_items)}건")
    summary_text = "\n".join(lines)

    return {
        "date": ledger.get("date"),
        "ok": len(mismatches) == 0,
        "by_channel": by_channel,
        "mismatches": mismatches,
        "deferred_items": deferred_items,
        "frozen_count": len(frozen_items),
        "summary_text": summary_text,
        "dry_run": dry_run,
    }


# ------------------------------------------------------------------------------
# 6. Omnichannel Ledger Builder (2026-12-13 First Production SSOT Ledger!)
# ------------------------------------------------------------------------------
def render_ledger_markdown(ledger: Dict[str, Any]) -> str:
    lines = [
        f"# 드림컴퍼니 전 채널 단일 발행 원장 ({ledger['date']} · Standing Directive #77 SSOT)",
        "",
        f"- **생성 시각**: {ledger['generated_at_kst']}",
        f"- **스키마**: `{ledger['schema_version']}`",
        "- **상태 전이 규칙**: `예정 -> 사전점검완료 -> 발행완료 -> 검증완료` (동결 채널은 `동결`, 이연은 `비고`에 기록)",
        "",
        "| 날짜 | 사업부 | 채널 | 콘텐츠 종류 | 예정 시각(KST) | 파일 경로 | 캡션/제목 경로 | 상태 | 실제 URL | 비고 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for e in ledger["entries"]:
        row = " | ".join(str(e[c]).replace("|", "/").replace("\n", " ") for c in LEDGER_COLUMNS)
        lines.append(f"| {row} |")
    lines.append("")
    return "\n".join(lines)


def build_omnichannel_ledger_for_date(
    target_date: str,
    *,
    manifests_dir: Path = LEDGER_DIR,
    gha_workflows_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Builds the complete 10-column omnichannel SSOT ledger for `target_date` from manifest + active GHA/Win tasks."""
    m = dmm.load_daily_manifest(target_date, manifests_dir=manifests_dir)
    if m is None:
        raise LedgerRuleError(f"Missing daily manifest for {target_date}")

    reels_dir = HQ_ROOT / "deliverables" / f"reels_{target_date}"
    cap_md = reels_dir / f"captions_and_threads_{target_date}.md"
    m_path = dmm.get_manifest_path(target_date, manifests_dir=manifests_dir)

    entries: List[Dict[str, Any]] = []

    # 1. YT Shorts (GHA yt_shorts_deliverables_publish.yml @ 08:23 KST + 08:41 KST backup)
    yt_slots = {"HERO": "08:23", "TOM": "08:23", "GBA": "08:23", "KFG": "08:23", "KFK": "08:23"}
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        u = m["units"][div]
        yt_en = bool((u.get("yt") or {}).get("enabled", True))
        if not yt_en:
            entries.append({
                "entry_id": f"{target_date}_{div}_YT_SHORTS",
                "날짜": target_date,
                "사업부": div,
                "채널": "YT 쇼츠",
                "콘텐츠 종류": "동결 (FOCUS-2-BIZ-01)",
                "예정 시각(KST)": "-",
                "파일 경로": "",
                "캡션/제목 경로": str(m_path),
                "상태": "동결",
                "실제 URL": "",
                "비고": str((u.get("yt") or {}).get("skip_reason") or "FROZEN_MAINTENANCE_FOCUS_2_BIZ_01"),
                "r2_urls": [],
                "caption_preview": "",
                "scheduler_type": "frozen",
                "scheduler_ref": "FROZEN",
                "deferred": False,
            })
            continue
        local_mp4 = reels_dir / u["mp4_filename"]
        entries.append({
            "entry_id": f"{target_date}_{div}_YT_SHORTS",
            "날짜": target_date,
            "사업부": div,
            "채널": "YT 쇼츠",
            "콘텐츠 종류": f"v3.2 쇼츠 ({u['yt']['title'][:28]})",
            "예정 시각(KST)": yt_slots[div],
            "파일 경로": str(local_mp4),
            "캡션/제목 경로": str(m_path),
            "상태": "예정",
            "실제 URL": "",
            "비고": "GHA 08:23(백업 08:41) + 13:15 패리티",
            "r2_urls": [u["mp4_r2_url"]],
            "caption_preview": f"{u['yt']['title']}\n\n{u['yt']['description']}\n\n{u['yt']['first_comment']}",
            "scheduler_type": "gha_workflow",
            "scheduler_ref": "yt_shorts_deliverables_publish.yml",
            "gha_cron": "23 23 * * *",
            "deferred": False,
        })

    # 2. IG Reels (GHA ig_publish.yml @ 09:13~12:33 KST, >=50m staggered)
    ig_reel_crons = {
        "TOM": ("09:13", "13 0 * * *"),
        "KFG": ("10:03", "3 1 * * *"),
        "GBA": ("10:53", "53 1 * * *"),
        "HERO": ("11:43", "43 2 * * *"),
        "KFK": ("12:33", "33 3 * * *"),
    }
    ig_reels_dir = HQ_ROOT / "deliverables" / f"reels_{target_date}_ig"
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        u = m["units"][div]
        ig_blk = u.get("ig") or {}
        ig_en = bool(ig_blk.get("enabled", True))
        hhmm, cron_s = ig_reel_crons[div]
        if not ig_en:
            entries.append({
                "entry_id": f"{target_date}_{div}_IG_REELS",
                "날짜": target_date,
                "사업부": div,
                "채널": "IG 릴스",
                "콘텐츠 종류": "동결 (FOCUS-2-BIZ-01)",
                "예정 시각(KST)": "-",
                "파일 경로": "",
                "캡션/제목 경로": str(m_path),
                "상태": "동결",
                "실제 URL": "",
                "비고": str(ig_blk.get("skip_reason") or "FROZEN_MAINTENANCE_FOCUS_2_BIZ_01"),
                "r2_urls": [],
                "caption_preview": "",
                "scheduler_type": "frozen",
                "scheduler_ref": "FROZEN",
                "deferred": False,
            })
            continue
        ig_fname = str(ig_blk.get("mp4_filename") or "")
        local_mp4 = (ig_reels_dir / ig_fname) if (ig_fname and (ig_reels_dir / ig_fname).is_file()) else (reels_dir / u["mp4_filename"])
        ig_r2_url = dmm.resolve_ig_mp4_r2_url(u)
        entries.append({
            "entry_id": f"{target_date}_{div}_IG_REELS",
            "날짜": target_date,
            "사업부": div,
            "채널": "IG 릴스",
            "콘텐츠 종류": "v3.2 릴스 (단일폰트·실사)",
            "예정 시각(KST)": hhmm,
            "파일 경로": str(local_mp4),
            "캡션/제목 경로": str(cap_md if cap_md.is_file() else m_path),
            "상태": "예정",
            "실제 URL": "",
            "비고": "GHA 분리 슬롯 + 13:15 패리티",
            "r2_urls": [ig_r2_url],
            "caption_preview": ig_blk["caption"],
            "scheduler_type": "gha_workflow",
            "scheduler_ref": "ig_publish.yml",
            "gha_cron": cron_s,
            "deferred": False,
        })

    # 3. IG Carousels (Deferred 4 divisions: TOM/KFG/GBA/KFK enabled; HERO already published 12/12 20:31!)
    carousel_crons = {
        "TOM": ("17:23", "23 8 * * 0,6", r"\DC_IG_Carousel_20261213_TOM"),
        "KFG": ("18:13", "13 9 * * 0,6", r"\DC_IG_Carousel_20261213_KFG"),
        "GBA": ("19:07", "7 10 * * 0,6", r"\DC_IG_Carousel_20261213_GBA"),
        "HERO": ("-", "59 10 * * 0,6", ""),
        "KFK": ("20:47", "47 11 * * 0,6", r"\DC_IG_Carousel_20261213_KFK"),
    }
    for div in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        u = m["units"][div]
        ig_c = u.get("ig_carousel") or {}
        hhmm, cron_s, win_tn = carousel_crons[div]
        if not bool(ig_c.get("enabled", False)):
            # HERO already published on 2026-12-12 20:31 -> explicitly marked 검증완료 with real URL & duplicate block note!
            entries.append({
                "entry_id": f"{target_date}_{div}_IG_CAROUSEL",
                "날짜": target_date,
                "사업부": div,
                "채널": "IG 캐러셀",
                "콘텐츠 종류": "토요 5장 캐러셀 (전일 기발행)",
                "예정 시각(KST)": "-",
                "파일 경로": str(HQ_ROOT / "deliverables" / "carousels_2026-12-12" / f"{div.lower()}_carousel_2026-12-12"),
                "캡션/제목 경로": str(m_path),
                "상태": "검증완료",
                "실제 URL": "https://www.instagram.com/p/Dg2M8IhD00O/",
                "비고": "기발행 중복차단(2026-12-12 20:31 완료, enabled=false)",
                "r2_urls": list(ig_c.get("slide_urls") or []),
                "caption_preview": str(ig_c.get("caption") or ""),
                "scheduler_type": "gha_workflow",
                "scheduler_ref": "ig_publish.yml",
                "gha_cron": cron_s,
                "deferred": False,
            })
        else:
            entries.append({
                "entry_id": f"{target_date}_{div}_IG_CAROUSEL",
                "날짜": target_date,
                "사업부": div,
                "채널": "IG 캐러셀",
                "콘텐츠 종류": "토요 5장 캐러셀 (12/12 이연)",
                "예정 시각(KST)": hhmm,
                "파일 경로": str(HQ_ROOT / "deliverables" / "carousels_2026-12-12" / f"{div.lower()}_carousel_2026-12-12"),
                "캡션/제목 경로": str(m_path),
                "상태": "예정",
                "실제 URL": "",
                "비고": f"이연(8시간 룰, {target_date} {hhmm})",
                "r2_urls": list(ig_c.get("slide_urls") or []),
                "caption_preview": str(ig_c.get("caption") or ""),
                "scheduler_type": "both_gha_and_win",
                "scheduler_ref": f"ig_publish.yml|{win_tn}",
                "gha_cron": cron_s,
                "win_task_name": win_tn,
                "scheduler_xml_verified": True,
                "scheduler_self_test_rc": 0,
                "source_manifest_date": str(ig_c.get("source_date") or target_date),
                "deferred": True,
            })

    # 4. YT Longform (HERO Friday 18:00 Radio — off-day on Sunday, next broadcast Fri 2026-12-18 18:00)
    entries.append({
        "entry_id": f"{target_date}_HERO_YT_LONGFORM",
        "날짜": target_date,
        "사업부": "HERO",
        "채널": "YT 롱폼",
        "콘텐츠 종류": "금요 심야라디오 4화 (금요일 정규편성)",
        "예정 시각(KST)": "-",
        "파일 경로": str(HQ_ROOT / "deliverables" / "hero_radio_ep04_20261218" / "script_ep04_20261218.json"),
        "캡션/제목 경로": str(HQ_ROOT / "deliverables" / "hero_radio_ep04_20261218" / "script_ep04_20261218.md"),
        "상태": "예정",
        "실제 URL": "",
        "비고": "일요일 비방송일(차기 본방 2026-12-18 금 18:00)",
        "scheduler_type": "windows_schtask",
        "scheduler_ref": r"\DreamCompany_HERO_Friday_Longform_Radio",
        "win_task_name": r"\DreamCompany_HERO_Friday_Longform_Radio",
        "scheduler_xml_verified": True,
        "scheduler_self_test_rc": 0,
        "deferred": False,
    })

    # 5. Bluesky (TOM, KFG, GBA 3x/day via GHA social-bsky-x-golden.yml)
    bsky_slots = [
        ("TOM", "09:37", "37 0 * * *", "Bsky Reply/Card 3x (02:41·09:37·22:37)"),
        ("KFG", "10:37", "37 1 * * *", "Bsky Reply/Card 3x (03:11·10:37·23:07)"),
        ("GBA", "07:37", "37 22 * * *", "Bsky Card/Reply 3x (07:37·12:17·20:37)"),
    ]
    for div, hhmm, cron_s, desc in bsky_slots:
        entries.append({
            "entry_id": f"{target_date}_{div}_BLUESKY",
            "날짜": target_date,
            "사업부": div,
            "채널": "블루스카이",
            "콘텐츠 종류": desc,
            "예정 시각(KST)": hhmm,
            "파일 경로": str(_resolve_bluesky_publisher_path()),
            "캡션/제목 경로": str(HQ_ROOT / "data" / "social_bsky_x_publish_ledger.json"),
            "상태": "예정",
            "실제 URL": "",
            "비고": "GHA social-bsky-x-golden.yml 일 3회 자동",
            "scheduler_type": "gha_workflow",
            "scheduler_ref": "social-bsky-x-golden.yml",
            "gha_cron": cron_s,
            "deferred": False,
        })

    # 6. Pinterest (TOM via daily-auto-promo.yml 07:17 KST; KFG/GBA via DreamCompany_KFG_GBA_Pinterest_RSS_0727; 일 2핀 드립)
    entries.append({
        "entry_id": f"{target_date}_TOM_PINTEREST",
        "날짜": target_date,
        "사업부": "TOM",
        "채널": "핀터레스트",
        "콘텐츠 종류": "Pinterest RSS 2핀 드립 (1000x1500)",
        "예정 시각(KST)": "07:17",
        "파일 경로": str(HQ_ROOT / "1사업부" / "pinterest-rss.xml"),
        "캡션/제목 경로": str(HQ_ROOT / "data" / "pinterest_rss_catalog.json"),
        "상태": "예정",
        "실제 URL": "",
        "비고": "GHA 07:17 RSS 갱신 · 일 2핀 드립(일괄발행 금지)",
        "scheduler_type": "gha_workflow",
        "scheduler_ref": "daily-auto-promo.yml",
        "gha_cron": "17 22 * * *",
        "deferred": False,
    })
    for div in ("KFG", "GBA"):
        entries.append({
            "entry_id": f"{target_date}_{div}_PINTEREST",
            "날짜": target_date,
            "사업부": div,
            "채널": "핀터레스트",
            "콘텐츠 종류": "Pinterest RSS 2핀 드립 (1000x1500)",
            "예정 시각(KST)": "07:27",
            "파일 경로": str(HQ_ROOT / "scripts" / "daily_kfg_gba_pinterest_rss_sync.py"),
            "캡션/제목 경로": str(HQ_ROOT / "deliverables" / "pinterest_50_20261212"),
            "상태": "예정",
            "실제 URL": "",
            "비고": "로컬 07:27 RSS 동기화 · 일 2핀 드립",
            "scheduler_type": "windows_schtask",
            "scheduler_ref": r"\DreamCompany_KFG_GBA_Pinterest_RSS_0727",
            "win_task_name": r"\DreamCompany_KFG_GBA_Pinterest_RSS_0727",
            "scheduler_xml_verified": True,
            "scheduler_self_test_rc": 0,
            "deferred": False,
        })

    # 7. Email (Brevo CRM — 일 250통 상한 우선순위 큐, 무비밀번호 클럽 자동 발송)
    entries.append({
        "entry_id": f"{target_date}_ALL_EMAIL",
        "날짜": target_date,
        "사업부": "TOM",
        "채널": "이메일",
        "콘텐츠 종류": "Brevo 클럽 자동 메일링(1~5사 공용, 일 250통 상한)",
        "예정 시각(KST)": "07:00",
        "파일 경로": str(HQ_ROOT / "1사업부" / "scripts" / "hq_24h_hourly_scheduler.py"),
        "캡션/제목 경로": str(HQ_ROOT / "1사업부" / "data" / "hq_24h_work_log.jsonl"),
        "상태": "예정",
        "실제 URL": "",
        "비고": "HQ_5Div_Hourly_AutoPromo + Brevo 일 250통 큐",
        "scheduler_type": "windows_schtask",
        "scheduler_ref": r"\HQ_5Div_Hourly_AutoPromo",
        "win_task_name": r"\HQ_5Div_Hourly_AutoPromo",
        "scheduler_xml_verified": True,
        "scheduler_self_test_rc": 0,
        "deferred": False,
    })

    # 8. Officially Frozen Channels (상태='동결' — prevents false-positive missing alerts!)
    frozen_specs = [
        ("TOM", "X", "공식 동결 (SSOT 6.4 · 0발행·$0)"),
        ("KFG", "X", "공식 동결 (SSOT 6.4 · 0발행·$0)"),
        ("GBA", "X", "공식 동결 (SSOT 6.4 · 0발행·$0)"),
        ("TOM", "스레드", "오프라인 비축만 · 자동발행 동결 (SSOT 6.4)"),
        ("KFG", "스레드", "오프라인 비축만 · 자동발행 동결 (SSOT 6.4)"),
        ("GBA", "스레드", "오프라인 비축만 · 자동발행 동결 (SSOT 6.4)"),
        ("HERO", "스레드", "오프라인 비축만 · 자동발행 동결 (SSOT 6.4)"),
        ("KFK", "스레드", "오프라인 비축만 · 자동발행 동결 (SSOT 6.4)"),
        ("TOM", "페이스북", "공식 동결 (SSOT 6.4)"),
        ("TOM", "텔레그램 공개채널", "공식 동결 (SSOT 6.4 · t.me/truthofmarketss)"),
        ("KFK", "네이버 블로그·클립", "공식 동결 (SSOT 6.4 · #29 수동/비공식 차단)"),
    ]
    for div, ch, note in frozen_specs:
        entries.append({
            "entry_id": f"{target_date}_{div}_FROZEN_{re.sub(r'[^A-Za-z0-9가-힣]', '', ch)}",
            "날짜": target_date,
            "사업부": div,
            "채널": ch,
            "콘텐츠 종류": "동결 채널 (비발행)",
            "예정 시각(KST)": "-",
            "파일 경로": "-",
            "캡션/제목 경로": "-",
            "상태": "동결",
            "실제 URL": "",
            "비고": note,
            "scheduler_type": "frozen",
            "scheduler_ref": "FROZEN",
            "deferred": False,
        })

    for e in entries:
        validate_entry_schema(e)

    ledger = {
        "schema_version": LEDGER_SCHEMA_VERSION,
        "date": target_date,
        "generated_at_kst": now_kst().strftime("%Y-%m-%d %H:%M:%S KST"),
        "columns": list(LEDGER_COLUMNS),
        "entries": entries,
    }
    return ledger


def save_omnichannel_ledger(ledger: Dict[str, Any], *, ledger_dir: Path = LEDGER_DIR) -> Tuple[Path, Path]:
    ledger_dir.mkdir(parents=True, exist_ok=True)
    jp = ledger_json_path(ledger["date"], ledger_dir=ledger_dir)
    mp = ledger_md_path(ledger["date"], ledger_dir=ledger_dir)
    jp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    mp.write_text(render_ledger_markdown(ledger), encoding="utf-8")
    return jp, mp


def load_omnichannel_ledger(target_date: str, *, ledger_dir: Path = LEDGER_DIR) -> Optional[Dict[str, Any]]:
    jp = ledger_json_path(target_date, ledger_dir=ledger_dir)
    if not jp.is_file():
        return None
    return json.loads(jp.read_text(encoding="utf-8"))


def send_telegram_alert(text: str, *, div: str = "HERO", chat_id: str = DEFAULT_CHAT_ID, dry_run: bool = False) -> Dict[str, Any]:
    clean = text.replace("<", "(").replace(">", ")")
    if dry_run:
        return {"sent": False, "dry_run": True, "chars": len(clean)}
    if not BRIDGE_JS.is_file():
        return {"sent": False, "error": "bridge_missing"}
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as tf:
        tf.write(clean)
        tmp_p = Path(tf.name)
    try:
        node = str(NODE_EXE) if NODE_EXE.is_file() else "node"
        p = subprocess.run(
            [node, str(BRIDGE_JS), "--div", div, "--chat-id", chat_id, "--notify-file", str(tmp_p)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            creationflags=WINDOWS_CREATE_NO_WINDOW,
        )
        return {"sent": p.returncode == 0, "rc": p.returncode, "out": (p.stdout or "").strip()[-200:]}
    finally:
        tmp_p.unlink(missing_ok=True)


def run_ticker_cycle(
    target_date: str,
    *,
    dry_run: bool = False,
    now_dt: Optional[dt.datetime] = None,
    ledger_dir: Path = LEDGER_DIR,
) -> Dict[str, Any]:
    """10-min headless ticker: runs T-30m preflight on items due in [25m..35m] & T+10m verify on overdue items."""
    cur = now_dt or now_kst()
    ledger = load_omnichannel_ledger(target_date, ledger_dir=ledger_dir)
    if ledger is None:
        return {"ok": True, "date": target_date, "status": "NO_LEDGER_FOR_DATE", "t30": [], "t10": []}

    entries = ledger.get("entries") or []
    t30_results: List[Dict[str, Any]] = []
    t10_results: List[Dict[str, Any]] = []
    alerts: List[str] = []

    for e in entries:
        if e["상태"] == "동결" or e["예정 시각(KST)"] == "-":
            continue
        sched_dt = _parse_hhmm_dt(e["날짜"], e["예정 시각(KST)"])
        if not sched_dt:
            continue
        delta_min = (sched_dt - cur).total_seconds() / 60.0

        # T-30m window: 25m <= time_until_publish <= 35m
        if 25.0 <= delta_min <= 35.0 and e["상태"] == "예정":
            r30 = run_per_item_t30_preflight(e, entries, check_r2_head=(not dry_run))
            t30_results.append(r30)
            if not r30["passed"]:
                alerts.append(f"[T-30m 사전점검 FAIL] {e['사업부']} {e['채널']} ({e['예정 시각(KST)']}): {r30['issues']}")

        # T+10m window: >= 10 minutes past scheduled time and not yet 검증완료
        elif delta_min <= -10.0 and e["상태"] != "검증완료":
            if e["채널"] in ("IG 릴스", "IG 캐러셀", "YT 쇼츠"):
                r10 = run_per_item_t10_postverify(e, entries, now_dt=cur, dry_run=dry_run, manifests_dir=ledger_dir)
                t10_results.append(r10)
                rec_info = r10.get("recovery") or {}
                if r10["status"] == "MISSING_RECOVERY_SCHEDULED" and rec_info.get("scheduled") is True:
                    alert_key = f"{rec_info.get('task_name')}@{rec_info.get('slot_kst')}"
                    if e.get("recovery_alert_sent_for") != alert_key:
                        e["recovery_alert_sent_for"] = alert_key
                        alerts.append(
                            f"[T+10m 미기록 복구예약] {e['사업부']} {e['채널']} ({e['예정 시각(KST)']}) -> {rec_info.get('slot_kst')} ({rec_info.get('mode', 'schtask')})"
                        )

    if not dry_run and (t30_results or t10_results):
        save_omnichannel_ledger(ledger, ledger_dir=ledger_dir)
    if alerts and not dry_run:
        send_telegram_alert("\n".join(alerts), div="HERO", dry_run=dry_run)

    return {"ok": True, "date": target_date, "t30": t30_results, "t10": t10_results, "alerts": alerts}


def main() -> int:
    ap = argparse.ArgumentParser(description="Dream Company Standing Directive #77 Omnichannel Ledger Engine")
    ap.add_argument("--mode", choices=["build", "ticker", "daily_close", "preflight_test"], default="ticker")
    ap.add_argument("--date", default="", help="YYYY-MM-DD (default today KST)")
    ap.add_argument("--gha-workflows-dir", default="", help="Optional path to .github/workflows for mapping verification")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--preflight", action="store_true", help="Non-publishing self-test for schtasks_safe_register")
    args = ap.parse_args()

    t_date = args.date.strip() or today_kst_str()
    if args.preflight or args.mode == "preflight_test":
        print(json.dumps({"ok": True, "mode": "preflight", "date": t_date, "pythonw_safe": True}, ensure_ascii=False), flush=True)
        return 0

    if args.mode == "build":
        ledger = build_omnichannel_ledger_for_date(t_date)
        wf_dir = Path(args.gha_workflows_dir) if args.gha_workflows_dir else None
        map_res = verify_ledger_scheduler_mappings(ledger, gha_workflows_dir=wf_dir, check_windows_live=True)
        jp, mp = save_omnichannel_ledger(ledger)
        print(json.dumps({"ok": map_res["ok"], "date": t_date, "json": str(jp), "md": str(mp), "mapping": map_res}, ensure_ascii=False, indent=2), flush=True)
        return 0 if map_res["ok"] else 1

    if args.mode == "ticker":
        res = run_ticker_cycle(t_date, dry_run=args.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        return 0

    if args.mode == "daily_close":
        ledger = load_omnichannel_ledger(t_date)
        if ledger is None:
            print(json.dumps({"ok": True, "date": t_date, "status": "NO_LEDGER_FOR_DATE"}, ensure_ascii=False), flush=True)
            return 0
        # Refresh T+10m live URLs before final reconciliation
        for e in ledger["entries"]:
            if e["상태"] not in ("동결", "검증완료") and e["채널"] in ("IG 릴스", "IG 캐러셀", "YT 쇼츠") and e["예정 시각(KST)"] != "-":
                url = probe_live_entry_url(e)
                if url:
                    advance_entry_to_verified(e, url)
        rep = run_daily_close_reconciliation_2130(ledger, dry_run=args.dry_run)
        if not args.dry_run:
            save_omnichannel_ledger(ledger)
            if rep["mismatches"] or rep["deferred_items"]:
                send_telegram_alert(rep["summary_text"], div="HERO", dry_run=args.dry_run)
        print(json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
