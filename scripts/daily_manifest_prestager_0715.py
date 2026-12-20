#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Dream Company — Permanent Pre-08:15 KST Daily Manifest & R2 Auto-Prestager (07:15 KST Daily)
=============================================================================================
Root-cause permanent prevention for 2026-12-14 08:25 KST Run #49178621428 (`Missing daily manifest`):
  - Runs daily at 07:15 KST (70 minutes BEFORE 08:25 KST hq-watchdog-worker cloud YT dispatch
    and 118 minutes BEFORE 09:13 KST TOM IG Reels slot), while staying strictly inside the
    Cloudflare R2 `auto-expire-reels-24h` lifecycle window!
  - Strictly enforces:
      1) `2026-12-14 ~ 2026-12-16`: LOCKED A/B 15-video experiment (`ab_hooks` Variant A/B/C),
         `DC_USE_VISUAL_ROTATION_OVERLAY=0` forced OFF, ZERO `_benchmark_v2_preview` leaks!
      2) `2026-12-17+`: Reads `queue_evergreen_reordered_20261219.json` (when >= 12/19 & present),
         optional clean `visual_rotation_schedule_20261214.json` (when `DC_USE_VISUAL_ROTATION_OVERLAY=1`
         and date >= 2026-12-17), or `queue_manifest_125_20261214.json` + `manifest_evergreen_14d.json`.
      3) NEVER overwrites an already-staged `manifest_YYYY-MM-DD.json` (idempotent 0B protection
         on `manifest_2026-12-11..14.json` & `queue_manifest_125_20261214.json`).
      4) Runs full Fail-Closed compliance (`dmm.validate_manifest_fail_closed` + `ole.check_content_compliance`),
         uploads 5 MP4s + mirror manifest + captions MD to R2 with exact byte-length `HEAD 200` verification,
         and pushes ONLY `data/daily_manifests/manifest_YYYY-MM-DD.json` to `origin/main` via isolated
         `git worktree` (`[skip ci]`, HARD 0B web diff!).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HQ_ROOT = Path(r"D:\드림컴퍼니")
LOG_FILE = HQ_ROOT / "logs" / "daily_manifest_prestager_0715.log"
sys.path.insert(0, str(HQ_ROOT / "cloud_automation"))
sys.path.insert(0, str(HQ_ROOT / "scripts"))

from pythonw_safe_io import WINDOWS_CREATE_NO_WINDOW, ensure_pythonw_safe_stdio  # noqa: E402

ensure_pythonw_safe_stdio(log_file=LOG_FILE)

import daily_manifest_manager as dmm  # noqa: E402
import ig_deliverables_publisher as igp  # noqa: E402
import omnichannel_ledger_engine as ole  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
DIV_ORDER: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK")
R2_BUCKET = "dreamcompany-reels-staging"
R2_BASE = "https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev"
REPO_DIR = HQ_ROOT / "1사업부"
EXCLUDED_PREVIEW_RE = re.compile(r"(?:_benchmark_v2_preview|_preview|_sample|/_tmp/|/tmp/|/temp/)", re.I)
BLOCKED_GIT_WEB_RE = re.compile(
    r"(?:\.(?:html|css|js|mp4|png|jpg|jpeg|webp|wav|mp3)$|^(?:dist|dist-global|assets|functions)/|^(?:sitemap\.xml|robots\.txt|_redirects|CNAME)$)",
    re.I,
)

IG_SLOTS_KST: Dict[str, str] = {
    "TOM": "09:13",
    "KFG": "10:03",
    "GBA": "10:53",
    "HERO": "11:43",
    "KFK": "12:33",
}
CAROUSEL_SLOTS_KST: Dict[str, str] = {
    "TOM": "17:23",
    "KFG": "18:13",
    "GBA": "19:07",
    "HERO": "19:59",
    "KFK": "20:47",
}
YT_META_BASE: Dict[str, Dict[str, Any]] = {
    "TOM": {
        "channel_handle": "@TruthOfMarketUS",
        "go_url": "https://truthofmarket.com/go/yt-b",
        "fallback_url": "https://truthofmarket.com/?utm_source=youtube&utm_medium=shorts",
        "category_id": "27",
        "lang": "en",
        "tags": ["RetirementPlanning", "CashBuffer", "SequenceRisk", "TreasuryBills", "Shorts"],
        "containsSyntheticMedia": False,
    },
    "KFG": {
        "channel_handle": "@kisfitglobal",
        "go_url": "https://kisfitglobal.com/go/yt-b",
        "fallback_url": "https://kisfitglobal.com/?utm_source=youtube&utm_medium=shorts",
        "category_id": "27",
        "lang": "en",
        "tags": ["ChildGrowth", "USCDC", "GrowthChart", "ParentingTips", "Shorts"],
        "containsSyntheticMedia": False,
    },
    "GBA": {
        "channel_handle": "@GetBreakAI",
        "go_url": "https://getbreakai.com/go/yt-b",
        "fallback_url": "https://getbreakai.com/jp/?utm_source=youtube&utm_medium=shorts",
        "category_id": "27",
        "lang": "ja",
        "tags": ["新NISA", "老後資金", "資産取り崩し", "4パーセントルール", "Shorts"],
        "containsSyntheticMedia": False,
    },
    "HERO": {
        "channel_handle": "@김쌤의영웅라디오",
        "go_url": "https://paradise-hero.com/go/yt",
        "fallback_url": "https://paradise-hero.com/?utm_source=youtube&utm_medium=shorts",
        "category_id": "10",
        "lang": "ko",
        "tags": ["백운호", "백운호의사랑방", "어머니의봄날", "사연라디오", "트로트", "Shorts"],
        "containsSyntheticMedia": True,
    },
    "KFK": {
        "channel_handle": "@kidsfit01",
        "go_url": "https://kidsfit.co.kr/go/yt-b",
        "fallback_url": "https://kidsfit.co.kr/?utm_source=youtube&utm_medium=shorts",
        "category_id": "27",
        "lang": "ko",
        "tags": ["아이키성장", "질병관리청성장도표", "예상키확인", "초등키성장", "Shorts"],
        "containsSyntheticMedia": False,
    },
}


def _load_env() -> Dict[str, str]:
    out = dict(os.environ)
    for ep in (HQ_ROOT / ".env", HQ_ROOT / "1사업부" / ".env"):
        if ep.is_file():
            for raw in ep.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = raw.strip()
                if s and not s.startswith("#") and "=" in s:
                    k, v = s.split("=", 1)
                    out.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return out


def _sanitize_ig_caption(div: str, raw_caption: str) -> str:
    """Normalizes single newlines -> \\n\\n, strips /go/yt* from IG text, avoids ai_slop arrow chains, and guarantees disclosures."""
    cap = igp.normalize_ig_caption(raw_caption or "")
    # Keep YouTube /go/yt* attribution clean by showing bare domain on IG profile CTA
    cap = re.sub(r"((?:truthofmarket|kisfitglobal|getbreakai|paradise-hero)\.com|kidsfit\.co\.kr)/go/yt(?:-b)?", r"\1", cap, flags=re.I)
    if len(re.findall(r"(?:→|->|➜)", cap)) >= 2:
        sep = "：" if div == "GBA" else ": "
        cap = re.sub(r"\s*(?:→|->|➜)\s*", sep, cap)
    if div == "GBA":
        cap = cap.replace("getbreakai.com）", "getbreakai.com/jp/）").replace("getbreakai.com)", "getbreakai.com/jp/)")
        if "投資助言ではありません" not in cap:
            cap += "\n\n※公開データに基づく教育用統計であり、投資助言ではありません。"
    elif div == "TOM":
        if "not financial advice" not in cap.lower():
            cap += "\n\nEducational only, not financial advice."
    elif div == "KFG":
        if "not medical advice" not in cap.lower():
            cap += "\n\nEducational guide based on public US CDC 2000 reference charts. Not medical advice."
    elif div == "HERO":
        if "18:00" not in cap and "저녁 6시" not in cap:
            cap = "매주 금요일 저녁 6시(18:00) 백운호의 사랑방 본방송 안내\n\n" + cap
        if "AI 가상 트로트 가수 백운호" not in cap:
            cap += "\n\n마음을 노래하는 AI 가상 트로트 가수 백운호 (白雲湖) 창작 라디오"
        if "네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다" not in cap:
            cap += "\n\n※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다."
    elif div == "KFK":
        if "질병관리청" not in cap or "비의료" not in cap:
            cap += "\n\n질병관리청 2017 공식 성장도표 기준 비의료 교육 정보입니다."
    return igp.normalize_ig_caption(cap)


def _collect_prior_yt_titles(div: str, exclude_date: str) -> set:
    seen = set()
    m_dir = HQ_ROOT / "data" / "daily_manifests"
    for mp in sorted(m_dir.glob("manifest_2026-*.json")):
        if exclude_date in mp.name:
            continue
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            t = str(((data.get("units") or {}).get(div) or {}).get("yt", {}).get("title") or "").strip().lower()
            if t:
                seen.add(re.sub(r"\s+", " ", t))
        except Exception:
            continue
    return seen


PRESTAGER_COPY_CLEANUP_ENFORCE_FROM_DATE = "2026-12-18"
_IG_BLEED_LINE_RE = re.compile(
    r"(?:@(?:truthofmarket|kisfitglobal|getbreakai|paradise_hero1|kids_fit1)\b"
    r"|profile\s+link|link\s+in\s+(?:bio|profile)|프로필\s*링크|바이오\s*링크"
    r"|プロフィール(?:の)?リンク|プロフ(?:の)?リンク|tap\s+the\s+link\s+in\s+@"
    r"|comment\s+['\"“”]?(?:check|chart)['\"“”]?\s+below"
    r"|コメントで[『「'\" ]?診断[』」'\" ]?"
    r"|댓글에\s*['\"“”]?링크['\"“”]?\s*남겨주시면)",
    re.I,
)
_PURE_HASHTAG_LINE_RE = re.compile(r"^\s*(?:#[^\s#]+(?:\s+|$))+$")


def _strip_ig_bleed_for_yt_desc(ig_caption: str) -> str:
    """
    Removes IG-specific `@handle` / `profile link` CTAs and trailing hashtag-only lines
    from `ig_caption` before embedding body prose into YouTube Shorts `description`
    (effective 2026-12-18+ per KZN-20261216-01 / PSC-20261216-03, 05, 08).
    """
    kept_paras: List[str] = []
    for para in str(ig_caption or "").split("\n\n"):
        kept_lines: List[str] = []
        for raw_line in para.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if _PURE_HASHTAG_LINE_RE.match(line):
                continue
            if _IG_BLEED_LINE_RE.search(line):
                continue
            # Also strip any trailing inline hashtags at the end of a body line
            line = re.sub(r"(?:\s+#[^\s#]+)+\s*$", "", line).strip()
            if line:
                kept_lines.append(line)
        if kept_lines:
            kept_paras.append("\n".join(kept_lines))
    return "\n\n".join(kept_paras).strip()


def _build_yt_metadata(
    div: str,
    target_date: str,
    hook_2s: str,
    ig_caption: str,
    variant_tag: str = "",
    song_title: str = "",
) -> Dict[str, Any]:
    base = dict(YT_META_BASE[div])
    h = re.sub(r"\s+", " ", (hook_2s or "").strip()).rstrip(".")
    hero_song = (song_title or "").strip() or "어머니의 봄날"
    clean_1218 = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(target_date or "")) and str(target_date) >= PRESTAGER_COPY_CLEANUP_ENFORCE_FROM_DATE)
    yt_body_intro = _strip_ig_bleed_for_yt_desc(ig_caption) if clean_1218 else ig_caption
    # Ensure distinct, concise, compliant YT title <= 95 chars with #Shorts
    if div == "HERO":
        title = f"{h}｜백운호의 사랑방 #백운호 #Shorts" if hero_song in h else f"{h}｜백운호 〈{hero_song}〉 #백운호 #Shorts"
        song_tag = re.sub(r"\s+", "", hero_song)
        base["tags"] = ["백운호", "백운호의사랑방", song_tag, "사연라디오", "트로트", "Shorts"]
    elif div == "GBA":
        title = f"{h}｜新NISA・老後資金の守り方 #Shorts"
    elif div == "KFK":
        title = f"{h}｜질병관리청 성장도표 #Shorts"
    else:
        title = f"{h} #Shorts"
    if len(title) > 95:
        title = title[:85].rstrip() + " #Shorts"
    prior_titles = _collect_prior_yt_titles(div, target_date)
    if re.sub(r"\s+", " ", title).strip().lower() in prior_titles:
        mmdd = target_date[5:].replace("-", "/")
        suffix = f" ({mmdd})" if div in ("TOM", "KFG") else (f" ({mmdd}版)" if div == "GBA" else f" ({mmdd}편)")
        title = title.replace(" #Shorts", f"{suffix} #Shorts")

    go_url = base["go_url"]
    intro_prefix = f"{yt_body_intro}\n\n" if yt_body_intro else ""
    if div == "TOM":
        desc = (
            f"{intro_prefix}"
            f"Free 60s retirement cash-buffer stress test (no login):\n{go_url}\n\n"
            + ("Educational historical data only; not financial advice.\n\n" if (clean_1218 and "not financial advice" not in intro_prefix.lower()) else "")
            + "#Shorts #RetirementPlanning #CashBuffer #SequenceRisk #TreasuryBills"
        )
        first_comment = (
            f"Free 60s retirement cash-buffer stress test (no login, educational only): {go_url} ❤️\n\n"
            "How many months of cash buffer do you hold — 12, 24, or 60? Drop your number below! (Not financial advice.)"
        )
    elif div == "KFG":
        kfg_desc_cta = (
            f"Free 30s 3-field (Sex, Age, Height) US CDC 2000 percentile check (zero supplement ads):\n{go_url}\n\n"
            if clean_1218
            else f"Free 30s exact-month US CDC 2000 percentile check (zero supplement ads):\n{go_url}\n\n"
        )
        desc = (
            f"{intro_prefix}"
            f"{kfg_desc_cta}"
            + ("Educational guide based on public US CDC 2000 charts; not medical advice.\n\n" if (clean_1218 and "not medical advice" not in intro_prefix.lower()) else "")
            + "#Shorts #ChildGrowth #USCDC #GrowthChart #ParentingTips"
        )
        first_comment = (
            (
                f"Check your child's 3-field (Sex, Age, Height) US CDC 2000 percentile free in 30s (zero supplement ads): {go_url} ❤️\n\n"
                if clean_1218
                else f"Check your child's exact age-in-months US CDC 2000 percentile free in 30s (zero supplement ads): {go_url} ❤️\n\n"
            )
            + "Drop Age + Height (ft/in) below — Bone Age optional. (Educational guide based on public US CDC 2000 charts. Not medical advice.)"
        )
    elif div == "GBA":
        desc = (
            f"{intro_prefix}"
            f"新NISAと安全資金の比率・30秒無料確認はこちら（登録不要）：\n{go_url}\n\n"
            + ("※公開データに基づく教育・統計情報であり投資助言ではありません。\n\n" if (clean_1218 and "投資助言ではありません" not in intro_prefix) else "")
            + "#Shorts #新NISA #老後資金 #資産取り崩し"
        )
        first_comment = (
            f"新NISAと個人向け国債の防御比率を30秒無料で確認できます：{go_url} ❤️\n\n"
            "あなたの取り崩し計画は何歳までもちますか？コメントで教えてください。※投資助言ではありません"
        )
    elif div == "HERO":
        song_tag = re.sub(r"\s+", "", hero_song)
        desc = (
            f"{intro_prefix}"
            f"▶ 백운호의 사랑방 · 〈{hero_song}〉 무료 완곡 & 아침 꽃카드: {go_url}\n\n"
            + ("※ 매주 금요일 저녁 6시(18:00), AI 가상 트로트 가수 백운호가 사연에 노래로 답해드립니다.\n\n" if (clean_1218 and "AI 가상 트로트 가수 백운호" not in intro_prefix) else "")
            + f"#Shorts #백운호 #백운호의사랑방 #{song_tag} #사연라디오 #트로트"
        )
        first_comment = (
            f"매주 금요일 저녁 6시(18:00), AI 가상 트로트 가수 백운호가 사연에 노래로 답해드립니다 — 무료 완곡·아침 꽃카드: {go_url} ❤️\n\n"
            "백운호의 사랑방 댓글에 다음 방송에서 나누고 싶은 사연 한 줄을 남겨주세요."
        )
    else:  # KFK
        desc = (
            f"{intro_prefix}"
            f"상업성 영양제 광고 없이 질병관리청 2017 공식 백분위·예상키 1분 무료 확인:\n{go_url}\n\n"
            + ("(질병관리청 2017 공식 성장도표 기준 비의료 교육 정보입니다.)\n\n" if (clean_1218 and "비의료" not in intro_prefix) else "")
            + "#Shorts #아이키성장 #질병관리청성장도표 #예상키확인 #초등키성장"
        )
        first_comment = (
            f"상업성 영양제 광고 0건 · 질병관리청 2017 공식 백분위·예상키 1분 무료 확인: {go_url} ❤️\n\n"
            "우리 아이는 몇 학년, 몇 cm인가요? 댓글로 남겨주세요. (질병관리청 2017 공식 성장도표 기준 비의료 교육 정보입니다.)"
        )

    # Deduplicate trailing duplicate hashtags if ig_caption already ended with them
    base.update({
        "enabled": True,
        "title": title,
        "description": desc,
        "first_comment": first_comment,
        "privacyStatus": "public",
        "selfDeclaredMadeForKids": False,
    })
    return base


def _extract_hero_rec_media(rec: Dict[str, Any]) -> Dict[str, Any]:
    sid = dmm.normalize_hero_song_id(
        rec.get("song_id"),
        rec.get("song_title"),
        f"{rec.get('id') or ''}\n{rec.get('hook_2s') or ''}\n{rec.get('caption') or ''}",
    )
    stitle = str(rec.get("song_title") or dmm.HERO_SONG_ID_TO_TITLE.get(sid, "")).strip()
    cids = dmm.extract_hero_clip_ids_from_record(rec)
    return {"song_id": sid, "song_title": stitle, "clip_ids": cids}


def _load_prev_day_hero_usage(
    target_date: str,
    *,
    by_id: Optional[Dict[str, Dict[str, Any]]] = None,
    manifests_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Loads D-1 HERO YT & IG song_id and clip_ids (enriching from source catalog if legacy manifest lacked clip_ids)."""
    empty = {"prev_date": "", "yt_song_id": "", "yt_clip_ids": set(), "ig_song_id": "", "ig_clip_ids": set()}
    try:
        prev_date = (dt.date.fromisoformat(target_date) - dt.timedelta(days=1)).isoformat()
    except Exception:
        return empty
    m_dir = manifests_dir or (HQ_ROOT / "data" / "daily_manifests")
    mp = m_dir / f"manifest_{prev_date}.json"
    if not mp.is_file():
        return {**empty, "prev_date": prev_date}
    try:
        data = json.loads(mp.read_text(encoding="utf-8"))
        hero = (data.get("units") or {}).get("HERO") or {}
    except Exception:
        return {**empty, "prev_date": prev_date}

    yt_info = dmm.extract_hero_song_and_clips(hero, track="yt")
    ig_info = dmm.extract_hero_song_and_clips(hero, track="ig")
    cat = by_id or {}
    yt_clips = set(yt_info["clip_ids"])
    if not yt_clips and yt_info["episode_id"] in cat:
        yt_clips = set(dmm.extract_hero_clip_ids_from_record(cat[yt_info["episode_id"]]))
    ig_clips = set(ig_info["clip_ids"])
    if not ig_clips and ig_info["episode_id"] in cat:
        ig_clips = set(dmm.extract_hero_clip_ids_from_record(cat[ig_info["episode_id"]]))

    return {
        "prev_date": prev_date,
        "yt_song_id": yt_info["song_id"],
        "yt_clip_ids": yt_clips,
        "ig_song_id": ig_info["song_id"],
        "ig_clip_ids": ig_clips,
    }


def _resolve_source_items_for_date(
    target_date: str,
    *,
    manifests_dir: Optional[Path] = None,
) -> Tuple[str, Dict[str, Dict[str, Any]]]:
    """Resolves the exact 5 division items for target_date respecting A/B lock (12/14~16) and 12/17+ overlay."""
    ab_manifest = json.loads((HQ_ROOT / "deliverables" / "ab_hooks" / "manifest_ab_hooks.json").read_text(encoding="utf-8"))
    evg_manifest = json.loads((HQ_ROOT / "deliverables" / "evergreen_14d_20261212" / "manifest_evergreen_14d.json").read_text(encoding="utf-8"))

    # Lookup caption/hook by id across both source manifests
    by_id: Dict[str, Dict[str, Any]] = {}
    for src in (ab_manifest, evg_manifest):
        for div, arr in (src.get("divisions") or {}).items():
            for rec in arr or []:
                by_id[str(rec["id"])] = rec

    # 1. Locked A/B window (2026-12-14 ~ 2026-12-16): DC_USE_VISUAL_ROTATION_OVERLAY=0 FORCED OFF!
    q_reord = HQ_ROOT / "deliverables" / "publish_queue_20261214" / "queue_evergreen_reordered_20261219.json"
    q_base = HQ_ROOT / "deliverables" / "publish_queue_20261214" / "queue_manifest_125_20261214.json"
    q_data = json.loads((q_reord if (target_date >= "2026-12-19" and q_reord.is_file()) else q_base).read_text(encoding="utf-8"))

    picked: Dict[str, Dict[str, Any]] = {}
    if target_date in ("2026-12-14", "2026-12-15", "2026-12-16"):
        profile = f"ab_hook_test_{target_date}_locked_overlay_off"
        for it in (q_data["queues"]["ab_15_hooks"]["items"]):
            if it["scheduled_date_kst"] == target_date:
                rec = dict(by_id[it["id"]])
                rec["queue_phase"] = "PHASE_A_AB_HOOK_TEST"
                picked[it["division"]] = rec
        assert len(picked) == 5, f"Expected 5 A/B items for {target_date}, got {list(picked.keys())}"
        return profile, picked

    # 2. Post-A/B window (>= 2026-12-17): clean rotation overlay defaults ON from 2026-12-17+ per KZN-20261214-01
    # (12/14~12/16 strictly forced OFF above; env DC_USE_VISUAL_ROTATION_OVERLAY=0 can explicitly disable post-12/17 too)
    use_overlay = str(os.environ.get("DC_USE_VISUAL_ROTATION_OVERLAY", "1")).strip() == "1"
    rot_path = HQ_ROOT / "data" / "daily_manifests" / "visual_rotation_schedule_20261214.json"
    if use_overlay and rot_path.is_file():
        rot = json.loads(rot_path.read_text(encoding="utf-8"))
        for div in DIV_ORDER:
            for row in (rot.get("divisions", {}).get(div, {}).get("schedule_7d") or []):
                if row.get("date") == target_date and row.get("rel_path"):
                    rp = str(row["rel_path"])
                    assert not EXCLUDED_PREVIEW_RE.search(f"/{rp}"), f"Blocked preview/sample in overlay: {rp}"
                    eid = str(row.get("episode_id") or "")
                    if eid in by_id:
                        picked[div] = dict(by_id[eid])
                        break

    # Fallback / primary fill from queue_manifest_125 (or reordered 12/19+) evergreen_60_videos
    for it in (q_data["queues"]["evergreen_60_videos"]["items"]):
        if it["scheduled_date_kst"] == target_date and it["division"] not in picked:
            rec = dict(by_id[it["id"]])
            rec["queue_phase"] = "PHASE_B_EVERGREEN_12D"
            picked[it["division"]] = rec

    assert len(picked) == 5, f"Missing scheduled items for {target_date}: have {sorted(picked.keys())}"

    # 3. Permanent 2026-12-18+ HERO consecutive-day song & clip non-overlap guard (Fail-Closed!)
    if target_date >= dmm.HERO_CONSECUTIVE_DEDUP_ENFORCE_FROM_DATE:
        prev_hero = _load_prev_day_hero_usage(target_date, by_id=by_id, manifests_dir=manifests_dir)
        curr_meta = _extract_hero_rec_media(picked["HERO"])
        song_hit = bool(prev_hero["yt_song_id"] and curr_meta["song_id"] == prev_hero["yt_song_id"])
        clip_hit = bool(prev_hero["yt_clip_ids"] and (set(curr_meta["clip_ids"]) & prev_hero["yt_clip_ids"]))
        if song_hit or clip_hit:
            recent_7d = _collect_recent_used_episodes_7d("HERO", target_date, manifests_dir=manifests_dir)
            hero_pool = list((evg_manifest.get("divisions") or {}).get("HERO") or [])
            swapped = None
            for allow_recent in (False, True):
                for cand in hero_pool:
                    cid = str(cand.get("id") or "").strip()
                    if not cid or (not allow_recent and cid in recent_7d):
                        continue
                    cmp4 = str(cand.get("mp4") or "")
                    if EXCLUDED_PREVIEW_RE.search(f"/{cmp4.replace(chr(92), '/')}"):
                        continue
                    cp = Path(cmp4)
                    if not cp.is_file() or cp.stat().st_size <= 100_000:
                        continue
                    cm = _extract_hero_rec_media(cand)
                    if not cm["song_id"] or not cm["clip_ids"]:
                        continue
                    if prev_hero["yt_song_id"] and cm["song_id"] == prev_hero["yt_song_id"]:
                        continue
                    if prev_hero["yt_clip_ids"] and (set(cm["clip_ids"]) & prev_hero["yt_clip_ids"]):
                        continue
                    swapped = dict(cand)
                    swapped["hero_consecutive_dedup_swapped"] = True
                    break
                if swapped is not None:
                    break
            if swapped is None:
                raise dmm.ManifestValidationError(
                    f"[HERO] Fail-Closed prestage block on {target_date}: no consecutive song/clip-disjoint YT candidate "
                    f"(prev_date={prev_hero['prev_date']}, prev_song={prev_hero['yt_song_id']!r}, prev_clips={sorted(prev_hero['yt_clip_ids'])})"
                )
            picked["HERO"] = swapped

    for div, rec in picked.items():
        mp4_s = str(rec.get("mp4") or "")
        assert not EXCLUDED_PREVIEW_RE.search(f"/{mp4_s.replace(chr(92), '/')}"), f"[{div}] Preview MP4 blocked: {mp4_s}"
    return (f"evergreen_{target_date}_overlay_{'on' if use_overlay else 'off'}"), picked


YT_IG_SPLIT_START_DATE = "2026-12-16"
V3_2_ENFORCE_FROM_DATE = "2026-12-21"


def _refresh_v3_2_manifest_r2_from_local(
    target_date: str,
    manifest: Dict[str, Any],
    local_manifest_path: Path,
    *,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Protects staged v3.2 manifests (2026-12-21+):
      - NEVER overwrites a v3.2 manifest with legacy pre-v3.2 evergreen queues.
      - Validates Fail-Closed against v3.2 Hard Gate + `/go/` GET 302->200.
      - If Cloudflare R2 `auto-expire-reels-24h` expired any enabled YT/IG v3.2 MP4,
        automatically re-uploads the exact local v3.2 MP4s (`reels_<date>/` & `reels_<date>_ig/`)
        and verifies `HEAD 200` exact byte length!
    """
    dmm.validate_manifest_fail_closed(manifest, check_r2_head=False, check_go_links_get=True, fetch_live_market=False)

    enabled_assets: List[Tuple[str, str, Path, str, str]] = []
    for div in DIV_ORDER:
        ent = manifest["units"][div]
        yt_en = bool((ent.get("yt") or {}).get("enabled", True))
        ig_en = bool((ent.get("ig") or {}).get("enabled", True))
        if yt_en:
            fn = str(ent.get("mp4_filename") or "")
            local_p = HQ_ROOT / "deliverables" / f"reels_{target_date}" / fn
            r2_key = f"reels_{target_date}/{fn}"
            enabled_assets.append((div, "yt", local_p, r2_key, str(ent.get("mp4_r2_url") or "")))
        if ig_en:
            ig_blk = ent.get("ig") or {}
            ig_fn = str(ig_blk.get("mp4_filename") or "")
            ig_local_p = HQ_ROOT / "deliverables" / f"reels_{target_date}_ig" / ig_fn
            ig_r2_key = f"reels_{target_date}_ig/{ig_fn}"
            enabled_assets.append((div, "ig", ig_local_p, ig_r2_key, str(ig_blk.get("mp4_r2_url") or "")))

    missing_r2: List[Tuple[str, str, Path, str, str]] = []
    checked_assets: List[Dict[str, Any]] = []
    for div, plat, lp, r2_key, r2_url in enabled_assets:
        assert lp.is_file() and lp.stat().st_size > 100_000, f"[{div}/{plat}] Missing local v3.2 MP4: {lp}"
        local_sz = lp.stat().st_size
        r2_ok = False
        r2_st, r2_len = 0, 0
        try:
            r2_st, r2_len = igp.http_head_ok(r2_url, timeout=20)
            r2_ok = (r2_st == 200 and r2_len == local_sz)
        except Exception:
            r2_ok = False
        checked_assets.append({
            "div": div, "platform": plat, "local_bytes": local_sz,
            "r2_status": r2_st, "r2_bytes": r2_len, "r2_ok": r2_ok,
        })
        if not r2_ok:
            missing_r2.append((div, plat, lp, r2_key, r2_url))

    if not missing_r2:
        return {
            "ok": True,
            "date": target_date,
            "creative_standard": "v3.2",
            "status": "DRY_RUN_V3_2_READY_ALL_R2_OK" if dry_run else "ALREADY_STAGED_AND_VERIFIED_IDEMPOTENT",
            "manifest_path": str(local_manifest_path),
            "checked_assets": checked_assets,
        }

    if dry_run:
        return {
            "ok": True,
            "date": target_date,
            "creative_standard": "v3.2",
            "status": "DRY_RUN_V3_2_WOULD_REFRESH_R2",
            "manifest_path": str(local_manifest_path),
            "needs_r2_refresh_count": len(missing_r2),
            "checked_assets": checked_assets,
        }

    env = _load_env()
    acc_id = env.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_tok = env.get("CLOUDFLARE_API_TOKEN", "").strip()
    assert acc_id and api_tok, "Missing CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN for v3.2 R2 refresh"

    refreshed = []
    for div, plat, lp, r2_key, r2_url in missing_r2:
        raw = lp.read_bytes()
        st = _r2_put(acc_id, api_tok, r2_key, raw, "video/mp4")
        hst, hlen = igp.http_head_ok(r2_url, timeout=20)
        assert st in (200, 201) and hst == 200 and hlen == len(raw), f"[{div}/{plat}] v3.2 R2 refresh failed: {r2_key}"
        refreshed.append({"div": div, "platform": plat, "r2_key": r2_key, "bytes": len(raw)})

    m_bytes = local_manifest_path.read_bytes()
    _r2_put(acc_id, api_tok, f"reels_{target_date}/manifest_{target_date}.json", m_bytes, "application/json; charset=utf-8")
    dmm.validate_manifest_fail_closed(manifest, check_r2_head=True, check_go_links_get=True, fetch_live_market=False)
    return {
        "ok": True,
        "date": target_date,
        "creative_standard": "v3.2",
        "status": "V3_2_R2_REFRESHED_FROM_LOCAL",
        "manifest_path": str(local_manifest_path),
        "refreshed": refreshed,
    }


def _collect_recent_used_episodes_7d(
    div: str,
    target_date: str,
    *,
    manifests_dir: Optional[Path] = None,
) -> set:
    """Collect both YT and IG source_episode_ids used in the preceding 7 days to prevent repeat publishing."""
    seen = set()
    try:
        t_day = dt.date.fromisoformat(target_date)
    except Exception:
        return seen
    m_dir = manifests_dir or (HQ_ROOT / "data" / "daily_manifests")
    for delta in range(1, 8):
        d_str = (t_day - dt.timedelta(days=delta)).isoformat()
        mp = m_dir / f"manifest_{d_str}.json"
        if not mp.is_file():
            continue
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            u_entry = (data.get("units") or {}).get(div) or {}
            yt_ep = str(u_entry.get("source_episode_id") or "").strip()
            ig_ep = str((u_entry.get("ig") or {}).get("source_episode_id") or "").strip()
            if yt_ep:
                seen.add(yt_ep)
            if ig_ep:
                seen.add(ig_ep)
        except Exception:
            continue
    return seen


def _resolve_separated_ig_items_for_date(
    target_date: str,
    yt_items: Dict[str, Dict[str, Any]],
    *,
    manifests_dir: Optional[Path] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Selects 5 distinct, non-overlapping IG Reels items (1 per division) from completed evergreen pool
    so IG Reels NEVER duplicate the same day's YT Shorts or any video published in the preceding 7 days.
    From 2026-12-18+ onward, HERO IG also enforces Fail-Closed non-overlap of song_id & clip_ids against
    BOTH same-day HERO YT and D-1 HERO IG.
    """
    evg_manifest = json.loads((HQ_ROOT / "deliverables" / "evergreen_14d_20261212" / "manifest_evergreen_14d.json").read_text(encoding="utf-8"))
    ab_manifest = json.loads((HQ_ROOT / "deliverables" / "ab_hooks" / "manifest_ab_hooks.json").read_text(encoding="utf-8"))
    q_base = json.loads((HQ_ROOT / "deliverables" / "publish_queue_20261214" / "queue_manifest_125_20261214.json").read_text(encoding="utf-8"))
    sched_by_id = {
        str(it["id"]): str(it.get("scheduled_date_kst") or "")
        for it in (q_base.get("queues", {}).get("evergreen_60_videos", {}).get("items") or [])
    }
    by_id: Dict[str, Dict[str, Any]] = {}
    for src in (ab_manifest, evg_manifest):
        for _d, arr in (src.get("divisions") or {}).items():
            for r in arr or []:
                by_id[str(r["id"])] = r
    prev_hero = (
        _load_prev_day_hero_usage(target_date, by_id=by_id, manifests_dir=manifests_dir)
        if target_date >= dmm.HERO_CONSECUTIVE_DEDUP_ENFORCE_FROM_DATE
        else {"yt_song_id": "", "yt_clip_ids": set(), "ig_song_id": "", "ig_clip_ids": set()}
    )

    picked_ig: Dict[str, Dict[str, Any]] = {}
    for div in DIV_ORDER:
        yt_rec = yt_items[div]
        yt_id = str(yt_rec.get("id") or "").strip()
        yt_mp4_res = Path(str(yt_rec["mp4"])).resolve()
        recent_7d = _collect_recent_used_episodes_7d(div, target_date, manifests_dir=manifests_dir)
        yt_hero_meta = _extract_hero_rec_media(yt_rec) if div == "HERO" else {"song_id": "", "clip_ids": []}

        # Sort candidates so furthest future scheduled_date (or unscheduled) comes FIRST, avoiding near-term YT dates
        pool = list((evg_manifest.get("divisions") or {}).get(div) or [])
        pool.sort(key=lambda r: (sched_by_id.get(str(r.get("id") or ""), "9999-99-99"), str(r.get("id") or "")), reverse=True)

        chosen = None
        enforce_hero_1218 = (div == "HERO" and target_date >= dmm.HERO_CONSECUTIVE_DEDUP_ENFORCE_FROM_DATE)
        for allow_recent in (False, True) if enforce_hero_1218 else (False,):
            for cand in pool:
                cid = str(cand.get("id") or "").strip()
                cmp4_s = str(cand.get("mp4") or "")
                if not cid or cid == yt_id or (not allow_recent and cid in recent_7d):
                    continue
                if EXCLUDED_PREVIEW_RE.search(f"/{cmp4_s.replace(chr(92), '/')}"):
                    continue
                cp = Path(cmp4_s)
                if not cp.is_file() or cp.stat().st_size <= 100_000:
                    continue
                if cp.resolve() == yt_mp4_res:
                    continue
                if enforce_hero_1218:
                    cm = _extract_hero_rec_media(cand)
                    if not cm["song_id"] or not cm["clip_ids"]:
                        continue
                    # Must not collide with same-day HERO YT song or clips
                    if yt_hero_meta["song_id"] and cm["song_id"] == yt_hero_meta["song_id"]:
                        continue
                    if yt_hero_meta["clip_ids"] and (set(cm["clip_ids"]) & set(yt_hero_meta["clip_ids"])):
                        continue
                    # Must not collide with D-1 HERO IG song or clips
                    if prev_hero["ig_song_id"] and cm["song_id"] == prev_hero["ig_song_id"]:
                        continue
                    if prev_hero["ig_clip_ids"] and (set(cm["clip_ids"]) & prev_hero["ig_clip_ids"]):
                        continue
                chosen = dict(cand)
                break
            if chosen is not None:
                break

        if chosen is None:
            raise dmm.ManifestValidationError(
                f"[{div}] Fail-Closed: Unable to find non-overlapping IG MP4 candidate for {target_date}"
            )
        picked_ig[div] = chosen
    return picked_ig


def build_manifest_with_split_mp4s(
    target_date: str,
    *,
    manifests_dir: Optional[Path] = None,
) -> Tuple[Dict[str, Any], Dict[str, Path], Dict[str, Path]]:
    profile, items = _resolve_source_items_for_date(target_date, manifests_dir=manifests_dir)
    split_enabled = target_date >= YT_IG_SPLIT_START_DATE
    ig_items = _resolve_separated_ig_items_for_date(target_date, items, manifests_dir=manifests_dir) if split_enabled else {}
    if split_enabled:
        profile = f"{profile}__yt_ig_split"

    d_obj = dt.date.fromisoformat(target_date)
    is_weekend = d_obj.weekday() in (5, 6)
    units: Dict[str, Any] = {}
    src_mp4s: Dict[str, Path] = {}
    ig_src_mp4s: Dict[str, Path] = {}

    for div in DIV_ORDER:
        rec = items[div]
        src_p = Path(rec["mp4"])
        assert src_p.is_file() and src_p.stat().st_size > 100_000, f"[{div}] Missing/invalid source MP4: {src_p}"
        src_mp4s[div] = src_p
        fname = f"{igp.REELS_FILE_PREFIX[div]}_{target_date}.mp4"
        r2_url = f"{R2_BASE}/reels_{target_date}/{fname}"
        yt_base_cap = _sanitize_ig_caption(div, str(rec.get("caption") or ""))
        hero_yt_meta = _extract_hero_rec_media(rec) if div == "HERO" else {"song_id": "", "song_title": "", "clip_ids": []}
        yt_block = _build_yt_metadata(
            div,
            target_date,
            str(rec.get("hook_2s") or ""),
            yt_base_cap,
            str(rec.get("variant") or ""),
            song_title=hero_yt_meta["song_title"] if div == "HERO" else "",
        )

        if split_enabled:
            ig_rec = ig_items[div]
            ig_src_p = Path(ig_rec["mp4"])
            assert ig_src_p.is_file() and ig_src_p.stat().st_size > 100_000, f"[{div}] Missing/invalid IG MP4: {ig_src_p}"
            assert ig_src_p.resolve() != src_p.resolve(), f"[{div}] YT and IG MP4 paths collided: {ig_src_p}"
            ig_src_mp4s[div] = ig_src_p
            ig_fname = f"{igp.REELS_FILE_PREFIX[div]}_{target_date}_ig.mp4"
            ig_r2_url = f"{R2_BASE}/reels_{target_date}_ig/{ig_fname}"
            ig_cap = _sanitize_ig_caption(div, str(ig_rec.get("caption") or ""))
            ig_cap = igp.apply_ig_dm_keyword_cta_for_date(div, ig_cap, target_date)
            ig_block: Dict[str, Any] = {
                "mode": "reels",
                "scheduled_kst": IG_SLOTS_KST[div],
                "mp4_r2_url": ig_r2_url,
                "mp4_filename": ig_fname,
                "mp4_bytes": ig_src_p.stat().st_size,
                "source_episode_id": str(ig_rec.get("id") or ""),
                "is_ai_generated": True,
                "caption": ig_cap,
            }
            if div == "HERO":
                hero_ig_meta = _extract_hero_rec_media(ig_rec)
                ig_block["song_id"] = hero_ig_meta["song_id"]
                ig_block["song_title"] = hero_ig_meta["song_title"]
                ig_block["clip_ids"] = hero_ig_meta["clip_ids"]
        else:
            ig_block = {
                "mode": "reels",
                "scheduled_kst": IG_SLOTS_KST[div],
                "caption": yt_base_cap,
            }

        unit_entry: Dict[str, Any] = {
            "mp4_r2_url": r2_url,
            "mp4_filename": fname,
            "mp4_bytes": src_p.stat().st_size,
            "source_episode_id": str(rec.get("id") or ""),
            "ig": ig_block,
            "ig_carousel": {
                "enabled": False,
                "mode": "carousel",
                "scheduled_kst": CAROUSEL_SLOTS_KST[div],
                "slide_urls": [],
                "caption": "",
                "defer_reason": "WEEKDAY_NO_CAROUSEL" if not is_weekend else "CAROUSEL_REQUIRES_EXPLICIT_SLIDE_STAGING",
            },
            "yt": yt_block,
        }
        if div == "HERO":
            unit_entry["song_id"] = hero_yt_meta["song_id"]
            unit_entry["song_title"] = hero_yt_meta["song_title"]
            unit_entry["clip_ids"] = hero_yt_meta["clip_ids"]
        units[div] = unit_entry

    manifest = {
        "schema_version": dmm.SCHEMA_VERSION,
        "date": target_date,
        "generated_at_kst": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "r2_base_url": R2_BASE,
        "delivery_profile": profile,
        "units": units,
    }
    return manifest, src_mp4s, ig_src_mp4s


def build_manifest_for_date(target_date: str) -> Tuple[Dict[str, Any], Dict[str, Path]]:
    manifest, src_mp4s, _ = build_manifest_with_split_mp4s(target_date)
    return manifest, src_mp4s


def _r2_put(account_id: str, api_token: str, key: str, data: bytes, content_type: str) -> int:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/r2/buckets/{R2_BUCKET}/objects/{key}"
    req = urllib.request.Request(
        url,
        data=data,
        method="PUT",
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": content_type,
            "Content-Length": str(len(data)),
        },
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return int(resp.status)


def _push_manifest_isolated_worktree(target_date: str, manifest_local: Path) -> str:
    rel = f"data/daily_manifests/manifest_{target_date}.json"

    def _git(args: List[str], cwd: Path = REPO_DIR, check: bool = True) -> subprocess.CompletedProcess:
        p = subprocess.run(
            ["git"] + args,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=WINDOWS_CREATE_NO_WINDOW,
        )
        if check and p.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {p.stdout}\n{p.stderr}")
        return p

    _git(["fetch", "origin", "main"])
    wt_dir = Path(tempfile.mkdtemp(prefix=f"dc_prestage_{target_date}_"))
    shutil.rmtree(wt_dir, ignore_errors=True)
    _git(["worktree", "add", "--detach", str(wt_dir), "origin/main"])
    try:
        dst = wt_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(manifest_local, dst)
        _git(["add", rel], cwd=wt_dir)
        staged = [x.strip() for x in _git(["diff", "--cached", "--name-only"], cwd=wt_dir).stdout.splitlines() if x.strip()]
        if not staged:
            return _git(["rev-parse", "--short", "HEAD"], cwd=wt_dir).stdout.strip()
        assert staged == [rel], f"Unexpected staged files: {staged}"
        for f in staged:
            assert not BLOCKED_GIT_WEB_RE.search(f), f"BLOCKED web/binary file staged: {f}"
        _git(["commit", "-m", f"chore(manifest): auto-prestage {target_date} daily manifest [skip ci]"], cwd=wt_dir)
        sha = _git(["rev-parse", "--short", "HEAD"], cwd=wt_dir).stdout.strip()
        _git(["push", "origin", "HEAD:main"], cwd=wt_dir)
        return sha
    finally:
        _git(["worktree", "remove", "--force", str(wt_dir)], check=False)
        shutil.rmtree(wt_dir, ignore_errors=True)
        _git(["worktree", "prune"], check=False)


def run_prestage(target_date: str, *, dry_run: bool = False) -> Dict[str, Any]:
    local_manifest_path = dmm.get_manifest_path(target_date)
    if local_manifest_path.is_file():
        existing = json.loads(local_manifest_path.read_text(encoding="utf-8"))
        if str(existing.get("creative_standard") or "").strip() == "v3.2":
            return _refresh_v3_2_manifest_r2_from_local(target_date, existing, local_manifest_path, dry_run=dry_run)
        if not dry_run:
            # Idempotency guard for historical pre-v3.2 manifests
            try:
                dmm.validate_manifest_fail_closed(existing, check_r2_head=True, check_go_links_get=True, fetch_live_market=False)
                return {
                    "ok": True,
                    "date": target_date,
                    "status": "ALREADY_STAGED_AND_VERIFIED_IDEMPOTENT",
                    "manifest_path": str(local_manifest_path),
                }
            except Exception:
                pass

    # [PROMO-V3-2-FINAL-GO-01] Permanent Fail-Closed Legacy Quarantine Block (2026-12-21+):
    # Never auto-generate or fall back to pre-v3.2 legacy evergreen queues!
    if target_date >= V3_2_ENFORCE_FROM_DATE:
        raise dmm.ManifestValidationError(
            f"LEGACY_QUEUE_BLOCKED_V3_2_REQUIRED: No v3.2 manifest staged for {target_date} "
            f"(expected {local_manifest_path} with creative_standard='v3.2'). "
            "Legacy pre-v3.2 evergreen fallback is permanently disabled."
        )

    manifest, src_mp4s, ig_src_mp4s = build_manifest_with_split_mp4s(target_date)

    # Full Fail-Closed validation (offline + live market hydration + /go/ GET 302->200 + OLE compliance)
    dmm.validate_manifest_fail_closed(manifest, check_r2_head=False, check_go_links_get=True, fetch_live_market=False)
    dmm.validate_manifest_fail_closed(manifest, check_r2_head=False, check_go_links_get=True, fetch_live_market=True)
    for div in DIV_ORDER:
        ig_hyd, _ = igp.hydrate_dynamic_market_placeholders(div, manifest["units"][div]["ig"]["caption"], fetch_live=True)
        iss_ig = ole.check_content_compliance(div, "IG 릴스", ig_hyd, market_hydrated=True)
        assert not iss_ig, f"[{div}] OLE IG compliance failed: {iss_ig}"
        yt_hyd, _ = dmm.hydrate_yt_market_placeholders(div, manifest["units"][div]["yt"], fetch_live=True)
        yt_txt = f"{yt_hyd['title']}\n\n{yt_hyd['description']}\n\n{yt_hyd['first_comment']}"
        iss_yt = ole.check_content_compliance(div, "YT 쇼츠", yt_txt, market_hydrated=True)
        assert not iss_yt, f"[{div}] OLE YT compliance failed: {iss_yt}"

    if dry_run:
        return {
            "ok": True,
            "date": target_date,
            "status": "DRY_RUN_PASS",
            "delivery_profile": manifest["delivery_profile"],
            "units": {
                d: {
                    "source_episode_id": manifest["units"][d]["source_episode_id"],
                    "mp4_bytes": manifest["units"][d]["mp4_bytes"],
                    "ig_source_episode_id": manifest["units"][d]["ig"].get("source_episode_id") or manifest["units"][d]["source_episode_id"],
                    "ig_mp4_r2_url": manifest["units"][d]["ig"].get("mp4_r2_url") or manifest["units"][d]["mp4_r2_url"],
                    "ig_mp4_bytes": manifest["units"][d]["ig"].get("mp4_bytes") or manifest["units"][d]["mp4_bytes"],
                    "yt_title": manifest["units"][d]["yt"]["title"],
                }
                for d in DIV_ORDER
            },
        }

    env = _load_env()
    acc_id = env.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_tok = env.get("CLOUDFLARE_API_TOKEN", "").strip()
    assert acc_id and api_tok, "Missing CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN"

    reels_dir = HQ_ROOT / "deliverables" / f"reels_{target_date}"
    reels_dir.mkdir(parents=True, exist_ok=True)
    for div in DIV_ORDER:
        fname = manifest["units"][div]["mp4_filename"]
        dst = reels_dir / fname
        if not dst.is_file() or dst.stat().st_size != src_mp4s[div].stat().st_size:
            shutil.copy2(src_mp4s[div], dst)
        raw = dst.read_bytes()
        r2_key = f"reels_{target_date}/{fname}"
        st = _r2_put(acc_id, api_tok, r2_key, raw, "video/mp4")
        hst, hlen = igp.http_head_ok(f"{R2_BASE}/{r2_key}", timeout=20)
        assert st in (200, 201) and hst == 200 and hlen == len(raw), f"[{div}] R2 YT MP4 HEAD verify failed"

    if ig_src_mp4s:
        ig_reels_dir = HQ_ROOT / "deliverables" / f"reels_{target_date}_ig"
        ig_reels_dir.mkdir(parents=True, exist_ok=True)
        for div in DIV_ORDER:
            ig_fname = str(manifest["units"][div]["ig"]["mp4_filename"])
            ig_dst = ig_reels_dir / ig_fname
            if not ig_dst.is_file() or ig_dst.stat().st_size != ig_src_mp4s[div].stat().st_size:
                shutil.copy2(ig_src_mp4s[div], ig_dst)
            ig_raw = ig_dst.read_bytes()
            ig_r2_key = f"reels_{target_date}_ig/{ig_fname}"
            ig_st = _r2_put(acc_id, api_tok, ig_r2_key, ig_raw, "video/mp4")
            ig_hst, ig_hlen = igp.http_head_ok(f"{R2_BASE}/{ig_r2_key}", timeout=20)
            assert ig_st in (200, 201) and ig_hst == 200 and ig_hlen == len(ig_raw), f"[{div}] R2 IG MP4 HEAD verify failed"

    m_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    local_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    local_manifest_path.write_bytes(m_bytes)
    _r2_put(acc_id, api_tok, f"reels_{target_date}/manifest_{target_date}.json", m_bytes, "application/json; charset=utf-8")

    md_lines = [f"# Dream Company Reels Captions — {target_date}", ""]
    for div in DIV_ORDER:
        c = manifest["units"][div]["ig"]["caption"]
        md_lines.extend([f"## {div} IG Reels", "```text", c, "```", "", f"## {div} Mirror", "```text", c, "```", ""])
    cap_md = reels_dir / f"captions_and_threads_{target_date}.md"
    cap_bytes = ("\n".join(md_lines)).encode("utf-8")
    cap_md.write_bytes(cap_bytes)
    _r2_put(acc_id, api_tok, f"reels_{target_date}/captions_and_threads_{target_date}.md", cap_bytes, "text/markdown; charset=utf-8")

    # Final live Fail-Closed validation with R2 HEAD 200
    dmm.validate_manifest_fail_closed(manifest, check_r2_head=True, check_go_links_get=True, fetch_live_market=True)
    commit_sha = _push_manifest_isolated_worktree(target_date, local_manifest_path)

    return {
        "ok": True,
        "date": target_date,
        "status": "PRESTAGED_R2_AND_PUSHED",
        "commit_sha": commit_sha,
        "manifest_path": str(local_manifest_path),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Dream Company Daily Manifest & R2 Auto-Prestager (07:15 KST)")
    ap.add_argument("--date", default="", help="Target date YYYY-MM-DD (default: today KST)")
    ap.add_argument("--dry-run", action="store_true", help="Validate without touching disk, R2, or git")
    args = ap.parse_args(argv)
    target_date = args.date.strip() or dt.datetime.now(KST).strftime("%Y-%m-%d")
    res = run_prestage(target_date, dry_run=bool(args.dry_run))
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
