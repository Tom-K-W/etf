from __future__ import annotations

from models import IndicatorSnapshot
from engine.score import score_indicators, stars_for_score


def snapshot(**overrides) -> IndicatorSnapshot:
    values = {
        "close": 120.0,
        "high": 121.0,
        "volume": 2_000_000.0,
        "ma20": 110.0,
        "ma100": 100.0,
        "previous_5day_high": 119.0,
        "volume_ma20": 1_000_000.0,
        "rsi14": 60.0,
        "macd": 2.0,
        "macd_signal": 1.0,
        "macd_histogram": 1.0,
        "macd_cross": "golden",
        "weekly_return_pct": 2.0,
    }
    values.update(overrides)
    return IndicatorSnapshot(**values)


def test_score_is_capped_at_100_even_with_extra_macd_points() -> None:
    score = score_indicators(snapshot())

    assert score.total == 100
    assert score.stars == "★★★★★"


def test_rsi_over_70_misses_rsi_points() -> None:
    score = score_indicators(snapshot(rsi14=72.0))

    assert "rsi_below_70" in score.missed


def test_stars_for_score() -> None:
    assert stars_for_score(90) == "★★★★★"
    assert stars_for_score(61) == "★★★★☆"
