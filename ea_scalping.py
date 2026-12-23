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
    "swing_sl_buffer_atr": 0.2,
    "be_trigger_atr": 1.0,
    "time_stop_minutes": 30.0,
    "max_spread_price": 0.80,
    "spread_atr_pct": 0.25,
    "max_spread_cap_usd": 1.50,
    "max_entry_drift_usd": 1.20,
    "drift_atr_pct": 0.35,
    "max_drift_cap_usd": 2.50,
    "atr_sma_period": 50.0,
    "atr_low_ratio": 0.75,
    "atr_spike_ratio": 2.0,
    "pullback_zone_atr": 0.65,
    "wick_body_ratio": 1.2,
    "london_asia_range_max_atr": 1.5,
    "london_breakout_body_atr": 0.25,
    "london_adx_min": 20.0,
    "min_quality_score": 60.0,
    "asia_min_quality_score": 72.0,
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


def _rsi_series(closes: list[float], period: int = 14) -> list[float]:
    if len(closes) <= period:
        return []
    out: list[float] = []
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        if i > period:
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss <= 1e-12:
            out.append(100.0)
        else:
            rs = avg_gain / avg_loss
            out.append(100.0 - 100.0 / (1.0 + rs))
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


def _sorted_bars(snapshot: dict[str, Any], tf: str) -> list[dict[str, Any]]:
    raw = snapshot.get("bars", {}).get(tf, [])
    if not isinstance(raw, list):
        return []
    return sorted((b for b in raw if isinstance(b, dict)), key=lambda b: float(b.get("time", 0)))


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
    dt = datetime.fromtimestamp(numeric, tz=timezone.utc)
    hour = dt.hour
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
        e20, e50 = tf.get("ema20"), tf.get("ema50")
        if e20 is None or e50 is None:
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


def _detect_london_breakout(
    bars_m15: list[dict[str, Any]],
    m15_atr: float,
    m15_adx: float,
    session_name: str,
    config: dict[str, Any],
) -> tuple[str, str]:
    if session_name != "LONDON_MORNING" or len(bars_m15) < 8 or m15_atr <= 0:
        return "", ""
    if m15_adx < _cfg(config, "london_adx_min"):
        return "", ""
    asia_bars = [
        b for b in bars_m15[:-1]
        if 0 <= datetime.fromtimestamp(float(b.get("time", 0)), tz=timezone.utc).hour < 7
    ]
    if len(asia_bars) < 4:
        return "", ""
    asia_high = max(float(b["high"]) for b in asia_bars)
    asia_low = min(float(b["low"]) for b in asia_bars)
    if (asia_high - asia_low) > m15_atr * _cfg(config, "london_asia_range_max_atr"):
        return "", ""
    last = bars_m15[-1]
    close_p = float(last["close"])
    open_p = float(last["open"])
    body_min = m15_atr * _cfg(config, "london_breakout_body_atr")
    if close_p > asia_high + body_min and close_p > open_p:
        return "BUY", "london_open_breakout"
    if close_p < asia_low - body_min and close_p < open_p:
        return "SELL", "london_open_breakout"
    return "", ""


def detect_scalping_events(
    snapshot: dict[str, Any],
    features: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = config or {}
    bars_m5 = _sorted_bars(snapshot, "M5")
    bars_m15 = _sorted_bars(snapshot, "M15")
    if len(bars_m5) < 25:
        return {"event": "", "side": "", "rsi14": 50.0, "patterns": {}, "vol": {"regime": "UNKNOWN", "atr14": 0.0, "ratio": 1.0}}

    closes_m5 = [float(b.get("close", 0.0)) for b in bars_m5]
    vol = volatility_state(bars_m5, cfg)
    m5_feat = _tf_block(features, "M5")
    m15_feat = _tf_block(features, "M15")
    atr14 = vol["atr14"] or float(m5_feat.get("atr14") or 0.0)
    rsi_vals = _rsi_series(closes_m5, 14)
    rsi14 = float(m5_feat.get("rsi14") or (rsi_vals[-1] if rsi_vals else 50.0))
    rsi_prev = rsi_vals[-2] if len(rsi_vals) >= 2 else rsi14
    ctx = _directional_context(features, closes_m5)
    ema9, ema21, ema50 = ctx["ema9"], ctx["ema21"], ctx["ema50"]
    last_bar, prev_bar = bars_m5[-1], bars_m5[-2]
    patterns = _candle_pattern(last_bar, prev_bar, _cfg(cfg, "wick_body_ratio"))
    session = classify_session_gmt(snapshot.get("timestamp") or last_bar.get("time") or 0.0)

    event, side = "", ""
    # 1) M15 伦敦开盘亚盘箱体突破
    m15_atr = float(m15_feat.get("atr14") or (atr14 * 1.6))
    m15_adx = float(m15_feat.get("adx14") or 0.0)
    lo_side, lo_event = _detect_london_breakout(bars_m15, m15_atr, m15_adx, session["name"], cfg)
    if lo_side:
        side, event = lo_side, lo_event

    # 2) M5 双均线通道回撤拒绝 / 突破吞没 + RSI 50 中轴确认
    zone = max(atr14 * _cfg(cfg, "pullback_zone_atr"), 0.5)
    if not event and len(ema9) >= 2 and len(ema21) >= 2 and len(ema50) >= 2:
        low_p, high_p, close_p = float(last_bar["low"]), float(last_bar["high"]), float(last_bar["close"])
        near_buy_ema = any(abs(low_p - e) <= zone or (low_p <= e <= close_p) for e in (ema9[-1], ema21[-1], ema50[-1]))
        near_sell_ema = any(abs(high_p - e) <= zone or (close_p <= e <= high_p) for e in (ema9[-1], ema21[-1], ema50[-1]))
        higher_buy = ctx["h1_dir"] == "BUY" or ctx["m15_dir"] == "BUY"
        higher_sell = ctx["h1_dir"] == "SELL" or ctx["m15_dir"] == "SELL"

        if higher_buy and near_buy_ema and (patterns["bull_rejection"] or patterns["bull_engulfing"]) and 38.0 <= rsi14 <= 60.0:
            side, event = "BUY", "pullback_rejection"
        elif higher_sell and near_sell_ema and (patterns["bear_rejection"] or patterns["bear_engulfing"]) and 40.0 <= rsi14 <= 62.0:
            side, event = "SELL", "pullback_rejection"

    # 3) M5 动量 EMA 9/21 收盘金叉/死叉 + 斜率一致 + RSI 动量带（多 50-72 避>80，空 28-50 避<20）
    if not event and len(ema9) >= 3 and len(ema21) >= 3:
        cross_up = ema9[-2] <= ema21[-2] and ema9[-1] > ema21[-1]
        cross_dn = ema9[-2] >= ema21[-2] and ema9[-1] < ema21[-1]
        if cross_up and 50.0 <= rsi14 <= 72.0 and rsi14 >= rsi_prev - 1.0:
            side, event = "BUY", "momentum_cross"
        elif cross_dn and 28.0 <= rsi14 <= 50.0 and rsi14 <= rsi_prev + 1.0:
            side, event = "SELL", "momentum_cross"

    return {
        "event": event,
        "side": side,
        "rsi14": round(rsi14, 2),
        "patterns": patterns,
        "vol": vol,
        "session": session,
        "channel_slope": ctx["channel_slope"],
        "dirs": {
            "H1": ctx["h1_dir"],
            "M15": ctx["m15_dir"],
            "M5": ctx["m5_dir"],
            "MACRO_200": ctx["macro_dir"],
        },
        "ema200": round(ctx["ema200"][-1], 2) if ctx["ema200"] else None,
        "swing_low": min(float(b["low"]) for b in bars_m5[-6:]),
        "swing_high": max(float(b["high"]) for b in bars_m5[-6:]),
    }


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


def evaluate_scalping_entry(
    snapshot: dict[str, Any],
    features: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = config or {}
    det = detect_scalping_events(snapshot, features, cfg)
    vol = det["vol"]
    m5_feat = _tf_block(features, "M5")
    m15_feat = _tf_block(features, "M15")
    atr14 = vol["atr14"] or float(m5_feat.get("atr14") or 0.0)
    session = det.get("session") or classify_session_gmt(float(snapshot.get("timestamp") or 0.0))
    spread = _snapshot_spread(snapshot)
    spread_limit = dynamic_spread_limit(atr14, cfg)

    # 第一层：硬风控红线（仅保留真正致命风控）
    hard_reasons: list[str] = []
    if session.get("hard_block"):
        hard_reasons.append(f"session_rollover:{session.get('hour_gmt')}GMT")
    if spread > spread_limit + 1e-9:
        hard_reasons.append(f"spread_too_wide:{spread:.2f}>{spread_limit:.2f}")
    if vol["regime"] == "SPIKE":
        hard_reasons.append(f"atr_spike:{vol['ratio']:.2f}x")
    if atr14 < float(cfg.get("min_atr_price", 0.15)):
        hard_reasons.append(f"atr_too_low:{atr14:.2f}")

    if hard_reasons:
        return {
            "hard_ok": False,
            "hard_reasons": hard_reasons,
            "action": "HOLD",
            "event": det["event"],
            "quality_score": 0,
            "spread_limit": spread_limit,
            "drift_limit": dynamic_drift_limit(atr14, cfg),
            "session": session["name"],
            "vol_regime": vol["regime"],
            "atr_ratio": vol["ratio"],
        }

    side = det["side"]
    event = det["event"]
    if side not in {"BUY", "SELL"} or not event:
        return {
            "hard_ok": True,
            "hard_reasons": [],
            "action": "HOLD",
            "event": "",
            "quality_score": 0,
            "spread_limit": spread_limit,
            "drift_limit": dynamic_drift_limit(atr14, cfg),
            "session": session["name"],
            "vol_regime": vol["regime"],
            "atr_ratio": vol["ratio"],
        }

    # 第二层：分层入场质量评分（ADX 仅作次级加分，绝不串联 AND 一票否决）
    score = 45
    dirs = det["dirs"]
    if dirs["H1"] == side:
        score += 12
    if dirs["M15"] == side:
        score += 12
    if dirs["MACRO_200"] == side:
        score += 8
    if (side == "BUY" and det.get("channel_slope") == "UP") or (side == "SELL" and det.get("channel_slope") == "DOWN"):
        score += 5
    m15_adx = float(m15_feat.get("adx14") or 0.0)
    if m15_adx >= 25.0:
        score += 5
    score += int(session.get("score_bonus", 0))
    if vol["regime"] == "NORMAL":
        score += 8
    elif vol["regime"] == "LOW_VOL":
        score -= 12

    min_score = _cfg(cfg, "asia_min_quality_score") if session["name"] == "ASIA_QUIET" else _cfg(cfg, "min_quality_score")
    reference = float((snapshot.get("ask") if side == "BUY" else snapshot.get("bid")) or 0.0)
    if reference <= 0:
        reference = float(m5_feat.get("close") or 0.0)
    swing_p = det["swing_low"] if side == "BUY" else det["swing_high"]
    stops = compute_atr_stops(side, reference, atr14, cfg, swing_price=swing_p)
    if not stops or score < min_score:
        return {
            "hard_ok": True,
            "hard_reasons": [],
            "action": "HOLD",
            "event": event,
            "quality_score": score,
            "min_quality_score": min_score,
            "spread_limit": spread_limit,
            "drift_limit": dynamic_drift_limit(atr14, cfg),
            "session": session["name"],
            "vol_regime": vol["regime"],
            "atr_ratio": vol["ratio"],
        }

    return {
        "hard_ok": True,
        "hard_reasons": [],
        "action": side,
        "event": event,
        "quality_score": score,
        "min_quality_score": min_score,
        "reference": round(reference, 2),
        "sl": stops["sl"],
        "tp": stops["tp"],
        "rr": stops["rr"],
        "spread_limit": spread_limit,
        "drift_limit": dynamic_drift_limit(atr14, cfg),
        "session": session["name"],
        "vol_regime": vol["regime"],
        "atr_ratio": vol["ratio"],
        "rsi14": det["rsi14"],
        "ema200": det["ema200"],
    }
