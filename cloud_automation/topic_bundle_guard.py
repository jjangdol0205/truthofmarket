#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/topic_bundle_guard.py
================================================================================
Dream Company — Single `topic_id` Atomic Binding & Semantic Asset Guard
(2026-12-08 Chairman 20:00 KST Conversion Defect Repair #3):

Prevents cross-topic mismatch (such as KFG Morning-vs-Bedtime height title +
9:30 PM sleep graphic + mouth-breathing comment, or HERO wrong hardcoded song
title / mismatched scene background) by atomically locking:
  `topic_id` -> `[topic_family, focus_graphic_metric, comment_question, semantic_asset_tags]`
and validating Fail-Closed BEFORE rendering or uploading!
================================================================================
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple


class TopicBundleMismatchError(ValueError):
    """Raised Fail-Closed when title, middle graphic, description, or comment diverge from locked topic_id."""


# Canonical semantic keyword buckets for HERO story-to-background clip matching (#72 explicit 4 keywords!)
HERO_SEMANTIC_TAG_RULES: Tuple[Tuple[str, Tuple[str, ...], Tuple[str, ...]], ...] = (
    ("mother_home", ("재봉틀", "교복", "어머니", "엄마", "앞치마", "밥상", "부엌", "손등", "봄날", "냉장고"), ("재봉틀", "mother", "mom", "home", "kitchen", "warm", "family", "spring", "flower", "room", "hearth")),
    ("father_harbor", ("아버님", "아버지", "항구", "등불", "밤바다", "어깨", "발걸음"), ("harbor", "lantern", "father", "dad", "night", "port", "light", "sea")),
    ("hometown_train", ("눈내리는정류장", "정류장", "고향역", "첫차", "정거장", "기차", "시골", "버스"), ("눈내리는정류장", "station", "train", "dawn", "hometown", "road", "rail", "snow")),
    ("lake_sunset", ("강변노을", "강변", "백운호", "호수", "노을", "구름", "연가", "황혼"), ("강변노을", "lake", "sunset", "cloud", "golden", "evening", "water", "yeonga")),
    ("dawn_radio", ("새벽라디오", "라디오", "스튜디오", "사연", "편지", "김쌤", "사랑방"), ("새벽라디오", "radio", "dawn", "studio", "letter", "booth", "mic")),
    ("camellia_season", ("동백", "꽃", "겨울", "가을", "눈길", "목도리"), ("camellia", "flower", "winter", "autumn", "snow", "bloom")),
)

# Standing Directive #72 Mandatory Compliance Constants
TOM_FORBIDDEN_REAL_CASH_RE = re.compile(r"\breal\s+cash\b", re.IGNORECASE)
TOM_CANONICAL_BUFFER_PHRASE = "24-Month T-Bill Buffer"
GBA_FIRST_FRAME_DISCLAIMER_JA = "※年利3%・5%試算／元本保証なし（投資助言ではありません）"
GBA_OUTSIDE_CUSHION_PHRASE_JA = "口座外の個人向け国債・円キャッシュ"


def sanitize_tom_real_cash(text: str) -> str:
    """Standing Directive #72: Never call T-Bill reserves 'real cash'; normalize to '24-Month T-Bill Buffer'."""
    return TOM_FORBIDDEN_REAL_CASH_RE.sub(TOM_CANONICAL_BUFFER_PHRASE, str(text or ""))


def validate_directive72_compliance(
    div: str,
    text: str,
    *,
    as_of_date: str = "",
    has_gba_first_frame_disclaimer: bool = True,
    is_mid_body_web_ui: bool = False,
) -> Tuple[bool, List[str]]:
    """
    Fail-Closed Standing Directive #72 Creative Guard:
      - TOM: strictly forbids 'real cash' (requires '24-Month T-Bill Buffer') and validates `As of YYYY-MM-DD` when supplied.
      - GBA: requires first-frame fixed disclaimer (`※年利3%・5%試算／元本保証なし（投資助言ではありません）`).
      - HERO: strictly forbids web UI / shopping captures in mid-section (`is_mid_body_web_ui == False`).
    """
    div_u = str(div or "").upper().strip()
    errs: List[str] = []
    raw = str(text or "")
    if div_u == "TOM":
        if TOM_FORBIDDEN_REAL_CASH_RE.search(raw):
            errs.append("D72_TOM_FORBIDDEN_REAL_CASH_PHRASE")
        if as_of_date and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(as_of_date).strip()):
            errs.append(f"D72_TOM_INVALID_AS_OF_DATE:{as_of_date}")
    elif div_u == "GBA":
        if not has_gba_first_frame_disclaimer:
            errs.append("D72_GBA_MISSING_FIRST_FRAME_DISCLAIMER")
    elif div_u == "HERO":
        if is_mid_body_web_ui:
            errs.append("D72_HERO_MID_BODY_WEB_UI_FORBIDDEN")
    return len(errs) == 0, errs


def classify_topic_family(div: str, topic_id: str, title: str, body: str = "") -> str:
    """Deterministically classifies an episode into a single locked topic_family."""
    div_u = str(div or "").upper().strip()
    corpus = f"{topic_id} {title} {body}".lower()

    if div_u == "HERO":
        return "hero_song_story"

    if div_u == "KFG":
        # CRITICAL ORDER: check morning/bedtime height measurement BEFORE generic `bedtime` sleep!
        if any(k in corpus for k in ("half an inch", "0.5 in", "shorter by bedtime", "shorter at night", "spinal disc", "measure", "measuring", "barefoot", "waking")):
            return "kfg_morning_bedtime_height"
        if any(k in corpus for k in ("bone age", "bone-age", "x-ray", "xray", "wrist", "delta-t")):
            return "kfg_bone_age_delta"
        if any(k in corpus for k in ("mouth", "dry lips", "snor", "breath")):
            return "kfg_mouth_breathing"
        if any(k in corpus for k in ("average mom", "parents' height", "parent height", "mid-parental", "dad + mom", "±3.3", "3.3 in", "cdc_age_percentile", "genetic", "25%")):
            return "kfg_mid_parental_myth"
        if any(k in corpus for k in ("9:30", "bedtime", "sleep", "lights", "screen")):
            return "kfg_sleep_bedtime_930"
        return "kfg_growth_velocity"

    if div_u == "KFK":
        if any(k in corpus for k in ("아침", "저녁", "1.5cm", "맨발", "재는 시간", "오차")) and "부모 키" not in corpus:
            return "kfk_morning_evening_height"
        if any(k in corpus for k in ("아빠 170", "엄마 158", "부모 키", "몇 백분위", "±8.5cm", "kdca_percentile", "parent_170")):
            return "kfk_parent_reversal_percentile"
        if any(k in corpus for k in ("뼈나이", "성장판", "역전", "조기", "초3", "초등 3학년")):
            return "kfk_bone_age_delta"
        if any(k in corpus for k in ("책상", "발받침", "거북목", "자세", "책가방")):
            return "kfk_desk_posture"
        if any(k in corpus for k in ("입술", "입 벌리", "구강호흡", "코골")):
            return "kfk_mouth_breathing"
        if any(k in corpus for k in ("침실", "2도", "20도", "수면", "9시", "10시", "소등", "취침")):
            return "kfk_sleep_environment"
        return "kfk_growth_velocity"

    if div_u == "GBA":
        if any(k in corpus for k in ("2,000万", "半減", "3段階", "取り崩し順", "株100%", "gba_meta_")):
            return "gba_nisa_2000m_withdrawal_order"
        if any(k in corpus for k in ("高配当", "分配金", "利回り", "タコ足", "元本")):
            return "gba_high_dividend_trap"
        if any(k in corpus for k in ("成行", "朝9時", "寄付き", "指値")):
            return "gba_opening_order_rule"
        if any(k in corpus for k in ("360万", "一括", "1,800万", "新nisa")):
            return "gba_nisa_lump_sum_cushion"
        return "gba_crash_recovery_cushion"

    if div_u == "TOM":
        if any(k in corpus for k in ("market recovered", "money didn", "market_recovered")):
            return "tom_market_recovered_sequence"
        if any(k in corpus for k in ("12 months", "5 years", "cash_buffer_12_24", "12 vs 24")):
            return "tom_cash_buffer_12_24_60mo"
        if any(k in corpus for k in ("social security", "62 vs 67", "62_67_70")):
            return "tom_social_security_62_67_70"
        if any(k in corpus for k in ("0.01%", "sweep", "idle cash", "sgov", "t-bill", "treasury")):
            return "tom_idle_cash_sgov"
        if any(k in corpus for k in ("rmd", "73", "irmaa", "medicare", "tax")):
            return "tom_rmd_irmaa_tax"
        return "tom_sequence_crash_buffer"

    return f"{div_u.lower()}_general"


def build_atomic_topic_bundle(
    div: str,
    topic_id: str,
    title: str,
    body: str = "",
    song_title: str = "",
) -> Dict[str, Any]:
    """
    Atomically binds ONE `topic_id` -> `[topic_family, focus_metric, comment_question, forbidden_mismatch_terms]`.
    Zero cross-topic mixing between hook, middle graphic, description, and first comment!
    """
    div_u = str(div or "").upper().strip()
    fam = classify_topic_family(div_u, topic_id, title, body)

    bundles: Dict[str, Dict[str, Any]] = {
        "kfg_morning_bedtime_height": {
            "focus_metric": {
                "hero_metric": "0.5 in",
                "gauge_score": None,
                "sub_label": "Morning vs Bedtime Height Drift",
                "context_line": "Measure Barefoot Within 30 Min of Waking",
                "is_synced_smh": False,
            },
            "comment_question": "Do you measure your child's height right after waking up or at night? Reply 1 (Morning) or 2 (Night).",
            "free_cta_pointer": "Before a $300 bone-age X-ray, check your child's free 30-second US CDC percentile (ft/in, no email wall) via the top link in the description.",
            "forbidden_in_graphic": ("9:30 pm", "deep sleep"),
            "forbidden_in_comment": ("dry lips", "mouth open", "snor"),
        },
        "kfg_bone_age_delta": {
            "focus_metric": {
                "hero_metric": "Bone Age Δt",
                "gauge_score": None,
                "sub_label": "Before a $300 Wrist X-Ray",
                "context_line": "US CDC 2000 · Remaining Growth Window",
                "is_synced_smh": False,
            },
            "comment_question": "Has your pediatrician checked bone age yet? Reply 1 (Yes) or 2 (Not yet).",
            "free_cta_pointer": "Run the free 30-second US CDC 2000 height check (ft/in, zero ads) via the top link in the description.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": ("dry lips", "mouth open"),
        },
        "kfg_mouth_breathing": {
            "focus_metric": {
                "hero_metric": "Nasal Sleep",
                "gauge_score": None,
                "sub_label": "Overnight Recovery Signal",
                "context_line": "Track Yearly Pace Before Assuming",
                "is_synced_smh": False,
            },
            "comment_question": "Morning check: 1) closed-mouth sleep or 2) dry lips/mouth open? Reply 1 or 2.",
            "free_cta_pointer": "Check your child's free 30-second US CDC height percentile (ft/in, no email wall) via the top link in the description.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "kfg_mid_parental_myth": {
            "focus_metric": {
                "hero_metric": "±3.3 in",
                "gauge_score": None,
                "sub_label": "(Dad + Mom ± 5\") ÷ 2 Spread (±8.5 cm)",
                "context_line": "US CDC Age-by-Age Percentile Check",
                "is_synced_smh": False,
            },
            "comment_question": "Parent height avg has ±3.3 in error: 1) use formula or 2) US CDC curve? Reply 1 or 2.",
            "free_cta_pointer": "Test the free 30-second US CDC 2000 percentile curve (3 fields, ft/in, no email) via the top link in the description.",
            "forbidden_in_graphic": ("9:30 pm",),
            "forbidden_in_comment": ("dry lips", "mouth open", "9:30 pm"),
        },
        "kfg_sleep_bedtime_930": {
            "focus_metric": {
                "hero_metric": "9:30 PM",
                "gauge_score": None,
                "sub_label": "Deep Sleep Growth Window",
                "context_line": "Consistent School-Night Lights Out",
                "is_synced_smh": False,
            },
            "comment_question": "School-night bedtime check: 1) before 9:30 PM or 2) after 9:30 PM? Reply 1 or 2.",
            "free_cta_pointer": "Check your child's free 30-second US CDC percentile (ft/in, zero supplement ads) via the top link in the description.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": ("dry lips", "mouth open"),
        },
        "kfg_growth_velocity": {
            "focus_metric": {
                "hero_metric": "2.2 in / yr",
                "gauge_score": None,
                "sub_label": "Steady School-Age Pace",
                "context_line": "US CDC 2000 Reference · Ages 4–10",
                "is_synced_smh": False,
            },
            "comment_question": "Do you log your child's height 1) every 3 months or 2) once a year at checkups? Reply 1 or 2.",
            "free_cta_pointer": "Check your child's free 30-second US CDC percentile (ft/in, no email wall) via the top link in the description.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": ("dry lips", "mouth open"),
        },
        "kfk_morning_evening_height": {
            "focus_metric": {
                "hero_metric": "오차 1.5cm",
                "gauge_score": None,
                "sub_label": "아침 vs 저녁 키 측정 차이",
                "context_line": "기상 30분 내 맨발 벽 측정 기준",
                "is_synced_smh": False,
            },
            "comment_question": "아이 키를 주로 언제 재시나요? 1번 아침 기상 직후 vs 2번 저녁 자기 전 (숫자만 남겨주세요)",
            "free_cta_pointer": "상업 광고 없는 1분 무료 질병관리청 예상키 확인은 설명란 1번 링크에서 바로 여실 수 있습니다.",
            "forbidden_in_graphic": ("밤 9:30",),
            "forbidden_in_comment": ("입술", "입 벌리"),
        },
        "kfk_parent_reversal_percentile": {
            "focus_metric": {
                "hero_metric": "±8.5cm · 백분위",
                "gauge_score": None,
                "sub_label": "부모 키 공식 오차 · 질병관리청 백분위",
                "context_line": "가정용 교육 참고 · 의료 행위 아님",
                "is_synced_smh": False,
            },
            "comment_question": "우리 아이 질병관리청 키 백분위: 1번 50백분위 이상 vs 2번 뼈나이 ±2년 먼저 확인 (1번/2번으로 남겨주세요)",
            "free_cta_pointer": "상업 광고 없는 1분 무료 질병관리청 백분위·예상키 확인(가정용 교육 참고 · 의료 행위 아님)은 설명란 1번 링크에서 바로 열립니다.",
            "forbidden_in_graphic": ("겨울방학", "밤 9:30"),
            "forbidden_in_comment": ("입술", "입 벌리", "겨울방학"),
        },
        "kfk_bone_age_delta": {
            "focus_metric": {
                "hero_metric": "뼈나이 ±2년",
                "gauge_score": None,
                "sub_label": "현재 키보다 남은 성장 시간",
                "context_line": "질병관리청 2017 기준 사전 확인",
                "is_synced_smh": False,
            },
            "comment_question": "소아과 뼈나이 검사 경험은? 1번 받아본 적 있음 vs 2번 아직 받아본 적 없음 (1번/2번으로 남겨주세요)",
            "free_cta_pointer": "상업 광고 없는 1분 무료 질병관리청 예상키·뼈나이 시차 확인은 설명란 1번 링크에서 바로 이용하실 수 있습니다.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": ("입술", "입 벌리"),
        },
        "kfk_desk_posture": {
            "focus_metric": {
                "hero_metric": "척추 정렬 1cm",
                "gauge_score": None,
                "sub_label": "책상·발받침 눈높이 체크 기준",
                "context_line": "매일 저녁 공부 자세 점검 포인트",
                "is_synced_smh": False,
            },
            "comment_question": "우리 아이 책상 앉았을 때 발은? 1번 바닥·발받침에 닿음 vs 2번 공중에 떠 있음 (숫자만 남겨주세요)",
            "free_cta_pointer": "상업 광고 없는 1분 무료 질병관리청 예상키 확인은 설명란 1번 링크에서 바로 보실 수 있습니다.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": ("입술", "입 벌리"),
        },
        "kfk_mouth_breathing": {
            "focus_metric": {
                "hero_metric": "코호흡 점검",
                "gauge_score": None,
                "sub_label": "아침 입마름·수면 리듬 체크",
                "context_line": "베개 높이·침실 습도 확인 기준",
                "is_synced_smh": False,
            },
            "comment_question": "아침에 아이 입술이 1번 촉촉한 편인가요, 2번 자주 마르는 편인가요? (숫자만 남겨주세요)",
            "free_cta_pointer": "상업 광고 없는 1분 무료 질병관리청 예상키 확인은 설명란 1번 링크에서 바로 이용하실 수 있습니다.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "kfk_sleep_environment": {
            "focus_metric": {
                "hero_metric": "침실 20°C",
                "gauge_score": None,
                "sub_label": "깊은 잠·성장 리듬 골든타임",
                "context_line": "취침 전 45분 화면 끄기·적정 온도",
                "is_synced_smh": False,
            },
            "comment_question": "우리 아이 평일 취침 시간은? 1번 밤 9시 30분 이전 vs 2번 밤 10시 이후 (숫자만 남겨주세요)",
            "free_cta_pointer": "상업 광고 없는 1분 무료 질병관리청 예상키 확인은 설명란 1번 링크에서 바로 이용하실 수 있습니다.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": ("입술", "입 벌리"),
        },
        "kfk_growth_velocity": {
            "focus_metric": {
                "hero_metric": "연 5~6cm",
                "gauge_score": None,
                "sub_label": "초등 표준 연간 성장속도",
                "context_line": "질병관리청 2017 기준 · 광고 0건",
                "is_synced_smh": False,
            },
            "comment_question": "우리 아이 최근 1년 성장 기록을 1번 매달 적고 있다 vs 2번 1년에 한 번 잰다 (숫자만 남겨주세요)",
            "free_cta_pointer": "상업 광고 없는 1분 무료 질병관리청 예상키 확인은 설명란 1번 링크에서 바로 이용하실 수 있습니다.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "gba_nisa_2000m_withdrawal_order": {
            "focus_metric": {
                "hero_metric": "①国債24ヶ月・②特定・③新NISA",
                "gauge_score": None,
                "sub_label": "新NISA 2,000万円 暴落防衛3段階",
                "context_line": "※年利3%・5%試算／元本保証なし（投資助言ではありません）",
                "is_synced_smh": False,
            },
            "comment_question": "新NISA 2,000万円の暴落対策、どちら派ですか？ ①株100% ②24ヶ月安全資金（①か②で教えてください）",
            "free_cta_pointer": "登録不要・30秒で新NISA 2,000万円の25年暴落統計と24ヶ月安全資金を確認できる無料ツールは説明欄1番リンクから開けます（投資助言ではありません）。",
            "forbidden_in_graphic": ("遅くない",),
            "forbidden_in_comment": ("遅くない",),
        },
        "gba_high_dividend_trap": {
            "focus_metric": {
                "hero_metric": "-27.8% vs -50.9%",
                "gauge_score": None,
                "sub_label": "表面利回りより元本耐性の算数",
                "context_line": "2000〜2025年 公開ETF統計比較",
                "is_synced_smh": False,
            },
            "comment_question": "高配当ファンドを見るとき、より重視しているのは？ ①表面利回りの高さ ②元本と24ヶ月安全クッション（①か②で教えてください）",
            "free_cta_pointer": "登録不要・30秒で新NISAの25年暴落統計と安全クッション比率を確認できる無料ツールは説明欄1番リンクから開けます（教育目的・投資助言ではありません）。",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "gba_opening_order_rule": {
            "focus_metric": {
                "hero_metric": "朝9時 回避",
                "gauge_score": None,
                "sub_label": "寄り付き成行注文の注意点",
                "context_line": "落ち着いた指値ルール確認",
                "is_synced_smh": False,
            },
            "comment_question": "ETF・投信の注文はどちら派ですか？ ①指値で落ち着いて注文 ②成り行きで即約定（①か②で教えてください）",
            "free_cta_pointer": "登録不要・30秒で25年暴落統計と安全クッション比率を確認できる無料ツールは説明欄1番リンクから開けます（教育目的・投資助言ではありません）。",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "gba_nisa_lump_sum_cushion": {
            "focus_metric": {
                "hero_metric": "生活費 24ヶ月",
                "gauge_score": None,
                "sub_label": "新NISA 1,800万円×安全クッション",
                "context_line": "2000〜2025年 回復期間比較（19ヶ月対89ヶ月）",
                "is_synced_smh": False,
            },
            "comment_question": "新NISAの安全資金はどちらで確保していますか？ ①円預金・個人向け国債24ヶ月分 ②まだ比率を決めかねている（①か②で教えてください）",
            "free_cta_pointer": "登録不要・30秒で25年暴落統計と安全クッション比率を確認できる無料ツールは説明欄1番リンクから開けます（教育目的・投資助言ではありません）。",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "gba_crash_recovery_cushion": {
            "focus_metric": {
                "hero_metric": "19ヶ月 vs 89ヶ月",
                "gauge_score": None,
                "sub_label": "24ヶ月安全クッションの回復差",
                "context_line": "2000〜2025年 公開ETF統計比較",
                "is_synced_smh": False,
            },
            "comment_question": "暴落時の備えとして最も気になるのは？ ①高値回復までの年数 ②生活費24ヶ月クッションの目安（①か②で教えてください）",
            "free_cta_pointer": "登録不要・30秒で25年暴落統計と安全クッション比率を確認できる無料ツールは説明欄1番リンクから開けます（教育目的・投資助言ではありません）。",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "tom_market_recovered_sequence": {
            "focus_metric": {
                "hero_metric": "-20% vs +25%",
                "gauge_score": None,
                "sub_label": "The Market Recovered. Their Money Didn't.",
                "context_line": "24-Month T-Bill Buffer · Sequence Risk Math",
                "is_synced_smh": False,
            },
            "comment_question": "Retirement cash buffer outside stocks: 1) 12 months or 2) 24 months? Reply 1 or 2.",
            "free_cta_pointer": "Run the free 60-second 2000–2025 retirement stress-test (no login) via the top link in the description.",
            "forbidden_in_graphic": ("real cash",),
            "forbidden_in_comment": ("real cash",),
        },
        "tom_cash_buffer_12_24_60mo": {
            "focus_metric": {
                "hero_metric": "12 vs 24 vs 60 Mo",
                "gauge_score": None,
                "sub_label": "24-Month T-Bill Buffer Debate",
                "context_line": "Stop Selling Stocks Inside a -20% Slump",
                "is_synced_smh": False,
            },
            "comment_question": "Retirement cash buffer outside stocks: 1) 12 months or 2) 24 months? Reply 1 or 2.",
            "free_cta_pointer": "Test your 24-Month T-Bill Buffer free in 60 seconds (no login) via the top link in the description.",
            "forbidden_in_graphic": ("real cash",),
            "forbidden_in_comment": ("real cash",),
        },
        "tom_social_security_62_67_70": {
            "focus_metric": {
                "hero_metric": "Age 62 · 67 · 70",
                "gauge_score": None,
                "sub_label": "Social Security Bridge Math Debate",
                "context_line": "24-Month T-Bill Buffer for Bridge Years",
                "is_synced_smh": False,
            },
            "comment_question": "Retirement cash buffer outside stocks: 1) 12 months or 2) 24 months? Reply 1 or 2.",
            "free_cta_pointer": "Run the free 60-second 2000–2025 retirement stress-test (no login) via the top link in the description.",
            "forbidden_in_graphic": ("real cash",),
            "forbidden_in_comment": ("real cash",),
        },
        "tom_idle_cash_sgov": {
            "focus_metric": {
                "hero_metric": "0.01% vs 3.32%",
                "gauge_score": None,
                "sub_label": "Broker Sweep vs SGOV Short Treasuries",
                "context_line": "2000–2025 Public ETF Data (Dec 2026)",
                "is_synced_smh": False,
            },
            "comment_question": "Where is your 24-month retirement cash buffer sitting today? Reply 1 (0.01% bank sweep) or 2 (T-Bills / SGOV).",
            "free_cta_pointer": "Test your 24-month SGOV cash sleeve free in 60 seconds (no login) via the top link in the description.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "tom_rmd_irmaa_tax": {
            "focus_metric": {
                "hero_metric": "Age 73 RMD",
                "gauge_score": None,
                "sub_label": "SECURE 2.0 + 24-Month Cash Buffer",
                "context_line": "Age 73 Today · Age 75 Starting 2033",
                "is_synced_smh": False,
            },
            "comment_question": "Are you planning for RMD withdrawals with 1) a 24-month Treasury cash sleeve or 2) selling equities each year? Reply 1 or 2.",
            "free_cta_pointer": "Run the free 60-second 2000–2025 retirement stress-test (no login) via the top link in the description.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
        "tom_sequence_crash_buffer": {
            "focus_metric": {
                "hero_metric": "17 Mo vs 56 Mo",
                "gauge_score": None,
                "sub_label": "2000–2025 Crash Recovery Gap",
                "context_line": "SMH x XLV + 24-Mo SGOV Cushion",
                "is_synced_smh": False,
            },
            "comment_question": "How many months of SGOV / T-Bills do you keep in your retirement bucket? Reply 1 (Under 12 mo) or 2 (24+ mo).",
            "free_cta_pointer": "Run the free 60-second 2000–2025 retirement stress-test (no login) via the top link in the description.",
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        },
    }

    if fam == "hero_song_story":
        s_t = str(song_title or "").strip()
        if not s_t:
            m_song = re.search(r"〈([^〉]+)〉", f"{title} {body}")
            s_t = m_song.group(1).strip() if m_song else "백운호 연가"
        sem_tags = extract_hero_semantic_asset_tags(f"{title} {body} {s_t}")
        q_txt = (
            f"오늘 〈{s_t}〉 들으시며 가장 먼저 떠오른 분은 누구신가요? "
            f"1번 어머님 / 2번 아버님 — 숫자만 남겨주세요!"
        )
        return {
            "topic_id": str(topic_id or ""),
            "division": "HERO",
            "topic_family": fam,
            "song_title": s_t,
            "focus_metric": {
                "hero_metric": f"〈{s_t}〉",
                "gauge_score": None,
                "sub_label": "백운호 무료 완곡·큰글씨 사랑방",
                "context_line": "광고 0초 · 로그인 없음",
                "is_synced_smh": False,
            },
            "comment_question": q_txt,
            "free_cta_pointer": "광고 0초·로그인 없는 백운호 무료 완곡과 오늘의 큰글씨 꽃카드는 설명란 ①번 무료 사랑방에서 바로 여실 수 있습니다.",
            "semantic_asset_tags": sem_tags,
            "forbidden_in_graphic": (),
            "forbidden_in_comment": (),
        }

    cfg = bundles.get(fam) or bundles["tom_sequence_crash_buffer"]
    return {
        "topic_id": str(topic_id or ""),
        "division": div_u,
        "topic_family": fam,
        "song_title": "",
        "focus_metric": dict(cfg["focus_metric"]),
        "comment_question": str(cfg["comment_question"]),
        "free_cta_pointer": str(cfg["free_cta_pointer"]),
        "semantic_asset_tags": [],
        "forbidden_in_graphic": tuple(cfg.get("forbidden_in_graphic") or ()),
        "forbidden_in_comment": tuple(cfg.get("forbidden_in_comment") or ()),
    }


def extract_hero_semantic_asset_tags(story_text: str) -> List[str]:
    """Extracts semantic scene tags from HERO story/lyrics for background clip alignment."""
    raw = str(story_text or "")
    tags: List[str] = []
    for bucket, ko_kws, clip_kws in HERO_SEMANTIC_TAG_RULES:
        if any(kw in raw for kw in ko_kws):
            tags.append(bucket)
            tags.extend(clip_kws)
    return list(dict.fromkeys(tags))


def score_clip_semantic_match(clip: Dict[str, Any], semantic_tags: Sequence[str]) -> int:
    """Returns higher positive score when Flow clip metadata matches story semantic tags."""
    if not semantic_tags:
        return 0
    blob = " ".join(
        str(clip.get(k) or "")
        for k in ("clip_id", "theme_tag", "prompt", "scene", "label", "r2_key")
    ).lower()
    return sum(1 for t in semantic_tags if str(t).lower() in blob)


def build_post_publish_short_first_comment(
    div: str,
    topic_id: str,
    title: str,
    body: str = "",
    song_title: str = "",
) -> str:
    """Builds a URL-free, topic_id-matched interactive 1/2 Short first comment (zero spam URLs!)."""
    bundle = build_atomic_topic_bundle(div, topic_id, title, body=body, song_title=song_title)
    return f"{bundle['comment_question']}\n{bundle['free_cta_pointer']}"


def validate_atomic_topic_bundle(
    div: str,
    topic_id: str,
    title: str,
    focus_metric: Dict[str, Any],
    desc: str,
    comment_question: str,
    song_title: str = "",
) -> Tuple[bool, List[str]]:
    """
    Fail-Closed cross-slot validator enforcing Single `topic_id` lock + HERO dynamic `{song_title}` + 2-link limit.
    """
    div_u = str(div or "").upper().strip()
    bundle = build_atomic_topic_bundle(div_u, topic_id, title, body=desc, song_title=song_title)
    errs: List[str] = []

    g_blob = f"{focus_metric.get('hero_metric', '')} {focus_metric.get('sub_label', '')} {focus_metric.get('context_line', '')}".lower()
    c_blob = f"{comment_question}\n{desc}".lower()

    for bad_g in bundle.get("forbidden_in_graphic", ()):
        if bad_g in g_blob:
            errs.append(f"TOPIC_GRAPHIC_MISMATCH({bundle['topic_family']}<-{bad_g})")
    for bad_c in bundle.get("forbidden_in_comment", ()):
        if bad_c in c_blob:
            errs.append(f"TOPIC_COMMENT_MISMATCH({bundle['topic_family']}<-{bad_c})")

    if div_u == "HERO":
        expected_song = str(bundle.get("song_title") or "").strip()
        if expected_song and expected_song != "어머니의 봄날" and "어머니의 봄날" in desc:
            errs.append(f"HERO_HARDCODED_WRONG_SONG_TITLE(expected={expected_song},found=어머니의 봄날)")
        if expected_song and expected_song not in desc:
            errs.append(f"HERO_MISSING_DYNAMIC_SONG_TITLE({expected_song})")
        urls = re.findall(r"https?://\S+", desc)
        if len(urls) > 2:
            errs.append(f"HERO_TOO_MANY_LINKS(count={len(urls)}>2)")

    return len(errs) == 0, errs
