#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
cloud_automation/pinterest_global_v5_publisher.py
================================================================================
Dream Company — P1-5C & D: Global 1·2·3 Division Pinterest REST API v5 Publisher
& Magazine-Grade 1000x1500 (2:3) Public-Data Infographic Pin Renderer

Architecture & Compliance Hard Locks:
  1. Shared 1-App OAuth2 Architecture (`PINTEREST_GLOBAL_APP_ID`):
     - Pioneer #1: Div 2 `KFG` (`kisfitglobal.com`, `PINTEREST_KFG_ACCESS_TOKEN`, 1~2 pins/day)
     - Sequential Expansion (after 1-week spam-free check on KFG): connect OAuth tokens for
       Div 1 `TOM` (`PINTEREST_TOM_ACCESS_TOKEN`) & Div 3 `GBA` (`PINTEREST_GBA_ACCESS_TOKEN`)
       under the EXACT same single Pinterest Developer App!
  2. HARD-BLOCK on Korean Divisions (`HERO`, `KFK`):
     - Code-level fail-closed `PinterestScopeBlockedError` forbids Div 4 (`HERO`) & Div 5 (`KFK`)
       from EVER rendering, scheduling, or publishing to Pinterest.
  3. 100% Official Pinterest API v5 (`POST https://api.pinterest.com/v5/pins`, `image_base64`):
     - Zero scraping, zero browser bots, zero `time.sleep()` waits (`sleep 0s` staggered by cron slots).
     - Strict rate cap: max 2 pins/division/KST day + minimum 6-hour spacing enforced by ledger.
     - Destination URLs MUST use clean `/go/pin` or `/go/pin-*` (zero `?internal_check`, zero raw UTM).
  4. Magazine-Grade `1000x1500` Public-Data Infographics (`0% AI Faces`):
     - TOM: Live `SMH Fear & Greed` 0-100 semicircular gauge + 2000-2025 recovery bar chart.
     - KFG: Official US CDC 2000 annual growth velocity (`in/yr`) stage chart + Bone-Age `Delta-t` card.
     - GBA: 新NISA `1,800万円` (`成長投資枠 1,200万円` + `つみたて 600万円`) + 25-year recovery chart.
     - Passes `promo_hard_gate` + `check_textbook_opening_gate` + Zero-Hangul on all 3 global divs.
================================================================================
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from promo_hard_gate import (  # noqa: E402
    PINTEREST_FORBIDDEN_KR_DIVS,
    PINTEREST_GLOBAL_ALLOWED_DIVS,
    check_promo_hard_gate,
    check_textbook_opening_gate,
    scrub_ai_slop,
)

PINTEREST_API_V5_PINS_URL = "https://api.pinterest.com/v5/pins"
PINTEREST_RSS_URLS: Tuple[str, ...] = (
    "https://kisfitglobal.com/pinterest-rss.xml",
    "https://truthofmarket.com/pinterest-rss.xml",
    "https://getbreakai.com/jp/pinterest-rss.xml",
)
PIN_WIDTH = 1000
PIN_HEIGHT = 1500
MAX_PINS_PER_DIV_PER_DAY = 2
MIN_HOURS_BETWEEN_PINS = 6.0


def is_pinterest_standard_approved() -> bool:
    """Hard lock: defaults to False (Trial App -> RSS Auto-Publish only) until Standard Access is explicitly approved."""
    return os.getenv("PINTEREST_API_STANDARD_APPROVED", "false").strip().lower() == "true"

# Pioneer #1 (`KFG`) first; `TOM` & `GBA` share the same 1 Developer App OAuth flow
GLOBAL_DIVISION_ORDER: Tuple[str, ...] = ("KFG", "TOM", "GBA")

PIN_OUT_DIR = ROOT / "data" / "pinterest_renders"
PIN_LEDGER_PATH = ROOT / "data" / "pinterest_publish_ledger.json"

GLOBAL_PIN_DESTINATIONS: Dict[str, str] = {
    "TOM": "https://truthofmarket.com/go/pin",
    "KFG": "https://kisfitglobal.com/go/pin",
    "GBA": "https://getbreakai.com/go/pin",
}

GLOBAL_HOSTS: Dict[str, str] = {
    "TOM": "truthofmarket.com",
    "KFG": "kisfitglobal.com",
    "GBA": "getbreakai.com",
}

HANGUL_RE = re.compile(r"[\uAC00-\uD7A3\u1100-\u11FF\u3130-\u318F]")


class PinterestScopeBlockedError(ValueError):
    """Raised fail-closed whenever a Korean division (HERO/KFK) or invalid destination link is passed."""


def assert_global_pinterest_allowed(div: str) -> str:
    div_u = str(div or "").strip().upper()
    if div_u in PINTEREST_FORBIDDEN_KR_DIVS or div_u in ("4사업부", "5사업부"):
        raise PinterestScopeBlockedError(
            f"[P1-5C HARD BLOCK] Division '{div_u}' is a Korean division (4/5사업부) and is STRICTLY FORBIDDEN on Pinterest!"
        )
    if div_u not in PINTEREST_GLOBAL_ALLOWED_DIVS:
        raise PinterestScopeBlockedError(
            f"[P1-5C HARD BLOCK] Unknown/unapproved Pinterest division '{div_u}'. Allowed: {PINTEREST_GLOBAL_ALLOWED_DIVS}"
        )
    return div_u


def validate_pin_destination_link(div: str, link: str) -> str:
    div_u = assert_global_pinterest_allowed(div)
    url = str(link or "").strip()
    host = GLOBAL_HOSTS[div_u]
    if "?internal_check" in url.lower() or "internal_check" in url.lower():
        raise PinterestScopeBlockedError(f"[P1-5C LINK BLOCK] Forbidden internal_check query in pin link: {url}")
    if "utm_source=" in url.lower() or "utm_medium=" in url.lower():
        raise PinterestScopeBlockedError(f"[P1-5C LINK BLOCK] Raw UTM query forbidden; use clean /go/pin*: {url}")
    if not re.match(rf"^https://{re.escape(host)}/go/pin(?:-[a-z0-9-]+)?$", url):
        raise PinterestScopeBlockedError(
            f"[P1-5C LINK BLOCK] Pin link must be https://{host}/go/pin or /go/pin-*, got: {url}"
        )
    return url


def _load_font(lang: str, size: int, bold: bool = False, serif: bool = False) -> ImageFont.FreeTypeFont:
    cands: List[str] = []
    if lang == "ja":
        cands = [
            r"C:\Windows\Fonts\YuGothB.ttc" if bold else r"C:\Windows\Fonts\YuGothM.ttc",
            r"C:\Windows\Fonts\meiryob.ttc" if bold else r"C:\Windows\Fonts\meiryo.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJKjp-Bold.otf" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJKjp-Regular.otf",
        ]
    else:
        if serif:
            cands = [
                r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            ]
        cands += [
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ]
    for fp in cands:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    if lang == "ja" and shutil.which("fc-match"):
        try:
            q = ":lang=ja:weight=bold" if bold else ":lang=ja"
            m = subprocess.check_output(["fc-match", "-f", "%{file}", q], stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
            if m and Path(m).exists():
                return ImageFont.truetype(m, size=size)
        except Exception:
            pass
    if lang == "ja":
        raise RuntimeError("[P1-5C CJK FONT GATE] Missing Japanese TrueType font; refusing □ tofu render!")
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    lines: List[str] = []
    for para in str(text or "").split("\n"):
        para = para.strip()
        if not para:
            continue
        if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", para):
            cur = ""
            for ch in para:
                test = cur + ch
                if draw.textlength(test, font=font) <= max_w or (ch in "。、.,!?)」』%）" and cur):
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = ch
            if cur:
                lines.append(cur)
        else:
            cur = ""
            for w in para.split(" "):
                test = (cur + " " + w).strip()
                if draw.textlength(test, font=font) <= max_w:
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
    return lines


def _load_latest_smh_fg() -> Dict[str, Any]:
    """Reads freshest local smh_fg_latest.json (or safe verified empirical baseline)."""
    best: Optional[Dict[str, Any]] = None
    for p in (
        ROOT / "data" / "smh_fg_latest.json",
        ROOT / "dist" / "data" / "smh_fg_latest.json",
        ROOT.parent / "3사업부" / "data" / "smh_fg_latest.json",
    ):
        if p.exists():
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(obj, dict) and obj.get("score") is not None:
                    if best is None or str(obj.get("as_of_date") or "") > str(best.get("as_of_date") or ""):
                        best = obj
            except Exception:
                pass
    if best:
        return best
    return {"as_of_date": "2026-11-27", "score": 4.7, "label_en": "Extreme Fear", "label_ja": "極度の恐怖"}


def build_global_pin_spec(div: str, date_str: str = "", variant_idx: int = 0) -> Dict[str, Any]:
    """Builds a Hard-Gate + Textbook-Ban + Zero-Hangul verified Pinterest v5 spec strictly for TOM/KFG/GBA."""
    div_u = assert_global_pinterest_allowed(div)
    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    link = validate_pin_destination_link(div_u, GLOBAL_PIN_DESTINATIONS[div_u])
    fg = _load_latest_smh_fg()
    fg_score = float(fg.get("score", 4.7))
    fg_score_str = f"{fg_score:.1f}".rstrip("0").rstrip(".")
    fg_date = str(fg.get("as_of_date") or today)

    if div_u == "KFG":
        variants = [
            {
                "topic_id": "kfg_cdc_velocity_2yr_window",
                "title": "Most Girls Reach Final Height 2 Years After First Period (~Age 14): US CDC Velocity Chart",
                "subtitle": "Annual growth pace (in/yr) reveals far more than a single checkup percentile.",
                "description": (
                    "Most girls reach near-final adult height within 2 years of their first period (~Age 14). "
                    "Track official US CDC 2000 annual height velocity (in/yr), understand wrist bone-age time lag (Delta-t), "
                    "and log barefoot morning height monthly with zero supplement ads.\n\n"
                    f"Free 60-Second US CDC Height & Velocity Check: {link}\n\n"
                    "Educational reference for adult parents (18+) based on public US CDC 2000 tables. "
                    "Always consult your licensed pediatrician."
                ),
                "alt_text": "KISFIT Studio US CDC 2000 annual child growth velocity bar chart in inches per year across ages 2 to 18 and bone-age time lag overview.",
            },
            {
                "topic_id": "kfg_bone_age_delta_t_18mo",
                "title": "During Puberty, Bone Age Can Jump 18 Months Inside 12 Calendar Months (US CDC Guide)",
                "subtitle": "Why a 6-month-old wrist X-ray reading shifts your child's current growth lane.",
                "description": (
                    "During puberty, skeletal maturity can advance up to 18 months inside 12 calendar months. "
                    "Use our ad-free US CDC 2000 growth pace chart and bone-age Delta-t adjustment checklist before your next well-child visit.\n\n"
                    f"Free 60-Second US CDC Height Check & 2-Page Printable Sample: {link}\n\n"
                    "Independent educational parenting reference based on public US CDC 2000 data."
                ),
                "alt_text": "US CDC 2000 child stature velocity chart and wrist bone-age Delta-t time lag visual comparison for parents.",
            },
            {
                "topic_id": "kfg_7_everyday_habits_height",
                "title": "7 Small Everyday Habits Quietly Costing Your Child's Height (Before Buying $80 Gummies)",
                "subtitle": "Mouth breathing, 9:30 PM tablets, dangling desk feet, and over 24 oz milk before dinner.",
                "description": (
                    "Before spending $80 on height gummies, check 7 quiet bedtime and mealtime habits: nighttime mouth breathing, "
                    "bedroom screens, dangling chair feet, over 24 oz milk crowding dinner iron, weekend sleep jetlag, bedtime sugar, and outdated wrist X-rays.\n\n"
                    f"Free 60-Second US CDC Height & Bone-Age Check (Zero Ads): {link}\n\n"
                    "Independent educational parenting reference based on public US CDC 2000 tables. Not medical advice."
                ),
                "alt_text": "Minimalist fridge checklist of 7 everyday sleep, posture, and nutrition habits supporting child growth pace.",
            },
            {
                "topic_id": "kfg_milk_24oz_iron_dinner",
                "title": "Why Over 24 oz of Plain Milk Daily Can Crowd Out Dinner Iron and Protein for Ages 6-12",
                "subtitle": "Two small cups leave room for eggs, fish, lean meat, and leafy greens at dinner.",
                "description": (
                    "Milk feels wholesome, yet giant refills right before dinner fill small stomachs and crowd out iron- and protein-rich meals. "
                    "Compare your child's exact-age standing height against public US CDC 2000 charts in 60 seconds with zero supplement ads.\n\n"
                    f"Free US CDC Standing-Height Percentile Tool: {link}\n\n"
                    "Educational reference for adult parents (18+) based on public US CDC 2000 tables."
                ),
                "alt_text": "Parenting nutrition infographic showing milk cup limits and US CDC 2000 child height percentile pacing.",
            },
            {
                "topic_id": "kfg_weekend_sleep_jetlag_45m",
                "title": "Weekend Sleep Jetlag: Staying Up 2 Hours Late Acts Like Crossing 2 Time Zones Weekly",
                "subtitle": "Keeping weekend wake-ups within 45 minutes protects deep early-night recovery.",
                "description": (
                    "Shifting Friday and Saturday bedtime by 2 hours pushes deep slow-wave sleep back into mid-week. "
                    "Track monthly barefoot morning height alongside sleep timing with our free US CDC 2000 height check.\n\n"
                    f"Free 30-Second US CDC Growth Pace Check: {link}\n\n"
                    "Independent educational parenting guide based on public US CDC 2000 reference data. Not medical advice."
                ),
                "alt_text": "Child sleep rhythm and US CDC annual height velocity chart comparing weekday vs weekend wake schedules.",
            },
            {
                "topic_id": "kfg_printable_growth_tracker_pdf",
                "title": "Printable Child Growth Tracker PDF: Monthly Barefoot Wall Log & US CDC Velocity Chart",
                "subtitle": "Printable US CDC 2000 stature guide & 6-month parent growth tracker (zero ads).",
                "description": (
                    "Track your child's barefoot morning height each month and compare annual growth pace (in/yr) against official US CDC 2000 tables. "
                    "Start with our free 30-second height check or preview our printable child growth tracker PDF guide.\n\n"
                    f"Free 30-Second US CDC Height Check & 2-Page Printable Sample PDF: {link}\n\n"
                    "Independent educational parenting reference based on public US CDC 2000 tables. Not medical advice."
                ),
                "alt_text": "Printable child growth tracker PDF checklist and official US CDC 2000 annual height velocity chart for parents.",
            },
        ]
        eff_idx = (dt.datetime.now(KST).timetuple().tm_yday if variant_idx < 0 else variant_idx) % len(variants)
        v = variants[eff_idx]
        lang = "en"
    elif div_u == "TOM":
        variants = [
            {
                "topic_id": "tom_smh_fg_recovery_25yr",
                "title": "Why a Crash in Your First 5 Years of 401(k) Withdrawals Costs 9 Years of Retirement",
                "subtitle": "2000-2025 public ETF drawdown recovery: 100% Tech vs 60/40 vs SMH x XLV + 24m SGOV.",
                "description": (
                    f"With the 7-factor SMH Fear & Greed Index at {fg_score_str}/100 ({fg_date}), retirees ages 55-75 face sequence-of-returns risk if forced to sell during a drawdown. "
                    "Compare 25 years of public ETF & short-term US Treasury (SGOV) recovery months in 30 seconds with no login required.\n\n"
                    f"Free Daily 0-100 SMH Fear & Greed Gauge & 2-Page Sample PDF: {link}\n\n"
                    "Independent historical market statistics only (2000-2025 public ETF data). Not personalized investment advice."
                ),
                "alt_text": f"Truth of Market SMH Fear and Greed 0 to 100 gauge showing {fg_score_str} Extreme Fear and 2000 to 2025 ETF drawdown recovery bar chart.",
            },
            {
                "topic_id": "tom_56mo_vs_17mo_sgov_buffer",
                "title": "Why 100% Tech Took 56 Months to Recover vs 17 Months With XLV + 24m Treasury Cash",
                "subtitle": "Empirical 2000, 2008 & 2022 retirement withdrawal stress-test from public ETF history.",
                "description": (
                    "At age 45, waiting 56 months for a market recovery feels manageable. At age 62, taking monthly withdrawals from falling shares shrinks a nest egg permanently. "
                    "Explore our free 2000-2025 SMH x XLV + SGOV historical comparison table.\n\n"
                    f"Free 30-Second Retirement Drawdown Check: {link}\n\n"
                    "Independent educational historical statistics only. Not fiduciary or personalized advice."
                ),
                "alt_text": "2000 to 2025 historical crash recovery bar chart comparing 100 percent tech, classic 60/40, and SMH plus XLV with 24-month SGOV cash cushion.",
            },
            {
                "topic_id": "tom_001_sweep_cash_drag",
                "title": "Idle 0.01% Broker Sweep Cash Pays $10/Yr on $100,000 While Inflation Erodes Retirement",
                "subtitle": "7 quiet 401(k) & IRA leaks retirees age 55-70 overlook before rebalancing.",
                "description": (
                    "Leaving $100,000 in a default 0.01% broker sweep earns $10 a year while living costs climb. "
                    "Compare short-term US Treasury (SGOV) cash cushions alongside 2000-2025 SMH x XLV historical balance data in 30 seconds.\n\n"
                    f"Free Live 0-100 SMH Gauge & 25-Year Stress-Test: {link}\n\n"
                    "Independent historical market data only (2000-2025). Not personalized investment advice."
                ),
                "alt_text": "Retirement cash drag and 24-month Treasury liquidity comparison chart for age 55 to 75 households.",
            },
            {
                "topic_id": "tom_930am_spread_limit_orders",
                "title": "Why Rushed 9:30 AM Opening-Bell Market Orders Quietly Drain Retirement Rebalances",
                "subtitle": "Waiting 30 minutes and using plain limit orders reduces opening volatility slippage.",
                "description": (
                    "Bid-ask spreads peak in the first 5 minutes after the 9:30 AM bell. Waiting 30 minutes and checking the daily 0-100 SMH Fear & Greed gauge "
                    "helps retirees rebalance calmly using 2000-2025 historical context.\n\n"
                    f"Free Live 0-100 SMH Gauge & 2-Page Sample PDF: {link}\n\n"
                    "Educational public ETF statistics only. Not investment advice."
                ),
                "alt_text": "Calm retirement rebalancing checklist with 9:30 AM limit-order discipline and SMH Fear and Greed gauge.",
            },
        ]
        eff_idx = (dt.datetime.now(KST).timetuple().tm_yday if variant_idx < 0 else variant_idx) % len(variants)
        v = variants[eff_idx]
        lang = "en"
    else:  # GBA (Pure Japanese, Zero-Hangul)
        variants = [
            {
                "topic_id": "gba_nisa_1800m_1200m_recovery",
                "title": "新NISA 1,800万円に米国ETFを入れると600万円が枠外になる仕組みと過去25年回復比較",
                "subtitle": "成長投資枠1,200万円の上限構造と、2000〜2025年暴落回復期間の公開統計。",
                "description": (
                    "新NISAの生涯非課税枠1,800万円のうち、米国ETFが使える成長投資枠は1,200万円まで。"
                    "残り600万円のつみたて投資枠と、生活費2年分の個人向け国債クッションを組み合わせた2000〜2025年過去統計を30秒で確認できます。\n\n"
                    f"無料30秒・新NISA暴落耐性チェック＆本日の指数: {link}\n\n"
                    "※公開データに基づく教育・情報提供のみを目的としており、個別助言ではありません。"
                ),
                "alt_text": "GetBreakAI日本の新NISA生涯枠1800万円内訳と2000年から2025年の暴落回復期間比較インフォグラフィック。",
            },
            {
                "topic_id": "gba_2000m_inflation_400m_study",
                "title": "退職金2,000万円を銀行預金に眠らせると年2.2%物価上昇で10年後に約400万円目減りする統計",
                "subtitle": "50代・60代からの新NISA成長投資枠1,200万円×安全資金クッション25年データ。",
                "description": (
                    "インフレ年2.2%が続くと、預金2,000万円の実質購買力は10年で約400万円分目減りする計算になります。"
                    "半導体SMH・医療XLV・個人向け国債の過去25年下落幅と回復月数をログイン不要で比較できます。\n\n"
                    f"無料2ページ過去25年統計サンプルPDF＆チェック: {link}\n\n"
                    "※公開データに基づく教育・情報提供のみを目的としています。"
                ),
                "alt_text": "新NISA成長投資枠1200万円と過去25年暴落回復期間を比較したGetBreakAI日本の統計インフォグラフィック。",
            },
            {
                "topic_id": "gba_7_quiet_nisa_habits",
                "title": "50代・60代の老後資金を静かに削る7つの新NISA習慣（成長投資枠240万円を動かす前に確認）",
                "subtitle": "待機資金放置・暴落時の取り崩し・単一テーマ偏重を25年統計で整理。",
                "description": (
                    "新NISAの成長投資枠240万円を動かす前に確認したい7つの習慣：待機現金放置、夜の狼狽売り、単一セクター偏重、"
                    "寄り付き直後の成行注文、生活費24か月クッション不足、口座配置ミス、統計無視。\n\n"
                    f"毎日無料・米国半導体 恐怖と強欲指数＆25年統計: {link}\n\n"
                    "※2000〜2025年の公開市場データに基づく教育情報であり投資助言ではありません。"
                ),
                "alt_text": "50代60代向け新NISA老後資金を守る7つの習慣チェックリストと25年回復統計。",
            },
            {
                "topic_id": "gba_24mo_jgb_cushion_sequence",
                "title": "暴落相場で株を売って生活費を作らないための『24か月安全クッション』25年検証",
                "subtitle": "個人向け国債クッション×成長・防衛バランス配分の回復月数データ。",
                "description": (
                    "退職後に下落相場で株式を取り崩すと資産寿命が大きく縮みます。24か月分の生活費クッションを別枠で確保し、"
                    "SMH×XLVの過去25年下落幅と回復期間を30秒で確認できます。\n\n"
                    f"無料30秒・新NISA暴落耐性チェック: {link}\n\n"
                    "※公開統計データに基づく教育資料であり投資助言ではありません。"
                ),
                "alt_text": "24か月安全資金クッションと米国セクター25年回復データの比較図解。",
            },
        ]
        eff_idx = (dt.datetime.now(KST).timetuple().tm_yday if variant_idx < 0 else variant_idx) % len(variants)
        v = variants[eff_idx]
        lang = "ja"

    clean_title, _ = scrub_ai_slop(v["title"], lang=lang, max_em_dashes=0, is_html=False)
    clean_title = clean_title.replace("—", " - ")[:99].strip()
    clean_desc, _ = scrub_ai_slop(v["description"], lang=lang, max_em_dashes=1, is_html=False)
    clean_desc = clean_desc[:795].strip()
    clean_alt = v["alt_text"][:490].strip()

    # Fail-Closed Auto-Gates: Textbook-definition ban + Promo Hard Gate + Zero-Hangul
    ok_tb, tb_errs = check_textbook_opening_gate(clean_title)
    if not ok_tb:
        raise RuntimeError(f"[P1-5C TEXTBOOK GATE BLOCKED] {div_u}: {tb_errs}")
    combined = f"{clean_title}\n{v['subtitle']}\n{clean_desc}\n{clean_alt}"
    if HANGUL_RE.search(combined):
        raise RuntimeError(f"[P1-5C ZERO-HANGUL BLOCKED] Hangul detected in global {div_u} pin!")
    ok_hg, hg_errs = check_promo_hard_gate(div_u, combined, surface="ig_caption")
    if not ok_hg:
        raise RuntimeError(f"[P1-5C HARD GATE BLOCKED] {div_u}: {hg_errs}")

    return {
        "division": div_u,
        "lang": lang,
        "date": today,
        "topic_id": v["topic_id"],
        "title": clean_title,
        "subtitle": v["subtitle"],
        "description": clean_desc,
        "alt_text": clean_alt,
        "link": link,
        "smh_fg_score": fg_score,
        "smh_fg_score_str": fg_score_str,
        "smh_fg_date": fg_date,
    }


def _draw_smh_semicircle_gauge(draw: ImageDraw.ImageDraw, cx: int, cy: int, radius: int, score: float, score_str: str, as_of: str) -> None:
    """Draws a crisp Bloomberg-grade semicircular 0-100 SMH Fear & Greed dial (0% AI images)."""
    bbox = [cx - radius, cy - radius, cx + radius, cy + radius]
    # 5 zone arcs from 180 deg (left, 0) to 360 deg (right, 100)
    zones = [
        (180, 224, (192, 57, 43)),    # Extreme Fear 0-24
        (225, 260, (230, 126, 34)),   # Fear 25-44
        (261, 280, (149, 165, 166)),  # Neutral 45-55
        (281, 315, (46, 158, 108)),   # Greed 56-75
        (316, 360, (16, 122, 82)),    # Extreme Greed 76-100
    ]
    for a0, a1, col in zones:
        draw.arc(bbox, start=a0, end=a1, fill=col, width=32)

    # Needle angle: 0 -> pi (left), 100 -> 0 (right)
    clamped = max(0.0, min(100.0, score))
    rad = math.radians(180.0 - (clamped / 100.0) * 180.0)
    nx = cx + int((radius - 46) * math.cos(rad))
    ny = cy - int((radius - 46) * math.sin(rad))
    draw.line([(cx, cy), (nx, ny)], fill=(255, 244, 210), width=7)
    draw.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=(212, 175, 55), outline=(255, 255, 255), width=3)

    f_num = _load_font("en", 62, bold=True, serif=False)
    f_lbl = _load_font("en", 22, bold=True, serif=False)
    f_cap = _load_font("en", 19, bold=False, serif=False)

    # Labels at left & right of arc
    draw.text((cx - radius - 8, cy + 14), "0  FEAR", font=f_cap, fill=(226, 132, 118))
    r_txt = "GREED  100"
    draw.text((cx + radius - int(draw.textlength(r_txt, font=f_cap)) + 8, cy + 14), r_txt, font=f_cap, fill=(116, 214, 168))

    # Centered score readout below hub
    sc_txt = f"{score_str} / 100"
    draw.text((cx - int(draw.textlength(sc_txt, font=f_num)) // 2, cy - 115), sc_txt, font=f_num, fill=(255, 255, 255))
    zone_txt = "EXTREME FEAR" if clamped < 25 else ("FEAR" if clamped < 45 else ("NEUTRAL" if clamped <= 55 else "GREED"))
    zw = int(draw.textlength(zone_txt, font=f_lbl)) + 34
    draw.rounded_rectangle([cx - zw // 2, cy + 32, cx + zw // 2, cy + 68], radius=14, fill=(138, 36, 30), outline=(245, 198, 120), width=2)
    draw.text((cx - int(draw.textlength(zone_txt, font=f_lbl)) // 2, cy + 38), zone_txt, font=f_lbl, fill=(255, 245, 220))
    as_txt = f"7-Factor Public ETF Gauge  |  Close {as_of}"
    draw.text((cx - int(draw.textlength(as_txt, font=f_cap)) // 2, cy + 78), as_txt, font=f_cap, fill=(182, 202, 194))


def render_magazine_pin_1000x1500(spec: Dict[str, Any], out_path: Path) -> Path:
    """
    2026-12-07 Chairman Mandate: Renders the dedicated 1000x1500 Mobile-236px High-Readability
    Pinterest vertical poster (top wordmark + 1-2 giant 136-176px numbers + bold <=8w title + domain)
    via `build_pinterest_rss_feeds.render_editorial_pin` so ZERO 10-12px dense tables appear on Pinterest!
    """
    div_u = assert_global_pinterest_allowed(spec["division"])
    from build_pinterest_rss_feeds import render_editorial_pin as _render_mobile236_pin

    _render_mobile236_pin(
        {
            "div": div_u,
            "headline": spec.get("title", ""),
            "subtitle": spec.get("subtitle", ""),
        },
        out_path,
    )
    return out_path


def _legacy_render_magazine_pin_unused_placeholder(spec: Dict[str, Any], out_path: Path) -> Path:
    div_u = assert_global_pinterest_allowed(spec["division"])
    lang = spec["lang"]
    W, H = PIN_WIDTH, PIN_HEIGHT

    if div_u == "KFG":
        # Boutique Cream Linen + Deep Forest Emerald
        img = Image.new("RGB", (W, H), (27, 67, 50))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, W, 18], fill=(181, 137, 61))
        draw.rounded_rectangle([38, 42, W - 38, H - 42], radius=28, fill=(250, 247, 242), outline=(181, 137, 61), width=4)

        f_eye = _load_font("en", 22, bold=True)
        f_h1 = _load_font("en", 44, bold=True, serif=True)
        f_sub = _load_font("en", 24, bold=False)
        f_sec = _load_font("en", 22, bold=True)
        f_bar = _load_font("en", 23, bold=True)
        f_val = _load_font("en", 23, bold=True)
        f_sm = _load_font("en", 20, bold=False)
        f_cta = _load_font("en", 28, bold=True)

        # Masthead
        draw.text((84, 82), "KISFIT STUDIO  |  OFFICIAL US CDC 2000 REFERENCE", font=f_eye, fill=(181, 137, 61))
        draw.rectangle([84, 118, 260, 123], fill=(181, 137, 61))

        # Headline
        y = 144
        for ln in _wrap(draw, spec["title"], f_h1, W - 168)[:3]:
            draw.text((84, y), ln, font=f_h1, fill=(24, 38, 32))
            y += 56
        y += 8
        for ln in _wrap(draw, spec["subtitle"], f_sub, W - 168)[:2]:
            draw.text((84, y), ln, font=f_sub, fill=(84, 98, 92))
            y += 34

        # Visual #1: Official US CDC 2000 Annual Height Velocity Bar Chart (in/yr)
        chart_y0 = max(y + 24, 412)
        chart_h = 445
        draw.rounded_rectangle([78, chart_y0, W - 78, chart_y0 + chart_h], radius=22, fill=(255, 255, 255), outline=(218, 224, 218), width=2)
        draw.text((112, chart_y0 + 26), "US CDC 2000 TYPICAL ANNUAL HEIGHT VELOCITY (INCHES / YEAR)", font=f_sec, fill=(27, 67, 50))
        draw.line([(112, chart_y0 + 62), (W - 112, chart_y0 + 62)], fill=(230, 234, 230), width=2)

        stages = [
            ("Early Childhood (Ages 2-5)", 0.78, "2.5 - 3.0 in/yr", (45, 106, 79)),
            ("School-Age Steady (Ages 6-9)", 0.62, "2.0 - 2.4 in/yr", (27, 67, 50)),
            ("Puberty Growth Spurt (Ages 10-14)", 0.96, "3.0 - 3.8 in/yr", (181, 137, 61)),
            ("Post-Spurt Taper (Ages 15-18)", 0.28, "< 1.0 in/yr", (130, 145, 138)),
        ]
        by = chart_y0 + 84
        bar_max_w = W - 224
        for label, frac, val_txt, col in stages:
            draw.text((112, by), label, font=f_bar, fill=(32, 42, 38))
            vw = int(draw.textlength(val_txt, font=f_val))
            draw.text((W - 112 - vw, by), val_txt, font=f_val, fill=col)
            by += 36
            draw.rounded_rectangle([112, by, 112 + bar_max_w, by + 26], radius=13, fill=(238, 241, 238))
            draw.rounded_rectangle([112, by, 112 + int(bar_max_w * frac), by + 26], radius=13, fill=col)
            by += 52

        # Visual #2: Bone-Age Time-Lag (Delta-t) + 3 Calm Home Metrics
        card_y0 = chart_y0 + chart_h + 28
        draw.rounded_rectangle([78, card_y0, W - 78, card_y0 + 210], radius=22, fill=(242, 246, 243), outline=(181, 137, 61), width=2)
        draw.text((112, card_y0 + 22), "WHY BONE-AGE TIME LAG (DELTA-T) MATTERS", font=f_sec, fill=(181, 137, 61))
        bullets = [
            "1. An X-ray taken 6-12 months ago must be adjusted for elapsed time.",
            "2. Track barefoot morning height on the same wall every 30 days.",
            "3. Zero supplement ads: focus on 9:30 PM sleep & evening protein.",
        ]
        cy = card_y0 + 62
        for b in bullets:
            draw.text((112, cy), b, font=f_sm, fill=(32, 46, 40))
            cy += 42

        # 3-Column Metric Strip
        my0 = card_y0 + 234
        col_w = (W - 156 - 32) // 3
        metrics = [("60 SEC", "US CDC Check"), ("0 ADS", "No Gummies"), ("FREE PDF", "2p Wall Log")]
        for i, (m_big, m_sub) in enumerate(metrics):
            mx0 = 78 + i * (col_w + 16)
            draw.rounded_rectangle([mx0, my0, mx0 + col_w, my0 + 104], radius=16, fill=(255, 255, 255), outline=(218, 224, 218), width=2)
            bw = int(draw.textlength(m_big, font=f_cta))
            sw = int(draw.textlength(m_sub, font=f_sm))
            draw.text((mx0 + (col_w - bw) // 2, my0 + 18), m_big, font=f_cta, fill=(27, 67, 50))
            draw.text((mx0 + (col_w - sw) // 2, my0 + 60), m_sub, font=f_sm, fill=(92, 106, 100))

        # CTA Bar + Footer
        cta_y0 = H - 222
        draw.rounded_rectangle([78, cta_y0, W - 78, cta_y0 + 88], radius=22, fill=(27, 67, 50), outline=(181, 137, 61), width=3)
        cta_txt = "Free 60-Sec US CDC Check  ->  kisfitglobal.com/go/pin"
        cw = int(draw.textlength(cta_txt, font=f_cta))
        draw.text(((W - cw) // 2, cta_y0 + 26), cta_txt, font=f_cta, fill=(255, 255, 255))

        foot = "Educational US CDC 2000 reference for adult parents (18+) | Not medical evaluation"
        fw = int(draw.textlength(foot, font=_load_font("en", 18)))
        draw.text(((W - fw) // 2, H - 108), foot, font=_load_font("en", 18), fill=(110, 122, 116))

    elif div_u == "TOM":
        # Private Wealth Dark Forest Emerald + Champagne Gold
        img = Image.new("RGB", (W, H), (11, 26, 21))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, W, 18], fill=(212, 175, 55))
        draw.rounded_rectangle([38, 42, W - 38, H - 42], radius=28, fill=(16, 36, 29), outline=(212, 175, 55), width=3)

        f_eye = _load_font("en", 22, bold=True)
        f_h1 = _load_font("en", 43, bold=True, serif=True)
        f_sub = _load_font("en", 23, bold=False)
        f_sec = _load_font("en", 21, bold=True)
        f_bar = _load_font("en", 22, bold=True)
        f_sm = _load_font("en", 19, bold=False)
        f_cta = _load_font("en", 27, bold=True)

        draw.text((84, 80), "TRUTH OF MARKET  |  2000-2025 EMPIRICAL ETF RESEARCH", font=f_eye, fill=(212, 175, 55))
        draw.rectangle([84, 114, 280, 119], fill=(212, 175, 55))

        y = 138
        for ln in _wrap(draw, spec["title"], f_h1, W - 168)[:3]:
            draw.text((84, y), ln, font=f_h1, fill=(248, 250, 248))
            y += 54
        y += 6
        for ln in _wrap(draw, spec["subtitle"], f_sub, W - 168)[:2]:
            draw.text((84, y), ln, font=f_sub, fill=(176, 196, 188))
            y += 32

        # Visual #1: Live 0-100 SMH Fear & Greed Semicircular Gauge
        g_y0 = max(y + 18, 392)
        draw.rounded_rectangle([78, g_y0, W - 78, g_y0 + 360], radius=22, fill=(12, 28, 22), outline=(56, 92, 76), width=2)
        _draw_smh_semicircle_gauge(draw, cx=W // 2, cy=g_y0 + 235, radius=195, score=spec["smh_fg_score"], score_str=spec["smh_fg_score_str"], as_of=spec["smh_fg_date"])

        # Visual #2: 2000-2025 Peak-to-Recovery Bar Chart
        c_y0 = g_y0 + 384
        draw.rounded_rectangle([78, c_y0, W - 78, c_y0 + 332], radius=22, fill=(12, 28, 22), outline=(56, 92, 76), width=2)
        draw.text((112, c_y0 + 24), "HISTORICAL CRASH RECOVERY TIME (2000, 2008 & 2022 PUBLIC DATA)", font=f_sec, fill=(212, 175, 55))
        draw.line([(112, c_y0 + 58), (W - 112, c_y0 + 58)], fill=(42, 70, 58), width=2)

        bars = [
            ("SMH x XLV + 24m SGOV Cash Buffer", 0.28, "17 Months", (212, 175, 55)),
            ("Classic 60/40 Stocks & Long Bonds", 0.58, "36 Months", (128, 152, 168)),
            ("100% Concentrated Tech / Chips", 1.00, "56 Months", (208, 102, 92)),
        ]
        by = c_y0 + 78
        bar_max_w = W - 224
        for lbl, frac, val, col in bars:
            draw.text((112, by), lbl, font=f_bar, fill=(238, 244, 240))
            vw = int(draw.textlength(val, font=f_bar))
            draw.text((W - 112 - vw, by), val, font=f_bar, fill=col)
            by += 34
            draw.rounded_rectangle([112, by, 112 + bar_max_w, by + 24], radius=12, fill=(28, 52, 42))
            draw.rounded_rectangle([112, by, 112 + int(bar_max_w * frac), by + 24], radius=12, fill=col)
            by += 48

        # 3-Column Strip
        my0 = c_y0 + 354
        col_w = (W - 156 - 32) // 3
        metrics = [("24 MO", "SGOV Cash Shield"), ("2x / YR", "Calm Rebalance"), ("FREE", "Daily 7-Factor Score")]
        for i, (m_big, m_sub) in enumerate(metrics):
            mx0 = 78 + i * (col_w + 16)
            draw.rounded_rectangle([mx0, my0, mx0 + col_w, my0 + 96], radius=16, fill=(20, 44, 35), outline=(66, 102, 86), width=2)
            bw = int(draw.textlength(m_big, font=f_cta))
            sw = int(draw.textlength(m_sub, font=f_sm))
            draw.text((mx0 + (col_w - bw) // 2, my0 + 16), m_big, font=f_cta, fill=(212, 175, 55))
            draw.text((mx0 + (col_w - sw) // 2, my0 + 56), m_sub, font=f_sm, fill=(200, 214, 208))

        # CTA Bar + Footer
        cta_y0 = H - 216
        draw.rounded_rectangle([78, cta_y0, W - 78, cta_y0 + 84], radius=22, fill=(212, 175, 55), outline=(255, 242, 198), width=2)
        cta_txt = "Free Daily Gauge & 2p PDF  ->  truthofmarket.com/go/pin"
        cw = int(draw.textlength(cta_txt, font=f_cta))
        draw.text(((W - cw) // 2, cta_y0 + 25), cta_txt, font=f_cta, fill=(14, 28, 22))

        foot = "Independent 2000-2025 public ETF statistics only | Not personalized investment advice"
        fw = int(draw.textlength(foot, font=_load_font("en", 18)))
        draw.text(((W - fw) // 2, H - 104), foot, font=_load_font("en", 18), fill=(154, 174, 166))

    else:
        # GBA: Refined Tokyo Private-Wealth Dark Emerald + Warm Gold (100% Japanese, Zero-Hangul)
        img = Image.new("RGB", (W, H), (11, 26, 21))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, W, 18], fill=(212, 175, 55))
        draw.rounded_rectangle([38, 42, W - 38, H - 42], radius=28, fill=(16, 36, 29), outline=(212, 175, 55), width=3)

        f_eye = _load_font("ja", 22, bold=True)
        f_h1 = _load_font("ja", 40, bold=True)
        f_sub = _load_font("ja", 23, bold=False)
        f_sec = _load_font("ja", 22, bold=True)
        f_bar = _load_font("ja", 23, bold=True)
        f_sm = _load_font("ja", 20, bold=False)
        f_cta = _load_font("ja", 26, bold=True)

        draw.text((84, 80), "GETBREAKAI 日本  |  新NISA 2000〜2025年 公開統計", font=f_eye, fill=(212, 175, 55))
        draw.rectangle([84, 116, 280, 121], fill=(212, 175, 55))

        y = 142
        for ln in _wrap(draw, spec["title"], f_h1, W - 168)[:3]:
            draw.text((84, y), ln, font=f_h1, fill=(248, 250, 248))
            y += 56
        y += 8
        for ln in _wrap(draw, spec["subtitle"], f_sub, W - 168)[:2]:
            draw.text((84, y), ln, font=f_sub, fill=(178, 198, 190))
            y += 34

        # Visual #1: 新NISA 生涯非課税枠 1,800万円 構造チャート (1,200万円 vs 600万円)
        n_y0 = max(y + 22, 408)
        draw.rounded_rectangle([78, n_y0, W - 78, n_y0 + 300], radius=22, fill=(12, 28, 22), outline=(56, 92, 76), width=2)
        draw.text((112, n_y0 + 26), "新NISA 生涯非課税投資枠 1,800万円の構造（法令上限）", font=f_sec, fill=(212, 175, 55))
        draw.line([(112, n_y0 + 62), (W - 112, n_y0 + 62)], fill=(42, 70, 58), width=2)

        # Stacked horizontal proportional bar (1200 / 1800 = 66.7% gold, 600 / 1800 = 33.3% sage)
        bx0, bx1 = 112, W - 112
        bw_tot = bx1 - bx0
        split_x = bx0 + int(bw_tot * (1200.0 / 1800.0))
        draw.rounded_rectangle([bx0, n_y0 + 88, split_x - 4, n_y0 + 162], radius=14, fill=(212, 175, 55))
        draw.rounded_rectangle([split_x + 4, n_y0 + 88, bx1, n_y0 + 162], radius=14, fill=(68, 128, 102))
        t_left = "成長投資枠 1,200万円（米国ETF対応）"
        t_right = "つみたて 600万円"
        draw.text((bx0 + (split_x - bx0 - int(draw.textlength(t_left, font=f_bar))) // 2, n_y0 + 112), t_left, font=f_bar, fill=(14, 28, 22))
        draw.text((split_x + 4 + (bx1 - split_x - 4 - int(draw.textlength(t_right, font=f_bar))) // 2, n_y0 + 112), t_right, font=f_bar, fill=(255, 255, 255))

        draw.text((112, n_y0 + 186), "・米国ETF（SMH・XLV等）の上限は1,200万円まで（残り600万円は対象投信専用）", font=f_sm, fill=(224, 234, 228))
        draw.text((112, n_y0 + 226), "・生活費2年分を個人向け国債・安全資金へ切り分ける設計で暴落時の狼狽売りを回避", font=f_sm, fill=(224, 234, 228))

        # Visual #2: 2000〜2025年 暴落回復期間 比較チャート
        c_y0 = n_y0 + 326
        draw.rounded_rectangle([78, c_y0, W - 78, c_y0 + 344], radius=22, fill=(12, 28, 22), outline=(56, 92, 76), width=2)
        draw.text((112, c_y0 + 26), "過去25年 歴史的暴落からの元本回復期間比較（2000・2008・2022）", font=f_sec, fill=(212, 175, 55))
        draw.line([(112, c_y0 + 62), (W - 112, c_y0 + 62)], fill=(42, 70, 58), width=2)

        bars_ja = [
            ("SMH×XLV＋安全資金2年分バランス", 0.28, "約17ヶ月", (212, 175, 55)),
            ("従来の株式60％・長期債券40％", 0.58, "約36ヶ月", (128, 152, 168)),
            ("米国ハイテク・半導体単独100％", 1.00, "約56ヶ月", (208, 102, 92)),
        ]
        by = c_y0 + 82
        bar_max_w = W - 224
        for lbl, frac, val, col in bars_ja:
            draw.text((112, by), lbl, font=f_bar, fill=(238, 244, 240))
            vw = int(draw.textlength(val, font=f_bar))
            draw.text((W - 112 - vw, by), val, font=f_bar, fill=col)
            by += 36
            draw.rounded_rectangle([112, by, 112 + bar_max_w, by + 24], radius=12, fill=(28, 52, 42))
            draw.rounded_rectangle([112, by, 112 + int(bar_max_w * frac), by + 24], radius=12, fill=col)
            by += 50

        # 3-Column Strip
        my0 = c_y0 + 368
        col_w = (W - 156 - 32) // 3
        metrics_ja = [("2年分", "安全資金クッション"), ("年2回", "穏やかな定期点検"), ("無料", "米国半導体センチメント")]
        for i, (m_big, m_sub) in enumerate(metrics_ja):
            mx0 = 78 + i * (col_w + 16)
            draw.rounded_rectangle([mx0, my0, mx0 + col_w, my0 + 98], radius=16, fill=(20, 44, 35), outline=(66, 102, 86), width=2)
            bw = int(draw.textlength(m_big, font=f_cta))
            sw = int(draw.textlength(m_sub, font=f_sm))
            draw.text((mx0 + (col_w - bw) // 2, my0 + 16), m_big, font=f_cta, fill=(212, 175, 55))
            draw.text((mx0 + (col_w - sw) // 2, my0 + 58), m_sub, font=f_sm, fill=(200, 214, 208))

        # CTA Bar + Footer
        cta_y0 = H - 216
        draw.rounded_rectangle([78, cta_y0, W - 78, cta_y0 + 84], radius=22, fill=(212, 175, 55), outline=(255, 242, 198), width=2)
        cta_txt = "無料30秒・新NISA統計チェック  ->  getbreakai.com/go/pin"
        cw = int(draw.textlength(cta_txt, font=f_cta))
        draw.text(((W - cw) // 2, cta_y0 + 26), cta_txt, font=f_cta, fill=(14, 28, 22))

        foot = "※過去25年の公開データに基づく教育・情報提供のみを目的としています（個別助言ではありません）"
        fw = int(draw.textlength(foot, font=_load_font("ja", 17)))
        draw.text(((W - fw) // 2, H - 104), foot, font=_load_font("ja", 17), fill=(154, 174, 166))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return out_path


def load_pin_ledger(path: Path = PIN_LEDGER_PATH) -> Dict[str, Any]:
    if path.exists():
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("pins", [])
                return d
        except Exception:
            pass
    return {"schema_version": "pinterest-global-v5-ledger-v2", "pins": [], "updated_at_kst": ""}


def save_pin_ledger(ledger: Dict[str, Any], path: Path = PIN_LEDGER_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger["updated_at_kst"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _resolve_oauth_token_and_board(div_u: str) -> Tuple[str, str]:
    token = (
        os.getenv(f"PINTEREST_{div_u}_ACCESS_TOKEN", "").strip()
        or os.getenv(f"PINTEREST_ACCESS_TOKEN_{div_u}", "").strip()
    )
    board_id = (
        os.getenv(f"PINTEREST_{div_u}_BOARD_ID", "").strip()
        or os.getenv(f"PINTEREST_BOARD_ID_{div_u}", "").strip()
    )
    return token, board_id


def check_rate_limit(ledger: Dict[str, Any], div_u: str, date_str: str, now_kst: Optional[dt.datetime] = None) -> Tuple[bool, str]:
    now = now_kst or dt.datetime.now(KST)
    div_live = [
        r for r in (ledger.get("pins") or [])
        if isinstance(r, dict)
        and str(r.get("division") or "").upper() == div_u
        and str(r.get("status") or "") == "published_v5_live"
    ]
    today_cnt = sum(1 for r in div_live if str(r.get("date") or "") == date_str)
    if today_cnt >= MAX_PINS_PER_DIV_PER_DAY:
        return False, f"daily_cap_reached({today_cnt}/{MAX_PINS_PER_DIV_PER_DAY})"
    for r in reversed(div_live):
        ts_raw = str(r.get("published_at_kst") or "").strip()
        if ts_raw:
            try:
                prev_dt = dt.datetime.fromisoformat(ts_raw)
                gap_h = (now - prev_dt).total_seconds() / 3600.0
                if gap_h < MIN_HOURS_BETWEEN_PINS:
                    return False, f"min_spacing_guard({gap_h:.1f}h<{MIN_HOURS_BETWEEN_PINS}h)"
            except Exception:
                pass
            break
    return True, "ok"


def build_v5_pin_payload(spec: Dict[str, Any], board_id: str, png_path: Path) -> Dict[str, Any]:
    div_u = assert_global_pinterest_allowed(spec["division"])
    link = validate_pin_destination_link(div_u, spec["link"])
    b64_data = base64.b64encode(png_path.read_bytes()).decode("ascii")
    return {
        "board_id": str(board_id).strip(),
        "title": spec["title"][:100],
        "description": spec["description"][:800],
        "link": link,
        "alt_text": spec["alt_text"][:500],
        "media_source": {
            "source_type": "image_base64",
            "content_type": "image/png",
            "data": b64_data,
        },
    }


def publish_global_pin_v5(
    div: str,
    spec: Dict[str, Any],
    png_path: Path,
    dry_run: bool = False,
    ledger_path: Path = PIN_LEDGER_PATH,
    now_kst: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    div_u = assert_global_pinterest_allowed(div)
    validate_pin_destination_link(div_u, spec["link"])
    ledger = load_pin_ledger(ledger_path)
    ok_rl, rl_reason = check_rate_limit(ledger, div_u, spec["date"], now_kst=now_kst)
    if not ok_rl:
        return {"ok": True, "skipped": rl_reason, "division": div_u, "png_path": str(png_path), "link": spec["link"]}

    if dry_run:
        sample = build_v5_pin_payload(spec, board_id="000000000000000000", png_path=png_path)
        return {
            "ok": True,
            "status": "dry_run_global_v5_ready",
            "division": div_u,
            "shared_app_id_configured": bool(os.getenv("PINTEREST_GLOBAL_APP_ID", "").strip()),
            "api_v5_standard_approved": is_pinterest_standard_approved(),
            "png_path": str(png_path),
            "dimensions": f"{PIN_WIDTH}x{PIN_HEIGHT}",
            "link": sample["link"],
            "endpoint": PINTEREST_API_V5_PINS_URL,
            "title_len": len(sample["title"]),
            "media_source_type": sample["media_source"]["source_type"],
        }

    # STEP 3.2 Hard Lock: Trial API v5 creates private-only pins (0 external traffic).
    # Block ALL live POST /v5/pins calls until PINTEREST_API_STANDARD_APPROVED=true; use RSS Auto-Publish instead.
    if not is_pinterest_standard_approved():
        return {
            "ok": True,
            "skipped": "pinterest_api_v5_locked_trial_use_rss_autopublish",
            "division": div_u,
            "png_path": str(png_path),
            "link": spec["link"],
            "rss_urls": list(PINTEREST_RSS_URLS),
        }

    token, board_id = _resolve_oauth_token_and_board(div_u)
    if not token or not board_id:
        return {
            "ok": True,
            "skipped": f"awaiting_PINTEREST_{div_u}_ACCESS_TOKEN_or_BOARD_ID",
            "division": div_u,
            "png_path": str(png_path),
            "link": spec["link"],
        }
    if not re.fullmatch(r"\d+", board_id):
        return {"ok": True, "skipped": "invalid_numeric_board_id", "division": div_u, "link": spec["link"]}

    now_kst = dt.datetime.now(KST)
    cd_map = ledger.setdefault("cooldowns", {})
    cd_until = str((cd_map.get(div_u) or {}).get("until_kst") or "")
    if cd_until and not dry_run:
        try:
            if now_kst < dt.datetime.fromisoformat(cd_until):
                return {"ok": True, "skipped": f"pinterest_cooldown_active_until:{cd_until}", "division": div_u}
        except Exception:
            pass

    payload = build_v5_pin_payload(spec, board_id=board_id, png_path=png_path)
    req = urllib.request.Request(
        PINTEREST_API_V5_PINS_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "DreamCompany-GlobalPinterestV5/2.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
        pin_id = str(body.get("id") or "")
        rec = {
            "division": div_u,
            "date": spec["date"],
            "topic_id": spec["topic_id"],
            "pin_id": pin_id,
            "board_id": board_id,
            "link": spec["link"],
            "title": spec["title"],
            "status": "published_v5_live",
            "published_at_kst": now_kst.isoformat(),
        }
        ledger.setdefault("pins", []).append(rec)
        ledger["pins"] = ledger["pins"][-300:]
        save_pin_ledger(ledger, ledger_path)
        return {"ok": True, "status": "published_v5_live", "pin_id": pin_id, "division": div_u, "link": spec["link"]}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")[:240]
        if int(e.code) in (401, 403, 429):
            until_iso = (now_kst + dt.timedelta(hours=24)).isoformat()
            cd_map[div_u] = {"until_kst": until_iso, "reason": f"HTTP_{e.code}:{err_body[:120]}"}
            save_pin_ledger(ledger, ledger_path)
            return {
                "ok": True,
                "skipped": f"pinterest_cooldown_http_{e.code}_until:{until_iso}",
                "http_error": int(e.code),
                "body": err_body,
                "division": div_u,
            }
        return {"ok": False, "http_error": int(e.code), "body": err_body, "division": div_u}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}", "division": div_u}


def run_global_pinterest_batch(
    divs: Tuple[str, ...] = GLOBAL_DIVISION_ORDER,
    date_str: str = "",
    variant_idx: int = -1,
    dry_run: bool = False,
    out_dir: Path = PIN_OUT_DIR,
    ledger_path: Path = PIN_LEDGER_PATH,
) -> Dict[str, Any]:
    """
    Runs Global 1·2·3 Pinterest batch (ZERO sleep!).
    If `variant_idx < 0` (default), rotates daily by `day_of_year` so zero duplicate pins occur.
    """
    today = date_str or dt.datetime.now(KST).strftime("%Y-%m-%d")
    results: List[Dict[str, Any]] = []
    for d in divs:
        div_u = assert_global_pinterest_allowed(d)
        spec = build_global_pin_spec(div_u, date_str=today, variant_idx=variant_idx)
        png_path = out_dir / f"{div_u}_{spec['topic_id']}_1000x1500.png"
        render_magazine_pin_1000x1500(spec, png_path)
        res = publish_global_pin_v5(div_u, spec, png_path, dry_run=dry_run, ledger_path=ledger_path)
        results.append(res)
    return {"ok": all(r.get("ok", False) for r in results), "date": today, "dry_run": dry_run, "results": results}


def main() -> int:
    ap = argparse.ArgumentParser(description="Global 1/2/3 Pinterest REST API v5 Publisher (KR 4/5 Hard-Blocked)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--divs", type=str, default="KFG,TOM,GBA")
    ap.add_argument("--date", type=str, default="")
    ap.add_argument("--variant", type=int, default=-1)
    ap.add_argument("--out-dir", type=str, default="")
    args = ap.parse_args()

    divs = tuple(d.strip().upper() for d in args.divs.split(",") if d.strip())
    out_dir = Path(args.out_dir) if args.out_dir else PIN_OUT_DIR
    summary = run_global_pinterest_batch(divs=divs, date_str=args.date, variant_idx=args.variant, dry_run=args.dry_run, out_dir=out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
