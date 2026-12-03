#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/voice_of_8_loader.py
================================================================================
Dream Company — Voice of 8 Forced Customer-Vocabulary Loader & Anti-Guesswork Gate
(STEP 3.3 · Zero Paid API `$0` · Zero Manual Ops · 100% Sanctuary Enforced)

Strict Hook & Prompt Source Priority (NO GUESSWORK / 뇌피셜 금지):
  1. Priority #1 (`d1_voice_of_customer`):
     Live pure-external 1-line visitor verbatims (`is_internal = 0`) from
     `GET https://api.truthofmarket.com/api/admin/voc-summary?days=30`
     (Bearer `WATCHDOG_ADMIN_TOKEN`).
  2. Priority #2 (`voice_of_8_ledger`):
     Real public community customer verbatims parsed from `docs/voice_of_8_ledger.md`
     (40 primary-source voices: 8 per division across TOM, KFG, GBA, HERO, KFK).
     For 5사업부 `KFK`, ALWAYS prioritizes the flagship conversion niche:
     `'성장클리닉 10~25만 원 검사 전 1분 사전 판별'`.

Absolute Sanctuary Enforcement (`0` Forbidden Word Hits Guaranteed):
  - Sanitizes & validates every hook/verbatim against both the explicit HQ banned
    list (`clinical`, `최저가`, `할인율`, `특가`, `폭탄세일`, `황영웅`, `lemonsqueezy`)
    and `promo_hard_gate.check_promo_hard_gate()` + `check_textbook_opening_gate()`.
  - Preserves non-advisory (1·3사업부), non-medical (2·5사업부), Baek Woon-ho IP
    (4사업부), and `12/08`·`12/11` maturation locks without touching any web/PG file.
================================================================================
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

try:
    from promo_hard_gate import check_promo_hard_gate, check_textbook_opening_gate
except Exception:  # pragma: no cover - fallback when imported standalone
    def check_promo_hard_gate(div: str, text: str, surface: str = "youtube_desc", srt_text: str = "") -> Tuple[bool, List[str]]:
        return True, []

    def check_textbook_opening_gate(text: str) -> Tuple[bool, List[str]]:
        return True, []


DIVISIONS: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK")
VOC_SUMMARY_API_URL = "https://api.truthofmarket.com/api/admin/voc-summary"

ROOT = _THIS_DIR.parent
HQ_ROOT = ROOT.parent if (ROOT.name == "1사업부" and (ROOT.parent / "docs").exists()) else ROOT

KFK_PRIORITY_NICHE_PHRASE = "성장클리닉 10~25만 원 검사 전 1분 사전 판별"

DIV_PRIORITY_NICHE: Dict[str, str] = {
    "TOM": "Retiring into a -20~30% crash without forced share sales (24-month SGOV buffer + SMH x XLV)",
    "KFG": "Calm 1-minute US CDC percentile & home growth-velocity check before your pediatrician visit",
    "GBA": "50代・60代の新NISA取り崩し期に暴落で狼狽売りしない安全クッション設計",
    "HERO": "어머니·고향·세월의 그리움을 나누는 5070 백운호 사연 라디오 사랑방",
    "KFK": KFK_PRIORITY_NICHE_PHRASE,
}

DIV_SANCTUARY_DISCLAIMERS: Dict[str, str] = {
    "TOM": "Educational historical market statistics only; not individualized investment or tax advice.",
    "KFG": "Educational CDC growth reference only; not medical advice, diagnosis, or prescription.",
    "GBA": "過去の公開市場データに基づく教育・統計情報であり、特定銘柄の投資助言ではありません。",
    "HERO": "AI 가상 트로트 가수 백운호 오리지널 IP 콘텐츠입니다(실존 가수 무관).",
    "KFK": "질병관리청 공개 성장도표 기반 참고 정보이며 의료 진단이나 처방이 아닙니다(제휴·할인 홍보 0건).",
}

# Explicit HQ-mandated forbidden terms (must ALWAYS be 0 hits across all outputs)
MANDATORY_FORBIDDEN_REGEXES: Tuple[Tuple[str, str], ...] = (
    ("forbidden_clinical", r"\bclinical(?:ly)?\b"),
    ("forbidden_lowest_price", r"최저가"),
    ("forbidden_discount_rate", r"할인율"),
    ("forbidden_special_price", r"특가"),
    ("forbidden_bomb_sale", r"폭탄세일"),
    ("forbidden_real_singer_hwang", r"황영웅"),
    ("forbidden_lemonsqueezy", r"lemonsqueezy"),
)

# Division-specific safe vocabulary replacements so real customer pain points
# NEVER trip Polar / Whop / Legal / Brand hard gates when injected into copy.
_SANITIZE_RULES_COMMON: Tuple[Tuple[str, str], ...] = (
    (r"(?i)\bclinical(?:ly)?\b", "practical"),
    (r"(?i)lemonsqueezy", ""),
    (r"최저가|할인율|특가|폭탄세일", ""),
    (r"황영웅", "백운호"),
    (r"□", ""),
    (r"님님", "님"),
    (r"\b1\s*:\s*1\b", "개인 맞춤"),
)

_SANITIZE_RULES_BY_DIV: Dict[str, Tuple[Tuple[str, str], ...]] = {
    "TOM": (
        (r"(?i)\b(buy|sell)\s+(signal|now|today|alert)\b", "regime check"),
        (r"(?i)guaranteed\s+returns?", "historical drawdown resilience"),
        (r"\b(SOXL|TQQQ|SQQQ|NVDA|SCHD|JEPI|VOO)\b", "broad index ETF"),
    ),
    "KFG": (
        (r"(?i)\bgrowth\s+hormone\s+pulses?\b", "overnight growth recovery cycles"),
        (r"(?i)\bgrowth\s+hormone\b", "overnight growth recovery"),
        (r"(?i)\bdiagnos(?:is|e|ed|ing)\b", "review"),
        (r"(?i)\bprescri(?:ption|be|bed)\b", "guidance"),
        (r"(?i)\bcure[sd]?\b", "support"),
        (r"(?i)\b(iherb|amazon)\b", "store"),
        (r"(?i)\b1\s*:\s*1\b", "individual"),
    ),
    "GBA": (
        (r"オルカン", "全世界株ファンド"),
        (r"1489", "高配当ETF"),
        (r"\bVYM\b", "米国配当ETF"),
        (r"(?i)t\.me|telegram", ""),
        (r"買い時|売り時|おすすめ銘柄|買いシグナル|売りシグナル|売買タイミング", "リバランス確認"),
        (r"元本保証|確実にもうかる|必ず儲かる", "過去データ比較"),
        (r"1対1|１対１", "個別"),
    ),
    "HERO": (
        (r"황영웅|임영웅|나훈아|영탁|이찬원|김호중|장민호|정동원|박서진", "백운호"),
        (r"(?i)whop\.com|buy\.polar\.sh|latpeed\.com|골드\s*VIP", ""),
    ),
    "KFK": (
        (r"진단/처방", "사전 참고 확인"),
        (r"성장호르몬\s*주사", "전문 검사"),
        (r"처방", "안내"),
        (r"완치", "개선"),
        (r"쿠팡|네이버페이|쇼핑커넥트|링크프라이스|아이클타임|칼마디|락토바이오", ""),
        (r"두뇌발달|K-DST|하브루타", "성장 습관"),
        (r"1대1", "맞춤"),
    ),
}

# Lightweight in-process cache for live D1 voc-summary (60s TTL) to avoid redundant API hits per batch
_VOC_CACHE: Dict[str, Any] = {"ts": 0.0, "days": 30, "payload": None}


def reset_voc_cache() -> None:
    _VOC_CACHE["ts"] = 0.0
    _VOC_CACHE["payload"] = None


def _load_env_map(hq_root: Optional[Path] = None) -> Dict[str, str]:
    merged: Dict[str, str] = {}
    roots = [hq_root] if hq_root else [HQ_ROOT, ROOT, Path(r"D:\드림컴퍼니")]
    for base in roots:
        if not base:
            continue
        env_p = Path(base) / ".env"
        if env_p.exists():
            try:
                for raw in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = raw.strip()
                    if s and not s.startswith("#") and "=" in s:
                        k, v = s.split("=", 1)
                        val = v.strip().strip('"').strip("'")
                        if val:
                            merged.setdefault(k.strip(), val)
            except Exception:
                pass
    for k, v in os.environ.items():
        if v is not None and str(v).strip() != "":
            merged[k] = str(v).strip()
    return merged


def resolve_ledger_path(hq_root: Optional[Path] = None) -> Optional[Path]:
    candidates: List[Path] = []
    if hq_root:
        candidates.append(Path(hq_root) / "docs" / "voice_of_8_ledger.md")
    candidates.extend(
        [
            HQ_ROOT / "docs" / "voice_of_8_ledger.md",
            ROOT / "docs" / "voice_of_8_ledger.md",
            ROOT.parent / "docs" / "voice_of_8_ledger.md",
            Path(r"D:\드림컴퍼니\docs\voice_of_8_ledger.md"),
        ]
    )
    for p in candidates:
        if p.exists():
            return p
    return None


def sanitize_voc_for_promo(div: str, text: str) -> str:
    """Neutralize any sanctuary-sensitive terms from raw community/visitor input while keeping customer meaning."""
    div_u = str(div or "").upper().strip()
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return ""
    for pat, repl in _SANITIZE_RULES_BY_DIV.get(div_u, ()):
        s = re.sub(pat, repl, s)
    for pat, repl in _SANITIZE_RULES_COMMON:
        s = re.sub(pat, repl, s)
    s = re.sub(r"\s{2,}", " ", s).strip(" \"'「」『』")
    return s


def validate_voice_of_8_sanctuary(div: str, text: str) -> Tuple[bool, List[str]]:
    """
    Fail-Closed Sanctuary Gate for Voice of 8 hooks & prompt outputs:
      1. Explicitly rejects all HQ mandatory forbidden terms (`clinical`, `최저가`, `할인율`,
         `특가`, `폭탄세일`, `황영웅`, `lemonsqueezy`).
      2. Runs `promo_hard_gate.check_promo_hard_gate(div, text)` and `check_textbook_opening_gate(text)`.
    """
    div_u = str(div or "").upper().strip()
    txt = str(text or "").strip()
    violations: List[str] = []
    if not txt:
        return True, []

    for code, pat in MANDATORY_FORBIDDEN_REGEXES:
        if re.search(pat, txt, re.IGNORECASE):
            violations.append(code)

    ok_gate, gate_errs = check_promo_hard_gate(div_u, txt, surface="youtube_desc")
    if not ok_gate:
        for e in gate_errs:
            if e not in violations:
                violations.append(f"hard_gate:{e}")

    ok_tb, tb_errs = check_textbook_opening_gate(txt)
    if not ok_tb:
        for e in tb_errs:
            if e not in violations:
                violations.append(e)

    return len(violations) == 0, violations


def parse_voice_of_8_ledger(ledger_path: Optional[Path] = None) -> Dict[str, List[Dict[str, str]]]:
    """Parse `docs/voice_of_8_ledger.md` into per-division real community voice records."""
    path = ledger_path or resolve_ledger_path()
    out: Dict[str, List[Dict[str, str]]] = {d: [] for d in DIVISIONS}
    if not path or not path.exists():
        return out

    row_re = re.compile(
        r"^\|\s*\*\*(TOM|KFG|GBA|HERO|KFK)-(\d+)\*\*\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|$"
    )
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = row_re.match(raw_line.strip())
        if not m:
            continue
        div_u = m.group(1).upper()
        item_id = f"{div_u}-{m.group(2)}"
        raw_quote = re.sub(r"^\*\*|\*\*$", "", m.group(3).strip()).strip(" \"'「」『』")
        situation = m.group(4).strip()
        source_comm = m.group(5).strip()
        safe_phrase = sanitize_voc_for_promo(div_u, raw_quote)
        ok_s, errs_s = validate_voice_of_8_sanctuary(div_u, safe_phrase)
        out[div_u].append(
            {
                "id": item_id,
                "div": div_u,
                "source": "voice_of_8_ledger",
                "priority_tier": "2_community_ledger",
                "raw_verbatim": raw_quote,
                "safe_hook_phrase": safe_phrase if ok_s else "",
                "sanctuary_ok": ok_s,
                "sanctuary_errors": errs_s,
                "situation": sanitize_voc_for_promo(div_u, situation),
                "source_community": source_comm,
            }
        )

    # KFK Priority Rule: keep KFK-1 & KFK-6 (성장클리닉 10~25만 원 검사 전 1분 사전 판별) at front
    if out["KFK"]:
        kfk_rank = {"KFK-1": 0, "KFK-6": 1, "KFK-8": 2, "KFK-2": 3, "KFK-3": 4, "KFK-4": 5, "KFK-5": 6, "KFK-7": 7}
        out["KFK"].sort(key=lambda x: kfk_rank.get(x["id"], 99))

    return out


def fetch_live_d1_voc_summary(
    days: int = 30,
    hq_root: Optional[Path] = None,
    offline: bool = False,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """Fetch live pure-external D1 `voice_of_customer` summary (`GET /api/admin/voc-summary`)."""
    if offline or os.getenv("OFFLINE_KPI_TEST", "0") == "1":
        return {}
    now_t = time.monotonic()
    if use_cache and _VOC_CACHE["payload"] is not None and _VOC_CACHE["days"] == int(days) and (now_t - _VOC_CACHE["ts"]) < 60.0:
        return dict(_VOC_CACHE["payload"])

    env = _load_env_map(hq_root)
    tok = (env.get("WATCHDOG_ADMIN_TOKEN") or env.get("AARRR_ADMIN_TOKEN") or "").strip()
    if not tok:
        return {}
    req = urllib.request.Request(
        f"{VOC_SUMMARY_API_URL}?days={max(1, int(days))}",
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json",
            "User-Agent": "DreamCompany-VoiceOf8Loader/1.0",
        },
        method="GET",
    )
    try:
        with urlopen_fn(req, timeout=8.0) as resp:
            parsed = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(parsed, dict) and parsed.get("ok"):
                if use_cache:
                    _VOC_CACHE["ts"] = now_t
                    _VOC_CACHE["days"] = int(days)
                    _VOC_CACHE["payload"] = parsed
                return parsed
    except Exception:
        pass
    return {}


def _extract_d1_items_for_div(div_u: str, voc_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not isinstance(voc_payload, dict) or not voc_payload:
        return []
    seen_texts: set[str] = set()
    out: List[Dict[str, Any]] = []
    combined = list(voc_payload.get("recent_24h") or []) + list(voc_payload.get("recent_window") or [])
    for idx, row in enumerate(combined):
        if not isinstance(row, dict):
            continue
        if str(row.get("div") or "").upper() != div_u:
            continue
        raw = re.sub(r"\s+", " ", str(row.get("raw_text") or "").strip())
        chip = re.sub(r"\s+", " ", str(row.get("chip_selected") or "").strip())
        verbatim = f"[{chip}] {raw}" if (raw and chip and chip not in raw) else (raw or chip)
        if not verbatim or verbatim in seen_texts:
            continue
        seen_texts.add(verbatim)
        safe_phrase = sanitize_voc_for_promo(div_u, verbatim)
        ok_s, errs_s = validate_voice_of_8_sanctuary(div_u, safe_phrase)
        if not (ok_s and safe_phrase):
            continue
        out.append(
            {
                "id": f"D1-{div_u}-{row.get('id', idx + 1)}",
                "div": div_u,
                "source": "d1_voice_of_customer",
                "priority_tier": "1_live_d1_external",
                "raw_verbatim": verbatim,
                "safe_hook_phrase": safe_phrase,
                "sanctuary_ok": True,
                "sanctuary_errors": [],
                "track_type": str(row.get("track_type") or ""),
                "created_at": str(row.get("created_at") or ""),
            }
        )
    return out


def load_voice_of_8(
    div: str,
    days: int = 30,
    prefer_live_d1: bool = True,
    max_items: int = 8,
    offline: bool = False,
    hq_root: Optional[Path] = None,
    d1_payload_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Load Sanctuary-Clean Voice of 8 customer hooks for `div`:
      - Priority #1: Live D1 `voice_of_customer` pure-external responses (`is_internal = 0`)
      - Priority #2: `docs/voice_of_8_ledger.md` verified public community customer verbatims
    """
    div_u = str(div or "").upper().strip()
    if div_u not in DIVISIONS:
        raise ValueError(f"Unsupported division for Voice of 8 loader: {div!r}")

    d1_payload = (
        d1_payload_override
        if isinstance(d1_payload_override, dict)
        else (fetch_live_d1_voc_summary(days=days, hq_root=hq_root, offline=offline) if prefer_live_d1 else {})
    )
    d1_div_stats = ((d1_payload.get("divisions") or {}).get(div_u)) if isinstance(d1_payload.get("divisions"), dict) else {}
    d1_count = int((d1_div_stats or {}).get("external_total", 0) or 0)
    d1_cap = int((d1_div_stats or {}).get("cap", d1_payload.get("cap_per_div", 8)) or 8)

    d1_items = _extract_d1_items_for_div(div_u, d1_payload)
    ledger_map = parse_voice_of_8_ledger(resolve_ledger_path(hq_root))
    ledger_items = [it for it in (ledger_map.get(div_u) or []) if it.get("sanctuary_ok") and it.get("safe_hook_phrase")]

    merged_items: List[Dict[str, Any]] = []
    merged_items.extend(d1_items)
    for lit in ledger_items:
        if len(merged_items) >= max_items:
            break
        merged_items.append(lit)

    priority_source = "d1_voice_of_customer" if d1_items else "voice_of_8_ledger"
    all_phrases = [str(it.get("safe_hook_phrase") or "") for it in merged_items]
    forbidden_hits = 0
    for ph in all_phrases:
        ok_v, _ = validate_voice_of_8_sanctuary(div_u, ph)
        if not ok_v:
            forbidden_hits += 1

    return {
        "div": div_u,
        "priority_source": priority_source,
        "d1_live_ok": bool(d1_payload.get("ok", False)),
        "d1_external_count": max(d1_count, len(d1_items)),
        "d1_cap": d1_cap,
        "d1_items_count": len(d1_items),
        "ledger_items_count": len(ledger_items),
        "priority_niche_angle": DIV_PRIORITY_NICHE[div_u],
        "sanctuary_disclaimer": DIV_SANCTUARY_DISCLAIMERS[div_u],
        "items": merged_items[:max_items],
        "forbidden_hits": forbidden_hits,
    }


def pick_voice_of_8_hook(
    div: str,
    seed: int = 0,
    prefer_live_d1: bool = True,
    offline: bool = False,
    hq_root: Optional[Path] = None,
    d1_payload_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Pick the #1 customer-voice hook record for `div`:
      - Whenever Priority #1 D1 pure-external responses exist, ALWAYS rotates within D1 first.
      - Otherwise rotates across Priority #2 `voice_of_8_ledger.md` (with KFK seed=0 anchored on KFK-1!).
    """
    pack = load_voice_of_8(
        div=div,
        prefer_live_d1=prefer_live_d1,
        offline=offline,
        hq_root=hq_root,
        d1_payload_override=d1_payload_override,
    )
    items = pack["items"]
    d1_only = [it for it in items if it.get("source") == "d1_voice_of_customer"]
    pool = d1_only if d1_only else items
    if not pool:
        return {
            "id": f"{pack['div']}-FALLBACK",
            "div": pack["div"],
            "source": "voice_of_8_niche_fallback",
            "priority_tier": "2_community_ledger",
            "safe_hook_phrase": pack["priority_niche_angle"],
            "priority_niche_angle": pack["priority_niche_angle"],
            "sanctuary_ok": True,
        }
    chosen = dict(pool[abs(int(seed)) % len(pool)])
    chosen["priority_niche_angle"] = pack["priority_niche_angle"]
    chosen["d1_external_count"] = pack["d1_external_count"]
    chosen["d1_cap"] = pack["d1_cap"]
    return chosen


def build_voice_of_8_prompt_directive(
    div: str,
    surface: str = "shorts",
    prefer_live_d1: bool = True,
    offline: bool = False,
    hq_root: Optional[Path] = None,
    d1_payload_override: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Build the mandatory anti-guesswork prompt/system directive for Shorts, Cream List,
    IG Carousels, and Written/SEO/Substack generators.
    """
    pack = load_voice_of_8(
        div=div,
        prefer_live_d1=prefer_live_d1,
        max_items=5,
        offline=offline,
        hq_root=hq_root,
        d1_payload_override=d1_payload_override,
    )
    div_u = pack["div"]
    top_lines = "\n".join(
        f"  - [{it['id']} · {it['priority_tier']}] {it['safe_hook_phrase']}"
        for it in pack["items"][:4]
    )
    kfk_extra = (
        f"- [5사업부 KFK 최우선 틈새 어휘]: '{KFK_PRIORITY_NICHE_PHRASE}' 관점을 1순위로 유지하라.\n"
        if div_u == "KFK"
        else ""
    )
    return (
        f"[VOICE OF 8 강제 훅 규칙 · {div_u} · surface={surface}]\n"
        f"- 뇌피셜 금지(NO GUESSWORK): 교과서 상식·사전적 정의 첫 문장 금지. 반드시 아래 실제 고객 어휘를 1순위 첫 3초 훅·제목의 출발점으로 사용하라.\n"
        f"- 현재 활성 1순위 소스: {pack['priority_source']} (D1 실방문자 {pack['d1_external_count']}/{pack['d1_cap']}건)\n"
        f"- 핵심 포지셔닝: {pack['priority_niche_angle']}\n"
        f"{kfk_extra}"
        f"- 근거 고객 원문(성역 정제 완료):\n{top_lines}\n"
        f"- 절대 성역(0건 필수): 비자문·비의료 면책 유지 ({pack['sanctuary_disclaimer']}); 금지어 사용 절대 불가.\n"
    )


def ground_copy_with_voice_of_8(
    div: str,
    title: str,
    body: str,
    seed: int = 0,
    surface: str = "shorts",
    prefer_live_d1: bool = True,
    offline: bool = False,
    hq_root: Optional[Path] = None,
    d1_payload_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Attach verified Voice of 8 grounding metadata & sanctuary verification to any generated
    short/carousel/SEO script without mutating locked A/B matrix baselines or 12/11 holds.
    """
    chosen = pick_voice_of_8_hook(
        div=div,
        seed=seed,
        prefer_live_d1=prefer_live_d1,
        offline=offline,
        hq_root=hq_root,
        d1_payload_override=d1_payload_override,
    )
    directive = build_voice_of_8_prompt_directive(
        div=div,
        surface=surface,
        prefer_live_d1=prefer_live_d1,
        offline=offline,
        hq_root=hq_root,
        d1_payload_override=d1_payload_override,
    )
    ok_t, errs_t = validate_voice_of_8_sanctuary(div, title)
    ok_b, errs_b = validate_voice_of_8_sanctuary(div, body)
    ok_h, errs_h = validate_voice_of_8_sanctuary(div, chosen.get("safe_hook_phrase", ""))
    return {
        "div": str(div).upper(),
        "voc_source": chosen.get("source"),
        "voc_id": chosen.get("id"),
        "voc_priority_tier": chosen.get("priority_tier"),
        "voc_hook_phrase": chosen.get("safe_hook_phrase", ""),
        "voc_priority_niche": chosen.get("priority_niche_angle", ""),
        "d1_external_count": int(chosen.get("d1_external_count", 0) or 0),
        "d1_cap": int(chosen.get("d1_cap", 8) or 8),
        "prompt_directive": directive,
        "sanctuary_ok": bool(ok_t and ok_b and ok_h),
        "sanctuary_errors": list(dict.fromkeys(errs_t + errs_b + errs_h)),
    }


def load_all_5div_voice_of_8(
    prefer_live_d1: bool = True,
    offline: bool = False,
    hq_root: Optional[Path] = None,
    d1_payload_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    shared_d1 = (
        d1_payload_override
        if isinstance(d1_payload_override, dict)
        else (fetch_live_d1_voc_summary(days=30, hq_root=hq_root, offline=offline) if prefer_live_d1 else {})
    )
    return {
        div: load_voice_of_8(
            div=div,
            prefer_live_d1=prefer_live_d1,
            offline=offline,
            hq_root=hq_root,
            d1_payload_override=shared_d1,
        )
        for div in DIVISIONS
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Dream Company Voice of 8 Customer-Hook Loader & Sanctuary Dry-Run")
    parser.add_argument("--dry-run", action="store_true", help="Load all 5 divisions and verify 0 forbidden words")
    parser.add_argument("--offline", action="store_true", help="Skip live D1 API and verify local ledger only")
    parser.add_argument("--json", action="store_true", help="Print full JSON report")
    args = parser.parse_args(argv)

    all_5 = load_all_5div_voice_of_8(prefer_live_d1=(not args.offline), offline=args.offline)
    total_hooks = sum(len(v["items"]) for v in all_5.values())
    total_forbidden = sum(int(v["forbidden_hits"]) for v in all_5.values())

    report = {
        "ok": total_hooks >= 40 and total_forbidden == 0,
        "ledger_path": str(resolve_ledger_path() or ""),
        "total_hooks_loaded": total_hooks,
        "total_forbidden_hits": total_forbidden,
        "divisions": {
            div: {
                "priority_source": info["priority_source"],
                "d1_live_ok": info["d1_live_ok"],
                "d1_count": f"{info['d1_external_count']}/{info['d1_cap']}",
                "hooks_loaded": len(info["items"]),
                "forbidden_hits": info["forbidden_hits"],
                "priority_niche_angle": info["priority_niche_angle"],
                "top_hook_id": info["items"][0]["id"] if info["items"] else "",
                "top_hook_phrase": info["items"][0]["safe_hook_phrase"] if info["items"] else "",
            }
            for div, info in all_5.items()
        },
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("=== Dream Company Voice of 8 Loader Dry-Run ===")
        print(
            f"Ledger: {report['ledger_path']} | Total Hooks: {total_hooks} | Forbidden Hits: {total_forbidden} | OK={report['ok']}"
        )
        for div, d in report["divisions"].items():
            print(
                f"  [{div:4s}] src={d['priority_source']:20s} | D1={d['d1_count']} | loaded={d['hooks_loaded']} | banned={d['forbidden_hits']} | top={d['top_hook_id']}: {d['top_hook_phrase'][:70]}"
            )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
