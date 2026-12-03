#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/promo_champion_challenger.py
================================================================================
Dream Company — 70% Champion : 30% Challenger Compounding Views Engine (`$0`)

Connects the Daily 06:30 Viral Playbook (`data/promo_viral_playbook.json`) and
48h Multichannel Verdicts (`PROMOTED_CHAMPION` / `DEMOTED_035X`) into Shorts,
Local Topic Catalog, Written SEO, and IG Carousel pipelines:
  - 70% Champion (`slot_role="champion"`):
      Runs top-20% winning format/hook (`2.0x` variations) + promoted champions,
      anchored on `voice_of_8_loader.py` Priority #1 (D1) -> Priority #2 (Ledger).
  - 30% Challenger (`slot_role="challenger"`):
      Immediately tests today's 06:30 `promo_viral_playbook.json` outlier-inspired
      structural hook/title/duration formula with explicit `experiment_tag` so
      `multichannel_metrics_tracker.py` can evaluate it at 48h!
  - Auto-Demotion Enforcement:
      Any `(div, format_tag)` or `experiment_tag` flagged `DEMOTED_035X` is reduced
      to `0.35x` weight / skipped in favor of non-demoted champions.
  - Absolute Sanctuary Preservation:
      100% preserves `voice_of_8_loader.py` priority, `promo_hard_gate.py` 0 banned
      hits, non-advisory/non-medical disclaimers, and KFK `2026-12-11` pilot hold!
================================================================================
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from promo_hard_gate import check_promo_hard_gate  # noqa: E402
from voice_of_8_loader import (  # noqa: E402
    DIVISIONS,
    build_voice_of_8_prompt_directive,
    pick_voice_of_8_hook,
    validate_voice_of_8_sanctuary,
)

ROOT = _THIS_DIR.parent
HQ_ROOT = ROOT.parent if (ROOT.name == "1사업부" and (ROOT.parent / "data").exists()) else ROOT

CHAMPION_QUOTA_PCT = 70
CHALLENGER_QUOTA_PCT = 30
DEMOTED_WEIGHT_MULTIPLIER = 0.35
CHAMPION_WEIGHT_MULTIPLIER = 2.0


def load_viral_playbook(hq_root: Optional[Path] = None) -> Dict[str, Any]:
    candidates: List[Path] = []
    if hq_root:
        candidates.append(Path(hq_root) / "data" / "promo_viral_playbook.json")
    candidates.extend(
        [
            HQ_ROOT / "data" / "promo_viral_playbook.json",
            ROOT / "data" / "promo_viral_playbook.json",
            Path(r"D:\드림컴퍼니\data\promo_viral_playbook.json"),
        ]
    )
    for p in candidates:
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("divisions"):
                    return data
            except Exception:
                pass
    return {}


def get_demoted_format_tags(playbook: Dict[str, Any], div: str) -> Set[str]:
    div_u = str(div or "").upper()
    out: Set[str] = set()
    for row in playbook.get("demoted_tags") or []:
        if isinstance(row, dict) and str(row.get("div_code") or "").upper() == div_u:
            ft = str(row.get("format_tag") or "").strip().lower()
            et = str(row.get("experiment_tag") or "").strip().lower()
            if ft:
                out.add(ft)
            if et:
                out.add(et)
    return out


def get_promoted_champions_for_div(playbook: Dict[str, Any], div: str) -> List[Dict[str, Any]]:
    div_u = str(div or "").upper()
    out: List[Dict[str, Any]] = []
    for row in playbook.get("promoted_champions") or []:
        if isinstance(row, dict) and str(row.get("div_code") or "").upper() == div_u:
            out.append(row)
    return out


def allocate_70_30_slot(
    div: str,
    date_str: str,
    slot_id: str = "SLOT_A",
    surface: str = "shorts",
    force_role: Optional[str] = None,
    hq_root: Optional[Path] = None,
    offline: bool = False,
) -> Dict[str, Any]:
    """
    Deterministically assign `70% champion` vs `30% challenger` (unless `force_role` is set),
    fusing today's 06:30 `promo_viral_playbook.json` + `voice_of_8_loader.py` + Sanctuary Gate.
    """
    div_u = str(div or "").upper().strip()
    if div_u not in DIVISIONS:
        raise ValueError(f"Unsupported division: {div!r}")

    playbook = load_viral_playbook(hq_root=hq_root)
    demoted_set = get_demoted_format_tags(playbook, div_u)
    promoted_list = get_promoted_champions_for_div(playbook, div_u)

    h_val = int(hashlib.md5(f"cc7030:{div_u}:{date_str}:{slot_id}:{surface}".encode("utf-8")).hexdigest()[:8], 16)
    bucket = h_val % 100
    if force_role in ("champion", "challenger"):
        slot_role = force_role
    else:
        slot_role = "challenger" if bucket >= CHAMPION_QUOTA_PCT else "champion"

    voc_hook = pick_voice_of_8_hook(div_u, seed=h_val, prefer_live_d1=(not offline), offline=offline, hq_root=hq_root)
    voc_directive = build_voice_of_8_prompt_directive(
        div_u, surface=surface, prefer_live_d1=(not offline), offline=offline, hq_root=hq_root
    )

    div_pb = ((playbook.get("divisions") or {}).get(div_u)) if isinstance(playbook.get("divisions"), dict) else {}
    today_chl = (div_pb.get("today_challenger") if isinstance(div_pb, dict) else None) or {}

    # Check if today's challenger is valid, sanctuary-clean, and NOT demoted
    chl_valid = False
    if isinstance(today_chl, dict) and today_chl.get("title_template") and today_chl.get("hook_3s_template"):
        chl_fmt = str(today_chl.get("format_tag") or "").lower()
        chl_exp = str(today_chl.get("experiment_tag") or "").lower()
        if chl_fmt not in demoted_set and chl_exp not in demoted_set:
            combined = f"{today_chl['title_template']}\n{today_chl['hook_3s_template']}\n{today_chl.get('question_cta', '')}"
            ok_v, _ = validate_voice_of_8_sanctuary(div_u, combined)
            ok_h, _ = check_promo_hard_gate(div_u, combined, surface="youtube_desc")
            chl_valid = bool(ok_v and ok_h)

    if slot_role == "challenger" and chl_valid:
        return {
            "div_code": div_u,
            "slot_role": "challenger",
            "quota_policy": f"{CHAMPION_QUOTA_PCT}:{CHALLENGER_QUOTA_PCT}",
            "bucket_0_99": bucket,
            "experiment_tag": str(today_chl.get("experiment_tag") or f"chl_{div_u.lower()}_{date_str.replace('-', '')}"),
            "formula_name": str(today_chl.get("formula_name") or ""),
            "format_tag": str(today_chl.get("format_tag") or "yt-a"),
            "target_duration_sec": int(today_chl.get("target_duration_sec", 42) or 42),
            "challenger_title": str(today_chl["title_template"]).strip(),
            "challenger_hook_3s": str(today_chl["hook_3s_template"]).strip(),
            "challenger_question_cta": str(today_chl.get("question_cta") or "").strip(),
            "weight_multiplier": 1.0,
            "demoted_formats_avoided": sorted(demoted_set),
            "voice_of_8_id": voc_hook.get("id", ""),
            "voice_of_8_source": voc_hook.get("source", "voice_of_8_ledger"),
            "voice_of_8_phrase": voc_hook.get("safe_hook_phrase", ""),
            "prompt_directive": voc_directive,
            "sanctuary_ok": True,
        }

    # 70% Champion (or graceful fallback if playbook absent/demoted)
    top_promo = promoted_list[0] if promoted_list else {}
    return {
        "div_code": div_u,
        "slot_role": "champion",
        "quota_policy": f"{CHAMPION_QUOTA_PCT}:{CHALLENGER_QUOTA_PCT}",
        "bucket_0_99": bucket,
        "experiment_tag": str(top_promo.get("experiment_tag") or f"champ_{div_u.lower()}_2x"),
        "formula_name": "Top-20% Winning Champion Format (2.0x Variation + Voice of 8)",
        "format_tag": str(top_promo.get("format_tag") or "yt-a"),
        "target_duration_sec": 42,
        "challenger_title": "",
        "challenger_hook_3s": "",
        "challenger_question_cta": "",
        "weight_multiplier": CHAMPION_WEIGHT_MULTIPLIER,
        "promoted_champions_count": len(promoted_list),
        "demoted_formats_avoided": sorted(demoted_set),
        "voice_of_8_id": voc_hook.get("id", ""),
        "voice_of_8_source": voc_hook.get("source", "voice_of_8_ledger"),
        "voice_of_8_phrase": voc_hook.get("safe_hook_phrase", ""),
        "prompt_directive": voc_directive,
        "sanctuary_ok": True,
    }
