"""
Dream Company — Instagram Reels & Carousel Deliverables Publisher (Official Meta Graph API v22.0)
- Pulls pre-verified media & captions directly from public R2 staging (`https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev`)
- Reels: Meta Official Resumable Upload (`upload_type=resumable` -> `rupload.facebook.com`) FIRST,
  with safe fallback to verified R2 `video_url` ONLY if `upload_type=resumable` is unsupported by account type.
- Carousel: 5 child `is_carousel_item=true` containers -> poll all 5 `FINISHED` -> parent `CAROUSEL` -> `media_publish`.
- Strict Meta 4-Rule Safety: ZERO auto-comments, ZERO retry storm on OAuthException, ZERO secrets echoed,
  strict compliance assertions across TOM / KFG / GBA / HERO / KFK.
"""
from __future__ import annotations

import argparse
import datetime as dt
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

_CLOUD_DIR = Path(__file__).resolve().parent
if str(_CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(_CLOUD_DIR))
from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

R2_BASE = os.environ.get("R2_STAGING_BASE_URL", "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev").rstrip("/")
GRAPH_API_BASE = "https://graph.facebook.com/v22.0"
DEFAULT_IS_AI_GENERATED = True
DEFAULT_DELIVERABLE_DATE = "2026-12-10"
CAPTIONS_MD_REL = f"reels_{DEFAULT_DELIVERABLE_DATE}/captions_and_threads_{DEFAULT_DELIVERABLE_DATE}.md"

MARKET_JSON_URLS: Dict[str, str] = {
    "TOM": "https://truthofmarket.com/data/smh_fg_latest.json",
    "GBA": "https://getbreakai.com/data/smh_fg_latest.json",
}

LIVE_MARKET_FALLBACK_PARAGRAPH: Dict[str, str] = {
    "TOM": (
        "Check today's live SMH Fear & Greed score, ETF closes, and 24-month T-Bill cushion math "
        "in real time via @truthofmarket profile link (truthofmarket.com)."
    ),
    "GBA": (
        "最新の米国半導体SMH 恐怖と強欲指数およびETF終値は @getbreakai プロフィール（getbreakai.com/jp/）"
        "にてリアルタイムで確認できます。"
    ),
}

REELS_FILE_PREFIX: Dict[str, str] = {
    "TOM": "tom_truthofmarket",
    "KFG": "kfg_kisfitglobal",
    "GBA": "gba_getbreakai",
    "HERO": "hero_paradise",
    "KFK": "kfk_kidsfit",
}


def get_reels_captions_rel(target_date: str = DEFAULT_DELIVERABLE_DATE) -> str:
    return f"reels_{target_date}/captions_and_threads_{target_date}.md"


def get_reels_mp4_rel(unit: str, target_date: str = DEFAULT_DELIVERABLE_DATE) -> str:
    u = unit.upper()
    return f"reels_{target_date}/{REELS_FILE_PREFIX[u]}_{target_date}.mp4"


REELS_MP4_REL: Dict[str, str] = {
    u: get_reels_mp4_rel(u, DEFAULT_DELIVERABLE_DATE) for u in REELS_FILE_PREFIX
}

CAROUSEL_SLIDES_REL: Dict[str, List[str]] = {
    "TOM": [
        "carousels_2026-12-12/tom_carousel_2026-12-12/slide_01_hook.png",
        "carousels_2026-12-12/tom_carousel_2026-12-12/slide_02_sequence_math.png",
        "carousels_2026-12-12/tom_carousel_2026-12-12/slide_03_sgov_buffer.png",
        "carousels_2026-12-12/tom_carousel_2026-12-12/slide_04_smh_fear_table.png",
        "carousels_2026-12-12/tom_carousel_2026-12-12/slide_05_cta.png",
    ],
    "KFG": [
        "carousels_2026-12-12/kfg_carousel_2026-12-12/slide_01_hook.png",
        "carousels_2026-12-12/kfg_carousel_2026-12-12/slide_02_formula_spread.png",
        "carousels_2026-12-12/kfg_carousel_2026-12-12/slide_03_cdc_percentile.png",
        "carousels_2026-12-12/kfg_carousel_2026-12-12/slide_04_parent_checklist.png",
        "carousels_2026-12-12/kfg_carousel_2026-12-12/slide_05_cta.png",
    ],
    "GBA": [
        "carousels_2026-12-12/gba_carousel_2026-12-12/slide_01_hook.png",
        "carousels_2026-12-12/gba_carousel_2026-12-12/slide_02_withdrawal_order.png",
        "carousels_2026-12-12/gba_carousel_2026-12-12/slide_03_4pct_sequence_risk.png",
        "carousels_2026-12-12/gba_carousel_2026-12-12/slide_04_smh_12_table.png",
        "carousels_2026-12-12/gba_carousel_2026-12-12/slide_05_cta.png",
    ],
    "HERO": [
        "carousels_2026-12-12/hero_carousel_2026-12-12/slide_01_hook.png",
        "carousels_2026-12-12/hero_carousel_2026-12-12/slide_02_story_steps.png",
        "carousels_2026-12-12/hero_carousel_2026-12-12/slide_03_free_song_card.png",
        "carousels_2026-12-12/hero_carousel_2026-12-12/slide_04_concert_essentials.png",
        "carousels_2026-12-12/hero_carousel_2026-12-12/slide_05_cta.png",
    ],
    "KFK": [
        "carousels_2026-12-12/kfk_carousel_2026-12-12/slide_01_hook.png",
        "carousels_2026-12-12/kfk_carousel_2026-12-12/slide_02_parent_formula_gap.png",
        "carousels_2026-12-12/kfk_carousel_2026-12-12/slide_03_bone_age_percentile.png",
        "carousels_2026-12-12/kfk_carousel_2026-12-12/slide_04_1min_checklist.png",
        "carousels_2026-12-12/kfk_carousel_2026-12-12/slide_05_cta.png",
    ],
}

CAROUSEL_CAPTIONS: Dict[str, str] = {
    "TOM": (
        "Your crash rule should fit on one page. Swipe all 5 cards and save before volatility tests your retirement plan.\n\n"
        "Live US market snapshot ({{AS_OF_DATE}}): SMH Fear & Greed {{FG_SCORE}}/100 ({{FG_LABEL_EN}} · SMH {{SMH_PRICE}} · XLV {{XLV_PRICE}} · SGOV {{SGOV_PRICE}} at {{SGOV_YIELD}}).\n\n"
        "How many months of living expenses do you keep outside stocks — 12 months or 24 months? Drop 12 or 24 below.\n\n"
        "Free 30s SMH x XLV Stress Test -> @truthofmarket bio (truthofmarket.com)\n\n"
        "Educational only, not financial advice.\n\n"
        "#RetirementPlanning #SequenceRisk #TreasuryBills #WealthPreservation"
    ),
    "KFG": (
        "Among 100 kids the same age, where is yours? Swipe all 5 cards and save before your next pediatric checkup.\n\n"
        "The classic (Dad + Mom ± 5\") ÷ 2 formula swings ±3.3 inches (±8.5 cm) — exact age-in-months US CDC 2000 percentiles plus annual growth speed tell the real story.\n\n"
        "What are Mom and Dad's heights in your family? Share below.\n\n"
        "Free 30s US CDC Percentile Check (zero supplement ads) -> @kisfitglobal bio (kisfitglobal.com)\n\n"
        "Educational guide based on US CDC 2000 charts. Not medical advice.\n\n"
        "#ChildGrowth #USCDC #GrowthChart #ParentingTips"
    ),
    "GBA": (
        "新NISA 2,000万円、暴落時の取り崩し順番を5枚にまとめました。暴落前に見返せるよう保存してお使いください。\n\n"
        "米国市場の最新数値（{{AS_OF_DATE}}終値時点）：半導体SMH 恐怖と強欲指数 {{FG_SCORE}}/100（{{FG_LABEL_JA}} · SMH {{SMH_PRICE}} / XLV {{XLV_PRICE}} / SGOV {{SGOV_PRICE}} · 利回り {{SGOV_YIELD}}参考）。\n\n"
        "老後の暴落対策、①株100%派 ですか？ ②24ヶ月安全資金派 ですか？コメントで教えてください。\n\n"
        "無料30秒・新NISA安全クッション確認 -> @getbreakai プロフィール (getbreakai.com/jp/)\n\n"
        "※2000-2025年公開データに基づく教育用統計であり、投資助言ではありません。\n\n"
        "#新NISA #老後資金 #資産取り崩し #個人向け国債"
    ),
    "HERO": (
        "매주 금요일 저녁 6시 백운호의 사랑방 사연 라디오 안내를 큰글씨 5장에 담았습니다. 잊지 않게 저장해 두세요.\n\n"
        "회원가입 없이, 중간 광고 없이 백운호의 사랑방에서 〈어머니의 봄날〉 2분 45초 무료 완곡과 매일 아침 카톡 안부 꽃카드를 바로 즐기실 수 있습니다.\n\n"
        "어머님께 꼭 전해드리고 싶은 한마디가 있다면 댓글로 남겨주세요.\n\n"
        "무료 완곡·사연·아침 꽃카드 단일 링크 -> @paradise_hero1 프로필 (paradise-hero.com)\n\n"
        "AI 가상 트로트 가수 백운호 창작 라디오\n\n"
        "※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다.\n\n"
        "#백운호 #백운호의사랑방 #어머니의봄날 #사연라디오 #아침안부꽃카드"
    ),
    "KFK": (
        "아빠 170·엄마 158인데 예상키 180? 소아과·성장클리닉 방문 전 저장해 두고 5장을 넘겨 확인해 보세요.\n\n"
        "부모 키 평균 공식(170.5cm)은 원래 ±8.5cm(162~179cm) 오차 폭을 갖습니다. 개월 수 질병관리청 2017 백분위와 뼈나이 ±2년 시차, 연간 성장속도를 함께 살피는 것이 핵심입니다.\n\n"
        "우리 집 부모님 키와 아이 현재 나이는 어떻게 되시나요? 댓글로 나눠주세요.\n\n"
        "상업성 영양제 광고 0건 · 1분 무료 백분위·예상키 확인 -> @kids_fit1 프로필 상단 링크 (kidsfit.co.kr)\n\n"
        "※ 질병관리청 2017 공개 성장도표 기준 비의료 교육 정보이며 소아청소년과 전문의의 의학적 상담을 대신하지 않습니다.\n\n"
        "#아이키성장 #예상키확인 #질병관리청성장도표 #뼈나이시차"
    ),
}

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
OWN_DOMAINS_RE = re.compile(
    r"\b(?:truthofmarket\.com|kisfitglobal\.com|getbreakai\.com|paradise-hero\.com|kidsfit\.co\.kr)\b",
    flags=re.IGNORECASE,
)
SINGLE_NEWLINE_RE = re.compile(r"(?<!\n)\n(?!\n)")
UNIT_ORDER = ["TOM", "KFG", "GBA", "HERO", "KFK"]
# Standing Directive #82 ([FOCUS-2-BIZ-01]): KFK & TOM are active focus divisions; KFG/GBA/HERO are frozen maintenance.
ACTIVE_FOCUS_UNITS = frozenset({"KFK", "TOM"})
FROZEN_MAINTENANCE_UNITS = frozenset({"KFG", "GBA", "HERO"})
OAUTH_OR_RATE_ERROR_CODES = frozenset({190, 4, 17, 32, 613})
_TEMP_TUNNEL_HOST_SUFFIXES = (".trycloudflare.com", ".ngrok.io", ".ngrok-free.app", ".loca.lt")

# Directive #C Follow-up (2026-12-17): Synced with $0 official Graph API IG Comment->DM Webhook
# (`https://api.truthofmarket.com/api/webhook/meta-ig-comments`).
# STRICTLY effective ONLY for >= 2026-12-18 new evergreen IG Reels captions (0B untouched on 12/14~17!).
IG_DM_KEYWORD_CTA_START_DATE = "2026-12-18"
IG_DM_KEYWORD_CTA_BY_DIV: Dict[str, str] = {
    "TOM": "Comment 'check' below for the free 60s retirement stress-test link (sent right away).",
    "KFG": "Comment 'chart' below for the free 30s US CDC percentile chart link (sent right away).",
    "GBA": "コメントで『診断』と送っていただければ、無料30秒チェックのご案内をすぐにお届けします。",
    "HERO": "댓글에 '링크' 남겨주시면 백운호 무료 완곡·아침 꽃카드 바로가기를 바로 보내드립니다.",
    "KFK": "댓글에 '링크' 남겨주시면 질병관리청 2017 무료 1분 예상키·백분위 참고를 바로 보내드립니다.",
}
_IG_DM_KEYWORD_DETECT_RE: Dict[str, re.Pattern] = {
    "TOM": re.compile(r"comment\s+['\"“”]?check['\"“”]?", re.I),
    "KFG": re.compile(r"comment\s+['\"“”]?chart['\"“”]?", re.I),
    "GBA": re.compile(r"コメントで[『「'\" ]?診断[』」'\" ]?"),
    "HERO": re.compile(r"댓글에\s*['\"“”]?링크['\"“”]?\s*남겨주시면"),
    "KFK": re.compile(r"댓글에\s*['\"“”]?링크['\"“”]?\s*남겨주시면"),
}
_PURE_HASHTAG_PARA_RE = re.compile(r"^\s*(?:#[^\s#]+(?:\s+|$))+$")


def apply_ig_dm_keyword_cta_for_date(unit: str, caption: str, target_date: str) -> str:
    """
    Appends the 1-line official comment->DM keyword CTA ONLY when `target_date >= 2026-12-18`.
    Returns `caption` byte-for-byte unchanged for any date < 2026-12-18 (protects 12/14~16 A/B & 12/17 live).
    Idempotent: never double-appends if the division keyword CTA is already present.
    """
    d_str = str(target_date or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d_str) or d_str < IG_DM_KEYWORD_CTA_START_DATE:
        return caption
    u = str(unit or "").strip().upper()
    cta_line = IG_DM_KEYWORD_CTA_BY_DIV.get(u)
    if not cta_line:
        return caption
    norm = normalize_ig_caption(caption)
    if _IG_DM_KEYWORD_DETECT_RE[u].search(norm):
        return norm
    paras = [p.strip() for p in norm.split("\n\n") if p.strip()]
    if paras and _PURE_HASHTAG_PARA_RE.match(paras[-1]):
        paras.insert(-1, cta_line)
    else:
        paras.append(cta_line)
    return normalize_ig_caption("\n\n".join(paras))


def normalize_ig_caption(raw: str) -> str:
    """Preserve paragraph breaks for Instagram feed/reel renderers by promoting single newlines to \\n\\n."""
    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines).strip("\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = SINGLE_NEWLINE_RE.sub("\n\n", text)
    return text


CAROUSEL_CAPTIONS = {unit: normalize_ig_caption(cap) for unit, cap in CAROUSEL_CAPTIONS.items()}


def http_head_ok(url: str, timeout: int = 20) -> Tuple[int, int]:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "DreamCompanyIGPublisher/1.0"})
    last_status = 0
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                clen = int(resp.headers.get("Content-Length") or "0")
                return int(resp.status), clen
        except urllib.error.HTTPError as e:
            last_status = int(e.code)
            if last_status >= 500 and attempt == 0:
                time.sleep(1.5)
                continue
            return last_status, 0
        except (urllib.error.URLError, TimeoutError, OSError):
            last_status = 0
            if attempt == 0:
                time.sleep(1.5)
                continue
            return 0, 0
    return last_status, 0


def http_get_bytes(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "DreamCompanyIGPublisher/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def graph_request(method: str, url: str, form_data: Optional[Dict[str, Any]] = None, timeout: int = 45) -> Tuple[int, Dict[str, Any]]:
    data_bytes = None
    headers = {"User-Agent": "DreamCompanyIGPublisher/1.0"}
    method_up = method.upper()
    if form_data is not None:
        encoded = urllib.parse.urlencode(
            {k: str(v) for k, v in form_data.items()},
            encoding="utf-8",
        ).encode("utf-8")
        if method_up == "GET":
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{encoded.decode('utf-8')}"
        else:
            assert "?" not in url, f"POST graph_request must not carry query params in URL: {url}"
            data_bytes = encoded
            headers["Content-Type"] = "application/x-www-form-urlencoded; charset=utf-8"
    req = urllib.request.Request(url, data=data_bytes, method=method_up, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw_error": raw[:400]}
        return int(e.code), body


def _is_oauth_or_rate_limit_error(status_code: int, body: Any) -> bool:
    """
    Fail-Closed detector for Meta OAuth/permission/rate-limit errors (Meta 4-Rule Safety #4).
    Must NEVER be retried or fallen back.
    """
    if status_code in (401, 403, 429):
        return True
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            etype = str(err.get("type") or "")
            ecode = err.get("code")
            if "OAuthException" in etype or ecode in OAUTH_OR_RATE_ERROR_CODES:
                return True
        dbg = body.get("debug_info")
        if isinstance(dbg, dict):
            dtype = str(dbg.get("type") or "")
            dmsg = str(dbg.get("message") or "")
            dcode = dbg.get("code")
            if "OAuthException" in dtype or dcode in OAUTH_OR_RATE_ERROR_CODES or "oauthexception" in dmsg.lower():
                return True
        raw_err = str(body.get("raw_error") or "")
        if "OAuthException" in raw_err:
            return True
    return False


def _is_permanent_public_r2_https_url(url: str) -> bool:
    """
    Returns True ONLY for permanent public HTTPS media URLs (e.g., https://pub-*.r2.dev/...).
    Strictly rejects *.trycloudflare.com temporary tunnels, non-HTTPS schemes, and localhost/private hosts.
    """
    s = str(url or "").strip()
    if not s:
        return False
    parsed = urllib.parse.urlparse(s)
    if parsed.scheme.lower() != "https":
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or "." not in host:
        return False
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "trycloudflare.com"):
        return False
    if any(host.endswith(sfx) for sfx in _TEMP_TUNNEL_HOST_SUFFIXES):
        return False
    if not (parsed.path or "").strip("/"):
        return False
    return True


def rupload_mp4_bytes(upload_uri: str, access_token: str, mp4_bytes: bytes, timeout: int = 180) -> Tuple[int, Dict[str, Any]]:
    req = urllib.request.Request(
        upload_uri,
        data=mp4_bytes,
        method="POST",
        headers={
            "Authorization": f"OAuth {access_token}",
            "offset": "0",
            "file_size": str(len(mp4_bytes)),
            "Content-Type": "application/octet-stream",
            "User-Agent": "DreamCompanyIGPublisher/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw_error": raw[:400]}
        return int(e.code), body


def fetch_live_market_snapshot(unit: str, timeout: int = 15) -> Optional[Dict[str, str]]:
    """Fetch live SMH Fear & Greed + ETF closing prices right at publish time (Safety Guardrail 1)."""
    u = unit.upper()
    base_url = MARKET_JSON_URLS.get(u)
    if not base_url:
        return None
    url = f"{base_url}?nocache={int(time.time())}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "DreamCompanyIGPublisher/1.1",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        as_of = str(data.get("as_of_date") or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
            raise ValueError(f"Invalid as_of_date: {as_of!r}")
        prices = data.get("prices") or {}
        score = float(data["score"])
        label_en = str(data["label_en"]).strip()
        label_ja = str(data["label_ja"]).strip()
        smh_p = float(prices["SMH"])
        xlv_p = float(prices["XLV"])
        sgov_p = float(prices["SGOV"])
        sgov_y = float(data["sgov_yield_12m_pct"])
        if not label_en or not label_ja:
            raise ValueError("Missing label_en/label_ja")
        return {
            "AS_OF_DATE": as_of,
            "FG_SCORE": f"{score:.1f}",
            "FG_LABEL_EN": label_en,
            "FG_LABEL_JA": label_ja,
            "SMH_PRICE": f"${smh_p:.2f}",
            "XLV_PRICE": f"${xlv_p:.2f}",
            "SGOV_PRICE": f"${sgov_p:.2f}",
            "SGOV_YIELD": f"{sgov_y:.2f}%",
        }
    except Exception as e:
        print(f"[{u}] WARN: Live market JSON unavailable ({e}); using safe date-independent realtime fallback.", flush=True)
        return None


def hydrate_dynamic_market_placeholders(
    unit: str,
    caption: str,
    snapshot: Optional[Dict[str, str]] = None,
    fetch_live: bool = True,
) -> Tuple[str, str]:
    """
    Substitute {{AS_OF_DATE}}, {{FG_SCORE}}, {{FG_LABEL_EN}}, {{FG_LABEL_JA}},
    {{SMH_PRICE}}, {{XLV_PRICE}}, {{SGOV_PRICE}}, {{SGOV_YIELD}} from live site JSON.
    If network fetch fails, NEVER inject stale yesterday numbers — swap placeholder paragraphs
    for a clean, date-independent real-time check sentence.
    """
    u = unit.upper()
    norm = normalize_ig_caption(caption)
    if "{{" not in norm:
        return norm, "static_no_placeholders"

    snap = snapshot if snapshot is not None else (fetch_live_market_snapshot(u) if fetch_live else None)
    if snap:
        hydrated = norm
        for key, val in snap.items():
            hydrated = hydrated.replace(f"{{{{{key}}}}}", str(val))
        return normalize_ig_caption(hydrated), f"live_json:{snap['AS_OF_DATE']}"

    # Safe fallback: replace any paragraph containing unexpanded placeholders with timeless real-time sentence
    fallback_para = LIVE_MARKET_FALLBACK_PARAGRAPH.get(u, "")
    new_paras: List[str] = []
    for para in norm.split("\n\n"):
        if "{{" in para or "}}" in para:
            if fallback_para:
                new_paras.append(fallback_para)
        else:
            new_paras.append(para)
    return normalize_ig_caption("\n\n".join(new_paras)), "safe_realtime_fallback"


def parse_reels_captions_from_md_text(md_text: str, source_label: str = "md") -> Dict[str, str]:
    blocks = re.findall(r"```text\r?\n(.*?)\r?\n```", md_text, flags=re.DOTALL)
    if len(blocks) < 10:
        raise RuntimeError(f"Expected 10 fenced blocks in {source_label}, got {len(blocks)}")
    return {
        "TOM": normalize_ig_caption(blocks[0]),
        "KFG": normalize_ig_caption(blocks[2]),
        "GBA": normalize_ig_caption(blocks[4]),
        "HERO": normalize_ig_caption(blocks[6]),
        "KFK": normalize_ig_caption(blocks[8]),
    }


def parse_reels_captions_from_r2(target_date: str = DEFAULT_DELIVERABLE_DATE, local_dir: Optional[str] = None) -> Dict[str, str]:
    if local_dir:
        local_md = os.path.join(local_dir, f"captions_and_threads_{target_date}.md")
        with open(local_md, "r", encoding="utf-8") as fh:
            return parse_reels_captions_from_md_text(fh.read(), source_label=local_md)
    url = f"{R2_BASE}/{get_reels_captions_rel(target_date)}"
    md_text = http_get_bytes(url, timeout=30).decode("utf-8")
    return parse_reels_captions_from_md_text(md_text, source_label=url)


def audit_live_caption_text(live_caption: str) -> Dict[str, Any]:
    """Post-publish live Graph API caption verification (Safety Guardrail 3)."""
    stripped = OWN_DOMAINS_RE.sub("", live_caption or "")
    return {
        "chars": len(live_caption or ""),
        "has_double_newline": "\n\n" in (live_caption or ""),
        "single_newlines": len(SINGLE_NEWLINE_RE.findall(live_caption or "")),
        "dot_upper_glued": len(re.findall(r"\.[A-Z]", stripped)),
    }


def assert_caption_compliance(unit: str, caption: str) -> None:
    u = unit.upper()
    assert caption.strip(), f"[{u}] Empty caption"
    assert "{{" not in caption and "}}" not in caption, f"[{u}] Unexpanded dynamic placeholder in caption!"
    assert "\r" not in caption, f"[{u}] CR (\\r) found in caption!"
    assert "\n\n" in caption, f"[{u}] Missing paragraph breaks (\\n\\n) in caption!"
    assert not SINGLE_NEWLINE_RE.search(caption), f"[{u}] Single newline found in caption (IG collapses single \\n)!"
    stripped = OWN_DOMAINS_RE.sub("", caption)
    assert not re.search(r"\.[A-Z]", stripped), f"[{u}] Glued '.Capital' pattern found in caption!"
    if u in ("TOM", "KFG", "GBA"):
        assert not HANGUL_RE.search(caption), f"[{u}] Hangul leaked in caption!"
    if u == "TOM":
        assert "not financial advice" in caption.lower()
        assert not re.search(r"\$(?:9|29|199)\b|real\s+cash|claim(?:ing)?\s+at\s+60|60\s+vs\.?\s+65", caption, re.I)
    elif u == "KFG":
        assert "not medical advice" in caption.lower()
        assert not re.search(r"\$(?:8\.99|19\.99|49(?:\.00)?)\b", caption, re.I)
    elif u == "GBA":
        assert "投資助言ではありません" in caption
        assert "【警告】" not in caption
        assert not re.search(r"(?:¥|￥)?(?:1,480|4,400|29,800)\s*円?", caption)
    elif u == "HERO":
        assert "김쌤의 사랑방" not in caption, "[HERO] Forbidden legacy phrase '김쌤의 사랑방' found! Use '백운호의 사랑방'."
        assert "AI 가상 트로트 가수 백운호" in caption
        assert "네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다" in caption
        for bad in ("면역력", "혈압", "혈당", "당뇨", "관절염", "치매", "항암", "치료", "예방", "효능", "개선", "완치", "특효", "기침", "황영웅", "임영웅"):
            assert bad not in caption, f"[HERO] Forbidden MFDS/singer term: {bad}"
    elif u == "KFK":
        assert "비의료" in caption and "질병관리청" in caption
        for bad in (
            "진단", "치료", "처방", "골든타임", "저신장증", "성장장애", "질환",
            "39,000", "39000", "19,900", "19900", "9,900", "9900", "25,000", "25000",
            "최저가", "할인율", "특가", "폭탄세일", "lemonsqueezy", "쿠팡",
        ):
            assert bad not in caption.lower(), f"[KFK] Forbidden term/price: {bad}"
        assert not re.search(r"\d[\d,]*\s*원", caption)


def _parse_ig_timestamp_utc(ts_raw: str) -> Optional[dt.datetime]:
    s = (ts_raw or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    elif re.search(r"[+-]\d{4}$", s):
        s = s[:-2] + ":" + s[-2:]
    try:
        parsed = dt.datetime.fromisoformat(s)
        return parsed.astimezone(dt.timezone.utc) if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)
    except Exception:
        return None


def _norm_caption_prefix(text: str, n: int = 40) -> str:
    return re.sub(r"\s+", "", (text or "").lower())[:n]


def find_recent_live_duplicate(
    ig_user_id: str,
    token: str,
    caption: str,
    min_spacing_hours: float = 7.5,
    same_caption_hours: float = 24.0,
    now_utc: Optional[dt.datetime] = None,
) -> Optional[Dict[str, Any]]:
    """Live Meta Graph API idempotency & 8-hour spacing guard (prevents cron+dispatch double-post)."""
    code, body = graph_request(
        "GET",
        f"{GRAPH_API_BASE}/{ig_user_id}/media",
        {"fields": "id,timestamp,media_type,caption,permalink", "limit": "5", "access_token": token},
        timeout=20,
    )
    if code >= 400 or not isinstance(body, dict):
        print(f"  [DEDUP_WARN] Live media probe HTTP {code}; continuing safely", flush=True)
        return None
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    want_prefix = _norm_caption_prefix(caption)
    for item in body.get("data") or []:
        if not isinstance(item, dict):
            continue
        post_dt = _parse_ig_timestamp_utc(str(item.get("timestamp") or ""))
        if post_dt is None:
            continue
        age_hours = (now - post_dt).total_seconds() / 3600.0
        if age_hours < 0:
            age_hours = 0.0
        live_prefix = _norm_caption_prefix(str(item.get("caption") or ""))
        if age_hours < min_spacing_hours:
            return {
                "reason": "recent_within_spacing_window",
                "age_hours": round(age_hours, 2),
                "existing_media_id": str(item.get("id") or ""),
                "existing_permalink": str(item.get("permalink") or ""),
                "existing_timestamp": str(item.get("timestamp") or ""),
            }
        if want_prefix and live_prefix == want_prefix and age_hours < same_caption_hours:
            return {
                "reason": "duplicate_caption_within_24h",
                "age_hours": round(age_hours, 2),
                "existing_media_id": str(item.get("id") or ""),
                "existing_permalink": str(item.get("permalink") or ""),
                "existing_timestamp": str(item.get("timestamp") or ""),
            }
    return None


def poll_container_finished(creation_id: str, token: str, timeout_sec: int = 180, poll_sec: int = 6) -> Dict[str, Any]:
    deadline = time.time() + timeout_sec
    last_body: Dict[str, Any] = {}
    while time.time() < deadline:
        code, body = graph_request(
            "GET",
            f"{GRAPH_API_BASE}/{creation_id}",
            {"fields": "status_code,status", "access_token": token},
        )
        last_body = body
        if code >= 400:
            err = body.get("error") or body
            raise RuntimeError(f"Container poll HTTP {code}: {err}")
        sc = str(body.get("status_code") or "").upper()
        print(f"  [POLL] creation_id={creation_id} status_code={sc}", flush=True)
        if sc == "FINISHED":
            return body
        if sc in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Container {creation_id} failed with status_code={sc}: {body}")
        time.sleep(poll_sec)
    raise TimeoutError(f"Container {creation_id} timed out after {timeout_sec}s: {last_body}")


def _is_ai_label_param_rejected(err_code: Any, err_msg: str) -> bool:
    """Detect Meta #100 rejection specifically targeting the `is_ai_generated` parameter."""
    try:
        code_int = int(err_code) if err_code is not None else 0
    except Exception:
        code_int = 0
    return code_int == 100 and "is_ai_generated" in str(err_msg or "").lower()


def _parse_live_is_ai_generated(body: Any) -> Optional[bool]:
    if not isinstance(body, dict) or "is_ai_generated" not in body:
        return None
    val = body.get("is_ai_generated")
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low == "true":
            return True
        if low == "false":
            return False
    return None


def _create_ig_media_container_with_ai_failsafe(
    ig_user_id: str,
    params: Dict[str, str],
    *,
    unit: str,
    label_context: str,
) -> Tuple[int, Dict[str, Any], bool]:
    """
    Creates an IG media container via POST /{ig_user_id}/media.
    Fail-Safe: if Meta rejects ONLY the `is_ai_generated` param with #100, logs
    `[IG_AI_LABEL_PARAM_REJECTED]` and retries once without `is_ai_generated` so a
    parameter mismatch never triggers a 12-hour OAuth cooldown.
    """
    req_params = dict(params)
    ai_requested = str(req_params.get("is_ai_generated") or "").lower() == "true"
    code, body = graph_request(
        "POST",
        f"{GRAPH_API_BASE}/{ig_user_id}/media",
        req_params,
    )
    if code >= 400 and ai_requested and isinstance(body, dict):
        err = body.get("error") or {}
        err_code = err.get("code") if isinstance(err, dict) else None
        err_msg = str(err.get("message") if isinstance(err, dict) else body)
        if _is_ai_label_param_rejected(err_code, err_msg):
            print(
                f"[{unit}] [IG_AI_LABEL_PARAM_REJECTED] ctx={label_context} code={err_code} "
                f"msg={err_msg[:200]} -> retrying container once without is_ai_generated",
                flush=True,
            )
            fallback_params = {k: v for k, v in req_params.items() if k != "is_ai_generated"}
            code, body = graph_request(
                "POST",
                f"{GRAPH_API_BASE}/{ig_user_id}/media",
                fallback_params,
            )
            return code, body, False
    return code, body, ai_requested


def _record_ig_to_unified_ledger_safe(
    target_date: str,
    unit: str,
    media_id: str,
    permalink: str = "",
    status: str = "PUBLISHED",
    published_at_utc: Optional[str] = None,
    manifests_dir: Optional[Path] = None,
    mode: str = "reels",
    is_ai_generated: Optional[bool] = None,
) -> None:
    if not media_id:
        return
    try:
        import daily_manifest_manager as dmm  # local lazy import avoids circular dependency

        kwargs: Dict[str, Any] = {
            "permalink": permalink,
            "status": status,
            "published_at_utc": published_at_utc,
            "mode": mode,
        }
        if is_ai_generated is not None:
            kwargs["is_ai_generated"] = bool(is_ai_generated)
        if manifests_dir is not None:
            kwargs["manifests_dir"] = manifests_dir
        dmm.record_ig_publish(target_date, unit, media_id, **kwargs)
    except Exception as le:
        print(f"[{unit}] [LEDGER_WARN] Failed to record IG publish in unified ledger: {le}", flush=True)


def publish_reel_unit(
    unit: str,
    caption: str,
    dry_run: bool,
    target_date: str = DEFAULT_DELIVERABLE_DATE,
    local_dir: Optional[str] = None,
    mp4_url_override: Optional[str] = None,
    manifests_dir: Optional[Path] = None,
    skip_r2_head: bool = False,
    is_ai_generated: bool = DEFAULT_IS_AI_GENERATED,
) -> Dict[str, Any]:
    mp4_rel = get_reels_mp4_rel(unit, target_date)
    mp4_url = mp4_url_override or f"{R2_BASE}/{mp4_rel}"
    if local_dir:
        local_mp4 = os.path.join(local_dir, os.path.basename(mp4_rel))
        assert os.path.isfile(local_mp4), f"[{unit}] Local MP4 missing: {local_mp4}"
        clen = os.path.getsize(local_mp4)
        assert clen > 100_000, f"[{unit}] Local MP4 too small: {clen}"
    elif skip_r2_head:
        clen = 0
    else:
        st, clen = http_head_ok(mp4_url)
        assert st == 200 and clen > 100_000, f"[{unit}] R2 MP4 invalid: status={st} len={clen}"

    caption, market_source = hydrate_dynamic_market_placeholders(unit, caption, fetch_live=True)
    caption = apply_ig_dm_keyword_cta_for_date(unit, caption, target_date)
    assert_caption_compliance(unit, caption)

    if dry_run:
        stripped = OWN_DOMAINS_RE.sub("", caption)
        return {
            "unit": unit,
            "date": target_date,
            "mode": "reels",
            "status": "DRY_RUN_PASS",
            "r2_url": mp4_url,
            "r2_bytes": clen,
            "market_hydration": market_source,
            "caption_chars": len(caption),
            "paragraph_breaks": caption.count("\n\n"),
            "single_newlines": len(SINGLE_NEWLINE_RE.findall(caption)),
            "dot_upper_glued": len(re.findall(r"\.[A-Z]", stripped)),
            "upload_strategy": "resumable_first_with_r2_fallback",
            "is_ai_generated": bool(is_ai_generated),
        }

    token = (os.environ.get(f"IG_ACCESS_TOKEN_{unit}") or "").strip()
    ig_user_id = (os.environ.get(f"IG_USER_ID_{unit}") or "").strip()
    if not token or not ig_user_id:
        print(f"[SKIP] missing IG secrets for {unit} (need IG_ACCESS_TOKEN_{unit} & IG_USER_ID_{unit})", flush=True)
        return {"unit": unit, "mode": "reels", "status": "SKIPPED_MISSING_SECRETS"}

    dup = find_recent_live_duplicate(ig_user_id, token, caption)
    if dup:
        print(
            f"[{unit}] [SKIP_IDEMPOTENT] {dup['reason']} (age={dup['age_hours']}h) -> "
            f"existing_id={dup['existing_media_id']} | permalink={dup['existing_permalink']}",
            flush=True,
        )
        _record_ig_to_unified_ledger_safe(
            target_date,
            unit,
            str(dup.get("existing_media_id") or ""),
            permalink=str(dup.get("existing_permalink") or ""),
            status="ALREADY_PUBLISHED_RECENT",
            published_at_utc=str(dup.get("existing_timestamp") or "") or None,
            manifests_dir=manifests_dir,
        )
        return {
            "unit": unit,
            "date": target_date,
            "mode": "reels",
            "status": "SKIPPED_ALREADY_PUBLISHED_RECENT",
            **dup,
        }

    mp4_bytes = http_get_bytes(mp4_url, timeout=90)
    print(f"[{unit}] Downloaded R2 MP4 ({len(mp4_bytes)} bytes); initializing Meta Resumable Upload...", flush=True)

    # 1. Try Official Resumable Upload FIRST (`rupload.facebook.com`)
    upload_mode_used = "resumable"
    resumable_params: Dict[str, str] = {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token,
    }
    if is_ai_generated:
        resumable_params["is_ai_generated"] = "true"
    code, body, ai_param_applied = _create_ig_media_container_with_ai_failsafe(
        ig_user_id,
        resumable_params,
        unit=unit,
        label_context="reels_resumable",
    )
    if code >= 400:
        err = body.get("error") or {}
        err_type = str(err.get("type") or "")
        err_code = err.get("code")
        err_sub = err.get("error_subcode")
        err_msg = str(err.get("message") or body)
        # Never retry-storm on OAuth/rate/permission errors! Only fall back to verified R2 video_url if upload_type param unsupported
        if err_code in (100,) and ("upload_type" in err_msg.lower() or "resumable" in err_msg.lower()):
            print(f"[{unit}] Resumable upload_type unsupported (code={err_code}); falling back to verified R2 video_url...", flush=True)
            upload_mode_used = "r2_video_url_fallback"
            r2_fallback_params: Dict[str, str] = {
                "media_type": "REELS",
                "video_url": mp4_url,
                "caption": caption,
                "share_to_feed": "true",
                "access_token": token,
            }
            if is_ai_generated:
                r2_fallback_params["is_ai_generated"] = "true"
            code, body, ai_param_applied = _create_ig_media_container_with_ai_failsafe(
                ig_user_id,
                r2_fallback_params,
                unit=unit,
                label_context="reels_r2_fallback",
            )
            if code >= 400:
                e2 = body.get("error") or body
                raise RuntimeError(f"[{unit}] IG media create fallback failed HTTP {code}: type={e2.get('type') if isinstance(e2,dict) else ''} code={e2.get('code') if isinstance(e2,dict) else ''} subcode={e2.get('error_subcode') if isinstance(e2,dict) else ''} msg={e2}")
        else:
            raise RuntimeError(
                f"[{unit}] IG Graph API error (no retry storm): HTTP {code} type={err_type} code={err_code} subcode={err_sub} msg={err_msg}"
            )

    creation_id = str(body.get("id") or "")
    upload_uri = str(body.get("uri") or "")
    if not creation_id:
        raise RuntimeError(f"[{unit}] Missing creation_id in IG response: {body}")

    if upload_mode_used == "resumable":
        if not upload_uri:
            raise RuntimeError(f"[{unit}] Resumable container missing upload uri: {body}")
        print(f"[{unit}] Uploading {len(mp4_bytes)} bytes to rupload ({upload_uri.split('?')[0]})...", flush=True)
        u_code, u_body = rupload_mp4_bytes(upload_uri, token, mp4_bytes)
        if u_code >= 400 or not u_body.get("success", True):
            if _is_oauth_or_rate_limit_error(u_code, u_body):
                raise RuntimeError(
                    f"[{unit}] rupload OAuth/rate error (no retry storm): HTTP {u_code}: {u_body}"
                )
            if (not local_dir) and _is_permanent_public_r2_https_url(mp4_url):
                print(
                    f"[{unit}] rupload failed HTTP {u_code} ({u_body}); "
                    f"falling back ONCE to verified permanent R2 video_url...",
                    flush=True,
                )
                r2_after_params: Dict[str, str] = {
                    "media_type": "REELS",
                    "video_url": mp4_url,
                    "caption": caption,
                    "share_to_feed": "true",
                    "access_token": token,
                }
                if is_ai_generated:
                    r2_after_params["is_ai_generated"] = "true"
                fb_code, fb_body, ai_param_applied = _create_ig_media_container_with_ai_failsafe(
                    ig_user_id,
                    r2_after_params,
                    unit=unit,
                    label_context="reels_r2_after_rupload_error",
                )
                if fb_code >= 400 or not str(fb_body.get("id") or ""):
                    raise RuntimeError(
                        f"[{unit}] rupload failed HTTP {u_code} ({u_body}) and single R2 video_url fallback failed HTTP {fb_code}: {fb_body}"
                    )
                creation_id = str(fb_body["id"])
                upload_mode_used = "r2_video_url_after_rupload_error"
                print(
                    f"[{unit}] Single R2 video_url fallback container created: creation_id={creation_id}",
                    flush=True,
                )
            else:
                raise RuntimeError(f"[{unit}] rupload failed HTTP {u_code}: {u_body}")
        else:
            print(f"[{unit}] rupload HTTP {u_code} OK: {u_body}", flush=True)

    # 2. Poll container until FINISHED
    poll_container_finished(creation_id, token, timeout_sec=210, poll_sec=6)

    # 3. Publish container (ZERO auto-comments!)
    p_code, p_body = graph_request(
        "POST",
        f"{GRAPH_API_BASE}/{ig_user_id}/media_publish",
        {"creation_id": creation_id, "access_token": token},
    )
    if p_code >= 400:
        err = p_body.get("error") or p_body
        raise RuntimeError(f"[{unit}] media_publish failed HTTP {p_code}: {err}")
    media_id = str(p_body.get("id") or "")

    # 4. Fetch permalink + live stored caption + is_ai_generated via Graph API (Safety Guardrail 3)
    l_code, l_body = graph_request(
        "GET",
        f"{GRAPH_API_BASE}/{media_id}",
        {"fields": "id,permalink,caption,is_ai_generated", "access_token": token},
    )
    permalink = str(l_body.get("permalink") or "") if l_code < 400 else ""
    live_caption = str(l_body.get("caption") or "") if l_code < 400 else ""
    live_is_ai = _parse_live_is_ai_generated(l_body) if l_code < 400 else None
    live_audit = audit_live_caption_text(live_caption) if live_caption else {"chars": 0, "has_double_newline": False, "single_newlines": 0, "dot_upper_glued": 0}
    print(
        f"[{unit}] LIVE_CAPTION_AUDIT -> chars={live_audit['chars']} "
        f"has_double_nl={live_audit['has_double_newline']} dot_upper_glued={live_audit['dot_upper_glued']} "
        f"is_ai_generated={live_is_ai}",
        flush=True,
    )
    result = {
        "unit": unit,
        "date": target_date,
        "mode": "reels",
        "status": "PUBLISHED",
        "upload_mode": upload_mode_used,
        "market_hydration": market_source,
        "creation_id": creation_id,
        "media_id": media_id,
        "permalink": permalink,
        "is_ai_generated": live_is_ai,
        "is_ai_generated_requested": bool(ai_param_applied),
        "live_caption_audit": live_audit,
    }
    _record_ig_to_unified_ledger_safe(
        target_date,
        unit,
        media_id,
        permalink=permalink,
        status="PUBLISHED",
        manifests_dir=manifests_dir,
        is_ai_generated=live_is_ai,
    )
    print(f"[{unit}] PUBLISHED REEL -> MEDIA_ID={media_id} | PERMALINK={permalink} | is_ai_generated={live_is_ai}", flush=True)
    return result


def publish_single_image_unit(
    unit: str,
    image_url: str,
    caption: str,
    dry_run: bool,
    target_date: str = DEFAULT_DELIVERABLE_DATE,
    manifests_dir: Optional[Path] = None,
    skip_r2_head: bool = False,
    is_ai_generated: bool = DEFAULT_IS_AI_GENERATED,
) -> Dict[str, Any]:
    """Single Image IG container publisher attaching `is_ai_generated='true'` + Graph API readback."""
    if not skip_r2_head:
        st, clen = http_head_ok(image_url)
        assert st == 200 and clen > 10_000, f"[{unit}] Image URL invalid: {image_url} ({st}, {clen})"
    else:
        clen = 0
    caption, market_source = hydrate_dynamic_market_placeholders(unit, caption, fetch_live=True)
    caption = apply_ig_dm_keyword_cta_for_date(unit, caption, target_date)
    assert_caption_compliance(unit, caption)

    if dry_run:
        stripped = OWN_DOMAINS_RE.sub("", caption)
        return {
            "unit": unit,
            "date": target_date,
            "mode": "image",
            "status": "DRY_RUN_PASS",
            "image_url": image_url,
            "image_bytes": clen,
            "market_hydration": market_source,
            "caption_chars": len(caption),
            "paragraph_breaks": caption.count("\n\n"),
            "single_newlines": len(SINGLE_NEWLINE_RE.findall(caption)),
            "dot_upper_glued": len(re.findall(r"\.[A-Z]", stripped)),
            "is_ai_generated": bool(is_ai_generated),
        }

    token = (os.environ.get(f"IG_ACCESS_TOKEN_{unit}") or "").strip()
    ig_user_id = (os.environ.get(f"IG_USER_ID_{unit}") or "").strip()
    if not token or not ig_user_id:
        print(f"[SKIP] missing IG secrets for {unit}", flush=True)
        return {"unit": unit, "mode": "image", "status": "SKIPPED_MISSING_SECRETS"}

    dup = find_recent_live_duplicate(ig_user_id, token, caption)
    if dup:
        return {
            "unit": unit,
            "date": target_date,
            "mode": "image",
            "status": "SKIPPED_ALREADY_PUBLISHED_RECENT",
            **dup,
        }

    img_params: Dict[str, str] = {
        "image_url": image_url,
        "caption": caption,
        "access_token": token,
    }
    if is_ai_generated:
        img_params["is_ai_generated"] = "true"
    code, body, ai_param_applied = _create_ig_media_container_with_ai_failsafe(
        ig_user_id,
        img_params,
        unit=unit,
        label_context="single_image",
    )
    if code >= 400:
        raise RuntimeError(f"[{unit}] Single image container failed HTTP {code}: {body.get('error') or body}")
    creation_id = str(body.get("id") or "")
    if not creation_id:
        raise RuntimeError(f"[{unit}] Single image container missing id: {body}")
    poll_container_finished(creation_id, token, timeout_sec=120, poll_sec=4)

    pub_code, pub_body = graph_request(
        "POST",
        f"{GRAPH_API_BASE}/{ig_user_id}/media_publish",
        {"creation_id": creation_id, "access_token": token},
    )
    if pub_code >= 400:
        raise RuntimeError(f"[{unit}] Single image media_publish failed HTTP {pub_code}: {pub_body.get('error') or pub_body}")
    media_id = str(pub_body.get("id") or "")

    l_code, l_body = graph_request(
        "GET",
        f"{GRAPH_API_BASE}/{media_id}",
        {"fields": "id,permalink,caption,is_ai_generated", "access_token": token},
    )
    permalink = str(l_body.get("permalink") or "") if l_code < 400 else ""
    live_caption = str(l_body.get("caption") or "") if l_code < 400 else ""
    live_is_ai = _parse_live_is_ai_generated(l_body) if l_code < 400 else None
    live_audit = audit_live_caption_text(live_caption) if live_caption else {"chars": 0, "has_double_newline": False, "single_newlines": 0, "dot_upper_glued": 0}
    result = {
        "unit": unit,
        "date": target_date,
        "mode": "image",
        "status": "PUBLISHED",
        "market_hydration": market_source,
        "creation_id": creation_id,
        "media_id": media_id,
        "permalink": permalink,
        "is_ai_generated": live_is_ai,
        "is_ai_generated_requested": bool(ai_param_applied),
        "live_caption_audit": live_audit,
    }
    _record_ig_to_unified_ledger_safe(
        target_date,
        unit,
        media_id,
        permalink=permalink,
        status="PUBLISHED",
        manifests_dir=manifests_dir,
        mode="image",
        is_ai_generated=live_is_ai,
    )
    return result


def publish_carousel_unit(
    unit: str,
    caption: str,
    dry_run: bool,
    target_date: str = "2026-12-12",
    slide_urls_override: Optional[List[str]] = None,
    manifests_dir: Optional[Path] = None,
    skip_r2_head: bool = False,
    is_ai_generated: bool = DEFAULT_IS_AI_GENERATED,
) -> Dict[str, Any]:
    slide_urls = list(slide_urls_override) if slide_urls_override else [f"{R2_BASE}/{rel}" for rel in CAROUSEL_SLIDES_REL[unit]]
    assert len(slide_urls) == 5
    sizes = []
    if not skip_r2_head:
        for su in slide_urls:
            st, clen = http_head_ok(su)
            assert st == 200 and clen > 10_000, f"[{unit}] Slide R2 HEAD failed: {su} ({st}, {clen})"
            sizes.append(clen)
    caption, market_source = hydrate_dynamic_market_placeholders(unit, caption, fetch_live=True)
    caption = apply_ig_dm_keyword_cta_for_date(unit, caption, target_date)
    assert_caption_compliance(unit, caption)

    if dry_run:
        stripped = OWN_DOMAINS_RE.sub("", caption)
        return {
            "unit": unit,
            "date": target_date,
            "mode": "carousel",
            "status": "DRY_RUN_PASS",
            "slides_count": 5,
            "slide_bytes": sizes,
            "market_hydration": market_source,
            "caption_chars": len(caption),
            "paragraph_breaks": caption.count("\n\n"),
            "single_newlines": len(SINGLE_NEWLINE_RE.findall(caption)),
            "dot_upper_glued": len(re.findall(r"\.[A-Z]", stripped)),
            "is_ai_generated": bool(is_ai_generated),
        }

    token = (os.environ.get(f"IG_ACCESS_TOKEN_{unit}") or "").strip()
    ig_user_id = (os.environ.get(f"IG_USER_ID_{unit}") or "").strip()
    if not token or not ig_user_id:
        print(f"[SKIP] missing IG secrets for {unit}", flush=True)
        return {"unit": unit, "mode": "carousel", "status": "SKIPPED_MISSING_SECRETS"}

    dup = find_recent_live_duplicate(ig_user_id, token, caption)
    if dup:
        print(
            f"[{unit}] [SKIP_IDEMPOTENT] {dup['reason']} (age={dup['age_hours']}h) -> "
            f"existing_id={dup['existing_media_id']} | permalink={dup['existing_permalink']}",
            flush=True,
        )
        _record_ig_to_unified_ledger_safe(
            target_date,
            unit,
            str(dup.get("existing_media_id") or ""),
            permalink=str(dup.get("existing_permalink") or ""),
            status="ALREADY_PUBLISHED_RECENT",
            published_at_utc=str(dup.get("existing_timestamp") or "") or None,
            manifests_dir=manifests_dir,
            mode="carousel",
        )
        return {
            "unit": unit,
            "date": target_date,
            "mode": "carousel",
            "status": "SKIPPED_ALREADY_PUBLISHED_RECENT",
            **dup,
        }

    # 1. Create 5 child containers (NEVER pass `is_ai_generated` on carousel child items — Meta rejects it!)
    child_ids: List[str] = []
    for idx, su in enumerate(slide_urls, 1):
        child_params = {
            "image_url": su,
            "is_carousel_item": "true",
            "access_token": token,
        }
        code, body = graph_request(
            "POST",
            f"{GRAPH_API_BASE}/{ig_user_id}/media",
            child_params,
        )
        if code >= 400:
            raise RuntimeError(f"[{unit}] Carousel child #{idx} failed HTTP {code}: {body.get('error') or body}")
        cid = str(body.get("id") or "")
        if not cid:
            raise RuntimeError(f"[{unit}] Carousel child #{idx} missing id: {body}")
        child_ids.append(cid)
        print(f"[{unit}] Created child #{idx}/5 id={cid}", flush=True)

    # 2. Poll all 5 children FINISHED
    for cid in child_ids:
        poll_container_finished(cid, token, timeout_sec=120, poll_sec=4)

    # 3. Create parent CAROUSEL container (attach `is_ai_generated='true'` ONLY on parent container!)
    parent_params: Dict[str, str] = {
        "media_type": "CAROUSEL",
        "children": ",".join(child_ids),
        "caption": caption,
        "access_token": token,
    }
    if is_ai_generated:
        parent_params["is_ai_generated"] = "true"
    p_code, p_body, ai_param_applied = _create_ig_media_container_with_ai_failsafe(
        ig_user_id,
        parent_params,
        unit=unit,
        label_context="carousel_parent",
    )
    if p_code >= 400:
        raise RuntimeError(f"[{unit}] Carousel parent failed HTTP {p_code}: {p_body.get('error') or p_body}")
    parent_id = str(p_body.get("id") or "")
    poll_container_finished(parent_id, token, timeout_sec=120, poll_sec=4)

    # 4. Publish parent (ZERO auto-comments!)
    pub_code, pub_body = graph_request(
        "POST",
        f"{GRAPH_API_BASE}/{ig_user_id}/media_publish",
        {"creation_id": parent_id, "access_token": token},
    )
    if pub_code >= 400:
        raise RuntimeError(f"[{unit}] Carousel media_publish failed HTTP {pub_code}: {pub_body.get('error') or pub_body}")
    media_id = str(pub_body.get("id") or "")

    l_code, l_body = graph_request(
        "GET",
        f"{GRAPH_API_BASE}/{media_id}",
        {"fields": "id,permalink,caption,is_ai_generated", "access_token": token},
    )
    permalink = str(l_body.get("permalink") or "") if l_code < 400 else ""
    live_caption = str(l_body.get("caption") or "") if l_code < 400 else ""
    live_is_ai = _parse_live_is_ai_generated(l_body) if l_code < 400 else None
    live_audit = audit_live_caption_text(live_caption) if live_caption else {"chars": 0, "has_double_newline": False, "single_newlines": 0, "dot_upper_glued": 0}
    print(
        f"[{unit}] LIVE_CAPTION_AUDIT -> chars={live_audit['chars']} "
        f"has_double_nl={live_audit['has_double_newline']} dot_upper_glued={live_audit['dot_upper_glued']} "
        f"is_ai_generated={live_is_ai}",
        flush=True,
    )
    result = {
        "unit": unit,
        "date": target_date,
        "mode": "carousel",
        "status": "PUBLISHED",
        "market_hydration": market_source,
        "parent_creation_id": parent_id,
        "child_ids": child_ids,
        "media_id": media_id,
        "permalink": permalink,
        "is_ai_generated": live_is_ai,
        "is_ai_generated_requested": bool(ai_param_applied),
        "live_caption_audit": live_audit,
    }
    _record_ig_to_unified_ledger_safe(
        target_date,
        unit,
        media_id,
        permalink=permalink,
        status="PUBLISHED",
        manifests_dir=manifests_dir,
        mode="carousel",
        is_ai_generated=live_is_ai,
    )
    print(f"[{unit}] PUBLISHED CAROUSEL -> MEDIA_ID={media_id} | PERMALINK={permalink} | is_ai_generated={live_is_ai}", flush=True)
    return result


def resolve_ig_reel_mp4_url(unit_entry: Dict[str, Any]) -> Optional[str]:
    """
    Resolve the Instagram Reels MP4 R2 URL with strict YT/IG separation priority:
      1) units[u]['ig']['mp4_r2_url']
      2) units[u]['ig_mp4_r2_url']
      3) units[u]['mp4_r2_url'] (legacy fallback)
    """
    if not isinstance(unit_entry, dict):
        return None
    ig_blk = unit_entry.get("ig") if isinstance(unit_entry.get("ig"), dict) else {}
    for cand in (
        ig_blk.get("mp4_r2_url"),
        unit_entry.get("ig_mp4_r2_url"),
        unit_entry.get("mp4_r2_url"),
    ):
        s = str(cand or "").strip()
        if s:
            return s
    return None


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(description="Dream Company Instagram Reels & Carousel Deliverables Publisher")
    ap.add_argument("--mode", choices=["reels", "carousel"], default="reels")
    ap.add_argument("--unit", choices=["TOM", "KFG", "GBA", "HERO", "KFK", "ALL"], default="TOM")
    ap.add_argument("--date", default="", help="Deliverable date folder (YYYY-MM-DD), defaults to today KST")
    ap.add_argument("--local-dir", default=None, help="Optional local reels_<date> directory for dry-run verification before R2 upload")
    ap.add_argument("--skip-if-no-manifest", action="store_true", help="Exit 0 cleanly when data/daily_manifests/manifest_<date>.json does not exist")
    ap.add_argument("--skip-go-check", action="store_true", help="Skip live GET /go/ link validation during offline dry-run")
    ap.add_argument("--strict-frozen", action="store_true", help="Exit 1 even when a #82 frozen maintenance unit (KFG/GBA/HERO) fails")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    target_date = args.date.strip()
    if not target_date:
        kst = dt.timezone(dt.timedelta(hours=9))
        target_date = dt.datetime.now(kst).strftime("%Y-%m-%d")

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", target_date):
        raise SystemExit(f"Invalid --date format (expected YYYY-MM-DD): {target_date!r}")
    if args.local_dir and not args.dry_run:
        raise SystemExit("--local-dir is only permitted with --dry-run")

    units = UNIT_ORDER if args.unit == "ALL" else [args.unit]
    if not args.dry_run and len(units) > 1:
        raise SystemExit(
            "Meta 4-Rule Safety Block: live multi-account burst (unit=ALL) is forbidden in one run; "
            "use single unit or staggered 50-minute cron slots."
        )

    manifest = None
    if not args.local_dir:
        import daily_manifest_manager as dmm

        manifest = dmm.load_daily_manifest(target_date, r2_base=R2_BASE)
        if manifest is None and args.skip_if_no_manifest:
            print(f"[SKIP_NO_MANIFEST] No daily manifest for {target_date}; exiting 0 cleanly.", flush=True)
            print(json.dumps({"ok": True, "date": target_date, "status": "SKIPPED_NO_MANIFEST", "results": []}, ensure_ascii=False))
            return
        if manifest is not None:
            dmm.validate_manifest_fail_closed(
                manifest,
                check_r2_head=False,
                check_go_links_get=(not args.skip_go_check),
                fetch_live_market=False,
            )

    # Mode guard: if a daily repeating Reels cron fires on a Carousel-only manifest date, exit 0 cleanly!
    if manifest is not None and args.mode == "reels":
        first_mode = str(manifest["units"][units[0]]["ig"].get("mode") or "reels")
        if first_mode == "carousel" and args.skip_if_no_manifest:
            print(f"[SKIP_MODE_MISMATCH_CAROUSEL_ONLY] {target_date} manifest ig.mode='carousel'; Reels cron exiting 0 cleanly.", flush=True)
            print(json.dumps({"ok": True, "date": target_date, "status": "SKIPPED_CAROUSEL_ONLY_DAY", "results": []}, ensure_ascii=False))
            return

    reels_caps: Dict[str, str] = {}
    reels_mp4_overrides: Dict[str, Optional[str]] = {}
    carousel_caps: Dict[str, str] = dict(CAROUSEL_CAPTIONS)
    carousel_slides_overrides: Dict[str, Optional[List[str]]] = {u: None for u in UNIT_ORDER}

    carousel_enabled_units = set()
    if args.mode == "reels":
        if manifest is not None:
            for u in UNIT_ORDER:
                u_entry = manifest["units"][u]
                reels_caps[u] = str((u_entry.get("ig") or {}).get("caption") or "")
                reels_mp4_overrides[u] = resolve_ig_reel_mp4_url(u_entry)
        else:
            reels_caps = parse_reels_captions_from_r2(target_date=target_date, local_dir=args.local_dir)
            reels_mp4_overrides = {u: None for u in UNIT_ORDER}
    elif args.mode == "carousel" and manifest is not None:
        any_carousel_enabled = False
        for u in UNIT_ORDER:
            u_entry = manifest["units"][u]
            ig_c = u_entry.get("ig_carousel")
            if isinstance(ig_c, dict) and bool(ig_c.get("enabled", False)):
                carousel_caps[u] = str(ig_c["caption"])
                carousel_slides_overrides[u] = list(ig_c.get("slide_urls") or []) or None
                carousel_enabled_units.add(u)
                any_carousel_enabled = True
            elif u_entry["ig"].get("mode") == "carousel":
                carousel_caps[u] = str(u_entry["ig"]["caption"])
                carousel_slides_overrides[u] = list(u_entry.get("carousel_slide_urls") or []) or None
                carousel_enabled_units.add(u)
                any_carousel_enabled = True
        if not any_carousel_enabled and args.skip_if_no_manifest:
            print(f"[SKIP_NO_CAROUSEL_IN_MANIFEST] {target_date} manifest has no carousel enabled; exiting 0 cleanly.", flush=True)
            print(json.dumps({"ok": True, "date": target_date, "status": "SKIPPED_NO_CAROUSEL_IN_MANIFEST", "results": []}, ensure_ascii=False))
            return

    results = []
    active_failures: List[Dict[str, Any]] = []
    frozen_nonblocking_failures: List[Dict[str, Any]] = []
    for u in units:
        try:
            if args.mode == "reels":
                if manifest is not None and not bool((manifest["units"][u].get("ig") or {}).get("enabled", True)):
                    skip_reason = str((manifest["units"][u].get("ig") or {}).get("skip_reason") or "ig_disabled_in_manifest")
                    print(f"[{u}] [SKIP_IG_DISABLED] {skip_reason}", flush=True)
                    results.append({
                        "unit": u,
                        "date": target_date,
                        "mode": "reels",
                        "status": "SKIPPED_IG_DISABLED",
                        "reason": skip_reason,
                    })
                    continue
                results.append(
                    publish_reel_unit(
                        u,
                        reels_caps[u],
                        dry_run=args.dry_run,
                        target_date=target_date,
                        local_dir=args.local_dir,
                        mp4_url_override=reels_mp4_overrides.get(u),
                    )
                )
            else:
                if manifest is not None and u not in carousel_enabled_units:
                    defer_reason = str(((manifest["units"][u].get("ig_carousel") or {}).get("defer_reason")) or "ig_carousel_disabled_in_manifest")
                    print(f"[{u}] [SKIP_CAROUSEL_DISABLED_OR_DEFERRED] {defer_reason}", flush=True)
                    results.append({"unit": u, "date": target_date, "mode": "carousel", "status": "SKIPPED_CAROUSEL_DEFERRED", "reason": defer_reason})
                    continue
                results.append(
                    publish_carousel_unit(
                        u,
                        carousel_caps[u],
                        dry_run=args.dry_run,
                        target_date=target_date,
                        slide_urls_override=carousel_slides_overrides.get(u),
                    )
                )
        except Exception as exc:
            err_text = str(exc)[:500]
            if u in FROZEN_MAINTENANCE_UNITS and not args.strict_frozen:
                print(f"[FROZEN_MAINTENANCE_NONBLOCKING] [{u}] {err_text}", flush=True)
                rec = {
                    "unit": u,
                    "date": target_date,
                    "mode": args.mode,
                    "status": "FROZEN_UNIT_FAILED_NONBLOCKING",
                    "focus_tier": "frozen_maintenance",
                    "error": err_text,
                }
                results.append(rec)
                frozen_nonblocking_failures.append(rec)
            else:
                print(f"[ACTIVE_FOCUS_FAILURE] [{u}] {err_text}", flush=True)
                rec = {
                    "unit": u,
                    "date": target_date,
                    "mode": args.mode,
                    "status": "FAILED",
                    "focus_tier": "active_focus" if u in ACTIVE_FOCUS_UNITS else "frozen_strict",
                    "error": err_text,
                }
                results.append(rec)
                active_failures.append(rec)

    overall_ok = len(active_failures) == 0
    import hq_harness_guard as hhg
    if overall_ok:
        exit_status = hhg.EXIT_ACCEPTED
    else:
        err_joined = " ".join(str(r.get("error") or "") for r in active_failures).lower()
        if any(k in err_joined for k in ("oauth", "401", "403", "404", "missing", "token", "manifest")):
            exit_status = hhg.EXIT_BLOCKED
        else:
            exit_status = hhg.EXIT_EXHAUSTED
    out_payload = hhg.build_harness_result(
        exit_status,
        date=target_date,
        manifest_used=bool(manifest),
        active_focus_units=sorted(ACTIVE_FOCUS_UNITS),
        frozen_maintenance_units=sorted(FROZEN_MAINTENANCE_UNITS),
        active_failures=len(active_failures),
        frozen_nonblocking_failures=len(frozen_nonblocking_failures),
        results=results,
    )
    print(json.dumps(out_payload, ensure_ascii=False, indent=2))
    if not out_payload["ok"]:
        sys.exit(out_payload["exit_code"])


if __name__ == "__main__":
    main()
