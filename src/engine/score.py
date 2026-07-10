from __future__ import annotations

from constants import MAX_SCORE, RSI_OVERBOUGHT, SCORE_WEIGHTS
from models import EntryCandidate, IndicatorSnapshot, ScoreBreakdown


def score_indicators(indicators: IndicatorSnapshot, entry_candidates: list[EntryCandidate] | None = None) -> ScoreBreakdown:
    earned: dict[str, int] = {}
    missed: dict[str, int] = {}
    entry_candidates = entry_candidates or []
    checks = {
        "above_ma20": indicators.close > indicators.ma20,
        "above_ma100": indicators.close > indicators.ma100,
        "breakout_5day": indicators.close > indicators.previous_5day_high,
        "not_extended_from_ma20": is_not_extended_from_ma20(indicators),
        "volume_above_average": indicators.volume > indicators.volume_ma20,
        "rsi_below_70": indicators.rsi14 < RSI_OVERBOUGHT,
        "trend_continuation": is_trend_continuing(indicators),
        "macd_bullish": indicators.macd > indicators.macd_signal,
        "rr_attractive": has_attractive_rr(entry_candidates),
        "ma20_distance_good": abs(distance_pct(indicators.close, indicators.ma20)) <= 5,
        "ma100_distance_good": -3 <= distance_pct(indicators.close, indicators.ma100) <= 20,
        "near_primary_entry": is_near_primary_entry(indicators, entry_candidates),
        "entry_easy": is_entry_easy(indicators, entry_candidates),
    }
    for name, passed in checks.items():
        points = SCORE_WEIGHTS[name]
        if passed:
            earned[name] = points
        else:
            missed[name] = points
    total = min(sum(earned.values()), MAX_SCORE)
    return ScoreBreakdown(total=total, stars=stars_for_score(total), earned=earned, missed=missed)


def is_not_extended_from_ma20(indicators: IndicatorSnapshot) -> bool:
    distance_pct = (indicators.close / indicators.ma20 - 1) * 100
    return -2 <= distance_pct <= 8


def is_trend_continuing(indicators: IndicatorSnapshot) -> bool:
    return indicators.ma20 > indicators.ma100 and indicators.close > indicators.ma20


def has_attractive_rr(entry_candidates: list[EntryCandidate]) -> bool:
    if not entry_candidates:
        return False
    return max(candidate.risk_reward.rr for candidate in entry_candidates) >= 2


def is_near_primary_entry(indicators: IndicatorSnapshot, entry_candidates: list[EntryCandidate]) -> bool:
    if not entry_candidates:
        return False
    primary = entry_candidates[0]
    return abs(distance_pct(indicators.close, primary.price)) <= 3


def is_entry_easy(indicators: IndicatorSnapshot, entry_candidates: list[EntryCandidate]) -> bool:
    if not entry_candidates:
        return False
    primary = entry_candidates[0]
    return primary.risk_reward.rr >= 2 and abs(distance_pct(indicators.close, primary.price)) <= 5


def distance_pct(current: float, reference: float) -> float:
    return (current / reference - 1) * 100


def stars_for_score(score: int) -> str:
    if score >= 81:
        filled = 5
    elif score >= 61:
        filled = 4
    elif score >= 41:
        filled = 3
    elif score >= 21:
        filled = 2
    else:
        filled = 1
    return "★" * filled + "☆" * (5 - filled)
