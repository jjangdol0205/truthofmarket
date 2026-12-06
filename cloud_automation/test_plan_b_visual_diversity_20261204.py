#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Unit & Integration Tests for 2026-12-04 Chairman-Approved Plan B:
  - Pillar 1: Dynamic 1080x1920 IG Reels Cover PNG (`cover_url`) + safe `thumb_offset=500` fallback
  - Pillar 2: `SLOT_A` Real-UI 4-5 screen daily rotation + `<main> > 200` Fail-Closed + primary fallback
  - Pillar 3: `TOM`/`KFG`/`GBA` evening `SLOT_B` Flow Vault 4K B-roll (`-an`, 7-slot LRU, 0% AI faces
              on TOM/GBA, 0% grotesque 3D on KFG, `vault_clip_ids` attribution, staggered GHA crons)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import re
import sys
import urllib.error
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List

import pytest
from PIL import Image

CLOUD_DIR = Path(__file__).resolve().parent
DIV1_ROOT = CLOUD_DIR.parent
if str(CLOUD_DIR) not in sys.path:
    sys.path.insert(0, str(CLOUD_DIR))

import cloud_promo_runner as cpr  # noqa: E402
import flow_character_track as fct  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import real_ui_mobile_recorder as rui  # noqa: E402

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def test_pillar1_dynamic_reel_cover_png_all_5_divs_unique_zero_hangul_zero_tofu(tmp_path: Path) -> None:
    sample_titles = {
        "TOM": "Idle Cash Drag: 0.01% Broker Sweep vs 24-Month SGOV Buffer #Shorts",
        "KFG": "Why Averaging Parent Height Misses by 3.5 Inches on US CDC Charts #Shorts",
        "GBA": "【警告】新NISA年間360万円を一括投資して後悔する50代の共通点 #Shorts",
        "HERO": "♪ 백운호 〈어머니의 봄날〉 따뜻한 무료 트로트 라디오 무대 #백운호",
        "KFK": "초등 3~5학년 1분 무료 질병관리청 예상키와 성장속도 점검 #Shorts",
    }
    smh_meta = {"smh_fg_score": 6.7, "smh_fg_dd52w": "-36.8%", "smh_fg_as_of": "2026-12-04"}

    for div, ttl in sample_titles.items():
        hashes = set()
        for day_offset in range(5):
            seed = 338 + day_offset
            out_p = tmp_path / f"{div}_day{day_offset}.png"
            meta = cpr.render_dynamic_reel_cover_png(
                div=div,
                title=ttl,
                out_png=out_p,
                episode_seed=seed,
                slot_id="SLOT_A" if day_offset % 2 == 0 else "SLOT_B",
                date_str=f"2026-12-{4 + day_offset:02d}",
                smh_fg_meta=smh_meta if div in ("TOM", "GBA") else None,
            )
            assert out_p.exists() and out_p.stat().st_size > 15_000
            with Image.open(out_p) as im:
                assert im.size == (1080, 1920)
                assert im.mode == "RGB"
            assert "□" not in meta["cover_text_all"]
            if div in ("TOM", "KFG", "GBA"):
                assert not HANGUL_RE.search(meta["cover_text_all"]), f"Hangul leaked in {div} cover: {meta['cover_text_all']}"
            ok_g, g_errs = phg.check_promo_hard_gate(div, meta["cover_text_all"], surface="youtube_title")
            assert ok_g, f"Hard gate failed on {div} cover: {g_errs}"
            hashes.add(hashlib.sha256(out_p.read_bytes()).hexdigest())
        assert len(hashes) == 5, f"{div} produced duplicate covers across 5 consecutive days!"


def test_pillar1_publish_ig_reel_sends_cover_url_and_falls_back_to_thumb_offset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mp4 = tmp_path / "sample.mp4"
    mp4.write_bytes(b"FAKE_MP4" * 5000)
    cov = tmp_path / "cover.png"
    cpr.render_dynamic_reel_cover_png("TOM", "25-Year SMH x XLV Math", cov, episode_seed=338, date_str="2026-12-04")

    valid_tok = "EAA" + "B" * 60
    monkeypatch.setenv("IG_ACCESS_TOKEN_TOM", valid_tok)
    monkeypatch.setenv("IG_USER_ID_TOM", cpr.ALLOWED_IG_ACCOUNTS["TOM"]["ig_user_id"])
    monkeypatch.setattr(cpr.time, "sleep", lambda _: None)

    captured_create_payloads: List[Dict[str, str]] = []

    class _FakeResp:
        def __init__(self, payload: Dict[str, Any]):
            self._raw = json.dumps(payload).encode("utf-8")

        def read(self) -> bytes:
            return self._raw

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    # Case A: R2 cover upload succeeds -> Graph API receives `cover_url` (no `thumb_offset`)
    def _fake_stage(local_p: Path, key: str, content_type: str = "application/octet-stream"):
        return f"https://pub-test.r2.dev/{key}"

    def _fake_urlopen(req, timeout=30):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "/media?" in url:
            return _FakeResp({"data": []})
        if url.endswith("/media"):
            parsed = dict(urllib.parse.parse_qsl(req.data.decode("utf-8")))
            captured_create_payloads.append(parsed)
            return _FakeResp({"id": "cid_123"})
        if "fields=status_code" in url:
            return _FakeResp({"status_code": "FINISHED"})
        if url.endswith("/media_publish"):
            return _FakeResp({"id": "mid_999"})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(cpr, "stage_asset_to_cloudflare_r2", _fake_stage)
    monkeypatch.setattr(cpr.urllib.request, "urlopen", _fake_urlopen)

    post_cooldown_kst = dt.datetime(2026, 12, 7, 19, 30, tzinfo=cpr.KST)
    hist_a: Dict[str, Any] = {}
    res_a = cpr.publish_instagram_reel_via_r2(
        "TOM", mp4, "Calm retirement math.", "reels/2026-12-04/TOM.mp4",
        hist=hist_a, cover_png_path=cov, cover_ascii_key="covers/2026-12-04/TOM.png",
        ab_track="slot_b_flow_broll", now_kst_override=post_cooldown_kst,
    )
    assert res_a["ok"] is True
    assert res_a["ig_thumb_mode"] == "dynamic_cover_url"
    assert res_a["cover_url"] == "https://pub-test.r2.dev/covers/2026-12-04/TOM.png"
    assert res_a["ig_cover_key"] == "covers/2026-12-04/TOM.png"
    assert captured_create_payloads[-1].get("cover_url") == "https://pub-test.r2.dev/covers/2026-12-04/TOM.png"
    assert "thumb_offset" not in captured_create_payloads[-1]

    # Case B: Cover R2 upload returns None -> graceful fallback to `thumb_offset=500`
    def _stage_video_only(local_p: Path, key: str, content_type: str = "application/octet-stream"):
        if content_type == "image/png":
            return None
        return f"https://pub-test.r2.dev/{key}"

    monkeypatch.setattr(cpr, "stage_asset_to_cloudflare_r2", _stage_video_only)
    res_b = cpr.publish_instagram_reel_via_r2(
        "TOM", mp4, "Calm retirement math.", "reels/2026-12-04/TOM2.mp4",
        hist={}, cover_png_path=cov, cover_ascii_key="covers/2026-12-04/TOM2.png",
        ab_track="slot_b_flow_broll", now_kst_override=post_cooldown_kst,
    )
    assert res_b["ok"] is True
    assert res_b["ig_thumb_mode"] == "thumb_offset_500"
    assert res_b["cover_url"] is None
    assert captured_create_payloads[-1].get("thumb_offset") == "500"
    assert "cover_url" not in captured_create_payloads[-1]

    # Case C: Graph API rejects `cover_url` with HTTP 400 -> automatic single retry with `thumb_offset=500`
    monkeypatch.setattr(cpr, "stage_asset_to_cloudflare_r2", _fake_stage)
    attempt_n = {"n": 0}

    def _urlopen_cover_reject(req, timeout=30):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "/media?" in url:
            return _FakeResp({"data": []})
        if url.endswith("/media"):
            parsed = dict(urllib.parse.parse_qsl(req.data.decode("utf-8")))
            captured_create_payloads.append(parsed)
            attempt_n["n"] += 1
            if "cover_url" in parsed:
                raise urllib.error.HTTPError(
                    url, 400, "Bad Request", hdrs=None,
                    fp=io.BytesIO(b'{"error":{"message":"Invalid cover_url image fetch"}}'),
                )
            return _FakeResp({"id": "cid_fb_456"})
        if "fields=status_code" in url:
            return _FakeResp({"status_code": "FINISHED"})
        if url.endswith("/media_publish"):
            return _FakeResp({"id": "mid_fb_789"})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(cpr.urllib.request, "urlopen", _urlopen_cover_reject)
    hist_c: Dict[str, Any] = {}
    res_c = cpr.publish_instagram_reel_via_r2(
        "TOM", mp4, "Calm retirement math.", "reels/2026-12-04/TOM3.mp4",
        hist=hist_c, cover_png_path=cov, cover_ascii_key="covers/2026-12-04/TOM3.png",
        ab_track="slot_b_flow_broll", now_kst_override=post_cooldown_kst,
    )
    assert res_c["ok"] is True
    assert res_c["ig_thumb_mode"] == "thumb_offset_500"
    assert attempt_n["n"] == 2
    assert not hist_c.get("ig_cooldown_until")


def test_pillar2_real_ui_4_to_5_screen_daily_rotation_and_primary_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected_counts = {"TOM": 5, "KFG": 5, "GBA": 5, "KFK": 4}
    for div, n_exp in expected_counts.items():
        pool = rui.DIV_REAL_UI_ROTATION_TARGETS[div]
        assert len(pool) == n_exp
        assert any(t["mode"] == "pdf" for t in pool), f"{div} missing sample PDF preview target"
        seen = [rui.select_real_ui_rotation_target(div, rotation_seed=338 + i)["target_id"] for i in range(n_exp)]
        assert len(set(seen)) == n_exp, f"{div} failed full round-robin rotation: {seen}"

    # Verify automatic safe fallback from failed secondary PDF/subpage target -> primary target 0
    out_mp4 = tmp_path / "rot_fb.mp4"

    def _boom_pdf(*args, **kwargs):
        raise RuntimeError("simulated_fitz_missing")

    def _ok_web(div_u, target, out_p, duration_sec=11.0):
        out_p.write_bytes(b"MP4" * 1000)
        return out_p, {"target_id": target["target_id"], "effectiveLen": 1500, "fallback_to_primary": False}

    monkeypatch.setattr(rui, "_record_sample_pdf_mobile_clip", _boom_pdf)
    monkeypatch.setattr(rui, "_record_web_target_mobile_clip", _ok_web)

    # Target index 4 for TOM is `tom_sample_pdf_2p` (mode='pdf')
    p_res, g_info = rui.record_mobile_real_ui_clip("TOM", out_mp4, rotation_seed=4)
    assert p_res == out_mp4
    assert g_info["target_id"] == "tom_smh_fg_gauge"
    assert g_info["fallback_to_primary"] is True
    assert g_info["failed_rotation_target_id"] == "tom_sample_pdf_2p"

    # Primary target 0 failing `<main> <= 200` Auto-Gate MUST still abort Fail-Closed!
    def _fail_gate(*args, **kwargs):
        raise rui.RealUIAutoGateError("blank_dom")

    monkeypatch.setattr(rui, "_record_web_target_mobile_clip", _fail_gate)
    with pytest.raises(rui.RealUIAutoGateError):
        rui.record_mobile_real_ui_clip("TOM", out_mp4, rotation_seed=0)


def test_pillar3_slot_b_flow_broll_lru_zero_faces_zero_3d_and_fallback(tmp_path: Path) -> None:
    # Existing character drama sanctuaries remain 100% locked
    assert fct.FLOW_CHAR_PILOT_DIVS == frozenset({"KFK"})
    assert fct.FINANCIAL_SHADOW_LOCKED_DIVS == frozenset({"TOM", "GBA"})
    assert fct.FLOW_BROLL_SLOT_B_DIVS == frozenset({"TOM", "KFG", "GBA"})

    real_mf = json.loads((DIV1_ROOT / "data" / "flow_vault_manifest.json").read_text(encoding="utf-8"))

    # 1. SLOT_A is 100% immune across TOM/KFG/GBA
    for div in ("TOM", "KFG", "GBA"):
        res_a = fct.select_slot_b_flow_broll_clip(
            div=div, slot_id="SLOT_A", episode_key=f"{div}_A", flow_manifest=real_mf,
            lru_state_path=tmp_path / "lru.json", persist_lru=False, allow_r2_fetch=False,
        )
        assert res_a["eligible"] is False
        assert res_a["ab_track"] == "slot_a_realui"
        assert res_a["flow_fallback_reason"] == "slot_a_realui_protected"

    # 2. Zero AI faces hard lock on TOM & GBA, zero grotesque 3D hard lock on KFG
    with pytest.raises(fct.IdentitySafetyError):
        fct.assert_broll_clip_safe("TOM", {"clip_id": "TOM_BAD_01", "tags": ["ai_elderly"], "contains_human_face": True})
    with pytest.raises(fct.IdentitySafetyError):
        fct.assert_broll_clip_safe("GBA", {"clip_id": "GBA_BAD_01", "prompt": "elderly portrait talking_head"})
    with pytest.raises(fct.IdentitySafetyError):
        fct.assert_broll_clip_safe("KFG", {"clip_id": "KFG_BAD_01", "tags": ["3d_skull", "medical_cgi"]})

    # 3. 7-slot (7-day) LRU cooldown guarantees 7 distinct clips across 7 consecutive days for TOM, KFG, GBA!
    lru_p = tmp_path / "flow_lru_test.json"
    for div in ("TOM", "KFG", "GBA"):
        picked_ids = []
        for day in range(7):
            res = fct.select_slot_b_flow_broll_clip(
                div=div, slot_id="SLOT_B", episode_key=f"{div}_2026-12-{4 + day:02d}_SLOT_B",
                flow_manifest=real_mf, hook_type="loss", stage=1,
                lru_state_path=lru_p, persist_lru=True, allow_r2_fetch=False,
            )
            assert res["eligible"] is True
            assert res["ab_track"] == "slot_b_flow_broll"
            assert 1.5 <= res["intro_sec"] <= 2.2
            assert fct.MICRO_ZOOM_MIN <= res["zoom_factor"] <= fct.MICRO_ZOOM_MAX
            assert len(res["vault_clip_ids"]) == 1
            assert len(res["vault_theme_tags"]) >= 1
            picked_ids.append(res["vault_clip_ids"][0])
        assert len(set(picked_ids)) == 7, f"{div} repeated a B-roll clip inside 7-day LRU window: {picked_ids}"

    # 4. Unsafe clip inside custom manifest is filtered out cleanly; R2 missing -> graceful fallback to slot_a_realui
    bad_only_mf = {
        "clips": [
            {"clip_id": "TOM_FACE_1", "division": "TOM", "aspect_ratio": "9:16", "contains_human_face": True, "r2_key": "k.mp4"}
        ]
    }
    res_bad = fct.select_slot_b_flow_broll_clip(
        div="TOM", slot_id="SLOT_B", episode_key="TOM_BAD", flow_manifest=bad_only_mf,
        lru_state_path=tmp_path / "lru2.json", persist_lru=False, allow_r2_fetch=False,
    )
    assert res_bad["eligible"] is False and res_bad["flow_fallback_reason"] == "flow_broll_pool_empty"

    # R2 download failure (no CF env creds, non-existent local path) -> graceful fallback to slot_a_realui
    missing_r2_mf = {
        "clips": [
            {"clip_id": "TOM_CLOUD_ONLY", "division": "TOM", "aspect_ratio": "9:16", "local_path": str(tmp_path / "nope.mp4"), "r2_key": "flow_vault/div_1/TOM_CLOUD_ONLY.mp4"}
        ]
    }
    res_r2_fail = fct.select_slot_b_flow_broll_clip(
        div="TOM", slot_id="SLOT_B", episode_key="TOM_R2_FAIL", flow_manifest=missing_r2_mf,
        lru_state_path=tmp_path / "lru3.json", persist_lru=False, allow_r2_fetch=True, cache_dir=tmp_path / "r2c",
    )
    assert res_r2_fail["eligible"] is False
    assert res_r2_fail["ab_track"] == "slot_a_realui"
    assert res_r2_fail["flow_fallback_reason"] == "r2_broll_download_failed"

    # 5. Attribution & A/B short-link telemetry passthrough
    sample_elig = fct.select_slot_b_flow_broll_clip(
        div="GBA", slot_id="SLOT_B", episode_key="GBA_ATTR", flow_manifest=real_mf,
        lru_state_path=tmp_path / "lru4.json", persist_lru=False, allow_r2_fetch=False,
    )
    attr = cpr.collect_episode_vault_attribution(vault_clip=sample_elig["selected_clip"], flow_elig=sample_elig, ab_track="slot_b_flow_broll")
    assert attr["vault_clip_ids"] == sample_elig["vault_clip_ids"]
    assert attr["vault_theme_tags"] == sample_elig["vault_theme_tags"]
    assert attr["vault_wave_id"] == sample_elig["wave_id"]
    assert phg.build_ab_go_link("TOM", "yt", "slot_b_flow_broll") == "https://truthofmarket.com/go/yt-b"
    assert phg.build_ab_go_link("GBA", "ig", "slot_b_flow_broll") == "https://getbreakai.com/go/ig-b"
    assert phg.append_ab_utm_suffix("TOM_S1_LOSS_v1", "slot_b_flow_broll") == "TOM_S1_LOSS_v1_slot_b_flow_broll"


def test_pillar3_daily_auto_promo_yml_staggered_slot_b_and_meta_4rule_spacing() -> None:
    wf = (DIV1_ROOT / ".github" / "workflows" / "daily-auto-promo.yml").read_text(encoding="utf-8")
    for required in (
        '"23 10 * * 1,3,5") TARGET_SLOT="SLOT_B"; TARGET_DIVS="TOM"',
        '"18 11 * * *") TARGET_SLOT="SLOT_B"; TARGET_DIVS="KFG"',
        '"13 12 * * *") TARGET_SLOT="SLOT_B"; TARGET_DIVS="GBA"',
        '"8 13 * * *")  TARGET_SLOT="SLOT_B"; TARGET_DIVS="KFK"',
        '- cron: "27 20 * * 0,2,4"',
        "github.event.schedule != '27 20 * * 0,2,4'",
        'if [ "$SCHED" = "27 20 * * 0,2,4" ] || [ "$MODE" = "written_promo" ] || [ "$MODE" = "carousel" ]; then',
    ):
        assert required in wf, f"Missing Plan B staggered schedule line in daily-auto-promo.yml: {required}"

    req_txt = (CLOUD_DIR / "requirements.txt").read_text(encoding="utf-8")
    assert "PyMuPDF" in req_txt
