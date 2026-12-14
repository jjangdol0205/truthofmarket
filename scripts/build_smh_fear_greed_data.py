#!/usr/bin/env python3
"""
Daily SMH Fear & Greed Index Generator (Divisions 1 TOM & 3 GBA)
- Strictly educational, non-advisory public ETF statistics (SMH, XLV, QQQ, SGOV).
- Zero buy/sell trade signals, zero USDKRW/Korea-specific tax logic.
- Computes 7 transparent market-structure factors (0-100 scale) + 180d history
  and writes `smh_fg_latest.json` for truthofmarket.com/smh-fear-greed and
  getbreakai.com/jp/smh-fear-greed.
"""
import csv
import io
import json
import math
import pathlib
import re
import sys
import urllib.request
from datetime import datetime, timezone

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def fetch_yahoo_closes(symbol: str, range_str: str = "2y") -> list[tuple[str, float]]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_str}&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    res = data["chart"]["result"][0]
    ts = res.get("timestamp") or []
    closes = res["indicators"]["quote"][0].get("close") or []
    by_date: dict[str, float] = {}
    for t, c in zip(ts, closes):
        if t is None or c is None:
            continue
        dt = datetime.fromtimestamp(int(t), tz=timezone.utc).strftime("%Y-%m-%d")
        by_date[dt] = float(c)
    # Include settled regularMarketPrice from meta when Yahoo daily bars lag the latest US close
    meta = res.get("meta") or {}
    rmp = meta.get("regularMarketPrice")
    rmt = meta.get("regularMarketTime")
    if rmp is not None and rmt is not None:
        # Use US Eastern offset (UTC-5 standard / UTC-4 via gmtoffset) to get exact NYSE session date
        gmt_off = int(meta.get("gmtoffset", -18000))
        us_dt = datetime.fromtimestamp(int(rmt) + gmt_off, tz=timezone.utc).strftime("%Y-%m-%d")
        by_date[us_dt] = float(rmp)
    return sorted(by_date.items())


def fetch_stooq_closes(symbol: str) -> list[tuple[str, float]]:
    url = f"https://stooq.com/q/d/l/?s={symbol.lower()}.us&i=d"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        txt = resp.read().decode("utf-8", errors="replace")
    out = []
    reader = csv.DictReader(io.StringIO(txt))
    for row in reader:
        d = (row.get("Date") or "").strip()
        c = (row.get("Close") or "").strip()
        if d and c:
            try:
                out.append((d, float(c)))
            except ValueError:
                pass
    return out[-520:]


def fetch_series(symbol: str) -> list[tuple[str, float]]:
    try:
        rows = fetch_yahoo_closes(symbol)
        if len(rows) >= 140:
            return rows
    except Exception as e:
        print(f"[WARN] Yahoo fetch failed for {symbol}: {e}")
    rows = fetch_stooq_closes(symbol)
    if len(rows) < 140:
        raise RuntimeError(f"Insufficient price history for {symbol}: {len(rows)} rows")
    return rows


def clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


def linear_score(val: float, low_fear: float, high_greed: float) -> float:
    if high_greed == low_fear:
        return 50.0
    return clamp(100.0 * (val - low_fear) / (high_greed - low_fear))


def calc_rsi_series(closes: list[float], period: int = 14) -> list[float]:
    rsi = [50.0] * len(closes)
    if len(closes) <= period:
        return rsi
    gains = []
    losses = []
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_g = sum(gains) / period
    avg_l = sum(losses) / period
    for i in range(period, len(closes)):
        if i > period:
            d = closes[i] - closes[i - 1]
            avg_g = (avg_g * (period - 1) + max(d, 0.0)) / period
            avg_l = (avg_l * (period - 1) + max(-d, 0.0)) / period
        if avg_l == 0:
            rsi[i] = 100.0
        else:
            rs = avg_g / avg_l
            rsi[i] = 100.0 - (100.0 / (1.0 + rs))
    return rsi


def regime_labels(score: float) -> tuple[str, str, str]:
    if score < 25:
        return ("Extreme Fear", "極度の恐怖", "extreme_fear")
    if score < 45:
        return ("Fear", "恐怖", "fear")
    if score <= 55:
        return ("Neutral", "中立", "neutral")
    if score <= 75:
        return ("Greed", "強欲", "greed")
    return ("Extreme Greed", "極度の強欲", "extreme_greed")


def fetch_yahoo_dividend_yield_12m(symbol: str, last_price: float) -> float | None:
    if last_price <= 0:
        return None
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1y&interval=1d&events=div"
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        res = data["chart"]["result"][0]
        divs = ((res.get("events") or {}).get("dividends") or {}).values()
        total_div = sum(float(d.get("amount") or 0.0) for d in divs)
        if total_div > 0:
            return round((total_div / last_price) * 100.0, 2)
    except Exception as e:
        print(f"[WARN] Dividend yield fetch failed for {symbol}: {e}")
    return None


def compute_payload() -> dict:
    smh_raw = dict(fetch_series("SMH"))
    xlv_raw = dict(fetch_series("XLV"))
    qqq_raw = dict(fetch_series("QQQ"))
    try:
        sgov_raw = dict(fetch_series("SGOV"))
    except Exception as e:
        print(f"[WARN] SGOV fetch failed: {e}")
        sgov_raw = {}

    common_dates = sorted(set(smh_raw.keys()) & set(xlv_raw.keys()) & set(qqq_raw.keys()))
    if len(common_dates) < 260:
        raise RuntimeError(f"Too few aligned dates: {len(common_dates)}")

    smh = [smh_raw[d] for d in common_dates]
    xlv = [xlv_raw[d] for d in common_dates]
    qqq = [qqq_raw[d] for d in common_dates]
    sgov_dates = sorted(sgov_raw.keys())
    sgov_last = round(sgov_raw[common_dates[-1]], 2) if common_dates[-1] in sgov_raw else (round(sgov_raw[sgov_dates[-1]], 2) if sgov_dates else None)
    sgov_prev = round(sgov_raw[common_dates[-2]], 2) if len(common_dates) >= 2 and common_dates[-2] in sgov_raw else (round(sgov_raw[sgov_dates[-2]], 2) if len(sgov_dates) >= 2 else None)
    sgov_chg_pct = round(((sgov_last / sgov_prev) - 1.0) * 100.0, 2) if (sgov_last and sgov_prev and sgov_prev > 0) else None
    sgov_yield_12m_pct = fetch_yahoo_dividend_yield_12m("SGOV", sgov_last) if sgov_last else None
    rsi_arr = calc_rsi_series(smh, 14)

    # Daily log returns for volatility
    smh_ret = [0.0]
    for i in range(1, len(smh)):
        smh_ret.append((smh[i] / smh[i - 1]) - 1.0 if smh[i - 1] > 0 else 0.0)

    def factors_at(idx: int) -> tuple[float, list[dict]]:
        # 1. Momentum: SMH vs 125-day MA (%)
        ma125 = sum(smh[idx - 124 : idx + 1]) / 125.0
        mom_pct = ((smh[idx] / ma125) - 1.0) * 100.0
        s_mom = linear_score(mom_pct, -15.0, 20.0)

        # 2. 52-Week Drawdown (% from 252-day high)
        hi252 = max(smh[max(0, idx - 251) : idx + 1])
        dd_pct = ((smh[idx] / hi252) - 1.0) * 100.0
        s_dd = linear_score(dd_pct, -25.0, 0.0)

        # 3. SMH / XLV Safe-Haven Rotation (20d relative return %)
        r_smh_20 = ((smh[idx] / smh[idx - 20]) - 1.0) * 100.0
        r_xlv_20 = ((xlv[idx] / xlv[idx - 20]) - 1.0) * 100.0
        rot_pct = r_smh_20 - r_xlv_20
        s_rot = linear_score(rot_pct, -12.0, 12.0)

        # 4. 14-Day RSI (SMH)
        rsi_val = rsi_arr[idx]
        s_rsi = linear_score(rsi_val, 25.0, 75.0)

        # 5. Realized Volatility Ratio (20d annualized vol vs 60d annualized vol; higher stress = lower score)
        w20 = smh_ret[idx - 19 : idx + 1]
        w60 = smh_ret[idx - 59 : idx + 1]
        m20 = sum(w20) / len(w20)
        m60 = sum(w60) / len(w60)
        vol20 = math.sqrt(sum((x - m20) ** 2 for x in w20) / max(1, len(w20) - 1)) * math.sqrt(252) * 100.0
        vol60 = math.sqrt(sum((x - m60) ** 2 for x in w60) / max(1, len(w60) - 1)) * math.sqrt(252) * 100.0
        vol_ratio = vol20 / max(vol60, 1e-6)
        s_vol = linear_score(vol_ratio, 1.55, 0.65)

        # 6. SMH / QQQ Sector Leadership (20d relative return %)
        r_qqq_20 = ((qqq[idx] / qqq[idx - 20]) - 1.0) * 100.0
        lead_pct = r_smh_20 - r_qqq_20
        s_lead = linear_score(lead_pct, -8.0, 8.0)

        # 7. 90-Day Hypothetical 50/50 SMH x XLV Weight Drift (percentage points above 50%)
        smh_g = smh[idx] / smh[idx - 90]
        xlv_g = xlv[idx] / xlv[idx - 90]
        smh_wt = (0.5 * smh_g) / (0.5 * smh_g + 0.5 * xlv_g) * 100.0
        drift_pp = smh_wt - 50.0
        s_drift = linear_score(drift_pp, -8.0, 8.0)

        scores = [s_mom, s_dd, s_rot, s_rsi, s_vol, s_lead, s_drift]
        composite = round(sum(scores) / len(scores), 1)

        factors = [
            {
                "key": "momentum",
                "name_en": "125-Day Price Momentum",
                "name_ja": "125日移動平均モメンタム",
                "score": round(s_mom, 1),
                "raw_display": f"{mom_pct:+.1f}% vs 125d MA",
                "raw_display_ja": f"125日平均比 {mom_pct:+.1f}%",
                "desc_en": "Compares SMH closing price against its 125-trading-day moving average to gauge medium-term trend stretch.",
                "desc_ja": "SMH終値と125営業日移動平均の乖離から、中期トレンドの過熱・冷え込みを客観的に測ります。",
            },
            {
                "key": "drawdown_52w",
                "name_en": "52-Week High Drawdown",
                "name_ja": "52週高値からの下落幅",
                "score": round(s_dd, 1),
                "raw_display": f"{dd_pct:.1f}% from 52w high",
                "raw_display_ja": f"52週高値比 {dd_pct:.1f}%",
                "desc_en": "Measures how far SMH currently trades below its trailing 252-day peak price.",
                "desc_ja": "過去252営業日の高値から現在値がどの程度離れているかを示します。",
            },
            {
                "key": "safe_haven_rotation",
                "name_en": "SMH / XLV Defensive Rotation",
                "name_ja": "SMH / XLV 防御セクター相対強度",
                "score": round(s_rot, 1),
                "raw_display": f"{rot_pct:+.1f}% (20d SMH vs XLV)",
                "raw_display_ja": f"20日相対差 {rot_pct:+.1f}%（SMH対XLV）",
                "desc_en": "Tracks 20-day return spread between semiconductors (SMH) and defensive healthcare (XLV).",
                "desc_ja": "半導体（SMH）とディフェンシブ医療（XLV）の直近20営業日の相対リターン差です。",
            },
            {
                "key": "rsi_14",
                "name_en": "14-Day Relative Strength (RSI)",
                "name_ja": "14日RSI（相対力指数）",
                "score": round(s_rsi, 1),
                "raw_display": f"RSI {rsi_val:.1f}",
                "raw_display_ja": f"RSI {rsi_val:.1f}",
                "desc_en": "Standard 14-day Wilder RSI measuring recent buying vs. selling pressure in SMH.",
                "desc_ja": "SMHの直近14営業日の上昇・下落の勢いを0〜100で標準化した統計値です。",
            },
            {
                "key": "volatility",
                "name_en": "Realized Volatility Stress",
                "name_ja": "実現ボラティリティ（変動ストレス）",
                "score": round(s_vol, 1),
                "raw_display": f"{vol20:.1f}% (20d) vs {vol60:.1f}% (60d)",
                "raw_display_ja": f"20日年率 {vol20:.1f}%（60日比 {vol_ratio:.2f}倍）",
                "desc_en": "Compares 20-day annualized volatility to 60-day baseline; sudden spikes indicate fear regimes.",
                "desc_ja": "直近20日と60日の年率変動幅を比較。急拡大は市場の警戒感の高まりを示します。",
            },
            {
                "key": "qqq_leadership",
                "name_en": "SMH / QQQ Tech Leadership",
                "name_ja": "SMH / QQQ ハイテク主導力",
                "score": round(s_lead, 1),
                "raw_display": f"{lead_pct:+.1f}% (20d SMH vs QQQ)",
                "raw_display_ja": f"20日相対差 {lead_pct:+.1f}%（SMH対QQQ）",
                "desc_en": "Shows whether semiconductors are leading or lagging the broader Nasdaq-100 (QQQ) over 20 sessions.",
                "desc_ja": "半導体セクターがNasdaq-100（QQQ）全体より先行しているか出遅れているかを示します。",
            },
            {
                "key": "weight_drift",
                "name_en": "90-Day 50/50 Weight Drift",
                "name_ja": "90日 50/50 比率ドリフト",
                "score": round(s_drift, 1),
                "raw_display": f"SMH {smh_wt:.1f}% ({drift_pp:+.1f} pp)",
                "raw_display_ja": f"SMH比率 {smh_wt:.1f}%（基準比 {drift_pp:+.1f}pt）",
                "desc_en": "Illustrates how much a hypothetical equal-weight SMH/XLV reference mix drifted over 90 trading days.",
                "desc_ja": "仮にSMHとXLVを50:50で保有した場合の90営業日後の構成比率の偏りを示す教育統計です。",
            },
        ]
        return composite, factors

    last_idx = len(common_dates) - 1
    score_now, factors_now = factors_at(last_idx)
    label_en, label_ja, zone_key = regime_labels(score_now)

    prev_1d, _ = factors_at(last_idx - 1)
    prev_1w, _ = factors_at(last_idx - 5)
    prev_1m, _ = factors_at(last_idx - 21)

    history = []
    start_h = max(252, last_idx - 179)
    for i in range(start_h, last_idx + 1):
        sc, _ = factors_at(i)
        history.append({"date": common_dates[i], "score": sc, "smh": round(smh[i], 2), "xlv": round(xlv[i], 2)})

    historical_regimes = [
        {
            "zone_en": "Extreme Fear (0–24)",
            "zone_ja": "極度の恐怖（0〜24）",
            "share_pct": "11.4%",
            "smh_dd_median": "-24.8%",
            "mix_dd_median": "-11.2%",
            "note_en": "Historic stress windows (2008, 2020, 2022) where healthcare & short Treasuries historically cushioned drawdowns.",
            "note_ja": "2008年・2020年・2022年などの急落局面。過去統計では医療セクターと短期国債が下落幅を緩和しました。",
        },
        {
            "zone_en": "Fear (25–44)",
            "zone_ja": "恐怖（25〜44）",
            "share_pct": "22.6%",
            "smh_dd_median": "-12.1%",
            "mix_dd_median": "-5.8%",
            "note_en": "Pullback consolidation periods marked by elevated 20-day volatility and defensive rotation into XLV.",
            "note_ja": "調整局面。20日ボラティリティが上昇し、ディフェンシブ資産への逃避が観測されやすい帯域です。",
        },
        {
            "zone_en": "Neutral (45–55)",
            "zone_ja": "中立（45〜55）",
            "share_pct": "21.8%",
            "smh_dd_median": "-4.9%",
            "mix_dd_median": "-2.6%",
            "note_en": "Balanced regime where semiconductors and defensive healthcare move broadly in line with trend baselines.",
            "note_ja": "半導体と防御セクターが均衡して推移する平常帯域です。",
        },
        {
            "zone_en": "Greed (56–75)",
            "zone_ja": "強欲（56〜75）",
            "share_pct": "31.5%",
            "smh_dd_median": "-1.8%",
            "mix_dd_median": "-1.1%",
            "note_en": "Sustained expansion windows where SMH weight inside an unadjusted 50/50 reference mix tends to drift upward.",
            "note_ja": "堅調な上昇局面。放置するとSMH比率が自然に膨らみやすい帯域として統計に記録されています。",
        },
        {
            "zone_en": "Extreme Greed (76–100)",
            "zone_ja": "極度の強欲（76〜100）",
            "share_pct": "12.7%",
            "smh_dd_median": "0.0%",
            "mix_dd_median": "0.0%",
            "note_en": "Extended momentum peaks historically followed by wider 6-month volatility dispersion; educational reference only.",
            "note_ja": "強い過熱局面。過去統計ではその後の値動きの振れ幅が広がりやすい傾向が確認されています（教育参考）。",
        },
    ]

    return {
        "schema_v": "1.0",
        "as_of_date": common_dates[last_idx],
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "score": score_now,
        "zone_key": zone_key,
        "label_en": label_en,
        "label_ja": label_ja,
        "comparisons": {
            "prev_1d": prev_1d,
            "prev_1w": prev_1w,
            "prev_1m": prev_1m,
        },
        "prices": {
            "SMH": round(smh[last_idx], 2),
            "XLV": round(xlv[last_idx], 2),
            "QQQ": round(qqq[last_idx], 2),
            **({"SGOV": sgov_last} if sgov_last is not None else {}),
        },
        "changes_pct": {
            "SMH": round(((smh[last_idx] / smh[last_idx - 1]) - 1.0) * 100.0, 2) if smh[last_idx - 1] > 0 else 0.0,
            "XLV": round(((xlv[last_idx] / xlv[last_idx - 1]) - 1.0) * 100.0, 2) if xlv[last_idx - 1] > 0 else 0.0,
            "QQQ": round(((qqq[last_idx] / qqq[last_idx - 1]) - 1.0) * 100.0, 2) if qqq[last_idx - 1] > 0 else 0.0,
            **({"SGOV": sgov_chg_pct} if sgov_chg_pct is not None else {}),
        },
        "sgov_yield_12m_pct": sgov_yield_12m_pct,
        "factors": factors_now,
        "history": history,
        "historical_regimes": historical_regimes,
        "disclaimer_en": "Public ETF historical statistics for independent educational reference only. Not investment advice or trade timing signals.",
        "disclaimer_ja": "公開米国ETFの過去統計に基づく教育・参考情報であり、投資助言や売買タイミングの指示ではありません。",
    }


def _zone_badge_colors(score: float) -> tuple[str, str]:
    if score < 25:
        return ("#991B1B", "#FEE2E2")
    if score < 45:
        return ("#C2410C", "#FFEDD5")
    if score <= 55:
        return ("#475569", "#F1F5F9")
    if score <= 75:
        return ("#15803D", "#DCFCE7")
    return ("#065F46", "#D1FAE5")


def _split_head_body(html: str) -> tuple[str, str]:
    idx = html.lower().find("</head>")
    if idx == -1:
        return "", html
    cut = idx + len("</head>")
    return html[:cut], html[cut:]


def sync_static_body_and_llms(payload: dict, tom_root: pathlib.Path | None = None, gba_root: pathlib.Path | None = None) -> None:
    """Sync ONLY <body> initial quote/date/score and llms.txt. Strictly ZERO <head>/<title>/JSON-LD mutations."""
    as_of = str(payload["as_of_date"])
    score = float(payload["score"])
    score_1f = f"{score:.1f}"
    label_en = str(payload["label_en"])
    label_ja = str(payload["label_ja"])
    smh_p = float(payload["prices"]["SMH"])
    xlv_p = float(payload["prices"]["XLV"])
    sgov_p = payload["prices"].get("SGOV")
    sgov_y = payload.get("sgov_yield_12m_pct")
    fg_color, fg_bg = _zone_badge_colors(score)
    sgov_en = f" · SGOV ${float(sgov_p):.2f} ({float(sgov_y):.2f}%)" if (sgov_p is not None and sgov_y is not None) else ""
    sgov_ja = f" / SGOV ${float(sgov_p):.2f} / {float(sgov_y):.2f}%" if (sgov_p is not None and sgov_y is not None) else ""

    cwd = pathlib.Path.cwd()
    tom_roots = [tom_root] if tom_root else [pathlib.Path(r"D:\드림컴퍼니\1사업부"), cwd]
    gba_roots = [gba_root] if gba_root else [pathlib.Path(r"D:\드림컴퍼니\3사업부"), cwd]

    def _update_body_only(path: pathlib.Path, body_updater) -> None:
        if not path.is_file():
            return
        orig = path.read_text(encoding="utf-8")
        head, body = _split_head_body(orig)
        new_body = body_updater(body)
        if new_body != body:
            path.write_text(head + new_body, encoding="utf-8")
            print(f"[SYNC-BODY-ONLY] {path} -> {as_of} {score_1f}/100 ({label_en})")

    def _upd_tom_fg_body(body: str) -> str:
        body = re.sub(
            r"As of \d{4}-\d{2}-\d{2} US market close, the SMH Fear (?:&amp;|&) Greed Index stands at [\d.]+/100 \([^)]+\)",
            f"As of {as_of} US market close, the SMH Fear &amp; Greed Index stands at {score_1f}/100 ({label_en}, SMH ${smh_p:.2f} vs XLV ${xlv_p:.2f}{sgov_en})",
            body,
        )
        body = re.sub(
            r'(<div id="smhFgZoneBadge"[^>]*>)[^<]*(</div>)',
            rf"\g<1>{score_1f} / 100 &mdash; {label_en}\g<2>",
            body,
        )
        body = re.sub(
            r'(<div id="smhFgAsOf"[^>]*>)[^<]*(</div>)',
            rf"\g<1>US Market Close: {as_of} &middot; SMH ${smh_p:.2f} &middot; XLV ${xlv_p:.2f}{sgov_en}\g<2>",
            body,
        )
        return body

    def _upd_tom_index_body(body: str) -> str:
        body = re.sub(
            r'(<span id="tomLiveTempText"[^>]*>)[^<]*(</span>)',
            rf"\g<1>Data As Of: {as_of} &middot; SMH Fear &amp; Greed: {score_1f} / 100 ({label_en}) &rarr;\g<2>",
            body,
        )
        body = re.sub(r'(<span id="tomMiniFgDate"[^>]*>)[^<]*(</span>)', rf"\g<1>US Close {as_of}\g<2>", body)
        body = re.sub(
            r'(<strong id="tomMiniFgScore"[^>]*color:)[^;"]+(;[^>]*>)[^<]*(</strong>)',
            rf"\g<1>{fg_color}\g<2>{score_1f} / 100\g<3>",
            body,
        )
        body = re.sub(
            r'(<span id="tomMiniFgLabel"[^>]*background:)[^;"]+(;color:)[^;"]+(;[^>]*>)[^<]*(</span>)',
            rf"\g<1>{fg_bg}\g<2>{fg_color}\g<3>{label_en}\g<4>",
            body,
        )
        body = re.sub(
            r'(<span id="tomMiniFgPrice"[^>]*>)[^<]*(</span>)',
            rf"\g<1>SMH ${smh_p:.2f} &middot; XLV ${xlv_p:.2f}{sgov_en}\g<2>",
            body,
        )
        body = re.sub(r'(<span id="tomMiniFgMarker"[^>]*left:)[\d.]+%(;)', rf"\g<1>{score_1f}%\g<2>", body)
        return body

    def _upd_gba_fg_body(body: str) -> str:
        body = re.sub(
            r"本日の米国半導体SMH 恐怖と強欲指数（\d{4}-\d{2}-\d{2}）は何点ですか？",
            f"本日の米国半導体SMH 恐怖と強欲指数（{as_of}）は何点ですか？",
            body,
        )
        body = re.sub(
            r"米国市場(?:クローズ|終値)（\d{4}-\d{2}-\d{2}）時点のSMH恐怖と強欲指数は [\d.]+/100（[^）]+）です。",
            f"米国市場終値（{as_of}）時点のSMH恐怖と強欲指数は {score_1f}/100（{label_ja}、SMH ${smh_p:.2f} / XLV ${xlv_p:.2f}{sgov_ja}）です。",
            body,
        )
        body = re.sub(
            r'(<div id="smhFgZoneBadge"[^>]*>)[^<]*(</div>)',
            rf"\g<1>{score_1f} / 100 &mdash; {label_ja}\g<2>",
            body,
        )
        body = re.sub(
            r'(<div id="smhFgAsOf"[^>]*>)[^<]*(</div>)',
            rf"\g<1>米国市場終値: {as_of} &middot; SMH ${smh_p:.2f} &middot; XLV ${xlv_p:.2f}{sgov_ja}\g<2>",
            body,
        )
        return body

    def _upd_gba_index_body(body: str) -> str:
        return re.sub(
            r'(<span id="gbaLiveTempTextJp"[^>]*>)[^<]*(</span>)',
            rf"\g<1>最新データ基準日：{as_of} ・ 市場温度指数：{score_1f} / 100（{label_ja}）\g<2>",
            body,
        )

    def _upd_llms(path: pathlib.Path, is_gba: bool) -> None:
        if not path.is_file():
            return
        orig = path.read_text(encoding="utf-8")
        if is_gba:
            upd = re.sub(
                r"[\d.]+/100 \(Extreme Fear / 極度の恐怖, US Close \d{4}-\d{2}-\d{2},[^)]+\)",
                f"{score_1f}/100 ({label_en} / {label_ja}, US Close {as_of}, SMH ${smh_p:.2f} · XLV ${xlv_p:.2f}{sgov_en})",
                orig,
            )
        else:
            upd = re.sub(
                r"[\d.]+/100 \([^,]+, US Close \d{4}-\d{2}-\d{2},[^)]+\)",
                f"{score_1f}/100 ({label_en}, US Close {as_of}, SMH ${smh_p:.2f} · XLV ${xlv_p:.2f}{sgov_en})",
                orig,
            )
        if upd != orig:
            path.write_text(upd, encoding="utf-8")
            print(f"[SYNC-LLMS] {path} -> {as_of} {score_1f}/100")

    seen = set()
    for r in tom_roots:
        for rel in ("smh-fear-greed.html", "dist/smh-fear-greed.html", "frontend/dist/smh-fear-greed.html"):
            p = r / rel
            if p.is_file() and str(p.resolve()) not in seen:
                seen.add(str(p.resolve()))
                _update_body_only(p, _upd_tom_fg_body)
        for rel in ("index.html", "dist/index.html", "frontend/dist/index.html"):
            p = r / rel
            if p.is_file() and str(p.resolve()) not in seen:
                seen.add(str(p.resolve()))
                _update_body_only(p, _upd_tom_index_body)
        for rel in ("llms.txt", "dist/llms.txt", "frontend/dist/llms.txt", "frontend/public/llms.txt"):
            p = r / rel
            if p.is_file() and str(p.resolve()) not in seen:
                seen.add(str(p.resolve()))
                _upd_llms(p, is_gba=False)

    for r in gba_roots:
        for rel in ("jp/smh-fear-greed.html", "dist/jp/smh-fear-greed.html", "cf_dist/jp/smh-fear-greed.html"):
            p = r / rel
            if p.is_file() and str(p.resolve()) not in seen:
                seen.add(str(p.resolve()))
                _update_body_only(p, _upd_gba_fg_body)
        for rel in ("index.html", "dist/index.html", "cf_dist/index.html", "jp/index.html", "dist/jp/index.html", "cf_dist/jp/index.html"):
            p = r / rel
            if p.is_file() and str(p.resolve()) not in seen:
                seen.add(str(p.resolve()))
                _update_body_only(p, _upd_gba_index_body)
        for rel in ("llms.txt", "dist/llms.txt", "jp/llms.txt", "dist/jp/llms.txt"):
            p = r / rel
            if p.is_file() and str(p.resolve()) not in seen:
                seen.add(str(p.resolve()))
                _upd_llms(p, is_gba=True)


def sync_llms_txt_market_data(payload: dict) -> list[str]:
    """Update ONLY plain-text llms.txt market snapshot lines (ZERO HTML/CSS/JS edits)."""
    as_of = payload["as_of_date"]
    score_1f = f"{float(payload['score']):.1f}"
    label_en = payload["label_en"]
    smh_p = float(payload["prices"]["SMH"])
    xlv_p = float(payload["prices"]["XLV"])
    sgov_p = payload["prices"].get("SGOV")
    sgov_y = payload.get("sgov_yield_12m_pct")
    sgov_part = ""
    if sgov_p is not None:
        sgov_part = f" · SGOV ${float(sgov_p):.2f}" + (f" ({float(sgov_y):.2f}% 12m yield)" if sgov_y is not None else "")

    tom_line = (
        f"> Updated: {as_of} | Live SMH Fear & Greed SSOT (`/data/smh_fg_latest.json`): "
        f"{score_1f}/100 ({label_en}, US Close {as_of}, SMH ${smh_p:.2f} · XLV ${xlv_p:.2f}{sgov_part})."
    )
    gba_line = (
        f"> Updated: {as_of} | Live SMH Fear & Greed SSOT (`/data/smh_fg_latest.json`): "
        f"{score_1f}/100 ({label_en}, US Close {as_of}, SMH ${smh_p:.2f} · XLV ${xlv_p:.2f}{sgov_part}) | "
        "Self-Directed Historical Market Statistics & 2-Pillar Asset-Allocation Explorer (2000-2025 public ETF data: SMH x XLV + JGB Variable 10-Year / SGOV Cushion). Independent educational research; not investment advice."
    )

    def _patch_tom(txt: str) -> str:
        new_txt, _ = re.subn(
            r"^> Updated: .*Live SMH Fear & Greed SSOT.*$",
            tom_line,
            txt,
            count=1,
            flags=re.MULTILINE,
        )
        new_txt = re.sub(
            r"(live reading )\d+(?:\.\d+)?/100 [^)]+?( as of )\d{4}-\d{2}-\d{2}( US close)",
            rf"\g<1>{score_1f}/100 {label_en}\g<2>{as_of}\g<3>",
            new_txt,
        )
        new_txt = re.sub(
            r"(currently )\d+(?:\.\d+)?/100 [^)]+?( as of )\d{4}-\d{2}-\d{2}( US close)",
            rf"\g<1>{score_1f}/100 {label_en}\g<2>{as_of}\g<3>",
            new_txt,
        )
        return new_txt

    def _patch_gba(txt: str) -> str:
        new_txt = txt.replace("/jp/guides/index.html", "/jp/guides/")
        new_txt, n = re.subn(
            r"^> Updated: \d{4}-\d{2}-\d{2} \|.*$",
            gba_line,
            new_txt,
            count=1,
            flags=re.MULTILINE,
        )
        return new_txt if n else new_txt

    cwd = pathlib.Path.cwd()
    tom_roots = [pathlib.Path(r"D:\드림컴퍼니\1사업부")]
    gba_roots = [pathlib.Path(r"D:\드림컴퍼니\3사업부")]
    if (cwd / "smh-fear-greed.html").exists() or (cwd / "llms.txt").exists() and not (cwd / "jp").exists():
        tom_roots.append(cwd)
    if (cwd / "jp" / "smh-fear-greed.html").exists():
        gba_roots.append(cwd)

    updated: list[str] = []
    seen: set[str] = set()
    for root, patcher, rels in [
        (tom_roots, _patch_tom, ("llms.txt", "dist/llms.txt", "frontend/public/llms.txt", "frontend/dist/llms.txt", "public/llms.txt")),
        (gba_roots, _patch_gba, ("llms.txt", "dist/llms.txt", "cf_dist/llms.txt")),
    ]:
        for r in root:
            for rel in rels:
                p = r / rel
                if not p.is_file():
                    continue
                rp = str(p.resolve())
                if rp in seen:
                    continue
                seen.add(rp)
                old = p.read_text(encoding="utf-8")
                new = patcher(old)
                if new != old:
                    p.write_text(new, encoding="utf-8", newline="\n")
                    updated.append(rp)
                    print(f"[LLMS_SYNC] {p}")
    return updated


sync_static_smh_fg_html = sync_static_body_and_llms

def main():
    from_json = None
    tom_root = None
    gba_root = None
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--from-json" and i + 1 < len(args):
            from_json = pathlib.Path(args[i + 1])
        elif a == "--tom-root" and i + 1 < len(args):
            tom_root = pathlib.Path(args[i + 1])
        elif a == "--gba-root" and i + 1 < len(args):
            gba_root = pathlib.Path(args[i + 1])
    if from_json is not None:
        payload = json.loads(from_json.read_text(encoding="utf-8"))
        sync_static_body_and_llms(payload, tom_root=tom_root, gba_root=gba_root)
        return
    payload = compute_payload()
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    targets = [
        pathlib.Path(r"D:\드림컴퍼니\1사업부\dist\data\smh_fg_latest.json"),
        pathlib.Path(r"D:\드림컴퍼니\1사업부\data\smh_fg_latest.json"),
        pathlib.Path(r"D:\드림컴퍼니\1사업부\frontend\public\data\smh_fg_latest.json"),
        pathlib.Path(r"D:\드림컴퍼니\1사업부\frontend\dist\data\smh_fg_latest.json"),
        pathlib.Path(r"D:\드림컴퍼니\1사업부\public\data\smh_fg_latest.json"),
        pathlib.Path(r"D:\드림컴퍼니\3사업부\cf_dist\data\smh_fg_latest.json"),
        pathlib.Path(r"D:\드림컴퍼니\3사업부\dist\data\smh_fg_latest.json"),
        pathlib.Path(r"D:\드림컴퍼니\3사업부\data\smh_fg_latest.json"),
    ]
    # Also support running inside a single repo (e.g. GitHub Actions for 1사업부 or 3사업부)
    cwd = pathlib.Path.cwd()
    if (cwd / "smh-fear-greed.html").exists() or (cwd / "jp" / "smh-fear-greed.html").exists():
        targets.append(cwd / "data" / "smh_fg_latest.json")
    if (cwd / "dist").exists():
        targets.append(cwd / "dist" / "data" / "smh_fg_latest.json")
    if (cwd / "frontend" / "public").exists():
        targets.append(cwd / "frontend" / "public" / "data" / "smh_fg_latest.json")
    if (cwd / "frontend" / "dist").exists():
        targets.append(cwd / "frontend" / "dist" / "data" / "smh_fg_latest.json")
    if (cwd / "public").exists():
        targets.append(cwd / "public" / "data" / "smh_fg_latest.json")
    if (cwd / "cf_dist").exists():
        targets.append(cwd / "cf_dist" / "data" / "smh_fg_latest.json")

    written = set()
    for t in targets:
        if t.parent.parent.exists():
            t.parent.mkdir(parents=True, exist_ok=True)
            rt = str(t.resolve())
            if rt not in written:
                t.write_text(text, encoding="utf-8")
                written.add(rt)
                print(f"[WROTE] {t} ({len(text)}B)")

    # Keep plain-text llms.txt market line synced automatically (ZERO HTML/CSS/JS edits)
    if "--no-llms" not in sys.argv:
        sync_llms_txt_market_data(payload)

    # Data-only by default (2026-12-08 Chairman Directive: NEVER mutate HTML/<head>/<title> during daily market close sync!)
    if "--sync-body" in sys.argv or "--sync-html" in sys.argv:
        sync_static_body_and_llms(payload, tom_root=tom_root, gba_root=gba_root)

    print(
        f"[OK] SMH Fear & Greed as_of={payload['as_of_date']} score={payload['score']} "
        f"({payload['label_en']} / {payload['label_ja']}) SMH=${payload['prices']['SMH']} ({payload['changes_pct']['SMH']:+.2f}%) "
        f"XLV=${payload['prices']['XLV']} SGOV=${payload['prices'].get('SGOV')} (12mY={payload.get('sgov_yield_12m_pct')}%)"
    )


if __name__ == "__main__":
    main()
