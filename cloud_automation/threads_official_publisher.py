#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/threads_official_publisher.py
================================================================================
Dream Company — Official Meta Threads API (`https://graph.threads.net/v1.0`)
Auto-Publisher & 60-Day Long-Lived Token Refresher (KFK @kids_fit1 First Launch
+ Multi-Account TOM/KFG/GBA/HERO Architecture)

Safety & Policy Architecture (Fail-Closed):
1. Own-Account Publishing ONLY:
   - Strictly executes `POST /{user_id}/threads` -> poll `GET /{creation_id}`
     -> `POST /{user_id}/threads_publish`.
   - ZERO third-party post search, ZERO external commenting, ZERO follow/like bots.
   - Optional self-reply (`reply_to_id`) is hard-locked to our own newly published
     `post_id` ONLY and gated behind `THREADS_ENABLE_FIRST_REPLY_LINK=true`.
2. Secrets-Missing Graceful Standby (`exit 0` Guarantee):
   - When `THREADS_ACCESS_TOKEN_{DIV}` / `THREADS_USER_ID_{DIV}` (or fallback
     for KFK) are unset or placeholder values, validates compliance/dedup in
     dry-run mode and exits `0` with `SKIP_SECRETS_NOT_CONFIGURED` (zero CI noise).
3. Strict Compliance & Anti-Spam Gates:
   - KFK Hard Gate: zero medical/fear banned terms (`진단`, `치료`, `처방`,
     `골든타임`, `저신장증`, `성장장애`, `질환`, `성장판 잠김`, `119cm`, `성조숙증`),
     zero commercial/affiliate terms/domains (`최저가`, `특가`, `할인율`, `쿠팡`,
     `네이버페이`, `아이허브`, `lemonsqueezy`), zero `#70` paid prices (`9,900원`,
     `19,900원`, `39,000원`, `25,000원` / `\\d+원`), mandatory `질병관리청` + `비의료`.
   - 14-day duplicate block (by `post_id` AND normalized text SHA-256).
   - 8-hour same-account minimum interval & max 2 live posts/day/account.
   - 12-hour cooldown on `OAuthException` / HTTP 401/403/429 (zero retry storm).
4. 60-Day Long-Lived Token Auto-Refresh (`th_refresh_token`):
   - `GET https://graph.threads.net/refresh_access_token?grant_type=th_refresh_token`
   - Strict token masking (`mask_secret`) across stdout, stderr, errors, and ledger.
   - Paid LLM API `$0`, live main web `0B` untouched.
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER_PATH = ROOT / "data" / "threads_publish_ledger.json"

THREADS_API_BASE = "https://graph.threads.net/v1.0"
THREADS_REFRESH_URL = "https://graph.threads.net/refresh_access_token"

THREADS_MAX_CHARS = 500
DEDUP_WINDOW_DAYS = 14
SAME_ACCOUNT_MIN_GAP_HOURS = 8.0
MAX_POSTS_PER_DAY_PER_ACCOUNT = 2
OAUTH_COOLDOWN_HOURS = 12.0
TOKEN_REFRESH_INTERVAL_DAYS = 40
CONTAINER_POLL_ATTEMPTS = 12
CONTAINER_POLL_INTERVAL_SEC = 3.0
PUBLISH_MEDIA_NOT_FOUND_RETRY_DELAYS_SEC: Tuple[float, ...] = (5.0, 10.0, 15.0)
SELF_REPLY_DELAY_SEC = 3.0

DIV_ORDER: Tuple[str, ...] = ("KFK", "TOM", "KFG", "GBA", "HERO")

DIV_OFFICIAL_CONFIG: Dict[str, Dict[str, str]] = {
    "KFK": {
        "handle": "@kids_fit1",
        "domain": "kidsfit.co.kr",
        "go_url": "https://kidsfit.co.kr/go/threads",
        "tools_url": "https://kidsfit.co.kr/tools/",
        "lang": "ko",
    },
    "TOM": {
        "handle": "@truthofmarket",
        "domain": "truthofmarket.com",
        "go_url": "https://truthofmarket.com/go/threads",
        "tools_url": "https://truthofmarket.com/tools/",
        "lang": "en",
    },
    "KFG": {
        "handle": "@kisfitglobal",
        "domain": "kisfitglobal.com",
        "go_url": "https://kisfitglobal.com/go/threads",
        "tools_url": "https://kisfitglobal.com/tools/",
        "lang": "en",
    },
    "GBA": {
        "handle": "@getbreakai",
        "domain": "getbreakai.com",
        "go_url": "https://getbreakai.com/go/threads",
        "tools_url": "https://getbreakai.com/jp/tools/",
        "lang": "ja",
    },
    "HERO": {
        "handle": "@paradise_hero1",
        "domain": "paradise-hero.com",
        "go_url": "https://paradise-hero.com/go/threads",
        "tools_url": "https://paradise-hero.com/tools/",
        "lang": "ko",
    },
}

HANGUL_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
KRW_PRICE_RE = re.compile(r"\d[\d,]*\s*원")
USD_PRICE_RE = re.compile(r"\$\s*(?:8\.99|9|12(?:\.99)?|19\.99|29|49(?:\.00)?|199)\b")
JPY_PRICE_RE = re.compile(r"(?:¥|￥)\s*(?:1,?480|1,?980|4,?400|29,?800)\b|(?:1,?480|1,?980|4,?400|29,?800)\s*円")
URL_RE = re.compile(r"https?://[^\s\)\]\>\"']+", flags=re.IGNORECASE)
TOKEN_CHAR_RE = re.compile(r"^[A-Za-z0-9._|\-]+$")
USER_ID_RE = re.compile(r"^\d{5,30}$")

DUMMY_MARKERS: Tuple[str, ...] = (
    "dummy",
    "your_",
    "placeholder",
    "replace_me",
    "changeme",
    "paste_",
    "todo",
    "test_token",
    "xxx",
    "none",
    "null",
    "undefined",
)

# Fail-Closed KFK Hard Guardrails
KFK_BANNED_MEDICAL_TERMS: Tuple[str, ...] = (
    "진단",
    "치료",
    "처방",
    "골든타임",
    "저신장증",
    "성장장애",
    "질환",
    "성장판 잠김",
    "119cm",
    "성조숙증",
    "완치",
    "특효",
    "의약품",
)

KFK_BANNED_COMMERCIAL_AFFILIATE_TERMS: Tuple[str, ...] = (
    "최저가",
    "특가",
    "할인율",
    "폭탄세일",
    "쿠팡",
    "coupang.com",
    "coupa.ng",
    "네이버페이",
    "cshop.naver.com",
    "naver.me",
    "링크프라이스",
    "linkprice",
    "아이허브",
    "iherb",
    "파트너스",
    "제휴",
    "lemonsqueezy",
    "레몬스퀴지",
    "amzn.to",
    "amazon.com",
)

KFK_BANNED_PRICE_LITERALS: Tuple[str, ...] = (
    "9,900",
    "19,900",
    "25,000",
    "29,000",
    "39,000",
    "9900원",
    "19900원",
    "25000원",
    "29000원",
    "39000원",
)

GBA_BANNED_TERMS: Tuple[str, ...] = (
    "t.me",
    "telegram",
    "最適",
    "おすすめ",
    "推奨",
    "恐怖指数",
    "【警告】",
)

HERO_BANNED_TERMS: Tuple[str, ...] = (
    "황영웅",
    "임영웅",
    "영탁",
    "이찬원",
    "송가인",
    "면역력",
    "혈압",
    "혈당",
    "당뇨",
    "관절염",
    "치매",
    "항암",
    "치료",
    "예방",
    "효능",
    "개선",
    "완치",
    "특효",
    "기침",
)


class ThreadsComplianceError(ValueError):
    """Raised when a Threads post or reply violates Fail-Closed brand/policy guardrails."""


class ThreadsPolicyError(PermissionError):
    """Raised when a call attempts an unauthorized outbound action (e.g., third-party reply)."""


# ---------------------------------------------------------------------------
# Evergreen & Parent-Story Hook Pools (KFK 1st Launch: 20 unique items >= 14d*1~2/d)
# ---------------------------------------------------------------------------
EVERGREEN_THREADS_POOLS: Dict[str, List[Dict[str, Any]]] = {
    "KFK": [
        {
            "post_id": "kfk_th_01_desk_3cm_story",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "초3 아이 책상 높이를 3cm 올려주다가 문득 멈췄습니다.\n\n"
                "작년보다 훌쩍 큰 것 같아도 반 친구들과 비교하면 늘 마음이 조급해지죠.\n"
                "그럴 땐 '누구보다 크다' 대신 질병관리청 2017 기준 우리 아이 개월 수 백분위와 최근 1년 성장속도부터 차분히 적어두면 마음이 한결 편해집니다.\n\n"
                "우리 집 아이는 지난 1년 몇 cm 자랐나요?\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "1분 무료 예상키·개월 수 백분위 참고 계산기 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_02_jan_vs_dec_11mo",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "같은 초등 2학년이라도 1월생과 12월생은 무려 11개월 차이입니다.\n\n"
                "키 순서표 맨 앞줄에 섰다고 걱정할 일이 아니라, 같은 '학년'이 아닌 정확한 '개월 수' 백분위로 봐야 진짜 위치가 보입니다.\n"
                "단순 반 평균 비교에 흔들리지 말고 질병관리청 2017 도표에서 개월 수 기준선부터 확인해 보세요.\n\n"
                "아이 생일이 상반기인가요, 하반기인가요?\n"
                "(질병관리청 2017 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "1월생 vs 12월생 개월 수 백분위 무료 확인 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_03_parent_formula_gap",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "\"아빠 키 + 엄마 키 ÷ 2\" 공식으로 나온 숫자만 보고 미리 포기하거나 안심하는 집이 참 많습니다.\n\n"
                "사실 유전 중간키 공식은 원래 ±8.5cm 폭을 갖습니다. 같은 부모라도 최종 키가 17cm 가까이 벌어질 수 있다는 뜻이죠.\n"
                "숫자 하나보다 6개월마다 백분위 곡선이 유지되는지 살피는 쪽이 훨씬 현실적입니다.\n\n"
                "질병관리청 2017 기준 비의료 교육 메모"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "부모 키 오차범위 ±8.5cm & 무료 백분위 체크 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_04_bone_age_2yr_gap",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "지금 키가 똑같이 135cm인 초등 아이 둘이 있습니다.\n\n"
                "한 아이는 뼈나이가 또래와 비슷하고, 다른 아이는 1~2년 앞서 있다면 앞으로 남는 성장 기간이 달라집니다.\n"
                "그래서 '현재 키'만 보면 착시가 생기기 쉽습니다. 병원 상담 전에도 최근 1년 성장폭과 생활 기록을 1장에 정리해 가면 훨씬 명확하게 질문할 수 있어요.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "뼈나이 시차 이해 & 소아과 방문 전 무료 체크리스트 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_05_annual_4cm_velocity",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "아이 키 기록할 때 가장 많이 놓치는 숫자가 '연간 성장속도(cm/년)'입니다.\n\n"
                "초등 저학년 평균이 1년에 약 5~6cm 안팎인데, 두 번 연속 1년 성장폭이 4cm 아래로 꺾였다면 곡선 흐름을 꼭 한 번 돌아볼 시점입니다.\n"
                "거창한 기록장이 아니어도 냉장고 달력에 분기별 키 4줄만 적어두면 추세가 바로 눈에 들어옵니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "연간 성장속도(cm/년) 무료 확인 도구 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_06_10pm_tablet_sleep",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "밤 10시, 아이 방문 틈으로 새어 나오던 태블릿 불빛을 끄는 데만 한 달이 걸렸습니다.\n\n"
                "비싼 무언가를 챙겨주기 전에 가장 먼저 바꿀 수 있는 건 '매일 같은 시각 소등'이더라고요.\n"
                "거실 충전 존을 만들어 밤 9시 30분에 기기를 같이 올려두니, 잔소리가 줄고 아침 기상 표정부터 달라졌습니다.\n\n"
                "우리 집 초등 아이는 보통 몇 시에 불 끄고 잠드나요?\n"
                "(질병관리청 2017 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "수면 루틴·예상키 무료 체크 도구 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_07_morning_protein_table",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "등교 전 바쁜 아침, 시리얼 한 그릇 대신 삶은 달걀 1개와 두부·우유 한 잔을 더한 지 3개월.\n\n"
                "거창한 보충제 광고보다 결국 매일 먹는 집밥 단백질과 규칙적인 3끼가 아이 컨디션의 기본이 됩니다.\n"
                "완벽한 식단표보다 '아침 단백질 1가지 고정'이 바쁜 맞벌이 집에선 훨씬 오래 갑니다.\n\n"
                "오늘 아이 아침 반찬은 뭐였나요?\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "상업성 광고 0건 · 무료 성장 백분위 확인 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_08_shoe_size_signal",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "새 학기 운동화를 산 지 4개월 만에 발가락이 닿는다고 하면, 키를 한 번 재볼 타이밍입니다.\n\n"
                "초등 아이들은 키보다 발 크기와 바지 기장이 먼저 티를 내는 경우가 많거든요.\n"
                "벽면에 연필로 날짜와 키를 적어두는 소소한 습관이 나중에 소아과 상담 때 가장 든든한 자료가 됩니다.\n\n"
                "질병관리청 2017 공개 성장도표 기준 비의료 메모"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "우리 아이 백분위 추세 무료 기록 참고 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_09_jump_rope_15min",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "학원 끝나고 저녁 먹기 전 딱 15분, 아파트 단지에서 아이와 줄넘기 300개만 같이 뛰었습니다.\n\n"
                "무리한 운동 계획은 3일 만에 흐지부지되지만, 부모가 옆에서 숫자만 세어줘도 아이는 신나서 매일 나옵니다.\n"
                "하체 자극 운동 15분 뒤엔 저녁 밥도 잘 먹고 밤잠도 훨씬 빨리 들더라고요.\n\n"
                "아이와 함께하는 짧은 일상 운동 있으신가요?\n"
                "(질병관리청 2017 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "무료 1분 개월 수 성장 백분위 확인 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_10_clinic_prep_3notes",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "소아청소년과 상담실에 들어가면 막상 물어보려던 질문의 절반을 까먹고 나오기 쉽습니다.\n\n"
                "방문 전 메모장에 딱 3가지만 적어 가세요.\n"
                "1) 최근 1년 분기별 키·체중 4개\n"
                "2) 부모 키와 부모의 성장 시기 기억\n"
                "3) 최근 3개월 수면 시각과 식사 패턴\n\n"
                "기록이 있으면 5분 상담이 훨씬 알차집니다.\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "방문 전 무료 백분위·예상키 정리 도구 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_11_percentile_not_grade",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "성장 백분위 '35%'라는 숫자를 보고 성적표처럼 속상해하는 부모님들이 의외로 많습니다.\n\n"
                "백분위는 시험 등수가 아니라 같은 개월 수 100명 중 위치 분포를 뜻할 뿐입니다.\n"
                "35%라도 매년 35% 안팎 곡선을 일정하게 타고 올라간다면 안정적인 흐름으로 읽습니다. 한 번의 숫자보다 2~3회 추세선이 핵심입니다.\n\n"
                "(질병관리청 2017 기준 비의료 교육 메모)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "우리 아이 백분위 추세 무료 확인 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_12_morning_vs_evening_height",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "집에서 아이 키를 쟀는데 지난달보다 오히려 0.8cm 줄어 깜짝 놀란 적 있으신가요?\n\n"
                "사람 척추 디스크는 하루 중 중력을 받아 아침 기상 직후와 밤 취침 전 키가 1cm 안팎 차이 날 수 있습니다.\n"
                "집에서 성장속도를 정확히 비교하려면 늘 '아침 같은 시각·같은 벽면·맨발' 조건으로 재야 오차가 줄어듭니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "집에서 정확히 재는 법 & 무료 예상키 확인 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_13_weekend_sleep_debt",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "평일에 밤 11시에 재우고 주말에 낮 11시까지 몰아 재우면 수면 시간이 보충될까요?\n\n"
                "생체 리듬이 2시간 이상 밀리면 월요일 아침 집중력과 식욕까지 함께 무너지기 쉽습니다.\n"
                "주말에도 평일 기상 시각에서 1시간 이상 벗어나지 않게 잡아주는 편이 아이 컨디션 유지에 훨씬 유리합니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "무료 성장 백분위·생활 점검표 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_14_weight_before_height",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "초등 고학년을 앞두고 아이 체중이 갑자기 확 늘 때, 키 기록도 꼭 같이 체크해 두세요.\n\n"
                "체중 백분위가 키 백분위보다 가파르게 앞서 올라가면 사춘기 변화 시점을 유심히 관찰할 필요가 생깁니다.\n"
                "키와 체중을 같은 날짜에 나란히 적어두기만 해도 변화의 타이밍을 놓치지 않습니다.\n\n"
                "(질병관리청 2017 공개 성장도표 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "키·체중 개월 수 백분위 동시 확인 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_15_late_bloomer_dad",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "\"아빠도 중학교 때 확 컸으니 괜찮아\"라는 말, 반은 맞고 반은 확인이 필요합니다.\n\n"
                "가족의 늦성장 패턴이 실제로 유전되는 경우도 많지만, 세대가 바뀌며 영양·수면 환경도 달라졌기 때문입니다.\n"
                "막연한 기대나 막연한 불안 대신, 6개월 단위 연간 성장속도 숫자로 확인해 두면 마음이 훨씬 든든해집니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "부모 키 기반 참고 예상키·백분위 무료 체크 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_16_vacation_growth_spurt",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "학기 중보다 방학 두 달 사이에 아이가 유독 쑥 크는 집이 많습니다.\n\n"
                "이유는 생각보다 단순합니다. 학원 이동 피로가 줄고, 수면 시간이 40~60분 늘며, 햇볕 쬐는 낮 활동이 늘어나기 때문이죠.\n"
                "이번 방학 시작일과 개학 전날, 딱 두 번만 키를 재서 비교해 보시면 생활 리듬의 힘을 체감하게 됩니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "방학 전후 성장속도 무료 계산 참고 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_17_sugar_snack_swap",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "하교 후 달콤한 음료와 과자를 배불리 먹으면 정작 저녁 단백질 반찬에 숟가락이 안 갑니다.\n\n"
                "간식을 아예 끊으려다 싸우기보다, 냉장고 눈높이 칸에 치즈·삶은 달걀·방울토마토·그릭요거트를 먼저 꺼내 두세요.\n"
                "배고픈 하교 직후 손이 가는 첫 간식만 바뀌어도 하루 식단 균형이 확 달라집니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "영양제 광고 0건 · 무료 백분위 계산기 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_18_backpack_posture",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "아이 키 잴 때 어깨가 굽어 있거나 턱이 앞으로 빠지면 1~1.5cm가 쉽게 숨어버립니다.\n\n"
                "초등학생 책가방 무게가 체중의 10~15%를 넘지 않게 매일 안 쓰는 문제집만 빼주어도 걸음걸이와 자세가 달라집니다.\n"
                "오늘 저녁엔 가방 정리 2분과 벽 대고 바른 자세 스트레칭 1분만 같이 해보세요.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "우리 아이 개월 수 백분위 무료 확인 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_19_sibling_comparison_trap",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "첫째와 둘째는 같은 식탁에서 같은 밥을 먹는데도 성장 곡선이 완전히 다르게 그려집니다.\n\n"
                "\"형은 이맘때 더 컸는데\"라는 한마디가 아이에겐 큰 부담이 되고, 부모에겐 불필요한 비교 스트레스가 됩니다.\n"
                "형제 비교 대신 각 아이의 개월 수 백분위 기록표를 따로 한 장씩 두는 것만으로 마음이 가벼워집니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "형제자매 개별 백분위 무료 비교 참고 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
        {
            "post_id": "kfk_th_20_quarterly_record_calm",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "아이 키 걱정은 대부분 '감이 안 잡힐 때' 가장 커집니다.\n\n"
                "매달 불안하게 인터넷 글만 검색하기보다, 3·6·9·12월 첫째 주 토요일 아침에 키·체중을 적고 질병관리청 2017 백분위 위치만 점 찍어 두세요.\n"
                "추세가 눈에 보이면 헛된 걱정은 줄고, 소아과 상담이 필요한 순간도 차분히 판단할 수 있습니다.\n\n"
                "(질병관리청 2017 기준 비의료 참고)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "3분 만에 정리하는 무료 예상키·백분위 도구 (질병관리청 2017 비의료) -> https://kidsfit.co.kr/go/threads",
        },
    ],
    # Multi-account starter pools (active once respective Secrets are configured)
    "TOM": [
        {
            "post_id": "tom_th_01_sequence_risk_buffer",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "Retiring into a -30% equity drawdown hurts twice as much when every grocery bill forces you to sell shares at the bottom.\n\n"
                "Keeping 18-24 months of core spending in short T-Bills separates your monthly paycheck from daily market swings.\n\n"
                "How many months of cash buffer let you sleep through a correction — 12 or 24?\n"
                "(Educational data study, not financial advice.)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "Free 30s SMH x XLV Retirement Stress Test (not financial advice): https://truthofmarket.com/go/threads",
        },
        {
            "post_id": "tom_th_02_smh_xlv_balance",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "Chasing 100% high-beta tech feels great in bull runs until a 50% peak-to-trough drop tests your nerves in retirement.\n\n"
                "Pairing growth exposure with defensive healthcare (XLV) and a short-duration cash sleeve is built for staying invested, not guessing headlines.\n\n"
                "(Historical 2000-2025 educational study, not financial advice.)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "Free 30s SMH x XLV Portfolio Stress Test (not financial advice): https://truthofmarket.com/go/threads",
        },
    ],
    "KFG": [
        {
            "post_id": "kfg_th_01_cdc_midparental_gap",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "The classic (Dad + Mom +/- 5 in) / 2 height estimate has a wide +/-3.3 inch natural spread.\n\n"
                "Before stressing over a single height number, tracking exact age-in-months US CDC 2000 percentiles and annual growth velocity gives parents far clearer context.\n\n"
                "What questions do you bring to your child's annual checkup?\n"
                "(US CDC 2000 educational guide, not medical advice.)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "Free 30s US CDC Percentile & Growth Velocity Check (not medical advice): https://kisfitglobal.com/go/threads",
        },
        {
            "post_id": "kfg_th_02_jan_dec_classroom",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "Two kids in the exact same 3rd-grade classroom can be 11 months apart in age.\n\n"
                "Comparing by grade level creates needless worry — plotting exact age-in-months on the US CDC 2000 chart shows whether your child is tracking steadily along their own curve.\n\n"
                "(US CDC 2000 educational resource, not medical advice.)"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "Free US CDC Age-in-Months Growth Chart Check (not medical advice): https://kisfitglobal.com/go/threads",
        },
    ],
    "GBA": [
        {
            "post_id": "gba_th_01_nisa_crash_order",
            "slot": "morning",
            "media_type": "TEXT",
            "text": (
                "新NISAで資産を育てた後、本当に差がつくのは「暴落した年に何から取り崩すか」です。\n\n"
                "生活費の24ヶ月分を個人向け国債や安全資金で分けておくと、急落時に株を底値で売らずに済みます。\n\n"
                "老後の安全クッション、12ヶ月派ですか？24ヶ月派ですか？\n"
                "※過去公開データに基づく教育用統計であり、投資助言ではありません。"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "無料30秒・新NISA安全クッション試算ツール（投資助言ではありません）: https://getbreakai.com/go/threads",
        },
        {
            "post_id": "gba_th_02_smh_xlv_defense",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "成長株100%は上昇相場で心強い反面、取り崩し期の大きな下落では心理的な負担が一気に増えます。\n\n"
                "成長セクターとディフェンシブ資産・安全資金を組み合わせ、下落時の回復年数を事前に知っておくことが継続の鍵です。\n\n"
                "※過去公開データに基づく教育用統計であり、投資助言ではありません。"
            ),
            "link_path": "/go/threads",
            "first_reply_text": "無料30秒・老後キャッシュフロー試算（投資助言ではありません）: https://getbreakai.com/go/threads",
        },
    ],
    "HERO": [
        {
            "post_id": "hero_th_01_friday_radio_lounge",
            "slot": "evening",
            "media_type": "TEXT",
            "text": (
                "오늘 하루도 고생 많으셨습니다. 매주 금요일 저녁 6시, 백운호의 사랑방 사연 라디오가 열립니다.\n\n"
                "회원가입 없이 큰글씨로 어머님 사연과 무료 완곡 노래, 매일 아침 카톡 안부 꽃카드를 편하게 만나보실 수 있습니다.\n\n"
                "AI 가상 트로트 가수 백운호 창작 라디오\n"
                "※ 네이버 크리에이터샵·쿠팡 파트너스 활동의 일환으로 이에 따른 일정액의 수수료를 제공받습니다."
            ),
            "link_path": "/go/threads",
            "first_reply_text": "백운호의 사랑방 무료 완곡·아침 꽃카드 바로가기: https://paradise-hero.com/go/threads",
        },
    ],
}


# ---------------------------------------------------------------------------
# Secret Sanitization & Masking (Zero-Leak Guarantee)
# ---------------------------------------------------------------------------
def mask_secret(value: str) -> str:
    s = str(value or "").strip()
    if not s:
        return "<EMPTY>"
    if len(s) <= 8:
        return "***"
    return f"{s[:4]}...{s[-4:]}(len={len(s)})"


def redact_secrets_in_text(text: str, secrets_to_hide: Sequence[str] = ()) -> str:
    out = str(text or "")
    for sec in secrets_to_hide:
        s = str(sec or "").strip()
        if s and len(s) >= 8:
            out = out.replace(s, mask_secret(s))
            out = out.replace(urllib.parse.quote(s, safe=""), mask_secret(s))
    out = re.sub(r"(access_token=)[^&\s\"']+", r"\1***REDACTED***", out, flags=re.IGNORECASE)
    return out


def sanitize_threads_token(raw: str) -> Dict[str, Any]:
    s = str(raw or "")
    had_ws = (s != s.strip()) or ("\n" in s) or ("\r" in s) or ("\t" in s)
    cleaned = s.strip().strip('"').strip("'").replace("\r", "").replace("\n", "").strip()
    if not cleaned:
        return {"ok": False, "token": "", "reason": "missing_or_empty", "had_whitespace": had_ws}
    low = cleaned.lower()
    if any(m in low for m in DUMMY_MARKERS):
        return {"ok": False, "token": "", "reason": "dummy_placeholder", "had_whitespace": had_ws}
    if len(cleaned) < 20 or not TOKEN_CHAR_RE.match(cleaned):
        return {"ok": False, "token": "", "reason": f"malformed_token(len={len(cleaned)})", "had_whitespace": had_ws}
    return {"ok": True, "token": cleaned, "reason": "valid", "had_whitespace": had_ws}


def sanitize_threads_user_id(raw: str) -> Dict[str, Any]:
    cleaned = str(raw or "").strip().strip('"').strip("'").replace("\r", "").replace("\n", "").strip()
    if not cleaned:
        return {"ok": False, "user_id": "", "reason": "missing_or_empty"}
    low = cleaned.lower()
    if any(m in low for m in DUMMY_MARKERS):
        return {"ok": False, "user_id": "", "reason": "dummy_placeholder"}
    if not USER_ID_RE.match(cleaned):
        return {"ok": False, "user_id": "", "reason": f"malformed_user_id({mask_secret(cleaned)})"}
    return {"ok": True, "user_id": cleaned, "reason": "valid"}


def resolve_threads_credentials(div: str, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Resolves credentials strictly per division:
      1) Primary: `THREADS_ACCESS_TOKEN_{DIV}` + `THREADS_USER_ID_{DIV}`
      2) Legacy alias: `THREADS_{DIV}_ACCESS_TOKEN` + `THREADS_{DIV}_USER_ID`
      3) Single-account fallback (`THREADS_ACCESS_TOKEN` + `THREADS_USER_ID`):
         ONLY allowed for `THREADS_FALLBACK_DIVISION` (default `KFK`) so other
         divisions can NEVER accidentally publish to `@kids_fit1`.
    """
    e = env if env is not None else os.environ
    div_u = div.strip().upper()
    fallback_div = (e.get("THREADS_FALLBACK_DIVISION") or "KFK").strip().upper()

    tok_candidates: List[Tuple[str, str]] = [
        (f"THREADS_ACCESS_TOKEN_{div_u}", e.get(f"THREADS_ACCESS_TOKEN_{div_u}", "")),
        (f"THREADS_{div_u}_ACCESS_TOKEN", e.get(f"THREADS_{div_u}_ACCESS_TOKEN", "")),
    ]
    uid_candidates: List[Tuple[str, str]] = [
        (f"THREADS_USER_ID_{div_u}", e.get(f"THREADS_USER_ID_{div_u}", "")),
        (f"THREADS_{div_u}_USER_ID", e.get(f"THREADS_{div_u}_USER_ID", "")),
    ]
    if div_u == fallback_div:
        tok_candidates.append(("THREADS_ACCESS_TOKEN", e.get("THREADS_ACCESS_TOKEN", "")))
        uid_candidates.append(("THREADS_USER_ID", e.get("THREADS_USER_ID", "")))

    chosen_tok_key, chosen_tok_raw = "", ""
    for k, v in tok_candidates:
        if str(v or "").strip():
            chosen_tok_key, chosen_tok_raw = k, v
            break

    chosen_uid_key, chosen_uid_raw = "", ""
    for k, v in uid_candidates:
        if str(v or "").strip():
            chosen_uid_key, chosen_uid_raw = k, v
            break

    tok_info = sanitize_threads_token(chosen_tok_raw)
    uid_info = sanitize_threads_user_id(chosen_uid_raw)
    configured = bool(tok_info["ok"] and uid_info["ok"])

    return {
        "division": div_u,
        "configured": configured,
        "token": tok_info["token"],
        "token_source": chosen_tok_key or f"THREADS_ACCESS_TOKEN_{div_u}",
        "token_masked": mask_secret(tok_info["token"]),
        "token_reason": tok_info["reason"],
        "user_id": uid_info["user_id"],
        "user_id_source": chosen_uid_key or f"THREADS_USER_ID_{div_u}",
        "user_id_reason": uid_info["reason"],
        "required_secrets": [f"THREADS_ACCESS_TOKEN_{div_u}", f"THREADS_USER_ID_{div_u}"],
    }


# ---------------------------------------------------------------------------
# Fail-Closed Compliance Validation
# ---------------------------------------------------------------------------
def normalize_body_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", (text or "").strip().lower())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def build_target_link(div: str, item: Dict[str, Any], use_utm_fallback: bool = False) -> str:
    cfg = DIV_OFFICIAL_CONFIG[div.upper()]
    if use_utm_fallback:
        base = cfg["tools_url"]
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}utm_source=threads&utm_medium=social&utm_content={urllib.parse.quote(item['post_id'])}"
    path = str(item.get("link_path") or "/go/threads").strip()
    if path.startswith("https://"):
        return path
    return f"https://{cfg['domain']}{path if path.startswith('/') else '/' + path}"


def validate_url_allowed(div: str, url: str) -> None:
    if not url:
        return
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    expected = DIV_OFFICIAL_CONFIG[div.upper()]["domain"].lower()
    if parsed.scheme != "https":
        raise ThreadsComplianceError(f"[{div}] Only https:// URLs are allowed (got '{url}')")
    if host != expected and not host.endswith("." + expected):
        raise ThreadsComplianceError(f"[{div}] External/unauthorized domain blocked: '{host}' (expected '{expected}')")


def validate_threads_post_compliance(
    div: str,
    text: str,
    *,
    link_attachment: str = "",
    first_reply_text: str = "",
    media_type: str = "TEXT",
    image_url: str = "",
) -> None:
    """Fail-Closed compliance gate across all 5 divisions (extra strict on KFK)."""
    u = div.strip().upper()
    if u not in DIV_OFFICIAL_CONFIG:
        raise ThreadsComplianceError(f"Unknown division: {u}")

    mtype = media_type.strip().upper()
    if mtype not in ("TEXT", "IMAGE"):
        raise ThreadsComplianceError(f"[{u}] Unsupported media_type '{mtype}' (allowed: TEXT, IMAGE)")
    if mtype == "IMAGE":
        if not image_url or not image_url.startswith("https://"):
            raise ThreadsComplianceError(f"[{u}] IMAGE post requires valid https:// image_url")
        if link_attachment:
            raise ThreadsComplianceError(
                f"[{u}] Meta Threads API allows link_attachment ONLY on TEXT posts (not IMAGE)"
            )

    clean_text = (text or "").strip()
    if not (10 <= len(clean_text) <= THREADS_MAX_CHARS):
        raise ThreadsComplianceError(
            f"[{u}] Main text length {len(clean_text)} out of Threads range (10..{THREADS_MAX_CHARS})"
        )

    clean_reply = (first_reply_text or "").strip()
    if clean_reply and len(clean_reply) > THREADS_MAX_CHARS:
        raise ThreadsComplianceError(
            f"[{u}] First reply length {len(clean_reply)} exceeds {THREADS_MAX_CHARS}"
        )

    if link_attachment:
        validate_url_allowed(u, link_attachment)

    combined = f"{clean_text}\n{clean_reply}"
    combined_low = combined.lower()

    # Validate every inline URL points strictly to this division's official domain
    for found_url in URL_RE.findall(combined):
        validate_url_allowed(u, found_url.rstrip(".,;:!)"))

    if u == "KFK":
        for bad in KFK_BANNED_MEDICAL_TERMS:
            if bad in combined:
                raise ThreadsComplianceError(f"[KFK] Medical/fear banned term detected: '{bad}'")
        for bad in KFK_BANNED_COMMERCIAL_AFFILIATE_TERMS:
            if bad.lower() in combined_low:
                raise ThreadsComplianceError(f"[KFK] Commercial/affiliate banned term detected: '{bad}'")
        for bad in KFK_BANNED_PRICE_LITERALS:
            if bad in combined:
                raise ThreadsComplianceError(f"[KFK] #70 paid price pre-exposure detected: '{bad}'")
        if KRW_PRICE_RE.search(combined):
            raise ThreadsComplianceError(f"[KFK] #70 KRW price pattern detected in SNS copy")
        if "질병관리청" not in clean_text or "비의료" not in clean_text:
            raise ThreadsComplianceError("[KFK] Main text must include both '질병관리청' and '비의료'")
    elif u == "TOM":
        if HANGUL_RE.search(combined):
            raise ThreadsComplianceError("[TOM] Hangul detected in English Threads post")
        if "not financial advice" not in clean_text.lower():
            raise ThreadsComplianceError("[TOM] Missing required 'not financial advice' disclaimer")
        if USD_PRICE_RE.search(combined):
            raise ThreadsComplianceError("[TOM] #70 paid price pre-exposure detected")
    elif u == "KFG":
        if HANGUL_RE.search(combined):
            raise ThreadsComplianceError("[KFG] Hangul detected in English Threads post")
        if "not medical advice" not in clean_text.lower():
            raise ThreadsComplianceError("[KFG] Missing required 'not medical advice' disclaimer")
        if USD_PRICE_RE.search(combined):
            raise ThreadsComplianceError("[KFG] #70 paid price pre-exposure detected")
    elif u == "GBA":
        if HANGUL_RE.search(combined):
            raise ThreadsComplianceError("[GBA] Hangul detected in Japanese Threads post")
        if "投資助言ではありません" not in clean_text:
            raise ThreadsComplianceError("[GBA] Missing required Japanese disclaimer '投資助言ではありません'")
        for bad in GBA_BANNED_TERMS:
            if bad.lower() in combined_low:
                raise ThreadsComplianceError(f"[GBA] Banned term detected: '{bad}'")
        if JPY_PRICE_RE.search(combined):
            raise ThreadsComplianceError("[GBA] #70 paid price pre-exposure detected")
    elif u == "HERO":
        if "AI 가상 트로트 가수 백운호" not in clean_text:
            raise ThreadsComplianceError("[HERO] Missing required 'AI 가상 트로트 가수 백운호' disclosure")
        if "수수료를 제공받습니다" not in clean_text:
            raise ThreadsComplianceError("[HERO] Missing FTC affiliate disclosure")
        for bad in HERO_BANNED_TERMS:
            if bad in combined:
                raise ThreadsComplianceError(f"[HERO] Banned real-singer/MFDS term detected: '{bad}'")


# ---------------------------------------------------------------------------
# Ledger & Rate-Limit / 14-Day Dedup Engine
# ---------------------------------------------------------------------------
def load_ledger(path: Path) -> Dict[str, Any]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("published", [])
                data.setdefault("oauth_errors", {})
                data.setdefault("token_refreshes", {})
                return data
        except Exception:
            pass
    return {
        "schema_version": "threads-official-ledger-v1",
        "published": [],
        "oauth_errors": {},
        "token_refreshes": {},
    }


def save_ledger(path: Path, ledger: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).isoformat()
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _parse_iso(ts: str) -> Optional[dt.datetime]:
    if not ts:
        return None
    try:
        parsed = dt.datetime.fromisoformat(ts)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=KST)
        return parsed
    except Exception:
        return None


def check_account_rate_limits(
    div: str,
    ledger: Dict[str, Any],
    now_kst: dt.datetime,
) -> Tuple[bool, str]:
    """
    Enforces:
      1) 12h cooldown after OAuthException / 401 / 403 / 429
      2) 8h minimum interval between live posts on the same account
      3) Max 2 live posts per calendar day (KST) on the same account
    """
    u = div.strip().upper()
    oauth_err = (ledger.get("oauth_errors") or {}).get(u)
    if isinstance(oauth_err, dict):
        err_ts = _parse_iso(str(oauth_err.get("timestamp_kst") or ""))
        if err_ts is not None:
            elapsed_h = (now_kst - err_ts).total_seconds() / 3600.0
            if 0 <= elapsed_h < OAUTH_COOLDOWN_HOURS:
                return False, f"SKIP_OAUTH_COOLDOWN({elapsed_h:.1f}h<{OAUTH_COOLDOWN_HOURS:.0f}h)"

    today_str = now_kst.strftime("%Y-%m-%d")
    div_posts = [
        p for p in (ledger.get("published") or [])
        if str(p.get("division") or "").upper() == u and p.get("status") == "PUBLISHED_LIVE"
    ]

    today_count = 0
    latest_ts: Optional[dt.datetime] = None
    for p in div_posts:
        pts = _parse_iso(str(p.get("published_at_kst") or ""))
        if pts is None:
            continue
        if pts.astimezone(KST).strftime("%Y-%m-%d") == today_str:
            today_count += 1
        if latest_ts is None or pts > latest_ts:
            latest_ts = pts

    if today_count >= MAX_POSTS_PER_DAY_PER_ACCOUNT:
        return False, f"SKIP_DAILY_CAP({today_count}/{MAX_POSTS_PER_DAY_PER_ACCOUNT})"

    if latest_ts is not None:
        gap_h = (now_kst - latest_ts).total_seconds() / 3600.0
        if 0 <= gap_h < SAME_ACCOUNT_MIN_GAP_HOURS:
            return False, f"SKIP_RATE_LIMIT_8H({gap_h:.1f}h<{SAME_ACCOUNT_MIN_GAP_HOURS:.0f}h)"

    return True, "OK"


def select_next_non_duplicate_post(
    div: str,
    ledger: Dict[str, Any],
    now_kst: dt.datetime,
    slot: str = "auto",
) -> Optional[Dict[str, Any]]:
    """
    Selects the next eligible evergreen post for `div` that has NOT been published
    within the last 14 days (checked by BOTH `post_id` and normalized text SHA-256).
    """
    u = div.strip().upper()
    pool = EVERGREEN_THREADS_POOLS.get(u) or []
    if not pool:
        return None

    cutoff = now_kst - dt.timedelta(days=DEDUP_WINDOW_DAYS)
    recent_ids = set()
    recent_hashes = set()
    for p in ledger.get("published") or []:
        if str(p.get("division") or "").upper() != u:
            continue
        if p.get("status") != "PUBLISHED_LIVE":
            continue
        pts = _parse_iso(str(p.get("published_at_kst") or ""))
        if pts is not None and pts >= cutoff:
            if p.get("post_id"):
                recent_ids.add(str(p["post_id"]))
            if p.get("body_sha256"):
                recent_hashes.add(str(p["body_sha256"]))

    target_slot = slot.strip().lower()
    if target_slot == "auto":
        target_slot = "morning" if now_kst.hour < 14 else "evening"

    # Rotate deterministically by day-of-year so posts cycle naturally
    doy = now_kst.timetuple().tm_yday
    rotated = pool[doy % len(pool):] + pool[: doy % len(pool)]

    # Prefer matching slot first, then fall back to any non-duplicate item in pool
    ordered_candidates = [it for it in rotated if it.get("slot") in (target_slot, "any")]
    ordered_candidates += [it for it in rotated if it not in ordered_candidates]

    for cand in ordered_candidates:
        cid = str(cand["post_id"])
        chash = normalize_body_hash(str(cand["text"]))
        if cid in recent_ids or chash in recent_hashes:
            continue
        return dict(cand)
    return None


# ---------------------------------------------------------------------------
# Official Meta Threads Graph API HTTP Layer (Own-Account ONLY)
# ---------------------------------------------------------------------------
HttpFunc = Callable[[str, str, Dict[str, Any], int], Tuple[int, Dict[str, Any]]]


def default_threads_http(
    method: str,
    url: str,
    params: Dict[str, Any],
    timeout: int = 30,
) -> Tuple[int, Dict[str, Any]]:
    """
    Executes strictly allowlisted `https://graph.threads.net/...` requests.
    Tokens are NEVER printed in exception traces.
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "graph.threads.net":
        raise ThreadsPolicyError(f"Blocked non-official Threads API host: {parsed.hostname}")

    method_up = method.strip().upper()
    tok = str(params.get("access_token") or "")
    encoded = urllib.parse.urlencode({k: str(v) for k, v in params.items()}, encoding="utf-8")
    req_url = url
    data_bytes: Optional[bytes] = None
    headers = {"User-Agent": "DreamCompanyThreadsOfficialPublisher/1.0"}

    if method_up == "GET":
        sep = "&" if "?" in req_url else "?"
        req_url = f"{req_url}{sep}{encoded}"
    elif method_up == "POST":
        data_bytes = encoded.encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded; charset=utf-8"
    else:
        raise ThreadsPolicyError(f"Unsupported HTTP method: {method_up}")

    req = urllib.request.Request(req_url, data=data_bytes, method=method_up, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        safe_raw = redact_secrets_in_text(raw, [tok])
        try:
            body = json.loads(safe_raw)
        except Exception:
            body = {"raw_error": safe_raw[:360]}
        return int(e.code), body
    except Exception as e:
        return 599, {"error": {"message": redact_secrets_in_text(str(e), [tok])[:360]}}


OAUTH_OR_RATE_ERROR_CODES: Tuple[int, ...] = (190, 4, 17, 32, 613)
MEDIA_NOT_FOUND_CODE = 24
MEDIA_NOT_FOUND_SUBCODE = 4279009


def _is_media_not_found_error(status_code: int, body: Dict[str, Any]) -> bool:
    """
    Detects Meta Threads transient container-propagation 400 error:
      code=24, error_subcode=4279009 ('Media Not Found' / 'cannot be found').
    Strictly distinct from account OAuth/rate errors (HTTP 401/403/429 or code 190/4/17/32/613).
    """
    if status_code in (401, 403, 429) or status_code < 400 or status_code >= 500:
        return False
    err = body.get("error") if isinstance(body, dict) else None
    if not isinstance(err, dict):
        return False
    code = err.get("code")
    subcode = err.get("error_subcode")
    if code in OAUTH_OR_RATE_ERROR_CODES:
        return False
    if subcode == MEDIA_NOT_FOUND_SUBCODE:
        return True
    user_msg = str(err.get("error_user_msg") or "").lower()
    user_title = str(err.get("error_user_title") or "").lower()
    msg = str(err.get("message") or "").lower()
    if code == MEDIA_NOT_FOUND_CODE and (
        "cannot be found" in user_msg
        or "media not found" in user_title
        or "does not exist" in msg
    ):
        return True
    if "cannot be found" in user_msg and "media" in user_msg:
        return True
    return False


def _is_oauth_or_rate_error(status_code: int, body: Dict[str, Any]) -> bool:
    if status_code in (401, 403, 429):
        return True
    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict):
        etype = str(err.get("type") or "")
        code = err.get("code")
        if code in OAUTH_OR_RATE_ERROR_CODES:
            return True
        if _is_media_not_found_error(status_code, body):
            return False
        if "OAuthException" in etype:
            return True
    return False


def _create_and_publish_container(
    *,
    user_id: str,
    token: str,
    payload: Dict[str, Any],
    http_fn: HttpFunc,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[bool, Dict[str, Any]]:
    """
    Official Threads 2-step publish:
      Step 1: POST /{user_id}/threads
      Step 1.5: Poll GET /{creation_id}?fields=status,error_message until FINISHED
      Step 2: POST /{user_id}/threads_publish (retries up to 3x on transient
              code 24 / subcode 4279009 Media Not Found propagation lag: 5s -> 10s -> 15s)
    """
    req_payload = dict(payload)
    req_payload["access_token"] = token

    c_code, c_body = http_fn("POST", f"{THREADS_API_BASE}/{user_id}/threads", req_payload, 30)
    if c_code >= 400 or not c_body.get("id"):
        return False, {
            "stage": "create_container",
            "http_code": c_code,
            "is_oauth_error": _is_oauth_or_rate_error(c_code, c_body),
            "is_media_not_found": _is_media_not_found_error(c_code, c_body),
            "error_detail": redact_secrets_in_text(json.dumps(c_body, ensure_ascii=False)[:320], [token]),
        }

    creation_id = str(c_body["id"])

    # Poll container status until FINISHED (per official Threads media pipeline docs)
    last_status = "IN_PROGRESS"
    for attempt in range(CONTAINER_POLL_ATTEMPTS):
        s_code, s_body = http_fn(
            "GET",
            f"{THREADS_API_BASE}/{creation_id}",
            {"fields": "status,error_message", "access_token": token},
            20,
        )
        if s_code >= 400:
            if _is_media_not_found_error(s_code, s_body):
                if attempt < 2:
                    sleep_fn(CONTAINER_POLL_INTERVAL_SEC)
                    continue
                if req_payload.get("media_type") == "TEXT":
                    break
            # Some TEXT containers publish immediately without status endpoint latency
            if attempt == 0 and req_payload.get("media_type") == "TEXT" and not _is_oauth_or_rate_error(s_code, s_body):
                break
            return False, {
                "stage": "poll_container",
                "creation_id": creation_id,
                "http_code": s_code,
                "is_oauth_error": _is_oauth_or_rate_error(s_code, s_body),
                "is_media_not_found": _is_media_not_found_error(s_code, s_body),
                "error_detail": redact_secrets_in_text(json.dumps(s_body, ensure_ascii=False)[:320], [token]),
            }
        last_status = str(s_body.get("status") or "FINISHED").upper()
        if last_status in ("FINISHED", "PUBLISHED"):
            break
        if last_status in ("ERROR", "EXPIRED"):
            return False, {
                "stage": "poll_container",
                "creation_id": creation_id,
                "http_code": s_code,
                "container_status": last_status,
                "is_oauth_error": False,
                "is_media_not_found": False,
                "error_detail": redact_secrets_in_text(json.dumps(s_body, ensure_ascii=False)[:320], [token]),
            }
        sleep_fn(CONTAINER_POLL_INTERVAL_SEC)

    p_code = 0
    p_body: Dict[str, Any] = {}
    publish_attempts = 0
    max_publish_attempts = 1 + len(PUBLISH_MEDIA_NOT_FOUND_RETRY_DELAYS_SEC)
    for retry_idx in range(max_publish_attempts):
        publish_attempts = retry_idx + 1
        p_code, p_body = http_fn(
            "POST",
            f"{THREADS_API_BASE}/{user_id}/threads_publish",
            {"creation_id": creation_id, "access_token": token},
            30,
        )
        if p_code < 400 and p_body.get("id"):
            break
        if (
            _is_media_not_found_error(p_code, p_body)
            and retry_idx < len(PUBLISH_MEDIA_NOT_FOUND_RETRY_DELAYS_SEC)
        ):
            sleep_fn(PUBLISH_MEDIA_NOT_FOUND_RETRY_DELAYS_SEC[retry_idx])
            continue
        break

    if p_code >= 400 or not p_body.get("id"):
        return False, {
            "stage": "threads_publish",
            "creation_id": creation_id,
            "http_code": p_code,
            "publish_attempts": publish_attempts,
            "is_oauth_error": _is_oauth_or_rate_error(p_code, p_body),
            "is_media_not_found": _is_media_not_found_error(p_code, p_body),
            "error_detail": redact_secrets_in_text(json.dumps(p_body, ensure_ascii=False)[:320], [token]),
        }

    return True, {
        "creation_id": creation_id,
        "threads_post_id": str(p_body["id"]),
        "container_status": last_status,
        "publish_attempts": publish_attempts,
    }


def publish_own_first_reply(
    *,
    user_id: str,
    token: str,
    own_post_id: str,
    reply_text: str,
    http_fn: HttpFunc,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[bool, Dict[str, Any]]:
    """
    Posts a single self-reply STRICTLY to our own newly published post (`own_post_id`).
    Third-party `reply_to_id` is architecturally impossible here.
    """
    if not own_post_id or not str(own_post_id).strip().isdigit():
        raise ThreadsPolicyError(f"Invalid own_post_id for self-reply: '{own_post_id}'")
    sleep_fn(SELF_REPLY_DELAY_SEC)
    return _create_and_publish_container(
        user_id=user_id,
        token=token,
        payload={
            "media_type": "TEXT",
            "text": reply_text.strip(),
            "reply_to_id": str(own_post_id).strip(),
        },
        http_fn=http_fn,
        sleep_fn=sleep_fn,
    )


# ---------------------------------------------------------------------------
# 60-Day Long-Lived Token Auto-Refresher (`th_refresh_token`)
# ---------------------------------------------------------------------------
def refresh_threads_long_lived_token(
    div: str,
    ledger: Dict[str, Any],
    *,
    now_kst: Optional[dt.datetime] = None,
    dry_run: bool = False,
    force: bool = False,
    env: Optional[Dict[str, str]] = None,
    http_fn: HttpFunc = default_threads_http,
) -> Dict[str, Any]:
    """
    Refreshes a 60-day Threads Long-Lived Token via:
      `GET https://graph.threads.net/refresh_access_token?grant_type=th_refresh_token&access_token=...`
    - Missing secrets -> `SKIP_SECRETS_NOT_CONFIGURED` (exit 0 safe).
    - Never echoes or persists raw tokens anywhere in output or ledger.
    - Returns `new_token` ONLY in an internal ephemeral key `_ephemeral_refreshed_token`
      stripped before JSON stdout/ledger serialization unless caller uses a secure vault updater.
    """
    now = now_kst or dt.datetime.now(KST)
    u = div.strip().upper()
    creds = resolve_threads_credentials(u, env=env)

    if not creds["configured"]:
        return {
            "division": u,
            "ok": True,
            "status": "SKIP_SECRETS_NOT_CONFIGURED",
            "token_source": creds["token_source"],
            "reason": f"token={creds['token_reason']}, user_id={creds['user_id_reason']}",
            "required_secrets": creds["required_secrets"],
            "ledger_mutated": False,
        }

    ref_meta = (ledger.get("token_refreshes") or {}).get(u) or {}
    last_ref_ts = _parse_iso(str(ref_meta.get("last_refreshed_at_kst") or ""))
    age_days = (now - last_ref_ts).days if last_ref_ts is not None else 999

    if not force and age_days < TOKEN_REFRESH_INTERVAL_DAYS:
        return {
            "division": u,
            "ok": True,
            "status": "SKIP_TOKEN_FRESH",
            "age_days": age_days,
            "refresh_interval_days": TOKEN_REFRESH_INTERVAL_DAYS,
            "token_masked": creds["token_masked"],
            "ledger_mutated": False,
        }

    if dry_run:
        return {
            "division": u,
            "ok": True,
            "status": "DRY_RUN_REFRESH_READY",
            "age_days": age_days,
            "endpoint": THREADS_REFRESH_URL,
            "grant_type": "th_refresh_token",
            "token_masked": creds["token_masked"],
            "ledger_mutated": False,
        }

    code, body = http_fn(
        "GET",
        THREADS_REFRESH_URL,
        {"grant_type": "th_refresh_token", "access_token": creds["token"]},
        25,
    )
    if code >= 400 or not body.get("access_token"):
        return {
            "division": u,
            "ok": False,
            "status": "REFRESH_FAILED",
            "http_code": code,
            "token_masked": creds["token_masked"],
            "error_detail": redact_secrets_in_text(json.dumps(body, ensure_ascii=False)[:300], [creds["token"]]),
            "ledger_mutated": False,
        }

    new_tok = str(body["access_token"]).strip()
    expires_in = int(body.get("expires_in") or 5184000)
    expires_at = (now + dt.timedelta(seconds=expires_in)).isoformat()

    ledger.setdefault("token_refreshes", {})[u] = {
        "last_refreshed_at_kst": now.isoformat(),
        "expires_in_sec": expires_in,
        "estimated_expires_at_kst": expires_at,
        "token_masked": mask_secret(new_tok),
    }

    return {
        "division": u,
        "ok": True,
        "status": "REFRESHED_LIVE",
        "expires_in_sec": expires_in,
        "expires_in_days": round(expires_in / 86400.0, 1),
        "estimated_expires_at_kst": expires_at,
        "old_token_masked": creds["token_masked"],
        "new_token_masked": mask_secret(new_tok),
        "ledger_mutated": True,
        # Strictly internal key; stripped before stdout/JSON serialization
        "_ephemeral_refreshed_token": new_tok,
    }


def _sync_github_secret_if_enabled(secret_name: str, secret_value: str, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Optionally syncs a refreshed token via `gh secret set` over stdin (NEVER args or logs)."""
    e = env if env is not None else os.environ
    gh_pat = (e.get("GH_SECRETS_PAT") or "").strip()
    if not gh_pat:
        return {"synced": False, "reason": "GH_SECRETS_PAT_not_configured"}
    sub_env = dict(os.environ)
    sub_env["GH_TOKEN"] = gh_pat
    try:
        proc = subprocess.run(
            ["gh", "secret", "set", secret_name],
            input=secret_value,
            text=True,
            capture_output=True,
            timeout=25,
            env=sub_env,
            check=False,
        )
        if proc.returncode == 0:
            return {"synced": True, "secret_name": secret_name}
        return {
            "synced": False,
            "secret_name": secret_name,
            "reason": redact_secrets_in_text((proc.stderr or proc.stdout or f"rc={proc.returncode}")[:200], [secret_value, gh_pat]),
        }
    except Exception as exc:
        return {
            "synced": False,
            "secret_name": secret_name,
            "reason": redact_secrets_in_text(str(exc)[:200], [secret_value, gh_pat]),
        }


def _strip_ephemeral(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_ephemeral(v) for k, v in obj.items() if not str(k).startswith("_ephemeral_")}
    if isinstance(obj, list):
        return [_strip_ephemeral(v) for v in obj]
    return obj


# ---------------------------------------------------------------------------
# High-Level Division Publish Pipeline
# ---------------------------------------------------------------------------
def run_publish_for_division(
    div: str,
    ledger: Dict[str, Any],
    *,
    now_kst: Optional[dt.datetime] = None,
    slot: str = "auto",
    dry_run: bool = False,
    link_mode: str = "attachment",
    enable_first_reply_link: Optional[bool] = None,
    use_utm_link: bool = False,
    image_url: str = "",
    env: Optional[Dict[str, str]] = None,
    http_fn: HttpFunc = default_threads_http,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """
    Runs full end-to-end Threads pipeline for one division:
      1) Rate-limit & 12h OAuth cooldown check (8h same-account gap, 2/day cap)
      2) 14-day duplicate-free post selection
      3) Fail-Closed compliance verification (KFK medical/affiliate/price=0, <=500 chars)
      4) Secrets check -> if missing, returns `SKIP_SECRETS_NOT_CONFIGURED` (dry-run PASS, exit 0!)
      5) Live 2-step official Threads API publish (+ optional own-post first reply)
    """
    e = env if env is not None else os.environ
    now = now_kst or dt.datetime.now(KST)
    u = div.strip().upper()

    if enable_first_reply_link is None:
        flag_raw = (e.get("THREADS_ENABLE_FIRST_REPLY_LINK") or "false").strip().lower()
        enable_first_reply_link = flag_raw in ("1", "true", "yes", "on")

    eff_link_mode = link_mode.strip().lower()
    if enable_first_reply_link and eff_link_mode == "attachment":
        # Avoid double-linking in both main post AND first reply (anti-spam!)
        eff_link_mode = "first_reply"

    # 1. Rate-limit check (applies even in dry-run check only for visibility; skipped only if live)
    allowed_rate, rate_reason = check_account_rate_limits(u, ledger, now)
    if not allowed_rate and not dry_run:
        return {
            "division": u,
            "ok": True,
            "status": rate_reason,
            "ledger_mutated": False,
        }

    # 2. Select non-duplicate post (14-day dedup)
    item = select_next_non_duplicate_post(u, ledger, now, slot=slot)
    if item is None:
        return {
            "division": u,
            "ok": True,
            "status": "SKIP_14D_POOL_EXHAUSTED",
            "ledger_mutated": False,
        }

    text = str(item["text"]).strip()
    target_link = build_target_link(u, item, use_utm_fallback=use_utm_link)
    mtype = "IMAGE" if image_url else str(item.get("media_type") or "TEXT").upper()
    eff_image_url = image_url or str(item.get("image_url") or "")

    link_attachment = ""
    first_reply_text = ""
    if eff_link_mode == "attachment" and mtype == "TEXT":
        link_attachment = target_link
    elif eff_link_mode == "first_reply" or (eff_link_mode == "attachment" and mtype == "IMAGE" and enable_first_reply_link):
        first_reply_text = str(item.get("first_reply_text") or target_link).strip()
        if use_utm_link and "/go/threads" in first_reply_text:
            first_reply_text = first_reply_text.replace(DIV_OFFICIAL_CONFIG[u]["go_url"], target_link)

    # 3. Fail-Closed compliance check (ALWAYS executes, even when Secrets are unset!)
    validate_threads_post_compliance(
        u,
        text,
        link_attachment=link_attachment,
        first_reply_text=first_reply_text,
        media_type=mtype,
        image_url=eff_image_url,
    )

    body_hash = normalize_body_hash(text)
    creds = resolve_threads_credentials(u, env=e)

    base_summary = {
        "division": u,
        "handle": DIV_OFFICIAL_CONFIG[u]["handle"],
        "post_id": item["post_id"],
        "body_sha256": body_hash,
        "char_count": len(text),
        "media_type": mtype,
        "link_mode": eff_link_mode,
        "link_attachment": link_attachment or None,
        "first_reply_enabled": bool(first_reply_text),
        "first_reply_chars": len(first_reply_text),
        "compliance_passed": True,
        "secrets_configured": creds["configured"],
        "rate_limit_status": rate_reason,
        "preview": text.splitlines()[0][:90],
    }

    # 4. Dry-Run OR Missing Secrets Graceful Standby (NEVER exit 1 on missing secrets!)
    if dry_run:
        return {
            **base_summary,
            "ok": True,
            "status": "DRY_RUN_PASS",
            "required_secrets": creds["required_secrets"],
            "ledger_mutated": False,
        }

    if not creds["configured"]:
        return {
            **base_summary,
            "ok": True,
            "status": "SKIP_SECRETS_NOT_CONFIGURED",
            "dry_run_passed": True,
            "missing_detail": f"token={creds['token_reason']}, user_id={creds['user_id_reason']}",
            "required_secrets": creds["required_secrets"],
            "ledger_mutated": False,
        }

    # 5. Official Meta Threads API Live 2-Step Publish
    payload: Dict[str, Any] = {
        "media_type": mtype,
        "text": text,
    }
    if mtype == "IMAGE":
        payload["image_url"] = eff_image_url
    elif link_attachment:
        payload["link_attachment"] = link_attachment

    ok_pub, pub_res = _create_and_publish_container(
        user_id=creds["user_id"],
        token=creds["token"],
        payload=payload,
        http_fn=http_fn,
        sleep_fn=sleep_fn,
    )

    if not ok_pub:
        ledger_mutated = False
        if pub_res.get("is_oauth_error"):
            ledger.setdefault("oauth_errors", {})[u] = {
                "timestamp_kst": now.isoformat(),
                "stage": pub_res.get("stage"),
                "http_code": pub_res.get("http_code"),
                "error_detail": pub_res.get("error_detail"),
            }
            ledger_mutated = True
        return {
            **base_summary,
            "ok": False,
            "status": "PUBLISH_FAILED",
            "error": pub_res,
            "ledger_mutated": ledger_mutated,
        }

    threads_post_id = str(pub_res["threads_post_id"])
    reply_result: Optional[Dict[str, Any]] = None
    if first_reply_text:
        r_ok, r_res = publish_own_first_reply(
            user_id=creds["user_id"],
            token=creds["token"],
            own_post_id=threads_post_id,
            reply_text=first_reply_text,
            http_fn=http_fn,
            sleep_fn=sleep_fn,
        )
        reply_result = {"ok": r_ok, **r_res}

    ledger.setdefault("published", []).append({
        "division": u,
        "handle": DIV_OFFICIAL_CONFIG[u]["handle"],
        "post_id": item["post_id"],
        "body_sha256": body_hash,
        "threads_post_id": threads_post_id,
        "creation_id": pub_res.get("creation_id"),
        "media_type": mtype,
        "link_mode": eff_link_mode,
        "link_attachment": link_attachment or None,
        "first_reply_post_id": (reply_result or {}).get("threads_post_id"),
        "status": "PUBLISHED_LIVE",
        "published_at_kst": now.isoformat(),
    })

    # Clear any prior expired OAuth cooldown once live publish succeeds
    if u in (ledger.get("oauth_errors") or {}):
        ledger["oauth_errors"].pop(u, None)

    return {
        **base_summary,
        "ok": True,
        "status": "PUBLISHED_LIVE",
        "threads_post_id": threads_post_id,
        "creation_id": pub_res.get("creation_id"),
        "first_reply_result": reply_result,
        "ledger_mutated": True,
    }


def parse_divisions_arg(raw: str) -> List[str]:
    s = (raw or "KFK").strip().upper()
    if s == "ALL":
        return list(DIV_ORDER)
    parts = [p.strip() for p in s.split(",") if p.strip()]
    for p in parts:
        if p not in DIV_OFFICIAL_CONFIG:
            raise ValueError(f"Unknown division '{p}' (allowed: {', '.join(DIV_ORDER)}, ALL)")
    return parts or ["KFK"]


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Dream Company Official Meta Threads API Publisher & 60-Day Token Refresher"
    )
    ap.add_argument(
        "--divisions",
        default="KFK",
        help="Comma-separated divisions or ALL (default: KFK)",
    )
    ap.add_argument(
        "--slot",
        choices=["auto", "morning", "evening"],
        default="auto",
        help="Posting time slot preference",
    )
    ap.add_argument(
        "--link-mode",
        choices=["attachment", "first_reply", "none"],
        default="attachment",
        help="Safe link strategy: link_attachment (TEXT only), own first reply, or none",
    )
    ap.add_argument(
        "--enable-first-reply-link",
        action="store_true",
        help="Enable own-post self-reply with link (overrides link_attachment to avoid double-linking)",
    )
    ap.add_argument(
        "--use-utm-link",
        action="store_true",
        help="Use /tools/?utm_source=threads&utm_medium=social instead of /go/threads",
    )
    ap.add_argument(
        "--image-url",
        default="",
        help="Optional public HTTPS image URL to publish as IMAGE instead of TEXT",
    )
    ap.add_argument(
        "--refresh-tokens",
        action="store_true",
        help="Run 60-day Threads Long-Lived Token refresh (th_refresh_token) instead of publishing",
    )
    ap.add_argument(
        "--force-refresh",
        action="store_true",
        help="Force token refresh regardless of 40-day interval (requires >=24h old token)",
    )
    ap.add_argument(
        "--sync-github-secrets",
        action="store_true",
        help="When --refresh-tokens succeeds and GH_SECRETS_PAT is configured, update GitHub secret via stdin",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate compliance, dedup, and rate-limits without making live Graph API calls",
    )
    ap.add_argument(
        "--ledger-path",
        default=str(DEFAULT_LEDGER_PATH),
        help="Path to persistent Threads publish ledger JSON",
    )
    args = ap.parse_args(argv)

    divisions = parse_divisions_arg(args.divisions)
    ledger_path = Path(args.ledger_path)
    ledger = load_ledger(ledger_path)
    now_kst = dt.datetime.now(KST)

    results: List[Dict[str, Any]] = []
    any_hard_failure = False
    ledger_dirty = False

    for div in divisions:
        if args.refresh_tokens:
            res = refresh_threads_long_lived_token(
                div,
                ledger,
                now_kst=now_kst,
                dry_run=args.dry_run,
                force=args.force_refresh,
            )
            if args.sync_github_secrets and res.get("status") == "REFRESHED_LIVE" and res.get("_ephemeral_refreshed_token"):
                secret_key = f"THREADS_ACCESS_TOKEN_{div}"
                res["github_secret_sync"] = _sync_github_secret_if_enabled(
                    secret_key, str(res["_ephemeral_refreshed_token"])
                )
        else:
            enable_reply: Optional[bool] = True if args.enable_first_reply_link else None
            res = run_publish_for_division(
                div,
                ledger,
                now_kst=now_kst,
                slot=args.slot,
                dry_run=args.dry_run,
                link_mode=args.link_mode,
                enable_first_reply_link=enable_reply,
                use_utm_link=args.use_utm_link,
                image_url=args.image_url,
            )

        if res.get("ledger_mutated"):
            ledger_dirty = True
        if not res.get("ok"):
            any_hard_failure = True
        results.append(_strip_ephemeral(res))

    if ledger_dirty and not args.dry_run:
        save_ledger(ledger_path, ledger)

    summary = {
        "ok": not any_hard_failure,
        "mode": "refresh_tokens" if args.refresh_tokens else ("dry_run" if args.dry_run else "publish"),
        "timestamp_kst": now_kst.isoformat(),
        "divisions": divisions,
        "ledger_saved": bool(ledger_dirty and not args.dry_run),
        "results": results,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 1 if any_hard_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
