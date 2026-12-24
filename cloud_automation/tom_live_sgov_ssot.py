#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/tom_live_sgov_ssot.py
================================================================================
Dream Company — [PROMO-ACTIVATE-NOW-01-GO] Dynamic Live SGOV & Market SSOT Loader
Single Source of Truth for ALL TOM videos, carousels, plates, and captions.
  - Dynamically reads `1사업부/data/smh_fg_latest.json` (with live HTTP fallback to
    `https://truthofmarket.com/data/smh_fg_latest.json`).
  - Permanently eliminates hardcoded SGOV yield / dollar earnings values.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

CLOUD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CLOUD_DIR.parent
LIVE_SSOT_URL = "https://truthofmarket.com/data/smh_fg_latest.json"


def _candidate_local_paths() -> tuple[Path, ...]:
    return (
        REPO_ROOT / "1사업부" / "data" / "smh_fg_latest.json",
        REPO_ROOT / "data" / "smh_fg_latest.json",
        Path(r"D:\드림컴퍼니\1사업부\data\smh_fg_latest.json"),
    )


def load_live_sgov_ssot(
    *,
    local_path: Optional[Path] = None,
    allow_http_fallback: bool = True,
) -> Dict[str, Any]:
    """Loads live `smh_fg_latest.json` and returns formatted SGOV & market metrics."""
    raw_doc: Optional[Dict[str, Any]] = None
    source_used = ""

    paths = ([local_path] if local_path else []) + list(_candidate_local_paths())
    for p in paths:
        if p and p.is_file():
            raw_doc = json.loads(p.read_text(encoding="utf-8"))
            source_used = str(p)
            break

    if raw_doc is None and allow_http_fallback:
        req = urllib.request.Request(LIVE_SSOT_URL, headers={"User-Agent": "DreamCompany-SGOV-SSOT/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw_doc = json.loads(resp.read().decode("utf-8"))
            source_used = LIVE_SSOT_URL

    if not isinstance(raw_doc, dict) or raw_doc.get("sgov_yield_12m_pct") is None:
        raise RuntimeError(f"Unable to load valid sgov_yield_12m_pct from SSOT (tried local + {LIVE_SSOT_URL})")

    as_of_date = str(raw_doc.get("as_of_date") or "").strip()
    sgov_yield_pct = round(float(raw_doc["sgov_yield_12m_pct"]), 2)
    prices = raw_doc.get("prices") if isinstance(raw_doc.get("prices"), dict) else {}

    def _annual_dollars(principal: int, rate_pct: float) -> int:
        return int(round(principal * (rate_pct / 100.0)))

    sweep_rate_pct = 0.01
    ann_300k_sgov = _annual_dollars(300_000, sgov_yield_pct)
    ann_300k_sweep = _annual_dollars(300_000, sweep_rate_pct)
    ann_100k_sgov = _annual_dollars(100_000, sgov_yield_pct)
    ann_100k_sweep = _annual_dollars(100_000, sweep_rate_pct)

    return {
        "source": source_used,
        "as_of_date": as_of_date,
        "fg_score": raw_doc.get("score"),
        "fg_label_en": str(raw_doc.get("label_en") or ""),
        "smh_price": prices.get("SMH"),
        "xlv_price": prices.get("XLV"),
        "sgov_price": prices.get("SGOV"),
        "sgov_yield_12m_pct": sgov_yield_pct,
        "sgov_yield_str": f"{sgov_yield_pct:.2f}%",
        "sweep_rate_str": "0.01%",
        "annual_300k_sgov": ann_300k_sgov,
        "annual_300k_sgov_str": f"${ann_300k_sgov:,}",
        "annual_300k_sweep": ann_300k_sweep,
        "annual_300k_sweep_str": f"${ann_300k_sweep:,}",
        "annual_300k_gap": ann_300k_sgov - ann_300k_sweep,
        "annual_300k_gap_str": f"${ann_300k_sgov - ann_300k_sweep:,}",
        "annual_100k_sgov": ann_100k_sgov,
        "annual_100k_sgov_str": f"${ann_100k_sgov:,}",
        "annual_100k_sweep": ann_100k_sweep,
        "annual_100k_sweep_str": f"${ann_100k_sweep:,}",
        "annual_100k_gap": ann_100k_sgov - ann_100k_sweep,
        "annual_100k_gap_str": f"${ann_100k_sgov - ann_100k_sweep:,}",
    }


if __name__ == "__main__":
    print(json.dumps(load_live_sgov_ssot(), ensure_ascii=False, indent=2))
