from __future__ import annotations

import pandas as pd

from engine.indicators import latest_snapshot, with_indicators


def make_data(rows: int = 140) -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=rows, freq="B")
    close = pd.Series([100 + index * 0.5 for index in range(rows)], index=dates)
    return pd.DataFrame(
        {
            "Open": close - 0.4,
            "High": close + 1.0,
            "Low": close - 1.0,
            "Close": close,
            "Volume": [1_000_000 + index * 1_000 for index in range(rows)],
        },
        index=dates,
    )


def test_latest_snapshot_uses_previous_5day_high_without_today() -> None:
    data = make_data()
    data.iloc[-1, data.columns.get_loc("High")] = 999.0

    snapshot = latest_snapshot(data)

    assert snapshot.previous_5day_high < 999.0


def test_with_indicators_adds_rsi_and_macd_columns() -> None:
    data = with_indicators(make_data())

    assert "RSI14" in data.columns
    assert "MACD" in data.columns
    assert "MACDSignal" in data.columns
    assert "MACDHistogram" in data.columns
