from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from engine.evaluator import evaluate_symbol
from models import SymbolConfig


def make_breakout_data(rows: int = 140) -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=rows, freq="B")
    close = [100 + index * 0.4 for index in range(rows)]
    close[-1] = close[-2] + 8
    high = [value + 1 for value in close]
    high[-6:-1] = [close[-2] + offset for offset in [1, 2, 3, 4, 5]]
    high[-1] = close[-1] + 1
    return pd.DataFrame(
        {
            "Open": [value - 0.5 for value in close],
            "High": high,
            "Low": [value - 1 for value in close],
            "Close": close,
            "Volume": [1_000_000 + index * 2_000 for index in range(rows)],
        },
        index=dates,
    )


def test_unheld_breakout_becomes_buy_candidate() -> None:
    evaluation = evaluate_symbol(
        SymbolConfig(symbol="QQQ", entry_price=None),
        make_breakout_data(),
        datetime(2026, 7, 5, tzinfo=ZoneInfo("Asia/Tokyo")),
    )

    assert evaluation.status == "買い候補"
    assert evaluation.is_buy_candidate is True


def test_holding_profit_reaches_take_profit_candidate() -> None:
    evaluation = evaluate_symbol(
        SymbolConfig(symbol="SMH", entry_price=100.0),
        make_breakout_data(),
        datetime(2026, 7, 5, tzinfo=ZoneInfo("Asia/Tokyo")),
    )

    assert evaluation.status == "利確候補"
    assert evaluation.profit_loss_pct is not None
    assert evaluation.profit_loss_pct >= 12
