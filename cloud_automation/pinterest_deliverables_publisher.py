"""
Dream Company — Pinterest API v5 Official Deliverables Publisher (image_base64)
- Pulls `pinterest_2026-12-10/pins_metadata_2026-12-10.json` + 6 x 1000x1500 PNGs from R2 staging
- Strict compliance asserts (title <= 60 chars, TOM/KFG required keywords & disclaimers, zero Hangul/paid prices)
- Missing secrets (`PINTEREST_{TOM,KFG}_ACCESS_TOKEN` / `BOARD_ID`) -> Graceful Skip (`[SKIP] missing secrets`, exit 0)
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Tuple

R2_BASE = os.environ.get("R2_STAGING_BASE_URL", "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev").rstrip("/")
PINS_META_REL = "pinterest_2026-12-10/pins_metadata_2026-12-10.json"
PINTEREST_API_URL = "https://api.pinterest.com/v5/pins"
HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def fetch_bytes(url: str, timeout: int = 45) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "DreamCompanyPinterestPublisher/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def assert_pin_compliance(pin: Dict[str, Any]) -> None:
    div = str(pin["division"]).upper()
    title = str(pin["title"])
    desc = str(pin["description"])
    assert 5 <= len(title) <= 60, f"[{pin['pin_id']}] Title length invalid ({len(title)}): {title}"
    joined = f"{title} {desc}"
    assert not HANGUL_RE.search(joined), f"[{pin['pin_id']}] Hangul leaked!"
    if div == "TOM":
        assert "SMH Fear & Greed" in joined
        assert "Educational only, not financial advice." in desc
        assert not re.search(r"\$(?:9|29|199)\b|real\s+cash", joined, re.I)
    elif div == "KFG":
        assert "cdc child height percentile" in joined.lower()
        assert "Educational guide based on US CDC 2000 charts. Not medical advice." in desc
        assert not re.search(r"\$(?:8\.99|19\.99|49(?:\.00)?)\b", joined, re.I)
    else:
        raise ValueError(f"Pinterest global scope forbids division={div}")


def post_pinterest_pin(token: str, board_id: str, pin: Dict[str, Any], png_b64: str) -> Tuple[int, Dict[str, Any]]:
    payload = {
        "board_id": board_id,
        "title": pin["title"],
        "description": pin["description"],
        "link": pin["link"],
        "media_source": {
            "source_type": "image_base64",
            "content_type": "image/png",
            "data": png_b64,
        },
    }
    req = urllib.request.Request(
        PINTEREST_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompanyPinterestPublisher/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return int(e.code), json.loads(raw)
        except Exception:
            return int(e.code), {"raw_error": raw[:400]}


def main() -> None:
    ap = argparse.ArgumentParser(description="Dream Company Pinterest v5 Deliverables Publisher")
    ap.add_argument("--unit", choices=["ALL", "TOM", "KFG"], default="ALL")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    meta_url = f"{R2_BASE}/{PINS_META_REL}"
    pins: List[Dict[str, Any]] = json.loads(fetch_bytes(meta_url).decode("utf-8"))
    target_units = {"TOM", "KFG"} if args.unit == "ALL" else {args.unit}
    selected = [p for p in pins if str(p.get("division", "")).upper() in target_units]
    assert selected, f"No pins found for unit={args.unit}"

    results: List[Dict[str, Any]] = []
    for pin in selected:
        assert_pin_compliance(pin)
        div = str(pin["division"]).upper()
        pin_id = str(pin["pin_id"])
        png_url = f"{R2_BASE}/pinterest_2026-12-10/{pin_id}.png"
        png_bytes = fetch_bytes(png_url)
        assert len(png_bytes) > 10_000 and png_bytes[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG: {png_url}"
        b64 = base64.b64encode(png_bytes).decode("ascii")

        token = (os.environ.get(f"PINTEREST_{div}_ACCESS_TOKEN") or "").strip()
        board_id = (os.environ.get(f"PINTEREST_{div}_BOARD_ID") or "").strip()

        if args.dry_run:
            results.append({
                "pin_id": pin_id,
                "division": div,
                "status": "DRY_RUN_PASS",
                "title_chars": len(pin["title"]),
                "png_bytes": len(png_bytes),
                "base64_len": len(b64),
                "secrets_configured": bool(token and board_id),
            })
            continue

        if not token or not board_id:
            print(f"[SKIP] missing secrets for {div}/{pin_id} (need PINTEREST_{div}_ACCESS_TOKEN & PINTEREST_{div}_BOARD_ID)", flush=True)
            results.append({"pin_id": pin_id, "division": div, "status": "SKIPPED_MISSING_SECRETS"})
            continue

        code, body = post_pinterest_pin(token, board_id, pin, b64)
        if code >= 400:
            raise RuntimeError(f"[{div}/{pin_id}] Pinterest v5 POST failed HTTP {code}: {body}")
        results.append({"pin_id": pin_id, "division": div, "status": "PUBLISHED", "id": body.get("id")})
        print(f"[{div}/{pin_id}] PUBLISHED PIN -> id={body.get('id')}", flush=True)

    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
