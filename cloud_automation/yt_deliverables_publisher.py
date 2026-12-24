#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dream Company — Official YouTube Data API v3 Manifest Shorts Publisher
================================================================================
Reads the single daily manifest (`data/daily_manifests/manifest_YYYY-MM-DD.json`),
enforces Fail-Closed validation (`validate_manifest_fail_closed`), checks BOTH the
unified publish ledger AND live channel recent uploads (duplicate=0 guarantee),
downloads the shared R2 MP4, publishes via Official YouTube Data API v3 (`public`,
`selfDeclaredMadeForKids=False`, `HERO containsSyntheticMedia=True`), posts the
first comment (`commentThreads.insert`), and records `yt_video_id` & `yt_comment_id`
in `data/daily_manifests/publish_ledger_YYYY-MM-DD.json`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CLOUD_DIR = Path(__file__).resolve().parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import daily_manifest_manager as dmm  # noqa: E402
import hq_harness_guard as hhg  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio()

EXPECTED_YT_CHANNEL_IDS: Dict[str, str] = {
    "HERO": "UCVsUonyLFpyWHfLi0tqJzPg",
    "TOM": "UCbxWByxJntRqoweWy-4QnqA",
    "GBA": "UCz_lV9K4EUZylnnS8zXGrng",
    "KFG": "UCMabm6nnINhHFwekDP6mqoA",
    "KFK": "UCZb2uBYNLfld4CkQl0CvWLQ",
}


def _load_local_env_defaults() -> None:
    """Loads local .env files with setdefault so GHA secrets in os.environ always take precedence."""
    root = CLOUD_DIR.parent
    for ep in (root / ".env", root / "1사업부" / ".env", root / "4사업부" / ".env"):
        if ep.is_file():
            for raw in ep.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = raw.strip()
                if s and not s.startswith("#") and "=" in s:
                    k, v = s.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def refresh_yt_access_token(unit: str, env: Optional[Dict[str, str]] = None) -> str:
    u = unit.upper()
    src = env if env is not None else os.environ
    rtok = str(src.get(f"YT_REFRESH_TOKEN_{u}") or "").strip()
    if not rtok:
        raise RuntimeError(f"[{u}] Missing YT_REFRESH_TOKEN_{u}")
    for cid_k, csec_k in (("YT_CLIENT_ID", "YT_CLIENT_SECRET"), ("YT_CLIENT_ID_2", "YT_CLIENT_SECRET_2")):
        cid = str(src.get(cid_k) or "").strip()
        csec = str(src.get(csec_k) or "").strip()
        if not cid or not csec:
            continue
        payload = urllib.parse.urlencode(
            {"client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token"}
        ).encode("utf-8")
        try:
            req = urllib.request.Request("https://oauth2.googleapis.com/token", data=payload, method="POST")
            with urllib.request.urlopen(req, timeout=20) as resp:
                tok = str(json.loads(resp.read().decode("utf-8")).get("access_token") or "").strip()
                if tok:
                    return tok
        except Exception:
            continue
    raise RuntimeError(f"[{u}] Google OAuth token refresh failed")


def yt_api_get_json(atok: str, path: str, timeout: int = 25) -> Dict[str, Any]:
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3" + path,
        headers={"Authorization": f"Bearer {atok}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def find_existing_yt_video_by_title(unit: str, atok: str, title: str) -> Optional[Dict[str, str]]:
    """Live YouTube Data API v3 duplicate-prevention guard (zero duplicate Shorts!)."""
    u = unit.upper()
    ch = (yt_api_get_json(atok, "/channels?part=id,contentDetails&mine=true").get("items") or [{}])[0]
    ch_id = str(ch.get("id") or "")
    expected_id = EXPECTED_YT_CHANNEL_IDS.get(u, "")
    if expected_id and ch_id and ch_id != expected_id:
        raise RuntimeError(f"[{u}] YT channel ID mismatch: expected {expected_id}, got {ch_id}")
    upl_id = str(((ch.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads") or "")
    if not upl_id:
        return None
    items = yt_api_get_json(atok, f"/playlistItems?part=snippet&playlistId={upl_id}&maxResults=15").get("items") or []
    want = re.sub(r"\s+", " ", (title or "")).strip().lower()
    for it in items:
        sn = it.get("snippet") or {}
        old_title = re.sub(r"\s+", " ", str(sn.get("title") or "")).strip().lower()
        if want and old_title == want:
            vid = str(((sn.get("resourceId") or {}).get("videoId")) or "")
            return {
                "video_id": vid,
                "published_at": str(sn.get("publishedAt") or ""),
                "title": str(sn.get("title") or ""),
            }
    return None


def _upload_mp4_resumable(atok: str, mp4_path: Path, yt_meta: Dict[str, Any], div: str) -> str:
    total_size = mp4_path.stat().st_size
    status_obj: Dict[str, Any] = {
        "privacyStatus": "public",
        "selfDeclaredMadeForKids": False,
    }
    if div == "HERO" or bool(yt_meta.get("containsSyntheticMedia")):
        status_obj["containsSyntheticMedia"] = True

    body = {
        "snippet": {
            "title": str(yt_meta["title"]),
            "description": str(yt_meta["description"]),
            "tags": list(yt_meta.get("tags") or []),
            "categoryId": str(yt_meta.get("category_id") or "27"),
            "defaultLanguage": str(yt_meta.get("lang") or "en"),
            "defaultAudioLanguage": str(yt_meta.get("lang") or "en"),
        },
        "status": status_obj,
    }
    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {atok}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(total_size),
            "X-Upload-Content-Type": "video/mp4",
        },
    )
    with urllib.request.urlopen(init_req, timeout=30) as init_resp:
        upload_url = init_resp.headers.get("Location")
    if not upload_url:
        raise RuntimeError(f"[{div}] Missing resumable upload Location header")

    chunk_size = 8 * 1024 * 1024
    offset = 0
    done_json: Optional[Dict[str, Any]] = None
    with mp4_path.open("rb") as fh:
        while offset < total_size:
            fh.seek(offset)
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            end = offset + len(chunk) - 1
            headers = {
                "Content-Type": "video/mp4",
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {offset}-{end}/{total_size}",
            }
            chunk_ok = False
            for attempt in range(1, 4):
                req = urllib.request.Request(upload_url, data=chunk, method="PUT", headers=headers)
                try:
                    with urllib.request.urlopen(req, timeout=180) as resp:
                        raw = resp.read().decode("utf-8", errors="replace")
                        if resp.status in (200, 201):
                            done_json = json.loads(raw)
                            chunk_ok = True
                            break
                        if resp.status == 308:
                            chunk_ok = True
                            break
                except urllib.error.HTTPError as e:
                    if int(e.code) == 308:
                        chunk_ok = True
                        break
                    if int(e.code) in (500, 502, 503, 504) and attempt < 3:
                        time.sleep(4.0 * attempt)
                        continue
                    err_body = e.read().decode("utf-8", errors="replace")[:400]
                    raise RuntimeError(f"[{div}] YT resumable upload HTTP {e.code}: {err_body}") from e
            if done_json is not None:
                break
            if not chunk_ok:
                raise RuntimeError(f"[{div}] YT resumable upload stalled at {offset}/{total_size}")
            offset = end + 1

    vid = str((done_json or {}).get("id") or "").strip()
    if not vid:
        raise RuntimeError(f"[{div}] YT resumable upload finished without videoId")
    return vid


def _post_first_comment(atok: str, video_id: str, comment_text: str) -> str:
    payload = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {"snippet": {"textOriginal": comment_text.strip()[:1200]}},
        }
    }
    last_err = ""
    for attempt in range(1, 5):
        time.sleep(3.5 * attempt)
        req = urllib.request.Request(
            "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={"Authorization": f"Bearer {atok}", "Content-Type": "application/json; charset=UTF-8"},
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                cid = str(json.loads(r.read().decode("utf-8")).get("id") or "").strip()
                if cid:
                    return cid
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:300]}"
        except Exception as e:
            last_err = str(e)
    raise RuntimeError(f"commentThreads.insert failed for {video_id}: {last_err}")


def publish_yt_unit_from_manifest(
    unit: str,
    manifest: Dict[str, Any],
    *,
    dry_run: bool = False,
    check_r2_head: bool = True,
    fetch_live_market: bool = True,
    market_snapshot_override: Optional[Dict[str, str]] = None,
    manifests_dir: Path = dmm.DAILY_MANIFESTS_DIR,
) -> Dict[str, Any]:
    u = unit.upper()
    target_date = str(manifest["date"])
    entry = manifest["units"][u]
    yt_raw = dict(entry["yt"])
    if not bool(yt_raw.get("enabled", True)):
        reason = str(yt_raw.get("skip_reason") or "yt_disabled_in_manifest")
        print(f"[{u}] [SKIP_YT_DISABLED] {reason}", flush=True)
        return {
            "unit": u,
            "date": target_date,
            "status": "SKIPPED_YT_DISABLED",
            "reason": reason,
        }

    yt, market_source = dmm.hydrate_yt_market_placeholders(
        u,
        yt_raw,
        snapshot=market_snapshot_override,
        fetch_live=fetch_live_market,
    )
    mp4_url = str(entry["mp4_r2_url"])

    dmm.assert_yt_unit_compliance(u, yt)
    ledger = dmm.load_publish_ledger(target_date, manifests_dir=manifests_dir)
    existing_vid = str((ledger["units"][u]).get("yt_video_id") or "").strip()
    if existing_vid:
        print(f"[{u}] [SKIP_LEDGER] Already recorded in unified ledger -> yt_video_id={existing_vid}", flush=True)
        return {
            "unit": u,
            "date": target_date,
            "status": "SKIPPED_ALREADY_IN_LEDGER",
            "yt_video_id": existing_vid,
            "yt_comment_id": str((ledger["units"][u]).get("yt_comment_id") or ""),
            "market_hydration": market_source,
        }

    r2_bytes = int(entry.get("mp4_bytes") or 0)
    if check_r2_head:
        st, clen = igp.http_head_ok(mp4_url, timeout=20)
        assert st == 200 and clen > 100_000, f"[{u}] R2 MP4 invalid: status={st} len={clen}"
        r2_bytes = clen

    if dry_run:
        return {
            "unit": u,
            "date": target_date,
            "status": "DRY_RUN_PASS",
            "mp4_r2_url": mp4_url,
            "r2_bytes": r2_bytes,
            "market_hydration": market_source,
            "title": yt["title"],
            "go_url": yt["go_url"],
            "selfDeclaredMadeForKids": yt["selfDeclaredMadeForKids"],
            "containsSyntheticMedia": yt["containsSyntheticMedia"],
        }

    if not str(os.environ.get(f"YT_REFRESH_TOKEN_{u}") or "").strip():
        print(f"[{u}] [SKIP] Missing YT_REFRESH_TOKEN_{u}", flush=True)
        return {"unit": u, "date": target_date, "status": "SKIPPED_MISSING_SECRETS"}

    atok = refresh_yt_access_token(u)
    dup = find_existing_yt_video_by_title(u, atok, str(yt["title"]))
    if dup and dup.get("video_id"):
        print(f"[{u}] [SKIP_LIVE_DUP] Existing YT video found -> {dup['video_id']}", flush=True)
        dmm.record_yt_publish(
            target_date,
            u,
            dup["video_id"],
            status="ALREADY_PUBLISHED_LIVE",
            published_at_utc=dup.get("published_at") or None,
            manifests_dir=manifests_dir,
        )
        return {
            "unit": u,
            "date": target_date,
            "status": "SKIPPED_ALREADY_PUBLISHED_LIVE",
            "yt_video_id": dup["video_id"],
        }

    # Verify /go/ link via GET right before publishing; swap to fallback ONLY if broken
    ok_go, resolved_go, go_detail = dmm.verify_go_link_get_302_to_200(str(yt["go_url"]), str(yt.get("fallback_url") or ""))
    if not ok_go:
        raise RuntimeError(f"[{u}] /go/ link failed pre-publish GET check: {go_detail}")
    if resolved_go != yt["go_url"]:
        yt["description"] = str(yt["description"]).replace(str(yt["go_url"]), resolved_go)
        yt["first_comment"] = str(yt["first_comment"]).replace(str(yt["go_url"]), resolved_go)

    mp4_bytes = igp.http_get_bytes(mp4_url, timeout=120)
    with tempfile.NamedTemporaryFile(suffix=f"_{u.lower()}.mp4", delete=False) as tf:
        tf.write(mp4_bytes)
        tmp_mp4 = Path(tf.name)
    try:
        vid = _upload_mp4_resumable(atok, tmp_mp4, yt, u)
    finally:
        try:
            tmp_mp4.unlink(missing_ok=True)
        except Exception:
            pass

    cid = _post_first_comment(atok, vid, str(yt["first_comment"]))
    dmm.record_yt_publish(target_date, u, vid, comment_id=cid, status="PUBLISHED", manifests_dir=manifests_dir)
    print(f"[{u}] PUBLISHED YT SHORT -> https://youtube.com/shorts/{vid} | comment_id={cid}", flush=True)
    return {
        "unit": u,
        "date": target_date,
        "status": "PUBLISHED",
        "yt_video_id": vid,
        "yt_comment_id": cid,
        "yt_shorts_url": f"https://youtube.com/shorts/{vid}",
        "used_link": resolved_go,
        "link_check": go_detail,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Dream Company YouTube Shorts Manifest Publisher (Official Data API v3)")
    ap.add_argument("--unit", choices=["HERO", "TOM", "GBA", "KFG", "KFK", "ALL"], default="ALL")
    ap.add_argument("--units", default="", help="Optional comma-separated subset of units (e.g. KFK,TOM); overrides --unit when set")
    ap.add_argument("--date", default="", help="Deliverable date YYYY-MM-DD (defaults to today KST)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--preflight", action="store_true", help="Alias for non-publishing preflight check (schtasks_safe_register)")
    ap.add_argument("--skip-if-no-manifest", action="store_true", help="Exit 0 cleanly if manifest_YYYY-MM-DD.json does not exist")
    ap.add_argument("--skip-r2-head", action="store_true", help="Skip live R2 HEAD check (offline unit tests only)")
    ap.add_argument("--skip-go-check", action="store_true", help="Skip live GET 302->200 check (offline unit tests only)")
    args = ap.parse_args()

    _load_local_env_defaults()
    is_dry = bool(args.dry_run or args.preflight)
    target_date = args.date.strip() or dmm.today_kst_str()
    manifest = dmm.load_daily_manifest(target_date, r2_base=igp.R2_BASE)
    if manifest is None:
        if args.skip_if_no_manifest:
            print(f"[SKIP_NO_MANIFEST] No daily manifest for {target_date}; exiting 0 cleanly.", flush=True)
            return 0
        raise SystemExit(f"[FAIL_CLOSED] Missing daily manifest for {target_date}")

    # Fail-Closed validation BEFORE uploading any unit
    dmm.validate_manifest_fail_closed(
        manifest,
        check_r2_head=(not args.skip_r2_head),
        check_go_links_get=(not args.skip_go_check),
        fetch_live_market=False,
    )

    if args.units.strip():
        requested = [x.strip().upper() for x in args.units.split(",") if x.strip()]
        invalid = [x for x in requested if x not in dmm.REQUIRED_UNITS]
        if invalid:
            raise SystemExit(f"[FAIL_CLOSED] Invalid units in --units: {invalid}")
        units = requested
    else:
        units = list(dmm.YT_PUBLISH_ORDER) if args.unit == "ALL" else [args.unit]
    results = []
    errors: List[Dict[str, Any]] = []
    guard = hhg.ProgressCheckGuard(max_consec_defects=2)
    exit_status = hhg.EXIT_ACCEPTED
    exit_reason = "yt_publish_verified"
    for u in units:
        try:
            results.append(
                publish_yt_unit_from_manifest(
                    u,
                    manifest,
                    dry_run=is_dry,
                    check_r2_head=(not args.skip_r2_head),
                )
            )
            guard.record_step(progress_made=True, progress_state=len(results))
        except Exception as exc:
            err_line = hhg.sanitize_single_line(f"{type(exc).__name__}: {str(exc)[:260]}")
            errors.append({"unit": u, "error": err_line})
            chk = guard.record_step(progress_made=False, error_line=err_line)
            if chk["should_abort"]:
                exit_status = hhg.EXIT_BLOCKED
                exit_reason = chk["reason"]
                break

    if errors and exit_status == hhg.EXIT_ACCEPTED:
        joined = " ".join(e["error"].lower() for e in errors)
        exit_status = (
            hhg.EXIT_BLOCKED
            if any(k in joined for k in ("oauth", "401", "403", "404", "missing", "token", "manifest"))
            else hhg.EXIT_EXHAUSTED
        )
        exit_reason = "yt_publish_errors"

    payload = hhg.build_harness_result(
        exit_status,
        reason=exit_reason,
        date=target_date,
        results=results,
        errors=errors,
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2), flush=True)
    return payload["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
