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
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

R2_BASE = os.environ.get("R2_STAGING_BASE_URL", "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev").rstrip("/")
GRAPH_API_BASE = "https://graph.facebook.com/v22.0"
CAPTIONS_MD_REL = "reels_2026-12-10/captions_and_threads_2026-12-10.md"

REELS_MP4_REL: Dict[str, str] = {
    "TOM": "reels_2026-12-10/tom_truthofmarket_2026-12-10.mp4",
    "KFG": "reels_2026-12-10/kfg_kisfitglobal_2026-12-10.mp4",
    "GBA": "reels_2026-12-10/gba_getbreakai_2026-12-10.mp4",
    "HERO": "reels_2026-12-10/hero_paradise_2026-12-10.mp4",
    "KFK": "reels_2026-12-10/kfk_kidsfit_2026-12-10.mp4",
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
        "As of Dec 9, 2026, SMH Fear & Greed sits at 12.0/100 (Extreme Fear · SMH $435.76 · XLV $183.81 · SGOV $100.49 at 3.32%).\n\n"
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
        "2026-12-09終値時点の米国半導体SMH 恐怖と強欲指数は12.0/100（極度の恐怖 · SMH $435.76 / XLV $183.81 / SGOV 3.32%参考）。\n\n"
        "老後の暴落対策、①株100%派 ですか？ ②24ヶ月安全資金派 ですか？コメントで教えてください。\n\n"
        "無料30秒・新NISA安全クッション確認 -> @getbreakai プロフィール (getbreakai.com/jp/)\n\n"
        "※2000-2025年公開データに基づく教育用統計であり、投資助言ではありません。\n\n"
        "#新NISA #老後資金 #資産取り崩し #個人向け国債"
    ),
    "HERO": (
        "금요일 저녁 6시 15분 백운호 사연 라디오 안내를 큰글씨 5장에 담았습니다. 잊지 않게 저장해 두세요.\n\n"
        "회원가입 없이, 중간 광고 없이 백운호 〈어머니의 봄날〉 2분 45초 무료 완곡과 매일 아침 카톡 안부 꽃카드를 바로 즐기실 수 있습니다.\n\n"
        "어머님께 꼭 전해드리고 싶은 한마디가 있다면 댓글로 남겨주세요.\n\n"
        "무료 완곡·사연·아침 꽃카드 단일 링크 -> @paradise_hero1 프로필 (paradise-hero.com)\n\n"
        "AI 가상 트로트 가수 백운호 창작 라디오\n\n"
        "※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다.\n\n"
        "#백운호 #어머니의봄날 #사연라디오 #아침안부꽃카드"
    ),
    "KFK": (
        "아빠 170·엄마 158인데 예상키 180? 소아과·성장클리닉 방문 전 저장해 두고 5장을 넘겨 확인해 보세요.\n\n"
        "부모 키 평균 공식(170.5cm)은 원래 ±8.5cm(162~179cm) 오차 폭을 갖습니다. 개월 수 질병관리청 2017 백분위와 뼈나이 ±2년 시차, 연간 성장속도를 함께 살피는 것이 핵심입니다.\n\n"
        "우리 집 부모님 키와 아이 현재 나이는 어떻게 되시나요? 댓글로 나눠주세요.\n\n"
        "상업성 영양제 광고 0건 · 1분 무료 백분위·예상키 확인 -> @kids_fit1 프로필 상단 링크 (kidsfit.co.kr)\n\n"
        "※ 질병관리청 2017 공개 성장도표 기준 비의료 교육 정보이며 소아청소년과 전문의의 의학적 진료·상담을 대신하지 않습니다.\n\n"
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
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        clen = int(resp.headers.get("Content-Length") or "0")
        return int(resp.status), clen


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


def parse_reels_captions_from_r2() -> Dict[str, str]:
    url = f"{R2_BASE}/{CAPTIONS_MD_REL}"
    md_text = http_get_bytes(url, timeout=30).decode("utf-8")
    blocks = re.findall(r"```text\r?\n(.*?)\r?\n```", md_text, flags=re.DOTALL)
    if len(blocks) < 10:
        raise RuntimeError(f"Expected 10 fenced blocks in {url}, got {len(blocks)}")
    return {
        "TOM": normalize_ig_caption(blocks[0]),
        "KFG": normalize_ig_caption(blocks[2]),
        "GBA": normalize_ig_caption(blocks[4]),
        "HERO": normalize_ig_caption(blocks[6]),
        "KFK": normalize_ig_caption(blocks[8]),
    }


def assert_caption_compliance(unit: str, caption: str) -> None:
    u = unit.upper()
    assert caption.strip(), f"[{u}] Empty caption"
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
        assert "AI 가상 트로트 가수 백운호" in caption
        assert "네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다" in caption
        for bad in ("면역력", "혈압", "혈당", "당뇨", "관절염", "치매", "항암", "치료", "예방", "효능", "개선", "완치", "특효", "기침", "황영웅", "임영웅"):
            assert bad not in caption, f"[HERO] Forbidden MFDS/singer term: {bad}"
    elif u == "KFK":
        assert "진단" not in caption, "[KFK] Forbidden '진단' found!"
        assert "비의료" in caption and "질병관리청" in caption
        for bad in ("9,900", "19,900", "39,000", "25,000", "최저가", "할인율", "특가", "폭탄세일", "lemonsqueezy", "쿠팡", "처방", "치료"):
            assert bad not in caption.lower(), f"[KFK] Forbidden term/price: {bad}"
        assert not re.search(r"\d[\d,]*\s*원", caption)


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


def publish_reel_unit(unit: str, caption: str, dry_run: bool) -> Dict[str, Any]:
    mp4_url = f"{R2_BASE}/{REELS_MP4_REL[unit]}"
    st, clen = http_head_ok(mp4_url)
    assert st == 200 and clen > 100_000, f"[{unit}] R2 MP4 invalid: status={st} len={clen}"
    caption = normalize_ig_caption(caption)
    assert_caption_compliance(unit, caption)

    if dry_run:
        stripped = OWN_DOMAINS_RE.sub("", caption)
        return {
            "unit": unit,
            "mode": "reels",
            "status": "DRY_RUN_PASS",
            "r2_url": mp4_url,
            "r2_bytes": clen,
            "caption_chars": len(caption),
            "paragraph_breaks": caption.count("\n\n"),
            "single_newlines": len(SINGLE_NEWLINE_RE.findall(caption)),
            "dot_upper_glued": len(re.findall(r"\.[A-Z]", stripped)),
            "upload_strategy": "resumable_first_with_r2_fallback",
        }

    token = (os.environ.get(f"IG_ACCESS_TOKEN_{unit}") or "").strip()
    ig_user_id = (os.environ.get(f"IG_USER_ID_{unit}") or "").strip()
    if not token or not ig_user_id:
        print(f"[SKIP] missing IG secrets for {unit} (need IG_ACCESS_TOKEN_{unit} & IG_USER_ID_{unit})", flush=True)
        return {"unit": unit, "mode": "reels", "status": "SKIPPED_MISSING_SECRETS"}

    mp4_bytes = http_get_bytes(mp4_url, timeout=90)
    print(f"[{unit}] Downloaded R2 MP4 ({len(mp4_bytes)} bytes); initializing Meta Resumable Upload...", flush=True)

    # 1. Try Official Resumable Upload FIRST (`rupload.facebook.com`)
    upload_mode_used = "resumable"
    code, body = graph_request(
        "POST",
        f"{GRAPH_API_BASE}/{ig_user_id}/media",
        {
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "share_to_feed": "true",
            "access_token": token,
        },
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
            code, body = graph_request(
                "POST",
                f"{GRAPH_API_BASE}/{ig_user_id}/media",
                {
                    "media_type": "REELS",
                    "video_url": mp4_url,
                    "caption": caption,
                    "share_to_feed": "true",
                    "access_token": token,
                },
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
            raise RuntimeError(f"[{unit}] rupload failed HTTP {u_code}: {u_body}")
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

    # 4. Fetch permalink
    l_code, l_body = graph_request(
        "GET",
        f"{GRAPH_API_BASE}/{media_id}",
        {"fields": "id,permalink", "access_token": token},
    )
    permalink = str(l_body.get("permalink") or "") if l_code < 400 else ""
    result = {
        "unit": unit,
        "mode": "reels",
        "status": "PUBLISHED",
        "upload_mode": upload_mode_used,
        "creation_id": creation_id,
        "media_id": media_id,
        "permalink": permalink,
    }
    print(f"[{unit}] PUBLISHED REEL -> MEDIA_ID={media_id} | PERMALINK={permalink}", flush=True)
    return result


def publish_carousel_unit(unit: str, caption: str, dry_run: bool) -> Dict[str, Any]:
    slide_urls = [f"{R2_BASE}/{rel}" for rel in CAROUSEL_SLIDES_REL[unit]]
    assert len(slide_urls) == 5
    sizes = []
    for su in slide_urls:
        st, clen = http_head_ok(su)
        assert st == 200 and clen > 10_000, f"[{unit}] Slide R2 HEAD failed: {su} ({st}, {clen})"
        sizes.append(clen)
    caption = normalize_ig_caption(caption)
    assert_caption_compliance(unit, caption)

    if dry_run:
        stripped = OWN_DOMAINS_RE.sub("", caption)
        return {
            "unit": unit,
            "mode": "carousel",
            "status": "DRY_RUN_PASS",
            "slides_count": 5,
            "slide_bytes": sizes,
            "caption_chars": len(caption),
            "paragraph_breaks": caption.count("\n\n"),
            "single_newlines": len(SINGLE_NEWLINE_RE.findall(caption)),
            "dot_upper_glued": len(re.findall(r"\.[A-Z]", stripped)),
        }

    token = (os.environ.get(f"IG_ACCESS_TOKEN_{unit}") or "").strip()
    ig_user_id = (os.environ.get(f"IG_USER_ID_{unit}") or "").strip()
    if not token or not ig_user_id:
        print(f"[SKIP] missing IG secrets for {unit}", flush=True)
        return {"unit": unit, "mode": "carousel", "status": "SKIPPED_MISSING_SECRETS"}

    # 1. Create 5 child containers
    child_ids: List[str] = []
    for idx, su in enumerate(slide_urls, 1):
        code, body = graph_request(
            "POST",
            f"{GRAPH_API_BASE}/{ig_user_id}/media",
            {
                "image_url": su,
                "is_carousel_item": "true",
                "access_token": token,
            },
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

    # 3. Create parent CAROUSEL container
    p_code, p_body = graph_request(
        "POST",
        f"{GRAPH_API_BASE}/{ig_user_id}/media",
        {
            "media_type": "CAROUSEL",
            "children": ",".join(child_ids),
            "caption": caption,
            "access_token": token,
        },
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
        {"fields": "id,permalink", "access_token": token},
    )
    permalink = str(l_body.get("permalink") or "") if l_code < 400 else ""
    result = {
        "unit": unit,
        "mode": "carousel",
        "status": "PUBLISHED",
        "parent_creation_id": parent_id,
        "child_ids": child_ids,
        "media_id": media_id,
        "permalink": permalink,
    }
    print(f"[{unit}] PUBLISHED CAROUSEL -> MEDIA_ID={media_id} | PERMALINK={permalink}", flush=True)
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="Dream Company Instagram Reels & Carousel Deliverables Publisher")
    ap.add_argument("--mode", choices=["reels", "carousel"], default="reels")
    ap.add_argument("--unit", choices=["TOM", "KFG", "GBA", "HERO", "KFK", "ALL"], default="TOM")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    units = UNIT_ORDER if args.unit == "ALL" else [args.unit]
    if not args.dry_run and len(units) > 1:
        raise SystemExit(
            "Meta 4-Rule Safety Block: live multi-account burst (unit=ALL) is forbidden in one run; "
            "use single unit or staggered 50-minute cron slots."
        )

    reels_caps = parse_reels_captions_from_r2() if args.mode == "reels" else {}
    results = []
    for u in units:
        if args.mode == "reels":
            results.append(publish_reel_unit(u, reels_caps[u], dry_run=args.dry_run))
        else:
            results.append(publish_carousel_unit(u, CAROUSEL_CAPTIONS[u], dry_run=args.dry_run))

    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
