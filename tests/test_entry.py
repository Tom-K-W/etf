from __future__ import annotations

import pandas as pd

from engine.entry import AICommentGenerator, EntryPriceCalculator, PositionSizer, RiskRewardCalculator
from models import IndicatorSnapshot


def make_data(rows: int = 140) -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=rows, freq="B")
    close = pd.Series([100 + index * 0.5 for index in range(rows)], index=dates)
    volume = [1_000_000 + index * 1_000 for index in range(rows)]
    volume[-3] = 5_000_000
    return pd.DataFrame(
        {
            "Open": close - 0.4,
            "High": close + 1.0,
            "Low": close - 1.0,
            "Close": close,
            "Volume": volume,
        },
        index=dates,
    )


def snapshot(**overrides) -> IndicatorSnapshot:
    values = {
        "close": 170.0,
        "high": 171.0,
        "volume": 2_000_000.0,
        "ma20": 165.0,
        "ma100": 140.0,
        "previous_5day_high": 169.9,
        "volume_ma20": 1_500_000.0,
        "rsi14": 61.0,
        "macd": 2.0,
        "macd_signal": 1.0,
        "macd_histogram": 1.0,
        "macd_cross": "golden",
        "weekly_return_pct": 2.0,
    }
    values.update(overrides)
    return IndicatorSnapshot(**values)


def test_risk_reward_calculator_uses_default_4_to_12_profile() -> None:
    profile = RiskRewardCalculator().calculate(100.0)

    assert profile.stop == 96.0
    assert profile.target == 112.0
    assert profile.rr == 3.0


def test_position_sizer_uses_fx_rate_and_integer_shares() -> None:
    plan = PositionSizer().calculate(500_000, 526.0, "JPY", 150.0)

    assert plan is not None
    assert plan.quantity == 6
    assert plan.remaining_cash == 26_600


def test_entry_price_calculator_returns_three_candidates() -> None:
    candidates = EntryPriceCalculator().calculate(make_data(), snapshot(), 500_000, "JPY", 150.0)

    assert [candidate.rank for candidate in candidates] == [1, 2, 3]
    assert candidates[0].label == "20MA押し目"
    assert candidates[0].rating == "◎"
    assert candidates[2].price == 170.0


def test_ai_comment_mentions_rr_and_waiting_for_pullback() -> None:
    candidates = EntryPriceCalculator().calculate(make_data(), snapshot(), 500_000, "JPY", 150.0)
    comment = AICommentGenerator().generate(snapshot(close=180.0), candidates, "今日は待ち")

    assert "RRは3.0" in comment
    assert "待つ方が期待値は高い" in comment
