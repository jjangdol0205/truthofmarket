#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
graduate_cro_winners.py
================================================================================
Dream Company — Phase 3 Static Graduation & Circuit-Breaker Audit Engine
- Queries `GET /api/admin/cro/winners?min_days=14` and `GET /api/admin/cro/circuit-breaker`
- Enforces full Sanctuary / Zero-Hangul / KFK-Affiliate / HERO-IP locks before any write
- Supports:
    --mode audit_only      : Read-only audit of 14d+ winners & 50K/80K circuit breaker (default)
    --mode notify_if_ready : Cloud weekly cron mode — alerts @Allcompany1_bot ONLY if >=1 winner is ready or CB != CLOSED
    --mode apply           : Local safe static HTML graduation (patch source HTML -> rebuild -> deploy -> /api/admin/cro/graduate)
    --mode rehearsal       : Live zero-impact end-to-end test (stage -> promote -> winners API -> graduate API -> clean R2/live HTML check)
================================================================================
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

CENTRAL_API_BASE = "https://api.truthofmarket.com"
WORKSPACE_ROOT = Path(r"D:\드림컴퍼니")

GLOBAL_FORBIDDEN_RE = re.compile(
    r"(?:<|>|javascript:|on(?:click|error|load|submit|input)\s*=|\bclinical\b|(?<!\d)1:1(?!\d)|1対1|황영웅|임영웅|나훈아|님님|beable9489|lemonsqueezy|trycloudflare\.com|□)",
    re.IGNORECASE,
)
HANGUL_RE = re.compile(r"[가-힣]")
KFK_FORBIDDEN_RE = re.compile(
    r"(?:최저가|할인율|특가|폭탄세일|coupang|coupa\.ng|brandconnect|cshop\.naver|[\U0001F300-\U0001FAFF\U00002600-\U000027BF])",
    re.IGNORECASE,
)
GBA_FORBIDDEN_RE = re.compile(r"(?:t\.me|telegram|テレグラム|クオンツ|オルカン|1489|\bvym\b)", re.IGNORECASE)
HERO_FORBIDDEN_RE = re.compile(r"(?:황영웅|임영웅|나훈아|suno|골드\s*vip)", re.IGNORECASE)

# Exact source HTML files and target tag selectors per division for Static Graduation
GRADUATION_TARGETS: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "domain": "truthofmarket.com",
        "files": [
            WORKSPACE_ROOT / "1사업부" / "index.html",
            WORKSPACE_ROOT / "1사업부" / "dist" / "index.html",
            WORKSPACE_ROOT / "1사업부" / "frontend" / "dist" / "index.html",
        ],
        "slots": {
            "hero_h1": ("class", "pw-serif-h1", "h1"),
            "cta_primary": ("id", "btnStartPwStepUp", "button"),
            "cta_bottom": ("id", "btnStartPwStepUpBottom", "button"),
            "gate_cta": ("id", "btnPwGateSubmit", "button"),
            "pricing_h2": ("id", "pwPricingHeadline", "h2"),
            "pricing_sub": ("id", "pwPricingSubcopy", "p"),
        },
        "forbid_hangul": True,
    },
    "KFG": {
        "domain": "kisfitglobal.com",
        "files": [WORKSPACE_ROOT / "2사업부" / "index.html"],
        "slots": {
            "hero_h1": ("id", "kfg-founding-letter-heading", "h1"),
            "cta_primary": ("id", "btn-kfg-begin-atelier-top", "button"),
            "gate_sub": ("id", "kfg-sample-above-cta", "p"),
        },
        "forbid_hangul": True,
    },
    "GBA": {
        "domain": "getbreakai.com",
        "files": [
            WORKSPACE_ROOT / "3사업부" / "scripts" / "build_jp_seo_pages.py",
            WORKSPACE_ROOT / "3사업부" / "jp" / "index.html",
            WORKSPACE_ROOT / "3사업부" / "cf_dist" / "index.html",
            WORKSPACE_ROOT / "3사업부" / "cf_dist" / "jp" / "index.html",
        ],
        "slots": {
            "hero_h1": ("class", "pw-serif-h1", "h1"),
            "cta_primary": ("id", "btnStartPwStepUpJp", "button"),
            "gate_cta": ("id", "gba-jp-club-submit", "button"),
        },
        "forbid_hangul": True,
    },
    "HERO": {
        "domain": "paradise-hero.com",
        "files": [
            WORKSPACE_ROOT / "4사업부" / "index.html",
            WORKSPACE_ROOT / "4사업부" / "cf_dist" / "index.html",
        ],
        "slots": {
            "hero_h1": ("id", "hero-main-heading", "h1"),
            "cta_primary": ("id", "btn-hero-radio-now", "a"),
            "club_h2": ("id", "hero-club-heading", "h2"),
            "club_cta": ("id", "hero-club-submit", "button"),
        },
        "forbid_hangul": False,
    },
    "KFK": {
        "domain": "kidsfit.co.kr",
        "files": [WORKSPACE_ROOT / "5사업부" / "index.html"],
        "slots": {
            "hero_h1": ("class", "atelier-headline", "h1"),
            "cta_primary": ("id", "btn-start-atelier-hero", "button"),
            "cta_bottom": ("id", "btn-start-atelier-stepup", "button"),
            "gate_sub": ("id", "kfk-sample-above-cta", "p"),
        },
        "forbid_hangul": False,
    },
}


def load_runtime_env() -> Dict[str, str]:
    env = dict(os.environ)
    for cand in (WORKSPACE_ROOT / ".env", Path(".env")):
        if cand.exists():
            try:
                for line in cand.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    k, v = s.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k and not env.get(k):
                        env[k] = v
            except Exception:
                pass
    return env


def api_json(
    url: str,
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
    bearer: str = "",
    timeout: int = 25,
) -> Tuple[int, Dict[str, Any]]:
    headers = {
        "User-Agent": "DreamCompany-StaticGrad/1.0",
        "Accept": "application/json",
    }
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"ok": False, "error": raw[:300]}
    except Exception as e:
        return 0, {"ok": False, "error": str(e)}


def send_telegram_alert(env: Dict[str, str], html_msg: str) -> bool:
    bot = str(env.get("HQ_TELEGRAM_BOT_TOKEN") or "").strip()
    chat = str(env.get("HQ_TELEGRAM_CHAT_ID") or "755033799").strip()
    if not bot or not chat:
        return False
    st, j = api_json(
        f"https://api.telegram.org/bot{bot}/sendMessage",
        method="POST",
        payload={"chat_id": chat, "text": html_msg, "parse_mode": "HTML", "disable_web_page_preview": True},
        timeout=15,
    )
    return st == 200 and bool(j.get("ok"))


def validate_winner_sanctuary(div: str, slot_id: str, proposed_text: str) -> Tuple[bool, str]:
    spec = GRADUATION_TARGETS.get(div)
    if not spec:
        return False, "invalid_division"
    if slot_id == "density":
        return True, ""
    if slot_id not in spec["slots"]:
        return False, f"unsupported_slot_{slot_id}"
    txt = str(proposed_text or "").strip()
    if len(txt) < 3 or len(txt) > 220:
        return False, "invalid_text_length"
    if GLOBAL_FORBIDDEN_RE.search(txt):
        return False, "global_forbidden_hit"
    if spec["forbid_hangul"] and HANGUL_RE.search(txt):
        return False, "hangul_forbidden"
    if div == "KFK" and KFK_FORBIDDEN_RE.search(txt):
        return False, "kfk_forbidden_hit"
    if div == "GBA" and GBA_FORBIDDEN_RE.search(txt):
        return False, "gba_forbidden_hit"
    if div == "HERO" and HERO_FORBIDDEN_RE.search(txt):
        return False, "hero_forbidden_hit"
    return True, ""


def patch_html_slot(html_src: str, attr_kind: str, attr_val: str, tag_hint: str, new_text: str) -> Tuple[str, bool]:
    escaped = html_lib.escape(new_text, quote=False)
    if attr_kind == "id":
        pat = re.compile(
            rf'(<(?P<tag>{re.escape(tag_hint)}|button|a|h1|h2|h3|p|div|span)\b[^>]*\bid=["\']{re.escape(attr_val)}["\'][^>]*>)(.*?)(</(?P=tag)>)',
            re.IGNORECASE | re.DOTALL,
        )
    else:
        pat = re.compile(
            rf'(<(?P<tag>{re.escape(tag_hint)})\b[^>]*\bclass=["\'][^"\']*\b{re.escape(attr_val)}\b[^"\']*["\'][^>]*>)(.*?)(</(?P=tag)>)',
            re.IGNORECASE | re.DOTALL,
        )
    m = pat.search(html_src)
    if not m:
        return html_src, False
    updated = html_src[: m.start()] + m.group(1) + escaped + m.group(4) + html_src[m.end() :]
    return updated, True


def run_rehearsal(env: Dict[str, str]) -> Dict[str, Any]:
    tok = str(env.get("WATCHDOG_ADMIN_TOKEN") or "").strip()
    assert tok, "WATCHDOG_ADMIN_TOKEN required"
    ts = int(time.time())
    exp_id = f"cro_grad_reh_tom_{ts}"
    test_text = "Run Free 30-Second 2008 Crash & Cash-Drag Stress Test →"
    steps: Dict[str, Any] = {}

    # 1. Stage + Promote temporary test winner on TOM
    st1, j1 = api_json(
        f"{CENTRAL_API_BASE}/api/admin/cro/stage",
        method="POST",
        bearer=tok,
        payload={
            "div_code": "TOM",
            "exp_id": exp_id,
            "zone_id": "zone_2_cta",
            "slot_id": "cta_primary",
            "proposed_text": test_text,
            "hypothesis": "Phase 3 Static Graduation API end-to-end rehearsal",
            "is_test": True,
        },
    )
    assert st1 == 200 and j1.get("ok"), f"Stage failed: {st1} {j1}"
    st2, j2 = api_json(
        f"{CENTRAL_API_BASE}/api/admin/cro/promote",
        method="POST",
        bearer=tok,
        payload={"exp_id": exp_id, "critic_score": 92, "critic_delta": 6, "is_test": True},
    )
    assert st2 == 200 and j2.get("ok"), f"Promote failed: {st2} {j2}"
    steps["1_stage_and_promote"] = {"ok": True, "exp_id": exp_id}

    # 2. Verify GET /api/admin/cro/winners?min_days=0&include_test=1 finds the winner
    st3, j3 = api_json(
        f"{CENTRAL_API_BASE}/api/admin/cro/winners?min_days=0&include_test=1&div=TOM",
        bearer=tok,
    )
    assert st3 == 200 and j3.get("ok"), f"Winners API failed: {st3} {j3}"
    found = [w for w in j3.get("winners_ready", []) if w.get("exp_id") == exp_id]
    assert len(found) == 1, f"Expected staged test winner in /winners, got: {j3.get('winners_ready')}"
    sanc_ok, sanc_err = validate_winner_sanctuary("TOM", "cta_primary", found[0]["proposed_text"])
    assert sanc_ok, f"Sanctuary check failed: {sanc_err}"
    steps["2_winners_api_and_sanctuary"] = {"ok": True, "days_active": found[0].get("days_active"), "sanctuary_ok": sanc_ok}

    # 3. Verify local non-destructive HTML patch simulation in-memory (0 disk writes!)
    try:
        tom_html_path = WORKSPACE_ROOT / "1사업부" / "index.html"
        if tom_html_path.exists():
            raw_html = tom_html_path.read_text(encoding="utf-8")
            patched, ok_patch = patch_html_slot(raw_html, "id", "btnStartPwStepUp", "button", test_text)
            assert ok_patch and html_lib.escape(test_text, quote=False) in patched, "In-memory HTML slot patch failed!"
            steps["3_inmemory_html_patch_sim"] = {"ok": True, "disk_modified": False}

        # 4. Call POST /api/admin/cro/graduate and verify R2 flush + clean live TOM HTML
        t0 = time.perf_counter()
        st4, j4 = api_json(
            f"{CENTRAL_API_BASE}/api/admin/cro/graduate",
            method="POST",
            bearer=tok,
            payload={"exp_id": exp_id, "commit_sha": "rehearsal_clean", "is_test": True},
        )
        grad_ms = int((time.perf_counter() - t0) * 1000)
        assert st4 == 200 and j4.get("ok") and j4.get("status") == "graduated", f"Graduate API failed: {st4} {j4}"
        assert not (j4.get("active_payload", {}).get("slots") or {}), f"Expected empty slots after graduation: {j4}"
    except Exception:
        api_json(
            f"{CENTRAL_API_BASE}/api/admin/cro/graduate",
            method="POST",
            bearer=tok,
            payload={"exp_id": exp_id, "commit_sha": "rehearsal_cleanup", "is_test": True},
        )
        raise

    from promo_hard_gate import enforce_internal_check_probe
    live_probe_url, live_probe_hdrs = enforce_internal_check_probe(
        f"https://truthofmarket.com/?nocache={ts + 5}",
        {"User-Agent": "DreamCompany-StaticGrad/1.0", "Cache-Control": "no-cache"},
    )
    req_live = urllib.request.Request(live_probe_url, headers=live_probe_hdrs)
    with urllib.request.urlopen(req_live, timeout=20) as resp:
        x_hdr = resp.headers.get("X-DC-CRO-Exp") or ""
        body = resp.read().decode("utf-8", errors="replace")
    assert resp.status == 200 and not x_hdr and exp_id not in body, f"Live HTML not clean after graduation: hdr={x_hdr}"
    steps["4_graduate_api_and_r2_flush"] = {"ok": True, "graduate_api_ms": grad_ms, "live_clean": True}

    # 5. Verify GET /api/admin/cro/circuit-breaker
    st5, j5 = api_json(f"{CENTRAL_API_BASE}/api/admin/cro/circuit-breaker", bearer=tok)
    assert st5 == 200 and j5.get("ok") and j5.get("state") in ("CLOSED", "WARN", "OPEN"), f"CB API failed: {st5} {j5}"
    steps["5_circuit_breaker_api"] = {
        "ok": True,
        "state": j5.get("state"),
        "estimated_24h": j5.get("estimated_24h_functions_req"),
        "utilization_pct": j5.get("utilization_pct"),
    }

    return {"mode": "rehearsal", "steps": steps, "GRADUATION_REHEARSAL_VERDICT": "ALL PASS"}


def run_audit(env: Dict[str, str], min_days: int, div_filter: str, notify_if_ready: bool) -> Dict[str, Any]:
    tok = str(env.get("WATCHDOG_ADMIN_TOKEN") or "").strip()
    assert tok, "WATCHDOG_ADMIN_TOKEN required"

    q_div = f"&div={urllib.parse.quote(div_filter)}" if div_filter and div_filter != "ALL" else ""
    st_w, j_w = api_json(f"{CENTRAL_API_BASE}/api/admin/cro/winners?min_days={min_days}{q_div}", bearer=tok)
    assert st_w == 200 and j_w.get("ok"), f"Winners query failed: {st_w} {j_w}"

    st_cb, j_cb = api_json(f"{CENTRAL_API_BASE}/api/admin/cro/circuit-breaker", bearer=tok)
    assert st_cb == 200 and j_cb.get("ok"), f"Circuit breaker query failed: {st_cb} {j_cb}"

    ready = j_w.get("winners_ready") or []
    cb_state = str(j_cb.get("state") or "CLOSED")
    alert_sent = False

    if notify_if_ready and (len(ready) > 0 or cb_state != "CLOSED"):
        lines = [
            f"🎓 <b>[홈페이지 Swarm Phase 3 주간 정적 졸업 &amp; 한도 점검]</b>",
            f"• 14일+ 생존 승자(정적 졸업 대기): <b>{len(ready)}건</b> (관찰 중 {j_w.get('incubating_count', 0)}건)",
            f"• Cloudflare Functions 24h 부하: <code>{j_cb.get('estimated_24h_functions_req', 0):,}건</code> ({j_cb.get('utilization_pct', 0)}% · 상태 <b>{cb_state}</b>)",
        ]
        for w in ready[:5]:
            lines.append(
                f"  - <code>{w['div_code']}</code> {w['zone_id']}/{w['slot_id']} ({w['days_active']}일 · {w.get('critic_score') or '-'}점): {html_lib.escape(str(w.get('proposed_text') or w.get('css_preset') or '')[:55])}"
            )
        lines.append("• 실행 명령: 홈페이지 실행방에서 <code>graduate_cro_winners.py --mode apply</code> 실행 시 정적 HTML 영구 반영 + Edge 슬롯 해제")
        alert_sent = send_telegram_alert(env, "\n".join(lines))

    return {
        "mode": "notify_if_ready" if notify_if_ready else "audit_only",
        "min_days": min_days,
        "ready_count": len(ready),
        "incubating_count": j_w.get("incubating_count", 0),
        "graduated_history_count": len(j_w.get("graduated_history") or []),
        "circuit_breaker": {
            "state": cb_state,
            "estimated_24h": j_cb.get("estimated_24h_functions_req"),
            "utilization_pct": j_cb.get("utilization_pct"),
        },
        "alert_sent": alert_sent,
        "winners_ready": ready,
    }


def run_apply_local(env: Dict[str, str], min_days: int, div_filter: str) -> Dict[str, Any]:
    """Patches verified 14d+ winners into local static HTML files cleanly (caller then runs build/deploy/live-audit)."""
    audit = run_audit(env, min_days=min_days, div_filter=div_filter, notify_if_ready=False)
    ready = audit["winners_ready"]
    if not ready:
        return {"mode": "apply", "applied_count": 0, "message": "No 14d+ winners ready for static graduation."}

    applied = []
    skipped = []
    for w in ready:
        div = str(w["div_code"]).upper()
        slot_id = str(w["slot_id"])
        txt = str(w.get("proposed_text") or "").strip()
        if slot_id == "density":
            skipped.append({"exp_id": w["exp_id"], "reason": "density_stays_edge_managed"})
            continue
        ok_sanc, err_sanc = validate_winner_sanctuary(div, slot_id, txt)
        if not ok_sanc:
            skipped.append({"exp_id": w["exp_id"], "reason": err_sanc})
            continue
        spec = GRADUATION_TARGETS[div]
        attr_kind, attr_val, tag_hint = spec["slots"][slot_id]
        touched_files = []
        for fp in spec["files"]:
            if not fp.exists():
                continue
            raw = fp.read_text(encoding="utf-8")
            patched, did = patch_html_slot(raw, attr_kind, attr_val, tag_hint, txt)
            if did and patched != raw:
                fp.write_text(patched, encoding="utf-8")
                touched_files.append(str(fp))
        if touched_files:
            applied.append({"exp_id": w["exp_id"], "div": div, "slot_id": slot_id, "files": touched_files})
        else:
            skipped.append({"exp_id": w["exp_id"], "reason": "selector_not_found_or_already_identical"})

    return {
        "mode": "apply",
        "applied_count": len(applied),
        "applied": applied,
        "skipped": skipped,
        "next_step": "Build, deploy Cloudflare Pages (uses_functions=True), git push, run /live-audit ALL PASS, then POST /api/admin/cro/graduate for each exp_id.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Dream Company Phase 3 CRO Static Graduation & Circuit-Breaker Engine")
    parser.add_argument("--mode", default="audit_only", choices=["audit_only", "notify_if_ready", "apply", "rehearsal"])
    parser.add_argument("--min-days", type=int, default=14)
    parser.add_argument("--div", default="ALL", choices=["ALL", "TOM", "KFG", "GBA", "HERO", "KFK"])
    args = parser.parse_args()

    env = load_runtime_env()
    if args.mode == "rehearsal":
        out = run_rehearsal(env)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("GRADUATION_REHEARSAL_VERDICT") == "ALL PASS" else 1
    if args.mode == "apply":
        out = run_apply_local(env, min_days=args.min_days, div_filter=args.div)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    out = run_audit(env, min_days=args.min_days, div_filter=args.div, notify_if_ready=(args.mode == "notify_if_ready"))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
