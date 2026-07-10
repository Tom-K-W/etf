from __future__ import annotations

import pandas as pd

from models import IndicatorSnapshot


def with_indicators(data: pd.DataFrame) -> pd.DataFrame:
    enriched = data.copy()
    close = enriched["Close"]
    enriched["MA20"] = close.rolling(window=20).mean()
    enriched["MA100"] = close.rolling(window=100).mean()
    enriched["Prev5High"] = enriched["High"].shift(1).rolling(window=5).max()
    enriched["VolumeMA20"] = enriched["Volume"].rolling(window=20).mean()
    enriched["RSI14"] = calculate_rsi(close, period=14)

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    enriched["MACD"] = ema12 - ema26
    enriched["MACDSignal"] = enriched["MACD"].ewm(span=9, adjust=False).mean()
    enriched["MACDHistogram"] = enriched["MACD"] - enriched["MACDSignal"]
    return enriched


def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    average_gain = gains.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    average_loss = losses.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    relative_strength = average_gain / average_loss
    return 100 - (100 / (1 + relative_strength))


def latest_snapshot(data: pd.DataFrame) -> IndicatorSnapshot:
    enriched = with_indicators(data).dropna(subset=["MA20", "MA100", "Prev5High", "VolumeMA20", "RSI14"])
    if len(enriched) < 2:
        raise RuntimeError("Not enough data after indicator calculation")
    latest = enriched.iloc[-1]
    previous = enriched.iloc[-2]
    weekly_return_pct = calculate_weekly_return_pct(enriched)
    return IndicatorSnapshot(
        close=float(latest["Close"]),
        high=float(latest["High"]),
        volume=float(latest["Volume"]),
        ma20=float(latest["MA20"]),
        ma100=float(latest["MA100"]),
        previous_5day_high=float(latest["Prev5High"]),
        volume_ma20=float(latest["VolumeMA20"]),
        rsi14=float(latest["RSI14"]),
        macd=float(latest["MACD"]),
        macd_signal=float(latest["MACDSignal"]),
        macd_histogram=float(latest["MACDHistogram"]),
        macd_cross=detect_macd_cross(previous, latest),
        weekly_return_pct=weekly_return_pct,
    )


def detect_macd_cross(previous: pd.Series, latest: pd.Series) -> str | None:
    previous_histogram = float(previous["MACDHistogram"])
    latest_histogram = float(latest["MACDHistogram"])
    if previous_histogram <= 0 < latest_histogram:
        return "golden"
    if previous_histogram >= 0 > latest_histogram:
        return "dead"
    return None


def calculate_weekly_return_pct(data: pd.DataFrame) -> float | None:
    if len(data) < 6:
        return None
    latest_close = float(data["Close"].iloc[-1])
    previous_week_close = float(data["Close"].iloc[-6])
    if previous_week_close == 0:
        return None
    return (latest_close / previous_week_close - 1) * 100
