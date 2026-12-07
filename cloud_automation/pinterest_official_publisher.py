#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/pinterest_official_publisher.py
================================================================================
Dream Company — Channel 4 (Phase 2 Official API Scaffold):
Official Pinterest REST API v5 Publisher for Global 3 Divisions (`TOM`, `KFG`, `GBA` — Korean `HERO`/`KFK` Hard-Blocked)

Hard Compliance & Safety Architecture:
  1. 100% Official Pinterest REST API v5 ONLY (`POST https://api.pinterest.com/v5/pins`,
     `Authorization: Bearer <PINTEREST_ACCESS_TOKEN_<DIV>>`, `media_source.source_type="image_base64"`).
     ZERO unofficial scraping, ZERO browser bots, ZERO paid third-party APIs (`$0`).
  2. Fail-Open Graceful Skip: When `PINTEREST_ACCESS_TOKEN_<DIV>` or numeric `PINTEREST_BOARD_ID_<DIV>`
     is not configured yet, renders/validates cleanly and skips publishing with ZERO crashes.
  3. Conservative Rate Limiter: Maximum `1` Pin per division per KST calendar day
     (`MAX_PINS_PER_DIV_PER_DAY = 1`, persisted in `data/pinterest_publish_ledger.json`).
  4. Native 1000x1500 (2:3) High-Contrast Editorial Pin PNG Renderer (Pillow):
     - Verified CJK/Latin font fallback (zero `□` tofu glyphs on Windows & Ubuntu GHA).
     - Attaches fixed 1-line Brand Series Signature (`brand_signature.py`).
     - Routes clicks exclusively through existing live HTTP 302 `/go/pin` short links
       (automatically tracked in Cloudflare D1 `go_clicks` `slug='pin'` with ZERO website edits!).
     - Enforces fail-closed `promo_hard_gate.check_promo_hard_gate()` (Zero-Hangul on EN/JA,
       0 banned terms, 0 KFK affiliates, 0 HERO real singers/paid PG, `em-dash <= 2`).
================================================================================
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from promo_hard_gate import check_promo_hard_gate, scrub_ai_slop  # noqa: E402
from written_promo_engine import (  # noqa: E402
    DECEMBER_SEASONAL_TOPICS,
    DIV_WEB_CONFIG,
    DIVISION_DEEP_DATA,
    MATRIX_PATH,
    is_december_seasonal_window,
    select_article_ab_pair,
)
try:
    from brand_signature import append_brand_signature, format_series_header  # noqa: E402
except Exception:
    def append_brand_signature(div: str, base_text: str, channel: str = "pin", episode: Any = None, path: Any = None, max_total_len: Any = None) -> str:  # type: ignore[misc]
        return str(base_text or "")

    def format_series_header(div: str, episode: Any = None, channel: str = "pin", path: Any = None, allow_em_dash: bool = True, max_len: Any = None) -> str:  # type: ignore[misc]
        return ""

PINTEREST_API_V5_PINS_URL = "https://api.pinterest.com/v5/pins"
PINTEREST_RSS_URLS: Tuple[str, ...] = (
    "https://kisfitglobal.com/pinterest-rss.xml",
    "https://truthofmarket.com/pinterest-rss.xml",
    "https://getbreakai.com/jp/pinterest-rss.xml",
)
PIN_WIDTH = 1000
PIN_HEIGHT = 1500
MAX_PINS_PER_DIV_PER_DAY = 1
DIVISION_ORDER: Tuple[str, ...] = ("TOM", "KFG", "GBA")
FORBIDDEN_KR_PINTEREST_DIVS: Tuple[str, ...] = ("HERO", "KFK")


def is_pinterest_standard_approved() -> bool:
    """Hard lock: defaults to False (Trial App -> RSS Auto-Publish only) until Standard Access is explicitly approved."""
    return os.getenv("PINTEREST_API_STANDARD_APPROVED", "false").strip().lower() == "true"

PIN_OUT_DIR = ROOT / "data" / "pinterest_renders"
PIN_LEDGER_PATH = ROOT / "data" / "pinterest_publish_ledger.json"

# Existing live HTTP 302 `/go/pin` endpoints (Global 1·2·3 ONLY — KR 4·5 HERO/KFK hard-blocked!)
DIV_PIN_LINKS: Dict[str, str] = {
    "TOM": "https://truthofmarket.com/go/pin",
    "KFG": "https://kisfitglobal.com/go/pin",
    "GBA": "https://getbreakai.com/go/pin",
}

PIN_PALETTES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "TOM": {"bg": (15, 44, 34), "card": (252, 252, 250), "accent": (197, 160, 89), "ink": (17, 24, 39), "muted": (75, 85, 99)},
    "KFG": {"bg": (27, 67, 50), "card": (250, 247, 242), "accent": (27, 67, 50), "ink": (28, 35, 33), "muted": (82, 96, 90)},
    "GBA": {"bg": (15, 44, 34), "card": (252, 252, 250), "accent": (197, 160, 89), "ink": (17, 24, 39), "muted": (75, 85, 99)},
    "HERO": {"bg": (14, 40, 32), "card": (250, 247, 242), "accent": (217, 119, 6), "ink": (17, 24, 39), "muted": (55, 65, 81)},
    "KFK": {"bg": (27, 67, 50), "card": (250, 247, 242), "accent": (27, 67, 50), "ink": (28, 35, 33), "muted": (75, 85, 99)},
}


def _load_font(lang: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates: List[str] = []
    if lang == "ko":
        candidates = [
            r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        ]
    elif lang == "ja":
        candidates = [
            r"C:\Windows\Fonts\YuGothB.ttc" if bold else r"C:\Windows\Fonts\YuGothM.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _sanitize_canvas_text(text: str) -> str:
    """Strips emojis and unsupported symbols so Pillow renders zero `□` tofu glyphs."""
    cleaned = re.sub(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]", "", str(text or ""))
    cleaned = cleaned.replace("□", "").replace("→", "->")
    return re.sub(r"\s+", " ", cleaned).strip()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    lines: List[str] = []
    for para in str(text or "").split("\n"):
        para = para.strip()
        if not para:
            continue
        if re.search(r"[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]", para):
            cur = ""
            for ch in para:
                test = cur + ch
                if draw.textlength(test, font=font) <= max_w or (ch in "。、.,!?)」』" and cur):
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = ch
            if cur:
                lines.append(cur)
        else:
            cur = ""
            for w in para.split(" "):
                test = (cur + " " + w).strip()
                if draw.textlength(test, font=font) <= max_w:
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
    return lines


def load_pin_ledger(path: Path = PIN_LEDGER_PATH) -> Dict[str, Any]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("pins", [])
                return data
        except Exception:
            pass
    return {"schema_version": "pinterest-v5-ledger-v1", "pins": [], "updated_at_kst": ""}


def save_pin_ledger(ledger: Dict[str, Any], path: Path = PIN_LEDGER_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def count_div_pins_today(ledger: Dict[str, Any], div: str, date_str: str) -> int:
    div_u = div.upper()
    return sum(
        1
        for rec in (ledger.get("pins") or [])
        if isinstance(rec, dict)
        and str(rec.get("division") or "").upper() == div_u
        and str(rec.get("date") or "") == date_str
        and str(rec.get("status") or "") == "published_v5_live"
    )


def build_pin_spec(
    div: str,
    date_str: str,
    week_seed: int = 0,
    matrix_db: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Builds a Hard-Gate verified Pinterest API v5 Pin specification for Global `div` (TOM/KFG/GBA ONLY)."""
    div_u = div.upper()
    if div_u in FORBIDDEN_KR_PINTEREST_DIVS or div_u not in DIVISION_ORDER:
        raise PermissionError(
            f"[PINTEREST_GLOBAL_ONLY_BLOCKED] Division '{div_u}' is permanently excluded from Pinterest (Global 1·2·3 TOM/KFG/GBA ONLY)."
        )
    wcfg = DIV_WEB_CONFIG[div_u]
    lang = wcfg["lang"]
    deep = DIVISION_DEEP_DATA[div_u]
    pin_link = DIV_PIN_LINKS[div_u]
    series_hdr = format_series_header(div_u, channel="pin", allow_em_dash=False)

    if is_december_seasonal_window(date_str) and DECEMBER_SEASONAL_TOPICS.get(div_u):
        dec_pool = DECEMBER_SEASONAL_TOPICS[div_u]
        dec_item = dec_pool[week_seed % len(dec_pool)]
        raw_title = dec_item["headline"]
        raw_lead = dec_item["lead"]
        topic_id = dec_item["id"]
    else:
        db = matrix_db if matrix_db is not None else json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
        arm_a, _ = select_article_ab_pair(db, div_u, week_seed=week_seed)
        raw_title = str(arm_a["hook_line"]).strip()
        raw_lead = str(arm_a["slide_script_body"]).strip()
        topic_id = str(arm_a["id"])

    # Clean AI slop & clamp strictly to Pinterest API v5 limits (title<=100, description<=800, alt_text<=500)
    clean_title, _ = scrub_ai_slop(raw_title, lang=lang, max_em_dashes=0, is_html=False)
    clean_title = _sanitize_canvas_text(clean_title).replace("—", " - ")[:98].strip()

    bullets = [_sanitize_canvas_text(it) for it in (deep.get("checklist_items") or [])[:3]]
    cta_label_map = {
        "TOM": "Free 30-Sec Retirement Check",
        "KFG": "Free 30-Sec US CDC Height Check",
        "GBA": "無料30秒・新NISA暴落耐性チェック",
        "HERO": "평생 무료 백운호 라디오 & 아침 꽃카드",
        "KFK": "광고 0건 · 1분 무료 질병관리청 예상키 확인",
    }
    cta_text = cta_label_map[div_u]

    desc_parts = [
        clean_title,
        _sanitize_canvas_text(raw_lead)[:260],
        f"{cta_text}: {pin_link}",
        _sanitize_canvas_text(wcfg["disclaimer"])[:160],
    ]
    raw_desc = "\n\n".join(p for p in desc_parts if p)
    raw_desc, _ = scrub_ai_slop(raw_desc, lang=lang, max_em_dashes=1, is_html=False)
    desc = append_brand_signature(div_u, raw_desc, channel="pin", max_total_len=780)[:795].strip()
    alt_text = _sanitize_canvas_text(f"{wcfg['brand']} infographic: {clean_title}. {cta_text}.")[:490].strip()

    # Fail-closed Hard Gate verification BEFORE any render or API call
    combined = f"{clean_title}\n{desc}\n{alt_text}\n" + "\n".join(bullets)
    ok, errs = check_promo_hard_gate(div_u, combined, surface="pinterest")
    if not ok:
        raise RuntimeError(f"[PINTEREST HARD GATE BLOCKED] {div_u}: {errs}")

    return {
        "division": div_u,
        "lang": lang,
        "date": date_str,
        "topic_id": topic_id,
        "brand": wcfg["brand"],
        "host": wcfg["host"],
        "eyebrow": _sanitize_canvas_text(series_hdr or wcfg["brand"]),
        "title": clean_title,
        "lead": _sanitize_canvas_text(raw_lead)[:180],
        "bullets": bullets,
        "cta_text": cta_text,
        "link": pin_link,
        "description": desc,
        "alt_text": alt_text,
        "disclaimer": _sanitize_canvas_text(wcfg["disclaimer"])[:120],
    }


def render_pin_png_1000x1500(spec: Dict[str, Any], out_path: Path) -> Path:
    """
    2026-12-07 Chairman Mandate: Dedicated 1000x1500 Mobile-236px High-Readability Pinterest Poster
    (top wordmark + 1-2 giant 136-176px hero stats + bold <=8w title + bottom official domain; zero 10-12px tables!).
    """
    div_u = spec["division"]
    from build_pinterest_rss_feeds import render_editorial_pin as _render_mobile236_pin

    _render_mobile236_pin(
        {
            "div": div_u,
            "headline": spec.get("title", ""),
            "subtitle": spec.get("lead", ""),
        },
        out_path,
    )
    return out_path


def _legacy_render_pin_png_unused(spec: Dict[str, Any], out_path: Path) -> Path:
    div_u = spec["division"]
    lang = spec["lang"]
    pal = PIN_PALETTES[div_u]

    img = Image.new("RGB", (PIN_WIDTH, PIN_HEIGHT), pal["bg"])
    draw = ImageDraw.Draw(img)

    # Top accent bar & crisp editorial inner frame (Directive #59: zero rounded SaaS cards)
    draw.rectangle([0, 0, PIN_WIDTH, 18], fill=pal["accent"])
    draw.rounded_rectangle([46, 56, PIN_WIDTH - 46, PIN_HEIGHT - 56], radius=4, fill=pal["card"], outline=pal["accent"], width=2)

    f_eye = _load_font(lang, 26, bold=True)
    f_title = _load_font(lang, 50 if div_u == "HERO" else 46, bold=True)
    f_lead = _load_font(lang, 28, bold=False)
    f_bul = _load_font(lang, 28 if div_u == "HERO" else 26, bold=False)
    f_cta = _load_font(lang, 30, bold=True)
    f_foot = _load_font(lang, 22, bold=False)

    # Header eyebrow pill
    y = 104
    draw.text((92, y), spec["eyebrow"][:56], font=f_eye, fill=pal["accent"])
    y += 56
    draw.rectangle([92, y, 250, y + 6], fill=pal["accent"])
    y += 34

    # Main 3-Second Hook Title
    for ln in _wrap_text(draw, spec["title"], f_title, PIN_WIDTH - 184)[:5]:
        draw.text((92, y), ln, font=f_title, fill=pal["ink"])
        y += 66

    # Brief Lead
    y += 16
    for ln in _wrap_text(draw, spec["lead"], f_lead, PIN_WIDTH - 184)[:3]:
        draw.text((92, y), ln, font=f_lead, fill=pal["muted"])
        y += 40

    # 3 Evidence / Habit Cards
    y = max(y + 28, 620)
    for idx, btxt in enumerate(spec["bullets"][:3], start=1):
        if y > PIN_HEIGHT - 360:
            break
        b_lines = _wrap_text(draw, f"{idx}. {btxt}", f_bul, PIN_WIDTH - 236)[:3]
        box_h = max(84, len(b_lines) * 38 + 34)
        draw.rounded_rectangle([88, y, PIN_WIDTH - 88, y + box_h], radius=4, fill=(255, 255, 255), outline=(218, 224, 220), width=2)
        draw.rectangle([88, y + 14, 98, y + box_h - 14], fill=pal["accent"])
        by = y + 18
        for bln in b_lines:
            draw.text((118, by), bln, font=f_bul, fill=pal["ink"])
            by += 38
        y += box_h + 22

    # Bottom Editorial CTA Bar (`/go/pin`)
    cta_y0 = PIN_HEIGHT - 252
    draw.rounded_rectangle([88, cta_y0, PIN_WIDTH - 88, cta_y0 + 96], radius=4, fill=pal["bg"], outline=pal["accent"], width=2)
    cta_lines = _wrap_text(draw, spec["cta_text"], f_cta, PIN_WIDTH - 220)[:2]
    cy = cta_y0 + (28 if len(cta_lines) == 1 else 14)
    for cln in cta_lines:
        tw = draw.textlength(cln, font=f_cta)
        draw.text(((PIN_WIDTH - tw) / 2, cy), cln, font=f_cta, fill=(255, 255, 255))
        cy += 38

    # Clean short `/go/pin` footer domain strip
    foot_txt = f"{spec['link'].replace('https://', '')}  |  {spec['brand']}"
    fw = draw.textlength(foot_txt, font=f_foot)
    draw.text(((PIN_WIDTH - fw) / 2, PIN_HEIGHT - 128), foot_txt, font=f_foot, fill=pal["accent"])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return out_path


def build_v5_create_pin_payload(spec: Dict[str, Any], board_id: str, png_path: Path) -> Dict[str, Any]:
    """Constructs an exact Pinterest REST API v5 `POST /v5/pins` JSON payload using `image_base64`."""
    b64_data = base64.b64encode(png_path.read_bytes()).decode("ascii")
    return {
        "board_id": str(board_id).strip(),
        "title": spec["title"][:100],
        "description": spec["description"][:800],
        "link": spec["link"][:2048],
        "alt_text": spec["alt_text"][:500],
        "media_source": {
            "source_type": "image_base64",
            "content_type": "image/png",
            "data": b64_data,
        },
    }


def publish_pin_v5(
    div: str,
    spec: Dict[str, Any],
    png_path: Path,
    dry_run: bool = False,
    ledger_path: Path = PIN_LEDGER_PATH,
) -> Dict[str, Any]:
    """
    Publishes 1 Pin via official Pinterest REST API v5 (`POST /v5/pins`).
    - Fail-open graceful skip when `PINTEREST_ACCESS_TOKEN_<DIV>` or numeric `PINTEREST_BOARD_ID_<DIV>` is missing.
    - Conservative rate cap: max `1` Pin / division / KST day.
    """
    div_u = div.upper()
    if div_u in FORBIDDEN_KR_PINTEREST_DIVS or div_u not in DIVISION_ORDER:
        raise PermissionError(
            f"[PINTEREST_GLOBAL_ONLY_BLOCKED] Division '{div_u}' is permanently excluded from Pinterest (Global 1·2·3 TOM/KFG/GBA ONLY)."
        )
    date_str = spec["date"]
    ledger = load_pin_ledger(ledger_path)

    if count_div_pins_today(ledger, div_u, date_str) >= MAX_PINS_PER_DIV_PER_DAY:
        return {
            "ok": True,
            "skipped": f"daily_cap_reached({MAX_PINS_PER_DIV_PER_DAY}/day)",
            "division": div_u,
            "png_path": str(png_path),
            "link": spec["link"],
        }

    if dry_run:
        sample_payload = build_v5_create_pin_payload(spec, board_id="000000000000000000", png_path=png_path)
        return {
            "ok": True,
            "status": "dry_run_rendered_1000x1500_v5_ready",
            "division": div_u,
            "api_v5_standard_approved": is_pinterest_standard_approved(),
            "png_path": str(png_path),
            "dimensions": f"{PIN_WIDTH}x{PIN_HEIGHT}",
            "link": spec["link"],
            "title_len": len(sample_payload["title"]),
            "description_len": len(sample_payload["description"]),
            "alt_text_len": len(sample_payload["alt_text"]),
            "media_source_type": sample_payload["media_source"]["source_type"],
            "endpoint": PINTEREST_API_V5_PINS_URL,
        }

    # STEP 3.2 Hard Lock: Trial API v5 creates private-only pins (0 external traffic).
    # Block ALL live POST /v5/pins calls until PINTEREST_API_STANDARD_APPROVED=true; use RSS Auto-Publish instead.
    if not is_pinterest_standard_approved():
        return {
            "ok": True,
            "skipped": "pinterest_api_v5_locked_trial_use_rss_autopublish",
            "division": div_u,
            "png_path": str(png_path),
            "link": spec["link"],
            "rss_urls": list(PINTEREST_RSS_URLS),
        }

    token = os.getenv(f"PINTEREST_ACCESS_TOKEN_{div_u}", "").strip()
    board_id = os.getenv(f"PINTEREST_BOARD_ID_{div_u}", "").strip()
    if not token or not board_id:
        return {
            "ok": True,
            "skipped": "awaiting_official_pinterest_oauth_secrets",
            "division": div_u,
            "png_path": str(png_path),
            "link": spec["link"],
        }
    if not re.fullmatch(r"\d+", board_id):
        return {
            "ok": True,
            "skipped": "invalid_numeric_board_id_format",
            "division": div_u,
            "png_path": str(png_path),
            "link": spec["link"],
        }

    payload = build_v5_create_pin_payload(spec, board_id=board_id, png_path=png_path)
    req = urllib.request.Request(
        PINTEREST_API_V5_PINS_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-PinterestV5/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
        pin_id = str(body.get("id") or "")
        rec = {
            "division": div_u,
            "date": date_str,
            "topic_id": spec["topic_id"],
            "pin_id": pin_id,
            "board_id": board_id,
            "link": spec["link"],
            "title": spec["title"],
            "status": "published_v5_live",
            "published_at_kst": dt.datetime.now(KST).isoformat(),
        }
        ledger.setdefault("pins", []).append(rec)
        ledger["pins"] = ledger["pins"][-250:]
        save_pin_ledger(ledger, ledger_path)
        return {"ok": True, "status": "published_v5_live", "pin_id": pin_id, "division": div_u, "link": spec["link"]}
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="replace")[:240]
        return {"ok": False, "http_error": int(e.code), "body": err_txt, "division": div_u}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}", "division": div_u}


def run_5div_pinterest_batch(
    date_str: str = "",
    divs: Tuple[str, ...] = DIVISION_ORDER,
    dry_run: bool = False,
    out_dir: Path = PIN_OUT_DIR,
    ledger_path: Path = PIN_LEDGER_PATH,
) -> Dict[str, Any]:
    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    week_seed = dt.datetime.now(KST).isocalendar().week
    matrix_db = json.loads(MATRIX_PATH.read_text(encoding="utf-8")) if MATRIX_PATH.exists() else None
    results: List[Dict[str, Any]] = []

    for div_u in divs:
        spec = build_pin_spec(div_u, date_str=today, week_seed=week_seed, matrix_db=matrix_db)
        png_path = out_dir / f"{today}_{div_u}_{spec['topic_id']}_1000x1500.png"
        render_pin_png_1000x1500(spec, png_path)
        pub = publish_pin_v5(div_u, spec, png_path, dry_run=dry_run, ledger_path=ledger_path)
        results.append({
            "division": div_u,
            "topic_id": spec["topic_id"],
            "title": spec["title"],
            "link": spec["link"],
            "png_path": str(png_path),
            "publish": pub,
        })

    return {
        "ok": all(bool((r.get("publish") or {}).get("ok")) for r in results),
        "date": today,
        "dry_run": dry_run,
        "pins": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Dream Company Official Pinterest REST API v5 Publisher (5 Divisions)")
    parser.add_argument("--dry-run", action="store_true", help="Render 5x 1000x1500 PNGs & validate v5 payloads without API calls")
    parser.add_argument("--date", type=str, default="", help="Override YYYY-MM-DD date")
    args = parser.parse_args()

    res = run_5div_pinterest_batch(date_str=args.date, dry_run=args.dry_run)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
