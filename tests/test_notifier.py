from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from engine.entry import EntryPriceCalculator
from engine.notifier import format_evaluation_block
from models import Evaluation, IndicatorSnapshot, ScoreBreakdown


def snapshot() -> IndicatorSnapshot:
    return IndicatorSnapshot(
        close=170.0,
        high=171.0,
        volume=2_000_000.0,
        ma20=165.0,
        ma100=140.0,
        previous_5day_high=169.9,
        volume_ma20=1_500_000.0,
        rsi14=61.0,
        macd=2.0,
        macd_signal=1.0,
        macd_histogram=1.0,
        macd_cross="golden",
        weekly_return_pct=2.0,
    )


def test_format_evaluation_block_includes_entry_candidates_and_comment() -> None:
    indicators = snapshot()
    candidates = [
        EntryPriceCalculator().create_candidate(1, "20MA押し目", 165.0, "◎", "reason", 500_000, "JPY", 150.0)
    ]
    evaluation = Evaluation(
        symbol="QQQ",
        evaluated_at=datetime(2026, 7, 5, tzinfo=ZoneInfo("Asia/Tokyo")),
        entry_price=None,
        indicators=indicators,
        score=ScoreBreakdown(total=92, stars="★★★★★", earned={}, missed={}),
        status="買い候補",
        reasons=["✓20MAより上"],
        warnings=[],
        profit_loss_pct=None,
        is_buy_candidate=True,
        is_holding=False,
        entry_candidates=candidates,
        conclusion="買い候補",
        conclusion_reasons=["RR 3.0"],
        ai_comment="AIコメント本文",
    )

    message = "\n".join(format_evaluation_block(1, evaluation))

    assert "推奨1" in message
    assert "RR 3.0" in message
    assert "購入可能" in message
    assert "AIコメント本文" in message
