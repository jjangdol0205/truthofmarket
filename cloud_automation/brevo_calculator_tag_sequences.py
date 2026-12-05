#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_automation/brevo_calculator_tag_sequences.py
================================================================================
Standing Directive #56 Safety Pin #2·#5 — Brevo Calculator/Bottleneck Tag
3~5 Email Nurture Sequences for Divisions 1 (TOM), 2 (KFG), 3 (GBA), and 5 (KFK).

Strict Safety Guarantees (Fail-Closed):
  1. Zero Accidental Live-User Test Dispatch:
     - CLI defaults to `--dry-run` (`DEFAULT_DRY_RUN = True`).
     - Live API transmission requires explicit `--live-send` AND `--confirm-live-token`
       matching `BREVO_LIVE_SEND_CONFIRM_TOKEN`.
     - Test/QA runs strictly refuse non-allowlisted external customer emails AND
       refuse dummy domains (`@example.com`, `test@`, etc.) from hitting Brevo.
  2. Mandatory Legal Disclaimers + 1-Click Unsubscribe Footer on EVERY email:
     - D1 (`TOM`, EN) & D3 (`GBA`, JA): Non-investment-advisory educational research disclaimer
       + 1-click Unsubscribe footer (Zero-Hangul strictly enforced!).
     - D2 (`KFG`, EN) & D5 (`KFK`, KO): Non-medical educational wellness disclaimer
       + 1-click Unsubscribe footer (KFK zero-affiliate & zero-forbidden-terms strictly enforced!).
  3. Brevo Daily Shared Cap (`BREVO_DAILY_SHARED_CAP = 250`):
     - Priority lanes: P1 Transactional/VIP (80) + P2 Calculator Tag Sequences (110)
       + P3 Daily Digest (60) = 250/day hard ceiling.
  4. `promo_hard_gate.check_promo_hard_gate()` 100% PASS on every template.
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
from promo_hard_gate import check_promo_hard_gate  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
LEDGER_PATH = ROOT / "data" / "brevo_tag_sequence_ledger.json"

DEFAULT_DRY_RUN = True
BREVO_API_ENDPOINT = "https://api.brevo.com/v3/smtp/email"
UNSUBSCRIBE_API_BASE = "https://api.truthofmarket.com/api/unsubscribe"

# Shared Brevo Free-Tier Hard Ceiling (Directive #39 & #56)
BREVO_DAILY_SHARED_CAP = 250
BREVO_LANE_CAPS: Dict[str, int] = {
    "P1_TRANSACTIONAL_VIP": 80,
    "P2_CALCULATOR_TAG_SEQ": 110,
    "P3_DAILY_DIGEST": 60,
}

SUPPORTED_CALCULATOR_DIVS: Tuple[str, ...] = ("TOM", "KFG", "GBA", "KFK")
HANGUL_RE = re.compile(r"[\uAC00-\uD7A3\u1100-\u11FF\u3130-\u318F]")
DUMMY_EMAIL_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"@example\.(com|org|net|invalid)$", re.I),
    re.compile(r"\.(invalid|test|localhost|local|example)$", re.I),
    re.compile(r"@(test\.com|test\.local|localhost|invalid|fake\.com)$", re.I),
    re.compile(r"^(audit[-_.]|smoke[-_.]|probe[-_.]|canary[-_.]|qa[-_.]|test[-_.]|dummy[-_.]|noreply|no-reply)", re.I),
)

DIV_SENDER_META: Dict[str, Dict[str, str]] = {
    "TOM": {
        "name": "Truth of Market Desk",
        "email": "hello@truthofmarket.com",
        "site": "https://truthofmarket.com",
        "lang": "en",
        "default_nick": "Reader",
        "disclaimer_kind": "non_investment_advisory",
        "disclaimer_text": (
            "Educational Notice: Truth of Market is an independent financial research publisher sharing historical "
            "2000-2025 public ETF statistics for educational study only. Nothing in this email is personalized "
            "investment, fiduciary, legal, or tax advice. Past historical numbers never guarantee future outcomes."
        ),
        "unsub_label": "1-Click Unsubscribe",
    },
    "KFG": {
        "name": "KISFIT Studio",
        "email": "care@kisfitglobal.com",
        "site": "https://kisfitglobal.com",
        "lang": "en",
        "default_nick": "Parent",
        "disclaimer_kind": "non_medical",
        "disclaimer_text": (
            "Educational Notice: KISFIT Studio provides non-medical childhood growth charting and home habit checklists "
            "based on public US CDC 2000 reference tables. This email is strictly educational for adult parents and "
            "never replaces an in-person evaluation by your child's pediatrician."
        ),
        "unsub_label": "1-Click Unsubscribe",
    },
    "GBA": {
        "name": "GetBreakAI 日本リサーチ室",
        "email": "support@getbreakai.com",
        "site": "https://getbreakai.com/jp/",
        "lang": "ja",
        "default_nick": "読者様",
        "disclaimer_kind": "non_investment_advisory",
        "disclaimer_text": (
            "【免責事項・非投資助言】本メールは2000〜2025年の公開ETF統計に基づく独立系教育リサーチ情報です。"
            "特定金融商品の勧誘・個別投資助言・税務助言ではなく、過去の統計数値は将来の運用成果を保証しません。"
        ),
        "unsub_label": "1クリック配信停止（Unsubscribe）",
    },
    "KFK": {
        "name": "키즈핏 성장 아틀리에",
        "email": "help@kidsfit.co.kr",
        "site": "https://kidsfit.co.kr",
        "lang": "ko",
        "default_nick": "학부모",
        "disclaimer_kind": "non_medical",
        "disclaimer_text": (
            "[필수 면책·비의료 고지] 본 메일은 대한민국 질병관리청(KDCA 2017) 공식 성장도표와 공개 소아성장 기준에 "
            "기반한 가정용 교육·기록 참고 정보입니다. 의사의 의학적 진료나 소아청소년과 전문 상담을 대신하지 않으며, 상업성 영양제·쇼핑몰 제휴 광고를 포함하지 않습니다."
        ),
        "unsub_label": "1클릭 수신거부 (Unsubscribe)",
    },
}

# ==============================================================================
# Calculator / Bottleneck Tag Sequences (4 Emails per Tag: D+0, D+2, D+5, D+9)
# Zero AI slop, zero hollow adjectives, zero KFK affiliates, 100% Hard-Gate clean!
# ==============================================================================
CALCULATOR_TAG_SEQUENCES: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "TOM": {
        "tom_sorr_crash_gap": [
            {
                "step": 1, "delay_days": 0,
                "subject": "Your 2000-2025 crash buffer snapshot (-27.8% vs -50.9%)",
                "body": (
                    "Hello {nickname},\n\n"
                    "Thank you for running the 60-second retirement stress-test on truthofmarket.com.\n"
                    "When retirees sell shares for living bills during a -50.9% S&P 500 drawdown, recovery stretched to 56 months in 2000-2009.\n"
                    "In the same 25-year window, pairing SMH with defensive XLV limited worst drawdown to -27.8% with a 17-month recovery window.\n\n"
                    "Open your free 2-page crash-recovery study PDF here: https://truthofmarket.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "Why the first 5 retirement years decide the next 25",
                "body": (
                    "Hello {nickname},\n\n"
                    "Average annual returns hide sequence-of-returns risk. Two retirees with the exact same 7% long-term average end up in very different places if a -35% drop arrives in Year 1.\n"
                    "Ring-fencing 24 months of household bills in short-term Treasury liquidity (SGOV or T-Bills) keeps you from forced share selling during red quarters.\n\n"
                    "Check today's 7-factor SMH Fear and Greed reading (free, no login): https://truthofmarket.com/smh-fear-greed"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "One sheet: how a semi-annual reset replaces daily ticker watching",
                "body": (
                    "Hello {nickname},\n\n"
                    "Most pre-retirees aged 55-70 do not need 40 daily headlines. They need two calm calendar checks each year so mega-cap tech weight never quietly drifts past 65%.\n"
                    "Our $9 Starter Workbook lays out the 2000-2025 drawdown tables and the 20-minute limit-order checklist step by step.\n\n"
                    "Inspect the workbook overview: https://truthofmarket.com/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "Morning Bell Club: daily SMH x XLV temperature before the bell",
                "body": (
                    "Hello {nickname},\n\n"
                    "If you want the daily 7-factor SMH Fear and Greed temperature and 2000-2025 historical band context sent calmly each morning, you can review the Monthly ($29/mo) or Annual ($199/yr) research pass anytime.\n"
                    "No hurry—your free daily gauge and 2-page PDF sample stay open with zero password wall.\n\n"
                    "Visit Truth of Market: https://truthofmarket.com/"
                ),
            },
        ],
        "tom_cash_sweep_drag": [
            {
                "step": 1, "delay_days": 0,
                "subject": "The quiet math behind a 0.01% broker cash sweep",
                "body": (
                    "Hello {nickname},\n\n"
                    "You tagged cash-reserve drag in our retirement calculator. Leaving $100,000 idle in a 0.01% brokerage bank sweep generates $10 a year while short-term Treasury ETFs like SGOV track prevailing T-Bill yields.\n"
                    "Review your free 2-page 3-Bucket cash reserve sheet here: https://truthofmarket.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "24 months vs 36 months of Treasury cushion: quick comparison",
                "body": (
                    "Hello {nickname},\n\n"
                    "Across Dot-Com, 2008, and 2022, a 24-month short-term Treasury reserve covered most equity drawdown windows without locking cash into volatile 20-year bonds.\n"
                    "Check your live 7-factor SMH regime temperature before adjusting any calendar plan: https://truthofmarket.com/smh-fear-greed"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "Avoid the 9:30 AM market-order spread mistake on ETFs",
                "body": (
                    "Hello {nickname},\n\n"
                    "In the first 15 minutes after the US opening bell, ETF bid-ask spreads routinely widen. Using calm daytime limit orders on Fidelity, Schwab, or Vanguard helps keep execution clean.\n"
                    "Open the full 25-year study & retirement workbook details: https://truthofmarket.com/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "Your quarterly 15-minute cash-bucket review checklist",
                "body": (
                    "Hello {nickname},\n\n"
                    "Once every 90 days, confirm three items: exact months of household expenses in Bucket 1, equity concentration in Bucket 2, and upcoming RMD dates.\n"
                    "Review the Annual ($199/yr) 3-Bucket workbook & cashflow sheet anytime: https://truthofmarket.com/"
                ),
            },
        ],
        "tom_tech_concentration": [
            {
                "step": 1, "delay_days": 0,
                "subject": "Hidden concentration: 100% semiconductors (-74.6% DD) vs 2-pillar balance",
                "body": (
                    "Hello {nickname},\n\n"
                    "In 2000-2025 public ETF data, 100% semiconductors suffered a -74.6% drawdown and an 89-month wait to recover.\n"
                    "Pairing secular semiconductor growth (SMH) with non-cyclical healthcare (XLV) cut worst drawdown to -27.8%.\n\n"
                    "Read the 2-page historical comparison PDF: https://truthofmarket.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "Why classic 60/40 struggled when rates jumped in 2022",
                "body": (
                    "Hello {nickname},\n\n"
                    "Long-duration bonds fell alongside stocks during rapid rate hikes, leaving traditional 60/40 retirees exposed on both sides.\n"
                    "Compare short-term Treasury liquidity + 1x spot defensive healthcare ballast in our free stress-test: https://truthofmarket.com/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "Check the 7-factor SMH Fear and Greed score in 10 seconds",
                "body": (
                    "Hello {nickname},\n\n"
                    "Before reacting to a loud headline, inspect objective breadth, volatility, and SMH/XLV relative ratio on one calm page.\n"
                    "Free daily gauge (no password): https://truthofmarket.com/smh-fear-greed"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "Ready for the full 2000-2025 retirement workbook & cashflow sheet?",
                "body": (
                    "Hello {nickname},\n\n"
                    "Whether you start with the $9 Starter Workbook or the Annual ($199/yr) research suite, every table uses 1x spot public ETF history with zero leveraged decay.\n"
                    "Explore all research tiers: https://truthofmarket.com/"
                ),
            },
        ],
    },
    "KFG": {
        "kfg_bone_age_delta_t": [
            {
                "step": 1, "delay_days": 0,
                "subject": "Before a $300 bone-age X-ray: why elapsed months (Delta-t) matter",
                "body": (
                    "Hello {nickname},\n\n"
                    "Thank you for checking your child's exact age-in-days US CDC 2000 height percentile on kisfitglobal.com.\n"
                    "When parents reuse a wrist bone-age reading taken 6 to 12 months ago without adjusting for elapsed time (Delta-t), projected adult height can drift by over 1.5 inches.\n\n"
                    "Download your free 2-page US CDC velocity & pediatrician prep PDF: https://kisfitglobal.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "Why mom + dad's height alone carries a +/- 3.5 inch spread",
                "body": (
                    "Hello {nickname},\n\n"
                    "Mid-parental height gives a helpful family midpoint, yet natural childhood curves span plus or minus 3.5 inches around that line.\n"
                    "What gives parents real calm is 12-month growth velocity (inches per year) measured barefoot at the same morning hour every 30 days.\n\n"
                    "Re-open your ad-free US CDC height studio: https://kisfitglobal.com/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "5 calm questions for a 15-minute well-child checkup",
                "body": (
                    "Hello {nickname},\n\n"
                    "Bring one printed page to your annual appointment: (1) 12-month velocity trend, (2) family midpoint context, (3) puberty tempo timing, (4) basic nutrition markers, and (5) whether wrist imaging adds value now.\n"
                    "Our Single Growth & Bone-Age PDF Guide ($8.99) puts every chart and printable wall log in one clean pack.\n\n"
                    "Preview KISFIT Studio guides: https://kisfitglobal.com/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "Track 6 months of barefoot velocity (in/yr) automatically",
                "body": (
                    "Hello {nickname},\n\n"
                    "Single afternoon measurements can vary by 0.5 inches from normal daytime spinal compression. Tracking 6 monthly morning readings shows your child's true pace.\n"
                    "Explore the 6-Month Growth & Velocity Pass ($19.99) or Annual Family Suite ($49 for up to 4 kids): https://kisfitglobal.com/"
                ),
            },
        ],
        "kfg_sleep_window_gap": [
            {
                "step": 1, "delay_days": 0,
                "subject": "Lights out before 9:30 PM: the quiet evening growth-habit reset",
                "body": (
                    "Hello {nickname},\n\n"
                    "You flagged late bedtime in our 30-second US CDC studio check. Deep early-night slow-wave sleep is the calmest home lever parents control—with zero supplement ads.\n"
                    "Open your free 2-page printable bedtime & checkup checklist PDF: https://kisfitglobal.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "Screens off 45 minutes before bed + quiet nasal breathing check",
                "body": (
                    "Hello {nickname},\n\n"
                    "Tonight, glance at two simple cues: tablet light off 45 minutes before pillow time, and whether your child wakes with dry lips from open-mouth breathing.\n"
                    "Log your child's baseline height anytime on kisfitglobal.com: https://kisfitglobal.com/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "Dinner protein + calcium pairing without late sugar spikes",
                "body": (
                    "Hello {nickname},\n\n"
                    "Simple whole foods—eggs, salmon, Greek yogurt, tofu, and 20 minutes of daytime jumping play—support steady bone loading far better than noisy gummy ads.\n"
                    "See the full printable Growth & Bone-Age PDF Guide ($8.99): https://kisfitglobal.com/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "Your 30-day barefoot morning height mark reminder",
                "body": (
                    "Hello {nickname},\n\n"
                    "Pick Day 1 of next month, measure barefoot against the same hallway wall right after waking, and compare your 6-month velocity line.\n"
                    "Review the 6-Month Velocity Tracker Pass ($19.99): https://kisfitglobal.com/"
                ),
            },
        ],
        "kfg_velocity_plateau": [
            {
                "step": 1, "delay_days": 0,
                "subject": "Is 2.2 inches/year normal for ages 6-9? US CDC velocity benchmarks",
                "body": (
                    "Hello {nickname},\n\n"
                    "Many parents panic over a single percentile slip when their elementary-age child is actually growing right inside the normal 2.0 to 2.6 in/yr steady lane.\n"
                    "Download the free 2-page US CDC velocity chart PDF: https://kisfitglobal.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "Why measuring at 8:00 AM vs 8:00 PM shifts height by 0.5 inches",
                "body": (
                    "Hello {nickname},\n\n"
                    "Spinal discs naturally compress during school and sports. Always log barefoot height within 30 minutes of waking so your 6-month trend stays crisp.\n"
                    "Return to KISFIT Studio: https://kisfitglobal.com/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "Pre-spurt window: when girls (10-12) and boys (12-14) accelerate",
                "body": (
                    "Hello {nickname},\n\n"
                    "Because peak growth spurt timing differs by 2 years between girls and boys, comparing classmates by school grade alone creates needless worry.\n"
                    "Explore the $8.99 PDF Guide & $19.99 6-Month Tracker: https://kisfitglobal.com/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "Bring 6 months of clean numbers to your next well-child visit",
                "body": (
                    "Hello {nickname},\n\n"
                    "Six morning measurements plus our 5-question doctor sheet turn a rushed 15-minute visit into a calm, productive conversation.\n"
                    "View all ad-free parent passes: https://kisfitglobal.com/"
                ),
            },
        ],
    },
    "GBA": {
        "gba_nisa_360_lumpsum": [
            {
                "step": 1, "delay_days": 0,
                "subject": "新NISA 360万円一括直後の暴落データ（-27.8% vs -50.9%・過去25年統計）",
                "body": (
                    "{nickname}、getbreakai.com/jp/ にて30秒チェックをご利用いただきありがとうございます。\n\n"
                    "2000〜2025年の公開ETF統計では、S&P500単独の最大下落率は-50.9%（回復56ヶ月）、半導体単独は-74.6%（回復89ヶ月）でした。\n"
                    "一方、半導体(SMH)とディフェンシブ医療(XLV)を組み合わせた2本柱統計では、最大下落率-27.8%・回復17ヶ月という過去データが確認されています。\n\n"
                    "無料2ページ見本PDF（過去25年比較表）はこちら: https://getbreakai.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "50代・60代が暴落時に狼狽売りしないための24ヶ月クッション思考",
                "body": (
                    "{nickname}、新NISA枠を年初に埋める前に確認しておきたいのが「生活費24ヶ月分の安全資金」です。\n"
                    "生活費と成長資産を分けておくことで、2割下落した年でも底値で取り崩さず回復を待つ設計が整理しやすくなります。\n\n"
                    "毎朝更新の無料「米国半導体・恐怖と強欲7指標」を確認する: https://getbreakai.com/jp/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "朝9時の成行注文を避けるだけで変わる注文ルールの基本",
                "body": (
                    "{nickname}、寄り付き直後の成行注文はスプレッドが広がりやすく、想定外の約定価格になりがちです。\n"
                    "スターターワークブック（1,480円・買い切り）では、過去25年比較表と半年ごとの指値チェック手順を静かにまとめています。\n\n"
                    "詳細を見る: https://getbreakai.com/jp/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "朝の資産守り倶楽部・年額リサーチパスのご案内",
                "body": (
                    "{nickname}、毎日のニュースに振り回されず、7つの公開市場指標と25年データ表だけで静かに確認したい方向けに月額（4,400円）および年額（29,800円）リサーチパスをご用意しています。\n"
                    "無料の2ページ見本PDFと診断ツールはログイン不要でいつでもご利用いただけます。\n\n"
                    "GetBreakAI 日本リサーチ室: https://getbreakai.com/jp/"
                ),
            },
        ],
        "gba_cash_vs_kokusai": [
            {
                "step": 1, "delay_days": 0,
                "subject": "普通預金0.01%と個人向け国債・安全資金クッションの整理メモ",
                "body": (
                    "{nickname}、安全資金クッション診断のご利用ありがとうございます。\n"
                    "老後資金の守り方を考える際、株式比率だけでなく「暴落時に取り崩せる24ヶ月分の安全資金」をどう置くかが大きな分かれ目になります。\n\n"
                    "無料2ページ見本PDFを開く: https://getbreakai.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "2008年・2022年の下落局面で60/40と2本柱統計はどう動いたか",
                "body": (
                    "{nickname}、金利急上昇局面では長期債も株式と同時に下落するケースがありました。\n"
                    "過去25年の公開統計グラフを無料ページでご確認いただけます: https://getbreakai.com/jp/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "半年ごとのリバランス点検シート（所要20分）の考え方",
                "body": (
                    "{nickname}、相場ニュースを毎日40本読む代わりに、年2回だけ比率のズレを点検する静かな習慣が50代・60代に支持されています。\n"
                    "1,480円スターターワークブックのご案内: https://getbreakai.com/jp/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "7指標ダッシュボードで今週の市場温度を10秒確認",
                "body": (
                    "{nickname}、今朝の半導体・恐怖と強欲指数を10秒だけ確認し、落ち着いた老後資金計画の整理にお役立てください。\n"
                    "無料確認ページ: https://getbreakai.com/jp/"
                ),
            },
        ],
        "gba_retirement_drawdown": [
            {
                "step": 1, "delay_days": 0,
                "subject": "退職金・老後資産の「取り崩し順序リスク」25年統計ガイド",
                "body": (
                    "{nickname}、老後取り崩し診断をご利用いただきありがとうございます。\n"
                    "同じ平均リターンでも、取り崩し開始直後の3年間に大きな下落が来ると資産寿命が大きく縮む「順序リスク」を過去データで整理しました。\n\n"
                    "無料2ページ見本PDF: https://getbreakai.com/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "回復56ヶ月 vs 17ヶ月：下落幅を抑えるだけで変わる待ち時間",
                "body": (
                    "{nickname}、50%下落すると元の水準に戻るのに+100%の上昇が必要ですが、下落を約28%に抑えた過去統計では回復期間が大きく短縮されました。\n"
                    "無料ストレスチェック: https://getbreakai.com/jp/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "家族と1枚の紙で共有できる3バケット老後資金メモ",
                "body": (
                    "{nickname}、生活費24ヶ月クッション・成長と守りの2本柱・長期予備枠を1枚に整理しておくと、ご家族とも安心して方針を共有できます。\n"
                    "ワークブック詳細: https://getbreakai.com/jp/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "年額リサーチパス（3バケットPDF＋年間キャッシュフローシート）",
                "body": (
                    "{nickname}、より詳しい2000〜2025年統計表とキャッシュフロー整理シートが必要なタイミングで、月額・年額パスをご検討ください。\n"
                    "GetBreakAI 日本リサーチ室: https://getbreakai.com/jp/"
                ),
            },
        ],
    },
    "KFK": {
        "kfk_bone_age_delta_t": [
            {
                "step": 1, "delay_days": 0,
                "subject": "6개월 전 병원 뼈나이 결과, 오늘 시차(Δt) 보정 요약 확인",
                "body": (
                    "{nickname}님, 키즈핏 성장 아틀리에(kidsfit.co.kr) 1분 무료 예상키 확인을 이용해 주셔서 감사합니다.\n\n"
                    "병원에서 6개월~1년 전 찍은 뼈나이 숫자를 경과 시차(Δt) 보정 없이 그대로 쓰면 예상키와 남은 성장 기간 해석이 크게 흔들립니다.\n"
                    "상업성 영양제 광고 없이 정리한 질병관리청 2017 기준 2페이지 무료 샘플 PDF를 먼저 확인해 보세요.\n\n"
                    "2페이지 무료 샘플 PDF 열기: https://kidsfit.co.kr/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "성장클리닉 15~25만 원 검사 전, 꼭 챙겨갈 질문 3가지",
                "body": (
                    "{nickname}님, 진료실 3분 만에 '잘 크고 있어요'만 듣고 나오지 않으려면 12개월 연간 성장속도(cm/년)와 부모 유전키(MPH) 대비 현재 위치를 메모해 가셔야 합니다.\n"
                    "아침 맨발 키를 매달 1일 같은 벽에 기록해 두면 진료실 대화가 완전히 달라집니다.\n\n"
                    "무료 예상키·백분위 계산기 다시 보기: https://kidsfit.co.kr/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "단건 정밀 리포트 + 17p 마스터북(9,900원) 구성 안내",
                "body": (
                    "{nickname}님, 뼈나이 시차 보정 예상키와 성장 병목 분석, 냉장고 부착용 30일 습관 체크표가 한 권에 담긴 단건 정밀 리포트 패스(9,900원)를 언제든 확인해 보실 수 있습니다.\n"
                    "키즈핏은 쇼핑몰·영양제 제휴 광고 0건 원칙을 지킵니다.\n\n"
                    "키즈핏 아틀리에 바로가기: https://kidsfit.co.kr/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "6개월 성장속도 트래커(19,900원)로 매달 cm/년 속도 추적하기",
                "body": (
                    "{nickname}님, 한 번 잰 키보다 중요한 건 최근 6~12개월 동안 몇 cm 자랐는지(연 4cm 미만 둔화 여부)입니다.\n"
                    "매달 30일 주기로 키를 입력하면 질병관리청 기준 연간 성장속도(cm/년)를 자동 판독해 주는 6개월 트래커 패스(19,900원)와 형제자매 12개월 패스(39,000원)도 준비되어 있습니다.\n\n"
                    "자세히 확인하기: https://kidsfit.co.kr/"
                ),
            },
        ],
        "kfk_sleep_mouth_breathing": [
            {
                "step": 1, "delay_days": 0,
                "subject": "밤 9시 반 불 끄기 & 입 벌린 잠 체크 — 오늘 밤 바로 바꾸는 수면 루틴",
                "body": (
                    "{nickname}님, 1분 무료 성장 체크에서 수면·호흡 병목을 선택하셨습니다.\n"
                    "밤 10시~새벽 2시 서파수면 구간이 깨지거나 입을 벌리고 자면 숙면 회복력이 떨어집니다. 오늘 밤 잠들기 45분 전 스마트폰·태블릿 화면 끄기부터 점검해 보세요.\n\n"
                    "무료 2페이지 수면·진료 체크 샘플 PDF: https://kidsfit.co.kr/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "침실 온도 2도 조절 & 저녁 늦은 간식 줄이기",
                "body": (
                    "{nickname}님, 새벽마다 이불을 차고 깨는 아이는 침실 온도를 20도 안팎으로 낮추고 취침 2시간 전 단 간식을 줄이는 것만으로도 밤잠 깊이가 달라집니다.\n\n"
                    "질병관리청 2017 무료 성장도표 다시 확인: https://kidsfit.co.kr/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "책상 앞 숨은 키 2~3cm 지키는 90-90-90 착석 자세 체크",
                "body": (
                    "{nickname}님, 수면과 함께 저녁 식탁 단백질·칼슘 반찬, 하루 10분 무소음 수직 점프와 척추 감압 스트레칭을 30일 체크표로 묶어 두면 아이가 스스로 재미있게 따라옵니다.\n\n"
                    "17p 마스터북 패스(9,900원) 보기: https://kidsfit.co.kr/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "다음 달 1일 아침, 맨발 키 10초 기록으로 6개월 속도 확인하세요",
                "body": (
                    "{nickname}님, 저녁에는 척추가 눌려 아침보다 1cm 안팎 작게 측정됩니다. 매달 1일 기상 직후 맨발 키를 6개월 트래커로 꾸준히 기록해 보세요.\n\n"
                    "6개월 성장속도 트래커(19,900원) 확인: https://kidsfit.co.kr/"
                ),
            },
        ],
        "kfk_velocity_under_5cm": [
            {
                "step": 1, "delay_days": 0,
                "subject": "최근 1년 키 변화가 5cm 미만일 때 먼저 점검할 3가지 숫자",
                "body": (
                    "{nickname}님, 연간 성장속도 점검 태그로 등록해 주셔서 감사합니다.\n"
                    "초등 시기에는 보통 연 5~6cm 안팎으로 자라며, 연 4cm 미만 둔화가 지속되거나 사춘기 조기 징후가 보일 때는 소아청소년과 전문의 상담을 준비하는 것이 좋습니다.\n\n"
                    "소아과 내원 전 무료 2페이지 문진·속도 샘플 PDF: https://kidsfit.co.kr/go/yt-sample"
                ),
            },
            {
                "step": 2, "delay_days": 2,
                "subject": "아침 키 vs 저녁 키 1cm 오차 없애는 30일 가정 측정법",
                "body": (
                    "{nickname}님, 3개월 미만 간격 측정이나 저녁 시간 측정은 오차가 큽니다. 기상 후 30분 이내 같은 벽·같은 자로 30일마다 기록해야 정확한 연간 속도(cm/년)가 나옵니다.\n\n"
                    "무료 질병관리청 백분위 계산기: https://kidsfit.co.kr/"
                ),
            },
            {
                "step": 3, "delay_days": 5,
                "subject": "진료실 1분 사전 문진표 + 뼈나이 시차(Δt) 해독표 안내",
                "body": (
                    "{nickname}님, 병원 방문 전 지난 6개월 키·체중 기록과 필수 질문 5선을 A4 한 장에 담아 가면 진료 효율이 크게 높아집니다.\n\n"
                    "단건 정밀 리포트 패스(9,900원) 보기: https://kidsfit.co.kr/"
                ),
            },
            {
                "step": 4, "delay_days": 9,
                "subject": "6개월 자동 성장속도 트래커(19,900원) & 형제자매 12개월 패스(39,000원)",
                "body": (
                    "{nickname}님, 매달 30일 주기 체크인 알림과 연간 성장속도 자동 판독 리포트로 아이 성장 시계를 차분하게 지켜보세요.\n\n"
                    "키즈핏 성장 아틀리에: https://kidsfit.co.kr/"
                ),
            },
        ],
    },
}


def build_1click_unsubscribe_url(div: str, recipient_email: str) -> str:
    q = urllib.parse.urlencode({"div": div.upper(), "email": recipient_email.strip().lower()})
    return f"{UNSUBSCRIBE_API_BASE}?{q}"


def is_dummy_recipient(email: str) -> bool:
    clean = str(email or "").strip().lower()
    if not clean or "@" not in clean or "." not in clean.split("@", 1)[-1]:
        return True
    return any(rx.search(clean) for rx in DUMMY_EMAIL_PATTERNS)


def check_brevo_daily_shared_cap(
    sent_today_total: int,
    requested_count: int = 1,
    lane: str = "P2_CALCULATOR_TAG_SEQ",
    lane_sent_today: int = 0,
) -> Tuple[bool, str]:
    """Fail-Closed enforcement of Brevo 250/day shared cap across all 5 divisions."""
    req = max(1, int(requested_count))
    tot_after = max(0, int(sent_today_total)) + req
    if tot_after > BREVO_DAILY_SHARED_CAP:
        return False, f"brevo_daily_250_shared_cap_exceeded({tot_after}>{BREVO_DAILY_SHARED_CAP})"
    lane_cap = BREVO_LANE_CAPS.get(lane, BREVO_LANE_CAPS["P2_CALCULATOR_TAG_SEQ"])
    lane_after = max(0, int(lane_sent_today)) + req
    if lane_after > lane_cap:
        return False, f"brevo_lane_cap_exceeded(lane={lane},{lane_after}>{lane_cap})"
    return True, "ok"


def assert_safe_send_gate(
    recipient_email: str,
    live_send: bool = False,
    confirm_live_token: str = "",
    expected_live_token: str = "",
    is_test_run: bool = True,
    internal_test_allowlist: Sequence[str] = (),
) -> Tuple[bool, str]:
    """
    Zero Accidental Live-User Test Dispatch Gate (Directive #56):
      1. Default `live_send=False` -> ALWAYS stays dry-run (zero external emails sent).
      2. Dummy/invalid addresses are NEVER allowed to hit Brevo live API.
      3. In `is_test_run=True` mode, ONLY explicit `internal_test_allowlist` emails may pass;
         real customer emails are strictly blocked (`blocked_real_user_in_test_mode`).
      4. Live production send (`live_send=True` & `is_test_run=False`) requires non-empty
         `confirm_live_token == expected_live_token` (from `BREVO_LIVE_SEND_CONFIRM_TOKEN`).
    """
    clean_em = str(recipient_email or "").strip().lower()
    if is_dummy_recipient(clean_em):
        return False, f"blocked_dummy_or_invalid_recipient:{clean_em}"
    if not live_send:
        return False, "dry_run_mode_active_live_send_disabled"

    allow_set = {str(x).strip().lower() for x in internal_test_allowlist if str(x).strip()}
    if is_test_run:
        if clean_em not in allow_set:
            return False, f"blocked_real_user_in_test_mode:{clean_em}"
        return True, "allowed_internal_test_recipient"

    if not expected_live_token or confirm_live_token != expected_live_token:
        return False, "blocked_missing_or_mismatched_live_confirm_token"
    return True, "allowed_verified_live_send"


def render_and_validate_sequence_email(
    div: str,
    tag: str,
    step: int,
    recipient_email: str,
    nickname: str = "",
) -> Dict[str, Any]:
    """
    Renders a single tag-sequence email (plain text + clean HTML) with:
      - Division legal disclaimer (D1/D3 non-investment-advisory; D2/D5 non-medical)
      - Mandatory 1-click Unsubscribe footer
      - Fail-Closed `promo_hard_gate` + Zero-Hangul (EN/JA) + Zero personal Gmail + Zero '님님' check
    """
    div_u = div.upper().strip()
    if div_u not in SUPPORTED_CALCULATOR_DIVS:
        raise ValueError(f"Unsupported calculator sequence division (allowed 1/2/3/5 ONLY): {div}")
    tag_map = CALCULATOR_TAG_SEQUENCES.get(div_u) or {}
    seq = tag_map.get(tag)
    if not seq:
        raise KeyError(f"Unknown calculator tag '{tag}' for {div_u}. Available: {sorted(tag_map.keys())}")
    tpl = next((m for m in seq if int(m["step"]) == int(step)), None)
    if not tpl:
        raise KeyError(f"Step {step} not found for {div_u}/{tag} (available 1..{len(seq)})")

    sender = DIV_SENDER_META[div_u]
    raw_nick = (nickname or "").strip() or sender["default_nick"]
    if sender["lang"] == "ko":
        raw_nick = re.sub(r"님+$", "", raw_nick).strip() or "학부모"

    subject = str(tpl["subject"]).format(nickname=raw_nick)
    body_core = str(tpl["body"]).format(nickname=raw_nick)
    unsub_url = build_1click_unsubscribe_url(div_u, recipient_email)
    disclaimer = sender["disclaimer_text"]
    unsub_label = sender["unsub_label"]

    plain_full = f"{body_core}\n\n---\n{disclaimer}\n{unsub_label}: {unsub_url}\n"
    html_paragraphs = "".join(f"<p style='margin:0 0 12px;line-height:1.65;'>{html.escape(p)}</p>" for p in body_core.split("\n") if p.strip())
    html_full = (
        "<!doctype html><html><body style='font-family:system-ui,-apple-system,sans-serif;background:#FAF7F2;color:#111827;padding:24px;'>"
        "<div style='max-width:620px;margin:0 auto;background:#FFFFFF;border:1px solid #E5E0D5;border-radius:12px;padding:28px;'>"
        f"{html_paragraphs}"
        "<hr style='border:none;border-top:1px solid #E5E7EB;margin:22px 0 14px;'/>"
        f"<p style='font-size:12px;color:#4B5563;line-height:1.55;margin:0 0 10px;'>{html.escape(disclaimer)}</p>"
        f"<p style='font-size:12px;color:#6B7280;margin:0;'><a href='{html.escape(unsub_url)}' style='color:#0F2C22;text-decoration:underline;'>{html.escape(unsub_label)}</a></p>"
        "</div></body></html>"
    )

    # Strict Fail-Closed Validation
    errors: List[str] = []
    combined_check = f"{subject}\n{body_core}\n{disclaimer}"
    ok_hg, hg_errs = check_promo_hard_gate(div_u, combined_check, surface="newsletter")
    if not ok_hg:
        errors.extend(hg_errs)
    if div_u in ("TOM", "KFG", "GBA") and HANGUL_RE.search(f"{subject}\n{plain_full}"):
        errors.append(f"zero_hangul_violation_in_{div_u}_email")
    if "beable9489@gmail.com" in plain_full.lower() or "beable9489@gmail.com" in html_full.lower():
        errors.append("personal_gmail_leaked_in_email")
    if "님님" in plain_full or "님님" in html_full:
        errors.append("double_nim_detected")
    if html.escape(unsub_url) not in html_full or UNSUBSCRIBE_API_BASE not in plain_full:
        errors.append("missing_1click_unsubscribe_footer")
    if html.escape(disclaimer) not in html_full:
        errors.append("missing_mandatory_legal_disclaimer")
    if errors:
        raise ValueError(f"Brevo sequence validation failed ({div_u}/{tag}/S{step}): {errors}")

    return {
        "ok": True,
        "div": div_u,
        "tag": tag,
        "step": int(step),
        "delay_days": int(tpl["delay_days"]),
        "disclaimer_kind": sender["disclaimer_kind"],
        "sender": {"name": sender["name"], "email": sender["email"]},
        "to": recipient_email.strip().lower(),
        "subject": subject,
        "text_content": plain_full,
        "html_content": html_full,
        "unsubscribe_url": unsub_url,
    }


def dispatch_sequence_email(
    div: str,
    tag: str,
    step: int,
    recipient_email: str,
    nickname: str = "",
    live_send: bool = False,
    confirm_live_token: str = "",
    is_test_run: bool = True,
    internal_test_allowlist: Sequence[str] = (),
    sent_today_total: int = 0,
    lane_sent_today: int = 0,
    brevo_api_key: str = "",
) -> Dict[str, Any]:
    """Renders, validates, checks 250/day cap & live-send gate, and sends ONLY when explicitly unlocked."""
    rendered = render_and_validate_sequence_email(div, tag, step, recipient_email, nickname=nickname)

    cap_ok, cap_reason = check_brevo_daily_shared_cap(
        sent_today_total=sent_today_total,
        requested_count=1,
        lane="P2_CALCULATOR_TAG_SEQ",
        lane_sent_today=lane_sent_today,
    )
    if not cap_ok:
        return {"ok": False, "dispatched": False, "dry_run": not live_send, "blocked_reason": cap_reason, "rendered": rendered}

    env_confirm = os.environ.get("BREVO_LIVE_SEND_CONFIRM_TOKEN", "").strip()
    send_ok, send_reason = assert_safe_send_gate(
        recipient_email=recipient_email,
        live_send=live_send,
        confirm_live_token=confirm_live_token,
        expected_live_token=env_confirm,
        is_test_run=is_test_run,
        internal_test_allowlist=internal_test_allowlist,
    )
    if not send_ok:
        return {
            "ok": True if send_reason == "dry_run_mode_active_live_send_disabled" else False,
            "dispatched": False,
            "dry_run": True,
            "gate_reason": send_reason,
            "rendered": rendered,
        }

    api_key = (brevo_api_key or os.environ.get("BREVO_API_KEY", "")).strip()
    if not api_key:
        return {"ok": False, "dispatched": False, "dry_run": False, "blocked_reason": "missing_BREVO_API_KEY", "rendered": rendered}

    payload = {
        "sender": rendered["sender"],
        "to": [{"email": rendered["to"]}],
        "subject": rendered["subject"],
        "htmlContent": rendered["html_content"],
        "textContent": rendered["text_content"],
        "headers": {"List-Unsubscribe": f"<{rendered['unsubscribe_url']}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"},
        "tags": [rendered["div"], rendered["tag"], f"step_{rendered['step']}"],
    }
    req = urllib.request.Request(
        BREVO_API_ENDPOINT,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"api-key": api_key, "Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
    return {"ok": True, "dispatched": True, "dry_run": False, "brevo_response": body, "gate_reason": send_reason}


def validate_all_templates() -> Dict[str, Any]:
    """Deterministic self-audit across all 4 divisions x 3 tags x 4 emails = 48 templates."""
    total = 0
    by_div: Dict[str, int] = {}
    for div_u, tag_map in CALCULATOR_TAG_SEQUENCES.items():
        for tag, seq in tag_map.items():
            assert 3 <= len(seq) <= 5, f"{div_u}/{tag} sequence must have 3~5 emails, got {len(seq)}"
            for item in seq:
                rendered = render_and_validate_sequence_email(
                    div=div_u,
                    tag=tag,
                    step=int(item["step"]),
                    recipient_email="member.preview@gmail.com",
                    nickname="테스트" if div_u == "KFK" else ("田中" if div_u == "GBA" else "Alex"),
                )
                assert rendered["ok"] is True
                total += 1
                by_div[div_u] = by_div.get(div_u, 0) + 1
    return {"ok": True, "total_templates_verified": total, "by_div": by_div, "daily_shared_cap": BREVO_DAILY_SHARED_CAP}


def main() -> int:
    parser = argparse.ArgumentParser(description="Brevo Calculator Tag Sequences (Default --dry-run, Safe Live-Send Gate)")
    parser.add_argument("--validate-all", action="store_true", help="Validate all 48 tag-sequence templates offline")
    parser.add_argument("--dry-run", action="store_true", default=DEFAULT_DRY_RUN, help="Default safe dry-run mode (no emails sent)")
    parser.add_argument("--live-send", action="store_true", default=False, help="Explicitly unlock live Brevo API dispatch")
    parser.add_argument("--confirm-live-token", type=str, default="", help="Must match BREVO_LIVE_SEND_CONFIRM_TOKEN for live dispatch")
    parser.add_argument("--div", type=str, default="TOM")
    parser.add_argument("--tag", type=str, default="tom_sorr_crash_gap")
    parser.add_argument("--step", type=int, default=1)
    parser.add_argument("--to", type=str, default="member.preview@gmail.com")
    args = parser.parse_args()

    if args.validate_all:
        rep = validate_all_templates()
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0

    live = bool(args.live_send) and (not bool(args.dry_run) or bool(args.confirm_live_token))
    res = dispatch_sequence_email(
        div=args.div,
        tag=args.tag,
        step=args.step,
        recipient_email=args.to,
        live_send=live,
        confirm_live_token=args.confirm_live_token,
        is_test_run=not live,
    )
    print(json.dumps({k: v for k, v in res.items() if k != "rendered"}, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
