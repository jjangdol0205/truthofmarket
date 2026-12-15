#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/caption_check.py
================================================================================
Dream Company — Module 0 Core Gate:
  1. Cross-platform Font Loader (Windows + Ubuntu GHA; ZERO hardcoded pickle-hwp)
  2. Atomic-Token CJK/EN Line Wrapper (protects `600万円`, `-27.8%`, `3.32%`, `4'6"`
     from mid-token breaks; Fail-Closed instead of clipping below min font size)
  3. Instagram 5-Rule Caption Gate (`check_ig_caption_5rules`):
     - R1: Line 1 has ZERO `http`, `.com`, `.co.kr`, `/go/`, `프로필 링크`, `link in bio`
     - R2: Line 1 <= 60 characters
     - R3: Body includes save trigger (`저장`, `save`, `保存`)
     - R4: 5th non-empty line (final line) MUST contain clickable `@own_handle` +
           profile top link tap cue
     - R5: Series tags (`[Ep.N]`/`[제N편]`/`[第N回]`), disclaimers, and `#hashtags`
           MUST sit strictly on/above Line 4 (NEVER end caption on Line 5)
     - #70 Guard: ZERO paid tier price pre-exposure (`$9`/`$8.99`/`¥1,480`/`9,900원`...)
  4. Post-Publish Instagram Graph API Readback Verifier (`verify_ig_post_readback_graph_api`)
================================================================================
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


class CaptionGateBlockedError(ValueError):
    """Fail-Closed error raised when an Instagram caption violates R1-R5 or #70."""


class TextOverflowBlockedError(ValueError):
    """Fail-Closed error raised when text cannot fit inside a box at min_font_size."""


OWN_IG_HANDLES: Dict[str, str] = {
    "TOM": "@truthofmarket",
    "KFG": "@kisfitglobal",
    "GBA": "@getbreakai",
    "HERO": "@paradise_hero1",
    "KFK": "@kids_fit1",
}

CANONICAL_LINE5_CTA: Dict[str, str] = {
    "TOM": "👉 Tap @truthofmarket → click the top bio link for your free 60-sec check",
    "KFG": "👉 Tap @kisfitglobal → click the top bio link for your free 30-sec US CDC check",
    "GBA": "👉 @getbreakai をタップ → プロフィール欄のリンクから30秒無料確認",
    "HERO": "👉 @paradise_hero1 누르시고 프로필 상단 파란 글씨에서 백운호 무료 완곡·꽃카드 받으세요",
    "KFK": "👉 @kids_fit1 터치 → 프로필 상단 링크에서 광고 없이 1분 무료 예상키 확인",
}

DEFAULT_LINE4_META: Dict[str, str] = {
    "TOM": "[Ep.1] Educational ETF statistics only (not financial advice). #RetirementPlanning #SMH #SGOV",
    "KFG": "[Ep.1] Educational US CDC 2000 reference only (not medical advice). #ChildGrowth #USCDC",
    "GBA": "[第1回] 2000〜2025年公開統計の教育目的解説（投資助言ではありません） #新NISA #老後資金",
    "HERO": "[제1편] AI 가상 트로트 가수 백운호 · 광고 0초 무료 사랑방 #백운호 #트로트 #시니어라디오",
    "KFK": "[제1편] 질병관리청 2017 공식 통계 참고용 (의료 행위 아님 · 상업 광고 0건) #초등키성장 #성장도표",
}

# Module 0 Atomic Token Regex (prevents breaking numbers + units like `600万円`, `-27.8%`, `3.32%`, `24ヶ月`, `50/50`)
ATOMIC_TOKEN_RE = re.compile(
    r"\d[\d,.\-]*[万円%歳ヶ月年cmkgftinmo\+]+|\d+:\d+|\d+/\d+|\$[\d,.]+[KMBkmb]?|¥[\d,]+|[A-Za-z0-9@._\-+/]+",
    flags=re.UNICODE,
)
NO_LINE_START_PUNCT = frozenset("。、，．・：；！？）」』】〉》％%.,:;!?)")

R1_FORBIDDEN_LINK_RE = re.compile(
    r"(?:https?://|\.com\b|\.co\.kr\b|/go/|프로필\s*링크|link\s+in\s+bio|bio\s+link|プロフィール欄のリンク)",
    flags=re.IGNORECASE,
)
R3_SAVE_TRIGGER_RE = re.compile(r"(?:저장|save|保存)", flags=re.IGNORECASE)
R4_PROFILE_CUE_RE = re.compile(
    r"(?:bio\s+link|profile|프로필|プロフィール|파란\s*글씨|상단\s*링크|リンク)",
    flags=re.IGNORECASE,
)
R5_SERIES_OR_TAG_RE = re.compile(
    r"(?:\[Ep\.\s*\d+\]|\[제\s*\d+\s*편\]|\[第\s*\d+\s*回\]|#[A-Za-z0-9가-힣ぁ-んァ-ヶ一-龥_]+)",
    flags=re.IGNORECASE,
)
R5_DISCLAIMER_RE = re.compile(
    r"(?:not\s+financial\s+advice|not\s+medical\s+advice|投資助言ではありません|의료\s*진단\s*아님|교육\s*목적)",
    flags=re.IGNORECASE,
)
DIRECTIVE70_PRICE_PREEXPOSURE_RE = re.compile(
    r"(?:\$8\.99|\$19\.99|\$49(?:\.00)?\b|\$9\b|\$29\b|\$199\b|"
    r"¥1,480|¥4,400|¥29,800|1,480円|4,400円|29,800円|"
    r"9,900원|19,900원|39,000원|25,000원)",
    flags=re.IGNORECASE,
)
HOLLOW_ADJECTIVES_RE = re.compile(
    r"(?:정밀한|체계적인|최고의|혁신적인|프리미엄|最適|\b(?:comprehensive|ultimate|revolutionary|world[- ]class|premium)\b)",
    flags=re.IGNORECASE,
)
FORBIDDEN_SANCTUARY_RE = re.compile(
    r"(?:최저가|특가|할인율|폭탄세일|lemonsqueezy|황영웅|임영웅|t\.me/)",
    flags=re.IGNORECASE,
)
HANGUL_RE = re.compile(r"[\uAC00-\uD7A3]")


def load_cross_platform_font(
    lang: str,
    size: int,
    bold: bool = False,
    serif: bool = False,
) -> ImageFont.FreeTypeFont:
    """
    Cross-platform font loader (Windows local + Ubuntu GitHub Actions).
    ZERO hardcoded `/usr/share/fonts/pickle-hwp/...` paths.
    """
    lg = str(lang or "en").lower().strip()
    candidates: List[str] = []
    if lg == "ko":
        candidates = [
            r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf",
            r"C:\Windows\Fonts\NotoSansKR-VF.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        ]
    elif lg == "ja":
        candidates = [
            r"C:\Windows\Fonts\YuGothB.ttc" if bold else r"C:\Windows\Fonts\YuGothM.ttc",
            r"C:\Windows\Fonts\meiryob.ttc" if bold else r"C:\Windows\Fonts\meiryo.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        ]
    else:
        if serif:
            candidates = [
                r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
                r"C:\Windows\Fonts\timesbd.ttf" if bold else r"C:\Windows\Fonts\times.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            ]
        else:
            candidates = [
                r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
                r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=int(size))
            except Exception:
                continue
    return ImageFont.load_default()


def tokenize_with_atomic_numbers(text: str) -> List[str]:
    """Splits text into display tokens while keeping numeric-unit atoms intact."""
    tokens: List[str] = []
    pos = 0
    s = str(text or "")
    for m in ATOMIC_TOKEN_RE.finditer(s):
        if m.start() > pos:
            tokens.extend(list(s[pos : m.start()]))
        tokens.append(m.group(0))
        pos = m.end()
    if pos < len(s):
        tokens.extend(list(s[pos:]))
    return tokens


def wrap_text_atomic_tokens(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_w: int,
    max_lines: Optional[int] = None,
    lang: str = "en",
    min_font_size: Optional[int] = None,
    start_font_size: Optional[int] = None,
    bold: bool = False,
    serif: bool = False,
) -> Tuple[List[str], ImageFont.FreeTypeFont]:
    """
    Wraps text with Module 0 atomic-token protection (`600万円`, `-27.8%`, `3.32%` NEVER split!).
    If `max_lines` and `min_font_size` are supplied, shrinks cleanly down to `min_font_size`;
    if it STILL overflows, raises `TextOverflowBlockedError` (Fail-Closed, NEVER clips!).
    """
    def _wrap_once(fnt: ImageFont.FreeTypeFont) -> List[str]:
        out: List[str] = []
        for para in str(text or "").splitlines():
            p = para.strip()
            if not p:
                continue
            has_cjk = bool(re.search(r"[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]", p))
            if has_cjk:
                toks = tokenize_with_atomic_numbers(p)
                cur = ""
                for tok in toks:
                    if tok == " " and not cur:
                        continue
                    test = cur + tok
                    if draw.textlength(test, font=fnt) <= max_w or not cur:
                        cur = test
                    elif len(tok) == 1 and tok in NO_LINE_START_PUNCT:
                        cur = test
                    else:
                        out.append(cur.strip())
                        cur = tok.lstrip()
                if cur.strip():
                    out.append(cur.strip())
            else:
                cur = ""
                for word in p.split(" "):
                    if not word:
                        continue
                    test = f"{cur} {word}".strip()
                    if draw.textlength(test, font=fnt) <= max_w or not cur:
                        cur = test
                    else:
                        out.append(cur)
                        cur = word
                if cur:
                    out.append(cur)
        return out

    cur_font = font
    cur_size = start_font_size or getattr(font, "size", 32)
    lines = _wrap_once(cur_font)
    if max_lines is None:
        return lines, cur_font

    while True:
        fits_lines = len(lines) <= max_lines
        fits_width = all(draw.textlength(ln, font=cur_font) <= max_w + 2 for ln in lines)
        if fits_lines and fits_width:
            return lines, cur_font
        if min_font_size is None or cur_size <= min_font_size:
            raise TextOverflowBlockedError(
                f"[MODULE0_TEXT_OVERFLOW_BLOCKED] Cannot fit text in {max_lines} lines x {max_w}px "
                f"at min_font_size={min_font_size} (lines={len(lines)}): {text[:60]!r}"
            )
        cur_size = max(min_font_size, cur_size - 2)
        cur_font = load_cross_platform_font(lang, cur_size, bold=bold, serif=serif)
        lines = _wrap_once(cur_font)


def check_ig_caption_5rules(div: str, caption: str) -> Dict[str, Any]:
    """
    Fail-Closed Instagram Caption Gate (Module 0 R1-R5 + Directive #70 Price Lock):
      - R1: Line 1 has ZERO links / domains / '프로필 링크' / 'link in bio'
      - R2: Line 1 <= 60 characters
      - R3: Body includes save-intent word ('저장' / 'save' / '保存')
      - R4: 5th non-empty line (AND final line) contains own `@handle` + profile top link cue
      - R5: Series tag (`[Ep.N]`/`[제N편]`/`[第N回]`), disclaimers, and `#hashtags` sit on/above Line 4
      - #70: ZERO paid price pre-exposure, ZERO hollow adjectives, ZERO sanctuary violations
    """
    div_u = str(div or "").upper().strip()
    own_handle = OWN_IG_HANDLES.get(div_u, "")
    raw = str(caption or "").strip()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    errors: List[str] = []

    if not own_handle:
        errors.append(f"UNKNOWN_DIV:{div_u}")
    if len(lines) < 5:
        errors.append(f"LINE_COUNT_LT_5(got={len(lines)},need=5)")

    line1 = lines[0] if lines else ""
    if R1_FORBIDDEN_LINK_RE.search(line1):
        errors.append(f"R1_LINE1_LINK_OR_BIO_FORBIDDEN:{line1[:50]}")
    if len(line1) > 60:
        errors.append(f"R2_LINE1_TOO_LONG(len={len(line1)}>60)")

    body_text = "\n".join(lines[:4])
    if not R3_SAVE_TRIGGER_RE.search(raw):
        errors.append("R3_MISSING_SAVE_TRIGGER(저장/save/保存)")

    line5 = lines[4] if len(lines) >= 5 else ""
    final_line = lines[-1] if lines else ""
    if own_handle and own_handle.lower() not in line5.lower():
        errors.append(f"R4_LINE5_MISSING_OWN_HANDLE(expected={own_handle},got={line5[:60]})")
    if line5 and not R4_PROFILE_CUE_RE.search(line5):
        errors.append(f"R4_LINE5_MISSING_PROFILE_CLICK_CUE:{line5[:60]}")
    if len(lines) != 5 or (own_handle and own_handle.lower() not in final_line.lower()):
        errors.append(f"R5_CAPTION_MUST_END_ON_LINE5_CTA(total_lines={len(lines)},final={final_line[:50]})")
    if line5 and (R5_SERIES_OR_TAG_RE.search(line5) or R5_DISCLAIMER_RE.search(line5)):
        errors.append(f"R5_TAGS_OR_DISCLAIMER_FORBIDDEN_ON_LINE5:{line5[:60]}")

    if DIRECTIVE70_PRICE_PREEXPOSURE_RE.search(raw):
        m = DIRECTIVE70_PRICE_PREEXPOSURE_RE.search(raw)
        errors.append(f"DIRECTIVE70_PRICE_PREEXPOSURE_FORBIDDEN:{m.group(0) if m else ''}")
    if HOLLOW_ADJECTIVES_RE.search(raw):
        m = HOLLOW_ADJECTIVES_RE.search(raw)
        errors.append(f"HARRY_DRY_HOLLOW_ADJECTIVE:{m.group(0) if m else ''}")
    if FORBIDDEN_SANCTUARY_RE.search(raw):
        m = FORBIDDEN_SANCTUARY_RE.search(raw)
        errors.append(f"FORBIDDEN_SANCTUARY_TERM:{m.group(0) if m else ''}")
    if div_u in ("TOM", "KFG", "GBA") and HANGUL_RE.search(raw):
        errors.append("ZERO_HANGUL_VIOLATION_GLOBAL_DIV")

    return {
        "ok": len(errors) == 0,
        "division": div_u,
        "own_handle": own_handle,
        "line_count": len(lines),
        "line1_len": len(line1),
        "line5": line5,
        "errors": errors,
    }


def _strip_r1_forbidden_and_clamp(text: str, max_len: int = 58) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    s = R1_FORBIDDEN_LINK_RE.sub("", s).strip(" -|·→:")
    s = DIRECTIVE70_PRICE_PREEXPOSURE_RE.sub("", s)
    s = HOLLOW_ADJECTIVES_RE.sub("", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    if len(s) <= max_len:
        return s
    # Clamp cleanly on word/punctuation boundary without ellipsis truncation
    cut = s[:max_len]
    for sep in ("?", "!", ".", "。", " ", ","):
        idx = cut.rfind(sep)
        if idx >= int(max_len * 0.62):
            return cut[: idx + (1 if sep in "?!.。" else 0)].strip(" ,-:")
    return cut.strip()


def build_canonical_5line_ig_caption(
    div: str,
    hook_l1: str,
    body_l2: str,
    save_l3: str = "",
    meta_l4: str = "",
) -> str:
    """
    Deterministically assembles a 5-line Instagram caption guaranteed to pass R1-R5 + #70:
      Line 1: <= 60 char pure hook (zero links)
      Line 2: Concrete numeric / scene takeaway
      Line 3: Save trigger ('저장'/'Save'/'保存') + calm reflection question
      Line 4: Series tag + educational disclaimer + hashtags (strictly above Line 5)
      Line 5: Clickable `@own_handle` profile-top-link CTA
    """
    div_u = str(div or "").upper().strip()
    if div_u not in CANONICAL_LINE5_CTA:
        raise CaptionGateBlockedError(f"Unsupported IG division: {div_u}")

    l1 = _strip_r1_forbidden_and_clamp(hook_l1, max_len=58)
    if not l1:
        defaults_l1 = {
            "TOM": "One -25% year at age 60: 56 months vs 17 months.",
            "KFG": "Two 10-year-olds at 4 ft 6 in: 3.1 inches apart.",
            "GBA": "50代の新NISA、暴落時の回復差は56ヶ月と19ヶ月。",
            "HERO": "밤늦도록 재봉틀 돌리던 엄마, 백운호 위로곡으로 안아드립니다.",
            "KFK": "초등 3학년 책상 밑 발이 떠 있나요? 오늘 밤 확인하세요.",
        }
        l1 = defaults_l1[div_u]

    l2 = re.sub(r"\s+", " ", str(body_l2 or "")).strip()
    # Rewrite YouTube-only directional cues ("below link" / "下のリンク" / "아래 링크") cleanly to IG bio language
    for _yt_pat, _ig_rep in (
        (r"下のリンクから", "プロフィール欄のリンクから"),
        (r"下のリンク", "プロフィール欄のリンク"),
        (r"説明欄(?:の\d*番?リンク)?", "プロフィール欄のリンク"),
        (r"\bat\s+the\s+link\s+below\b", "via the top profile link"),
        (r"\bthe\s+link\s+below\b", "the top profile link"),
        (r"\blink\s+below\b", "profile link"),
        (r"아래\s*링크에서", "프로필 상단 링크에서"),
        (r"아래\s*링크", "프로필 상단 링크"),
    ):
        l2 = re.sub(_yt_pat, _ig_rep, l2, flags=re.IGNORECASE)
    l2 = DIRECTIVE70_PRICE_PREEXPOSURE_RE.sub("", l2)
    l2 = HOLLOW_ADJECTIVES_RE.sub("", l2)
    l2 = re.sub(r"\s{2,}", " ", l2).strip()
    if not l2:
        l2 = l1

    l3 = re.sub(r"\s+", " ", str(save_l3 or "")).strip()
    l3 = DIRECTIVE70_PRICE_PREEXPOSURE_RE.sub("", l3)
    l3 = HOLLOW_ADJECTIVES_RE.sub("", l3).strip()
    if not l3 or not R3_SAVE_TRIGGER_RE.search(l3):
        defaults_l3 = {
            "TOM": "Save this 2000-2025 comparison chart before your next rebalance review.",
            "KFG": "Save this US CDC chart for your child's next well-child checkup.",
            "GBA": "暴落時の見直し用に保存して、ご家庭の安全資金ラインをご確認ください。",
            "HERO": "마음에 남으셨다면 저장해 두시고 가족 단톡방에도 따뜻하게 나눠보세요.",
            "KFK": "오늘 저녁 체크용으로 저장해 두시고 아이 자세와 수면 리듬을 살펴보세요.",
        }
        l3 = defaults_l3[div_u]

    l4 = re.sub(r"\s+", " ", str(meta_l4 or "")).strip() or DEFAULT_LINE4_META[div_u]
    l4 = DIRECTIVE70_PRICE_PREEXPOSURE_RE.sub("", l4)
    l4 = HOLLOW_ADJECTIVES_RE.sub("", l4).strip()

    l5 = CANONICAL_LINE5_CTA[div_u]
    caption = "\n".join([l1, l2, l3, l4, l5])
    chk = check_ig_caption_5rules(div_u, caption)
    if not chk["ok"]:
        raise CaptionGateBlockedError(f"[CAPTION_CHECK_FAILED] {div_u}: {chk['errors']}")
    return caption


def verify_ig_post_readback_graph_api(
    div: str,
    media_id: str,
    access_token: str,
    expected_slide_count: Optional[int] = None,
    http_getter: Optional[Callable[[str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Post-Publish Instagram Graph API Readback Verifier:
      GET https://graph.facebook.com/v21.0/{media_id}?fields=id,caption,media_type,permalink,timestamp,children{id,media_type}
    Verifies live existence, caption R1-R5 integrity, and (for carousels) exact 5-child count.
    """
    div_u = str(div or "").upper().strip()
    mid = str(media_id or "").strip()
    tok = str(access_token or "").strip()
    if not mid:
        return {"ok": False, "error": "missing_media_id", "division": div_u}
    if not tok and http_getter is None:
        return {"ok": False, "error": "missing_access_token", "division": div_u, "media_id": mid}

    fields = "id,caption,media_type,permalink,timestamp,is_ai_generated,children{id,media_type}"
    url = f"https://graph.facebook.com/v22.0/{urllib.parse.quote(mid)}?fields={urllib.parse.quote(fields)}&access_token={urllib.parse.quote(tok)}"
    try:
        if http_getter is not None:
            data = http_getter(url)
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "DreamCompany-IGReadback/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:240]
        return {"ok": False, "division": div_u, "media_id": mid, "http_error": int(e.code), "body": body}
    except Exception as exc:
        return {"ok": False, "division": div_u, "media_id": mid, "error": f"{type(exc).__name__}:{str(exc)[:180]}"}

    live_id = str(data.get("id") or "")
    live_caption = str(data.get("caption") or "")
    media_type = str(data.get("media_type") or "")
    permalink = str(data.get("permalink") or "")
    is_ai_generated = data.get("is_ai_generated") if isinstance(data.get("is_ai_generated"), bool) else None
    children = ((data.get("children") or {}).get("data") or []) if isinstance(data.get("children"), dict) else []

    cap_check = check_ig_caption_5rules(div_u, live_caption) if live_caption else {"ok": False, "errors": ["EMPTY_LIVE_CAPTION"]}
    child_ok = True
    if expected_slide_count is not None:
        child_ok = len(children) == int(expected_slide_count)

    readback_ok = bool(live_id == mid and cap_check["ok"] and child_ok)
    return {
        "ok": readback_ok,
        "division": div_u,
        "media_id": live_id or mid,
        "media_type": media_type,
        "permalink": permalink,
        "timestamp": str(data.get("timestamp") or ""),
        "is_ai_generated": is_ai_generated,
        "children_count": len(children),
        "expected_slide_count": expected_slide_count,
        "children_ok": child_ok,
        "caption_gate": cap_check,
    }


if __name__ == "__main__":
    # Built-in deterministic self-test across all 5 divisions
    for d in ("TOM", "KFG", "GBA", "HERO", "KFK"):
        c = build_canonical_5line_ig_caption(d, "", "2000-2025 empirical data check.")
        chk = check_ig_caption_5rules(d, c)
        assert chk["ok"], f"{d} failed: {chk}"
    print(json.dumps({"ok": True, "self_test": "5div_caption_5rules_PASS"}, ensure_ascii=False))
