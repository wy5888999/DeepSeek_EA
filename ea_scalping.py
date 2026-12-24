"""Shared XAUUSD M5/M15 scalping indicators, event triggers, and tiered scoring."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from typing import Any

SCALPING_DEFAULTS: dict[str, float] = {
    "min_sl_usd": 1.5,
    "max_sl_usd": 15.0,
    "min_risk_reward": 1.2,
    "sl_atr_mult": 1.5,
    "tp_atr_mult": 2.0,
    "swing_sl_buffer_atr": 0.4,
    "be_trigger_atr": 1.0,
    "time_stop_minutes": 30.0,
    "max_spread_price": 0.80,
    "spread_atr_pct": 0.25,
    "max_spread_cap_usd": 1.50,
    "max_entry_drift_usd": 1.80,
    "drift_atr_pct": 0.35,
    "max_drift_cap_usd": 2.50,
    "atr_sma_period": 50.0,
    "atr_low_ratio": 0.75,
    "atr_spike_ratio": 2.0,
    "pullback_zone_atr": 0.2,
    "wick_body_ratio": 1.2,
    "london_asia_range_max_atr": 1.5,
    "london_breakout_body_atr": 0.25,
    "london_adx_min": 20.0,
    "min_quality_score": 55.0,
    "asia_min_quality_score": 65.0,
    "range_breakout_buffer_atr": 0.1,
    "sweep_stop_buffer_atr": 0.4,
    "range_edge_fraction": 0.22,
    "momentum_body_atr": 0.25,
}


def _cfg(config: dict[str, Any] | None, key: str, default: float | None = None) -> float:
    fallback = SCALPING_DEFAULTS[key] if default is None else default
    if not isinstance(config, dict):
        return fallback
    raw = config.get(key, fallback)
    try:
        val = float(raw)
        return val if isfinite(val) else fallback
    except (TypeError, ValueError):
        return fallback


def _ema_series(values: list[float], period: int) -> list[float]:
    if not values or period < 1:
        return []
    alpha = 2.0 / (period + 1.0)
    out = [float(values[0])]
    for v in values[1:]:
        out.append(alpha * float(v) + (1.0 - alpha) * out[-1])
    return out


def _atr_series(bars: list[dict[str, Any]], period: int = 14) -> list[float]:
    if len(bars) < 2:
        return []
    trs: list[float] = []
    for i in range(1, len(bars)):
        hi = float(bars[i].get("high", 0.0))
        lo = float(bars[i].get("low", 0.0))
        prev_c = float(bars[i - 1].get("close", 0.0))
        tr = max(hi - lo, abs(hi - prev_c), abs(lo - prev_c))
        trs.append(max(tr, 0.0))
    if len(trs) < period:
        return [sum(trs) / len(trs)] if trs else []
    out: list[float] = []
    cur = sum(trs[:period]) / period
    out.append(cur)
    for tr in trs[period:]:
        cur = (cur * (period - 1) + tr) / period
        out.append(cur)
    return out


def _num(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return number if isfinite(number) and not isinstance(value, bool) else default


def _utc_epoch(snapshot: dict[str, Any]) -> float:
    stamp = snapshot.get("timestamp_gmt")
    if stamp is None:
        stamp = snapshot.get("timestamp_epoch") or snapshot.get("timestamp")
    if isinstance(stamp, str) and not _num(stamp):
        try:
            parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).timestamp()
        except (ValueError, OverflowError, OSError):
            return 0.0
    return _num(stamp)


def closed_bars(snapshot: dict[str, Any], tf: str) -> list[dict[str, Any]]:
    """Return closed bars, respecting the snapshot's bar clock."""
    frames = snapshot.get("bars")
    rows = frames.get(tf) if isinstance(frames, dict) else None
    if not isinstance(rows, list) or not rows:
        return []
    period = {"M5": 300, "M15": 900, "H1": 3600}[tf]
    marker = _num(snapshot.get("last_closed_bar_m5")) if tf == "M5" else 0.0
    now = _utc_epoch(snapshot)
    if snapshot.get("bars_time_utc") is True:
        cutoff = now
    elif "server_gmt_offset_sec" in snapshot:
        cutoff = now + _num(snapshot.get("server_gmt_offset_sec"))
    elif marker:
        # Legacy 02/03 snapshots use broker time for their M5 marker and bars.
        cutoff = marker + 300
    elif tf == "M5" and now:
        latest = max((_num(row.get("time")) for row in rows if isinstance(row, dict)), default=0.0)
        # Old snapshots may mix broker timeframes and UTC timestamps. Only infer
        # a cutoff when the M5 history is already close to the snapshot clock.
        cutoff = now if latest and abs(now - latest) <= 600 else 0.0
    else:
        cutoff = 0.0
    try:
        pairs = [(float(row["time"]), row) for row in rows]
    except (TypeError, KeyError, ValueError, OverflowError):
        return []
    if any(not isfinite(stamp) for stamp, _ in pairs):
        return []
    pairs.sort(key=lambda pair: pair[0])
    return [row for stamp, row in pairs if not cutoff or stamp + period <= cutoff]


def _tf_block(features: dict[str, Any], tf: str) -> dict[str, Any]:
    if not isinstance(features, dict):
        return {}
    nested = features.get("timeframes")
    if isinstance(nested, dict) and isinstance(nested.get(tf), dict):
        return nested[tf]
    direct = features.get(tf)
    return direct if isinstance(direct, dict) else {}


def _snapshot_spread(snapshot: dict[str, Any]) -> float:
    for key in ("spread_price", "spread"):
        val = snapshot.get(key)
        if val is not None and not isinstance(val, bool):
            try:
                num = float(val)
                if isfinite(num) and num >= 0:
                    return num
            except (TypeError, ValueError):
                pass
    try:
        ask = float(snapshot.get("ask", 0.0) or 0.0)
        bid = float(snapshot.get("bid", 0.0) or 0.0)
        if isfinite(ask) and isfinite(bid) and ask >= bid > 0:
            return ask - bid
    except (TypeError, ValueError):
        pass
    return 0.0


def dynamic_spread_limit(atr14: float, config: dict[str, Any] | None = None) -> float:
    base = _cfg(config, "max_spread_price")
    cap = max(base, _cfg(config, "max_spread_cap_usd"))
    pct = _cfg(config, "spread_atr_pct")
    if atr14 <= 0 or not isfinite(atr14):
        return base
    return round(min(cap, max(base, atr14 * pct)), 4)


def dynamic_drift_limit(atr14: float, config: dict[str, Any] | None = None) -> float:
    base = _cfg(config, "max_entry_drift_usd")
    cap = max(base, _cfg(config, "max_drift_cap_usd"))
    pct = _cfg(config, "drift_atr_pct")
    if atr14 <= 0 or not isfinite(atr14):
        return base
    return round(min(cap, max(base, atr14 * pct)), 4)


def classify_session_gmt(timestamp: float | str) -> dict[str, Any]:
    try:
        numeric = float(timestamp)
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            numeric = parsed.timestamp()
        except ValueError:
            return {"name": "UNKNOWN", "hour_gmt": -1, "score_bonus": 0, "hard_block": False}
    if not numeric or not isfinite(numeric):
        return {"name": "UNKNOWN", "hour_gmt": -1, "score_bonus": 0, "hard_block": False}
    try:
        dt = datetime.fromtimestamp(numeric, tz=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return {"name": "UNKNOWN", "hour_gmt": -1, "score_bonus": 0, "hard_block": True}
    hour = dt.hour
    if dt.weekday() == 5 or (dt.weekday() == 4 and hour >= 23) or (dt.weekday() == 6 and hour < 23):
        return {"name": "WEEKEND", "hour_gmt": hour, "score_bonus": 0, "hard_block": True}
    if 21 <= hour < 23:
        return {"name": "ROLLOVER", "hour_gmt": hour, "score_bonus": -30, "hard_block": True}
    if 12 <= hour < 17:
        return {"name": "LONDON_NY_OVERLAP", "hour_gmt": hour, "score_bonus": 15, "hard_block": False}
    if 7 <= hour < 12:
        return {"name": "LONDON_MORNING", "hour_gmt": hour, "score_bonus": 10, "hard_block": False}
    if 17 <= hour < 21:
        return {"name": "NY_AFTERNOON", "hour_gmt": hour, "score_bonus": 5, "hard_block": False}
    return {"name": "ASIA_QUIET", "hour_gmt": hour, "score_bonus": -5, "hard_block": False}


def volatility_state(bars_m5: list[dict[str, Any]], config: dict[str, Any] | None = None) -> dict[str, Any]:
    atrs = _atr_series(bars_m5, 14)
    if not atrs:
        return {"atr14": 0.0, "atr_sma50": 0.0, "ratio": 1.0, "regime": "UNKNOWN"}
    atr14 = atrs[-1]
    sma_len = int(_cfg(config, "atr_sma_period"))
    window = atrs[-sma_len:] if len(atrs) >= sma_len else atrs
    atr_sma = sum(window) / len(window)
    ratio = (atr14 / atr_sma) if atr_sma > 1e-9 else 1.0
    low_ratio = _cfg(config, "atr_low_ratio")
    spike_ratio = _cfg(config, "atr_spike_ratio")
    if ratio < low_ratio:
        regime = "LOW_VOL"
    elif ratio > spike_ratio:
        regime = "SPIKE"
    else:
        regime = "NORMAL"
    return {
        "atr14": round(atr14, 4),
        "atr_sma50": round(atr_sma, 4),
        "ratio": round(ratio, 3),
        "regime": regime,
    }


def _candle_pattern(bar: dict[str, Any], prev: dict[str, Any] | None, wick_ratio: float) -> dict[str, bool]:
    o = float(bar.get("open", 0.0))
    h = float(bar.get("high", 0.0))
    l = float(bar.get("low", 0.0))
    c = float(bar.get("close", 0.0))
    body = abs(c - o)
    upper = max(0.0, h - max(o, c))
    lower = max(0.0, min(o, c) - l)
    bull_rej = c >= o and lower >= max(body * wick_ratio, (h - l) * 0.45) and (h - l) > 0
    bear_rej = c <= o and upper >= max(body * wick_ratio, (h - l) * 0.45) and (h - l) > 0
    bull_eng = False
    bear_eng = False
    if prev:
        po = float(prev.get("open", 0.0))
        pc = float(prev.get("close", 0.0))
        ph = float(prev.get("high", max(po, pc)))
        pl = float(prev.get("low", min(po, pc)))
        bull_eng = pc < po and c > o and c >= max(po, ph) and o <= pc
        bear_eng = pc > po and c < o and c <= min(po, pl) and o >= pc
    return {
        "bull_rejection": bull_rej,
        "bear_rejection": bear_rej,
        "bull_engulfing": bull_eng,
        "bear_engulfing": bear_eng,
    }


def _directional_context(features: dict[str, Any], closes_m5: list[float]) -> dict[str, Any]:
    ema9 = _ema_series(closes_m5, 9)
    ema21 = _ema_series(closes_m5, 21)
    ema50 = _ema_series(closes_m5, 50)
    ema200 = _ema_series(closes_m5, 200)
    h1 = _tf_block(features, "H1")
    m15 = _tf_block(features, "M15")

    def _tf_dir(tf: dict[str, Any]) -> str:
        e20, e50 = _num(tf.get("ema20")), _num(tf.get("ema50"))
        if not e20 or not e50:
            return "NEUTRAL"
        if float(e20) > float(e50):
            return "BUY"
        if float(e20) < float(e50):
            return "SELL"
        return "NEUTRAL"

    h1_dir = _tf_dir(h1)
    m15_dir = _tf_dir(m15)
    m5_dir = "NEUTRAL"
    channel_slope = "FLAT"
    if len(ema9) >= 2 and len(ema21) >= 2 and ema50:
        if ema9[-1] > ema9[-2] and ema21[-1] >= ema21[-2]:
            channel_slope = "UP"
        elif ema9[-1] < ema9[-2] and ema21[-1] <= ema21[-2]:
            channel_slope = "DOWN"
        if ema9[-1] > ema21[-1] and closes_m5[-1] >= ema50[-1]:
            m5_dir = "BUY"
        elif ema9[-1] < ema21[-1] and closes_m5[-1] <= ema50[-1]:
            m5_dir = "SELL"
    macro_dir = "NEUTRAL"
    if ema200 and closes_m5:
        macro_dir = "BUY" if closes_m5[-1] >= ema200[-1] else "SELL"

    return {
        "h1_dir": h1_dir,
        "m15_dir": m15_dir,
        "m5_dir": m5_dir,
        "macro_dir": macro_dir,
        "channel_slope": channel_slope,
        "ema9": ema9,
        "ema21": ema21,
        "ema50": ema50,
        "ema200": ema200,
    }


def _valid_ohlc(bar: dict[str, Any]) -> tuple[float, float, float, float] | None:
    try:
        values = tuple(float(bar[key]) for key in ("open", "high", "low", "close"))
    except (KeyError, TypeError, ValueError):
        return None
    if not all(isfinite(value) for value in values):
        return None
    open_p, high_p, low_p, close_p = values
    if low_p <= 0 or low_p > min(open_p, close_p) or high_p < max(open_p, close_p) or low_p > high_p:
        return None
    return values


def _setup(setup: str, side: str, reason: str) -> dict[str, str]:
    return {"setup": setup, "side": side, "reason": reason}


def detect_setup_a_trend_pullback(
    last: dict[str, Any], side: str, ema20: float, atr14: float,
    tolerance_atr: float = 0.2,
) -> dict[str, str] | None:
    values = _valid_ohlc(last)
    if values is None or side not in {"BUY", "SELL"} or atr14 <= 0:
        return None
    open_p, high_p, low_p, close_p = values
    tolerance = atr14 * tolerance_atr
    if side == "BUY":
        touched = low_p <= ema20 + tolerance and close_p >= ema20
        rejected = close_p > open_p and (open_p <= ema20 or open_p - low_p >= 0.5 * (close_p - open_p))
    else:
        touched = high_p >= ema20 - tolerance and close_p <= ema20
        rejected = close_p < open_p and (open_p >= ema20 or high_p - open_p >= 0.5 * (open_p - close_p))
    return _setup("A", side, "pullback_rejection") if rejected and touched else None


def detect_setup_b_range_breakout(
    last: dict[str, Any], prior: list[dict[str, Any]], atr14: float,
) -> dict[str, str] | None:
    values = _valid_ohlc(last)
    if values is None or len(prior) < 20 or atr14 <= 0:
        return None
    valid_prior = [_valid_ohlc(bar) for bar in prior]
    if any(bar is None for bar in valid_prior):
        return None
    _, _, _, close_p = values
    open_p = values[0]
    range_high = max(bar[1] for bar in valid_prior if bar is not None)
    range_low = min(bar[2] for bar in valid_prior if bar is not None)
    buffer = atr14 * 0.1
    if close_p > range_high + buffer and close_p > open_p:
        return _setup("B", "BUY", "range_breakout_close")
    if close_p < range_low - buffer and close_p < open_p:
        return _setup("B", "SELL", "range_breakout_close")
    return None


def detect_setup_c_sweep_reversal(
    last: dict[str, Any], prior: list[dict[str, Any]], atr14: float, strong_h1: str | None,
) -> dict[str, str] | None:
    values = _valid_ohlc(last)
    if values is None or len(prior) < 20 or atr14 <= 0:
        return None
    valid_prior = [_valid_ohlc(bar) for bar in prior]
    if any(bar is None for bar in valid_prior):
        return None
    open_p, high_p, low_p, close_p = values
    range_high = max(bar[1] for bar in valid_prior if bar is not None)
    range_low = min(bar[2] for bar in valid_prior if bar is not None)
    body = max(abs(close_p - open_p), atr14 * 0.05)
    prev = prior[-1]
    bearish = float(prev["close"]) > float(prev["open"]) and open_p >= float(prev["close"]) and close_p <= float(prev["open"])
    bullish = float(prev["close"]) < float(prev["open"]) and open_p <= float(prev["close"]) and close_p >= float(prev["open"])
    if not range_low < close_p < range_high:
        return None
    if high_p > range_high and (bearish or high_p - max(open_p, close_p) >= 1.5 * body) and strong_h1 != "BUY":
        return _setup("C", "SELL", "sweep_high_rejected")
    if low_p < range_low and (bullish or min(open_p, close_p) - low_p >= 1.5 * body) and strong_h1 != "SELL":
        return _setup("C", "BUY", "sweep_low_reclaimed")
    return None


def detect_setup_d_range_mean_reversion(
    last: dict[str, Any], range_high: float, range_low: float, rsi14: float, adx14: float,
    strong_h1: bool,
) -> dict[str, str] | None:
    values = _valid_ohlc(last)
    width = range_high - range_low
    if values is None or width <= 0 or not 0 <= adx14 < 26 or strong_h1:
        return None
    open_p, high_p, low_p, close_p = values
    edge = width * 0.22
    if not range_low <= close_p <= range_high:
        return None
    if low_p <= range_low + edge and (rsi14 <= 35 or close_p > open_p and low_p < range_low):
        return _setup("D", "BUY", "range_low_reversal")
    if high_p >= range_high - edge and (rsi14 >= 65 or close_p < open_p and high_p > range_high):
        return _setup("D", "SELL", "range_high_reversal")
    return None


def detect_setup_e_m5_momentum_breakout(
    last: dict[str, Any], prior: list[dict[str, Any]], atr14: float, m15_direction: str,
    session_name: str,
) -> dict[str, str] | None:
    values = _valid_ohlc(last)
    sessions = {"LONDON_MORNING", "LONDON_NY_OVERLAP", "NY_AFTERNOON"}
    if values is None or len(prior) < 20 or atr14 <= 0 or session_name not in sessions:
        return None
    valid_prior = [_valid_ohlc(bar) for bar in prior]
    if any(bar is None for bar in valid_prior):
        return None
    open_p, high_p, low_p, close_p = values
    patterns = _candle_pattern(last, prior[-1], 1.5)
    atrs = _atr_series(prior[-20:] + [last])
    if atrs[-1] <= atrs[-2] or abs(close_p - open_p) < atr14 * 0.25:
        return None
    range_high = max(bar[1] for bar in valid_prior if bar is not None)
    range_low = min(bar[2] for bar in valid_prior if bar is not None)
    if close_p > range_high and patterns["bull_engulfing"] and m15_direction != "SELL":
        return _setup("E", "BUY", "m5_momentum_breakout")
    if close_p < range_low and patterns["bear_engulfing"] and m15_direction != "BUY":
        return _setup("E", "SELL", "m5_momentum_breakout")
    return None


def _strong_h1_direction(h1: dict[str, Any], fallback_price: float) -> str | None:
    try:
        ema20 = float(h1["ema20"])
        ema50 = float(h1["ema50"])
        ema200 = float(h1["ema200"])
        adx = float(h1["adx14"])
        price = float(h1.get("close", fallback_price))
    except (KeyError, TypeError, ValueError):
        return None
    if not all(isfinite(value) for value in (ema20, ema50, ema200, adx, price)) or adx < 25:
        return None
    if ema20 > ema50 and price > ema200:
        return "BUY"
    if ema20 < ema50 and price < ema200:
        return "SELL"
    return None


def compute_setup_stops(
    setup: str, side: str, reference: float, atr14: float, config: dict[str, Any] | None = None,
) -> dict[str, float] | None:
    if setup not in {"A", "B", "C", "D", "E"} or side not in {"BUY", "SELL"} or reference <= 0 or atr14 <= 0:
        return None
    if not isfinite(reference) or not isfinite(atr14):
        return None
    cfg = config or {}
    if setup == "C":
        try:
            extreme = float(cfg["sweep_extreme"])
        except (KeyError, TypeError, ValueError):
            return None
        buffer = atr14 * min(0.5, max(0.3, _cfg(cfg, "sweep_stop_buffer_atr")))
        sl = extreme - buffer if side == "BUY" else extreme + buffer
        risk = reference - sl if side == "BUY" else sl - reference
        rr = 1.5
    elif setup == "D":
        edge = _num(cfg.get("range_edge"), reference)
        sl = edge - atr14 * 0.35 if side == "BUY" else edge + atr14 * 0.35
        risk = reference - sl if side == "BUY" else sl - reference
        rr = 1.35
    else:
        risk = atr14 * min(1.5, max(1.2, _cfg(cfg, "sl_atr_mult")))
        rr = min(1.8, max(1.5, _cfg(cfg, "min_risk_reward")))
        sl = reference - risk if side == "BUY" else reference + risk
    if risk <= 0 or not isfinite(risk):
        return None
    reward = risk * rr
    tp = reference + reward if side == "BUY" else reference - reward
    return {"sl": round(sl, 2), "tp": round(tp, 2), "risk": round(risk, 2), "reward": round(reward, 2), "rr": round(rr, 3)}


def _session_ranges(
    bars: list[dict[str, Any]], offset: float, bars_time_utc: bool = False,
) -> list[list[dict[str, Any]]]:
    # Only complete sessions from the current GMT day can serve as prior ranges.
    adjustment = 0.0 if bars_time_utc else offset
    current = float(bars[-1]["time"]) - adjustment
    day = current - current % 86400
    ranges = []
    for start, end in ((0, 7), (7, 10)):
        if current < day + end * 3600:
            continue
        rows = [bar for bar in bars[:-1]
                if day + start * 3600 <= float(bar["time"]) - adjustment < day + end * 3600]
        if len(rows) == (end - start) * 12:
            ranges.append(rows)
    return ranges


def _bias(tf: dict[str, Any]) -> str:
    fast, slow = _num(tf.get("ema20")), _num(tf.get("ema50"))
    slope = _num(tf.get("ema20_slope", tf.get("ema_slope")))
    if fast > slow > 0 and slope > 0:
        return "BUY"
    if slow > fast > 0 and slope < 0:
        return "SELL"
    return "NEUTRAL"


def detect_setup_candidates(
    snapshot: dict[str, Any], features: dict[str, Any], config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = config or {}
    bars = closed_bars(snapshot, "M5")
    session = classify_session_gmt(_utc_epoch(snapshot))
    reasons = dict.fromkeys("ABCDE", "no_trigger")
    result = {"candidates": [], "reasons": reasons, "session": session,
              "vol": {"atr14": 0.0, "regime": "UNKNOWN", "ratio": 1.0}}
    if len(bars) < 21 or any(_valid_ohlc(bar) is None for bar in bars):
        result["reasons"] = dict.fromkeys("ABCDE", "invalid_closed_m5_bars")
        return result
    vol = volatility_state(bars, cfg)
    result["vol"] = vol
    atr = vol["atr14"]
    if not isfinite(atr) or atr <= 0:
        result["reasons"] = dict.fromkeys("ABCDE", "invalid_atr")
        return result
    last, prior = bars[-1], bars[-21:-1]
    m5, m15, h1 = (_tf_block(features, tf) for tf in ("M5", "M15", "H1"))
    closes = [float(bar["close"]) for bar in bars]
    ctx = _directional_context(features, closes)
    strong = _strong_h1_direction(h1, closes[-1])
    ema200 = _num(h1.get("ema200"))
    h1_close = _num(h1.get("close"), closes[-1])
    macro = "NEUTRAL"
    if ema200 > 0 and ema200 != h1_close:
        macro = "BUY" if h1_close > ema200 else "SELL"
    aligned = _bias(h1) if _bias(h1) == _bias(m15) else "NEUTRAL"
    trend = macro if macro != "NEUTRAL" else aligned
    adx = _num(m15.get("adx14"), -1)
    rsi = _num(m5.get("rsi14"), 50.0)
    patterns = _candle_pattern(last, prior[-1], 1.5)
    high = max(float(bar["high"]) for bar in prior)
    low = min(float(bar["low"]) for bar in prior)
    levels = [ctx["ema9"][-1], ctx["ema21"][-1], high if trend == "BUY" else low]
    offset = _num(snapshot.get("server_gmt_offset_sec"))
    bars_time_utc = snapshot.get("bars_time_utc") is True
    adjustment = 0.0 if bars_time_utc else offset
    day = (float(last["time"]) - adjustment) // 86400
    today = [b for b in bars if (float(b["time"]) - adjustment) // 86400 == day]
    volume = sum(_num(b.get("tick_volume")) for b in today)
    if volume > 0:
        levels.append(sum((float(b["high"]) + float(b["low"]) + float(b["close"])) *
                          _num(b.get("tick_volume")) for b in today) / (3 * volume))
    pullback = None
    for level in levels:
        pullback = detect_setup_a_trend_pullback(last, trend, level, atr)
        if pullback:
            break
    breakout = detect_setup_b_range_breakout(last, prior, atr)
    sweep = detect_setup_c_sweep_reversal(last, prior, atr, strong)
    for rows in _session_ranges(bars, offset, bars_time_utc=bars_time_utc):
        breakout = breakout or detect_setup_b_range_breakout(last, rows, atr)
        sweep = sweep or detect_setup_c_sweep_reversal(last, rows, atr, strong)
    if not breakout and len(bars) >= 22:
        old = bars[-22:-2]
        previous = detect_setup_b_range_breakout(prior[-1], old, atr)
        if previous:
            buy = previous["side"] == "BUY"
            boundary = max(float(b["high"]) for b in old) if buy else min(float(b["low"]) for b in old)
            touch = float(last["low"] if buy else last["high"])
            if abs(touch - boundary) <= 0.2 * atr and (closes[-1] > boundary if buy else closes[-1] < boundary):
                breakout = _setup("B", previous["side"], "range_breakout_retest")
    found = [pullback, breakout, sweep,
             detect_setup_d_range_mean_reversion(last, high, low, rsi, adx, strong is not None),
             detect_setup_e_m5_momentum_breakout(last, prior, atr, ctx["m15_dir"], session["name"])]
    result.update(strong_h1=strong, rsi14=rsi, patterns=patterns, ema200=ema200 or None,
                  channel_slope=ctx["channel_slope"], dirs={"H1": ctx["h1_dir"], "M15": ctx["m15_dir"],
                  "M5": ctx["m5_dir"], "MACRO_200": macro}, swing_low=low, swing_high=high)
    for candidate in found:
        if not candidate:
            continue
        setup, side = candidate["setup"], candidate["side"]
        buy = side == "BUY"
        if session["name"] == "ASIA_QUIET" and setup in ("A", "B", "E"):
            reasons[setup] = "asia_range_or_sweep_only"
            continue
        if setup == "C" and _bias(m15) not in (side, "NEUTRAL"):
            reasons[setup] = "opposing_m15"
            continue
        reference = _num(snapshot.get("ask" if buy else "bid"))
        levels_cfg = {**cfg, "sweep_extreme": last["low" if buy else "high"], "range_edge": low if buy else high}
        stops = compute_setup_stops(setup, side, reference, atr, levels_cfg)
        sign = 1 if buy else -1
        risk = (reference - stops["sl"]) * sign if stops else 0
        reward = (stops["tp"] - reference) * sign if stops else 0
        if (not stops or min(stops["sl"], stops["tp"]) <= 0 or
                not max(1.5, _cfg(cfg, "min_sl_usd")) <= risk <= min(15., _cfg(cfg, "max_sl_usd")) or
                reward < risk * max(1.2, _cfg(cfg, "min_risk_reward"))):
            reasons[setup] = "stop_outside_hard_risk_limits"
            continue
        prefix = "bull" if buy else "bear"
        score = 45 + max(0, session["score_bonus"])
        score += 12 if macro == side else 0
        score += 12 if aligned == side else 0
        score += 8 if (50 <= rsi <= 72 if buy else 28 <= rsi <= 50) else 0
        score += 5 if ctx["channel_slope"] == ("UP" if buy else "DOWN") else 0
        score += 8 if patterns[prefix + "_rejection"] or patterns[prefix + "_engulfing"] else 0
        score += 5 if vol["regime"] == "NORMAL" else -12
        score += 5 if setup == "E" else 0
        if abs(closes[-1] - ctx["ema21"][-1]) > 2.5 * atr:
            score -= 12
        result["candidates"].append({**candidate, **stops, "score": min(100, score),
                                     "reference": reference, "atr14": atr, "strong_h1": strong})
        reasons[setup] = candidate["reason"]
    return result


def detect_scalping_events(snapshot: dict[str, Any], features: dict[str, Any],
                           config: dict[str, Any] | None = None) -> dict[str, Any]:
    result = detect_setup_candidates(snapshot, features, config)
    candidate = max(result["candidates"], key=lambda item: (item["score"], item["setup"] == "E"), default={})
    result.update(candidate=candidate, event=candidate.get("reason", ""), side=candidate.get("side", ""))
    return result


def compute_atr_stops(
    side: str,
    reference: float,
    atr14: float,
    config: dict[str, Any] | None = None,
    swing_price: float | None = None,
) -> dict[str, float] | None:
    if side not in {"BUY", "SELL"} or reference <= 0 or atr14 <= 0:
        return None
    min_sl = _cfg(config, "min_sl_usd")
    max_sl = _cfg(config, "max_sl_usd")
    min_rr = _cfg(config, "min_risk_reward")
    sl_mult = _cfg(config, "sl_atr_mult")
    tp_mult = _cfg(config, "tp_atr_mult")
    swing_buf = _cfg(config, "swing_sl_buffer_atr") * atr14

    raw_risk = atr14 * sl_mult
    if swing_price is not None and isfinite(swing_price):
        swing_risk = (reference - (swing_price - swing_buf)) if side == "BUY" else ((swing_price + swing_buf) - reference)
        if min_sl <= swing_risk <= max_sl:
            raw_risk = min(max(raw_risk, swing_risk), max_sl)
    risk = min(max(raw_risk, min_sl), max_sl)
    reward = max(atr14 * tp_mult, risk * max(min_rr, tp_mult / max(sl_mult, 0.1)))
    if side == "BUY":
        sl, tp = round(reference - risk, 2), round(reference + reward, 2)
    else:
        sl, tp = round(reference + risk, 2), round(reference - reward, 2)
    return {"sl": sl, "tp": tp, "risk": round(risk, 2), "reward": round(reward, 2), "rr": round(reward / risk, 3)}


def evaluate_scalping_entry(snapshot: dict[str, Any], features: dict[str, Any],
                            config: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = config or {}
    det = detect_scalping_events(snapshot, features, cfg)
    session, vol = det["session"], det["vol"]
    atr = vol["atr14"]
    spread_limit = dynamic_spread_limit(atr, cfg)
    bid, ask = _num(snapshot.get("bid")), _num(snapshot.get("ask"))
    spread = max(_snapshot_spread(snapshot), ask - bid)
    hard = []
    if not str(snapshot.get("symbol", "XAUUSD")).upper().startswith("XAUUSD"):
        hard.append("unsupported_symbol")
    if bid <= 0 or ask < bid:
        hard.append("invalid_quote")
    if session["hard_block"] or session["name"] == "UNKNOWN":
        hard.append("session_" + session["name"].lower())
    if spread > spread_limit + 1e-9:
        hard.append(f"spread_too_wide:{spread:.3f}>{spread_limit:.3f}")
    if vol["regime"] == "SPIKE":
        hard.append(f"atr_spike:{vol['ratio']:.2f}x")
    if not isfinite(atr) or not _cfg(cfg, "min_atr_price", 0.15) <= atr <= _cfg(cfg, "max_atr_price", 20.):
        hard.append("invalid_atr_or_closed_bars")
    for key in ("trading_allowed", "account_allowed", "trading_enabled"):
        if snapshot.get(key) is False:
            hard.append(key + "_disabled")
    for key in ("position_count", "positions_count", "pending_count", "orders_count", "order_count",
                "waiting_review", "waiting_review_pid", "cooldown_active", "news_blocked", "unresolved_trade"):
        if snapshot.get(key) not in (0, None, False, "0", ""):
            hard.append(key)
    account = snapshot.get("account") or {}
    trades = snapshot.get("daily_trades", account.get("daily_trades", 0))
    if _num(trades, -1) < 0:
        hard.append("daily_trade_count_unavailable")
    elif _num(trades, 8) >= min(8, _cfg(cfg, "max_daily_trades", 8)):
        hard.append("daily_trade_limit")
    pnl = snapshot.get("day_pnl_usd", snapshot.get("daily_pnl", account.get("daily_pnl_usd")))
    daily_loss_limit = snapshot.get("daily_loss_limit_usd", _cfg(cfg, "max_daily_loss_usd", float("inf")))
    if pnl is not None and _num(pnl, float("-inf")) <= -_num(daily_loss_limit, float("inf")):
        hard.append("daily_loss_limit")
    candidate = det["candidate"]
    score = candidate.get("score", 0)
    threshold = _cfg(cfg, "asia_min_quality_score" if session["name"] == "ASIA_QUIET" else "min_quality_score")
    side = det["side"]
    conflict = any(c["side"] != side for c in det["candidates"])
    if side:
        conflict |= any(det["dirs"][tf] not in (side, "NEUTRAL") for tf in ("H1", "M15"))
    result = {
        "hard_ok": not hard, "hard_reasons": hard, "action": "HOLD", "event": det["event"],
        "setup": candidate.get("setup", ""), "setups": det["reasons"], "conflict": conflict,
        "quality_score": score, "min_quality_score": threshold, "spread_limit": spread_limit,
        "drift_limit": dynamic_drift_limit(atr, cfg), "session": session["name"],
        "vol_regime": vol["regime"], "atr_ratio": vol["ratio"], "atr14": atr,
    }
    if hard:
        result["reason"] = ",".join(hard)
    elif not candidate:
        result["reason"] = "no_setup"
    elif score < threshold:
        result["reason"] = "score_below_threshold"
    else:
        result.update(action=side, reason=det["event"], reference=candidate["reference"],
                      sl=candidate["sl"], tp=candidate["tp"], rr=candidate["rr"],
                      rsi14=det["rsi14"], ema200=det["ema200"])
    return result
