from __future__ import annotations

import logging

import pandas as pd
import yfinance as yf

from constants import DEFAULT_DATA_PERIOD


LOGGER = logging.getLogger(__name__)


def fetch_daily_data(symbol: str, period: str = DEFAULT_DATA_PERIOD) -> pd.DataFrame:
    LOGGER.info("Fetching daily data for %s", symbol)
    data = yf.download(
        tickers=symbol,
        period=period,
        interval="1d",
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    if data.empty:
        raise RuntimeError(f"No market data was returned for {symbol}")
    if hasattr(data.columns, "nlevels") and data.columns.nlevels > 1:
        data.columns = data.columns.get_level_values(0)
    required_columns = {"Open", "High", "Low", "Close", "Volume"}
    missing_columns = required_columns - set(data.columns)
    if missing_columns:
        raise RuntimeError(f"Market data for {symbol} is missing columns: {sorted(missing_columns)}")
    data = data.dropna(subset=["High", "Close", "Volume"]).copy()
    if len(data) < 120:
        raise RuntimeError(f"Not enough daily data for {symbol}. Required 120 rows, got {len(data)}")
    return data
