"""
Dream Company — Meta Threads Official API Publisher (v1.0)
- Pulls pre-verified Threads short posts from R2 `captions_and_threads_2026-12-10.md`
- Enforces <= 500 chars & full 5-division compliance asserts
- Missing secrets -> Graceful Skip (`[SKIP] missing secrets`, exit 0)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

R2_BASE = os.environ.get("R2_STAGING_BASE_URL", "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev").rstrip("/")
THREADS_API_BASE = "https://graph.threads.net/v1.0"
CAPTIONS_MD_REL = "reels_2026-12-10/captions_and_threads_2026-12-10.md"
HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
UNIT_ORDER = ["TOM", "KFG", "GBA", "HERO", "KFK"]


def fetch_threads_posts_from_r2() -> Dict[str, str]:
    url = f"{R2_BASE}/{CAPTIONS_MD_REL}"
    req = urllib.request.Request(url, headers={"User-Agent": "DreamCompanyThreadsPublisher/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        md_text = resp.read().decode("utf-8")
    blocks = re.findall(r"```text\r?\n(.*?)\r?\n```", md_text, flags=re.DOTALL)
    if len(blocks) < 10:
        raise RuntimeError(f"Expected 10 fenced blocks in {url}, got {len(blocks)}")
    return {
        "TOM": blocks[1].strip(),
        "KFG": blocks[3].strip(),
        "GBA": blocks[5].strip(),
        "HERO": blocks[7].strip(),
        "KFK": blocks[9].strip(),
    }


def assert_threads_compliance(unit: str, text: str) -> None:
    u = unit.upper()
    assert 10 <= len(text) <= 500, f"[{u}] Threads text length out of range ({len(text)} > 500)"
    if u in ("TOM", "KFG", "GBA"):
        assert not HANGUL_RE.search(text), f"[{u}] Hangul leaked in Threads post!"
    if u == "TOM":
        assert "not financial advice" in text.lower()
        assert not re.search(r"\$(?:9|29|199)\b|real\s+cash", text, re.I)
    elif u == "KFG":
        assert "not medical advice" in text.lower()
        assert not re.search(r"\$(?:8\.99|19\.99|49(?:\.00)?)\b", text, re.I)
    elif u == "GBA":
        assert "投資助言ではありません" in text
        assert "【警告】" not in text
    elif u == "HERO":
        assert "AI 가상 트로트 가수 백운호" in text
        assert "네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다" in text
        for bad in ("면역력", "혈압", "혈당", "당뇨", "관절염", "치매", "항암", "치료", "예방", "효능", "개선", "완치", "특효", "기침", "황영웅", "임영웅"):
            assert bad not in text, f"[HERO] Forbidden MFDS/singer term: {bad}"
    elif u == "KFK":
        assert "진단" not in text
        assert "비의료" in text and "질병관리청" in text
        for bad in ("9,900", "19,900", "39,000", "25,000", "최저가", "할인율", "특가", "폭탄세일", "lemonsqueezy", "쿠팡", "처방", "치료"):
            assert bad not in text.lower()
        assert not re.search(r"\d[\d,]*\s*원", text)


def threads_req(method: str, url: str, params: Dict[str, Any], timeout: int = 30) -> Tuple[int, Dict[str, Any]]:
    encoded = urllib.parse.urlencode({k: str(v) for k, v in params.items()}).encode("utf-8")
    data_b = None
    headers = {"User-Agent": "DreamCompanyThreadsPublisher/1.0"}
    if method.upper() == "GET":
        url = f"{url}?{encoded.decode('utf-8')}"
    else:
        data_b = encoded
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data_b, method=method.upper(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return int(e.code), json.loads(raw)
        except Exception:
            return int(e.code), {"raw_error": raw[:400]}


def publish_threads_unit(unit: str, text: str, dry_run: bool) -> Dict[str, Any]:
    assert_threads_compliance(unit, text)
    token = (os.environ.get(f"THREADS_{unit}_ACCESS_TOKEN") or os.environ.get("THREADS_ACCESS_TOKEN") or "").strip()
    user_id = (os.environ.get(f"THREADS_{unit}_USER_ID") or os.environ.get("THREADS_USER_ID") or "").strip()

    if dry_run:
        return {
            "unit": unit,
            "status": "DRY_RUN_PASS",
            "chars": len(text),
            "secrets_configured": bool(token and user_id),
            "preview": text.splitlines()[0][:90],
        }

    if not token or not user_id:
        print(f"[SKIP] missing secrets for {unit} (need THREADS_{unit}_ACCESS_TOKEN/USER_ID or THREADS_ACCESS_TOKEN/USER_ID)", flush=True)
        return {"unit": unit, "status": "SKIPPED_MISSING_SECRETS"}

    c_code, c_body = threads_req(
        "POST",
        f"{THREADS_API_BASE}/{user_id}/threads",
        {"media_type": "TEXT", "text": text, "access_token": token},
    )
    if c_code >= 400 or not c_body.get("id"):
        raise RuntimeError(f"[{unit}] Threads container failed HTTP {c_code}: {c_body}")
    creation_id = str(c_body["id"])

    # Poll container status until FINISHED
    for _ in range(15):
        s_code, s_body = threads_req(
            "GET",
            f"{THREADS_API_BASE}/{creation_id}",
            {"fields": "status,error_message", "access_token": token},
        )
        st = str(s_body.get("status") or "FINISHED").upper()
        if st == "FINISHED":
            break
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"[{unit}] Threads container {creation_id} status={st}: {s_body}")
        time.sleep(3)

    p_code, p_body = threads_req(
        "POST",
        f"{THREADS_API_BASE}/{user_id}/threads_publish",
        {"creation_id": creation_id, "access_token": token},
    )
    if p_code >= 400:
        raise RuntimeError(f"[{unit}] Threads publish failed HTTP {p_code}: {p_body}")
    post_id = str(p_body.get("id") or "")
    print(f"[{unit}] PUBLISHED THREADS -> POST_ID={post_id}", flush=True)
    return {"unit": unit, "status": "PUBLISHED", "creation_id": creation_id, "post_id": post_id}


def main() -> None:
    ap = argparse.ArgumentParser(description="Dream Company Threads Deliverables Publisher")
    ap.add_argument("--unit", choices=["ALL", "TOM", "KFG", "GBA", "HERO", "KFK"], default="ALL")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    posts = fetch_threads_posts_from_r2()
    units = UNIT_ORDER if args.unit == "ALL" else [args.unit]
    results = [publish_threads_unit(u, posts[u], dry_run=args.dry_run) for u in units]
    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
