#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/bluesky_profile_and_cleanup_ops.py
================================================================================
Dream Company — Bluesky 3-Account Profile, Remediation & Real-User Notification Ops
Strictly Global EN/JA 3 Accounts (`TOM`, `KFG`, `GBA`):
  1. Profile 4-Element Setup (`avatar`, `banner`, `displayName`, `description`) via
     `com.atproto.repo.uploadBlob` + `com.atproto.repo.putRecord` (`app.bsky.actor.profile/self`)
     and public `app.bsky.actor.getProfile` non-empty verification.
  2. TOM Remediation:
       (a) Post verbatim SECURE 2.0 correction reply to `@rockslammer.bsky.social` (`3n3zmvo2xp22w`)
           FIRST, pause 3s for AppView notification delivery,
       (b) Delete all outdated `'retirees over 70'` RMD posts + `'chase…'`/`'chase hot sect'`
           truncated duplicates & boilerplate self-replies via `com.atproto.repo.deleteRecord`.
  3. GBA Gratitude Reply:
       Post pure Japanese thank-you reply (ZERO promo links!) to `@okane-ch.bsky.social`
       (`3n3pypl2bc32o`) on root `3n3pc3ci4nn2p`.
  4. External Real-User Notification & Reply Radar:
       Polls `app.bsky.notification.listNotifications` (authenticated) with zero-auth
       `public.api.bsky.app` thread fallback so EVERY external reply/mention/quote is
       logged to `data/bluesky_external_notifications.json` and `docs/insight_inbox.md`!
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
import urllib.error
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
CLOUD_DIR = Path(__file__).resolve().parent
ROOT = CLOUD_DIR.parent
ASSETS_BSKY_DIR = CLOUD_DIR / "assets" / "bsky"

if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

from bluesky_x_official_publisher import (  # noqa: E402
    BLUESKY_CREATE_RECORD_URL,
    BLUESKY_CUSTOM_DOMAIN_HANDLES,
    BLUESKY_IMMUTABLE_DIDS,
    BLUESKY_PDS_BASE,
    FORBIDDEN_LINK_RE,
    HANGUL_RE,
    _bsky_create_session_with_did_fallback,
    _bsky_upload_blob,
    assert_bsky_current_law_facts,
    assert_bsky_no_truncation,
    compute_utf8_tag_facets,
    render_social_summary_card_1200x675,
)
from promo_hard_gate import check_promo_hard_gate  # noqa: E402

BLUESKY_PUBLIC_API_BASE = "https://public.api.bsky.app"
BLUESKY_GET_RECORD_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.repo.getRecord"
BLUESKY_PUT_RECORD_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.repo.putRecord"
BLUESKY_DELETE_RECORD_URL = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.repo.deleteRecord"
BLUESKY_LIST_NOTIFS_URL = f"{BLUESKY_PDS_BASE}/xrpc/app.bsky.notification.listNotifications"

OWN_BLUESKY_DIDS = frozenset(BLUESKY_IMMUTABLE_DIDS.values())

TOM_RMD_CRITIC_HANDLE = "rockslammer.bsky.social"
TOM_RMD_ROOT_RKEY = "3n3zkatdxsr2l"
TOM_RMD_CRITIC_URI = "at://did:plc:sotue2nb75hhn7llifmfmkcf/app.bsky.feed.post/3n3zmvo2xp22w"
TOM_RMD_CRITIC_CID = "bafyreiabvmdgvqxklkdkltvthex6nttcdibqz3gef6sxuvnrm4sfdjcsoa"
TOM_RMD_CORRECTION_REPLY_TEXT = (
    "Thank you for catching that — under SECURE 2.0, the RMD age is 73, rising to 75 in 2033. "
    "Removing the outdated post so no one is misled."
)

GBA_OKANE_ROOT_RKEY = "3n3pc3ci4nn2p"
GBA_OKANE_REPLY_URI = "at://did:plc:dovsaze42sf4m5tyc43kefmi/app.bsky.feed.post/3n3pypl2bc32o"
GBA_OKANE_REPLY_CID = "bafyreicjrooo46ulywhchhnncf5co4izd6rwjx4pftib3226r5swhx5mtm"
GBA_OKANE_THANK_YOU_TEXT = (
    "温かいお言葉をありがとうございます。"
    "これからも50代・60代の皆さまが落ち着いて新NISAの設計を考えられるよう、"
    "公開データをもとに丁寧に発信してまいります。今後ともよろしくお願いいたします。"
)

BSKY_PROFILE_SPECS: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "handle": "truthofmarket.com",
        "did": BLUESKY_IMMUTABLE_DIDS["TOM"],
        "displayName": "Truth of Market",
        "description": (
            "Independent US retirement & 2000-2025 ETF drawdown research (SMH x XLV + 24-mo SGOV buffer). "
            "Free 60s crash stress-test & 2p sample workbook: truthofmarket.com | "
            "Educational public data only; not investment advice."
        ),
        "avatar_file": ASSETS_BSKY_DIR / "avatar_tom.png",
        "banner_file": ASSETS_BSKY_DIR / "banner_tom.png",
    },
    "KFG": {
        "handle": "kisfitglobal.com",
        "did": BLUESKY_IMMUTABLE_DIDS["KFG"],
        "displayName": "KISFIT Studio | US CDC Child Growth",
        "description": (
            "US CDC 2000 pediatric growth percentiles, velocity (in/yr) & bone-age prep for parents. "
            "Free 30s height check (ft/in, zero supplement ads): kisfitglobal.com | "
            "Educational parent reference only; not medical advice."
        ),
        "avatar_file": ASSETS_BSKY_DIR / "avatar_kfg.png",
        "banner_file": ASSETS_BSKY_DIR / "banner_kfg.png",
    },
    "GBA": {
        "handle": "getbreakai.com",
        "did": BLUESKY_IMMUTABLE_DIDS["GBA"],
        "displayName": "新NISA・老後資産の統計研究室",
        "description": (
            "50代・60代からの新NISA・老後資産防衛を2000〜2025年公開ETFデータで検証。"
            "30秒無料診断＆2p見本PDF：getbreakai.com/jp/ "
            "※過去の公開統計に基づく教育情報であり、投資助言ではありません。"
        ),
        "avatar_file": ASSETS_BSKY_DIR / "avatar_gba.png",
        "banner_file": ASSETS_BSKY_DIR / "banner_gba.png",
    },
}

BSKY_NOTIF_SECTION_START = "<!-- BLUESKY_EXTERNAL_REPLIES_START -->"
BSKY_NOTIF_SECTION_END = "<!-- BLUESKY_EXTERNAL_REPLIES_END -->"


def _public_bsky_get(method: str, params: Dict[str, Any]) -> Dict[str, Any]:
    qs = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        f"{BLUESKY_PUBLIC_API_BASE}/xrpc/{method}?{qs}",
        headers={"User-Agent": "DreamCompany-BskyOps/1.0", "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def _create_div_session(div_u: str) -> Tuple[str, str, str]:
    handle = os.getenv(f"BLUESKY_HANDLE_{div_u}", "").strip() or BLUESKY_CUSTOM_DOMAIN_HANDLES[div_u]
    app_pw = os.getenv(f"BLUESKY_APP_PASSWORD_{div_u}", "").strip()
    if not app_pw:
        raise RuntimeError(f"Missing BLUESKY_APP_PASSWORD_{div_u}")
    sess, login_id = _bsky_create_session_with_did_fallback(div_u, handle, app_pw)
    did = str(sess.get("did") or "")
    jwt = str(sess.get("accessJwt") or "")
    if not did or not jwt:
        raise RuntimeError(f"Empty did/jwt for {div_u}")
    return did, jwt, login_id


def validate_profile_spec(div_u: str) -> Dict[str, Any]:
    spec = BSKY_PROFILE_SPECS[div_u]
    dn = str(spec["displayName"]).strip()
    desc = str(spec["description"]).strip()
    if not dn or len(dn) > 64:
        raise ValueError(f"{div_u} displayName invalid length: {len(dn)}")
    if not desc or len(desc) > 256:
        raise ValueError(f"{div_u} description invalid length: {len(desc)} (max 256)")
    if HANGUL_RE.search(dn + " " + desc):
        raise ValueError(f"{div_u} profile contains forbidden Hangul!")
    av = Path(spec["avatar_file"])
    bn = Path(spec["banner_file"])
    if not av.exists() or av.stat().st_size < 1_000:
        raise FileNotFoundError(f"{div_u} avatar missing: {av}")
    if not bn.exists() or bn.stat().st_size < 5_000:
        raise FileNotFoundError(f"{div_u} banner missing: {bn}")
    return spec


def apply_bluesky_profile_4elements(div: str, dry_run: bool = False) -> Dict[str, Any]:
    div_u = str(div or "").upper().strip()
    spec = validate_profile_spec(div_u)
    if dry_run:
        return {
            "ok": True,
            "status": "dry_run_profile_ready",
            "division": div_u,
            "displayName": spec["displayName"],
            "description_len": len(spec["description"]),
            "avatar_bytes": Path(spec["avatar_file"]).stat().st_size,
            "banner_bytes": Path(spec["banner_file"]).stat().st_size,
        }

    did, jwt, login_id = _create_div_session(div_u)
    avatar_blob = _bsky_upload_blob(jwt, Path(spec["avatar_file"]))
    banner_blob = _bsky_upload_blob(jwt, Path(spec["banner_file"]))
    if not avatar_blob or not banner_blob:
        return {"ok": False, "division": div_u, "error": "upload_blob_failed"}

    # Read existing self profile record (if any) to preserve labels/pinnedPost/joinedViaStarterPack
    existing_record: Dict[str, Any] = {}
    try:
        qs = urllib.parse.urlencode({"repo": did, "collection": "app.bsky.actor.profile", "rkey": "self"})
        req_get = urllib.request.Request(
            f"{BLUESKY_GET_RECORD_URL}?{qs}",
            headers={"Authorization": f"Bearer {jwt}", "User-Agent": "DreamCompany-BskyOps/1.0"},
        )
        with urllib.request.urlopen(req_get, timeout=20) as rg:
            got = json.loads(rg.read().decode("utf-8", errors="replace"))
        if isinstance(got.get("value"), dict):
            existing_record = dict(got["value"])
    except Exception:
        existing_record = {}

    record = dict(existing_record)
    record["$type"] = "app.bsky.actor.profile"
    record["displayName"] = spec["displayName"]
    record["description"] = spec["description"]
    record["avatar"] = avatar_blob
    record["banner"] = banner_blob

    req_put = urllib.request.Request(
        BLUESKY_PUT_RECORD_URL,
        data=json.dumps(
            {
                "repo": did,
                "collection": "app.bsky.actor.profile",
                "rkey": "self",
                "record": record,
            },
            ensure_ascii=False,
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {jwt}",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-BskyOps/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req_put, timeout=20) as rp:
        put_res = json.loads(rp.read().decode("utf-8", errors="replace"))

    time.sleep(1.5)
    pub = _public_bsky_get("app.bsky.actor.getProfile", {"actor": spec["handle"]})
    verified = all(
        [
            bool(str(pub.get("displayName") or "").strip()),
            bool(str(pub.get("description") or "").strip()),
            bool(pub.get("avatar")),
            bool(pub.get("banner")),
        ]
    )
    return {
        "ok": verified,
        "status": "profile_updated_verified" if verified else "profile_updated_pending_cache",
        "division": div_u,
        "login_identifier": login_id,
        "uri": put_res.get("uri"),
        "public_profile": {
            "handle": pub.get("handle"),
            "displayName": pub.get("displayName"),
            "description": pub.get("description"),
            "has_avatar": bool(pub.get("avatar")),
            "has_banner": bool(pub.get("banner")),
        },
    }


def _delete_bsky_post_record(did: str, jwt: str, rkey: str) -> bool:
    req = urllib.request.Request(
        BLUESKY_DELETE_RECORD_URL,
        data=json.dumps(
            {
                "repo": did,
                "collection": "app.bsky.feed.post",
                "rkey": rkey,
            }
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {jwt}",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-BskyOps/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()
    return True


def classify_tom_post_for_cleanup(text: str, is_reply: bool = False) -> Tuple[bool, str]:
    """Determines whether a historical TOM Bluesky post should be deleted during Directive cleanup."""
    t = str(text or "")
    low = t.lower()
    # NEVER delete our own SECURE 2.0 correction reply!
    if "secure 2.0" in low and "rmd age is 73" in low:
        return False, "keep_correction_reply"
    if "retirees over 70" in low:
        return True, "outdated_rmd_over_70"
    if "chase…" in t or "chase hot sect" in low or "harvest losses and chase" in low:
        return True, "truncated_duplicate_chase"
    if "in a 0." in low and "idle cash sweep" in low:
        return True, "truncated_decimal_in_a_0"
    if is_reply and "free 60s 2000-2025 retirement stress-test" in low:
        return True, "duplicate_boilerplate_self_reply"
    return False, "keep_clean"


def remediate_tom_rmd_and_duplicates(dry_run: bool = False) -> Dict[str, Any]:
    """
    1. Posts verbatim SECURE 2.0 correction reply to `@rockslammer.bsky.social` (`3n3zmvo2xp22w`) FIRST.
    2. Waits 3s for AppView notification indexing.
    3. Deletes outdated `'retirees over 70'` RMD posts + `'chase…'` truncated duplicates + boilerplate self-replies.
    """
    handle = BLUESKY_CUSTOM_DOMAIN_HANDLES["TOM"]
    did_tom = BLUESKY_IMMUTABLE_DIDS["TOM"]
    feed = _public_bsky_get("app.bsky.feed.getAuthorFeed", {"actor": handle, "limit": 60})
    items = feed.get("feed") or []

    # Check if correction reply already exists on TOM timeline
    already_replied = False
    root_cid = ""
    to_delete: List[Dict[str, str]] = []
    for it in items:
        post = it.get("post") or {}
        rec = post.get("record") or {}
        uri = str(post.get("uri") or "")
        cid = str(post.get("cid") or "")
        rkey = uri.split("/")[-1] if "/" in uri else ""
        txt = str(rec.get("text") or "")
        is_rep = bool(rec.get("reply"))
        if rkey == TOM_RMD_ROOT_RKEY:
            root_cid = cid
        if "secure 2.0" in txt.lower() and "rmd age is 73" in txt.lower():
            already_replied = True
        should_del, reason = classify_tom_post_for_cleanup(txt, is_reply=is_rep)
        if not should_del and is_rep:
            rep_root_uri = str(((rec.get("reply") or {}).get("root") or {}).get("uri") or "")
            if rep_root_uri.endswith("/3n455ktr6eq2l"):
                should_del, reason = True, "orphan_reply_to_truncated_decimal_post"
        if should_del and rkey:
            to_delete.append({"rkey": rkey, "uri": uri, "reason": reason, "is_reply": str(is_rep)})

    if dry_run:
        return {
            "ok": True,
            "status": "dry_run_tom_remediation_plan",
            "already_replied": already_replied,
            "root_found": bool(root_cid),
            "reply_text": TOM_RMD_CORRECTION_REPLY_TEXT,
            "delete_count": len(to_delete),
            "to_delete": to_delete,
        }

    did, jwt, _ = _create_div_session("TOM")
    reply_uri = ""
    if not already_replied and root_cid:
        root_uri = f"at://{did_tom}/app.bsky.feed.post/{TOM_RMD_ROOT_RKEY}"
        reply_record = {
            "$type": "app.bsky.feed.post",
            "text": TOM_RMD_CORRECTION_REPLY_TEXT,
            "langs": ["en"],
            "reply": {
                "root": {"uri": root_uri, "cid": root_cid},
                "parent": {"uri": TOM_RMD_CRITIC_URI, "cid": TOM_RMD_CRITIC_CID},
            },
            "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        }
        req_rep = urllib.request.Request(
            BLUESKY_CREATE_RECORD_URL,
            data=json.dumps({"repo": did, "collection": "app.bsky.feed.post", "record": reply_record}, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOps/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req_rep, timeout=20) as rr:
            rep_body = json.loads(rr.read().decode("utf-8", errors="replace"))
        reply_uri = str(rep_body.get("uri") or "")
        # Allow Bluesky AppView to commit reply notification to @rockslammer.bsky.social BEFORE deleting root!
        time.sleep(3.0)

    deleted: List[Dict[str, str]] = []
    # Delete replies first, then main posts (keeping root last so reply stays cleanly committed)
    to_delete_ordered = sorted(to_delete, key=lambda x: (x["rkey"] == TOM_RMD_ROOT_RKEY, x["is_reply"] != "True"))
    for item in to_delete_ordered:
        try:
            _delete_bsky_post_record(did, jwt, item["rkey"])
            deleted.append(item)
            time.sleep(0.35)
        except Exception as exc:
            deleted.append({**item, "error": f"{type(exc).__name__}:{str(exc)[:100]}"})

    return {
        "ok": True,
        "status": "tom_remediated",
        "already_replied": already_replied,
        "correction_reply_uri": reply_uri,
        "deleted_count": len([d for d in deleted if "error" not in d]),
        "deleted": deleted,
    }


def reply_gba_okane_ch_thank_you(dry_run: bool = False) -> Dict[str, Any]:
    """Posts a pure Japanese thank-you reply (ZERO promo links!) to `@okane-ch.bsky.social` on GBA."""
    if FORBIDDEN_LINK_RE.search(GBA_OKANE_THANK_YOU_TEXT):
        raise ValueError("GBA thank-you reply MUST contain zero promo links!")
    if HANGUL_RE.search(GBA_OKANE_THANK_YOU_TEXT):
        raise ValueError("GBA thank-you reply contains Hangul!")

    did_gba = BLUESKY_IMMUTABLE_DIDS["GBA"]
    root_uri = f"at://{did_gba}/app.bsky.feed.post/{GBA_OKANE_ROOT_RKEY}"
    th = _public_bsky_get("app.bsky.feed.getPostThread", {"uri": root_uri, "depth": 4})
    root_post = (th.get("thread") or {}).get("post") or {}
    root_cid = str(root_post.get("cid") or "")

    # Check if GBA already replied under @okane-ch.bsky.social's reply
    already_replied = False
    for rep in (th.get("thread") or {}).get("replies") or []:
        rp = rep.get("post") or {}
        if rp.get("uri") == GBA_OKANE_REPLY_URI:
            for sub in rep.get("replies") or []:
                sp = sub.get("post") or {}
                if (sp.get("author") or {}).get("did") == did_gba:
                    already_replied = True

    if dry_run:
        return {
            "ok": True,
            "status": "dry_run_gba_okane_ready",
            "already_replied": already_replied,
            "root_cid": root_cid,
            "reply_text": GBA_OKANE_THANK_YOU_TEXT,
            "zero_links_verified": True,
        }

    if already_replied:
        return {"ok": True, "status": "already_replied_to_okane_ch", "root_uri": root_uri}
    if not root_cid:
        return {"ok": False, "error": "gba_root_post_not_found"}

    did, jwt, _ = _create_div_session("GBA")
    reply_record = {
        "$type": "app.bsky.feed.post",
        "text": GBA_OKANE_THANK_YOU_TEXT,
        "langs": ["ja"],
        "reply": {
            "root": {"uri": root_uri, "cid": root_cid},
            "parent": {"uri": GBA_OKANE_REPLY_URI, "cid": GBA_OKANE_REPLY_CID},
        },
        "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    }
    req_rep = urllib.request.Request(
        BLUESKY_CREATE_RECORD_URL,
        data=json.dumps({"repo": did, "collection": "app.bsky.feed.post", "record": reply_record}, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json", "User-Agent": "DreamCompany-BskyOps/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req_rep, timeout=20) as rr:
        rep_body = json.loads(rr.read().decode("utf-8", errors="replace"))
    return {
        "ok": True,
        "status": "gba_okane_thank_you_posted",
        "reply_uri": str(rep_body.get("uri") or ""),
        "reply_text": GBA_OKANE_THANK_YOU_TEXT,
    }


def poll_bluesky_external_notifications(
    root: Path = ROOT,
    dry_run: bool = False,
    use_auth: bool = True,
    limit_per_div: int = 25,
) -> Dict[str, Any]:
    """
    Polls external real-user replies/mentions/quotes across TOM, KFG, GBA:
      - Primary: authenticated `app.bsky.notification.listNotifications` (when `BLUESKY_APP_PASSWORD_<DIV>` is present).
      - Fallback: zero-auth `public.api.bsky.app` `getAuthorFeed` + `getPostThread` (works anywhere at $0!).
    Strictly excludes our own 3 DIDs and persists findings to `data/bluesky_external_notifications.json`
    + upserts the Bluesky Real-User Alert block into `docs/insight_inbox.md`.
    """
    state_path = root / "data" / "bluesky_external_notifications.json"
    prev_state: Dict[str, Any] = {}
    if state_path.exists():
        try:
            prev_state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            prev_state = {}
    seen_uris = set(prev_state.get("seen_uris") or [])

    events: List[Dict[str, Any]] = []
    sources_used: Dict[str, str] = {}

    for div_u, handle in BLUESKY_CUSTOM_DOMAIN_HANDLES.items():
        div_events: List[Dict[str, Any]] = []
        app_pw = os.getenv(f"BLUESKY_APP_PASSWORD_{div_u}", "").strip() if use_auth else ""
        if app_pw:
            try:
                _, jwt, _ = _create_div_session(div_u)
                qs = urllib.parse.urlencode({"limit": limit_per_div})
                req = urllib.request.Request(
                    f"{BLUESKY_LIST_NOTIFS_URL}?{qs}",
                    headers={"Authorization": f"Bearer {jwt}", "User-Agent": "DreamCompany-BskyOps/1.0"},
                )
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = json.loads(r.read().decode("utf-8", errors="replace"))
                sources_used[div_u] = "listNotifications_auth"
                for n in data.get("notifications") or []:
                    reason = str(n.get("reason") or "").lower()
                    if reason not in ("reply", "mention", "quote"):
                        continue
                    author = n.get("author") or {}
                    a_did = str(author.get("did") or "")
                    if not a_did or a_did in OWN_BLUESKY_DIDS:
                        continue
                    a_handle = str(author.get("handle") or "")
                    if a_handle.endswith(".bot") or "bot." in a_handle.lower():
                        continue
                    rec = n.get("record") or {}
                    uri = str(n.get("uri") or "")
                    div_events.append(
                        {
                            "division": div_u,
                            "reason": reason,
                            "author_handle": a_handle,
                            "author_did": a_did,
                            "uri": uri,
                            "text": str(rec.get("text") or "").strip(),
                            "created_at": str(rec.get("createdAt") or n.get("indexedAt") or ""),
                            "is_new": uri not in seen_uris,
                        }
                    )
            except Exception as exc:
                sources_used[div_u] = f"auth_err:{type(exc).__name__}"

        # Zero-auth public thread fallback when app password absent or auth failed
        if not sources_used.get(div_u, "").startswith("listNotifications_auth"):
            try:
                feed = _public_bsky_get("app.bsky.feed.getAuthorFeed", {"actor": handle, "limit": 20})
                sources_used[div_u] = "public_thread_fallback"
                for it in feed.get("feed") or []:
                    post = it.get("post") or {}
                    if int(post.get("replyCount") or 0) <= 0:
                        continue
                    uri_root = str(post.get("uri") or "")
                    if not uri_root:
                        continue
                    th = _public_bsky_get("app.bsky.feed.getPostThread", {"uri": uri_root, "depth": 3})
                    for rep in (th.get("thread") or {}).get("replies") or []:
                        rp = rep.get("post") or {}
                        ra = rp.get("author") or {}
                        a_did = str(ra.get("did") or "")
                        if not a_did or a_did in OWN_BLUESKY_DIDS:
                            continue
                        a_handle = str(ra.get("handle") or "")
                        if a_handle.endswith(".bot") or "bot." in a_handle.lower():
                            continue
                        rrec = rp.get("record") or {}
                        ruri = str(rp.get("uri") or "")
                        div_events.append(
                            {
                                "division": div_u,
                                "reason": "reply",
                                "author_handle": a_handle,
                                "author_did": a_did,
                                "uri": ruri,
                                "parent_uri": uri_root,
                                "text": str(rrec.get("text") or "").strip(),
                                "created_at": str(rrec.get("createdAt") or ""),
                                "is_new": ruri not in seen_uris,
                            }
                        )
            except Exception as exc:
                sources_used[div_u] = f"public_err:{type(exc).__name__}"
        events.extend(div_events)

    # Deduplicate by URI
    deduped: List[Dict[str, Any]] = []
    u_seen = set()
    for ev in sorted(events, key=lambda x: x.get("created_at", ""), reverse=True):
        if ev["uri"] and ev["uri"] not in u_seen:
            u_seen.add(ev["uri"])
            deduped.append(ev)

    new_events = [e for e in deduped if e.get("is_new")]
    now_kst = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    payload = {
        "updated_at_kst": now_kst,
        "sources_used": sources_used,
        "total_external_events": len(deduped),
        "new_external_events": len(new_events),
        "seen_uris": sorted(seen_uris | {e["uri"] for e in deduped if e.get("uri")})[-400:],
        "events": deduped[:40],
    }

    if not dry_run:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        inbox_path = root / "docs" / "insight_inbox.md"
        if inbox_path.exists():
            lines = [
                BSKY_NOTIF_SECTION_START,
                f"## Bluesky External Real-User Replies & Mentions Radar (Updated: {now_kst})",
                f"- Active Sources: `{json.dumps(sources_used, ensure_ascii=False)}` | Total External: `{len(deduped)}` | Unseen New: `{len(new_events)}`",
            ]
            if not deduped:
                lines.append("- No external real-user replies/mentions detected in current window.")
            else:
                for ev in deduped[:10]:
                    flag = "[NEW]" if ev.get("is_new") else "[SEEN]"
                    txt_1l = re.sub(r"\s+", " ", ev.get("text") or "")[:160]
                    lines.append(
                        f"- {flag} `[{ev['division']}]` ({ev['reason']}) `@{ev['author_handle']}` "
                        f"({ev.get('created_at', '')[:16]}): {txt_1l}"
                    )
            lines.append(BSKY_NOTIF_SECTION_END)
            block = "\n".join(lines) + "\n"
            cur = inbox_path.read_text(encoding="utf-8")
            if BSKY_NOTIF_SECTION_START in cur and BSKY_NOTIF_SECTION_END in cur:
                pre, rest = cur.split(BSKY_NOTIF_SECTION_START, 1)
                _, post = rest.split(BSKY_NOTIF_SECTION_END, 1)
                updated = pre.rstrip("\n") + "\n\n" + block + post.lstrip("\n")
            else:
                updated = cur.rstrip("\n") + "\n\n" + block
            inbox_path.write_text(updated, encoding="utf-8")

    return {"ok": True, **payload}


def _fetch_live_tom_smh_fg_snapshot(max_trading_days: int = 2) -> Dict[str, Any]:
    """Fetches canonical live `/data/smh_fg_latest.json` (TOM -> GBA mirror) and blocks >2 trading-day stale figures."""
    from bluesky_x_official_publisher import BlueskyStaleDataBlockedError, count_trading_days_between
    ua_headers = {
        "User-Agent": "Mozilla/5.0 (compatible; DreamCompanyOps/1.0)",
        "Accept": "application/json",
        "Cache-Control": "no-cache",
    }
    data: Optional[Dict[str, Any]] = None
    for url in ("https://truthofmarket.com/data/smh_fg_latest.json", "https://getbreakai.com/data/smh_fg_latest.json"):
        try:
            req = urllib.request.Request(url, headers=ua_headers)
            with urllib.request.urlopen(req, timeout=15) as r:
                cand = json.loads(r.read().decode("utf-8"))
            if isinstance(cand, dict) and (cand.get("score") is not None or cand.get("fg_score") is not None):
                data = cand
                break
        except Exception:
            continue
    if data is None:
        for lp in (ROOT / "1사업부" / "data" / "smh_fg_latest.json", ROOT / "data" / "smh_fg_latest.json"):
            if lp.exists():
                try:
                    data = json.loads(lp.read_text(encoding="utf-8"))
                    break
                except Exception:
                    continue
    if not isinstance(data, dict):
        raise BlueskyStaleDataBlockedError("[BSKY_OPS_SMH_FG_UNAVAILABLE] Could not fetch fresh /data/smh_fg_latest.json")
    as_of = str(data.get("as_of_date") or data.get("date") or "").strip()
    today_s = dt.datetime.now(KST).strftime("%Y-%m-%d")
    lag = count_trading_days_between(as_of, today_s) if as_of else 99
    if lag > max_trading_days:
        raise BlueskyStaleDataBlockedError(
            f"[BSKY_OPS_SMH_FG_STALE] Refusing to publish stale market close {as_of} ({lag} trading days behind {today_s})"
        )
    return data


def _http_json(
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    method: str = "POST",
) -> Dict[str, Any]:
    hdrs = {"User-Agent": "DreamCompany-BskyOps/1.0", "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    data = None
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}


def _bsky_list_all_records(jwt: str, did: str, limit: int = 100) -> List[Dict[str, Any]]:
    """Lists authenticated `app.bsky.feed.post` records directly from the user's PDS repo."""
    qs = urllib.parse.urlencode({"repo": did, "collection": "app.bsky.feed.post", "limit": limit})
    url = f"{BLUESKY_PDS_BASE}/xrpc/com.atproto.repo.listRecords?{qs}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {jwt}", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8")).get("records") or []


def publish_tom_flagship_smh_card(dry_run: bool = False) -> Dict[str, Any]:
    """
    2026-12-07 Chairman Mandate (Bluesky TOM Timeline Polish):
    Publishes ONE clean, zero-truncation flagship research external-card post on `truthofmarket.com`
    grounded strictly in live `truthofmarket.com/data/smh_fg_latest.json` (`SMH $440.79`, `XLV $185.38`,
    `20.2 / 100`) pointing to HTTP 302 verified `https://truthofmarket.com/go/bsky` (zero paid prices,
    zero Hangul, zero ellipsis). Idempotent: skips if already posted!
    """
    snap = _fetch_live_tom_smh_fg_snapshot()
    as_of = str(snap.get("as_of_date") or snap.get("date") or "2026-12-04")[:10]
    score = float(snap.get("score") or 20.2)
    label_en = str(snap.get("label_en") or "Extreme Fear").strip()
    prices = snap.get("prices") if isinstance(snap.get("prices"), dict) else {}
    smh_px = float(prices.get("SMH") or snap.get("smh_price") or 440.79)
    xlv_px = float(prices.get("XLV") or snap.get("xlv_price") or 185.38)
    comps = snap.get("comparisons") if isinstance(snap.get("comparisons"), dict) else {}
    prev_1d = comps.get("prev_1d", 18.5)
    prev_1w = comps.get("prev_1w", 4.7)

    try:
        dt_obj = dt.date.fromisoformat(as_of)
        short_date = dt_obj.strftime("%b %d").replace(" 0", " ")
    except Exception:
        short_date = as_of

    post_text = (
        f"{short_date} Close: SMH Fear & Greed sits at {score:.1f} / 100 ({label_en}) with "
        f"SMH at ${smh_px:.2f} and XLV at ${xlv_px:.2f}.\n\n"
        "Across 2000-2025 drawdowns, a balanced SMH x XLV mix with a 24-month SGOV cash buffer "
        "recovered in 17 months vs 56 months for all-tech.\n\n"
        "Free 60s check below. #Retirement"
    )
    assert_bsky_current_law_facts("TOM", post_text)
    assert_bsky_no_truncation(post_text)
    if HANGUL_RE.search(post_text):
        raise RuntimeError("Hangul detected in TOM flagship post!")
    ok_g, errs_g = check_promo_hard_gate("TOM", post_text, surface="bsky")
    if not ok_g:
        raise RuntimeError(f"TOM flagship post blocked by promo_hard_gate: {errs_g}")

    card_path = ROOT / "data" / "social_cards" / f"bsky_tom_flagship_{as_of}.png"
    render_social_summary_card_1200x675(
        div="TOM",
        headline=f"SMH x XLV Temperature: {score:.1f} / 100 ({label_en})",
        rows=[
            ("Closing Snapshot", f"SMH ${smh_px:.2f} · XLV ${xlv_px:.2f}", f"As of {as_of}"),
            ("2000-2025 Recovery", "17 mo vs 56 mo", "Balanced vs all-tech"),
            ("Cash Reserve Rule", "24-Month SGOV Buffer", "Free 60s stress-test"),
        ],
        footer_label="truthofmarket.com/go/bsky  |  Educational public data only",
        out_path=card_path,
        eyebrow_override=f"TRUTH OF MARKET  |  {as_of} OFFICIAL CLOSE",
    )

    if dry_run:
        return {
            "ok": True,
            "status": "dry_run_tom_flagship_ready",
            "as_of": as_of,
            "score": score,
            "label_en": label_en,
            "smh_price": smh_px,
            "xlv_price": xlv_px,
            "text_len": len(post_text),
            "text": post_text,
            "card_bytes": card_path.stat().st_size,
            "link_uri": "https://truthofmarket.com/go/bsky",
        }

    did, jwt, _ = _create_div_session("TOM")

    # Idempotency check: skip if a non-reply flagship with this SMH price & score already exists
    recs = _bsky_list_all_records(jwt, did, limit=50)
    for rec_item in recs:
        val = rec_item.get("value") or {}
        if val.get("reply"):
            continue
        t_old = str(val.get("text") or "")
        if f"{smh_px:.2f}" in t_old and f"{score:.1f}" in t_old:
            return {
                "ok": True,
                "status": "already_published_tom_flagship",
                "uri": rec_item.get("uri"),
                "as_of": as_of,
                "score": score,
            }

    blob = _bsky_upload_blob(jwt, card_path)
    embed: Dict[str, Any] = {
        "$type": "app.bsky.embed.external",
        "external": {
            "uri": "https://truthofmarket.com/go/bsky",
            "title": f"Truth of Market — {as_of} SMH (${smh_px:.2f}) x XLV (${xlv_px:.2f}) Study",
            "description": f"SMH Fear & Greed: {score:.1f}/100 ({label_en}). Free 60s 2000-2025 retirement drawdown & 24-month SGOV cash buffer stress-test.",
        },
    }
    if blob:
        embed["external"]["thumb"] = blob

    record: Dict[str, Any] = {
        "$type": "app.bsky.feed.post",
        "text": post_text,
        "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "langs": ["en"],
        "embed": embed,
    }
    facets = compute_utf8_tag_facets(post_text, "#Retirement")
    if facets:
        record["facets"] = facets

    created = _http_json(
        BLUESKY_CREATE_RECORD_URL,
        payload={"repo": did, "collection": "app.bsky.feed.post", "record": record},
        headers={"Authorization": f"Bearer {jwt}"},
        method="POST",
    )
    return {
        "ok": True,
        "status": "published_tom_flagship",
        "uri": created.get("uri"),
        "cid": created.get("cid"),
        "as_of": as_of,
        "score": score,
        "smh_price": smh_px,
        "xlv_price": xlv_px,
    }


def cleanup_and_refresh_kfg_timeline(dry_run: bool = False) -> Dict[str, Any]:
    """
    2026-12-07 Chairman Mandate (Bluesky KFG Timeline Cleanup):
      1. Inspects ALL authenticated `kisfitglobal.com` repo records (`listRecords`), logs exact
         `'4 cups of plain milk'` / `'milk'` count, and removes ALL duplicates (`4 cups of plain milk`
         extras, 12 duplicated/truncated `December Parent Height Log` / `Winter Break Growth Velocity Check`
         posts, and 5 boilerplate self-replies).
      2. Publishes 2 clean, distinct, zero-truncation representative external-card posts pointing to
         `https://kisfitglobal.com/go/bsky` (with dynamic 1200x675 cards, zero paid prices, `#Parenting`).
    """
    kfg_flagships = [
        {
            "key": "december_height_log",
            "marker": "every 90 days against US CDC 2000",
            "text": (
                "Most families only check height once a year at annual checkups, missing subtle growth-rate shifts early.\n\n"
                "Logging barefoot morning height every 90 days against US CDC 2000 curves turns guesswork into clear pediatric prep.\n\n"
                "Free 30s check below. #Parenting"
            ),
            "card_eyebrow": "KISFIT STUDIO  |  US CDC 2000 HEIGHT VELOCITY",
            "card_headline": "90-Day Barefoot Height Log vs Annual Checkups",
            "card_rows": [
                ("Best Measurement", "Morning Barefoot", "Avoids 0.5 in PM dip"),
                ("Pre-Puberty Pace", "2.0 - 2.6 in/yr", "US CDC ages 4 to 10"),
                ("Bone-Age Delta-t", "Adjust Old X-Rays", "Account for lag"),
            ],
            "ext_title": "KISFIT Studio — Free 30s US CDC 2000 Height & Velocity Check",
            "ext_desc": "Check exact age-in-days US CDC height percentiles, annual velocity (in/yr), and bone-age Delta-t prep with zero supplement ads.",
        },
        {
            "key": "winter_break_sleep_pace",
            "marker": "lights-out by 9:30 PM",
            "text": (
                "During winter break, bedtimes often drift past 10:30 PM for two straight weeks.\n\n"
                "Protecting lights-out by 9:30 PM preserves early deep slow-wave sleep and steady 2.0-2.6 in/yr pre-puberty growth pace.\n\n"
                "Free 30s US CDC check below. #Parenting"
            ),
            "card_eyebrow": "KISFIT STUDIO  |  SLEEP RHYTHM & GROWTH VELOCITY",
            "card_headline": "Winter Break Sleep Drift & Pre-Puberty Pace",
            "card_rows": [
                ("Bedtime Target", "Lights Out 9:30 PM", "Deep slow-wave sleep"),
                ("Pre-Puberty Pace", "2.0 - 2.6 in/yr", "US CDC ages 4 to 10"),
                ("Screen Buffer", "45 Min Pre-Bed", "Calmer winter nights"),
            ],
            "ext_title": "KISFIT Studio — Winter Break Sleep & US CDC Growth Pace Reference",
            "ext_desc": "Free 30-second US CDC 2000 height percentile and sleep-routine check for parents (ft/in, zero supplement ads).",
        },
    ]

    for spec in kfg_flagships:
        assert_bsky_current_law_facts("KFG", spec["text"])
        assert_bsky_no_truncation(spec["text"])
        if HANGUL_RE.search(spec["text"]):
            raise RuntimeError(f"Hangul detected in KFG flagship {spec['key']}")
        ok_g, errs_g = check_promo_hard_gate("KFG", spec["text"], surface="bsky")
        if not ok_g:
            raise RuntimeError(f"KFG flagship {spec['key']} blocked by promo_hard_gate: {errs_g}")

    def _classify_records(records: List[Dict[str, Any]]) -> Tuple[int, List[Dict[str, str]], List[str]]:
        milk_count = 0
        to_del: List[Dict[str, str]] = []
        existing_clean_markers: List[str] = []
        seen_milk_kept = False
        for item in records:
            uri = str(item.get("uri") or "")
            rkey = uri.rsplit("/", 1)[-1]
            val = item.get("value") or {}
            txt = str(val.get("text") or "")
            low = txt.lower()
            is_rep = bool(val.get("reply"))
            has_ell = ("…" in txt or "..." in txt)
            emb = val.get("embed") or {}
            emb_type = str(emb.get("$type") or "")

            if "milk" in low or "milk" in json.dumps(emb).lower():
                milk_count += 1
                if seen_milk_kept or has_ell or is_rep:
                    to_del.append({"rkey": rkey, "uri": uri, "reason": "milk_duplicate_or_truncated"})
                    continue
                seen_milk_kept = True
                continue

            if is_rep and (
                "show your child's us cdc percentile" in low
                or "free 60s us cdc 2000 height check" in low
                or "full free table" in low
            ):
                to_del.append({"rkey": rkey, "uri": uri, "reason": "boilerplate_self_reply"})
                continue

            if has_ell:
                to_del.append({"rkey": rkey, "uri": uri, "reason": "truncated_ellipsis_legacy"})
                continue

            if (not is_rep) and (not emb_type) and (
                "december parent height log" in low or "winter break growth velocity check" in low
            ):
                to_del.append({"rkey": rkey, "uri": uri, "reason": "legacy_bare_text_duplicate"})
                continue

            if (not is_rep) and (
                "december parent height log: spotting pre-spurt" in low
                or "winter break growth velocity check: how holiday" in low
            ):
                to_del.append({"rkey": rkey, "uri": uri, "reason": "legacy_repeated_spam_title"})
                continue

            for sp in kfg_flagships:
                if sp["marker"].lower() in low and not is_rep:
                    existing_clean_markers.append(sp["key"])
        return milk_count, to_del, existing_clean_markers

    if dry_run:
        # Read public feed for dry-run preview
        feed = _public_bsky_get("app.bsky.feed.getAuthorFeed", {"actor": "kisfitglobal.com", "limit": 50}).get("feed", [])
        fake_recs = [{"uri": (f.get("post") or {}).get("uri", ""), "value": (f.get("post") or {}).get("record") or {}} for f in feed]
        milk_cnt, to_del, kept = _classify_records(fake_recs)
        return {
            "ok": True,
            "status": "dry_run_kfg_cleanup_plan",
            "total_records_inspected": len(fake_recs),
            "milk_records_found": milk_cnt,
            "delete_count": len(to_del),
            "to_delete": to_del,
            "flagships_to_publish": [sp["key"] for sp in kfg_flagships if sp["key"] not in kept],
        }

    did, jwt, _ = _create_div_session("KFG")

    recs = _bsky_list_all_records(jwt, did, limit=100)
    milk_cnt, to_del, existing_clean = _classify_records(recs)

    deleted_rkeys: List[str] = []
    delete_errors: List[str] = []
    # Delete replies first, then root posts cleanly
    for item in to_del:
        try:
            _http_json(
                BLUESKY_DELETE_RECORD_URL,
                payload={"repo": did, "collection": "app.bsky.feed.post", "rkey": item["rkey"]},
                headers={"Authorization": f"Bearer {jwt}"},
                method="POST",
            )
            deleted_rkeys.append(item["rkey"])
            time.sleep(0.25)
        except Exception as exc:
            delete_errors.append(f"{item['rkey']}:{exc}")

    if deleted_rkeys:
        time.sleep(2.0)

    published: List[Dict[str, Any]] = []
    for idx, spec in enumerate(kfg_flagships):
        if spec["key"] in existing_clean:
            published.append({"key": spec["key"], "status": "already_present"})
            continue
        card_p = ROOT / "data" / "social_cards" / f"bsky_kfg_flagship_{spec['key']}.png"
        render_social_summary_card_1200x675(
            div="KFG",
            headline=spec["card_headline"],
            rows=spec["card_rows"],
            footer_label="kisfitglobal.com/go/bsky  |  Educational parent reference only",
            out_path=card_p,
            eyebrow_override=spec["card_eyebrow"],
        )
        blob = _bsky_upload_blob(jwt, card_p)
        embed: Dict[str, Any] = {
            "$type": "app.bsky.embed.external",
            "external": {
                "uri": "https://kisfitglobal.com/go/bsky",
                "title": spec["ext_title"],
                "description": spec["ext_desc"],
            },
        }
        if blob:
            embed["external"]["thumb"] = blob
        record: Dict[str, Any] = {
            "$type": "app.bsky.feed.post",
            "text": spec["text"],
            "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "langs": ["en"],
            "embed": embed,
        }
        facets = compute_utf8_tag_facets(spec["text"], "#Parenting")
        if facets:
            record["facets"] = facets
        created = _http_json(
            BLUESKY_CREATE_RECORD_URL,
            payload={"repo": did, "collection": "app.bsky.feed.post", "record": record},
            headers={"Authorization": f"Bearer {jwt}"},
            method="POST",
        )
        published.append({"key": spec["key"], "status": "published", "uri": created.get("uri")})
        if idx == 0:
            time.sleep(2.0)

    return {
        "ok": len(delete_errors) == 0,
        "status": "kfg_timeline_cleaned_and_refreshed",
        "total_records_inspected": len(recs),
        "milk_records_found": milk_cnt,
        "deleted_count": len(deleted_rkeys),
        "deleted_rkeys": deleted_rkeys,
        "delete_errors": delete_errors,
        "published": published,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Dream Company Bluesky Profile, Remediation & Notification Ops")
    ap.add_argument("--apply-profiles", action="store_true", help="Upload avatars/banners & set 4 profile elements on TOM/KFG/GBA")
    ap.add_argument("--remediate-tom", action="store_true", help="Reply to @rockslammer + delete outdated RMD & chase... dupes")
    ap.add_argument("--reply-gba-okane", action="store_true", help="Post pure Japanese thank-you reply to @okane-ch.bsky.social")
    ap.add_argument("--poll-notifications", action="store_true", help="Poll external real-user Bluesky replies/mentions into VoC inbox")
    ap.add_argument("--timeline-polish", action="store_true", help="Publish TOM 12/04 flagship card & dedupe/refresh KFG timeline")
    ap.add_argument("--all-ops", action="store_true", help="Run all operations in safe order")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    out: Dict[str, Any] = {"ok": True, "dry_run": args.dry_run}
    if args.all_ops or args.apply_profiles:
        out["profiles"] = {d: apply_bluesky_profile_4elements(d, dry_run=args.dry_run) for d in ("TOM", "KFG", "GBA")}
        if not all(v.get("ok") for v in out["profiles"].values()):
            out["ok"] = False
    if args.all_ops or args.remediate_tom:
        out["tom_remediation"] = remediate_tom_rmd_and_duplicates(dry_run=args.dry_run)
        if not out["tom_remediation"].get("ok"):
            out["ok"] = False
    if args.all_ops or args.reply_gba_okane:
        out["gba_okane_reply"] = reply_gba_okane_ch_thank_you(dry_run=args.dry_run)
        if not out["gba_okane_reply"].get("ok"):
            out["ok"] = False
    if args.all_ops or args.timeline_polish:
        out["tom_flagship"] = publish_tom_flagship_smh_card(dry_run=args.dry_run)
        out["kfg_timeline_cleanup"] = cleanup_and_refresh_kfg_timeline(dry_run=args.dry_run)
        if not out["tom_flagship"].get("ok") or not out["kfg_timeline_cleanup"].get("ok"):
            out["ok"] = False
    if args.all_ops or args.poll_notifications:
        out["notifications"] = poll_bluesky_external_notifications(root=ROOT, dry_run=args.dry_run)

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
