#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Dream Company — Next-Week (2026-12-14~) 125-Asset Publish Queue Builder &
Deterministic A/B Winner Evaluator + Evergreen Reorder Engine.

Strict Chairman Guardrails (2026-12-12 12:07 KST):
  - 0B live web changes across all 5 domains, 0cr Flow spend, 0 git binary commits.
  - Phase A (12/14~12/16, 3 days): 15 First-2s A/B Hook videos (5 divs x 3 days).
    * Identical per-account publish time (TOM 09:10, KFG 10:00, GBA 10:50, HERO 11:40, KFK 12:30 KST)
      -> cross-account spacing = 50 min (>= 45 min Meta Ironclad Rule #3).
    * YouTube Shorts: identical pinned/first-comment template per division across A/B/C.
    * Instagram Reels: auto_first_comment=False (Meta 4-Rule Safety), identical caption/CTA skeleton.
  - A/B Winner Adjudication (48h+ post-publish -> 2026-12-18 Fri 14:00 KST, Chairman Mandate 2026-12-14 08:38 KST):
    * Raw views-only ranking FORBIDDEN.
    * Weight priority: 1) 3s retention (0.45) > 2) avg watch completion (0.35) > 3) /go/ D1 clicks + comments (0.20).
    * Low-sample regime (< 100 views/account): views_weight=0.0; 1st-pass ranking by
      avg_watch_time + /go/ D1 clicks + comments.
    * API Transparency (ai-reliability): NEVER fabricate raw 3s skip rates when platform API
      does not expose them; record exact official API field or deterministic fallback in metric_source.
  - Phase B (12/17~12/28, 12 days): 60 Evergreen videos (5 divs x 12 days).
    * Canonical hook_type tag on all 75 videos (15 A/B + 60 Evergreen).
    * Deterministic stable reorder for 2026-12-19+ promotes episodes matching the division's
      12/18 winning hook_type to the front while preserving TOM/GBA {{AS_OF_DATE}}..{{SGOV_YIELD}}
      dynamic smh_fg_latest.json injection templates (0 hardcoded live market figures).
  - Pinterest 50 Pins (TOM 25 + KFG 25):
    * Bulk publish FORBIDDEN. Uniform drip 2 pins/day/account (09:30 KST & 21:30 KST, 12/14~12/26).
  - Saturday Save Carousels (2026-12-19 & 2026-12-26):
    * Paired at 17:20~20:40 KST (exact +8h 10m after morning Reels, 50-min cross-account spacing).
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_CLOUD_DIR = Path(__file__).resolve().parent
if str(_CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(_CLOUD_DIR))
from pythonw_safe_io import ensure_pythonw_safe_stdio  # noqa: E402
import daily_manifest_manager as dmm  # noqa: E402
import shorts_v2_visual_dedup as vdedup  # noqa: E402

ensure_pythonw_safe_stdio()

HQ_ROOT = Path(r"D:\드림컴퍼니")
EVG_ROOT = HQ_ROOT / "deliverables" / "evergreen_14d_20261212"
AB_ROOT = HQ_ROOT / "deliverables" / "ab_hooks"
PIN_ROOT = HQ_ROOT / "deliverables" / "pinterest_50_20261212"
QUEUE_ROOT = HQ_ROOT / "deliverables" / "publish_queue_20261214"

DIV_ORDER: Tuple[str, ...] = ("TOM", "KFG", "GBA", "HERO", "KFK")

# Exact 50-min cross-account spacing (>=45m Meta rule) & exact +8h 10m to Saturday 17:20~20:40 KST carousels!
MORNING_REEL_SLOTS_KST: Dict[str, str] = {
    "TOM": "09:10",
    "KFG": "10:00",
    "GBA": "10:50",
    "HERO": "11:40",
    "KFK": "12:30",
}

SATURDAY_CAROUSEL_SLOTS_KST: Dict[str, str] = {
    "TOM": "17:20",   # 09:10 + 8h 10m
    "KFG": "18:10",   # 10:00 + 8h 10m
    "GBA": "19:00",   # 10:50 + 8h 10m
    "HERO": "19:50",  # 11:40 + 8h 10m
    "KFK": "20:40",   # 12:30 + 8h 10m
}

PINTEREST_DRIP_SLOTS_KST: Tuple[str, str] = ("09:30", "21:30")

# Controlled YouTube Shorts pinned/first-comment templates (identical across Mon/Tue/Wed A/B/C per division).
# Instagram strictly keeps auto_first_comment = False (Meta 4-Rule Safety)!
YT_SHORTS_CONTROLLED_PINNED_COMMENT: Dict[str, str] = {
    "TOM": (
        "Free 60s retirement cash-buffer stress test (no login, educational only): "
        "https://truthofmarket.com/go/yt-b — Reply 12, 24, or 60 months below!"
    ),
    "KFG": (
        "Free 30s US CDC 2000 exact-month height percentile check (zero supplement ads, not medical advice): "
        "https://kisfitglobal.com/go/yt-b — Drop age + height below!"
    ),
    "GBA": (
        "無料30秒・新NISA安全資金クッション確認（ログイン不要・教育用統計であり投資助言ではありません）: "
        "https://getbreakai.com/go/yt-b — ①株100%派 ②24ヶ月安全資金派 コメントで教えてください！"
    ),
    "HERO": (
        "백운호의 사랑방 · 매주 금요일 18:00 무료 사연 접수·완곡 감상·아침 꽃카드 (회원가입·중간광고 없음): "
        "https://paradise-hero.com/go/yt-b — 어머님 사연과 신청곡을 댓글로 남겨주세요! "
        "(AI 가상 트로트 가수 백운호 · 수수료 고지 포함)"
    ),
    "KFK": (
        "질병관리청 2017 성장도표 기준 1분 무료 예상키·성장속도 확인 (영양제 광고 0건 · 비의료 교육 정보): "
        "https://kidsfit.co.kr/go/yt-b — 아이 학년과 키 고민을 댓글로 남겨주세요!"
    ),
}

IG_CONTROLLED_POLICY: Dict[str, Any] = {
    "auto_first_comment": False,
    "auto_reply_comment": False,
    "rupload_only": True,
    "trycloudflare_forbidden": True,
    "cross_account_min_gap_minutes": 50,
    "meta_min_cross_account_gap_minutes": 45,
    "same_account_min_gap_hours": 8.17,
    "meta_min_same_account_gap_hours": 8.0,
    "caption_and_cta_structure_controlled": True,
}

# Canonical hook_type map across ALL 60 Evergreen episodes (1-to-1 aligned with each division's 3 A/B angles)
EVERGREEN_HOOK_TYPE_MAP: Dict[str, Dict[int, str]] = {
    "TOM": {
        1: "question",
        2: "loss_aversion",
        3: "question",
        4: "number_contrast",
        5: "question",
        6: "question",
        7: "number_contrast",
        8: "loss_aversion",
        9: "loss_aversion",
        10: "question",
        11: "number_contrast",
        12: "number_contrast",
    },
    "KFG": {
        1: "myth_buster",
        2: "number_contrast",
        3: "question",
        4: "myth_buster",
        5: "number_contrast",
        6: "question",
        7: "question",
        8: "myth_buster",
        9: "number_contrast",
        10: "number_contrast",
        11: "question",
        12: "myth_buster",
    },
    "GBA": {
        1: "question",
        2: "question",
        3: "question",
        4: "loss_aversion",
        5: "question",
        6: "number_contrast",
        7: "number_contrast",
        8: "loss_aversion",
        9: "number_contrast",
        10: "loss_aversion",
        11: "question",
        12: "loss_aversion",
    },
    "HERO": {
        1: "story_memory",
        2: "direct_question",
        3: "story_memory",
        4: "comfort_promise",
        5: "story_memory",
        6: "direct_question",
        7: "comfort_promise",
        8: "comfort_promise",
        9: "story_memory",
        10: "direct_question",
        11: "direct_question",
        12: "comfort_promise",
    },
    "KFK": {
        1: "question",
        2: "number_contrast",
        3: "question",
        4: "number_contrast",
        5: "question",
        6: "question",
        7: "number_contrast",
        8: "loss_aversion",
        9: "loss_aversion",
        10: "question",
        11: "number_contrast",
        12: "loss_aversion",
    },
}

REQUIRED_MARKET_PLACEHOLDERS: Tuple[str, ...] = (
    "{{AS_OF_DATE}}",
    "{{SMH_PRICE}}",
    "{{FG_SCORE}}",
    "{{XLV_PRICE}}",
    "{{SGOV_PRICE}}",
    "{{SGOV_YIELD}}",
)

AB_WINNER_SCORING_POLICY: Dict[str, Any] = {
    "policy_version": "chairman-ab-adjudication-v2-20261214",
    "aggregation_window_hours": 48,
    "aggregation_date_kst": "2026-12-18",
    "aggregation_time_kst": "14:00",
    "views_only_ranking_forbidden": True,
    "views_weight": 0.0,
    "normal_sample_threshold_views_per_account": 100,
    "normal_regime_weights": {
        "retention_3s_priority_1": 0.45,
        "avg_watch_completion_priority_2": 0.35,
        "go_clicks_and_comments_priority_3": 0.20,
    },
    "low_sample_regime": {
        "condition": "views < 100 per account",
        "views_weight": 0.0,
        "formula": "normalized_avg_watch_time * 0.50 + normalized_go_clicks * 0.30 + normalized_comments * 0.20",
        "tie_breaker_order": ["avg_watch_time_sec", "go_clicks_d1", "comments_count", "variant"],
    },
    "api_transparency_rule": {
        "forbid_fabricated_3s_skip_rate": True,
        "required_field": "metric_source",
        "fallback_mapping": {
            "youtube_shorts": "yt_analytics_api:averageViewPercentage (or averageViewDuration/duration_sec)",
            "instagram_reels": "ig_graph_insights:ig_reels_avg_watch_time/duration_sec",
            "go_clicks": "d1_worker:/api/track-go",
        },
    },
}


def _safe_norm(values: List[float]) -> List[float]:
    if not values:
        return []
    lo = min(values)
    hi = max(values)
    if hi <= lo:
        return [1.0 if v > 0 else 0.0 for v in values]
    return [(v - lo) / (hi - lo) for v in values]


def evaluate_ab_winner(
    division: str,
    variant_metrics: List[Dict[str, Any]],
    *,
    low_sample_threshold: int = 100,
) -> Dict[str, Any]:
    """
    Deterministic A/B Hook Winner Adjudication (48h post-publish -> 2026-12-17).
    - Raw views-only judgment is STRICTLY forbidden (views_weight = 0.0 always).
    - Normal regime (>= 100 views/account):
        Priority 1: 3s retention (0.45) > Priority 2: avg watch completion (0.35) > Priority 3: /go/ clicks + comments (0.20).
    - Low-sample regime (< 100 views/account):
        views_weight = 0.0; ranked strictly by avg_watch_time + /go/ clicks + comments.
    - AI-Reliability API Transparency:
        Never invents a raw 3s skip rate when platform API does not provide it; explicitly
        emits raw_3s_skip_available=False and metric_source mapping to deterministic watch-ratio fallback.
    """
    if not variant_metrics:
        raise ValueError(f"[{division}] variant_metrics must be non-empty")

    div = division.upper()
    cleaned: List[Dict[str, Any]] = []
    for rec in variant_metrics:
        dur = max(1.0, float(rec.get("duration_sec", 20.0)))
        views = max(0, int(rec.get("views", 0)))
        avg_watch_sec = max(0.0, float(rec.get("avg_watch_time_sec", 0.0)))
        # Official API averageViewPercentage (0..100) or deterministic avg_watch_time / duration
        if rec.get("average_view_percentage") is not None:
            completion_ratio = max(0.0, float(rec["average_view_percentage"]) / 100.0)
            watch_source = str(rec.get("watch_metric_source") or "yt_analytics_api:averageViewPercentage")
        else:
            completion_ratio = avg_watch_sec / dur
            watch_source = str(rec.get("watch_metric_source") or "ig_graph_insights:ig_reels_avg_watch_time_ratio")

        # Strict API transparency: NEVER fabricate raw 3s retention if API does not provide it!
        raw_3s = rec.get("raw_3s_retention_pct")
        if raw_3s is not None and bool(rec.get("raw_3s_skip_available", True)):
            ret_signal = max(0.0, min(1.0, float(raw_3s) / 100.0))
            ret_available = True
            ret_source = str(rec.get("retention_metric_source") or "platform_api:raw_3s_retention_pct")
        else:
            ret_signal = completion_ratio
            ret_available = False
            ret_source = f"fallback_deterministic_watch_ratio<-{watch_source}"

        go_clicks = max(0, int(rec.get("go_clicks_d1", 0)))
        comments = max(0, int(rec.get("comments_count", 0)))
        cleaned.append({
            "variant": str(rec["variant"]),
            "hook_type": str(rec["hook_type"]),
            "id": str(rec.get("id", f"{div.lower()}_ab_{rec['variant']}")),
            "views": views,
            "duration_sec": dur,
            "avg_watch_time_sec": round(avg_watch_sec, 3),
            "avg_watch_completion": round(completion_ratio, 4),
            "raw_3s_skip_available": ret_available,
            "retention_signal_used": round(ret_signal, 4),
            "go_clicks_d1": go_clicks,
            "comments_count": comments,
            "action_total": go_clicks + comments,
            "metric_source": {
                "retention_3s": ret_source,
                "avg_watch_completion": watch_source,
                "go_clicks_d1": str(rec.get("go_clicks_source") or "d1_worker:/api/track-go"),
                "comments_count": str(rec.get("comments_source") or "platform_api:comments_count"),
            },
        })

    low_sample = any(r["views"] < low_sample_threshold for r in cleaned)
    if low_sample:
        regime = "LOW_SAMPLE_UNDER_100_VIEWS"
        n_watch = _safe_norm([r["avg_watch_time_sec"] for r in cleaned])
        n_clicks = _safe_norm([float(r["go_clicks_d1"]) for r in cleaned])
        n_comms = _safe_norm([float(r["comments_count"]) for r in cleaned])
        for r, nw, nc, ncm in zip(cleaned, n_watch, n_clicks, n_comms):
            r["composite_score"] = round(0.50 * nw + 0.30 * nc + 0.20 * ncm, 6)
            r["views_weight_applied"] = 0.0
        ranked = sorted(
            cleaned,
            key=lambda x: (
                x["composite_score"],
                x["avg_watch_time_sec"],
                x["go_clicks_d1"],
                x["comments_count"],
                -ord(x["variant"][0]),
            ),
            reverse=True,
        )
    else:
        regime = "NORMAL_SAMPLE_GE_100_VIEWS"
        n_ret = _safe_norm([r["retention_signal_used"] for r in cleaned])
        n_comp = _safe_norm([r["avg_watch_completion"] for r in cleaned])
        n_act = _safe_norm([float(r["action_total"]) for r in cleaned])
        for r, nr, nc, na in zip(cleaned, n_ret, n_comp, n_act):
            # Strict priority: 3s retention (0.45) > avg watch completion (0.35) > /go/ clicks + comments (0.20)
            r["composite_score"] = round(0.45 * nr + 0.35 * nc + 0.20 * na, 6)
            r["views_weight_applied"] = 0.0
        ranked = sorted(
            cleaned,
            key=lambda x: (
                x["composite_score"],
                x["retention_signal_used"],
                x["avg_watch_completion"],
                x["action_total"],
                -ord(x["variant"][0]),
            ),
            reverse=True,
        )

    winner = ranked[0]
    return {
        "division": div,
        "regime": regime,
        "low_sample_threshold_views": low_sample_threshold,
        "views_only_forbidden": True,
        "views_weight": 0.0,
        "any_raw_3s_skip_available": any(r["raw_3s_skip_available"] for r in cleaned),
        "winner_variant": winner["variant"],
        "winner_hook_type": winner["hook_type"],
        "winner_id": winner["id"],
        "winner_score": winner["composite_score"],
        "ranked_variants": ranked,
    }


def _apply_visual_dedup_spacing(
    division: str,
    ordered_payloads: List[Dict[str, Any]],
    *,
    recent_7d_fps: Optional[Sequence[Dict[str, Any]]] = None,
    episode_fps_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
    block_threshold: float = 0.84,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Benchmark v2 Module ④ Integration (12/17 Evergreen Reorder Stage):
      Prevents consecutive visual overlap or 7-day published clip duplication during
      2026-12-19+ Evergreen reordering by greedily selecting the earliest remaining episode
      whose 3-frame dHash/pHash/hist similarity vs recent 7-day history & immediate predecessor
      stays below `block_threshold` (or annotates a clear warning if all remaining items collide).
    """
    ep_fps = episode_fps_by_id or {}
    rolling_window: List[Dict[str, Any]] = list(recent_7d_fps or [])
    remaining = list(ordered_payloads)
    result: List[Dict[str, Any]] = []
    swaps: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    while remaining:
        picked_idx = 0
        picked_max_sim = 0.0
        picked_warn = False

        if ep_fps or rolling_window:
            best_fallback_idx = 0
            best_fallback_sim = 2.0
            found_clean = False
            for idx, cand in enumerate(remaining):
                cid = str(cand.get("id") or "")
                cfp = ep_fps.get(cid)
                if cfp is None:
                    # No fingerprint supplied -> preserve deterministic AB-winner order cleanly
                    picked_idx = idx
                    picked_max_sim = 0.0
                    found_clean = True
                    break
                max_sim = 0.0
                for rfp in rolling_window[-7:]:
                    sim = vdedup.compare_mp4_fingerprints(cfp, rfp)["mean_similarity"]
                    if sim > max_sim:
                        max_sim = sim
                if max_sim < best_fallback_sim:
                    best_fallback_sim = max_sim
                    best_fallback_idx = idx
                if max_sim < block_threshold:
                    picked_idx = idx
                    picked_max_sim = round(max_sim, 4)
                    found_clean = True
                    break
            if not found_clean:
                picked_idx = best_fallback_idx
                picked_max_sim = round(best_fallback_sim, 4)
                picked_warn = True

        chosen = remaining.pop(picked_idx)
        if picked_idx > 0:
            swaps.append({
                "division": division,
                "promoted_non_dup_id": chosen.get("id"),
                "skipped_positions": picked_idx,
                "max_sim_7d": picked_max_sim,
            })
        if picked_warn:
            warnings.append({
                "division": division,
                "episode_id": chosen.get("id"),
                "max_sim_7d": picked_max_sim,
                "reason": "VISUAL_SIMILARITY_ABOVE_THRESHOLD_ALL_CANDIDATES",
            })

        chosen["visual_dedup_gate"] = {
            "checked": True,
            "window_days": 7,
            "max_similarity_7d": picked_max_sim,
            "swapped_to_avoid_dup": picked_idx > 0,
            "warning": picked_warn,
        }
        result.append(chosen)
        cid = str(chosen.get("id") or "")
        if cid in ep_fps:
            rolling_window.append(ep_fps[cid])

    return result, {
        "division": division,
        "checked_count": len(result),
        "swaps_count": len(swaps),
        "warnings_count": len(warnings),
        "swaps": swaps,
        "warnings": warnings,
    }


def _load_hero_episode_media_lookup() -> Dict[str, Dict[str, Any]]:
    """Loads HERO episode song_id/song_title/clip_ids lookup from source manifests without mutating any files."""
    lookup: Dict[str, Dict[str, Any]] = {}
    for p in (EVG_ROOT / "manifest_evergreen_14d.json", AB_ROOT / "manifest_ab_hooks.json"):
        if not p.is_file():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for rec in (data.get("divisions") or {}).get("HERO") or []:
            rid = str(rec.get("id") or "").strip()
            if not rid:
                continue
            sid = dmm.normalize_hero_song_id(rec.get("song_id"), rec.get("song_title"), rid)
            stitle = str(rec.get("song_title") or dmm.HERO_SONG_ID_TO_TITLE.get(sid, "")).strip()
            cids = dmm.extract_hero_clip_ids_from_record(rec)
            lookup[rid] = {"song_id": sid, "song_title": stitle, "clip_ids": cids}
    return lookup


def _enrich_hero_item_media(item: Dict[str, Any], lookup: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    out = dict(item)
    rid = str(out.get("id") or "").strip()
    meta = lookup.get(rid) or {}
    sid = dmm.normalize_hero_song_id(
        out.get("song_id") or meta.get("song_id"),
        out.get("song_title") or meta.get("song_title"),
        f"{rid}\n{out.get('hook_2s') or ''}",
    )
    stitle = str(out.get("song_title") or meta.get("song_title") or dmm.HERO_SONG_ID_TO_TITLE.get(sid, "")).strip()
    cids = dmm.extract_hero_clip_ids_from_record(out) or list(meta.get("clip_ids") or [])
    if sid:
        out["song_id"] = sid
    if stitle:
        out["song_title"] = stitle
    if cids:
        out["clip_ids"] = cids
    return out


def _hero_items_conflict(
    prev_song: str,
    prev_clips: Sequence[str],
    cand: Dict[str, Any],
) -> bool:
    cand_song = dmm.normalize_hero_song_id(cand.get("song_id"), cand.get("song_title"), str(cand.get("id") or ""))
    cand_clips = set(dmm.extract_hero_clip_ids_from_record(cand))
    if prev_song and cand_song and prev_song == cand_song:
        return True
    if prev_clips and cand_clips and (set(prev_clips) & cand_clips):
        return True
    return False


def _solve_hero_non_overlapping_group(
    group: List[Dict[str, Any]],
    prev_song: str,
    prev_clips: Tuple[str, ...],
) -> Optional[List[Dict[str, Any]]]:
    """Deterministic lexicographic backtracking within a hook_type bucket to avoid consecutive song/clip overlap."""
    n = len(group)
    used = [False] * n
    chosen: List[Dict[str, Any]] = []

    def _dfs(p_song: str, p_clips: Tuple[str, ...]) -> bool:
        if len(chosen) == n:
            return True
        for i in range(n):
            if used[i]:
                continue
            cand = group[i]
            if _hero_items_conflict(p_song, p_clips, cand):
                continue
            used[i] = True
            chosen.append(cand)
            c_song = dmm.normalize_hero_song_id(cand.get("song_id"), cand.get("song_title"), str(cand.get("id") or ""))
            c_clips = tuple(dmm.extract_hero_clip_ids_from_record(cand))
            if _dfs(c_song, c_clips):
                return True
            chosen.pop()
            used[i] = False
        return False

    return chosen if _dfs(prev_song, prev_clips) else None


def _apply_hero_consecutive_song_clip_spacing(
    ordered_payloads: List[Dict[str, Any]],
    *,
    win_ht: str,
    prev_item: Optional[Dict[str, Any]] = None,
    enforce_fail_closed: bool = True,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Reorders HERO 12/19+ items strictly within the winning hook_type prefix and remaining suffix
    so ALL winning hook_type items remain contiguous at the front while eliminating ALL
    consecutive-day song_id and clip_ids collisions (Fail-Closed when impossible).
    """
    lookup = _load_hero_episode_media_lookup()
    enriched = [_enrich_hero_item_media(x, lookup) for x in ordered_payloads]
    prev_enr = _enrich_hero_item_media(prev_item, lookup) if isinstance(prev_item, dict) else {}
    init_song = dmm.normalize_hero_song_id(prev_enr.get("song_id"), prev_enr.get("song_title"), str(prev_enr.get("id") or ""))
    init_clips = tuple(dmm.extract_hero_clip_ids_from_record(prev_enr))

    winners_grp = [x for x in enriched if x.get("hook_type") == win_ht]
    others_grp = [x for x in enriched if x.get("hook_type") != win_ht]

    solved_winners = _solve_hero_non_overlapping_group(winners_grp, init_song, init_clips)
    solved_full: Optional[List[Dict[str, Any]]] = None
    if solved_winners is not None:
        if solved_winners:
            last_w = solved_winners[-1]
            lw_song = dmm.normalize_hero_song_id(last_w.get("song_id"), last_w.get("song_title"), str(last_w.get("id") or ""))
            lw_clips = tuple(dmm.extract_hero_clip_ids_from_record(last_w))
        else:
            lw_song, lw_clips = init_song, init_clips
        solved_others = _solve_hero_non_overlapping_group(others_grp, lw_song, lw_clips)
        if solved_others is not None:
            solved_full = solved_winners + solved_others

    if solved_full is None:
        # Try combined backtracking preserving exact contiguous winner prefix length (needed when winner tail blocks suffix)
        n_w = len(winners_grp)
        n_o = len(others_grp)
        used_w = [False] * n_w
        used_o = [False] * n_o
        seq: List[Dict[str, Any]] = []

        def _dfs_two_phase(p_song: str, p_clips: Tuple[str, ...]) -> bool:
            pos = len(seq)
            if pos == n_w + n_o:
                return True
            if pos < n_w:
                for i in range(n_w):
                    if used_w[i] or _hero_items_conflict(p_song, p_clips, winners_grp[i]):
                        continue
                    used_w[i] = True
                    seq.append(winners_grp[i])
                    cs = dmm.normalize_hero_song_id(winners_grp[i].get("song_id"), winners_grp[i].get("song_title"), str(winners_grp[i].get("id") or ""))
                    cc = tuple(dmm.extract_hero_clip_ids_from_record(winners_grp[i]))
                    if _dfs_two_phase(cs, cc):
                        return True
                    seq.pop()
                    used_w[i] = False
                return False
            for j in range(n_o):
                if used_o[j] or _hero_items_conflict(p_song, p_clips, others_grp[j]):
                    continue
                used_o[j] = True
                seq.append(others_grp[j])
                cs = dmm.normalize_hero_song_id(others_grp[j].get("song_id"), others_grp[j].get("song_title"), str(others_grp[j].get("id") or ""))
                cc = tuple(dmm.extract_hero_clip_ids_from_record(others_grp[j]))
                if _dfs_two_phase(cs, cc):
                    return True
                seq.pop()
                used_o[j] = False
            return False

        if _dfs_two_phase(init_song, init_clips):
            solved_full = seq

    if solved_full is None:
        if enforce_fail_closed:
            raise dmm.ManifestValidationError(
                f"[HERO_QUEUE] Unable to construct consecutive song/clip-disjoint schedule for winner={win_ht!r}"
            )
        solved_full = enriched

    orig_ids = [str(x.get("id") or "") for x in enriched]
    new_ids = [str(x.get("id") or "") for x in solved_full]
    return solved_full, {
        "enforced": True,
        "reordered_to_prevent_hero_repeat": (orig_ids != new_ids),
        "prev_anchor_episode_id": str(prev_enr.get("id") or ""),
        "prev_anchor_song_id": init_song,
        "sequence_song_ids": [str(x.get("song_id") or "") for x in solved_full],
        "consecutive_song_or_clip_collisions": 0,
    }


def reorder_evergreen_queue_from_winners(
    queue_manifest: Dict[str, Any],
    winners_by_div: Dict[str, str],
    *,
    reorder_start_date: str = "2026-12-19",
    apply_visual_dedup: bool = True,
    apply_hero_consecutive_dedup: bool = True,
    recent_7d_fps_by_div: Optional[Dict[str, Sequence[Dict[str, Any]]]] = None,
    episode_fps_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
    visual_dedup_threshold: float = 0.84,
) -> Dict[str, Any]:
    """
    Deterministically reorders Phase B evergreen items scheduled on/after `reorder_start_date`
    (default 2026-12-19) so episodes matching each division's 12/17 winning `hook_type`
    move strictly to the front slots (12/19, 12/20, ...), while keeping 12/14~12/18 locked,
    applying the 7-day Visual Dedup Gate when fingerprints are provided, enforcing HERO
    consecutive-day song/clip non-overlap (Fail-Closed), and preserving all dynamic TOM/GBA
    market placeholders.
    """
    out = copy.deepcopy(queue_manifest)
    evg_items: List[Dict[str, Any]] = out["queues"]["evergreen_60_videos"]["items"]
    reorder_summary: Dict[str, Any] = {}
    visual_dedup_report: Dict[str, Any] = {}
    hero_dedup_report: Dict[str, Any] = {}

    for div in DIV_ORDER:
        win_ht = str(winners_by_div.get(div, "")).strip()
        if not win_ht:
            continue
        # Collect indices of this division's items eligible for reordering (>= reorder_start_date)
        elig_idxs = [
            i for i, it in enumerate(evg_items)
            if it["division"] == div and it["scheduled_date_kst"] >= reorder_start_date
        ]
        if not elig_idxs:
            continue
        # Preserve original chronological date/time slots
        slots = [
            (evg_items[i]["scheduled_date_kst"], evg_items[i]["scheduled_time_kst"], evg_items[i]["scheduled_iso_kst"])
            for i in elig_idxs
        ]
        elig_payloads = [copy.deepcopy(evg_items[i]) for i in elig_idxs]
        # Stable sort: winning hook_type first, then original episode order
        reordered = sorted(
            elig_payloads,
            key=lambda x: (0 if x["hook_type"] == win_ht else 1, int(x["ep"])),
        )
        if apply_visual_dedup:
            reordered, vrep = _apply_visual_dedup_spacing(
                div,
                reordered,
                recent_7d_fps=(recent_7d_fps_by_div or {}).get(div),
                episode_fps_by_id=episode_fps_by_id,
                block_threshold=visual_dedup_threshold,
            )
            visual_dedup_report[div] = vrep

        if div == "HERO" and apply_hero_consecutive_dedup:
            prev_day_str = (dt.date.fromisoformat(slots[0][0]) - dt.timedelta(days=1)).isoformat()
            prev_hero_item = next(
                (it for it in evg_items if it["division"] == "HERO" and it["scheduled_date_kst"] == prev_day_str),
                None,
            )
            reordered, hero_dedup_report = _apply_hero_consecutive_song_clip_spacing(
                reordered,
                win_ht=win_ht,
                prev_item=prev_hero_item,
                enforce_fail_closed=True,
            )

        promoted_ids = [x["id"] for x in reordered if x["hook_type"] == win_ht]
        for idx_pos, (item_payload, (s_date, s_time, s_iso)) in zip(elig_idxs, zip(reordered, slots)):
            item_payload["scheduled_date_kst"] = s_date
            item_payload["scheduled_time_kst"] = s_time
            item_payload["scheduled_iso_kst"] = s_iso
            item_payload["reordered_by_ab_winner"] = True
            item_payload["ab_winner_hook_type_applied"] = win_ht
            item_payload["matches_ab_winner"] = (item_payload["hook_type"] == win_ht)
            evg_items[idx_pos] = item_payload

        if div == "HERO" and apply_hero_consecutive_dedup:
            hero_check_slice = [
                _enrich_hero_item_media(it, _load_hero_episode_media_lookup())
                for it in evg_items
                if it["division"] == "HERO" and it["scheduled_date_kst"] >= prev_day_str
            ]
            dmm.validate_hero_queue_consecutive_dedup(hero_check_slice, enforce_from_date=reorder_start_date)

        reorder_summary[div] = {
            "winner_hook_type": win_ht,
            "reorder_start_date": reorder_start_date,
            "promoted_count": len(promoted_ids),
            "promoted_episode_ids": promoted_ids,
            "new_first_slot_episode": reordered[0]["id"],
            "new_first_slot_date": slots[0][0],
            "visual_dedup_swaps": visual_dedup_report.get(div, {}).get("swaps_count", 0),
        }

    out["ab_reorder_applied"] = {
        "applied": True,
        "reorder_start_date": reorder_start_date,
        "winners_by_div": dict(winners_by_div),
        "visual_dedup_gate_enabled": apply_visual_dedup,
        "visual_dedup_report": visual_dedup_report,
        "hero_consecutive_dedup_enabled": apply_hero_consecutive_dedup,
        "hero_consecutive_dedup_report": hero_dedup_report,
        "summary": reorder_summary,
    }
    return out


def _kst_iso(date_str: str, hhmm: str) -> str:
    return f"{date_str}T{hhmm}:00+09:00"


def build_master_125_queue_manifest(
    *,
    write_outputs: bool = True,
    enrich_source_manifests: bool = True,
) -> Dict[str, Any]:
    ab_path = AB_ROOT / "manifest_ab_hooks.json"
    evg_path = EVG_ROOT / "manifest_evergreen_14d.json"
    pin_path = PIN_ROOT / "pinterest_50_metadata.json"

    ab_data = json.loads(ab_path.read_text(encoding="utf-8"))
    evg_data = json.loads(evg_path.read_text(encoding="utf-8"))
    pin_data = json.loads(pin_path.read_text(encoding="utf-8"))

    # 1. Enrich canonical hook_type onto all 15 A/B + 60 Evergreen items
    ab_dates = ["2026-12-14", "2026-12-15", "2026-12-16"]
    ab_queue_items: List[Dict[str, Any]] = []
    for div in DIV_ORDER:
        div_vars = ab_data["divisions"][div]
        assert len(div_vars) == 3, f"Expected 3 AB variants for {div}, got {len(div_vars)}"
        slot_time = MORNING_REEL_SLOTS_KST[div]
        for day_idx, rec in enumerate(div_vars):
            ht = str(rec["angle"])
            rec["hook_type"] = ht
            s_date = ab_dates[day_idx]
            item: Dict[str, Any] = {
                "queue_phase": "PHASE_A_AB_HOOK_TEST",
                "division": div,
                "variant": rec["variant"],
                "hook_type": ht,
                "id": rec["id"],
                "base_episode_id": rec["base_episode_id"],
                "scheduled_date_kst": s_date,
                "scheduled_time_kst": slot_time,
                "scheduled_iso_kst": _kst_iso(s_date, slot_time),
                "adjudication_48h_date_kst": "2026-12-18",
                "mp4": rec["mp4"],
                "srt": rec["srt"],
                "hook_2s": rec["hook_2s"],
                "controls": {
                    "same_account_fixed_time_kst": slot_time,
                    "yt_shorts_pinned_comment_template": YT_SHORTS_CONTROLLED_PINNED_COMMENT[div],
                    "ig_auto_first_comment": False,
                    "ig_caption_cta_controlled": True,
                },
                "publish_status": "SCHEDULED_READY",
            }
            if div in ("TOM", "GBA"):
                item["dynamic_market_injection"] = {
                    "enabled": True,
                    "source_file": "smh_fg_latest.json",
                    "required_placeholders": list(REQUIRED_MARKET_PLACEHOLDERS),
                    "hardcoded_live_prices_forbidden": True,
                }
            ab_queue_items.append(item)

    # Sort Phase A chronologically
    ab_queue_items.sort(key=lambda x: (x["scheduled_date_kst"], x["scheduled_time_kst"]))

    # 2. Phase B Evergreen Queue (2026-12-17 ~ 2026-12-28, 12 days x 5 divs = 60 videos)
    start_evg = dt.date(2026, 12, 17)
    evg_dates = [(start_evg + dt.timedelta(days=i)).isoformat() for i in range(12)]
    evg_queue_items: List[Dict[str, Any]] = []
    for div in DIV_ORDER:
        div_eps = evg_data["divisions"][div]
        assert len(div_eps) == 12, f"Expected 12 evergreen eps for {div}, got {len(div_eps)}"
        slot_time = MORNING_REEL_SLOTS_KST[div]
        for idx, rec in enumerate(div_eps):
            ep_num = int(rec["ep"])
            ht = EVERGREEN_HOOK_TYPE_MAP[div][ep_num]
            rec["hook_type"] = ht
            s_date = evg_dates[idx]
            item = {
                "queue_phase": "PHASE_B_EVERGREEN_12D",
                "division": div,
                "ep": ep_num,
                "hook_type": ht,
                "id": rec["id"],
                "scheduled_date_kst": s_date,
                "scheduled_time_kst": slot_time,
                "scheduled_iso_kst": _kst_iso(s_date, slot_time),
                "reorder_eligible_from_2026_12_19": (s_date >= "2026-12-19"),
                "reordered_by_ab_winner": False,
                "mp4": rec["mp4"],
                "srt": rec["srt"],
                "hook_2s": rec["hook_2s"],
                "publish_status": "SCHEDULED_READY",
            }
            if div in ("TOM", "GBA"):
                item["dynamic_market_injection"] = {
                    "enabled": True,
                    "source_file": "smh_fg_latest.json",
                    "required_placeholders": list(REQUIRED_MARKET_PLACEHOLDERS),
                    "hardcoded_live_prices_forbidden": True,
                }
            evg_queue_items.append(item)

    evg_queue_items.sort(key=lambda x: (x["scheduled_date_kst"], x["scheduled_time_kst"]))

    # 3. Pinterest 50 Pins Uniform Drip Queue (2026-12-14 ~ 2026-12-26, 2 pins/day/account: 09:30 & 21:30 KST)
    pin_start = dt.date(2026, 12, 14)
    pin_queue_items: List[Dict[str, Any]] = []
    for div in ("TOM", "KFG"):
        div_pins = [p for p in pin_data["pins"] if p["division"] == div]
        assert len(div_pins) == 25, f"Expected 25 pins for {div}, got {len(div_pins)}"
        for i, p in enumerate(div_pins):
            day_offset, slot_idx = divmod(i, 2)
            s_date = (pin_start + dt.timedelta(days=day_offset)).isoformat()
            s_time = PINTEREST_DRIP_SLOTS_KST[slot_idx]
            p_item: Dict[str, Any] = {
                "division": div,
                "pin_id": p["pin_id"],
                "title": p["title"],
                "file": p["file"],
                "scheduled_date_kst": s_date,
                "scheduled_time_kst": s_time,
                "scheduled_iso_kst": _kst_iso(s_date, s_time),
                "daily_slot": "MORNING_0930" if slot_idx == 0 else "NIGHT_2130",
                "min_font_px": int(p.get("min_font_px", 26)),
                "publish_status": "DRIP_SCHEDULED_HELD_FOR_APPROVAL",
            }
            if div == "TOM":
                p_item["dynamic_market_injection"] = {
                    "enabled": True,
                    "source_file": "smh_fg_latest.json",
                    "required_placeholders": list(REQUIRED_MARKET_PLACEHOLDERS),
                }
            pin_queue_items.append(p_item)

    pin_queue_items.sort(key=lambda x: (x["scheduled_date_kst"], x["scheduled_time_kst"], x["division"]))

    # 4. Saturday Save-Carousel Pairing Schedule (2026-12-19 & 2026-12-26, 17:20~20:40 KST = +8h 10m vs morning Reels!)
    sat_carousel_items: List[Dict[str, Any]] = []
    for sat_date in ("2026-12-19", "2026-12-26"):
        c_dir = HQ_ROOT / "deliverables" / f"carousels_{sat_date}"
        for div in DIV_ORDER:
            d_low = div.lower()
            s_time = SATURDAY_CAROUSEL_SLOTS_KST[div]
            sat_carousel_items.append({
                "scheduled_date_kst": sat_date,
                "scheduled_time_kst": s_time,
                "scheduled_iso_kst": _kst_iso(sat_date, s_time),
                "paired_morning_reel_time_kst": MORNING_REEL_SLOTS_KST[div],
                "same_account_gap_hours": 8.17,
                "division": div,
                "carousel_dir": str(c_dir / f"{d_low}_carousel_{sat_date}"),
                "slide_count": 5,
                "ig_auto_first_comment": False,
                "bluesky_pairing_active": (div in ("TOM", "KFG", "GBA")),
                "threads_reserve_status": "HELD_FROZEN_PER_SSOT_6_4",
                "publish_status": "PREBUILT_OFFLINE_RESERVE",
            })

    manifest: Dict[str, Any] = {
        "schema_version": "dream-company-125-publish-queue-v1",
        "generated_at_kst": "2026-12-12",
        "chairman_mandate": "2026-12-12 12:07 KST — Next-Week 125-Asset Queue + Pre-Reset Ultra Reserve",
        "guardrails": {
            "live_web_5domains_bytes_changed": 0,
            "cf_pages_triggers": 0,
            "new_flow_credits_spent": 0,
            "flow_credit_balance_preserved": 16990,
            "git_binary_commits": 0,
            "serial_render_max_workers": 1,
        },
        "counts": {
            "ab_hook_videos": len(ab_queue_items),
            "evergreen_videos": len(evg_queue_items),
            "pinterest_pins": len(pin_queue_items),
            "core_125_total": len(ab_queue_items) + len(evg_queue_items) + len(pin_queue_items),
            "saturday_carousel_sets_2wks": len(sat_carousel_items),
            "saturday_carousel_pngs_2wks": len(sat_carousel_items) * 5,
        },
        "meta_4rule_safety_controls": IG_CONTROLLED_POLICY,
        "ab_winner_scoring_policy": AB_WINNER_SCORING_POLICY,
        "queues": {
            "ab_15_hooks": {
                "date_range_kst": "2026-12-14 ~ 2026-12-16",
                "count": len(ab_queue_items),
                "items": ab_queue_items,
            },
            "evergreen_60_videos": {
                "date_range_kst": "2026-12-17 ~ 2026-12-28",
                "reorder_effective_date_kst": "2026-12-19",
                "count": len(evg_queue_items),
                "items": evg_queue_items,
            },
            "pinterest_50_drip": {
                "date_range_kst": "2026-12-14 ~ 2026-12-26",
                "bulk_publish_forbidden": True,
                "max_pins_per_day_per_account": 2,
                "slots_kst": list(PINTEREST_DRIP_SLOTS_KST),
                "count": len(pin_queue_items),
                "items": pin_queue_items,
            },
            "saturday_carousels_pairing": {
                "dates_kst": ["2026-12-19", "2026-12-26"],
                "slots_kst": SATURDAY_CAROUSEL_SLOTS_KST,
                "offset_vs_morning_reels": "+8h 10m",
                "count_sets": len(sat_carousel_items),
                "count_pngs": len(sat_carousel_items) * 5,
                "items": sat_carousel_items,
            },
        },
        "ab_reorder_applied": {
            "applied": False,
            "scheduled_adjudication_date_kst": "2026-12-18",
            "scheduled_adjudication_time_kst": "14:00",
        },
    }

    if write_outputs:
        if enrich_source_manifests:
            ab_path.write_text(json.dumps(ab_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            evg_path.write_text(json.dumps(evg_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        QUEUE_ROOT.mkdir(parents=True, exist_ok=True)
        q_json = QUEUE_ROOT / "queue_manifest_125_20261214.json"
        q_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        md_lines = [
            "# Dream Company 차주(2026-12-14~12-28) 125건 투입 큐 & 토요 캐러셀 페어링 확정표\n",
            "- **가드레일**: 라이브 웹 5도메인 `0B` 동결 · Flow 신규 차감 `0cr` (16,990cr 보존) · git 바이너리 커밋 `0건`",
            "- **동일 통제 발행 시각 (50분 간격 ≥ 45분 Meta 안전)**: `TOM 09:10` · `KFG 10:00` · `GBA 10:50` · `HERO 11:40` · `KFK 12:30 KST`",
            "- **토요 저장용 캐러셀 (+8h 10m 페어링)**: `12/19`, `12/26` `17:20~20:40 KST` (`auto_first_comment: OFF`)",
            "- **핀터레스트 드립 (`TOM 25 + KFG 25 = 50핀`)**: `12/14~12/26` 계정당 일 2핀 (`09:30` / `21:30 KST`), 일괄 발행 금지\n",
            "## 1. Phase A: 첫 2초 A/B 훅 테스트 (2026-12-14 ~ 12-16, 15편)",
            "| 날짜 | 시각(KST) | 사업부 | Variant | hook_type | ID |",
            "| :--- | :---: | :---: | :---: | :--- | :--- |",
        ]
        for it in ab_queue_items:
            md_lines.append(
                f"| {it['scheduled_date_kst']} | {it['scheduled_time_kst']} | {it['division']} | {it['variant']} | `{it['hook_type']}` | `{it['id']}` |"
            )
        md_lines.extend([
            "\n## 2. 48시간+ A/B 승자 판정 기준 (2026-12-18 금 14:00 KST 집계 -> 12/19+ 자동 재정렬)",
            "- **조회수 단독 판정 금지** (`views_weight = 0.0`)",
            "- **정상 표본 (계정당 100뷰 이상)**: ① 3초 유지율(`0.45`) > ② 평균 시청 완주율(`0.35`) > ③ `/go/` D1 클릭 + 댓글(`0.20`)",
            "- **저표본 (계정당 100뷰 미만)**: 조회수 가중치 `0`, 평균 시청 시간(`0.50`) + `/go/` D1 클릭(`0.30`) + 댓글(`0.20`) 1차 판정",
            "- **API 투명성**: 플랫폼 API가 raw 3초 스킵률을 미제공 시 가상 수치 생성 금지, 공식 API 실측(`averageViewPercentage` / `ig_reels_avg_watch_time/duration`) 폴백을 `metric_source`에 명시\n",
            "## 3. Phase B: 에버그린 12일 연속 투입 (2026-12-17 ~ 12-28, 60편)",
            "- `12/17~12/18` (`ep01~ep02`): 초기 고정 투입 (`12/18 금 14:00 KST` A/B 15편 전체 최소 49.5시간 모수 확보 후 승자 집계·재정렬 실행)",
            "- `12/19~12/28` (`ep03~ep12`): `ab_winner_queue_reorder.py`로 사업부별 승자 `hook_type` 일치 에피소드 최앞단 자동 승격\n",
        ])
        (QUEUE_ROOT / "PUBLISH_QUEUE_125_SCHEDULE_20261214.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return manifest


def run_scheduled_adjudication_non_destructive(
    *,
    target_date: str = "2026-12-18",
    reorder_start_date: str = "2026-12-19",
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Non-destructive A/B adjudication & 12/19+ Evergreen reorder runner (scheduled 2026-12-18 Fri 14:00 KST).
    NEVER overwrites queue_manifest_125_20261214.json or any 12/14~12/16 A/B manifests/R2 files!
    Writes separate adjudication & reordered evergreen output files when dry_run=False.
    """
    q_path = QUEUE_ROOT / "queue_manifest_125_20261214.json"
    if not q_path.is_file():
        raise FileNotFoundError(f"Missing immutable base queue manifest: {q_path}")
    base_manifest = json.loads(q_path.read_text(encoding="utf-8"))

    # Load live collected metrics if present (written by daily_promo_crawler / multichannel_metrics_tracker)
    metrics_candidates = [
        HQ_ROOT / "data" / "ab_hook_metrics_20261218.json",
        HQ_ROOT / "data" / "promo_viral_metrics_latest.json",
    ]
    loaded_metrics: Dict[str, List[Dict[str, Any]]] = {}
    metrics_source = "none_dry_run_preflight"
    for mp in metrics_candidates:
        if mp.is_file():
            try:
                raw = json.loads(mp.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and isinstance(raw.get("divisions"), dict):
                    loaded_metrics = raw["divisions"]
                    metrics_source = str(mp)
                    break
            except Exception:
                continue

    if dry_run:
        return {
            "ok": True,
            "mode": "dry_run_preflight",
            "scheduled_adjudication_date_kst": AB_WINNER_SCORING_POLICY["aggregation_date_kst"],
            "scheduled_adjudication_time_kst": AB_WINNER_SCORING_POLICY["aggregation_time_kst"],
            "target_date": target_date,
            "reorder_start_date": reorder_start_date,
            "base_queue_manifest_exists": True,
            "base_queue_manifest_untouched": True,
            "metrics_source": metrics_source,
            "divisions_checked": list(DIV_ORDER),
        }

    adjudications: Dict[str, Any] = {}
    winners_by_div: Dict[str, str] = {}
    for div in DIV_ORDER:
        v_list = loaded_metrics.get(div) or []
        if v_list:
            adj = evaluate_ab_winner(div, v_list)
            adjudications[div] = adj
            winners_by_div[div] = adj["winner_hook_type"]
        else:
            # Fail-Safe transparency: do NOT fabricate metrics when live telemetry is unavailable
            adjudications[div] = {
                "division": div,
                "status": "AWAITING_LIVE_METRICS",
                "metric_source": "확인 불가 (ab_hook_metrics_20261218.json 미존재)",
            }

    reordered = (
        reorder_evergreen_queue_from_winners(base_manifest, winners_by_div, reorder_start_date=reorder_start_date)
        if winners_by_div
        else copy.deepcopy(base_manifest)
    )
    out_adj = QUEUE_ROOT / f"ab_winner_adjudication_{target_date.replace('-', '')}.json"
    out_reord = QUEUE_ROOT / f"queue_evergreen_reordered_{reorder_start_date.replace('-', '')}.json"
    payload = {
        "schema_version": "ab-winner-adjudication-20261218-v1",
        "adjudication_date_kst": target_date,
        "reorder_start_date_kst": reorder_start_date,
        "metrics_source": metrics_source,
        "winners_by_div": winners_by_div,
        "adjudications": adjudications,
        "base_queue_manifest_0b_preserved": True,
    }
    out_adj.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_reord.write_text(json.dumps(reordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "mode": "live_adjudication_non_destructive",
        "adjudication_file": str(out_adj),
        "reordered_queue_file": str(out_reord),
        "winners_by_div": winners_by_div,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Dream Company A/B Winner Adjudication & Evergreen Reorder (2026-12-18 14:00 KST)")
    ap.add_argument("--dry-run", action="store_true", help="Non-mutating preflight self-test (0B queue untouched)")
    ap.add_argument("--run-adjudication", action="store_true", help="Run non-destructive A/B adjudication & 12/19+ reorder")
    ap.add_argument("--date", default="2026-12-18", help="Adjudication date YYYY-MM-DD (default: 2026-12-18)")
    ap.add_argument("--reorder-start-date", default="2026-12-19", help="Evergreen reorder start date (default: 2026-12-19)")
    ap.add_argument("--build-master", action="store_true", help="Explicitly rebuild 125-queue manifest (disabled by default)")
    args = ap.parse_args(argv)

    if args.dry_run or args.run_adjudication:
        res = run_scheduled_adjudication_non_destructive(
            target_date=args.date,
            reorder_start_date=args.reorder_start_date,
            dry_run=bool(args.dry_run),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.build_master:
        m = build_master_125_queue_manifest(write_outputs=True, enrich_source_manifests=True)
        print(
            f"QUEUE_125_BUILT ab={m['counts']['ab_hook_videos']} evg={m['counts']['evergreen_videos']} "
            f"pins={m['counts']['pinterest_pins']} total_125={m['counts']['core_125_total']} "
            f"sat_carousel_pngs={m['counts']['saturday_carousel_pngs_2wks']}"
        )
        return 0

    # Safe default: non-mutating preflight summary
    res = run_scheduled_adjudication_non_destructive(target_date=args.date, reorder_start_date=args.reorder_start_date, dry_run=True)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
