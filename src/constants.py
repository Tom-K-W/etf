from __future__ import annotations

from pathlib import Path


DEFAULT_CONFIG_PATH = Path("config.json")
DEFAULT_TIMEZONE = "Asia/Tokyo"
DEFAULT_DATA_PERIOD = "260d"
DEFAULT_CHART_DIR = Path("charts")
DEFAULT_STATE_PATH = Path(".runtime/state.json")
DISCLAIMER = "これは売買を指示するものではありません。事前ルールに基づく評価です。"

TAKE_PROFIT_PCT = 12.0
STOP_LOSS_PCT = -4.0
RSI_OVERBOUGHT = 70.0
RSI_OVERSOLD = 30.0

SCORE_WEIGHTS = {
    "above_ma20": 20,
    "above_ma100": 20,
    "breakout_5day": 20,
    "not_extended_from_ma20": 10,
    "volume_above_average": 10,
    "rsi_below_70": 10,
    "trend_continuation": 10,
    "macd_bullish": 10,
    "rr_attractive": 10,
    "ma20_distance_good": 10,
    "ma100_distance_good": 5,
    "near_primary_entry": 10,
    "entry_easy": 5,
}

MAX_SCORE = 100
