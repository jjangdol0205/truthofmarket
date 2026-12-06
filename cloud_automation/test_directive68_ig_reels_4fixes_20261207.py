import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, r"D:\드림컴퍼니\1사업부\cloud_automation")
import brand_signature as bs  # noqa: E402
import cloud_promo_runner as runner  # noqa: E402
import flow_character_track as fct  # noqa: E402
import promo_hard_gate as phg  # noqa: E402
import real_ui_mobile_recorder as rui  # noqa: E402
import weekly_hill_climber as whc  # noqa: E402
import zero_ai_video_composer as zvc  # noqa: E402


def test_directive68_fix1_3d_character_drama_retired_and_caption_script_gate():
    """(a) KFK SLOT_B MUST NOT use 3D character drama (`slot_b_flowchar`); routes to `slot_b_flow_broll`
    and blocks 3D/clay/doyun clips; `assert_caption_matches_video_script` blocks script-caption mismatch."""
    assert "KFK" in fct.FLOW_BROLL_SLOT_B_DIVS
    assert fct.DIRECTIVE68_CHARACTER_DRAMA_RETIRED is True

    # 1. Legacy 3D character eligibility MUST return retired fallback (never slot_b_flowchar)
    el_char = fct.check_flow_character_eligibility("KFK", "SLOT_B", "KFK_2026-12-07_SLOT_B_TEST")
    assert el_char["eligible"] is False
    assert el_char["ab_track"] != "slot_b_flowchar"
    assert el_char["flow_fallback_reason"] == "directive68_3d_character_drama_retired"

    # 2. KFK SLOT_B B-roll selector excludes 3D/clay/doyun/face clips and selects clean faceless clip
    mock_manifest = {
        "clips": [
            {
                "clip_id": "W1_KFK_Q001",
                "division": "KFK",
                "aspect_ratio": "9:16",
                "theme_tag": "kfk_doyun_height_wall_morning",
                "art_style": "3d_clay_character",
                "r2_key": "flow_vault/div_5/W1_KFK_Q001.mp4",
                "status": "QUARANTINED_DIRECTIVE68",
            },
            {
                "clip_id": "KFK_CLEAN_ROOM_01",
                "division": "KFK",
                "aspect_ratio": "9:16",
                "theme_tag": "kfk_sunlit_birch_study_corner",
                "r2_key": "flow_vault/div_5/KFK_CLEAN_ROOM_01.mp4",
            },
        ]
    }
    el_broll = fct.select_slot_b_flow_broll_clip(
        div="KFK",
        slot_id="SLOT_B",
        episode_key="KFK_2026-12-07_SLOT_B_D68",
        flow_manifest=mock_manifest,
        persist_lru=False,
        allow_r2_fetch=False,
    )
    assert el_broll["eligible"] is True
    assert el_broll["ab_track"] == "slot_b_flow_broll"
    assert el_broll["selected_clip"]["clip_id"] == "KFK_CLEAN_ROOM_01"

    # 3. Veo 3.1 prompt hard gate blocks 3D/clay/pixar/doyun/character prompts
    ok_bad_veo, bad_veo_errs = phg.check_veo31_prompt_hard_gate(
        "Warm 3D clay style Pixar character Doyun mother and child smiling in bedroom, full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers.",
        aspect_ratio="9:16",
        div="KFK",
    )
    assert ok_bad_veo is False and len(bad_veo_errs) >= 1

    # 4. Caption-vs-Video-Script Fail-Closed mismatch gate (protein video vs weekend sleep-in caption -> BLOCKED!)
    protein_script = "저녁 단백질 한 접시와 두부 식단이 초등학생 성장 리듬을 지탱합니다. 아홉 시 반 소등도 함께 챙기세요."
    weekend_sleep_caption = (
        "주말에 2시간씩 늦잠 자는 습관이 월요일 아침 생체리듬을 흔드는 이유\n\n"
        "주말 2시간 늦잠이 반복되면 월요일 학교 가는 날 취침 시간이 계속 뒤로 밀립니다.\n\n"
        "@kids_fit1 프로필 링크 → 비밀번호 없이 1분 예상키 + 소아과 질문 2p 무료 받기 (kidsfit.co.kr/go/ig-b)"
    )
    ok_mis, mis_errs = phg.assert_caption_matches_video_script("KFK", protein_script, weekend_sleep_caption)
    assert ok_mis is False and any("caption_script_topic_mismatch" in e for e in mis_errs), mis_errs

    # Matching script & caption -> PASS
    matching_script = "주말에 2시간씩 늦잠 자면 월요일 아침 생체리듬과 취침 시간이 뒤로 밀립니다."
    ok_match, match_errs = phg.assert_caption_matches_video_script("KFK", matching_script, weekend_sleep_caption)
    assert ok_match is True and match_errs == [], match_errs

    # 5. cloud_promo_runner.py no longer calls compose_flow_short_drama_short in render flow
    cpr_src = Path(r"D:\드림컴퍼니\1사업부\cloud_automation\cloud_promo_runner.py").read_text(encoding="utf-8")
    assert "compose_flow_short_drama_short(" not in cpr_src


def test_directive68_fix2_cover_2line_gothic_with_broll_and_zero_warning_prefix(tmp_path: Path):
    """(b) render_dynamic_reel_cover_png generates 1080x1920 live B-roll frame + dark scrim +
    centered 2-line bold gothic (88~104px, 0 tofu, Zero-Hangul EN/JA); (c) ZERO 【警告】 in GBA."""
    # Create a tiny synthetic 1-sec video clip to verify real FFmpeg 0.3s frame extraction
    ffmpeg = zvc._get_ffmpeg()
    sample_mp4 = tmp_path / "broll_sample.mp4"
    subprocess.run(
        [
            ffmpeg, "-y", "-threads", "2",
            "-f", "lavfi", "-i", "testsrc2=size=540x960:rate=15:duration=1",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(sample_mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=45,
    )

    samples = [
        ("KFK", "초등학생 책상 높이 3cm만 낮춰도 척추 펴지며 키 크는 자세가 달라집니다"),
        ("KFG", "Why the Tallest 3rd Grader Often Stops Growing First in Middle School"),
        ("GBA", "新NISA年間360万円、一括と分割で何が変わる？"),
        ("TOM", "How a -35% Crash in Your First 5 Years of Retirement Cuts 9 Years"),
        ("HERO", "새벽 정거장 손 흔드시던 우리 엄마가 그리울 때 — 백운호"),
    ]
    for idx, (div, title) in enumerate(samples):
        out_png = tmp_path / f"cover_{div}.png"
        meta = runner.render_dynamic_reel_cover_png(
            div=div,
            title=title,
            out_png=out_png,
            episode_seed=idx,
            slot_id="SLOT_B",
            date_str="2026-12-07",
            bg_video_path=sample_mp4,
        )
        assert out_png.exists() and out_png.stat().st_size > 10_000
        with Image.open(out_png) as im:
            assert im.size == (1080, 1920)
        assert meta["bg_mode"] == "live_broll_frame"
        assert meta["cover_style"] == "option2_raw_photo_1line_shadow_only"
        assert meta["scrim_alpha"] == 0
        assert len(meta["hook_lines"]) == 1, f"{div} lines={meta['hook_lines']}"
        assert 880 <= meta["text_y"] <= 1020
        assert meta["metric_badge"] == ""
        assert "□" not in meta["cover_text_all"]
        assert "【警告】" not in meta["cover_text_all"]
        if div in ("TOM", "KFG", "GBA"):
            assert not re.search(r"[\uac00-\ud7a3]", meta["cover_text_all"]), f"Hangul leak in {div}: {meta}"
        if div in ("KFK", "GBA", "HERO"):
            assert len(meta["hook_lines"][0]) <= 15, f"{div} CJK 1-line too long ({len(meta['hook_lines'][0])}): {meta['hook_lines'][0]!r}"
        else:
            assert len(meta["hook_lines"][0].split()) <= 6, f"{div} EN 1-line too many words: {meta['hook_lines'][0]!r}"

    # (c) ZERO 【警告】 across ALL GBA topics in cloud_promo_runner & weekly_hill_climber & hard gate blocks it
    for _, gba_t in runner.DIV_CONFIGS["GBA"]["topics"]:
        assert "【警告】" not in gba_t, f"Residual 【警告】 in DIV_CONFIGS GBA: {gba_t}"
    cpr_src = Path(r"D:\드림컴퍼니\1사업부\cloud_automation\cloud_promo_runner.py").read_text(encoding="utf-8")
    assert "【警告】" not in cpr_src, "Residual 【警告】 found in cloud_promo_runner.py!"
    whc_src = Path(r"D:\드림컴퍼니\1사업부\cloud_automation\weekly_hill_climber.py").read_text(encoding="utf-8")
    assert "【警告】" not in whc_src, "Residual 【警告】 found in weekly_hill_climber.py!"

    ok_warn, warn_errs = phg.check_promo_hard_gate("GBA", "【警告】朝9時の成行注文だけは避けてください", surface="youtube_title")
    assert ok_warn is False and any("jp_clickbait_warning_prefix" in e for e in warn_errs), warn_errs


def test_directive68_fix3_ig_captions_zero_youtube_below_link_and_single_go_ig():
    """(d) All 5 divisions IG captions have ZERO '아래 링크에서'/'下のリンクから'/'at the link below'
    AND strictly <= 1 `/go/ig*` URL even after `append_brand_signature(..., channel='ig')`."""
    cases = [
        ("TOM", "Leaving $100K in a 0.01% Bank Sweep Costs $4,000 a Year", "Check your 25-year buffer math at the link below.", "https://truthofmarket.com/go/ig-b"),
        ("KFG", "Two Shoe Sizes in 6 Months? The Growth Spurt Window", "Run the free US CDC pace check at the link below.", "https://kisfitglobal.com/go/ig-b"),
        ("GBA", "新NISA年間360万円、一括と分割で何が変わる？", "25年データと安全資金の計算は下のリンクから無料確認できます。", "https://getbreakai.com/go/ig-b"),
        ("HERO", "새벽 정거장 손 흔드시던 우리 엄마가 그리울 때", "오늘의 무료 6곡 라디오와 안부 꽃카드는 아래 링크에서 바로 열어보세요.", "https://paradise-hero.com/go/ig"),
        ("KFK", "초등학생 책상 높이 3cm만 낮춰도 키 크는 자세가 달라집니다", "우리 아이 연간 성장속도와 예상키는 아래 링크에서 1분 만에 확인하세요.", "https://kidsfit.co.kr/go/ig-b"),
    ]
    for div, title, body, go_ig in cases:
        cap = phg.build_ig_caption_with_line1_cta(
            div=div,
            title=title,
            slide_body=body,
            either_or_q=phg.pick_rotating_comment_question(div, 1),
            go_ig_url=go_ig,
        )
        cap = bs.append_brand_signature(div, cap, channel="ig", max_total_len=2150)
        assert "아래 링크" not in cap, f"{div} leaked 아래 링크: {cap}"
        assert "下のリンク" not in cap, f"{div} leaked 下のリンク: {cap}"
        assert "link below" not in cap.lower(), f"{div} leaked link below: {cap}"
        assert "【警告】" not in cap
        go_ig_hits = re.findall(r"/go/ig[a-z0-9_-]*", cap, flags=re.I)
        assert len(go_ig_hits) <= 1, f"{div} duplicated /go/ig ({go_ig_hits}):\n{cap}"
        ok_ig, errs_ig = phg.check_promo_hard_gate(div, cap, surface="ig_caption")
        assert ok_ig, f"{div} IG caption failed hard gate: {errs_ig}\n{cap}"

    # Verify Fail-Closed hard gate actively blocks both "아래 링크에서" and duplicate /go/ig
    ok_bad_below, errs_b = phg.check_promo_hard_gate("KFK", "우리 아이 예상키는 아래 링크에서 확인하세요.", surface="ig_caption")
    assert ok_bad_below is False and "ig_caption_contains_youtube_below_link_ko" in errs_b

    ok_bad_dup, errs_d = phg.check_promo_hard_gate(
        "KFG",
        "@kisfitglobal profile link (kisfitglobal.com/go/ig-b)\n\n[Series Ep.1] kisfitglobal.com/go/ig",
        surface="ig_caption",
    )
    assert ok_bad_dup is False and "ig_caption_duplicate_go_ig_url" in errs_d


def test_directive68_fix4_gba_stale_web_capture_rejected_and_synced_to_latest_date(tmp_path: Path):
    """(e) GBA canonical `smh_fg_meta` (2026-12-04 · 14.3) rejects stale GBA DOM (2026-12-03 · 18.5)
    and replaces it with synchronized minimal focus showing `最新データ基準日: 2026-12-04`."""
    # 1. Verify semi_overview.json normalization
    norm = runner._normalize_semi_overview_to_smh_fg(
        {
            "date": "2026-12-04",
            "fg_score": 14.3,
            "regime_code": "EXTREME_FEAR",
            "regime_en": "Extreme Fear",
            "regime_jp": "極度の恐怖",
            "smh_close": 462.10,
            "xlv_close": 181.20,
            "qqq_close": 668.40,
        }
    )
    assert norm is not None
    assert norm["as_of_date"] == "2026-12-04"
    assert norm["score"] == 14.3
    assert norm["label_ja"] == "極度の恐怖"
    assert norm["prices"]["SMH"] == 462.10

    # 2. Stale GBA DOM (`最新データ基準日: 2026-12-03 · 18.5`) MUST be rejected!
    stale_gba_dom = "米国半導体 恐怖・強欲指数 18.5 / 100 極度の恐怖 最新データ基準日: 2026-12-03"
    ok_stale, stale_errs = rui.verify_live_ui_matches_smh_fg_meta(stale_gba_dom, norm, require_score=True)
    assert ok_stale is False
    assert any("stale_date_mismatch" in e for e in stale_errs), stale_errs
    assert any("stale_score_mismatch" in e for e in stale_errs), stale_errs

    # 3. Synchronized GBA DOM (`最新データ基準日: 2026-12-04 · 14.3`) passes cleanly
    fresh_gba_dom = "米国半導体 恐怖・強欲指数 14.3 / 100 極度の恐怖 最新データ基準日: 2026-12-04"
    ok_fresh, fresh_errs = rui.verify_live_ui_matches_smh_fg_meta(fresh_gba_dom, norm, require_score=True)
    assert ok_fresh is True and fresh_errs == [], fresh_errs

    # 4. Replacement minimal focus screen shows exact `最新データ基準日: 2026-12-04` and `14.3 / 100`
    focus_gba = rui.extract_topic_focus_metric(
        "GBA",
        episode_title="新NISA年間360万円、一括と分割で何が変わる？",
        smh_fg_meta=norm,
        prefer_smh_metric=True,
    )
    assert focus_gba["hero_metric"] == "14.3 / 100"
    assert "最新データ基準日: 2026-12-04" in focus_gba["sub_label"]
    assert not re.search(r"[\uac00-\ud7a3]", f"{focus_gba['hero_metric']} {focus_gba['sub_label']} {focus_gba['context_line']}")
